# Architecture — Ubuntu Glass UI

Status: **draft** (written with P-00/P-01, 2026-12-03). Update in the same change
that makes it wrong (`AGENT/rules/03-workflow.md` §5).

Goal of this design: the look can change (user preferences, presets, new phases)
and the system can change (Ubuntu / GNOME / Ubuntu Dock updates) while each kind
of change touches **one** well-known place.

## 1. Where each kind of change lands

| Kind of change | Edit only | Example |
|---|---|---|
| User tweaks the look | Preferences (GSettings), no code | radius 16 → 12, glass alpha, animation speed |
| New look / preset | `lib/theme/presets.js` (built-in) or user preset JSON | "Caelestia dark", "Subtle" |
| New design token | `lib/theme/tokens.js` + the CSS fragment that uses it | add `dockIconGap` |
| Restyle one surface | that surface's `lib/<module>/css.js` | dock hover highlight |
| GNOME / Ubuntu Dock renames an actor or class | `lib/compat/` only | `.dash-background` renamed |
| New GNOME version | `lib/compat/`, `metadata.json` `shell-version`, `docs/compatibility.md` | GNOME 46 → 48 |
| New feature area (later phase) | a new folder in `lib/` + one line in the module registry | `lib/windows/` in Phase 3 |

## 2. Layout

```text
src/
├── extension/                    # UUID: ubuntu-glass@Luma (fixed)
│   ├── metadata.json             # shell-version: ["46"] only
│   ├── extension.js              # wires ModuleManager; no logic
│   ├── prefs.js                  # GTK4/Adw only; never imports St/Clutter/Meta/Shell
│   ├── stylesheet.css            # empty or near-empty; all token-valued CSS is generated
│   ├── schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml
│   └── lib/
│       ├── core/                 # moduleManager.js, scope.js (cleanup), logger.js
│       ├── theme/                # PURE: tokens.js, profiles.js, presets.js, resolve.js, migrate.js
│       ├── style/                # themeManager.js: CSS fragments → generated stylesheet
│       ├── compat/               # ALL version- / Ubuntu-Dock-specific lookups
│       │   ├── shell.js          # version + feature detection
│       │   ├── selectors.js      # every foreign CSS selector / actor name we depend on
│       │   ├── ubuntuDock.js     # finds docks, reports health
│       │   └── panel.js
│       ├── dock/                 # module: index.js (enable/disable), css.js (fragment)
│       ├── panel/                # module: index.js, css.js, background actor
│       └── (windows/ animations/ effects/ … added by later phases)
├── scripts/                      # inspect-environment.sh, backup.sh, install.sh, uninstall.sh, rollback.sh, benchmark.sh
└── tests/                        # gjs unit tests for lib/theme (no running shell needed)
```

Rule of thumb: **only `lib/compat/` may know GNOME Shell or Ubuntu Dock internals
by name**: actor names, style classes, private fields. Modules ask compat.

## 3. Module contract

Every feature is a module registered in one list in `lib/core/moduleManager.js`:

```js
// shape, not final code
{ id: 'dock', settingsKey: 'module-dock', requires: ['ubuntuDock'], create: () => new DockModule() }
```

- `enable(ctx)` / `disable()` only. `ctx` gives settings, resolved tokens, the
  ThemeManager, compat, and a fresh `Scope`.
- `Scope` (`lib/core/scope.js`) records every cleanup: `connectObject`,
  timeout/idle ids, `InjectionManager`, added actors, added style classes. `disable()`
  calls `scope.dispose()`. Leaks become structurally hard.
- ModuleManager enables modules whose toggle is on *and* whose `compat` health check
  passes. An exception in one module is caught, logged, and leaves only that module off.
- Toggling a module in Preferences enables or disables just that module live.

## 4. Tokens → CSS (how the look flows)

St CSS has no variables, so token values are written into CSS at runtime
(ADR-002):

```text
tokens.js (defaults, versioned)
  ← preset        (built-in or user JSON: the look)
  ← profiles.js   (Eco / Balanced / High: cost-related tokens only)
  ← token-overrides (GSettings: user's slider tweaks)
  = resolved tokens (validated, clamped, contrast-checked)  ← pure, unit-tested
        │
        ▼
each enabled module's css.js(tokens, selectors) → CSS fragment
        │
        ▼
ThemeManager: concat → write $XDG_CACHE_HOME/ubuntu-glass/theme-<hash>.css
              → St.Theme.load_stylesheet(); unload the previous file
```

Regeneration triggers (event-driven, coalesced into one idle callback): our
settings changed, a module toggled, `St.Settings` `enable-animations` changed
(durations go to 0 for reduced motion), and the St theme context `changed`.
On `changed`, ThemeManager only *checks* that its file is still among the theme's custom
stylesheets and re-loads it if missing. Loading a sheet itself emits `changed`, so a blind
reload would loop.

Idle cost: zero. Nothing runs until one of those events fires.

## 5. Settings (one source of truth)

Schema `org.gnome.shell.extensions.ubuntu-glass`, v1:

| Key | Type | Purpose |
|---|---|---|
| `settings-version` | `u` | Migrations when keys change |
| `quality-profile` | enum `eco`/`balanced`/`high` | default `balanced` |
| `module-dock`, `module-panel`, … | `b` | per-module on/off |
| `active-preset` | `s` | built-in id or user preset name |
| `user-presets` | `s` (JSON) | user-saved presets; import/export as files from prefs |
| `token-overrides` | `s` (JSON) | slider tweaks on top of the preset |

JSON payloads carry `tokenSchema: <n>`. `lib/theme/migrate.js` upgrades old
presets, so a preset exported today still loads after a token rename.

## 6. Surviving system updates

1. **Feature detection over version checks** in `lib/compat/shell.js`.
2. **Health checks**: each compat adapter verifies that what it needs exists, such as
   Ubuntu Dock enabled, `#dashtodockContainer` found, `Main.panel` present. On
   failure, the dependent module stays off and logs one warning. The desktop stays stock.
3. **`metadata.json` lists only tested versions.** A GNOME update disables us
   (stock look) rather than half-working.
4. **Upgrade checklist** (after any Ubuntu/GNOME/Ubuntu Dock update): run the
   auditor → diff `docs/environment.md` → unit tests → nested-shell run → read
   compat warnings in the journal → fix in `lib/compat/` → bump `shell-version`.

## 7. Phase map (later phases get their own plan when reached)

| Phase | Plan | Adds | Notes / decided |
|---|---|---|---|
| 0 | P-00 | repo, audit, scripts, baseline | |
| 1 | P-01 | core, theme, compat, dock + panel capsule, prefs v1 | dark fixed palette; floating single bar |
| 2 | P-02 | `lib/effects/` static blur (`Shell.BlurEffect`), shadows | blur reuse policy per ADR-003 |
| 3 | P-03 | `lib/windows/` radius, border, focus | our focus border **replaces** Tiling Assistant's hint (ADR-004); user approves the gsettings change then |
| 4 | P-04 | `lib/animations/` window + workspace | reduced motion respected |
| 5 | P-05 | Quick Settings, notifications, Overview, light + wallpaper palette | |
| 6 | P-06 | dynamic blur, morphing (opt-in, High) | benchmark gated |
| 7 | P-07 | hardening, packaging, rollback docs | |
