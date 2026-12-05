---
id: T-025
title: "Glass Tweaks app: popup curve picker and menu-switch morph switch"
plan: P-08
status: review           # added at the user's request 2026-12-05 (options to experiment with in the Glass Tweaks app)
depends_on: [T-019, T-022, T-026]
---

# T-025: Glass Tweaks — popup motion options to experiment with

## What
The Glass Tweaks app (`/home/luma/Downloads/tweaks/`, GTK 4 + libadwaita, outside `custom_ui/`)
builds its Glass UI sliders from the extension's own `TOKEN_SPEC` through
`app/glass_tweaks/backend/appearance_helper.js`, so the **Liquid motion** slider added by T-019
appears in its **Motion** section by itself. Sliders cannot express a choice, so this task adds
two controls to that section:
- **Popup open curve**: a drop-down with *Springy* (`EASE_OUT_BACK`), *Soft overshoot*
  (bézier), *Settle (no overshoot)* and *Water drop* (**default** since P-08 amendment A1 / T-026).
  Writes the `popupCurve` token (T-019, index 3 = drop). Titles come from `POPUP_CURVE_STYLES`.

Update 2026-12-06 (P-08 A1): T-026 adds the token `popupOpenMs` (150–500 ms, default 380, with a
`tweak` entry in section `motion`). Its **Popup open time** slider must appear in the Motion section and
reach **500 ms** (user request). It should come from `TOKEN_SPEC` like the other sliders; check the
slider builder handles a 150–500 range with step 10 and shows ms, and fix the builder if not.
- **Menu-switch morph**: a switch for `popupMorph` (T-023), so the user can try the morph on
  Balanced too (default: on only in the High profile, plan P-08 D2).

Both write into the existing `token-overrides` JSON of our own schema, exactly like the
sliders (same `appearance.encode()` / `_write()` path). Nothing else changes.

## Before you start
- Read `plan/P-08-liquid-popups.md` (D1 and the "Update after T-018" line), `docs/decisions/ADR-007-liquid-popups.md`
  ("Curve"), and the T-019 Report (names of `POPUP_CURVE_STYLES`, `popupCurve`, `popupMorph`).
- Read in `/home/luma/Downloads/tweaks`: `README.md` (what each page does), `app/glass_tweaks/backend/appearance_helper.js`,
  `app/glass_tweaks/backend/appearance.py` (`Snapshot`, `load`, `encode`, `with_value`,
  `without_section`), `app/glass_tweaks/ui/glass_page.py` (`_build_slider_groups`, `_slider_row`,
  `_apply_snapshot`, `_reset_section`), `tests/test_appearance.py` (test style).
- The app reads the extension from `paths.GLASS_EXTENSION` (`custom_ui/src/extension`), so it
  always sees the token code T-019 added. An older installed copy ignores unknown tokens, and the
  app already shows an "Update Glass UI" notice for that case.

## Steps
1. `appearance_helper.js`: after loading `tokens.js`, read the optional export and add to the
   printed object (all optional, so the helper still works with a token file that lacks them):
   ```js
   const {POPUP_CURVE_STYLES = []} = await load('tokens.js');   // merge into the existing destructuring
   ...
   popupCurves: POPUP_CURVE_STYLES.map(({id, title}) => ({id, title})),
   values: {popupCurve: tokens.popupCurve ?? null, popupMorph: tokens.popupMorph ?? null},
   defaults: {popupCurve: TOKEN_SPEC.popupCurve?.default ?? null, popupMorph: TOKEN_SPEC.popupMorph?.default ?? null},
   ```
2. `appearance.py`: add `popup_curves: list[dict]`, `values: dict`, `defaults: dict` to `Snapshot`
   (defaulting to empty so existing tests keep constructing it), fill them in `load()` from
   `data.get('popupCurves', [])` etc. Add `POPUP_KEYS = ('popupCurve', 'popupMorph')` and make
   `without_section()` also drop these keys when the section id is `motion`, so **Reset** in the
   Motion header restores them too.
3. `glass_page.py`: in `_build_slider_groups`, after the sliders of the section with id `motion`
   are added, and only if `self._snapshot.popup_curves` is not empty, add to that group:
   - an `Adw.ComboRow(title='Popup open curve', subtitle='How menus overshoot when they open')`
     whose model is `Gtk.StringList` of the curve titles. On `notify::selected`, unless
     `self._syncing`, call `self._write(appearance.with_value(self._overrides(), 'popupCurve', index))`
     (use `None` when the index equals the default, so no override is stored).
   - an `Adw.SwitchRow(title='Menu-switch morph', subtitle='Menus slide into each other when you move along the bar')`
     writing `popupMorph` 1 / 0 (always an explicit value, since its default depends on the quality
     profile; Reset removes it).
   Keep references (`self._popup_curve_row`, `self._popup_morph_row`) and update both from
   `self._snapshot.values` inside `_apply_snapshot()` with `self._syncing = True` around the
   update, so a refresh never writes back. Follow the existing row/undo conventions; add no timers.
4. `README.md` (the Glass Tweaks one): in the "Fine-tuning the glass" table, change the **Motion**
   row to `Animation length · Liquid motion · Popup open time · Popup open curve · Menu-switch morph`.
5. Tests in `tests/test_appearance.py` (no GTK window needed): `encode`/`with_value`/`without_section`
   keep `popupCurve`/`popupMorph` handling (Reset of `motion` drops both; other sections keep them); `Snapshot`
   built without the new fields still works. Run the project's existing test command (see the
   test files; plain `python3 -m unittest` or `pytest` from `/home/luma/Downloads/tweaks`, whichever
   the repo already uses) and the helper by hand:
   ```bash
   gjs -m app/glass_tweaks/backend/appearance_helper.js "$PWD/custom_ui/src/extension" glass-dark '[]' '{}' balanced | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['popupCurves'], d['values'])"
   ```
   (use a real preset id from `custom_ui/src/extension/lib/theme/presets.js`; expected `popupCurves` = 4 entries,
   `values.popupCurve` = 3, and a `popupOpenMs` slider with max 500).
6. `python3 -m pyflakes` or the repo's linter if one exists; otherwise `python3 -m py_compile` on the three files.
7. Do **not** open the app against the live desktop settings. The picker is checked by the user
   (below), or in a nested session only if the existing scripts already support the app there.

## Files allowed to change (all under `/home/luma/Downloads/tweaks/`)
- `app/glass_tweaks/backend/appearance_helper.js`, `app/glass_tweaks/backend/appearance.py`
- `app/glass_tweaks/ui/glass_page.py`
- `tests/test_appearance.py`, `README.md`

## Acceptance
- [ ] Unit tests pass, including the new `popupCurve`/`popupMorph` cases
- [ ] The helper prints 4 `popupCurves` and `values.popupCurve === 3` against the current extension
- [ ] The Motion section has a **Popup open time** slider from 150 to 500 ms (default 380)
- [ ] With an extension copy that lacks `POPUP_CURVE_STYLES` the helper still runs and the page shows no new rows
- [ ] Reset in the Motion header removes both new overrides (unit test); other sections untouched
- [ ] No file under `custom_ui/src/extension` changed

## Needs the user (do not wait; goes into the T-024 handoff)
- Open Glass Tweaks → Glass UI → Motion after the FINAL GATE install: choose each curve and open the calendar
  and Quick Settings several times; say which feels best (default is *Water drop*); move Popup open time to 500 ms and back.
- Turn **Menu-switch morph** on while Balanced and move the pointer between calendar and Quick Settings.
- Reset (Motion header) returns to *Water drop*, 380 ms, and the profile's morph default.

## Rollback
Revert the five files. The `popupCurve` / `popupMorph` overrides, if any, are ignored by the extension
without the rows; `Undo all fine-tuning` clears them.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-06 (implementer, own session): status → in-progress. Files to touch: the five listed (helper, appearance.py,
  glass_page.py, tests/test_appearance.py, README.md); nothing under `custom_ui/src/extension`. Risks: a refresh writing
  back through the new rows (guarded by `_syncing`); an older extension copy without `POPUP_CURVE_STYLES` (all new helper
  fields optional, rows hidden). Backup: copies of the five files in the session scratchpad; rollback = restore them.
  Findings before editing: the helper already emits `popupOpenMs` (150–500, step 10, int, default 380) from `TOKEN_SPEC`,
  but `glass_page._format` would label it "380 px" (every int slider was px) → fix the unit in `_format`.
  `test_sections_are_separate_per_surface` already fails (the extension now has a `terminal` section) → update the expected list.
  The card's hand-run helper command needs an absolute EXTENSION_DIR (`GLib.filename_to_uri`): use `$PWD/custom_ui/src/extension`.
- 2026-12-06 (implementer): done. Helper emits `popupCurves` / `values` / `defaults` (all optional); `Snapshot` has the
  three new fields with empty defaults; `POPUP_KEYS` + `MOTION_SECTION` in `appearance.py`, Motion Reset drops both keys.
  Page: ComboRow + SwitchRow appended to the Motion group only when `popup_curves` is non-empty; synced in
  `_apply_snapshot` under `_syncing`; `_refresh_sliders` now also copies `fresh.values`; the Motion Reset button counts
  the two keys. `_format` shows keys ending in `Ms` as "380 ms" (was "380 px"). No timers added. Decision: picking the
  default curve (Water drop) stores no override (no preset/profile sets `popupCurve`, checked by grep); the morph switch
  always stores 0/1. Stale expectation in `test_sections_are_separate_per_surface` updated to include `terminal`.
  UI checked headless and isolated (private `dbus-run-session`, `xvfb-run`, `GSETTINGS_BACKEND=memory`), not the nested
  shell and not the live desktop; script kept at side-session-notes/…/T-025-smoke.py. Status → review.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-025

**Summary:** The Glass Tweaks Motion section now has a **Popup open curve** picker (Springy, Soft overshoot,
Settle (no overshoot), Water drop: titles from `POPUP_CURVE_STYLES`, default Water drop) and a **Menu-switch morph**
switch, both written through the existing `token-overrides` path. The **Popup open time** slider (from `TOKEN_SPEC`,
150–500 ms, step 10, default 380) already came through; its value label said "px" and now says "ms".
Motion's header Reset clears the two new keys too.

**Files changed:**
- `app/glass_tweaks/backend/appearance_helper.js`: optional `POPUP_CURVE_STYLES`; prints `popupCurves`, `values`, `defaults`.
- `app/glass_tweaks/backend/appearance.py`: `Snapshot.popup_curves/values/defaults` (empty defaults), `POPUP_KEYS`,
  `MOTION_SECTION`; `without_section()` drops the popup keys for Motion.
- `app/glass_tweaks/ui/glass_page.py`: `_add_popup_rows`, `_on_popup_curve_selected`, `_on_popup_morph_toggled`, sync in
  `_apply_snapshot`, `values` refreshed in `_refresh_sliders`, Motion Reset sensitivity, ms unit in `_format`.
- `tests/test_appearance.py`: 5 new tests; stale section list now includes `terminal`.
- `README.md`: Motion row lists the five controls.

**Verified (ran it, saw the result):**
- `python3 -m unittest discover -s tests -v`: 17 tests, OK (10 in test_appearance; before this task 1 failed on the
  missing `terminal` section).
- Helper by hand (`gjs -m … $PWD/custom_ui/src/extension glass-dark '{}' '{}' balanced`): 4 `popupCurves`
  (springy/soft/settle/drop), `values` {popupCurve: 3, popupMorph: 0}, `defaults` {3, 0}; `popupOpenMs` slider
  min 150, max 500, step 10, int, default 380.
- Helper against a copy of `lib/theme` whose `POPUP_CURVE_STYLES` is not exported: runs, `popupCurves` [] → page builds no rows
  (code path `if … popup_curves`).
- Real `GlassPage` headless, isolated (private D-Bus session, Xvfb, `GSETTINGS_BACKEND=memory`; nothing touches dconf
  or the live shell): 22/22 checks PASS: rows exist, 4 titles, Water drop selected, morph off on Balanced, slider
  150..500 with "500 ms" label, nothing written at start; Springy writes `popupCurve` 0, the refresh does not write
  back; Water drop removes the override; morph writes 1 and explicit 0; slider commits 500; Motion Reset clears all
  three and the rows return to Water drop / off with no extra write; Motion Reset button enabled/disabled correctly;
  an external change to `token-overrides` shows in the rows and is not echoed. No processes left afterwards.
- No file under `custom_ui/src/extension` changed (only the scratchpad copy was edited).

**Checked statically only:**
- `python3 -m py_compile` on the three Python files: OK. pyflakes is not installed, so it was not run.
- How it looks (row order, widths) was not seen on screen; the headless run only drove the widgets.

**Not verified (needs the user):**
- Visual look and the feel of each curve on the real desktop after the FINAL GATE install (see "Needs the user" above).

**Manual checklist for the user:**
- [ ] Glass Tweaks → Glass UI → Motion shows Animation length, Liquid motion, Popup open time (380 ms), Popup open curve (Water drop), Menu-switch morph.
- [ ] Each curve, opening the calendar and Quick Settings a few times; say which feels best.
- [ ] Popup open time to 500 ms and back.
- [ ] Morph on while Balanced; move the pointer between calendar and Quick Settings.
- [ ] Motion Reset → Water drop, 380 ms, morph back to the profile default.

**Performance:** no idle work added (no timers; the rows reuse the existing 120 ms refresh debounce).

**Rollback:** restore the five files (copies were made before editing); stored `popupCurve`/`popupMorph` overrides
are cleared by Motion Reset or "Undo all fine-tuning". Tested: no (nothing installed).

**Open issues / limits found:**
- The card's hand-run helper command uses a relative EXTENSION_DIR, which `GLib.filename_to_uri` rejects; it needs `$PWD/…`.
- README's "Fine-tuning the glass" table has no row for the newer **Terminal** section (outside this task).
