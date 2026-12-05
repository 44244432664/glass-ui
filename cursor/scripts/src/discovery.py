"""Read-only discovery of Windows cursor files and cursor-set directories."""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path

from .models import CursorSet


CURSOR_EXTENSIONS = frozenset({".ani", ".cur"})

# Explicit names avoid excluding arbitrary hidden source folders. Comparison is
# case-insensitive, matching the treatment of Windows cursor extensions.
IGNORED_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "__pycache__",
        "build",
        "converted",
        "dist",
        "generated",
        "node_modules",
        "output",
        "venv",
    }
)
IGNORED_FILE_NAMES = frozenset({".ds_store"})


def should_ignore_path(path: str | os.PathLike[str]) -> bool:
    """Return whether the path's own name is excluded from discovery.

    Callers walking a tree apply this function to each directory and file. It
    intentionally checks only the final component so an unrelated ancestor
    named ``output`` does not hide a valid explicitly selected root.
    """

    name = Path(path).name
    normalized = name.casefold()
    return (
        normalized in IGNORED_DIRECTORY_NAMES
        or normalized in IGNORED_FILE_NAMES
        or name.startswith("._")
    )


def _validated_root(root: str | os.PathLike[str]) -> Path:
    candidate = Path(root).expanduser()
    if not candidate.exists():
        raise FileNotFoundError(f"discovery root does not exist: {candidate}")
    if not candidate.is_dir():
        raise NotADirectoryError(f"discovery root is not a directory: {candidate}")
    return candidate.resolve()


def _relative_sort_key(path: Path, root: Path) -> tuple[str, str]:
    relative = path.relative_to(root).as_posix()
    return relative.casefold(), relative


def _raise_walk_error(error: OSError) -> None:
    raise error


def discover_cursor_files(root: str | os.PathLike[str]) -> tuple[Path, ...]:
    """Recursively find real Windows ``.ani`` and ``.cur`` files under *root*.

    Directory symlinks are not followed and symlinked files are excluded. This
    prevents duplicate sets and avoids escaping the selected discovery root.
    """

    resolved_root = _validated_root(root)
    discovered: list[Path] = []

    for directory, directory_names, file_names in os.walk(
        resolved_root,
        topdown=True,
        followlinks=False,
        onerror=_raise_walk_error,
    ):
        current = Path(directory)

        allowed_directories: list[str] = []
        for name in directory_names:
            candidate = current / name
            if should_ignore_path(candidate) or candidate.is_symlink():
                continue
            allowed_directories.append(name)
        directory_names[:] = sorted(allowed_directories, key=lambda value: (value.casefold(), value))

        for name in sorted(file_names, key=lambda value: (value.casefold(), value)):
            candidate = current / name
            if should_ignore_path(candidate) or candidate.is_symlink():
                continue
            if candidate.suffix.casefold() not in CURSOR_EXTENSIONS:
                continue
            if candidate.is_file():
                discovered.append(candidate)

    return tuple(sorted(discovered, key=lambda path: _relative_sort_key(path, resolved_root)))


def _find_install_inf(directory: Path) -> Path | None:
    candidates = [
        path
        for path in directory.iterdir()
        if path.name.casefold() == "install.inf"
        and not path.is_symlink()
        and path.is_file()
        and not should_ignore_path(path)
    ]
    if not candidates:
        return None
    return sorted(candidates, key=lambda path: (path.name.casefold(), path.name))[0]


def discover_cursor_sets(root: str | os.PathLike[str]) -> tuple[CursorSet, ...]:
    """Discover cursor-set directories and return immutable set descriptions.

    Each directory containing at least one discovered cursor file is one set.
    An immediate case-insensitive ``install.inf`` is associated when present;
    parsing that file belongs to Task 05.
    """

    resolved_root = _validated_root(root)
    grouped: dict[Path, list[Path]] = defaultdict(list)
    for cursor_file in discover_cursor_files(resolved_root):
        grouped[cursor_file.parent].append(cursor_file)

    sets = [
        CursorSet(
            root=directory,
            name=directory.name,
            cursor_files=tuple(
                sorted(files, key=lambda path: (path.name.casefold(), path.name))
            ),
            inf_path=_find_install_inf(directory),
        )
        for directory, files in grouped.items()
    ]
    return tuple(sorted(sets, key=lambda item: _relative_sort_key(item.root, resolved_root)))
