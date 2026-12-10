"""Configuration: file locations, validation, migration and the live ConfigStore.

Everything that can come from disk or from the editor goes through `clean_config`,
so the rest of the program only ever sees validated data.
"""
import copy
import json
import os
import re
import secrets
import sys
import threading

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
except Exception:  # pragma: no cover
    ZoneInfo = None

from . import osal
from .osal.base import SYS_ACTIONS

CONFIG_VERSION = 2
THEMES = ("dark", "amoled", "light")

ID_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
URL_RE = re.compile(r"^https?://[^\s]+$", re.I)
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
TARGET_FIELD = {"app": "app", "url": "url", "cmd": "cmd", "osa": "osa", "sys": "sys"}


# --------------------------------------------------------------------------
# Locations
# --------------------------------------------------------------------------
def data_dir():
    """Where settings and the secret key live. Override with DESKPANEL_HOME."""
    env = os.environ.get("DESKPANEL_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/DeskPanel")
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "DeskPanel")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "deskpanel")


def config_path():
    return os.path.join(data_dir(), "deskpanel.json")


def key_path():
    return os.path.join(data_dir(), "deskpanel.key")


def ensure_dir(path):
    os.makedirs(path, mode=0o700, exist_ok=True)


# --------------------------------------------------------------------------
# Secret key (saved, so the phone address never changes)
# --------------------------------------------------------------------------
def _write_private(path, text):
    ensure_dir(os.path.dirname(path))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_key(path, create=True):
    """Read the saved key, or create one (12 hex chars = 48 bits)."""
    try:
        with open(path, encoding="utf-8") as f:
            k = f.read().strip()
        if KEY_RE.match(k):
            return k
    except OSError:
        pass
    if not create:
        return None
    k = secrets.token_hex(6)
    _write_private(path, k + "\n")
    return k


def new_key(path):
    k = secrets.token_hex(6)
    _write_private(path, k + "\n")
    return k


# --------------------------------------------------------------------------
# Defaults
# --------------------------------------------------------------------------
def _k(label, icon, typ, target, group, **extra):
    d = {"label": label, "icon": icon, "type": typ, "group": group, TARGET_FIELD[typ]: target}
    d.update(extra)
    return d


def starter_shortcuts(backend=None):
    """First-run keys. Website and system keys are the same everywhere; app keys come from the OS backend."""
    b = backend or osal.backend()
    mac = b.name == "mac"
    apps = {a[0]: a for a in b.starter_apps()}

    def app(label):
        _, icon, target, color, group = apps[label]
        return _k(label, icon, "app", target, group, **({"color": color} if color else {}))

    safari = {"browser": "Safari"} if mac else {}
    keys = [
        # Dev
        app("Terminal"), app("VS Code"),
        _k("GitHub", "GH", "url", "https://github.com", "Dev", color="#8b949e"),
        _k("LeetCode", "LC", "url", "https://leetcode.com", "Dev", color="#ffa116"),
        app([app_name for app_name in apps if app_name in ("Activity Monitor", "System Monitor", "Task Manager")][0]),
        # AI
        _k("Claude", "spark", "url", "https://claude.ai", "AI", color="#d97757", **safari),
        _k("ChatGPT", "chat", "url", "https://chatgpt.com", "AI", color="#10a37f", **safari),
        # Social
        _k("LinkedIn", "in", "url", "https://www.linkedin.com", "Social", color="#4c9be8"),
        _k("X", "X", "url", "https://x.com", "Social", color="#9aa4af"),
        _k("Substack", "S", "url", "https://substack.com", "Social", color="#ff6719"),
        # Apps
        app([app_name for app_name in apps if app_name in ("Finder", "Files")][0]),
        app("Notes"), app("Mail"), app("Calendar"), app("Calculator"), app("Browser"), app("Spotify"), app("Settings"),
        # System
        _k("Screenshot", "camera", "sys", "screenshot", "System"),
        _k("Mute", "volume-off", "sys", "mute", "System"),
        _k("Volume +", "volume-up", "sys", "volup", "System"),
        _k("Volume -", "volume-down", "sys", "voldown", "System"),
        _k("Screen Off", "display", "sys", "screen_off", "System"),
        _k("Lock", "lock", "sys", "lock", "System", confirm=True),
        _k(b.sleep_label, "moon", "sys", "sleep", "System", confirm=True),
    ]
    return keys


STARTER_SHORTCUTS = starter_shortcuts()

DEFAULT_WORLD = [["Kolkata", "Asia/Kolkata"], ["Dubai", "Asia/Dubai"], ["London", "Europe/London"],
                 ["New York", "America/New_York"], ["Tokyo", "Asia/Tokyo"], ["Sydney", "Australia/Sydney"]]

DEFAULT_SETTINGS = {
    "theme": "dark", "accent": "#7aa2ff", "browser": "", "clock_24h": True,
    "idle_home_s": 60, "focus_min": 25, "short_min": 5, "long_min": 15,
}


def default_config():
    return {"version": CONFIG_VERSION, "shortcuts": copy.deepcopy(STARTER_SHORTCUTS),
            "world": copy.deepcopy(DEFAULT_WORLD), "settings": dict(DEFAULT_SETTINGS)}


# Emoji icons used by the v1 defaults; upgraded to the new icon set during migration.
_OLD_EMOJI = {"terminal": "⌨️", "finder": "📁", "vs code": "🧩", "browser": "🌐", "notes": "📝",
              "claude": "🤖", "chatgpt": "💬", "spotify": "🎵", "mail": "✉️", "calendar": "📅",
              "calculator": "🧮", "settings": "⚙️", "activity monitor": "📈", "screenshot": "📸",
              "mute": "🔇", "volume +": "🔊", "volume -": "🔉", "screen off": "🌙", "lock": "🔒",
              "sleep mac": "😴"}


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:24]
    return s or "key"


def _int(v, lo, hi, name):
    if isinstance(v, bool):
        raise ValueError("%s must be a number" % name)
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ValueError("%s must be a number" % name)
    if not lo <= n <= hi:
        raise ValueError("%s must be between %d and %d" % (name, lo, hi))
    return n


def _clean_shortcut(r):
    if not isinstance(r, dict):
        raise ValueError("bad row")
    label = str(r.get("label", "")).strip()[:30]
    if not label:
        raise ValueError("label is empty")
    typ = r.get("type")
    sc = {"label": label,
          "icon": str(r.get("icon", "")).strip()[:16] or "dot",
          "group": str(r.get("group") or "").strip()[:20],
          "type": typ,
          "confirm": bool(r.get("confirm"))}
    color = str(r.get("color") or "").strip()
    if color:
        if not COLOR_RE.match(color):
            raise ValueError("color must look like #aabbcc")
        sc["color"] = color
    if typ == "app":
        a = str(r.get("app", "")).strip()
        if not a or len(a) > 80 or a.startswith("-"):
            raise ValueError("app name is empty, too long, or starts with '-'")
        sc["app"] = a
    elif typ == "url":
        u = str(r.get("url", "")).strip()
        if len(u) > 500 or not URL_RE.match(u):
            raise ValueError("website must start with http:// or https://")
        b = str(r.get("browser", "") or "").strip()
        if len(b) > 60 or b.startswith("-"):
            raise ValueError("browser name is too long or starts with '-'")
        sc["url"], sc["browser"] = u, b
    elif typ == "cmd":
        c = str(r.get("cmd", "")).strip()
        try:
            argv = osal.split_cmd(c)
        except ValueError:
            argv = []
        if not argv or len(c) > 500 or argv[0].startswith("-"):
            raise ValueError("command is empty, malformed or too long")
        sc["cmd"] = c
    elif typ == "osa":
        s = str(r.get("osa", "")).strip()
        if not s or len(s) > 2000:
            raise ValueError("AppleScript is empty or too long")
        sc["osa"] = s
    elif typ == "sys":
        a = str(r.get("sys", "")).strip()
        if a not in SYS_ACTIONS:
            raise ValueError("sys action must be one of: " + ", ".join(SYS_ACTIONS))
        sc["sys"] = a
    else:
        raise ValueError("type must be app, url, cmd, osa or sys")
    return sc


def _clean_settings(raw):
    d = DEFAULT_SETTINGS
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    theme = str(raw.get("theme", d["theme"]))
    if theme not in THEMES:
        raise ValueError("theme must be one of: " + ", ".join(THEMES))
    out["theme"] = theme
    accent = str(raw.get("accent", d["accent"]))
    if not COLOR_RE.match(accent):
        raise ValueError("accent color must look like #aabbcc")
    out["accent"] = accent
    browser = str(raw.get("browser", d["browser"]) or "").strip()
    if len(browser) > 60 or browser.startswith("-"):
        raise ValueError("default browser name is too long or starts with '-'")
    out["browser"] = browser
    out["clock_24h"] = bool(raw.get("clock_24h", d["clock_24h"]))
    out["idle_home_s"] = _int(raw.get("idle_home_s", d["idle_home_s"]), 0, 3600, "Return-to-Home seconds")
    out["focus_min"] = _int(raw.get("focus_min", d["focus_min"]), 1, 180, "Focus minutes")
    out["short_min"] = _int(raw.get("short_min", d["short_min"]), 1, 60, "Short break minutes")
    out["long_min"] = _int(raw.get("long_min", d["long_min"]), 1, 90, "Long break minutes")
    return out


def clean_config(raw):
    """Validate and normalise a config. Returns (config, errors); use it only if errors is empty."""
    errs = []
    if not isinstance(raw, dict):
        return None, ["config must be an object"]
    items = raw.get("shortcuts")
    if not isinstance(items, list) or len(items) > 80:
        return None, ["shortcuts must be a list of at most 80 keys"]

    shortcuts, seen = [], set()
    for n, r in enumerate(items, 1):
        label = str(r.get("label", "")).strip()[:30] if isinstance(r, dict) else ""
        try:
            sc = _clean_shortcut(r)
            rid = str(r.get("id", ""))
            if not ID_RE.match(rid) or rid in seen:
                base, i = _slug(sc["label"]), 1
                rid = base
                while rid in seen:
                    i += 1
                    rid = "%s-%d" % (base, i)
            seen.add(rid)
            sc["id"] = rid
            shortcuts.append(sc)
        except ValueError as e:
            errs.append("Key %d%s: %s" % (n, " (%s)" % label if label else "", e))

    world = []
    w_raw = raw.get("world", [])
    if not isinstance(w_raw, list) or len(w_raw) > 12:
        errs.append("world clocks: at most 12 entries")
    else:
        for n, pair in enumerate(w_raw, 1):
            try:
                name, tz = str(pair[0]).strip()[:24], str(pair[1]).strip()
                if not name or not tz:
                    raise ValueError("needs a name and a time zone")
                if ZoneInfo is not None:
                    try:
                        ZoneInfo(tz)
                    except Exception:
                        raise ValueError("unknown time zone '%s' (example: Asia/Kolkata)" % tz)
                world.append([name, tz])
            except (IndexError, TypeError, ValueError) as e:
                errs.append("World clock %d: %s" % (n, e))

    settings = None
    try:
        settings = _clean_settings(raw.get("settings", {}))
    except ValueError as e:
        errs.append(str(e))

    if errs:
        return None, errs
    return {"version": CONFIG_VERSION, "shortcuts": shortcuts, "world": world, "settings": settings}, []


def migrate(raw):
    """Upgrade an older config (v1: single-file DeskPanel). Returns (raw, changed)."""
    if not isinstance(raw, dict) or raw.get("version", 1) >= CONFIG_VERSION:
        return raw, False
    starters = {s["label"].lower(): s for s in STARTER_SHORTCUTS}
    items = raw.get("shortcuts")
    if isinstance(items, list):
        have = set()
        for r in items:
            if not isinstance(r, dict):
                continue
            lab = str(r.get("label", "")).strip().lower()
            have.add(lab)
            if not r.get("group"):
                r["group"] = starters[lab]["group"] if lab in starters else "Custom"
            if lab in starters and r.get("icon") == _OLD_EMOJI.get(lab):
                r["icon"] = starters[lab]["icon"]
        for s in STARTER_SHORTCUTS:
            if s["label"].lower() not in have:
                items.append(copy.deepcopy(s))
    raw["version"] = CONFIG_VERSION
    return raw, True


# --------------------------------------------------------------------------
# Live store
# --------------------------------------------------------------------------
class ConfigStore:
    """Holds the validated config, writes it atomically and notices edits made by hand."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.config = None
        self.version = 0
        self._mtime = None

    def _stat(self):
        try:
            return os.stat(self.path).st_mtime_ns
        except OSError:
            return None

    def _write(self, cfg):
        ensure_dir(os.path.dirname(self.path))
        if os.path.exists(self.path):  # one step of undo
            try:
                with open(self.path, "rb") as src, open(self.path + ".bak", "wb") as dst:
                    dst.write(src.read())
            except OSError:
                pass
        tmp = self.path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        self._mtime = self._stat()

    def load(self, log=print):
        """Load from disk. A missing file is created from the defaults. A broken file is never
        overwritten: the defaults are used in memory and the problem is reported."""
        raw, existed = None, os.path.exists(self.path)
        if existed:
            try:
                with open(self.path, encoding="utf-8") as f:
                    raw = json.load(f)
            except Exception as e:
                log("! Could not read %s: %s. Using defaults (file left untouched)." % (self.path, e))
        changed = False
        if raw is not None:
            raw, changed = migrate(raw)
        cfg, errs = clean_config(raw if raw is not None else default_config())
        write = False
        if errs:
            log("! Problems in %s:" % self.path)
            for e in errs:
                log("   - " + e)
            log("  Using defaults (file left untouched).")
            cfg, _ = clean_config(default_config())
        elif not existed or changed:
            write = True
        with self.lock:
            self.config = cfg
            self.version += 1
        if write:
            try:
                self._write(cfg)
            except OSError as e:
                log("! Could not write %s: %s" % (self.path, e))
        self._mtime = self._stat()

    def save(self, cfg):
        with self.lock:
            self._write(cfg)
            self.config = cfg
            self.version += 1

    def reload_if_changed(self, log=print):
        """Pick up edits made to the file by hand (or by --add-url). Invalid edits are ignored."""
        m = self._stat()
        if m == self._mtime:
            return False
        self._mtime = m
        if m is None:
            return False
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
        except Exception as e:
            log("! %s changed but cannot be read (%s). Keeping the previous settings." % (self.path, e))
            return False
        raw, _ = migrate(raw)
        cfg, errs = clean_config(raw)
        if errs:
            log("! %s changed but has problems; keeping the previous settings:" % self.path)
            for e in errs:
                log("   - " + e)
            return False
        with self.lock:
            self.config = cfg
            self.version += 1
        return True

    def add_shortcut(self, entry):
        """Append one shortcut (validated). Raises ValueError with a readable message."""
        with self.lock:
            cfg = copy.deepcopy(self.config)
            cfg["shortcuts"].append(entry)
            new, errs = clean_config(cfg)
            if errs:
                raise ValueError("; ".join(errs))
            self.save(new)
            return new["shortcuts"][-1]

    def reset(self):
        self.save(clean_config(default_config())[0])
