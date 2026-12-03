#!/usr/bin/env bash
# Read-only environment report. Usage: inspect-environment.sh [--raw DIR]
# Without --raw it writes no files. With --raw it also dumps long lists into DIR.
set -euo pipefail

raw=''
if [[ "${1:-}" == '--raw' ]]; then raw="${2:?--raw needs a directory}"; mkdir -p "$raw"; fi

try() { "$@" 2>/dev/null || echo 'not available'; }
dump() { # dump <name> <command...>
    local name="$1"; shift
    if [[ -n "$raw" ]]; then "$@" > "$raw/$name.txt" 2>&1 || true; fi
}

echo '== OS =='
try head -3 /etc/os-release
uname -r

echo '== Shell =='
try gnome-shell --version
printf 'session=%s desktop=%s\n' "${XDG_SESSION_TYPE:-?}" "${XDG_CURRENT_DESKTOP:-?}"

echo '== Extensions =='
try gnome-extensions list --enabled
extension_infos() { local u; for u in $(gnome-extensions list); do gnome-extensions info "$u"; echo; done; }
dump extensions extension_infos

echo '== GPU =='
lspci -nnk 2>/dev/null | grep -A3 -Ei 'VGA|3D|Display' || echo 'not available'
grep -m1 'model name' /proc/cpuinfo || true

echo '== Displays =='
for s in /sys/class/drm/card*-*/status; do [[ -r "$s" ]] && echo "$s $(cat "$s")"; done
dump displays gdbus call --session --dest org.gnome.Mutter.DisplayConfig \
    --object-path /org/gnome/Mutter/DisplayConfig --method org.gnome.Mutter.DisplayConfig.GetCurrentState
for f in /sys/class/drm/card*/gt_act_freq_mhz; do [[ -r "$f" ]] && echo "gpu_freq_mhz=$(cat "$f")"; done

echo '== Settings =='
for k in enable-animations color-scheme gtk-theme text-scaling-factor; do
    printf '%s=' "$k"; try gsettings get org.gnome.desktop.interface "$k"
done
printf 'button-layout='; try gsettings get org.gnome.desktop.wm.preferences button-layout
printf 'experimental-features='; try gsettings get org.gnome.mutter experimental-features
for pair in org.gnome.desktop.wm.keybindings:keys-wm org.gnome.shell.keybindings:keys-shell \
    org.gnome.mutter.keybindings:keys-mutter org.gnome.mutter.wayland.keybindings:keys-mutter-wayland \
    org.gnome.settings-daemon.plugins.media-keys:keys-media \
    org.gnome.shell.extensions.dash-to-dock:dash-to-dock \
    org.gnome.shell.extensions.tiling-assistant:tiling-assistant; do
    dump "${pair##*:}" gsettings list-recursively "${pair%%:*}"
done

echo '== Tools =='
for t in gjs glib-compile-schemas gnome-extensions shellcheck eslint node npm git sysprof intel_gpu_top pidstat; do
    printf '%s: ' "$t"; command -v "$t" || echo missing
done
