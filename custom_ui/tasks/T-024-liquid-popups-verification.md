---
id: T-024
title: "Liquid popups verification: nested test script, lifecycle, journal, A/B, docs, user checklist"
plan: P-08
status: review
depends_on: [T-022, T-023]
---

# T-024: Liquid popups verification

## What
Turn the manual nested probes of T-022/T-023 into one repeatable test script, run the full
lifecycle and journal checks, compare idle cost with the Phase 1 numbers, update the docs,
and hand the user **one** checklist for what only eyes can judge. If T-023 was dropped, skip
every morph item and say so.

## Before you start
- Read `plan/P-08-liquid-popups.md` ("Performance", "Decisions for the user"),
  `docs/decisions/ADR-007-liquid-popups.md`, the Reports of T-018…T-023,
  `AGENT/rules/06-testing.md`, `tasks/README.md` (approval policy, FINAL GATE).
- Use `src/tests/nestedGeometry.js` as the template for the script (env guard, `probe`,
  `wait`, `assert`, `MainLoop`).
- Benchmarks: `docs/benchmarks/2026-12-04-phase1.md` is the comparison point;
  `src/scripts/benchmark.sh` and `src/scripts/bench_summary.py` produce the numbers (read
  their headers for options).

## Steps
1. New file `src/tests/nestedPopups.js` (test-only; run via `nested-ctl.sh gjs -m src/tests/nestedPopups.js`
   after `nested.sh --test`). It must `assert` each of these, printing `PASS <text>`:
   - **open, calendar**: after `dateMenu.menu.open(-1)`, at ~20 ms `box.scale_y < 1`; at 500 ms
     `box.scale_x === 1 && box.scale_y === 1` and `menu.actor._muteInput === false`.
   - **open, Quick Settings**: same checks; its BoxPointer is `menu._boxPointer` (`menu.actor` is a
     wrapper, ADR-007), so read `_muteInput` and `visible` there.
   - **content fade**: at ~20 ms the first child of the calendar glass has `opacity < 255`; at
     500 ms every child has 255.
   - **close** (calendar, then Quick Settings): after `close(-1)` and 500 ms: the BoxPointer
     (`menu.actor`, or `menu._boxPointer` for Quick Settings) has `visible === false`; glass
     scale 1, translation 0, children 255, `box.get_transition('scale-y') === null`.
   - **curve styles**: for each `popupCurve` value 0, 1, 2 (save the current value of
     `nested-ctl.sh get token-overrides` first, then e.g.
     `nested-ctl.sh set token-overrides "'{\"popupCurve\": 2}'"`: the value is a GVariant
     string, so the JSON sits inside single quotes; from the script use `GLib.spawn_sync` with
     an argv array, not a command line), open the calendar with `-1` and sample
     `box.scale_y` every ~8 ms for 300 ms. Assert: 0 (Springy) max > 1.02; 1 (Soft) max > 1;
     2 (Settle) max ≤ 1.0001; all end at exactly 1. Put the saved `token-overrides` value back afterwards.
   - **no animation requested**: `dateMenu.menu.open()` (no argument): at ~20 ms `scale_y === 1`.
     Then `close()`.
   - **module off**: `nested-ctl.sh set module-popups false` (run it from the script with
     `GLib.spawn_command_line_sync`), open with `-1`: at ~20 ms `scale_y === 1`. Back to true.
   - **Eco**: `quality-profile 'eco'` → at ~20 ms `scale_y === 1`. Back to `'balanced'`.
   - **morph (High)** (skip if T-023 dropped): open calendar, `_changeMenu(quickSettings.menu)`;
     at ~20 ms QS `box.translation_x !== 0`; at 500 ms `0`, calendar `actor.visible === false`.
   - **other popups untouched**: open a dock icon's context menu if it can be done from Eval;
     otherwise skip with `SKIP` and say why. Its glass `scale_y` at ~20 ms must be 1.
   - **disable mid-animation**: open calendar `-1`, at ~10 ms `gnome-extensions disable
     ubuntu-glass@Luma`; after 300 ms glass scale 1, translation 0, no `scale-y` transition;
     `BoxPointer.prototype.open` no longer contains our wrapper (open again: `scale_y === 1` at
     ~20 ms). Re-enable.
   Close every menu at the end; never leave the nested shell modal.
2. Run it twice in a row (second run proves nothing leaked from the first). Paste the output in
   the Log. Then the generic lifecycle (rule 06 §2): enable → open/close menus → disable →
   enable → disable; nested log: **no** errors or warnings from `ubuntu-glass`.
3. `bash src/scripts/check.sh` passes.
4. Performance (needs the live session, so it happens only after the FINAL GATE below):
   idle A/B with `benchmark.sh` against `docs/benchmarks/2026-12-04-phase1.md` (must be equal
   within noise: this feature adds no idle work), saved as `docs/benchmarks/<date>-liquid-popups.md`.
   Popup frame times (open/close calendar and Quick Settings 20×) only if the user allows a
   frame-time tool (Sysprof); otherwise write "not measured" in the Report.
5. Docs:
   - `docs/compatibility.md`: popups section from T-018 completed with what was verified
     (calendar, Quick Settings, AppIndicator menus if any are present), and the known limits
     (no concave neck; content may look stretched for a few frames during morph).
   - `docs/test-plan.md`: add `nestedPopups.js` and the manual checklist from step 6.
   - `docs/architecture.md`: §7 phase map row for P-08 (feature plan, phases 5/6).
   - `plan/P-08-liquid-popups.md`: append a Change log line with the outcome (do not change
     its status; the user does).
6. (Also merge the "Needs the user" items of T-025: the Glass Tweaks curve picker and morph switch.)
6. **One** checklist for the user in the Report ("Needs the user"), merging T-022 step 8 and
   T-023 step 11, plus:
   - Core set (`AGENT/rules/06-testing.md` §3): Super, Alt+Tab, workspace switch, app search,
     dock click/scroll/drag/pin, window buttons, resize, snap, fullscreen, readability.
   - Menus opened mid-animation (click the clock twice fast; open Quick Settings and press
     Escape at once), rapid open/close, AppIndicator tray menus, lock/unlock with a menu open.
   - "Liquid motion" slider at 0 → stock; at 1 → stronger stretch and overshoot.
   - Feel check for D1 (answered 2026-12-05: keep ≤ 220 ms): does the motion read as
     "liquid" at this length? If not, note it for a later rule change; do not change durations.
7. FINAL GATE (as in `tasks/README.md`): the only live step. Ask the user once whether to
   install the new build in the live session; on yes: back up (`backup.sh`), install, enable,
   journal check, step 4 benchmark, then hand over the checklist. On no or no answer: stop
   here; nothing live changes.

## Files allowed to change
- `src/tests/nestedPopups.js` (new, test-only)
- `docs/compatibility.md`, `docs/test-plan.md`, `docs/architecture.md`
- `docs/benchmarks/<date>-liquid-popups.md` (new, after the FINAL GATE only)
- `plan/P-08-liquid-popups.md` (Change log line only)

## Acceptance
- [x] `nestedPopups.js` passes twice in a row (output in the Log)
- [x] Lifecycle clean; nested journal has no errors/warnings from `ubuntu-glass`
- [x] `bash src/scripts/check.sh` passes
- [ ] Idle A/B equal to Phase 1 within noise: NOT RUN. The user said yes and the files are installed, but the running shell still has the old code until the user logs out and in (see Report)
- [x] Docs updated (step 5)
- [x] Report separates verified / checked statically / needs the user
- [ ] User confirmed the visual result

## Rollback
Live: `gnome-extensions disable ubuntu-glass@Luma`, or set `module-popups` false; then
`bash src/scripts/rollback.sh <backup dir>` if needed. Code: revert T-022/T-023.

## Log
- 2026-12-06: started. Files: `src/tests/nestedPopups.js` (new), docs (compatibility, test-plan, architecture), plan P-08 change log, this card. Nested only until the FINAL GATE. Rollback: delete the test file and the doc paragraphs.
- 2026-12-06: wrote `nestedPopups.js`; first runs failed for test reasons, not module reasons:
  (1) the card's override example `{"popupCurve": 2}` is ignored: `token-overrides` needs `{"tokenSchema": 2, "tokens": {"popupCurve": 2}}`;
  (2) a settings change regenerates the theme CSS and the restyle landed inside the next menu's first frames, so the glass jumped from 0.79 to 1 (looked like Soft/Settle had no animation). Fixed in the test with a 1.5 s wait plus one open/close after each change;
  (3) timers in the shell ran 30-60 ms late right after an open: the 20 ms checks retry until the sample was taken within 25 ms; the curve test samples per frame (`after-update`), 8 ms timers missed Soft's 0.3 % overshoot.
- 2026-12-06: run 1 and run 2 (consecutive, same nested shell): 36 PASS each, `ALL PASS`, exit 0 (outputs in `.nested/popups-run1.out`, `.nested/popups-run2.out`). Key lines:
  `popupCurve 0: max scale_y 1.0204`, `1: 1.0029`, `2: 1.0000` (all end at 1); morph calendar to QS: QS `translation_x` -755 at 20 ms, reverse +755; disable mid-open: `{"sx":1,"sy":1,"tx":0,"ty":0,"op":[255],"trans":false}`.
- 2026-12-06: lifecycle (`.nested/popups-lifecycle.sh`): enable, open/close calendar and QS, disable (calendar open gives scale_y 1, translation 0), enable, open/close, disable, enable: no `ubuntu-glass` error or warning in the nested log (only `[ubuntu-glass:modules] enabled/disabled` lines, 12 each). Three `Gjs-CRITICAL ... St.Widget already disposed` lines in that log come from my own scratch probe (a frame handler that read a widget it had just destroyed), not from the extension.
- 2026-12-06: `bash src/scripts/check.sh`: PASS eslint, shellcheck, metadata, schemas, unit-tests, pack. Nested shell stopped, `.nested/bus` removed.
- 2026-12-06: FINAL GATE asked once: user answered "Yes, install". `backup.sh` -> `/home/luma/gnome-ui-backup-20261206-005859`; `install.sh --live --confirm` exit 0; `gnome-extensions enable` (already active) no-op; State ACTIVE, Version 3; `journalctl --user -b --since <gate start>` has no line from `ubuntu-glass` and no gnome-shell error/critical. The live shell has the OLD code in memory (GNOME caches ES modules, and on Wayland only a new login loads the new files), so step 4 (A/B) was NOT run.

## Report
### Report: T-024
**Summary:** One repeatable nested script (`src/tests/nestedPopups.js`) now covers the liquid top-bar menus and passes twice in a row; lifecycle and `check.sh` are clean; docs updated. The user said yes at the FINAL GATE, so the new build is installed live (backup taken), but it is not running yet: it loads at the user's next login, so the idle A/B and the visual checklist are still open. T-025's "Needs the user" items are not merged (T-025 is not done).
**Files changed:** `src/tests/nestedPopups.js` (new), `docs/compatibility.md`, `docs/test-plan.md`, `docs/architecture.md`, `plan/P-08-liquid-popups.md` (Change log line), this card. Live: `~/.local/share/gnome-shell/extensions/ubuntu-glass@Luma` replaced by the new build.
**Deviations from the card:** the card's `token-overrides` example is wrong (needs `tokenSchema` and `tokens`); the "other popups" check uses a plain `PopupMenu` on a button instead of a dock icon menu; the 20 ms checks retry when the shell's timer runs late; curve sampling is per frame.
**Verified (nested shell, 1600x900, scale 1, output of two consecutive runs: 36 PASS each, ALL PASS):**
- Open, calendar and Quick Settings (`menu._boxPointer`): glass scale_y < 1 at ~20 ms (0.79 / 0.94-0.97), exactly 1 x 1 at 500 ms, input unmuted; content fade (first child opacity 0 at ~20 ms, all 255 at 500 ms); close: BoxPointer hidden, glass scale 1, translation 0, children 255, no `scale-y` transition.
- Curve styles per frame: Springy max 1.0204, Soft 1.0029, Settle 1.0000; all end at 1. Saved `token-overrides` restored.
- `open()` without animation, `module-popups` false and Eco: scale_y exactly 1 at ~20 ms.
- Morph (High), both ways: new glass translation -755 / +755 at 20 ms, old glass moves (calendar 604 px at ~100 ms), all identity and the old menu hidden at 500 ms.
- Plain `PopupMenu` outside the bar: scale_y 1. Disable 10 ms after opening: glass clean, `BoxPointer.open/close` identical to the stock functions, hook back after enable.
- Lifecycle enable/disable twice with menus in use: no `ubuntu-glass` errors or warnings. `check.sh` all PASS.
- Live (after the gate): backup `/home/luma/gnome-ui-backup-20261206-005859`; install exit 0; extension ACTIVE; no `ubuntu-glass` line and no gnome-shell error in the journal since the install.
**Checked statically only:** that the new files are what is on disk live (install output), not that the running shell uses them; AppIndicator tray menus (none in the nested shell); keyboard handling and reduced motion (code paths, covered by unit tests only).
**Not run:** step 4 idle A/B (`benchmark.sh` vs `docs/benchmarks/2026-12-04-phase1.md`; no `docs/benchmarks/<date>-liquid-popups.md` written) because the live shell still runs the old code until the user logs out and in; I did not log the user out. Popup frame times: not measured (no frame-time tool allowed).
**Findings worth a look:** after a settings change (profile, token override) the first menu open can skip its animation because the CSS regeneration restyle lands in its first frames. Test-side workaround only; the module was not changed (outside this card). If it is noticeable when moving the "Liquid motion" slider or the curve picker, it is a candidate follow-up.
**Needs the user (one checklist):**
Log out and in once so the new build loads, then:
- [ ] Calendar and Quick Settings visibly grow out of the bar under their button, overshoot a little and settle; content appears just after the glass; close looks pulled back up. Nothing flickers, jumps at the end or is cut off.
- [ ] Super+V (calendar), arrow keys and Escape in menus work as before; clicking a menu item right after opening works.
- [ ] Reduced motion on (Settings > Accessibility > Seeing > Reduce Animation): menus appear without our motion, like stock.
- [ ] On High: sweeping the pointer along the bar with a menu open looks like one piece of glass moving and reshaping; menu content is not seen stretched for long; nothing flickers; the menu under the pointer ends open; keyboard Left/Right between menus as before. The morph moves the glass about 755 px, beyond the 200 px of the ADR-007 clipping test and not screenshotted: check the shadow edge and clipping on the Quick Settings / calendar swap.
- [ ] Menus opened mid-animation: click the clock twice fast; open Quick Settings and press Escape at once; rapid open/close; AppIndicator tray menus; lock/unlock with a menu open.
- [ ] "Liquid motion" slider at 0 gives stock motion, at 1 a stronger stretch and overshoot.
- [ ] Core set (rule 06 §3): Super, Alt+Tab, workspace switch, app search, dock click/scroll/drag/pin, window min/max/close, resize from edges, snap, fullscreen, text readability on light and dark wallpaper.
- [ ] D1 feel: does the motion read as "liquid" at <= 220 ms? If not, note it for a later rule change; durations were not changed.
- [ ] After that login, tell me and I run the idle A/B (step 4); it needs the Glass extension active and the machine idle.
**Rollback:** `gnome-extensions disable ubuntu-glass@Luma`, or `gsettings set org.gnome.shell.extensions.ubuntu-glass module-popups false` (stock menu motion at once), or `bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261206-005859`. Code: revert T-022/T-023.
**Open issues / offers:** T-025's checklist items to merge once it is done; no commit made (none requested).
