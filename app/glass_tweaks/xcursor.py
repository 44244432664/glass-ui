"""Minimal, read-only Xcursor reader used for previews (no extra dependencies)."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

IMAGE_CHUNK = 0xFFFD0002
MAX_SIDE = 1024
MAX_TOC = 4096


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    delay_ms: int
    pixels: bytes  # little-endian premultiplied ARGB32 (= BGRA bytes)


class XcursorError(ValueError):
    pass


def read_frames(path: Path, target_size: int = 32) -> list[Frame]:
    """Return the animation frames at the nominal size closest to target_size."""

    data = Path(path).read_bytes()
    if len(data) < 16 or data[:4] != b"Xcur":
        raise XcursorError(f"not an Xcursor file: {path}")
    header_size, _version, ntoc = struct.unpack_from("<III", data, 4)
    if ntoc > MAX_TOC or header_size + ntoc * 12 > len(data):
        raise XcursorError("bad table of contents")

    images: list[tuple[int, int]] = []
    for i in range(ntoc):
        kind, subtype, position = struct.unpack_from("<III", data, header_size + i * 12)
        if kind == IMAGE_CHUNK:
            images.append((subtype, position))
    if not images:
        raise XcursorError("no images")

    sizes = {size for size, _ in images}
    best = min(sizes, key=lambda s: (abs(s - target_size), -s))

    frames: list[Frame] = []
    for size, position in images:
        if size != best:
            continue
        if position + 36 > len(data):
            raise XcursorError("truncated image header")
        chunk_header, _k, _s, _v, width, height, _xh, _yh, delay = struct.unpack_from(
            "<9I", data, position
        )
        if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
            raise XcursorError("bad image size")
        start = position + chunk_header
        end = start + width * height * 4
        if end > len(data):
            raise XcursorError("truncated pixels")
        frames.append(Frame(width, height, delay, data[start:end]))
    return frames


def find_in_theme(theme_dir: Path, names: list[str]) -> Path | None:
    cursors = theme_dir / "cursors"
    for name in names:
        candidate = cursors / name
        if candidate.is_file():
            return candidate
    return None
