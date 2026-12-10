# Troubleshooting

Start with `python3 -m deskpanel --doctor`; it checks Python, settings, the login item, the port and your network address.

| Symptom | Fix |
|---|---|
| Phone shows "offline" / page won't load | Confirm TLS is configured with a certificate trusted by the phone, that its SAN covers the chosen LAN address, and that both devices are on the same Wi-Fi. Some guest or office networks isolate devices. Check the firewall allows incoming connections for Python on a private network. |
| `--host` refuses to start without TLS | Non-loopback HTTP is disabled. Provide both `--tls-cert` and `--tls-key`, or bind to `127.0.0.1` for local-only access. |
| Phone reports a certificate warning | Install/configure a certificate trusted by the phone and ensure its SAN matches the address; do not bypass the warning. |
| "Forbidden" page | The address must include `?k=...`. Run `--url` to see it. After `--new-key` the old address stops working. |
| "Too many wrong keys" | Wait one minute; fix the address. |
| Port already in use | DeskPanel may already run at login. Use `--url`, or `--port 8081`. |
| A key does nothing | Check the log `~/Library/Logs/DeskPanel.log`. macOS may be waiting for a permission: System Settings → Privacy & Security → Automation / Accessibility. |
| Lock key fails | Needs Accessibility permission for Python (and `caffeinate` is not involved). |
| Links open in the wrong browser | Editor → Settings → *Open links in*, or per key. |
| Screen still sleeps | The sun button requires browser Wake Lock API support and permission. Android: enable *Stay awake*. iOS: Auto-Lock → Never. Fullscreen via Add to Home screen helps. |
| Install fails in Documents/Desktop | The installer copies the program into `~/Library/Application Support/DeskPanel/app` so launchd can run it; re-run `--install`. |
| Music shows nothing | Only Spotify and Music are supported; the app must be running. First use may ask for Automation permission. |
| Edit file by hand broke it | DeskPanel never overwrites a broken file; fix the JSON, or `--reset-config` (keeps `.bak`). |

## By operating system

**macOS**: a key does nothing → check `~/Library/Logs/DeskPanel.log`, then System Settings → Privacy & Security → Automation / Accessibility (Lock needs Accessibility for Python).

**Windows**
- Phone can't connect: allow Python on **Private networks** in the Windows Defender Firewall prompt (or Settings → Firewall → Allow an app).
- No window appears at login: that is intended. Log: `%APPDATA%\DeskPanel\deskpanel.log`. Stop it with `python -m deskpanel --stop`.
- Processes list is sorted by memory (Windows doesn't report per-process CPU without extra tools).
- "Now playing" isn't shown, but the play/pause/next/previous buttons send media keys to whatever player is active.
- Sleep may hibernate if hibernation is enabled in your power settings.

**Linux**
- Keys need helper programs: `xdg-open` (links), `playerctl` (music), `wpctl`/`pactl`/`amixer` (volume), `loginctl` (lock), `xset` (screen off, X11 only), `gnome-screenshot`/`spectacle`/`flameshot` (screenshot). `--doctor` lists what is missing.
- Start-at-login uses `systemd --user`. Logs: `journalctl --user -u deskpanel -f`. Windows/Apps must be opened from a graphical session, so install while logged in on the desktop.
- On Wayland, "Screen Off" via `xset` may not work.
