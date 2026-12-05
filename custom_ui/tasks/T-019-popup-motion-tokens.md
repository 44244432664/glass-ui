---
id: T-019
title: Popup motion tokens + pure popupMotion() with unit tests
plan: P-08
status: review         # P-08 approved by the user 2026-12-05
depends_on: [T-018]
---

# T-019: Popup motion tokens + pure `popupMotion()` with unit tests

## What
Add the design values for liquid popups to the token system, and one **pure** function that
turns resolved tokens into every number the popups module needs. Pure = no `gi://` imports,
so it runs in plain `gjs` unit tests and in prefs. No shell code in this task. The only visible
change: a new "Liquid motion" slider in Preferences → Appearance → Motion (it does nothing yet).
A hidden `popupCurve` token (no slider) picks the open curve; T-025 adds its picker to the Glass Tweaks app.

## Before you start
- Read `plan/P-08-liquid-popups.md` ("Settings and tokens", the curve table),
  `docs/decisions/ADR-007-liquid-popups.md` (T-018's result: the user chose `EASE_OUT_BACK` as the default open curve, with the
  bézier and a no-overshoot "settle" curve as selectable options via a new `popupCurve` token).
- Read `src/extension/lib/theme/tokens.js`, `profiles.js`, `resolve.js` (`deriveDurations`),
  and `src/tests/tokens.test.js`, `src/tests/resolve.test.js` for the test style.
- Facts: `durationPopup` already exists (derived in `resolve.js`, 150–220 ms, 0 when reduced
  motion is on). At the default "Animation length" 0.4 it is **178 ms**.

## Steps
1. `src/extension/lib/theme/tokens.js`:
   - In `TOKEN_SPEC`, after the `easing` entry, add:
     ```js
     // Liquid top-bar menus (plan P-08). 0 = GNOME's own popup animation.
     popupLiquid: {type: 'number', default: 0.6, min: 0, max: 1,
         tweak: {label: 'Liquid motion', step: 0.05, section: 'motion'}},
     // Menu-to-menu morph when moving along the bar: 0 off, 1 on. Set by the quality profile.
     popupMorph: {type: 'number', default: 0, min: 0, max: 1, int: true},
     // Open-curve style, index into POPUP_CURVE_STYLES. No `tweak`: the Glass Tweaks app shows a picker (T-025).
     popupCurve: {type: 'number', default: 0, min: 0, max: 2, int: true},
     ```
   - Below `DURATION_RANGES`, add:
     ```js
     // Cubic-bézier control points [x1, y1, x2, y2] (Material 3 Expressive motion tokens, as
     // used by the Caelestia shell). y above 1 = the motion overshoots and settles back.
     export const MOTION_CURVES = {
         // Shape (scale/translation). This is the curve at popupLiquid 0.6; popupMotion()
         // scales its overshoot (y1) with popupLiquid.
         spatial: [0.38, 1.21, 0.22, 1.0],
         // Content fade-in.
         effects: [0.34, 0.8, 0.34, 1.0],
         // Exit: starts slow, leaves fast.
         accelerate: [0.3, 0.0, 0.8, 0.15],
         // Open curve without overshoot (P-08 'settle').
         settle: [0.16, 1.0, 0.3, 1.0],
     };

     // Selectable open-curve styles (ADR-007: index 0 is the user's default). `curve` picks the
     // bézier ('none' = no bézier, `mode` alone runs); `mode` is a Clutter.AnimationMode name,
     // used directly or as the fallback when the bézier cannot be set.
     export const POPUP_CURVE_STYLES = [
         {id: 'springy', title: 'Springy', curve: 'none', mode: 'EASE_OUT_BACK'},
         {id: 'soft', title: 'Soft overshoot', curve: 'spatial', mode: 'EASE_OUT_BACK'},
         {id: 'settle', title: 'Settle (no overshoot)', curve: 'settle', mode: 'EASE_OUT_CUBIC'},
     ];

     // How strongly popupLiquid (0–1) shapes a top-bar menu's motion (plan P-08).
     export const POPUP_LIQUID = {
         overshoot: 0.35,        // spatial y1 = 1 + overshoot × popupLiquid (0.6 → 1.21)
         openSquashX: 0.1,       // glass starts at scale_x = 1 − 0.1 × popupLiquid
         openSquashY: 0.35,      // glass starts at scale_y = 1 − 0.35 × popupLiquid
         closeSquashX: 0.04,     // glass ends its close at these scales
         closeSquashY: 0.2,
         closeShare: 0.75,       // close takes 75 % of the open time (exits are quicker)
         contentDelayShare: 0.3, // content starts fading in after 30 % of the open time
         staggerMs: 20,          // per child, × popupLiquid
         maxStaggered: 6,        // only the first 6 children of the glass are faded
         morphMinScale: 0.5,     // menu-switch morph: start scale is clamped to this range
         morphMaxScale: 2,
     };
     ```
   - Do **not** bump `TOKEN_SCHEMA` (keys are only added, none renamed or removed).
2. `src/extension/lib/theme/profiles.js`:
   - Append `'popupLiquid', 'popupMorph'` to `PROFILE_KEYS`.
   - `eco`: add `popupLiquid: 0, popupMorph: 0`. `high`: change `{}` to `{popupMorph: 1}`.
     `balanced` stays `{}`.
3. New file `src/extension/lib/theme/popupMotion.js` (pure):
   ```js
   import {MOTION_CURVES, POPUP_CURVE_STYLES, POPUP_LIQUID as L} from './tokens.js';

   const round3 = v => Math.round(v * 1000) / 1000;

   /**
    * Every number the popups module needs, from resolved tokens (plan P-08).
    * closeLimitMs: GNOME's own BoxPointer close time. Our close must end by then, because
    * GNOME hides the menu when its own close animation ends.
    */
   export function popupMotion(t, closeLimitMs) {
       const amount = t.popupLiquid;
       const openMs = t.durationPopup;
       const enabled = openMs > 0 && amount > 0;
       const contentDelayMs = Math.round(openMs * L.contentDelayShare);
       const [x1, , x2, y2] = MOTION_CURVES.spatial;
       const style = POPUP_CURVE_STYLES[t.popupCurve] ?? POPUP_CURVE_STYLES[0];
       const openCurve = {
           none: null,
           spatial: [x1, round3(1 + L.overshoot * amount), x2, y2],
           settle: MOTION_CURVES.settle,
       }[style.curve];
       return {
           enabled,
           morph: enabled && t.popupMorph === 1,
           openMs,
           closeMs: Math.min(Math.round(openMs * L.closeShare), closeLimitMs),
           contentDelayMs,
           contentMs: openMs - contentDelayMs,
           staggerMs: Math.round(L.staggerMs * amount),
           maxStaggered: L.maxStaggered,
           openFrom: {scaleX: round3(1 - L.openSquashX * amount), scaleY: round3(1 - L.openSquashY * amount)},
           closeTo: {scaleX: round3(1 - L.closeSquashX * amount), scaleY: round3(1 - L.closeSquashY * amount)},
           openCurve,   // null: run openMode alone (no bézier)
           openMode: style.mode,   // Clutter.AnimationMode name for the open; the shell maps it
           contentCurve: MOTION_CURVES.effects,
           closeCurve: MOTION_CURVES.accelerate,
           morphScale: {min: L.morphMinScale, max: L.morphMaxScale},
       };
   }
   ```
4. New file `src/tests/popupMotion.test.js`, and add it to `suites` in `src/tests/run.js`
   (import it like the others). Use `resolveTokens()` and `TOKEN_SCHEMA` for overrides:
   ```js
   import {popupMotion} from '../extension/lib/theme/popupMotion.js';
   import {resolveTokens} from '../extension/lib/theme/resolve.js';
   import {TOKEN_SCHEMA} from '../extension/lib/theme/tokens.js';
   import {deepEqual, equal, ok} from './assert.js';

   const LIMIT = 150;
   const motion = (opts = {}) => popupMotion(resolveTokens(opts).tokens, LIMIT);
   const withTokens = tokens => ({overridesJson: JSON.stringify({tokenSchema: TOKEN_SCHEMA, tokens})});
   ```
   Tests (each one `ok`/`equal`/`deepEqual`):
   - defaults: `enabled` true, `morph` false, `openMs` 178, `closeMs` 134, `contentDelayMs` 53,
     `contentMs` 125, `staggerMs` 12, `maxStaggered` 6.
   - defaults: `openCurve` is `null` and `openMode` is `'EASE_OUT_BACK'` (ADR-007, user's choice).
     With override `popupCurve: 1`: `openCurve` deep-equals `[0.38, 1.21, 0.22, 1]`, `openMode`
     `'EASE_OUT_BACK'`. With `popupCurve: 2`: `openCurve` deep-equals `[0.16, 1, 0.3, 1]`, `openMode`
     `'EASE_OUT_CUBIC'`. `POPUP_CURVE_STYLES` has 3 entries, each with a non-empty `title`.
   - defaults: `openFrom` deep-equals `{scaleX: 0.94, scaleY: 0.79}`, `closeTo` deep-equals
     `{scaleX: 0.976, scaleY: 0.88}`.
   - reduced motion (`resolveTokens({reducedMotion: true})`): `enabled` false, `morph` false.
   - `popupLiquid` 0 (override): `enabled` false.
   - profile `eco`: `enabled` false. Profile `high`: `morph` true. Profile `balanced`: `morph` false.
   - override `popupMorph: 1` on balanced: `morph` true.
   - `motionLength: 1` (override): `openMs` 220 and `closeMs` 150 (capped by the limit).
   - `popupLiquid: 1` with `popupCurve: 1`: `openCurve[1]` is 1.35; `openFrom.scaleY` is 0.65 (also with the default curve).
   - for every `popupLiquid` in `[0.05, 0.25, 0.5, 0.75, 1]`: `openFrom.scaleX` and
     `openFrom.scaleY` are > 0 and ≤ 1, and `closeMs` ≤ `LIMIT`.
5. `bash src/scripts/check.sh` passes (lint, schema, all unit tests). The existing test
   `'every tweak has a label and positive step'` must still pass with the new slider.
6. Prefs check (no nested shell needed): `gjs -m src/tests/prefsEntry.js` if that script opens
   the prefs window in your setup; otherwise note in the Report that the slider was checked
   only statically (`TOKEN_SPEC.popupLiquid.tweak.section === 'motion'`).

## Files allowed to change
- `src/extension/lib/theme/tokens.js`
- `src/extension/lib/theme/profiles.js`
- `src/extension/lib/theme/popupMotion.js` (new)
- `src/tests/popupMotion.test.js` (new), `src/tests/run.js`

## Acceptance
- [x] `bash src/scripts/check.sh` passes; all `popupMotion` tests pass
- [x] `popupMotion.js` imports nothing but `./tokens.js` (lint enforces purity for `lib/theme/**`)
- [x] No token value is hard-coded outside `tokens.js` (the module only reads `MOTION_CURVES` / `POPUP_LIQUID`)
- [x] Existing presets still load: `presets.test.js` and `presetIO.test.js` pass unchanged

## Rollback
Revert the four files. Nothing in the shell uses these values yet.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-06: started. Files: tokens.js, profiles.js, popupMotion.js (new), popupMotion.test.js (new), run.js.
  Risk: none for the shell (no shell code reads these yet); presets/override JSON keep loading because keys are only added.
- 2026-12-06: implemented exactly as the card says (popupLiquid/popupMorph/popupCurve, MOTION_CURVES incl. settle,
  POPUP_CURVE_STYLES, POPUP_LIQUID, eco/high profile values, pure popupMotion()). 13 tests added. TOKEN_SCHEMA not bumped.
  `gjs -m src/tests/run.js`: 166 passed, 0 failed. `bash src/scripts/check.sh`: all PASS. Moved to review.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-019

**Summary:** Added the liquid-popup tokens (`popupLiquid` with a "Liquid motion" slider, `popupMorph`, `popupCurve`), the curve and liquid constants, the Eco/High profile values, and the pure `popupMotion()` that turns resolved tokens into every number the popups module needs. Nothing in the shell reads them yet.

**Files changed:**
- `src/extension/lib/theme/tokens.js`: three tokens, `MOTION_CURVES`, `POPUP_CURVE_STYLES`, `POPUP_LIQUID`
- `src/extension/lib/theme/profiles.js`: `popupLiquid`/`popupMorph` in `PROFILE_KEYS`; Eco 0/0, High morph 1
- `src/extension/lib/theme/popupMotion.js` (new): pure `popupMotion(tokens, closeLimitMs)`
- `src/tests/popupMotion.test.js` (new), `src/tests/run.js`: 13 tests, suite registered

**Verified (ran it, saw the result):**
- `gjs -m src/tests/run.js`: `166 passed, 0 failed`, including all 13 `popupMotion` tests (defaults 178/134/53/125/12/6, Springy null curve + EASE_OUT_BACK, Soft [0.38,1.21,0.22,1], Settle [0.16,1,0.3,1] + EASE_OUT_CUBIC, scales 0.94/0.79 and 0.976/0.88, reduced motion, liquid 0, eco/high/balanced, morph override, 220/150 at motionLength 1, 1.35/0.65 at liquid 1, range sweep)
- `bash src/scripts/check.sh`: all steps PASS (lint incl. purity of `lib/theme/**`, schema, unit tests, pack); `presets` and `presetIO` suites pass unchanged
- Nested shell (with T-020): extension loads with these tokens, no errors from `ubuntu-glass`

**Checked statically only:**
- The slider: `TOKEN_SPEC.popupLiquid.tweak.section === 'motion'`; `lib/prefs/appearancePage.js` builds sliders from `tweak` specs, so it appears under Motion. Prefs window not opened.

**Not verified (needs the user):**
- Preferences → Appearance → Motion shows "Liquid motion" (does nothing until T-022).

**Manual checklist for the user:**
- [ ] Open Preferences → Appearance → Motion: a "Liquid motion" slider at 0.60, Reset returns it to 0.60

**Performance:** no idle work added (pure data and a pure function; nothing runs in the shell yet).

**Rollback:** revert the four files plus `run.js`; tested: no (nothing in the shell depends on them).

**Open issues / limits found:** none.
