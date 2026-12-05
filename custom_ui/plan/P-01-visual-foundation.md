---
id: P-01
title: Visual foundation (core, tokens, dock capsule, floating panel, prefs v1)
phase: 1
status: approved
created: 2026-12-03
approved_by_user: 2026-12-03
---

# P-01: Visual foundation

## Goal
The user sees a dark glass look on the **existing Ubuntu Dock** (floating capsule,
tint, soft border/shadow, clean indicators and hover) and a **floating single top
bar**. Everything is driven by design tokens they can tweak live in Preferences
(profile, per-module toggles, sliders, presets). Every dock and panel behaviour
works exactly as before. No blur yet (Phase 2).

## Inputs
- Environment: P-00 snapshot / `docs/environment.md` (T-002), baseline (T-006)
- Proposal §3.1 (tokens), §4.1 (dock/panel), §7 (layout)
- `docs/architecture.md` (module contract, tokens → CSS, compat layer)
- ADR-001 (style Ubuntu Dock), ADR-002 (generated stylesheet), ADR-003 (licence/reuse)
- User decisions 2026-12-03: style Ubuntu Dock; floating single bar; fixed dark palette
  first; prefs = profile + module toggles + token sliders + presets with import/export

## Approach

### Core (built once, used by every later phase)
- ES-module extension, GNOME 46 only: `Extension`, `InjectionManager`
  (`resource:///org/gnome/shell/extensions/extension.js`), `this.getSettings()`.
- `ModuleManager`: registry, per-module toggle, compat health gate, per-module try/catch.
- `Scope`: one cleanup ledger per module (signals via `connectObject`, GLib source ids,
  actors, style classes, injections).
- GSettings schema v1 (see `docs/architecture.md` §5), `glib-compile-schemas --strict`.

### Theme (pure JS: no `gi://St`, so prefs and unit tests can import it)
- `tokens.js`: radius, border, alpha, shadow, spacing, durations, easing, the dark palette.
  Starting values are in the proposal's ranges (panel radius 16, window radius 12, alpha 0.75,
  hover 120 ms, popup 180 ms).
- `profiles.js` (Eco / Balanced / High), `presets.js` (built-in "Glass Dark" and "Subtle"),
  `resolve.js` (layering + clamping + WCAG AA check of text on glass composited over both
  white and black backdrops; alpha is raised automatically if contrast fails),
  `migrate.js` (`tokenSchema` upgrades).

### Style
- `ThemeManager` concatenates CSS fragments from enabled modules, writes
  `$XDG_CACHE_HOME/ubuntu-glass/theme-<hash>.css`, and calls
  `St.ThemeContext.get_for_stage(global.stage).get_theme().load_stylesheet()` /
  `unload_stylesheet()`. *(Checked statically in the GNOME 46.0 sources: the shell's
  extension system uses the same calls, and `Main.loadTheme()` carries custom stylesheets
  over to the new theme via `get_custom_stylesheets()`. Loading a sheet emits the theme
  context `changed` signal, so ThemeManager must never reload blindly on `changed`; T-009.)*
- Regeneration only on events, coalesced into one idle callback (removed on disable).
- Reduced motion: when `St.Settings.get().enable_animations` is false, all transition
  durations are generated as 0.

### Compat (only place that names foreign internals)
- `selectors.js`: Ubuntu Dock v90 / Yaru names we style, e.g. `#dashtodockContainer`,
  `.dash-background`, `.dash-item-container`, `.overview-tile`, `.app-grid-running-dot`, `#panel`.
- `ubuntuDock.js`: detects Ubuntu Dock via `Main.extensionManager.lookup()` and listens to
  `extension-state-changed`, so the dock module turns on and off with it. *(Checked
  statically: GNOME 46 uses `ExtensionState.ACTIVE` / `INACTIVE`, not `ENABLED`.)*
- Known interaction: Ubuntu Dock copies the dash background's **top** border onto the
  left side as an inline style (`theming.js` `_adjustTheme`). Our dock border must be
  uniform on all sides. Ubuntu Dock re-reads the theme on the theme context `changed`
  signal, which our stylesheet load emits (behaviour confirmed in nested shell in T-011).
- Specificity: all our selectors start with `#uiGroup` (the shell's top UI actor, which
  contains the dock and panel), so they beat Yaru and Ubuntu Dock rules without `!important`.

### Dock module (CSS only, no actor changes, no dock gsettings touched)
- Capsule `.dash-background`: radius, dark tint at token alpha, 1 px light border, soft shadow,
  gap from the bottom edge, uniform icon spacing, running dots and focused-app indicator,
  hover highlight with a CSS transition (no scale or translation that would move hitboxes).
- Applies to every dock instance (multi-monitor) and in the Overview automatically, since it is CSS.

### Panel module (floating single bar)
- Requirement: **buttons stay clickable up to the top screen edge** (rule 01 §1, hitboxes).
  So the panel itself stays full-size and transparent, and the floating capsule is
  drawn by a separate **non-reactive** background actor inset by a margin.
- Technique (actor placement and how it follows panelBox visibility, fullscreen, Overview)
  is decided by a spike (T-012) and recorded as ADR-005 before T-013. Known constraint:
  `Panel.vfunc_allocate` only allocates its three boxes, so a plain extra child of `#panel`
  would not be laid out. The spike tries a sibling actor under `panelBox` in `uiGroup` first.
- Panel button hover/active pills restyled. Popup menus and Quick Settings wait for Phase 5.

### Preferences v1 (`prefs.js`, GTK4 + libadwaita, separate process)
- General: quality profile, active preset. Modules: one switch per module.
  Appearance: sliders for radius, glass opacity, shadow strength, animation speed (live).
  Presets: save current, delete, import/export JSON (`Gtk.FileDialog`).

## Conflicts
| Other code | Surface | How we avoid clashing |
|---|---|---|
| Ubuntu Dock v90 | dock | Style only through CSS. Never call its code or change its settings. Its inline `border-left` copy is handled by uniform borders |
| Yaru shell theme | dock, panel | Our selectors must win specificity. Verified per selector in nested shell |
| DING (desktop icons) | desktop | Not touched. Check no overlap with the bottom dock gap |
| Tiling Assistant | windows | Not touched in Phase 1 (ADR-004 applies in Phase 3) |
| AppIndicators | panel tray icons | Panel styling must keep icon sizes and menus; in the manual checklist |

## Decisions (were open points; answered by the user 2026-12-03)
1. **Panel height:** approved. The floating bar may add up to 8 px to the panel's height
   (token `panelGap` × 2, clamped to 0–4 px each side).
2. **UUID:** `ubuntu-glass@Luma`.

## Risks and rollback
| Risk | Likelihood | Impact | Mitigation / rollback |
|---|---|---|---|
| Panel background actor misplaced (fullscreen, Overview, monitor change) | Medium | Medium | Spike T-012 first; follow panelBox visibility, not timers |
| Panel hitbox shrinks | Low | High | Panel stays full-size; measured in T-012 and the manual checklist |
| Ubuntu Dock update renames classes | Medium (over time) | Low | Selectors only in `compat/selectors.js`; health check turns the module off → stock dock |
| Generated stylesheet lost after a shell theme reload | Medium | Low | ThemeManager re-loads on theme context `changed` (T-009) |
| Extension error breaks the shell | Low | High | Nested shell first. Live: `gnome-extensions disable ubuntu-glass@Luma`, then logout/login. `rollback.sh` from P-00 |
| Contrast too low on bright wallpapers | Medium | Medium | `resolve.js` AA check against white and black; user checks visually on light and dark wallpaper |

Every task's rollback: `git revert` its commit; live: disable the UUID. Our only
persistent state is our own schema keys and the cache file (removed on disable).

## Performance
Phase 1 is static CSS plus one non-reactive actor. Expected idle cost: none (no timers,
no per-frame work, signals only for settings and theme changes). Same across profiles,
except shadow strength and hover duration. Measured: `benchmark.sh` idle + open/close
A/B vs. the T-006 baseline → `docs/benchmarks/`.

## Out of scope
- Blur of any kind (Phase 2), window decoration (3), animations beyond CSS hover transitions (4).
- Popup menus, Quick Settings, notifications, Overview restyle, light mode, wallpaper palette (5).
- Changing any Ubuntu Dock, Tiling Assistant, or GNOME gsettings key.
- Separate floating islands (user chose single bar; possible later as a preset).

## Tasks
| ID | Title | Depends on |
|---|---|---|
| T-007 | Extension skeleton: metadata, `extension.js`, core (ModuleManager, Scope, logger), schema v1 | P-00 done |
| T-017 | Dev scripts: build/install/uninstall, isolated nested-shell run + control | T-007 |
| T-008 | Pure theme core: tokens, profiles, presets, resolve (+ contrast), migrate; gjs unit tests | T-007 |
| T-009 | ThemeManager: fragments → generated stylesheet, load/unload, event-driven regen, reduced motion | T-008, T-017 |
| T-010 | Compat v1: shell feature detection, selectors, Ubuntu Dock + panel adapters with health checks | T-007, T-017 |
| T-011 | Dock module: capsule glass via CSS | T-009, T-010, T-017 |
| T-012 | Spike: floating panel background technique, hitbox measurement → ADR-005 | T-009, T-010, T-017 |
| T-013 | Panel module: floating single bar | T-012 |
| T-014 | Prefs v1: profile, presets select, module toggles, token sliders | T-008, T-011, T-013 |
| T-015 | Presets: save / delete / import / export JSON | T-014 |
| T-016 | Phase 1 verification: lifecycle tests, journal, idle A/B, user's manual checklist, docs | T-011, T-013, T-015 |

Live install and enable happen only in T-016 at the FINAL GATE, after nested-shell runs: the
single approval of the whole project (user instruction 2026-12-03; see `tasks/README.md`).

## Change log
- 2026-12-03: approved by the user (panel height OK, UUID `ubuntu-glass@Luma`). During task
  breakdown: T-007 split, with scripts moved to new **T-017** to keep each task ≤ ~300 lines.
  Notes added from a static read of the GNOME 46.0 / Ubuntu Dock v90 sources (stylesheet
  carry-over, `changed` loop hazard, `ExtensionState.ACTIVE`, `#uiGroup` specificity, panel allocation,
  GNOME 46 dock classes `.overview-tile` / `.app-grid-running-dot`). Task cards written: `tasks/`.
- 2026-12-03: approval policy changed by the user: no prompts during implementation, at most one
  (T-016 FINAL GATE) after the UI is built and self-verified. `AGENT/rules/` left unedited; the user's
  instruction takes precedence (`AGENTS.md` §2) and is recorded in `tasks/README.md`.
- 2026-12-04: user decision after the live checklist: dock and top bar more transparent. Default
  `surfaceAlpha` 0.75 → **0.65**, the lowest value that still passes the AA text-contrast guard
  over a white backdrop (an alternative of 0.60 for the dock only was offered and not chosen).
- 2026-12-04 (later): user asked for 40–45% ("almost glass-like") and chose "both 42% + darker
  text area". Glass `surfaceAlpha` 0.42 (min 0.35) for dock and top bar. The AA contrast guard no
  longer raises the glass: top-bar buttons get a resting pill of the surface colour
  (`panelPillAlpha`, derived in `resolve.js`) raised until text on glass + pill meets 4.5:1 over
  white and black backdrops (default pill 0.39). Rule 04 §4 still holds for all text; the dock
  carries no text.
