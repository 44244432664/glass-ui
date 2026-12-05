---
id: T-013
title: Panel module (glass button pills inside the floating bar)
plan: P-01
status: review
depends_on: [T-012]
---

# T-013: Panel module (glass button pills inside the floating bar)

## What
Finish the floating top bar. T-012 made the panel transparent and drew the capsule behind
it. Now restyle the panel buttons so their hover/active pills sit **inside** the capsule:
text colour from tokens, hover and active tints, token-driven transition. The buttons themselves
stay full height (top edge clickable). Only their *visual* pill is inset, using transparent
borders, the same trick Yaru uses. No behaviour changes.

## Before you start
- Read `docs/decisions/ADR-005-floating-panel-background.md` (from T-012) and T-012's Facts.
- How Yaru (GNOME 46, `Yaru-blue-dark/gnome-shell.css`) draws a panel pill: `#panel .panel-button`
  has `border: 3px solid transparent; border-radius: 999px; box-shadow: inset 0 0 0 100px transparent;`
  and on `:hover`/`:focus` `box-shadow: inset 0 0 0 100px rgba(242, 242, 242, 0.17)`,
  on `:active`/`:checked` `… 0.28`. The inset shadow only fills the area **inside** the
  transparent border, so the border width is the pill's inset.
- With our panel 40 px tall (32 + 2 × 4) and the capsule 4 px in from the top and bottom,
  a pill inset of `panelGap + 3` px top/bottom gives the same 3 px margin inside the
  capsule that Yaru has inside its bar.

## Steps
1. Add two tokens to `src/extension/lib/theme/tokens.js` (in the "Layout"/"Shape" groups):
   ```js
   panelPillInset: {type: 'number', default: 3, min: 0, max: 6, int: true}, // pill margin inside the capsule
   radiusPill: {type: 'number', default: 999, min: 0, max: 999, int: true},  // 999 = fully round
   ```
2. Extend `panelCss(t)` in `src/extension/lib/panel/css.js` with these rules (use `PANEL.button`
   from selectors; add `ms` to the import from `../style/css.js`):
   ```js
   const button = `${PANEL.panel} ${PANEL.button}`;
   const insetY = px(t.panelGap + t.panelPillInset);
   const insetX = px(t.panelPillInset);
   // …append to the returned array:
   rule(button, {
       'color': t.colorText,
       'border-radius': px(t.radiusPill),
       'border-top': `${insetY} solid transparent`,
       'border-bottom': `${insetY} solid transparent`,
       'border-left': `${insetX} solid transparent`,
       'border-right': `${insetX} solid transparent`,
       'transition-duration': ms(t.durationHover),
   }),
   rule([`${button}:hover`, `${button}:focus`], {
       'box-shadow': `inset 0 0 0 100px ${rgba(t.colorHighlight, t.hoverAlpha)}`,
   }),
   rule([`${button}:active`, `${button}:checked`], {
       'box-shadow': `inset 0 0 0 100px ${rgba(t.colorHighlight, t.activeAlpha)}`,
   }),
   ```
   Per-side `border-top: …` declarations are used instead of a multi-value `border-width`,
   because per-side borders are certainly supported by St. If St ignores them (pills look
   full-height in the nested check), stop and report. Don't guess other syntax.
3. Update `src/tests/panelCss.test.js`: default tokens → `border-top: 7px solid transparent;`,
   `border-left: 3px solid transparent;`, `border-radius: 999px;`, the hover rule with
   `rgba(255, 255, 255, 0.12)`; `reducedMotion: true` → `transition-duration: 0ms;`.
   Update `src/tests/tokens.test.js` only if it hard-codes the token list.
4. `bash src/scripts/check.sh` passes.
5. Nested run. Programmatic checks now; visual ones go to the final handoff list:
   - Hovering Activities, the clock and the status area shows a rounded pill **inside** the
     capsule (about 3 px margin), not touching the capsule edge. Clicking shows the stronger active pill.
   - Clicking at the very top pixel row still opens each menu (repeat T-012 check 1).
   - Workspace dots in Activities, the clock text, and AppIndicator tray icons look right and readable.
   - Keyboard: `Super` opens the Overview, typing searches, `Esc` closes; `Super+A` opens the app grid;
     `Ctrl+Alt+Tab` → choose "Top Bar", then arrow keys move focus (the focus pill shows) and
     `Enter` opens the focused menu.
   - Quick Settings and calendar menus open and work. Their look is unchanged (Phase 5).
   - Set `org.gnome.desktop.interface enable-animations` false via `nested-ctl.sh gsettings set …`:
     hover pills switch instantly. Set it back to true.
   - `module-panel` false → stock bar; true → floating bar again.
6. Update `docs/compatibility.md`: Yaru panel facts used (pill technique), and what was verified.

## Files allowed to change
- `src/extension/lib/theme/tokens.js` (two tokens)
- `src/extension/lib/panel/css.js`
- `src/tests/panelCss.test.js` (and `tokens.test.js` only if needed)
- `docs/compatibility.md`

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [ ] Nested checks in step 5 pass (results logged; anything failing listed as open)
- [ ] Top-edge click still works for Activities, clock and status area
- [ ] No behaviour change in panel menus or keyboard navigation
- [ ] No errors from ubuntu-glass in the nested log; 2× enable/disable cycles clean

## Rollback
`git revert` the commit (T-012's capsule stays), or set `module-panel` false.

## Log
- 2026-12-03: Continue the approved Phase 1 tasks at the user's request, sequentially; dependencies stay in review pending separate sign-off. Touch the listed tokens, panel CSS/tests and compatibility docs. Risk: border insets could affect button content; validate top-edge picks and stock restoration nested. No live changes; rollback: module-panel=false or disable the extension.
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->

### Report: T-013

**Summary:** Token-driven inset hover/focus and active pills added using Yaru's transparent-border technique.

**Files changed:** Listed token module, panel CSS and panel CSS tests.

**Checked statically only:** CSS uses unchanged panel/button actors; no settings outside our schema. Full checks and runtime results consolidated in T-016.

**Not verified (needs the user):** Appearance, keyboard focus, menus and tray icon readability; see T-016 handoff.

**Performance:** Event-driven CSS only; no new timer. No performance claim.

**Rollback:** Set module-panel=false; runtime teardown will be checked in T-016.

- 2026-12-04 follow-up evidence: three nested cycles read St border-top=7px and
  all three top-edge reactive picks passed. No errors from the panel module.
  Visual hover/focus, menus and keyboard navigation still need the T-016 checklist.
