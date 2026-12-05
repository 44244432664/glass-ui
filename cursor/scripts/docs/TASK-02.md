# Task 02: Read-Only Dependency Diagnostics

## Scope

Task 02 implements environment diagnostics only. It does not create a virtual
environment, install Python packages, install native packages, discover cursor
sets, or perform conversions.

## Implemented files

- `src/dependencies.py`
  - `check_python_dependencies()` imports and reports `win2xcur`, `numpy`, and
    `Wand`, including distribution versions when available.
  - `check_native_dependencies()` locates and loads MagickWand and Xcursor
    shared libraries.
  - `collect_environment()` combines dependencies with interpreter, operating
    system, machine, session, desktop, and optional-tool information.
  - Reports optional `xcursorgen` and ImageMagick command-line tools without
    making them readiness requirements.
- `cursor_theme.py`
  - Implements the `doctor` command.
  - Keeps all later commands as explicit placeholders.
- `tests/test_dependencies.py`
  - Tests missing packages, failed imports, missing libraries, load failures,
    optional tools, doctor output/exit codes, current-system diagnostics, and
    read-only operation.

## Readiness policy

The environment is reported as ready only when all of these are available:

- Python packages: `win2xcur`, `numpy`, and `Wand`.
- Native libraries: MagickWand and Xcursor.

`xcursorgen` and the ImageMagick CLI are useful optional tools. Their absence
is displayed as `MISSING (optional)` and does not make the environment fail.

The command returns:

- `0` when all required dependencies are available.
- `1` when one or more required dependencies are missing or cannot load.
- `70` if diagnostics encounter an unexpected unhandled failure.

## Running diagnostics

From `/home/luma/Downloads/cursor`:

```bash
python3 scripts/cursor_theme.py doctor
```

The report includes:

- Python executable, version, and implementation.
- Operating system, machine, desktop, and session type.
- Required Python package import status and versions.
- Required native shared-library discovery and load status.
- Optional executable locations.
- Overall readiness and missing required dependency names.

This command is read-only. Local virtual-environment setup and Python package
installation are provided by `bootstrap.sh` as documented in `TASK-03.md`.

## Running the tests

Run all tests from the project root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

Run only Task 02 tests:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  discover -s scripts/tests -p 'test_dependencies.py' -v
```

The tests use Python's standard library. Most dependency outcomes are mocked;
one smoke test reads the actual computer environment without requiring it to
be fully ready.

## Passing criteria coverage

- Interpreter path and package versions are included in the report.
- MagickWand and Xcursor are both located and loaded, not merely named.
- Python package failures and native-library failures appear in separate
  report sections.
- Missing optional `xcursorgen` is verified not to block readiness.
- A subprocess test runs `doctor` in an empty temporary directory and verifies
  that no files are created there.
