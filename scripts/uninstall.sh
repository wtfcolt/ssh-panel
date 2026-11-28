#!/bin/sh
# Remove ssh-panel's program files. Keeps your machines, settings and history unless
# you pass --all.
set -eu
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
rm -rf "$DATA/ssh-panel/venv" "$DATA/ssh-panel/source"
rm -f "$HOME/.local/bin/ssh-panel" "$HOME/.local/bin/ssh-panel-update"
rm -f "$DATA/applications/ssh-panel.desktop" "$DATA/icons/hicolor/scalable/apps/ssh-panel.svg"
if [ "${1:-}" = "--all" ]; then
    rm -rf "$DATA/ssh-panel" "$CONFIG/ssh-panel"
    echo "ssh-panel removed, including machines, settings and history."
else
    echo "ssh-panel removed. Kept: $CONFIG/ssh-panel (machines, settings) and $DATA/ssh-panel (history)."
fi
