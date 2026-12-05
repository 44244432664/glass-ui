---
id: T-002
title: Full read-only environment audit
plan: P-00
status: review
depends_on: []
---

# T-002: Full read-only environment audit

## What
Record exactly what this machine runs, so nobody builds on guesses. Write the result to
`docs/environment.md` and list the code we might clash with in `docs/compatibility.md`.
This task is **read-only**: no setting, extension or package is changed. Role: auditor
(`AGENT/agents/auditor.md`).

## Before you start
- Read `AGENT/agents/auditor.md`, `plan/P-00-baseline-and-audit.md` ("Inputs" has a
  pre-audit snapshot you can compare against), and `tasks/README.md`.
- Privacy: the repo is private, but still keep personal data out of `docs/`. Do **not** copy
  the wallpaper path, favourite-apps list, user names, host name, network data or serial
  numbers into docs. Raw command output goes to `.audit/` (git-ignored by T-001).

## Steps
1. `mkdir -p .audit` in the repo root.
2. Run these commands (all read-only). Save long outputs to `.audit/<name>.txt` as noted;
   copy the short values into your notes.
   ```bash
   cat /etc/os-release; uname -r
   gnome-shell --version
   printf 'session=%s desktop=%s mode=%s\n' "$XDG_SESSION_TYPE" "$XDG_CURRENT_DESKTOP" "${GNOME_SHELL_SESSION_MODE:-}"
   gnome-extensions list --enabled
   for u in $(gnome-extensions list); do gnome-extensions info "$u"; echo; done > .audit/extensions.txt
   lspci -nnk | grep -A3 -Ei 'VGA|3D|Display'
   grep -m1 'model name' /proc/cpuinfo; free -h
   for k in enable-animations color-scheme gtk-theme icon-theme font-name text-scaling-factor cursor-size; do printf '%s=' "$k"; gsettings get org.gnome.desktop.interface "$k"; done
   gsettings get org.gnome.desktop.wm.preferences button-layout
   gsettings get org.gnome.mutter experimental-features
   gsettings get org.gnome.mutter edge-tiling
   gsettings get org.gnome.mutter dynamic-workspaces
   gsettings get org.gnome.mutter workspaces-only-on-primary
   gsettings get org.gnome.desktop.a11y.interface high-contrast
   gdbus call --session --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig --method org.gnome.Mutter.DisplayConfig.GetCurrentState > .audit/displays.txt
   cat /sys/class/power_supply/*/online 2>/dev/null; cat /sys/firmware/acpi/platform_profile 2>/dev/null
   ls /sys/class/drm/; cat /sys/class/drm/card*/gt_act_freq_mhz 2>/dev/null
   gsettings list-recursively org.gnome.desktop.wm.keybindings > .audit/keys-wm.txt
   gsettings list-recursively org.gnome.shell.keybindings > .audit/keys-shell.txt
   gsettings list-recursively org.gnome.mutter.keybindings > .audit/keys-mutter.txt
   gsettings list-recursively org.gnome.mutter.wayland.keybindings > .audit/keys-mutter-wayland.txt
   gsettings list-recursively org.gnome.settings-daemon.plugins.media-keys > .audit/keys-media.txt
   gsettings list-recursively org.gnome.shell.extensions.dash-to-dock > .audit/dash-to-dock.txt
   gsettings list-recursively org.gnome.shell.extensions.tiling-assistant > .audit/tiling-assistant.txt
   cat /usr/share/gnome-shell/modes/ubuntu.json
   gnome-shell --help | grep -Ei 'nested|wayland|mode'
   for t in gjs glib-compile-schemas gnome-extensions shellcheck eslint node npm git sysprof intel_gpu_top pidstat; do printf '%s: ' "$t"; command -v "$t" || echo missing; done
   ```
3. From `.audit/displays.txt`, extract per monitor: connector, resolution, refresh rate,
   scale, primary yes/no. (The output is a GVariant. Read it carefully; don't guess.)
4. Write `docs/environment.md` with these sections, in this order:
   - `# Environment` + "Audited: <YYYY-MM-DD>" + "Regenerate with `src/scripts/inspect-environment.sh` (T-004)".
   - `## Summary`: table `| Item | Value | Proposal assumption | Match |` for OS, kernel,
     GNOME Shell, session, CPU, GPU + driver, RAM, monitors, scaling, power source.
   - `## Session and theme`: session mode, shell theme (from `ubuntu.json` `stylesheetName`),
     GTK theme, colour scheme, animations, high contrast, fonts.
   - `## Extensions`: table `| UUID | Version | State | Surfaces it touches |`.
   - `## Protected behaviour reference`: button layout; the values of the main shortcuts
     (`switch-applications`, `switch-windows`, `switch-to-workspace-*`, `toggle-overview`,
     `toggle-application-view`, `panel-run-dialog`, `minimize`, `maximize`, `close`,
     `toggle-fullscreen`); and a note that the full lists are in `.audit/keys-*.txt`
     (not committed) and can be regenerated.
   - `## Ubuntu Dock settings`: only the keys that affect visuals or behaviour we must keep
     (position, fixed, autohide, intellihide, extend-height, icon size, transparency mode,
     custom theme, running indicator, click/scroll actions, multi-monitor).
   - `## Tools`: available and missing.
   - `## Differences from the proposal`: anything that differs, in **bold**. If nothing differs, say so.
5. Write `docs/compatibility.md`:
   - `# Compatibility` + date.
   - `## Code that touches our surfaces`: table `| Component | Version | Surfaces | Risk for us | Plan |`.
     Rows at least: Ubuntu Dock, Yaru shell theme, Tiling Assistant, DING, AppIndicators.
   - `## Facts checked statically in the GNOME 46.0 / Ubuntu Dock v90 sources`: copy the
     facts from `plan/P-01-visual-foundation.md` (Style, Compat and Panel sections) and
     `tasks/README.md` "Pitfalls" 2–5, each with its source file name.
   - `## Known limits`: empty table `| Limit | Found in | Workaround |` for later phases.
6. Append the hand-off summary (auditor.md "Hand-off") to this card's Log.

## Files allowed to change
- `docs/environment.md` (new)
- `docs/compatibility.md` (new)
- `.audit/*` (new, git-ignored)

## Acceptance
- [ ] Every command in step 2 was run; outputs that failed are listed as "not available" with the error
- [ ] `docs/environment.md` has all sections of step 4, with values (not placeholders)
- [ ] Monitors section matches `.audit/displays.txt`
- [ ] `docs/compatibility.md` lists the five components and the static facts
- [ ] No personal data in `docs/` (wallpaper path, favourite apps, host or user names)
- [ ] `git status` shows no new files outside `docs/` and `.audit/`
- [ ] Nothing was changed on the system (only read commands ran)

## Rollback
Delete `docs/environment.md`, `docs/compatibility.md` and `.audit/`. Nothing else changed.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
2026-12-03: Ran the read-only audit; raw output in `.audit/`. Wrote `docs/environment.md` and `docs/compatibility.md`. Privacy grep of docs: no hits. HDMI-1 was disconnected at audit time. Nothing differs from the proposal.

## Report
**Verified:** see Log (commands run and output checked).
**Not verified / needs the user:** nothing visual in this task. Awaiting reviewer sign-off (not self-signed).
