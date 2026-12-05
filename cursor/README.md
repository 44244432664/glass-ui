# Windows ANI/CUR to Ubuntu Xcursor Themes

Generate validated Linux Xcursor themes from the Windows cursor sets in
`wincur/`. The conversion preserves animation order, source-derived timing,
hotspots, alpha, dimensions, aliases, and custom cursor roles.

Put each Windows `.ani` cursor set in its own subfolder of `wincur/`. Conversion
writes a ready-to-install Linux theme to a subfolder of `output/` with exactly
the same name, preserving spaces and capitalization:

```text
wincur/VS/*.ani                      → output/VS/
wincur/Ichika Cursor animation/*.ani → output/Ichika Cursor animation/
```

Convert every set using the project's default folders:

```bash
.venv/bin/python scripts/cursor_theme.py batch
```

## Requirements

Tested on Ubuntu 24.04 with Python 3.12.

Required Python packages (installed into the project-local `.venv`):

- `win2xcur==0.2.1`
- `Wand==0.6.13`
- `numpy==1.26.4`

Required native libraries:

- ImageMagick / MagickWand
- libXcursor

`xcursorgen` and the ImageMagick `convert` command are optional diagnostics
tools. Check all requirements without changing the environment:

```bash
bash scripts/bootstrap.sh --check
.venv/bin/python scripts/cursor_theme.py doctor
```

To create or repair the local virtual environment and install pinned Python
requirements:

```bash
bash scripts/bootstrap.sh
```

The bootstrap script never uses `sudo` or installs into system Python. If
native dependencies are missing, `doctor` reports them; install Ubuntu packages
only after reviewing its guidance.

## Generate one cursor theme

From this directory:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Hatsune Miku Colorful Stage" \
  --output "output"
```

The generated theme is written to:

```text
output/VS/
```

It contains `index.theme`, `conversion-report.json`, canonical Xcursor files,
and relative aliases. `--name` is optional and sets only the display name;
the output folder always matches the source folder. Existing destinations are
refused by default. Replace an existing generated theme only when intended:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Hatsune Miku Colorful Stage" \
  --output "output" \
  --overwrite
```

## Generate all themes

```bash
.venv/bin/python scripts/cursor_theme.py batch \
  --input "wincur" \
  --output "output"
```

This processes the five shipped source sets and accounts for all 85 cursor
files. Each theme is staged and independently validated before publication.
Both folder arguments are optional. Their defaults resolve relative to the
project, even when the command is run from another working directory.

## Make cursors bigger or smaller

Resize an existing output theme in place, including every animation frame and
its click hotspot:

```bash
# Double the current size
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --scale 2 --overwrite

# Halve the current size
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --scale 0.5 --overwrite

# Set the nominal size to 64 pixels
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --size 64 --overwrite
```

Use `--scale` or `--size`, one at a time. Multipliers apply to the current
output; `--size` sets the largest nominal size in each cursor file and keeps
other image variants proportional. Non-square artwork keeps its proportions:
the VS person's 32×33 frames become 64×66 at size 64.

Resizing preserves animation timing and aliases. The default `bilinear` filter
smooths artwork; use `--filter nearest` for crisp pixel art. To keep the original
output, use `--output "output-large"` instead of `--overwrite`; the resized
theme will be written to `output-large/VS/`.

The same operation is available through `scripts/cursor_theme.py resize`.
After resizing, install the updated output with the `install` command below;
add `--overwrite` to replace an existing installation.

## Validate a generated theme

```bash
.venv/bin/python scripts/cursor_theme.py validate \
  "output/VS"
```

Validation checks complete Xcursor data, timing, dimensions, hotspots, alpha,
roles, aliases, metadata, and source accounting.

## Install for the current user

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/VS"
```

The installer validates before and after copying. It installs to the user-local
XDG icon directory and creates a safe `~/.icons/<theme-id>` compatibility link
so native Xcursor/XWayland lookup can find the theme immediately. Installation
does **not** activate the theme.

To activate the VS theme explicitly:

```bash
gsettings set org.gnome.desktop.interface cursor-theme \
  'VS'
```

Reopen applications that cache cursor settings. To restore the previously used
theme in this environment:

```bash
gsettings set org.gnome.desktop.interface cursor-theme \
  'virtual singer animated'
```

## Timing note

The Windows ANI sources use 5/60 second timing (`83.333... ms`). Xcursor stores
integer milliseconds, so generated themes use **83 ms**. The old manual
reference uses 80 ms; the generated 83 ms timing is intentional and matches
the source more closely.

## Test the project

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

For native Xcursor loading checks at requested sizes 24 and 32:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_xcursor_runtime.py' -v
```

Detailed command descriptions, troubleshooting, and Ubuntu visual acceptance
steps are available in [`scripts/README.md`](scripts/README.md),
[`scripts/docs/VERIFICATION.md`](scripts/docs/VERIFICATION.md), and
[`scripts/docs/UBUNTU-ACCEPTANCE.md`](scripts/docs/UBUNTU-ACCEPTANCE.md).
## Cursor asset locations

Code stays in this folder. All assets now live in `../cursors/windows` (Windows
`.ani`/`.cur` inputs and installer metadata) and `../cursors/local` (Xcursor themes
and reference assets). The CLI uses these locations by default. `wincur` and
`output` remain compatibility links, so the commands above still work.
Theme folder names and display-name rules are unchanged. Windows inputs can be
deleted after conversion without affecting the generated local themes.

