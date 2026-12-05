"""Task 06 tests for Windows CUR/ANI source metadata inspection."""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
CLI = SCRIPTS_DIR / "cursor_theme.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.cursor_metadata import (  # noqa: E402
    CursorInspectionError,
    inspect_windows_cursor,
    summarize_cursor_set,
)


def riff_chunk(chunk_id: bytes, payload: bytes) -> bytes:
    padding = b"\0" if len(payload) & 1 else b""
    return chunk_id + struct.pack("<I", len(payload)) + payload + padding


def png(width: int, height: int, rgba: bytes = b"\xff\x00\x00\xff") -> bytes:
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


def cur(*images: tuple[int, int, int, int]) -> bytes:
    payloads = [png(width, height) for width, height, _, _ in images]
    image_offset = 6 + 16 * len(images)
    entries: list[bytes] = []
    for (width, height, hotspot_x, hotspot_y), payload in zip(images, payloads):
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
    frame_list = b"fram" + b"".join(riff_chunk(b"icon", frame) for frame in source_frames)
    chunks.append(riff_chunk(b"LIST", frame_list))
    body = b"ACON" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


class SyntheticCursorTests(unittest.TestCase):
    def test_static_multi_size_cur_reports_dimensions_and_hotspots(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "Multi.CUR"
            path.write_bytes(cur((16, 16, 1, 2), (32, 33, 3, 4)))

            metadata = inspect_windows_cursor(path)

            self.assertEqual(metadata.format, "cur")
            self.assertEqual(metadata.frame_count, 1)
            self.assertEqual(metadata.step_count, 1)
            self.assertEqual(metadata.playback_order, (0,))
            self.assertEqual(metadata.delays_ms, (0.0,))
            self.assertEqual(
                [(item.width, item.height, item.hotspot_x, item.hotspot_y) for item in metadata.frames],
                [(16, 16, 1, 2), (32, 33, 3, 4)],
            )

    def test_ani_distinguishes_source_frames_from_reordered_playback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "Reordered.ani"
            path.write_bytes(
                ani(
                    (cur((16, 16, 1, 1)), cur((24, 24, 2, 2), (32, 32, 3, 3))),
                    order=(1, 0, 1),
                    rates=(5, 10, 15),
                )
            )

            metadata = inspect_windows_cursor(path)

            self.assertEqual(metadata.frame_count, 2)
            self.assertEqual(metadata.step_count, 3)
            self.assertEqual(metadata.playback_order, (1, 0, 1))
            self.assertEqual(metadata.delays_ms, (5000 / 60, 10000 / 60, 15000 / 60))
            self.assertEqual([item.sequence_index for item in metadata.frames], [0, 1, 1])
            self.assertEqual([item.image_index for item in metadata.frames], [0, 0, 1])

    def test_default_five_jiffy_delay_is_about_83_33_ms(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "Default.ani"
            path.write_bytes(ani((cur((32, 32, 0, 0)),), default_rate=5))

            metadata = inspect_windows_cursor(path)

            self.assertAlmostEqual(metadata.delays_ms[0], 83.333333, places=5)

    def test_truncated_and_invalid_files_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            valid_cur = cur((16, 16, 1, 1))
            cases = {
                "truncated.cur": valid_cur[:-5],
                "invalid.cur": b"\x00\x00\x02\x00\x01\x00",
                "truncated.ani": ani((valid_cur,))[:-3],
                "unknown.ani": b"not a cursor",
            }
            for name, data in cases.items():
                with self.subTest(name=name):
                    path = root / name
                    path.write_bytes(data)
                    with self.assertRaises(CursorInspectionError):
                        inspect_windows_cursor(path)

    def test_playback_reference_to_missing_frame_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "bad-sequence.ani"
            path.write_bytes(ani((cur((16, 16, 0, 0)),), order=(1,), rates=(5,)))

            with self.assertRaisesRegex(CursorInspectionError, "missing source frame"):
                inspect_windows_cursor(path)


class RealCursorTests(unittest.TestCase):
    def test_real_normal_ani_reports_twelve_steps_and_source_frames(self) -> None:
        path = PROJECT_ROOT / "wincur" / "VS" / "Normal.ani"

        metadata = inspect_windows_cursor(path)

        self.assertEqual(metadata.frame_count, 12)
        self.assertEqual(metadata.step_count, 12)
        self.assertEqual(metadata.playback_order, tuple(range(12)))
        self.assertTrue(all(abs(delay - 83.333333) < 0.001 for delay in metadata.delays_ms))
        self.assertTrue(all((item.width, item.height) == (32, 32) for item in metadata.frames))

    def test_real_person_ani_preserves_non_square_frames(self) -> None:
        path = PROJECT_ROOT / "wincur" / "VS" / "Person.ani"

        metadata = inspect_windows_cursor(path)

        self.assertTrue(any((item.width, item.height) == (32, 33) for item in metadata.frames))

    def test_summarizes_real_vs_cursor_set(self) -> None:
        root = PROJECT_ROOT / "wincur" / "VS"

        summary = summarize_cursor_set(root)

        self.assertEqual(summary.cursor_count, 17)
        self.assertEqual(summary.total_source_frames, 204)
        self.assertEqual(summary.total_playback_steps, 204)


class InspectCliTests(unittest.TestCase):
    def run_cli(self, path: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), "inspect", str(path)],
            capture_output=True,
            check=False,
            text=True,
        )

    def test_cli_reports_frames_order_delays_dimensions_and_hotspots(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "Example.ani").write_bytes(
                ani(
                    (cur((16, 16, 1, 2)), cur((32, 33, 3, 4))),
                    order=(1, 0, 1),
                    rates=(5, 10, 15),
                )
            )

            result = self.run_cli(root)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("source frames=2, playback steps=3", result.stdout)
            self.assertIn("32x33 hotspot=(3,4)", result.stdout)
            self.assertIn("playback order: 1, 0, 1", result.stdout)
            self.assertIn("delays (ms): 83.33, 166.67, 250", result.stdout)

    def test_cli_returns_failure_for_invalid_input(self) -> None:
        result = self.run_cli(PROJECT_ROOT / "does-not-exist")

        self.assertEqual(result.returncode, 1)
        self.assertIn("error:", result.stderr)


if __name__ == "__main__":
    unittest.main()
