# Rule 06 — Testing and definition of done

## 1. Automated / static checks (the agent runs these itself)

Run whichever apply. Report each one as pass, fail, or not available.

- `glib-compile-schemas --strict src/extension/schemas/`
- JS syntax/lint: ESLint with GNOME Shell's config if set up (adding it is a
  dependency: ask first). At minimum `gjs -c`-style syntax checks where possible.
- `gnome-extensions pack` succeeds, and `metadata.json` is valid JSON.
- `shellcheck` on `src/scripts/*.sh` if installed.
- Unit tests in `src/tests/` for pure logic (tokens, palette math, profile
  selection). These must not need a running shell.
- Logs after any live or nested run:
  `journalctl --user -b --since "<start time>" | grep -Ei 'gnome-shell|mutter|<uuid>'`.
  Any new error or warning from our code is a failure.

## 2. Lifecycle test (every module, every task that touches it)

enable → exercise the feature → disable → enable → disable. Check:

- No errors in the journal.
- Nothing left behind: no actors, style classes, effects, signal handlers, timers,
  or transformed actors (opacity, scale, translation restored).
- Behaviour after disable is identical to stock.

## 3. Manual checklist (write it in the task report for the user)

Pick what is relevant, and always include the core set.

**Core (every UI task):** Super, Alt+Tab, workspace switch, app search, dock
click / scroll / drag / pin, window min/max/close buttons, resize from edges,
snap, fullscreen, text readability on light and dark wallpaper.

**Extended:** rapid open/close, minimize/restore spam, popups opened mid-animation,
Terminal / VS Code / Firefox / Chromium / Files / Settings, an XWayland app,
video playback, screen sharing, fullscreen game, multi-monitor, fractional scaling,
sleep/resume, lock/unlock, wallpaper change, logout/login, battery, reduced motion
on/off, high CPU/GPU load.

## 4. Definition of done (a task is `done` only if all hold)

- [ ] Changes match the task's scope. No unrelated edits.
- [ ] Static checks pass (or are reported as unavailable).
- [ ] Lifecycle test passes, or is listed as "needs user" with exact steps.
- [ ] No behaviour from `AGENT/rules/01-scope.md` §1 changed.
- [ ] Performance: no new idle work. Benchmark attached if the task claims a perf
      effect or touches blur, shaders, or animation.
- [ ] Rollback step written and tested (or marked untested).
- [ ] Docs updated (`AGENT/rules/03-workflow.md` §5).
- [ ] Report separates verified, static-only, and not verified.
- [ ] User confirmed the visual result for anything visible.
