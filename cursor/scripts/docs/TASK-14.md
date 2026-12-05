# Task 14: Documentation and Ubuntu Acceptance

## Scope

Task 14 completes the documented workflow, compares a fresh VS conversion with
the older manual reference, adds end-to-end CLI integration tests, and provides
a reversible Ubuntu visual acceptance checklist. It does not add conversion or
installation behavior and does not automatically activate a desktop theme.

## Implemented files

- `scripts/README.md`
  - Covers setup, diagnostics, inspection, conversion, batch operation,
    validation, installation, timing, safety, testing, and troubleshooting.
  - Includes commands that work from the project root or a different working
    directory.
- `tests/test_workflow.py`
  - Runs the complete CLI workflow from an unrelated directory.
  - Converts and validates all five real sets and accounts for 85 cursors.
  - Installs one real generated theme into a temporary user icon directory.
  - Compares fresh VS metadata with the Windows source and old reference.
  - Verifies source and reference hashes remain unchanged.
  - Tests the required README and manual-checklist content.
- `docs/UBUNTU-ACCEPTANCE.md`
  - Provides the explicit approval gate, Wayland/XWayland matrix, sizes 24 and
    32, visual role checks, and guaranteed settings restoration procedure.
- `docs/TASK-14.md`
  - Records Task 14 evidence, limitations, and test commands.

No production conversion, validation, batch, or installation API was changed
for Task 14.

## Fresh VS versus old reference

The automated comparison converts `wincur/VS` again, independently inspects
each generated canonical Xcursor, and compares it with both the source ANI and
the corresponding old reference file.

### Packaging

The old `virtual singer animated/virtual singer animated` directory contains
104 regular Xcursor files, no symlinks, no `index.theme`, and no conversion
report. Aliases were generated as duplicate regular binaries.

The new VS theme contains:

- 17 canonical files: all 15 standard roles plus `pin` and `person`.
- 90 relative aliases.
- `index.theme` with fallback and example metadata.
- A complete, versioned `conversion-report.json`.
- Independent validation evidence for every canonical cursor and alias.

The mapping overlaps the old reference on 78 names. It adds 29 names,
including current hash aliases, directional aliases, and custom roles, while
26 old convenience names are outside the current mapping policy. This is a
documented alias-policy difference, not a source-metadata defect.

### Timing

Every VS ANI source encodes a five-jiffy delay:

```text
5 / 60 second = 83.333... ms
```

Xcursor records integer milliseconds, so every new playback step is 83 ms.
Every inspected old canonical reference cursor uses 80 ms. The new delay is
within 1 ms of the source and the old delay differs by more than 3 ms. The
83 ms result is therefore an intentional source-preserving correction.

### Playback, hotspots, and dimensions

- New generated playback counts match every ANI source.
- The new Busy cursor has 12 playback steps, matching the source; the old Busy
  reference has 24.
- New hotspots exactly match the source metadata. At least ten standard roles
  differ from the old reference, which used `(4, 0)` for most canonical files.
- New dimensions match every source image.
- The custom `person` cursor preserves its non-square 32×33 frames; the old
  reference has no `person` cursor.
- The old reference also has no `pin` cursor.

These differences improve source fidelity and click alignment. A generated
dimension, hotspot, playback, or delay mismatch against the source remains a
defect and is rejected by independent validation.

## Complete workflow integration evidence

The real integration test starts in an empty unrelated working directory and
uses absolute script/input/output paths. It performs:

1. `bootstrap.sh --check`.
2. `doctor`.
3. `inspect` on the VS set.
4. Single VS conversion.
5. Independent validation.
6. Temporary user-local installation without activation.
7. Batch conversion of all five source sets.
8. Independent validation and report checks for all five batch outputs.

The assertions require:

- Five batch themes.
- 85 accounted source cursors.
- 17 successful inputs per theme and zero report failures.
- Preserved relative aliases in the installed theme.
- No files written to the unrelated current directory.
- Identical source and old-reference hashes before and after the workflow.

The pre-Task-14 suite contained 147 passing tests. Task 14 adds five focused
documentation/reference/workflow tests; the expected complete count is 152.

## Manual Ubuntu acceptance

`docs/UBUNTU-ACCEPTANCE.md` covers all required visual checks:

- Native Wayland and an available XWayland application.
- Cursor sizes 24 and 32.
- Animation and transparency.
- Click alignment and text selection.
- Links and busy states.
- Horizontal, vertical, and all diagonal resize directions.
- Non-square frame behavior.
- Saving and restoring the exact prior GNOME theme and size.

The non-interactive implementation session did not activate the generated
theme because no separate explicit approval to change desktop settings was
provided. The checklist marks visual rows `NOT RUN` until an approved tester
completes them on a visible Ubuntu desktop. Automated code and tests never call
`gsettings` or modify GNOME settings.

Read-only discovery confirmed a Wayland session (`wayland-0`), an X display at
`:0`, available `xeyes`/`xmessage`/`xlsclients` tools, and active XWayland
clients. `gsettings get` reported the pre-existing `virtual singer animated`
theme at size 24. Those values were observed only and remained unchanged.

This distinction is intentional: automated structural acceptance is complete;
visual confirmation must be recorded by the desktop user after the explicit
approval gate and followed by restoration.

## Running Task 14 tests

From `/home/luma/Downloads/cursor`:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_workflow.py' -v
```

The real reference and workflow tests require the pinned project environment
with `win2xcur==0.2.1`. Documentation tests still run under a Python without
the conversion backend; real conversion tests are explicitly skipped there.

Run the complete suite:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- The README documents setup, inspection, conversion, batch operation,
  validation, installation, testing, and troubleshooting.
- Source-derived 83.333... ms timing, 83 ms Xcursor rounding, and the old
  80 ms reference are explicitly distinguished.
- Commands are exercised from a different working directory.
- All five real sets run end-to-end and account for all 85 sources.
- Fresh VS/reference differences are classified using source metadata.
- Source and reference hashes are unchanged.
- The manual checklist covers Wayland, XWayland, sizes 24/32, every required
  cursor behavior, explicit activation approval, and restoration.
- No automated step activates a cursor theme or changes desktop settings.
