"""The installable-web-app bits: a generated app icon and the manifest."""
import json
import math
import struct
import zlib
from urllib.parse import quote

_cache = {}


def _png(w, h, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def make_icon(size):
    """A ring and a dot on near-black, full-bleed so it also works as a maskable icon."""
    if size in _cache:
        return _cache[size]
    bg, fg = (10, 11, 13), (122, 162, 255)
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            u, v = (x + .5) / size - .5, (y + .5) / size - .5
            r = math.hypot(u, v)
            cov = max(0.0, min(1.0, 0.5 - (abs(r - 0.27) - 0.035) * size))      # ring
            cov = max(cov, max(0.0, min(1.0, 0.5 - (r - 0.1) * size)))           # centre dot
            row += bytes(int(bg[i] + (fg[i] - bg[i]) * cov) for i in range(3))
        rows.append(bytes(row))
    _cache[size] = _png(size, size, rows)
    return _cache[size]


def manifest_json(key):
    k = quote(key, safe="")
    return json.dumps({
        "name": "DeskPanel", "short_name": "DeskPanel",
        "start_url": "/?k=" + k, "scope": "/",
        "display": "fullscreen", "display_override": ["fullscreen", "standalone"], "orientation": "any",
        "background_color": "#0a0b0d", "theme_color": "#0a0b0d",
        "icons": [{"src": "/icon-192.png?k=" + k, "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
                  {"src": "/icon-512.png?k=" + k, "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    })
