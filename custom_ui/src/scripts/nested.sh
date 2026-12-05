#!/usr/bin/env bash
# Run a nested GNOME Shell (window inside the live desktop) with ISOLATED
# config/data/cache/state under .nested/, so nothing here changes the live
# session's settings or extension folder. Pre-approved by the user (tasks/README.md).
# Usage: nested.sh [--test]   env: NESTED_SIZE=1600x900 (default)
# Close the nested window to stop. Log: .nested/shell-<time>.log
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
uuid='ubuntu-glass@Luma'
nested="$root/.nested"

case "${1:-}" in
    '') test_probe='' ;;
    --test) test_probe='glass-probe@Luma' ;;
    *) echo 'usage: nested.sh [--test]' >&2; exit 2 ;;
esac

mkdir -p "$nested"/{config,data,cache,state}
# Explicit test mode only: the Eval helper is outside the production extension.
if [[ -n "$test_probe" ]]; then
    probe_dir="$nested/data/gnome-shell/extensions/$test_probe"
    mkdir -p "$probe_dir"
    cp "$root/src/tests/nested-probe/"{extension.js,metadata.json} "$probe_dir/"
fi
export XDG_CONFIG_HOME="$nested/config"
export XDG_DATA_HOME="$nested/data"
export XDG_CACHE_HOME="$nested/cache"
export XDG_STATE_HOME="$nested/state"
export MUTTER_DEBUG_DUMMY_MODE_SPECS="${NESTED_SIZE:-1600x900}"

zip="$(bash "$root/src/scripts/build.sh" | tail -n1)"
gnome-extensions install --force "$zip"     # goes to $XDG_DATA_HOME (isolated)

log="$nested/shell-$(date +%Y%m%d-%H%M%S).log"
echo "nested log: $log"

# Inside a private D-Bus session: seed the isolated dconf, then start the shell.
# $1 = .nested dir, $2 = uuid
# shellcheck disable=SC2016  # the inner script is single-quoted on purpose
dbus-run-session -- bash -c '
    set -euo pipefail
    printf "%s\n" "$DBUS_SESSION_BUS_ADDRESS" > "$1/bus"
    gsettings set org.gnome.desktop.interface color-scheme "prefer-dark"
    gsettings set org.gnome.shell disable-user-extensions false
    # Reset only the isolated test session: prior lifecycle runs disable our UUID.
    gsettings set org.gnome.shell disabled-extensions "[]"
    if [[ -n "$3" ]]; then
        gsettings set org.gnome.shell enabled-extensions "[\"$2\",\"$3\"]"
    else
        gsettings set org.gnome.shell enabled-extensions "[\"$2\"]"
    fi
    exec gnome-shell --nested --wayland --mode=ubuntu --wayland-display=glass-nested
' _ "$nested" "$uuid" "$test_probe" 2>&1 | tee "$log"
rm -f "$nested/bus"
