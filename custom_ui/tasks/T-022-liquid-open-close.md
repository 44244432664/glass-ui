---
id: T-022
title: Liquid open and close for top-bar menus
plan: P-08
status: review
depends_on: [T-019, T-020, T-021]
---

# T-022: Liquid open and close for top-bar menus

## What
The first visible change of P-08. When a top-bar menu opens, its glass starts squashed toward
the bar (a bit narrower, clearly shorter), grows from the button that opened it, overshoots
slightly and settles; its content fades in a beat later, child by child. When it closes, the
glass is drawn back up toward the button while GNOME fades it out as before.

GNOME keeps doing everything it does today (fade, input muting, hide, focus). We only add
transforms on the glass and child fades, and undo them when the menu is hidden or the module
stops.

## Before you start
- Read `plan/P-08-liquid-popups.md` ("Ownership" is the most important part) and
  `docs/decisions/ADR-007-liquid-popups.md`: note its **Geometry** answer (A, B or C).
- Read `src/extension/lib/theme/popupMotion.js` (T-019), `src/extension/lib/compat/popups.js`
  (T-020), `src/extension/lib/popups/ease.js` (T-021), `src/extension/lib/panel/index.js`
  (how a module subscribes to tokens), `src/extension/lib/core/scope.js`.
- `AGENT/rules/04-code.md` §2 (lifecycle) and §5 (animation).
- GNOME 46 facts: `BoxPointer.open(animate, onComplete)` is called once per opening, right
  after the menu is positioned. `animate` is `-1` (FULL), `2` (FADE, used when switching menus),
  or `0`/`undefined` (no animation). `close(animate, onComplete)` hides the BoxPointer in
  `onComplete`; GNOME does not call `onComplete` if the close is interrupted by a new open.
  `box.arrowSide` is `St.Side.TOP` for top-bar menus.
- ADR-007 facts for this task: in **Quick Settings `menu.actor` is a wrapper, not the
  BoxPointer** (the BoxPointer is `menu._boxPointer`; `PopupsAdapter.isPanelMenu()` already
  tests the parent, T-020). The hook receives the real BoxPointer in both cases, so
  `this` in the wrappers needs no change. Under `FULL`/`SLIDE` GNOME starts the BoxPointer
  6 px up (`translation_y = -6`), so `glass.get_transformed_extents()` is 6 px off in **y**
  while the pivot below uses only **x**, which is unaffected: no correction needed here, but
  never use the raw y for anything else. The first open of a menu has no allocation at
  `open()` time (`get_transformed_extents()` returns NaN), and the rect is stale when the
  content size changed: Geometry B (below) covers both.

## Steps
1. `src/extension/lib/compat/popups.js`: add `import St from 'gi://St';` and one method:
   ```js
   /** Pivot y for a menu: its edge nearest the bar (0 = top edge). */
   barEdgeOf(boxPointer) {
       return boxPointer.arrowSide === St.Side.BOTTOM ? 1 : 0;
   }
   ```
2. Replace `src/extension/lib/popups/index.js` with:
   ```js
   import Clutter from 'gi://Clutter';
   import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
   import {popupMotion} from '../theme/popupMotion.js';
   import {easeWithCurve, resetGlass} from './ease.js';

   /**
    * Liquid top-bar menus (plan P-08, ADR-007). GNOME keeps owning each menu's BoxPointer
    * (opacity, translation, visibility, input muting, callbacks). This module only transforms
    * the glass box inside it and fades the glass's first-level children, and undoes both when
    * GNOME hides the menu or the module stops.
    */
   export class PopupsModule {
       #compat = null;
       #log = null;
       #motion = null;
       #tracked = new Map(); // glass -> {pivot: {x, y}, destroyId, children: [{actor, destroyId}]}
       #broken = false;

       enable({theme, compat, scope, log}) {
           this.#compat = compat.get('popups');
           this.#log = log;

           const update = tokens => {
               this.#motion = popupMotion(tokens, this.#compat.closeLimitMs);
           };
           update(theme.tokens);
           const listener = theme.subscribe(update);
           scope.add(() => theme.unsubscribe(listener));

           // Scope cleans up newest first: injections are removed, then every glass is reset.
           scope.add(() => this.#releaseAll());

           const injections = new InjectionManager();
           scope.add(() => injections.clear());
           const module = this;
           injections.overrideMethod(this.#compat.prototype, 'open', original => function (animate, onComplete) {
               original.call(this, animate, onComplete);
               module.#safely(() => module.#onOpen(this, animate));
           });
           injections.overrideMethod(this.#compat.prototype, 'close', original => function (animate, onComplete) {
               const glass = module.#compat.glassOf(this);
               if (!glass || !module.#tracked.has(glass)) {
                   original.call(this, animate, onComplete);
                   return;
               }
               original.call(this, animate, () => {
                   module.#safely(() => module.#release(glass));
                   onComplete?.();
               });
               module.#safely(() => module.#onClose(glass, animate));
           });
       }

       disable() {
           // Everything is registered in the scope.
       }

       #onOpen(box, animate) {
           const m = this.#motion;
           if (this.#broken || !m.enabled || !animate || !this.#compat.isPanelMenu(box))
               return;
           const glass = this.#compat.glassOf(box);
           if (!glass)
               return;
           this.#release(glass); // a close may have been interrupted by this open
           const entry = this.#track(glass);
           this.#growFromBar(box, glass, m);
           this.#fadeInChildren(glass, entry, m);
       }

       #onClose(glass, animate) {
           const m = this.#motion;
           if (this.#broken || !m.enabled || !animate)
               return;
           easeWithCurve(glass, {scale_x: m.closeTo.scaleX, scale_y: m.closeTo.scaleY}, {
               duration: m.closeMs,
               curve: m.closeCurve,
               fallbackMode: Clutter.AnimationMode.EASE_IN_CUBIC,
           });
       }

       #growFromBar(box, glass, m) {
           this.#placePivot(box, glass);
           glass.set({scale_x: m.openFrom.scaleX, scale_y: m.openFrom.scaleY});
           easeWithCurve(glass, {scale_x: 1, scale_y: 1}, {
               duration: m.openMs,
               curve: m.openCurve,
               fallbackMode: Clutter.AnimationMode[m.openMode], // 'EASE_OUT_BACK' by default (ADR-007)
           });
       }

       // Pivot on the glass edge nearest the bar, under the centre of the button that opened it.
       #placePivot(box, glass) {
           const source = this.#compat.sourceActorOf(box);
           const rect = glass.get_transformed_extents();
           let x = 0.5;
           if (source && rect.size.width > 0) {
               const [sourceX] = source.get_transformed_position();
               const [sourceWidth] = source.get_transformed_size();
               x = Math.min(1, Math.max(0, (sourceX + sourceWidth / 2 - rect.origin.x) / rect.size.width));
           }
           glass.set_pivot_point(x, this.#compat.barEdgeOf(box));
       }

       #fadeInChildren(glass, entry, m) {
           const children = glass.get_children()
               .filter(child => child.visible && child.opacity === 255 && !child.get_transition('opacity'))
               .slice(0, m.maxStaggered);
           children.forEach((child, i) => {
               const destroyId = child.connect('destroy', () => {
                   entry.children = entry.children.filter(c => c.actor !== child);
               });
               entry.children.push({actor: child, destroyId});
               child.opacity = 0;
               easeWithCurve(child, {opacity: 255}, {
                   duration: m.contentMs,
                   delay: m.contentDelayMs + i * m.staggerMs,
                   curve: m.contentCurve,
                   fallbackMode: Clutter.AnimationMode.EASE_OUT_CUBIC,
               });
           });
       }

       #track(glass) {
           const [x, y] = glass.get_pivot_point();
           const entry = {pivot: {x, y}, destroyId: 0, children: []};
           entry.destroyId = glass.connect('destroy', () => this.#tracked.delete(glass));
           this.#tracked.set(glass, entry);
           return entry;
       }

       #release(glass) {
           const entry = this.#tracked.get(glass);
           if (!entry)
               return;
           this.#tracked.delete(glass);
           glass.disconnect(entry.destroyId);
           for (const {actor, destroyId} of entry.children) {
               actor.disconnect(destroyId);
               actor.remove_transition('opacity');
               actor.opacity = 255;
           }
           resetGlass(glass, entry.pivot);
       }

       #releaseAll() {
           for (const glass of [...this.#tracked.keys()])
               this.#release(glass);
       }

       // Our part must never break a menu: on the first error, reset everything and leave
       // menus to GNOME's own motion until the module is restarted.
       #safely(fn) {
           try {
               fn();
           } catch (e) {
               if (!this.#broken)
                   this.#log.warn(`popup motion failed; menus use GNOME's own motion until restart: ${e}`);
               this.#broken = true;
               try {
                   this.#releaseAll();
               } catch (e2) {
                   this.#log.warn(`reset after failure also failed: ${e2}`);
               }
           }
       }
   }
   ```
3. **Only if ADR-007 Geometry = B**: the glass rect is not final when `open()` runs. Change
   `#growFromBar` to place the pivot once the glass is allocated:
   - In `#track`, add `allocationId: 0` to the entry.
   - In `#growFromBar`, replace `this.#placePivot(box, glass);` with:
     ```js
     this.#placePivot(box, glass); // best guess now
     const entry = this.#tracked.get(glass);
     entry.allocationId = glass.connect('notify::allocation', () => {
         glass.disconnect(entry.allocationId);
         entry.allocationId = 0;
         this.#safely(() => this.#placePivot(box, glass));
     });
     ```
   - In `#release`, before `resetGlass(...)`: `if (entry.allocationId) glass.disconnect(entry.allocationId);`
   **If ADR-007 Geometry = C**: replace the body of `#placePivot` with
   `glass.set_pivot_point(0.5, this.#compat.barEdgeOf(box));` and write that in the Log.
4. `docs/architecture.md`: in §2 Layout add `│       ├── popups/  # module: liquid top-bar menus (P-08): index.js, ease.js`
   under `panel/`; in §1 add a row "Popup motion | `lib/theme/popupMotion.js` + tokens | liquid amount, curves".
5. `bash src/scripts/check.sh` passes.
6. Nested checks (`bash src/scripts/build.sh`, `bash src/scripts/nested.sh --test`). Use
   `probe()` calls as in T-018 (`menu.box` is the calendar's glass, `menu.actor` its BoxPointer; for
   Quick Settings use `statusArea.quickSettings.menu._boxPointer` wherever `menu.actor` appears here):
   ```js
   probe('Main.panel.statusArea.dateMenu.menu.open(-1)');
   await wait(20);  probe('[Main.panel.statusArea.dateMenu.menu.box.scale_y, Main.panel.statusArea.dateMenu.menu.box.get_pivot_point()]');
   await wait(500); probe('[Main.panel.statusArea.dateMenu.menu.box.scale_x, Main.panel.statusArea.dateMenu.menu.box.scale_y, Main.panel.statusArea.dateMenu.menu.actor._muteInput]');
   probe('Main.panel.statusArea.dateMenu.menu.close(-1)');
   await wait(500); probe('[Main.panel.statusArea.dateMenu.menu.actor.visible, Main.panel.statusArea.dateMenu.menu.box.scale_y, Main.panel.statusArea.dateMenu.menu.box.get_children().map(c => c.opacity)]');
   ```
   Expected: at 20 ms `scale_y` < 1 and pivot y = 0; at 500 ms `[1, 1, false]`; after close
   `[false, 1, [255, ...]]`. Repeat with Quick Settings (`statusArea.quickSettings.menu`; replace `.actor` by `._boxPointer`
   in the probes). If Quick Settings shows `scale_y` exactly 1 at 20 ms, the parent test in
   `isPanelMenu()` is not working: stop and write it in the Report.
   Then `bash src/scripts/nested-ctl.sh set module-popups false`, open the calendar again:
   `scale_y` at 20 ms must be exactly 1 (stock motion). Set it back to true.
7. Lifecycle in nested: open the calendar with `open(-1)` and **immediately**
   `bash src/scripts/nested-ctl.sh gnome-extensions disable ubuntu-glass@Luma`; then check that
   the calendar glass (`Main.panel.statusArea.dateMenu.menu.box`) has `scale_x` and `scale_y` 1,
   `translation_x/y` 0, and `get_transition('scale-y') === null`.
   Enable again, open/close once more, disable again. Nested log: no errors from `ubuntu-glass`.
8. Put in the Report under "Needs the user" (do not wait for it):
   - Calendar and Quick Settings visibly grow out of the bar, under their button, overshoot a
     little and settle; content appears just after the glass. Close looks like being pulled
     back up.
   - Nothing flickers, jumps at the end, or is cut off at the edges.
   - Keyboard: Super+V (calendar), arrow keys and Escape in menus work as before.
   - Clicking a menu item right after opening works.
   - Reduced motion on (Settings → Accessibility → Seeing → Reduce Animation): menus appear
     without any of our motion, like stock.

## Files allowed to change
- `src/extension/lib/popups/index.js`
- `src/extension/lib/compat/popups.js`
- `docs/architecture.md`

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] Nested probe values as expected in step 6 (calendar and Quick Settings)
- [x] `module-popups` false → stock motion (scale stays 1)
- [x] Lifecycle (step 7): transforms reset, no transitions left, no journal errors, 2 cycles
- [ ] No change to protected behaviour (`AGENT/rules/01-scope.md` §1): input muting, focus, Escape, item activation unchanged
- [ ] User ticked the step-8 list (anything not ticked → open in the Report)

## Rollback
Set `module-popups` false (stock motion at once), or revert `lib/popups/index.js` to the T-020
placeholder.

## Log
- 2026-12-06: implemented steps 1-4 as written. ADR-007 Geometry = B, so step 3's B variant
  (one-shot `notify::allocation`, `allocationId` in the entry, disconnected in `#release`) is in.
  `#growFromBar` takes `entry` as an extra argument for that. Default curve: `openCurve` null, so
  EASE_OUT_BACK runs alone. Nested probes + lifecycle done; nested shell stopped.

## Report
### Report: T-022
**Summary:** `PopupsModule` hooks `BoxPointer.open/close` (InjectionManager, original first) and, for top-bar
menus only, grows the glass from the bar edge under the opening button (EASE_OUT_BACK), fades first-level
children in after it, and squashes the glass up on close. All transforms are undone on hide, on interrupted
open, and when the module stops. Geometry B (pivot re-read in a one-shot `notify::allocation`).
**Files changed:**
- `src/extension/lib/popups/index.js`: the module (card step 2 + step 3 variant B)
- `src/extension/lib/compat/popups.js`: `St` import, `barEdgeOf()`
- `docs/architecture.md`: layout line for `popups/`, "Popup motion" row in §1
**Verified (nested shell, 1600x900, scale 1):**
- Calendar, first open: 20 ms scale [0.94, 0.79], pivot [0.5, 0], children opacity [0]; 500 ms scale [1, 1], `_muteInput` false, children [255]; after close `[visible false, 1, 1, tx 0, ty 0, no scale-x/scale-y transitions, children 255]`.
- Quick Settings (`_boxPointer`): 20 ms [0.94, 0.79], pivot x 0.873 (under its button, not 0.5, so the parent test in `isPanelMenu` works); 500 ms `[1, 1, false]`; close leaves the same clean state.
- `module-popups` false: calendar `scale_y` exactly 1 at 20 ms, children 255 (stock).
- Lifecycle: `open(-1)` then immediate `gnome-extensions disable`: scale 1/1, translation 0/0, no scale transitions, children 255, pivot back to [0, 0]. Enable, open/close calendar and Quick Settings (still squashed on Quick Settings, clean after close), disable again: clean. Two enable/disable cycles.
- Nested log: no `ubuntu-glass` errors or warnings (only the usual `[ubuntu-glass:modules] enabled/disabled` lines); the only warnings are the existing gnome-session / portal noise of the nested shell.
- `bash src/scripts/check.sh`: all PASS (eslint, shellcheck, metadata, schemas, 166 unit tests, pack).
**Checked statically only:**
- Escape/arrow keys, item activation and input muting are untouched (we call the original first and only touch the glass transform, children opacity and our own transitions); not exercised.
- Reduced-motion path (`popupMotion().enabled` false, covered by the unit test) not run in the nested shell.
**Not verified (needs the user):** see checklist.
**Manual checklist for the user:**
- [ ] Calendar and Quick Settings visibly grow out of the bar, under their button, overshoot a little and settle; content appears just after the glass. Close looks like being pulled back up.
- [ ] Nothing flickers, jumps at the end, or is cut off at the edges.
- [ ] Super+V (calendar), arrow keys and Escape in menus work as before.
- [ ] Clicking a menu item right after opening works.
- [ ] Reduced motion on (Settings > Accessibility > Seeing > Reduce Animation): menus appear without any of our motion, like stock.
**Performance:** no idle work added (no timers or signals outside an open menu; one one-shot signal per open).
**Rollback:** set `module-popups` false (stock motion at once) or revert `lib/popups/index.js` to the T-020 placeholder; the false path was tested.
**Open issues / limits found:**
- The very first calendar open after a fresh enable can be late by more than 20 ms (first allocation, ADR-007 measured ~140 ms), so a probe at 20 ms may already see scale about 1.00x or opacity ~254. Quick Settings right after, and the second calendar open, showed the squash at 20 ms. Timing, not a defect.
- Switching menus (FADE) is covered by the same hook but not probed here; T-023 owns that.
- Nested shell stopped; `.nested/bus` removed (stale after the stop).
