# Task 07: Role Mapping and Xcursor Alias Policy

## Scope

Task 07 defines and validates Windows-role mappings, resolves source roles with
explicit precedence, and creates an in-memory canonical/alias plan. It does not
convert cursor binaries, create symlinks, or write a Linux theme.

## Implemented files

- `cursor-map.json`
  - Versioned mapping for all 17 `CursorRole` values.
  - Defines canonical Linux names, aliases, filename-fallback stems, and custom
    roles.
- `src/mapping.py`
  - `load_mapping()` loads and validates mapping JSON.
  - `validate_mapping()` rejects incomplete, conflicting, or unsafe mappings.
  - `resolve_roles()` applies INF-first role resolution with reported filename
    fallback.
  - `build_alias_plan()` produces canonical source and alias relationships for
    later theme assembly.
- `src/__init__.py`
  - Exports the mapping API and immutable mapping/result contracts.
- `tests/test_mapping.py`
  - Covers configuration, resolution precedence, diagnostics, real themes,
    and alias planning.

## Precedence and fallback policy

Role resolution follows this order:

1. Valid assignments parsed from `install.inf`.
2. Case-insensitive filename stems from `cursor-map.json` for roles not
   assigned by INF.

INF always wins when a filename suggests a different source. Every fallback is
reported as `FILENAME_FALLBACK`; it is never silent. Multiple filename matches
for one unassigned role produce `AMBIGUOUS_FILENAME_ROLE` and no source is
chosen. Unknown INF roles, unknown filenames, missing roles, and INF references
outside the discovered set are also returned as structured diagnostics.

Filename normalization removes separators and case differences, allowing names
such as `Up_Arrow`, `up-arrow`, and `UpArrow` to match one configured stem while
the configuration validator prevents cross-role ambiguity.

## Canonical names

| Windows role | Canonical Xcursor name |
|---|---|
| Normal | `default` |
| Help | `help` |
| Working | `progress` |
| Busy | `wait` |
| Precision | `crosshair` |
| Text | `text` |
| Handwriting | `pencil` |
| Unavailable | `not-allowed` |
| Vertical | `ns-resize` |
| Horizontal | `ew-resize` |
| Diagonal1 | `nwse-resize` |
| Diagonal2 | `nesw-resize` |
| Move | `move` |
| Alternate | `up-arrow` |
| Link | `pointer` |
| Pin | `pin` (custom) |
| Person | `person` (custom) |

The configuration includes established legacy names and relevant hash aliases.
It explicitly includes `se-resize` for Diagonal1 and `ne-resize` for Diagonal2.
`pin` and `person` are preserved as custom names because there is no reliable
standard Linux cursor equivalent; they are not silently substituted with an
unrelated role.

## Safety validation

- Every `CursorRole` must appear exactly once.
- Canonical and alias names must be safe single filenames.
- Names are globally unique across roles, case-insensitively.
- Filename stems must be nonempty, safe, and unambiguous across roles.
- Unknown schema versions, malformed JSON, and unknown roles are rejected.

## Running tests

Run Task 07 tests from `/home/luma/Downloads/cursor`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_mapping.py' -v
```

Run the complete suite:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- The default mapping is asserted to cover all 17 roles.
- Directional aliases `se-resize` and `ne-resize` are asserted explicitly.
- `pin` and `person` are asserted as custom canonical names.
- Unsafe names, alias collisions, malformed JSON, missing roles, and unknown
  roles are rejected in tests.
- INF precedence, filename fallback, ambiguous filenames, unknown files/roles,
  and missing roles are tested through structured diagnostics.
- All five real cursor sets resolve all 17 roles from INF without filename
  fallback.
- Alias-plan tests verify canonical names, standard aliases, hash-ready policy,
  and custom names without writing files.
