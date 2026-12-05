# Task 04: Cursor Source Discovery

## Scope

Task 04 implements read-only discovery of Windows `.ani` and `.cur` source
files and groups them into cursor sets. It associates an immediate
`install.inf` path but does not parse INF content, inspect cursor metadata, or
implement the CLI `inspect` command.

## Implemented files

- `src/discovery.py`
  - `discover_cursor_files(root)` recursively finds source cursor files.
  - `discover_cursor_sets(root)` groups files by their containing directory and
    returns `CursorSet` instances.
  - `should_ignore_path(path)` exposes the generated/cache exclusion policy.
- `src/__init__.py`
  - Exports the three discovery functions.
- `tests/test_discovery.py`
  - Tests temporary fixtures and the real `wincur/` inventory.

## Discovery rules

- Extensions are matched case-insensitively: `.ani` and `.cur`.
- Results are absolute paths with deterministic case-insensitive ordering and
  a case-sensitive tie-breaker.
- Each directory containing one or more accepted cursor files is one set.
- An immediate `install.inf`, matched case-insensitively, is associated with
  the set but is not parsed.
- Regular files only are accepted.
- File symlinks are excluded.
- Directory symlinks are not followed.
- Unrelated file extensions are ignored.
- `.DS_Store` and names beginning with `._` are ignored.
- Explicit generated/cache directory names are ignored case-insensitively:
  `.git`, `.hg`, `.svn`, `.venv`, `__pycache__`, `build`, `converted`, `dist`,
  `generated`, `node_modules`, `output`, and `venv`.

`should_ignore_path()` examines only the supplied path's final component.
Therefore, an explicitly selected source is not accidentally excluded merely
because an unrelated ancestor has a name such as `output`.

## Python usage

From `/home/luma/Downloads/cursor`:

```bash
PYTHONPATH=scripts .venv/bin/python - <<'PY'
from src.discovery import discover_cursor_files, discover_cursor_sets

files = discover_cursor_files("wincur")
sets = discover_cursor_sets("wincur")
print(f"{len(sets)} sets, {len(files)} cursor files")
for cursor_set in sets:
    print(cursor_set.name, len(cursor_set.cursor_files), cursor_set.inf_path)
PY
```

Expected inventory:

```text
5 sets, 85 cursor files
```

## Running tests

Run all tests:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

Run only Task 04 tests:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_discovery.py' -v
```

## Passing criteria coverage

- Temporary fixtures test mixed-case extensions, Unicode, spaces, unrelated
  files, empty trees, symlinks, generated directories, and deterministic
  ordering.
- Invalid roots are tested for specific exceptions.
- `INSTALL.INF` association is tested without parsing the file.
- A read-only integration test confirms the real source contains exactly five
  sets and 85 `.ani` files, with 17 files and one INF path per set.
