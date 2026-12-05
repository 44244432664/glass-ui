# ADR-005: A non-reactive sibling behind the full-size panel

- Status: selected by P-01; technique verified nested, visual approval pending
- Phase: 1
- Evidence: 2026-12-03–04, GNOME Shell 46.0 / Mutter 46.2, scale 1

## Context
Rule 01 protects input regions and top-edge button hitboxes. GNOME 46's panel
allocation only lays out its three button boxes; an extra panel child is not
allocated. The approved plan permits up to 8 logical pixels of extra bar height.

## Options
1. **Sibling under panelBox in uiGroup, with BindConstraints.** Selected. The
   existing panel remains transparent and full-size; the background is non-reactive.
2. Child of Main.panel. Rejected: Panel.vfunc_allocate does not allocate it.
3. Margins on Main.panel. Rejected: would move button hitboxes away from the top edge.

## Decision
Bind the sibling to panelBox's x, y, width and height. Apply token insets,
multiplied by St's scale factor. Bind visible, opacity and translation-y so
fullscreen visibility and the startup translation follow the real panel. Destroy
all bindings and the actor on disable. Register cleanup before enabling it, so
partial enable failures are also reversible.

Panel CSS adds twice panelGap to panelBarHeight, clamped to an extra 8 px.
Button visuals use transparent borders and an inset shadow, following Yaru's
existing technique. The buttons retain their full-height allocations.

## Evidence
- Nested 1600×900, scale 1: capsule x=8, y=4, width=1584, height=32;
  panel height=40, capsule reactive=false.
- Reactive picks at y=0 above Activities, date menu and Quick Settings all return
  that button or its descendant, never the capsule. St reads a 7 px top border
  on the date button after T-013.
- Maximized GTK window frame and workspace work area both start at y=40.
- Fullscreen hides both panelBox and capsule; exiting fullscreen restores both.
- Overview keeps the capsule aligned with panelBox, including translation-y.
- Three extension lifecycle cycles: exactly one capsule while enabled, zero after
  disable; stock panel height returns to 32, generated CSS cache is empty.
- T-012's earlier panelGap=0 probe restored height=32 and zero vertical inset.
- Final retained run: `.nested/shell-20261204-001252.log`. Repeatable probes: `src/tests/nestedLifecycle.js`, `nestedGeometry.js`;
  commands and logs are recorded in `docs/test-plan.md`.

## Consequences
No new input actor, event loop or polling. Visual result, actual top-edge clicks,
startup animation appearance, multiple monitors, scale 2/fractional scaling and
Xorg still need user/hardware verification. The measurements above establish
geometry and cleanup; they do not establish appearance or performance.
