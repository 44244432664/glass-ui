# Task 01: CLI and Shared Data Structures

## Scope

Task 01 establishes interfaces only. It does not inspect dependencies, discover
cursor files, parse INF files, convert cursors, validate themes, or install
themes. Those behaviors remain assigned to later tasks.

## Implemented files

- `cursor_theme.py`
  - Defines `build_parser()` and `main()`.
  - Exposes `doctor`, `inspect`, `convert`, `batch`, `validate`, and `install`.
  - Defines command arguments based on the project plan.
  - Uses consistent exit codes and error formatting.
  - Returns a clear “not implemented yet” result for behavior reserved for
    later tasks.
- `src/models.py`
  - Defines immutable shared contracts for cursor roles, frame metadata,
    cursor metadata, cursor sets, diagnostics, and conversion results.
  - Defines shared process exit codes.
- `src/__init__.py`
  - Exports the public shared contracts.
- `tests/test_cursor_theme.py`
  - Tests CLI help, argument errors, placeholder behavior, import side effects,
    and shared-model validation.

## Exit-code contract

| Code | Name | Meaning |
|---:|---|---|
| 0 | `SUCCESS` | Command completed successfully |
| 1 | `FAILURE` | Expected operation failure |
| 2 | `USAGE_ERROR` | Invalid command-line usage (`argparse`) |
| 3 | `NOT_IMPLEMENTED` | Reserved command has no handler yet |
| 70 | `INTERNAL_ERROR` | Unexpected application failure |
| 130 | `INTERRUPTED` | Interrupted by the user |

## CLI examples

Show all commands:

```bash
python3 scripts/cursor_theme.py --help
```

Show help for one command:

```bash
python3 scripts/cursor_theme.py convert --help
```

Commands that are still reserved for later tasks return exit code 3 without
modifying files. For example:

```bash
python3 scripts/cursor_theme.py inspect example
```

## Running the tests

From the project root, `/home/luma/Downloads/cursor`:

```bash
python3 -m unittest discover -s scripts/tests -p 'test_*.py' -v
```

Or from the `scripts` directory:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The tests use only Python's standard library and do not require the future
conversion dependencies.

## Passing criteria coverage

- Every planned subcommand is asserted in top-level help.
- Every subcommand is required to provide its own help successfully.
- Missing and invalid arguments are asserted to return exit code 2.
- Imports are run in a clean temporary directory with bytecode generation
  disabled; the directory must remain empty.
- Shared models are tested for valid construction, immutable role mappings,
  and hotspot-bound validation.
