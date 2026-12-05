# Rule 02 — System safety, approvals, and honesty

This machine is the user's daily desktop. A broken shell can mean losing the GUI.
Treat every action against the live system as potentially hard to reverse.

## 1. Never (no exceptions, even if a task file says so)

- `sudo`, `pkexec`, or anything else that escalates privileges.
- Writing under `/usr`, `/etc`, `/opt`, `/var`, or any path owned by a package.
- Patching Mutter / GNOME Shell sources or binaries; replacing the compositor.
- `dconf reset -f /` or `dconf load /org/gnome/ < file` as a first recovery step.
  Restore only the subtree you changed, after checking what it contains.
- Distro upgrades, `apt upgrade`, changing the login session type.
- Deleting or overwriting user files outside this project and the extension's own
  install directory.
- Turning off reduced motion, accessibility features, or the screen lock.
- Committing secrets, tokens, `.venv/`, backups, or machine-specific dumps.
- Copying code from another extension before checking its license (record it in
  `docs/third-party.md`; GPL code makes our code GPL).

## 2. Ask first (state the exact command, what it changes, how to undo it)

| Action | Why it needs a yes |
|---|---|
| `git init`, first commit | Creates repo state the user may want set up a certain way |
| Installing/symlinking into `~/.local/share/gnome-shell/extensions/` | Puts code into the live shell |
| `gnome-extensions enable` on the live session | Bad code can crash or freeze the desktop |
| Disabling or reconfiguring any *other* extension (e.g. Ubuntu Dock) | Changes the user's setup |
| Writing any `gsettings` / `dconf` key outside our own schema | Changes user preferences |
| Installing anything: apt, snap, flatpak, npm global, pip (even into `.venv`) | New dependencies |
| Logging out, restarting the shell, starting a nested shell that grabs the GPU | Interrupts work |
| Network fetches beyond reading docs / cloning reference repos into a scratch dir | Outbound activity |
| Editing anything in `AGENT/`, `idea/`, `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.claude/`, `.opencode/` | Changes the rules or the user's intent |

Approval for one action does not extend to the next one. "Yes, enable it" today
does not cover enabling a different build tomorrow.

## 3. Always

- **Read-only first.** Phase 0 inspection commands (proposal section 9.1) are safe.
  Run those before proposing changes.
- **Backup before live changes.** Before the first live install, and before any
  change to settings:
  ```bash
  backup_dir="$HOME/gnome-ui-backup-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$backup_dir"
  dconf dump /org/gnome/ > "$backup_dir/gnome.dconf"
  gnome-extensions list --enabled > "$backup_dir/enabled-extensions.txt"
  ```
  Also copy any extension directory you are about to modify. Record the path in
  the task log.
- **Have an exit.** Every change ships with its rollback step, written down
  *before* applying it. Default exit: `gnome-extensions disable <uuid>`, then
  logout/login. On Wayland, `Alt+F2` → `r` does **not** restart the shell.
- **Test risky code nested first.** On GNOME 46, prefer
  `dbus-run-session -- gnome-shell --nested --wayland` over the live session.
- **Stay inside the project.** Work files go in this repo or a scratch dir. Never
  in `$HOME` root.

## 4. Honesty in reports

- Separate **verified** (you ran it and saw the result), **checked statically**
  (lint, schema compile, read the code), and **not verified** (needs the user's
  eyes or hardware).
- You cannot see the compositor. Never say an effect "looks good", "is smooth", or
  "is fast" without the user's visual check or benchmark numbers.
- If a test failed or a step was skipped, say so plainly, with the output.
- Don't invent API names. If unsure whether a GNOME 46 API exists, check the
  GJS guide, GNOME Shell source for that version, or ask. Mark it as unverified.
