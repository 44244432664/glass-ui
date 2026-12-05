# Rule 04 — Code standards (GJS / GNOME Shell 46)

Check every API against the **actual** GNOME Shell version from `docs/environment.md`.
GNOME 45 changed the extension format (ES modules); code for GNOME ≤ 44 found
online will not load as-is.

## 1. Extension structure

- One extension, one UUID, modular inside `src/extension/lib/`. Split into
  several extensions only if the user needs to toggle modules independently *and*
  a GSettings toggle per module isn't enough.
- ES modules only (`import ... from 'gi://St'`,
  `import * as Main from 'resource:///org/gnome/shell/ui/main.js'`).
  No `imports.*` legacy syntax.
- `extension.js` exports a default class extending `Extension`. It only wires
  modules together; logic lives in `lib/`.
- `metadata.json`: `shell-version` lists only versions actually tested.
- `prefs.js` runs in a **separate GTK4/libadwaita process**: it MUST NOT import
  St, Clutter, Meta, Shell, or `ui/main.js`.
- Settings go through a GSettings schema in `schemas/`, one source of truth.
  `glib-compile-schemas` must pass.

## 2. Lifecycle: the rule that matters most

Every module implements `enable()` and `disable()`. `disable()` MUST return the
shell to exactly the state before `enable()`. It runs on lock screen, on
extension updates, and when the user turns it off, so it runs often.

- Create nothing in the constructor or at module top level: no actors, signals,
  timers, or settings objects. Do it in `enable()`.
- Signals: use `obj.connectObject(..., this)` and `obj.disconnectObject(this)`;
  or keep every handler id and disconnect it.
- Method overrides: use `InjectionManager` (from `extension.js`) and call
  `clear()` in `disable()`. Never monkey-patch without restore.
- Timers: keep every `GLib.timeout_add` / `idle_add` id and `GLib.Source.remove()`
  it in `disable()` and when the owner is destroyed. Prefer events over timers.
- Actors and effects you add: remove and `destroy()` them. Effects you attach
  to shell or window actors: remove them. Style classes you add: remove them.
- Animations: on disable or when the target goes away, stop transitions
  (`actor.remove_all_transitions()`) and restore opacity, scale, translation,
  and pivot.
- Set references to `null` after cleanup so nothing keeps the actors alive.
- Window actors can be destroyed at any moment. Guard with a destroy handler, and
  never touch an actor after its `destroy` signal.

Every module has a "teardown test": enable → use → disable → enable again works,
and no actors, signals, or timers leak (`AGENT/rules/06-testing.md`).

## 3. Don't fight other code

- Before hooking an actor or method, check whether Ubuntu Dock, Blur My Shell,
  or another enabled extension already patches it. Record it in `docs/compatibility.md`.
- One owner per surface: never run two dock managers, or two blur providers on
  the same actor.
- Prefer styling the existing Ubuntu Dock (Dash to Dock based) over replacing it.

## 4. Styling

- St CSS is **not** browser CSS: no `backdrop-filter`, no CSS variables, no
  `@keyframes`, limited selectors. Verify each property in St.
- Design tokens (radius, alpha, spacing, durations, easing, palette) live in one
  module (`lib/theme/tokens.js`). Don't hard-code a token value anywhere else.
- Readability first: text on glass meets WCAG AA contrast (4.5:1 body text) on
  both light and dark wallpapers. App content stays opaque by default.

## 5. Animation

- Respect reduced motion: when `St.Settings.get().enable_animations` is false,
  skip or minimise animations.
- Animate opacity, translation, and scale. Don't animate layout or geometry, or
  recompute blur radius per frame.
- Animations must be interruptible: a new action cancels the running one cleanly.
  They never block or delay input.
- Use durations and easing from the tokens. Stay within the proposal's ranges
  (hover 100–150 ms, popup 150–220 ms, window 160–240 ms, workspace 180–280 ms).
  Exception approved by the user (2026-12-06, plan P-08 amendment A1): the **open** of a
  top-bar popup may run 150–500 ms (default 380 ms, token `popupOpenMs`) so the "water drop"
  motion can read. A popup **close** stays ≤ 150 ms, and the menu takes input as soon as
  GNOME's own 150 ms BoxPointer animation ends.

## 6. General

- Small, readable modules. Name things for what they do.
- No dead code, no commented-out blocks, no TODOs without a task id (`// TODO(T-021): ...`).
- Log with `console.debug/log/warn/error`, prefixed with the module name. No
  logging in per-frame or per-event hot paths at default level.
- Errors in one module must not take down the others: catch at the module
  boundary in `enable()`, log, and leave that module disabled.
- Shell and Python scripts: `set -euo pipefail`, shellcheck-clean, read-only
  unless the script's name says otherwise (`backup.sh`, `install.sh`, ...).
  Python tooling runs from `.venv`.
