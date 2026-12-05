# ADR-007: Liquid popups hook BoxPointer.open/close and animate only the glass box

- Status: proposed by P-08 / T-018; measured in the nested shell, visual feel not judged
- Phase: P-08 (liquid popups)
- Evidence: 2026-12-05, GNOME Shell 46.0, nested, 1600×900, scale 1.
  Probe: `src/tests/nestedPopupProbe.js` (test-only). Raw output: `.nested/popup-probe.out`,
  compacted: `.nested/popup-probe.compact.out`. Screenshots: `.nested/popup-*.png`.

## Context
P-08 wants top-bar menus to open and close with overshoot motion (Caelestia style).
The motion must touch only the menu glass, never GNOME's `BoxPointer`, so input, arrow
placement and focus stay stock. This ADR records the five facts that choice depends on.

## Decision
Inject `BoxPointer.prototype.open` and `.close` with `InjectionManager`, calling the
**original first**, then start our motion. GNOME owns the BoxPointer; we own only the glass
box (`boxPointer.bin.get_child()`, i.e. `menu.box`) and its first-level children.

Hook filter: a BoxPointer is a top-bar menu when it **or its parent** has the style class
`panel-menu` (see "Deviation: Quick Settings" below). Every other BoxPointer (dock and app
context menus, which use the same prototype) passes through untouched.

Rejected alternative: listen to each menu's `open-state-changed`. It needs every
`PanelMenu.Button` (menus added later are missed) and fires after the open already began.

## Measured facts

### 1. Curve: `set_cubic_bezier_progress` exists and overshoots, but only slightly
`typeof transition.set_cubic_bezier_progress === 'function'` is `true` in GJS on 46.0.
Scale 1 → 2 over 400 ms, sampled every 20 ms (max over 25 samples):

| Variant | max | last |
|---|---|---|
| EASE_OUT_QUAD (control) | 2 | 2 |
| EASE_OUT_QUAD + bézier (0.38, 1.21, 0.22, 1) | **2.014** | 2 |
| EASE_OUT_BACK, no bézier | **2.098** | 2 |

```
bezier: [1.275,1.464,1.719,1.905,1.986,2.009,2.014,2.012,2.008,2.004,2.001,2,...]
BACK:   [1.355,1.452,1.7,1.944,2.002,2.064,2.096,2.098,2.081,2.053,2.024,2.004,2,...]
```

The card's curve works (overshoot 1.4 % of the 1→2 range) but is subtle; EASE_OUT_BACK
overshoots about 10 %. Both end exactly on the target.

### 2. Geometry timing: not valid at open time on the first open, valid before the first paint
Rects below are the glass box after subtracting the BoxPointer's own translation (see note).

| open | menu | atOpen (right after original `open()`) | `notify::allocation` | final (400 ms) | alloc before first paint |
|---|---|---|---|---|---|
| #1 first, FULL | calendar | no allocation (`has_allocation=false`) | fired at 139 ms: 437,46 726×527 | 437,46 726×527 | yes |
| #2 second, FULL | calendar | 437,46 726×527 | never fired | 437,46 726×527 | n/a |
| #3 first, FADE | Quick Settings | no allocation | fired at 148 ms: 1192,46 402×240 | 1192,46 402×240 | yes |
| #4 second, FULL | Quick Settings | 1192,46 402×240 | never fired | same | n/a |
| #5 FADE | calendar | 437,46 726×527 | never fired | same | n/a |
| #6 FULL, +120 px spacer | calendar | 437,46 726×527 (stale) | fired at 60 ms: 437,46 726×**647** | 726×647 | yes |
| #7 FULL, spacer removed | calendar | 437,46 726×**647** (stale) | fired at 21 ms: 437,46 726×527 | 726×527 | yes |

Verdict lines from the probe:
```
open#1 date animate=-1: atOpenAdj==final false; firstAllocAdj==final true; firstPaint@140ms allocBeforePaint=true
open#2 date animate=-1: atOpenAdj==final true;  allocFires=0
open#6 date animate=-1: atOpenAdj==final false; firstAllocAdj==final true; allocBeforePaint=true; children=2
open#7 date animate=-1: atOpenAdj==final false; firstAllocAdj==final true; allocBeforePaint=true
```
So the open-time rect is right only when the size has not changed since the last open
(and never on the first open); the first `notify::allocation` is always the right value and
arrives before the first paint. When the size did not change, the signal never fires and the
open-time rect is right. This is exactly option **B**.

Note: with `FULL`/`SLIDE` GNOME starts the BoxPointer translated by `∓arrow-rise` (6 px;
`bpTranslationAtOpen = [0,-6]`), so raw `get_transformed_extents()` is 6 px high in y
(`437,40` vs `437,46`). Rects must be taken without that translation (read the allocation,
or add the BoxPointer's `translation_y`). With `FADE` the translation is 0.

### 3. Switch order: `open(FADE)` of the new menu comes first
```
switch date -> quickSettings: open(FADE) called yes, close(FADE) of old yes; open called 73496 us before close; open-first=true
switch quickSettings -> date: open(FADE) called yes, close(FADE) of old yes; open called 24294 us before close; open-first=true
```
(`Main.panel.menuManager._changeMenu(...)`; GNOME's `PopupMenuManager` opens the new menu,
then `_onMenuOpenState` closes the old one.) `mutedAfter=false` in every row: input is
unmuted by the end of the open animation. First-level children of the glass: calendar 1
(2 with the test spacer), Quick Settings 1, indicator menus 0–12 (survey). `_border` is
visible (`borderVisible=true`) in every log entry.

### 4. Clipping: the glass body is never cut; the shadow edge is cut, as at scale 1
The BoxPointer redirects offscreen (`offscreenRedirect=2`, ALWAYS), but its paint volume
follows the transformed glass (calendar, paint volume in BoxPointer-local coordinates):

| state | glass rect | BoxPointer paint volume |
|---|---|---|
| scale 1 | 437,46 726×527 | -16,-6 758×559 |
| scale 1.1 | 437,46 799×580 | -18,-7 834×615 |
| scale 1.3 | 437,46 944×685 | -21,-10 985×727 |
| translation x +200 | 637,46 726×527 | 0,-6 942×559 |
| translation x −200 | 237,46 726×527 | -216,-6 942×559 |
| translation y +200 | 437,246 726×527 | -16,0 758×753 |

Screenshots read (`popup-scale-1_3.png`, `popup-translate.png`, others saved): the rounded
corners and edges of the glass are intact at 1.3× and at ±200 px. The soft drop shadow
ends in a straight rectangular edge a few tens of pixels outside the glass; the same edge
exists at scale 1 (`popup-base.png`), so it is the shadow's own extent, not an effect of
scaling. Maximum safe overshoot tested: scale 1.3, translation ±200 px (x) and +200 px (y),
no clipping of the glass body. Whether the shadow edge looks wrong is a visual call for the
user.

### 5. Other overrides: none
Live session (read-only), enabled extensions: `ding@rastersoft.com`,
`tiling-assistant@ubuntu.com`, `ubuntu-appindicators@ubuntu.com`, `ubuntu-dock@ubuntu.com`.
`grep -rlE "BoxPointer|boxpointer"` over `/usr/share/gnome-shell/extensions/<each>` and
`~/.local/share/gnome-shell/extensions/<each>`: only `ubuntu-dock` matches, in
`windowPreview.js` and `appIcons.js` (they call `this.open(BoxPointer.PopupAnimation.FULL)`),
and `dependencies/shell/ui.js` (re-export). `dash.js:561` sets `xOffset`/`yOffset` on its own
`appIcon._menu._boxPointer`. No `prototype.open/close` assignment and no `InjectionManager`
or `overrideMethod` in any of them. Nobody overrides `BoxPointer.open/close`. The dock's
menus do go through the same prototype, so the `panel-menu` filter is required.

## Deviation: Quick Settings is not a BoxPointer actor
P-08 and the card assume `menu.actor` is the BoxPointer. Survey (nested, GNOME 46.0):

| menu | `menu.actor` | panel-menu on actor | on BoxPointer |
|---|---|---|---|
| calendar, dwellClick, a11y, keyboard, tiling-assistant | `BoxPointer` | yes | yes |
| Quick Settings | **`St_Widget` wrapper** around `menu._boxPointer` | yes | **no** (parent has it) |

The card's filter `this.has_style_class_name('panel-menu')` therefore **misses Quick
Settings** (probe logged `selfPanelMenu=false`, `parentPanelMenu=true`). T-020/T-022 must
test the BoxPointer or its parent, and find the BoxPointer through `menu._boxPointer`
(Quick Settings) rather than `menu.actor`. In all surveyed menus the glass is
`bin.get_child()`.

## Curve
**Decision (user, 2026-12-05): `EASE_OUT_BACK`** is the default open curve. It overshoots about
10 % (max 2.098 on 1→2) with no tuning and needs no bézier call.

The two other curves stay available as options the user can try in the Glass Tweaks app
(`popupCurve` token, T-019; picker in T-025):
- **Soft overshoot**: the bézier (0.38, 1.21, 0.22, 1), scaled by "Liquid motion"; overshoots
  only 1.4 % (max 2.014).
- **Settle**: bézier (0.16, 1, 0.3, 1), no overshoot (P-08's Ryoku-style option).

Close and content fade keep the bézier curves from P-08 (fallbacks `EASE_IN_CUBIC` /
`EASE_OUT_CUBIC`).

## Geometry
**B**: read the glass rect in a one-shot `notify::allocation` handler (it fires before the
first paint whenever the size changed, including the first open); fall back to the open-time
rect if the handler has not fired by the end of the open animation. Take the rect
without the BoxPointer's own SLIDE translation.

## Clipping
No clipping seen: scale up to 1.3 and translation ±200 px (x), +200 px (y). The shadow's
edge is straight at all sizes, as at scale 1. **User judgement (2026-12-05): the shadow edge
looks normal** (for now), so no change is needed; revisit if it looks wrong on the live desktop.

## Not done here
The concave neck that joins the menu to the bar (custom drawing, Phase 6).
No production code changed; the hook was tested only by a temporary prototype wrapper in
the nested shell (restored: `restore: "restored"`).

## Review decisions (user, 2026-12-05)
- Curve: `EASE_OUT_BACK` is the default (see Curve).
- Shadow edge: looks normal, no action.
- Shutdown noise (11 `Gjs-CRITICAL` `kill-window-effects` lines after "Shutting down GNOME
  Shell" in nested logs): accepted and kept; not treated as a blocker. It was not re-tested with
  the card's stop method. Instead of chasing it, the user wants motion options to experiment
  with in the Glass Tweaks app (T-025).

## Amendment A1: water-drop open (2026-12-06, T-026)
**Design.** New style *Water drop* (`POPUP_CURVE_STYLES[3]`, now the default `popupCurve`); the three old
styles keep their indices. Open time is the new token `popupOpenMs` (default 380 ms, 150–500, a Motion
slider; rule 04 §5 records the user-approved range) and applies to every style. With the defaults:
1. **Drip** (114 ms, 30 %): a 24 px (× scale factor) round glass drop appears with its top at the button's
   bottom edge, centred under it, grows from scale 0.15 and stretches to `scale_y` 1.36 with a 4 px sag
   (`EASE_OUT_QUAD`).
2. **Expand** (266 ms): the glass starts at the drop's size (`scale` = drop size / glass size, at least
   0.04) with opacity 0, fades in over 53 ms and springs to 1 with `EASE_OUT_BACK`; the drop swells to 1.6
   and fades out over 93 ms. Content fades in from 194 ms (drip + 30 % of the expand).
3. **Close** (`durationPopup` × 0.75, 134 ms, ≤ 150): the glass shrinks back to the drop's size and fades
   (accelerate curve); a new drop fades in for 67 ms under the button, then retracts into the bar for 67 ms.

The menu-switch morph (High) keeps its own path, with no drop. Eco (`popupLiquid` 0) and reduced motion
(`durationPopup` 0) turn the module off as before.

**Ownership change.** The glass opacity is now ours. Measured in the nested shell with the extension off:
during stock open and close GNOME fades the BoxPointer (0 → 255, 255 → 0) and the glass stays at 255 on
every frame (calendar and Quick Settings), so nothing in GNOME competes for it. `resetGlass()` removes the
`opacity` transition and sets 255.

**Implementation notes.** A second `ease()` on the same property replaces the running transition, so the
drop's second phase starts in the first phase's `onStopped(finished)` instead of with a `delay`; an
interrupted phase destroys the drop. Geometry B is kept: the one-shot `notify::allocation` handler
re-places the pivot and, if the glass size changed, restarts the expand from the new start scale with
`delay = max(0, dripMs − elapsed)`. `#placePivot` now measures the untransformed glass (parent position +
allocation), so it is right while the glass is scaled.

**Test results (nested, GNOME Shell 46.0, 1600x900, scale 1).** `nestedPopups.js` passes twice in a row,
76 checks per run. Calendar: drop below the menu at ~40 ms with the glass at 0.04 × 0.06 and opacity 0; per
frame, the drop stretches 0.15 → 1.36 → (pop) 1.60, the glass grows 0.062 → 1.094 (overshoot) → 1; drop
gone and glass 1/1/255 at 650 ms. Close: a drop under the fading glass at ~30 ms, gone and the menu hidden at
200 ms, glass reset. GNOME unmutes input on schedule (`_muteInput` false at ~160 ms). Styles 0–2, reduced
motion and the High morph create no drop; `popupOpenMs` 150 and 500 complete; rapid open/close ×10, open
during close and disable mid-drip leave no drop and a clean glass.

**Not judged here.** Whether it reads as a drop, the drop's glass against light and dark wallpaper, and
input feel during the longer open: the user's checklist in T-026.
