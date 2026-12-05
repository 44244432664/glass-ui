#!/usr/bin/env bash
# Back up GNOME settings and our installed extension before any live change.
# Usage: backup.sh            -> prints the backup directory as the LAST line
# Writes only to a new directory $HOME/gnome-ui-backup-<timestamp>/ (rule 02 §3).
set -euo pipefail

uuid='ubuntu-glass@Luma'
backup_dir="$HOME/gnome-ui-backup-$(date +%Y%m%d-%H%M%S)"
ext_dir="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"

mkdir -p "$backup_dir"
chmod 700 "$backup_dir"

# Whole tree, as rule 02 §3 requires. Restore from it only subtree by subtree.
dconf dump /org/gnome/ > "$backup_dir/gnome.dconf"
gnome-extensions list --enabled > "$backup_dir/enabled-extensions.txt"
gnome-extensions list > "$backup_dir/all-extensions.txt"

# Per-subtree dumps: these are what rollback.sh offers to restore.
# Format of subtrees.tsv: <dconf path><TAB><file name>
subtrees=(
    '/org/gnome/shell/extensions/ubuntu-glass/'
    '/org/gnome/shell/extensions/dash-to-dock/'
    '/org/gnome/shell/extensions/tiling-assistant/'
    '/org/gnome/desktop/interface/'
    '/org/gnome/desktop/wm/preferences/'
    '/org/gnome/mutter/'
)
: > "$backup_dir/subtrees.tsv"
for path in "${subtrees[@]}"; do
    file="$(echo "${path#/}" | tr '/' '.' | sed 's/\.$//').dconf"
    dconf dump "$path" > "$backup_dir/$file"
    printf '%s\t%s\n' "$path" "$file" >> "$backup_dir/subtrees.tsv"
done
# The enabled-extensions list lives in /org/gnome/shell/ (key, not subtree).
gsettings get org.gnome.shell enabled-extensions > "$backup_dir/enabled-extensions.gvariant"

# Our installed extension, if any (copy, not the repo).
if [[ -d "$ext_dir" ]]; then
    cp -a "$ext_dir" "$backup_dir/extension"
fi

{
    echo "Backup created: $(date -Iseconds)"
    echo "GNOME Shell: $(gnome-shell --version)"
    echo "Restore ONE subtree at a time, after reviewing the diff:"
    echo "  bash src/scripts/rollback.sh --dry-run $backup_dir"
    echo "Restore enabled extensions: gsettings set org.gnome.shell enabled-extensions \"\$(cat enabled-extensions.gvariant)\""
} > "$backup_dir/README.txt"

echo "$backup_dir"
