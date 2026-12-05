"""Shared geometry and report metadata for deliberate cursor resizing."""

from __future__ import annotations

import math
from dataclasses import replace

from .models import CursorFrame, CursorMetadata


RESIZE_FILTERS = ("bilinear", "nearest")
MAX_RESIZED_DIMENSION = 4096


def check_scale(scale: object) -> float:
    if (
        not isinstance(scale, (int, float))
        or isinstance(scale, bool)
        or not math.isfinite(scale)
        or scale <= 0
    ):
        raise ValueError("scale must be a finite number greater than zero")
    return float(scale)


def resize_factor(
    metadata: CursorMetadata, *, scale: float | None, size: int | None
) -> float:
    """Resolve an absolute nominal size or a relative multiplier."""

    if (scale is None) == (size is None):
        raise ValueError("specify exactly one of scale or size")
    if size is not None:
        if (
            isinstance(size, bool)
            or not isinstance(size, int)
            or not 1 <= size <= MAX_RESIZED_DIMENSION
        ):
            raise ValueError(f"size must be an integer from 1 to {MAX_RESIZED_DIMENSION}")
        largest = max(frame.nominal_size or frame.width for frame in metadata.frames)
        return size / largest
    return check_scale(scale)


def scale_frame(frame: CursorFrame, scale: float) -> CursorFrame:
    """Scale artwork without cropping, and keep the hotspot inside the image."""

    def dimension(value: int) -> int:
        scaled = value * scale
        if not math.isfinite(scaled) or scaled > MAX_RESIZED_DIMENSION + 0.49:
            raise ValueError(f"resized dimensions must not exceed {MAX_RESIZED_DIMENSION} pixels")
        return max(1, math.floor(scaled + 0.5))

    width, height = dimension(frame.width), dimension(frame.height)
    return replace(
        frame,
        width=width,
        height=height,
        hotspot_x=min(width - 1, math.floor(frame.hotspot_x * width / frame.width + 0.5)),
        hotspot_y=min(height - 1, math.floor(frame.hotspot_y * height / frame.height + 0.5)),
        nominal_size=dimension(frame.nominal_size or frame.width),
    )


def scale_metadata(metadata: CursorMetadata, scale: float) -> CursorMetadata:
    scale = check_scale(scale)
    frames = tuple(scale_frame(frame, scale) for frame in metadata.frames)
    before = {frame.nominal_size or frame.width for frame in metadata.frames}
    after = {frame.nominal_size for frame in frames}
    if len(before) != len(after):
        raise ValueError("resizing would merge image-size variants; choose a larger size or scale")
    return replace(metadata, frames=frames)


def transformed_metadata(metadata: CursorMetadata, transformations: object) -> CursorMetadata:
    """Apply a validated history while keeping original source metadata intact."""

    if not isinstance(transformations, list):
        raise ValueError("transformations must be a list")
    for operation in transformations:
        if (
            not isinstance(operation, dict)
            or operation.get("type") != "resize"
            or operation.get("filter") not in RESIZE_FILTERS
        ):
            raise ValueError("each transformation must declare a resize and a supported filter")
        metadata = scale_metadata(metadata, operation.get("scale"))
    return metadata
