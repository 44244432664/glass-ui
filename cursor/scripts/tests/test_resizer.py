"""Pixel, animation, publication, and native-loading checks for resizing."""

from __future__ import annotations

import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.install import install_theme  # noqa: E402
from src.models import Diagnostic, DiagnosticSeverity  # noqa: E402
from src.pipeline import convert_set, resize_theme  # noqa: E402
from src.resizer import resize_cursor  # noqa: E402
from src.validation import ThemeValidationResult, inspect_xcursor, validate_theme  # noqa: E402
from test_install import build_valid_theme, snapshot  # noqa: E402
import test_xcursor_runtime as native_checks  # noqa: E402


FILE = struct.Struct("<4sIII")
TOC = struct.Struct("<III")
IMAGE = struct.Struct("<IIIIIIIII")


def write_cursor(path: Path, *, variants: tuple[int, ...] = (4, 8)) -> bytes:
    records = []
    for step, delay in enumerate((83, 125, 255)):
        for nominal in variants:
            width, height = nominal, nominal * 3 // 4
            # Distinct translucent frames catch alpha multiplication and reordering.
            pixels = bytes((20 + step * 10, 40, 80, 128)) * width * height
            record = IMAGE.pack(
                36, 0xFFFD0002, nominal, 1, width, height, width - 1, height - 1, delay
            ) + pixels
            records.append((nominal, record))
    position = FILE.size + len(records) * TOC.size
    table = []
    for nominal, record in records:
        table.append(TOC.pack(0xFFFD0002, nominal, position))
        position += len(record)
    data = FILE.pack(b"Xcur", 16, 0x10000, len(records)) + b"".join(table) + b"".join(
        record for _, record in records
    )
    path.write_bytes(data)
    return data


def pixel_blobs(path: Path) -> list[bytes]:
    data = path.read_bytes()
    _, header, _, count = FILE.unpack_from(data)
    pixels = []
    for index in range(count):
        _, _, position = TOC.unpack_from(data, header + index * TOC.size)
        values = IMAGE.unpack_from(data, position)
        start = position + values[0]
        pixels.append(data[start : start + values[4] * values[5] * 4])
    return pixels


class CursorResizingTests(unittest.TestCase):
    def test_every_frame_variant_delay_and_alpha_survives_enlarging_and_shrinking(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "animated"
            original = write_cursor(source)
            for scale, sizes, dimensions, hotspots in (
                (2, (8, 16), ((8, 6), (16, 12)), ((6, 4), (14, 10))),
                (0.5, (2, 4), ((2, 2), (4, 3)), ((1, 1), (3, 2))),
            ):
                with self.subTest(scale=scale):
                    output = root / str(scale)
                    resize_cursor(source, output, scale=scale, filter_name="nearest")
                    metadata = inspect_xcursor(output)
                    self.assertEqual(metadata.step_count, 3)
                    self.assertEqual(metadata.delays_ms, (83, 125, 255))
                    self.assertEqual([f.nominal_size for f in metadata.frames], list(sizes) * 3)
                    self.assertEqual([(f.width, f.height) for f in metadata.frames], list(dimensions) * 3)
                    self.assertEqual([(f.hotspot_x, f.hotspot_y) for f in metadata.frames], list(hotspots) * 3)
                    for index, pixels in enumerate(pixel_blobs(output)):
                        color = bytes((20 + index // 2 * 10, 40, 80, 128))
                        self.assertEqual(pixels, color * (len(pixels) // 4))
            self.assertEqual(source.read_bytes(), original)

    def test_absolute_size_scales_variants_proportionally_and_keeps_aspect_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_cursor(root / "source")
            factor = resize_cursor(root / "source", root / "resized", size=16)
            self.assertEqual(factor, 2)
            metadata = inspect_xcursor(root / "resized")
            self.assertEqual({f.nominal_size for f in metadata.frames}, {8, 16})
            self.assertEqual({(f.width, f.height) for f in metadata.frames}, {(8, 6), (16, 12)})

    def test_bilinear_interpolates_premultiplied_transparency_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.write_bytes(
                FILE.pack(b"Xcur", 16, 0x10000, 1)
                + TOC.pack(0xFFFD0002, 2, 28)
                + IMAGE.pack(36, 0xFFFD0002, 2, 1, 2, 1, 1, 0, 83)
                + bytes((0, 0, 0, 0, 50, 100, 200, 255))
            )
            resize_cursor(source, root / "smooth", scale=2)
            inspect_xcursor(root / "smooth")
            row = bytes((0, 0, 0, 0, 13, 25, 50, 64, 38, 75, 150, 191, 50, 100, 200, 255))
            self.assertEqual(pixel_blobs(root / "smooth"), [row * 2])

    def test_invalid_options_or_merged_variants_do_not_create_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_cursor(root / "source")
            for options in (
                {}, {"scale": 0}, {"scale": -1}, {"scale": float("nan")},
                {"scale": float("inf")}, {"scale": 1e100}, {"scale": 0.01},
                {"size": 0}, {"size": 1.5}, {"size": 64, "scale": 2},
                {"scale": 2, "filter_name": "invalid"},
            ):
                with self.subTest(options=options):
                    with self.assertRaises(ValueError):
                        resize_cursor(root / "source", root / "output", **options)
                    self.assertFalse((root / "output").exists())


class ThemeResizingTests(unittest.TestCase):
    def test_separate_output_preserves_name_aliases_and_original_source_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = build_valid_theme(root, theme_id="VS 歌姫 Cursor")
            # Copy aliases need new resized pixels too, not the old bytes.
            alias = source / "cursors/left_ptr"
            alias.unlink()
            alias.write_bytes((source / "cursors/default").read_bytes())
            before = snapshot(source)
            original = json.loads((source / "conversion-report.json").read_text())

            result = resize_theme(source, root / "large", size=16)

            self.assertTrue(result.success, result.diagnostics)
            self.assertEqual(result.output.name, "VS 歌姫 Cursor")
            self.assertEqual(snapshot(source), before)
            self.assertTrue(validate_theme(result.output).valid)
            self.assertEqual((result.output / "index.theme").read_bytes(), (source / "index.theme").read_bytes())
            self.assertEqual((result.output / "cursors/left_ptr").read_bytes(), (result.output / "cursors/default").read_bytes())
            self.assertFalse((result.output / "cursors/left_ptr").is_symlink())
            report = json.loads((result.output / "conversion-report.json").read_text())
            for old, new in zip(original["inputs"], report["inputs"]):
                self.assertEqual(new["source_metadata"], old["source_metadata"])
                self.assertEqual(new["transformations"], [{"type": "resize", "scale": 2, "filter": "bilinear"}])
            installed = install_theme(result.output, home_directory=root / "home", environment={})
            self.assertTrue(validate_theme(installed).valid)

    def test_in_place_resize_requires_overwrite_and_records_repeated_operations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = build_valid_theme(root, theme_id="VS")
            output = root / "output"
            output.mkdir()
            source = source.rename(output / "VS")
            before = snapshot(source)

            refused = resize_theme(source, output, scale=2)
            self.assertFalse(refused.success)
            self.assertIn("DESTINATION_EXISTS", {d.code for d in refused.diagnostics})
            self.assertEqual(snapshot(source), before)

            large = resize_theme(source, output, scale=2, overwrite=True)
            self.assertTrue(large.success, large.diagnostics)
            small = resize_theme(source, output, size=4, overwrite=True)
            self.assertTrue(small.success, small.diagnostics)
            self.assertEqual({p.name for p in output.iterdir()}, {"VS"})
            self.assertTrue(validate_theme(source).valid)
            report = json.loads((source / "conversion-report.json").read_text())
            self.assertEqual([t["scale"] for t in report["inputs"][0]["transformations"]], [2, 0.25])
            metadata = inspect_xcursor(source / "cursors/default")
            self.assertEqual((metadata.frames[0].width, metadata.frames[0].height), (4, 4))

    def test_failure_or_interruption_leaves_existing_theme_and_cleans_staging(self) -> None:
        for failure in (RuntimeError("resize interrupted"), KeyboardInterrupt()):
            with self.subTest(failure=type(failure).__name__), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = build_valid_theme(root, theme_id="generated-theme")
                before = snapshot(source)
                with mock.patch("src.pipeline.resize_cursor", side_effect=failure):
                    if isinstance(failure, KeyboardInterrupt):
                        with self.assertRaises(KeyboardInterrupt):
                            resize_theme(source, root, scale=2, overwrite=True)
                    else:
                        result = resize_theme(source, root, scale=2, overwrite=True)
                        self.assertFalse(result.success)
                self.assertEqual(snapshot(source), before)
                self.assertEqual({p.name for p in root.iterdir()}, {"sources", "generated-theme"})

    def test_failed_staged_validation_keeps_original_theme(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = build_valid_theme(root, theme_id="generated-theme")
            before = snapshot(source)
            failure = ThemeValidationResult(
                theme=root,
                diagnostics=(Diagnostic(DiagnosticSeverity.ERROR, "INJECTED", "invalid resized output"),),
            )
            with mock.patch("src.pipeline.validate_theme", side_effect=[validate_theme(source), failure]):
                result = resize_theme(source, root, size=16, overwrite=True)
            self.assertFalse(result.success)
            self.assertEqual(snapshot(source), before)
            self.assertEqual({p.name for p in root.iterdir()}, {"sources", "generated-theme"})

    def test_original_windows_folder_cannot_be_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = build_valid_theme(root, theme_id="sources")
            before = snapshot(root / "sources")
            result = resize_theme(source, root, size=16, overwrite=True)
            self.assertFalse(result.success)
            self.assertIn("RESIZE_OUTPUT_OVERLAPS_SOURCE", {d.code for d in result.diagnostics})
            self.assertEqual(snapshot(root / "sources"), before)

    def test_invalid_resize_history_is_rejected_by_validator(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            theme = build_valid_theme(root)
            path = theme / "conversion-report.json"
            report = json.loads(path.read_text())
            for transformations in (None, {}, [{"type": "resize", "scale": float("nan"), "filter": "nearest"}]):
                report["inputs"][0]["transformations"] = transformations
                path.write_text(json.dumps(report))
                self.assertFalse(validate_theme(theme).valid)


class ResizeCliTests(unittest.TestCase):
    def test_wrapper_works_from_an_unrelated_working_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = build_valid_theme(root, theme_id="VS")
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "resize_cursors.py"),
                 "--input", str(source), "--size", "12", "--output", str(root / "resized")],
                cwd=root, env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Theme resized and validated", result.stdout)
            self.assertTrue(validate_theme(root / "resized/VS").valid)

    def test_invalid_cli_sizes_are_usage_errors(self) -> None:
        import cursor_theme
        from contextlib import redirect_stderr
        from io import StringIO

        for options in ([], ["--scale", "0"], ["--scale", "nan"], ["--scale", "inf"],
                        ["--scale", "-1"], ["--size", "0"], ["--size", "1.5"],
                        ["--scale", "2", "--size", "64"]):
            with self.subTest(options=options), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as error:
                    cursor_theme.build_parser().parse_args(["resize", "--input", "missing", *options])
                self.assertEqual(error.exception.code, 2)


@unittest.skipUnless(importlib.util.find_spec("win2xcur"), "requires conversion dependencies")
class RealAnimatedResizingTests(unittest.TestCase):
    def test_real_animated_output_resizes_and_loads_natively(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = convert_set(SCRIPTS_DIR.parent / "wincur/VS", "VS", root / "original")
            self.assertTrue(original.success, original.diagnostics)
            before = snapshot(original.output)
            result = resize_theme(original.output, root / "large", size=64)
            self.assertTrue(result.success, result.diagnostics)
            self.assertTrue(validate_theme(result.output).valid)
            busy = inspect_xcursor(result.output / "cursors/wait")
            self.assertEqual(busy.step_count, 12)
            self.assertEqual(busy.delays_ms, (83,) * 12)
            person = inspect_xcursor(result.output / "cursors/person")
            self.assertEqual({(f.width, f.height) for f in person.frames}, {(64, 66)})
            self.assertEqual(snapshot(original.output), before)
            installed = install_theme(result.output, home_directory=root / "home", environment={})
            checks = native_checks.NativeXcursorTests().verify_in_clean_process(root / "home", [installed])
            self.assertEqual(checks, 214)


if __name__ == "__main__":
    unittest.main()
