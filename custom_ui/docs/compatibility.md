# Compatibility

Written 2026-12-03 (T-002).

## Code that touches our surfaces

| Component | Version | Surfaces | Risk for us | Plan |
|---|---|---|---|---|
| Ubuntu Dock | 90 | dock, Overview dash | High: it owns the dock actors and copies the top border to the left as an inline style; class names change between releases | Style via CSS only (ADR-001); selectors only in `lib/compat/selectors.js`; health check turns our module off |
| Yaru shell theme | Ubuntu 24.04 (`Yaru/gnome-shell.css`) | panel, dock look, popups | Medium: our selectors must out-rank it | Prefix every selector with `#uiGroup` |
| Tiling Assistant | 46 | window focus hint, snapping | Medium in Phase 3: its 5 px orange hint clashes with our focus border | ADR-004; ask the user to turn the hint off in Phase 3 |
| DING | 46 | desktop icons | Low | Not touched; check no overlap with the dock gap |
| AppIndicators | 46 | panel tray icons | Low-Medium: panel styling must keep icon size and menus | In the manual checklist |

## Facts checked statically in the GNOME 46.0 / Ubuntu Dock v90 sources

Sources: `/usr/lib/gnome-shell/libshell-14.so` (extracted with `gresource`) and
`/usr/share/gnome-shell/extensions/ubuntu-dock@ubuntu.com/`.

- `lib/compat/selectors.js` is the single list of foreign selectors and actor names (T-010).
- `Main.loadTheme()` creates a new `St.Theme` and re-loads every custom stylesheet of the old
  one, so a stylesheet we load survives theme reloads (`ui/main.js`).
- The extension system itself uses `theme.load_stylesheet()` / `unload_stylesheet()`
  (`ui/extensionSystem.js`).
- Loading a stylesheet emits the theme context `changed` signal; Ubuntu Dock listens to it and
  re-reads its theme (`theming.js`). We must never reload because of `changed`.
- GNOME 46 `ExtensionState`: `ACTIVE = 1`, `INACTIVE = 2` (`misc/extensionUtils.js`).
- Ubuntu Dock copies the dash background's top border to the left side as an inline style
  (`theming.js` `_adjustTheme`), so our dock border must be uniform on all four sides.
- `Panel.vfunc_allocate` lays out only its left, centre and right boxes, so extra children of
  `Main.panel` are not laid out (`ui/panel.js`). `panelBox` is added with
  `affectsStruts` and `trackFullscreen` (`ui/layout.js`).
- `uiGroup` has the name `uiGroup`, so `#uiGroup` works as a selector root (`ui/layout.js`).
- GNOME 46 dock icons are `AppIcon`s with class `overview-tile`; the running dot is
  `app-grid-running-dot` (`ui/appDisplay.js`). Ubuntu Dock's own stylesheet still contains rules
  for `.app-well-app`, the pre-46 name, which matches nothing on 46.
- Yaru panel pill: `#panel .panel-button` uses a 3 px transparent border, `border-radius: 999px`
  and an inset `box-shadow` for hover/active; `#panel` is `2.2em` high.
- `gnome-extensions pack` accepts directories via `--extra-source` and `--schema` (relative to the
  source dir); `gnome-extensions install` compiles the schema; `XDG_DATA_HOME` redirects the
  install target (all tested in a scratch dir).

## Known limits

| Limit | Found in | Workaround |
|---|---|---|

## Phase 1 findings (2026-12-04)

- Tested nested: GNOME Shell 46.0, Mutter 46.2, Ubuntu Dock v90, Yaru,
  1600×900, scale 1. Live Wayland and Xorg acceptance remain pending.
- Dock styling arrives automatically after Ubuntu Dock activates; the initial
  `running: panel` log is not the final module state. Radius=20 was read before
  any re-enable. Dock toggle removes its CSS fragment; built-in Subtle resolves
  radius=14; dock settings compared equal across three lifecycle cycles.
- Panel uses Yaru's transparent-border/inset-shadow pill technique. St parsed
  border-top=7px; button allocations still extend to y=0. See ADR-005 for
  geometry, fullscreen, Overview, work-area and teardown evidence.
- Capsule cleanup is registered before its enable call to cover partial failures.
- GTK 4.14/libadwaita 1.5 provide the file-dialog and alert-dialog APIs used here.
  References: [Gtk.FileDialog](https://docs.gtk.org/gtk4/class.FileDialog.html),
  [Adw.AlertDialog](https://gnome.pages.gitlab.gnome.org/libadwaita/doc/1.5/class.AlertDialog.html).
  Only APIs available on the installed versions are used.
- Preferences GTK harness verifies external settings sync, effective preset
  values, debounce, canceled pending slider writes, save/delete/cancel/fallback,
  and opening/canceling both file dialogs. Actual file-chooser acceptance needs
  the user's check; pure preset serialization/validation is unit-tested.

### Test-environment errors retained in the report

In `.nested/shell-20261203-235419.log`, failed synthetic FileChooser acceptance
followed by forced window teardown produced `this.actor is null` in stock
`ui/windowManager.js:145` (00:04:43 on 2026-12-04). The same stack was reproduced
with ubuntu-glass disabled at 00:03:35. A minimal GTK-only chooser also produced
`gtk_widget_is_ancestor` on synthetic Accept. Therefore the synthetic acceptance
path is not treated as a pass or as proof that real user selection fails.
File-dialog cancellation passes without this failure. These tests do not justify
patching the system or changing window animations.

A historical `clutter_actor_add_child` assertion (23:37:56, older T-012 log) and
`meta_window_set_stack_position_no_sync` assertion during geometry probing
(00:02:50) have no ubuntu-glass stack and were not reproduced by the clean
lifecycle sequence. The stack-position assertion repeated at 00:14:38 with the extension enabled
and 00:15:38 with it disabled, after the same GTK integration probe in
`.nested/shell-20261204-001252.log`. Its stock reproduction separates it from
our panel styling. Attribution of the older add-child assertion remains
uncertain; do not claim all nested logs are warning-free. Background noise
also includes DING restarts, portal timeouts and nested pointer-barrier warnings.

Still unverified: fixed/extended dock modes, multi-monitor, fractional/2× scaling,
Xorg, real top-edge clicks/keyboard navigation, lock/unlock and sleep/resume.

## Live Phase 1 verification (2026-12-04)

- Ubuntu Glass v1 enabled successfully after the user logged back in; GNOME
  Shell 46.0 Wayland, same audited one-monitor scale-1 configuration.
- Existing `org.gnome.shell disable-user-extensions=true` prevented initial
  enable (INITIALIZED/canChange=false). Only our UUID was installed as a user
  extension. Opening the master gate as part of the user's explicit enable
  request made it ACTIVE, dock and panel running. The prior value is backed up
  and exact rollback is in T-016; other enabled extensions did not change.
- The current live Shell journal contains only expected project lifecycle
  messages through fresh A/B; no project warning/error. Nested synthetic GTK/
  Mutter assertions were not observed in that live measurement window.
- Fresh measured CPU/RSS/frequency median/p95 deltas are below +10%; historical
  RSS/GPU deltas under different conditions exceed +10% and are reported in
  `benchmarks/2026-12-04-phase1.md`. No frame-time, power, smoothness or visual
  result is established by those measurements.
- Dock/panel appearance and real input semantics, native prefs/file dialogs,
  multi-monitor/scaling, Xorg, lock/unlock and sleep/resume remain user checks.

## Dock capsule shadow (2026-12-04)

Ubuntu Dock clips its container to its allocation, so any outer `box-shadow` on
`.dash-background` is cut into a hard rectangle around the rounded corners. The dock capsule
therefore has no shadow (`box-shadow: none`); the top-bar capsule keeps its shadow because it is
our own actor in `uiGroup` and is not clipped.
Verified live 2026-12-04 after re-login; user confirmed the square edge is gone.

## Top-bar menus share the capsule glass (2026-12-04)

- Menus opened from the top bar (calendar/notifications, Quick Settings and its submenus)
  are `PanelMenu.Button` menus: GNOME 46 adds `panel-menu` to the boxpointer and parents it
  to `uiGroup`, so `#uiGroup .panel-menu .popup-menu-content` reaches them and no other
  popup (dock/app context menus are unchanged). Selectors live in `PANEL_MENU`
  (`lib/compat/selectors.js`), rules in `lib/panel/menuCss.js`.
- First attempt styled only `.popup-menu-content`. Nested probe: its fill did change, but
  Yaru paints opaque greys on almost every widget inside (calendar cells `#1d1d1d`, toggles
  and icon buttons `#313131`), so the menu still looked solid. Those groups now get
  translucent `colorHighlight` tints.
- **Cascade (verified nested):** a stylesheet loaded with `St.Theme.load_stylesheet`
  (ours) wins over the shell theme for any node it matches, *regardless of specificity*.
  A plain `.calendar .calendar-day` rule also repainted `.calendar-today`. So for every
  widget group we restyle we must restate all of its states; among our own rules normal
  specificity/order applies. Accent states (`.quick-toggle:checked`, today) use the
  `colorAccent` token with `colorSurface` text and are emitted last.
- Probed after the fix (nested, Yaru dark): content `rgba(27,29,35,0.42)` = capsule;
  toggles/icon buttons 0.12 → 0.22 hover → 0.34 active; calendar cells clear → 0.12 hover;
  checked toggle and today `#8fb3ff`; focus box-shadow from Yaru kept. Disable restored
  every probed value to stock Yaru; re-enable re-applied them; no JS errors.
- Not covered: Yaru's accent colour (orange / Yaru-blue) is replaced by our accent inside
  these menus; scrollbar handles stay Yaru's grey. Text over the 0.42 glass in menus has
  no darkening pill (unlike top-bar buttons): readability on bright wallpapers is unverified.

## Brighter bar/dock glass with shadows (2026-12-04)

User request: brighter top bar and dock with a glass-like shadow, brighter pills with a
similar shadow, drop-down menus unchanged. St limits found in the nested shell:

- **One box-shadow per node.** A two-shadow list (inset rim + drop shadow) on the capsule
  was dropped entirely, so St rendered no shadow at all.
- **`background-color` / gradients fill under transparent borders.** A pill fill via
  `background-color` covered the full 40 px button, including the 7 px transparent borders
  that inset it. So the pill fill must stay an inset box-shadow. Panel-button children are
  allocated the full 40 px too (`ButtonBox` allocates the child into the whole box), so a
  child node can't carry the pill either.
- **Ubuntu Dock clips its container tightly.** An ordinary outer shadow on
  `.dash-background` showed a hard rectangle at the sides and top. Only the `dockGap` side
  has room.
- `background-gradient-*` works on both surfaces and respects `border-radius`.

What shipped (tokens in `lib/theme/tokens.js`, maths in `lib/theme/glass.js`):

- Bar capsule + dock: vertical gradient of `colorHighlight` lifted over `colorSurface`
  (`glassLift` bottom, `+glassSheen` top), rim `glassRimAlpha`. The bar gets an ordinary drop
  shadow (`glassShadow*`). The dock gets a shadow kept inside the gap (negative spread,
  offset toward the screen edge, per dock position). It is `none` when `dockGap` < 2.
- Pills: `pillColor` = surface lifted by `panelPillLift`. The fill is one inset shadow
  with a small hole above the text (`pillBevel`): a lit band at the top and the solid,
  shaded part below. This is an *inner* shadow; a drop shadow under each pill would need
  separate actors per button, which this change does not attempt.
- Contrast: `resolve.js` checks text on backdrop → capsule top colour → pill. The defaults
  give pill alpha 0.63. Measured on the nested render over pure white, the clock text
  rows reach 4.90:1 (worst row) to 6.42:1.
- Eco profile also lowers `glassShadow*`.
- Drop-down menus still use `surfaceAlpha`, `borderAlpha` and `shadow*`; the nested probe read
  `27,29,35 @ 0.42`, border white @ 0.12, blur 16, as before.

## Dock shadow cut into a hard edge at the ends (2026-12-04, user report)

The live dock showed a dark block beside its rounded right end, cut off by a vertical line.
Nested probe: Ubuntu Dock clips `dashtodockBox` to exactly the capsule's width (plus the
gap below), not just a few pixels around it. St's shadow blur reaches about 1.5 x the blur
value, so the first gap shadow (`0 7px 6px -6px`) still leaked to the capsule's side edges
there, and the clip cut it (measured 109 -> 0 at the clip column).

Fix in `glass.js` `dockShadowGeometry`: the sides are pulled in by 2 x blur; the blur is
capped at 6 px and the offset at blur + 3, so a larger `dockGap` only adds space. With
the default gap (and with gap 12) the clip-edge columns read 13/255 at most (the glass rim),
and nothing outside the clip changes. The shadow still shows below the dock
(104 -> 0 over 8 px) and fades out inside the gap.

### Follow-up: dock shadow moved inside the dock (2026-12-04, user report)

The gap-confined shadow still showed square "feet" under the dock's rounded bottom corners.
Nested probe: **St draws a negative-spread box-shadow as a square-cornered box** (it ignores
border-radius), and negative spread is the only way to keep a shadow inside Ubuntu Dock's
clip. So no outer dock shadow can be both unclipped and rounded. The dock now uses an inset
shade on the edge facing the screen edge (`DOCK_SHADE` in `lib/theme/glass.js`:
`inset 0 -6px 8px -2px`, 0.7 x `glassShadowAlpha`). It follows border-radius and stays inside
the capsule. Measured on white: 0 darkening below the dock and outside the clip. The top bar
keeps its outer drop shadow, because our own capsule actor is not clipped.

## GNOME Terminal glass module (2026-12-05)

Checked statically against gnome-terminal 3.52.0 / VTE 0.76 (Ubuntu 24.04):

- The toplevel CSS node is `terminal-window` (from the binary's `/org/gnome/terminal/css/terminal.css`).
  The generated GTK 3 CSS parses with 0 errors in `Gtk.CssProvider` (GTK 3, gjs).
- The see-through text area comes from the profile keys `use-transparent-background`,
  `use-theme-transparency` and `background-transparency-percent`. These are applied live to open windows.
  The window frame CSS (title bar, menu bar, tabs, corners, shadow) is loaded only when GTK starts,
  so it shows after every Terminal window is closed and Terminal starts again.
- Only the **default** profile is changed. Other profiles keep their own settings.
- If something regenerates `~/.config/gtk-3.0/gtk.css` (a theming tool), our import block is lost
  until the module is next enabled. The profile part is not affected.
- If the module is on and the user edits the transparency in Terminal's preferences, turning the
  module off restores the value saved when it was turned on, not the edited value.
- At the default 40% transparency, text over a pure white window behind the terminal is below
  4.5:1 contrast. Over normal dark wallpapers it is fine. The user chose this (more see-through);
  the Opacity slider (min 0.3) trades it back.
- Not verified live: the `.tiled-*` classes on snap, symlinked gtk.css.

### Rounded bottom corners (2026-12-05, user report)
GNOME Terminal paints its own square background under the text area (`app-paintable`),
so GTK 3 CSS cannot round the bottom corners. `lib/terminal/corners.js` adds one
`Shell.GLSLEffect` per Terminal window actor (bottom corners only; GTK already rounds the
title bar). Past the arc it clears Terminal's square background and draws a 1 px rim.
Update (user report: shadow still visible at the bottom corners): no shadow is drawn under
the window any more. GTK's side shadow is faded out smoothly over its own reach
(`terminalShadowOffsetY + terminalShadowBlur`, 40 px focused / 24 px unfocused) above the
bottom edge, so it is gone by the corners; below the bottom edge the shell clears it. The top
and the upper sides keep the deep shadow. It is off while the window is maximized, tiled or
fullscreen. Nested check after the update: pixels below the frame are pure background, the
side shadow reaches background at the bottom edge, no JS errors through module off/on.
User confirmed on the live desktop after re-login (2026-12-05): bottom corners rounded, no
shadow at the bottom.

### Window size must not change on focus (2026-12-05, user report)
GTK 3 reserves room around a client-side-decorated window for its `box-shadow`. Our unfocused
(`:backdrop`) shadow was smaller (0 6px 18px) than the focused one (0 10px 30px), so every focus
change resized the window. GNOME Terminal then snapped to whole text rows and drifted by
20–40 px per switch (reproduced in the nested shell). Fix: the `:backdrop` shadow keeps a
transparent copy of the focused shadow, the way Adwaita does, so its reach is identical. Rule for any future
change: `:backdrop` rules may change colours only, never shadow reach, padding, margins,
borders or fonts. Covered by unit tests (`shadowExtents`, all profiles and slider values) and by
`src/scripts/terminal-size-check.sh` (nested shell: 10 focus switches between two Terminals,
sizes unchanged after the fix, changed before it). Nested (1600×900, scale 1): the shader compiles,
corners are rounded, and module off → effect removed and profile restored, on → applied again. No JS errors.
Cost: one offscreen pass per Terminal window, only when that window repaints. No benchmark yet.

## Popups (BoxPointer) (2026-12-05, T-018 / ADR-007)
Measured in the nested shell, GNOME Shell 46.0 (details and numbers: `docs/decisions/ADR-007-liquid-popups.md`).

- GNOME's own motion (static, from the 46.0 sources, P-08): `BoxPointer.open/close` is one
  LINEAR 150 ms `ease()` of opacity (FADE) and translation by `-arrow-rise` (SLIDE); input is
  muted until the open ease ends; the BoxPointer is offscreen-redirected (ALWAYS).
  Verified nested: `PopupAnimation.FULL` (-1) starts the BoxPointer translated by 6 px (`[0,-6]`),
  `FADE` (2) does not; `_muteInput` is false after 400 ms.
- **`menu.actor` is the BoxPointer for the calendar and indicator menus, but not for Quick
  Settings:** `QuickSettingsMenu.actor` is an `St.Widget` wrapper around `menu._boxPointer`,
  and `panel-menu` sits on the wrapper only. A `has_style_class_name('panel-menu')` test on the
  BoxPointer misses it; test the BoxPointer or its parent. The glass is `bin.get_child()` in
  every top-bar menu surveyed.
- Glass geometry: right after the original `open()` the glass has **no allocation on a menu's
  first open**, and a stale one when the content size changed since the last open. The first
  `notify::allocation` carries the right rect and arrives before the first paint; when the size
  is unchanged the signal does not fire and the open-time rect is right. Rects must exclude the
  BoxPointer's own SLIDE translation (6 px in y).
- Switching menus: `open(FADE)` of the new menu is called before `close(FADE)` of the old one
  (24–73 ms earlier in the probe).
- Curve: `Transition.set_cubic_bezier_progress()` exists in GJS 46.0 and works; (0.38, 1.21,
  0.22, 1) overshoots only 1.4 % on a 1→2 scale, `EASE_OUT_BACK` about 10 %. Chosen by the
  user (2026-12-05): `EASE_OUT_BACK` is the default; the bézier and a no-overshoot "settle"
  curve are options in the Glass Tweaks app.
- Clipping: no clipping of the glass at scale 1.3 or translation ±200 px (x) / +200 px (y); the
  BoxPointer's paint volume grows with the transformed glass. The shadow ends in a straight
  rectangular edge, as it already does at scale 1. The user looked at it (2026-12-05) and finds it normal.
- Other extensions: of the four enabled in the live session (ding, tiling-assistant,
  ubuntu-appindicators, ubuntu-dock) none overrides `BoxPointer.open/close`. Ubuntu Dock only uses
  `PopupAnimation` constants and sets `xOffset/yOffset` on its own menus, which share the
  BoxPointer prototype: our hook must pass non-`panel-menu` BoxPointers through untouched.
- Known noise: stopping the nested shell with `global.context.terminate()` logs 11
  `Gjs-CRITICAL` `kill-window-effects` lines after "Shutting down GNOME Shell" (GNOME's
  `windowManager.js` connects that signal; nothing in `src/extension` references it). Not
  re-tested with a window-close stop; accepted by the user (2026-12-05).

### Popups: water drop (2026-12-06, T-026)
- The drop is our own `St.Widget` in `uiGroup`, inserted just below the menu's top actor (the BoxPointer, or
  Quick Settings' wrapper). Checked in the nested shell: always below the calendar and Quick Settings menus.
  Ubuntu Dock and other extensions that add actors to `uiGroup` are not affected by the insert (it does not
  move other children); an extension that re-stacks `uiGroup` while a menu opens could put the drop above the
  menu for its ≤ 380 ms life (not seen; nothing in the nested shell does this).
- The drop's look comes from the **panel** module's stylesheet (`lib/panel/menuCss.js`). With `module-panel`
  off but `module-popups` on, the drop has no style and is invisible (the motion still runs).
- The drop is not reactive and never takes input. The glass is transformed while GNOME already takes input
  (from 150 ms), so a click in the first ~230 ms after open lands only where the growing glass already is.

### Popups: verified in the nested shell (2026-12-06, T-024)
`src/tests/nestedPopups.js`, run twice in a row, 36 checks each, all PASS (GNOME Shell 46.0, nested 1600x900, scale 1).

- **Calendar and Quick Settings** (the two top-bar menus in the nested shell): the glass starts at scale
  0.94 x 0.79 and ends at exactly 1 x 1 with input unmuted; children fade in after it (opacity 0 at ~20 ms,
  255 at 500 ms); after close the BoxPointer is hidden and the glass is back at scale 1, translation 0,
  children 255, no scale transition left. Quick Settings is read through `menu._boxPointer`.
- **Curve styles** (per-frame samples of the calendar glass `scale_y`, 300 ms): Springy peaks at 1.021,
  Soft at 1.003, Settle at 1.0000; all end at exactly 1. Soft is a tiny overshoot because the scale only
  travels 0.79 to 1 (the 1.4 % of ADR-007 is of that span).
- **Off switches**: `open()` without animation, `module-popups` false and Eco all keep `scale_y` at exactly 1.
- **Morph (High)**: calendar to Quick Settings and back: the new glass starts about 755 px away (translation
  -755 / +755, scale clamped to 1.8), the old glass slides toward it, everything ends at identity and the old
  menu is hidden. 755 px is beyond the 200 px of the ADR-007 clipping test; not screenshotted (see the user checklist).
- **Other popups**: a plain `PopupMenu` on a button outside the bar keeps `scale_y` 1 (the hook passes it through).
- **Disable while opening**: glass scale 1, translation 0, no transition, children 255; `BoxPointer.open/close`
  are the stock functions again; enabling restores the hook.
- **Not covered**: AppIndicator (tray) menus (the nested shell has no tray icon, so none were opened) and
  Ubuntu Dock's own context menus (a plain `PopupMenu` stands in).
- **Timing pitfalls found while testing** (they affect any probe, not users): (1) the first open after an
  enable can start late; (2) changing a setting (token override, profile) regenerates the theme CSS, and the
  restyle can land inside the next menu's first frames and fast-forward its animation, so the glass jumps
  to 1. The test waits 1.5 s and opens/closes once after each change; (3) a `GLib` timer in the shell can run
  30-60 ms late right after an open, so the test samples with retries, and the curve test samples per frame
  (`stage` `after-update`) instead of every 8 ms.
- **Known limits**: no concave neck between the bar and the glass; during the morph the content is scaled with
  the glass (up to 1.8x) and may look stretched for a few frames.

