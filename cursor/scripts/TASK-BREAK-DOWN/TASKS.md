# Implementation Task Breakdown

This backlog breaks the Windows `.ani`/`.cur` to Ubuntu/Linux Xcursor plan
into small, independently testable tasks.

## Task 01 — Define the CLI and shared data structures

### Task discovery

- Review the planned commands and directory layout.
- Define shared representations for cursor sets, roles, frames, diagnostics,
  and conversion results.

### Goal

Establish stable interfaces for the later implementation tasks.

### Functions/scripts to implement

- `scripts/cursor_theme.py`: `build_parser()`, `main()`.
- Shared structures: `CursorSet`, `CursorMetadata`, `ConversionResult`, and
  `Diagnostic`.
- Consistent error formatting and exit codes.

### Passing criteria

- All planned subcommands appear in `--help`.
- Invalid arguments return a nonzero exit code.
- Importing modules performs no conversion, installation, or filesystem writes.

### Tests/test plan

- Test top-level and subcommand help.
- Test invalid arguments and exit codes.
- Test imports for unwanted side effects.

## Task 02 — Implement read-only dependency diagnostics

### Task discovery

- Identify required and optional Python packages, executables, and native
  libraries.
- Determine how to verify Python imports and MagickWand loading.

### Goal

Report whether the selected environment can perform cursor conversion.

### Functions/scripts to implement

- `src/dependencies.py`:
  - `check_python_dependencies()`
  - `check_native_dependencies()`
  - `collect_environment()`
- CLI `doctor` handler.

### Passing criteria

- Reports interpreter path, package versions, MagickWand availability, and
  optional tools.
- Distinguishes missing Python packages from missing native libraries.
- Makes no machine changes.

### Tests/test plan

- Mock missing packages, failed imports, and missing shared libraries.
- Verify missing `xcursorgen` does not block the primary converter.
- Run diagnostics against the current Ubuntu installation.

## Task 03 — Implement virtual-environment bootstrap

### Task discovery

- Check virtual-environment creation, pip behavior, and Python 3.12
  compatibility.
- Select tested dependency constraints.

### Goal

Install missing Python dependencies into a local `.venv` safely.

### Functions/scripts to implement

- `scripts/bootstrap.sh`.
- `scripts/requirements.txt`.
- Optional bootstrap helpers in `src/dependencies.py`.

### Passing criteria

- Creates or reuses the project `.venv`.
- Works when invoked outside the project directory.
- `--check` is read-only.
- Repeated execution is safe and does not unnecessarily reinstall packages.
- Does not use `sudo pip` or modify system Python.

### Tests/test plan

- Test absent and existing virtual environments.
- Mock pip failure, offline access, and missing `venv` support.
- Test paths containing spaces.
- Perform one real installation smoke test.

## Task 04 — Discover cursor sets and files

### Task discovery

- Inspect the five source folders and generated directories.
- Define recursive discovery and exclusion rules.

### Goal

Find actual cursor sources without treating generated output as input.

### Functions/scripts to implement

- `src/discovery.py`:
  - `discover_cursor_sets()`
  - `discover_cursor_files()`
  - `should_ignore_path()`

### Passing criteria

- Finds five sets and 85 `.ani` files under `wincur/`.
- Handles uppercase extensions and Unicode paths.
- Ignores `.DS_Store`, `._*`, output directories, and unrelated files.
- Returns deterministic ordering.

### Tests/test plan

- Use temporary nested directory fixtures.
- Test mixed extensions, empty folders, symlinks, and generated-output
  exclusions.
- Check the real source inventory without modifying it.

## Task 05 — Parse Windows INF role assignments

### Task discovery

- Review `[Strings]`, cursor registry assignments, and scheme lists.
- Investigate encoding differences and variable substitutions.

### Goal

Recover reliable source-role mappings without executing Windows installer
instructions.

### Functions/scripts to implement

- `src/inf_parser.py`:
  - `read_inf_text()`
  - `parse_inf()`
  - `resolve_inf_variables()`
  - `resolve_source_path()`

### Passing criteria

- Maps all 17 roles in each existing set.
- Handles supported encodings or reports an actionable encoding error.
- Rejects references outside the input folder.
- Provides documented fallback behavior for missing or unsupported INFs.
- Never executes INF content.

### Tests/test plan

- Test all real INF files and synthetic encoding fixtures.
- Test missing variables, duplicate roles, malformed sections, and path
  traversal.
- Verify parsing is data-only.

## Task 06 — Inspect source cursor metadata

### Task discovery

- Examine the pinned converter parser API.
- Confirm ANI timing, repeated steps, multiple sizes, and CUR hotspots.

### Goal

Provide reliable source metadata for inspection and preservation checks.

### Functions/scripts to implement

- `src/cursor_metadata.py`:
  - `inspect_windows_cursor()`
  - `summarize_cursor_set()`
- CLI `inspect` handler.

### Passing criteria

- Reports frames, playback order, delays, dimensions, and hotspots.
- Reports five-jiffy timing as approximately 83.33 ms.
- Distinguishes frame order from playback order.
- Correctly reports 32×33 frames.

### Tests/test plan

- Inspect representative real `.ani` files.
- Add static, multi-size, variable-delay, and reordered-sequence fixtures.
- Test truncated files and invalid headers.

## Task 07 — Implement role mapping and alias policy

### Task discovery

- Compare Windows roles, Linux cursor names, and established Xcursor aliases.
- Decide explicit fallbacks for roles without standard equivalents.

### Goal

Produce complete, conflict-free Linux naming plans.

### Functions/scripts to implement

- `scripts/cursor-map.json`.
- `src/mapping.py`:
  - `load_mapping()`
  - `resolve_roles()`
  - `validate_mapping()`
  - `build_alias_plan()`

### Passing criteria

- Covers all 17 source roles.
- Includes directional names such as `se-resize` and `ne-resize`.
- Preserves `Pin` and `Person` through documented custom names or explicit
  fallbacks.
- Rejects conflicting aliases and unsafe filenames.
- Reports unknown roles and fallback assignments.

### Tests/test plan

- Test every expected role and alias.
- Test duplicate aliases, malformed configuration, and invalid paths.
- Verify INF assignments take precedence over filename guesses.

## Task 08 — Implement single-file conversion

### Task discovery

- Verify `win2xcur==0.2.1` conversion and timing-rounding behavior.
- Check pixel representation and transparency preservation.

### Goal

Convert one source cursor without losing its behavior or image data.

### Functions/scripts to implement

- `src/converter.py`:
  - `convert_cursor()`
  - `convert_role_files()`

### Passing criteria

- Produces valid Xcursor output for `.ani` and `.cur`.
- Preserves dimensions, hotspots, transparency, image sizes, and playback
  order.
- Default delay differs from the source by less than one millisecond per step.
- Does not add shadows, resizing, or timing overrides unless requested.
- Reports corrupt input clearly.

### Tests/test plan

- Convert static, animated, non-square, and multi-size fixtures.
- Compare source and output metadata.
- Compare decoded pixels with correct alpha handling.
- Test malformed input and unwritable destinations.

## Task 09 — Build theme directories and reports

### Task discovery

- Confirm `index.theme` requirements and fallback-theme selection.
- Define the conversion report schema and theme-ID rules.

### Goal

Assemble converted files into installable Linux cursor themes.

### Functions/scripts to implement

- `src/theme.py`:
  - `make_theme_id()`
  - `write_index_theme()`
  - `create_aliases()`
  - `write_conversion_report()`

### Passing criteria

- Produces `index.theme`, `cursors/`, and `conversion-report.json`.
- Creates relative symlinks to canonical files.
- Reports every input, including custom roles and failures.
- Prevents theme names from escaping the output directory.
- Detects naming collisions instead of silently merging them.

### Tests/test plan

- Test Unicode display names and colliding theme IDs.
- Verify symlink targets and metadata fields.
- Validate report schema and complete source accounting.
- Test copy fallback if symlinks are intentionally unsupported.

## Task 10 — Validate generated themes independently

### Task discovery

- Review Xcursor headers, image records, and alias resolution.
- Define required roles and optional fallbacks.

### Goal

Detect incorrect or incomplete output before publication or installation.

### Functions/scripts to implement

- `src/validation.py`:
  - `inspect_xcursor()`
  - `validate_aliases()`
  - `compare_cursor_metadata()`
  - `validate_theme()`
- CLI `validate` handler.

### Passing criteria

- Detects invalid files, missing roles, broken links, cycles, and escaping
  links.
- Checks frame dimensions, hotspots, timing, and source accounting.
- Does not treat an `Xcur` signature alone as sufficient validation.
- Returns nonzero on validation failures.

### Tests/test plan

- Validate known-good themes.
- Corrupt headers, truncate pixel data, remove roles, and alter hotspots.
- Create alias cycles and links outside the theme.
- Verify each failure produces an actionable message.

## Task 11 — Implement safe single-set orchestration

### Task discovery

- Define staging, cleanup, overwrite, and interruption behavior.
- Ensure validation occurs before output publication.

### Goal

Connect discovery, parsing, mapping, conversion, packaging, and validation.

### Functions/scripts to implement

- `src/pipeline.py`:
  - `convert_set()`
  - `create_staging_directory()`
  - `publish_theme()`
- CLI `convert` handler.

### Passing criteria

- Converts `wincur/VS` into a validated theme.
- Refuses existing destinations by default.
- Failures leave existing output and source files unchanged.
- Cleanup removes only staging directories owned by the operation.
- Read-only commands never install dependencies.

### Tests/test plan

- Inject failures during conversion, packaging, validation, and publication.
- Compare source hashes before and after execution.
- Test destination collisions and interrupted runs.
- Run the first complete VS conversion.

## Task 12 — Add batch conversion

### Task discovery

- Identify theme-ID collisions and mixed-success behavior.
- Define batch continuation and summary behavior.

### Goal

Convert every detected set while keeping failures isolated and visible.

### Functions/scripts to implement

- `src/pipeline.py`: `convert_batch()`.
- CLI `batch` handler.
- Batch summary generation.

### Passing criteria

- Processes all five sets and accounts for all 85 source cursors.
- Uses unique, stable output identifiers.
- Reports success/failure per set.
- Returns nonzero if any set fails.
- Never publishes a failed partial theme.

### Tests/test plan

- Batch-convert the actual source collection.
- Test one damaged set alongside valid sets.
- Test duplicate display names, empty input, and repeated execution.

## Task 13 — Implement optional user-local installation

### Task discovery

- Check Ubuntu/Xcursor user-theme lookup behavior.
- Define destination and conflict policies.

### Goal

Install validated themes without changing the active desktop theme.

### Functions/scripts to implement

- `src/install.py`:
  - `resolve_install_directory()`
  - `install_theme()`
- CLI `install` handler.

### Passing criteria

- Installs to a supported user-local icon directory.
- Validates before installation.
- Preserves aliases.
- Refuses existing destinations unless explicitly authorized.
- Does not use `sudo` or change GNOME settings.

### Tests/test plan

- Use temporary home and installation directories.
- Test permission errors, existing destinations, and invalid themes.
- Confirm desktop settings remain unchanged.

## Task 14 — Complete documentation and Ubuntu acceptance checks

### Task discovery

- Compare the new VS theme with the old virtual-singer reference.
- Separate intentional source-preservation differences from defects.

### Goal

Deliver documented commands and evidence that generated themes work on Ubuntu.

### Functions/scripts to implement

- `scripts/README.md`.
- Complete-workflow integration tests.
- Documented manual acceptance checklist.

### Passing criteria

- Documentation covers setup, inspection, conversion, batch operation,
  validation, installation, and troubleshooting.
- Explains source-derived timing versus the old 80 ms reference.
- Automated tests pass.
- Manual checks confirm animation, transparency, click alignment, text
  selection, links, busy states, and resize directions.
- Existing source files remain unchanged.

### Tests/test plan

- Run commands from a different working directory.
- Run all five sets end-to-end.
- Check Wayland and available XWayland applications.
- Check cursor sizes 24 and 32.
- Activate a generated theme only with explicit approval and restore the prior
  theme afterward.

## Dependency order

```text
01 → 02 → 03
01 → 04 → 05
03 + 04 → 06
05 → 07
03 + 06 → 08
07 → 09
06 + 09 → 10
08 + 09 + 10 → 11 → 12
10 + 11 → 13
12 + 13 → 14
```

## Milestones

1. **Inspection ready:** Tasks 01–07.
2. **Single-set conversion ready:** Tasks 08–11.
3. **Batch conversion ready:** Task 12.
4. **Installation and acceptance ready:** Tasks 13–14.
