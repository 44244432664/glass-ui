#!/usr/bin/env bash
# Build Glass Tweaks as an AppImage for Ubuntu (x86_64).
#   packaging/build-appimage.sh [--runtime /path/to/runtime-x86_64]
# Bundles: the GTK app, the Glass UI extension + scripts, the cursor converter
# (cursor/scripts) and its Python libraries (win2xcur, Wand, NumPy) from .venv.
# Uses the system GTK 4 / libadwaita / PyGObject / gjs / ImageMagick (stock on Ubuntu 24.04).
# Needs: mksquashfs, and an AppImage type-2 runtime (--runtime, or appimagetool on PATH).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$here/dist"; appdir="$out/GlassTweaks.AppDir"; app="$appdir/opt/glass-tweaks"
runtime=""
[[ "${1:-}" == "--runtime" ]] && runtime="${2:?runtime path}"

rm -rf "$appdir"; mkdir -p "$app" "$appdir/usr/share/applications"
cp_clean() { rsync -a --exclude='__pycache__' --exclude='*.pyc' --exclude='node_modules' "$@"; }

cp_clean "$here/app/" "$app/app/"
mkdir -p "$app/custom_ui" "$app/cursor"
cp_clean "$here/custom_ui/src" "$app/custom_ui/"
cp_clean "$here/cursor/scripts" "$app/cursor/"
rm -f "$app/cursor/scripts/prompts".*

# Vendored converter libraries (the shared .venv minus dev tooling).
sp="$(echo "$here"/.venv/lib/python3.*/site-packages)"
mkdir -p "$app/vendor"
for p in win2xcur win2xcur-0.2.1.dist-info wand Wand-0.6.13.dist-info numpy numpy-1.26.4.dist-info numpy.libs; do
    cp_clean "$sp/$p" "$app/vendor/"
done
cp "$here/README.md" "$app/"
mkdir -p "$app/licenses"; cp "$here/LICENSE" "$app/licenses/LICENSE"; cp -r "$here"/licenses/* "$app/licenses/"

cat > "$appdir/AppRun" <<'RUN'
#!/usr/bin/env bash
here="$(dirname "$(readlink -f "$0")")"
app="$here/opt/glass-tweaks"
export GLASS_TWEAKS_BUNDLED=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$app/app:$app/vendor${PYTHONPATH:+:$PYTHONPATH}"
if ! /usr/bin/python3 -c 'import gi; gi.require_version("Adw","1")' 2>/dev/null; then
    msg="Glass Tweaks needs GTK 4 / libadwaita for Python:  sudo apt install python3-gi gir1.2-adw-1"
    echo "$msg" >&2; command -v notify-send >/dev/null && notify-send "Glass Tweaks" "$msg"; exit 1
fi
exec /usr/bin/python3 -m glass_tweaks "$@"
RUN
chmod +x "$appdir/AppRun"

cat > "$appdir/glass-tweaks.desktop" <<'D'
[Desktop Entry]
Type=Application
Name=Glass Tweaks
Comment=Glass UI look and cursor themes
Exec=AppRun
Icon=glass-tweaks
Categories=Settings;DesktopSettings;GTK;
Keywords=glass;theme;cursor;pointer;dock;panel;tweaks;
StartupNotify=true
D
cp "$appdir/glass-tweaks.desktop" "$appdir/usr/share/applications/"
desktop-file-validate "$appdir/glass-tweaks.desktop"

# Icon: simple generated glass tile.
convert -size 256x256 gradient:'#5b8def'-'#8f5bef' \( -size 256x256 xc:none -fill 'rgba(255,255,255,0.28)' \
    -draw 'roundrectangle 40,40 216,216 36,36' \) -composite \
    \( -size 256x256 xc:black -fill white -draw 'roundrectangle 0,0 255,255 56,56' \) -alpha off -compose CopyOpacity -composite \
    "$appdir/glass-tweaks.png"
ln -sf glass-tweaks.png "$appdir/.DirIcon"

version="$(grep -oP 'VERSION = "\K[^"]+' "$here/app/glass_tweaks/main.py")"
target="$out/Glass_Tweaks-$version-x86_64.AppImage"
if command -v appimagetool >/dev/null; then
    ARCH=x86_64 appimagetool "$appdir" "$target"
elif [[ -n "$runtime" ]]; then
    mksquashfs "$appdir" "$out/.fs.squashfs" -root-owned -noappend -comp zstd -quiet
    cat "$runtime" "$out/.fs.squashfs" > "$target"; rm "$out/.fs.squashfs"; chmod +x "$target"
else
    echo "AppDir ready: $appdir  (no runtime/appimagetool: pass --runtime to make the .AppImage)"; exit 0
fi
echo "Built $target"
