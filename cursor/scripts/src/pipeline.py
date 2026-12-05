"""Safe single-set orchestration with owned staging and validated publication."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from .converter import convert_role_files
from .cursor_metadata import inspect_windows_cursor
from .discovery import discover_cursor_sets
from .inf_parser import parse_inf
from .mapping import build_alias_plan, load_mapping, resolve_roles
from .models import (
    BatchConversionResult,
    BatchSetResult,
    ConversionResult,
    CursorRole,
    CursorSet,
    Diagnostic,
    DiagnosticSeverity,
)
from .resizer import resize_cursor
from .sizing import RESIZE_FILTERS, resize_factor
from .theme import (
    ConversionReportEntry,
    create_aliases,
    is_safe_theme_id,
    write_conversion_report,
    write_index_theme,
)
from .validation import REQUIRED_ROLES, ThemeValidationResult, validate_theme


class PipelineError(RuntimeError):
    """An expected orchestration or publication failure with a stable code."""

    def __init__(self, code: str, message: str, path: Path | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.path = path


@dataclass(frozen=True, slots=True)
class _StagingOwner:
    token: str
    theme_id: str
    staging_path: Path


@dataclass(frozen=True, slots=True)
class _BatchPlan:
    cursor_set: CursorSet
    display_name: str
    theme_id: str


class _ValidationFailure(PipelineError):
    def __init__(self, result: ThemeValidationResult) -> None:
        super().__init__(
            "VALIDATION_FAILED",
            "staged theme failed independent validation",
            result.theme,
        )
        self.validation_diagnostics = result.diagnostics


_STAGING_SUFFIX = ".owner.json"


def _error(code: str, message: str, path: Path | None = None) -> Diagnostic:
    return Diagnostic(
        severity=DiagnosticSeverity.ERROR,
        code=code,
        message=message,
        path=path,
    )


def _warning(code: str, message: str, path: Path | None = None) -> Diagnostic:
    return Diagnostic(
        severity=DiagnosticSeverity.WARNING,
        code=code,
        message=message,
        path=path,
    )


def _staging_marker_path(staging: Path) -> Path:
    return staging.with_name(staging.name + _STAGING_SUFFIX)


def _read_staging_owner(staging: Path) -> _StagingOwner:
    marker = _staging_marker_path(staging)
    if marker.is_symlink() or not marker.is_file():
        raise PipelineError(
            "UNOWNED_STAGING_DIRECTORY",
            "staging directory has no valid ownership marker",
            staging,
        )
    try:
        raw = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PipelineError(
            "UNOWNED_STAGING_DIRECTORY",
            f"staging ownership marker is invalid: {exc}",
            marker,
        ) from exc
    if not isinstance(raw, dict):
        raise PipelineError(
            "UNOWNED_STAGING_DIRECTORY",
            "staging ownership marker must be an object",
            marker,
        )
    token = raw.get("token")
    theme_id = raw.get("theme_id")
    marker_path = raw.get("staging_path")
    if (
        raw.get("schema_version") != 1
        or not isinstance(token, str)
        or not token
        or not is_safe_theme_id(theme_id)
        or marker_path != str(staging)
    ):
        raise PipelineError(
            "UNOWNED_STAGING_DIRECTORY",
            "staging ownership marker does not match its directory",
            marker,
        )
    return _StagingOwner(token=token, theme_id=theme_id, staging_path=staging)


def _resolve_output_directory(path: str | os.PathLike[str]) -> Path:
    requested = Path(path).expanduser()
    if requested.is_symlink():
        raise PipelineError(
            "UNSAFE_OUTPUT_DIRECTORY",
            "output directory must not be a symlink",
            requested,
        )
    if requested.exists():
        if not requested.is_dir():
            raise PipelineError(
                "INVALID_OUTPUT_DIRECTORY",
                "output path is not a directory",
                requested,
            )
        return requested.resolve()
    parent = requested.parent.resolve()
    if not parent.exists() or not parent.is_dir():
        raise PipelineError(
            "INVALID_OUTPUT_DIRECTORY",
            "output parent directory does not exist",
            parent,
        )
    return parent / requested.name


def create_staging_directory(
    output_directory: str | os.PathLike[str],
    theme_id: str,
) -> Path:
    """Create a uniquely marked staging directory on the publication filesystem."""

    if not is_safe_theme_id(theme_id):
        raise PipelineError("UNSAFE_THEME_ID", f"unsafe theme ID: {theme_id!r}")
    output_root = _resolve_output_directory(output_directory)
    created_output_root = False
    if not output_root.exists():
        try:
            output_root.mkdir()
            created_output_root = True
        except OSError as exc:
            raise PipelineError(
                "OUTPUT_DIRECTORY_CREATION_FAILED",
                f"could not create output directory: {exc}",
                output_root,
            ) from exc

    staging: Path | None = None
    marker: Path | None = None
    try:
        staging = Path(
            tempfile.mkdtemp(prefix=".cursor-theme.staging-", dir=output_root)
        ).resolve()
        token = uuid.uuid4().hex
        marker = _staging_marker_path(staging)
        marker.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "token": token,
                    "theme_id": theme_id,
                    "staging_path": str(staging),
                },
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        if marker is not None:
            try:
                marker.unlink()
            except FileNotFoundError:
                pass
        if staging is not None:
            try:
                staging.rmdir()
            except OSError:
                pass
        if created_output_root:
            try:
                output_root.rmdir()
            except OSError:
                pass
        raise PipelineError(
            "STAGING_CREATION_FAILED",
            f"could not create owned staging directory: {exc}",
            output_root,
        ) from exc
    return staging


def _cleanup_owned_staging(staging: Path, token: str) -> None:
    owner = _read_staging_owner(staging)
    if owner.token != token:
        raise PipelineError(
            "STAGING_OWNERSHIP_MISMATCH",
            "refused to clean staging directory owned by another operation",
            staging,
        )
    marker = _staging_marker_path(staging)
    if staging.exists():
        if staging.is_symlink() or not staging.is_dir():
            raise PipelineError(
                "UNSAFE_STAGING_DIRECTORY",
                "refused to recursively clean a non-directory or symlink",
                staging,
            )
        try:
            shutil.rmtree(staging)
        except OSError as exc:
            raise PipelineError(
                "STAGING_CLEANUP_FAILED",
                f"could not remove owned staging directory: {exc}",
                staging,
            ) from exc
    try:
        marker.unlink()
    except OSError as exc:
        raise PipelineError(
            "STAGING_CLEANUP_FAILED",
            f"could not remove staging ownership marker: {exc}",
            marker,
        ) from exc


def publish_theme(
    staging_directory: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    *,
    overwrite: bool = False,
) -> Path:
    """Atomically publish an owned staged theme, rolling back replacement failures."""

    requested_staging = Path(staging_directory).expanduser()
    if requested_staging.is_symlink():
        raise PipelineError(
            "INVALID_STAGING_DIRECTORY",
            "staging path must not be a symlink",
            requested_staging,
        )
    staging = requested_staging.resolve()
    if not staging.is_dir():
        raise PipelineError(
            "INVALID_STAGING_DIRECTORY",
            "staging path is missing, is a symlink, or is not a directory",
            staging,
        )
    owner = _read_staging_owner(staging)
    requested_destination = Path(destination).expanduser()
    destination_path = requested_destination.parent.resolve() / requested_destination.name
    if destination_path.parent != staging.parent:
        raise PipelineError(
            "CROSS_DIRECTORY_PUBLICATION",
            "staging and destination must have the same parent for atomic publication",
            destination_path,
        )
    if destination_path.name != owner.theme_id:
        raise PipelineError(
            "STAGING_THEME_ID_MISMATCH",
            "staging ownership does not match the destination theme ID",
            destination_path,
        )
    if destination_path.is_symlink():
        raise PipelineError(
            "UNSAFE_EXISTING_DESTINATION",
            "destination must not be a symlink",
            destination_path,
        )
    if destination_path.exists() and not overwrite:
        raise PipelineError(
            "DESTINATION_EXISTS",
            "destination already exists; use explicit overwrite authorization",
            destination_path,
        )
    if destination_path.exists() and not destination_path.is_dir():
        raise PipelineError(
            "INVALID_EXISTING_DESTINATION",
            "existing destination is not a directory",
            destination_path,
        )

    backup: Path | None = None
    try:
        if destination_path.exists():
            backup = destination_path.with_name(
                f".cursor-theme.backup-{uuid.uuid4().hex}"
            )
            os.replace(destination_path, backup)
        try:
            os.replace(staging, destination_path)
        except BaseException:
            if backup is not None:
                os.replace(backup, destination_path)
            raise
        if backup is not None:
            try:
                shutil.rmtree(backup)
            except BaseException as exc:
                try:
                    os.replace(destination_path, staging)
                    os.replace(backup, destination_path)
                except BaseException as rollback_exc:
                    raise PipelineError(
                        "PUBLICATION_ROLLBACK_FAILED",
                        f"could not restore existing destination after cleanup failure: "
                        f"{rollback_exc}",
                        destination_path,
                    ) from rollback_exc
                if isinstance(exc, KeyboardInterrupt):
                    raise
                raise PipelineError(
                    "PUBLICATION_FAILED",
                    f"could not remove publication backup; existing destination restored: {exc}",
                    destination_path,
                ) from exc
    except PipelineError:
        raise
    except OSError as exc:
        raise PipelineError(
            "PUBLICATION_FAILED",
            f"could not atomically publish theme: {exc}",
            destination_path,
        ) from exc

    marker = _staging_marker_path(staging)
    try:
        marker.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        # The published theme is complete; a stale sidecar cannot reference it
        # because its recorded staging path no longer exists.
        pass
    return destination_path


def _preflight_destination(
    output_root: Path,
    theme_id: str,
    *,
    overwrite: bool,
) -> Path:
    destination = output_root / theme_id
    if not output_root.exists():
        return destination
    collisions = [
        child
        for child in output_root.iterdir()
        if child.name.casefold() == theme_id.casefold()
    ]
    if not collisions:
        return destination
    exact = [child for child in collisions if child.name == theme_id]
    if overwrite and len(collisions) == 1 and exact:
        if exact[0].is_symlink() or not exact[0].is_dir():
            raise PipelineError(
                "INVALID_EXISTING_DESTINATION",
                "overwrite destination must be a real directory",
                exact[0],
            )
        return destination
    raise PipelineError(
        "DESTINATION_EXISTS",
        f"theme ID collides with existing output: {collisions[0].name}",
        collisions[0],
    )


def convert_set(
    input_directory: str | os.PathLike[str],
    display_name: str,
    output_directory: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    mapping_path: str | os.PathLike[str] | None = None,
    use_symlinks: bool = True,
    theme_id: str | None = None,
) -> ConversionResult:
    """Publish a validated theme under the source directory's exact name.

    The display name only controls metadata. An explicitly supplied theme ID
    must match the source folder so single and batch conversion agree.
    """

    source = Path(input_directory).expanduser()
    diagnostics: list[Diagnostic] = []
    staging: Path | None = None
    staging_token: str | None = None
    output_root: Path | None = None
    output_root_existed = True
    destination: Path | None = None
    phase = "preflight"
    success = False
    converted_roles: tuple[CursorRole, ...] = ()

    try:
        if not source.exists() or not source.is_dir():
            raise PipelineError(
                "INVALID_INPUT_DIRECTORY",
                "input cursor-set directory does not exist",
                source,
            )
        source = source.resolve()
        if theme_id is None:
            theme_id = source.name
        if not is_safe_theme_id(theme_id):
            raise PipelineError(
                "UNSAFE_THEME_ID",
                f"unsafe source folder name: {theme_id!r}",
                source,
            )
        if theme_id != source.name:
            raise PipelineError(
                "THEME_ID_MISMATCH",
                "theme ID must match the source folder name exactly",
                source,
            )
        output_root = _resolve_output_directory(output_directory)
        output_root_existed = output_root.exists()
        try:
            output_root.relative_to(source)
        except ValueError:
            pass
        else:
            raise PipelineError(
                "OUTPUT_INSIDE_SOURCE",
                "output directory must not be inside the source cursor set",
                output_root,
            )
        destination = _preflight_destination(output_root, theme_id, overwrite=overwrite)

        phase = "discovery"
        cursor_sets = discover_cursor_sets(source)
        if len(cursor_sets) != 1 or cursor_sets[0].root != source:
            raise PipelineError(
                "EXPECTED_SINGLE_CURSOR_SET",
                f"input must contain exactly one cursor set at its root; found {len(cursor_sets)}",
                source,
            )
        cursor_set = cursor_sets[0]

        phase = "mapping"
        config = load_mapping(mapping_path)
        inf_roles = None
        if cursor_set.inf_path is not None:
            phase = "INF parsing"
            parsed_inf = parse_inf(cursor_set.inf_path)
            inf_roles = parsed_inf.roles
        else:
            diagnostics.append(
                _warning(
                    "INF_NOT_FOUND",
                    "install.inf is absent; using reported filename-based role fallback",
                    cursor_set.root,
                )
            )
        phase = "role resolution"
        resolution = resolve_roles(cursor_set, config, inf_roles)
        diagnostics.extend(resolution.diagnostics)
        if any(item.severity is DiagnosticSeverity.ERROR for item in resolution.diagnostics):
            raise PipelineError(
                "ROLE_RESOLUTION_FAILED",
                "one or more cursor roles could not be resolved safely",
                source,
            )
        missing_required = [role for role in REQUIRED_ROLES if role not in resolution.roles]
        if missing_required:
            raise PipelineError(
                "MISSING_REQUIRED_ROLES",
                "required roles are unresolved: "
                + ", ".join(role.value for role in missing_required),
                source,
            )
        source_owners: dict[Path, CursorRole] = {}
        for role, role_source in resolution.roles.items():
            normalized_source = role_source.resolve()
            if normalized_source in source_owners:
                raise PipelineError(
                    "SOURCE_ROLE_COLLISION",
                    f"source file is assigned to both {source_owners[normalized_source].value} "
                    f"and {role.value}",
                    normalized_source,
                )
            source_owners[normalized_source] = role
        unassigned = [
            path for path in cursor_set.cursor_files if path.resolve() not in source_owners
        ]
        if unassigned:
            raise PipelineError(
                "UNACCOUNTED_SOURCE_FILES",
                "source cursors have no unique role assignment: "
                + ", ".join(path.name for path in unassigned),
                source,
            )

        phase = "source inspection"
        source_metadata = {
            path.resolve(): inspect_windows_cursor(path) for path in cursor_set.cursor_files
        }
        alias_plan = build_alias_plan(resolution.roles, config)

        phase = "staging creation"
        staging = create_staging_directory(output_root, theme_id)
        staging_owner = _read_staging_owner(staging)
        staging_token = staging_owner.token

        phase = "theme metadata packaging"
        write_index_theme(staging, display_name)
        output_names = {
            role: config.roles[role].canonical for role in resolution.roles
        }

        phase = "cursor conversion"
        converted = convert_role_files(
            resolution.roles,
            staging / "cursors",
            output_names=output_names,
        )
        converted_roles = tuple(role for role in CursorRole if role in converted)

        phase = "alias packaging"
        create_aliases(
            staging / "cursors",
            alias_plan.aliases,
            use_symlinks=use_symlinks,
        )

        phase = "report packaging"
        entries = tuple(
            ConversionReportEntry(
                source=resolution.roles[role],
                success=True,
                role=role,
                canonical_name=config.roles[role].canonical,
                output=converted[role],
                aliases=config.roles[role].aliases,
                custom=config.roles[role].custom,
                metadata=source_metadata[resolution.roles[role].resolve()],
            )
            for role in CursorRole
            if role in resolution.roles
        )
        write_conversion_report(
            staging,
            theme_id=theme_id,
            display_name=display_name,
            source_root=cursor_set.root,
            source_files=cursor_set.cursor_files,
            entries=entries,
            diagnostics=resolution.diagnostics,
        )

        phase = "validation"
        validation = validate_theme(staging, mapping=config)
        if not validation.valid:
            raise _ValidationFailure(validation)
        diagnostics.extend(validation.diagnostics)

        phase = "publication"
        published = publish_theme(staging, destination, overwrite=overwrite)
        staging = None
        staging_token = None
        destination = published
        success = True
    except KeyboardInterrupt:
        raise
    except _ValidationFailure as exc:
        diagnostics.extend(exc.validation_diagnostics)
        diagnostics.append(_error(exc.code, str(exc), exc.path))
    except PipelineError as exc:
        diagnostics.append(_error(exc.code, str(exc), exc.path))
    except Exception as exc:
        code = re.sub(r"[^A-Z0-9]+", "_", phase.upper()).strip("_") + "_FAILED"
        diagnostics.append(
            _error(code, f"{phase} failed: {exc}", staging or source)
        )
    finally:
        if staging is not None and staging_token is not None:
            try:
                _cleanup_owned_staging(staging, staging_token)
            except PipelineError as exc:
                diagnostics.append(_error(exc.code, str(exc), exc.path))
        if not success and output_root is not None and not output_root_existed:
            try:
                output_root.rmdir()
            except OSError:
                pass

    return ConversionResult(
        source=source,
        output=destination if success else None,
        success=success,
        converted_roles=converted_roles if success else (),
        diagnostics=tuple(diagnostics),
    )


def resize_theme(
    input_directory: str | os.PathLike[str],
    output_directory: str | os.PathLike[str],
    *,
    scale: float | None = None,
    size: int | None = None,
    filter_name: str = "bilinear",
    overwrite: bool = False,
) -> ConversionResult:
    """Resize an existing generated theme using staged, validated publication."""

    source = Path(input_directory).expanduser()
    diagnostics: list[Diagnostic] = []
    staging: Path | None = None
    token: str | None = None
    output_root: Path | None = None
    output_root_existed = True
    destination: Path | None = None
    success = False
    roles: tuple[CursorRole, ...] = ()
    try:
        validation = validate_theme(source)
        if not validation.valid:
            diagnostics.extend(validation.diagnostics)
            raise PipelineError("INVALID_RESIZE_INPUT", "input theme failed validation", source)
        source = validation.theme
        if filter_name not in RESIZE_FILTERS:
            raise ValueError(f"unsupported resize filter: {filter_name!r}")
        resize_factor(next(iter(validation.cursors.values())), scale=scale, size=size)
        report = json.loads((source / "conversion-report.json").read_text(encoding="utf-8"))
        theme_id = report["theme"]["id"]
        output_root = _resolve_output_directory(output_directory)
        output_root_existed = output_root.exists()
        destination = output_root / theme_id
        if output_root.is_relative_to(source) or (
            destination != source and source.is_relative_to(destination)
        ):
            raise PipelineError(
                "RESIZE_OUTPUT_OVERLAPS_INPUT",
                "resize output must not contain or be inside the input theme",
                destination,
            )
        windows_source = Path(report["source"]["root"]).resolve()
        if destination.is_relative_to(windows_source) or windows_source.is_relative_to(destination):
            raise PipelineError(
                "RESIZE_OUTPUT_OVERLAPS_SOURCE",
                "resize output must not replace or be inside the Windows source folder",
                destination,
            )
        destination = _preflight_destination(output_root, theme_id, overwrite=overwrite)
        staging = create_staging_directory(output_root, theme_id)
        token = _read_staging_owner(staging).token
        (staging / "cursors").mkdir()
        shutil.copy2(source / "index.theme", staging / "index.theme")
        for item in report["inputs"]:
            canonical = item["canonical_name"]
            factor = resize_cursor(
                source / "cursors" / canonical,
                staging / "cursors" / canonical,
                scale=scale,
                size=size,
                filter_name=filter_name,
            )
            item.setdefault("transformations", []).append(
                {"type": "resize", "scale": factor, "filter": filter_name}
            )
        for item in report["inputs"]:
            for alias in item["aliases"]:
                source_alias = source / "cursors" / alias
                target_alias = staging / "cursors" / alias
                if source_alias.is_symlink():
                    target_alias.symlink_to(os.readlink(source_alias))
                else:
                    shutil.copy2(staging / "cursors" / item["canonical_name"], target_alias)
        (staging / "conversion-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        resized_validation = validate_theme(staging)
        if not resized_validation.valid:
            raise _ValidationFailure(resized_validation)
        roles = tuple(CursorRole(item["role"]) for item in report["inputs"])
        publish_theme(staging, destination, overwrite=overwrite)
        staging, token = None, None
        success = True
    except KeyboardInterrupt:
        raise
    except _ValidationFailure as exc:
        diagnostics.extend(exc.validation_diagnostics)
        diagnostics.append(_error(exc.code, str(exc), exc.path))
    except PipelineError as exc:
        diagnostics.append(_error(exc.code, str(exc), exc.path))
    except Exception as exc:
        diagnostics.append(_error("RESIZE_FAILED", f"could not resize theme: {exc}", source))
    finally:
        if staging is not None and token is not None:
            try:
                _cleanup_owned_staging(staging, token)
            except PipelineError as exc:
                diagnostics.append(_error(exc.code, str(exc), exc.path))
        if not success and output_root is not None and not output_root_existed:
            try:
                output_root.rmdir()
            except OSError:
                pass
    return ConversionResult(
        source=source,
        output=destination if success else None,
        success=success,
        converted_roles=roles if success else (),
        diagnostics=tuple(diagnostics),
    )


def _batch_display_name(cursor_set: CursorSet) -> str:
    if cursor_set.inf_path is None:
        return cursor_set.name
    try:
        return parse_inf(cursor_set.inf_path).scheme_name
    except Exception:
        # convert_set() will parse the same INF and return the actionable error.
        # The directory name provides a stable identity for that failed item.
        return cursor_set.name


def _plan_batch(cursor_sets: tuple[CursorSet, ...]) -> tuple[_BatchPlan, ...]:
    plans: list[_BatchPlan] = []
    used_ids: dict[str, Path] = {}
    for cursor_set in cursor_sets:
        theme_id = cursor_set.root.name
        if not is_safe_theme_id(theme_id):
            raise PipelineError(
                "UNSAFE_THEME_ID",
                f"unsafe source folder name: {theme_id!r}",
                cursor_set.root,
            )
        normalized = theme_id.casefold()
        if normalized in used_ids:
            raise PipelineError(
                "BATCH_THEME_ID_COLLISION",
                f"source folder names collide: {used_ids[normalized]} and "
                f"{cursor_set.root}; use unique source folder names",
                cursor_set.root,
            )
        used_ids[normalized] = cursor_set.root
        plans.append(
            _BatchPlan(
                cursor_set=cursor_set,
                display_name=_batch_display_name(cursor_set),
                theme_id=theme_id,
            )
        )
    return tuple(plans)


def convert_batch(
    input_directory: str | os.PathLike[str],
    output_directory: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    mapping_path: str | os.PathLike[str] | None = None,
    use_symlinks: bool = True,
) -> BatchConversionResult:
    """Convert every discovered set independently and return a complete summary."""

    requested_source = Path(input_directory).expanduser()
    requested_output = Path(output_directory).expanduser()
    diagnostics: list[Diagnostic] = []
    items: list[BatchSetResult] = []
    source = requested_source
    output = requested_output

    try:
        if not requested_source.exists() or not requested_source.is_dir():
            raise PipelineError(
                "INVALID_BATCH_INPUT",
                "batch input directory does not exist or is not a directory",
                requested_source,
            )
        source = requested_source.resolve()
        output = _resolve_output_directory(requested_output)
        try:
            output.relative_to(source)
        except ValueError:
            pass
        else:
            raise PipelineError(
                "OUTPUT_INSIDE_BATCH_SOURCE",
                "batch output directory must not be inside the source collection",
                output,
            )

        cursor_sets = discover_cursor_sets(source)
        if not cursor_sets:
            diagnostics.append(
                _error(
                    "NO_CURSOR_SETS",
                    "no Windows cursor sets were discovered",
                    source,
                )
            )
            return BatchConversionResult(
                source=source,
                output=output,
                diagnostics=tuple(diagnostics),
            )
        plans = _plan_batch(cursor_sets)
    except KeyboardInterrupt:
        raise
    except PipelineError as exc:
        diagnostics.append(_error(exc.code, str(exc), exc.path))
        return BatchConversionResult(
            source=source,
            output=output,
            diagnostics=tuple(diagnostics),
        )
    except Exception as exc:
        diagnostics.append(
            _error(
                "BATCH_DISCOVERY_FAILED",
                f"could not discover or plan batch conversion: {exc}",
                source,
            )
        )
        return BatchConversionResult(
            source=source,
            output=output,
            diagnostics=tuple(diagnostics),
        )

    for plan in plans:
        try:
            conversion = convert_set(
                plan.cursor_set.root,
                plan.display_name,
                output,
                overwrite=overwrite,
                mapping_path=mapping_path,
                use_symlinks=use_symlinks,
                theme_id=plan.theme_id,
            )
        except KeyboardInterrupt:
            raise
        except Exception as exc:
            conversion = ConversionResult(
                source=plan.cursor_set.root,
                output=None,
                success=False,
                diagnostics=(
                    _error(
                        "BATCH_SET_FAILED",
                        f"unexpected isolated set failure: {exc}",
                        plan.cursor_set.root,
                    ),
                ),
            )
        items.append(
            BatchSetResult(
                source=plan.cursor_set.root,
                display_name=plan.display_name,
                theme_id=plan.theme_id,
                source_count=len(plan.cursor_set.cursor_files),
                conversion=conversion,
            )
        )

    return BatchConversionResult(
        source=source,
        output=output,
        sets=tuple(items),
        diagnostics=tuple(diagnostics),
    )
