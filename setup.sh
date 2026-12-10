#!/usr/bin/env bash
# DeskPanel installer for macOS and Linux:
#   curl -fsSL https://raw.githubusercontent.com/aashishlodhi/deskpanel/main/setup.sh | bash
# (Windows: use setup.ps1)
set -euo pipefail
REPO="${DESKPANEL_REPO:-aashishlodhi/deskpanel}"
REF="${DESKPANEL_REF:-main}"
DEST="${DESKPANEL_DIR:-$HOME/.deskpanel-src}"

say() { printf '\n==> %s\n' "$*"; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
case "$(uname)" in
  Darwin) ;;
  Linux) say "Linux detected: needs systemd for start-at-login; playerctl, pactl/wpctl and xdg-utils enable more keys." ;;
  *) echo "Unsupported system. On Windows run setup.ps1 in PowerShell."; exit 1 ;;
esac
command -v python3 >/dev/null || { echo "python3 not found. Install Python 3.9+ and run again."; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' || { echo "Python 3.9+ is required."; exit 1; }
command -v curl >/dev/null || fail "curl is required to download DeskPanel."
command -v tar >/dev/null || fail "tar is required to unpack DeskPanel."
[[ "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || fail "DESKPANEL_REPO must be in owner/repository format."
[[ "$REF" =~ ^[A-Za-z0-9._/-]+$ ]] || fail "DESKPANEL_REF contains unsupported characters."
[[ -n "$DEST" ]] || fail "DESKPANEL_DIR must not be empty."
[[ ! -L "$DEST" ]] || fail "Refusing to install through a symbolic-link destination: $DEST"
[[ ! -e "$DEST" || -d "$DEST" ]] || fail "The destination exists and is not a directory: $DEST"
if [[ -d "$DEST" && -n "$(ls -A "$DEST")" && ! -f "$DEST/deskpanel/__main__.py" ]]; then
  fail "The destination is not an existing DeskPanel installation; choose an empty directory with DESKPANEL_DIR."
fi
[[ ! -L "$DEST/deskpanel" ]] || fail "Refusing to install through a symbolic-link package directory: $DEST/deskpanel"

say "Downloading $REPO@$REF"
tmp="$(mktemp -d)" || fail "Could not create a temporary download directory."
trap 'rm -rf "$tmp"' EXIT
archive="$tmp/source.tar.gz"
extract="$tmp/source"
mkdir "$extract"
curl -fsSL "https://github.com/$REPO/archive/refs/heads/$REF.tar.gz" -o "$archive" || fail "Download failed."
tar -xzf "$archive" -C "$extract" || fail "Could not unpack the downloaded source."
src="$(find "$extract" -mindepth 1 -maxdepth 1 -type d -print -quit)"
[[ -n "$src" && -f "$src/deskpanel/__main__.py" ]] || fail "The downloaded archive does not contain the DeskPanel package."
mkdir -p "$DEST" || fail "Could not create the installation directory: $DEST"
cp -R "$src/deskpanel" "$DEST/" || fail "Could not copy DeskPanel into $DEST."

cd "$DEST"
say "Installing the login item (starts automatically, no terminal window needed)"
python3 -m deskpanel --install || fail "Login-item installation failed. Run python3 -m deskpanel --doctor for diagnostics."
say "DeskPanel setup completed. Run python3 -m deskpanel --url to get the phone address."
