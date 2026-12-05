---
id: P-00
title: Baseline, audit, repo and safety net
phase: 0
status: approved
created: 2026-12-03
approved_by_user: 2026-12-03
---

# P-00: Baseline, audit, repo and safety net

## Goal
Before any UI code exists, we have: a private git repo, a written record of the
machine (`docs/environment.md`), tested backup and rollback scripts, lint tooling,
and baseline performance numbers to compare every later phase against.

## Inputs
- Pre-audit snapshot taken 2026-12-03 (read-only commands, proposal §9.1):
  - Ubuntu 24.04.5 LTS, kernel 7.0.0-44, **GNOME Shell 46.0**, **Wayland**
  - Intel i5-8265U, UHD 620 (i915). Matches the proposal's assumptions.
  - Displays: eDP-1 (1920×1080 @60, also a 1600×900 config) + HDMI-1 1920×1080 @60, scale 1
  - `prefer-dark`, GTK theme Yaru-blue-dark, animations on, buttons `:minimize,maximize,close`
  - Enabled: `ubuntu-dock@ubuntu.com` (v90), `tiling-assistant@ubuntu.com`,
    `ubuntu-appindicators@ubuntu.com`, `ding@rastersoft.com`. No user-installed extensions.
  - Ubuntu Dock: bottom, autohide + intellihide, not fixed, not extended, 40 px icons,
    DOTS indicators, `transparency-mode` DEFAULT, `apply-custom-theme` false, multi-monitor on
  - Tiling Assistant draws an orange 5 px active-window hint (conflict for Phase 3, ADR-004)
  - Tools present: gjs, glib-compile-schemas, node 24, git, pidstat, xrandr, `.venv` python.
    Missing: shellcheck, eslint, sysprof, intel_gpu_top, powerprofilesctl
  - `gnome-shell --nested --wayland` available. `/sys/class/drm/card1/gt_act_freq_mhz` readable without root
- Proposal §8 (roadmap), §9 (tests), §10 (backup); `docs/architecture.md`

## Approach
1. **Repo** (user said yes; repo stays **private**, no remote, no push).
   `git init -b main` plus `.gitignore` (`.venv/`, `node_modules/`, `*.dconf`, backups,
   `docs/benchmarks/raw/`). The first commit happens only when the user asks.
2. **Full audit** by the auditor role: everything in `AGENT/agents/auditor.md`,
   including the protected keybinding lists, the live monitor layout, and the full dock
   and Tiling Assistant settings. Conflict candidates go to `docs/compatibility.md`.
3. **Scripts** in `src/scripts/` (`set -euo pipefail`):
   - `inspect-environment.sh`: read-only; reproduces the audit.
   - `backup.sh`: rule 02 §3 backup, plus a copy of our own extension directory if present.
   - `rollback.sh`: disables our UUID, removes our installed extension directory and cache,
     and prints (does not run) the per-subtree `dconf load` commands for review. It never
     loads `/org/gnome/` whole.
4. **Dev tooling** (approved in principle; ask again before installing): `package.json`
   with ESLint 9 as a devDependency and our own small flat config that follows GNOME Shell
   style (nothing copied, so no third-party entry); `shellcheck-py` into `.venv` via pip;
   one `src/scripts/check.sh` that runs every static check.
5. **Baseline benchmark** `src/scripts/benchmark.sh` (dev-only, no extension involved):
   idle 5 min and scripted window open/close, sampling `gnome-shell` CPU (`/proc/<pid>/stat`),
   RSS (`/proc/<pid>/status`), and GPU frequency (sysfs) at 1 Hz. Frame-time numbers
   need Sysprof or intel_gpu_top (apt installs). Asked as a separate decision; without them
   we report CPU/GPU-freq/RSS only and say so.
6. **Docs**: `docs/environment.md`, `docs/compatibility.md`, `docs/test-plan.md`
   (manual core checklist from rule 06 §3), `docs/third-party.md`, first benchmark file.

## Conflicts
None. Phase 0 changes nothing in the live session apart from writing a backup
directory under `$HOME/gnome-ui-backup-*`.

## Risks and rollback
| Risk | Likelihood | Impact | Mitigation / rollback |
|---|---|---|---|
| Backup misses something needed later | Low | Medium | Backup also lists `gnome-extensions list` and dock + tiling settings; rollback tested in T-005 |
| Benchmark disturbs the session | Low | Low | Dev script, user-run, read-only sampling |
| `rollback.sh` restores too much | Low | High | Script prints subtree `dconf load` commands for review; never runs a whole-tree load |

## Performance
No extension code. This phase produces the reference numbers that every later
phase is compared against (±10 % median/p95 per rule 05 §4).

## Out of scope
- Any GNOME Shell extension code; installing anything into `~/.local/share/gnome-shell/extensions/`.
- Changing any gsettings key.

## Tasks
| ID | Title | Depends on |
|---|---|---|
| T-001 | `git init -b main` (private, no remote) + `.gitignore` | — |
| T-002 | Full read-only audit → `docs/environment.md`, `docs/compatibility.md` | — |
| T-003 | Dev tooling: ESLint (GNOME 46 config) + shellcheck, project-local (ask before install) | T-001 |
| T-004 | `inspect-environment.sh`, `backup.sh`, `rollback.sh` | T-001, T-003 |
| T-005 | Run backup; dry-run and verify rollback; record in `docs/test-plan.md` | T-004 |
| T-006 | `benchmark.sh` + baseline run → `docs/benchmarks/2026-12-xx-baseline.md` | T-002, T-003 |

**Exit (rule 01 §4):** environment recorded; backup + rollback tested; baseline saved.

## Change log
- 2026-12-03: approved by the user. Small fixes during task breakdown: lint uses our own
  ESLint flat config (no copied GNOME config); rollback removes an installed *copy*
  (install is pack + `gnome-extensions install`, not a symlink); CPU sampled from `/proc`.
- 2026-12-03: per the user's approval policy, T-001, T-003 and T-006 run without prompts (pre-approved, project-local or read-only).
