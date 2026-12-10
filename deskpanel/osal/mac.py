"""macOS backend: open -a, osascript, pmset, launchd."""
import re
import subprocess

from .base import Backend, Op, run

OSA_MUTE = "set volume output muted (not (output muted of (get volume settings)))"
OSA_VOLUP = "set volume output volume (((output volume of (get volume settings)) + 10) as integer)"
OSA_VOLDOWN = "set volume output volume (((output volume of (get volume settings)) - 10) as integer)"
# Needs Accessibility permission for Python (System Settings > Privacy & Security).
OSA_LOCK = 'tell application "System Events" to keystroke "q" using {control down, command down}'
MUSIC_VERBS = {"playpause": "playpause", "next": "next track", "prev": "previous track"}


class Mac(Backend):
    name = "mac"
    title = "macOS"
    now_playing = True
    sleep_label = "Sleep Mac"
    awake_note = "While your Mac is on power it will not go to sleep (the screen can still turn off)."

    def app_op(self, name):
        return Op(["open", "-a", name])

    def url_op(self, url, browser=""):
        return Op(["open", "-a", browser, url]) if browser else Op(["open", url])

    def osa_op(self, script):
        return Op(["osascript", "-e", script])

    def sys_op(self, action):
        osa = {"mute": OSA_MUTE, "volup": OSA_VOLUP, "voldown": OSA_VOLDOWN, "lock": OSA_LOCK}
        if action in osa:
            return self.osa_op(osa[action])
        argv = {"screen_off": ["pmset", "displaysleepnow"], "sleep": ["pmset", "sleepnow"],
                "screenshot": ["screencapture", "-ic"]}.get(action)
        return Op(argv) if argv else None

    def media_op(self, action, player=None):
        verb = MUSIC_VERBS.get(action)
        if not verb or player not in ("Spotify", "Music"):
            return None
        return Op(["osascript", "-e", 'tell application "%s" to %s' % (player, verb)])

    # --- stats -----------------------------------------------------------
    def cpu(self):
        m = re.search(r"([\d.]+)% idle", run(["top", "-l", "1", "-n", "0"], timeout=8))
        return round(100 - float(m.group(1)), 1) if m else None

    def ram(self):
        out = run(["vm_stat"])
        total = run(["sysctl", "-n", "hw.memsize"]).strip()
        ps = re.search(r"page size of (\d+) bytes", out)
        if not (out and total.isdigit() and ps):
            return None, None, None
        page = int(ps.group(1))

        def pages(name):
            m = re.search(name + r":\s+(\d+)", out)
            return int(m.group(1)) if m else 0

        used = (pages("Pages active") + pages("Pages wired down") + pages("Pages occupied by compressor")) * page
        total = int(total)
        return round(used / total * 100, 1), round(used / 1e9, 1), round(total / 1e9, 1)

    def battery(self):
        m = re.search(r"(\d+)%;\s*([a-z ]+);", run(["pmset", "-g", "batt"]))
        if m:
            return int(m.group(1)), m.group(2).strip() != "discharging"
        return None, None

    def procs(self, limit=8):
        from .unix import ps_top
        return ps_top(["ps", "-Aceo", "pcpu,pmem,comm", "-r"], limit)

    def uptime(self):
        import time
        m = re.search(r"sec\s*=\s*(\d+)", run(["sysctl", "-n", "kern.boottime"]))
        return int(time.time() - int(m.group(1))) if m else None

    def music(self):
        for app in ("Spotify", "Music"):
            try:
                if subprocess.run(["pgrep", "-x", app], capture_output=True, timeout=3).returncode != 0:
                    continue
            except Exception:
                continue
            script = ('tell application "%s"\n'
                      'if player state is playing or player state is paused then\n'
                      'return "%s|" & (player state as string) & "|" & (name of current track) & "|" & (artist of current track)\n'
                      'end if\nend tell\nreturn ""' % (app, app))
            parts = run(["osascript", "-e", script], timeout=4).strip().split("|", 3)
            if len(parts) == 4:
                return {"app": parts[0], "state": parts[1], "title": parts[2], "artist": parts[3]}
        return None

    def local_name(self, hostname):
        return (run(["scutil", "--get", "LocalHostName"]).strip() or hostname) + ".local"

    def starter_apps(self):
        return [
            ("Terminal", "terminal", "Terminal", None, "Dev"),
            ("VS Code", "code", "Visual Studio Code", None, "Dev"),
            ("Activity Monitor", "activity", "Activity Monitor", None, "Dev"),
            ("Finder", "folder", "Finder", None, "Apps"),
            ("Notes", "note", "Notes", "#f5c542", "Apps"),
            ("Mail", "mail", "Mail", None, "Apps"),
            ("Calendar", "calendar", "Calendar", None, "Apps"),
            ("Calculator", "calc", "Calculator", None, "Apps"),
            ("Browser", "globe", "Google Chrome", None, "Apps"),
            ("Spotify", "music", "Spotify", "#1db954", "Apps"),
            ("Settings", "gear", "System Settings", None, "Apps"),
        ]

    def tools(self):
        from .base import which
        return [(t, bool(which(t))) for t in ("open", "osascript", "pmset", "launchctl", "caffeinate")]
