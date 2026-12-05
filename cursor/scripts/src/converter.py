"""Lossless-by-default conversion from Windows CUR/ANI to Xcursor files."""

from __future__ import annotations

import os
import re
import struct
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from .cursor_metadata import CursorInspectionError, inspect_windows_cursor
from .models import CursorMetadata, CursorRole


class CursorConversionError(RuntimeError):
    """Raised when a cursor cannot be decoded, converted, or written safely."""


_SUPPORTED_WIN2XCUR_VERSION = "0.2.1"
_RIFF_HEADER = struct.Struct("<4sI4s")
_CHUNK_HEADER = struct.Struct("<4sI")
_SAFE_OUTPUT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


def _load_backend() -> tuple[Any, Any, Any]:
    """Load the pinned backend only when conversion is actually requested."""

    try:
        installed_version = version("win2xcur")
        if installed_version != _SUPPORTED_WIN2XCUR_VERSION:
            raise CursorConversionError(
                "unsupported win2xcur version "
                f"{installed_version}; expected {_SUPPORTED_WIN2XCUR_VERSION}"
            )
        from win2xcur.cursor import CursorFrame as BackendFrame
        from win2xcur.parser.cur import CURParser
        from win2xcur.writer import to_x11
    except CursorConversionError:
        raise
    except (ImportError, OSError, PackageNotFoundError) as exc:
        raise CursorConversionError(
            "win2xcur==0.2.1 and its Wand/ImageMagick dependencies are required; "
            "run scripts/bootstrap.sh and scripts/bootstrap.sh --check"
        ) from exc
    return CURParser, BackendFrame, to_x11


def _iter_chunks(data: bytes, start: int, end: int):
    """Iterate validated RIFF chunks while retaining each payload as bytes."""

    offset = start
    while offset < end:
        if end - offset < _CHUNK_HEADER.size:
            raise CursorConversionError("truncated RIFF chunk header during ANI conversion")
        chunk_id, size = _CHUNK_HEADER.unpack_from(data, offset)
        payload_start = offset + _CHUNK_HEADER.size
        payload_end = payload_start + size
        if payload_end > end:
            raise CursorConversionError(
                f"truncated RIFF chunk {chunk_id!r} during ANI conversion"
            )
        yield chunk_id, data[payload_start:payload_end]
        offset = payload_end + (size & 1)
    if offset != end:
        raise CursorConversionError("invalid RIFF padding during ANI conversion")


def _extract_ani_frames(data: bytes) -> tuple[bytes, ...]:
    """Return every embedded CUR resource without dropping image-size variants."""

    try:
        signature, riff_size, riff_type = _RIFF_HEADER.unpack_from(data)
    except struct.error as exc:
        raise CursorConversionError("truncated ANI RIFF header during conversion") from exc
    if signature != b"RIFF" or riff_type != b"ACON":
        raise CursorConversionError("invalid ANI RIFF header during conversion")

    frames: list[bytes] = []
    for chunk_id, payload in _iter_chunks(data, _RIFF_HEADER.size, riff_size + 8):
        if chunk_id != b"LIST" or payload[:4] != b"fram":
            continue
        frames.extend(
            child_payload
            for child_id, child_payload in _iter_chunks(payload, 4, len(payload))
            if child_id == b"icon"
        )
    if not frames:
        raise CursorConversionError("ANI contains no embedded CUR frame resources")
    return tuple(frames)


def _decode_frames(data: bytes, metadata: CursorMetadata) -> list[Any]:
    """Decode source images and reconstruct ANI playback exactly as inspected."""

    CURParser, BackendFrame, _ = _load_backend()
    if metadata.format == "cur":
        try:
            return list(CURParser(data).frames)
        except Exception as exc:
            raise CursorConversionError(
                f"win2xcur could not decode CUR image data: {metadata.source_path}: {exc}"
            ) from exc

    source_blobs = _extract_ani_frames(data)
    if metadata.frame_count != len(source_blobs):
        raise CursorConversionError(
            "ANI source-frame count changed between inspection and conversion: "
            f"{metadata.source_path}"
        )

    decoded_sources: list[Any] = []
    try:
        for blob in source_blobs:
            parsed = CURParser(blob).frames
            if len(parsed) != 1:
                raise CursorConversionError("embedded ANI CUR resource has multiple timelines")
            decoded_sources.append(parsed[0])
    except CursorConversionError:
        raise
    except Exception as exc:
        raise CursorConversionError(
            f"win2xcur could not decode ANI image data: {metadata.source_path}: {exc}"
        ) from exc

    frames: list[Any] = []
    for source_index, delay_ms in zip(metadata.playback_order, metadata.delays_ms):
        source_frame = decoded_sources[source_index]
        frames.append(
            BackendFrame(
                images=[image.clone() for image in source_frame.images],
                delay=delay_ms / 1000.0,
            )
        )
    return frames


def _convert_to_blob(source: Path) -> bytes:
    try:
        metadata = inspect_windows_cursor(source)
    except (OSError, CursorInspectionError) as exc:
        raise CursorConversionError(f"invalid Windows cursor {source}: {exc}") from exc

    try:
        data = source.read_bytes()
    except OSError as exc:
        raise CursorConversionError(f"could not read Windows cursor {source}: {exc}") from exc

    frames = _decode_frames(data, metadata)
    _, _, to_x11 = _load_backend()
    try:
        output = to_x11(frames)
    except Exception as exc:
        raise CursorConversionError(f"could not encode Xcursor for {source}: {exc}") from exc
    if not output.startswith(b"Xcur"):
        raise CursorConversionError(f"converter produced an invalid Xcursor header for {source}")
    return output


def _prepare_destination(
    source: Path,
    destination: str | os.PathLike[str],
    *,
    overwrite: bool,
) -> Path:
    requested_output = Path(destination).expanduser()
    output = requested_output.parent.resolve() / requested_output.name
    if output == source:
        raise CursorConversionError("source and destination must be different paths")
    if not output.parent.exists() or not output.parent.is_dir():
        raise CursorConversionError(f"destination directory does not exist: {output.parent}")
    if output.exists() or output.is_symlink():
        if output.is_dir():
            raise CursorConversionError(f"destination is a directory, not a file: {output}")
        if not overwrite:
            raise CursorConversionError(f"destination already exists: {output}")
    return output


def _write_atomic(data: bytes, destination: Path, *, overwrite: bool) -> None:
    temporary_path: Path | None = None
    try:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temporary_path, destination)
        else:
            os.link(temporary_path, destination)
            temporary_path.unlink()
        temporary_path = None
    except OSError as exc:
        raise CursorConversionError(f"could not write Xcursor {destination}: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def convert_cursor(
    source: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    *,
    overwrite: bool = False,
) -> Path:
    """Convert one CUR/ANI file to Xcursor without transformations.

    The destination parent must already exist. Output is written atomically and
    existing files are refused unless ``overwrite`` is explicitly true.
    """

    source_path = Path(source).expanduser().resolve()
    output_path = _prepare_destination(source_path, destination, overwrite=overwrite)
    output_blob = _convert_to_blob(source_path)
    _write_atomic(output_blob, output_path, overwrite=overwrite)
    return output_path


def _validate_output_names(
    roles: Mapping[CursorRole, Path],
    output_names: Mapping[CursorRole, str] | None,
) -> dict[CursorRole, str]:
    names: dict[CursorRole, str] = {}
    for role in roles:
        if not isinstance(role, CursorRole):
            raise CursorConversionError(f"unsupported cursor role: {role!r}")
        names[role] = role.value if output_names is None else output_names.get(role, "")
    owners: dict[str, CursorRole] = {}
    for role, name in names.items():
        if not isinstance(name, str) or not _SAFE_OUTPUT_NAME.fullmatch(name):
            raise CursorConversionError(f"unsafe output filename for role {role.value}: {name!r}")
        normalized = name.casefold()
        if normalized in owners:
            raise CursorConversionError(
                f"output filename conflict for roles {owners[normalized].value} and {role.value}: {name}"
            )
        owners[normalized] = role
    return names


def convert_role_files(
    role_files: Mapping[CursorRole, str | os.PathLike[str]],
    output_directory: str | os.PathLike[str],
    *,
    output_names: Mapping[CursorRole, str] | None = None,
    overwrite: bool = False,
) -> Mapping[CursorRole, Path]:
    """Convert resolved role files to deterministic names in one directory."""

    directory = Path(output_directory).expanduser().resolve()
    if not directory.exists() or not directory.is_dir():
        raise CursorConversionError(f"output directory does not exist: {directory}")
    normalized_sources = {role: Path(path).expanduser().resolve() for role, path in role_files.items()}
    names = _validate_output_names(normalized_sources, output_names)

    converted: dict[CursorRole, Path] = {}
    for role in CursorRole:
        if role not in normalized_sources:
            continue
        converted[role] = convert_cursor(
            normalized_sources[role],
            directory / names[role],
            overwrite=overwrite,
        )
    return MappingProxyType(converted)
