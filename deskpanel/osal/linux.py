"""Linux backend: /proc and /sys for stats; xdg-open, playerctl, wpctl/pactl/amixer, loginctl, systemd."""
import glob
import os

from .base import Backend, Op, fail, run, which
from .unix import ps_top

# Generic app names (the starter keys use these) -> programs to try, first one installed wins.
APP_ALIASES = {
    "terminal": ["x-terminal-emulator", "gnome-terminal", "konsole", "xfce4-terminal", "kitty", "alacritty", "xterm"],
    "files": ["nautilus", "dolphin", "thunar", "nemo", "pcmanfm", "caja"],
    "text editor": ["gnome-text-editor", "gedit", "kate", "mousepad", "xed", "pluma"],
    "calculator": ["gnome-calculator", "kcalc", "galculator", "mate-calc", "xfce4-calculator"],
    "calendar": ["gnome-calendar", "korganizer", "evolution"],
    "mail": ["thunderbird", "evolution", "geary", "kmail"],
    "system monitor": ["gnome-system-monitor", "plasma-systemmonitor", "ksysguard", "xfce4-taskmanager", "htop"],
    "settings": ["gnome-control-center", "systemsettings", "systemsettings5", "xfce4-settings-manager", "cinnamon-settings"],
    "browser": ["xdg-open", "sensible-browser", "firefox", "chromium", "google-chrome"],
    "vs code": ["code", "codium"],
    "visual studio code": ["code", "codium"],
}
BROWSERS = {"chrome": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"],
            "google chrome": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"],
            "firefox": ["firefox"], "brave": ["brave-browser", "brave"], "edge": ["microsoft-edge", "microsoft-edge-stable"]}
PLAYERCTL = {"playpause": "play-pause", "next": "next", "prev": "previous"}
VOLUME = {
    "mute": [["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
             ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], ["amixer", "-q", "set", "Master", "toggle"]],
    "volup": [["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%+"],
              ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"], ["amixer", "-q", "set", "Master", "5%+"]],
    "voldown": [["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
                ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"], ["amixer", "-q", "set", "Master", "5%-"]],
}
OTHER = {
    "lock": [["loginctl", "lock-session"], ["xdg-screensaver", "lock"], ["gnome-screensaver-command", "-l"]],
    "screen_off": [["xset", "dpms", "force", "off"]],
    "sleep": [["systemctl", "suspend"]],
    "screenshot": [["gnome-screenshot", "-a", "-c"], ["spectacle", "-b", "-r", "-c"], ["flameshot", "gui"],
                   ["xfce4-screenshooter", "-r", "-c"]],
}


def first_available(options):
    for argv in options:
        if which(argv[0]):
            return argv
    return None


class Linux(Backend):
    name = "linux"
    title = "Linux"
    now_playing = True  # via playerctl, when installed
    sleep_label = "Sleep"
    awake_note = "While DeskPanel runs the computer will not go idle-sleep (it asks systemd to inhibit sleep)."

    def _resolve(self, name):
        key = name.strip().lower()
        for cand in APP_ALIASES.get(key) or [key, key.replace(" ", "-")]:
            path = which(cand)
            if path:
                return [path]
        if which("gtk-launch"):
            return ["gtk-launch", key.replace(" ", "-")]
        return None

    def app_op(self, name):
        argv = self._resolve(name)
        if argv is None:
            return fail("'%s' not found. Use its command name (e.g. firefox) in the editor." % name)
        return Op(argv, detach=True)

    def url_op(self, url, browser=""):
        if browser:
            for cand in BROWSERS.get(browser.strip().lower(), [browser.strip().lower()]):
                path = which(cand)
                if path:
                    return Op([path, url], detach=True)
            return fail("browser '%s' not found" % browser)
        if which("xdg-open"):
            return Op(["xdg-open", url], detach=True)
        return fail("xdg-open not found; install xdg-utils or set a browser in settings")

    def sys_op(self, action):
        options = VOLUME.get(action) or OTHER.get(action)
        if not options:
            return None
        argv = first_available(options)
        if argv is None:
            return fail("needs one of: " + ", ".join(sorted({o[0] for o in options})))
        return Op(argv)

    def media_op(self, action, player=None):
        verb = PLAYERCTL.get(action)
        return Op(["playerctl", verb]) if verb else None

    # --- stats -----------------------------------------------------------
    _cpu_prev = None

    def cpu(self):
        try:
            with open("/proc/stat") as f:
                parts = [int(x) for x in f.readline().split()[1:]]
            idle, total = parts[3] + parts[4], sum(parts)
            prev, self._cpu_prev = self._cpu_prev, (idle, total)
            if prev and total > prev[1]:
                return round(100 * (1 - (idle - prev[0]) / (total - prev[1])), 1)
        except (OSError, ValueError, IndexError):
            pass
        return None

    def ram(self):
        try:
            info = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    k, v = line.split(":", 1)
                    info[k] = int(v.split()[0]) * 1024
            total, avail = info["MemTotal"], info["MemAvailable"]
            return round((total - avail) / total * 100, 1), round((total - avail) / 1e9, 1), round(total / 1e9, 1)
        except (OSError, KeyError, ValueError):
            return None, None, None

    def battery(self):
        for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
            try:
                with open(d + "/capacity") as f:
                    cap = int(f.read())
                with open(d + "/status") as f:
                    st = f.read().strip().lower()
                return cap, st != "discharging"
            except (OSError, ValueError):
                continue
        return None, None

    def procs(self, limit=8):
        return ps_top(["ps", "-Aeo", "pcpu,pmem,comm", "--sort=-pcpu"], limit)

    def uptime(self):
        try:
            with open("/proc/uptime") as f:
                return int(float(f.read().split()[0]))
        except (OSError, ValueError, IndexError):
            return None

    def music(self):
        if not which("playerctl"):
            return None
        out = run(["playerctl", "metadata", "--format", "{{playerName}}|{{status}}|{{title}}|{{artist}}"], timeout=3)
        parts = out.strip().split("|", 3)
        if len(parts) != 4 or parts[1] not in ("Playing", "Paused") or not parts[2]:
            return None
        return {"app": parts[0].title(), "state": parts[1].lower(), "title": parts[2], "artist": parts[3]}

    def local_name(self, hostname):
        return hostname + ".local"

    def starter_apps(self):
        return [
            ("Terminal", "terminal", "terminal", None, "Dev"),
            ("VS Code", "code", "vs code", None, "Dev"),
            ("System Monitor", "activity", "system monitor", None, "Dev"),
            ("Files", "folder", "files", None, "Apps"),
            ("Notes", "note", "text editor", "#f5c542", "Apps"),
            ("Mail", "mail", "mail", None, "Apps"),
            ("Calendar", "calendar", "calendar", None, "Apps"),
            ("Calculator", "calc", "calculator", None, "Apps"),
            ("Browser", "globe", "browser", None, "Apps"),
            ("Spotify", "music", "spotify", "#1db954", "Apps"),
            ("Settings", "gear", "settings", None, "Apps"),
        ]

    def tools(self):
        names = ("xdg-open", "playerctl", "wpctl", "pactl", "loginctl", "systemctl", "xset", "gnome-screenshot")
        return [(t, bool(which(t))) for t in names]


def session_env():
    """Variables a background service needs to open windows on the desktop."""
    keys = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
            "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE")
    return {k: os.environ[k] for k in keys if os.environ.get(k)}
