#!/usr/bin/env bash
# Add Ray Music Player to your app menu.
#   ./install_linux.sh               app menu entry + icon
#   ./install_linux.sh --autostart   ... and start Ray when you log in
#   ./install_linux.sh --uninstall   remove both (your settings stay in ~/.config/ray-music-player)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor/scalable/apps"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
DESKTOP="$APPS/ray-music-player.desktop"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "$DESKTOP" "$ICONS/ray-music-player.svg" "$AUTOSTART/ray-music-player.desktop"
    echo "Ray Music Player removed from the app menu and autostart."
    exit 0
fi

missing=()
command -v python3 >/dev/null || missing+=("python3")
python3 -c 'import PyQt6.QtWidgets, numpy' 2>/dev/null || missing+=("PyQt6 + numpy (python3-pyqt6 python3-numpy)")
command -v pw-record >/dev/null || command -v parec >/dev/null || missing+=("pw-record (pipewire-bin / pipewire-utils)")
command -v pactl >/dev/null || missing+=("pactl (pulseaudio-utils)")
command -v playerctl >/dev/null || missing+=("playerctl")
if ((${#missing[@]})); then
    echo "Heads-up, these are missing (see README > Install > Linux):"
    printf '  - %s\n' "${missing[@]}"
fi

mkdir -p "$APPS" "$ICONS"
cp "$DIR/assets/ray.svg" "$ICONS/ray-music-player.svg"
cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Ray Music Player
Comment=Live waveform that tells music from talk and silence
Exec=python3 "$DIR/ray.py"
Icon=ray-music-player
Terminal=false
Categories=AudioVideo;Audio;
StartupNotify=false
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
echo "Installed: look for \"Ray Music Player\" in your app menu."

if [[ "${1:-}" == "--autostart" ]]; then
    mkdir -p "$AUTOSTART"
    sed 's|ray.py"$|ray.py" --autostart|' "$DESKTOP" > "$AUTOSTART/ray-music-player.desktop"
    echo "Ray will also start when you log in (toggle it any time in Ray's settings)."
fi
