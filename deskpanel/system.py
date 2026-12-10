"""Live computer stats (collected by the OS backend); --demo uses synthetic data."""
import collections
import math
import random
import socket
import threading
import time

from . import osal
from .osal.base import run  # noqa: F401  (re-exported for callers)

HISTORY = 60  # samples kept for the sparklines (3 s apart = 3 minutes)



class State:
    """Thread-safe latest stats plus short history."""

    def __init__(self):
        self.lock = threading.Lock()
        self.data = {"cpu": None, "ram": None, "ram_used_gb": None, "ram_total_gb": None,
                     "disk": None, "disk_free_gb": None, "battery": None, "charging": None,
                     "procs": [], "music": None, "uptime_s": None, "load": None,
                     "host": socket.gethostname().split(".")[0], "cfgv": 1}
        self.hist = {"cpu": collections.deque(maxlen=HISTORY), "ram": collections.deque(maxlen=HISTORY)}

    def update(self, **kw):
        with self.lock:
            self.data.update(kw)
            for k in ("cpu", "ram"):
                if kw.get(k) is not None:
                    self.hist[k].append(kw[k])

    def snapshot(self):
        with self.lock:
            d = dict(self.data)
            d["hist"] = {k: list(v) for k, v in self.hist.items()}
            return d

    def music_app(self):
        with self.lock:
            return (self.data.get("music") or {}).get("app")


# --------------------------------------------------------------------------
# Readers (the per-OS work lives in deskpanel.osal)
# --------------------------------------------------------------------------
class Readers:
    def __init__(self, backend=None):
        self.b = backend or osal.backend()

    def cpu(self):
        return self.b.cpu()

    def ram(self):
        """-> (percent, used_gb, total_gb)"""
        return self.b.ram()

    def battery(self):
        """-> (percent, plugged_in)"""
        return self.b.battery()

    def disk(self):
        return self.b.disk()

    def procs(self, limit=8):
        return self.b.procs(limit)

    def uptime(self):
        return self.b.uptime()

    def load(self):
        return self.b.load()

    def music(self):
        return self.b.music()


# --------------------------------------------------------------------------
# Demo data (for screenshots, tests and trying DeskPanel without touching your Mac)
# --------------------------------------------------------------------------
def demo_values(t):
    cpu = max(3.0, min(97.0, 30 + 20 * math.sin(t / 9.0) + 11 * math.sin(t / 3.1 + 1) + 4 * math.sin(t * 1.7)))
    ram = 58 + 5 * math.sin(t / 37.0) + 1.2 * math.sin(t / 5.0)
    return round(cpu, 1), round(ram, 1)


DEMO_PROCS = [("Google Chrome", 1.0, 9.2), ("Xcode", 0.55, 6.1), ("Slack", 0.3, 2.4), ("Code Helper", 0.22, 3.0),
              ("WindowServer", 0.18, 0.8), ("Spotify", 0.1, 1.2), ("Terminal", 0.06, 0.4), ("Finder", 0.03, 0.5)]


class Sampler(threading.Thread):
    """Samples stats every few seconds, and picks up hand-edits of the config file."""

    def __init__(self, state, store=None, interval=3.0, demo=False):
        super().__init__(daemon=True)
        self.state, self.store, self.interval, self.demo = state, store, interval, demo
        self.readers = Readers()
        self._t0 = time.time()
        if demo:  # pre-fill the sparklines
            for i in range(HISTORY, 0, -1):
                cpu, ram = demo_values(-i * interval)
                self.state.update(cpu=cpu, ram=ram)
            self.tick()

    def tick(self):
        if self.demo:
            self._tick_demo()
        else:
            self._tick_real()
        if self.store is not None:
            self.store.reload_if_changed()
            self.state.update(cfgv=self.store.version)

    def _tick_real(self):
        r = self.readers
        cpu = r.cpu()
        ram, used, total = r.ram()
        bat, charging = r.battery()
        disk, free = r.disk()
        self.state.update(cpu=cpu, ram=ram, ram_used_gb=used, ram_total_gb=total, battery=bat, charging=charging,
                          procs=r.procs(), music=r.music(), disk=disk, disk_free_gb=free,
                          uptime_s=r.uptime(), load=r.load())

    def _tick_demo(self):
        t = time.time() - self._t0
        cpu, ram = demo_values(t)
        procs = [{"name": n, "cpu": round(cpu * w * random.uniform(.9, 1.1), 1), "mem": m} for n, w, m in DEMO_PROCS]
        self.state.update(cpu=cpu, ram=ram, ram_used_gb=round(ram / 100 * 16, 1), ram_total_gb=16.0,
                          battery=82, charging=False, disk=47.0, disk_free_gb=254.0, procs=procs,
                          music={"app": "Spotify", "state": "playing", "title": "Low Tide Static", "artist": "Night Shift"},
                          uptime_s=3 * 86400 + 4 * 3600 + 11 * 60, load=[1.42, 1.18, 0.97])

    def run(self):
        while True:
            try:
                self.tick()
            except Exception as e:  # keep sampling no matter what
                print("sampler error:", e)
            time.sleep(self.interval)
