#!/bin/sh
# Install or update ssh-panel for the current user (PKG-01, RES-07). No root needed.
#
#   ./scripts/install.sh            install, or update after `git pull`
#   ./scripts/install.sh --update   git pull --ff-only first, then install
#
# Puts a virtual environment in ~/.local/share/ssh-panel/venv, the commands
# `ssh-panel` and `ssh-panel-update` in ~/.local/bin, and a menu entry with an icon.
# Your machines, settings and history are kept (they live in ~/.config/ssh-panel and
# ~/.local/share/ssh-panel/history.sqlite3).
set -eu

REPO=$(cd "$(dirname "$0")/.." && pwd)
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA/ssh-panel"
VENV="$APP_DIR/venv"
BIN="$HOME/.local/bin"
PYTHON="${PYTHON:-python3}"

say() { printf '\033[1m%s\033[0m\n' "$*"; }

if [ "${1:-}" = "--update" ]; then
    say "Updating the source in $REPO"
    git -C "$REPO" pull --ff-only
fi

"$PYTHON" - <<'PY' || { echo "ssh-panel needs Python 3.11 or newer." >&2; exit 1; }
import sys
sys.exit(0 if sys.version_info >= (3, 11) else 1)
PY
if ! "$PYTHON" -c "import venv, ensurepip" 2>/dev/null; then
    echo "Python's venv module is missing. Install it with:  sudo apt install python3-venv" >&2
    exit 1
fi
if command -v ldconfig >/dev/null 2>&1 && ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor.so.0; then
    echo "Note: Qt needs libxcb-cursor0 to open windows on X11:  sudo apt install libxcb-cursor0" >&2
fi

mkdir -p "$APP_DIR" "$BIN"
if [ ! -x "$VENV/bin/python" ]; then
    say "Creating $VENV"
    "$PYTHON" -m venv "$VENV"
fi
# No pip timeout on purpose: the Qt wheels are large and connections can be slow.
# pip only downloads Qt again when its pinned version changes.
say "Installing ssh-panel from $REPO (the first time downloads Qt, about 250 MB)"
"$VENV/bin/python" -m pip install --upgrade --quiet pip
"$VENV/bin/python" -m pip install --upgrade "$REPO"
printf '%s\n' "$REPO" > "$APP_DIR/source"

ln -sf "$VENV/bin/ssh-panel" "$BIN/ssh-panel"
cat > "$BIN/ssh-panel-update" <<UPD
#!/bin/sh
# Update ssh-panel from its git checkout ($REPO).
exec "$REPO/scripts/install.sh" --update "\$@"
UPD
chmod +x "$BIN/ssh-panel-update"

ICON_DIR="$DATA/icons/hicolor/scalable/apps"
APPS="$DATA/applications"
mkdir -p "$ICON_DIR" "$APPS"
cp "$REPO/packaging/ssh-panel.svg" "$ICON_DIR/ssh-panel.svg"
sed "s|@EXEC@|$VENV/bin/ssh-panel|" "$REPO/packaging/ssh-panel.desktop.in" > "$APPS/ssh-panel.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$APPS" || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true

VERSION=$("$VENV/bin/python" -c "import ssh_panel; print(ssh_panel.__version__)")
say "ssh-panel $VERSION installed."
echo "Start it from the menu (System Tools > ssh-panel) or run: ssh-panel"
echo "Update later with: ssh-panel-update"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Note: $BIN is not on your PATH; log out and back in, or use the menu." ;; esac
