"""Read-only metadata inspection for Windows CUR and ANI cursor files."""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass
from pathlib import Path

from .discovery import discover_cursor_files
from .models import CursorFrame, CursorMetadata


class CursorInspectionError(ValueError):
    """Raised when cursor metadata is malformed, unsupported, or truncated."""


@dataclass(frozen=True, slots=True)
class CursorSetSummary:
    """Metadata summary for all Windows cursor files under one directory."""

    root: Path
    cursors: tuple[CursorMetadata, ...]

    @property
    def cursor_count(self) -> int:
        return len(self.cursors)

    @property
    def total_source_frames(self) -> int:
        return sum(metadata.frame_count or 0 for metadata in self.cursors)

    @property
    def total_playback_steps(self) -> int:
        return sum(metadata.step_count or 0 for metadata in self.cursors)


_CUR_HEADER = struct.Struct("<HHH")
_CUR_ENTRY = struct.Struct("<BBBBHHII")
_RIFF_HEADER = struct.Struct("<4sI4s")
_CHUNK_HEADER = struct.Struct("<4sI")
_ANI_HEADER = struct.Struct("<9I")
_UINT32 = struct.Struct("<I")
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_DIB_HEADER_SIZES = frozenset({12, 40, 52, 56, 108, 124})


def _require_range(data: bytes, offset: int, size: int, context: str) -> bytes:
    if offset < 0 or size < 0 or offset + size > len(data):
        raise CursorInspectionError(
            f"truncated {context}: need bytes {offset}:{offset + size}, file has {len(data)}"
        )
    return data[offset : offset + size]


def _validate_image_payload(payload: bytes, width: int, height: int, context: str) -> None:
    if payload.startswith(_PNG_SIGNATURE):
        if len(payload) < 24 or payload[12:16] != b"IHDR":
            raise CursorInspectionError(f"invalid PNG cursor image header in {context}")
        png_width, png_height = struct.unpack(">II", payload[16:24])
        if (png_width, png_height) != (width, height):
            raise CursorInspectionError(
                f"PNG dimensions {png_width}x{png_height} disagree with "
                f"CUR directory dimensions {width}x{height} in {context}"
            )
        return

    if len(payload) < 4:
        raise CursorInspectionError(f"truncated cursor image payload in {context}")
    dib_size = _UINT32.unpack_from(payload)[0]
    if dib_size not in _DIB_HEADER_SIZES or len(payload) < dib_size:
        raise CursorInspectionError(f"unsupported or truncated DIB header in {context}")


def _parse_cur_blob(data: bytes, *, context: str, source_frame_index: int) -> tuple[CursorFrame, ...]:
    try:
        reserved, cursor_type, image_count = _CUR_HEADER.unpack_from(data)
    except struct.error as exc:
        raise CursorInspectionError(f"truncated CUR header in {context}") from exc
    if reserved != 0 or cursor_type != 2:
        raise CursorInspectionError(f"invalid CUR header in {context}")
    if image_count == 0:
        raise CursorInspectionError(f"CUR contains no images in {context}")

    directory_end = _CUR_HEADER.size + image_count * _CUR_ENTRY.size
    _require_range(data, 0, directory_end, f"CUR directory in {context}")
    images: list[CursorFrame] = []
    for image_index in range(image_count):
        offset = _CUR_HEADER.size + image_index * _CUR_ENTRY.size
        width_byte, height_byte, _, _, hotspot_x, hotspot_y, size, image_offset = (
            _CUR_ENTRY.unpack_from(data, offset)
        )
        width = width_byte or 256
        height = height_byte or 256
        if hotspot_x >= width or hotspot_y >= height:
            raise CursorInspectionError(
                f"hotspot ({hotspot_x}, {hotspot_y}) is outside {width}x{height} "
                f"image {image_index} in {context}"
            )
        if size == 0 or image_offset < directory_end:
            raise CursorInspectionError(f"invalid CUR image range in {context}")
        payload = _require_range(data, image_offset, size, f"CUR image {image_index} in {context}")
        _validate_image_payload(payload, width, height, f"{context}, image {image_index}")
        images.append(
            CursorFrame(
                width=width,
                height=height,
                hotspot_x=hotspot_x,
                hotspot_y=hotspot_y,
                nominal_size=width,
                sequence_index=source_frame_index,
                image_index=image_index,
            )
        )
    return tuple(images)


def _iter_chunks(
    data: bytes,
    start: int,
    end: int,
    *,
    context: str,
):
    offset = start
    while offset < end:
        if end - offset < _CHUNK_HEADER.size:
            raise CursorInspectionError(f"truncated RIFF chunk header in {context}")
        chunk_id, size = _CHUNK_HEADER.unpack_from(data, offset)
        payload_start = offset + _CHUNK_HEADER.size
        payload_end = payload_start + size
        if payload_end > end:
            raise CursorInspectionError(f"truncated RIFF chunk {chunk_id!r} in {context}")
        yield chunk_id, data[payload_start:payload_end]
        offset = payload_end + (size & 1)
    if offset != end:
        raise CursorInspectionError(f"invalid RIFF chunk padding in {context}")


def _unpack_uints(payload: bytes, context: str) -> tuple[int, ...]:
    if len(payload) % _UINT32.size:
        raise CursorInspectionError(f"invalid 32-bit value list size in {context}")
    return tuple(value for (value,) in struct.iter_unpack("<I", payload))


def _parse_ani(data: bytes, source: Path) -> CursorMetadata:
    try:
        signature, riff_size, riff_type = _RIFF_HEADER.unpack_from(data)
    except struct.error as exc:
        raise CursorInspectionError(f"truncated ANI RIFF header: {source}") from exc
    if signature != b"RIFF" or riff_type != b"ACON":
        raise CursorInspectionError(f"invalid ANI RIFF header: {source}")
    riff_end = riff_size + 8
    if riff_end != len(data):
        relation = "truncated" if riff_end > len(data) else "has trailing data"
        raise CursorInspectionError(
            f"ANI {relation}: header declares {riff_end} bytes, file has {len(data)}: {source}"
        )

    header: tuple[int, ...] | None = None
    sequence: tuple[int, ...] | None = None
    rates: tuple[int, ...] | None = None
    source_blobs: list[bytes] | None = None

    for chunk_id, payload in _iter_chunks(data, _RIFF_HEADER.size, riff_end, context=str(source)):
        if chunk_id == b"anih":
            if header is not None:
                raise CursorInspectionError(f"duplicate ANI header chunk: {source}")
            if len(payload) != _ANI_HEADER.size:
                raise CursorInspectionError(f"invalid ANI header size {len(payload)}: {source}")
            header = _ANI_HEADER.unpack(payload)
        elif chunk_id == b"seq ":
            if sequence is not None:
                raise CursorInspectionError(f"duplicate ANI sequence chunk: {source}")
            sequence = _unpack_uints(payload, f"ANI sequence in {source}")
        elif chunk_id == b"rate":
            if rates is not None:
                raise CursorInspectionError(f"duplicate ANI rate chunk: {source}")
            rates = _unpack_uints(payload, f"ANI rates in {source}")
        elif chunk_id == b"LIST" and payload[:4] == b"fram":
            if source_blobs is not None:
                raise CursorInspectionError(f"duplicate ANI frame list: {source}")
            source_blobs = [
                child_payload
                for child_id, child_payload in _iter_chunks(
                    payload, 4, len(payload), context=f"ANI frame list in {source}"
                )
                if child_id == b"icon"
            ]

    if header is None:
        raise CursorInspectionError(f"ANI header chunk is missing: {source}")
    header_size, frame_count, step_count, _, _, _, _, default_rate, flags = header
    if header_size != _ANI_HEADER.size:
        raise CursorInspectionError(f"invalid ANI embedded header size {header_size}: {source}")
    if not flags & 0x1:
        raise CursorInspectionError(f"raw BMP ANI frames are unsupported: {source}")
    if frame_count == 0 or step_count == 0:
        raise CursorInspectionError(f"ANI frame and step counts must be positive: {source}")
    if source_blobs is None or len(source_blobs) != frame_count:
        actual = 0 if source_blobs is None else len(source_blobs)
        raise CursorInspectionError(
            f"ANI declares {frame_count} source frames but contains {actual}: {source}"
        )

    playback_order = sequence if sequence is not None else tuple(range(frame_count))
    if len(playback_order) != step_count:
        raise CursorInspectionError(
            f"ANI playback order has {len(playback_order)} steps, expected {step_count}: {source}"
        )
    if any(index >= frame_count for index in playback_order):
        raise CursorInspectionError(f"ANI playback order references a missing source frame: {source}")

    rate_values = rates if rates is not None else (default_rate,) * step_count
    if len(rate_values) != step_count:
        raise CursorInspectionError(
            f"ANI rate list has {len(rate_values)} values, expected {step_count}: {source}"
        )
    delays_ms = tuple(rate * 1000.0 / 60.0 for rate in rate_values)

    images: list[CursorFrame] = []
    for source_index, blob in enumerate(source_blobs):
        images.extend(
            _parse_cur_blob(
                blob,
                context=f"{source}, source frame {source_index}",
                source_frame_index=source_index,
            )
        )
    return CursorMetadata(
        source_path=source,
        format="ani",
        frames=tuple(images),
        frame_count=frame_count,
        step_count=step_count,
        playback_order=tuple(playback_order),
        delays_ms=delays_ms,
    )


def inspect_windows_cursor(path: str | os.PathLike[str]) -> CursorMetadata:
    """Inspect one Windows CUR or ANI file without modifying it."""

    source = Path(path).expanduser()
    if not source.exists():
        raise FileNotFoundError(f"cursor file not found: {source}")
    if not source.is_file():
        raise CursorInspectionError(f"cursor path is not a regular file: {source}")
    source = source.resolve()
    data = source.read_bytes()
    if data.startswith(b"RIFF"):
        return _parse_ani(data, source)
    if len(data) >= _CUR_HEADER.size and data[:4] == b"\x00\x00\x02\x00":
        frames = _parse_cur_blob(data, context=str(source), source_frame_index=0)
        return CursorMetadata(
            source_path=source,
            format="cur",
            frames=frames,
            frame_count=1,
            step_count=1,
            playback_order=(0,),
            delays_ms=(0.0,),
        )
    raise CursorInspectionError(f"unsupported or invalid Windows cursor header: {source}")


def summarize_cursor_set(root: str | os.PathLike[str]) -> CursorSetSummary:
    """Inspect every discovered Windows cursor under one directory."""

    directory = Path(root).expanduser()
    if not directory.exists():
        raise FileNotFoundError(f"cursor set directory not found: {directory}")
    if not directory.is_dir():
        raise NotADirectoryError(f"cursor set input is not a directory: {directory}")
    directory = directory.resolve()
    files = discover_cursor_files(directory)
    if not files:
        raise CursorInspectionError(f"no .ani or .cur cursor files found under: {directory}")
    return CursorSetSummary(
        root=directory,
        cursors=tuple(inspect_windows_cursor(path) for path in files),
    )
