"""Shared pieces for the per-OS backends (macOS, Linux, Windows)."""
import os
import shlex
import shutil
import subprocess

SYS_ACTIONS = ("mute", "volup", "voldown", "lock", "screen_off", "sleep", "screenshot")
VOLUME_ACTIONS = ("mute", "volup", "voldown")  # the only ones the Music page may trigger directly
MEDIA_ACTIONS = ("playpause", "next", "prev")

CREATE_NO_WINDOW = 0x08000000


def popen_kwargs():
    """On Windows, never flash a console window when running helper programs."""
    return {"creationflags": CREATE_NO_WINDOW} if os.name == "nt" else {}


def run(cmd, timeout=5):
    """Run a helper program and return its stdout ('' on any failure)."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                              **popen_kwargs()).stdout
    except Exception:
        return ""


def which(name):
    return shutil.which(name)


def split_cmd(text):
    """Split a command line into an argv list WITHOUT a shell. Windows paths keep their backslashes."""
    if os.name == "nt":
        parts = shlex.split(text, posix=False)
        return [p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]
    return shlex.split(text)


class Op:
    """Something to do on the computer: an argv list to run (never a shell string), or a Python callable.
    detach=True is for GUI programs that keep running (don't wait for them to exit)."""
    __slots__ = ("argv", "fn", "detach")

    def __init__(self, argv=None, fn=None, detach=False):
        self.argv, self.fn, self.detach = argv, fn, detach

    def __repr__(self):  # helps test failures
        return "Op(argv=%r, fn=%r, detach=%r)" % (self.argv, self.fn, self.detach)


def fail(message):
    """An Op that just reports a friendly error."""
    return Op(fn=lambda: {"ok": False, "err": message})


class Backend:
    """What differs between operating systems. Subclasses override what they support."""
    name = "generic"
    title = "this system"
    # what the phone UI may expect from this computer
    now_playing = False        # can we read the current track?
    process_cpu = True         # do we know per-process CPU?
    sleep_label = "Sleep"
    awake_note = ""

    # --- actions ---------------------------------------------------------
    def app_op(self, name):
        return None

    def url_op(self, url, browser=""):
        return None

    def sys_op(self, action):
        return None

    def media_op(self, action, player=None):
        return None

    def osa_op(self, script):
        return fail("AppleScript only works on macOS")

    # --- stats (return None / (None, None, None) when unknown) -------------
    def cpu(self):
        return None

    def ram(self):
        return None, None, None

    def battery(self):
        return None, None

    def disk(self):
        try:
            du = shutil.disk_usage(self.disk_path())
            return round(du.used / du.total * 100, 1), round(du.free / 1e9, 1)
        except OSError:
            return None, None

    def disk_path(self):
        return "/"

    def procs(self, limit=8):
        return []

    def uptime(self):
        return None

    def load(self):
        try:
            return [round(x, 2) for x in os.getloadavg()]
        except (OSError, AttributeError):
            return None

    def music(self):
        return None

    # --- misc ------------------------------------------------------------
    def local_name(self, hostname):
        return hostname

    def starter_apps(self):
        """[(label, icon, app, color_or_None, group)] for the first-run shortcut keys."""
        return []

    def keep_awake(self):
        """Called once by a running server when it should stop the computer sleeping (Windows only)."""

    def tools(self):
        """[(name, found)] helper programs this backend relies on, for --doctor."""
        return []
