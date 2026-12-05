"""Load generated and installed cursors through the actual system libXcursor."""

from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.install import install_theme  # noqa: E402
from src.pipeline import convert_batch  # noqa: E402
from test_install import build_valid_theme  # noqa: E402


class XcursorImage(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("size", ctypes.c_uint32),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("xhot", ctypes.c_uint32),
        ("yhot", ctypes.c_uint32),
        ("delay", ctypes.c_uint32),
        ("pixels", ctypes.POINTER(ctypes.c_uint32)),
    ]


class XcursorImages(ctypes.Structure):
    _fields_ = [
        ("nimage", ctypes.c_int),
        ("images", ctypes.POINTER(ctypes.POINTER(XcursorImage))),
        ("name", ctypes.c_char_p),
    ]


def load_library():
    library = ctypes.CDLL(ctypes.util.find_library("Xcursor"))
    images_pointer = ctypes.POINTER(XcursorImages)
    library.XcursorLibraryLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    library.XcursorLibraryLoadImages.restype = images_pointer
    library.XcursorFilenameLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_int]
    library.XcursorFilenameLoadImages.restype = images_pointer
    library.XcursorImagesDestroy.argtypes = [images_pointer]
    library.XcursorImagesDestroy.restype = None
    return library


def image_signature(images):
    """Include pixels so loading an inherited fallback cannot pass the test."""

    signature = []
    for index in range(images.contents.nimage):
        image = images.contents.images[index].contents
        pixels = ctypes.string_at(image.pixels, image.width * image.height * 4)
        signature.append(
            (
                image.size,
                image.width,
                image.height,
                image.xhot,
                image.yhot,
                image.delay,
                hashlib.sha256(pixels).hexdigest(),
            )
        )
    return tuple(signature)


def verify_theme_lookup(theme: Path) -> int:
    """Use native lookup without XCURSOR_PATH overrides and compare every frame."""

    library = load_library()
    count = 0
    for cursor in sorted((theme / "cursors").iterdir()):
        for size in (24, 32):
            direct = library.XcursorFilenameLoadImages(os.fsencode(cursor), size)
            found = library.XcursorLibraryLoadImages(
                os.fsencode(cursor.name), os.fsencode(theme.name), size
            )
            try:
                if not direct or not found:
                    raise AssertionError(f"native load failed: {theme.name}/{cursor.name} at {size}")
                expected = image_signature(direct)
                if not expected or image_signature(found) != expected:
                    raise AssertionError(f"wrong or fallback cursor: {theme.name}/{cursor.name} at {size}")
                count += 1
            finally:
                if direct:
                    library.XcursorImagesDestroy(direct)
                if found:
                    library.XcursorImagesDestroy(found)
    return count


try:
    BACKEND_AVAILABLE = (
        importlib.util.find_spec("win2xcur") is not None and version("win2xcur") == "0.2.1"
    )
except PackageNotFoundError:
    BACKEND_AVAILABLE = False


@unittest.skipUnless(ctypes.util.find_library("Xcursor"), "requires system libXcursor")
class NativeXcursorTests(unittest.TestCase):
    def verify_in_clean_process(self, home: Path, themes: list[Path]) -> int:
        environment = os.environ.copy()
        environment["HOME"] = str(home)
        environment["XDG_DATA_HOME"] = str(home / ".local/share")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment.pop("XCURSOR_PATH", None)
        code = (
            "import sys; from pathlib import Path; "
            f"sys.path.insert(0, {str(Path(__file__).parent)!r}); "
            "from test_xcursor_runtime import verify_theme_lookup; "
            "print(sum(verify_theme_lookup(Path(p)) for p in sys.argv[1:]))"
        )
        result = subprocess.run(
            [sys.executable, "-c", code, *(str(path) for path in themes)],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return int(result.stdout.strip())

    def test_default_install_is_discoverable_without_search_path_overrides(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as directory:
            root = Path(directory)
            source = build_valid_theme(root)
            home = root / "home"
            installed = install_theme(source, home_directory=home, environment={})
            count = self.verify_in_clean_process(home, [installed])
            self.assertEqual(count, 2 * len(list((installed / "cursors").iterdir())))

    def test_source_folder_names_are_preserved_in_native_theme_lookup(self) -> None:
        for name in ("Café 歌姫 Cursor", "Long " * 40):
            with self.subTest(name=name), tempfile.TemporaryDirectory(
                dir="/tmp/opencode"
            ) as directory:
                root = Path(directory)
                theme = build_valid_theme(root, theme_id=name)
                home = root / "home"
                installed = install_theme(theme, home_directory=home, environment={})

                self.assertEqual(installed.name, name)
                count = self.verify_in_clean_process(home, [installed])
                self.assertEqual(count, 2 * len(list((installed / "cursors").iterdir())))

    @unittest.skipUnless(BACKEND_AVAILABLE, "requires win2xcur==0.2.1")
    def test_all_five_real_themes_load_every_alias_and_frame_at_24_and_32(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as directory:
            root = Path(directory)
            home = root / "home"
            batch = convert_batch(SCRIPTS_DIR.parent / "wincur", root / "output")
            self.assertTrue(batch.success)
            installed = [
                install_theme(item.conversion.output, home_directory=home, environment={})
                for item in batch.sets
            ]
            self.assertEqual(self.verify_in_clean_process(home, installed), 1070)


if __name__ == "__main__":
    unittest.main()
