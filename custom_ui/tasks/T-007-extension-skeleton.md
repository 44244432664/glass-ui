---
id: T-007
title: Extension skeleton (metadata, core, schema v1, test harness)
plan: P-01
status: review
depends_on: [T-001, T-002, T-003, T-004, T-005, T-006]
---

# T-007: Extension skeleton (metadata, core, schema v1, test harness)

## What
Create the extension that every later task plugs into. It loads and does nothing visible
yet. It contains:
- `metadata.json`, `extension.js` (wiring only), an empty `stylesheet.css`;
- the GSettings schema v1 (all keys Phase 1 needs);
- the core: `logger.js`, `listeners.js`, `scope.js` (cleanup ledger),
  `moduleInfo.js` (pure module list), `registry.js`, `moduleManager.js`;
- a plain-gjs unit-test harness with tests for `Listeners`, `Scope` and the schema keys.

It is *not* run in a shell yet. T-017 adds the scripts to run it nested.

## Before you start
- Read `docs/architecture.md` §2–3 and §5, `AGENT/rules/04-code.md` §1–2, `tasks/README.md`
  (cheat sheet + pitfalls 1 and 8).
- P-00 must be `done`.

## Steps
1. `src/extension/metadata.json`:
   ```json
   {
     "uuid": "ubuntu-glass@Luma",
     "name": "Glass UI for Ubuntu",
     "description": "Caelestia-inspired glass look for stock Ubuntu GNOME. Changes appearance only.",
     "shell-version": ["46"],
     "settings-schema": "org.gnome.shell.extensions.ubuntu-glass",
     "version": 1
   }
   ```
2. `src/extension/stylesheet.css` with one comment line:
   `/* Intentionally empty: styles are generated from design tokens (docs/decisions/ADR-002). */`
3. `src/extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml`:
   ```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <schemalist>
     <enum id="org.gnome.shell.extensions.ubuntu-glass.QualityProfile">
       <value nick="eco" value="0"/>
       <value nick="balanced" value="1"/>
       <value nick="high" value="2"/>
     </enum>
     <schema id="org.gnome.shell.extensions.ubuntu-glass" path="/org/gnome/shell/extensions/ubuntu-glass/">
       <key name="settings-version" type="u">
         <default>1</default>
         <summary>Settings layout version</summary>
         <description>Used to migrate settings when keys change. Do not edit.</description>
       </key>
       <key name="quality-profile" enum="org.gnome.shell.extensions.ubuntu-glass.QualityProfile">
         <default>'balanced'</default>
         <summary>Quality profile</summary>
         <description>Eco, Balanced or High. Controls the cost of effects.</description>
       </key>
       <key name="module-dock" type="b">
         <default>true</default>
         <summary>Style the dock</summary>
         <description>Glass capsule look for Ubuntu Dock.</description>
       </key>
       <key name="module-panel" type="b">
         <default>true</default>
         <summary>Style the top bar</summary>
         <description>Floating glass top bar.</description>
       </key>
       <key name="active-preset" type="s">
         <default>'glass-dark'</default>
         <summary>Active preset</summary>
         <description>Id of a built-in or user preset.</description>
       </key>
       <key name="user-presets" type="s">
         <default>'{}'</default>
         <summary>User presets (JSON)</summary>
         <description>Object of id to {name, tokenSchema, tokens}. Edited through Preferences.</description>
       </key>
       <key name="token-overrides" type="s">
         <default>'{}'</default>
         <summary>Token overrides (JSON)</summary>
         <description>{tokenSchema, tokens} applied on top of the preset and profile. Edited through Preferences.</description>
       </key>
     </schema>
   </schemalist>
   ```
4. `src/extension/lib/core/logger.js` (pure):
   ```js
   // Prefixed logging: [ubuntu-glass:<name>]. Never log in per-frame or per-event hot paths.
   export function createLogger(name) {
       const tag = `[ubuntu-glass:${name}]`;
       return {
           debug: (...args) => console.debug(tag, ...args),
           log: (...args) => console.log(tag, ...args),
           warn: (...args) => console.warn(tag, ...args),
           error: (...args) => console.error(tag, ...args),
       };
   }
   ```
5. `src/extension/lib/core/listeners.js` (pure):
   ```js
   // Minimal callback list. Used instead of GObject signals for our own plain classes.
   export class Listeners {
       #next = 1;
       #fns = new Map();

       add(fn) {
           const id = this.#next++;
           this.#fns.set(id, fn);
           return id;
       }

       remove(id) {
           this.#fns.delete(id);
       }

       emit(...args) {
           for (const fn of [...this.#fns.values()])
               fn(...args);
       }

       clear() {
           this.#fns.clear();
       }
   }
   ```
6. `src/extension/lib/core/scope.js`. Copy exactly; this is the leak guard every module uses:
   ```js
   import GLib from 'gi://GLib';
   import GObject from 'gi://GObject';

   /**
    * Cleanup ledger. Everything a module creates is registered here and undone,
    * newest first, by dispose(). See docs/architecture.md §3.
    */
   export class Scope {
       #cleanups = [];
       #sources = new Set();
       #disposed = false;
       #log;

       constructor(log = null) {
           this.#log = log;
       }

       get disposed() {
           return this.#disposed;
       }

       /** Register any cleanup function. */
       add(fn) {
           if (this.#disposed)
               throw new Error('Scope already disposed');
           this.#cleanups.push(fn);
       }

       /** obj.connect() that is disconnected on dispose (skipped if obj was destroyed). */
       connect(obj, signal, handler) {
           const id = obj.connect(signal, handler);
           let alive = true;
           let destroyId = 0;
           if (obj instanceof GObject.Object &&
               GObject.signal_lookup('destroy', obj.constructor.$gtype)) {
               destroyId = obj.connect('destroy', () => {
                   alive = false;
               });
           }
           this.add(() => {
               if (!alive)
                   return;
               obj.disconnect(id);
               if (destroyId)
                   obj.disconnect(destroyId);
           });
           return id;
       }

       /** GLib.idle_add that is removed on dispose. callback returns GLib.SOURCE_REMOVE/CONTINUE. */
       idle(callback, priority = GLib.PRIORITY_DEFAULT_IDLE) {
           const id = GLib.idle_add(priority, () => this.#runSource(id, callback));
           this.#sources.add(id);
           return id;
       }

       /** GLib.timeout_add (milliseconds) that is removed on dispose. */
       timeout(ms, callback) {
           const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => this.#runSource(id, callback));
           this.#sources.add(id);
           return id;
       }

       /** Cancel a source created by idle()/timeout() early. Safe to call twice. */
       removeSource(id) {
           if (this.#sources.delete(id))
               GLib.Source.remove(id);
       }

       /** add_style_class_name() that is undone on dispose. */
       addStyleClass(actor, name) {
           actor.add_style_class_name(name);
           this.add(() => actor.remove_style_class_name(name));
       }

       /** Destroy this actor on dispose. Returns the actor. */
       adopt(actor) {
           this.add(() => actor.destroy());
           return actor;
       }

       dispose() {
           if (this.#disposed)
               return;
           this.#disposed = true;
           for (const id of this.#sources)
               GLib.Source.remove(id);
           this.#sources.clear();
           while (this.#cleanups.length) {
               const fn = this.#cleanups.pop();
               try {
                   fn();
               } catch (e) {
                   this.#log?.warn(`cleanup failed: ${e.message}`);
               }
           }
       }

       #runSource(id, callback) {
           let keep = false;
           try {
               keep = callback() === GLib.SOURCE_CONTINUE;
           } catch (e) {
               this.#log?.error(e);
           }
           if (!keep)
               this.#sources.delete(id);
           return keep ? GLib.SOURCE_CONTINUE : GLib.SOURCE_REMOVE;
       }
   }
   ```
7. `src/extension/lib/core/moduleInfo.js` (pure; prefs and tests import it):
   ```js
   // One entry per feature module. settingsKey MUST exist in the schema
   // (a missing key crashes the shell); src/tests/moduleInfo.test.js checks this.
   // requires: compat feature ids (see lib/compat/index.js) that must be available.
   export const MODULE_INFO = [
       {
           id: 'dock',
           settingsKey: 'module-dock',
           title: 'Dock',
           description: 'Glass capsule look for Ubuntu Dock',
           requires: ['ubuntuDock'],
       },
       {
           id: 'panel',
           settingsKey: 'module-panel',
           title: 'Top bar',
           description: 'Floating glass top bar',
           requires: ['panel'],
       },
   ];
   ```
8. `src/extension/lib/core/registry.js` (shell side). Factories are added by T-011 and T-013:
   ```js
   import {MODULE_INFO} from './moduleInfo.js';

   // id -> () => module object with enable(ctx) and disable().
   // Later tasks add one import + one line here.
   const FACTORIES = {};

   // Only modules that have a factory are managed. Order = enable order.
   export const MODULES = MODULE_INFO
       .filter(info => FACTORIES[info.id])
       .map(info => ({...info, create: FACTORIES[info.id]}));
   ```
9. `src/extension/lib/core/moduleManager.js`:
   ```js
   import {Scope} from './scope.js';
   import {createLogger} from './logger.js';

   /**
    * Starts and stops feature modules according to their settings toggle and
    * compat availability. A module that throws in enable() is disposed and stays
    * off until its toggle changes. ctx: {settings, theme?, compat?}.
    */
   export class ModuleManager {
       #defs;
       #ctx;
       #running = new Map();
       #failed = new Set();
       #scope = null;
       #compatListener = 0;
       #log = createLogger('modules');

       constructor(defs, ctx) {
           this.#defs = defs;
           this.#ctx = ctx;
       }

       enable() {
           this.#scope = new Scope(this.#log);
           const schema = this.#ctx.settings.settings_schema;
           for (const def of this.#defs) {
               if (!schema.has_key(def.settingsKey)) {
                   this.#log.error(`schema has no key ${def.settingsKey}; module ${def.id} stays off`);
                   this.#failed.add(def.id);
               }
           }
           this.#scope.connect(this.#ctx.settings, 'changed', (_settings, key) => {
               const def = this.#defs.find(d => d.settingsKey === key);
               if (!def || !schema.has_key(key))
                   return;
               this.#failed.delete(def.id);
               this.sync();
           });
           if (this.#ctx.compat) {
               this.#compatListener = this.#ctx.compat.subscribe(() => this.sync());
               this.#scope.add(() => this.#ctx.compat.unsubscribe(this.#compatListener));
           }
           this.sync();
           this.#log.log(`enabled; running: ${[...this.#running.keys()].join(', ') || 'none'}`);
       }

       disable() {
           for (const id of [...this.#running.keys()].reverse())
               this.#stop(id);
           this.#failed.clear();
           this.#scope?.dispose();
           this.#scope = null;
           this.#log.log('disabled');
       }

       sync() {
           for (const def of this.#defs) {
               const want = this.#wanted(def);
               const on = this.#running.has(def.id);
               if (want && !on)
                   this.#start(def);
               else if (!want && on)
                   this.#stop(def.id);
           }
       }

       #wanted(def) {
           if (this.#failed.has(def.id))
               return false;
           if (!this.#ctx.settings.get_boolean(def.settingsKey))
               return false;
           return (def.requires ?? []).every(req => this.#ctx.compat?.isAvailable(req) ?? false);
       }

       #start(def) {
           const log = createLogger(def.id);
           const scope = new Scope(log);
           let module = null;
           try {
               module = def.create();
               module.enable({...this.#ctx, scope, log});
               this.#running.set(def.id, {module, scope});
               log.debug('enabled');
           } catch (e) {
               log.error(`enable failed; module stays off: ${e}`);
               console.error(e);
               try {
                   module?.disable();
               } catch (e2) {
                   log.warn(`disable after failed enable also failed: ${e2}`);
               }
               scope.dispose();
               this.#ctx.theme?.removeFragment(def.id);
               this.#failed.add(def.id);
           }
       }

       #stop(id) {
           const entry = this.#running.get(id);
           this.#running.delete(id);
           try {
               entry.module.disable();
           } catch (e) {
               createLogger(id).error(`disable failed: ${e}`);
           }
           entry.scope.dispose();
           this.#ctx.theme?.removeFragment(id);
       }
   }
   ```
10. `src/extension/extension.js` (T-009 and T-010 will add `theme` and `compat` to ctx):
    ```js
    import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
    import {ModuleManager} from './lib/core/moduleManager.js';
    import {MODULES} from './lib/core/registry.js';

    export default class UbuntuGlassExtension extends Extension {
        enable() {
            this._settings = this.getSettings();
            this._modules = new ModuleManager(MODULES, {settings: this._settings});
            this._modules.enable();
        }

        disable() {
            this._modules?.disable();
            this._modules = null;
            this._settings = null;
        }
    }
    ```
11. Unit-test harness. `src/tests/assert.js`:
    ```js
    export function ok(value, msg = 'expected truthy') {
        if (!value)
            throw new Error(msg);
    }
    export function equal(actual, expected, msg = '') {
        if (actual !== expected)
            throw new Error(`${msg} expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    }
    export function deepEqual(actual, expected, msg = '') {
        const a = JSON.stringify(actual);
        const b = JSON.stringify(expected);
        if (a !== b)
            throw new Error(`${msg} expected ${b}, got ${a}`);
    }
    export function throws(fn, msg = 'expected an exception') {
        try {
            fn();
        } catch {
            return;
        }
        throw new Error(msg);
    }
    ```
    `src/tests/run.js`:
    ```js
    import System from 'system';
    import * as listeners from './listeners.test.js';
    import * as scope from './scope.test.js';
    import * as moduleInfo from './moduleInfo.test.js';

    // Add new suites here.
    const suites = {listeners, scope, moduleInfo};

    let passed = 0;
    let failed = 0;
    for (const [suite, mod] of Object.entries(suites)) {
        for (const [name, fn] of Object.entries(mod.tests)) {
            try {
                fn();
                passed++;
                print(`ok    ${suite}: ${name}`);
            } catch (e) {
                failed++;
                printerr(`FAIL  ${suite}: ${name}\n      ${e.message}`);
            }
        }
    }
    print(`${passed} passed, ${failed} failed`);
    System.exit(failed ? 1 : 0);
    ```
12. Test files. Each exports `export const tests = { 'name': () => {...}, ... }`.
    - `src/tests/listeners.test.js`: add+emit calls fn with args; remove stops calls;
      clear stops all; removing inside emit doesn't throw.
    - `src/tests/scope.test.js` (imports `GLib`, `Gio`):
      - cleanups run newest-first (push into an array, check order);
      - `add()` after `dispose()` throws; `dispose()` twice is a no-op;
      - a throwing cleanup doesn't stop the others;
      - `idle()` callback does not run after dispose: create it, dispose, then
        `GLib.MainContext.default().iteration(false)` a few times, assert not called;
      - `idle()` callback runs once when iterated, and `dispose()` afterwards logs no critical;
      - `connect()` is disconnected: `const a = new Gio.SimpleAction({name: 'x'})`,
        `scope.connect(a, 'notify::enabled', () => n++)`, toggle `a.enabled`, dispose, toggle
        again; `n` must be 1.
    - `src/tests/moduleInfo.test.js`: read the schema XML file as text
      (`GLib.file_get_contents` on the path resolved from `import.meta.url`:
      `GLib.filename_from_uri(import.meta.url)[0]`, then `GLib.path_get_dirname`, then
      `../extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml`) and assert
      every `MODULE_INFO[i].settingsKey` appears as `<key name="KEY"`; also ids are unique.
13. Run `bash src/scripts/check.sh`. Expected: eslint, shellcheck, metadata, schemas,
    unit-tests and pack all PASS.

## Files allowed to change
- `src/extension/metadata.json`, `src/extension/extension.js`, `src/extension/stylesheet.css`
- `src/extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml`
- `src/extension/lib/core/{logger,listeners,scope,moduleInfo,registry,moduleManager}.js`
- `src/tests/{assert,run,listeners.test,scope.test,moduleInfo.test}.js`

## Acceptance
- [x] `bash src/scripts/check.sh` exits 0 with all six checks PASS
- [x] `gjs -m src/tests/run.js` prints ≥ 12 `ok` lines and `0 failed` (15 ok)
- [x] No `imports.` usage, no top-level side effects (`grep -rn "imports\.\|GLib.idle_add\|connect(" src/extension --include=*.js` and check every hit is inside a method)
- [ ] Lifecycle test: done in T-017 (first nested run). Mark "needs T-017" here.

## Rollback
`git revert` the task's commit, or delete the files listed above. Nothing is installed.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-03: started. P-00 tasks are in `review`, not `done`; the user's instruction "implement
  phase 1" (2026-12-03) takes precedence (AGENTS.md §2), so Phase 1 starts on top of them.
- 2026-12-03: all files written as specified. Added one extra test (`removeSource twice is safe`)
  and one (`module settings keys are unique`). check.sh: 6/6 PASS, 15 tests ok.

## Report
### Report: T-007

**Summary:** Extension skeleton: metadata (UUID `ubuntu-glass@Luma`, shell 46), schema v1,
core (logger, listeners, Scope, moduleInfo, registry, ModuleManager), wiring-only
`extension.js`, and a plain-gjs unit-test harness.

**Files changed:** exactly the files listed under "Files allowed to change".

**Verified:** `bash src/scripts/check.sh` → eslint, shellcheck, metadata, schemas, unit-tests
(15 passed, 0 failed), pack all PASS.

**Checked statically only:** no `imports.` usage; every `connect(` / `idle_add` is inside a method.

**Not verified:** lifecycle in a shell: needs T-017 (first nested run).

**Performance:** no idle work (no module registered yet).

**Rollback:** delete the files listed above; nothing is installed. Tested: n/a.

**Open issues:** none.
