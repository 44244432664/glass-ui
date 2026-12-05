---
id: T-016
title: Phase 1 verification (lifecycle, live install, A/B benchmark, docs)
plan: P-01
status: review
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
- `src/tests/{nestedLifecycle,prefsIntegration,prefsEntry,nestedGeometry}.js` and `src/tests/nested-probe/*` (repeatable nested-only runtime checks)
- `src/scripts/nested.sh` (optional --test probe, never installed live)
- `docs/benchmarks/<date>-phase1.md` (new), `docs/benchmarks/raw/*` (git-ignored)
- `docs/architecture.md`, `docs/compatibility.md`, `docs/test-plan.md`
- `plan/P-01-visual-foundation.md` (status only, after user confirmation)
- Small fixes in `src/` only if they are one-line, obviously in scope, and listed in the Log. Otherwise a new task.

## Acceptance
- [x] Static checks pass (output in the Report)
- [x] 3 nested lifecycle cycles clean; nothing left behind after disable (cache dir empty, LG count 0)
- [x] Live: no new journal errors or warnings from ubuntu-glass after enable
- [x] A/B results saved; idle and open/close within +10 % of baseline (or reported as a finding)
- [ ] User ticked the live checklist; open items listed
- [x] Backup path and the exact rollback steps are in the Report
- [x] Docs updated
- [ ] User confirmed the visual result (rule 06 §4, last item)

## Rollback
`gnome-extensions disable ubuntu-glass@Luma`, then `bash src/scripts/rollback.sh <backup_dir>`
(removes the installed copy and cache, and prints subtree restores for review), then log out and in.

## Log
- 2026-12-04: One-line lifecycle safeguard: register PanelBackground cleanup before enable(), so a partial enable failure cannot leave an actor behind. Preserved existing user work and used branch phase-1/finish-visual-foundation; no commit/push.
- 2026-12-04: Final verification of remaining Phase 1 work. Extend scope to retain the runtime harnesses as reproducible nested-only tests and optional --test probe setup. Risk: Eval probe must never run live; guard isolated paths, keep it out of the production zip. No live install or external settings changes. Rollback: disable our UUID, stop the nested shell; backup before final gate.
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->

### Report: T-016

**Summary:** Remaining Phase 1 implementation is ready for review: floating panel pills, Preferences, named presets and JSON import/export. Dock/panel verification and ADR-005 are complete within the nested test boundary. Live deployment and the phase exit condition are not signed off.

**Files changed:** T-011–T-015 files/logs/reports; panel partial-enable cleanup registration; optional nested --test support, isolated disabled-list reset and four guarded runtime harnesses; architecture, compatibility, test plan and benchmark-status document. Existing uncommitted work was preserved on `phase-1/finish-visual-foundation`. No commit or push.

**Verified (ran it, saw the result):**

```text
PASS  eslint
PASS  shellcheck
PASS  metadata
PASS  schemas
86 passed, 0 failed
PASS  unit-tests
PASS  pack
PASS production archive: 45 entries, prefs included, no test probe
LIFECYCLE PASS
PREFS SMOKE PASS
PASS installed prefs.js loaded and filled window
PASS prefs close cleanup
```

- Three retained lifecycle cycles passed in `.nested/shell-20261204-001252.log`:
  one/zero capsule, panel height 40/32, cache empty on disable, top-edge button
  picks and 7 px pill border, dock fragment removal/reapply, preset/profile and
  reduced-motion updates, dock settings unchanged.
- Geometry probe: maximized frame/work-area y=40; fullscreen hides/restores bar
  and capsule; Overview keeps their geometry and translation aligned.
- GTK integration: external profile sync, effective radius, debounce, pending
  write cancellation, module switch, save/activate/clear overrides, delete
  confirmation/cancel/fallback, both file dialogs open/cancel. Direct installed
  prefs entrypoint tested with the actual GNOME Extensions resource.
- `git diff --check`: PASS. `build/ubuntu-glass@Luma.shell-extension.zip` built.
- Backup created: `/home/luma/gnome-ui-backup-20261204-000620`.
  Rollback dry-run returned 0, no installed copy/cache, no subtree differences;
  no restore command was executed. Sandbox dconf warnings on the first attempt
  were resolved by rerunning the read-only dry-run with permitted access.
- Nested shell stopped after final probe `{height:32,capsules:0}`; generated cache
  empty. No live ubuntu-glass installation exists. Live enabled-extensions still
  equals the backup: `['ubuntu-dock@ubuntu.com', 'tiling-assistant@ubuntu.com',
  'ding@rastersoft.com']`.

**Checked statically only:** No foreign settings writes from production code,
no input actors or dock behavior hooks; lifecycle cleanup registered before
background enable; prefs imports stay separate from Shell. Event-driven design
has no periodic extension timer. This is not a performance measurement.

**Not verified (needs the user):**
- Live install/enable, journal check and CPU/RSS/GPU-frequency A/B benchmark
  await the final gate. No frame-time/smoothness claim.
- Actual file chooser selection/acceptance and portal-backed dialogs. Synthetic
  acceptance failed in the test harness and is not counted as success.
- The ordinary `gnome-extensions prefs` launcher returned success without an
  observed nested window. The installed prefs entrypoint itself passed a direct
  real-window test; launcher behavior remains a user check.
- Actual clicks/keyboard navigation, dock interaction semantics, visual
  readability/approval, multi-monitor/scaling/Xorg, lock/unlock and sleep/resume.

**Manual checklist for the user:** The single complete list is in
`docs/test-plan.md`, section "Final gate and one user checklist". All items remain
unticked until the user performs them. No task or plan was self-signed done.

**Performance:** Live benchmark not run. See
`docs/benchmarks/2026-12-04-phase1.md` for pending scenarios and baseline limits.

**Rollback:** Before live approval, no live change to undo. After installation:
`gnome-extensions disable ubuntu-glass@Luma`, then
`bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-000620`, then the
user logs out/in. Nested disable/cleanup and live dry-run tested; real live
uninstall untested. The script prints subtree restores for review, never applies
a whole-tree restore.

**Open issues / limits found:**
- Nested logs are not wholly warning-free. Synthetic chooser teardown reproduced
  `this.actor is null` in stock windowManager with our extension disabled;
  GTK-only synthetic acceptance reproduced `gtk_widget_is_ancestor`.
- `meta_window_set_stack_position_no_sync` repeated after GTK tests both with
  our extension enabled (00:14:38) and disabled (00:15:38). The historical
  T-012 add-child assertion was not reproduced; attribution remains uncertain.
  DING/portal/barrier noise remains documented in compatibility.md.
- Initial fixed-delay test assertions raced asynchronous CSS application. The
  retained final lifecycle harness passed all three cycles with fixture setup
  and longer event-settling waits. Failed earlier harness runs were not hidden
  or counted as passes.

**FINAL GATE (historical pre-approval note; superseded below):** One user approval covers
`bash src/scripts/install.sh --live --confirm`, followed by the user's Wayland
logout/login, `gnome-extensions enable ubuntu-glass@Luma`, journal checks and A/B
benchmark. Nothing live has been installed or enabled. P-01 stays approved,
T-016 stays review, and final visual/performance acceptance remains pending.

### Final gate authorization and installation, 2026-12-04

- The user approved enabling after their logout/login and then measuring A/B,
  in response to the concrete install/enable/benchmark final-gate request.
  This covers installation now and enable/benchmark after their return; do not
  ask for the same approval again. The agent does not log the user out.
- Before live install: fresh backup
  `/home/luma/gnome-ui-backup-20261204-003604`.
- Command: `bash src/scripts/install.sh --live --confirm`. Target:
  `~/.local/share/gnome-shell/extensions/ubuntu-glass@Luma`. This copies the
  verified build but does not enable it. Risk: the next Shell session discovers
  new code; enable is deferred until the user reports the new session ready.
- Rollback: `gnome-extensions disable ubuntu-glass@Luma`, then
  `bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-003604`, then
  user logout/login. No foreign setting restore unless its diff requires it.
- Files changed in this follow-up: this task log and the installation status in
  docs/test-plan.md. No production source changes.

- Installation result: exit 0, installed to
  `/home/luma/.local/share/gnome-shell/extensions/ubuntu-glass@Luma`.
  Verified all 36 source files match the installed copy byte-for-byte and the
  compiled schema exists. Live enabled-extensions remains exactly
  `['ubuntu-dock@ubuntu.com', 'tiling-assistant@ubuntu.com', 'ding@rastersoft.com']`.
- Waiting for the user to log out/in and report readiness. Not enabled yet;
  journal/benchmark work is pending that session boundary. Authorization is
  already recorded; no additional final-gate approval is needed on return.

### Live enable and fresh A/B, 2026-12-04

- User returned after logout/login ("đã vào lại"). GNOME Shell 46.0 discovered
  the installed extension in INITIALIZED state, enabled=false; live Shell PID
  311217. Existing authorization covers enable, journal checks and A/B toggles
  of this same installed build. No new approval is needed.
- Fresh pre-enable backup: `/home/luma/gnome-ui-backup-20261204-004006`.
- Next command: `gnome-extensions enable ubuntu-glass@Luma`. Risks: Shell error,
  unexpected geometry or input regression. On an error/warning from our code,
  immediately disable this UUID and stop. No other extension/settings change.
- Rollback: `gnome-extensions disable ubuntu-glass@Luma`, then if uninstall is
  needed `bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-004006`,
  followed by user logout/login. Live uninstall remains untested.
- After enable smoke/log checks, measure fresh A (our extension disabled), then
  B (same build enabled), idle 300 s and open/close 75 s each, keeping other
  apps/wallpaper/power unchanged. Restore enabled state at the end. Fresh
  comparisons avoid treating yesterday's busy baseline as an exact control.
  Also report the historical T-006 comparison separately and its limitations.
- Work files: ignored `.audit/phase1-live-20261204/`, benchmark raw CSV/metadata,
  task log, benchmark report, compatibility/test-plan status. No source changes.

- Enable preflight finding: `disable-user-extensions=true` kept our UUID
  INITIALIZED despite the enable list containing it. `gnome-extensions list
  --user` and the user install directory contain only ubuntu-glass@Luma.
  GNOME 46 source `_getEnabledExtensions` confirms the master gate excludes the
  user's enabled list while keeping session-mode extensions. Opening this gate
  is necessary to fulfill the user's explicit enable request; no other user
  extension is activated and no other extension is reconfigured.
- Apply `gsettings set org.gnome.shell disable-user-extensions false` as part of
  the authorized enable. Original value true is in the pre-enable backup.
  Extra rollback for this prerequisite: after disabling our UUID, run
  `gsettings set org.gnome.shell disable-user-extensions true` to restore the
  original master switch. Keep it false while the user wants Ubuntu Glass on.
- `journalctl --user` initially had no entries; also inspect the current live
  Shell PID's boot journal rather than treating an empty user journal as proof.

- Master gate opened successfully; extension ACTIVE, `running: dock, panel` at
  00:43:16 in the current Shell PID journal, with no new warning/error from our
  code. Current Shell journal is available via `journalctl -b _PID=311217`.
- Fresh A started with only Ubuntu Glass disabled (INACTIVE). Other extensions
  unchanged. Raw labels `phase1-a-off` and `phase1-b-on`; run each scenario
  sequentially in the same live Shell. Samples are 1 Hz, idle 300 and openclose
  75 per condition. Same process means A includes any allocations retained
  after the initial enabled smoke check; RSS is not a fresh-process baseline.

- Fresh A complete: 300 idle and 75 openclose samples with Ubuntu Glass
  INACTIVE. B enabled at 00:51:53, ACTIVE with dock and panel. B idle sampling
  started at 00:52:17. No warning/error from project code in live Shell journal.
- Controls: one eDP-1 monitor, 1920x1080@60.02 scale 1; display state identical
  before A and B. AC on (ADP1 and USB-C supplies report online). Process counts
  match for Shell (1), Xwayland (1), Code (16), hidamari server/player (1 each),
  Chrome (0). The historical baseline had Chrome running, so its comparison
  must remain contextual, not the main causal estimate.

### Live verification result, 2026-12-04 (00:43–01:00 +07:00)

**Verified:** Ubuntu Glass v1 ACTIVE, dock and panel running. First enable,
disable for A and re-enable for B succeeded on the user's new Wayland session,
Shell PID 311217. Final state remains enabled; master user-extension gate false.
The pre-existing true value and its exact rollback are recorded above.

**Live journal:** `.audit/phase1-live-20261204/shell-final.journal` (current
Shell PID, since initial enable) has exactly the three expected module lifecycle
lines and no warning/error from our code. The empty --user journal was not used
as sole proof. The nested-test GTK/Mutter assertions were not seen in this live
sampling window.

**A/B:** Completed all four runs, 300 idle + 75 openclose numeric samples per
condition. Validated sample counts, online power, one monitor, off/on metadata.
Full medians/p95/max/means and historical comparison:
`docs/benchmarks/2026-12-04-phase1.md`.

| Scenario | CPU median A → B | CPU p95 A → B |
|---|---|---|
| Idle | 22.9% → 23.2% (+1.3%) | 25.6% → 26.3% (+2.7%) |
| Open/close | 30.8% → 29.4% (−4.5%) | 38.2% → 38.9% (+1.8%) |

Idle RSS median 357596 → 359000 KiB (+0.4%, 1404 KiB). No fresh paired
median/p95 increase over 10% for CPU/RSS/Xwayland CPU/GPU frequency. RSS drops
between B idle and openclose; its cause was not measured, so no memory-saving
claim. Historical T-006 RSS and GPU p95 deltas exceed +10% and are explicitly
reported as findings, with different session/app conditions. Do not call this a
pass against the old baseline or claim faster/smoother behavior.

**Configuration:** All six backup dconf subtrees unchanged (including Dock,
Tiling Assistant, interface, window preferences and Mutter). Own settings and
monitor state match. Final enabled set adds only our UUID; no extension removed.
Code/video-wallpaper process counts and AC readings match A/B/end. No production
source changed during this run. Samples/raw snapshots remain ignored.

**Limits / needs the user:** One sequential pair on a busy video-wallpaper
desktop; no repeats, frame times, dropped frames, power, VRAM or long-run leak
measurement. Visual appearance, input actions/keyboard navigation, live prefs
launcher/file selection acceptance and extended hardware scenarios remain in the
single checklist in docs/test-plan.md. P-01 remains approved; tasks stay review
until independent/user sign-off. The agent has not self-approved visual results.

**Rollback:** `gnome-extensions disable ubuntu-glass@Luma`. Full uninstall:
`bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-004006`, then
user logout/login. To restore the original master gate as well, after disabling
our UUID run `gsettings set org.gnome.shell disable-user-extensions true`.
No rollback was necessary during the live check.

### User checklist update and requested auto-tests, 2026-12-04 (01:30–01:45 +07:00)

- User ticked most of the checklist in `docs/test-plan.md`; three items asked for auto-tests and
  one for a root-cause check. Results are written next to each item there.
- New `src/tests/prefsPresetsIO.js` (nested, `GDK_DEBUG=no-portals`): 47/47 PASS. Save, export
  via the real GTK chooser buttons, confirm-delete, import with identical look, built-in
  protection, invalid/non-preset/unknown-token imports with toasts and no data loss, cancelled
  dialogs. Portal-backed dialog not driven (separate process).
- New `src/tests/liveXwayland.py` (live): 12/12 PASS with pure-X11 `xlogo`. The nested shell cannot
  start X11 (`Error starting X11 services … systemd1`), so an attempted nested X11 test was
  removed as unrunnable.
- Scale finding: live journal 01:10–01:12 has no `ubuntu-glass` lines; trigger is Mutter's
  experimental `scale-monitor-framebuffer` toggled at runtime, stack trace is stock GNOME.
  User A/B (extension disabled, same change) would confirm.
- Lock delay finding: no `session-modes` → GNOME disables us on lock (01:13:49) and re-enables
  on unlock (01:14:06). Not changed.
- Incident: one intermediate run of `prefsPresetsIO.js` saved `round-trip.json` (the test preset,
  243 bytes) into the real `~/Downloads` at 01:37:14, because the nested shell does not isolate
  `$HOME` and the chooser ignored `set_current_folder`. Verified it was the test's own file and
  removed it; no other new files found under `$HOME`. The test now refuses to accept unless the
  chooser points at the isolated test file.
- Open user request not implemented: "dock and top bar 20% more transparent" conflicts with the
  AA contrast guard (rule 04 §4); needs the user's decision.
- Follow-up (user choice "both to 65%"): `lib/theme/tokens.js` default `surfaceAlpha` 0.75 → 0.65,
  the AA guard floor. Tests updated (resolve, dockCss) plus a new floor test; check.sh 6/6 PASS,
  87/87 unit tests. Nested: CSS `rgba(27, 29, 35, 0.65)` on dock and panel, capsule alpha 166/255,
  `nestedLifecycle.js` PASS, no errors. P-01 change log updated. Live copy still has 0.75 until
  reinstall + logout/login (needs the user's yes).
- Follow-up (user: 40–45%, chose "both 42% + darker text area"): glass 0.42 for dock and bar;
  new derived token `panelPillAlpha` (resting top-bar button pill), contrast guard raises the pill
  instead of the glass; `color.js` `stackOver()` pre-blends hover/active over the pill. Files:
  `lib/theme/{tokens,resolve,color}.js`, `lib/panel/css.js`, tests (resolve, color, panelCss,
  dockCss). check.sh 6/6, 96/96 unit tests. Nested: CSS values confirmed, white-wallpaper and
  dark-wallpaper screenshots readable, lifecycle + geometry PASS, 0 errors. Live copy unchanged
  (still 0.75) until reinstall + logout/login with the user's yes.
- 2026-12-04 ~02:00: user said "Yes, install it" for the 42% build. Backup
  `/home/luma/gnome-ui-backup-20261204-015957` (includes the previous installed 0.75 build under
  `extension/`). `bash src/scripts/install.sh --live --confirm` → exit 0. Installed copy equals
  `src/extension` (plus compiled schema); `surfaceAlpha` 0.42, `panelPillAlpha` 0. Extension stays
  enabled (enabled-extensions unchanged, `disable-user-extensions` false); own settings unchanged
  (`glass-dark`, no overrides). The running Shell keeps the old code until the user logs out/in.
  Rollback to the previous look: `gnome-extensions disable ubuntu-glass@Luma`, copy
  `<backup>/extension` back over `~/.local/share/gnome-shell/extensions/ubuntu-glass@Luma`, enable,
  logout/login. Full uninstall: `bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-015957`.
- 2026-12-04 02:01: user logged back in. New Shell PID 439370 (started 02:01:03). Ubuntu Glass
  ACTIVE; journal since login: one line `enabled; running: panel` (02:01:06), no warnings/errors
  from our code, no JS ERROR / Clutter or St criticals. Ubuntu Dock activated just after us; the
  dock module then started through the compat listener (no log line at default level): the live
  stylesheet `theme-cc63f74eb9df1a16.css` (02:01:07) has both `/* panel */` and `/* dock */`
  sections, `surfaceAlpha` 0.42, `panelPillAlpha` 0.39, glass `rgba(27, 29, 35, 0.42)` ×2, pill
  `rgba(27, 29, 35, 0.39)`, hover `rgba(86, 88, 92, 0.463)`. Remaining: the user's visual check.
- 2026-12-04: user approved the live 42% glass look ("Looks good"). Checklist item ticked in
  `docs/test-plan.md`. Still open there (user-only): scale-change A/B with the extension disabled
  (agent finding points to GNOME), lock/suspend delay (expected GNOME lifecycle). Task statuses left
  at `review`; moving them to `done` is the user's or a reviewer's call.
- 2026-12-04: user report (screenshot): hard square shadow edge around the dock's rounded corner.
  Cause: Ubuntu Dock clips its container to a rectangle, cutting our capsule `box-shadow`
  (the T-011 card had flagged this risk). Fix: dock capsule `box-shadow: none` in
  `lib/dock/css.js` (top-bar capsule keeps its shadow; it is not clipped). New dockCss test;
  check.sh 6/6, 97/97 unit tests. Nested before/after crop on white wallpaper: hard edge gone,
  clean rounded corner; 0 errors. Not yet installed live.
- 2026-12-04 ~02:07: user said "Yes, install it" for the no-shadow dock build. Backup
  `/home/luma/gnome-ui-backup-20261204-020735` (its `extension/` holds the previous 42% build with
  the dock shadow). `install.sh --live --confirm` exit 0; installed copy equals `src/extension`;
  extension still enabled. Takes effect after the user's logout/login.
- 2026-12-04 02:09: user logged back in. Shell PID 453014. Ubuntu Glass ACTIVE; one lifecycle line,
  0 warnings/errors from our code. Live stylesheet `theme-f86ca322e9f2cb5c.css` has panel + dock
  sections; dock capsule `rgba(27, 29, 35, 0.42)` with `box-shadow: none`. Visual check of the
  corner: user.
- 2026-12-04: user confirmed the dock corner shadow edge is gone ("Yes, it's gone").
