---
id: T-020
title: "Popups wiring: schema key, module info, compat PopupsAdapter, empty module"
plan: P-08
status: review         # P-08 approved by the user 2026-12-05
depends_on: [T-018]
---

# T-020: Popups wiring (schema key, module info, compat adapter, empty module)

## What
Plumbing only. Add the `module-popups` on/off switch, a compat adapter that is the **only**
place naming GNOME's BoxPointer internals, and an empty `PopupsModule` that the
ModuleManager starts and stops. After this task the Modules page in Preferences shows a
"Liquid popups" switch, and nothing on screen changes.

## Before you start
- Read `plan/P-08-liquid-popups.md` ("Ownership", "Code layout"), `docs/decisions/ADR-007-liquid-popups.md`.
- Read how an existing module is wired end to end: `src/extension/lib/core/moduleInfo.js`,
  `src/extension/lib/core/registry.js`, `src/extension/lib/compat/index.js`,
  `src/extension/lib/compat/panel.js` (adapter shape), `src/extension/lib/switcher/index.js`
  (smallest module), and the schema file.
- `tasks/README.md` pitfall 1: **every key the code reads must exist in the schema**, or the
  shell aborts. `src/tests/moduleInfo.test.js` checks module keys.
- GNOME 46 facts: `resource:///org/gnome/shell/ui/boxpointer.js` exports `BoxPointer` (class)
  and `PopupAnimation = {NONE: 0, SLIDE: 1, FADE: 2, FULL: ~0}`. Its fixed animation time is
  150 ms. `PanelMenu.Button` adds the style class `panel-menu` to `menu.actor`. That is the
  BoxPointer for the calendar and indicator menus, but **for Quick Settings it is an
  `St.Widget` wrapper around the BoxPointer** (ADR-007, measured nested), so the class is on
  the BoxPointer's **parent** there. A test on the BoxPointer alone misses Quick Settings.
  The glass is the BoxPointer's `bin` child (also in Quick Settings). `setPosition()` stores
  the opening button in `_sourceActor`. Dock and app context menus use the same BoxPointer
  class but have no `panel-menu` on the BoxPointer or its parent.

## Steps
1. Schema `src/extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml`: after
   the `module-terminal` key, add:
   ```xml
   <key name="module-popups" type="b">
     <default>true</default>
     <summary>Liquid popups</summary>
     <description>Top-bar menus grow out of the bar with a soft elastic motion. Off: GNOME's own fade.</description>
   </key>
   ```
2. `src/extension/lib/compat/selectors.js`: add one entry to `PANEL_MENU`:
   ```js
   // Style class PanelMenu.Button puts on `menu.actor` (GNOME 46): the BoxPointer itself, or its
   // wrapper in Quick Settings (ADR-007).
   boxClass: 'panel-menu',
   ```
3. New file `src/extension/lib/compat/popups.js`:
   ```js
   import * as BoxPointer from 'resource:///org/gnome/shell/ui/boxpointer.js';
   import {PANEL_MENU} from './selectors.js';

   // POPUP_ANIMATION_TIME in GNOME 46 ui/boxpointer.js (not exported). See ADR-007.
   const GNOME_POPUP_MS = 150;

   /** GNOME's BoxPointer internals used by the popups module. Nothing else may name them. */
   export class PopupsAdapter {
       #available = false;

       get available() {
           return this.#available;
       }

       enable() {
           const proto = BoxPointer.BoxPointer?.prototype;
           const anim = BoxPointer.PopupAnimation;
           this.#available = typeof proto?.open === 'function' &&
               typeof proto?.close === 'function' &&
               anim?.NONE === 0 && anim?.SLIDE === 1 && anim?.FADE === 2;
       }

       disable() {
           this.#available = false;
       }

       /** The prototype whose open/close the popups module wraps. */
       get prototype() {
           return BoxPointer.BoxPointer.prototype;
       }

       get Animation() {
           return BoxPointer.PopupAnimation;
       }

       get closeLimitMs() {
           return GNOME_POPUP_MS;
       }

       /** True for top-bar menus: the class is on the BoxPointer, or on its parent (Quick Settings). */
       isPanelMenu(boxPointer) {
           return boxPointer.has_style_class_name(PANEL_MENU.boxClass) ||
               boxPointer.get_parent()?.has_style_class_name(PANEL_MENU.boxClass) === true;
       }

       /** The visible glass (menu.box, .popup-menu-content), or null. */
       glassOf(boxPointer) {
           return boxPointer.bin?.get_child() ?? null;
       }

       /** The top-bar button the menu belongs to, or null. */
       sourceActorOf(boxPointer) {
           return boxPointer._sourceActor ?? null;
       }
   }
   ```
4. `src/extension/lib/compat/index.js`: import `PopupsAdapter`, add
   `this.#adapters.set('popups', new PopupsAdapter());` after the `panel` line, and change the
   doc comment to `/** Feature ids: 'ubuntuDock', 'panel', 'popups'. ... */`.
5. `src/extension/lib/core/moduleInfo.js`: append
   ```js
   {
       id: 'popups',
       settingsKey: 'module-popups',
       title: 'Liquid popups',
       description: 'Top-bar menus pour out of the bar and settle with a soft elastic motion',
       requires: ['popups'],
   },
   ```
6. New file `src/extension/lib/popups/index.js` (placeholder; T-022 fills it):
   ```js
   /** Liquid top-bar menus (plan P-08). Motion is added in T-022. */
   export class PopupsModule {
       enable({log}) {
           log.debug('enabled');
       }

       disable() {
           // Nothing yet.
       }
   }
   ```
7. `src/extension/lib/core/registry.js`: `import {PopupsModule} from '../popups/index.js';` and
   add `popups: () => new PopupsModule(),` to `FACTORIES`.
8. `bash src/scripts/check.sh` passes (`glib-compile-schemas --strict`, lint, unit tests,
   including `'every module settingsKey exists in the schema'`).
9. Nested run (`bash src/scripts/build.sh`, then `bash src/scripts/nested.sh`, in the
   background). Agent checks:
   ```bash
   grep -n 'ubuntu-glass' .nested/shell-*.log | tail -20     # "enabled; running: ... popups ..." and no errors
   bash src/scripts/nested-ctl.sh set module-popups false    # log shows popups stopped, no error
   bash src/scripts/nested-ctl.sh set module-popups true
   ```
   Open Preferences in the nested shell if the existing scripts support it, and check the
   Modules page lists "Liquid popups"; otherwise mark it "needs the user".

## Files allowed to change
- `src/extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml`
- `src/extension/lib/compat/selectors.js`, `src/extension/lib/compat/popups.js` (new), `src/extension/lib/compat/index.js`
- `src/extension/lib/core/moduleInfo.js`, `src/extension/lib/core/registry.js`
- `src/extension/lib/popups/index.js` (new)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [x] Nested: the module list in the log includes `popups`; toggling `module-popups` logs no errors
- [ ] Menus look and animate exactly as before (nothing is hooked yet)
- [x] Lifecycle: extension disable → enable in nested, no errors

## Rollback
Revert the changed files, or set `module-popups` false.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-06: started. Files: schema, selectors.js, compat/popups.js (new), compat/index.js, moduleInfo.js,
  registry.js, popups/index.js (new). Risk: a schema key missing → shell abort (pitfall 1); covered by the
  moduleInfo test. Nothing is hooked, so menus cannot change. Nested only.
- 2026-12-06: implemented as the card says. Checked that ModuleManager passes `log` to modules
  (`moduleManager.js:81`). check.sh all PASS. build.sh OK. Nested (`.nested/shell-20261206-002744.log`):
  `[ubuntu-glass:modules] enabled; running: panel, switcher, terminal, popups`. `set module-popups false`/`true`:
  no lines from ubuntu-glass, no errors. `gnome-extensions disable` → `[ubuntu-glass:modules] disabled`;
  `enable` → `running: dock, panel, switcher, terminal, popups`. After the re-enable, two CRITICALs from Ubuntu
  Dock itself (stack in `ubuntu-dock@ubuntu.com/appIcons.js:1468` `itemShowLabel`, `this.label is null`, then a
  `Source ID ... not found`): not from popups code; see Report. Nested shell stopped. Moved to review.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-020

**Summary:** Added the `module-popups` switch, the `PopupsAdapter` (the only place that names GNOME's BoxPointer internals; tests the BoxPointer or its parent for `panel-menu` so Quick Settings counts), and an empty `PopupsModule` that the ModuleManager starts and stops. No menu is hooked yet.

**Files changed:**
- `src/extension/schemas/…ubuntu-glass.gschema.xml`: `module-popups` (b, default true)
- `src/extension/lib/compat/selectors.js`: `PANEL_MENU.boxClass = 'panel-menu'`
- `src/extension/lib/compat/popups.js` (new): `PopupsAdapter`
- `src/extension/lib/compat/index.js`: registers feature id `popups`
- `src/extension/lib/core/moduleInfo.js`: "Liquid popups" entry, requires `popups`
- `src/extension/lib/popups/index.js` (new): placeholder module
- `src/extension/lib/core/registry.js`: factory

**Verified (ran it, saw the result):**
- `bash src/scripts/check.sh`: all PASS (`glib-compile-schemas --strict`, lint, 166 unit tests incl. "every module settingsKey exists in the schema", pack)
- Nested: log shows `enabled; running: panel, switcher, terminal, popups` (adapter available on GNOME 46.0)
- Nested: `module-popups` false → true: no errors, no warnings from `ubuntu-glass`
- Nested lifecycle: extension disable → `modules] disabled`; enable → `running: dock, panel, switcher, terminal, popups`; no errors from our code

**Checked statically only:**
- Preferences Modules page: `lib/prefs/modulesPage.js` loops over `MODULE_INFO`, so "Liquid popups" is listed. Prefs window not opened.
- Menus unchanged: nothing calls the adapter's `prototype` yet, so no BoxPointer method is wrapped.

**Not verified (needs the user):**
- Preferences → Modules shows a "Liquid popups" switch (on).

**Manual checklist for the user:**
- [ ] Preferences → Modules lists "Liquid popups"; switching it off and on changes nothing visible yet

**Performance:** no idle work added (the module connects nothing and runs nothing).

**Rollback:** revert the seven files, or set `module-popups` false; tested: toggle yes (nested), revert no.

**Open issues / limits found:**
- Ubuntu Dock logged `JS ERROR: TypeError: this.label is null` (`ubuntu-dock@ubuntu.com/appIcons.js:1468`, a label timeout firing on a rebuilt dock icon) and a `Source ID … not found` right after our extension was re-enabled in the nested shell. The stack is entirely inside Ubuntu Dock / GNOME's dash; the popups module touches nothing there. It may be triggered by our dock module restyling the dock on enable (T-011 area): worth one look when the dock module is next touched.
- On the first start the `dock` module was not in the running list (Ubuntu Dock not ready yet); after re-enable it was. Pre-existing behaviour, not from this task.
