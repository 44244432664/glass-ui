# Task 12: Batch Conversion

## Scope

Task 12 converts every cursor set discovered under one parent directory while
keeping each set's conversion, validation, publication, and failure isolated.
It builds on the safe Task 11 single-set pipeline and does not implement theme
installation or activation.

## Implemented files

- `src/pipeline.py`
  - `convert_batch()` discovers, plans, converts, and summarizes all sets.
  - Batch planning derives human-readable names and stable output IDs.
  - `convert_set()` accepts an internally planned explicit theme ID.
- `src/models.py`
  - `BatchSetResult` records one set's name, ID, source count, and result.
  - `BatchConversionResult` provides aggregate counts, success, and exit code.
- `cursor_theme.py`
  - Implements the `batch` handler, per-set status output, aggregate summary,
    and explicit `--overwrite` support.
- `src/__init__.py`
  - Exports the Task 12 models and `convert_batch()`.
- `tests/test_batch_pipeline.py`
  - Tests empty, mixed, duplicate-name, repeated, CLI, and real batch runs.

## Discovery and deterministic ordering

`convert_batch(input_directory, output_directory)` recursively calls the
existing read-only discovery API. Each directory containing CUR/ANI files is
one set. Discovery order is deterministic by the set path relative to the
selected batch root.

The batch output directory must be outside the source collection. An empty
collection returns `NO_CURSOR_SETS`, exit code `1`, and does not create the
output directory.

## Display names and stable theme IDs

When a set has `install.inf`, its parsed scheme name is used as the display
name. A set without an INF uses its directory name. If an INF is malformed,
the directory name gives the failed item a stable batch identity while the
single-set pipeline returns the actionable INF error.

Each display name is normalized through `make_theme_id()`. If multiple sets
normalize to the same base ID, every member receives a deterministic suffix:

```text
duplicate-<12-character source-path digest>
```

The digest is based on the set path relative to the batch root. Therefore IDs
are unique within the batch and stable across repeated runs or relocation of
the entire collection. Batch planning rejects any unresolved final collision
instead of allowing two sets to target one destination.

The five real source sets produce these IDs:

```text
more-more-jump
nightcord-at-25-00
hoshino-ichika
yoisaki-kanade
hatsune-miku-colorful-stage
```

## Failure isolation and continuation

Every plan is passed separately to `convert_set()`. Consequently, each set has
its own:

- Owned staging directory and token.
- Source inspection and conversion.
- Theme metadata, aliases, and conversion report.
- Independent validation.
- Atomic publication boundary.

A failed set never publishes a partial theme. Its owned staging is cleaned by
the Task 11 pipeline, its diagnostics are retained in the batch result, and
the next discovered set is still attempted. Successfully published siblings
remain available if another set fails.

`KeyboardInterrupt` is not converted into an ordinary per-set failure. The
active Task 11 conversion cleans its owned staging, interruption propagates to
the CLI, and the CLI returns `130`.

## Repeated runs and overwrite

Default batch behavior preserves Task 11's fail-closed destination policy.
Running the same batch again without `--overwrite` reports each existing
destination as failed and leaves every published theme unchanged.

With `--overwrite`, each set independently uses Task 11's validated staging
and rollback backup. Authorization applies only to exact existing theme
directories; files, symlinks, and case-insensitive conflicts remain unsafe.
One replacement failure does not prevent later sets from being attempted.

## Structured batch summary

`BatchSetResult` contains:

- Source directory.
- Display name.
- Planned stable theme ID.
- Number of discovered source cursors.
- Complete `ConversionResult`, including diagnostics and published path.

`BatchConversionResult` exposes:

- `set_count`
- `source_count`
- `success_count`
- `failure_count`
- `converted_source_count`
- `success`
- `exit_code`

Batch success requires at least one discovered set, no batch-level error, and
every set succeeding. Thus mixed success returns exit code `1` while retaining
all successful per-set results.

The CLI prints `[SUCCESS]` or `[FAILED]` for every set, followed by:

```text
Batch summary:
  Sets discovered: 5
  Source cursors accounted: 85
  Sets published: 5
  Sets failed: 0
```

Each published theme keeps its own machine-readable
`conversion-report.json`; the batch summary accounts across those isolated
results without weakening their publication boundaries.

## CLI usage

From `/home/luma/Downloads/cursor`, convert all five source sets:

```bash
.venv/bin/python scripts/cursor_theme.py batch \
  --input "wincur" \
  --output "output"
```

Explicitly replace existing themes after independently validating each new
staged result:

```bash
.venv/bin/python scripts/cursor_theme.py batch \
  --input "wincur" \
  --output "output" \
  --overwrite
```

Expected exit codes:

| Result | Exit code |
|---|---:|
| Every discovered set succeeds | `0` |
| Empty input or any set fails | `1` |
| Invalid CLI arguments | `2` |
| Interrupted | `130` |
| Unexpected CLI-boundary failure | `70` |

Batch conversion assumes the pinned dependencies are already available. It
does not invoke `bootstrap.sh`, `pip`, or a system package manager.

## Running tests

Run all focused Task 12 tests, including the real 85-cursor conversion, with
the project environment:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_batch_pipeline.py' -v
```

With a Python environment lacking `win2xcur==0.2.1`, the five synthetic tests
run and the real conversion is explicitly skipped:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_batch_pipeline.py' -v
```

Run the complete suite:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- The real collection produces five independently validated themes and
  accounts for all 85 source cursors.
- Theme IDs are unique and stable; duplicate display names are deterministically
  disambiguated and tested across separate output roots.
- A deliberately damaged middle set fails without blocking a later valid set.
- Per-set and aggregate success/failure counts are available through the API
  and printed by the CLI.
- Empty input returns nonzero without creating output.
- Repeated default execution preserves existing themes; explicit overwrite
  safely replaces each independently.
- No failed set publishes a partial theme or leaves owned staging artifacts.
- Real-source hashes are unchanged after conversion.
