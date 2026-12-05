# Task 09: Theme Directories and Conversion Reports

## Scope

Task 09 packages already-converted canonical cursor files into the metadata,
alias, and reporting structure expected by Linux cursor themes. It does not
convert source images, independently validate Xcursor binaries, publish staged
themes, or implement the `convert` CLI orchestration reserved for later tasks.

## Implemented files

- `src/theme.py`
  - `make_theme_id()` creates stable, path-safe IDs and detects collisions.
  - `write_index_theme()` creates `cursors/` and writes `index.theme`.
  - `create_aliases()` creates relative symlinks or an explicit copy fallback.
  - `write_conversion_report()` writes complete, deterministic JSON reports.
  - `ConversionReportEntry` represents one source input's outcome.
  - `ThemeError` reports unsafe names, collisions, invalid paths, and writes.
- `src/__init__.py`
  - Exports the Task 09 API.
- `tests/test_theme.py`
  - Tests IDs, metadata, aliases, copy mode, collisions, path containment, and
    report accounting.

## Theme layout

Calling `write_index_theme()` followed by `write_conversion_report()` produces:

```text
<theme-id>/
├── index.theme
├── conversion-report.json
└── cursors/
    ├── default
    ├── left_ptr -> default
    ├── arrow -> default
    └── ...
```

Canonical Xcursor files must already exist in `cursors/` before aliases and
successful report entries are written.

## Theme IDs and collision policy

`make_theme_id()` applies these rules:

1. Trim and reject empty, multiline, or NUL-containing display names.
2. Normalize with Unicode NFKD and create a lowercase ASCII slug.
3. Replace non-alphanumeric runs with one hyphen.
4. For names with no ASCII representation, use
   `cursor-theme-<12-character-hash>`.
5. Bound IDs to 80 characters, adding a stable hash when truncation is needed.
6. Reject a case-insensitive collision with any supplied `existing_ids`.

For example, `Café Theme` and `Cafe Theme` both normalize to `cafe-theme`; the
second call raises `ThemeError` when the first ID is supplied in
`existing_ids`. Path components such as `../` cannot survive normalization, so
a display name cannot escape its caller-selected output directory.

Pass existing output entries when allocating an ID:

```python
from pathlib import Path
from scripts.src.theme import make_theme_id

output_root = Path("output")
output_root.mkdir(exist_ok=True)
theme_id = make_theme_id(
    "Virtual Singer Animated",
    existing_ids=output_root.iterdir(),
)
theme_directory = output_root / theme_id
```

## `index.theme` policy

The generated UTF-8 file contains the freedesktop `[Icon Theme]` group with:

```ini
[Icon Theme]
Name=Virtual Singer Animated
Comment=Converted Windows cursor theme
Example=default
Inherits=Adwaita
```

`Name`, `Comment`, `Example`, and `Inherits` are sufficient for a cursor-only
theme whose cursor resources live in `cursors/`; a `Directories` list is not
needed for Xcursor lookup. `Adwaita` is the default fallback because it is the
complete cursor theme available on the target Ubuntu/GNOME environment. The
fallback remains configurable through `fallback_theme`.

Display names and comments retain Unicode. Values that could inject additional
INI lines are rejected. Existing `index.theme` files are refused unless
`overwrite=True` is explicit.

## Alias policy

`create_aliases()` preflights every name before writing:

- Alias and target names must be safe single filenames.
- Alias names are unique case-insensitively.
- Aliases cannot collide with canonical files or existing entries.
- Targets must be existing regular canonical files, not other symlinks.
- Default links contain only the target filename, such as
  `left_ptr -> default`, so they are relative and relocatable.

Symlinks are the default. If a destination intentionally does not support
symlinks, use explicit copy mode:

```python
create_aliases(cursors, alias_plan.aliases, use_symlinks=False)
```

Copy mode is explicit rather than silently hiding permission or filesystem
errors. If alias creation fails partway through, files created by that call are
removed.

## Conversion report schema

`conversion-report.json` uses `schema_version: 1` and contains:

- `theme`: ID, Unicode display name, comment, example, and inherited fallback.
- `source`: the absolute source-set root.
- `summary`: input, converted, failed, and custom-role counts.
- `inputs`: one entry for every declared source file.
- `diagnostics`: set-level structured diagnostics.

Each input entry contains:

- Relative source path.
- Windows role or `null` when unresolved.
- Whether the role uses a custom Linux name.
- `converted` or `failed` status.
- Canonical name, theme-relative output, and aliases.
- Source format, frame/step counts, playback order, delays, dimensions,
  hotspots, nominal sizes, and source image indexes when metadata is available.
- Structured diagnostics with severity, code, message, path, and hint.

The writer takes `source_files` separately from result `entries`. If a caller
omits an outcome, the report still includes that source as failed with
`MISSING_CONVERSION_RESULT`. Duplicate source results, undeclared inputs,
outputs outside `cursors/`, and canonical/alias name collisions are rejected.
This guarantees complete source accounting without silently merging results.

The report omits timestamps and sorts inputs by relative source path, making
repeated writes deterministic.

## Atomic writes and overwrite behavior

`index.theme` and `conversion-report.json` are written to synchronized
temporary files in the destination directory and then atomically linked or
replaced. Existing outputs are refused by default. Explicit `overwrite=True`
is required to replace them.

## Running tests

Run Task 09 tests from `/home/luma/Downloads/cursor`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_theme.py' -v
```

Run the complete suite with the project environment required by Task 08:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- Tests create `index.theme`, `cursors/`, and `conversion-report.json`.
- Unicode display names and comments are round-tripped through INI and JSON.
- Relative symlink targets are asserted using `os.readlink()`.
- Explicit copy fallback is asserted to produce regular byte-identical files.
- Normalized theme-ID, alias, canonical-name, and case-only collisions fail.
- Traversal-like display names cannot produce unsafe path components.
- Reports account for successful, custom, failed, and omitted-result inputs.
- Report tests assert source metadata, aliases, diagnostics, summary counts,
  output containment, deterministic serialization, and overwrite refusal.
