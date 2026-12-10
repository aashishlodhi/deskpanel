"""Things the panel can *do* on the computer.

The phone only ever sends a shortcut id (or one of a few fixed action names).
The commands themselves live in the config file on the computer and are run
WITHOUT a shell, so there is no string injection from the network.
What "open an app" or "mute" means on this operating system lives in `osal`.
"""
import subprocess
import tempfile
import threading
import time

from . import osal
from .osal.base import MEDIA_ACTIONS, VOLUME_ACTIONS, Op, fail, popen_kwargs

SYS_ACTIONS = VOLUME_ACTIONS  # what the Music page may trigger directly
MUSIC_VERBS = {a: a for a in MEDIA_ACTIONS}


def build_cmd(sc, default_browser="", backend=None):
    """Turn a validated shortcut dict into an Op (argv list or callable). Never a shell string."""
    b = backend or osal.backend()
    t = sc["type"]
    op = None
    if t == "app":
        op = b.app_op(sc["app"])
    elif t == "url":
        op = b.url_op(sc["url"], sc.get("browser") or default_browser)
    elif t == "cmd":
        op = Op(osal.split_cmd(sc["cmd"]), detach=True)
    elif t == "osa":
        op = b.osa_op(sc["osa"])
    elif t == "sys":
        op = b.sys_op(sc["sys"])
    return op or fail("not supported on " + b.title)


def execute(op, timeout=8):
    """Run an Op, return {"ok": bool, "err": str}. Never raises."""
    if isinstance(op, list):  # plain argv
        op = Op(op)
    try:
        if op.fn is not None:
            res = op.fn()
            return res if isinstance(res, dict) else {"ok": True}
        if op.detach:
            with tempfile.TemporaryFile() as errf:  # a file, not a pipe: a chatty GUI app must never block on it
                p = subprocess.Popen(op.argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errf,
                                     start_new_session=(osal.detect() != "windows"), **popen_kwargs())
                try:
                    p.wait(0.6)
                except subprocess.TimeoutExpired:
                    threading.Thread(target=p.wait, daemon=True).start()  # reap it later; no zombie processes
                    return {"ok": True}  # still running: it is a GUI program that started fine
                if p.returncode != 0:
                    errf.seek(0)
                    first = (errf.read().decode("utf-8", "replace").strip().splitlines() or ["failed"])[0]
                    return {"ok": False, "err": first[:160]}
                return {"ok": True}
        r = subprocess.run(op.argv, capture_output=True, text=True, errors="replace", timeout=timeout,
                           **popen_kwargs())
        if r.returncode != 0:
            first = (r.stderr.strip().splitlines() or ["failed"])[0]
            return {"ok": False, "err": first[:160]}
        return {"ok": True}
    except FileNotFoundError:
        name = op.argv[0] if op.argv else "program"
        return {"ok": False, "err": "command not found: %s" % name}
    except subprocess.TimeoutExpired:
        return {"ok": False, "err": "timed out"}
    except Exception as e:  # pragma: no cover - defensive
        return {"ok": False, "err": str(e)[:160]}


class Actions:
    """Runs shortcuts, system actions and music controls. In demo mode nothing is executed."""

    MIN_GAP = 0.3  # seconds between actions; protects against double taps and floods

    def __init__(self, store, state, demo=False, backend=None):
        self.store = store
        self.state = state
        self.demo = demo
        self.backend = backend or osal.backend()
        self._last = 0.0
        self._lock = threading.Lock()

    def _too_fast(self):
        with self._lock:
            now = time.time()
            if now - self._last < self.MIN_GAP:
                return True
            self._last = now
            return False

    def _go(self, op, timeout=8):
        if self.demo:
            return 200, {"ok": True, "demo": True}
        return 200, execute(op, timeout)

    def run_shortcut(self, sid):
        with self.store.lock:
            cfg = self.store.config
            sc = next((s for s in cfg["shortcuts"] if s["id"] == sid), None)
            browser = cfg["settings"].get("browser", "")
        if not sc:
            return 404, {"ok": False, "err": "unknown shortcut"}
        if self._too_fast():
            return 429, {"ok": False, "err": "too fast"}
        return self._go(build_cmd(sc, browser, self.backend))

    def sys_action(self, name):
        if name not in SYS_ACTIONS:
            return 404, {"ok": False, "err": "unknown action"}
        if self._too_fast():
            return 429, {"ok": False, "err": "too fast"}
        return self._go(self.backend.sys_op(name) or fail("not supported on " + self.backend.title))

    def music_action(self, action):
        if action not in MEDIA_ACTIONS:
            return 404, {"ok": False, "err": "unknown action"}
        op = self.backend.media_op(action, self.state.music_app())
        if op is None:
            return 409, {"ok": False, "err": "nothing playing"}
        return self._go(op, timeout=6)
