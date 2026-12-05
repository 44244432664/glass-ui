---
id: T-015
title: Presets: save, delete, import and export as JSON files
plan: P-01
status: review
depends_on: [T-014]
---

# T-015: Presets: save, delete, import and export as JSON files

## What
Let the user keep named looks: save the current look (preset + slider tweaks) as a new
preset, delete their own presets, and export/import presets as `.json` files. Presets are
stored in the `user-presets` setting (single source of truth, `docs/architecture.md` §5).
Files carry `tokenSchema`, so a preset exported today still imports after a token rename
(via `migrate.js`).

## Before you start
- Read T-008 (`presets.js`, `resolve.js`, `migrate.js`) and T-014 (prefs conventions, `cleanups`).
- GTK 4.14 file dialogs: `Gtk.FileDialog` with `save(parent, cancellable, callback)` /
  `save_finish(result)` and `open(...)` / `open_finish(result)`. Cancelling makes `*_finish`
  throw a `GLib.Error` matching `Gtk.DialogError.DISMISSED`. Treat that as "do nothing".
- libadwaita 1.5: `Adw.AlertDialog` (confirmation) and `window.add_toast(new Adw.Toast({title}))`.

## Steps
1. `src/extension/lib/theme/presetIO.js` (pure). Write these functions:
   - `PRESET_FILE_FORMAT = 'ubuntu-glass-preset'`.
   - `slugify(name)`: lowercase; runs of characters other than `a-z0-9` → `-`; trim `-`;
     max 40 chars; empty → `'preset'`.
   - `uniqueId(base, takenIds)`: `base`, else `base-2`, `base-3`, … Built-in ids count as taken.
   - `serializePreset({name, tokens})` → pretty JSON text
     `{"format": PRESET_FILE_FORMAT, "tokenSchema": TOKEN_SCHEMA, "name": …, "tokens": {…}}`.
   - `parsePresetFile(text)` → `{preset: {name, tokenSchema, tokens}, warnings}`. Throws an `Error`
     with a short user-readable message on: invalid JSON, `format` missing or different, `name`
     not a non-empty string, `tokens` not an object. Tokens go through `migrateTokens` then
     `validateTokens` (unknown or bad keys are dropped, with warnings). The returned `tokenSchema` is the current one.
   - `presetFromCurrent(name, {presetId, userPresetsJson, overridesJson})` → `{name, tokenSchema, tokens}`
     where tokens = the active preset's tokens merged with the override tokens (both validated).
     Profile values are **not** included (a preset is the look; the profile stays separate).
   - `addUserPreset(userPresetsJson, preset)` → `{json, id}` (id from `uniqueId(slugify(name), …)`).
   - `removeUserPreset(userPresetsJson, id)` → `json` (built-in ids are never removed; throw).
2. Tests `src/tests/presetIO.test.js` (add to `run.js`): slugify cases (`'My Look!'` → `'my-look'`,
   `'***'` → `'preset'`); uniqueId with `glass-dark` taken; serialize → parse round-trip equal;
   parse errors for bad JSON, wrong format, missing name; unknown token dropped with a warning;
   out-of-range value clamped; `presetFromCurrent` includes an override and excludes profile-only
   changes; add then remove leaves `'{}'`; removing `'glass-dark'` throws.
3. `src/extension/lib/prefs/presetsPage.js`: `buildPresetsPage(settings, window, cleanups)` → page
   `title: 'Presets'`, `icon_name: 'document-save-symbolic'`:
   - Group "Save current look": `Adw.EntryRow({title: 'Name', show_apply_button: true})`. On `apply`:
     build with `presetFromCurrent`, `addUserPreset`, then set `user-presets` (new json),
     `active-preset` (new id) and `token-overrides` `'{}'`, in that order. Toast "Saved".
   - Group "Your presets": one `Adw.ActionRow` per user preset (rebuild on `changed::user-presets`)
     with a delete button (`user-trash-symbolic`). Delete asks with `Adw.AlertDialog`
     (responses `cancel` / `delete`, `delete` destructive). On delete: if it was active, set
     `active-preset` to `'glass-dark'` first; then write the new json. Toast "Deleted".
   - Group "Files": "Export active preset…" button → `Gtk.FileDialog` save, `initial_name`
     `<slug>.json`, writes `serializePreset(presetFromCurrent(activeName, …))`. "Import…" button →
     open dialog with a `Gtk.FileFilter` for `*.json`; read with `file.load_contents(null)` +
     `TextDecoder`; `parsePresetFile`; `addUserPreset`; set `user-presets` and `active-preset`.
     Toast "Imported <name>" (plus "N unknown settings ignored" if there were warnings). On error,
     toast the error message. Never throw out of a callback.
4. Add the page in `src/extension/prefs.js`: `window.add(buildPresetsPage(settings, window, cleanups));`
5. `bash src/scripts/check.sh` passes.
6. Nested + prefs. Programmatic checks now; visual ones go to the final handoff list:
   - Tweak a slider, save as "Test look". It appears in General → Preset and is active; sliders show no overrides.
   - Export it to a file, delete it (confirm dialog), import the file. It's back with the same look.
   - Import a hand-edited file with an unknown key → imported, toast mentions ignored settings.
   - Import a non-preset JSON (e.g. `package.json`) → error toast, nothing changes.
   - Deleting the active preset falls back to Glass Dark.
   Agent checks: nested log has no errors; `nested-ctl.sh get user-presets` is valid JSON after each step.

## Files allowed to change
- `src/extension/lib/theme/presets.js` (own-property checks so user IDs such as constructor work)
- `src/extension/lib/theme/presetIO.js` (new)
- `src/extension/lib/prefs/presetsPage.js` (new)
- `src/extension/prefs.js`
- `src/tests/presetIO.test.js` (new), `src/tests/run.js`

## Acceptance
- [x] `bash src/scripts/check.sh` passes; presetIO tests pass
- [ ] All step-6 user checks pass
- [x] Cancelling a file dialog does nothing and logs nothing
- [x] Built-in presets cannot be deleted; `user-presets` is always valid JSON

## Rollback
`git revert` the commit. User presets remain in settings; they are harmless without this UI
(`nested-ctl.sh set user-presets "'{}'"` clears them in nested).

## Log
- 2026-12-03: Implement listed preset helpers, page and focused tests. Extend scope to own-property checks in presets.js: prototype names must not masquerade as built-in IDs. Risks: malformed files, stale slider overrides on import, callbacks after close. Validate before writes, clear overrides when activating imported look, cancel file operations on close. No live changes; rollback: close prefs, disable extension; user presets remain in our own schema.
<!-- implementer appends: date, what was done, decisions, problems -->

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->

### Report: T-015

**Summary:** Named user presets, protected built-ins, save/delete confirmation and JSON import/export with migration and validation. Import clears old slider overrides so the imported look can take effect.

**Files changed:** Listed preset helpers/page/tests/entrypoint, plus own-property checks in presets.js as logged.

**Verified:** check.sh 6/6 PASS, 86 unit tests. GTK harness passed save/activate/reset overrides, delete confirmation/cancel/fallback, opening and canceling both file dialogs, external settings sync, slider debounce and cleanup. Pure tests verify serialization, malformed data, clamps and ID collisions.

**Checked statically only:** File dialog finish/read/write callbacks and cancellation/close guard. No writes to foreign settings.

**Not verified (needs the user):** Accepting real file chooser selections for export/import. Synthetic acceptance hit a GTK assertion; a minimal GTK-only reproduction with the extension disabled also triggers `gtk_widget_is_ancestor` (2026-12-04). Cancellation works. Visual confirmation and actual file chooser acceptance remain in the single T-016 handoff.

**Manual checklist for the user:** See T-016 (save/export/delete/import, invalid file, cancellation).

**Performance:** No polling; file IO only on explicit actions. No benchmark claim.

**Rollback:** Close prefs, disable the extension. User presets stay in our schema. UI cleanup/cancel verified in GTK harness.

**Open issues / limits found:** Native file chooser acceptance is not established by the synthetic harness. No claim of end-to-end dialog acceptance.
