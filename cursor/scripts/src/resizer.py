"""Resize premultiplied Xcursor pixels without changing animation timing."""

from __future__ import annotations

import os
import struct
from pathlib import Path

from .converter import _prepare_destination, _write_atomic
from .sizing import RESIZE_FILTERS, resize_factor, scale_metadata
from .validation import inspect_xcursor


_FILE_HEADER = struct.Struct("<4sIII")
_TOC = struct.Struct("<III")
_IMAGE_HEADER = struct.Struct("<IIIIIIIII")
_IMAGE_TYPE = 0xFFFD0002


def _resize_pixels(
    pixels: bytes, width: int, height: int, new_width: int, new_height: int, filter_name: str
) -> bytes:
    if (width, height) == (new_width, new_height):
        return pixels
    try:
        import numpy as np
    except ImportError as exc:
        raise ValueError("NumPy is required for resizing; run bash scripts/bootstrap.sh") from exc

    image = np.frombuffer(pixels, dtype=np.uint8).reshape(height, width, 4)
    if filter_name == "nearest":
        x = np.minimum(((np.arange(new_width) + 0.5) * width / new_width).astype(int), width - 1)
        y = np.minimum(((np.arange(new_height) + 0.5) * height / new_height).astype(int), height - 1)
        return image[y[:, None], x].tobytes()

    # Interpolate the stored premultiplied BGRA channels together. This avoids
    # dark edges and keeps RGB <= alpha without multiplying alpha a second time.
    x = np.clip((np.arange(new_width) + 0.5) * width / new_width - 0.5, 0, width - 1)
    y = np.clip((np.arange(new_height) + 0.5) * height / new_height - 0.5, 0, height - 1)
    x0, y0 = x.astype(int), y.astype(int)
    x1, y1 = np.minimum(x0 + 1, width - 1), np.minimum(y0 + 1, height - 1)
    x_weight = (x - x0)[:, None]
    # Process rows separately to avoid four full floating-point frame buffers.
    resized = np.empty((new_height, new_width, 4), dtype=np.uint8)
    for row in range(new_height):
        top = image[y0[row], x0] * (1 - x_weight) + image[y0[row], x1] * x_weight
        bottom = image[y1[row], x0] * (1 - x_weight) + image[y1[row], x1] * x_weight
        y_weight = y[row] - y0[row]
        resized[row] = np.floor(top * (1 - y_weight) + bottom * y_weight + 0.5)
    return resized.tobytes()


def resize_cursor(
    source: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    *,
    scale: float | None = None,
    size: int | None = None,
    filter_name: str = "bilinear",
) -> float:
    """Write a resized copy of one Xcursor file and return its applied factor.

    Both file paths must be different and the destination must not exist. Theme
    operations call this only inside owned staging before atomic publication.
    """

    if filter_name not in RESIZE_FILTERS:
        raise ValueError(f"unsupported resize filter: {filter_name!r}")
    source_path = Path(source).expanduser()
    metadata = inspect_xcursor(source_path)
    factor = resize_factor(metadata, scale=scale, size=size)
    resized = scale_metadata(metadata, factor)
    destination_path = _prepare_destination(source_path.resolve(), destination, overwrite=False)
    data = source_path.read_bytes()
    _, header_size, _, count = _FILE_HEADER.unpack_from(data)
    records = []
    for index, frame in enumerate(resized.frames):
        _, _, position = _TOC.unpack_from(data, header_size + index * _TOC.size)
        values = _IMAGE_HEADER.unpack_from(data, position)
        image_header_size, _, _, _, width, height, _, _, delay = values
        start = position + image_header_size
        pixels = _resize_pixels(
            data[start : start + width * height * 4],
            width, height, frame.width, frame.height, filter_name,
        )
        record = _IMAGE_HEADER.pack(
            _IMAGE_HEADER.size, _IMAGE_TYPE, frame.nominal_size, 1,
            frame.width, frame.height, frame.hotspot_x, frame.hotspot_y, delay,
        ) + pixels
        records.append((frame.nominal_size, record))

    header = _FILE_HEADER.pack(b"Xcur", _FILE_HEADER.size, 0x10000, count)
    position = _FILE_HEADER.size + count * _TOC.size
    table = []
    for nominal, record in records:
        table.append(_TOC.pack(_IMAGE_TYPE, nominal, position))
        position += len(record)
    blob = header + b"".join(table) + b"".join(record for _, record in records)
    _write_atomic(blob, destination_path, overwrite=False)
    return factor
