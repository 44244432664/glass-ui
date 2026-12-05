# ADR-006: GNOME Terminal glass through its profile and user GTK CSS

- Status: accepted by the user (2026-12-05, "New terminal module"); visual check pending
- Phase: out of order (window/app appearance), requested by the user

## Context
The user asked for a more glass-like Terminal: more see-through (their choice), stronger
shadows, the same dark colour scheme. GNOME Terminal is a separate GTK 3 process: a Shell
extension cannot restyle its content with St CSS, and blurring a window's content from
the shell would break Rule 05 (no always-on blur of app content).

## Options
1. **Module that writes the Terminal profile's transparency and a user GTK CSS file.** Selected.
   Cheap: GTK draws the shadow and VTE the alpha, as it already did at 29%.
2. Script only (no module). Rejected by the user: no Preferences sliders, no automatic undo.
3. Shell-side shadow actor behind Terminal windows. Rejected: GTK already draws a CSD
   shadow, so it would be doubled; also a per-window actor to track.

## Decision
`lib/terminal/` (module `terminal`, key `module-terminal`):
- Saves the default profile's three transparency keys to `terminal-saved-profile` before
  changing them, and restores them on disable. A value left by a crash is kept, not
  overwritten, so the real original survives.
- Writes `~/.config/gtk-3.0/ubuntu-glass-terminal.css` and a marked `@import` block at the
  end of `gtk.css`. On disable, it removes only that block and deletes our file. All other gtk.css content is kept byte for byte.
- Colours: the profile's own background colour (falls back to `colorSurface` if it
  follows the theme). No colour keys are written.
- Writing settings outside our schema needs a yes under Rule 02. This was given for this module.

Update 2026-12-05 (user asked for curved bottom corners): Option 3 was reconsidered only for
the corners. A shell `GLSLEffect` rounds the bottom corners of Terminal windows, because GTK
cannot clip Terminal's square background. GTK keeps drawing the shadow at the top and sides;
the same effect fades it out towards the bottom edge and clears it below the window, so the
bottom edge and bottom corners have no shadow (user request).

## Rollback
Turn the module off in Preferences (or `gsettings set org.gnome.shell.extensions.ubuntu-glass module-terminal false`
with the extension's schema dir), or disable the extension. By hand: delete the marked
block in `~/.config/gtk-3.0/gtk.css`, delete `ubuntu-glass-terminal.css`, and set the
profile transparency in Terminal → Preferences.
