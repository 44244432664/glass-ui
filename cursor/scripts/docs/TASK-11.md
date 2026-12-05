# Task 11: Safe Single-Set Orchestration

## Scope

Task 11 connects the existing discovery, INF parsing, role mapping, source
inspection, conversion, theme packaging, reporting, and independent validation
steps for one Windows cursor set. A theme is published only after the complete
staged result passes Task 10 validation.

This task does not implement batch conversion, installation, theme activation,
or dependency installation. Those remain outside Task 11.

## Implemented files

- `src/pipeline.py`
  - `convert_set()` orchestrates one complete cursor set.
  - `create_staging_directory()` creates uniquely named, owned staging.
  - `publish_theme()` atomically publishes validated staging.
  - `PipelineError` supplies stable error codes for expected safety failures.
- `cursor_theme.py`
  - Implements the `convert` handler and explicit `--overwrite` option.
- `src/__init__.py`
  - Exports the Task 11 pipeline API.
- `tests/test_pipeline.py`
  - Covers synthetic orchestration, failure injection, ownership, interruption,
    overwrite rollback, CLI results, and the real `wincur/VS` set.

## Conversion workflow

`convert_set(input_directory, display_name, output_directory)` performs these
steps in order:

1. Validate and resolve the source and output paths.
2. Derive a safe theme ID from the display name.
3. Refuse an existing destination unless overwrite is explicit.
4. Require exactly one discovered cursor set at the selected input root.
5. Load the role mapping and parse `install.inf` when present.
6. Resolve INF assignments first and filename fallbacks second.
7. Require all 15 standard roles and uniquely account for every source cursor.
8. Inspect all source CUR/ANI metadata before writing output.
9. Create an owned staging directory beside the final destination.
10. Write `index.theme`, convert canonical cursors, create aliases, and write
    `conversion-report.json` in staging.
11. Independently validate the complete staged theme.
12. Atomically rename the validated staging directory to its final theme ID.

Custom `pin` and `person` cursors remain optional. When present, they must have
unique role assignments and are converted, reported, and validated like the
standard roles.

An output directory equal to or below the source set is rejected. This avoids
source discovery changing as generated files appear and prevents source/output
mixing.

## Owned staging and cleanup

Staging is created on the same filesystem and in the same parent directory as
the final theme:

```text
output/
├── .virtual-singer.staging-<unique>/
└── .virtual-singer.staging-<unique>.owner.json
```

The adjacent ownership marker records:

- Schema version.
- Random operation token.
- Theme ID.
- Exact absolute staging path.

The active operation remembers the token after staging creation. Recursive
cleanup occurs only when the sidecar exists, is a real file, matches the exact
staging path and theme ID, and contains that same token. Missing, malformed,
foreign, or token-mismatched markers cause cleanup to be refused rather than
risk deleting unrelated data.

Staging paths that are symlinks are also refused. Tests place an unrelated
staging-looking directory beside the operation and verify that failures do not
remove it.

On conversion, packaging, validation, or publication failure, the operation's
owned staging is removed. `KeyboardInterrupt` is propagated to the CLI after
the same cleanup runs; the CLI returns exit code `130`.

## Validation before publication

No destination theme is created before `validate_theme()` accepts the staged
theme. Validation checks the full Xcursor structures, source metadata,
required roles, aliases, theme metadata, and complete report accounting.

If validation fails:

- The staged theme is not published.
- Validation diagnostics are returned in `ConversionResult`.
- Owned staging is cleaned.
- Existing output and all source files remain unchanged.

## Destination and overwrite behavior

Publication uses `os.replace()` within one directory, so the final appearance
of a new theme is atomic.

The default is fail-closed:

- Exact existing destinations are refused.
- Case-insensitive theme-ID collisions are refused.
- Existing files and symlinks are never treated as replaceable themes.

`--overwrite` is explicit authorization to replace one exact existing theme
directory. Replacement uses a rollback backup:

1. Rename the old destination to a unique adjacent backup.
2. Rename validated staging to the destination.
3. Remove the backup.

If publishing the staged directory fails, the old destination is renamed back.
If backup cleanup fails, the new theme is moved back to staging and the old
destination is restored. A rollback failure receives the distinct
`PUBLICATION_ROLLBACK_FAILED` diagnostic rather than being hidden.

## Source and report guarantees

The pipeline reads source cursors and `install.inf`; it never rewrites them.
Tests hash every source file before and after successful, failed, and
interrupted runs.

Every discovered cursor must have exactly one role assignment. The generated
report therefore accounts for every source and includes the metadata inspected
before conversion. The real VS acceptance test verifies:

- 17 discovered and converted source cursors.
- All 15 standard and both custom roles.
- Zero failed report entries.
- Independently valid canonical cursors and aliases.
- No source hash changes or staging artifacts.

## CLI usage

From `/home/luma/Downloads/cursor`, convert the VS set:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Virtual Singer" \
  --output "output"
```

The destination will be `output/virtual-singer`.

To deliberately replace that exact existing theme after a new staged result
passes validation:

```bash
.venv/bin/python scripts/cursor_theme.py convert \
  --input "wincur/VS" \
  --name "Virtual Singer" \
  --output "output" \
  --overwrite
```

The command prints structured warnings and errors. Expected conversion or
safety failures return `1`; invalid arguments return `2`; interruption returns
`130`; unexpected CLI-boundary failures return `70`.

The pipeline does not invoke `bootstrap.sh`, `pip`, or any package manager.
Dependencies must already be available. Read-only `doctor`, `inspect`, and
`validate` behavior remains read-only.

## Running tests

Run all focused Task 11 tests, including the real VS conversion, with the
project environment:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_pipeline.py' -v
```

With a system Python that lacks `win2xcur==0.2.1`, the synthetic tests still
run and the real VS test is explicitly skipped:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_pipeline.py' -v
```

Run the complete suite:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- The real `wincur/VS` set converts into a theme accepted by independent
  validation.
- Existing destinations are refused before conversion by default.
- Conversion, packaging, validation, and publication failures are injected.
- Publication rename and backup-cleanup failures restore the old destination.
- Explicit overwrite success replaces the old theme only after validation.
- Source hashes are unchanged after success, failure, and interruption.
- Interruptions clean owned staging and return through the CLI interruption
  boundary.
- Unowned directories and symlinked staging paths are never recursively
  removed or published.
- The conversion path installs no dependencies.
