#!/usr/bin/env bash
# Add (or with --remove, delete) a "Glass Tweaks" entry in your app grid.
# Writes only ~/.local/share/applications/dev.glasstweaks.GlassTweaks.desktop
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
file="$apps/dev.glasstweaks.GlassTweaks.desktop"
if [[ "${1:-}" == "--remove" ]]; then
    rm -f "$file"
    echo "Removed $file"
    exit 0
fi
mkdir -p "$apps"
cat > "$file" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Glass Tweaks
Comment=Glass UI look and cursor themes
Exec="$here/glass-tweaks"
Icon=preferences-desktop-appearance
Categories=Settings;DesktopSettings;GTK;
Keywords=glass;theme;cursor;pointer;dock;panel;tweaks;
StartupNotify=true
DBusActivatable=false
DESKTOP
echo "Added $file"
