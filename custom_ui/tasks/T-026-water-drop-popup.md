---
id: T-026
title: "Water-drop popup open: the menu drips out of the top bar, then expands"
plan: P-08 (amendment A1)
status: review           # user request + answers 2026-12-06
depends_on: [T-022, T-023, T-024]
---

# T-026: Water-drop popup open

## What
Today a top-bar menu grows from the bar edge (scale from `openFrom` to 1). The user wants it to
"look like a water drop out of the top bar, then expand to the popup". Read plan P-08
**Amendment A1** first: it is the spec. In short:

1. **Drip** (`dripMs` ≈ 30 % of the open): a small round glass *drop* appears under the button at
   the bar's edge, grows from a dot, and stretches downward like a hanging drop.
2. **Expand** (the rest): the menu glass starts at the drop's size and place with opacity 0,
   fades in fast and springs to full size; the drop swells and fades out under it; the content
   fades in afterwards (existing `#fadeInChildren`).
3. **Close** (≤ 150 ms): the glass shrinks toward the drop point and fades; the drop reappears and
   retracts into the bar.

User answers (2026-12-06):
- Open time: up to ~500 ms, **default 380 ms**, a slider (the Glass Tweaks slider is T-025; this
  task only adds the token, which already makes the slider appear there).
- *Drop* is the **new default** open style; *Springy*, *Soft overshoot*, *Settle* stay selectable.
- Eco (`popupLiquid` 0) and reduced motion (`durationPopup` 0) keep stock GNOME motion.
- Rule 04 §5 already records the approved range (open 150–500 ms; close ≤ 150 ms). Do not edit `AGENT/`.

Only opacity, scale and translation are animated (rule 04 §5). GNOME still owns the BoxPointer.

## Before you start
- Read: `plan/P-08-liquid-popups.md` (whole, esp. Amendment A1), `docs/decisions/ADR-007-liquid-popups.md`,
  the Reports of T-022, T-023 and T-024, and these files in full:
  `src/extension/lib/popups/index.js`, `src/extension/lib/popups/ease.js`,
  `src/extension/lib/theme/popupMotion.js`, `src/extension/lib/theme/tokens.js` (TOKEN_SPEC, POPUP_*),
  `src/extension/lib/theme/resolve.js` (`deriveDurations`), `src/extension/lib/compat/popups.js`,
  `src/extension/lib/compat/panel.js` (`uiGroup`), `src/extension/lib/panel/menuCss.js`,
  `src/tests/popupMotion.test.js`, `src/tests/nestedPopups.js`.
- Memory rule: **all testing in the nested shell** (`bash src/scripts/nested.sh --test` in the background,
  then `nested-ctl.sh` / `gjs -m` probes). Never enable or probe the live session. Start
  `gnome-terminal-server` in the nested session before opening any test window (known leak).

## Steps
1. **Tokens** (`lib/theme/tokens.js`):
   - `popupOpenMs: {type: 'number', default: 380, min: 150, max: 500, int: true,
     tweak: {label: 'Popup open time', step: 10, section: 'motion'}}` (after `popupCurve`).
     Check that the tweak slider machinery accepts these values (look at how other `tweak` entries
     and their consumers handle units; the Glass Tweaks app builds its sliders from `TOKEN_SPEC`).
   - `popupCurve`: `max: 3`, `default: 3`.
   - Append to `POPUP_CURVE_STYLES`: `{id: 'drop', title: 'Water drop', curve: 'none', mode: 'EASE_OUT_BACK', drop: true}`
     (index 3; do **not** reorder the existing three, saved overrides use the indices).
   - New constant `POPUP_DROP` (all shares are of the open or close time):
     `{sizePx: 24, dripShare: 0.3, stretch: 0.6, sagPx: 6, glassFadeShare: 0.2, popShare: 0.35,
       popScale: 1.6, minScale: 0.04, closeDropShare: 0.5}`.
     `sizePx` is in logical px; multiply by `St.ThemeContext.get_for_stage(global.stage).scale_factor` in the module.
   - `TOKEN_SCHEMA` stays 2 unless the file's own comments say new tokens need a bump; follow them.
2. **Profiles / resolve**: no new derived duration. Eco already turns the module off with `popupLiquid: 0`.
3. **`popupMotion(t, closeLimitMs)`**:
   - `openMs = t.durationPopup > 0 ? t.popupOpenMs : 0` (reduced motion still gives 0 → disabled).
     This applies to every style: the slider is "popup open time".
   - `closeMs` is unchanged in meaning: `min(round(t.durationPopup × closeShare), closeLimitMs)` — base it on
     `durationPopup`, **not** on `openMs`, so close stays short (≤ 150 ms).
   - `contentDelayMs`: for the drop style, `dripMs + round((openMs − dripMs) × contentDelayShare)`;
     otherwise unchanged. `contentMs = openMs − contentDelayMs`.
   - Add `style: style.id` and, only when `style.drop`, a `drop` object (else `drop: null`):
     `{sizePx, dripMs: round(openMs × dripShare), expandMs: openMs − dripMs,
       stretchY: round3(1 + stretch × amount), sagPx: round(sagPx × amount),
       glassFadeMs: round(expandMs × glassFadeShare), popMs: round(expandMs × popShare), popScale,
       minScale, closeDropDelayMs: round(closeMs × closeDropShare), closeDropMs: closeMs − closeDropDelayMs}`.
   - Tests in `src/tests/popupMotion.test.js`: default style is drop with openMs 380; slider bounds
     150/500 give openMs 150/500; closeMs ≤ closeLimitMs for every style and popupOpenMs; reduced
     motion → disabled; Eco (`popupLiquid` 0) → disabled; `drop` is null for styles 0–2; the
     three old styles still return their old curves/modes; shares add up (dripMs + expandMs = openMs,
     closeDropDelayMs + closeDropMs = closeMs). Keep all old tests passing (update only the ones
     whose expected openMs legitimately changed, and say which in the Log).
4. **Compat** (`lib/compat/popups.js`): the module must not name `Main` itself. Add
   - `addOverlay(actor)` / `removeOverlay(actor)`: add to / remove from `Main.layoutManager.uiGroup`
     (or reuse the panel adapter's `uiGroup`). The drop must sit **below** the menu: insert it
     just below the menu's BoxPointer actor (`uiGroup.set_child_below_sibling(drop, boxPointerTopActor)`,
     where the top actor is the BoxPointer, or its parent for Quick Settings, i.e. the child of uiGroup).
   - `dropAnchorOf(boxPointer)`: `{x, y}` in stage coords: x = centre of `sourceActorOf()`, y = the
     source's bottom edge when `arrowSide` is TOP (top bar), its top edge when BOTTOM. Null if no source.
5. **Drop look** (`lib/panel/menuCss.js`): add a rule for a new class `ubuntu-glass-popup-drop`
   (under the same `#uiGroup` root prefix as the other rules) using the **same tokens** as the menu
   glass (`PANEL_MENU.content`: background, border) and `border-radius: 999px`, no padding, no
   shadow. Add the class name to `compat/selectors.js` (`PANEL_MENU.dropClass`). No hard-coded colours.
6. **Module** (`lib/popups/index.js`), new private `#dripAndExpand(box, glass, entry, m)` used by
   `#onOpen` instead of `#growFromBar` when `m.drop` is set and no morph source applies
   (morph keeps its own path, no drop):
   - Create `new St.Widget({style_class: <dropClass>, reactive: false, width: d, height: d})` with
     `d = m.drop.sizePx × scaleFactor`; position it so its **top-centre** is at `dropAnchorOf(box)`;
     `pivot_point (0.5, 0)`; add via `addOverlay`. Store it in `entry.drop`; connect its `destroy`
     to clear `entry.drop`.
   - Drip: start `scale (0.15, 0.15)`, opacity 0; `easeWithCurve` to `scale_x 1, scale_y stretchY,
     translation_y sagPx, opacity 255` over `dripMs`, `EASE_OUT_QUAD`, no bézier.
   - Expand, scheduled with `delay: dripMs` (no timers; use the ease `delay`):
     - glass: pivot as in `#placePivot` (x under the button, y = bar edge); start `opacity 0`,
       `scale_x = max(minScale, d / width)`, `scale_y = max(minScale, d × stretchY / height)`;
       ease scale to 1 over `expandMs` with `Clutter.AnimationMode[m.openMode]` (EASE_OUT_BACK),
       and opacity to 255 over `glassFadeMs`, both with `delay: dripMs`.
     - drop: ease to `scale popScale, opacity 0` over `popMs` with `delay: dripMs`, then destroy it in
       `onStopped` (also covers interruption; guard against double destroy).
   - Geometry B (ADR-007): in the one-shot `notify::allocation` handler, re-place the pivot and, if the
     glass size changed, recompute the start scale: remove the glass `scale-x`/`scale-y`
     transitions, set the new start, and re-issue the ease with `delay = max(0, dripMs − elapsed)`
     and the full `expandMs` (`elapsed` from `GLib.get_monotonic_time()` taken at open).
   - **Glass opacity is now ours.** `resetGlass()` in `ease.js` must also remove the `opacity`
     transition and set `opacity = 255` (update its doc comment and `GLASS_TRANSITIONS`). Check
     nothing else in GNOME sets the menu glass opacity (ADR-007 says GNOME fades the BoxPointer, not
     the bin child); write the finding in the Log.
   - `#onClose` for the drop style (not a switch-away): glass eases to the drop size
     (same start scales as the open) and opacity 0 over `closeMs` with the accelerate curve; create
     a fresh drop at the anchor with `scale (1.3, stretchY)`, opacity 0, which eases to opacity 255
     over `closeDropDelayMs`, then (second ease, delay `closeDropDelayMs`) to `scale (0.3, 0.1)`,
     opacity 0 over `closeDropMs`, destroyed in `onStopped`. Everything ends by `closeMs` ≤ 150 ms.
   - `#release(glass)` destroys `entry.drop` (and any close drop) if still alive, after removing
     its transitions. `#releaseAll` therefore covers disable. An open that interrupts a close
     releases first (already the case), so at most one drop per glass exists.
   - Keep `#safely` around every new callback (`onStopped`, notify handlers).
7. **Nested probe** (`src/tests/nestedPopups.js`): add checks, keeping the existing 36 green:
   - default style is drop; after opening the calendar menu, a drop actor exists in uiGroup **below**
     the menu; within ~600 ms after open it is gone; glass ends at scale 1, opacity 255.
   - sample `scale_y` of the drop during the drip (> 1 at some sample) and the glass during the
     expand (< 1 early, ≥ 1 at some sample = overshoot).
   - close: the drop appears and is gone by 200 ms after close; glass reset after hide.
   - rapid open/close ×10 and open-during-close: no drop left in uiGroup, no tracked glass left.
   - Quick Settings (`menu._boxPointer`) gets the drop too, below its wrapper.
   - `popupCurve` 0/1/2 via `token-overrides` (`{"tokenSchema": 2, "tokens": {...}}`): no drop is created.
   - `popupOpenMs` 500 and 150: open still completes; reduced motion (`enable-animations` false in the
     **nested** session only): no drop, stock motion.
   - High profile menu switch (morph): no drop is created for the switch.
   - Module disable during a drip: no drop left, glass reset.
   Remember the T-024 timing trap: after a settings change, wait for the CSS restyle before the next open.
8. **Checks**: `bash src/scripts/check.sh` passes; `gjs -m src/tests/run.js` passes.
9. **Docs**: `docs/architecture.md` (popups: drop actor, glass opacity ownership), ADR-007 (append an
   "Amendment A1" section: drop design, ownership change, test results), `docs/test-plan.md`
   (new nested checks + user checklist), `docs/compatibility.md` (drop stacking with Ubuntu Dock / other
   extensions in uiGroup, if anything found).

## Files allowed to change
- `src/extension/lib/theme/tokens.js`, `src/extension/lib/theme/popupMotion.js`
- `src/extension/lib/popups/index.js`, `src/extension/lib/popups/ease.js`
- `src/extension/lib/compat/popups.js`, `src/extension/lib/compat/selectors.js`
- `src/extension/lib/panel/menuCss.js`
- `src/tests/popupMotion.test.js`, `src/tests/nestedPopups.js`
- `docs/architecture.md`, `docs/test-plan.md`, `docs/compatibility.md`, `docs/decisions/ADR-007-liquid-popups.md`
- this card (status, Log, Report)

If anything else must change, stop and say why in the Log.

## Acceptance
- [ ] Unit tests pass (old + new); `check.sh` passes
- [ ] Nested probe passes twice in a row, including every new check above
- [ ] Lifecycle in nested: enable → open/close each panel menu → disable → enable → disable; no drop actor
      in uiGroup, no transformed glass, no new journal errors from `ubuntu-glass@Luma`
- [ ] Close never exceeds 150 ms; menu input works at 150 ms after open (GNOME unmutes) — record
      how you checked
- [ ] Styles 0–2, Eco and reduced motion behave as before (no drop)
- [ ] Nothing installed into or enabled on the live session

## Needs the user (goes into the Report)
- After reinstalling the build (only on the user's yes) and logout/login: open the calendar, Quick
  Settings and an app-indicator menu; does it read as a drop that drips from the bar and then expands?
- Try **Popup open time** at 250, 380 and 500 ms (Glass Tweaks once T-025 lands, or the token override).
- Does the drop's glass match the menu's glass on light and dark wallpaper?
- Rapid clicking between menus feels responsive (no waiting on the animation).

## Rollback
Set `popupCurve` to 0 in `token-overrides` (old *Springy* open), or
`gsettings set org.gnome.shell.extensions.ubuntu-glass module-popups false`, or revert the files above.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
- 2026-12-06 (start): status → in-progress. Files: exactly the "Files allowed to change" list.
  Risks: a leftover drop actor in uiGroup (guarded: destroyed on finish, interrupt, release, disable);
  glass opacity is now ours (reset in `resetGlass`); a broken hook would leave menus transformed
  (`#safely` resets everything and falls back to stock motion). Testing only in the nested shell
  (isolated `.nested/` dirs); nothing installed into or enabled on the live session, so no backup
  of live state is needed. Rollback: `popupCurve` 0 in `token-overrides`, `module-popups false`,
  or revert the listed files.
- 2026-12-06: implemented Steps 1–9.
  - Tokens: `popupOpenMs` (380, 150–500, int, Motion slider step 10: `appearancePage.js` builds the slider from
    `TOKEN_SPEC` with `digits 0` for int tokens and rounds to `min + k × step`, so 150…500 in 10s works);
    `popupCurve` default/max 3; *Water drop* appended at index 3; `POPUP_DROP`. `TOKEN_SCHEMA` stays 2 (the
    file says to bump only on rename/remove).
  - Unit tests whose expected values legitimately changed: 'defaults: timings' (openMs 178 → 380,
    contentDelayMs 53 → 194, contentMs 125 → 186; closeMs unchanged 134), 'longest motion' (open 220 → 380),
    the old 'defaults: Springy curve' test now checks the Drop default and a new one checks Springy via
    `popupCurve` 0, 'three curve styles' → four. All others unchanged.
  - Deviation (equivalent effect): the card's second drop ease "with `delay`" cannot run on the same actor:
    a second `ease()` on the same property replaces the running transition and would cut the drip. The second
    phase (pop on open, retract on close) starts in the first phase's `onStopped(finished)` instead; still no
    timers. An interrupted phase destroys the drop.
  - Deviation (smaller API): compat has `addOverlayBelow(actor, boxPointer)` (finds the menu's ancestor that is
    a child of uiGroup and inserts below it) and no `removeOverlay`: `destroy()` removes the actor from its
    parent, so a remove helper would be dead code. Also `scaleFactor` lives in the compat adapter (the module
    must not name `global`/St theme internals twice).
  - `#placePivot` now measures the untransformed glass (parent position + allocation) instead of
    `get_transformed_extents()`, so the pivot is right when the allocation handler runs on a scaled glass
    (also used by the old styles; identical result when unscaled).
  - Glass opacity ownership: measured nested with the extension off: during stock open/close GNOME fades the
    BoxPointer (0 → 255, 255 → 0) and the glass (`menu.box`) stays 255 on every frame, calendar and Quick
    Settings. `resetGlass()` now removes the `opacity` transition and sets 255.
  - Nested (1600x900, scale 1): `nestedPopups.js` ALL PASS twice in a row, 76 checks each. Lifecycle probe
    (scratchpad script: enable → open/close all 6 panel menus → disable mid-drip → enable → open/close all →
    disable → open/close all stock) clean: 0 drops, no transformed or faded glass. `nestedLifecycle.js` PASS.
    Nested shell log: only `[ubuntu-glass:modules] enabled/disabled` lines, no JS errors or warnings.
  - No test window was opened, so no gnome-terminal-server was needed. Stopping the nested shell: my
    `pkill -f` pattern also matched my own Bash command (harmless); the nested session's 22 helper daemons
    (dconf, gvfs, evolution, tracker…) kept `tee` alive, so I stopped exactly the processes with my run's
    D-Bus address plus its dbus-daemon, and removed the stale `.nested/bus`. Older leftovers from earlier
    sibling runs (logs 00:33 and 00:42) are still running; not mine, left alone (noted for the user).

- 2026-12-06: live install on the user's yes ("Yes, install it"): backup `~/gnome-ui-backup-20261206-013004` (dconf dump, enabled list, previous extension copy), then `install.sh --live --confirm`. Installed `lib/` matches `src/extension/lib`; extension stays enabled; takes effect after logout/login. Rollback: `bash src/scripts/rollback.sh ~/gnome-ui-backup-20261206-013004`.

## Report
<!-- filled from AGENT/templates/report.md when moving to review -->
### Report: T-026

**Summary:** Top-bar menus now open as a water drop by default: a small glass drop drips out of the bar
under the button (stretching down), then the menu glass grows out of it with an `EASE_OUT_BACK` spring while
the drop swells and fades; the close shrinks the glass back into a drop that retracts into the bar. Open time
is the new `popupOpenMs` token (default 380 ms, 150–500, a Motion slider); the close stays ≤ 150 ms. Springy,
Soft and Settle stay selectable (indices 0–2); Eco, reduced motion and the High morph keep their old paths.

**Files changed:**
- `src/extension/lib/theme/tokens.js`: `popupOpenMs`, `popupCurve` default/max 3, *Water drop* style, `POPUP_DROP`.
- `src/extension/lib/theme/popupMotion.js`: open from `popupOpenMs`, close from `durationPopup`, `style`, `drop` phases.
- `src/extension/lib/popups/index.js`: `#dripAndExpand`, `#shrinkIntoDrop`, drop lifecycle, pivot from untransformed glass.
- `src/extension/lib/popups/ease.js`: `resetGlass` also resets glass opacity.
- `src/extension/lib/compat/popups.js`: `scaleFactor`, `addOverlayBelow`, `dropAnchorOf`.
- `src/extension/lib/compat/selectors.js`: `PANEL_MENU.dropClass` / `drop`.
- `src/extension/lib/panel/menuCss.js`: drop rule with the menu glass tokens, `border-radius: 999px`.
- `src/tests/popupMotion.test.js`, `src/tests/nestedPopups.js`: new unit and nested checks.
- `docs/architecture.md`, `docs/test-plan.md`, `docs/compatibility.md`, `docs/decisions/ADR-007-liquid-popups.md` (Amendment A1).

**Verified (ran it, saw the result):**
- `bash src/scripts/check.sh`: eslint, shellcheck, metadata, schemas, unit-tests (all suites pass), pack: all PASS.
- Nested `nestedPopups.js`: ALL PASS twice in a row, 76 checks per run (36 old + 40 new). Calendar: one drop
  below the menu at ~40 ms, glass at 0.04 × 0.06, opacity 0; per frame the drop goes 0.15 → 1.36 (hanging) →
  1.60 (pop), the glass 0.062 → 1.094 (overshoot) → 1; drop gone, glass 1/1/255 at 650 ms. Close: drop under
  the fading glass at ~30 ms, gone and menu hidden at 200 ms, glass reset. Same for Quick Settings (drop below
  its wrapper). Styles 0/1/2 create no drop (peaks 1.021 / 1.003 / 1.000 as before); `popupOpenMs` 150 and 500
  complete; reduced motion (nested `enable-animations` false) and the High morph create no drop; rapid
  open/close ×10, open during close, disable mid-drip: no drop left, glass clean.
- Close never exceeds 150 ms: `closeMs` = min(`durationPopup` × 0.75, 150) for every style and open time (unit
  test over 4 styles × 4 open times × 3 lengths), and nested the drop is gone and the menu hidden by 200 ms.
- Input at 150 ms: GNOME's `_muteInput` is false at ~160 ms after open (nested check on both menus).
- Lifecycle (nested): enable → open/close every panel menu (6) → disable during a drip → enable → open/close all
  → disable → stock open/close: 0 drop actors in uiGroup and no transformed or faded glass after each step;
  `nestedLifecycle.js` PASS; nested log has no JS errors or warnings from `ubuntu-glass@Luma`.
- GNOME never sets the glass opacity during stock open/close (nested, extension off, per frame).
- Nothing installed into or enabled on the live session; no sudo; no commits.

**Checked statically only:**
- Drop CSS renders round and matches the menu glass (St clamps the 999px radius; not screenshotted).
- HiDPI: drop size and sag are multiplied by the stage scale factor (nested ran at scale 1 only).
- Bottom-edge menus (`arrowSide` BOTTOM): the drop hangs upward (pivot 1, negative sag); no such top-bar menu exists to test.

**Not verified (needs the user):**
- Whether it reads as a water drop at all, and how the drop's glass looks against the menu on light and dark
  wallpaper: only eyes can judge (after a reinstall, on your yes, then logout/login).
- A click during the first ~230 ms after open: GNOME already takes input at 150 ms, but the glass is still
  growing then, so only the part already drawn is hit. Judge whether fast clicking feels responsive.
- AppIndicator (tray) menus: the nested shell has none.

**Manual checklist for the user:**
- [ ] After reinstalling (only on your yes) and logout/login: open the calendar, Quick Settings and an
      app-indicator menu; does it drip from the bar, then expand?
- [ ] Popup open time 250, 380, 500 ms (Glass Tweaks once T-025 lands, or `token-overrides`
      `{"tokenSchema": 2, "tokens": {"popupOpenMs": 250}}`).
- [ ] Drop glass matches the menu glass on light and dark wallpaper.
- [ ] Rapid clicking between menus feels responsive (no waiting on the animation); Escape right after opening.
- [ ] Core set (`AGENT/rules/06-testing.md` §3) unchanged.

**Performance:** no idle work added: the drop exists only during an open or close (≤ 500 ms) and is destroyed
after; no timers, no per-frame code. No benchmark run (the open is longer, but animates only opacity/scale/
translation of one glass and one 24 px actor).

**Rollback:** `token-overrides` `{"tokenSchema": 2, "tokens": {"popupCurve": 0}}` (old Springy open, close as
before), or `gsettings set org.gnome.shell.extensions.ubuntu-glass module-popups false`, or revert the files
above. Tested: `popupCurve` 0 and module off both run in the nested probe (no drop, stock/old motion).

**Open issues / limits found:**
- The drop is styled by the panel module's stylesheet: with `module-panel` off it is invisible (motion still runs).
- The card's "second ease with delay" was replaced by chaining in `onStopped` (same timing, see Log).
- `#placePivot` changed to untransformed measurement (affects all styles; identical when unscaled).
- Leftover nested-session daemons from earlier runs (logs 00:33 and 00:42, not this task) are still running
  on the machine; harmless but worth stopping.

