#!/usr/bin/env bash
# Undo our extension install. Usage: rollback.sh [--dry-run] [BACKUP_DIR]
#   A: disable the extension          B: remove the installed copy (only if it is ours)
#   C: remove the generated-CSS cache D: with BACKUP_DIR, show per-subtree diffs and PRINT
#                                        the restore commands. This script never runs
#                                        dconf load or dconf reset itself.
set -euo pipefail

uuid='ubuntu-glass@Luma'
dry=0
backup_dir=''
for arg in "$@"; do
    case "$arg" in
        --dry-run) dry=1 ;;
        *) backup_dir="$arg" ;;
    esac
done

run() {
    echo "+ $*"
    if [[ "$dry" -eq 0 ]]; then "$@"; fi
}

# A: disable
if gnome-extensions info "$uuid" >/dev/null 2>&1; then
    run gnome-extensions disable "$uuid"
else
    echo "extension $uuid is not known to the shell; nothing to disable"
fi

# B: remove installed copy, only if its metadata says it is ours
ext_dir="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"
if [[ -d "$ext_dir" ]]; then
    if grep -q "\"uuid\": *\"$uuid\"" "$ext_dir/metadata.json" 2>/dev/null; then
        run rm -rf "$ext_dir"
    else
        echo "WARNING: $ext_dir does not look like our extension; NOT deleting it" >&2
    fi
else
    echo "no installed copy at $ext_dir"
fi

# C: cache
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/ubuntu-glass"
if [[ -d "$cache_dir" ]]; then
    run rm -rf "$cache_dir"
else
    echo "no cache directory at $cache_dir"
fi

# D: settings (review only)
if [[ -n "$backup_dir" ]]; then
    if [[ ! -f "$backup_dir/subtrees.tsv" ]]; then
        echo "error: $backup_dir/subtrees.tsv not found; not a backup from backup.sh" >&2
        exit 1
    fi
    while IFS=$'\t' read -r path file; do
        echo
        echo "== $path"
        dconf dump "$path" | diff -u - "$backup_dir/$file" || true
        echo "To restore this subtree (review the diff first):"
        echo "  dconf reset -f '$path' && dconf load '$path' < '$backup_dir/$file'"
    done < "$backup_dir/subtrees.tsv"
fi

echo
echo 'Log out and back in to finish. (Wayland cannot restart the shell in place.)'
