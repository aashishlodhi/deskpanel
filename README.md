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
- **Keeps the phone awake** (Wake Lock, with a fallback), installable fullscreen web app
- **Starts at login** with no Terminal window; fixed address that never changes
- **Local editor** to customise everything, or edit one JSON file
- Safe by default: see [SECURITY.md](SECURITY.md)

## Install

**macOS or Linux**
```bash
curl -fsSL https://raw.githubusercontent.com/aashishlodhi/deskpanel/main/setup.sh | bash
```

**Windows** (PowerShell)
```powershell
irm https://raw.githubusercontent.com/aashishlodhi/deskpanel/main/setup.ps1 | iex
```

Both install a login item, so DeskPanel starts by itself and no terminal window stays open. Prefer to read the script first? [setup.sh](setup.sh) and [setup.ps1](setup.ps1) are short. Or install by hand:

```bash
git clone https://github.com/aashishlodhi/deskpanel && cd deskpanel
python3 -m deskpanel --demo      # look around with fake data (nothing is executed)
python3 -m deskpanel --install   # start at login
python3 -m deskpanel --no-keep-awake --install  #start at login with its sleep-prevention feature disabled
python3 -m deskpanel --url       # print the phone address
```
(on Windows use `python` or `py -3` instead of `python3`)

Requires Python 3.9+. macOS: `xcode-select --install`. Windows: python.org or the Microsoft Store. Windows will ask about the firewall the first time: allow **Private networks**.

On Windows, the PowerShell installer adds the `tzdata` package needed to validate IANA world-clock time zones. For a manual install, run `py -3 -m pip install .` from the project directory first; this installs `tzdata` automatically on Windows.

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
2. Type the address from `--url` into Chrome on the phone (it contains your private key and never changes).
3. Chrome menu → **Add to Home screen**. Open it from there for fullscreen.
4. Tap the sun icon to keep the screen on. On Android also enable *Developer options → Stay awake* while charging.

## Customise

Open the editor **on the computer**: `http://127.0.0.1:8080/edit?k=YOUR_KEY` (the address is printed by `--url`).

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
| `--port N` / `--host H` | change port / interface |

## Security in one paragraph

The phone sends only a shortcut id. Commands live on the computer and run without a shell. Every request needs the secret key; wrong guesses are throttled. The editor answers only on the computer itself. Traffic is plain HTTP on your local network, so use a network you trust and never expose the port to the internet. Full model: [SECURITY.md](SECURITY.md).

## Status and honesty

Developed and tested on Linux with an automated test suite (config validation, migration, auth, editor isolation, installers, CLI, and command construction plus output parsing for all three operating systems). The macOS and Windows code paths are covered by those tests and by CI on macOS and Windows runners, but the OS-specific behaviour (launchd, `open -a`, osascript, Windows API calls, Startup launcher, media keys) **has not been exercised by hand on real machines yet**. Treat 1.0 as beta on those systems and please open an issue with the output of `python3 -m deskpanel --doctor` if something misbehaves.

## Troubleshooting

Run `python3 -m deskpanel --doctor` first. The [troubleshooting guide](docs/TROUBLESHOOTING.md) covers common network, firewall, permissions, startup and platform-specific issues.

## Development and testing

Python 3.9+ and Node.js are needed for the full check. From a clone, install the development-only linter and the local package:

```bash
python3 -m pip install -e ".[dev]"
make check
```

`make check` runs Ruff, the unit tests, Python syntax compilation and JavaScript syntax checks. On Windows, run `py -3 -m pip install -e ".[dev]"`, `py -3 -m ruff check deskpanel tests`, `py -3 -m unittest discover -s tests -v`, and `node --check` on the files in `deskpanel/web/`. CI also verifies that the installed `deskpanel` command starts.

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
