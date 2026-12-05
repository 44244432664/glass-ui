# Plan: Convert Windows Animated Cursors for Ubuntu/Linux

## Objective

Create a safe, reproducible workflow that converts Windows `.ani`/`.cur`
cursor sets into Linux Xcursor themes, preserving animation, timing, hotspots,
transparency, and Linux cursor aliases.

## 1. Inspect the input and reference files

- Inspect `/home/luma/Downloads/cursor`, especially:
  - `virtual singer animated/` for the desired output and naming reference.
  - `wincur/` for the original Windows sets and `install.inf` mappings.
  - `N25 animated/` for extracted image references.
  - `scripts/` for generated tooling.
- Detect all cursor sets recursively.
- Parse each `install.inf` as data only.
- Record frame count, frame order, delay, dimensions, transparency, and
  hotspots.
- Ignore `.DS_Store`, `._*`, and previous generated output.
- Preserve all existing source and reference files; do not overwrite them by
  default.

## 2. Check the Ubuntu environment and dependencies

The inspected system is Ubuntu 24.04, Python 3.12, GNOME on Wayland. Xcursor
is the correct primary output format for both X11 and Ubuntu GNOME cursor use.

Use `win2xcur==0.2.1` as the primary converter because it supports Windows
`.ani`/`.cur` input, Xcursor output, animation delays, and hotspots.

Required Python packages:

- `win2xcur==0.2.1`
- `numpy`
- `Wand`

Required native/runtime components:

- ImageMagick and MagickWand.
- Xcursor runtime support.
- `xcursorgen` as an optional fallback/debugging tool.

Use a local `.venv`. Do not use `sudo pip` or modify the system Python
environment. Native system package installation must be explicit and opt-in.

## 3. Create scripts

Create:

```text
scripts/
├── PLAN/PLAN.md
├── bootstrap.sh
├── requirements.txt
├── cursor_theme.py
├── cursor-map.json
├── README.md
└── tests/test_cursor_theme.py
```

### `bootstrap.sh`

- Resolve the project root independently of the current directory.
- Create or reuse `/home/luma/Downloads/cursor/.venv`.
- Check imports using the virtual-environment interpreter.
- Install missing Python packages into the virtual environment.
- Check native tools/libraries separately.
- Support read-only `--check` diagnostics.
- Print Ubuntu installation guidance when native packages are missing.

### `cursor_theme.py`

Provide these subcommands:

- `doctor`: report Python, packages, native libraries, and Xcursor tools.
- `inspect`: summarize source files and cursor metadata.
- `convert`: convert one Windows cursor folder.
- `batch`: convert all detected folders under a parent directory.
- `validate`: verify generated Xcursor files, aliases, metadata, and reports.
- `install`: optionally install a validated theme to the user’s icon folder.

Implementation requirements:

- Support paths with spaces and non-ASCII characters.
- Discover `.ani` and `.cur` case-insensitively.
- Prefer `install.inf`; provide filename-based fallback mapping.
- Preserve source frame order, timing, hotspots, alpha, and dimensions.
- Use staging directories and publish only after validation.
- Refuse accidental overwrite unless explicitly requested.
- Produce clear warnings for missing or unknown roles.
- Return nonzero status on conversion or validation failures.
- Write a machine-readable `conversion-report.json`.

### `requirements.txt`

Pin or constrain the tested `win2xcur` release and document the native
ImageMagick/MagickWand requirement.

## 4. Define Windows-to-Linux mappings

Store mappings in `scripts/cursor-map.json`.

| Windows role | Linux cursor names |
|---|---|
| `Normal` | `default`, `left_ptr`, `arrow` |
| `Help` | `help`, `left_ptr_help`, `question_arrow` |
| `Working` | `progress`, `left_ptr_watch` |
| `Busy` | `wait`, `watch` |
| `Precision` | `crosshair`, `cross`, `tcross` |
| `Text` | `text`, `xterm`, `ibeam` |
| `Handwriting` | `pencil`, `draft` |
| `Unavailable` | `not-allowed`, `forbidden`, `no-drop` |
| `Vertical` | `ns-resize`, `n-resize`, `s-resize`, `row-resize` |
| `Horizontal` | `ew-resize`, `e-resize`, `w-resize`, `col-resize` |
| `Diagonal1` | `nwse-resize`, `nw-resize`, `se-resize` |
| `Diagonal2` | `nesw-resize`, `ne-resize`, `sw-resize` |
| `Move` | `move`, `fleur`, `all-scroll` |
| `Alternate` | `up-arrow`, `sb_up_arrow` |
| `Link` | `pointer`, `hand2`, `pointing_hand` |
| `Pin`, `Person` | documented custom names or explicit fallbacks |

Include relevant legacy X11 names and hash aliases. Create one canonical binary
per role and relative symlinks for aliases where appropriate. Never silently
assign unrelated roles; report all fallbacks.

## 5. Convert each theme

For each input folder:

1. Discover `.ani`/`.cur` files.
2. Parse `install.inf` if available.
3. Map Windows roles to canonical Linux names.
4. Convert with `win2xcur` or its Python API.
5. Preserve source animation, delays, hotspots, alpha, and dimensions.
6. Write canonical Xcursor files.
7. Create aliases.
8. Write `index.theme` and `conversion-report.json`.
9. Validate the staged output.
10. Publish only after successful validation.

The Windows sources specify 5/60-second timing, approximately 83.33 ms. Keep
that timing by default rather than copying the older reference’s 80 ms delay.
Provide an explicit compatibility option if matching the old output is needed.

## 6. Use this output structure

```text
output/
└── virtual-singer-animated/
    ├── index.theme
    ├── conversion-report.json
    └── cursors/
        ├── default
        ├── left_ptr -> default
        ├── arrow -> default
        ├── pointer
        └── ...
```

`index.theme` should contain a stable name, human-readable comment, example
cursor, and fallback theme.

Install only to a user-local path by default:

```text
~/.local/share/icons/<theme-id>/
```

Do not activate the theme automatically. Document GNOME activation separately.

## 7. Test and validate

Add tests for:

- INF parsing and filename fallback mapping.
- Case-insensitive discovery.
- Paths with spaces and non-ASCII characters.
- Alias creation and broken-link detection.
- Theme metadata and conversion reports.
- Safe overwrite behavior.
- Timing and hotspot reporting.
- Ignoring `.DS_Store` and `._*` files.

First convert `wincur/VS` and compare it with the existing virtual-singer
reference. Then process all five Windows sets.

Verify that:

- All 85 source `.ani` files are accounted for.
- Generated Xcursor files have valid headers and expected frame counts.
- Delays match source metadata within Xcursor millisecond precision.
- Hotspots remain correct and within image bounds.
- Non-square frames are not silently cropped or resized.
- Aliases resolve without broken links or cycles.
- Linux names and `index.theme` are present.
- Unknown roles produce warnings.
- Repeated runs are safe and deterministic.
- Existing source/reference files are unchanged.

Perform a manual Ubuntu check for animation, transparency, click alignment,
text selection, links, busy states, and cursor-size behavior.

## 8. Document usage

Document commands such as:

```bash
bash scripts/bootstrap.sh --check
bash scripts/bootstrap.sh

.venv/bin/python scripts/cursor_theme.py inspect "wincur/VS"

.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Virtual Singer Animated" \
  --output output

.venv/bin/python scripts/cursor_theme.py batch \
  --input wincur \
  --output output

.venv/bin/python scripts/cursor_theme.py validate \
  "output/virtual-singer-animated"
```

## Completion criteria

- Dependencies can be checked and installed into `.venv`.
- A single folder and all detected folders can be converted.
- Generated themes contain valid animated Xcursor files and aliases.
- Timing and hotspots are preserved by default.
- Output is validated and accompanied by a report.
- Installation is optional and non-destructive.
- Tests pass and the themes are manually verified on Ubuntu.
