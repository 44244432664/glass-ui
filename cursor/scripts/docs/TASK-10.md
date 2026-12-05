# Task 10: Independent Theme Validation

## Scope

Task 10 independently validates generated cursor themes before publication or
installation. It reads files only. It does not convert cursors, repair themes,
publish staging directories, install themes, or change desktop settings.

## Implemented files

- `src/validation.py`
  - `inspect_xcursor()` parses and bounds-checks complete Xcursor binaries.
  - `validate_aliases()` detects broken, cyclic, escaping, and incorrect
    aliases, including explicit copy aliases.
  - `compare_cursor_metadata()` compares source behavior with expanded Xcursor
    playback.
  - `validate_theme()` validates theme metadata, reports, roles, cursor files,
    aliases, and source preservation.
  - `ThemeValidationResult` contains immutable diagnostics and inspected
    canonical cursors.
  - `XcursorInspectionError` reports malformed standalone Xcursor files.
- `cursor_theme.py`
  - Implements the read-only `validate` handler and success/failure exit codes.
- `src/__init__.py`
  - Exports the Task 10 API and required/optional role policies.
- `tests/test_validation.py`
  - Tests complete themes and every planned corruption class.

## Independent Xcursor inspection

`inspect_xcursor()` uses only Python's standard library. It does not call
`win2xcur`, Wand, ImageMagick, `xcursorgen`, or the Task 08 conversion code.

For every file it validates:

- The complete 16-byte file header, `Xcur` magic, and version `0x00010000`.
- Header size and the complete table of contents.
- At least one image record; a four-byte `Xcur` prefix is not valid.
- Image chunk type, subtype, version, and TOC/header agreement.
- Unique chunk positions outside the file header and TOC.
- Positive nominal sizes and dimensions no larger than `0x7fff`.
- Hotspots strictly inside image bounds.
- Exact `width × height × 4` pixel ranges.
- Premultiplied BGRA channels (`B`, `G`, and `R` cannot exceed alpha).
- No overlapping chunks, unreferenced gaps, trailing bytes, or truncated data.
- Equal playback-step counts and per-step delays across image sizes.

The generated workflow emits image-only Xcursor files, so unsupported chunk
types are rejected rather than ignored. Successful inspection returns
`CursorMetadata` with image variants grouped into playback steps.

## Metadata comparison

`compare_cursor_metadata()` expands the Windows source's `playback_order` and
compares each generated playback step against the referenced physical source
frame. It checks:

- Playback-step count.
- Number of image-size variants per step.
- Width and height independently.
- Hotspots.
- Nominal sizes.
- Delays.

The default delay tolerance is strictly less than `1 ms`, matching Xcursor's
integer-millisecond precision. Thus a five-jiffy source delay of
`83.333... ms` correctly matches a generated delay of `83 ms`, while a
one-millisecond-or-greater difference fails.

Diagnostics use specific codes such as `DIMENSION_MISMATCH`,
`HOTSPOT_MISMATCH`, `DELAY_MISMATCH`, and `STEP_COUNT_MISMATCH`.

## Required and optional roles

The default policy is exported as `REQUIRED_ROLES` and `OPTIONAL_ROLES`:

- Required: the 15 standard mapped Windows roles from `normal` through `link`.
- Optional: custom `pin` and `person` roles.

The two custom roles may be absent when validating a general Linux theme. If
they are declared as converted in the report, they are validated exactly like
all other roles. Any input explicitly reported as failed makes the theme
invalid, including a failed custom role.

Required roles must have a report entry, a canonical file with the configured
name, a structurally valid Xcursor, matching source metadata, and the complete
configured alias set. Invalid canonical files count as missing required roles.

## Alias validation

All symlinks in `cursors/` are traversed lexically without relying on
`Path.resolve()`, allowing cycles to be diagnosed safely. Validation detects:

- Broken targets.
- Self-cycles and multi-link cycles.
- Absolute targets.
- Relative targets escaping `cursors/`.
- Targets that are not files.
- Case-insensitive filename collisions.
- Links resolving to a different canonical cursor than the report declares.
- Missing required aliases.
- Copy aliases whose bytes differ from their canonical file.

Relative links such as `left_ptr -> default` and byte-identical explicit copy
fallbacks are both accepted.

## Theme and report validation

`validate_theme()` checks all three required theme components:

```text
<theme>/
├── index.theme
├── conversion-report.json
└── cursors/
```

It validates:

- UTF-8 `index.theme`, `[Icon Theme]`, and nonempty `Name`, `Comment`,
  `Example`, and `Inherits` values.
- Conversion report schema version, safe theme ID, absolute source-root field,
  input records, roles, names, aliases, and source metadata.
- Agreement between report metadata and `index.theme`.
- Unique source accounting and exact summary counts.
- No failed inputs or error diagnostics in the conversion report.
- Safe relative source paths and theme-relative canonical output paths.
- Mapping-policy canonical names, aliases, and custom-role flags.
- Every reported canonical file and alias.
- No unreported entries in `cursors/`.
- The `Example` cursor named by `index.theme`.

Validation never requires the original source files to remain available; all
preservation checks use source metadata embedded in the report. This keeps
validation useful after safely relocating a generated theme.

## CLI usage and exit codes

Validate a generated theme from `/home/luma/Downloads/cursor`:

```bash
.venv/bin/python scripts/cursor_theme.py validate \
  "output/virtual-singer-animated"
```

The command is read-only and prints every structured diagnostic.

| Result | Exit code |
|---|---:|
| Theme passes all checks | `0` |
| Expected validation failure | `1` |
| Invalid CLI arguments | `2` |
| Interrupted | `130` |
| Unexpected internal failure | `70` |

Example failure output includes the diagnostic code and path:

```text
error: INVALID_XCURSOR: canonical cursor 'default' is invalid: truncated Xcursor pixel data [...] 
Theme validation failed: ...
```

## Running tests

Run Task 10 tests:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_validation.py' -v
```

Run the complete suite with the project environment required by Task 08:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- A generated theme containing all 15 standard roles and all mapped aliases is
  independently validated as good.
- Signature-only, wrong-version, malformed-hotspot, unpremultiplied-alpha,
  truncated-pixel, and trailing-data Xcursor files are rejected.
- Tests remove required canonical files and assert required-role failures.
- Dimensions, hotspots, and timing are altered independently and compared with
  report source metadata.
- Broken links, cycles, escaping links, wrong copied aliases, and report
  accounting mismatches produce specific actionable diagnostics.
- CLI tests assert exit code `0` for a valid theme and `1` for invalid output.
