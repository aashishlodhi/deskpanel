#!/usr/bin/env bash
# DeskPanel installer for macOS and Linux:
# Run this script from a reviewed DeskPanel checkout; it does not download code.
set -euo pipefail
say() { printf '\n==> %s\n' "$*"; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
DEST="${DESKPANEL_DIR:-$HOME/.deskpanel-src}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "$(uname)" in
  Darwin) ;;
  Linux) say "Linux detected: needs systemd for start-at-login; playerctl, pactl/wpctl and xdg-utils enable more keys." ;;
  *) echo "Unsupported system. On Windows run setup.ps1 in PowerShell."; exit 1 ;;
esac
command -v python3 >/dev/null || { echo "python3 not found. Install Python 3.9+ and run again."; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' || { echo "Python 3.9+ is required."; exit 1; }
[[ -f "$SCRIPT_DIR/deskpanel/__main__.py" ]] || fail "Run setup.sh from a reviewed DeskPanel checkout; remote self-installation is disabled."
[[ -n "$DEST" ]] || fail "DESKPANEL_DIR must not be empty."
[[ ! -L "$DEST" ]] || fail "Refusing to install through a symbolic-link destination: $DEST"
[[ ! -e "$DEST" || -d "$DEST" ]] || fail "The destination exists and is not a directory: $DEST"
if [[ -d "$DEST" && -n "$(ls -A "$DEST")" && ! -f "$DEST/deskpanel/__main__.py" ]]; then
  fail "The destination is not an existing DeskPanel installation; choose an empty directory with DESKPANEL_DIR."
fi
[[ ! -L "$DEST/deskpanel" ]] || fail "Refusing to install through a symbolic-link package directory: $DEST/deskpanel"

mkdir -p "$DEST" || fail "Could not create the installation directory: $DEST"
cp -R "$SCRIPT_DIR/deskpanel" "$DEST/" || fail "Could not copy DeskPanel into $DEST."

cd "$DEST"
say "Installing the login item (starts automatically, no terminal window needed)"
python3 -m deskpanel --install || fail "Login-item installation failed. Run python3 -m deskpanel --doctor for diagnostics."
say "DeskPanel setup completed. Run python3 -m deskpanel --url to view access details."
if [[ -z "${DESKPANEL_TLS_CERT:-}" || -z "${DESKPANEL_TLS_KEY:-}" ]]; then
  say "LAN phone access is disabled until a trusted TLS certificate and key are configured."
fi
