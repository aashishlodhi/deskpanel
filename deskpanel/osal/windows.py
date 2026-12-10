"""Windows backend. Pure standard library: ctypes for the Windows API, built-in tools for the rest.
Everything that touches ctypes.windll is imported lazily so this module also loads (and can be tested) elsewhere."""
import csv
import io
import os

from .base import Backend, Op, fail, run

VK = {"mute": 0xAD, "voldown": 0xAE, "volup": 0xAF, "next": 0xB0, "prev": 0xB1, "playpause": 0xB3}
KEYEVENTF_KEYUP = 0x0002
BROWSER_EXE = {"chrome": "chrome.exe", "google chrome": "chrome.exe", "edge": "msedge.exe",
               "microsoft edge": "msedge.exe", "firefox": "firefox.exe", "brave": "brave.exe", "opera": "opera.exe"}


def _windll():
    import ctypes
    return ctypes, ctypes.windll  # type: ignore[attr-defined]


def press(*vks):
    """Press keys together (e.g. Win+Shift+S), then release them in reverse order."""
    _, w = _windll()
    for vk in vks:
        w.user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        w.user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    return {"ok": True}


def shell_open(target, params=None):
    """ShellExecute 'open': resolves App Paths, URLs and protocols (ms-settings:, mailto:) with no cmd.exe parsing."""
    _, w = _windll()
    import ctypes
    w.shell32.ShellExecuteW.restype = ctypes.c_void_p
    ret = w.shell32.ShellExecuteW(None, "open", target, params, None, 1) or 0
    if ret > 32:
        return {"ok": True}
    return {"ok": False, "err": "could not open '%s' (code %d)" % (target, ret)}


def lock_workstation():
    _, w = _windll()
    return {"ok": bool(w.user32.LockWorkStation()), "err": "lock failed"}


def screen_off():
    _, w = _windll()
    w.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)  # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, off
    return {"ok": True}


class Windows(Backend):
    name = "windows"
    title = "Windows"
    now_playing = False   # reading the current track needs WinRT; the media keys still control any player
    process_cpu = False
    sleep_label = "Sleep PC"
    awake_note = "While DeskPanel runs, Windows will not go to sleep (the screen can still turn off)."

    def app_op(self, name):
        return Op(fn=lambda: shell_open(name))

    def url_op(self, url, browser=""):
        if browser:
            exe = BROWSER_EXE.get(browser.strip().lower())
            if exe is None:
                exe = browser.strip()
                exe = exe if exe.lower().endswith(".exe") else exe + ".exe"
            return Op(fn=lambda: shell_open(exe, url))
        return Op(fn=lambda: shell_open(url))

    def sys_op(self, action):
        if action in ("mute", "volup", "voldown"):
            return Op(fn=lambda: press(VK[action]))
        if action == "lock":
            return Op(fn=lock_workstation)
        if action == "screen_off":
            return Op(fn=screen_off)
        if action == "sleep":
            return Op(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        if action == "screenshot":
            return Op(fn=lambda: press(0x5B, 0x10, 0x53))  # Win + Shift + S (Snipping Tool)
        return None

    def media_op(self, action, player=None):
        return Op(fn=lambda: press(VK[action])) if action in VK else None

    def osa_op(self, script):
        return fail("AppleScript only works on macOS")

    # --- stats (ctypes) ----------------------------------------------------
    _cpu_prev = None

    def cpu(self):
        try:
            ctypes, w = _windll()

            class FT(ctypes.Structure):
                _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]

            idle, kern, user = FT(), FT(), FT()
            if not w.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
                return None
            val = lambda f: (f.hi << 32) | f.lo  # noqa: E731
            i, total = val(idle), val(kern) + val(user)  # kernel time already includes idle time
            prev, self._cpu_prev = self._cpu_prev, (i, total)
            if prev and total > prev[1]:
                return round(100 * (1 - (i - prev[0]) / (total - prev[1])), 1)
        except Exception:
            pass
        return None

    def _meminfo(self):
        ctypes, w = _windll()

        class MEM(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total", ctypes.c_uint64), ("avail", ctypes.c_uint64), ("tpf", ctypes.c_uint64),
                        ("apf", ctypes.c_uint64), ("tv", ctypes.c_uint64), ("av", ctypes.c_uint64),
                        ("aev", ctypes.c_uint64)]

        m = MEM()
        m.length = ctypes.sizeof(MEM)
        if not w.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return m.total, m.avail

    def ram(self):
        try:
            info = self._meminfo()
            if info:
                total, avail = info
                used = total - avail
                return round(used / total * 100, 1), round(used / 1e9, 1), round(total / 1e9, 1)
        except Exception:
            pass
        return None, None, None

    def battery(self):
        try:
            ctypes, w = _windll()

            class SPS(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte),
                            ("sysflag", ctypes.c_ubyte), ("life", ctypes.c_uint32), ("full", ctypes.c_uint32)]

            s = SPS()
            if w.kernel32.GetSystemPowerStatus(ctypes.byref(s)) and s.pct != 255 and not s.flag & 128:
                return int(s.pct), s.ac == 1
        except Exception:
            pass
        return None, None

    def disk_path(self):
        return (os.environ.get("SystemDrive") or "C:") + "\\"

    def uptime(self):
        try:
            ctypes, w = _windll()
            w.kernel32.GetTickCount64.restype = ctypes.c_uint64
            return int(w.kernel32.GetTickCount64() // 1000)
        except Exception:
            return None

    def load(self):
        return None

    def procs(self, limit=8):
        """Top programs by memory (tasklist doesn't report CPU; the UI shows memory for these)."""
        out = run(["tasklist", "/fo", "csv", "/nh"], timeout=8)
        info = self._meminfo() if out else None
        total = info[0] if info else 0
        agg = {}
        for row in csv.reader(io.StringIO(out)):
            if len(row) < 5:
                continue
            digits = "".join(ch for ch in row[4] if ch.isdigit())
            if not digits:
                continue
            name = row[0][:-4] if row[0].lower().endswith(".exe") else row[0]
            agg[name] = agg.get(name, 0) + int(digits) * 1024
        top = sorted(agg.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        return [{"name": n, "cpu": None, "mem": round(b / total * 100, 1) if total else 0.0} for n, b in top]

    def local_name(self, hostname):
        return hostname

    def keep_awake(self):
        try:
            ctypes, w = _windll()
            w.kernel32.SetThreadExecutionState(ctypes.c_uint32(0x80000001))  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        except Exception:
            pass

    def starter_apps(self):
        return [
            ("Terminal", "terminal", "wt", None, "Dev"),
            ("VS Code", "code", "Code.exe", None, "Dev"),
            ("Task Manager", "activity", "taskmgr", None, "Dev"),
            ("Files", "folder", "explorer", None, "Apps"),
            ("Notes", "note", "notepad", "#f5c542", "Apps"),
            ("Mail", "mail", "mailto:", None, "Apps"),
            ("Calendar", "calendar", "outlookcal:", None, "Apps"),
            ("Calculator", "calc", "calc", None, "Apps"),
            ("Browser", "globe", "msedge", None, "Apps"),
            ("Spotify", "music", "spotify:", "#1db954", "Apps"),
            ("Settings", "gear", "ms-settings:", None, "Apps"),
        ]

    def tools(self):
        from .base import which
        return [(t, bool(which(t))) for t in ("tasklist", "rundll32", "wscript")]
