# Configuration

Stored in `~/Library/Application Support/DeskPanel/deskpanel.json` (macOS), `%APPDATA%\\DeskPanel\\deskpanel.json` (Windows) or `~/.config/deskpanel/deskpanel.json` (Linux). Override the folder with `DESKPANEL_HOME`. Edit via the local editor or by hand; changes load within seconds.

```json
{
  "version": 2,
  "shortcuts": [
    {"label": "GitHub", "type": "url", "url": "https://github.com", "browser": "", "icon": "GH", "group": "Dev", "color": "#8b949e"},
    {"label": "Notes", "type": "app", "app": "Notes", "icon": "note"},
    {"label": "Screenshot", "type": "sys", "sys": "screenshot"},
    {"label": "Lock", "type": "sys", "sys": "lock", "confirm": true}
  ],
  "world": [["London", "Europe/London"]],
  "settings": {"theme": "dark", "accent": "#7aa2ff", "browser": "", "clock_24h": false,
               "idle_home_s": 60, "focus_min": 25, "short_min": 5, "long_min": 15}
}
```

- `type`:
  - `app`: open an application. macOS: the app name (`Notes`). Windows: an exe, protocol or alias (`notepad`, `Code.exe`, `ms-settings:`). Linux: a command or a generic name (`terminal`, `files`, `firefox`).
  - `url`: open a website in the default browser, or in the key's / settings' `browser`.
  - `cmd`: run one command, no shell (`screencapture -ic`, `playerctl next`, `C:\\tools\\thing.exe /x`).
  - `sys`: portable system action: `mute`, `volup`, `voldown`, `lock`, `screen_off`, `sleep`, `screenshot`. DeskPanel picks the right command for your OS.
  - `osa`: AppleScript (macOS only).
- `icon`: built-in name (see the editor), 1-3 letters, or an emoji.
- `confirm`: the phone asks for a second tap.
- `theme`: `dark`, `amoled`, `light`.
