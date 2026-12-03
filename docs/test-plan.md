# Test plan

## Backup

Run before the first live install and before any change to settings:

```bash
bash src/scripts/backup.sh      # last line = backup directory under $HOME
```

Creates `$HOME/gnome-ui-backup-<timestamp>/` (mode 700) with: `gnome.dconf` (whole `/org/gnome/` tree,
reference only), one dump per subtree we may touch (`subtrees.tsv` lists them), enabled and all
extension lists, the `enabled-extensions` value, a copy of our installed extension if present, and a
README. It writes nothing else and changes no setting.

## Rollback

1. Emergency exit: `gnome-extensions disable ubuntu-glass@Luma`, then log out and back in.
   (Wayland has no in-place shell restart.)
2. `bash src/scripts/rollback.sh --dry-run [BACKUP_DIR]` shows what would happen; without
   `--dry-run` it disables our extension and removes the installed copy and cache. With a
   BACKUP_DIR it also prints a diff and the restore command for each subtree. It never runs
   `dconf load` or `dconf reset` itself.
3. Restore a subtree only after reading its diff, one subtree at a time, with the printed command.
   Never load the whole `gnome.dconf`.

**Desktop unusable (for the user; agents never use sudo).** Switch to a TTY (Ctrl+Alt+F3), log in,
and run `gnome-extensions disable ubuntu-glass@Luma`. If that cannot reach the session, run
`gsettings set org.gnome.shell disable-user-extensions true` (turns off all user-installed
extensions; Ubuntu's own are unaffected), then reboot. Afterwards undo it with
`gsettings set org.gnome.shell disable-user-extensions false`. **Untested** (testing it means
breaking the session on purpose).

## Rollback test log

2026-12-03, T-005. Backup `gnome-ui-backup-20261203-230848`.
- Backup contents: all files present; `org.gnome.desktop.wm.preferences.dconf` is empty because
  that subtree has no non-default keys.
- All six subtrees compared equal to the live values right after the backup.
- Round trip on our own path only: wrote `rollback-test='before'`, backed up, changed it to
  `'after'`, restored with the printed command, read back `'before'`. Then removed our path
  (`dconf reset -f`); its dump is empty again.
- Whole-tree diff after the test differs from `gnome.dconf` only by that test key, which the backup
  captured.
- Not tested: `rollback.sh` without `--dry-run` (nothing is installed yet; it ran dry only).

## Manual core checklist

- [ ] Super opens the Overview; typing searches apps
- [ ] Alt+Tab switches windows
- [ ] Workspace switching (Super+PgUp/PgDn, Ctrl+Alt+Left/Right)
- [ ] Dock: click, scroll, drag, pin, right-click menu, autohide
- [ ] Window minimize / maximize / close buttons
- [ ] Resize from edges, snap, fullscreen
- [ ] Text readable on a light and a dark wallpaper

## Manual extended checklist

- [ ] Rapid open/close, minimize/restore spam, popups opened mid-animation
- [ ] Terminal, VS Code, Firefox/Chromium, Files, Settings
- [ ] An XWayland app
- [ ] Video playback, screen sharing, fullscreen game
- [ ] Multi-monitor, fractional scaling
- [ ] Sleep/resume, lock/unlock, wallpaper change, logout/login
- [ ] Battery, reduced motion on/off, high CPU/GPU load

## Nested shell

See T-017; filled in there.
