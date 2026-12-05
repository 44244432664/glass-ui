---
id: T-008
title: Pure theme core (tokens, profiles, presets, resolve, colour, CSS helpers)
plan: P-01
status: review
depends_on: [T-007]
---

# T-008: Pure theme core

## What
All visual values live in one place and are combined by one pure function:

```
defaults (tokens.js) ← preset ← quality profile ← user overrides  →  validated, clamped,
contrast-checked tokens + derived durations
```

Everything in this task is **pure JavaScript** (no `St`, no `Gtk`). It runs in plain `gjs`
for unit tests, in the shell (T-009) and in prefs (T-014). Most of the code is given below;
the tests are yours to write.

## Before you start
- Read `docs/architecture.md` §4–5, `AGENT/rules/04-code.md` §4–5 (tokens, readability,
  animation ranges), proposal §3.1 (`idea/…proposal.md`, token table), `tasks/README.md`.

## Steps
1. `src/extension/lib/theme/tokens.js`:
   ```js
   // Design tokens: the ONLY place token values live (AGENT/rules/04-code.md §4).
   // Renaming or removing a key: bump TOKEN_SCHEMA and add a migration in migrate.js.
   export const TOKEN_SCHEMA = 1;

   // type 'color': '#rrggbb'. type 'number': min/max, int rounds. type 'enum': values.
   // tweak: shown as a slider in Preferences (T-014) with this label.
   export const TOKEN_SPEC = {
       // Palette: fixed dark palette for Phase 1 (light/wallpaper palette: Phase 5)
       colorSurface: {type: 'color', default: '#1b1d23'},
       colorText: {type: 'color', default: '#eef0f4'},
       colorTextMuted: {type: 'color', default: '#b4bac6'},
       colorAccent: {type: 'color', default: '#8fb3ff'},
       colorHighlight: {type: 'color', default: '#ffffff'},
       colorShadow: {type: 'color', default: '#000000'},
       // Glass
       surfaceAlpha: {type: 'number', default: 0.75, min: 0.5, max: 1, tweak: {label: 'Glass opacity', step: 0.01}},
       borderAlpha: {type: 'number', default: 0.12, min: 0, max: 0.5},
       borderWidth: {type: 'number', default: 1, min: 0, max: 3, int: true},
       hoverAlpha: {type: 'number', default: 0.12, min: 0, max: 0.4},
       activeAlpha: {type: 'number', default: 0.22, min: 0, max: 0.5},
       shadowAlpha: {type: 'number', default: 0.35, min: 0, max: 0.8, tweak: {label: 'Shadow strength', step: 0.01}},
       shadowBlur: {type: 'number', default: 16, min: 0, max: 40, int: true},
       shadowOffsetY: {type: 'number', default: 4, min: 0, max: 16, int: true},
       // Shape
       radiusPanel: {type: 'number', default: 16, min: 0, max: 24, int: true, tweak: {label: 'Top bar corner radius', step: 1}},
       radiusDock: {type: 'number', default: 20, min: 0, max: 32, int: true, tweak: {label: 'Dock corner radius', step: 1}},
       radiusWindow: {type: 'number', default: 12, min: 0, max: 20, int: true},
       // Spacing scale
       spaceXs: {type: 'number', default: 4, min: 0, max: 32, int: true},
       spaceSm: {type: 'number', default: 8, min: 0, max: 32, int: true},
       spaceMd: {type: 'number', default: 12, min: 0, max: 32, int: true},
       spaceLg: {type: 'number', default: 16, min: 0, max: 32, int: true},
       // Layout. The panel grows by 2 × panelGap (user approved at most 8 px).
       panelBarHeight: {type: 'number', default: 32, min: 28, max: 32, int: true},
       panelGap: {type: 'number', default: 4, min: 0, max: 4, int: true, tweak: {label: 'Top bar gap', step: 1}},
       panelGapX: {type: 'number', default: 8, min: 0, max: 24, int: true},
       dockGap: {type: 'number', default: 8, min: 0, max: 12, int: true},
       // Motion: 0 = shortest, 1 = longest duration inside each allowed range
       motionLength: {type: 'number', default: 0.4, min: 0, max: 1, tweak: {label: 'Animation length', step: 0.05}},
       easing: {type: 'enum', default: 'EASE_OUT_QUAD', values: ['EASE_OUT_QUAD', 'EASE_OUT_CUBIC', 'EASE_IN_OUT_QUAD']},
   };

   // Allowed duration ranges in ms (AGENT/rules/04-code.md §5). Never go outside them.
   export const DURATION_RANGES = {
       hover: [100, 150],
       popup: [150, 220],
       window: [160, 240],
       workspace: [180, 280],
   };

   export function defaultTokens() {
       return Object.fromEntries(Object.entries(TOKEN_SPEC).map(([key, spec]) => [key, spec.default]));
   }
   ```
2. `src/extension/lib/theme/color.js`. Write these functions yourself (all pure):
   - `parseHex(hex)` → `{r, g, b}` (0–255) for `'#rrggbb'` (case-insensitive), else `null`.
   - `rgba(hex, alpha)` → `'rgba(r, g, b, a)'`, alpha clamped to 0–1 and rounded to 3 decimals;
     throws on a bad colour.
   - `compositeOver(fgHex, alpha, bgHex)` → `'#rrggbb'` of `fg·alpha + bg·(1−alpha)` per channel, rounded.
   - `relativeLuminance(hex)` → WCAG 2.x: `c = v/255; lin = c <= 0.03928 ? c/12.92 : ((c+0.055)/1.055)^2.4;
     L = 0.2126·R + 0.7152·G + 0.0722·B`.
   - `contrastRatio(hexA, hexB)` → `(Lmax + 0.05) / (Lmin + 0.05)`.
3. `src/extension/lib/theme/profiles.js`:
   ```js
   // Quality profiles change cost-related tokens only (docs/architecture.md §4).
   export const PROFILE_KEYS = ['shadowAlpha', 'shadowBlur', 'shadowOffsetY', 'motionLength'];

   export const PROFILES = {
       eco: {shadowAlpha: 0.2, shadowBlur: 8, shadowOffsetY: 2, motionLength: 0},
       balanced: {},
       high: {},
   };
   ```
4. `src/extension/lib/theme/presets.js`:
   ```js
   import {TOKEN_SCHEMA} from './tokens.js';

   export const DEFAULT_PRESET_ID = 'glass-dark';

   // A preset is the *look*: {name, tokenSchema, tokens}. Missing tokens use defaults.
   export const BUILTIN_PRESETS = {
       'glass-dark': {name: 'Glass Dark', tokenSchema: TOKEN_SCHEMA, tokens: {}},
       'subtle': {
           name: 'Subtle',
           tokenSchema: TOKEN_SCHEMA,
           tokens: {surfaceAlpha: 0.88, borderAlpha: 0.06, hoverAlpha: 0.08, radiusPanel: 12, radiusDock: 14, shadowAlpha: 0.2},
       },
   };

   export function findPreset(id, userPresets, warnings) {
       if (BUILTIN_PRESETS[id])
           return BUILTIN_PRESETS[id];
       const p = userPresets?.[id];
       if (p && typeof p === 'object' && p.tokens && typeof p.tokens === 'object') {
           const tokenSchema = Number.isInteger(p.tokenSchema) ? p.tokenSchema : TOKEN_SCHEMA;
           return {name: String(p.name ?? id), tokenSchema, tokens: p.tokens};
       }
       warnings.push(`preset ${id} not found; using ${DEFAULT_PRESET_ID}`);
       return BUILTIN_PRESETS[DEFAULT_PRESET_ID];
   }

   // [{id, name, builtin}] with built-ins first, then user presets sorted by name.
   export function listPresets(userPresets) {
       const builtin = Object.entries(BUILTIN_PRESETS).map(([id, p]) => ({id, name: p.name, builtin: true}));
       const user = Object.entries(userPresets ?? {})
           .filter(([id]) => !BUILTIN_PRESETS[id])
           .map(([id, p]) => ({id, name: String(p?.name ?? id), builtin: false}))
           .sort((a, b) => a.name.localeCompare(b.name));
       return [...builtin, ...user];
   }
   ```
5. `src/extension/lib/theme/migrate.js`:
   ```js
   import {TOKEN_SCHEMA} from './tokens.js';

   // fromVersion -> (tokens) => tokens valid for fromVersion + 1.
   // To rename a token: bump TOKEN_SCHEMA and add MIGRATIONS.set(oldVersion, fn).
   const MIGRATIONS = new Map();

   export function migrateTokens(tokens, fromSchema, warnings) {
       let out = {...tokens};
       let version = Number.isInteger(fromSchema) ? fromSchema : TOKEN_SCHEMA;
       if (version > TOKEN_SCHEMA) {
           warnings.push(`tokens come from newer schema ${version}; unknown keys will be ignored`);
           return out;
       }
       while (version < TOKEN_SCHEMA) {
           const step = MIGRATIONS.get(version);
           if (step)
               out = step(out);
           version++;
       }
       return out;
   }
   ```
6. `src/extension/lib/theme/resolve.js`:
   ```js
   import {TOKEN_SCHEMA, TOKEN_SPEC, DURATION_RANGES, defaultTokens} from './tokens.js';
   import {PROFILES} from './profiles.js';
   import {findPreset} from './presets.js';
   import {migrateTokens} from './migrate.js';
   import {parseHex, compositeOver, contrastRatio} from './color.js';

   const MIN_CONTRAST = 4.5; // WCAG AA body text

   export function parseJsonObject(text, what, warnings) {
       let value;
       try {
           value = JSON.parse(text || '{}');
       } catch (e) {
           warnings.push(`${what}: invalid JSON (${e.message}); ignored`);
           return {};
       }
       if (value === null || typeof value !== 'object' || Array.isArray(value)) {
           warnings.push(`${what}: not a JSON object; ignored`);
           return {};
       }
       return value;
   }

   function validateValue(spec, value) {
       switch (spec.type) {
           case 'color':
               return typeof value === 'string' && parseHex(value) ? value.toLowerCase() : undefined;
           case 'number': {
               if (typeof value !== 'number' || !Number.isFinite(value))
                   return undefined;
               const clamped = Math.min(spec.max, Math.max(spec.min, value));
               return spec.int ? Math.round(clamped) : clamped;
           }
           case 'enum':
               return spec.values.includes(value) ? value : undefined;
           default:
               return undefined;
       }
   }

   // Keeps only known keys with valid values (numbers are clamped). Pushes warnings.
   export function validateTokens(partial, warnings, where) {
       const out = {};
       for (const [key, value] of Object.entries(partial ?? {})) {
           const spec = TOKEN_SPEC[key];
           if (!spec) {
               warnings.push(`${where}: unknown token ${key}; ignored`);
               continue;
           }
           const valid = validateValue(spec, value);
           if (valid === undefined) {
               warnings.push(`${where}: bad value for ${key}: ${JSON.stringify(value)}; ignored`);
               continue;
           }
           if (valid !== value && spec.type === 'number')
               warnings.push(`${where}: ${key} clamped ${value} -> ${valid}`);
           out[key] = valid;
       }
       return out;
   }

   function textContrastOk(tokens, alpha) {
       return ['#ffffff', '#000000'].every(backdrop =>
           contrastRatio(tokens.colorText, compositeOver(tokens.colorSurface, alpha, backdrop)) >= MIN_CONTRAST);
   }

   // Raises surfaceAlpha until text on glass meets AA over both white and black backdrops.
   function ensureContrast(tokens, warnings) {
       const start = tokens.surfaceAlpha;
       let alpha = start;
       while (!textContrastOk(tokens, alpha) && alpha < 1)
           alpha = Math.min(1, Math.round((alpha + 0.01) * 100) / 100);
       if (alpha !== start)
           warnings.push(`surfaceAlpha raised ${start} -> ${alpha} for text contrast`);
       if (!textContrastOk(tokens, alpha))
           warnings.push('text contrast is below 4.5:1 even at full opacity; check colorText/colorSurface');
       tokens.surfaceAlpha = alpha;
   }

   // durationHover, durationPopup, durationWindow, durationWorkspace (ms). 0 when reduced motion.
   export function deriveDurations(motionLength, reducedMotion) {
       const out = {};
       for (const [name, [min, max]] of Object.entries(DURATION_RANGES)) {
           const key = `duration${name[0].toUpperCase()}${name.slice(1)}`;
           out[key] = reducedMotion ? 0 : Math.round(min + motionLength * (max - min));
       }
       return out;
   }

   export function resolveTokens({
       presetId = 'glass-dark',
       userPresetsJson = '{}',
       profile = 'balanced',
       overridesJson = '{}',
       reducedMotion = false,
   } = {}) {
       const warnings = [];
       const userPresets = parseJsonObject(userPresetsJson, 'user-presets', warnings);
       const preset = findPreset(presetId, userPresets, warnings);
       const presetTokens = validateTokens(
           migrateTokens(preset.tokens, preset.tokenSchema, warnings), warnings, `preset ${presetId}`);

       let profileTokens = PROFILES[profile];
       if (!profileTokens) {
           warnings.push(`unknown profile ${profile}; using balanced`);
           profileTokens = PROFILES.balanced;
       }

       const overrides = parseJsonObject(overridesJson, 'token-overrides', warnings);
       const overrideSchema = Number.isInteger(overrides.tokenSchema) ? overrides.tokenSchema : TOKEN_SCHEMA;
       const overrideTokens = validateTokens(
           migrateTokens(overrides.tokens ?? {}, overrideSchema, warnings), warnings, 'token-overrides');

       const tokens = {...defaultTokens(), ...presetTokens, ...profileTokens, ...overrideTokens};
       ensureContrast(tokens, warnings);
       Object.assign(tokens, deriveDurations(tokens.motionLength, reducedMotion));
       return {tokens: Object.freeze(tokens), warnings};
   }
   ```
7. `src/extension/lib/style/css.js` (pure CSS-text helpers for module fragments):
   ```js
   export const px = n => `${Math.round(n)}px`;
   export const ms = n => `${Math.round(n)}ms`;

   // rule('#a, #b', {'border-radius': px(4), color: undefined}) ->
   // "#a, #b {\n  border-radius: 4px;\n}"   (undefined/null values are skipped)
   export function rule(selectors, props) {
       const selector = Array.isArray(selectors) ? selectors.join(',\n') : selectors;
       const body = Object.entries(props)
           .filter(([, value]) => value !== undefined && value !== null)
           .map(([name, value]) => `  ${name}: ${value};`)
           .join('\n');
       return `${selector} {\n${body}\n}`;
   }
   ```
8. Tests (add each suite to `src/tests/run.js`):
   - `tokens.test.js`: every default passes `validateTokens` with no warnings; every number
     default is inside its min/max; every `tweak` has a non-empty label and step > 0;
     `DURATION_RANGES` match the proposal (hover 100–150, popup 150–220, window 160–240,
     workspace 180–280).
   - `color.test.js`: `contrastRatio('#000000', '#ffffff')` within 0.01 of 21; same colour → 1;
     `rgba('#ff0000', 0.5)` === `'rgba(255, 0, 0, 0.5)'`; `compositeOver('#000000', 0.5, '#ffffff')`
     === `'#808080'`; `parseHex('nope')` === null.
   - `resolve.test.js`: defaults → no warnings, `surfaceAlpha` 0.75; override
     `{"tokenSchema":1,"tokens":{"radiusDock":10}}` → 10; override 99 → clamped to 32 with a
     warning; unknown key → warning, ignored; invalid JSON → warning, defaults; unknown preset →
     warning, Glass Dark; user preset used when `active-preset` is its id; `eco` lowers
     `shadowAlpha` to 0.2; override beats profile; `reducedMotion: true` → all four durations 0;
     `motionLength` 0 → each duration equals its range minimum; `colorText: '#777777'` →
     a contrast warning and `surfaceAlpha` > 0.75; returned tokens are frozen.
   - `css.test.js`: `rule()` exact output for one and two selectors; undefined values skipped; `px(3.6)` → `'4px'`.
   - `presets.test.js`: `listPresets({})` returns the two built-ins first; a user preset whose id
     equals a built-in id is not listed twice; `findPreset` of a malformed user preset falls back with a warning.
9. `bash src/scripts/check.sh` must pass (ESLint enforces purity of these files).

## Files allowed to change
- `src/extension/lib/theme/{tokens,color,profiles,presets,migrate,resolve}.js` (new)
- `src/extension/lib/style/css.js` (new)
- `src/tests/run.js` (register suites)
- `src/tests/{tokens,color,resolve,css,presets}.test.js` (new)

## Acceptance
- [x] `gjs -m src/tests/run.js`: all suites pass, ≥ 30 tests total
- [x] `bash src/scripts/check.sh` passes
- [x] No token value (colour, px, alpha, ms) appears in any file outside `lib/theme/` (`grep -rnE "#[0-9a-fA-F]{6}|[0-9]+px" src/extension --include=*.js` and check every hit)
- [x] Lifecycle test: not applicable (pure code, nothing enabled)

## Rollback
`git revert` the commit. Nothing runs in the shell yet.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-03: given code copied as specified; `color.js` written (hex parse, rgba, composite,
  WCAG luminance/contrast). Five test suites, 48 new tests. check.sh 6/6 PASS, 63 tests total.

## Report
### Report: T-008

**Summary:** Pure theme core: tokens (+ duration ranges), colour maths, profiles, presets,
migrations, `resolveTokens()` (layering, validation, clamping, AA contrast guard, durations,
reduced motion) and CSS text helpers. Runs in plain gjs.

**Files changed:** `lib/theme/{tokens,color,profiles,presets,migrate,resolve}.js`, `lib/style/css.js`,
`src/tests/run.js`, `src/tests/{tokens,color,resolve,css,presets}.test.js`.

**Verified:** `check.sh` 6/6 PASS; `63 passed, 0 failed`. Default palette passes AA over white and
black backdrops at alpha 0.75 (test "defaults: no warnings").

**Checked statically only:** ESLint purity rule (no St/Gtk imports in theme/ and style/css.js).
Token-value grep outside `lib/theme/`: one hit, the example in the `rule()` doc comment.

**Not verified:** nothing visual in this task.

**Performance:** pure functions, run only on settings events.

**Rollback:** delete the new files and the suite lines in `run.js`. Tested: n/a.

**Open issues:** none.
