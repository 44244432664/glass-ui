"""Cursor themes: what is installed, what is active, and converter commands."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

from .. import paths

INTERFACE_SCHEMA = "org.gnome.desktop.interface"
CURSOR_SIZES = [24, 32, 48, 64, 96]

# Preview slots: label and Xcursor names to try in order.
PREVIEW_ROLES = [
    ("Normal", ["default", "left_ptr", "arrow"]),
    ("Link", ["pointer", "hand2", "hand1"]),
    ("Text", ["text", "xterm", "ibeam"]),
    ("Busy", ["wait", "watch"]),
    ("Working", ["progress", "left_ptr_watch", "half-busy"]),
    ("Move", ["move", "fleur", "all-scroll"]),
]
SOURCE_SUFFIXES = {".ani", ".cur"}


def _theme_name(theme_dir: Path) -> str | None:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(theme_dir / "index.theme", encoding="utf-8")
        return parser.get("Icon Theme", "Name", fallback=None)
    except (configparser.Error, OSError, UnicodeDecodeError):
        return None


def installed_themes() -> dict[str, Path]:
    """Theme id -> first directory providing cursors (search-path order)."""

    found: dict[str, Path] = {}
    for base in paths.icon_dirs():
        try:
            entries = sorted(base.iterdir())
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.name not in found and (entry / "cursors").is_dir():
                    found[entry.name] = entry
            except OSError:
                continue
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def theme_dir(theme_id: str) -> Path | None:
    return installed_themes().get(theme_id)


def is_user_installed(theme_id: str) -> bool:
    return (paths.data_home() / "icons" / theme_id / "index.theme").exists()


@dataclass
class ConvertedTheme:
    theme_id: str
    path: Path
    name: str


def converted_themes() -> list[ConvertedTheme]:
    result = []
    try:
        entries = sorted(paths.CURSOR_OUTPUT.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    for entry in entries:
        if entry.is_dir() and (entry / "index.theme").exists() and (entry / "cursors").is_dir():
            result.append(ConvertedTheme(entry.name, entry, _theme_name(entry) or entry.name))
    return result


@dataclass
class SourceSet:
    name: str
    path: Path
    count: int

    @property
    def converted(self) -> bool:
        return (paths.CURSOR_OUTPUT / self.name / "index.theme").exists()


def _count_sources(folder: Path) -> int:
    try:
        return sum(1 for p in folder.rglob("*") if p.suffix.lower() in SOURCE_SUFFIXES and p.is_file())
    except OSError:
        return 0


def source_sets() -> list[SourceSet]:
    try:
        entries = sorted(paths.CURSOR_SOURCES.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    return [
        SourceSet(entry.name, entry, _count_sources(entry))
        for entry in entries
        if entry.is_dir() and not entry.name.startswith(".")
    ]


def folder_has_cursors(folder: Path) -> bool:
    return _count_sources(folder) > 0


def tools_ready() -> bool:
    return paths.CURSOR_PYTHON.exists() and paths.CURSOR_CLI.exists()


# ---- command steps ----------------------------------------------------------

def _cli(*args: str) -> list[str]:
    return [str(paths.CURSOR_PYTHON), str(paths.CURSOR_CLI), *args]


def setup_step():
    if paths.BUNDLED:
        return ("Cursor tools are built into this app",
                ["echo", "Nothing to set up: win2xcur, Wand and NumPy are bundled. "
                         "If the check fails, install the system package libmagickwand-6.q16-7t64."])
    return ("Set up cursor tools (Python packages)", ["bash", str(paths.CURSOR_BOOTSTRAP)])


def doctor_step():
    return ("Check cursor tool requirements", _cli("doctor"))


def convert_step(source: Path, overwrite: bool):
    args = ["convert", "--input", str(source), "--output", str(paths.CURSOR_OUTPUT)]
    if overwrite:
        args.append("--overwrite")
    return (f"Convert “{source.name}”", _cli(*args))


def install_step(theme: Path, overwrite: bool):
    args = ["install", str(theme)]
    if overwrite:
        args.append("--overwrite")
    return (f"Install “{theme.name}” for your user", _cli(*args))


def resize_step(theme: Path, size: int, crisp: bool):
    args = ["resize", "--input", str(theme), "--size", str(size),
            "--output", str(theme.parent), "--overwrite"]
    if crisp:
        args += ["--filter", "nearest"]
    return (f"Resize “{theme.name}” to {size} px", _cli(*args))


def validate_step(theme: Path):
    return (f"Validate “{theme.name}”", _cli("validate", str(theme)))
