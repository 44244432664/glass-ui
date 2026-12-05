"""Unit tests for logic that needs no display. Run: python3 -m unittest discover -s tests"""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from glass_tweaks import paths, xcursor  # noqa: E402
from glass_tweaks.backend import cursors  # noqa: E402


HAVE_ASSETS = (paths.CURSOR_OUTPUT / "VS" / "index.theme").exists() and (paths.CURSOR_SOURCES / "VS").is_dir()
needs_assets = unittest.skipUnless(HAVE_ASSETS, "cursor assets are not part of the repository")


def make_xcursor(path: Path, sizes_frames: dict[int, int], delay: int = 50) -> None:
    images = []
    for size, frames in sizes_frames.items():
        for frame in range(frames):
            pixels = bytes([frame, 0, 0, 255]) * (size * size)
            header = struct.pack("<9I", 36, xcursor.IMAGE_CHUNK, size, 1, size, size, 0, 0, delay)
            images.append((size, header + pixels))
    ntoc = len(images)
    offset = 16 + ntoc * 12
    toc, body = b"", b""
    for size, chunk in images:
        toc += struct.pack("<III", xcursor.IMAGE_CHUNK, size, offset + len(body))
        body += chunk
    path.write_bytes(b"Xcur" + struct.pack("<III", 16, 0x10000, ntoc) + toc + body)


class XcursorTests(unittest.TestCase):
    def test_picks_closest_size_and_all_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "default"
            make_xcursor(f, {24: 2, 48: 3})
            frames = xcursor.read_frames(f, target_size=40)
            self.assertEqual(len(frames), 3)
            self.assertEqual((frames[0].width, frames[0].delay_ms), (48, 50))
            self.assertEqual(frames[2].pixels[:4], bytes([2, 0, 0, 255]))

    def test_rejects_garbage_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad"
            bad.write_bytes(b"nope")
            with self.assertRaises(xcursor.XcursorError):
                xcursor.read_frames(bad)
            good = Path(tmp) / "good"
            make_xcursor(good, {32: 1})
            Path(tmp, "cut").write_bytes(good.read_bytes()[:-10])
            with self.assertRaises(xcursor.XcursorError):
                xcursor.read_frames(Path(tmp, "cut"))

    @needs_assets
    def test_bundled_themes_are_readable(self):
        themes = cursors.converted_themes()
        self.assertTrue(themes, "expected bundled converted themes")
        for theme in themes:
            path = xcursor.find_in_theme(theme.path, ["default", "left_ptr"])
            self.assertIsNotNone(path, theme.theme_id)
            self.assertTrue(xcursor.read_frames(path))


class CursorBackendTests(unittest.TestCase):
    def test_installed_themes_uses_search_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("HOME")
            os.environ["HOME"] = tmp
            try:
                for base in (Path(tmp, ".icons"), Path(tmp, ".local/share/icons")):
                    (base / "Same" / "cursors").mkdir(parents=True)
                (Path(tmp, ".local/share/icons/NoCursors")).mkdir(parents=True)
                found = cursors.installed_themes()
                self.assertEqual(found["Same"], Path(tmp, ".icons", "Same"))
                self.assertNotIn("NoCursors", found)
            finally:
                os.environ["HOME"] = old

    @needs_assets
    def test_commands_target_bundled_tool(self):
        label, argv = cursors.convert_step(paths.CURSOR_SOURCES / "VS", overwrite=True)
        self.assertEqual(argv[:2], [str(paths.CURSOR_PYTHON), str(paths.CURSOR_CLI)])
        self.assertIn("--overwrite", argv)
        _, resize = cursors.resize_step(paths.CURSOR_OUTPUT / "VS", 48, crisp=True)
        self.assertEqual(resize[resize.index("--output") + 1], str(paths.CURSOR_OUTPUT))
        self.assertIn("nearest", resize)

    @needs_assets
    def test_source_sets_count_files(self):
        sets = {s.name: s for s in cursors.source_sets()}
        self.assertIn("VS", sets)
        self.assertEqual(sets["VS"].count, 17)


if __name__ == "__main__":
    unittest.main()
