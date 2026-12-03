# ADR-004: Our window focus border replaces Tiling Assistant's active-window hint

- Status: accepted (user, 2026-12-03); applied in Phase 3
- Phase: 3

## Context
Tiling Assistant draws a 5 px orange active-window hint (`active-window-hint` = 1).
Phase 3 adds a glass focus border. Two borders on the focused window would clash.

## Decision
When Phase 3's focus border is ready, the user is asked (rule 02 §2) to set
`org.gnome.shell.extensions.tiling-assistant active-window-hint` to 0. Tiling, snapping
and its popup stay on. The old value is recorded in the task log for rollback.

## Consequences
- Rollback: `gsettings set org.gnome.shell.extensions.tiling-assistant active-window-hint 1`.
- If our window module is disabled, the user may want the hint back. Prefs will show a note.
