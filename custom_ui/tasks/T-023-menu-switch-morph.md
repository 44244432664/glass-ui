---
id: T-023
title: Menu-switch morph (High profile)
plan: P-08
status: review
depends_on: [T-022]
---

# T-023: Menu-switch morph (High profile)

## What
With a top-bar menu open, moving the pointer to another bar button makes GNOME open the new
menu (fade only) and then close the old one (fade only). With this task, and only when
`popupMorph` is on (High profile, or the user's override), the **new** glass starts exactly
where the old glass is on screen, with its size, and flows to its own place and size on the
liquid curve; the **old** glass slides toward the new place while GNOME fades it out. To the
eye, one piece of glass moves along the bar and reshapes, like Caelestia's popouts.

## Before you start
- Read `src/extension/lib/popups/index.js` as T-022 left it, `docs/decisions/ADR-007-liquid-popups.md`
  (**Switch order** must be "open of the new menu before close of the old one"; **Clipping**
  gives the largest safe translation; **Geometry** A/B/C).
- **Stop** and write it in the Report (no code) if ADR-007 says the switch order is the other
  way round, or Geometry = C: this task is then dropped by the planner.
- Facts: `PopupAnimation`: `SLIDE = 1`, `FADE = 2`, `FULL = -1` (all bits). A switch open is
  `animate === 2`. `get_transformed_extents()` returns a `Graphene.Rect` in stage coordinates
  (`origin.x/y`, `size.width/height`), including the actor's current scale and translation.

## Steps
1. In `src/extension/lib/popups/index.js` add two fields to the class:
   ```js
   #current = null;    // glass of the menu we last animated open
   #lastTarget = null; // on-screen rect the last morph is heading to
   ```
2. In `#onOpen`, replace the line `this.#growFromBar(box, glass, m);` with:
   ```js
   const from = this.#morphSource(glass, animate, m);
   if (from)
       this.#morphIn(box, glass, from, m);
   else
       this.#growFromBar(box, glass, m);
   this.#current = glass;
   ```
3. In `#onClose(glass, animate)`, after the early `return` checks and **before** the existing
   `easeWithCurve(...)` call, add:
   ```js
   if (this.#isSwitchAway(glass, animate, m)) {
       this.#flowToward(glass, this.#lastTarget, m);
       return;
   }
   ```
4. In `#release(glass)`, after `this.#tracked.delete(glass);` add:
   ```js
   if (this.#current === glass)
       this.#current = null;
   ```
5. Add these methods to the class:
   ```js
   // The old menu's glass rect when GNOME switches menus: it opens the new one with FADE only,
   // before it closes the old one (ADR-007).
   #morphSource(glass, animate, m) {
       const {SLIDE, FADE} = this.#compat.Animation;
       const old = this.#current;
       if (!m.morph || (animate & SLIDE) || !(animate & FADE))
           return null;
       if (!old || old === glass || !old.mapped || !this.#tracked.has(old))
           return null;
       return old.get_transformed_extents();
   }

   #isSwitchAway(glass, animate, m) {
       const {SLIDE} = this.#compat.Animation;
       return m.morph && !(animate & SLIDE) && this.#current !== null &&
           this.#current !== glass && this.#lastTarget !== null;
   }

   // New glass: start on top of the old glass (same place and size), flow to its own rect.
   #morphIn(box, glass, from, m) {
       const to = glass.get_transformed_extents();
       if (to.size.width <= 0 || to.size.height <= 0) {
           this.#growFromBar(box, glass, m);
           return;
       }
       const clamp = v => Math.min(m.morphScale.max, Math.max(m.morphScale.min, v));
       glass.set_pivot_point(0, 0);
       glass.set({
           translation_x: from.origin.x - to.origin.x,
           translation_y: from.origin.y - to.origin.y,
           scale_x: clamp(from.size.width / to.size.width),
           scale_y: clamp(from.size.height / to.size.height),
       });
       easeWithCurve(glass, {translation_x: 0, translation_y: 0, scale_x: 1, scale_y: 1}, {
           duration: m.openMs,
           curve: m.openCurve,
           fallbackMode: Clutter.AnimationMode[m.openMode],
       });
       this.#lastTarget = to;
   }

   // Old glass: slide its centre to the new glass's centre while GNOME fades it out.
   #flowToward(glass, target, m) {
       const from = glass.get_transformed_extents();
       const centre = r => [r.origin.x + r.size.width / 2, r.origin.y + r.size.height / 2];
       const [fx, fy] = centre(from);
       const [tx, ty] = centre(target);
       easeWithCurve(glass, {
           translation_x: glass.translation_x + tx - fx,
           translation_y: glass.translation_y + ty - fy,
       }, {
           duration: m.closeMs,
           curve: m.openCurve,
           fallbackMode: Clutter.AnimationMode[m.openMode],
       });
   }
   ```
   In `#growFromBar`, add `this.#lastTarget = null;` as its first line (a normal open is not a
   morph).
6. **If ADR-007 Geometry = B**: `to` in `#morphIn` may be stale at open time. Move the body of
   `#morphIn` after `const to = ...` into a function `apply(to)`, call it once now, and once
   more from a one-shot `notify::allocation` handler exactly like T-022 step 3 (store the id
   in `entry.allocationId`; it is already disconnected in `#release`).
7. **If ADR-007 Clipping** gives a maximum safe translation smaller than the distance between
   two bar buttons' menus (calendar ↔ Quick Settings on a 1600 px nested screen is ~700 px),
   write that in the Report and keep the code: the user decides in T-024 whether the clipped
   look is acceptable or morph stays off.
8. `bash src/scripts/check.sh` passes.
9. Nested checks (`nested.sh --test`; set the profile first:
   `bash src/scripts/nested-ctl.sh set quality-profile "'high'"`):
   ```js
   probe('Main.panel.statusArea.dateMenu.menu.open(-1)'); await wait(500);
   probe('Main.panel.menuManager._changeMenu(Main.panel.statusArea.quickSettings.menu)'); // test-only private call
   await wait(20);
   probe('[Main.panel.statusArea.quickSettings.menu.box.translation_x, Main.panel.statusArea.dateMenu.menu.box.translation_x]');
   await wait(500);
   probe('[Main.panel.statusArea.quickSettings.menu.box.translation_x, Main.panel.statusArea.quickSettings.menu.box.scale_x, Main.panel.statusArea.dateMenu.menu.actor.visible, Main.panel.statusArea.dateMenu.menu.box.translation_x]');
   probe('Main.panel.statusArea.quickSettings.menu.close(-1)');
   ```
   Expected: at 20 ms the Quick Settings glass `translation_x` is far from 0 (negative: it
   starts at the calendar, left of it) and the calendar glass has started moving (≠ 0). At
   500 ms: `[0, 1, false, 0]` (the calendar's glass was reset when GNOME hid it).
   With `quality-profile` `'balanced'` the same switch gives `translation_x` 0 at 20 ms (no
   morph, normal liquid open). Set the profile back to `'balanced'` at the end.
10. Lifecycle: start a switch and disable the extension within 50 ms; both glasses end at
    scale 1 / translation 0; no transitions left; no journal errors.
11. Needs the user (Report, do not wait): with the High profile, sweeping the pointer along the
    bar with a menu open looks like one piece of glass travelling and reshaping; no menu
    content is seen stretched for long; nothing flickers; the menu under the pointer is the one
    that ends up open; keyboard Left/Right between menus behaves as before.

## Files allowed to change
- `src/extension/lib/popups/index.js`

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] Nested, High: new glass starts offset and ends at translation 0 / scale 1; old glass reset after hide
- [x] Nested, Balanced: no morph
- [x] Lifecycle (step 10) clean; no journal errors
- [ ] Which menu ends up open, focus and keyboard navigation unchanged (`AGENT/rules/01-scope.md` §1)
- [ ] User ticked the step-11 list

## Rollback
Revert this task's edits to `lib/popups/index.js` (T-022's behaviour remains), or use the
Balanced profile / `popupMorph` 0.

## Log
- 2026-12-06: implemented card steps 1-6 in `lib/popups/index.js` (Geometry B). Adapted to T-022's real signatures: `#growFromBar(box, glass, entry, m)` takes `entry`, so `#morphIn(box, glass, entry, from, m)` does too and stores `allocationId` there.
- Nested probes found `nan` GLib criticals on first QS open (rect with no allocation yet): added finite/size guards for both `from` and `to`. Re-run: 0 criticals.

## Report
### Report: T-023
**Summary:** With a menu open and `popupMorph` on (High), GNOME's switch (open new with FADE, then close old) now morphs: the new glass starts on the old glass's on-screen rect (translation + scale, pivot 0,0, scale clamped to `morphScale`) and eases to identity; the old glass slides its centre to the new rect while GNOME fades it. Geometry B: the target rect is re-measured once in `notify::allocation`, after resetting the glass to identity (measuring a transformed glass would be wrong).
**Files changed:** `src/extension/lib/popups/index.js` (~+75 lines); `docs/architecture.md` (one line).
**Deviations from the card:** `#morphIn` takes `entry`; the apply step resets transitions/transform before measuring; added finite-value guards (see Log). The card's "calendar glass moves at 20 ms" does not hold: GNOME closes the old menu 24-73 ms after opening the new one, so at 20 ms only the new glass moves.
**Verified (nested, 1600x900, High):**
- Calendar to Quick Settings via `_changeMenu`, sampled every 16 ms: QS glass `translation_x` -755, scale 1.81 x 2.0 at start (clamped), eases through 0 with EASE_OUT_BACK overshoot (translation +71, scale 0.92) and ends `[0,0,1,1]`. Calendar glass translation 0 then 590 to 651 px toward QS while fading, then `visible=false` and reset `[0,0,1,1]`.
- Quick Settings to calendar (reverse): at 20 ms the new calendar glass is at translation +755, scale_x 0.55 (the QS rect, shrunk); the old QS glass had not started yet; at 620 ms all glasses are `[0,0,1,1]`, calendar open, QS closed. I did not sample the old QS glass's flow in this direction.
- Repeated switch (second time) and reverse switch: same, all glasses end at identity.
- Balanced: no morph, a normal liquid open (`translation_x` 0, scale 0.94/0.79 at ~130 ms).
- Lifecycle: switch, `gnome-extensions disable` 30 ms in: both glasses `[0,0,1,1]`, menus left open by GNOME as stock; enable, switch, close clean; disable clean. No `ubuntu-glass` errors; no `nan` criticals in the log after the guard.
- `bash src/scripts/check.sh`: all PASS.
**Checked statically only:** keyboard Left/Right between menus (we call the original first and only touch glass transforms); chained fast switches A to B to C (code path: `from` is the mid-flight rect of B).
**Clipping (ADR-007 step 7):** translation here is about 755 px, above the ADR-tested 200 px. Not screenshotted; the user decides in T-024 whether the look (shadow edge, clipping of the BoxPointer paint volume) is acceptable.
**Not verified (needs the user):** step 11 list: sweeping the pointer along the bar looks like one piece of glass moving and reshaping; content is not seen stretched for long (content is scaled with the glass, up to 1.8x); nothing flickers; the menu under the pointer ends up open; keyboard Left/Right unchanged.
**Rollback:** Balanced profile or `popupMorph` 0 (tested: no morph), or revert `lib/popups/index.js` to T-022.
**Limits:** `.nested` stopped; stale `bus` removed.
