# Changelog

## Unreleased
- Require TLS for non-loopback server access; default HTTP access is loopback-only.
- Make installers operate only on a reviewed local checkout instead of fetching mutable source.
- Remove the undocumented video asset and its screen-awake fallback.

## 1.0.1
- **Cross-platform:** macOS, Windows and Linux backends (`deskpanel/osal`), `setup.sh` / `setup.ps1`, start-at-login on all three, new portable `sys` shortcut type, `--stop`, per-OS starter keys.
- Packaged as an installable tool: `setup.sh`, `deskpanel` command, `--install` login item.
- New UI: icon rail, status bar, sparkline panels, grouped shortcut tiles, themes (dark / amoled / light) and accent colour.
- Starter shortcuts: GitHub, LeetCode, LinkedIn, X, Substack, Claude, ChatGPT, Notes and more. `--add-url` for your own.
- Pomodoro chime, brand-neutral icon set, demo GIF and screenshots.
- Local-only editor, config validation and migration, brute-force throttle, `--demo` and `--doctor`.
