"""Command line: run the server, install it at login, print the address, manage keys."""
import argparse
import os
import platform
import sys
import tempfile

from . import __version__, config, osal, service
from .actions import Actions
from .server import (App, Handler, QuietServer, bonjour_name, is_loopback_host, lan_ip, listen_host,
                     make_tls_context, phone_urls)
from .system import Sampler, State

DEFAULT_PORT = 8080


def _port(args):
    if args.port:
        return args.port
    try:
        return int(os.environ.get("DESKPANEL_PORT", DEFAULT_PORT))
    except ValueError:
        return DEFAULT_PORT


def build_parser():
    p = argparse.ArgumentParser(
        prog="deskpanel",
        description="Turn a spare phone into a desk panel for your computer. With no options it starts the server.",
        epilog="Docs: README.md. Everything stays on your network; nothing is sent to the internet.")
    p.add_argument("--version", action="version", version="DeskPanel " + __version__)
    g = p.add_argument_group("run")
    g.add_argument("--port", type=int, help="port to listen on (default %d, or $DESKPANEL_PORT)" % DEFAULT_PORT)
    g.add_argument("--host", default=os.environ.get("DESKPANEL_HOST"),
                   help="address to listen on (loopback without TLS; all interfaces with TLS)")
    g.add_argument("--tls-cert", default=os.environ.get("DESKPANEL_TLS_CERT"),
                   help="TLS certificate PEM file (required for LAN access)")
    g.add_argument("--tls-key", default=os.environ.get("DESKPANEL_TLS_KEY"),
                   help="TLS private key PEM file (required for LAN access)")
    g.add_argument("--demo", action="store_true",
                   help="try it with fake data: no real stats, no commands run, nothing saved to your settings")
    g = p.add_argument_group("run at login (macOS, Linux, Windows)")
    g.add_argument("--install", action="store_true", help="start DeskPanel automatically when you log in")
    g.add_argument("--no-keep-awake", "--no-caffeinate", dest="no_caffeinate", action="store_true",
                   help="with --install: let the computer sleep normally")
    g.add_argument("--uninstall", action="store_true", help="remove the login item")
    g.add_argument("--stop", action="store_true", help="stop a running DeskPanel (found through its pid file)")
    g = p.add_argument_group("addresses and keys")
    g.add_argument("--url", action="store_true", help="print the phone address and editor address")
    g.add_argument("--new-key", action="store_true", help="make a new secret key (the old phone address stops working)")
    g = p.add_argument_group("settings")
    g.add_argument("--add-url", nargs=2, metavar=("LABEL", "URL"), help="add a website shortcut key")
    g.add_argument("--icon", help="icon for --add-url: a built-in name (see the editor) or 1-3 letters/emoji")
    g.add_argument("--group", help="group for --add-url, e.g. Dev, Social")
    g.add_argument("--color", help="accent color for --add-url, e.g. #5aa9ff")
    g.add_argument("--browser", help="browser for --add-url, e.g. Safari (default: your default browser)")
    g.add_argument("--reset-config", action="store_true", help="restore the starter shortcuts (keeps a .bak copy)")
    g.add_argument("--doctor", action="store_true", help="check your setup and explain what is wrong")
    return p


def _connection_options(args):
    context = make_tls_context(args.tls_cert, args.tls_key)
    host = listen_host(args.host, demo=args.demo, tls_enabled=context is not None)
    return context, host, context is not None and not is_loopback_host(host)


def _print_addresses(key, port, tls_enabled, lan_access):
    urls = phone_urls(key, port, secure=tls_enabled, lan_access=lan_access)
    if urls:
        for url in urls:
            print("   ", url)
    else:
        print("    LAN phone access is disabled. Configure a trusted TLS certificate and key.")


def banner(key, port, store_path, demo=False, tls_enabled=False, lan_access=False):
    urls = phone_urls(key, port, secure=tls_enabled, lan_access=lan_access)
    print()
    print("  DeskPanel %s%s" % (__version__, "  (demo: fake data, nothing is executed)" if demo else ""))
    print("  " + "-" * 60)
    if urls:
        print("  Phone    " + urls[0])
        print("           " + urls[1])
    else:
        print("  Phone    LAN access disabled (configure a trusted TLS certificate and key)")
    scheme = "https" if tls_enabled else "http"
    print("  Editor   %s://127.0.0.1:%d/edit?k=%s   (opens only on this computer)" % (scheme, port, key))
    print("  Data     " + store_path)
    print()
    if urls:
        print("  Anyone with a phone address can press your shortcuts. Ctrl+C to stop.")
    else:
        print("  HTTP is restricted to this computer. Ctrl+C to stop.")
    print()


def _setup_output():
    """Background launches (pythonw on Windows) have no console: send output to a log file or nowhere."""
    logfile = os.environ.get("DESKPANEL_LOGFILE")
    if logfile:
        try:
            os.makedirs(os.path.dirname(logfile), exist_ok=True)
            sys.stdout = sys.stderr = open(logfile, "a", buffering=1, encoding="utf-8", errors="replace")
            return
        except OSError:
            pass
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))


def serve(args):
    _setup_output()
    port = _port(args)
    try:
        tls_context, host, lan_access = _connection_options(args)
    except (OSError, ValueError) as e:
        print("Could not configure secure access: %s" % e)
        return 2
    if args.demo and "DESKPANEL_HOME" not in os.environ:
        os.environ["DESKPANEL_HOME"] = tempfile.mkdtemp(prefix="deskpanel-demo-")
    key = os.environ.get("DESKPANEL_KEY") or config.load_key(config.key_path())
    store = config.ConfigStore(config.config_path())
    store.load()
    state = State()
    state.update(cfgv=store.version)
    sampler = Sampler(state, store, demo=args.demo)
    app = App(key, port, store, state, Actions(store, state, demo=args.demo), demo=args.demo,
              tls_enabled=tls_context is not None, lan_access=lan_access)
    srv = None
    try:
        srv = QuietServer((host, port), Handler)
        if tls_context is not None:
            srv.socket = tls_context.wrap_socket(srv.socket, server_side=True)
    except OSError as e:
        if srv is not None:
            srv.server_close()
        print("Could not start on port %d: %s" % (port, e))
        print("Is DeskPanel already running (maybe installed to start at login)? Try:  python3 -m deskpanel --url")
        return 1
    srv.app = app
    sampler.start()
    banner(key, port, config.data_dir(), args.demo, tls_context is not None, lan_access)
    if os.environ.get("DESKPANEL_KEEP_AWAKE") == "1":
        osal.backend().keep_awake()
    try:
        with open(service.pid_path(), "w") as f:
            f.write(str(os.getpid()))
    except OSError:
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        try:
            os.remove(service.pid_path())
        except OSError:
            pass
    return 0


def cmd_url(args):
    try:
        context, _host, lan_access = _connection_options(args)
    except (OSError, ValueError) as e:
        print("Could not configure secure access: %s" % e)
        return 2
    key = os.environ.get("DESKPANEL_KEY") or config.load_key(config.key_path())
    port = _port(args)
    urls = phone_urls(key, port, secure=context is not None, lan_access=lan_access)
    if urls:
        print("Phone address (type it once, then Add to Home screen):")
        for url in urls:
            print("   ", url)
    else:
        print("LAN phone access is disabled. Configure a trusted TLS certificate and key.")
    scheme = "https" if context else "http"
    print("Editor (open on this computer):  %s://127.0.0.1:%d/edit?k=%s" % (scheme, port, key))
    return 0


def cmd_new_key(args):
    try:
        context, _host, lan_access = _connection_options(args)
    except (OSError, ValueError) as e:
        print("Could not configure secure access: %s" % e)
        return 2
    k = config.new_key(config.key_path())
    print("New key saved. The old phone address no longer works. New addresses:")
    _print_addresses(k, _port(args), context is not None, lan_access)
    if service.is_installed():
        print("The background copy was restarted with the new key." if service.restart()
              else "Restart the background copy:  python3 -m deskpanel --install")
    else:
        print("Restart DeskPanel to use it.")
    return 0


def cmd_add_url(args):
    label, url = args.add_url
    store = config.ConfigStore(config.config_path())
    store.load()
    entry = {"label": label, "type": "url", "url": url, "icon": args.icon or "link",
             "group": args.group or "Custom", "browser": args.browser or "", "color": args.color or ""}
    try:
        added = store.add_shortcut(entry)
    except ValueError as e:
        print("Could not add it:", e)
        return 1
    print("Added '%s' -> %s  (group: %s). A running DeskPanel shows it within a few seconds." %
          (added["label"], added["url"], added["group"] or "none"))
    return 0


def cmd_reset(args):
    store = config.ConfigStore(config.config_path())
    store.load(log=lambda *_: None)
    store.reset()
    print("Starter shortcuts restored. The previous settings are in %s.bak" % config.config_path())
    return 0


def cmd_doctor(args):
    port = _port(args)
    ok = lambda m: print("  [ok]  " + m)       # noqa: E731
    bad = lambda m: print("  [!!]  " + m)      # noqa: E731
    print("DeskPanel %s on %s, Python %s" % (__version__, platform.platform(), platform.python_version()))
    (ok if sys.version_info >= (3, 9) else bad)("Python 3.9 or newer" if sys.version_info >= (3, 9) else "Python is older than 3.9")
    print("  Data folder: " + config.data_dir())
    store = config.ConfigStore(config.config_path())
    msgs = []
    store.load(log=msgs.append)
    if msgs:
        bad("settings file has problems:")
        for m in msgs:
            print("        " + m)
    else:
        ok("settings valid (%d shortcut keys)" % len(store.config["shortcuts"]))
    ok("secret key present") if config.load_key(config.key_path(), create=False) else bad("no secret key yet (created on first run)")
    be = osal.backend()
    print("  Operating system: %s" % be.title)
    if service.is_installed():
        (ok if service.is_loaded() else bad)("login item installed" + ("" if service.is_loaded() else " but not running (try --install again)"))
    else:
        print("  [..]  not installed at login (run --install to start it automatically)")
    print("        log: " + (service.LOG_PATH if be.name != "linux" else "journalctl --user -u deskpanel"))
    missing = [name for name, found in be.tools() if not found]
    if missing:
        print("  [..]  helper programs not found (the matching keys won't work): " + ", ".join(missing))
    if service.port_in_use(port):
        ok("something is listening on port %d (probably DeskPanel)" % port)
    else:
        print("  [..]  nothing is listening on port %d (DeskPanel is not running)" % port)
    ip = lan_ip()
    (ok if ip != "127.0.0.1" else bad)("this computer's network address: " + ip if ip != "127.0.0.1" else "no network address found; are you on Wi-Fi?")
    print("  [..]  name on your network: " + bonjour_name())
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.install:
        try:
            tls_context, host, lan_access = _connection_options(args)
        except (OSError, ValueError) as e:
            print("Could not configure secure access: %s" % e)
            return 2
        rc = service.install(_port(args), keep_awake=not args.no_caffeinate, host=host,
                             tls_cert=args.tls_cert, tls_key=args.tls_key)
        if rc == 0:
            key = config.load_key(config.key_path())
            print("\nDeskPanel is installed. It starts by itself every time you log in; no terminal window needed.")
            print("Settings and key: " + config.data_dir())
            print("Log file:         " + service.LOG_PATH)
            if lan_access:
                print("\nPhone address (type it once, then Add to Home screen):")
            else:
                print("\nPhone address:")
            _print_addresses(key, _port(args), tls_context is not None, lan_access)
            scheme = "https" if tls_context else "http"
            print("Editor (open on this computer):  %s://127.0.0.1:%d/edit?k=%s" %
                  (scheme, _port(args), key))
            print("\nShow the addresses again any time:  python3 -m deskpanel --url   (from the install folder)")
            print("Undo:                               python3 -m deskpanel --uninstall")
            if not args.no_caffeinate and osal.backend().awake_note:
                print("\n" + osal.backend().awake_note)
                print("To let it sleep normally, run --install again with --no-keep-awake.")
        return rc
    if args.uninstall:
        return service.uninstall()
    if args.stop:
        print("Stopped." if service.stop_running() else "No running DeskPanel found.")
        return 0
    if args.new_key:
        return cmd_new_key(args)
    if args.url:
        return cmd_url(args)
    if args.add_url:
        return cmd_add_url(args)
    if args.reset_config:
        return cmd_reset(args)
    if args.doctor:
        return cmd_doctor(args)
    return serve(args)


if __name__ == "__main__":
    sys.exit(main())
