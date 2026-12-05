---
id: P-08
title: Liquid popups (top-bar menus open, close and switch like liquid glass)
phase: 5 (system surfaces), with the menu-switch morph from 6 (High profile only)
status: approved         # draft | approved | in-progress | done | dropped
created: 2026-12-05
approved_by_user: 2026-12-05 (in chat: "Approve with defaults")
---

# P-08: Liquid popups

> ID note: `docs/architecture.md` §7 reserves P-02…P-07 for the roadmap phases, so this
> feature plan takes the next free number, P-08.

## Goal
The menus that drop from the top bar (calendar, Quick Settings, indicator menus) **pour out
of the bar** instead of fading in. The glass grows from the button that opened it, stretches
a little further than its final size and settles back (a soft elastic overshoot). The content
fades in a beat after the glass. On close, the menu is pulled back up into the bar. With the
High profile, moving the pointer along the bar while a menu is open makes the glass **flow**
from the old menu's place and size into the new one, instead of one menu fading out and
another fading in. Input, keyboard navigation, focus and timing of what is clickable stay as
GNOME ships them. With reduced motion, the extension changes nothing.

## Inputs
- Environment: `docs/environment.md` (GNOME Shell 46, Wayland, UHD 620).
- Rules: `AGENT/rules/04-code.md` §2 and §5 (lifecycle, animation), `05-performance.md`.
- Panel-menu styling already in place: `lib/panel/menuCss.js`, selectors in `lib/compat/selectors.js` (`PANEL_MENU`).
- ADR-003 (licence and reuse).
- References, read on 2026-12-05 (shallow clones in a scratch dir, not in this repo):
  - **Caelestia shell** (`caelestia-dots/shell`, GPL-3.0). Design language only, no code copied.
  - **Ryoku** (`ryoku-dev/ryoku`, GPL-3.0): see "Reference: Ryoku" below.
  - GNOME Shell 46.0 sources extracted from `/usr/lib/gnome-shell/libshell-14.so`
    (`ui/boxpointer.js`, `ui/popupMenu.js`, `ui/panelMenu.js`, `ui/environment.js`).

## Reference: what makes Caelestia's popouts feel liquid

Read in `modules/bar/popouts/Wrapper.qml`, `ClipWrapper.qml`, `components/Anim.qml`,
`plugin/src/Caelestia/Config/tokens.hpp`, `modules/utilities/Background.qml`.

1. **Spatial motion overshoots.** Every size/position change uses the Material 3 Expressive
   "spatial" curves, cubic béziers whose second control point goes above 1, so the shape runs
   past its target and settles back:

   | Name | Bézier (x1, y1, x2, y2) | Duration |
   |---|---|---|
   | expressiveFastSpatial | 0.42, 1.67, 0.21, 0.90 | 350 ms |
   | expressiveDefaultSpatial | 0.38, 1.21, 0.22, 1.00 | 500 ms |
   | expressiveSlowSpatial | 0.39, 1.29, 0.35, 0.98 | 650 ms |
   | expressiveFastEffects | 0.31, 0.94, 0.34, 1.00 | 150 ms |
   | expressiveDefaultEffects | 0.34, 0.80, 0.34, 1.00 | 200 ms |
   | emphasizedAccel | 0.30, 0.00, 0.80, 0.15 | (exit) |

   These are Material Design 3 motion tokens (a public spec), which Caelestia uses unchanged.
   Numbers are facts, not code, so using them raises no licence issue.
2. **The popout grows out of the bar.** It is clipped and slides out from the bar edge
   (`ClipWrapper.qml`: `implicitWidth: content.implicitWidth * (1 - offsetScale)`, `clip: true`),
   and its background is drawn as one path with the bar, with concave (inverted) rounded
   corners where they meet (`Background.qml`: `PathArc` with `Counterclockwise`).
3. **Shape and content move separately.** The container's size and position animate on the
   *spatial* curve (`Behavior on implicitWidth/implicitHeight/x/y`, 500 ms). The content inside
   only cross-fades, on the *effects* curve (200 ms).
4. **One container, many popouts.** Switching from one bar popout to another does not close
   and reopen. The same container morphs to the new size and position while the old content
   fades out and the new content fades in.

## Reference: Ryoku

Read in `shell/quickshell/plugins/kit/Singletons/Motion.qml`, `shell/quickshell/shell/modules/bar/FrameMenu.qml`,
`shell/plugin/blob*.hpp` and `shell/plugin/shaders/blob.frag`. Design language only, no code copied.

1. **A different kind of liquid: settle, not bounce.** Ryoku's motion tokens are
   fast 140, glide 260, standard 300, morph 420, shapeshift 820 ms. Its "liquid morph curve" is
   `cubic-bezier(0.16, 1, 0.3, 1)` (an ease-out-expo shape): it covers most of the distance in
   the first third, then creeps into place over a long tail. It never overshoots. Caelestia's
   spatial curve overshoots and springs back. Both read as "liquid"; Ryoku's reads as poured
   syrup and Caelestia's as a water drop. Menu content in `FrameMenu.qml` fades in separately
   (a `bodyReveal` crossfade), which is the same "shape first, content after" split as Caelestia.
2. **The gooey joins are a shader.** Ryoku's `Ryoku.Blobs` plugin draws every bar, pill and menu
   as signed-distance rounded rectangles in one fragment shader and merges them with a circular
   smooth-min, so shapes that touch melt into each other with a rounded fillet. An "inverted rect"
   cuts concave corners where a menu meets the frame. Rects are spring-animated (`stiffness`,
   `damping`, `deformScale`) so they stretch while moving.
3. **What we take.** The content-after-shape split (already in the approach). The settle curve
   `[0.16, 1.0, 0.3, 1.0]` as `MOTION_CURVES.settle`, offered as the *Settle (no overshoot)*
   choice of the `popupCurve` token (T-019, picker in T-025).
4. **What we don't take.** The SDF blob shader and the concave "neck". On GNOME that means a
   custom `Clutter.ShaderEffect` over the panel and the menu, redrawn on every frame of the
   animation, on UHD 620. That is Phase 6 work (rule 05: opt-in, benchmarked, with a fallback)
   and is listed in "Out of scope". Spring physics is also out: Clutter's `ease()` has no spring
   mode, and a per-frame timeline driving our own spring would break "animate only through
   `ease()`" and add CPU work per frame.

## What GNOME 46 does today (checked statically in the 46.0 sources)

- `BoxPointer.open(animate, onComplete)` / `close(animate, onComplete)`: one `ease()` of the
  BoxPointer's `opacity` (FADE) and `translation_x/y` by `-arrow-rise` (SLIDE), **LINEAR, fixed
  150 ms** (`POPUP_ANIMATION_TIME`). Input stays muted (`_muteInput`) until the open ease
  completes; `close` hides the actor and resets opacity/translation in its `onComplete`.
- `ease()` (`ui/environment.js`) names each transition after its property (`opacity`,
  `translation-x`…), removes only those names, and hooks `onComplete` to the **first** of them
  (`opacity`). So transitions on *other* actors or properties never disturb GNOME's callbacks.
- `PopupMenu`: the visible glass is `menu.box` (`.popup-menu-content`, the BoxPointer's `bin`
  child). For the calendar and indicator menus `menu.actor` **is** the BoxPointer. **Not for
  Quick Settings** (measured nested, ADR-007): `QuickSettingsMenu.actor` is an `St.Widget`
  wrapper around `menu._boxPointer`, and `PanelMenu.Button` puts the class `panel-menu` on the
  wrapper, not on the BoxPointer. So a menu is a top-bar menu when its BoxPointer **or the
  BoxPointer's parent** has `panel-menu`; the BoxPointer is `menu.actor` or `menu._boxPointer`.
- Moving across the bar with a menu open: `PopupMenuManager._changeMenu()` calls
  `newMenu.open(FADE)` **first**, then `_onMenuOpenState` calls `oldMenu.close(FADE)`.
- The BoxPointer uses `set_offscreen_redirect(ALWAYS)`: it is painted into a cached texture, so
  transforms on it or inside it are cheap GPU work.
- Clutter 14 has `Timeline.set_cubic_bezier_progress()` and `AnimationMode.EASE_OUT_BACK`
  (seen in `Clutter-14.typelib`; runtime behaviour unverified until T-018).

## Approach

### Mapping Caelestia's traits onto GNOME

| Caelestia trait | Our version | Why this way |
|---|---|---|
| Spatial overshoot curve | `actor.ease()` on scale/translation, then `transition.set_cubic_bezier_progress()` on each created transition, with the M3 control points. **After ADR-007: the default is `EASE_OUT_BACK`** (the bézier overshoots only 1.4 %); the bézier and a settle curve are `popupCurve` options | Rule 04 §5: animate opacity, translation, scale only |
| Grows out of the bar | Glass starts squashed toward the bar (`scale_y` < `scale_x` < 1), pivot on the top edge under the source button, then overshoots to 1 | A clip/size morph would animate geometry (forbidden) |
| Shape before content | Glass scales on the spatial curve; the first-level children of `menu.box` fade in on the effects curve with a short delay and a small stagger | Same split as Caelestia, opacity only |
| Close = back into the bar | Glass `scale_y` shrinks toward the top edge on the accelerate curve while GNOME fades the BoxPointer | Finishes within GNOME's 150 ms, so GNOME's own `hide()` timing is unchanged |
| One container morphs between popouts | (High) New glass starts at the old glass's on-screen rect (translation + scale, pivot 0,0) and eases to its own rect; old glass slides toward the new one while GNOME fades it | Scale + translation only |
| Concave "neck" joining menu and bar | **Not in this plan** | Needs a custom-drawn actor repainted every frame; candidate for Phase 6 with a benchmark (ADR-007 records it) |
| 350–650 ms durations | **Kept inside the popup range 150–220 ms** unless the user decides otherwise (D1) | Rule 04 §5 |

### Ownership: who animates what (the key safety rule of this plan)

- **GNOME keeps owning the BoxPointer** (`menu.actor`, or `menu._boxPointer` for Quick Settings): its opacity, translation, visibility,
  input muting, and the `onComplete` callbacks. We never call `remove_all_transitions()` on it
  and never ease its properties.
- **We own only the glass box** (`menu.box`, `.popup-menu-content`): `scale_x`, `scale_y`,
  `translation_x/y`, `pivot_point`; and the `opacity` of its first-level children.
  GNOME never animates these, so neither side can cancel the other's transitions.
- We hook in with `InjectionManager.overrideMethod()` on `BoxPointer.prototype.open` and
  `.close`. The wrapper **always calls GNOME's original first, with the same arguments**, then
  adds our transitions only when: the BoxPointer or its parent has the `panel-menu` class (Quick Settings has it on the parent), `animate` is not
  NONE, animations are enabled, and `popupLiquid > 0`. Our part runs in `try/catch`; on error
  it logs once and resets the glass, so GNOME's own behaviour continues untouched.
- `close` wraps GNOME's `onComplete` to also reset our transforms after GNOME hides the menu.
- Every transformed glass box is tracked; `disable()` removes our transitions and restores
  scale 1, translation 0, the original pivot, and child opacity 255. `InjectionManager.clear()`
  restores the original methods.

### Code layout

| File | Kind | Content |
|---|---|---|
| `lib/theme/tokens.js` | pure | new tokens `popupLiquid`, `popupMorph`; constant `MOTION_CURVES` |
| `lib/theme/profiles.js` | pure | Eco: liquid off; High: morph on |
| `lib/theme/popupMotion.js` (new) | pure | `popupMotion(tokens, closeLimitMs)` → all numbers the module needs; unit-tested |
| `lib/compat/popups.js` (new) | shell | `PopupsAdapter`: BoxPointer prototype, `PopupAnimation`, `isPanelMenu()`, `glassOf()`, `sourceActorOf()`, `GNOME_POPUP_MS = 150`; health check |
| `lib/popups/ease.js` (new) | shell | `easeWithCurve()`, `resetGlass()` |
| `lib/popups/index.js` (new) | shell | `PopupsModule`: injections, open/close/morph |
| schema, `moduleInfo.js`, `registry.js`, `compat/index.js` | | `module-popups` toggle, feature id `popups` |

### Settings and tokens
- Schema key `module-popups` (b, default true): "Liquid popups".
- Token `popupLiquid` (0–1, default 0.6, slider "Liquid motion" in the Motion section).
  0 = stock GNOME animation. It scales the start squash, the overshoot and the stagger.
  At 0.6 the open curve is exactly Caelestia's default spatial curve (y1 = 1 + 0.35 × 0.6 = 1.21).
- Token `popupMorph` (0 or 1, no slider; set by the quality profile): menu-switch morph.
- Profiles: **Eco** `popupLiquid: 0, popupMorph: 0`; **Balanced** unchanged (liquid on, morph
  off); **High** `popupMorph: 1`.
- Durations come from the existing `durationPopup` token (150–220 ms, follows the "Animation
  length" slider; 0 with reduced motion). Close never exceeds GNOME's 150 ms.

## Conflicts
| Other code | Surface | How we avoid clashing |
|---|---|---|
| GNOME `BoxPointer.open/close` | every BoxPointer | Original always runs first with the same args; we only add work for `panel-menu` boxes and never touch the BoxPointer's own properties |
| Our panel menu CSS (`lib/panel/menuCss.js`) | `.popup-menu-content` | Unchanged; CSS sets look, this plan sets motion |
| AppIndicator / other extensions' `PanelMenu.Button` menus | `panel-menu` boxes | They get the liquid motion too (same class). Listed in the manual checklist |
| Dock / app context menus, Alt+Tab switcher | other BoxPointers / popups | Not touched (no `panel-menu` class) |
| Any other extension overriding `BoxPointer.open/close` | BoxPointer prototype | `InjectionManager` chains on whatever is installed at enable time; T-018 checks the enabled extensions list |

## Risks and rollback
| Risk | Likelihood | Impact | Mitigation / rollback |
|---|---|---|---|
| `set_cubic_bezier_progress` with y > 1 does not overshoot in Clutter 14 | Medium | Low | T-018 measured it: it works but overshoots only 1.4 %, so `EASE_OUT_BACK` is the default (ADR-007) |
| Glass box not yet allocated when `open()` runs (first open), so the pivot or morph target is wrong | Medium | Medium | T-018 finds the reliable moment (now vs. one-shot `notify::allocation`), written into ADR-007, used by T-022/T-023 |
| Overshoot or morph offset clipped by the BoxPointer's offscreen texture | Medium | Low | T-018 tests scale 1.1 and translation ±200 px; if clipped, cap overshoot or drop morph |
| Our wrapper throws and breaks menus | Low | High | Original runs first; our part in `try/catch`; module toggle; nested tests first |
| Menu content mis-positioned for a few frames, a click lands on an item still moving | Low | Low | Clutter picking follows transforms; GNOME still mutes input until its own 150 ms open ease ends; final state is identical to stock |
| Leftover transforms after disable or lock screen | Low | Medium | Tracked set + reset in `disable()`; lifecycle test in T-024 |
| A GNOME update renames BoxPointer internals | Medium (over time) | Low | Only `lib/compat/popups.js` names them; health check turns the module off → stock |

Rollback for every task: revert its change, or set `module-popups` false (stock animation at
once), or disable the extension. No persistent state besides our own schema key and tokens.

## Performance
Transforms on an offscreen-redirected actor: GPU texture work only while a menu opens or
closes (≤ 220 ms), no timers, no per-frame JS, nothing when idle. Child fades: at most
6 extra opacity transitions per open. Expected cost the same in all profiles; Eco turns it
off. Measured in T-024: idle A/B (`benchmark.sh`, must equal the Phase 1 numbers) and a
"open/close calendar and Quick Settings 20×" scenario (frame times via Sysprof if the user
allows it; otherwise listed as not verified).

## Decisions for the user
- **D1, duration.** Caelestia's liquid feel uses 350–500 ms. Our rule caps popups at 220 ms,
  so by default the motion is snappier (178 ms at the default "Animation length").
  Option: allow a separate range for popup *spatial* motion, e.g. 180–360 ms. That edits
  `AGENT/rules/04-code.md` §5, which only the user can approve. Close stays ≤ 150 ms either way.
  **Default if not answered: keep 150–220 ms.**
  **Answer (2026-12-05): keep 150–220 ms; overshoot curve stays the default.**
  **Update after T-018 (2026-12-05): the default open curve is `EASE_OUT_BACK`** (the bézier overshoots
  only 1.4 %). A `popupCurve` token offers *Springy* (default), *Soft overshoot* (the bézier) and
  *Settle* (no overshoot, Ryoku's `[0.16, 1, 0.3, 1]`); the Glass Tweaks app gets a picker (T-025).
- **D2, morph on Balanced.** Rule 05 puts "morphing" in the High profile. Should the
  menu-switch morph also be on in Balanced (the default)? **Default if not answered: High only.**
  **Answer (2026-12-05): High only.**

## Amendment A1: water-drop open (2026-12-06)
The user asked for menus that "look like a water drop out of the top bar, then expand to the popup".
**Answers (2026-12-06):** open time up to ~500 ms with a default of ~380 ms, adjustable by a slider
in the Glass Tweaks app; the drop becomes the **new default** open style, and *Springy*, *Soft
overshoot* and *Settle* stay selectable. Eco and reduced motion keep stock GNOME motion.

This replaces the D1 answer for the **open** only: rule 04 §5 now records the 150–500 ms popup-open
range (user-approved). Close stays ≤ 150 ms (GNOME hides the menu at 150 ms).

Motion, transforms and opacity only (rule 04 §5):
1. **Drip** (~30 % of the open): a small round glass "drop" actor appears under the button at the bar's
   edge (pivot top-centre), grows from a dot and stretches downward (`scale_y` > 1, small sag), like a
   drop hanging from the bar.
2. **Expand** (rest of the open): the menu glass starts at the drop's size and place (pivot under the
   button, bar edge) with opacity 0, fades in quickly and springs to full size (`EASE_OUT_BACK`); the
   drop swells and fades out under it. The content fades in after, as before.
3. **Close** (≤ 150 ms): the glass shrinks toward the drop point and fades; the drop reappears and
   retracts up into the bar.

The drop is our own actor: created per open, destroyed on finish, on interrupt, on release and on
disable. The menu-switch morph (High) keeps its own path with no drop. Task: **T-026**. T-025's
picker gains *Drop*, and its Motion section gains the **Popup open time** slider (150–500 ms).

## Out of scope
- The concave "neck" shape joining menu and bar; any custom-drawn or shader-based blob (Phase 6).
- Dynamic blur behind menus (Phase 6 / ADR on blur).
- Dock and app context menus, the Alt+Tab switcher, notifications banners, Overview, the
  message tray, OSD popups. Each can reuse `lib/popups/ease.js` later in its own task.
- Changing GNOME's 150 ms BoxPointer timing or its input muting.
- Any change to what menus contain or how they behave.

## Tasks
| ID | Title | Depends on |
|---|---|---|
| T-018 | Spike: popup hook, curve and geometry probes in the nested shell → ADR-007 | P-08 approved |
| T-019 | Tokens + pure `popupMotion()` with unit tests | T-018 |
| T-020 | Wiring: schema key, module info, compat `PopupsAdapter`, empty module | T-018 |
| T-021 | `lib/popups/ease.js`: bézier ease helper and glass reset | T-018, T-020 |
| T-022 | Liquid open and close for top-bar menus | T-019, T-020, T-021 |
| T-023 | Menu-switch morph (High profile) | T-022 |
| T-024 | Verification: nested probe script, lifecycle, journal, A/B, docs, user checklist | T-022, T-023 |
| T-025 | Glass Tweaks app: popup curve picker (incl. Drop), open-time slider, morph switch (app outside `custom_ui`) | T-019, T-022, T-026 |
| T-026 | Water-drop open (amendment A1): `popupOpenMs`, *Drop* style as default, drop actor | T-022, T-023, T-024 |

T-019 and T-020 touch different files and may run in either order after T-018.

## Change log
- 2026-12-05: draft written from the Caelestia reference, the GNOME 46.0 sources, and the
  current extension code. Awaiting approval and answers to D1, D2.
- 2026-12-05: added "Reference: Ryoku" (settle curve, SDF blob shader kept out of scope).
- 2026-12-05: approved by the user with the defaults (D1: keep 150–220 ms; D2: morph on High
  only). Cards T-018…T-024 set to `approved`.
- 2026-12-05: T-018 done (review). ADR-007: hook via `BoxPointer.prototype` works; geometry B
  (one-shot `notify::allocation`); new menu opens before the old one closes (morph stays);
  no clipping; Quick Settings' `menu.actor` is a wrapper, so `isPanelMenu()` also tests the
  parent and probes use `menu._boxPointer`. Default open curve `EASE_OUT_BACK`, with
  `popupCurve` options and the new T-025 (Glass Tweaks picker). Cards T-019…T-025 updated.
- 2026-12-06: T-024 (nested part) done: `nestedPopups.js` passes twice (36 checks per run), lifecycle clean, `check.sh`
  passes. Found and documented a test-timing trap (settings change regenerates CSS and can fast-forward the next
  animation). Morph travel is ~755 px (beyond the ADR-007 clipping test): left to the user checklist. Live
  install, idle A/B and the user's visual checklist wait for the FINAL GATE answer.
- 2026-12-06: amendment A1 (water-drop open) at the user's request: popup open 150–500 ms (default
  380 ms, rule 04 §5 updated with the user's approval), *Drop* is the new default style, others kept. New T-026; T-025 updated.
