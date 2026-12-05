---
id: T-011
title: Dock module (glass capsule on Ubuntu Dock, CSS only)
plan: P-01
status: approved
depends_on: [T-009, T-010, T-017]
---

# T-011: Dock module (glass capsule on Ubuntu Dock, CSS only)

## What
The first visible feature: Ubuntu Dock becomes a dark glass capsule. It gets a tint at token
alpha, a 1 px light border, a soft shadow, a gap from the screen edge, a hover highlight on
icons, a stronger highlight for the focused app, and accent-coloured running dots. **CSS only**
(ADR-001): no actor changes, no Ubuntu Dock code called, no dock gsettings touched. All dock
behaviour stays exactly as it is.

## Before you start
- Read `docs/decisions/ADR-001-style-ubuntu-dock.md`, `plan/P-01-visual-foundation.md`
  ("Dock module", "Conflicts"), `tasks/README.md` pitfall 4, T-010's "Facts" list (class names
  on GNOME 46: `.overview-tile`, `.app-grid-running-dot`; **not** `.app-well-app`).
- Your dock config (from the audit): bottom, autohide + intellihide, not fixed, not extended,
  `transparency-mode` DEFAULT, DOTS indicators, multi-monitor on.

## Steps
1. `src/extension/lib/dock/css.js` (pure: imports only pure modules):
   ```js
   import {rule, px, ms} from '../style/css.js';
   import {rgba} from '../theme/color.js';
   import {DOCK} from '../compat/selectors.js';

   const MARGIN_FOR_POSITION = {
       bottom: 'margin-bottom',
       top: 'margin-top',
       left: 'margin-left',
       right: 'margin-right',
   };

   /** CSS fragment for Ubuntu Dock. t = resolved tokens (lib/theme/resolve.js). */
   export function dockCss(t) {
       const dash = `${DOCK.container} ${DOCK.dash}`;
       const item = `${dash} ${DOCK.item}`;
       const iconOf = button => `${item} ${button} ${DOCK.icon}`;
       const hoverIconOf = button => `${item} ${button}:hover ${DOCK.icon}`;
       return [
           // Glass capsule. The border MUST be the same on all four sides: Ubuntu Dock
           // copies the top border onto the left side as an inline style.
           rule(`${dash} ${DOCK.background}`, {
               'background-color': rgba(t.colorSurface, t.surfaceAlpha),
               'border': `${px(t.borderWidth)} solid ${rgba(t.colorHighlight, t.borderAlpha)}`,
               'border-radius': px(t.radiusDock),
               'box-shadow': `0 ${px(t.shadowOffsetY)} ${px(t.shadowBlur)} ${rgba(t.colorShadow, t.shadowAlpha)}`,
           }),
           // Gap between the capsule and the screen edge, for every dock position.
           ...DOCK.positions.map(pos => rule(
               `${DOCK.container}.${pos} ${DOCK.dash} ${DOCK.background}`,
               {[MARGIN_FOR_POSITION[pos]]: px(t.dockGap)})),
           // Icon backgrounds: none at rest, highlight on hover, stronger when focused.
           rule([iconOf(DOCK.appIcon), iconOf(DOCK.showApps)], {
               'background-color': 'transparent',
               'border-radius': px(Math.max(0, t.radiusDock - t.spaceSm)),
               'transition-duration': ms(t.durationHover),
           }),
           rule([hoverIconOf(DOCK.appIcon), hoverIconOf(DOCK.showApps)], {
               'background-color': rgba(t.colorHighlight, t.hoverAlpha),
           }),
           rule(`${item} ${DOCK.appIcon}${DOCK.focused} ${DOCK.icon}`, {
               'background-color': rgba(t.colorHighlight, t.activeAlpha),
           }),
           // Ubuntu Dock paints its DOTS indicator with this node's background-color.
           rule(`${item} ${DOCK.appIcon} ${DOCK.runningDot}`, {
               'background-color': t.colorAccent,
           }),
           rule(`${dash} ${DOCK.separator}`, {
               'background-color': rgba(t.colorHighlight, t.borderAlpha),
           }),
       ].join('\n');
   }
   ```
2. `src/extension/lib/dock/index.js`:
   ```js
   import {dockCss} from './css.js';

   /** Dock module: contributes CSS only (docs/decisions/ADR-001). */
   export class DockModule {
       enable({theme, compat, log}) {
           theme.setFragment('dock', dockCss);
           // Diagnostic only: if Ubuntu Dock is active but no container exists, our selectors
           // are probably out of date (Ubuntu Dock update). The CSS is harmless either way.
           if (compat.get('ubuntuDock').containers().length === 0)
               log.warn('Ubuntu Dock is active but no dock container was found; check lib/compat/selectors.js');
       }

       disable() {
           // ModuleManager removes the 'dock' fragment; nothing else to undo.
       }
   }
   ```
   Note: if Ubuntu Dock creates its containers slightly after it reaches ACTIVE, the warning
   could be a false alarm. If you see it in the nested log while the dock is visibly styled,
   remove the diagnostic and record that in the Log. Don't add a timer to "wait for it".
3. Register the factory in `src/extension/lib/core/registry.js`:
   ```js
   import {DockModule} from '../dock/index.js';
   const FACTORIES = {
       dock: () => new DockModule(),
   };
   ```
4. Unit test `src/tests/dockCss.test.js` (add to `run.js`): with default tokens from
   `resolveTokens()`, the output contains `#uiGroup #dashtodockContainer #dash .dash-background {`,
   `border-radius: 20px;`, `rgba(27, 29, 35, 0.75)`, `.app-grid-running-dot`, four `margin-` rules,
   and **no** `app-well-app`. With `reducedMotion: true` it contains `transition-duration: 0ms;`.
5. `bash src/scripts/check.sh` passes.
6. Add the purity glob `src/extension/lib/*/css.js` to the "Pure modules" block in
   `eslint.config.js` (one line; module CSS files must stay pure).
7. Nested run. Agent checks:
   ```bash
   grep -c 'dash-background' .nested/cache/ubuntu-glass/theme-*.css      # ≥ 1
   grep -n 'ubuntu-glass' .nested/shell-*.log                              # no errors; no "no dock container" warning
   bash src/scripts/nested-ctl.sh set module-dock false   # dock fragment gone from the css file
   bash src/scripts/nested-ctl.sh set module-dock true
   bash src/scripts/nested-ctl.sh set active-preset "'subtle'"   # radius 14 in the css file
   bash src/scripts/nested-ctl.sh set active-preset "'glass-dark'"
   ```
8. Visual checks (a human must look). Put this list in the Report under "Needs the user" and in the final handoff; do not wait for it:
   - Dock is a dark rounded capsule with a thin light border and a soft shadow, with a gap above the screen edge.
   - The left border looks the same as the other three (no thicker/different left edge).
   - The shadow is not cut off at the dock's edges. If it is, note it; a later task can lower `shadowBlur`.
   - Hover over icons shows a soft highlight; the focused app's icon is highlighted more.
   - Running apps show accent-blue dots.
   - Click to launch/focus, scroll on the dock (switches workspace per your settings), drag an
     icon to reorder/pin, right-click menu, Show Apps button, autohide/intellihide (open a
     window under the dock in the nested shell, e.g. Terminal or Files; don't use Chrome,
     which may open in your real session).
   - Toggling `module-dock` false makes the dock look exactly stock again.
9. Record in `docs/compatibility.md`: dock styling tested only with the floating (not fixed, not
   extended) dock; how fixed/extended mode looks is unknown.

## Files allowed to change
- `src/extension/lib/dock/{css,index}.js` (new)
- `src/extension/lib/core/registry.js`
- `src/tests/dockCss.test.js` (new), `src/tests/run.js`
- `eslint.config.js` (one glob line)
- `docs/compatibility.md`

## Acceptance
- [ ] `bash src/scripts/check.sh` passes; `dockCss` tests pass
- [ ] Nested: fragment present when on, absent when `module-dock` is false; preset switch changes it
- [ ] No errors from ubuntu-glass in the nested log; 2× extension enable/disable cycles clean
- [ ] No dock gsettings changed (`nested-ctl.sh gsettings list-recursively org.gnome.shell.extensions.dash-to-dock` unchanged before/after)
- [ ] User ticked the step-8 list (anything not ticked → listed as open in the Report)

## Rollback
`git revert` the commit, or set `module-dock` false. Nested only so far.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
