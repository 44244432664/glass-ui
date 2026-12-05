---
id: T-016
title: Phase 1 verification (lifecycle, live install, A/B benchmark, docs)
plan: P-01
status: approved
depends_on: [T-011, T-013, T-015]
---

# T-016: Phase 1 verification

## What
Prove Phase 1 meets its exit condition ("all dock interactions intact; no new shell
errors"; rule 01 §4) and the definition of done (rule 06 §4). Then, **with the user's explicit
yes at each step**, install it in the live session, compare idle and open/close numbers with the
T-006 baseline, and hand the user the manual checklist. No new features; fix only small
defects found here (anything bigger becomes a new task).

## Before you start
- Read `AGENT/rules/06-testing.md` (all), `AGENT/rules/02-safety.md` §2–4, `AGENT/rules/05-performance.md` §4–5,
  `AGENT/agents/reviewer.md`, `docs/test-plan.md`, and the T-006 baseline in `docs/benchmarks/`.
- Every earlier P-01 task is in `review` or `done`.

## Steps
1. **Static:** `bash src/scripts/check.sh`. All PASS. Paste the output into the Report.
2. **Nested lifecycle (pre-approved):** 3 cycles of the full sequence:
   ```bash
   C=src/scripts/nested-ctl.sh
   bash $C gnome-extensions disable ubuntu-glass@Luma && bash $C gnome-extensions enable ubuntu-glass@Luma
   bash $C set module-dock false; bash $C set module-dock true
   bash $C set module-panel false; bash $C set module-panel true
   bash $C set active-preset "'subtle'"; bash $C set active-preset "'glass-dark'"
   bash $C set quality-profile "'eco'"; bash $C set quality-profile "'balanced'"
   bash $C gsettings set org.gnome.desktop.interface enable-animations false
   bash $C gsettings set org.gnome.desktop.interface enable-animations true
   ```
   After the final `disable`: `ls .nested/cache/ubuntu-glass/` is empty, and in nested Looking Glass
   `Main.layoutManager.uiGroup.get_children().filter(a => (a.style_class ?? '').includes('ubuntu-glass')).length`
   is `0`, and `Main.panel.height` equals the stock value you noted before
   the first enable. The log has no `JS ERROR` / `CRITICAL` / `TypeError` from ubuntu-glass.
3. **Nested core checklist.** Check what you can by script and Looking Glass; the visual remainder goes to the handoff list: rule 06 §3 "Core" items that work in a nested
   shell (Super, app search, workspace switch, dock click/scroll/drag/pin, window buttons,
   resize, snap, fullscreen). Readability on a light wallpaper: set a light background in the
   nested session (`nested-ctl.sh gsettings set org.gnome.desktop.background picture-uri-dark
   'file:///usr/share/backgrounds/<a light image that exists>'`) and check that bar and dock text is readable.
4. **Backup (rule 02 §3):** `bash src/scripts/backup.sh`; record the path.
   Write in the Report the exact rollback: `bash src/scripts/rollback.sh <backup_dir>` then log out/in.
5. **FINAL GATE, step 1 of 1 (the only approval in the whole project).** Before this step, the
   agent has finished and self-verified everything (steps 1–4 and all earlier tasks), and tells the
   user: what will be installed, the backup path, and the rollback steps. Show: `bash src/scripts/install.sh --live --confirm`. It copies the
   extension into `~/.local/share/gnome-shell/extensions/ubuntu-glass@Luma`, and nothing is enabled.
   The user's single "yes" covers install **and** enable (the commands below), plus the A/B benchmark in step 7.
   Wayland needs a logout/login to discover a new extension: the user does that, then the agent continues.
   If the user answers "no" or says nothing, stop here: nothing is installed.
6. Enable (covered by the same yes), after the user logged back in:
   `gnome-extensions enable ubuntu-glass@Luma`. Undo: `gnome-extensions disable ubuntu-glass@Luma`.
   Record the start time, then check:
   `journalctl --user -b --since "<start time>" | grep -Ei 'gnome-shell|mutter|ubuntu-glass'`.
   Any new error or warning from our code = **fail** (disable, report, stop).
7. **A/B benchmark (same conditions as the baseline: AC, same wallpaper, monitors, apps closed):**
   ```bash
   bash src/scripts/benchmark.sh --scenario idle --label phase1
   bash src/scripts/benchmark.sh --scenario openclose --label phase1
   .venv/bin/python3 -I src/scripts/bench_summary.py docs/benchmarks/raw/<date>-phase1-idle.csv docs/benchmarks/raw/<baseline>-idle.csv
   .venv/bin/python3 -I src/scripts/bench_summary.py docs/benchmarks/raw/<date>-phase1-openclose.csv docs/benchmarks/raw/<baseline>-openclose.csv
   ```
   Write `docs/benchmarks/<YYYY-MM-DD>-phase1.md` (conditions, both tables with Δ vs baseline,
   limitations). A median or p95 worse than baseline by > 10 % in either scenario is a finding:
   report it honestly. Don't explain it away.
8. **User's live checklist:** put the full core checklist and the relevant extended items from
   `docs/test-plan.md` into the Report as `- [ ]` items. Include: both monitors (eDP-1 + HDMI-1)
   with a dock on each; lock/unlock (extension disables and re-enables; the bar and dock come
   back styled); sleep/resume; Terminal, VS Code, Chrome, Files, Settings; AppIndicator icons;
   reduced motion on/off; dark and light wallpaper readability. The user ticks them.
9. **Docs:** update `docs/architecture.md` (anything that changed), `docs/compatibility.md`
   (all findings), `docs/test-plan.md` (Phase 1 results summary), and set
   `plan/P-01-visual-foundation.md` status `done` **only after** the user confirms the visual result.
10. **Report** per `AGENT/templates/report.md`, with clear sections: Verified (by you, with output),
    Checked statically, Not verified / needs the user. Then status → `review`. A separate reviewer
    (or the user) moves it to `done`.

## Files allowed to change
- `docs/benchmarks/<date>-phase1.md` (new), `docs/benchmarks/raw/*` (git-ignored)
- `docs/architecture.md`, `docs/compatibility.md`, `docs/test-plan.md`
- `plan/P-01-visual-foundation.md` (status only, after user confirmation)
- Small fixes in `src/` only if they are one-line, obviously in scope, and listed in the Log. Otherwise a new task.

## Acceptance
- [ ] Static checks pass (output in the Report)
- [ ] 3 nested lifecycle cycles clean; nothing left behind after disable (cache dir empty, LG count 0)
- [ ] Live: no new journal errors or warnings from ubuntu-glass after enable
- [ ] A/B results saved; idle and open/close within +10 % of baseline (or reported as a finding)
- [ ] User ticked the live checklist; open items listed
- [ ] Backup path and the exact rollback steps are in the Report
- [ ] Docs updated
- [ ] User confirmed the visual result (rule 06 §4, last item)

## Rollback
`gnome-extensions disable ubuntu-glass@Luma`, then `bash src/scripts/rollback.sh <backup_dir>`
(removes the installed copy and cache, and prints subtree restores for review), then log out and in.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
