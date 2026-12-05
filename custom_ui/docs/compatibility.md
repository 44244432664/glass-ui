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
