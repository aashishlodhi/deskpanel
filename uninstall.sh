#!/usr/bin/env bash
# Remove DeskPanel completely (macOS and Linux). Asks before deleting your settings.
set -u
SRC="${DESKPANEL_DIR:-$HOME/.deskpanel-src}"
case "$(uname)" in
  Darwin) DATA="$HOME/Library/Application Support/DeskPanel"; LOG="$HOME/Library/Logs/DeskPanel.log" ;;
  *) DATA="${XDG_CONFIG_HOME:-$HOME/.config}/deskpanel"; LOG="" ;;
esac
if [ -d "$SRC" ]; then (cd "$SRC" && python3 -m deskpanel --uninstall) || true; else python3 -m deskpanel --uninstall 2>/dev/null || true; fi
rm -rf "$SRC"
[ -n "$LOG" ] && rm -f "$LOG"
read -r -p "Also delete your settings and secret key in '$DATA'? [y/N] " a
case "$a" in y|Y) rm -rf "$DATA"; echo "Deleted.";; *) echo "Kept.";; esac
echo "DeskPanel removed."
