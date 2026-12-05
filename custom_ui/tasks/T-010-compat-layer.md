---
id: T-010
title: Compat layer v1 (shell version, selectors, Ubuntu Dock + panel adapters)
plan: P-01
status: review
depends_on: [T-007, T-017]
---

# T-010: Compat layer v1

## What
Create `lib/compat/`, the **only** place that knows GNOME Shell or Ubuntu Dock internals by
name (`docs/architecture.md` §2 and §6). When Ubuntu or GNOME updates break something, the fix
goes here and nowhere else. It provides:
- `shell.js`: the shell's major version, with a warning on untested versions;
- `selectors.js`: every foreign CSS selector / actor name we use;
- `ubuntuDock.js`: is Ubuntu Dock active? (live updates when it is enabled or disabled);
- `panel.js`: the panel actors we need;
- `index.js`: `Compat` with `isAvailable(featureId)`, `get(featureId)`, `subscribe(fn)`.

`ModuleManager` (T-007) already calls `compat.isAvailable()` and `compat.subscribe()`.

## Before you start
- Read `docs/architecture.md` §2, §6; `tasks/README.md`; `docs/compatibility.md` (T-002).
- Facts checked in the GNOME 46.0 sources and Ubuntu Dock v90 (`/usr/share/gnome-shell/extensions/ubuntu-dock@ubuntu.com/`):
  - `ExtensionState` (from `resource:///org/gnome/shell/misc/extensionUtils.js`):
    `ACTIVE = 1`, `INACTIVE = 2`, `ERROR = 3`, … (GNOME 46 renamed `ENABLED` → `ACTIVE`).
  - `Main.extensionManager.lookup(uuid)` returns an object with `.state` (or undefined).
    `Main.extensionManager` emits `'extension-state-changed'` with `(manager, extension)`;
    it is a JS signal emitter (`connect` / `disconnect` work).
  - `Config.PACKAGE_VERSION` is `'46.0'` (`resource:///org/gnome/shell/misc/config.js`).
  - `Main.layoutManager.uiGroup` has `name: 'uiGroup'` (so CSS `#uiGroup` matches).
    Dock containers (name `dashtodockContainer`) and `panelBox` are its children.
  - Ubuntu Dock CSS structure: `#dashtodockContainer.<position> #dash .dash-background`;
    position classes `bottom|top|left|right`, plus `fixed`, `extended`, `shrink`;
    icons are GNOME 46 `AppIcon`s with class **`.overview-tile`** inside `.dash-item-container`,
    states `.running`, `.focused`; icon `.overview-icon`; running dot **`.app-grid-running-dot`**
    (its `background-color` is read by Ubuntu Dock to paint the DOTS indicator); show-apps
    button `.show-apps`; separator `.dash-separator`.
    **Trap:** Ubuntu Dock's own stylesheet still has `.app-well-app` rules. That is the
    pre-GNOME-46 class name and matches nothing on 46. Don't copy those selectors.
  - Yaru panel: `#panel` (height `2.2em`), `#panel .panel-button` (pill via 3 px transparent
    border + inset box-shadow), pseudo-classes `:hover`, `:active`, `:checked`, `:focus`;
    `#panel:overview` while the Overview is shown.

## Steps
1. `src/extension/lib/compat/selectors.js`:
   ```js
   // Every foreign selector / actor name we depend on. Ubuntu Dock v90 + Yaru (GNOME 46).
   // If an update renames something, change it HERE only and note it in docs/compatibility.md.
   export const ROOT = '#uiGroup'; // prefix: raises specificity above Yaru / Ubuntu Dock rules

   export const UBUNTU_DOCK_UUID = 'ubuntu-dock@ubuntu.com';

   export const DOCK = {
       containerName: 'dashtodockContainer',
       container: `${ROOT} #dashtodockContainer`,
       positions: ['bottom', 'top', 'left', 'right'],
       dash: '#dash',
       background: '.dash-background',
       item: '.dash-item-container',
       appIcon: '.overview-tile',
       showApps: '.show-apps',
       icon: '.overview-icon',
       runningDot: '.app-grid-running-dot',
       separator: '.dash-separator',
       running: '.running',
       focused: '.focused',
   };

   export const PANEL = {
       panel: `${ROOT} #panel`,
       button: '.panel-button',
       overviewPseudo: ':overview',
   };
   ```
2. `src/extension/lib/compat/shell.js`:
   ```js
   import * as Config from 'resource:///org/gnome/shell/misc/config.js';

   export const TESTED_MAJORS = [46];
   export const SHELL_MAJOR = Number.parseInt(Config.PACKAGE_VERSION, 10);

   export function warnIfUntested(log) {
       if (!TESTED_MAJORS.includes(SHELL_MAJOR))
           log.warn(`GNOME Shell ${Config.PACKAGE_VERSION} is untested; run the upgrade checklist (docs/architecture.md §6)`);
   }
   ```
3. `src/extension/lib/compat/ubuntuDock.js`:
   ```js
   import * as Main from 'resource:///org/gnome/shell/ui/main.js';
   import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
   import {UBUNTU_DOCK_UUID, DOCK} from './selectors.js';

   /** Tracks whether Ubuntu Dock is active. Calls onChange() when that flips. */
   export class UbuntuDockAdapter {
       #onChange;
       #log;
       #signalId = 0;
       #available = false;

       constructor(onChange, log) {
           this.#onChange = onChange;
           this.#log = log;
       }

       get available() {
           return this.#available;
       }

       enable() {
           this.#signalId = Main.extensionManager.connect('extension-state-changed', (_m, ext) => {
               if (ext?.uuid === UBUNTU_DOCK_UUID)
                   this.#update();
           });
           this.#update();
       }

       disable() {
           if (this.#signalId)
               Main.extensionManager.disconnect(this.#signalId);
           this.#signalId = 0;
           this.#available = false;
       }

       /** Dock container actors currently on stage (one per monitor with a dock). */
       containers() {
           return Main.layoutManager.uiGroup.get_children()
               .filter(actor => actor.name === DOCK.containerName);
       }

       #update() {
           const now = Main.extensionManager.lookup(UBUNTU_DOCK_UUID)?.state === ExtensionState.ACTIVE;
           if (now === this.#available)
               return;
           this.#available = now;
           this.#log.debug(`Ubuntu Dock ${now ? 'active' : 'inactive'}`);
           this.#onChange();
       }
   }
   ```
4. `src/extension/lib/compat/panel.js`: class `PanelAdapter` with `enable()` / `disable()` (no-ops
   apart from setting `#available = Boolean(Main.panel && Main.layoutManager.panelBox)`),
   `get available()`, and getters `panel` (`Main.panel`), `panelBox` (`Main.layoutManager.panelBox`),
   `uiGroup` (`Main.layoutManager.uiGroup`). Keep it under 40 lines.
5. `src/extension/lib/compat/index.js`:
   ```js
   import {Listeners} from '../core/listeners.js';
   import {createLogger} from '../core/logger.js';
   import {warnIfUntested} from './shell.js';
   import {UbuntuDockAdapter} from './ubuntuDock.js';
   import {PanelAdapter} from './panel.js';

   /** Feature ids: 'ubuntuDock', 'panel'. Used by MODULE_INFO[].requires. */
   export class Compat {
       #listeners = new Listeners();
       #adapters = new Map();
       #log = createLogger('compat');

       enable() {
           warnIfUntested(this.#log);
           this.#adapters.set('ubuntuDock', new UbuntuDockAdapter(() => this.#listeners.emit(), this.#log));
           this.#adapters.set('panel', new PanelAdapter());
           for (const adapter of this.#adapters.values())
               adapter.enable();
       }

       disable() {
           for (const adapter of this.#adapters.values())
               adapter.disable();
           this.#adapters.clear();
           this.#listeners.clear();
       }

       isAvailable(featureId) {
           return this.#adapters.get(featureId)?.available ?? false;
       }

       get(featureId) {
           return this.#adapters.get(featureId) ?? null;
       }

       subscribe(fn) {
           return this.#listeners.add(fn);
       }

       unsubscribe(id) {
           this.#listeners.remove(id);
       }
   }
   ```
6. Wire into `extension.js`: create and `enable()` Compat **before** ThemeManager; pass
   `compat` in the ModuleManager ctx; in `disable()` the order is modules → theme → compat.
7. Add one line to `docs/compatibility.md` § "Facts checked statically":
   "`lib/compat/selectors.js` is the single list of foreign selectors and actor names (T-010)."
8. `bash src/scripts/check.sh`; then run nested (pre-approved):
   ```bash
   grep -n 'ubuntu-glass:compat' .nested/shell-*.log    # no "untested" warning on 46
   bash src/scripts/nested-ctl.sh gnome-extensions info ubuntu-dock@ubuntu.com   # State: ACTIVE
   ```
   Optional (record result either way): `nested-ctl.sh gnome-extensions disable ubuntu-dock@ubuntu.com`.
   Session-mode extensions may refuse to disable. If it works, the log should show
   `Ubuntu Dock inactive` (debug level; run nested with `G_MESSAGES_DEBUG=all` only if needed),
   then re-enable it.
9. 2× enable/disable cycles of our extension; no errors in the log.

## Files allowed to change
- `src/extension/lib/compat/{selectors,shell,ubuntuDock,panel,index}.js` (new)
- `src/extension/extension.js`
- `docs/compatibility.md` (one line)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] `grep -rn "dashtodock\|panel-button\|#panel\|ubuntu-dock@" src/extension --include=*.js` finds hits **only** in `lib/compat/`
- [x] Nested: no errors; no "untested" warning on 46.0
- [x] 2× enable/disable cycles clean (`extension-state-changed` handler disconnected: after disable, toggling Ubuntu Dock, if possible, logs nothing from us)

## Rollback
`git revert` the commit. Nested only.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-03: compat files written as specified; `panel.js` is 30 lines. Optional Ubuntu Dock
  disable test not run (session-mode extension; would need debug logging). Instead verified that
  the `extension-state-changed` handler is disconnected by code reading (`disable()` disconnects
  the stored id) and that 2 cycles produce no errors.

## Report
### Report: T-010

**Summary:** `lib/compat/` (selectors, shell version, Ubuntu Dock adapter with live state,
panel adapter, `Compat` facade). Wired before ThemeManager; disable order modules → theme → compat.

**Files changed:** `lib/compat/{selectors,shell,ubuntuDock,panel,index}.js`, `extension.js`,
`docs/compatibility.md` (one line).

**Verified:** check.sh 6/6 PASS. Foreign-name grep: hits only in `lib/compat/`. Nested: no
`ubuntu-glass:compat` "untested" warning on 46.0; `ubuntu-dock@ubuntu.com` State ACTIVE;
2× enable/disable clean.

**Checked statically only:** signal disconnect in `UbuntuDockAdapter.disable()`.

**Not verified:** Ubuntu Dock enable/disable flip in nested (optional step skipped; see Log).
T-011 verifies the dock module turns on with the dock present.

**Performance:** one signal handler on `Main.extensionManager`; no timers.

**Rollback:** delete `lib/compat/`, revert `extension.js`. Nested only.

**Open issues:** none.
