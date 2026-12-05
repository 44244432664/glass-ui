# Windows Cursor to Ubuntu Xcursor Themes

This tool converts Windows `.ani` and `.cur` cursor sets into validated Linux
Xcursor themes. It preserves source playback order, timing, dimensions,
hotspots, transparency, and image-size variants; packages canonical cursor
files and aliases; and publishes output only after independent validation.

The workflow is designed for Ubuntu 24.04 with GNOME on Wayland, while the
generated Xcursor themes also support X11/XWayland applications.

## Safety guarantees

- Source and reference files are read-only.
- Conversion, resizing, and installation use same-filesystem staging.
- Failed output is never published as a completed theme.
- Existing destinations are refused unless `--overwrite` is explicit.
- Replacement failures restore the prior destination when rollback succeeds.
- Validation independently parses complete Xcursor binaries.
- Installation is user-local and never activates the theme.
- No command invokes `sudo` or modifies GNOME settings.
- Read-only commands never install dependencies.

## Project layout

```text
cursor/
├── .venv/                         # project-local Python environment
├── wincur/                        # Windows .ani/.cur source sets
│   ├── VS/
│   ├── Ichika Cursor animation/
│   └── ...
├── output/                        # ready-to-install Linux Xcursor themes
│   ├── VS/
│   ├── Ichika Cursor animation/
│   └── ...
├── virtual singer animated/       # older manual VS reference
└── scripts/
    ├── bootstrap.sh
    ├── cursor_theme.py
    ├── resize_cursors.py
    ├── cursor-map.json
    ├── requirements.txt
    ├── docs/
    ├── src/
    └── tests/
```

## Requirements

Tested Python dependencies are pinned in `requirements.txt`:

- `win2xcur==0.2.1`
- `Wand==0.6.13`
- `numpy==1.26.4`

ImageMagick/MagickWand and Xcursor runtime libraries are required. The optional
`xcursorgen` command is useful for debugging but is not used by the primary
converter. `doctor` reports missing Python and native dependencies without
changing the machine.

## Setup

From the project root:

```bash
bash scripts/bootstrap.sh --check
bash scripts/bootstrap.sh
.venv/bin/python scripts/cursor_theme.py doctor
```

`bootstrap.sh --check` is read-only. Running `bootstrap.sh` without `--check`
creates or reuses only the project `.venv`; it never installs into system
Python and never invokes `sudo`.

### Commands from a different working directory

Every command accepts absolute paths and the scripts resolve their own project
location. For example, from any different working directory:

```bash
PROJECT_ROOT="/home/luma/Downloads/tweaks/cursor"
bash "$PROJECT_ROOT/scripts/bootstrap.sh" --check
"$PROJECT_ROOT/.venv/bin/python" \
  "$PROJECT_ROOT/scripts/cursor_theme.py" doctor
```

Use the same absolute script path for the remaining examples when not running
from the project root. The default `wincur/` input and `output/` destination
always refer to the project folders; explicit relative paths refer to the
current working directory.

## Inspect a source set

Inspection is read-only and prints physical source frames, playback order,
delays, dimensions, and hotspots:

```bash
.venv/bin/python scripts/cursor_theme.py inspect "wincur/VS"
```

The VS set contains 17 ANI cursors: 15 standard Windows roles plus the custom
`pin` and `person` roles.

## Convert one set

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Hatsune Miku Colorful Stage" \
  --output "output"
```

The result is staged, packaged, independently validated, and atomically
published as `output/VS/`. The output folder always uses the exact source
folder name, including spaces, capitalization, and Unicode. `--name` is optional
and only changes the human-readable name in the theme metadata:

```text
VS/
├── index.theme
├── conversion-report.json
└── cursors/
    ├── default
    ├── left_ptr -> default
    ├── wait
    ├── person
    └── ...
```

The default refuses an existing destination. Deliberate replacement requires:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Hatsune Miku Colorful Stage" \
  --output "output" \
  --overwrite
```

## Convert all five sets

```bash
.venv/bin/python scripts/cursor_theme.py batch
```

This defaults to the project's `wincur/` and `output/` folders. To choose paths
explicitly:

```bash
.venv/bin/python scripts/cursor_theme.py batch \
  --input "wincur" \
  --output "output"
```

A successful batch reports five published sets and 85 accounted source
cursors. Each set has an isolated staging, validation, and publication
boundary. One damaged set is reported as failed without blocking later sets.
Display names from `install.inf` do not affect folder names. Duplicate source
folder names (including case-insensitive collisions in nested collections)
are reported before conversion; give those source folders unique names.

The shipped sets produce:

```text
output/
├── ani file-animation-MMJ/
├── ani file-animation-N25/
├── Ichika Cursor animation/
├── Kanade Cursor animation/
└── VS/
```

As with single conversion, repeated execution refuses existing destinations
unless `--overwrite` is supplied.

## Resize generated cursors

`resize_cursors.py` operates directly on a generated Linux theme, so its
Windows source files do not need to be available. All animation frames,
nominal sizes, artwork dimensions, and click hotspots are resized together.
Animation order and millisecond delays stay intact.

Make the current VS output twice as large, or half as large:

```bash
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --scale 2 --overwrite

.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --scale 0.5 --overwrite
```

Alternatively, choose a nominal pixel size:

```bash
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --size 48 --overwrite
```

`--size` sets the largest existing nominal size in **each cursor file** to the
requested value; other variants scale proportionally. It preserves aspect
ratios with integer pixel rounding. For example, the VS person's 32×33 artwork
becomes 48×50 at nominal size 48. Hotspots scale to the actual rounded artwork
dimensions and remain inside their frames.

Choose exactly one of `--scale` or `--size`. A scale applies to the current
output, so running `--scale 2` twice makes it four times as large. Repeating
`--size 48` keeps the same dimensions. Enlarging previously reduced artwork
does not recover lost detail; regenerate from `wincur/` for an original copy.

To create a separate copy with the same theme folder name:

```bash
.venv/bin/python scripts/resize_cursors.py \
  --input "output/VS" --size 64 --output "output-large"
```

This writes `output-large/VS/`. The default destination is the project's
`output/` folder. Existing themes, including the input theme, require
`--overwrite`. Replacement happens only after the staged result passes
independent validation. Windows source folders are protected from replacement.

Filtering choices:

- `--filter bilinear` (default): interpolate artwork smoothly while preserving
  transparency.
- `--filter nearest`: keep pixel-art edges crisp.

Frames are limited to 4096 pixels per dimension. If shrinking would merge two
distinct image-size variants, the command reports an error and leaves the
existing theme intact; choose a larger target size.

The equivalent main command is:

```bash
.venv/bin/python scripts/cursor_theme.py resize \
  --input "output/VS" --size 64 --overwrite
```

`conversion-report.json` retains the original source metadata and appends a
resize history for each cursor. Validation checks the declared transformations,
and resized themes work with the regular `validate` and `install` commands.
To update an already installed copy:

```bash
.venv/bin/python scripts/cursor_theme.py install "output/VS" --overwrite
```

Reopen applications that cache cursors after updating their installed theme.

## Validate output independently

```bash
.venv/bin/python scripts/cursor_theme.py validate \
  "output/VS"
```

Validation checks:

- Full Xcursor headers, TOCs, image records, byte ranges, and alpha format.
- Playback steps, dimensions, hotspots, nominal sizes, and delays.
- Required roles and any declared custom roles.
- Relative aliases, broken links, cycles, and escaping links.
- `index.theme`, conversion-report schema, and complete source accounting.

An `Xcur` signature alone is not accepted as a valid cursor.

## Install without activation

Install a validated theme into `$XDG_DATA_HOME/icons` or, by default,
`~/.local/share/icons`:

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/VS"
```

Use a custom user-local icon root when needed:

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/VS" \
  --destination "$HOME/.icons"
```

Installation validates both the source and copied staging theme, preserves
relative aliases, and refuses an existing installation unless `--overwrite`
is explicit. It does **not** select or activate the theme.

Default installation also creates `~/.icons/<theme-id>` as a compatibility
symlink to the XDG installation. Ubuntu's system libXcursor can search
`~/.icons` without searching `~/.local/share/icons`; the link makes the theme
immediately discoverable by X11/XWayland applications without changing
`XCURSOR_PATH`. Existing unrelated entries are never replaced. A custom
`--destination` must itself be on the application's theme lookup path.

For opt-in visual testing and restoration, follow
[`docs/UBUNTU-ACCEPTANCE.md`](docs/UBUNTU-ACCEPTANCE.md).

## Source timing versus the old VS reference

The Windows ANI sources encode each playback step as 5/60 second:

```text
5 ÷ 60 × 1000 = 83.333... ms
```

Xcursor stores integer milliseconds, so the generated themes use **83 ms**.
The older `virtual singer animated` reference was manually generated with
**80 ms** delays. Matching 80 ms would speed every frame relative to the
source, so the new 83 ms value is intentional source preservation, not a
regression.

Fresh VS/reference comparison also found:

| Property | Windows source / new output | Old reference | Classification |
|---|---|---|---|
| Standard animation delay | 83.333... ms / 83 ms | 80 ms | Intentional correction |
| Busy playback steps | 12 | 24 | New output follows ANI playback |
| Hotspots | Exact CUR/ANI values | Mostly `(4, 0)` | New output preserves click alignment |
| Custom roles | `pin` and `person` included | Missing | New source coverage |
| Person dimensions | 32×33 | Missing | Non-square frame preserved |
| Packaging | 17 canonical files, 90 relative aliases, metadata/report | 104 regular Xcursor files | Valid installable theme structure |

The old and new alias policies overlap on 78 names. The new mapping adds
current X11 hash aliases, directional aliases, and custom roles; it does not
reproduce every old convenience alias. Alias-policy differences are not pixel
or source-preservation defects.

A difference in an unresized conversion is a defect when generated metadata differs from the Windows
source beyond Xcursor's sub-millisecond rounding, a required role or alias is
missing, an alias is unsafe, or independent validation fails. A difference
from the old reference that matches source timing, hotspots, dimensions, or
playback is intentional.

## Run tests

Focused complete-workflow tests:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_workflow.py' -v
```

All automated tests:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

The workflow suite runs setup checks, inspection, single conversion,
validation, temporary user-local installation, and all-five-set batch
conversion from an unrelated working directory. It also hashes source and
reference files before and after execution.

System Xcursor loading tests (including theme-name discovery, every alias,
pixel-by-pixel frame signatures, and requested sizes 24/32):

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_xcursor_runtime.py' -v
```

Native loader tests use temporary homes and do not activate a theme.
Requested size 24 may select the available source-sized 32-pixel images;
default conversion does not rescale or crop source artwork. Resizing tests also
check native loading of 64-pixel animated output, transparency, frame timing,
proportional variants, and rollback when a resizing operation fails.

## Ready-to-use themes and verification

The generated folders under `output/` contain complete Linux themes. Install
a folder with the `install` command above to make it available to the desktop.
The theme ID used for installation and activation equals the source folder
name. Current conversion and native loading checks are recorded in
[`docs/VERIFICATION.md`](docs/VERIFICATION.md) and
[`../output/verification-report.json`](../output/verification-report.json).

Choose a theme using GNOME Tweaks, or deliberately activate the VS theme with:

```bash
gsettings set org.gnome.desktop.interface cursor-theme 'VS'
```

This command is optional and changes your active theme. The verification work
did not execute it. Existing applications may need to be reopened to pick up
the selection.

## Troubleshooting

### `doctor` reports missing `win2xcur`, Wand, or NumPy

Run `bash scripts/bootstrap.sh`. If installation is offline, provide a local
wheel source through standard pip environment variables. The bootstrap script
will not modify system Python.

### MagickWand or ImageMagick is missing

`doctor` distinguishes Python packages from native libraries. Install native
Ubuntu packages only after reviewing the printed guidance; the tool never runs
`apt` or `sudo` itself.

### `DESTINATION_EXISTS` or `INSTALL_DESTINATION_EXISTS`

This is the safe default. Choose a different source folder name/output directory, or
inspect the existing theme and rerun with `--overwrite` only when replacement
is intentional.

### Missing or ambiguous roles

Prefer a valid `install.inf`. Without one, filenames must match the configured
role stems in `cursor-map.json`. Ambiguous files and unaccounted sources are
errors rather than silently guessed mappings.

### Validation reports hotspot, timing, or dimension mismatches

Do not install the theme. Inspect the source set, conversion report, and named
canonical cursor. Regenerate from unchanged sources; do not edit Xcursor files
inside a published theme.

### The installed theme is not visible immediately

Installation does not activate a theme. Confirm the theme is under the user
icon root and passes `validate`. Applications may need to be restarted after
an explicitly approved desktop-theme change. Native Wayland and XWayland
applications can cache cursor settings independently.

### Permission errors

Use a user-owned output and icon directory. Do not use `sudo`. Failed staging
is cleaned where possible, and an existing destination is retained or restored
by rollback.

## Further documentation

- `docs/UBUNTU-ACCEPTANCE.md`: explicit, reversible visual acceptance checklist.
- `docs/TASK-01.md` through `docs/TASK-14.md`: implementation contracts and
  focused test instructions for each task.
- `PLAN/PLAN.md`: original workflow plan and preservation requirements.
