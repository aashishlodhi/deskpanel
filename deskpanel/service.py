"""Run DeskPanel at login with no Terminal window.

macOS: a launchd LaunchAgent.   Linux: a systemd --user service.   Windows: a hidden launcher in the Startup folder.
The program is copied into the data folder first, so it keeps working if you move or delete the download.
"""
import os
import plistlib
import shutil
import signal
import socket
import subprocess
import sys
import time

from . import config, osal

LABEL = "com.deskpanel.agent"
PLIST_PATH = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % LABEL)
UNIT_NAME = "deskpanel.service"
UNIT_PATH = os.path.expanduser("~/.config/systemd/user/" + UNIT_NAME)
PASS_ENV = ("DESKPANEL_HOME", "DESKPANEL_PORT", "DESKPANEL_HOST", "DESKPANEL_TLS_CERT", "DESKPANEL_TLS_KEY")


def startup_script_path():
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "DeskPanel.vbs")


def log_path():
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Logs/DeskPanel.log")
    return os.path.join(config.data_dir(), "deskpanel.log")


LOG_PATH = log_path()


def pid_path():
    return os.path.join(config.data_dir(), "deskpanel.pid")


def app_root():
    """Where the installed copy of the program lives (inside the data folder, not in Documents/Desktop,
    which macOS blocks background programs from reading)."""
    return os.path.join(config.data_dir(), "app")


def port_in_use(port):
    s = socket.socket()
    s.settimeout(1)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _run(cmd, timeout=20):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **osal.popen_kwargs())
    except Exception as e:
        class R:  # noqa: N801 - tiny stand-in result
            returncode, stdout, stderr = 1, "", str(e)
        return R()


def _env(host=None, tls_cert=None, tls_key=None):
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
    for key, value in (("DESKPANEL_HOST", host), ("DESKPANEL_TLS_CERT", tls_cert),
                       ("DESKPANEL_TLS_KEY", tls_key)):
        if value is not None:
            env[key] = value
    return env


def _systemd_quote(value):
    value = str(value)
    if "\n" in value or "\r" in value:
        raise ValueError("environment values cannot contain line breaks")
    return value.replace("\\", "\\\\").replace('"', '\\"')


def copy_program(out=print):
    """Copy the package into <data>/app/deskpanel and return the folder to run it from."""
    root = app_root()
    src_pkg = os.path.dirname(os.path.abspath(__file__))
    dst_pkg = os.path.join(root, "deskpanel")
    config.ensure_dir(root)
    if os.path.abspath(src_pkg) != os.path.abspath(dst_pkg):
        if os.path.exists(dst_pkg):
            shutil.rmtree(dst_pkg)
        shutil.copytree(src_pkg, dst_pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    old = os.path.join(config.data_dir(), "deskpanel.py")  # the single-file v0 script, if it was installed
    if os.path.isfile(old):
        os.remove(old)
    return root


# --------------------------------------------------------------------------
# macOS: launchd
# --------------------------------------------------------------------------
def make_plist(python, workdir, keep_awake=True, env=None):
    """LaunchAgent: starts at login, restarts if it crashes. With keep_awake the Mac does not go to
    sleep while on power (caffeinate -s); the display can still turn off."""
    args = [python, "-m", "deskpanel"]
    if keep_awake:
        args = ["/usr/bin/caffeinate", "-s"] + args
    environment = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin", "PYTHONUNBUFFERED": "1"}
    environment.update(env or {})
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": args,
        "WorkingDirectory": workdir,
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 10,
        "StandardOutPath": LOG_PATH,
        "StandardErrorPath": LOG_PATH,
        "EnvironmentVariables": environment,
    })


def launchctl(*args):
    return _run(["launchctl"] + list(args))


# --------------------------------------------------------------------------
# Linux: systemd --user
# --------------------------------------------------------------------------
def make_systemd_unit(python, workdir, keep_awake=True, env=None, which=shutil.which):
    from .osal.linux import session_env
    exec_start = "%s -m deskpanel" % python
    if keep_awake and which("systemd-inhibit"):
        exec_start = "systemd-inhibit --what=idle:sleep --who=DeskPanel --why=DeskPanel-is-running " + exec_start
    environment = {"PYTHONUNBUFFERED": "1"}
    environment.update(session_env())
    environment.update(env or {})
    lines = ["[Unit]", "Description=DeskPanel phone desk panel", "After=network-online.target", "",
             "[Service]", "ExecStart=" + exec_start, "WorkingDirectory=" + workdir, "Restart=always", "RestartSec=10"]
    lines += ['Environment="%s=%s"' % (k, _systemd_quote(v)) for k, v in sorted(environment.items())]
    lines += ["", "[Install]", "WantedBy=default.target", ""]
    return "\n".join(lines)


def systemctl(*args):
    return _run(["systemctl", "--user"] + list(args))


# --------------------------------------------------------------------------
# Windows: hidden launcher in the Startup folder
# --------------------------------------------------------------------------
def make_vbs(pythonw, workdir, keep_awake=True, env=None):
    """A tiny VBScript that starts DeskPanel with no window. Quotes are doubled for VBScript."""
    q = lambda v: str(v).replace('"', '""')  # noqa: E731
    for v in (pythonw, workdir, *((env or {}).values())):
        if "\n" in str(v) or "\r" in str(v):
            raise ValueError("unsupported character in path")
    lines = ['Set sh = CreateObject("WScript.Shell")',
             'sh.Environment("Process")("PYTHONPATH") = "%s"' % q(workdir),
             'sh.Environment("Process")("DESKPANEL_LOGFILE") = "%s"' % q(LOG_PATH)]
    if keep_awake:
        lines.append('sh.Environment("Process")("DESKPANEL_KEEP_AWAKE") = "1"')
    for k, v in sorted((env or {}).items()):
        lines.append('sh.Environment("Process")("%s") = "%s"' % (q(k), q(v)))
    lines += ['sh.CurrentDirectory = "%s"' % q(workdir),
              'sh.Run """%s"" -m deskpanel", 0, False' % q(pythonw), ""]
    return "\r\n".join(lines)


def windowless_python():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return pyw if os.path.isfile(pyw) else exe


# --------------------------------------------------------------------------
# Common operations
# --------------------------------------------------------------------------
def is_installed():
    if sys.platform == "darwin":
        return os.path.exists(PLIST_PATH)
    if os.name == "nt":
        return os.path.exists(startup_script_path())
    return os.path.exists(UNIT_PATH)


def is_loaded():
    if sys.platform == "darwin":
        return launchctl("print", "gui/%d/%s" % (os.getuid(), LABEL)).returncode == 0
    if os.name == "nt":
        return running_pid() is not None
    return systemctl("is-active", "--quiet", UNIT_NAME).returncode == 0


def restart():
    if sys.platform == "darwin":
        return launchctl("kickstart", "-k", "gui/%d/%s" % (os.getuid(), LABEL)).returncode == 0
    if os.name == "nt":
        stop_running()
        time.sleep(1)
        return _start_windows()
    return systemctl("restart", UNIT_NAME).returncode == 0


def running_pid():
    """PID of a running DeskPanel (from the pid file), or None."""
    try:
        with open(pid_path()) as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        return None
    if pid == os.getpid():
        return None
    try:
        if os.name == "nt":
            out = _run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], timeout=8).stdout
            return pid if str(pid) in out else None
        os.kill(pid, 0)
        return pid
    except (OSError, ProcessLookupError):
        return None


def stop_running(out=print):
    """Stop a DeskPanel started earlier (found through its pid file). Returns True if one was stopped."""
    pid = running_pid()
    if pid is None:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as e:
        out("Could not stop process %d: %s" % (pid, e))
        return False
    for _ in range(20):
        if running_pid() is None:
            break
        time.sleep(0.2)
    try:
        os.remove(pid_path())
    except OSError:
        pass
    return True


def _start_windows():
    try:
        subprocess.Popen(["wscript.exe", startup_script_path()], **osal.popen_kwargs())
        return True
    except OSError:
        return False


def install(port, keep_awake=True, out=print, host=None, tls_cert=None, tls_key=None):
    root = copy_program(out)
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    env = _env(host, tls_cert, tls_key)

    if sys.platform == "darwin":
        uid = os.getuid()
        os.makedirs(os.path.dirname(PLIST_PATH), exist_ok=True)
        launchctl("bootout", "gui/%d/%s" % (uid, LABEL))  # stop an older installed copy, if any
        time.sleep(1)
        if port_in_use(port):
            out("Port %d is already in use. If you started DeskPanel in a Terminal, press Ctrl+C there first,"
                " then run --install again." % port)
            return 1
        with open(PLIST_PATH, "wb") as f:
            f.write(make_plist(sys.executable, root, keep_awake, env))
        r = launchctl("bootstrap", "gui/%d" % uid, PLIST_PATH)
        if r.returncode != 0:
            r = launchctl("load", "-w", PLIST_PATH)
        if r.returncode != 0:
            out("Could not start it with launchctl: " + (r.stderr or r.stdout).strip())
            return 1
    elif os.name == "nt":
        stop_running(out)
        time.sleep(1)
        if port_in_use(port):
            out("Port %d is already in use by another program. Close it or use --port." % port)
            return 1
        path = startup_script_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(make_vbs(windowless_python(), root, keep_awake, env))
        if not _start_windows():
            out("Installed, but could not start it now. Sign out and in again, or run it with: python -m deskpanel")
            return 1
    else:
        if not shutil.which("systemctl"):
            out("systemd was not found. Start it yourself with:  python3 -m deskpanel  (or add it to your desktop's autostart).")
            return 1
        systemctl("stop", UNIT_NAME)
        if port_in_use(port):
            out("Port %d is already in use. If you started DeskPanel in a terminal, press Ctrl+C there first,"
                " then run --install again." % port)
            return 1
        os.makedirs(os.path.dirname(UNIT_PATH), exist_ok=True)
        with open(UNIT_PATH, "w", encoding="utf-8") as f:
            f.write(make_systemd_unit(sys.executable, root, keep_awake, env))
        systemctl("daemon-reload")
        r = systemctl("enable", "--now", UNIT_NAME)
        if r.returncode != 0:
            out("Could not start the service: " + (r.stderr or r.stdout).strip())
            return 1
    time.sleep(2)
    return 0


def uninstall(out=print):
    if sys.platform == "darwin":
        uid = os.getuid()
        launchctl("bootout", "gui/%d/%s" % (uid, LABEL))
        launchctl("unload", PLIST_PATH)
        target = PLIST_PATH
    elif os.name == "nt":
        stop_running(out)
        target = startup_script_path()
    else:
        systemctl("disable", "--now", UNIT_NAME)
        target = UNIT_PATH
    try:
        os.remove(target)
        out("Removed the login item and stopped DeskPanel.")
    except FileNotFoundError:
        out("It was not installed.")
    if sys.platform.startswith("linux"):
        systemctl("daemon-reload")
    out("Your settings are still in: " + config.data_dir())
    if os.name == "nt":
        out("To delete everything:  rmdir /s /q \"%s\"" % config.data_dir())
    else:
        out("To delete everything:  rm -rf '%s' '%s'" % (config.data_dir(), LOG_PATH))
    return 0
