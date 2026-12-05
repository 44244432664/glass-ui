---
id: T-018
title: "Spike: popup hook, bézier curve and geometry probes in the nested shell → ADR-007"
plan: P-08
status: done      # P-08 approved by the user 2026-12-05
depends_on: []
---

# T-018: Spike — popup hook, curve and geometry probes (nested) → ADR-007

## What
Before any feature code, measure in the **nested** shell the five facts the liquid-popup code
relies on, and write them down as ADR-007. No production code changes in this task.

The five questions:
1. **Curve.** Does `transition.set_cubic_bezier_progress()` exist in GJS on GNOME 46, and does
   a curve with y1 > 1 (`0.38, 1.21, 0.22, 1`) really overshoot?
2. **Geometry timing.** When our wrapper runs right after GNOME's `BoxPointer.open()`, does the
   glass box (`boxPointer.bin.get_child()`, i.e. `menu.box`) already have its correct on-screen
   position and size? On the **first** open of a menu too? If not, does a one-shot
   `notify::allocation` handler give the right values before the first frame?
3. **Switch order.** When moving between top-bar menus, is `open(FADE)` of the new menu really
   called **before** `close(FADE)` of the old one?
4. **Clipping.** The BoxPointer paints through an offscreen texture. Is the glass clipped
   when it is scaled to 1.1 or translated by ±200 px?
5. **Other overrides.** Does any enabled extension (in the user's real session list, read-only)
   override `BoxPointer.open/close`?

## Before you start
- Read `plan/P-08-liquid-popups.md` (all of it), `tasks/README.md` (approval policy, pitfalls,
  commands), `src/tests/nestedGeometry.js` (how test scripts talk to the nested shell through
  the `Eval` D-Bus method).
- `Eval` runs your code with `await eval(code)` inside `ui/shellDBus.js`. In scope: `Main`,
  `GLib`, `Gio`, `Meta`, `Shell`, `global`. For other libraries use the helper `gi()` below.
  Wrap multi-step code in `(async () => { ... })()`; the result must be JSON-serialisable.
- GNOME facts (from the 46.0 sources): `PopupAnimation = {NONE: 0, SLIDE: 1, FADE: 2, FULL: -1}`.
  `menu.open(-1)` opens with the full animation; `menu.open()` with no argument opens with
  **no** animation. `Main.panel.statusArea.dateMenu.menu` is the calendar,
  `Main.panel.statusArea.quickSettings.menu` is Quick Settings.

## Steps
1. Start the nested shell in test mode (it enables the Eval probe, nested only):
   ```bash
   bash src/scripts/nested.sh --test     # run in the background; wait until the panel is up (~10 s)
   ```
   Check that our extension is enabled there: `bash src/scripts/nested-ctl.sh gnome-extensions list --enabled`.
2. Create `src/tests/nestedPopupProbe.js` (test-only, never packed). Copy the header of
   `src/tests/nestedGeometry.js` (the env guard, `bus`, `probe`, `wait`), then run the probes
   below in order and `print()` each result as JSON. Use this helper at the start of every
   probe's code string to get libraries:
   ```js
   const GI = 'const gi = async n => globalThis.imports?.gi?.[n] ?? (await import(`gi://${n}`)).default;';
   ```
   **Probe A, curve:**
   ```js
   probe(`${GI} (async () => {
       const St = await gi('St'); const Clutter = await gi('Clutter'); const Graphene = await gi('Graphene');
       const a = new St.Widget({width: 10, height: 10, opacity: 1});
       Main.uiGroup.add_child(a);
       a.ease({scale_y: 2, duration: 400, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
       const t = a.get_transition('scale-y');
       const hasBezier = typeof t?.set_cubic_bezier_progress === 'function';
       if (hasBezier)
           t.set_cubic_bezier_progress(new Graphene.Point({x: 0.38, y: 1.21}), new Graphene.Point({x: 0.22, y: 1}));
       const samples = [];
       for (let i = 0; i < 25; i++) {
           await new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 20, () => { r(); return GLib.SOURCE_REMOVE; }));
           samples.push(Math.round(a.scale_y * 1000) / 1000);
       }
       a.destroy();
       return {hasBezier, max: Math.max(...samples), last: samples.at(-1), samples};
   })()`)
   ```
   Expected if it works: `hasBezier: true`, `max` > 2.0, `last` = 2. Repeat once with
   `Clutter.AnimationMode.EASE_OUT_BACK` and no bézier call, and record its `max` too (fallback).

   **Probe B, geometry timing + switch order** (temporarily wraps `open`/`close` in the
   nested shell only; restored at the end of the step):
   ```js
   probe(`(async () => {
       const BP = await import('resource:///org/gnome/shell/ui/boxpointer.js');
       const proto = BP.BoxPointer.prototype;
       const state = {origOpen: proto.open, origClose: proto.close, log: [], pending: []};
       const rect = a => { const e = a.get_transformed_extents(); return {x: Math.round(e.origin.x), y: Math.round(e.origin.y), w: Math.round(e.size.width), h: Math.round(e.size.height)}; };
       proto.open = function (animate, onComplete) {
           state.origOpen.call(this, animate, onComplete);
           if (!this.has_style_class_name('panel-menu')) return;
           const glass = this.bin.get_child();
           const entry = {ev: 'open', t: GLib.get_monotonic_time(), animate, name: this._sourceActor?.constructor?.name ?? null,
               atOpen: rect(glass), hasAlloc: glass.has_allocation(), mapped: glass.mapped,
               children: glass.get_children().length, borderVisible: this._border?.visible ?? null,
               sourceX: this._sourceActor ? Math.round(this._sourceActor.get_transformed_position()[0]) : null};
           const id = glass.connect('notify::allocation', () => { glass.disconnect(id); entry.onAlloc = rect(glass); });
           state.pending.push([glass, id]);
           GLib.timeout_add(GLib.PRIORITY_DEFAULT, 400, () => { entry.final = rect(glass); entry.mutedAfter = this._muteInput; return GLib.SOURCE_REMOVE; });
           state.log.push(entry);
       };
       proto.close = function (animate, onComplete) {
           if (this.has_style_class_name('panel-menu'))
               state.log.push({ev: 'close', t: GLib.get_monotonic_time(), animate, name: this._sourceActor?.constructor?.name ?? null});
           return state.origClose.call(this, animate, onComplete);
       };
       globalThis.__glassPopupProbe = state;
       return 'installed';
   })()`)
   ```
   Then drive the menus (each line is one `probe()` call, with `await wait(600)` between):
   ```js
   'Main.panel.statusArea.dateMenu.menu.open(-1)'        // first open of the calendar
   'Main.panel.statusArea.dateMenu.menu.close(-1)'
   'Main.panel.statusArea.dateMenu.menu.open(-1)'        // second open
   'Main.panel.menuManager._changeMenu(Main.panel.statusArea.quickSettings.menu)'   // switch (test-only private call)
   'Main.panel.statusArea.quickSettings.menu.close(-1)'
   ```
   Read the log and restore the originals:
   ```js
   const log = probe('globalThis.__glassPopupProbe.log');
   print(JSON.stringify(log, null, 1));
   probe(`${GI} (async () => {
       const GObject = await gi('GObject');
       const s = globalThis.__glassPopupProbe;
       const BP = await import('resource:///org/gnome/shell/ui/boxpointer.js');
       BP.BoxPointer.prototype.open = s.origOpen;
       BP.BoxPointer.prototype.close = s.origClose;
       for (const [g, id] of s.pending)
           if (GObject.signal_handler_is_connected(g, id)) g.disconnect(id);
       delete globalThis.__glassPopupProbe;
       return 'restored';
   })()`)
   ```
   Answer from the log: for each open, is `atOpen` equal to `final`? If not, is `onAlloc`
   equal to `final`? Did the switch log `open` (quickSettings) **before** `close` (dateMenu)?
   Is `mutedAfter` false? How many first-level children does each glass have? Is the
   BoxPointer's `_border` visible?

   **Probe C, clipping:** open the calendar with `open(-1)`, wait 600 ms, then set
   `glass.scale_x = glass.scale_y = 1.1` and take a screenshot of the nested stage:
   ```bash
   bash src/scripts/nested-ctl.sh gdbus call --session --dest org.gnome.Shell.Screenshot \
     --object-path /org/gnome/Shell/Screenshot --method org.gnome.Shell.Screenshot.Screenshot \
     false false "$PWD/.nested/popup-scale.png"
   ```
   Repeat with scale 1 and `glass.translation_x = 200` (`popup-translate.png`), then reset the
   glass (`scale 1`, `translation 0`) and close the menu. Open the PNGs with your image-reading
   tool: is any edge of the glass (rounded corners, shadow) cut off in a straight line? Save
   both PNG paths in the Log. If you can't tell, say so; it goes to the user.
3. **Question 5** (read-only, live session): `gnome-extensions list --enabled` and, for each
   enabled extension directory under `~/.local/share/gnome-shell/extensions/` and
   `/usr/share/gnome-shell/extensions/`, `grep -rl "BoxPointer" <dir>`. Only read; change nothing.
4. Stop the nested shell (close its window, or `bash src/scripts/nested-ctl.sh gnome-extensions
   disable ubuntu-glass@Luma` then close it). Check `.nested/shell-*.log` (newest) for errors
   mentioning `ubuntu-glass` or `glass-probe`.
5. Write `docs/decisions/ADR-007-liquid-popups.md` with these sections:
   - **Context**: P-08 goal in two sentences.
   - **Decision**: inject `BoxPointer.prototype.open/close` with `InjectionManager`, original
     first; GNOME owns the BoxPointer, we own only the glass box and its first-level children.
     Rejected alternative: listening to each menu's `open-state-changed` (needs every
     `PanelMenu.Button`, misses menus added later, and runs after the open already started).
   - **Measured facts**: the answers to questions 1–5, with the numbers.
   - **Curve**: "bézier" (if probe A overshot) or "fallback EASE_OUT_BACK".
   - **Geometry**: exactly one of
     **A** = "read the glass rect right after the original `open()`" (if `atOpen == final` for
     first and later opens), or **B** = "read it in a one-shot `notify::allocation` handler,
     falling back to A if the handler has not fired by the end of the open animation" (if only
     `onAlloc == final`), or **C** = "neither is reliable" (then stop: write it in the Report;
     T-022 pivots stay at 0.5 and T-023 is dropped).
   - **Clipping**: maximum safe overshoot scale and translation, or "no clipping seen".
   - **Not done here**: the concave neck joining menu and bar (custom drawing, Phase 6).
6. Add a short "Popups (BoxPointer)" entry to `docs/compatibility.md` with the GNOME 46 facts
   from P-08 ("What GNOME 46 does today") and the answer to question 5.
7. `bash src/scripts/check.sh` passes (the probe is a test-only file; it must lint).

## Files allowed to change
- `src/tests/nestedPopupProbe.js` (new, test-only)
- `docs/decisions/ADR-007-liquid-popups.md` (new)
- `docs/compatibility.md`

## Acceptance
- [x] ADR-007 answers all five questions with measured values, and states Curve (bézier, EASE_OUT_BACK fallback) and Geometry (B)
- [x] The BoxPointer prototype in the nested shell was restored (log line `restore: "restored"`)
- [x] No production file in `src/extension/` changed (I edited nothing there; there is no git repo, so no diff to prove it)
- [x] `bash src/scripts/check.sh` passes (eslint, shellcheck, metadata, schemas, unit-tests 153/0, pack)
- [x] Nested log has no errors from `ubuntu-glass` / `glass-probe` (newest `.nested/shell-20261205-195011.log`: only `[ubuntu-glass:modules] enabled; running: panel, switcher, terminal`). Caveat: 11 GNOME `Gjs-CRITICAL` `kill-window-effects` lines at shutdown, see Report

## Rollback
Delete the probe file and ADR-007; revert the `docs/compatibility.md` entry. Nested only.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-05: started. Files to touch: `src/tests/nestedPopupProbe.js` (new), `docs/decisions/ADR-007-liquid-popups.md` (new),
  `docs/compatibility.md`, this card. Risks: probe temporarily wraps `BoxPointer.open/close` in the
  nested shell only (restored at the end); nested shell needs no live-desktop access except a
  read-only `gnome-extensions list --enabled` and `grep`. Rollback: delete probe + ADR, revert the
  compatibility entry; the nested shell's isolated dirs hold all other state.
- 2026-12-05: probe `src/tests/nestedPopupProbe.js` written and run in the nested shell (`nested.sh --test`;
  run with `nested-ctl.sh gjs -m src/tests/nestedPopupProbe.js`; lint clean). Deviations from the card:
  (1) the card's `has_style_class_name('panel-menu')` filter misses Quick Settings: `QuickSettingsMenu.actor`
  is an `St.Widget` wrapper around `menu._boxPointer` and the class sits on the wrapper (probe now uses
  self-or-parent); (2) raw `get_transformed_extents()` is 6 px high in y under `FULL`/`SLIDE` because of the
  BoxPointer's own translation, so the probe also logs adjusted rects; (3) probe records the first paint via
  the stage `before-paint` signal to prove allocation arrives before it; (4) Probe C retries up to 4 times
  and checks the menu is still open around the screenshot, because background apps (DING, Nautilus) took focus
  and closed the popup in earlier runs. The final run came from a freshly restarted nested shell (first opens
  must be genuine); all six screenshots succeeded on attempt 1.
- 2026-12-05: results (ADR-007): bézier exists and overshoots 2.014 (EASE_OUT_BACK 2.098); geometry B;
  `open(FADE)` of the new menu comes 73 ms / 24 ms before `close(FADE)` of the old; no clipping of the glass
  at scale 1.3 / ±200 px; no enabled live extension overrides `BoxPointer.open/close`.
  Screenshots: `.nested/popup-base.png`, `popup-scale.png` (1.1), `popup-scale-1_3.png`, `popup-translate.png`
  (+200 x), `popup-translate-neg.png`, `popup-translate-y.png`. Raw output `.nested/popup-probe.out`.
- 2026-12-05: nested shell stopped via Eval `global.context.terminate()` (not the card's close-window /
  `gnome-extensions disable` route), after checking `/proc/<pid>/environ` for `.nested/config`; the live
  shell was never touched. ADR-007 and the `docs/compatibility.md` entry written, `check.sh` passes,
  status set to `review`.
- 2026-12-05: at the user's request, updated for the Quick Settings wrapper (ADR-007): `plan/P-08-liquid-popups.md`
  (GNOME facts, ownership, hook condition), `tasks/T-020-popups-wiring.md` (facts; `isPanelMenu()` now also tests
  the BoxPointer's parent), `tasks/T-022-liquid-open-close.md` (facts; probe notes for Quick Settings),
  `tasks/T-024-liquid-popups-verification.md` (read `_muteInput`/`visible` on `menu._boxPointer`). T-021 and T-023 need
  no change (T-023 reads only `menu.box`, which is the glass in Quick Settings too).
- 2026-12-05: user decisions: (1) curve = `EASE_OUT_BACK`; (2) shadow edge looks normal; (3) shutdown noise kept as is,
  and the user wants motion options to try in the Glass Tweaks app. Recorded in ADR-007 ("Curve", "Clipping", "Review
  decisions") and `docs/compatibility.md`. Cards changed: T-019 (`popupCurve` token and curve styles), T-021 (null curve),
  T-022 and T-023 (open mode from `m.openMode`), new T-025 (Glass Tweaks picker). The shutdown-noise item in this Report's
  "Not verified" list is closed as accepted.

- 2026-12-06: reviewed by the user ("done, good enough"); status → done.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-018

**Summary:** The five questions are answered in `docs/decisions/ADR-007-liquid-popups.md` from a nested-shell
probe. Curve: bézier works but overshoots only 1.4 %, `EASE_OUT_BACK` (~10 %) is the stronger fallback.
Geometry: **B**. Switch order is open-first. No clipping of the glass. No live extension overrides `BoxPointer.open/close`.
**Deviation that changes T-020/T-022:** Quick Settings' `menu.actor` is not the BoxPointer (see Open issues).

**Files changed:**
- `src/tests/nestedPopupProbe.js` (new): the probe (test-only).
- `docs/decisions/ADR-007-liquid-popups.md` (new): the five answers, with pasted probe output.
- `docs/compatibility.md`: new "Popups (BoxPointer)" section.
- `tasks/T-018-popup-motion-spike.md`: status, Log, Acceptance, this Report.
- Nothing in `src/extension/` was touched.

**Verified (ran it, saw the result):**
- Probe A (nested): `set_cubic_bezier_progress` exists; max scale 2.014 (bézier), 2.098 (`EASE_OUT_BACK`), 2 (control); all end at 2.
- Probe B, seven opens on a freshly restarted shell: first open has no allocation at open time; `notify::allocation` fired before the first paint every time the size had changed (139, 148, 60, 21 ms); when the size was unchanged it never fired and the open-time rect was right.
- Switch order, both directions: `open(FADE)` of the new menu 73 496 µs / 24 294 µs before `close(FADE)` of the old.
- `mutedAfter=false` for every open; `_border` visible; glass first-level children 1 (calendar, Quick Settings), 0–12 (indicator menus).
- Probe C: the BoxPointer paint volume grows with scale/translation; glass corners intact at 1.3× and ±200 px in the PNGs I read (`popup-scale-1_3.png`, `popup-translate.png`).
- BoxPointer prototype restored (`restore: "restored"`).
- Question 5: of the four enabled live extensions only `ubuntu-dock` mentions BoxPointer (uses constants, sets `xOffset/yOffset` on its own menus); none assigns `open`/`close`.
- `bash src/scripts/check.sh`: PASS eslint, shellcheck, metadata, schemas, unit-tests (153 passed, 0 failed), pack.
- Newest nested log: no `ubuntu-glass` / `glass-probe` errors.

**Checked statically only:**
- GNOME 46.0 sources (`boxpointer.js`, `popupMenu.js`, `quickSettings.js`, `panelMenu.js`) for the linear 150 ms ease, `PopupAnimation` values and the Quick Settings wrapper.
- The grep in question 5 is text-only; it cannot see an override added at runtime by code that does not mention `BoxPointer`/`prototype`.
- No change in `src/extension/` (I edited nothing there; no git repo to diff).

**Not verified (needs the user):**
- Does the bézier overshoot (1.4 %) feel like enough, or should T-021 use `EASE_OUT_BACK`? Visual feel is not something I can judge.
- Does the shadow's straight rectangular outer edge look wrong? It is present at scale 1 too; I did not compare it with stock GNOME.
- Shutdown noise: 11 `Gjs-CRITICAL` `kill-window-effects` lines at the end of the nested logs. They come after "Shutting down GNOME Shell", `src/extension` has no reference to that signal and GNOME's `windowManager.js:522` connects it, so I attribute them to GNOME's teardown after my `global.context.terminate()`. I did not re-run with the card's stop method to confirm.

**Manual checklist for the user:**
- [x] Decide curve: switch to `EASE_OUT_BACK` (user, 2026-12-05); bézier and settle stay as options (T-019, T-025).
- [x] Look at `.nested/popup-scale-1_3.png` and `.nested/popup-translate.png`: is the shadow edge acceptable? User: looks normal (2026-12-05).
- [x] Planner: update P-08 and T-020/T-022 for the Quick Settings wrapper (done 2026-12-05 at the user's request, see Log).

**Performance:** not applicable (no production code; the temporary wrapper existed only in the nested shell).

**Rollback:** delete the probe file and ADR-007; revert the `docs/compatibility.md` section. Tested: no (documentation only).

**Open issues / limits found:**
- **Quick Settings is not a BoxPointer actor.** P-08 ("`menu.actor` is the BoxPointer") and the card's `has_style_class_name('panel-menu')` filter miss it: `QuickSettingsMenu.actor` is an `St.Widget` wrapper around `menu._boxPointer`, `panel-menu` is on the wrapper. The hook must test the BoxPointer or its parent. Calendar and indicator menus match the plan.
- Raw glass rects are 6 px off in y under `FULL`/`SLIDE` (BoxPointer translation); T-022 must correct for it.
- The probe is a one-shot "fresh shell" script; rerunning needs a nested restart for genuine first opens.
- Dock context menus share the `BoxPointer` prototype; the hook must pass them through.
