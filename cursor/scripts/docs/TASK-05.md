# Task 05: Safe Windows INF Parsing

## Scope

Task 05 reads Windows cursor-theme INF files as data and recovers normalized
cursor-role assignments. It does not execute installer directives, inspect
cursor binary metadata, define Linux aliases, or convert files.

## Implemented files

- `src/inf_parser.py`
  - `read_inf_text()` performs strict encoding detection/decoding.
  - `resolve_inf_variables()` expands case-insensitive `%variable%` values and
    detects missing values and cycles.
  - `resolve_source_path()` safely resolves Windows paths inside the source
    folder.
  - `parse_inf()` reads sections, registry updates, strings, theme names, and
    normalized `CursorRole` assignments.
- `src/__init__.py`
  - Exports the parser API, parsed result, and actionable exception classes.
- `tests/test_inf_parser.py`
  - Tests real themes, encoding fixtures, malformed input, variable handling,
    duplicate roles, path safety, and data-only operation.

## Supported encodings

Decoding is strict; invalid bytes are never silently replaced.

- UTF-8, with or without BOM.
- UTF-16 LE or BE, with BOM or a detectable NUL-byte layout.
- GB18030. This correctly decodes the N25 theme's `25：00` text.
- Windows-1252.

An unsupported or malformed encoding raises `InfEncodingError` with supported
encodings and filename-fallback guidance.

## Role assignment behavior

1. Sections referenced by `[DefaultInstall] AddReg` are inspected as CSV data.
2. Entries targeting `Control Panel\Cursors` are mapped from Windows registry
   role names to the shared `CursorRole` enum.
3. Identical duplicate assignments, such as `crosshair` and `precisionhair`,
   are accepted when they reference the same source.
4. Conflicting assignments for one role are rejected.
5. Missing roles are filled from conventional `[Strings]` names such as
   `pointer`, `working`, `dgn1`, and `pin`.

The existing five INF files each resolve all 17 normalized roles.

## Path safety

- Source references must remain inside the INF's folder.
- Absolute Windows/POSIX paths and `..` traversal are rejected.
- Path components are matched case-insensitively.
- Symlinks and ambiguous case-only duplicate paths are rejected.
- The final target must be a regular `.ani` or `.cur` file.

## Missing or unsupported INF fallback

The parser cannot infer installer semantics when an INF is missing, has an
unsupported encoding, or contains no usable role assignments. It raises an
actionable exception containing `filename-based role fallback`. The caller
must retain the cursor set discovered by Task 04 and apply Task 07's explicit
filename mapping rather than guessing inside this parser.

## Data-only security model

The parser reads bytes and processes text, section headers, assignments, and
CSV registry fields. It does not use `eval`, import INF content, invoke a shell,
run registry instructions, or execute sections such as
`RunPreSetupCommands`.

## Running tests

Run Task 05 tests from `/home/luma/Downloads/cursor`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_inf_parser.py' -v
```

Run the complete suite:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- All five real INF files must resolve exactly all 17 roles.
- Synthetic UTF-8, UTF-16 LE/BE, GB18030, and Windows-1252 files test encoding
  handling.
- Missing variables, cycles, conflicting roles, duplicate strings, malformed
  sections, missing files, and unsafe paths are tested.
- A malicious command section is included in a fixture and verified not to run.
- The N25 scheme name is asserted as `Nightcord at 25：00`, without replacement
  characters.
