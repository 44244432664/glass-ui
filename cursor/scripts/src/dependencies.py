"""Read-only dependency and platform diagnostics.

The checks in this module inspect imports, shared libraries, executables, and
platform metadata. They never install packages or alter system configuration.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import platform
import shutil
import sys
from dataclasses import dataclass
from importlib import import_module, metadata
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DependencyStatus:
    """Availability and metadata for one dependency or optional tool."""

    name: str
    available: bool
    required: bool
    version: str | None = None
    location: str | None = None
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class EnvironmentReport:
    """Complete read-only environment report used by the doctor command."""

    python_executable: Path
    python_version: str
    python_implementation: str
    operating_system: str
    machine: str
    session_type: str | None
    desktop: str | None
    python_dependencies: tuple[DependencyStatus, ...]
    native_dependencies: tuple[DependencyStatus, ...]
    optional_tools: tuple[DependencyStatus, ...]

    @property
    def missing_required(self) -> tuple[DependencyStatus, ...]:
        """Return unavailable dependencies that are required for readiness."""

        return tuple(
            dependency
            for dependency in (*self.python_dependencies, *self.native_dependencies)
            if dependency.required and not dependency.available
        )

    @property
    def ready(self) -> bool:
        """Whether required conversion dependencies are currently available."""

        return not self.missing_required


@dataclass(frozen=True, slots=True)
class _PythonDependency:
    module: str
    distribution: str
    display_name: str


_PYTHON_DEPENDENCIES = (
    _PythonDependency("win2xcur", "win2xcur", "win2xcur"),
    _PythonDependency("numpy", "numpy", "numpy"),
    _PythonDependency("wand", "Wand", "Wand"),
)

_NATIVE_DEPENDENCIES = (
    (
        "MagickWand",
        ("MagickWand-7.Q16HDRI", "MagickWand-7.Q16", "MagickWand-6.Q16", "MagickWand"),
    ),
    ("Xcursor", ("Xcursor",)),
)


def check_python_dependencies() -> tuple[DependencyStatus, ...]:
    """Import required Python modules and report their installed versions."""

    results: list[DependencyStatus] = []
    for dependency in _PYTHON_DEPENDENCIES:
        try:
            imported = import_module(dependency.module)
        except Exception as exc:
            results.append(
                DependencyStatus(
                    name=dependency.display_name,
                    available=False,
                    required=True,
                    detail=f"import {dependency.module!r} failed: {type(exc).__name__}: {exc}",
                )
            )
            continue

        try:
            version = metadata.version(dependency.distribution)
        except metadata.PackageNotFoundError:
            version = None
            version_detail = "import succeeded; distribution version is unavailable"
        except Exception as exc:
            version = None
            version_detail = f"import succeeded; version lookup failed: {type(exc).__name__}: {exc}"
        else:
            version_detail = None

        module_file = getattr(imported, "__file__", None)
        results.append(
            DependencyStatus(
                name=dependency.display_name,
                available=True,
                required=True,
                version=version,
                location=str(module_file) if module_file else None,
                detail=version_detail,
            )
        )

    return tuple(results)


def _find_and_load_library(candidates: tuple[str, ...]) -> tuple[str | None, str | None]:
    """Return the first loadable library and an error describing failures."""

    load_errors: list[str] = []
    for candidate in candidates:
        located = ctypes.util.find_library(candidate)
        if not located:
            continue
        try:
            ctypes.CDLL(located)
        except OSError as exc:
            load_errors.append(f"{located}: {exc}")
            continue
        return located, None

    if load_errors:
        return None, "found but could not load: " + "; ".join(load_errors)
    return None, "shared library was not found"


def check_native_dependencies() -> tuple[DependencyStatus, ...]:
    """Locate and actually load native libraries required by the workflow."""

    results: list[DependencyStatus] = []
    for display_name, candidates in _NATIVE_DEPENDENCIES:
        location, error = _find_and_load_library(candidates)
        results.append(
            DependencyStatus(
                name=display_name,
                available=location is not None,
                required=True,
                location=location,
                detail=error,
            )
        )
    return tuple(results)


def _check_optional_tools() -> tuple[DependencyStatus, ...]:
    """Report useful executables that are not required by the main converter."""

    xcursorgen = shutil.which("xcursorgen")
    imagemagick = shutil.which("magick") or shutil.which("convert")
    return (
        DependencyStatus(
            name="xcursorgen",
            available=xcursorgen is not None,
            required=False,
            location=xcursorgen,
            detail=None if xcursorgen else "optional fallback/debugging tool was not found",
        ),
        DependencyStatus(
            name="ImageMagick CLI",
            available=imagemagick is not None,
            required=False,
            location=imagemagick,
            detail=None if imagemagick else "optional magick/convert executable was not found",
        ),
    )


def _operating_system_name() -> str:
    """Return a concise platform name without invoking external commands."""

    try:
        os_release = platform.freedesktop_os_release()
    except OSError:
        os_release = {}
    return os_release.get("PRETTY_NAME") or platform.platform()


def collect_environment() -> EnvironmentReport:
    """Collect a complete dependency and platform report without mutations."""

    import os

    return EnvironmentReport(
        python_executable=Path(sys.executable),
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        operating_system=_operating_system_name(),
        machine=platform.machine(),
        session_type=os.environ.get("XDG_SESSION_TYPE"),
        desktop=os.environ.get("XDG_CURRENT_DESKTOP"),
        python_dependencies=check_python_dependencies(),
        native_dependencies=check_native_dependencies(),
        optional_tools=_check_optional_tools(),
    )
