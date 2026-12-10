"""Pick the backend for this operating system. `backend()` is cached; tests can ask for a specific one."""
import sys

from .base import MEDIA_ACTIONS, SYS_ACTIONS, VOLUME_ACTIONS, Op, popen_kwargs, run, split_cmd, which  # noqa: F401

_cache = {}


def detect():
    if sys.platform == "darwin":
        return "mac"
    if sys.platform.startswith("win") or sys.platform == "cygwin":
        return "windows"
    return "linux"


def backend(name=None):
    name = name or detect()
    if name not in _cache:
        if name == "mac":
            from .mac import Mac as cls
        elif name == "windows":
            from .windows import Windows as cls
        else:
            from .linux import Linux as cls
        _cache[name] = cls()
    return _cache[name]
