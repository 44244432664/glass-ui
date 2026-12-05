# Task 06: Windows Cursor Metadata Inspection

## Scope

Task 06 inspects source CUR/ANI metadata and implements the read-only `inspect`
command. It does not define Linux role aliases, convert cursor images, or write
theme output.

## Implemented files

- `src/cursor_metadata.py`
  - `inspect_windows_cursor(path)` inspects one `.cur` or `.ani` file.
  - `summarize_cursor_set(root)` discovers and inspects a source directory.
  - `CursorSetSummary` provides aggregate counts.
  - `CursorInspectionError` reports malformed, unsupported, or truncated data.
- `src/models.py`
  - Extends `CursorMetadata` with `playback_order` and `delays_ms`.
  - Adds `image_index` to `CursorFrame` for multi-size source frames.
- `cursor_theme.py`
  - Implements the read-only `inspect` CLI handler.
- `tests/test_cursor_metadata.py`
  - Covers synthetic and real CUR/ANI files plus CLI output.

## Metadata model

ANI files have two independent concepts:

- **Source frames** are physical embedded CUR resources in file order.
- **Playback steps** reference source-frame indexes through the ANI `seq `
  chunk and have delays from `rate` or the default `anih` rate.

`CursorMetadata.frames` stores image variants grouped by
`CursorFrame.sequence_index`, which is the physical source-frame index.
`image_index` distinguishes multiple image sizes in one source frame.
`playback_order` remains separate, so repeated and reordered frames are not
lost.

ANI timing uses 1/60-second jiffies:

```text
delay_ms = jiffies × 1000 / 60
```

Therefore, five jiffies are reported as approximately `83.33 ms` rather than
the older reference conversion's `80 ms`.

## Validation performed during inspection

- CUR signature, directory count, entry bounds, hotspots, and payload ranges.
- PNG signature/IHDR dimensions or known DIB header sizes.
- ANI RIFF size, chunk boundaries and padding.
- ANI header, physical frame count, playback-step count, sequence indexes, and
  rate count.
- Static multi-size cursors and non-square images such as 32×33.

The parser is implemented directly because `win2xcur` exposes expanded
playback frames but does not retain original physical frame indexes after
applying an ANI sequence.

## CLI usage

Inspect one set from `/home/luma/Downloads/cursor`:

```bash
.venv/bin/python scripts/cursor_theme.py inspect "wincur/VS"
```

For each cursor, output includes:

- Physical source-frame and playback-step counts.
- Every image dimension, hotspot, and nominal size.
- Playback source-frame order.
- Per-step delay in milliseconds.

The command reads source files only and returns exit code `1` for invalid or
missing input.

## Running tests

Run Task 06 tests:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_cursor_metadata.py' -v
```

Run all tests:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- Synthetic CUR fixtures test static and multi-size images with hotspots.
- Synthetic ANI fixtures test variable delays, repeated frames, and reordered
  playback independently of physical source order.
- Five jiffies are asserted as approximately 83.33 ms.
- Real `Normal.ani` is checked for 12 source frames and 12 playback steps.
- Real `Person.ani` is checked for preserved 32×33 dimensions.
- Truncated containers, invalid headers, and invalid sequence indexes fail.
- CLI tests assert frames, order, delays, dimensions, hotspots, and failure
  handling.
