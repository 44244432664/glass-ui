"""Safe Xcursor theme metadata, aliases, and conversion reports."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Iterable, Mapping, Sequence

from .models import CursorMetadata, CursorRole, Diagnostic, DiagnosticSeverity


class ThemeError(RuntimeError):
    """Raised when theme naming, assembly, or report data is unsafe."""


@dataclass(frozen=True, slots=True)
class ConversionReportEntry:
    """The conversion outcome and source metadata for one discovered input."""

    source: Path
    success: bool
    role: CursorRole | None = None
    canonical_name: str | None = None
    output: Path | None = None
    aliases: tuple[str, ...] = ()
    custom: bool = False
    metadata: CursorMetadata | None = None
    diagnostics: tuple[Diagnostic, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "source", Path(self.source))
        if self.output is not None:
            object.__setattr__(self, "output", Path(self.output))
        object.__setattr__(self, "aliases", tuple(self.aliases))
        object.__setattr__(self, "diagnostics", tuple(self.diagnostics))
        if self.success and (
            self.role is None or self.canonical_name is None or self.output is None
        ):
            raise ValueError(
                "successful report entries require role, canonical_name, and output"
            )
        if not self.success and self.output is not None:
            raise ValueError("failed report entries must not claim a published output")


_SAFE_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
_SAFE_THEME_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_MAX_THEME_ID_LENGTH = 80
_DEFAULT_COMMENT = "Converted Windows cursor theme"
_DEFAULT_EXAMPLE = "default"
_DEFAULT_FALLBACK = "Adwaita"


def _single_line(value: str, field: str) -> str:
    if not isinstance(value, str):
        raise ThemeError(f"{field} must be text")
    normalized = value.strip()
    if not normalized:
        raise ThemeError(f"{field} must not be empty")
    if any(character in normalized for character in ("\0", "\r", "\n")):
        raise ThemeError(f"{field} must be a single line")
    return normalized


def _safe_filename(value: str, field: str) -> str:
    if not isinstance(value, str) or not _SAFE_FILENAME.fullmatch(value):
        raise ThemeError(f"unsafe {field}: {value!r}")
    return value


def is_safe_theme_id(value: object) -> bool:
    """Accept an unchanged source folder name as one Xcursor theme component."""

    return (
        isinstance(value, str)
        and bool(value.strip())
        and value not in {".", ".."}
        and not any(
            character in "/\\:" or ord(character) < 32 or ord(character) == 127
            for character in value
        )
    )


def make_theme_id(
    display_name: str,
    *,
    existing_ids: Iterable[str | os.PathLike[str]] = (),
) -> str:
    """Create a stable path-safe ID and reject normalization collisions."""

    name = _single_line(display_name, "theme display name")
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii").casefold()
    theme_id = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    digest = hashlib.sha256(
        unicodedata.normalize("NFC", name).casefold().encode("utf-8")
    ).hexdigest()[:12]
    if not theme_id:
        theme_id = f"cursor-theme-{digest}"
    elif len(theme_id) > _MAX_THEME_ID_LENGTH:
        prefix_length = _MAX_THEME_ID_LENGTH - len(digest) - 1
        theme_id = f"{theme_id[:prefix_length].rstrip('-')}-{digest}"

    if not _SAFE_THEME_ID.fullmatch(theme_id) or len(theme_id) > _MAX_THEME_ID_LENGTH:
        raise ThemeError(f"could not create a safe theme ID from {display_name!r}")

    existing = {
        (item.name if isinstance(item, Path) else os.fspath(item)).casefold()
        for item in existing_ids
    }
    if theme_id.casefold() in existing:
        raise ThemeError(
            f"theme ID collision: {display_name!r} normalizes to existing ID {theme_id!r}"
        )
    return theme_id


def _resolve_theme_directory(theme_directory: str | os.PathLike[str]) -> Path:
    requested = Path(theme_directory).expanduser()
    if requested.exists() and not requested.is_dir():
        raise ThemeError(f"theme path is not a directory: {requested}")
    if not requested.exists():
        parent = requested.parent.resolve()
        if not parent.exists() or not parent.is_dir():
            raise ThemeError(f"theme parent directory does not exist: {parent}")
        try:
            requested.mkdir()
        except OSError as exc:
            raise ThemeError(f"could not create theme directory {requested}: {exc}") from exc
    return requested.resolve()


def _write_atomic_text(path: Path, text: str, *, overwrite: bool) -> Path:
    if path.exists() or path.is_symlink():
        if path.is_dir():
            raise ThemeError(f"output path is a directory: {path}")
        if not overwrite:
            raise ThemeError(f"output already exists: {path}")

    temporary_path: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temporary_path, path)
        else:
            os.link(temporary_path, path)
            temporary_path.unlink()
        temporary_path = None
    except OSError as exc:
        raise ThemeError(f"could not write {path}: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
    return path


def write_index_theme(
    theme_directory: str | os.PathLike[str],
    display_name: str,
    *,
    comment: str = _DEFAULT_COMMENT,
    example: str = _DEFAULT_EXAMPLE,
    fallback_theme: str = _DEFAULT_FALLBACK,
    overwrite: bool = False,
) -> Path:
    """Create the theme/cursors structure and write freedesktop metadata."""

    name = _single_line(display_name, "theme display name")
    description = _single_line(comment, "theme comment")
    example_name = _safe_filename(example, "example cursor name")
    fallback = _safe_filename(fallback_theme, "fallback theme name")
    theme_root = _resolve_theme_directory(theme_directory)
    cursors = theme_root / "cursors"
    if cursors.exists() and not cursors.is_dir():
        raise ThemeError(f"cursor path is not a directory: {cursors}")
    try:
        cursors.mkdir(exist_ok=True)
    except OSError as exc:
        raise ThemeError(f"could not create cursor directory {cursors}: {exc}") from exc

    content = (
        "[Icon Theme]\n"
        f"Name={name}\n"
        f"Comment={description}\n"
        f"Example={example_name}\n"
        f"Inherits={fallback}\n"
    )
    return _write_atomic_text(theme_root / "index.theme", content, overwrite=overwrite)


def create_aliases(
    cursor_directory: str | os.PathLike[str],
    aliases: Mapping[str, str],
    *,
    use_symlinks: bool = True,
) -> Mapping[str, Path]:
    """Create relative aliases, or explicit copy fallbacks, without merging names."""

    directory = Path(cursor_directory).expanduser().resolve()
    if not directory.exists() or not directory.is_dir():
        raise ThemeError(f"cursor directory does not exist: {directory}")

    existing_names: dict[str, str] = {}
    for child in directory.iterdir():
        normalized = child.name.casefold()
        if normalized in existing_names:
            raise ThemeError(
                f"existing cursor name collision: {existing_names[normalized]!r} and {child.name!r}"
            )
        existing_names[normalized] = child.name

    planned: list[tuple[str, str, Path, Path]] = []
    planned_names: dict[str, str] = {}
    for alias, target in sorted(aliases.items(), key=lambda item: (item[0].casefold(), item[0])):
        alias_name = _safe_filename(alias, "alias name")
        target_name = _safe_filename(target, "canonical target name")
        normalized_alias = alias_name.casefold()
        if normalized_alias in existing_names:
            raise ThemeError(
                f"alias name collision: {alias_name!r} conflicts with existing "
                f"{existing_names[normalized_alias]!r}"
            )
        if normalized_alias in planned_names:
            raise ThemeError(
                f"alias name collision: {alias_name!r} conflicts with "
                f"{planned_names[normalized_alias]!r}"
            )
        target_path = directory / target_name
        if not target_path.exists() or not target_path.is_file() or target_path.is_symlink():
            raise ThemeError(f"canonical alias target is missing or is not a file: {target_path}")
        alias_path = directory / alias_name
        planned_names[normalized_alias] = alias_name
        planned.append((alias_name, target_name, alias_path, target_path))

    created: dict[str, Path] = {}
    try:
        for alias_name, target_name, alias_path, target_path in planned:
            if use_symlinks:
                alias_path.symlink_to(target_name)
            else:
                shutil.copyfile(target_path, alias_path)
            created[alias_name] = alias_path
    except OSError as exc:
        for created_path in created.values():
            try:
                created_path.unlink()
            except FileNotFoundError:
                pass
        mode = "symlink" if use_symlinks else "copy"
        raise ThemeError(f"could not create cursor alias using {mode} mode: {exc}") from exc
    return MappingProxyType(created)


def _relative_source(path: Path, source_root: Path) -> str:
    try:
        return path.relative_to(source_root).as_posix()
    except ValueError as exc:
        raise ThemeError(f"source input escapes source root {source_root}: {path}") from exc


def _diagnostic_json(diagnostic: Diagnostic, source_root: Path) -> dict[str, object]:
    path: str | None = None
    if diagnostic.path is not None:
        resolved = Path(diagnostic.path).expanduser().resolve()
        try:
            path = resolved.relative_to(source_root).as_posix()
        except ValueError:
            path = str(resolved)
    return {
        "severity": diagnostic.severity.value,
        "code": diagnostic.code,
        "message": diagnostic.message,
        "path": path,
        "hint": diagnostic.hint,
    }


def _metadata_json(metadata: CursorMetadata | None) -> dict[str, object] | None:
    if metadata is None:
        return None
    return {
        "format": metadata.format,
        "frame_count": metadata.frame_count,
        "step_count": metadata.step_count,
        "playback_order": list(metadata.playback_order),
        "delays_ms": list(metadata.delays_ms),
        "images": [
            {
                "width": frame.width,
                "height": frame.height,
                "hotspot_x": frame.hotspot_x,
                "hotspot_y": frame.hotspot_y,
                "nominal_size": frame.nominal_size,
                "source_frame_index": frame.sequence_index,
                "image_index": frame.image_index,
            }
            for frame in metadata.frames
        ],
    }


def _validate_report_names(entries: Sequence[ConversionReportEntry]) -> None:
    owners: dict[str, Path] = {}
    for entry in entries:
        names: tuple[str, ...]
        if entry.canonical_name is None:
            names = entry.aliases
        else:
            names = (entry.canonical_name, *entry.aliases)
        local: set[str] = set()
        for name in names:
            safe_name = _safe_filename(name, "reported cursor name")
            normalized = safe_name.casefold()
            if normalized in local:
                raise ThemeError(f"duplicate cursor name in report entry: {safe_name!r}")
            local.add(normalized)
            if normalized in owners and owners[normalized] != entry.source:
                raise ThemeError(
                    f"reported cursor name collision: {safe_name!r} belongs to both "
                    f"{owners[normalized]} and {entry.source}"
                )
            owners[normalized] = entry.source


def write_conversion_report(
    theme_directory: str | os.PathLike[str],
    *,
    theme_id: str,
    display_name: str,
    source_root: str | os.PathLike[str],
    source_files: Sequence[str | os.PathLike[str]],
    entries: Sequence[ConversionReportEntry],
    comment: str = _DEFAULT_COMMENT,
    example: str = _DEFAULT_EXAMPLE,
    fallback_theme: str = _DEFAULT_FALLBACK,
    diagnostics: Sequence[Diagnostic] = (),
    overwrite: bool = False,
) -> Path:
    """Write a deterministic, complete, versioned conversion report."""

    if not is_safe_theme_id(theme_id):
        raise ThemeError(f"unsafe theme ID: {theme_id!r}")
    name = _single_line(display_name, "theme display name")
    description = _single_line(comment, "theme comment")
    example_name = _safe_filename(example, "example cursor name")
    fallback = _safe_filename(fallback_theme, "fallback theme name")
    theme_root = Path(theme_directory).expanduser().resolve()
    cursor_directory = theme_root / "cursors"
    if not theme_root.is_dir() or not cursor_directory.is_dir():
        raise ThemeError(f"theme directory structure is incomplete: {theme_root}")
    root = Path(source_root).expanduser().resolve()
    if not root.is_dir():
        raise ThemeError(f"source root is not a directory: {root}")

    ordered_sources = sorted(
        (Path(path).expanduser().resolve() for path in source_files),
        key=lambda path: (_relative_source(path, root).casefold(), _relative_source(path, root)),
    )
    if len(ordered_sources) != len(set(ordered_sources)):
        raise ThemeError("source file list contains duplicate paths")

    entries_by_source: dict[Path, ConversionReportEntry] = {}
    for entry in entries:
        source = entry.source.expanduser().resolve()
        if source not in ordered_sources:
            raise ThemeError(f"report entry does not correspond to a declared input: {source}")
        if source in entries_by_source:
            raise ThemeError(f"duplicate report entry for source input: {source}")
        if entry.metadata is not None and entry.metadata.source_path.resolve() != source:
            raise ThemeError(f"report metadata source does not match entry source: {source}")
        if entry.canonical_name is not None:
            _safe_filename(entry.canonical_name, "canonical cursor name")
        if entry.success:
            assert entry.output is not None
            assert entry.canonical_name is not None
            output = entry.output.expanduser().resolve()
            if output.parent != cursor_directory or output.name != entry.canonical_name:
                raise ThemeError(f"reported output is outside cursors/ or misnamed: {output}")
            if not output.is_file() or output.is_symlink():
                raise ThemeError(f"reported canonical output is missing or not a file: {output}")
        entries_by_source[source] = entry

    complete_entries: list[ConversionReportEntry] = []
    for source in ordered_sources:
        entry = entries_by_source.get(source)
        if entry is None:
            entry = ConversionReportEntry(
                source=source,
                success=False,
                diagnostics=(
                    Diagnostic(
                        severity=DiagnosticSeverity.ERROR,
                        code="MISSING_CONVERSION_RESULT",
                        message="input has no conversion result",
                        path=source,
                    ),
                ),
            )
        complete_entries.append(entry)
    _validate_report_names(complete_entries)

    inputs: list[dict[str, object]] = []
    for entry in complete_entries:
        source = entry.source.expanduser().resolve()
        output: str | None = None
        if entry.output is not None:
            output = entry.output.expanduser().resolve().relative_to(theme_root).as_posix()
        inputs.append(
            {
                "source": _relative_source(source, root),
                "role": entry.role.value if entry.role is not None else None,
                "custom": entry.custom,
                "status": "converted" if entry.success else "failed",
                "canonical_name": entry.canonical_name,
                "output": output,
                "aliases": list(entry.aliases),
                "source_metadata": _metadata_json(entry.metadata),
                "diagnostics": [
                    _diagnostic_json(item, root) for item in entry.diagnostics
                ],
            }
        )

    report = {
        "schema_version": 1,
        "theme": {
            "id": theme_id,
            "display_name": name,
            "comment": description,
            "example": example_name,
            "inherits": [fallback],
        },
        "source": {"root": str(root)},
        "summary": {
            "input_count": len(inputs),
            "converted_count": sum(entry.success for entry in complete_entries),
            "failed_count": sum(not entry.success for entry in complete_entries),
            "custom_role_count": sum(entry.custom for entry in complete_entries),
        },
        "inputs": inputs,
        "diagnostics": [_diagnostic_json(item, root) for item in diagnostics],
    }
    serialized = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    return _write_atomic_text(
        theme_root / "conversion-report.json", serialized, overwrite=overwrite
    )
