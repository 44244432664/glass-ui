# Task 03: Local Virtual-Environment Bootstrap

## Scope

Task 03 creates or verifies the project-local Python environment and installs
the pinned Python conversion dependencies. It does not install Ubuntu packages,
discover cursor sets, or convert cursors.

## Implemented files

- `bootstrap.sh`
  - Resolves paths relative to its own location.
  - Creates or reuses `<project>/.venv`.
  - Provides read-only `--check` mode.
  - Verifies exact versions/imports before installing, allowing repeated runs
    to skip pip entirely when requirements are already satisfied.
  - Runs pip only through `.venv/bin/python`.
  - Provides actionable errors for absent venv support, missing pip, network or
    package-index failures, and failed post-install verification.
- `requirements.txt`
  - Pins the tested Python dependency set.
- `src/bootstrap.py`
  - Parses exact pins and verifies installed distribution versions and imports
    using only the standard library.
- `tests/test_bootstrap.py`
  - Covers absent/existing environments, read-only checks, repeated runs,
    failed pip/offline behavior, missing pip/venv support, paths with spaces,
    and an actual offline pip installation into a temporary venv.

## Tested dependency pins

```text
win2xcur==0.2.1
Wand==0.6.13
numpy==1.26.4
```

These versions support Python 3.12 and the selected converter. MagickWand and
Xcursor are native dependencies and remain the responsibility of the read-only
`doctor` diagnostics; this bootstrap does not use `apt` or `sudo`.

## Usage

From any working directory:

```bash
bash /home/luma/Downloads/cursor/scripts/bootstrap.sh
```

The resulting interpreter is:

```text
/home/luma/Downloads/cursor/.venv/bin/python
```

Verify the existing environment without modifying it:

```bash
bash /home/luma/Downloads/cursor/scripts/bootstrap.sh --check
```

Run full Python and native diagnostics with the same interpreter:

```bash
/home/luma/Downloads/cursor/.venv/bin/python \
  /home/luma/Downloads/cursor/scripts/cursor_theme.py doctor
```

Do not use `sudo pip`, `pip --break-system-packages`, or the system interpreter
to install these requirements.

## Controlled overrides

The script supports these environment variables for isolated testing or
advanced use:

- `CURSOR_VENV_DIR`: alternate local virtual-environment path.
- `CURSOR_REQUIREMENTS_FILE`: alternate exact-pins requirements file.
- `CURSOR_PYTHON`: base interpreter used only when creating a new environment.

Paths are quoted throughout, including paths containing spaces.

## Running tests

Run all tests from `/home/luma/Downloads/cursor`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

Run only Task 03 tests:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_bootstrap.py' -v
```

The real-installation smoke test builds a tiny local wheel and installs it into
a temporary virtual environment with `PIP_NO_INDEX=1`. It does not depend on
network access or alter the project `.venv`.

## Passing criteria coverage

- A real test creates a new venv and performs an offline pip installation.
- Existing environments are reused.
- Two successful repeated runs skip `pip install` when exact pins and imports
  are already satisfied.
- `--check` fails without creating an absent environment.
- Pip/index and venv-support failures have actionable messages.
- The smoke-test directory, requirements filename, wheelhouse, and venv all
  contain spaces.
- No code path invokes `sudo`, `apt`, or system-level pip installation.
