# Environment

Audited: 2026-12-03. Regenerate with `src/scripts/inspect-environment.sh` (T-004).
Raw dumps (keybindings, dock settings, display state) are in `.audit/` (git-ignored).

## Summary

| Item | Value | Proposal assumption | Match |
|---|---|---|---|
| OS | Ubuntu 24.04.5 LTS (noble) | Ubuntu 24.04 LTS | yes |
| Kernel | 7.0.0-44-generic | not specified | n/a |
| GNOME Shell | 46.0 | 46 | yes |
| Session | Wayland (`ubuntu:GNOME`) | Wayland first | yes |
| CPU | Intel Core i5-8265U @ 1.60 GHz | i5-8265U | yes |
| GPU | Intel UHD Graphics 620 (WhiskeyLake-U GT2), driver i915 | UHD 620 | yes |
| RAM | 7.6 GiB total, about 5.1 GiB used at audit time | not specified | n/a |
| Monitors now | eDP-1 only: 1920x1080 @ 60.02 Hz, scale 1 | not specified | n/a |
| Other monitor | HDMI-A-1 (1920x1080 @ 60), **disconnected at audit time**; the user's saved layout includes it | not specified | n/a |
| Scaling | 1.0, text-scaling-factor 1.0, no fractional scaling | not specified | n/a |
| Power | AC online, Battery present; `platform_profile` and `powerprofilesctl` not available | not specified | n/a |

## Session and theme

- Session mode: `ubuntu` (`/usr/share/gnome-shell/modes/ubuntu.json`, parent `user`);
  shell stylesheet `Yaru/gnome-shell.css`.
- GTK theme `Yaru-blue-dark`, icon theme `Yaru-blue`, colour scheme `prefer-dark`.
- Animations enabled (`enable-animations` = true). High contrast off.
- Font `Ubuntu Sans 11`, cursor size 24.
- Mutter experimental features: none. Edge tiling: off (Tiling Assistant handles tiling).
  Dynamic workspaces on, workspaces on all monitors.

## Extensions

| UUID | Version | State | Surfaces it touches |
|---|---|---|---|
| ubuntu-dock@ubuntu.com | 90 (Dash to Dock based) | enabled | dock, Overview dash |
| ubuntu-appindicators@ubuntu.com | 46 | enabled | top panel tray icons |
| ding@rastersoft.com | 46 | enabled | desktop icons |
| tiling-assistant@ubuntu.com | 46 | enabled | window snapping, active-window hint border |

No user-installed extensions (`~/.local/share/gnome-shell/extensions/` does not exist).

## Protected behaviour reference

- Window buttons: `:minimize,maximize,close` (right side; no icon on the left).
- Shortcuts, as set at audit time: `switch-applications` Super+Tab, `switch-windows` Alt+Tab,
  `switch-to-workspace-left/right` Super+PgUp/PgDn, Super+Alt+Left/Right, Ctrl+Alt+Left/Right,
  `switch-to-workspace-1` Super+Home, `toggle-application-view` Super+A, `panel-run-dialog` Alt+F2,
  `minimize` Super+H, `close` Alt+F4. `toggle-overview`, `maximize`, `toggle-fullscreen` have no
  binding in this schema (Super alone opens the Overview through the shell).
- Full lists: `.audit/keys-*.txt` (not committed). Regenerate with `inspect-environment.sh --raw DIR`.

## Ubuntu Dock settings

Bottom position; autohide on; intellihide on (mode ALL_WINDOWS); not fixed; not extended;
icon size 40 px; transparency mode DEFAULT with opacity 0.8; `apply-custom-theme` false;
running indicator DOTS; click action `focus-or-appspread`; scroll action `switch-workspace`;
shift-click `launch`; middle-click `launch`; multi-monitor on, preferred monitor primary;
show trash and mounts on; show-apps at the end (not top).

## Tiling Assistant settings relevant to us

Active-window hint on (border 5 px, orange `rgb(211,70,21)`); tiling popup on; window gap 0.
See ADR-004.

## Tools

Available: gjs 1.80.2, glib-compile-schemas, gnome-extensions, node 24, npm, git, pidstat,
python (`.venv`), `gnome-shell --nested --wayland`.
Missing: shellcheck, eslint (T-003 installs both project-locally), sysprof, intel_gpu_top.
GPU frequency is readable without root: `/sys/class/drm/card1/gt_act_freq_mhz`.

## Differences from the proposal

Nothing differs. The only surprises are that HDMI is not connected now (the saved layout
still has it), and that Ubuntu Dock's stylesheet keeps pre-GNOME-46 class names (see
`docs/compatibility.md`).
