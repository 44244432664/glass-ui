"""Locate the two projects relative to this app, independent of the working directory."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Glass UI for Ubuntu (GNOME Shell extension).
GLASS_ROOT = ROOT / "custom_ui"
GLASS_EXTENSION = GLASS_ROOT / "src" / "extension"
GLASS_SCRIPTS = GLASS_ROOT / "src" / "scripts"
GLASS_TESTS = GLASS_ROOT / "src" / "tests"

# Windows cursor -> Xcursor converter; source and local assets live separately.
CURSOR_ROOT = ROOT / "cursor"
CURSOR_CLI = CURSOR_ROOT / "scripts" / "cursor_theme.py"
CURSOR_BOOTSTRAP = CURSOR_ROOT / "scripts" / "bootstrap.sh"
# One Python environment for the whole folder (tweaks/.venv, see requirements.txt).
VENV = ROOT / ".venv"
CURSOR_PYTHON = VENV / "bin" / "python"
CURSOR_SOURCES = ROOT / "cursors" / "windows"
CURSOR_OUTPUT = ROOT / "cursors" / "local"

# Packaged (AppImage) mode: the app folder is read-only and the converter's Python
# packages are vendored (AppRun puts them on PYTHONPATH), so the converter runs on the
# system Python and cursor files live in the user's data folder.
BUNDLED = bool(os.environ.get("GLASS_TWEAKS_BUNDLED"))


def home() -> Path:
    return Path.home()


def data_home() -> Path:
    value = os.environ.get("XDG_DATA_HOME")
    return Path(value) if value else home() / ".local" / "share"


if BUNDLED:
    CURSOR_PYTHON = Path("/usr/bin/python3")
    _user_cursors = data_home() / "glass-tweaks" / "cursors"
    CURSOR_SOURCES = _user_cursors / "windows"
    CURSOR_OUTPUT = _user_cursors / "local"
    for _d in (CURSOR_SOURCES, CURSOR_OUTPUT):
        try:
            _d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


def cache_home() -> Path:
    value = os.environ.get("XDG_CACHE_HOME")
    return Path(value) if value else home() / ".cache"


def icon_dirs() -> list[Path]:
    """Icon/cursor theme search path, user dirs first (same order as libXcursor + XDG)."""

    dirs = [home() / ".icons", data_home() / "icons"]
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    dirs += [Path(p) / "icons" for p in system.split(":") if p]
    dirs.append(Path("/usr/share/pixmaps"))
    seen: list[Path] = []
    for d in dirs:
        if d not in seen:
            seen.append(d)
    return seen
