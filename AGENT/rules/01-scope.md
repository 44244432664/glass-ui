# Rule 01 — Scope

MUST = required. MUST NOT = forbidden. SHOULD = default; deviate only with a stated reason.

## 1. Must stay exactly as Ubuntu ships it (behaviour)

The project MUST NOT change, remove, or delay any of these unless user specified:

- Keyboard shortcuts: Super, Alt+Tab, workspace keys, app search, window keys.
  Do not add keybindings that replace or shadow existing ones.
- Activities / Overview / App Grid / Quick Settings / System Settings: their *function*.
- Dock behaviour: launch, switch, pin, running indicators, previews, click, scroll,
  drag-and-drop, autohide, position. All per the user's current config.
- Window controls: minimize, maximize/restore, close. Same position, same behaviour.
- Drag, resize, snap, workspaces, multi-monitor, fullscreen.
- Input regions and hitboxes. Visual effects must not move or shrink what is clickable.
- System integrations: notifications (actions, urgency, history), clipboard, lock
  screen, power, screen sharing, input devices, **accessibility and reduced motion**.
- The user's apps, data, dev environments, packages, and services.

Layout MUST stay floating (no dynamic tiling by default).

## 2. In scope (appearance only)

- Dock / taskbar / top panel visuals (capsule shapes, tint, blur, border, hover).
- Window frame look: corner radius, border, shadow, focus highlight.
- Animations: open, close, minimize, restore, maximize, workspace switch, popups.
- Quick Settings, notifications, calendar, launcher, dashboard: presentation only.
- Palette, typography, spacing, gradients, highlights, glass effects.
- Preferences UI and quality profiles (Eco / Balanced / High).

## 3. Out of scope (do not start without written user approval)

- Replacing GNOME/Mutter (Hyprland, KWin, ...) or installing Caelestia itself.
- Patching Mutter, rebuilding GNOME Shell, editing packaged system files.
- Rewriting the shell, forcing apps to change toolkit, changing user workflow.
- Full-screen refraction, always-running complex shaders, forced transparency for
  all app content.
- Running Caelestia QML or Hyprland config on GNOME (it won't port; take the
  *design language* only).

## 4. Phase order

Work follows the roadmap in the proposal (section 8). Do not start a later phase
while an earlier one has open blocking issues, unless the user says to.

| # | Phase | Exit condition |
|---|---|---|
| 0 | Baseline & audit | Environment recorded in `docs/environment.md`; backup + rollback tested |
| 1 | Visual foundation (tokens, static theme, dock/panel capsule) | All dock interactions intact; no new shell errors |
| 2 | Glass foundation (static blur, tint, border, shadow) | No extension-caused repaint when idle |
| 3 | Window decoration | Resize, title bars, buttons still work |
| 4 | Window animation | No lost input, no leftover actors |
| 5 | System surfaces (Quick Settings, notifications, Overview, palette) | No lost function, keyboard nav, or readability |
| 6 | Advanced glass (dynamic blur, morphing, refraction; opt-in) | Benchmarked, has fallback, within budget |
| 7 | Hardening (compat, regression, packaging, rollback docs) | Install/uninstall guide + before/after report |

## 5. When GNOME can't do something

Reduce scope or use an equivalent cheaper effect first. Record the limitation in
`docs/compatibility.md`. Raise "switch compositor" only as a written decision
(`docs/decisions/`) backed by test evidence, for the user to decide.
