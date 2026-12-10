# Architecture

```
phone (HTTPS, ?k=secret) ──▶ deskpanel.server ──▶ actions ──▶ osal backend ──▶ subprocess / OS API (no shell)
                                        │
                      state ◀── system.Sampler thread (via the osal backend)
                      config ◀─ config.ConfigStore (JSON, hot-reload by mtime)
```

The server uses HTTP on loopback by default. A non-loopback bind is rejected unless a TLS certificate and private key are configured.

| Module | Role |
|---|---|
| `cli.py` | argument parsing and commands |
| `server.py` | `ThreadingHTTPServer`; TLS, routing, auth, throttle, static whitelist, local-only editor |
| `actions.py` | turn a shortcut into an argv list and run it; rate limit; demo mode runs nothing |
| `config.py` | schema, validation (`clean_config`), migration, atomic save with `.bak`, starter keys |
| `system.py` | sampler thread + history for sparklines; delegates reading to the OS backend |
| `osal/` | **the only place that knows about operating systems**: `mac.py`, `linux.py`, `windows.py` backends (stats, app/url launching, system actions, media keys, starter keys) |
| `service.py` | start-at-login: launchd (macOS), systemd --user (Linux), Startup-folder launcher (Windows) |
| `icons.py` | generates the PNG app icons and web manifest |
| `web/` | static UI: `index.html`, `panel.css/js`, `editor.*`, `icons.js`, `sw.js` |

Design rules: standard library only; no build step; the phone never sends a command, only an id; everything validated on the way in; the UI polls `/api/stats` every 2 s and reloads `/api/config` when its version changes.

To add a page: add a `<section>` in `index.html`, an entry in `PAGES` in `panel.js`, and styles in `panel.css`.
To add a shortcut type: extend `_clean_shortcut` (validation) and `build_cmd` (argv), then add tests.

To add or improve an OS: implement the methods on the backend in `osal/` (everything returns `Op` objects or plain values, so it can be unit-tested on any machine by mocking `which`/`run`), and add tests in `tests/test_more.py`.
