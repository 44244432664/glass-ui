"""Independent structural and source-preservation validation for Xcursor themes."""

from __future__ import annotations

import configparser
import json
import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Mapping, Sequence

from .mapping import MappingConfig, MappingError, load_mapping
from .models import CursorFrame, CursorMetadata, CursorRole, Diagnostic, DiagnosticSeverity
from .sizing import transformed_metadata
from .theme import is_safe_theme_id


class XcursorInspectionError(ValueError):
    """Raised when an Xcursor file is malformed, truncated, or unsupported."""


@dataclass(frozen=True, slots=True)
class ThemeValidationResult:
    """Diagnostics and independently inspected canonical cursors for one theme."""

    theme: Path
    diagnostics: tuple[Diagnostic, ...] = ()
    cursors: Mapping[str, CursorMetadata] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "cursors", MappingProxyType(dict(self.cursors or {})))

    @property
    def valid(self) -> bool:
        return not any(item.severity is DiagnosticSeverity.ERROR for item in self.diagnostics)


@dataclass(frozen=True, slots=True)
class _ReportCursor:
    source: str
    role: CursorRole
    custom: bool
    canonical: str
    output: str
    aliases: tuple[str, ...]
    metadata: CursorMetadata


_FILE_HEADER = struct.Struct("<4sIII")
_TOC_ENTRY = struct.Struct("<III")
_IMAGE_HEADER = struct.Struct("<IIIIIIIII")
_MAGIC = b"Xcur"
_FILE_VERSION = 0x00010000
_IMAGE_TYPE = 0xFFFD0002
_IMAGE_VERSION = 1
_MAX_DIMENSION = 0x7FFF
_SAFE_CURSOR_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
_OPTIONAL_ROLES = frozenset({CursorRole.PIN, CursorRole.PERSON})
REQUIRED_ROLES = tuple(role for role in CursorRole if role not in _OPTIONAL_ROLES)
OPTIONAL_ROLES = tuple(role for role in CursorRole if role in _OPTIONAL_ROLES)


def _diagnostic(
    code: str,
    message: str,
    path: Path | None,
    *,
    severity: DiagnosticSeverity = DiagnosticSeverity.ERROR,
    hint: str | None = None,
) -> Diagnostic:
    return Diagnostic(severity=severity, code=code, message=message, path=path, hint=hint)


def _unpack(data: bytes, layout: struct.Struct, offset: int, context: str) -> tuple[int, ...]:
    if offset < 0 or offset + layout.size > len(data):
        raise XcursorInspectionError(
            f"truncated {context}: need bytes {offset}:{offset + layout.size}, "
            f"file has {len(data)}"
        )
    return layout.unpack_from(data, offset)  # type: ignore[return-value]


def inspect_xcursor(path: str | os.PathLike[str]) -> CursorMetadata:
    """Parse and fully bounds-check one generated Xcursor without external tools."""

    cursor_path = Path(path).expanduser()
    if not cursor_path.exists():
        raise FileNotFoundError(f"Xcursor file not found: {cursor_path}")
    if cursor_path.is_symlink() or not cursor_path.is_file():
        raise XcursorInspectionError(f"Xcursor path is not a canonical regular file: {cursor_path}")
    cursor_path = cursor_path.resolve()
    try:
        data = cursor_path.read_bytes()
    except OSError as exc:
        raise XcursorInspectionError(f"could not read Xcursor {cursor_path}: {exc}") from exc

    if len(data) < _FILE_HEADER.size:
        raise XcursorInspectionError(f"truncated Xcursor file header: {cursor_path}")
    magic, header_size, version, toc_count = _FILE_HEADER.unpack_from(data)
    if magic != _MAGIC:
        raise XcursorInspectionError(f"invalid Xcursor magic: {cursor_path}")
    if header_size < _FILE_HEADER.size or header_size > len(data):
        raise XcursorInspectionError(
            f"invalid Xcursor file header size {header_size}: {cursor_path}"
        )
    if version != _FILE_VERSION:
        raise XcursorInspectionError(
            f"unsupported Xcursor version 0x{version:08x}: {cursor_path}"
        )
    if toc_count == 0:
        raise XcursorInspectionError(f"Xcursor contains no image records: {cursor_path}")
    toc_end = header_size + toc_count * _TOC_ENTRY.size
    if toc_end > len(data):
        raise XcursorInspectionError(
            f"truncated Xcursor table of contents: expected {toc_count} entries: {cursor_path}"
        )

    records: list[tuple[int, int, int, int, int, int, int, bytes]] = []
    ranges: list[tuple[int, int]] = []
    positions: set[int] = set()
    for toc_index in range(toc_count):
        toc_offset = header_size + toc_index * _TOC_ENTRY.size
        chunk_type, nominal_size, position = _TOC_ENTRY.unpack_from(data, toc_offset)
        if chunk_type != _IMAGE_TYPE:
            raise XcursorInspectionError(
                f"unsupported Xcursor chunk type 0x{chunk_type:08x} at TOC entry "
                f"{toc_index}: {cursor_path}"
            )
        if position in positions:
            raise XcursorInspectionError(
                f"duplicate Xcursor chunk position {position}: {cursor_path}"
            )
        positions.add(position)
        if position < toc_end:
            raise XcursorInspectionError(
                f"Xcursor image chunk overlaps the file header or TOC: {cursor_path}"
            )
        values = _unpack(data, _IMAGE_HEADER, position, "Xcursor image header")
        (
            image_header_size,
            actual_type,
            actual_nominal,
            image_version,
            width,
            height,
            hotspot_x,
            hotspot_y,
            delay_ms,
        ) = values
        if image_header_size < _IMAGE_HEADER.size:
            raise XcursorInspectionError(
                f"invalid Xcursor image header size {image_header_size}: {cursor_path}"
            )
        if position + image_header_size > len(data):
            raise XcursorInspectionError(f"truncated extended image header: {cursor_path}")
        if actual_type != chunk_type or actual_nominal != nominal_size:
            raise XcursorInspectionError(
                f"Xcursor TOC does not match image header at entry {toc_index}: {cursor_path}"
            )
        if image_version != _IMAGE_VERSION:
            raise XcursorInspectionError(
                f"unsupported Xcursor image version {image_version}: {cursor_path}"
            )
        if nominal_size == 0:
            raise XcursorInspectionError(f"Xcursor nominal size must be positive: {cursor_path}")
        if not 0 < width <= _MAX_DIMENSION or not 0 < height <= _MAX_DIMENSION:
            raise XcursorInspectionError(
                f"invalid Xcursor image dimensions {width}x{height}: {cursor_path}"
            )
        if hotspot_x >= width or hotspot_y >= height:
            raise XcursorInspectionError(
                f"Xcursor hotspot ({hotspot_x}, {hotspot_y}) is outside "
                f"{width}x{height}: {cursor_path}"
            )
        pixel_start = position + image_header_size
        pixel_size = width * height * 4
        pixel_end = pixel_start + pixel_size
        if pixel_end > len(data):
            raise XcursorInspectionError(
                f"truncated Xcursor pixel data: need {pixel_size} bytes at "
                f"{pixel_start}, file has {len(data)}: {cursor_path}"
            )
        pixels = data[pixel_start:pixel_end]
        for pixel_offset in range(0, len(pixels), 4):
            blue, green, red, alpha = pixels[pixel_offset : pixel_offset + 4]
            if blue > alpha or green > alpha or red > alpha:
                raise XcursorInspectionError(
                    f"Xcursor pixel data is not premultiplied by alpha at image "
                    f"{toc_index}, pixel {pixel_offset // 4}: {cursor_path}"
                )
        ranges.append((position, pixel_end))
        records.append(
            (
                nominal_size,
                width,
                height,
                hotspot_x,
                hotspot_y,
                delay_ms,
                toc_index,
                pixels,
            )
        )

    expected_position = toc_end
    for start, end in sorted(ranges):
        if start != expected_position:
            relation = "overlap" if start < expected_position else "unreferenced gap"
            raise XcursorInspectionError(
                f"Xcursor chunk layout contains an {relation} at byte {start}: {cursor_path}"
            )
        expected_position = end
    if expected_position != len(data):
        raise XcursorInspectionError(
            f"Xcursor has {len(data) - expected_position} trailing unreferenced bytes: {cursor_path}"
        )

    nominal_order: list[int] = []
    occurrence_count: dict[int, int] = {}
    indexed_records: list[tuple[int, tuple[int, int, int, int, int, int, int, bytes]]] = []
    for record in records:
        nominal = record[0]
        if nominal not in occurrence_count:
            nominal_order.append(nominal)
            occurrence_count[nominal] = 0
        sequence_index = occurrence_count[nominal]
        occurrence_count[nominal] += 1
        indexed_records.append((sequence_index, record))
    counts = set(occurrence_count.values())
    if len(counts) != 1:
        details = ", ".join(
            f"{nominal}px={occurrence_count[nominal]}" for nominal in nominal_order
        )
        raise XcursorInspectionError(
            f"Xcursor image sizes have different playback-step counts ({details}): {cursor_path}"
        )
    step_count = next(iter(counts))

    delays: list[int | None] = [None] * step_count
    frames: list[CursorFrame] = []
    image_indexes = {nominal: index for index, nominal in enumerate(nominal_order)}
    for sequence_index, record in indexed_records:
        nominal, width, height, hotspot_x, hotspot_y, delay_ms, _, _ = record
        if delays[sequence_index] is None:
            delays[sequence_index] = delay_ms
        elif delays[sequence_index] != delay_ms:
            raise XcursorInspectionError(
                f"Xcursor image sizes disagree on delay for playback step "
                f"{sequence_index}: {cursor_path}"
            )
        frames.append(
            CursorFrame(
                width=width,
                height=height,
                hotspot_x=hotspot_x,
                hotspot_y=hotspot_y,
                delay_ms=float(delay_ms),
                nominal_size=nominal,
                sequence_index=sequence_index,
                image_index=image_indexes[nominal],
            )
        )
    return CursorMetadata(
        source_path=cursor_path,
        format="xcursor",
        frames=tuple(frames),
        frame_count=step_count,
        step_count=step_count,
        playback_order=tuple(range(step_count)),
        delays_ms=tuple(float(delay) for delay in delays if delay is not None),
    )


def _lexical_path(path: Path) -> Path:
    return Path(os.path.abspath(os.fspath(path)))


def _resolve_alias(
    alias: Path,
    cursor_directory: Path,
) -> tuple[Path | None, tuple[Diagnostic, ...]]:
    diagnostics: list[Diagnostic] = []
    seen: list[Path] = []
    current = alias
    while current.is_symlink():
        current = _lexical_path(current)
        if current in seen:
            chain = " -> ".join(path.name for path in (*seen, current))
            diagnostics.append(
                _diagnostic("ALIAS_CYCLE", f"cursor alias cycle detected: {chain}", alias)
            )
            return None, tuple(diagnostics)
        seen.append(current)
        try:
            raw_target = os.readlink(current)
        except OSError as exc:
            diagnostics.append(
                _diagnostic("ALIAS_UNREADABLE", f"could not read cursor alias: {exc}", current)
            )
            return None, tuple(diagnostics)
        if os.path.isabs(raw_target):
            diagnostics.append(
                _diagnostic(
                    "ALIAS_ABSOLUTE_TARGET",
                    f"cursor alias must use a relative target, found {raw_target!r}",
                    current,
                )
            )
            return None, tuple(diagnostics)
        target = _lexical_path(current.parent / raw_target)
        try:
            target.relative_to(cursor_directory)
        except ValueError:
            diagnostics.append(
                _diagnostic(
                    "ALIAS_ESCAPES_CURSOR_DIR",
                    f"cursor alias target escapes cursors/: {raw_target!r}",
                    current,
                )
            )
            return None, tuple(diagnostics)
        current = target

    try:
        current.relative_to(cursor_directory)
    except ValueError:
        diagnostics.append(
            _diagnostic("ALIAS_ESCAPES_CURSOR_DIR", "cursor alias resolves outside cursors/", alias)
        )
        return None, tuple(diagnostics)
    if not current.exists():
        diagnostics.append(
            _diagnostic("BROKEN_ALIAS", f"cursor alias target does not exist: {current.name}", alias)
        )
        return None, tuple(diagnostics)
    if not current.is_file():
        diagnostics.append(
            _diagnostic("INVALID_ALIAS_TARGET", "cursor alias target is not a file", alias)
        )
        return None, tuple(diagnostics)
    return current, tuple(diagnostics)


def validate_aliases(
    cursor_directory: str | os.PathLike[str],
    expected_aliases: Mapping[str, str] | None = None,
) -> tuple[Diagnostic, ...]:
    """Detect broken, cyclic, escaping, mismatched, and corrupt copied aliases."""

    requested = Path(cursor_directory).expanduser()
    if not requested.exists() or not requested.is_dir():
        return (
            _diagnostic(
                "MISSING_CURSOR_DIRECTORY",
                "cursor directory does not exist or is not a directory",
                requested,
            ),
        )
    directory = requested.resolve()
    diagnostics: list[Diagnostic] = []
    names: dict[str, str] = {}
    resolved_links: dict[str, Path] = {}
    for child in sorted(directory.iterdir(), key=lambda path: (path.name.casefold(), path.name)):
        normalized = child.name.casefold()
        if normalized in names:
            diagnostics.append(
                _diagnostic(
                    "CURSOR_NAME_COLLISION",
                    f"cursor names differ only by case: {names[normalized]!r} and {child.name!r}",
                    child,
                )
            )
        else:
            names[normalized] = child.name
        if child.is_symlink():
            target, alias_diagnostics = _resolve_alias(child, directory)
            diagnostics.extend(alias_diagnostics)
            if target is not None:
                resolved_links[child.name] = target

    if expected_aliases is None:
        return tuple(diagnostics)

    expected_names: dict[str, str] = {}
    for alias, target in expected_aliases.items():
        normalized = alias.casefold()
        if normalized in expected_names:
            diagnostics.append(
                _diagnostic(
                    "EXPECTED_ALIAS_COLLISION",
                    f"expected aliases differ only by case: {expected_names[normalized]!r} and {alias!r}",
                    directory,
                )
            )
            continue
        expected_names[normalized] = alias
        alias_path = directory / alias
        target_path = directory / target
        if not alias_path.exists() and not alias_path.is_symlink():
            diagnostics.append(
                _diagnostic("MISSING_ALIAS", f"required cursor alias is missing: {alias}", alias_path)
            )
            continue
        if not target_path.exists() or not target_path.is_file() or target_path.is_symlink():
            diagnostics.append(
                _diagnostic(
                    "MISSING_ALIAS_TARGET",
                    f"required canonical alias target is missing: {target}",
                    target_path,
                )
            )
            continue
        if alias_path.is_symlink():
            actual = resolved_links.get(alias)
            if actual is not None and actual != target_path:
                diagnostics.append(
                    _diagnostic(
                        "ALIAS_TARGET_MISMATCH",
                        f"alias {alias!r} resolves to {actual.name!r}, expected {target!r}",
                        alias_path,
                    )
                )
        elif alias_path.is_file():
            try:
                if alias_path.read_bytes() != target_path.read_bytes():
                    diagnostics.append(
                        _diagnostic(
                            "ALIAS_COPY_MISMATCH",
                            f"copied alias {alias!r} differs from canonical {target!r}",
                            alias_path,
                        )
                    )
            except OSError as exc:
                diagnostics.append(
                    _diagnostic("ALIAS_UNREADABLE", f"could not compare copied alias: {exc}", alias_path)
                )
        else:
            diagnostics.append(
                _diagnostic("INVALID_ALIAS", f"cursor alias is not a file: {alias}", alias_path)
            )
    return tuple(diagnostics)


def _frames_by_sequence(metadata: CursorMetadata) -> dict[int, list[CursorFrame]]:
    result: dict[int, list[CursorFrame]] = {}
    for frame in metadata.frames:
        index = frame.sequence_index if frame.sequence_index is not None else 0
        result.setdefault(index, []).append(frame)
    return result


def _variant_key(frame: CursorFrame) -> tuple[int, int, int, int]:
    return (
        frame.nominal_size if frame.nominal_size is not None else frame.width,
        frame.width,
        frame.height,
        frame.image_index,
    )


def compare_cursor_metadata(
    source: CursorMetadata,
    generated: CursorMetadata,
    *,
    delay_tolerance_ms: float = 1.0,
) -> tuple[Diagnostic, ...]:
    """Compare expanded source playback with independently parsed Xcursor metadata."""

    if delay_tolerance_ms <= 0:
        raise ValueError("delay tolerance must be positive")
    diagnostics: list[Diagnostic] = []
    output_path = generated.source_path
    source_steps = source.step_count if source.step_count is not None else len(source.playback_order)
    output_steps = generated.step_count if generated.step_count is not None else 0
    if source_steps != output_steps:
        diagnostics.append(
            _diagnostic(
                "STEP_COUNT_MISMATCH",
                f"generated cursor has {output_steps} playback steps; source has {source_steps}",
                output_path,
            )
        )

    source_frames = _frames_by_sequence(source)
    output_frames = _frames_by_sequence(generated)
    comparable_steps = min(source_steps, output_steps)
    for step in range(comparable_steps):
        source_index = source.playback_order[step] if source.playback_order else step
        expected = sorted(source_frames.get(source_index, ()), key=_variant_key)
        actual = sorted(output_frames.get(step, ()), key=_variant_key)
        if len(expected) != len(actual):
            diagnostics.append(
                _diagnostic(
                    "IMAGE_COUNT_MISMATCH",
                    f"playback step {step} has {len(actual)} generated image sizes; "
                    f"source frame {source_index} has {len(expected)}",
                    output_path,
                )
            )
        for variant_index, (source_frame, output_frame) in enumerate(zip(expected, actual)):
            if (source_frame.width, source_frame.height) != (
                output_frame.width,
                output_frame.height,
            ):
                diagnostics.append(
                    _diagnostic(
                        "DIMENSION_MISMATCH",
                        f"step {step}, image {variant_index} is "
                        f"{output_frame.width}x{output_frame.height}; expected "
                        f"{source_frame.width}x{source_frame.height}",
                        output_path,
                    )
                )
            if (source_frame.hotspot_x, source_frame.hotspot_y) != (
                output_frame.hotspot_x,
                output_frame.hotspot_y,
            ):
                diagnostics.append(
                    _diagnostic(
                        "HOTSPOT_MISMATCH",
                        f"step {step}, image {variant_index} hotspot is "
                        f"({output_frame.hotspot_x}, {output_frame.hotspot_y}); expected "
                        f"({source_frame.hotspot_x}, {source_frame.hotspot_y})",
                        output_path,
                    )
                )
            expected_nominal = source_frame.nominal_size or source_frame.width
            if output_frame.nominal_size != expected_nominal:
                diagnostics.append(
                    _diagnostic(
                        "NOMINAL_SIZE_MISMATCH",
                        f"step {step}, image {variant_index} nominal size is "
                        f"{output_frame.nominal_size}; expected {expected_nominal}",
                        output_path,
                    )
                )

        if step < len(source.delays_ms) and step < len(generated.delays_ms):
            difference = abs(generated.delays_ms[step] - source.delays_ms[step])
            if difference >= delay_tolerance_ms:
                diagnostics.append(
                    _diagnostic(
                        "DELAY_MISMATCH",
                        f"playback step {step} delay is {generated.delays_ms[step]:g} ms; "
                        f"expected {source.delays_ms[step]:g} ms "
                        f"(difference {difference:g} ms)",
                        output_path,
                    )
                )
    return tuple(diagnostics)


def _metadata_from_report(source: str, value: object) -> CursorMetadata:
    if not isinstance(value, dict):
        raise ValueError("source_metadata must be an object")
    required = ("format", "frame_count", "step_count", "playback_order", "delays_ms", "images")
    if any(key not in value for key in required):
        raise ValueError("source_metadata is missing required fields")
    if not isinstance(value["format"], str):
        raise ValueError("source_metadata format must be text")
    if not isinstance(value["frame_count"], int) or isinstance(value["frame_count"], bool):
        raise ValueError("source_metadata frame_count must be an integer")
    if not isinstance(value["step_count"], int) or isinstance(value["step_count"], bool):
        raise ValueError("source_metadata step_count must be an integer")
    if not isinstance(value["playback_order"], list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value["playback_order"]
    ):
        raise ValueError("source_metadata playback_order must be an integer list")
    if not isinstance(value["delays_ms"], list) or not all(
        isinstance(item, (int, float)) and not isinstance(item, bool) for item in value["delays_ms"]
    ):
        raise ValueError("source_metadata delays_ms must be a number list")
    if len(value["playback_order"]) != value["step_count"]:
        raise ValueError("source_metadata playback_order length must equal step_count")
    if len(value["delays_ms"]) != value["step_count"]:
        raise ValueError("source_metadata delays_ms length must equal step_count")
    if not isinstance(value["images"], list):
        raise ValueError("source_metadata images must be a list")
    frames: list[CursorFrame] = []
    for index, image in enumerate(value["images"]):
        if not isinstance(image, dict):
            raise ValueError(f"source_metadata image {index} must be an object")
        try:
            frames.append(
                CursorFrame(
                    width=image["width"],
                    height=image["height"],
                    hotspot_x=image["hotspot_x"],
                    hotspot_y=image["hotspot_y"],
                    nominal_size=image.get("nominal_size"),
                    sequence_index=image.get("source_frame_index"),
                    image_index=image["image_index"],
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid source_metadata image {index}: {exc}") from exc
    return CursorMetadata(
        source_path=Path(source),
        format=value["format"],
        frames=tuple(frames),
        frame_count=value["frame_count"],
        step_count=value["step_count"],
        playback_order=tuple(value["playback_order"]),
        delays_ms=tuple(float(item) for item in value["delays_ms"]),
    )


def _read_index_theme(theme: Path, diagnostics: list[Diagnostic]) -> dict[str, str] | None:
    index_path = theme / "index.theme"
    if not index_path.is_file() or index_path.is_symlink():
        diagnostics.append(
            _diagnostic("MISSING_INDEX_THEME", "index.theme is missing or not a regular file", index_path)
        )
        return None
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    try:
        with index_path.open("r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, UnicodeError, configparser.Error) as exc:
        diagnostics.append(
            _diagnostic("INVALID_INDEX_THEME", f"could not parse index.theme: {exc}", index_path)
        )
        return None
    if "Icon Theme" not in parser:
        diagnostics.append(
            _diagnostic("INVALID_INDEX_THEME", "index.theme lacks [Icon Theme]", index_path)
        )
        return None
    section = parser["Icon Theme"]
    result: dict[str, str] = {}
    for key in ("Name", "Comment", "Example", "Inherits"):
        value = section.get(key, "").strip()
        if not value:
            diagnostics.append(
                _diagnostic("INVALID_INDEX_THEME", f"index.theme lacks nonempty {key}", index_path)
            )
        result[key] = value
    return result


def _read_report(theme: Path, diagnostics: list[Diagnostic]) -> dict[str, object] | None:
    report_path = theme / "conversion-report.json"
    if not report_path.is_file() or report_path.is_symlink():
        diagnostics.append(
            _diagnostic(
                "MISSING_CONVERSION_REPORT",
                "conversion-report.json is missing or not a regular file",
                report_path,
            )
        )
        return None
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        diagnostics.append(
            _diagnostic("INVALID_CONVERSION_REPORT", f"could not parse report: {exc}", report_path)
        )
        return None
    if not isinstance(report, dict) or report.get("schema_version") != 1:
        diagnostics.append(
            _diagnostic(
                "INVALID_CONVERSION_REPORT",
                "report must be an object with schema_version 1",
                report_path,
            )
        )
        return None
    return report


def _validate_report(
    theme: Path,
    report: dict[str, object],
    index: dict[str, str] | None,
    config: MappingConfig,
    diagnostics: list[Diagnostic],
) -> tuple[list[_ReportCursor], dict[str, str]]:
    report_path = theme / "conversion-report.json"
    theme_data = report.get("theme")
    source_data = report.get("source")
    summary = report.get("summary")
    inputs = report.get("inputs")
    if (
        not isinstance(theme_data, dict)
        or not isinstance(source_data, dict)
        or not isinstance(summary, dict)
        or not isinstance(inputs, list)
    ):
        diagnostics.append(
            _diagnostic(
                "INVALID_REPORT_SCHEMA",
                "report requires theme, source, summary, and inputs objects",
                report_path,
            )
        )
        return [], {}
    theme_id = theme_data.get("id")
    if not is_safe_theme_id(theme_id):
        diagnostics.append(
            _diagnostic(
                "INVALID_REPORT_SCHEMA",
                "report theme ID is missing or unsafe",
                report_path,
            )
        )
    source_root = source_data.get("root")
    if not isinstance(source_root, str) or not source_root or not Path(source_root).is_absolute():
        diagnostics.append(
            _diagnostic(
                "INVALID_REPORT_SCHEMA",
                "report source root must be an absolute path string",
                report_path,
            )
        )

    report_diagnostics = report.get("diagnostics")
    if not isinstance(report_diagnostics, list):
        diagnostics.append(
            _diagnostic(
                "INVALID_REPORT_SCHEMA",
                "report diagnostics must be a list",
                report_path,
            )
        )
    elif any(
        isinstance(item, dict) and item.get("severity") == DiagnosticSeverity.ERROR.value
        for item in report_diagnostics
    ):
        diagnostics.append(
            _diagnostic(
                "REPORT_CONTAINS_ERRORS",
                "conversion report contains set-level error diagnostics",
                report_path,
            )
        )

    if index is not None:
        comparisons = {
            "display_name": "Name",
            "comment": "Comment",
            "example": "Example",
        }
        for report_key, index_key in comparisons.items():
            if theme_data.get(report_key) != index.get(index_key):
                diagnostics.append(
                    _diagnostic(
                        "THEME_METADATA_MISMATCH",
                        f"report {report_key} does not match index.theme {index_key}",
                        report_path,
                    )
                )
        inherits = theme_data.get("inherits")
        if not isinstance(inherits, list) or inherits != [index.get("Inherits")]:
            diagnostics.append(
                _diagnostic(
                    "THEME_METADATA_MISMATCH",
                    "report inheritance does not match index.theme Inherits",
                    report_path,
                )
            )

    report_cursors: list[_ReportCursor] = []
    expected_aliases: dict[str, str] = {}
    sources: set[str] = set()
    roles: set[CursorRole] = set()
    names: dict[str, str] = {}
    converted_count = 0
    failed_count = 0
    custom_count = 0
    for index_number, item in enumerate(inputs):
        if not isinstance(item, dict):
            diagnostics.append(
                _diagnostic(
                    "INVALID_REPORT_INPUT",
                    f"report input {index_number} must be an object",
                    report_path,
                )
            )
            failed_count += 1
            continue
        source = item.get("source")
        if not isinstance(source, str) or not source:
            diagnostics.append(
                _diagnostic(
                    "INVALID_REPORT_INPUT",
                    f"report input {index_number} has no source path",
                    report_path,
                )
            )
            failed_count += 1
            continue
        source_path = PurePosixPath(source)
        if source_path.is_absolute() or ".." in source_path.parts:
            diagnostics.append(
                _diagnostic(
                    "INVALID_SOURCE_ACCOUNTING_PATH",
                    f"reported source path must remain relative: {source!r}",
                    report_path,
                )
            )
        if source in sources:
            diagnostics.append(
                _diagnostic("DUPLICATE_SOURCE_ACCOUNTING", f"source appears twice: {source}", report_path)
            )
        sources.add(source)
        status = item.get("status")
        item_diagnostics = item.get("diagnostics")
        if not isinstance(item_diagnostics, list):
            diagnostics.append(
                _diagnostic(
                    "INVALID_REPORT_INPUT",
                    f"input {source} diagnostics must be a list",
                    report_path,
                )
            )
        elif any(
            isinstance(entry, dict) and entry.get("severity") == DiagnosticSeverity.ERROR.value
            for entry in item_diagnostics
        ):
            diagnostics.append(
                _diagnostic(
                    "REPORT_CONTAINS_ERRORS",
                    f"input {source} contains error diagnostics",
                    report_path,
                )
            )
        custom = item.get("custom")
        if not isinstance(custom, bool):
            diagnostics.append(
                _diagnostic("INVALID_REPORT_INPUT", f"input {source} has invalid custom flag", report_path)
            )
            custom = False
        custom_count += int(custom)
        if status == "failed":
            failed_count += 1
            diagnostics.append(
                _diagnostic(
                    "REPORTED_CONVERSION_FAILURE",
                    f"source input is reported as failed: {source}",
                    report_path,
                )
            )
            continue
        if status != "converted":
            failed_count += 1
            diagnostics.append(
                _diagnostic(
                    "INVALID_REPORT_INPUT",
                    f"input {source} has unsupported status {status!r}",
                    report_path,
                )
            )
            continue
        converted_count += 1
        try:
            role = CursorRole(item.get("role"))
        except (TypeError, ValueError):
            diagnostics.append(
                _diagnostic("UNKNOWN_REPORTED_ROLE", f"input {source} has unknown role", report_path)
            )
            continue
        if role in roles:
            diagnostics.append(
                _diagnostic("DUPLICATE_REPORTED_ROLE", f"role appears more than once: {role.value}", report_path)
            )
        roles.add(role)
        if custom != config.roles[role].custom:
            diagnostics.append(
                _diagnostic(
                    "CUSTOM_ROLE_MISMATCH",
                    f"role {role.value} custom flag is {custom}; expected "
                    f"{config.roles[role].custom}",
                    report_path,
                )
            )
        canonical = item.get("canonical_name")
        output = item.get("output")
        aliases = item.get("aliases")
        if not isinstance(canonical, str) or not canonical:
            diagnostics.append(
                _diagnostic("INVALID_REPORT_INPUT", f"input {source} lacks canonical_name", report_path)
            )
            continue
        if canonical != config.roles[role].canonical:
            diagnostics.append(
                _diagnostic(
                    "ROLE_MAPPING_MISMATCH",
                    f"role {role.value} reports canonical {canonical!r}; expected "
                    f"{config.roles[role].canonical!r}",
                    report_path,
                )
            )
        expected_output = f"cursors/{canonical}"
        if output != expected_output or PurePosixPath(expected_output).name != canonical:
            diagnostics.append(
                _diagnostic(
                    "INVALID_REPORTED_OUTPUT",
                    f"role {role.value} output must be {expected_output!r}",
                    report_path,
                )
            )
            continue
        if not isinstance(aliases, list) or not all(isinstance(alias, str) for alias in aliases):
            diagnostics.append(
                _diagnostic("INVALID_REPORT_INPUT", f"input {source} has invalid aliases", report_path)
            )
            continue
        unsafe_names = [
            cursor_name
            for cursor_name in (canonical, *aliases)
            if not _SAFE_CURSOR_NAME.fullmatch(cursor_name)
        ]
        if unsafe_names:
            diagnostics.append(
                _diagnostic(
                    "UNSAFE_REPORTED_CURSOR_NAME",
                    f"input {source} contains unsafe cursor names: {unsafe_names!r}",
                    report_path,
                )
            )
            continue
        expected_for_role = set(config.roles[role].aliases)
        if set(aliases) != expected_for_role or len(aliases) != len(expected_for_role):
            diagnostics.append(
                _diagnostic(
                    "ALIAS_SET_MISMATCH",
                    f"role {role.value} report aliases do not match mapping policy",
                    report_path,
                )
            )
        for cursor_name in (canonical, *aliases):
            normalized = cursor_name.casefold()
            if normalized in names and names[normalized] != cursor_name:
                diagnostics.append(
                    _diagnostic(
                        "REPORTED_NAME_COLLISION",
                        f"reported cursor names collide: {names[normalized]!r} and {cursor_name!r}",
                        report_path,
                    )
                )
            elif normalized in names:
                diagnostics.append(
                    _diagnostic(
                        "REPORTED_NAME_COLLISION",
                        f"reported cursor name is assigned more than once: {cursor_name!r}",
                        report_path,
                    )
                )
            names[normalized] = cursor_name
        for alias in aliases:
            expected_aliases[alias] = canonical
        try:
            metadata = _metadata_from_report(source, item.get("source_metadata"))
            metadata = transformed_metadata(metadata, item.get("transformations", []))
        except (TypeError, ValueError) as exc:
            diagnostics.append(
                _diagnostic(
                    "INVALID_SOURCE_METADATA",
                    f"input {source} has invalid source metadata: {exc}",
                    report_path,
                )
            )
            continue
        report_cursors.append(
            _ReportCursor(
                source=source,
                role=role,
                custom=custom,
                canonical=canonical,
                output=output,
                aliases=tuple(aliases),
                metadata=metadata,
            )
        )

    expected_summary = {
        "input_count": len(inputs),
        "converted_count": converted_count,
        "failed_count": failed_count,
        "custom_role_count": custom_count,
    }
    for key, expected in expected_summary.items():
        actual = summary.get(key)
        if not isinstance(actual, int) or isinstance(actual, bool) or actual != expected:
            diagnostics.append(
                _diagnostic(
                    "SOURCE_ACCOUNTING_MISMATCH",
                    f"report summary {key} is {actual!r}; expected {expected}",
                    report_path,
                )
            )
    return report_cursors, expected_aliases


def validate_theme(
    theme_directory: str | os.PathLike[str],
    *,
    mapping: MappingConfig | None = None,
) -> ThemeValidationResult:
    """Validate theme structure, files, aliases, report, roles, and source metadata."""

    requested = Path(theme_directory).expanduser()
    diagnostics: list[Diagnostic] = []
    if not requested.exists() or not requested.is_dir():
        diagnostics.append(
            _diagnostic("MISSING_THEME_DIRECTORY", "theme directory does not exist", requested)
        )
        return ThemeValidationResult(theme=requested, diagnostics=tuple(diagnostics), cursors={})
    if requested.is_symlink():
        diagnostics.append(
            _diagnostic("THEME_DIRECTORY_IS_SYMLINK", "theme directory must not be a symlink", requested)
        )
    theme = requested.resolve()
    cursors_path = theme / "cursors"
    if not cursors_path.is_dir() or cursors_path.is_symlink():
        diagnostics.append(
            _diagnostic(
                "MISSING_CURSOR_DIRECTORY",
                "theme cursors/ is missing or not a real directory",
                cursors_path,
            )
        )

    try:
        config = mapping if mapping is not None else load_mapping()
    except MappingError as exc:
        diagnostics.append(
            _diagnostic("INVALID_MAPPING_POLICY", f"could not load role mapping: {exc}", theme)
        )
        return ThemeValidationResult(theme=theme, diagnostics=tuple(diagnostics), cursors={})

    index = _read_index_theme(theme, diagnostics)
    report = _read_report(theme, diagnostics)
    report_cursors: list[_ReportCursor] = []
    expected_aliases: dict[str, str] = {}
    if report is not None:
        report_cursors, expected_aliases = _validate_report(
            theme, report, index, config, diagnostics
        )

    inspected: dict[str, CursorMetadata] = {}
    for item in report_cursors:
        output = cursors_path / item.canonical
        if not output.exists() or not output.is_file() or output.is_symlink():
            diagnostics.append(
                _diagnostic(
                    "MISSING_CANONICAL_CURSOR",
                    f"reported canonical cursor is missing: {item.canonical}",
                    output,
                )
            )
            continue
        try:
            generated = inspect_xcursor(output)
        except (FileNotFoundError, OSError, XcursorInspectionError) as exc:
            diagnostics.append(
                _diagnostic(
                    "INVALID_XCURSOR",
                    f"canonical cursor {item.canonical!r} is invalid: {exc}",
                    output,
                )
            )
            continue
        inspected[item.canonical] = generated
        diagnostics.extend(compare_cursor_metadata(item.metadata, generated))

    validated_roles = {
        item.role for item in report_cursors if item.canonical in inspected
    }
    for role in REQUIRED_ROLES:
        if role not in validated_roles:
            diagnostics.append(
                _diagnostic(
                    "MISSING_REQUIRED_ROLE",
                    f"required cursor role is missing or invalid: {role.value} "
                    f"({config.roles[role].canonical})",
                    cursors_path,
                    hint="Regenerate the theme from a complete source set.",
                )
            )

    if cursors_path.is_dir() and not cursors_path.is_symlink():
        diagnostics.extend(validate_aliases(cursors_path, expected_aliases))
        expected_names = {
            *(item.canonical for item in report_cursors),
            *expected_aliases.keys(),
        }
        for child in cursors_path.iterdir():
            if child.name not in expected_names:
                diagnostics.append(
                    _diagnostic(
                        "UNREPORTED_CURSOR_FILE",
                        f"cursor entry is not accounted for by the report: {child.name}",
                        child,
                    )
                )

    if index is not None and cursors_path.is_dir():
        example = index.get("Example", "")
        if example and not _SAFE_CURSOR_NAME.fullmatch(example):
            diagnostics.append(
                _diagnostic(
                    "INVALID_EXAMPLE_CURSOR",
                    f"index.theme Example is not a safe cursor name: {example!r}",
                    theme / "index.theme",
                )
            )
        else:
            example_path = cursors_path / example
            if example and not example_path.exists():
                diagnostics.append(
                    _diagnostic(
                        "MISSING_EXAMPLE_CURSOR",
                        f"index.theme Example cursor is missing: {example}",
                        example_path,
                    )
                )
    return ThemeValidationResult(
        theme=theme,
        diagnostics=tuple(diagnostics),
        cursors=inspected,
    )
