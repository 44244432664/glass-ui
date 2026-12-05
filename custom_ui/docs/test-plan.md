# Test plan

## Backup

Run before the first live install and before any change to settings:

```bash
bash src/scripts/backup.sh      # last line = backup directory under $HOME
```

Creates `$HOME/gnome-ui-backup-<timestamp>/` (mode 700) with: `gnome.dconf` (whole `/org/gnome/` tree,
reference only), one dump per subtree we may touch (`subtrees.tsv` lists them), enabled and all
extension lists, the `enabled-extensions` value, a copy of our installed extension if present, and a
README. It writes nothing else and changes no setting.

## Rollback

1. Emergency exit: `gnome-extensions disable ubuntu-glass@Luma`, then log out and back in.
   (Wayland has no in-place shell restart.)
2. `bash src/scripts/rollback.sh --dry-run [BACKUP_DIR]` shows what would happen; without
   `--dry-run` it disables our extension and removes the installed copy and cache. With a
   BACKUP_DIR it also prints a diff and the restore command for each subtree. It never runs
   `dconf load` or `dconf reset` itself.
3. Restore a subtree only after reading its diff, one subtree at a time, with the printed command.
   Never load the whole `gnome.dconf`.

**Desktop unusable (for the user; agents never use sudo).** Switch to a TTY (Ctrl+Alt+F3), log in,
and run `gnome-extensions disable ubuntu-glass@Luma`. If that cannot reach the session, run
`gsettings set org.gnome.shell disable-user-extensions true` (turns off all user-installed
extensions; Ubuntu's own are unaffected), then reboot. Afterwards undo it with
`gsettings set org.gnome.shell disable-user-extensions false`. **Untested** (testing it means
breaking the session on purpose).

## Rollback test log

2026-12-03, T-005. Backup `gnome-ui-backup-20261203-230848`.
- Backup contents: all files present; `org.gnome.desktop.wm.preferences.dconf` is empty because
  that subtree has no non-default keys.
- All six subtrees compared equal to the live values right after the backup.
- Round trip on our own path only: wrote `rollback-test='before'`, backed up, changed it to
  `'after'`, restored with the printed command, read back `'before'`. Then removed our path
  (`dconf reset -f`); its dump is empty again.
- Whole-tree diff after the test differs from `gnome.dconf` only by that test key, which the backup
  captured.
- Not tested: `rollback.sh` without `--dry-run` (nothing is installed yet; it ran dry only).

## Manual core checklist

- [x] Super opens the Overview; typing searches apps
- [x] Alt+Tab switches windows
- [x] Workspace switching (Super+PgUp/PgDn, Ctrl+Alt+Left/Right)
- [x] Dock: click, scroll, drag, pin, right-click menu, autohide
- [x] Window minimize / maximize / close buttons
- [x] Resize from edges, snap, fullscreen
- [x] Text readable on a light and a dark wallpaper

## Manual extended checklist

- [x] Rapid open/close, minimize/restore spam, popups opened mid-animation
- [x] Terminal, VS Code, Firefox/Chromium, Files, Settings
- [ ] An XWayland app
- [x] Video playback, screen sharing, fullscreen game
- [/] Multi-monitor, fractional scaling (after change from 125% (example) to 100% the screen got smaller (similar to windowed an app, but the rest of the screen is black. Check if it is because of the code or ubuntu it self))
- [x] Sleep/resume, lock/unlock, wallpaper change, logout/login (still has a small delay to applying the cusotm changes from the default after suspension (similar might happen to lock/unlock, logout/login), wallpaper change has a bit of delay, but since it is the same delay with changing wallpaper, so it can be ignored)
- [/] Battery, reduced motion on/off, high CPU/GPU load (not in condition to test)

## Nested shell

Run risky code here first, never in the live session.

- **Start:** `bash src/scripts/nested.sh` (env `NESTED_SIZE=1600x900` by default). It builds the
  zip (`build.sh`), installs it into the isolated data dir, and opens a nested GNOME Shell window
  in session mode `ubuntu` (so Ubuntu Dock, AppIndicators, DING and Tiling Assistant load too).
- **Isolated:** `XDG_CONFIG_HOME` (dconf), `XDG_DATA_HOME` (extensions), `XDG_CACHE_HOME`
  (our generated CSS) and `XDG_STATE_HOME` all point under `.nested/`, and the shell runs in a
  private D-Bus session (`dbus-run-session`). The isolated dconf is seeded with
  `color-scheme=prefer-dark` and `enabled-extensions=['ubuntu-glass@Luma']`.
- **Control:** `bash src/scripts/nested-ctl.sh <cmd>` runs a command against the nested shell's
  bus and dirs: `set KEY VALUE` / `get KEY` for our schema, or any command, e.g.
  `nested-ctl.sh gnome-extensions disable ubuntu-glass@Luma`.
- **Logs:** `.nested/shell-<time>.log` (all shell output, including our `[ubuntu-glass:*]` lines).
- **Stop:** close the nested window (or SIGTERM the `gnome-shell --nested` process you started;
  never `pkill gnome-shell`).
- Isolation was verified in T-017: the live `enabled-extensions` value and
  `~/.local/share/gnome-shell/extensions/` were unchanged after a full nested run.
- Known noise in the nested log, not ours: repeated `Launching DING process` (DING restarts in a
  nested shell), keysym rebinding warnings, an xdg-desktop-portal secrets timeout.

## Phase 1 verification (2026-12-04)

Static checks: ESLint, shellcheck, metadata JSON, strict schema compilation,
86 plain-GJS unit tests and extension pack all PASS. The production archive
contains prefs and lib modules and excludes the test probe.

### Repeatable nested checks

From the repository root, start the isolated shell in a separate terminal:

```bash
bash src/scripts/nested.sh --test
```

`--test` copies/enables the development Eval probe under `.nested/data` only.
It is absent from the production archive and refuses non-isolated config/data
paths. Normal `nested.sh` does not enable it. Startup resets the isolated
`disabled-extensions` list, so a previous lifecycle disable cannot prevent the
next run from loading our UUID. Wait for the extension to become ACTIVE:

```bash
bash src/scripts/nested-ctl.sh gnome-extensions info ubuntu-glass@Luma
bash src/scripts/nested-ctl.sh gjs -m src/tests/nestedLifecycle.js
bash src/scripts/nested-ctl.sh gnome-extensions enable ubuntu-glass@Luma
bash src/scripts/nested-ctl.sh gjs -m src/tests/nestedGeometry.js
bash src/scripts/nested-ctl.sh gjs -m src/tests/nestedPopups.js   # liquid popups (P-08); prints ALL PASS
bash src/scripts/nested-ctl.sh env GTK_USE_PORTAL=0 gjs -m src/tests/prefsIntegration.js
bash src/scripts/nested-ctl.sh env GI_TYPELIB_PATH=/usr/lib/gnome-shell/girepository-1.0 LD_LIBRARY_PATH=/usr/lib/gnome-shell gjs -m src/tests/prefsEntry.js
bash src/scripts/nested-ctl.sh env GDK_DEBUG=no-portals gjs -m src/tests/prefsPresetsIO.js
```

`prefsPresetsIO.js` needs `GDK_DEBUG=no-portals`: GTK 4.14 ignores `GTK_USE_PORTAL=0`,
so without it the visible chooser is the portal's (another process) and the test
cannot press its buttons. The nested shell isolates XDG dirs but **not `$HOME`**: a
chooser left at its default folder would save into the real home. The test therefore
cancels and fails unless the chooser points at its isolated test file.

XWayland cannot start in the nested shell (no systemd on its private bus). The
XWayland check runs on the live session instead; it opens one small `xlogo` window
for a few seconds and changes no settings:

```bash
python3 -I src/tests/liveXwayland.py
```

Run sequentially: the tests share isolated settings/windows. The lifecycle
probe assumes the default 1600×900 size and scale 1; it leaves our extension
disabled with fixture defaults (Glass Dark, Balanced, both modules on, no overrides, animations on). Geometry
requires it enabled. Prefs restores its settings after testing. All scripts
refuse the ordinary live environment. Close the nested shell when finished.
The `GTK_USE_PORTAL=0` check uses the local chooser backend; portal-backed dialogs
remain a separate user check.

Verified measurements:
- Three lifecycle cycles: one/zero capsule, panel height 40/32, cache empty after
  disable; dock fragment toggle; Subtle/Glass Dark radii 14/20; Eco shadow 0.2;
  reduced-motion hover duration 0; dock settings unchanged.
- Reactive picks at y=0 hit Activities, date menu and Quick Settings; St reads a
  7 px top border on the date-menu pill.
- Maximized window/work-area y=40; fullscreen hides/restores panel and capsule;
  Overview keeps capsule position and translation aligned.
- GTK: profile sync both ways, effective slider values, debounced settings write,
  pending source canceled by cleanup, module switch, preset save/activate/reset,
  delete confirmation/cancel/fallback, import/export open/cancel.

Development probes first ran in `.nested/` against
`.nested/shell-20261203-235419.log`. Retained scripts were then checked against
`.nested/shell-20261204-001252.log`. Synthetic chooser acceptance failures and
stock reproduction are documented in `compatibility.md`; they are not pass
results. The installed prefs entrypoint was loaded against the installed GNOME Extensions
resource, filled a real nested GTK window and passed close cleanup. The ordinary
`gnome-extensions prefs` command returned success, but no window was observed
through the nested actor probe; that launcher path remains a user check.
Actual accepting of file selections is in the user checklist below.

### Final gate and one user checklist

Live install/enable and fresh A/B completed on 2026-12-04; see
[the live report](benchmarks/2026-12-04-phase1.md). P-01 remains approved and
tasks remain in review until independent/user visual/manual sign-off. Backup:
`/home/luma/gnome-ui-backup-20261204-000620`.

After the user's single final-gate approval, install:
`bash src/scripts/install.sh --live --confirm`, then the user logs out/in on
Wayland; enable with `gnome-extensions enable ubuntu-glass@Luma`, inspect journal,
and run the live A/B benchmark. Preserve the baseline's workload conditions
(video wallpaper, Chrome/VS Code); it was not a quiet-idle baseline.

- [x] Super, app search, app grid, Alt+Tab and workspace shortcuts
- [x] Dock launch/focus, click/scroll/drag/pin, right-click, running indicators,
      Show Apps, autohide/intellihide
- [x] Top pixel clicks for Activities, clock, Quick Settings and AppIndicators;
      keyboard Top Bar focus/navigation and working calendar/status menus
- [x] Window min/max/close, resize, snap, fullscreen, rapid open/close
- [/] Both monitors and docks; scale changes/fractional scaling (after change from 125% (example) to 100% the screen got smaller (similar to windowed an app, but the rest of the screen is black. Check if it is because of the code or ubuntu it self))
      **Agent finding (2026-12-04):** points to GNOME/Mutter, not this extension; one
      A/B by the user would confirm. The live Shell journal for 01:10–01:12 has 0
      `ubuntu-glass` lines. Mutter logged `Enabling experimental feature
      'scale-monitor-framebuffer'` at 01:10:25 and 01:11:01 (the Settings fractional
      scaling switch), then `Can't update stage views … needs an allocation` and an
      unhandled rejection whose stack is entirely stock `background.js` /
      `layout.js:_monitorsChanged`. Our only scale reaction is re-setting four
      constraint offsets on `notify::scale-factor`; no stage, view or framebuffer code.
      Toggling that experimental feature at runtime is known to leave the stage drawn
      at the old size until logout/login. To confirm: `gnome-extensions disable
      ubuntu-glass@Luma`, repeat the same 125% → 100% change; black area again = GNOME.
- [/] Lock/unlock, sleep/resume, logout/login; modules return styled (still has a small delay to applying the cusotm changes from the default after suspension (similar might happen to lock/unlock, logout/login), wallpaper change has a bit of delay, but since it is the same delay with changing wallpaper, so it can be ignored)
      **Agent finding (2026-12-04):** expected GNOME lifecycle. `metadata.json` declares no
      `session-modes`, so GNOME disables the extension when the screen locks and
      re-enables it on unlock (journal: disabled 01:13:49, enabled 01:14:06). Until
      `enable()` runs and the stylesheet loads, the stock look shows. Keeping the style
      across lock would mean adding `unlock-dialog` to `session-modes` (our code would
      then also run on the lock screen): a design change for a later task, not done.
- [x] Terminal, VS Code, Chrome/Firefox, Files, Settings, an XWayland app (auto test on an XWayland app, the rest are OK)
      **Auto-tested 2026-12-04 (live, `python3 -I src/tests/liveXwayland.py`): 12/12 PASS.**
      Pure X11 `xlogo` via live Xwayland `:0`: GNOME Shell is the X11 WM; `_NET_WORKAREA`
      `[0, 40, 1920, 1040]` (below the 40 px bar); window mapped and managed; EWMH
      maximize → frame at y=40, width 1920; fullscreen → 1920×1080 at 0,0; un-fullscreen;
      `_NET_CLOSE_WINDOW` ends the app; 0 `ubuntu-glass` journal lines during the run.
      The nested shell cannot run X11 apps (`Error starting X11 services … systemd1`,
      `Failed to initialize X11 display`: no systemd on its private D-Bus), so this is
      the only XWayland route. Not checked live: capsule visibility (needs Eval;
      covered for Wayland windows by `nestedGeometry.js`).
- [x] Reduced motion on/off; dark/light wallpaper readability and visual approval (not condition to test. make the dock and top bar more glass-like/stranparent 20%)
      **Done in source 2026-12-04 (user: "40–45%, almost glass-like", chose "both 42% + darker
      text area"):** dock and top bar glass `surfaceAlpha` 0.42 (slider minimum 0.35). Top-bar
      buttons get a resting pill of the same colour; the contrast guard now raises that pill
      (`panelPillAlpha`, derived), never the glass. Defaults: pill 0.39 → text 4.53:1 over a
      white backdrop (glass alone: 2.29:1). Subtle preset needs no pill. Hover/active colours
      are the highlight pre-blended over the pill (St draws one box-shadow per node).
      Verified: unit tests 96/96; nested CSS glass 0.42 + pill 0.39 + hover `rgba(86, 88, 92,
      0.463)`; screenshots on the nested dark wallpaper and on a plain **white** wallpaper
      (isolated dconf) show readable clock text on the pill; `nestedLifecycle.js` and
      `nestedGeometry.js` PASS (top-edge picks, 7 px pill border, work area, fullscreen,
      Overview); 0 errors from our code. Not checked: text contrast while hovering (highlight
      lightens the pill; same as before). **Installed live 2026-12-04 ~02:00** (backup
      `/home/luma/gnome-ui-backup-20261204-015957`). **Live after re-login 02:01:** ACTIVE, dock +
      panel sections in the live stylesheet with the 0.42 / 0.39 values, no errors in the journal.
      **User visual approval 2026-12-04: "Looks good".**
- [x] Prefs slider/reset/reset-all; profile/preset/module switch; close/reopen sync
- [x] Save a look, export through a real file picker, delete with confirmation,
      import the file and compare the look; built-ins cannot be deleted (auto test this part)
- [x] Import invalid JSON/non-preset and unknown-token file; see error/warning
      toast without data loss; cancel dialogs with no settings change (auto test this part)
      **Both auto-tested 2026-12-04 (nested, `src/tests/prefsPresetsIO.js`): 47/47 PASS,
      no GTK criticals.** Drives the real GTK file chooser by pressing its own
      Save / Open / Cancel buttons; files only in `.nested/state/preset-io-test/`.
      Save: Subtle + overrides → "Round Trip", same effective look. Export: file has
      format/name/tokens, "Exported" toast. Delete: confirmation dialog; cancel keeps,
      confirm removes and falls back to Glass Dark. Import: same look as saved,
      overrides cleared, "Imported Round Trip" toast. Built-ins: no delete button, not
      listed, `removeUserPreset` refuses them. Invalid JSON / non-preset: exact error
      toast, all six settings unchanged. Unknown/bad tokens: imported with
      "(3 settings adjusted or ignored)", 99 → 32 clamped, unknown and bad dropped,
      earlier preset kept. Cancel on export/import: settings and folder unchanged.
      Limit: GTK's in-process chooser (`GDK_DEBUG=no-portals`), not the
      xdg-desktop-portal dialog Ubuntu shows by default; the portal path is the same
      `Gtk.FileDialog` call, but its dialog runs in another process and was not driven.
- [x] Video, screen sharing, battery/fullscreen game as applicable

Emergency exit: `gnome-extensions disable ubuntu-glass@Luma`.
Full rollback after installation:
`bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-000620`, then log
out/in. It prints subtree restores for review and never loads the whole GNOME
settings tree. Rollback dry-run is recorded in T-016; real live uninstall is
untested because this build has not been installed live.

### Final gate follow-up: live copy installed (2026-12-04)

The user approved install/enable/A/B. Installed successfully with
`install.sh --live --confirm`; all 36 source files match the installed copy and
its schema is compiled. The extension remains disabled until the user's
logout/login. Waiting for their return before enable, journal checks and A/B.
The single final-gate authorization persists; no repeat approval is required.

Fresh pre-install backup: `/home/luma/gnome-ui-backup-20261204-003604`.
Rollback for this installation:
`gnome-extensions disable ubuntu-glass@Luma`, then
`bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-003604`, then
user logout/login. Previous pre-install-only status above is historical.

### Live verification complete (2026-12-04)

The user returned after logout/login. Ubuntu Glass is now ACTIVE on the live
Wayland session, dock and panel enabled. Existing user-extension master gate was
true; as a necessary part of the authorized enable it was set false. Our UUID
is the sole user-installed extension; other enabled extensions are unchanged.

Fresh A/B completed: 300 idle + 75 openclose samples with only our UUID off,
then the same with it on. No measured paired median/p95 increased more than
10%. Shell CPU median: idle +1.3%, openclose −4.5%; p95 +2.7% and +1.8%.
Historical RSS/GPU-frequency differences exceed +10% under different conditions
and are retained in [the report](benchmarks/2026-12-04-phase1.md). One pair does
not establish smoothness, zero idle cost or long-run stability.

Current Shell PID journal from initial enable through A/B: three expected
lifecycle lines, no project warning/error. All six backed-up dconf subtrees,
own profile/preset settings and display state unchanged. Final enabled set adds
only our UUID. Extension left ACTIVE. No user checklist box above is auto-ticked.

Backup immediately before enable: `/home/luma/gnome-ui-backup-20261204-004006`.
Emergency exit: `gnome-extensions disable ubuntu-glass@Luma`.
Full rollback: `bash src/scripts/rollback.sh /home/luma/gnome-ui-backup-20261204-004006`,
then user logout/login. If restoring the original master gate, after disabling
our UUID run `gsettings set org.gnome.shell disable-user-extensions true`.

## Terminal window size on focus change (nested, automated)
With `src/scripts/nested.sh --test` running: `bash src/scripts/terminal-size-check.sh [switches]`.
Opens two GNOME Terminal windows in the nested shell (its own server on the nested display; it
refuses to open windows unless the org.gnome.Terminal name belongs to that server), switches
focus between them and fails if any window's size changes.

## Liquid popups (P-08, T-024)

Automated, nested only: `nestedPopups.js` (start `nested.sh --test`, run it twice in a row; 76 checks per
run: open/close of the calendar and Quick Settings, input unmuted at ~160 ms, content fade, the four
`popupCurve` styles (no drop for 0–2), no animation requested, module off, Eco, High-profile morph both ways
(no drop), a non-bar popup, disable while opening). Water drop (T-026): one drop below the menu (calendar and
Quick Settings' wrapper) during the drip, gone by 650 ms, glass 1/1/255; per-frame drop stretch (> 1) and
glass overshoot; close drop gone by 200 ms and glass reset; rapid open/close ×10 and open during close leave no
drop; `popupOpenMs` 150 and 500 complete; reduced motion (`enable-animations` false in the nested session
only) gives no drop; disable mid-drip leaves no drop. Run it after every change to `lib/popups/`. Keep 1.5 s
between a settings change and the next measurement.

Water drop, manual (T-026, user): open the calendar, Quick Settings and an app-indicator menu; does it read
as a drop dripping out of the bar, then expanding? Try **Popup open time** at 250, 380 and 500 ms (Glass Tweaks
once T-025 lands, or `token-overrides`); does the drop's glass match the menu's on light and dark wallpaper;
does rapid clicking between menus feel responsive.

Manual checklist (only eyes can judge; kept in the T-024 report): top-bar menus grow out of the bar under their
button and settle, close looks pulled up, nothing flickers or is cut off; sweeping along the bar on High reads
as one piece of glass (the morph travels ~755 px, beyond what was checked for clipping, so look at the shadow
edge); clicking the clock twice fast, opening Quick Settings then Escape at once, rapid open/close, tray
menus, lock/unlock with a menu open; the "Liquid motion" slider at 0 gives stock motion and at 1 a stronger
stretch and overshoot; reduced motion on gives stock; the core set from `AGENT/rules/06-testing.md` §3;
does the motion read as "liquid" at <= 220 ms (decision D1, note it, do not change durations).

