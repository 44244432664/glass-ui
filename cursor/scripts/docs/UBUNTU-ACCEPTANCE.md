# Ubuntu Visual Acceptance Checklist

This checklist verifies behavior that binary validation cannot prove visually.
It is deliberately manual because changing the active GNOME cursor theme is a
desktop-setting mutation. Do not activate a generated theme without explicit
approval from the current desktop user, and always restore the previous theme
and size afterward.

## Current acceptance status

- Automated conversion, validation, installation, and source-hash checks:
  **PASS**.
- Native Wayland visual matrix: **NOT RUN** in the non-interactive build
  session; explicit approval and a visible desktop are required.
- XWayland visual matrix: **NOT RUN** in the non-interactive build session;
  explicit approval and an available XWayland application are required.
- Automatic activation performed by the tool or tests: **NO**.

Read-only environment discovery during Task 14 observed:

- `XDG_SESSION_TYPE=wayland`
- `WAYLAND_DISPLAY=wayland-0`
- `DISPLAY=:0`
- `gsettings`, `xmessage`, `xeyes`, and `xlsclients` available; `xterm` absent
- Active setting remained `'virtual singer animated'` at size `24`
- `xlsclients` reported active XWayland clients, including `gsd-xsettings`,
  `ibus-x11`, `hidamari`, and `mutter-x11-frames`

These observations establish that both Wayland and XWayland paths are present;
they do not substitute for the visual matrix below. No setting was changed.

Record the tester, date, Ubuntu version, desktop, and result when completing
the visual sections:

```text
Tester:
Date:
Ubuntu version:
Desktop version:
Session type:
Theme ID:
Overall result: PASS / FAIL
```

## 1. Automated prerequisites

From `/home/luma/Downloads/cursor`:

```bash
bash scripts/bootstrap.sh --check
.venv/bin/python scripts/cursor_theme.py doctor
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

Generate and validate the VS theme if it is not already available:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Hatsune Miku Colorful Stage" \
  --output "output"

.venv/bin/python scripts/cursor_theme.py validate \
  "output/VS"
```

Do not continue if validation fails.

## 2. Install without activation

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/VS"
```

Confirm that installation prints `without activation`. At this point GNOME's
active settings must still be unchanged.

## 3. Record Wayland and XWayland availability

Record the session information:

```bash
printf 'XDG_SESSION_TYPE=%s\n' "$XDG_SESSION_TYPE"
printf 'WAYLAND_DISPLAY=%s\n' "$WAYLAND_DISPLAY"
printf 'DISPLAY=%s\n' "$DISPLAY"
gsettings get org.gnome.desktop.interface cursor-theme
gsettings get org.gnome.desktop.interface cursor-size
```

Expected primary Ubuntu session: `XDG_SESSION_TYPE=wayland` with a nonempty
`WAYLAND_DISPLAY`. A nonempty `DISPLAY` commonly indicates XWayland support.

Identify, but do not install, available XWayland test applications:

```bash
command -v xterm || true
command -v xmessage || true
command -v xeyes || true
command -v xlsclients || true
```

Use an already-installed X11 application. If none is available, record the
XWayland row as `NOT AVAILABLE` rather than installing software automatically.

## 4. Save settings and prepare guaranteed restoration

Run this in a dedicated terminal that will remain open:

```bash
PREVIOUS_THEME="$(gsettings get org.gnome.desktop.interface cursor-theme)"
PREVIOUS_SIZE="$(gsettings get org.gnome.desktop.interface cursor-size)"
THEME_ID="VS"

restore_cursor_settings() {
  gsettings set org.gnome.desktop.interface cursor-theme "$PREVIOUS_THEME"
  gsettings set org.gnome.desktop.interface cursor-size "$PREVIOUS_SIZE"
}

trap restore_cursor_settings EXIT INT TERM
printf 'Saved theme=%s size=%s\n' "$PREVIOUS_THEME" "$PREVIOUS_SIZE"
```

Keep the terminal open until all checks and restoration are complete.

## 5. Explicit approval gate

Stop here unless the current desktop user has provided explicit approval to
temporarily change the active cursor theme.

Record approval:

```text
Approval given by:
Approval time:
Approved theme ID:
Approved sizes: 24 and 32
```

Only after that approval, activate the generated theme at size 24:

```bash
gsettings set org.gnome.desktop.interface cursor-theme "'$THEME_ID'"
gsettings set org.gnome.desktop.interface cursor-size 24
```

If the visible cursor does not update, restart only the individual test
application. Do not restart the desktop session unless separately approved.

## 6. Native Wayland checks at size 24

Use Files, Settings, a text editor, and a browser running natively on Wayland
where available. Mark every row `PASS`, `FAIL`, or `NOT AVAILABLE`.

| Check | How to exercise it | Result / evidence |
|---|---|---|
| animation | Observe normal, progress, and wait animation for several loops | |
| transparency | Move cursors across light, dark, and colorful backgrounds | |
| click alignment | Click small buttons, checkboxes, and window controls at the hotspot | |
| text selection | Hover and drag-select in a text editor and browser field | |
| links | Hover links and verify the pointer role appears | |
| busy states | Trigger app launch/loading and verify progress/wait roles | |
| resize directions | Test N, S, E, W, NE, NW, SE, and SW window edges | |
| move | Drag a window and verify move/all-scroll behavior where provided | |
| unavailable | Drag onto an invalid target and verify not-allowed/no-drop | |
| custom roles | Exercise pin/person where an application exposes those roles | |

For click alignment, verify that the activated control is the one under the
visible cursor hotspot. The new theme intentionally uses source hotspots rather
than the old reference's mostly `(4, 0)` hotspot.

## 7. XWayland checks at size 24

Launch one already-available X11 application. If necessary, force its normal
launch mode according to that application's own documentation; do not install
new packages solely for this check.

| Check | Result / evidence |
|---|---|
| XWayland application starts on `$DISPLAY` | |
| normal cursor and animation appear | |
| text selection cursor appears | |
| links or clickable controls use pointer/help roles | |
| busy states animate | |
| horizontal, vertical, and diagonal resize directions are correct | |
| transparency and click alignment match native Wayland behavior | |

Use `xlsclients` when available to confirm that the chosen test application is
an X11/XWayland client.

## 8. Repeat at size 32

```bash
gsettings set org.gnome.desktop.interface cursor-size 32
```

Repeat the native Wayland and XWayland tables. Confirm that applications do not
silently crop the VS `person` cursor's source-derived 32×33 frames. Record
whether applications choose the available nominal size consistently.

| Size-32 check | Native Wayland | XWayland |
|---|---|---|
| animation | | |
| transparency | | |
| click alignment | | |
| text selection | | |
| links | | |
| busy states | | |
| resize directions | | |
| non-square person frame | | |

## 9. Restore and verify

Restore immediately after testing, even when a check fails:

```bash
restore_cursor_settings
trap - EXIT INT TERM

gsettings get org.gnome.desktop.interface cursor-theme
gsettings get org.gnome.desktop.interface cursor-size
```

Compare the final values exactly with `PREVIOUS_THEME` and `PREVIOUS_SIZE`.
Close and reopen test applications if they cached the temporary theme.

Record restoration:

```text
Restore time:
Restored theme value:
Restored size value:
Values match saved settings: YES / NO
```

## 10. Failure reporting

For each failed visual check, record:

- Native Wayland or XWayland.
- Application name and version.
- Cursor size 24 or 32.
- Cursor role and alias name.
- Expected versus observed animation, dimensions, or hotspot.
- Screenshot/video when permitted.
- Output from `validate` and the relevant conversion-report entry.

Do not edit an installed theme in place. Reproduce from unchanged source files,
fix the conversion or mapping policy, regenerate, validate, and reinstall with
explicit overwrite authorization.
