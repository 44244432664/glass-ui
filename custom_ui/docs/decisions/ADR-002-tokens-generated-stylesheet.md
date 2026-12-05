# ADR-002: Generate the stylesheet from design tokens at runtime

- Status: proposed (with P-01)
- Phase: 1

## Context
St CSS has no variables. Rule 04 §4 requires every token value to live in
`lib/theme/tokens.js`. The user wants live sliders and presets, so values change at runtime.

## Options
1. **Runtime generation:** each module's `css.js(tokens)` returns a fragment. ThemeManager
   writes one cache file and loads it with `St.Theme.load_stylesheet()`. Chosen.
2. Build-time generation of `stylesheet.css`: simple, but sliders and presets would need a rebuild.
3. Inline `actor.set_style()` everywhere: scattered, fights other extensions' inline styles,
   and cannot reach actors we don't own.

## Decision
Option 1. Regeneration is event-driven only (settings, module toggles, reduced-motion
change, theme context change), coalesced into one idle callback. The cache file is
removed on disable.

## Consequences
- One code path covers presets, sliders, profiles, reduced motion and module toggles.
- Disabling a module removes its CSS. No leftover styling.
- Needs verification on GNOME 46 that a shell theme reload doesn't drop our sheet (T-009).
- Writes one small file under `$XDG_CACHE_HOME/ubuntu-glass/`.
