---
id: T-014
title: Preferences v1 (profile, preset, module toggles, token sliders)
plan: P-01
status: review
depends_on: [T-008, T-011, T-013]
---

# T-014: Preferences v1 (profile, preset, module toggles, token sliders)

## What
A preferences window (GTK4 + libadwaita, separate process) so the user can change the look
without editing code:
- **General:** quality profile (Eco / Balanced / High) and active preset.
- **Modules:** one switch per module (`MODULE_INFO`, so new modules appear automatically).
- **Appearance:** one slider per token that has a `tweak` entry in `TOKEN_SPEC`. Changes are
  stored in `token-overrides` and apply live. Each slider has a reset button, plus "Reset all".

Presets save/import/export is T-015.

## Before you start
- Read `docs/architecture.md` §4–5, `AGENT/rules/04-code.md` §1 (prefs must not import shell
  modules; ESLint enforces it), `tasks/README.md` cheat sheet (prefs side).
- Versions on this machine: libadwaita **1.5**, GTK **4.14**. OK to use: `Adw.PreferencesPage`,
  `Adw.PreferencesGroup`, `Adw.ActionRow`, `Adw.SwitchRow`, `Adw.ComboRow`, `Gtk.Scale`,
  `Gtk.StringList`. GNOME 46 gives `fillPreferencesWindow(window)` an `Adw.PreferencesWindow`.
- Prefs code may import pure modules: `lib/theme/*`, `lib/core/moduleInfo.js`.

## Steps
1. `src/extension/lib/prefs/overrides.js` (no GTK; small helpers):
   ```js
   import {TOKEN_SCHEMA} from '../theme/tokens.js';
   import {parseJsonObject} from '../theme/resolve.js';

   export function readOverrides(settings) {
       const parsed = parseJsonObject(settings.get_string('token-overrides'), 'token-overrides', []);
       return {...(parsed.tokens ?? {})};
   }

   /** value undefined = remove the override (back to preset/profile value). */
   export function writeOverride(settings, key, value) {
       const tokens = readOverrides(settings);
       if (value === undefined)
           delete tokens[key];
       else
           tokens[key] = value;
       settings.set_string('token-overrides', JSON.stringify({tokenSchema: TOKEN_SCHEMA, tokens}));
   }

   export function resetOverrides(settings) {
       settings.set_string('token-overrides', '{}');
   }
   ```
2. `src/extension/prefs.js`:
   ```js
   import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';
   import {buildGeneralPage} from './lib/prefs/generalPage.js';
   import {buildModulesPage} from './lib/prefs/modulesPage.js';
   import {buildAppearancePage} from './lib/prefs/appearancePage.js';

   export default class UbuntuGlassPreferences extends ExtensionPreferences {
       fillPreferencesWindow(window) {
           const settings = this.getSettings();
           window._settings = settings; // keep alive as long as the window
           const cleanups = [];
           window.add(buildGeneralPage(settings, cleanups));
           window.add(buildModulesPage(settings));
           window.add(buildAppearancePage(settings, cleanups));
           window.connect('close-request', () => {
               for (const fn of cleanups.splice(0))
                   fn();
               return false;
           });
       }
   }
   ```
   Convention: page builders push a cleanup function for every `settings.connect()` and every
   GLib source they create into `cleanups`.
3. `src/extension/lib/prefs/generalPage.js`: `buildGeneralPage(settings, cleanups)` returns an
   `Adw.PreferencesPage` (`title: 'General'`, `icon_name: 'preferences-system-symbolic'`) with one group:
   - **Quality profile** `Adw.ComboRow` with model `Gtk.StringList.new(['Eco', 'Balanced', 'High'])`
     mapped to nicks `['eco', 'balanced', 'high']`. Subtitle: "Eco: lighter shadows, shortest
     animations. Balanced: default. High: reserved for optional effects in later phases."
     Sync both ways: `notify::selected` → `settings.set_string('quality-profile', nick)`;
     `settings.connect('changed::quality-profile', …)` → set `row.selected` **only if it differs**
     (avoids a feedback loop). Push the disconnect into `cleanups`.
   - **Preset** `Adw.ComboRow` listing `listPresets(userPresets)` names (built-ins first). Selecting
     sets `active-preset` to that id. Rebuild the model on `changed::user-presets`, and
     re-select on `changed::active-preset`. Use a `#updating` flag so programmatic changes don't write back.
     Parse `user-presets` with `parseJsonObject` (bad JSON → treat as `{}`).
4. `src/extension/lib/prefs/modulesPage.js`: `buildModulesPage(settings)` → page `title: 'Modules'`,
   `icon_name: 'view-grid-symbolic'`; one `Adw.SwitchRow({title: info.title, subtitle: info.description})`
   per `MODULE_INFO` entry, bound with
   `settings.bind(info.settingsKey, row, 'active', Gio.SettingsBindFlags.DEFAULT)`.
   Add a group description: "Turning a module off restores the stock look of that part."
5. `src/extension/lib/prefs/appearancePage.js`: `buildAppearancePage(settings, cleanups)` → page
   `title: 'Appearance'`, `icon_name: 'applications-graphics-symbolic'`:
   - For every `[key, spec]` of `TOKEN_SPEC` with `spec.tweak`: an `Adw.ActionRow({title: spec.tweak.label})`
     with suffix widgets: a `Gtk.Scale` (`hexpand: true`, `width_request: 220`, `draw_value: true`,
     `digits: spec.int ? 0 : 2`, adjustment `lower: spec.min`, `upper: spec.max`,
     `step_increment: spec.tweak.step`) and a reset `Gtk.Button({icon_name: 'edit-undo-symbolic',
     tooltip_text: 'Reset', valign: Gtk.Align.CENTER})`.
   - Initial slider values = the **effective** values: `resolveTokens({...current settings})`.tokens[key].
   - On `value-changed`: debounce 150 ms (one `GLib.timeout_add` per slider; remove the pending
     one before adding a new one; push its removal into `cleanups`), then
     `writeOverride(settings, key, rounded)` where `rounded` respects `spec.int` / the step.
   - Reset button → `writeOverride(settings, key, undefined)`; it is sensitive only when the key
     exists in `readOverrides(settings)`.
   - When `token-overrides`, `active-preset` or `quality-profile` change (from anywhere), refresh
     all slider values and reset buttons, guarded by an `#updating` flag so they don't write back.
   - A header-suffix button "Reset all" on the group → `resetOverrides(settings)`.
   - Group description: "Changes apply immediately and are kept on top of the preset and profile."
6. `bash src/scripts/check.sh` passes (ESLint will fail if any prefs file imports St/Clutter/Meta/Shell).
7. Nested run and open the prefs inside it:
   `bash src/scripts/nested-ctl.sh gnome-extensions prefs ubuntu-glass@Luma`. User checks:
   - Switching profile to Eco makes dock and bar shadows lighter; Balanced restores them.
   - Choosing the "Subtle" preset makes the dock and bar more opaque with smaller radii.
   - Dragging "Dock corner radius" changes the dock live; the shell stays smooth while dragging.
   - Reset (one slider) and Reset all bring the preset values back.
   - Turning "Dock" off/on in Modules restores/reapplies the stock dock.
   - Close and reopen prefs: everything shows the saved state.
   Agent checks: the nested log has no errors; `nested-ctl.sh get token-overrides` matches the sliders.
8. Edit settings while prefs is open (`nested-ctl.sh set quality-profile "'eco'"`): the combo
   follows without writing back (no loop: the value doesn't flip back and forth).

## Files allowed to change
- `src/extension/prefs.js` (new)
- `src/extension/lib/prefs/{overrides,generalPage,modulesPage,appearancePage}.js` (new)

## Acceptance
- [x] `bash src/scripts/check.sh` passes
- [ ] Prefs open in the nested shell without errors (nested log + prefs output)
- [ ] All step-7 user checks pass; step 8 shows no feedback loop
- [x] No GLib source left running after the prefs window closes (every timeout is removed in `cleanups`)
- [x] Prefs import no shell modules (ESLint) and no token values are hard-coded (ranges come from `TOKEN_SPEC`)

## Rollback
`git revert` the commit. Prefs are a separate process; the shell side is unaffected.

## Log
- 2026-12-03: Implement listed prefs files. Risk: settings feedback loops and pending slider callbacks; use guarded sync and cancel sources on external changes/close. No live install; settings validation in isolated nested prefs. Rollback: close prefs and remove this task's files; own settings remain harmless.
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->

### Report: T-014

**Summary:** General, Modules and Appearance pages implemented in the separate GTK process.

**Files changed:** Listed prefs entrypoint and four page/helper files.

**Verified:** check.sh 6/6 PASS (78 tests); `.nested/prefs-smoke.js` in isolated GTK passed external profile sync, combo write, Subtle radius=14, debounced radius=23, pending write cancellation on cleanup, and module switch round-trip.

**Checked statically only:** No shell imports; settings signals disconnected and slider sources canceled on close.

**Not verified (needs the user):** Perceived smoothness, slider/preset appearance, close/reopen visual state; consolidated in T-016.

**Performance:** 150 ms debounce only while editing; no polling.

**Rollback:** Close prefs; disable the extension to restore stock. Cleanup tested in the GTK harness.

- 2026-12-04: Installed prefs entrypoint loaded through the actual GNOME Extensions
  resource and filled/closed a real nested GTK window with cleanup verified
  (`src/tests/prefsEntry.js`). Ordinary launcher window discovery remains a user
  check, as detailed in T-016.
