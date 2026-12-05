# Task 08: Single-File CUR/ANI Conversion

## Scope

Task 08 converts individual Windows `.cur` and `.ani` files into Xcursor
binaries and provides a helper for converting resolved role files. It does not
assemble theme directories, create aliases, write reports, validate complete
themes, or implement the `convert` CLI orchestration reserved for later tasks.

## Implemented files

- `src/converter.py`
  - `convert_cursor()` converts one CUR/ANI file and atomically publishes one
    Xcursor file.
  - `convert_role_files()` converts a role-to-source mapping using safe,
    deterministic output names.
  - `CursorConversionError` reports inspection, dependency, decoding,
    encoding, and destination failures with source/output context.
- `src/__init__.py`
  - Exports the Task 08 conversion API.
- `tests/test_converter.py`
  - Tests static, animated, non-square, multi-size, reordered, alpha, timing,
    corruption, destination failure, role naming, and real-source conversion.

## Conversion behavior

The converter requires the tested backend `win2xcur==0.2.1`, loaded lazily so
importing the project remains side-effect free and does not require conversion
dependencies until conversion is requested.

The default conversion path performs no scaling, shadow generation, frame
insertion, or timing override. It preserves:

- Every CUR image-size variant and its nominal size.
- Width and height independently, including 32×33 images.
- Hotspots.
- ANI playback order, including repeated and reordered source frames.
- Per-step ANI delays.
- Source color and alpha data in Xcursor's required premultiplied BGRA pixel
  representation.

`win2xcur==0.2.1` normally retains only the first image-size variant in each
embedded ANI CUR resource. Task 08 avoids that loss by using the validated Task
06 ANI metadata to reconstruct playback while still using the pinned
`win2xcur` CUR decoder and Xcursor writer.

Xcursor stores delays as whole milliseconds. The pinned writer converts a
five-jiffy delay (`83.333... ms`) to `83 ms`, a difference of approximately
`0.333 ms`, which meets the requirement of less than one millisecond per step.

## Destination safety

- The destination parent must already exist; theme directory creation belongs
  to Task 09.
- Source and destination cannot be the same path.
- Existing files and symlinks are refused by default.
- Replacement requires explicit `overwrite=True`.
- Output is first written and synced in a converter-owned temporary file, then
  moved into place. Failed writes remove that temporary file.
- Role output names must be safe single filenames and unique
  case-insensitively.

## Python API examples

Run with the project virtual environment from
`/home/luma/Downloads/cursor`:

```python
from pathlib import Path
from scripts.src.converter import convert_cursor

output = Path("output")
output.mkdir(exist_ok=True)
convert_cursor("wincur/VS/Normal.ani", output / "default")
```

Convert resolved roles to canonical names:

```python
from scripts.src.converter import convert_role_files
from scripts.src.models import CursorRole

convert_role_files(
    {
        CursorRole.NORMAL: "wincur/VS/Normal.ani",
        CursorRole.LINK: "wincur/VS/Link.ani",
    },
    "output",
    output_names={
        CursorRole.NORMAL: "default",
        CursorRole.LINK: "pointer",
    },
)
```

`convert_role_files()` returns an immutable role-to-output-path mapping in
`CursorRole` order. It stops and raises `CursorConversionError` if a source
cannot be converted. Later staging/orchestration tasks are responsible for
whole-theme rollback and reporting.

## Running tests

Task 08 conversion tests require the project virtual environment because the
system Python intentionally does not contain the conversion dependencies:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_converter.py' -v
```

Run the complete suite with the same interpreter:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

When run with an interpreter lacking `win2xcur==0.2.1`, Task 08's
backend-dependent tests are skipped; use the commands above for full coverage.

## Passing criteria coverage

- Synthetic static CUR and animated ANI fixtures produce parsed Xcursor image
  records with matching dimensions, hotspots, nominal sizes, and playback.
- A multi-size ANI fixture verifies every image variant survives repeated and
  reordered playback.
- Variable and default delays are compared directly with Xcursor's integer
  millisecond records; five jiffies differ by less than one millisecond.
- Semi-transparent pixels are compared byte-for-byte after the required BGRA
  alpha premultiplication.
- A real `VS/Person.ani` conversion verifies all twelve 32×33 frames.
- Corrupt input does not publish output and produces a contextual error.
- Simulated permission failure verifies unwritable destinations and temporary
  file cleanup.
- Existing destinations, unsafe role names, and case-insensitive name
  collisions are rejected.
