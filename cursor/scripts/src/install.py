"""Validated, non-activating installation into user-local icon directories."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Mapping, Sequence

from .models import Diagnostic
from .theme import is_safe_theme_id
from .validation import validate_theme


class InstallError(RuntimeError):
    """An expected installation failure with diagnostics and a stable code."""

    def __init__(
        self,
        code: str,
        message: str,
        path: Path | None = None,
        diagnostics: Sequence[Diagnostic] = (),
    ) -> None:
        super().__init__(message)
        self.code = code
        self.path = path
        self.diagnostics = tuple(diagnostics)


def _absolute_path(path: Path) -> Path:
    if path.exists():
        return path.resolve()
    return path.parent.resolve() / path.name


def _resolve_home(
    home_directory: str | os.PathLike[str] | None,
    environment: Mapping[str, str],
) -> Path:
    if home_directory is not None:
        return Path(home_directory).expanduser()
    if environment.get("HOME", "").strip():
        return Path(environment["HOME"]).expanduser()
    return Path.home()


def resolve_install_directory(
    destination: str | os.PathLike[str] | None = None,
    *,
    home_directory: str | os.PathLike[str] | None = None,
    environment: Mapping[str, str] | None = None,
) -> Path:
    """Resolve the user-local icon root without creating or modifying it."""

    environ = os.environ if environment is None else environment
    if destination is not None:
        requested = Path(destination).expanduser()
    else:
        xdg_data_home = environ.get("XDG_DATA_HOME", "").strip()
        if xdg_data_home and Path(xdg_data_home).expanduser().is_absolute():
            requested = Path(xdg_data_home).expanduser() / "icons"
        else:
            home = _resolve_home(home_directory, environ)
            requested = home / ".local" / "share" / "icons"

    if requested.is_symlink():
        raise InstallError(
            "UNSAFE_INSTALL_DIRECTORY",
            "install directory must not be a symlink",
            requested,
        )
    if requested.exists() and not requested.is_dir():
        raise InstallError(
            "INVALID_INSTALL_DIRECTORY",
            "install path exists but is not a directory",
            requested,
        )
    return _absolute_path(requested)


def _read_theme_id(theme: Path) -> str:
    report_path = theme / "conversion-report.json"
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        theme_id = report["theme"]["id"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise InstallError(
            "INVALID_THEME_REPORT",
            f"could not read the validated theme ID: {exc}",
            report_path,
        ) from exc
    if not is_safe_theme_id(theme_id):
        raise InstallError(
            "INVALID_THEME_ID",
            "conversion report contains an unsafe theme ID",
            report_path,
        )
    return theme_id


def _preflight_destination(
    install_root: Path,
    theme_id: str,
    *,
    overwrite: bool,
) -> Path:
    destination = install_root / theme_id
    collisions = [
        child
        for child in install_root.iterdir()
        if child.name.casefold() == theme_id.casefold()
    ]
    if not collisions:
        return destination
    exact = [child for child in collisions if child.name == theme_id]
    if overwrite and len(collisions) == 1 and exact:
        existing = exact[0]
        if existing.is_symlink() or not existing.is_dir():
            raise InstallError(
                "INVALID_EXISTING_INSTALLATION",
                "existing installation must be a real directory",
                existing,
            )
        return destination
    raise InstallError(
        "INSTALL_DESTINATION_EXISTS",
        f"theme installation collides with existing entry: {collisions[0].name}",
        collisions[0],
    )


def _copy_theme(source: Path, staging: Path) -> None:
    try:
        shutil.copy2(source / "index.theme", staging / "index.theme")
        shutil.copy2(
            source / "conversion-report.json",
            staging / "conversion-report.json",
        )
        shutil.copytree(
            source / "cursors",
            staging / "cursors",
            symlinks=True,
        )
    except OSError as exc:
        raise InstallError(
            "INSTALL_COPY_FAILED",
            f"could not copy validated theme into installation staging: {exc}",
            staging,
        ) from exc


def _prepare_lookup_alias(home: Path, destination: Path) -> Path | None:
    """Expose an XDG installation to legacy libXcursor without global settings."""

    legacy_root = resolve_install_directory(home / ".icons")
    if legacy_root == destination.parent:
        return None
    alias = legacy_root / destination.name
    if legacy_root.exists():
        for child in legacy_root.iterdir():
            if child.name.casefold() != alias.name.casefold():
                continue
            if (
                child.name == alias.name
                and child.is_symlink()
                and child.resolve() == destination
            ):
                return None
            raise InstallError(
                "INSTALL_LOOKUP_CONFLICT",
                "legacy Xcursor lookup entry already exists; it was not replaced",
                child,
            )
    try:
        legacy_root.mkdir(parents=True, exist_ok=True)
        alias.symlink_to(destination, target_is_directory=True)
    except OSError as exc:
        raise InstallError(
            "INSTALL_LOOKUP_ALIAS_FAILED",
            f"could not create user-local Xcursor lookup alias: {exc}",
            alias,
        ) from exc
    return alias


def _publish_installation(staging: Path, destination: Path, *, overwrite: bool) -> Path:
    backup: Path | None = None
    try:
        if destination.exists():
            if not overwrite:
                raise InstallError(
                    "INSTALL_DESTINATION_EXISTS",
                    "installation destination already exists",
                    destination,
                )
            backup = destination.with_name(
                f".cursor-theme.install-backup-{uuid.uuid4().hex}"
            )
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except BaseException:
            if backup is not None:
                os.replace(backup, destination)
            raise
        if backup is not None:
            try:
                shutil.rmtree(backup)
            except BaseException as exc:
                try:
                    os.replace(destination, staging)
                    os.replace(backup, destination)
                except BaseException as rollback_exc:
                    raise InstallError(
                        "INSTALL_ROLLBACK_FAILED",
                        f"could not restore the previous installation: {rollback_exc}",
                        destination,
                    ) from rollback_exc
                if isinstance(exc, KeyboardInterrupt):
                    raise
                raise InstallError(
                    "INSTALL_PUBLICATION_FAILED",
                    f"could not remove backup; previous installation restored: {exc}",
                    destination,
                ) from exc
    except InstallError:
        raise
    except OSError as exc:
        raise InstallError(
            "INSTALL_PUBLICATION_FAILED",
            f"could not atomically publish installed theme: {exc}",
            destination,
        ) from exc
    return destination


def _cleanup_staging(staging: Path) -> None:
    if not staging.exists():
        return
    if staging.is_symlink() or not staging.is_dir():
        raise InstallError(
            "INSTALL_CLEANUP_FAILED",
            "refused to clean installation staging after its type changed",
            staging,
        )
    try:
        shutil.rmtree(staging)
    except OSError as exc:
        raise InstallError(
            "INSTALL_CLEANUP_FAILED",
            f"could not remove installation staging: {exc}",
            staging,
        ) from exc


def install_theme(
    theme_directory: str | os.PathLike[str],
    destination: str | os.PathLike[str] | None = None,
    *,
    overwrite: bool = False,
    home_directory: str | os.PathLike[str] | None = None,
    environment: Mapping[str, str] | None = None,
) -> Path:
    """Validate and atomically install one theme without activating it."""

    requested_theme = Path(theme_directory).expanduser()
    validation = validate_theme(requested_theme)
    if not validation.valid:
        raise InstallError(
            "THEME_VALIDATION_FAILED",
            "theme failed validation and was not installed",
            validation.theme,
            validation.diagnostics,
        )
    source = validation.theme
    theme_id = _read_theme_id(source)
    install_root = resolve_install_directory(
        destination,
        home_directory=home_directory,
        environment=environment,
    )
    try:
        install_root.relative_to(source)
    except ValueError:
        pass
    else:
        raise InstallError(
            "INSTALL_DIRECTORY_INSIDE_THEME",
            "install directory must not be inside the source theme",
            install_root,
        )

    install_root_existed = install_root.exists()
    try:
        install_root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise InstallError(
            "INSTALL_DIRECTORY_CREATION_FAILED",
            f"could not create user-local icon directory: {exc}",
            install_root,
        ) from exc

    staging: Path | None = None
    lookup_alias: Path | None = None
    success = False
    try:
        destination_path = _preflight_destination(
            install_root,
            theme_id,
            overwrite=overwrite,
        )
        if destination_path.resolve() == source:
            raise InstallError(
                "SOURCE_IS_INSTALL_DESTINATION",
                "source theme is already the requested installation",
                source,
            )
        if destination is None:
            environ = os.environ if environment is None else environment
            lookup_alias = _prepare_lookup_alias(
                _resolve_home(home_directory, environ),
                destination_path,
            )
        try:
            staging = Path(
                tempfile.mkdtemp(
                    prefix=".cursor-theme.install-staging-",
                    dir=install_root,
                )
            ).resolve()
        except OSError as exc:
            raise InstallError(
                "INSTALL_STAGING_CREATION_FAILED",
                f"could not create installation staging: {exc}",
                install_root,
            ) from exc

        _copy_theme(source, staging)
        staged_validation = validate_theme(staging)
        if not staged_validation.valid:
            raise InstallError(
                "INSTALLED_COPY_VALIDATION_FAILED",
                "copied theme failed validation before installation publication",
                staging,
                staged_validation.diagnostics,
            )
        installed = _publish_installation(
            staging,
            destination_path,
            overwrite=overwrite,
        )
        staging = None
        success = True
        return installed
    finally:
        if not success and lookup_alias is not None:
            # Delete only the exact symlink created by this operation.
            if lookup_alias.is_symlink() and lookup_alias.resolve() == destination_path:
                lookup_alias.unlink()
        if staging is not None:
            _cleanup_staging(staging)
        if not success and not install_root_existed:
            try:
                install_root.rmdir()
            except OSError:
                pass
