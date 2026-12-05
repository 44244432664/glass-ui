# Task 13: Optional User-Local Installation

## Scope

Task 13 installs an already-generated and independently validated cursor theme
into a user-local icon directory. Installation is optional and never activates
the theme, invokes `sudo`, changes GNOME settings, or installs dependencies.

## Implemented files

- `src/install.py`
  - `resolve_install_directory()` selects a supported user-local icon root.
  - `install_theme()` validates, stages, revalidates, and atomically installs.
  - `InstallError` provides stable codes and validation diagnostics.
- `cursor_theme.py`
  - Implements the `install` handler and explicit `--overwrite` option.
- `src/__init__.py`
  - Exports the Task 13 installation API.
- `tests/test_install.py`
  - Tests paths, aliases, permissions, conflicts, rollback, validation, desktop
    isolation, and CLI behavior.

## Supported install directory

With no explicit destination, `resolve_install_directory()` follows the XDG
user-data lookup convention:

1. Use `$XDG_DATA_HOME/icons` when `XDG_DATA_HOME` is a nonempty absolute path.
2. Otherwise use `$HOME/.local/share/icons`.
3. If `HOME` is unavailable, use Python's resolved user home.

The normal Ubuntu destination is therefore:

```text
~/.local/share/icons/<theme-id>/
```

Relative `XDG_DATA_HOME` values are ignored as required by the XDG base
directory convention. An explicit `--destination` selects a custom user-local
icon root, which is useful for alternate user data locations and testing.

Directory resolution is read-only. The icon root and missing parent
directories are created only after the source theme passes validation.
Install roots that are files or symlinks are refused.

Runtime verification subsequently found that Ubuntu's libXcursor search path
does not include the default XDG icon directory. Default installation now also
creates `~/.icons/<theme-id>` pointing to the XDG theme directory. This preserves
the planned XDG layout while making native Xcursor theme lookup work immediately
without environment changes. Foreign compatibility entries are refused, and
a newly created compatibility link is removed if installation fails.
Explicit custom destinations are left as requested and must be discoverable by
the target application's theme lookup path (for example `~/.icons`).

## Theme identity

The installation directory name comes from the validated theme's
`conversion-report.json`, not from the source folder name. The report ID must
match the safe theme-ID policy used during conversion. This preserves stable
IDs even when a generated theme directory has been moved or renamed.

Case-insensitive destination collisions are detected before staging. Existing
files, symlinks, differently-cased names, and non-directory entries are never
treated as replaceable installations.

## Validation and copying

`install_theme()` validates twice:

1. Validate the source theme before creating installation output.
2. Validate the copied staging theme before publication.

Only the validated theme components are copied:

```text
<theme-id>/
├── index.theme
├── conversion-report.json
└── cursors/
```

The `cursors/` tree is copied with `symlinks=True`. Relative aliases such as
`left_ptr -> default` remain relative symlinks; explicit copy aliases remain
regular byte-identical files. The second validation checks every canonical
cursor, alias, metadata field, and source-accounting record after copying.

The source theme is never modified.

## Atomic publication and conflicts

Installation staging is created inside the user icon root, ensuring staging
and the final destination are on the same filesystem. The validated staging
directory is published with an atomic rename.

The default policy refuses an existing destination with
`INSTALL_DESTINATION_EXISTS`. No staging copy is published and the existing
theme remains unchanged.

`--overwrite` is explicit replacement authorization. Replacement uses a
unique adjacent rollback backup:

1. Rename the previous installation to the backup.
2. Rename validated staging to the final theme ID.
3. Remove the backup.

If publication fails, the previous installation is restored. If backup
cleanup fails, the new installation is moved back to staging before the old
installation is restored. A failed rollback is reported separately as
`INSTALL_ROLLBACK_FAILED`.

Failed staging is recursively removed only from the exact temporary directory
created by the active installation. Tests verify that permission and
publication failures leave no partial final theme or staging artifacts.

## No activation or privilege escalation

The installer performs only Python filesystem operations. It does not call:

- `sudo` or another privilege-escalation tool.
- `gsettings`, `dconf`, or GNOME APIs.
- `update-alternatives` or system theme tools.
- `pip`, the bootstrap script, or a package manager.

Installation makes a theme available to Xcursor-aware user applications but
does not select it as the active desktop theme. Activation remains a separate,
explicit user action outside Task 13.

## CLI usage

Install a generated theme into the default user-local directory:

```bash
cd /home/luma/Downloads/cursor
.venv/bin/python scripts/cursor_theme.py install \
  "output/hatsune-miku-colorful-stage"
```

Install into an explicit user icon root:

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/hatsune-miku-colorful-stage" \
  --destination "$HOME/.local/share/icons"
```

Replace the exact existing installation only after validating the new staged
copy:

```bash
.venv/bin/python scripts/cursor_theme.py install \
  "output/hatsune-miku-colorful-stage" \
  --overwrite
```

Successful output explicitly confirms that activation did not occur:

```text
Theme installed without activation: /home/user/.local/share/icons/<theme-id>
```

Expected exit codes:

| Result | Exit code |
|---|---:|
| Theme validated and installed | `0` |
| Validation, permission, conflict, or publication failure | `1` |
| Invalid CLI arguments | `2` |
| Interrupted | `130` |
| Unexpected CLI-boundary failure | `70` |

## Running tests

Run focused Task 13 tests:

```bash
cd /home/luma/Downloads/cursor
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover \
  -s scripts/tests -p 'test_install.py' -v
```

Run the complete suite with the project environment:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -v
```

## Passing criteria coverage

- Temporary HOME and XDG locations verify the supported user-local paths.
- Valid themes are checked before writes and installed copies are revalidated.
- Relative symlinks and regular copy aliases are preserved.
- Existing destinations are unchanged by default and replaced only with
  explicit authorization.
- Injected staging and publication permission errors leave no partial theme;
  publication rollback restores the previous installation.
- Invalid themes are rejected before creating the requested icon root.
- A desktop-settings sentinel remains byte-identical, while mocked command
  runners confirm that no activation or privilege command is executed.
- CLI tests verify success/failure exit codes, diagnostics, destination, and
  overwrite forwarding.
