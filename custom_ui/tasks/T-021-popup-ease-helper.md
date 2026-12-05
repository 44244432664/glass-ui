---
id: T-021
title: "lib/popups/ease.js: bézier ease helper and glass reset"
plan: P-08
status: review         # P-08 approved by the user 2026-12-05
depends_on: [T-018, T-020]
---

# T-021: `lib/popups/ease.js` — bézier ease helper and glass reset

## What
Two small shell-side helpers the popups module uses everywhere:
- `easeWithCurve(actor, props, options)`: GNOME's normal `actor.ease()` (so reduced motion,
  delays and callbacks work the GNOME way), then switches each created transition to a
  cubic-bézier curve. That is how we get the overshoot ("liquid") Clutter has no named mode for.
- `resetGlass(glass, pivot)`: stops **only our** transitions on the glass and puts it back to
  scale 1, translation 0 and the given pivot.

Nothing calls them yet (T-022 does), so nothing on screen changes.

## Before you start
- Read `docs/decisions/ADR-007-liquid-popups.md`, section **Curve**: the default open curve is
  the named mode `EASE_OUT_BACK` (no bézier); the bézier is an option. So `curve` may be `null`.
- Read the "Ownership" section of `plan/P-08-liquid-popups.md`: we only animate the glass box's
  `scale_x`, `scale_y`, `translation_x`, `translation_y` and its children's `opacity`.
- GNOME 46 `ui/environment.js` facts: `actor.ease({...})` names each transition after its
  property with `_` → `-` (`scale_x` → `'scale-x'`), first removes existing transitions with
  those names, honours `delay`, and shortens durations to 0 when animations are disabled.
  `get_transition(name)` returns the `Clutter.Transition` (a `Clutter.Timeline`) or `null`.

## Steps
1. New file `src/extension/lib/popups/ease.js`:
   ```js
   import Graphene from 'gi://Graphene';

   // The glass properties this extension animates (plan P-08). GNOME never animates them.
   const GLASS_TRANSITIONS = ['scale-x', 'scale-y', 'translation-x', 'translation-y'];

   // actor.ease() names each transition after its property, '_' → '-' (ui/environment.js).
   const transitionName = prop => prop.replaceAll('_', '-');

   /**
    * actor.ease() whose transitions follow a cubic-bézier curve [x1, y1, x2, y2]
    * (y may go above 1: the value overshoots and settles back).
    * options: {duration, delay = 0, curve, fallbackMode, onStopped}. `curve` may be null: then
    * fallbackMode alone runs. Otherwise fallbackMode is what runs if this Clutter cannot set a
    * bézier (see ADR-007).
    */
   export function easeWithCurve(actor, props, {duration, delay = 0, curve, fallbackMode, onStopped}) {
       actor.ease({...props, duration, delay, mode: fallbackMode, onStopped});
       if (!curve)
           return; // no bézier: the named mode alone runs (ADR-007 default, EASE_OUT_BACK)
       const [x1, y1, x2, y2] = curve;
       const c1 = new Graphene.Point({x: x1, y: y1});
       const c2 = new Graphene.Point({x: x2, y: y2});
       for (const prop of Object.keys(props))
           actor.get_transition(transitionName(prop))?.set_cubic_bezier_progress?.(c1, c2);
   }

   /** Stop our transitions on the glass; back to scale 1, no translation, and `pivot` if given. */
   export function resetGlass(glass, pivot = null) {
       for (const name of GLASS_TRANSITIONS)
           glass.remove_transition(name);
       glass.set({scale_x: 1, scale_y: 1, translation_x: 0, translation_y: 0});
       if (pivot)
           glass.set_pivot_point(pivot.x, pivot.y);
   }
   ```
   Keep the code exactly as above (the optional call `?.set_cubic_bezier_progress?.(...)` does nothing
   when the method is missing). Do not add any other branch.
2. Leave `eslint.config.js` unchanged. Files in `lib/popups/` are shell-side (they import
   `gi://`), so they must **not** be added to its "Pure modules" list.
3. `bash src/scripts/check.sh` passes (lint).
4. Nested smoke test of the helper (proves the curve really reaches the actor), using the
   probe pattern from T-018 (`nested.sh --test`, then a `probe()` call from a scratch gjs
   script or from `src/tests/nestedPopupProbe.js`):
   ```js
   probe(`${GI} (async () => {
       const St = await gi('St'); const Clutter = await gi('Clutter');
       const ext = Main.extensionManager.lookup('ubuntu-glass@Luma');
       const {easeWithCurve, resetGlass} = await import(ext.dir.get_child('lib/popups/ease.js').get_uri());
       const a = new St.Widget({width: 10, height: 10, opacity: 1});
       Main.uiGroup.add_child(a);
       easeWithCurve(a, {scale_y: 2}, {duration: 400, curve: [0.38, 1.21, 0.22, 1], fallbackMode: Clutter.AnimationMode.EASE_OUT_BACK});
       let max = 0;
       for (let i = 0; i < 25; i++) {
           await new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 20, () => { r(); return GLib.SOURCE_REMOVE; }));
           max = Math.max(max, a.scale_y);
       }
       const before = a.scale_y;
       a.scale_x = 0.5;
       resetGlass(a, null);
       const after = [a.scale_x, a.scale_y, a.get_transition('scale-y')];
       a.destroy();
       return {max, before, after: [after[0], after[1], after[2] === null]};
   })()`)
   ```
   Expected: `max` > 2 (overshoot), `before` = 2, `after` = `[1, 1, true]`. Run it a second time with
   `curve: null` and `fallbackMode: Clutter.AnimationMode.EASE_OUT_BACK`: `max` > 2 as well (about 2.098).
   Paste both outputs in the Log. (`GI` is the helper string from T-018.)

## Files allowed to change
- `src/extension/lib/popups/ease.js` (new)
- `src/tests/nestedPopupProbe.js` (only to add the smoke test above, if you put it there)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] Nested smoke test: overshoot seen (`max` > 2), reset gives `[1, 1, true]`
- [x] `ease.js` contains no token values (curves and durations come from callers)

## Rollback
Delete `src/extension/lib/popups/ease.js`. Nothing uses it yet.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-06: started. File: `src/extension/lib/popups/ease.js` (new). Risk: none on screen (nothing calls it yet).
- 2026-12-06: written exactly as the card's code. `eslint.config.js` unchanged. `bash src/scripts/check.sh`: all PASS.
  Smoke test from a scratch script (outside the repo, same probe pattern as T-018, env-guarded) via
  `nested-ctl.sh gjs -m …/easeSmoke.js` after `nested.sh --test` (log `.nested/shell-20261206-003018.log`):
  ```
  bezier: {"max":2.0138486832123847,"before":2,"after":[1,1,true]}
  null:   {"max":2.0986508246309374,"before":2,"after":[1,1,true]}
  ```
  Nested log: only `[ubuntu-glass:modules] enabled; running: panel, switcher, terminal, popups`, no errors. Shell stopped. Moved to review.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-021

**Summary:** Added `lib/popups/ease.js` with `easeWithCurve()` (GNOME's `ease()`, then a cubic bézier on each created transition, or the named mode alone when `curve` is null) and `resetGlass()` (removes only our four glass transitions, restores scale 1, translation 0 and an optional pivot). Nothing calls them yet.

**Files changed:**
- `src/extension/lib/popups/ease.js` (new): the two helpers, code as given in the card

**Verified (ran it, saw the result):**
- `bash src/scripts/check.sh`: eslint, shellcheck, metadata, schemas, 166 unit tests, pack: all PASS
- Nested smoke test, Soft bézier `[0.38, 1.21, 0.22, 1]`: `max` 2.014 (> 2, overshoot about 1.4 % as ADR-007 measured), `before` 2, reset `[1, 1, true]`
- Nested smoke test, `curve: null` + `EASE_OUT_BACK`: `max` 2.099 (≈ 2.098 expected), `before` 2, reset `[1, 1, true]`
- Nested log: no errors or warnings from `ubuntu-glass` / `glass-probe`

**Checked statically only:**
- `ease.js` holds no token values: curves, durations and modes all come from the caller
- Not added to the pure-module list in `eslint.config.js` (it imports `gi://Graphene`)

**Not verified (needs the user):** nothing; the helper has no visible effect until T-022.

**Manual checklist for the user:** none for this task.

**Performance:** no idle work added (helpers only run when called).

**Rollback:** delete `src/extension/lib/popups/ease.js`; tested: no (nothing imports it).

**Open issues / limits found:** the smoke test lives in the session scratchpad, not in the repo (the card allows either); T-024's `nestedPopups.js` covers the same ground with real menus.
