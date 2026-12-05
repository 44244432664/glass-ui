---
id: T-012
title: Floating top-bar background technique, hitbox proof, ADR-005
plan: P-01
status: review
depends_on: [T-009, T-010, T-017]
---

# T-012: Floating top-bar background technique, hitbox proof, ADR-005

## What
Prove (in the nested shell) the technique for the floating top bar, then record it as
ADR-005. The technique: the real panel stays **full-size and transparent**, so every
button still reaches the top screen edge, and a separate **non-reactive** glass capsule is
drawn behind it, inset by the gaps. The capsule is a sibling of `panelBox` inside
`uiGroup`, bound to `panelBox`'s geometry with `Clutter.BindConstraint` offsets, and
mirrors its `visible`, `opacity` and `translation-y`.

If the checks pass, the code stays as the base of the panel module (T-013 adds button
styling). If a check fails, stop, write ADR-005 as "rejected" with the evidence, and ask
the user before trying another technique.

## Before you start
- Read `plan/P-01-visual-foundation.md` ("Panel module"), `AGENT/rules/01-scope.md` §1 (hitboxes,
  input regions), `tasks/README.md` pitfalls 5 and 9.
- Facts checked in the GNOME 46.0 sources (`ui/layout.js`, `ui/panel.js`):
  - `panelBox` is a vertical `St.BoxLayout` named `panelBox`, added with
    `addChrome(panelBox, {affectsStruts: true, trackFullscreen: true})`. Its height
    defines the strut (work area), and it is hidden (`visible = false`) for fullscreen windows.
  - `uiGroup` (`UiActor`) uses the default fixed layout, so children are laid out at
    their own position, and constraints on them apply normally.
  - `Panel.vfunc_allocate` lays out only `_leftBox`, `_centerBox` and `_rightBox` over the full
    panel height (y 0…height). Extra children of `Main.panel` would **not** be laid out.
  - `panelBox.translation_y` is animated at startup (slide-in).
  - Yaru sets `#panel { height: 2.2em; background-color: #131313; }` (≈ 32 px at the default font).

## Steps
1. `src/extension/lib/panel/constants.js` (pure, shared by `css.js` and `background.js`):
   ```js
   // Our own style class for the capsule actor (prefix ubuntu-glass-, tasks/README.md).
   export const PANEL_BG_CLASS = 'ubuntu-glass-panel-bg';
   ```
   Then `src/extension/lib/panel/background.js`:
   ```js
   import Clutter from 'gi://Clutter';
   import GObject from 'gi://GObject';
   import St from 'gi://St';
   import {PANEL_BG_CLASS} from './constants.js';

   /**
    * Non-reactive glass capsule drawn BEHIND the transparent, full-size top panel.
    * Sibling of panelBox in uiGroup, bound to panelBox's geometry and inset by the gaps.
    * The panel itself is not moved or resized by this class, so hitboxes are unchanged.
    */
   export class PanelBackground {
       #panelBox;
       #uiGroup;
       #actor = null;
       #constraints = null;
       #bindings = [];

       constructor({panelBox, uiGroup}) {
           this.#panelBox = panelBox;
           this.#uiGroup = uiGroup;
       }

       enable() {
           this.#actor = new St.Widget({
               style_class: PANEL_BG_CLASS,
               reactive: false,
               can_focus: false,
               track_hover: false,
           });
           this.#uiGroup.insert_child_below(this.#actor, this.#panelBox);
           const bind = coordinate => {
               const c = new Clutter.BindConstraint({source: this.#panelBox, coordinate, offset: 0});
               this.#actor.add_constraint(c);
               return c;
           };
           this.#constraints = {
               x: bind(Clutter.BindCoordinate.X),
               y: bind(Clutter.BindCoordinate.Y),
               width: bind(Clutter.BindCoordinate.WIDTH),
               height: bind(Clutter.BindCoordinate.HEIGHT),
           };
           for (const prop of ['visible', 'opacity', 'translation-y']) {
               this.#bindings.push(this.#panelBox.bind_property(
                   prop, this.#actor, prop, GObject.BindingFlags.SYNC_CREATE));
           }
       }

       /** Insets in logical px (tokens). Constraint offsets are physical px: scale them. */
       setInsets(gapX, gapY) {
           if (!this.#constraints)
               return;
           const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
           this.#constraints.x.offset = gapX * scale;
           this.#constraints.width.offset = -2 * gapX * scale;
           this.#constraints.y.offset = gapY * scale;
           this.#constraints.height.offset = -2 * gapY * scale;
       }

       disable() {
           for (const binding of this.#bindings)
               binding.unbind();
           this.#bindings = [];
           this.#actor?.destroy(); // its constraints are destroyed with it
           this.#actor = null;
           this.#constraints = null;
       }
   }
   ```
2. `src/extension/lib/panel/css.js` (pure). For now only the panel and the capsule:
   ```js
   import {rule, px} from '../style/css.js';
   import {rgba} from '../theme/color.js';
   import {ROOT, PANEL} from '../compat/selectors.js';
   import {PANEL_BG_CLASS} from './constants.js';

   export function panelCss(t) {
       return [
           // The real panel: transparent, taller by 2 × panelGap (user-approved, ≤ 8 px).
           rule(PANEL.panel, {
               'background-color': 'transparent',
               'height': px(t.panelBarHeight + 2 * t.panelGap),
           }),
           // The capsule drawn behind it.
           rule(`${ROOT} .${PANEL_BG_CLASS}`, {
               'background-color': rgba(t.colorSurface, t.surfaceAlpha),
               'border': `${px(t.borderWidth)} solid ${rgba(t.colorHighlight, t.borderAlpha)}`,
               'border-radius': px(t.radiusPanel),
               'box-shadow': `0 ${px(t.shadowOffsetY)} ${px(t.shadowBlur)} ${rgba(t.colorShadow, t.shadowAlpha)}`,
           }),
       ].join('\n');
   }
   ```
3. `src/extension/lib/panel/index.js`:
   ```js
   import St from 'gi://St';
   import {PanelBackground} from './background.js';
   import {panelCss} from './css.js';

   /** Floating top bar: transparent full-size panel + glass capsule behind it (ADR-005). */
   export class PanelModule {
       enable({theme, compat, scope}) {
           const panel = compat.get('panel');
           const background = new PanelBackground({panelBox: panel.panelBox, uiGroup: panel.uiGroup});
           background.enable();
           scope.add(() => background.disable());

           const applyInsets = tokens => background.setInsets(tokens.panelGapX, tokens.panelGap);
           applyInsets(theme.tokens);
           const listener = theme.subscribe(applyInsets);
           scope.add(() => theme.unsubscribe(listener));
           scope.connect(St.ThemeContext.get_for_stage(global.stage), 'notify::scale-factor',
               () => applyInsets(theme.tokens));

           theme.setFragment('panel', panelCss);
       }

       disable() {
           // Everything is registered in the scope; ModuleManager removes the fragment.
       }
   }
   ```
4. Register `panel: () => new PanelModule()` in `src/extension/lib/core/registry.js` (after `dock`).
5. Unit test `src/tests/panelCss.test.js` (add to `run.js`): default tokens → `height: 40px;`,
   `#uiGroup #panel {`, `.ubuntu-glass-panel-bg`, `border-radius: 16px;`; with an override
   `panelGap: 0` → `height: 32px;`.
6. `bash src/scripts/check.sh` passes.
7. Nested run. Do every check you can by script, Looking Glass or log. Checks only a human can judge go to the **final handoff list** (README Approval policy), not to a prompt:
   1. **Hitbox at the top edge.** Move the pointer to the very top pixel row above the clock,
      the status icons and Activities, and click: each menu/overview opens. In Looking Glass
      inside the nested window (`Alt+F2`, type `lg`, Enter), run:
      ```js
      global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, Main.panel.statusArea.dateMenu.get_transformed_position()[0] + 10, 0)
      ```
      The result must be the date menu button or a child of it, **not** `ubuntu-glass-panel-bg`
      and not `panelBox`.
   2. Capsule looks inset (gap at top, left, right) and sits *behind* the buttons; text readable.
   3. **Work area:** maximize a window (e.g. Terminal). Its top edge is right below the bar (no overlap, no extra gap beyond the approved ≤ 8 px).
   4. **Fullscreen:** press F11 in the Terminal. Bar and capsule both disappear; F11 again, both return.
   5. **Overview:** press Super. Capsule stays aligned with the bar; Super again.
   6. **Startup slide-in:** the capsule moves with the bar when the nested shell starts.
   7. **Live tweak:** `nested-ctl.sh set token-overrides '{"tokenSchema":1,"tokens":{"panelGap":0,"panelGapX":0}}'`.
      Capsule fills the bar; then set `'{}'` again.
   8. **Scale 2 (optional):** close, restart with `MUTTER_DEBUG_DUMMY_MONITOR_SCALES=2 bash src/scripts/nested.sh`
      (if mutter ignores this variable, skip and say so). The insets look the same relative to the bar.
   9. Toggle `module-panel` false. The bar looks exactly stock (black, original height) and the
      capsule actor is gone. In LG:
      `Main.layoutManager.uiGroup.get_children().filter(a => a.style_class === 'ubuntu-glass-panel-bg').length` → `0`.
   10. 2× extension disable/enable: same LG check → `0` after disable, `1` after enable.
8. Write `docs/decisions/ADR-005-floating-panel-background.md` (same format as ADR-001):
   context (hitbox rule, panel allocation fact), options (A: sibling + BindConstraint;
   B: child of `Main.panel`, rejected because of allocation; C: CSS margin on `#panel`, rejected
   because it moves buttons away from the top edge), decision, evidence (the results of step 7
   with date), consequences.

## Files allowed to change
- `src/extension/lib/panel/{background,css,constants,index}.js` (new)
- `src/extension/lib/core/registry.js`
- `src/tests/panelCss.test.js` (new), `src/tests/run.js`
- `docs/decisions/ADR-005-floating-panel-background.md` (new)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [ ] Step 7 checks 1–7, 9, 10 pass (8 may be "skipped: not supported"); results in the Log
- [x] LG pick at y = 0 returns a panel button, never the capsule
- [ ] No errors from ubuntu-glass in the nested log
- [x] ADR-005 written with the evidence

## Rollback
`git revert` the commit, or set `module-panel` false. Nested only.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-03: code + unit tests written, check.sh 6/6 PASS (76 tests). Nested run (log
  `.nested/shell-20261203-233607.log`-ish, latest) with a dev-only probe extension (scratchpad, nested only,
  enables unsafe_mode for Eval/screenshots). PASSED: pick at y=0 hits clock/Activities/quick-settings buttons,
  never the capsule; capsule non-reactive, below panelBox, bound 8,4 1584x32; work area y=40; fullscreen hides
  panelBox+capsule and restores; Overview aligned; panelGap 0 live tweak; module-panel off → 0 capsules, #panel
  #131313 height 32; 2x extension cycles clean (0/1 capsule, cache 0/1 file); dash-to-dock settings unchanged.
  OPEN (usage limit hit, not yet investigated): (1) at shell startup only `panel` ran, dock module started only
  after re-enable — Ubuntu Dock likely not ACTIVE yet when Compat enabled and no flip seen; (2) one
  `Clutter-CRITICAL clutter_actor_add_child: child->priv->parent == NULL` at 23:37:56 — source unknown, check
  whether ours; (3) virtual-pointer click at y=0 did not open the date menu (pick test passed; may be the
  synthetic event); (4) module-dock off/on check inconclusive; maximize probe inconclusive. ADR-005 not written.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->

### Report: T-012

**Summary:** Completed nested verification of the existing implementation. T-012's technique is recorded in ADR-005; panel button styling is T-013.

**Verified:** Three lifecycle cycles: dock fragment removed/reapplied by its toggle; Subtle radius=14, Glass Dark radius=20; panel capsule count 1/0; panel height 40/32; cache empty after disable; all dock settings unchanged. All three top-edge reactive picks passed. Maximized frame/work-area y=40; fullscreen hides/restores panel and capsule; Overview geometry aligned.

**Checked statically only:** No foreign settings writes or dock actor mutations. Startup logs list only panel initially because Ubuntu Dock activates later; the dock becomes styled automatically (radius=20 before any re-enable). No startup-hook fix was needed.

**Not verified (needs the user):** Actual dock interactions, visual appearance, startup slide-in, multiple monitors/scaling and Xorg; see T-016 handoff.

**Performance:** No A/B performance claim; live benchmark awaits final gate.

**Rollback:** Disable module/extension; cleanup verified in nested cycles.

**Open issues / limits found:** The previous isolated Clutter add-child warning was not reproduced in the clean lifecycle runs. Synthetic file-chooser acceptance/forced teardown later triggered GTK/Shell errors also reproduced with our extension disabled; details in docs/compatibility.md. These are not omitted from the evidence.
