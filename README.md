<p align="center"><img src="docs/logo.svg" width="84" alt="DeskPanel logo"></p>
<h1 align="center">DeskPanel</h1>
<p align="center"><b>Turn a spare phone into a desk panel for your Mac.</b><br>
Works with macOS, Windows and Linux.<br>
Live stats · one-tap shortcuts · music · focus timer · world clocks.<br>
No cloud. No account. No third-party runtime dependencies on macOS or Linux.</p>

<p align="center">
<a href="https://github.com/aashishlodhi/deskpanel/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/aashishlodhi/deskpanel/actions/workflows/ci.yml/badge.svg"></a>
<img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-blue">
<img alt="License MIT" src="https://img.shields.io/badge/license-MIT-green">
</p>

<p align="center"><img src="docs/demo.gif" alt="DeskPanel tour" width="720"></p>
<p align="center"><img src="docs/screenshots/portrait-home.png" alt="Portrait" width="200"> <img src="docs/screenshots/portrait-keys.png" alt="Portrait shortcuts" width="200"></p>

Works in landscape (side bar) and portrait (bottom bar).

## Overview

DeskPanel runs on your computer and serves a local web dashboard to a phone on the same Wi-Fi network. It uses Python's standard library for the server and system integrations, with a static HTML, CSS and JavaScript interface. macOS and Linux need no third-party runtime packages; Windows uses `tzdata` for IANA time-zone validation. See [the architecture notes](docs/ARCHITECTURE.md) for the module layout and design.

## Why

An old phone on your desk is a perfect second screen, but most dashboards need an app, an account, or a cloud service. DeskPanel is one small Python program on your computer plus a web page your phone opens over Wi-Fi. Add it to the home screen and it behaves like an app.

## Features

- **Home**: big clock, CPU / memory sparklines, battery, uptime, now playing
- **System** and **Processes**: CPU, memory, disk, battery, top processes
- **Shortcuts**: grouped keys that open apps, websites, run commands or AppleScript; optional "tap twice" confirmation for dangerous ones
- **Music**: play/pause/next/previous for Spotify and Music, volume and mute
- **Focus**: Pomodoro timer with a chime; **World**: clocks with offsets and day/night
- **Themes**: dark, AMOLED black, light, any accent colour
- **Keeps the phone awake** (browser Wake Lock API), installable fullscreen web app
- **Starts at login** with no Terminal window; access details are available with `--url`
- **Local editor** to customise everything, or edit one JSON file
- Safe by default: see [SECURITY.md](SECURITY.md)

## Install

The simplest install uses the included script from a local checkout. It does not install into system Python or run `pip`:

**macOS or Linux**
```bash
git clone https://github.com/aashishlodhi/deskpanel
cd deskpanel
python3 -m deskpanel --demo      # optional: preview with fake data
./setup.sh                       # copies DeskPanel and installs it at login
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/aashishlodhi/deskpanel
Set-Location deskpanel
.\setup.ps1                      # copies DeskPanel and installs it at login
py -3 -m deskpanel --demo --port 8081  # optional: preview with fake data
```

Requires Python 3.9+. macOS: `xcode-select --install`. Windows: python.org or the Microsoft Store. On Windows, allow Python through the firewall for **Private networks** when prompted.

The Windows installer also installs `tzdata`, which Python needs for IANA time-zone validation. The setup scripts require a local checkout and do not download or execute remote source code.

The setup scripts initially bind to this computer only. To connect a phone over your LAN, configure TLS as described below, then rerun the `--install` command with your certificate and key.

**Homebrew Python users:** avoid `python3 -m pip install .` against the system-managed interpreter. Homebrew marks it as externally managed (PEP 668), so pip correctly refuses to modify it. Use the setup script above, or install through a virtual environment as shown under [Development and testing](#development-and-testing). Do not use `--break-system-packages`.

### Secure phone access

DeskPanel serves HTTP on loopback by default. LAN access is disabled unless you configure TLS with a certificate and private key:

```bash
python3 -m deskpanel --tls-cert /path/to/fullchain.pem --tls-key /path/to/private-key.pem --install
python3 -m deskpanel --tls-cert /path/to/fullchain.pem --tls-key /path/to/private-key.pem --url
```

Use a certificate issued by a certificate authority trusted by the phone. Its subject alternative names must cover the computer's LAN IP and Bonjour name; include `localhost` and `127.0.0.1` if you want to open the editor locally in an HTTPS browser. Keep the private key readable only by your user. The TLS paths are stored in the login-item configuration. Without TLS, DeskPanel refuses non-loopback binds. Do not bypass certificate warnings on the phone.

## What works where

| | macOS | Windows | Linux |
|---|---|---|---|
| Phone UI, shortcuts editor, themes, focus timer, world clocks | yes | yes | yes |
| CPU, memory, disk, battery, uptime | yes | yes | yes |
| Top processes | by CPU | by memory | by CPU |
| Open apps and websites | yes | yes | yes (needs `xdg-open` for default browser) |
| Volume, mute | yes | yes (media keys) | yes (`wpctl`, `pactl` or `amixer`) |
| Lock, sleep, screen off, screenshot | yes | yes | yes (`loginctl`, `systemctl`, `xset`, a screenshot tool) |
| Play / pause / next / previous | Spotify, Music | any player (media keys) | any MPRIS player (`playerctl`) |
| "Now playing" title | yes | no | yes (`playerctl`) |
| Start at login | launchd | Startup folder | systemd `--user` |
| Stay awake while running | `caffeinate` | Windows API | `systemd-inhibit` |
| AppleScript keys (`osa`) | yes | no | no |

Run `python3 -m deskpanel --doctor` to see which helper programs your system is missing.
## Set up the phone

1. Put the phone on the same Wi-Fi as the computer.
2. With TLS configured, type an HTTPS address from `--url` into Chrome on the phone (it contains your private key and remains stable while the computer's network address is unchanged).
3. Chrome menu → **Add to Home screen**. Open it from there for fullscreen.
4. Tap the sun icon to request the browser Wake Lock API. On Android also enable *Developer options → Stay awake* while charging.

## Customise

Open the editor **on the computer** at the address printed by `--url` (HTTP for loopback-only mode, HTTPS when TLS is configured).

```bash
# add a website key from the command line
python3 -m deskpanel --add-url "My Blog" https://example.com --icon MB --group Social --color "#ff6719"
```

Open every link in one browser: editor → Settings → *Open links in* (`Safari`, `Chrome`, `Firefox`, `Edge`, …).
Settings are stored locally under the platform's standard application-data directory; set `DESKPANEL_HOME` to use another directory. Key types, icons and the file format: [docs/CONFIG.md](docs/CONFIG.md).

## Commands

| Command | What it does |
|---|---|
| `python3 -m deskpanel` | run in the foreground |
| `--demo` | fake data, nothing executed or saved |
| `--install` / `--uninstall` | run at login (`--no-keep-awake` lets the computer sleep) |
| `--stop` | stop a running DeskPanel |
| `--url` | print phone and editor addresses |
| `--new-key` | rotate the secret key |
| `--add-url LABEL URL` | add a website key |
| `--reset-config` | restore starter keys (keeps a `.bak`) |
| `--doctor` | diagnose your setup |
| `--port N` / `--host H` | change port / interface (non-loopback hosts require TLS) |
| `--tls-cert FILE` / `--tls-key FILE` | enable TLS for LAN access |

## Security in one paragraph

The phone sends only a shortcut id. Commands live on the computer and run without a shell. Protected dashboard/API routes require the secret key; wrong guesses are throttled. Non-loopback access requires TLS. The editor answers only on the computer itself. Full model: [SECURITY.md](SECURITY.md).

## Status and honesty

Developed and tested on Linux with an automated test suite (config validation, migration, auth, editor isolation, installers, CLI, and command construction plus output parsing for all three operating systems). The macOS and Windows code paths are covered by those tests and by CI on macOS and Windows runners, but the OS-specific behaviour (launchd, `open -a`, osascript, Windows API calls, Startup launcher, media keys) **has not been exercised by hand on real machines yet**. Treat 1.0 as beta on those systems and please open an issue with the output of `python3 -m deskpanel --doctor` if something misbehaves.

## Troubleshooting

Run `python3 -m deskpanel --doctor` first. The [troubleshooting guide](docs/TROUBLESHOOTING.md) covers common network, firewall, permissions, startup and platform-specific issues.

## Development and testing

Python 3.9+ and Node.js are needed for the full check. From a clone, install the development-only linter and the local package:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
make check
```

On Windows, create and activate a virtual environment before installing development tools:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

`make check` runs Ruff, the unit tests, Python syntax compilation and JavaScript syntax checks. On Windows, run `python -m ruff check deskpanel tests`, `python -m unittest discover -s tests -v`, and `node --check` on the files in `deskpanel/web/`. CI also verifies that the installed `deskpanel` command starts.

## Contributing

Small, focused pull requests and tests for behavior changes are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a PR. Report bugs and request features in [GitHub Issues](https://github.com/aashishlodhi/deskpanel/issues); use [GitHub Discussions](https://github.com/aashishlodhi/deskpanel/discussions) for questions and ideas. Please report security vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Architecture and other documentation

[Architecture](docs/ARCHITECTURE.md) · [Configuration](docs/CONFIG.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Changelog](CHANGELOG.md) · [Release guide](RELEASING.md)

## Uninstall

```bash
./uninstall.sh                 # macOS / Linux (asks before deleting settings)
```
```powershell
.\uninstall.ps1                # Windows
```
or `python3 -m deskpanel --uninstall` to remove only the login item.

## License

[MIT](LICENSE). Brand names (GitHub, LinkedIn, X, Substack, LeetCode, Claude, ChatGPT, Spotify, macOS, Windows, Linux) belong to their owners; DeskPanel only opens their public websites or apps.
