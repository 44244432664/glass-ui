"""Task 08 tests for CUR/ANI to Xcursor conversion."""

from __future__ import annotations

import importlib.util
import os
import struct
import sys
import tempfile
import unittest
import zlib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from unittest import mock


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.converter import (  # noqa: E402
    CursorConversionError,
    convert_cursor,
    convert_role_files,
)
from src.models import CursorRole  # noqa: E402


def riff_chunk(chunk_id: bytes, payload: bytes) -> bytes:
    padding = b"\0" if len(payload) & 1 else b""
    return chunk_id + struct.pack("<I", len(payload)) + payload + padding


def png(width: int, height: int, rgba: bytes) -> bytes:
    def chunk(chunk_id: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(chunk_id + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + chunk_id + payload + struct.pack(">I", checksum)

    rows = b"".join(b"\0" + rgba * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def cur(*images: tuple[int, int, int, int, bytes]) -> bytes:
    payloads = [png(width, height, rgba) for width, height, _, _, rgba in images]
    image_offset = 6 + 16 * len(images)
    entries: list[bytes] = []
    for (width, height, hotspot_x, hotspot_y, _), payload in zip(images, payloads):
        entries.append(
            struct.pack(
                "<BBBBHHII",
                width if width < 256 else 0,
                height if height < 256 else 0,
                0,
                0,
                hotspot_x,
                hotspot_y,
                len(payload),
                image_offset,
            )
        )
        image_offset += len(payload)
    return struct.pack("<HHH", 0, 2, len(images)) + b"".join(entries) + b"".join(payloads)


def ani(
    source_frames: tuple[bytes, ...],
    *,
    order: tuple[int, ...] | None = None,
    rates: tuple[int, ...] | None = None,
    default_rate: int = 5,
) -> bytes:
    frame_count = len(source_frames)
    step_count = len(order) if order is not None else frame_count
    flags = 0x1 | (0x2 if order is not None else 0)
    header = struct.pack(
        "<9I", 36, frame_count, step_count, 0, 0, 0, 0, default_rate, flags
    )
    chunks = [riff_chunk(b"anih", header)]
    if rates is not None:
        chunks.append(riff_chunk(b"rate", struct.pack(f"<{len(rates)}I", *rates)))
    if order is not None:
        chunks.append(riff_chunk(b"seq ", struct.pack(f"<{len(order)}I", *order)))
    chunks.append(
        riff_chunk(
            b"LIST",
            b"fram" + b"".join(riff_chunk(b"icon", frame) for frame in source_frames),
        )
    )
    body = b"ACON" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def inspect_xcursor(path: Path) -> list[dict[str, object]]:
    data = path.read_bytes()
    magic, header_size, version_number, toc_count = struct.unpack_from("<4sIII", data)
    if magic != b"Xcur" or header_size != 16 or version_number != 0x10000:
        raise AssertionError("invalid Xcursor file header")

    images: list[dict[str, object]] = []
    for index in range(toc_count):
        chunk_type, nominal_size, position = struct.unpack_from("<III", data, 16 + index * 12)
        header = struct.unpack_from("<IIIIIIIII", data, position)
        (
            chunk_size,
            actual_type,
            actual_nominal,
            image_version,
            width,
            height,
            hotspot_x,
            hotspot_y,
            delay_ms,
        ) = header
        if (chunk_size, actual_type, actual_nominal, image_version) != (
            36,
            chunk_type,
            nominal_size,
            1,
        ):
            raise AssertionError("invalid Xcursor image header")
        pixel_start = position + 36
        pixels = data[pixel_start : pixel_start + width * height * 4]
        if len(pixels) != width * height * 4:
            raise AssertionError("truncated Xcursor pixels")
        images.append(
            {
                "nominal": nominal_size,
                "width": width,
                "height": height,
                "hotspot": (hotspot_x, hotspot_y),
                "delay_ms": delay_ms,
                "pixels": pixels,
            }
        )
    return images


try:
    BACKEND_AVAILABLE = (
        importlib.util.find_spec("win2xcur") is not None and version("win2xcur") == "0.2.1"
    )
except PackageNotFoundError:
    BACKEND_AVAILABLE = False


@unittest.skipUnless(BACKEND_AVAILABLE, "requires the project .venv with win2xcur==0.2.1")
class SingleCursorConversionTests(unittest.TestCase):
    def test_static_multisize_cur_preserves_non_square_dimensions_and_hotspots(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Multi.CUR"
            source.write_bytes(
                cur(
                    (16, 16, 1, 2, b"\xff\x00\x00\xff"),
                    (32, 33, 3, 4, b"\x00\xff\x00\xff"),
                )
            )

            output = convert_cursor(source, root / "converted")
            images = inspect_xcursor(output)

            self.assertEqual(
                [
                    (item["nominal"], item["width"], item["height"], item["hotspot"])
                    for item in images
                ],
                [(16, 16, 16, (1, 2)), (32, 32, 33, (3, 4))],
            )
            self.assertEqual([item["delay_ms"] for item in images], [0, 0])

    def test_ani_preserves_multisize_reordered_playback_and_variable_delays(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Reordered.ani"
            red = b"\xff\x00\x00\xff"
            blue = b"\x00\x00\xff\xff"
            source.write_bytes(
                ani(
                    (
                        cur((16, 16, 1, 1, red), (32, 33, 2, 3, red)),
                        cur((16, 16, 4, 5, blue), (32, 33, 6, 7, blue)),
                    ),
                    order=(1, 0, 1),
                    rates=(5, 7, 11),
                )
            )

            images = inspect_xcursor(convert_cursor(source, root / "animated"))

            self.assertEqual(len(images), 6)
            self.assertEqual(
                [(item["width"], item["height"]) for item in images],
                [(16, 16), (32, 33)] * 3,
            )
            self.assertEqual(
                [item["delay_ms"] for item in images],
                [83, 83, 116, 116, 183, 183],
            )
            self.assertEqual(
                [item["pixels"][:4] for item in images],
                [b"\xff\x00\x00\xff"] * 2
                + [b"\x00\x00\xff\xff"] * 2
                + [b"\xff\x00\x00\xff"] * 2,
            )
            self.assertEqual(
                [item["hotspot"] for item in images],
                [(4, 5), (6, 7), (1, 1), (2, 3), (4, 5), (6, 7)],
            )

    def test_five_jiffy_rounding_differs_by_less_than_one_millisecond(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Default.ani"
            source.write_bytes(
                ani((cur((8, 8, 0, 0, b"\xff\xff\xff\xff")),), default_rate=5)
            )

            images = inspect_xcursor(convert_cursor(source, root / "default"))

            self.assertLess(abs(images[0]["delay_ms"] - (5 * 1000 / 60)), 1.0)

    def test_pixels_use_required_premultiplied_bgra_alpha(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Alpha.cur"
            source.write_bytes(cur((2, 3, 0, 0, b"\xc8\x64\x32\x80")))

            pixels = inspect_xcursor(convert_cursor(source, root / "alpha"))[0]["pixels"]

            self.assertEqual(pixels[:4], b"\x19\x32\x64\x80")
            self.assertEqual(pixels, b"\x19\x32\x64\x80" * 6)

    def test_corrupt_input_is_clear_and_does_not_publish_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Broken.ani"
            output = root / "output"
            source.write_bytes(b"RIFF\x20\x00\x00\x00ACONbroken")

            with self.assertRaisesRegex(CursorConversionError, r"invalid Windows cursor.*Broken\.ani"):
                convert_cursor(source, output)

            self.assertFalse(output.exists())

    def test_unwritable_destination_is_clear_and_leaves_no_temporary_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Static.cur"
            output = root / "output"
            source.write_bytes(cur((8, 8, 0, 0, b"\xff\xff\xff\xff")))

            with mock.patch(
                "src.converter.tempfile.mkstemp", side_effect=PermissionError("read-only")
            ):
                with self.assertRaisesRegex(CursorConversionError, "could not write Xcursor"):
                    convert_cursor(source, output)

            self.assertFalse(output.exists())
            self.assertEqual(sorted(path.name for path in root.iterdir()), ["Static.cur"])

    def test_existing_output_requires_explicit_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Static.cur"
            output = root / "output"
            source.write_bytes(cur((8, 8, 0, 0, b"\xff\xff\xff\xff")))
            output.write_bytes(b"existing")

            with self.assertRaisesRegex(CursorConversionError, "already exists"):
                convert_cursor(source, output)
            self.assertEqual(output.read_bytes(), b"existing")

            convert_cursor(source, output, overwrite=True)
            self.assertTrue(output.read_bytes().startswith(b"Xcur"))

    def test_real_ani_conversion_preserves_32_by_33_frames(self) -> None:
        source = PROJECT_ROOT / "wincur" / "VS" / "Person.ani"
        with tempfile.TemporaryDirectory() as temporary_directory:
            images = inspect_xcursor(convert_cursor(source, Path(temporary_directory) / "person"))

        self.assertEqual(len(images), 12)
        self.assertTrue(all((item["width"], item["height"]) == (32, 33) for item in images))
        self.assertTrue(all(abs(item["delay_ms"] - 83.333333) < 1 for item in images))


@unittest.skipUnless(BACKEND_AVAILABLE, "requires the project .venv with win2xcur==0.2.1")
class RoleFileConversionTests(unittest.TestCase):
    def test_converts_roles_to_requested_names_in_role_order(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            normal = root / "Normal.cur"
            link = root / "Link.cur"
            output = root / "output"
            output.mkdir()
            normal.write_bytes(cur((8, 8, 0, 0, b"\xff\x00\x00\xff")))
            link.write_bytes(cur((8, 8, 1, 1, b"\x00\xff\x00\xff")))

            converted = convert_role_files(
                {CursorRole.LINK: link, CursorRole.NORMAL: normal},
                output,
                output_names={CursorRole.NORMAL: "default", CursorRole.LINK: "pointer"},
            )

            self.assertEqual(list(converted), [CursorRole.NORMAL, CursorRole.LINK])
            self.assertEqual(converted[CursorRole.NORMAL], (output / "default").resolve())
            self.assertEqual(converted[CursorRole.LINK], (output / "pointer").resolve())
            self.assertTrue(all(path.read_bytes().startswith(b"Xcur") for path in converted.values()))
            with self.assertRaises(TypeError):
                converted[CursorRole.HELP] = output / "help"  # type: ignore[index]

    def test_rejects_unsafe_and_conflicting_output_names_before_conversion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "Normal.cur"
            source.write_bytes(cur((8, 8, 0, 0, b"\xff\xff\xff\xff")))

            with self.assertRaisesRegex(CursorConversionError, "unsafe output filename"):
                convert_role_files(
                    {CursorRole.NORMAL: source},
                    root,
                    output_names={CursorRole.NORMAL: "../escape"},
                )
            with self.assertRaisesRegex(CursorConversionError, "output filename conflict"):
                convert_role_files(
                    {CursorRole.NORMAL: source, CursorRole.HELP: source},
                    root,
                    output_names={CursorRole.NORMAL: "same", CursorRole.HELP: "SAME"},
                )

            self.assertEqual(
                sorted(path.name for path in root.iterdir()),
                ["Normal.cur"],
            )


if __name__ == "__main__":
    unittest.main()
