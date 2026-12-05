#!/usr/bin/env bash
# Nested shell only (start it first: nested.sh --test). Opens two GNOME Terminal windows in the
# nested shell, switches focus between them, and fails if either window's size changes.
# Regression check for: Terminal windows shrinking on every focus change.
# Usage: terminal-size-check.sh [switches]   (default 8)
#
# Safety: the nested shell's D-Bus can auto-start gnome-terminal-server through the user's
# systemd, on the REAL display. So this script starts its own server on the nested display,
# and opens windows only after checking that the org.gnome.Terminal name belongs to it.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ctl="$root/src/scripts/nested-ctl.sh"
switches="${1:-8}"

ev() {
    "$ctl" gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.gnome.Shell.Eval "$1" | sed -n "s/^(true, '\(.*\)')$/\1/p"
}

name_owner_pid() {
    "$ctl" gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
        --method org.freedesktop.DBus.GetConnectionUnixProcessID org.gnome.Terminal 2>/dev/null |
        sed -n 's/^(uint32 \([0-9]*\),)$/\1/p'
}

# Stop nested-environment servers that ended up on another display (never the user's own).
# Stop any earlier server of the nested environment (identified by its isolated config dir).
for pid in $(pgrep -f '^/usr/libexec/gnome-terminal-server' || true); do
    if tr '\0' '\n' < "/proc/$pid/environ" 2>/dev/null | grep -q '^XDG_CONFIG_HOME=.*/\.nested/config$'; then
        kill "$pid"
    fi
done
for _ in $(seq 1 20); do
    [[ -z "$(name_owner_pid)" ]] && break
    sleep 0.25
done

"$ctl" env GDK_BACKEND=wayland WAYLAND_DISPLAY=glass-nested /usr/libexec/gnome-terminal-server &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true' EXIT

for _ in $(seq 1 40); do
    [[ "$(name_owner_pid)" == "$server_pid" ]] && break
    sleep 0.25
done
if [[ "$(name_owner_pid)" != "$server_pid" ]]; then
    echo 'FAIL  org.gnome.Terminal is not owned by our nested server; not opening windows' >&2
    exit 1
fi

wins='global.get_window_actors().map(a => a.meta_window).filter(w => (w.get_gtk_application_id() || "") === "org.gnome.Terminal").sort((a, b) => a.get_stable_sequence() - b.get_stable_sequence())'
sizes="JSON.stringify($wins.map(w => { const r = w.get_frame_rect(); return [r.width, r.height]; }))"

for _ in 1 2; do
    [[ "$(name_owner_pid)" == "$server_pid" ]] || { echo 'FAIL  server changed' >&2; exit 1; }
    "$ctl" gnome-terminal >/dev/null 2>&1
done
for _ in $(seq 1 20); do
    [[ "$(ev "$wins.length")" == 2 ]] && break
    sleep 0.5
done
[[ "$(ev "$wins.length")" == 2 ]] || { echo 'FAIL  Terminal windows did not appear' >&2; exit 1; }
sleep 1

start="$(ev "$sizes")"
echo "start     $start"
status=0
for i in $(seq 1 "$switches"); do
    ev "${wins}[$(( i % 2 ))].activate(global.get_current_time())" >/dev/null
    sleep 0.7
    now="$(ev "$sizes")"
    echo "switch $i  $now"
    [[ "$now" == "$start" ]] || status=1
done

if [[ $status -eq 0 ]]; then
    echo "PASS  window sizes unchanged after $switches focus switches"
else
    echo "FAIL  window sizes changed on focus switch"
fi
exit "$status"
