#!/usr/bin/env bash
# Install the extension into the LIVE user session.
# Live change: only at the FINAL GATE in T-016. Run backup.sh first.
# Usage: install.sh --live --confirm
#   Without --confirm it only prints what it would do and exits 1.
#   It never enables the extension; uninstall with rollback.sh.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
uuid='ubuntu-glass@Luma'

live=0
confirm=0
for arg in "$@"; do
    case "$arg" in
        --live) live=1 ;;
        --confirm) confirm=1 ;;
        *) echo "unknown argument: $arg" >&2; exit 2 ;;
    esac
done

dest="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"
if [[ "$live" -ne 1 || "$confirm" -ne 1 ]]; then
    echo "Would build the zip and run: gnome-extensions install --force <zip>"
    echo "Target: $dest"
    echo "Nothing changed. Re-run with --live --confirm to install."
    exit 1
fi

zip="$(bash "$root/src/scripts/build.sh" | tail -n1)"
gnome-extensions install --force "$zip"
echo "Installed to $dest."
echo "On Wayland, log out and back in, then (after asking) gnome-extensions enable $uuid"
