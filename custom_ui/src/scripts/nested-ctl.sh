#!/usr/bin/env bash
# Run a command inside the running nested shell's environment (its D-Bus + isolated dirs).
# Usage:
#   nested-ctl.sh set KEY VALUE        # our settings, e.g. set module-dock false
#   nested-ctl.sh get KEY
#   nested-ctl.sh <any command...>     # e.g. gnome-extensions disable ubuntu-glass@Luma
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
nested="$root/.nested"
uuid='ubuntu-glass@Luma'
[[ -f "$nested/bus" ]] || { echo "nested shell is not running (no $nested/bus)" >&2; exit 1; }

export DBUS_SESSION_BUS_ADDRESS; DBUS_SESSION_BUS_ADDRESS="$(cat "$nested/bus")"
export XDG_CONFIG_HOME="$nested/config" XDG_DATA_HOME="$nested/data"
export XDG_CACHE_HOME="$nested/cache" XDG_STATE_HOME="$nested/state"
export WAYLAND_DISPLAY=glass-nested
schemadir="$XDG_DATA_HOME/gnome-shell/extensions/$uuid/schemas"
schema='org.gnome.shell.extensions.ubuntu-glass'

case "${1:-}" in
    set) gsettings --schemadir "$schemadir" set "$schema" "$2" "$3" ;;
    get) gsettings --schemadir "$schemadir" get "$schema" "$2" ;;
    '') echo "usage: nested-ctl.sh set|get|<command>" >&2; exit 2 ;;
    *) exec "$@" ;;
esac
