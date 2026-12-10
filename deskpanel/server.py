"""HTTP server: the phone panel, its JSON API, and the local-only editor.

Security rules (see SECURITY.md):
  * protected pages and API requests need the secret key (?k=...)
  * non-loopback access is served only over TLS
  * commands can only be created/changed through the editor, and the editor only answers
    to requests that come from this computer itself (127.0.0.1) with a localhost Host header
  * too many wrong keys from one device are blocked for a minute
"""
import ipaddress
import json
import os
import secrets
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from . import __version__, osal
from .config import clean_config
from .config import STARTER_SHORTCUTS
from .icons import make_icon, manifest_json

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                ".svg": "image/svg+xml", ".png": "image/png"}
MAX_BODY = 200_000
FAIL_LIMIT, FAIL_WINDOW = 15, 60  # wrong keys per device per minute


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def bonjour_name():
    return osal.backend().local_name(socket.gethostname().split(".")[0])


def phone_urls(key, port, secure=False, lan_access=False):
    if not secure or not lan_access:
        return []
    return ["https://%s:%d/?k=%s" % (lan_ip(), port, key),
            "https://%s:%d/?k=%s" % (bonjour_name(), port, key)]


def is_loopback_host(host):
    if host.lower().rstrip(".") == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.split("%", 1)[0]).is_loopback
    except ValueError:
        return False


def listen_host(host, demo=False, tls_enabled=False):
    host = host or ("127.0.0.1" if demo or not tls_enabled else "0.0.0.0")
    if not is_loopback_host(host) and not tls_enabled:
        raise ValueError("LAN access requires TLS. Provide --tls-cert and --tls-key, or bind to 127.0.0.1.")
    return host


def make_tls_context(cert_path, key_path):
    if bool(cert_path) != bool(key_path):
        raise ValueError("Both --tls-cert and --tls-key are required for TLS.")
    if not cert_path:
        return None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=cert_path, keyfile=key_path)
    return context


def static_path(name):
    """Resolve a file in web/ safely (flat names only, whitelisted extensions)."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    ext = os.path.splitext(name)[1]
    path = os.path.join(WEB_DIR, name)
    if ext not in STATIC_TYPES or not os.path.isfile(path):
        return None
    if os.path.dirname(os.path.realpath(path)) != os.path.realpath(WEB_DIR):
        return None
    return path, STATIC_TYPES[ext]


def read_web(name):
    with open(os.path.join(WEB_DIR, name), encoding="utf-8") as f:
        return f.read()


class App:
    """Everything a request handler needs."""

    def __init__(self, key, port, store, state, actions, demo=False, tls_enabled=False, lan_access=False):
        self.key, self.port, self.store, self.state, self.actions, self.demo = key, port, store, state, actions, demo
        self.tls_enabled, self.lan_access = tls_enabled, lan_access
        self._fails, self._fail_lock = {}, threading.Lock()

    def blocked(self, ip):
        now = time.time()
        with self._fail_lock:
            recent = [t for t in self._fails.get(ip, []) if now - t < FAIL_WINDOW]
            self._fails[ip] = recent
            return len(recent) >= FAIL_LIMIT

    def note_fail(self, ip):
        with self._fail_lock:
            self._fails.setdefault(ip, []).append(time.time())

    def public_config(self):
        with self.store.lock:
            c, v = self.store.config, self.store.version
            return {
                "version": v,
                "shortcuts": [{"id": s["id"], "label": s["label"], "icon": s["icon"], "group": s.get("group", ""),
                               "color": s.get("color", ""), "confirm": s["confirm"]} for s in c["shortcuts"]],
                "world": c["world"], "settings": c["settings"],
                "caps": {"os": osal.detect(), "now_playing": osal.backend().now_playing,
                         "process_cpu": osal.backend().process_cpu},
            }


class QuietServer(ThreadingHTTPServer):
    """Phones drop idle connections all the time; don't print a traceback for that."""
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this flag would let two servers share one port

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionError, TimeoutError, OSError)) and not isinstance(exc, PermissionError):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # close idle connections instead of keeping a thread waiting
    server_version = "DeskPanel/" + __version__
    sys_version = ""
    _limited = False

    @property
    def app(self):
        return self.server.app

    # ---- plumbing ---------------------------------------------------------
    def _send(self, code, body, ctype="application/json", extra=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj))

    def _send_file(self, path, ctype, extra=None):
        st = os.stat(path)
        etag = '"%x-%x"' % (st.st_mtime_ns, st.st_size)
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.end_headers()
            return
        with open(path, "rb") as f:
            data = f.read()
        hdr = {"ETag": etag}
        hdr.update(extra or {})
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in hdr.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _local_client(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _authed(self, u):
        ip = self.client_address[0]
        if not self._local_client() and self.app.blocked(ip):
            self._limited = True
            return False
        k = parse_qs(u.query).get("k", [""])[0]
        ok = secrets.compare_digest(k.encode("utf-8"), self.app.key.encode("utf-8"))
        if not ok and not self._local_client():
            self.app.note_fail(ip)
        return ok

    def _deny(self, as_json=False):
        if self._limited:
            msg, code = "Too many wrong keys. Try again in a minute.", 429
        else:
            msg, code = ("Forbidden: open the full address (it includes ?k=...). "
                         "Run  python3 -m deskpanel --url  on the computer to see it."), 403
        if as_json:
            return self._json(code, {"ok": False, "err": msg})
        self._send(code, msg, "text/plain")

    def _is_local(self):
        """Editor/admin: only from this computer, and only with a localhost Host header (blocks DNS rebinding)."""
        if not self._local_client():
            return False
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in ("127.0.0.1", "localhost", "::1")

    # ---- GET --------------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        # Public, secret-free files: the UI's own css/js, the service worker, the empty favicon.
        if path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        if path == "/sw.js":
            return self._send_file(os.path.join(WEB_DIR, "sw.js"), STATIC_TYPES[".js"], {"Service-Worker-Allowed": "/"})
        if path.startswith("/static/"):
            found = static_path(path[len("/static/"):])
            if not found:
                return self._send(404, "not found", "text/plain")
            return self._send_file(*found)

        if not self._authed(u):
            return self._deny()
        app = self.app
        if path == "/api/stats":
            return self._json(200, app.state.snapshot())
        if path == "/api/config":
            return self._json(200, app.public_config())
        if path in ("/", "/index.html"):
            html = read_web("index.html").replace("__K__", quote(app.key, safe=""))
            return self._send(200, html, "text/html; charset=utf-8")
        if path == "/manifest.webmanifest":
            return self._send(200, manifest_json(app.key), "application/manifest+json")
        if path in ("/icon-192.png", "/icon-512.png"):
            return self._send(200, make_icon(192 if "192" in path else 512), "image/png")
        if path in ("/edit", "/api/admin/config"):
            if not self._is_local():
                return self._send(403, "The editor only opens on the computer itself: http://127.0.0.1:%d/edit?k=..." % app.port, "text/plain")
            if path == "/edit":
                return self._send(200, read_web("editor.html"), "text/html; charset=utf-8")
            with app.store.lock:
                out = dict(app.store.config)
            out["phone_urls"] = phone_urls(app.key, app.port, secure=app.tls_enabled, lan_access=app.lan_access)
            out["starter"] = STARTER_SHORTCUTS
            out["demo"] = app.demo
            out["app_version"] = __version__
            return self._json(200, out)
        self._send(404, "not found", "text/plain")

    # ---- POST -------------------------------------------------------------
    def do_POST(self):
        u = urlparse(self.path)
        if not self._authed(u):
            return self._deny(as_json=True)
        app = self.app
        parts = u.path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "api":
            handlers = {"run": app.actions.run_shortcut, "sys": app.actions.sys_action, "music": app.actions.music_action}
            fn = handlers.get(parts[1])
            if fn:
                code, body = fn(parts[2])
                return self._json(code, body)
        if u.path == "/api/admin/config":
            return self._save_config()
        self._json(404, {"ok": False, "err": "not found"})

    def _save_config(self):
        app = self.app
        if not self._is_local():
            return self._json(403, {"ok": False, "err": "editor only works on the computer itself"})
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self._json(415, {"ok": False, "err": "send JSON"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_BODY:
                raise ValueError
            raw = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self._json(400, {"ok": False, "errors": ["could not read the request"]})
        cfg, errs = clean_config(raw)
        if errs:
            return self._json(400, {"ok": False, "errors": errs})
        try:
            app.store.save(cfg)
        except OSError as e:
            return self._json(500, {"ok": False, "errors": ["could not save: %s" % e]})
        app.state.update(cfgv=app.store.version)
        self._json(200, {"ok": True, "config": cfg})

    def log_message(self, *args):
        pass
