---
id: T-017
title: Build, install and isolated nested-shell scripts
plan: P-01
status: approved
depends_on: [T-007]
---

# T-017: Build, install and isolated nested-shell scripts

## What
Scripts to build the extension zip and run it in a **nested GNOME Shell that is isolated
from the live desktop**: own config (dconf), data (extensions), cache and state dirs. Then
do the first nested run and lifecycle test of the T-007 skeleton.

Isolation matters: a nested shell started naively shares the user's dconf database, so
`gnome-extensions enable` inside it would change the real desktop (README pitfall 6).

Facts checked on this machine (2026-12-03):
- `gnome-extensions pack SRC --extra-source=lib --schema=schemas/<file>` packs directories
  recursively; `--schema` is relative to `SRC`.
- `XDG_DATA_HOME=<dir> gnome-extensions install --force <zip>` installs into
  `<dir>/gnome-shell/extensions/<uuid>/` **and compiles the schema there**.
- `gnome-shell --nested --wayland --mode=ubuntu --wayland-display=NAME` options exist on 46.0.
- The live session runs in session mode `ubuntu` (`/usr/share/gnome-shell/modes/ubuntu.json`),
  which enables Ubuntu Dock, AppIndicators, DING and Tiling Assistant.

## Before you start
- Read `AGENT/rules/02-safety.md` §2–3 (nested shell is pre-approved by the user: see `tasks/README.md` Approval policy), `tasks/README.md`.
- T-007 must be done (`bash src/scripts/check.sh` passes).

## Steps
1. `src/scripts/build.sh` → builds `build/ubuntu-glass@Luma.shell-extension.zip`, prints its path:
   ```bash
   #!/usr/bin/env bash
   # Build the extension zip into build/. Usage: build.sh  (prints the zip path)
   set -euo pipefail
   root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
   uuid='ubuntu-glass@Luma'
   mkdir -p "$root/build"
   gnome-extensions pack "$root/src/extension" \
       --extra-source=lib \
       --schema=schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml \
       --out-dir="$root/build" --force
   echo "$root/build/$uuid.shell-extension.zip"
   ```
2. `src/scripts/nested.sh`. Use this body (keep the comments):
   ```bash
   #!/usr/bin/env bash
   # Run a nested GNOME Shell (window inside the live desktop) with ISOLATED
   # config/data/cache/state under .nested/, so nothing here changes the live
   # session's settings or extension folder. Pre-approved by the user (tasks/README.md).
   # Usage: nested.sh            env: NESTED_SIZE=1600x900 (default)
   # Close the nested window to stop. Log: .nested/shell-<time>.log
   set -euo pipefail
   root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
   uuid='ubuntu-glass@Luma'
   nested="$root/.nested"

   mkdir -p "$nested"/{config,data,cache,state}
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
   dbus-run-session -- bash -c '
       set -euo pipefail
       printf "%s\n" "$DBUS_SESSION_BUS_ADDRESS" > "$1/bus"
       gsettings set org.gnome.desktop.interface color-scheme "prefer-dark"
       gsettings set org.gnome.shell disable-user-extensions false
       gsettings set org.gnome.shell enabled-extensions "[\"$2\"]"
       exec gnome-shell --nested --wayland --mode=ubuntu --wayland-display=glass-nested
   ' _ "$nested" "$uuid" 2>&1 | tee "$log"
   rm -f "$nested/bus"
   ```
3. `src/scripts/nested-ctl.sh`: run a command against the running nested shell:
   ```bash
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
   ```
4. `src/scripts/install.sh` (live install, used only in T-016):
   - Usage: `install.sh --live --confirm`. Without `--confirm` it prints what it *would* do and exits 1.
   - Header comment: "Live change: only at the FINAL GATE in T-016. Run backup.sh first."
   - Builds the zip, then `gnome-extensions install --force "$zip"` (no XDG overrides),
     then prints: "Installed. On Wayland, log out and back in, then (after asking)
     `gnome-extensions enable ubuntu-glass@Luma`." It never runs `enable` itself.
   - Uninstalling is `rollback.sh` (T-004). Don't write a separate uninstall script.
5. `chmod +x src/scripts/*.sh`; `bash src/scripts/check.sh` must pass (shellcheck!).
6. Add to `docs/test-plan.md` a `## Nested shell` section (replace the placeholder line): how
   to start (`nested.sh`), what is isolated, how to control (`nested-ctl.sh`),
   where logs go, and "close the nested window to stop".
7. **First nested run** (pre-approved; a nested GNOME Shell window opens and uses the GPU). Before starting, record the live
   values:
   ```bash
   mkdir -p .nested
   gsettings get org.gnome.shell enabled-extensions > .nested/live-before.txt
   ls ~/.local/share/gnome-shell/extensions/ >> .nested/live-before.txt 2>&1 || true
   ```
   Start `bash src/scripts/nested.sh` in the background, wait until the log shows the shell
   is up (the nested window appears; `nested-ctl.sh gnome-extensions info ubuntu-glass@Luma` answers).
8. Lifecycle test on the skeleton (all via `nested-ctl.sh`):
   ```bash
   bash src/scripts/nested-ctl.sh gnome-extensions info ubuntu-glass@Luma     # State: ACTIVE
   bash src/scripts/nested-ctl.sh gnome-extensions disable ubuntu-glass@Luma
   bash src/scripts/nested-ctl.sh gnome-extensions enable ubuntu-glass@Luma
   bash src/scripts/nested-ctl.sh gnome-extensions disable ubuntu-glass@Luma
   bash src/scripts/nested-ctl.sh gnome-extensions enable ubuntu-glass@Luma
   bash src/scripts/nested-ctl.sh set module-dock false
   bash src/scripts/nested-ctl.sh set module-dock true
   grep -n 'ubuntu-glass' .nested/shell-*.log
   ```
   Expected log lines: `[ubuntu-glass:modules] enabled; running: none` and
   `[ubuntu-glass:modules] disabled`, twice each, and **no** `JS ERROR`, `TypeError` or
   `CRITICAL` mentioning ubuntu-glass. (Module toggles change nothing yet: no factories.)
9. Stop the nested shell yourself (kill only the process group you started; never `pkill gnome-shell`). Then verify isolation: the live
   `gsettings get org.gnome.shell enabled-extensions` must equal the saved value, and
   `~/.local/share/gnome-shell/extensions/` must still not contain `ubuntu-glass@Luma`.
   **If isolation failed:** run the restore command
   `gsettings set org.gnome.shell enabled-extensions "<saved value>"` (it restores the user's own value),
   stop all further tasks, and report exactly what changed.

## Files allowed to change
- `src/scripts/{build,nested,nested-ctl,install}.sh` (new)
- `docs/test-plan.md` (Nested shell section)
- `.nested/`, `build/` (git-ignored)

## Acceptance
- [ ] `bash src/scripts/check.sh` passes
- [ ] `build.sh` produces a zip containing `lib/core/*.js` and `schemas/*.gschema.xml` (`unzip -l`)
- [ ] Nested run: extension state ACTIVE; 2× enable/disable cycles logged; no errors from our code in the log
- [ ] Isolation verified: live `enabled-extensions` unchanged; nothing installed in `~/.local/share/gnome-shell/extensions/`
- [ ] `install.sh` without `--confirm` changes nothing and exits 1

## Rollback
Delete the four scripts and `.nested/` and `build/`. Live system untouched (verified in step 9).

## Log
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
