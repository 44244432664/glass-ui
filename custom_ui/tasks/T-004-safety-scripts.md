---
id: T-004
title: Safety scripts (inspect, backup, rollback)
plan: P-00
status: review
depends_on: [T-001, T-003]
---

# T-004: Safety scripts (inspect, backup, rollback)

## What
Write the three scripts that make every later live change revertible:
- `inspect-environment.sh`: read-only; re-runs the T-002 audit on demand.
- `backup.sh`: saves GNOME settings (whole tree + per-subtree files) and our installed extension.
- `rollback.sh`: disables and removes our extension and its cache, and **prints** the subtree
  restore commands for review. It never runs `dconf load` itself, and never touches `/org/gnome/` as a whole.

This task only *writes* the scripts. T-005 runs and tests them.

## Before you start
- Read `AGENT/rules/02-safety.md` (all of it), `AGENT/rules/04-code.md` §6 (scripts),
  `tasks/README.md`, and T-002's step 2 (the command list to reuse).

## Steps
1. `src/scripts/inspect-environment.sh`. Requirements:
   - Header comment: purpose, "read-only", usage `inspect-environment.sh [--raw DIR]`.
   - `set -euo pipefail`. Prints the same values as T-002 step 2, grouped under
     `== OS ==`, `== Shell ==`, `== Extensions ==`, `== GPU ==`, `== Displays ==`,
     `== Settings ==`, `== Tools ==`.
   - With `--raw DIR` it also writes the long dumps (keybindings, dash-to-dock,
     tiling-assistant, displays) into `DIR`. Without `--raw` it writes **no files**.
   - Commands that can fail (missing tools, unreadable sysfs) must not abort the script:
     wrap them like `cmd 2>/dev/null || echo 'not available'`.
2. `src/scripts/backup.sh`. Use this as the body (keep the comments):
   ```bash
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
   ```
3. `src/scripts/rollback.sh`. Requirements (write it yourself; keep it short and readable):
   - Usage: `rollback.sh [--dry-run] [BACKUP_DIR]`. Header comment explains each step.
   - `set -euo pipefail`. Define `run()` which echoes `+ <command>` and, unless
     `--dry-run`, executes it.
   - Step A: if `gnome-extensions info ubuntu-glass@Luma` succeeds, `run gnome-extensions disable ubuntu-glass@Luma`.
   - Step B: `ext_dir="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/ubuntu-glass@Luma"`.
     If it exists **and** its `metadata.json` contains `"uuid": "ubuntu-glass@Luma"`,
     `run rm -rf "$ext_dir"`. If the metadata check fails, print a warning and do NOT delete.
   - Step C: `cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/ubuntu-glass"`; if it exists, `run rm -rf "$cache_dir"`.
   - Step D (only if BACKUP_DIR given): for each line `<path>\t<file>` of `subtrees.tsv`, print
     a heading, then `dconf dump "$path" | diff -u - "$BACKUP_DIR/$file" || true` (read-only),
     then print (never run) the restore command:
     `dconf reset -f '<path>' && dconf load '<path>' < '<BACKUP_DIR>/<file>'`.
     If BACKUP_DIR has no `subtrees.tsv`, exit with an error message.
   - Never call `dconf load` or `dconf reset` itself. Never reference `/org/gnome/` alone.
   - Last line printed: `Log out and back in to finish. (Wayland cannot restart the shell in place.)`
4. `chmod +x src/scripts/*.sh`, then run `bash src/scripts/check.sh` until shellcheck passes.
5. Read-only smoke test: `bash src/scripts/inspect-environment.sh | head -40` and
   `bash src/scripts/rollback.sh --dry-run` (no BACKUP_DIR). The latter must only print
   that the extension is not installed and that the cache dir is absent. Don't run backup.sh yet (T-005).

## Files allowed to change
- `src/scripts/inspect-environment.sh` (new)
- `src/scripts/backup.sh` (new)
- `src/scripts/rollback.sh` (new)

## Acceptance
- [ ] `bash src/scripts/check.sh`: shellcheck PASS
- [ ] `inspect-environment.sh` without `--raw` writes no files (`git status` unchanged after running it)
- [ ] `rollback.sh` contains no `dconf load` or `dconf reset` that is *executed*, only printed (`grep -n 'dconf' src/scripts/rollback.sh` and read each hit)
- [ ] `rollback.sh` refuses to delete a directory whose metadata UUID is not ours (read the code path)
- [ ] `rollback.sh --dry-run` runs cleanly with no extension installed

## Rollback
Delete the three scripts.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
2026-12-03: Wrote backup.sh, rollback.sh, inspect-environment.sh. shellcheck flagged SC2016 in inspect-environment.sh; fixed with a helper function. Dry-run of rollback.sh OK. Only `dconf` use in rollback.sh is dump and printed text.

## Report
**Verified:** see Log (commands run and output checked).
**Not verified / needs the user:** nothing visual in this task. Awaiting reviewer sign-off (not self-signed).
