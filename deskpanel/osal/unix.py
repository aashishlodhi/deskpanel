"""Helpers shared by macOS and Linux."""
from .base import run


def ps_top(cmd, limit=8):
    """Top processes by CPU from `ps ... pcpu,pmem,comm`, summed by program name."""
    agg = {}
    for line in run(cmd).splitlines()[1:]:
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        try:
            cpu, mem = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        a = agg.setdefault(parts[2].strip(), [0.0, 0.0])
        a[0] += cpu
        a[1] += mem
    top = sorted(agg.items(), key=lambda kv: kv[1][0], reverse=True)[:limit]
    return [{"name": n, "cpu": round(v[0], 1), "mem": round(v[1], 1)} for n, v in top]
