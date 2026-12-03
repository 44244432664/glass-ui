---
id: T-005
title: Run the backup and prove the rollback works
plan: P-00
status: review
depends_on: [T-004]
---

# T-005: Run the backup and prove the rollback works

## What
Phase 0's exit condition is "backup + rollback tested". Make the first real backup,
prove the subtree dumps are restorable by doing one full restore round-trip in **our own**
dconf path (unused, so harmless), and document the procedure in `docs/test-plan.md`.

## Before you start
- Read `AGENT/rules/02-safety.md` §3, `src/scripts/backup.sh`, `src/scripts/rollback.sh`.
- The only live writes in this task are: one backup directory under `$HOME`, and one test
  key under `/org/gnome/shell/extensions/ubuntu-glass/` (our own path, removed at the end).
  Tell the user this in one line before starting.

## Steps
1. Write a test key into our own path (no schema needed for `dconf`):
   ```bash
   dconf write /org/gnome/shell/extensions/ubuntu-glass/rollback-test "'before'"
   ```
2. Run the backup and keep its path:
   ```bash
   backup_dir="$(bash src/scripts/backup.sh | tail -n1)"; echo "$backup_dir"
   ```
   Record `$backup_dir` in this card's Log (rule 02 §3).
3. Check the backup: `ls -la "$backup_dir"`. Every file must be non-empty except
   per-subtree files whose path really is empty. Then, for each subtree:
   ```bash
   while IFS=$'\t' read -r path file; do
       if dconf dump "$path" | diff -q - "$backup_dir/$file" >/dev/null; then echo "same  $path"; else echo "DIFF  $path"; fi
   done < "$backup_dir/subtrees.tsv"
   ```
   All lines must say `same`. (Unless you changed something in between, which you must not.)
4. Change the test key, then restore **only our subtree** with the command `rollback.sh` prints:
   ```bash
   dconf write /org/gnome/shell/extensions/ubuntu-glass/rollback-test "'after'"
   bash src/scripts/rollback.sh --dry-run "$backup_dir"    # read the diff + printed command for ubuntu-glass
   dconf reset -f /org/gnome/shell/extensions/ubuntu-glass/ && \
     dconf load /org/gnome/shell/extensions/ubuntu-glass/ < "$backup_dir/org.gnome.shell.extensions.ubuntu-glass.dconf"
   dconf read /org/gnome/shell/extensions/ubuntu-glass/rollback-test   # must print 'before'
   ```
   Run the restore line **only for the ubuntu-glass path**. Never for any other subtree.
5. Clean up our path: `dconf reset -f /org/gnome/shell/extensions/ubuntu-glass/` and check that
   `dconf dump /org/gnome/shell/extensions/ubuntu-glass/` prints nothing.
6. Create `docs/test-plan.md` with:
   - `## Backup`: when (before the first live install and before any settings change), command, what it contains.
   - `## Rollback`: the emergency exit (`gnome-extensions disable ubuntu-glass@Luma` → logout/login),
     then `rollback.sh` usage, then subtree restore (one subtree, after reading the diff).
     Add a "Desktop unusable" procedure **for the user** (agents never use sudo): switch to a
     TTY (Ctrl+Alt+F3), log in, and run `gnome-extensions disable ubuntu-glass@Luma`. If that
     cannot reach the session, run `gsettings set org.gnome.shell disable-user-extensions true`
     (turns off all user-installed extensions; Ubuntu's own extensions are unaffected), then
     reboot. Afterwards undo it with `gsettings set org.gnome.shell disable-user-extensions false`.
     Mark this procedure as *untested* (testing it means breaking the session on purpose).
   - `## Rollback test log`: date, backup dir name (not full contents), result of steps 3–5.
   - `## Manual core checklist`: rule 06 §3 "Core" items as `- [ ]` checkboxes.
   - `## Manual extended checklist`: rule 06 §3 "Extended" items as `- [ ]` checkboxes.
   - `## Nested shell`: one line "See T-017; filled in there."

## Files allowed to change
- `docs/test-plan.md` (new)
- `$HOME/gnome-ui-backup-<timestamp>/` (new, outside the repo, never committed)
- dconf path `/org/gnome/shell/extensions/ubuntu-glass/` (temporary test key, removed)

## Acceptance
- [ ] Backup directory exists, `chmod 700`, has `gnome.dconf`, `subtrees.tsv`, the subtree files and `README.txt`
- [ ] Step 3 printed `same` for every subtree
- [ ] Step 4 printed `'before'`
- [ ] Step 5: our dconf path is empty again
- [ ] No other dconf path was written (`dconf dump /org/gnome/` diffed against `gnome.dconf` shows no differences)
- [ ] `docs/test-plan.md` has all six sections

## Rollback
`dconf reset -f /org/gnome/shell/extensions/ubuntu-glass/` (our path only). The backup
directory may stay; it's the user's safety net.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
2026-12-03: Backup dir: `~/gnome-ui-backup-20261203-230848` (mode 700). All 6 subtrees same. Round trip on our own dconf path restored the test key; path cleaned up. Whole-tree diff differs only by that test key (captured in the backup). Wrote docs/test-plan.md. rollback.sh non-dry-run not tested (nothing installed).

## Report
**Verified:** see Log (commands run and output checked).
**Not verified / needs the user:** nothing visual in this task. Awaiting reviewer sign-off (not self-signed).
