---
id: T-009
title: ThemeManager (tokens → generated stylesheet, event-driven)
plan: P-01
status: review
depends_on: [T-008, T-017]
---

# T-009: ThemeManager (tokens → generated stylesheet, event-driven)

## What
The shell-side service that turns resolved tokens plus each module's CSS fragment into one
stylesheet file and loads it into GNOME Shell's theme (ADR-002). It regenerates only on events:
our settings change, a module adds or removes its fragment, the reduced-motion setting
changes. It never uses timers apart from one coalescing idle callback. On disable it unloads
and deletes its file.

## Before you start
- Read `docs/decisions/ADR-002-tokens-generated-stylesheet.md`, `docs/architecture.md` §4,
  `tasks/README.md` pitfalls 2 and 3 (important!), `AGENT/rules/05-performance.md` §1.
- Facts checked in the GNOME 46.0 sources (`ui/main.js`, `ui/extensionSystem.js`):
  - `St.ThemeContext.get_for_stage(global.stage).get_theme()` returns the current `St.Theme`.
    It has `load_stylesheet(Gio.File)` (throws `GLib.Error` on failure),
    `unload_stylesheet(Gio.File)` and `get_custom_stylesheets()` (array of `Gio.File`).
  - `Main.loadTheme()` creates a **new** theme and re-loads every custom stylesheet from the old
    one, so our sheet survives shell theme reloads.
  - Loading/unloading a stylesheet makes the theme context emit `changed` (Ubuntu Dock listens
    to it and re-reads its theme. Good for us, but it means we must not reload on `changed`).

## Steps
1. Create `src/extension/lib/style/themeManager.js`:
   ```js
   import GLib from 'gi://GLib';
   import Gio from 'gi://Gio';
   import St from 'gi://St';
   import {resolveTokens} from '../theme/resolve.js';
   import {Listeners} from '../core/listeners.js';
   import {Scope} from '../core/scope.js';
   import {createLogger} from '../core/logger.js';

   const THEME_KEYS = new Set(['quality-profile', 'active-preset', 'user-presets', 'token-overrides']);
   const CACHE_DIR_NAME = 'ubuntu-glass';
   const FILE_PREFIX = 'theme-';

   function currentTheme() {
       // Always fetch fresh: the shell replaces the theme object on reload.
       return St.ThemeContext.get_for_stage(global.stage).get_theme();
   }

   /**
    * Builds one stylesheet from module fragments and loads it (docs/decisions/ADR-002).
    * Modules call setFragment(id, tokens => cssText) / removeFragment(id), and may
    * subscribe(tokens => ...) for values they need outside CSS.
    */
   export class ThemeManager {
       #settings;
       #scope = null;
       #fragments = new Map();
       #listeners = new Listeners();
       #tokens = null;
       #cacheDir = '';
       #file = null;
       #hash = '';
       #idleId = 0;
       #log = createLogger('theme');

       constructor(settings) {
           this.#settings = settings;
       }

       get tokens() {
           return this.#tokens;
       }

       enable() {
           this.#scope = new Scope(this.#log);
           this.#cacheDir = GLib.build_filenamev([GLib.get_user_cache_dir(), CACHE_DIR_NAME]);
           GLib.mkdir_with_parents(this.#cacheDir, 0o700);
           this.#deleteOwnFiles();

           this.#scope.connect(this.#settings, 'changed', (_s, key) => {
               if (THEME_KEYS.has(key))
                   this.#invalidate();
           });
           this.#scope.connect(St.Settings.get(), 'notify::enable-animations', () => this.#invalidate());
           this.#scope.connect(St.ThemeContext.get_for_stage(global.stage), 'changed',
               () => this.#ensureLoaded());

           this.#recompute();
           this.#apply();
       }

       disable() {
           this.#scope?.dispose();
           this.#scope = null;
           this.#idleId = 0;
           if (this.#file) {
               currentTheme().unload_stylesheet(this.#file);
               this.#deleteFile(this.#file);
           }
           this.#file = null;
           this.#hash = '';
           this.#fragments.clear();
           this.#listeners.clear();
           this.#tokens = null;
       }

       setFragment(id, fragmentFn) {
           this.#fragments.set(id, fragmentFn);
           this.#queueApply();
       }

       removeFragment(id) {
           if (this.#fragments.delete(id))
               this.#queueApply();
       }

       subscribe(fn) {
           return this.#listeners.add(fn);
       }

       unsubscribe(id) {
           this.#listeners.remove(id);
       }

       #invalidate() {
           this.#recompute();
           this.#listeners.emit(this.#tokens);
           this.#queueApply();
       }

       #recompute() {
           const s = this.#settings;
           const {tokens, warnings} = resolveTokens({
               presetId: s.get_string('active-preset'),
               userPresetsJson: s.get_string('user-presets'),
               profile: s.get_string('quality-profile'),
               overridesJson: s.get_string('token-overrides'),
               reducedMotion: !St.Settings.get().enable_animations,
           });
           for (const w of warnings)
               this.#log.warn(w);
           this.#tokens = tokens;
       }

       #queueApply() {
           if (this.#idleId || !this.#scope)
               return;
           this.#idleId = this.#scope.idle(() => {
               this.#idleId = 0;
               this.#apply();
               return GLib.SOURCE_REMOVE;
           });
       }

       #apply() {
           const parts = [
               '/* ubuntu-glass: generated, do not edit (docs/decisions/ADR-002). */',
               `/* tokens: ${JSON.stringify(this.#tokens)} */`,
           ];
           for (const [id, fragmentFn] of this.#fragments) {
               try {
                   parts.push(`/* ${id} */\n${fragmentFn(this.#tokens)}`);
               } catch (e) {
                   this.#log.error(`fragment ${id} failed: ${e}`);
               }
           }
           const css = parts.join('\n');
           const hash = GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, css, -1).slice(0, 16);
           if (hash === this.#hash)
               return;

           const file = Gio.File.new_for_path(
               GLib.build_filenamev([this.#cacheDir, `${FILE_PREFIX}${hash}.css`]));
           file.replace_contents(new TextEncoder().encode(css), null, false,
               Gio.FileCreateFlags.REPLACE_DESTINATION, null);
           try {
               currentTheme().load_stylesheet(file);
           } catch (e) {
               this.#log.error(`stylesheet rejected, keeping previous one: ${e.message}`);
               this.#deleteFile(file);
               return;
           }
           const old = this.#file;
           this.#file = file;
           this.#hash = hash;
           if (old) {
               currentTheme().unload_stylesheet(old);
               this.#deleteFile(old);
           }
       }

       // Called on theme context 'changed'. Only re-load if our sheet went missing:
       // load_stylesheet itself emits 'changed', so reloading blindly would loop.
       #ensureLoaded() {
           if (!this.#file)
               return;
           const loaded = currentTheme().get_custom_stylesheets().some(f => f.equal(this.#file));
           if (loaded)
               return;
           this.#log.debug('stylesheet missing after theme change; loading again');
           currentTheme().load_stylesheet(this.#file);
       }

       #deleteFile(file) {
           try {
               file.delete(null);
           } catch (e) {
               this.#log.debug(`could not delete ${file.get_path()}: ${e.message}`);
           }
       }

       // Remove leftovers from a crashed session. Only our own theme-*.css files.
       #deleteOwnFiles() {
           const dir = Gio.File.new_for_path(this.#cacheDir);
           const children = dir.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
           let info;
           while ((info = children.next_file(null))) {
               const name = info.get_name();
               if (name.startsWith(FILE_PREFIX) && name.endsWith('.css'))
                   this.#deleteFile(dir.get_child(name));
           }
           children.close(null);
       }
   }
   ```
2. Wire it into `src/extension/extension.js` (theme before modules; modules disabled first):
   ```js
   import {ThemeManager} from './lib/style/themeManager.js';
   // enable():
   this._settings = this.getSettings();
   this._theme = new ThemeManager(this._settings);
   this._theme.enable();
   this._modules = new ModuleManager(MODULES, {settings: this._settings, theme: this._theme});
   this._modules.enable();
   // disable():
   this._modules?.disable();
   this._modules = null;
   this._theme?.disable();
   this._theme = null;
   this._settings = null;
   ```
3. `bash src/scripts/check.sh` must pass.
4. Nested test (`bash src/scripts/nested.sh` in the background). With no modules
   yet, the stylesheet only contains the header with the tokens JSON, which is enough to test the pipeline:
   ```bash
   ls .nested/cache/ubuntu-glass/                     # exactly one theme-<hash>.css
   head -c 300 .nested/cache/ubuntu-glass/theme-*.css # header + tokens, durationHover 120
   bash src/scripts/nested-ctl.sh set quality-profile "'eco'"
   ls .nested/cache/ubuntu-glass/                     # a NEW single file (different hash); shadowAlpha 0.2 inside
   bash src/scripts/nested-ctl.sh gsettings set org.gnome.desktop.interface enable-animations false
   grep -o '"durationHover":[0-9]*' .nested/cache/ubuntu-glass/theme-*.css   # 0
   bash src/scripts/nested-ctl.sh gsettings set org.gnome.desktop.interface enable-animations true
   bash src/scripts/nested-ctl.sh set token-overrides "'not json'"
   grep -n 'invalid JSON' .nested/shell-*.log         # one warning, shell fine
   bash src/scripts/nested-ctl.sh set token-overrides "'{}'"
   bash src/scripts/nested-ctl.sh set quality-profile "'balanced'"
   bash src/scripts/nested-ctl.sh gnome-extensions disable ubuntu-glass@Luma
   ls .nested/cache/ubuntu-glass/                     # empty
   bash src/scripts/nested-ctl.sh gnome-extensions enable ubuntu-glass@Luma
   ls .nested/cache/ubuntu-glass/                     # one file again
   ```
   (The `gsettings set org.gnome.desktop.interface ...` lines go to the **isolated** nested
   dconf via `nested-ctl.sh`. Never run them without `nested-ctl.sh`.)
5. Idle check (nested): leave the nested shell alone for 60 s and confirm the log gets no new
   `ubuntu-glass` lines and the cache dir doesn't change (`ls -l --time-style=+%T`).
6. Close the nested shell. Update `docs/architecture.md` §4 only if the implementation differs from it.

## Files allowed to change
- `src/extension/lib/style/themeManager.js` (new)
- `src/extension/extension.js`
- `docs/architecture.md` (only if something differs)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] Nested: exactly one `theme-*.css` while enabled; it changes when profile/overrides/reduced-motion change; the cache dir is empty after disable
- [x] Invalid `token-overrides` JSON logs one warning and does not break anything
- [x] Idle: no log lines and no file changes in 60 s without interaction
- [x] No `JS ERROR` / `CRITICAL` from ubuntu-glass in the nested log
- [x] 2× enable/disable cycles clean

## Rollback
`git revert` the commit. Nested only; live system untouched.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-03: `themeManager.js` copied as specified; wired into `extension.js` together with
  T-010's Compat (one nested run covered both). No difference from `docs/architecture.md` §4.

## Report
### Report: T-009

**Summary:** ThemeManager resolves tokens, concatenates module fragments, writes
`$XDG_CACHE_HOME/ubuntu-glass/theme-<hash>.css`, loads it and unloads the previous one. Regenerates
only on our theme keys, `enable-animations`, or fragment changes (one coalesced idle).

**Files changed:** `lib/style/themeManager.js` (new), `extension.js`.

**Verified (nested, log `.nested/shell-20261203-233201.log`):**
- One `theme-4409926e9f78c1ab.css` at start; header + tokens JSON.
- `quality-profile eco` → a single new file, `"shadowAlpha":0.2`.
- `enable-animations false` (isolated dconf) → `"durationHover":0`; back to true → 100 (eco: motionLength 0).
- `token-overrides 'not json'` → exactly one `[ubuntu-glass:theme] token-overrides: invalid JSON` warning; shell fine.
- Reset to balanced → back to the first hash (deterministic).
- 2× disable/enable: cache dir empty after each disable, one file after each enable.
- Idle 60 s: our log lines 8 → 8; cache listing identical (mtime 23:32:54).
- No `JS ERROR` / `TypeError` / `CRITICAL` from ubuntu-glass.

**Not verified:** nothing visual yet (no fragments).

**Performance:** no timers; one idle source only after an event.

**Rollback:** delete `themeManager.js`, revert `extension.js`. Nested only.

**Open issues:** none.
