"""Task 12 tests for isolated batch conversion and summary reporting."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import PackageNotFoundError, version
from io import StringIO
from pathlib import Path
from types import MappingProxyType
from unittest import mock


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cursor_theme  # noqa: E402
from src.models import (  # noqa: E402
    BatchConversionResult,
    BatchSetResult,
    ConversionResult,
    CursorRole,
    Diagnostic,
    DiagnosticSeverity,
    ExitCode,
)
from src.pipeline import convert_batch  # noqa: E402
from src.validation import validate_theme  # noqa: E402


WINDOWS_FILENAMES = {
    CursorRole.NORMAL: "Normal.cur",
    CursorRole.HELP: "Help.cur",
    CursorRole.WORKING: "Working.cur",
    CursorRole.BUSY: "Busy.cur",
    CursorRole.PRECISION: "Precision.cur",
    CursorRole.TEXT: "Text.cur",
    CursorRole.HANDWRITING: "Handwriting.cur",
    CursorRole.UNAVAILABLE: "Unavailable.cur",
    CursorRole.VERTICAL: "Vertical.cur",
    CursorRole.HORIZONTAL: "Horizontal.cur",
    CursorRole.DIAGONAL_1: "Diagonal1.cur",
    CursorRole.DIAGONAL_2: "Diagonal2.cur",
    CursorRole.MOVE: "Move.cur",
    CursorRole.ALTERNATE: "Alternate.cur",
    CursorRole.LINK: "Link.cur",
    CursorRole.PIN: "Pin.cur",
    CursorRole.PERSON: "Person.cur",
}


def png(width: int = 8, height: int = 8) -> bytes:
    def chunk(chunk_id: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(chunk_id + payload) & 0xFFFFFFFF
        return (
            struct.pack(">I", len(payload))
            + chunk_id
            + payload
            + struct.pack(">I", checksum)
        )

    rows = b"".join(b"\0" + b"\x00\x00\x00\x00" * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def cur() -> bytes:
    payload = png()
    return (
        struct.pack("<HHH", 0, 2, 1)
        + struct.pack("<BBBBHHII", 8, 8, 0, 0, 1, 2, len(payload), 22)
        + payload
    )


def xcursor() -> bytes:
    pixels = b"\x00\x00\x00\x00" * 64
    image = struct.pack(
        "<IIIIIIIII",
        36,
        0xFFFD0002,
        8,
        1,
        8,
        8,
        1,
        2,
        0,
    ) + pixels
    return (
        struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1)
        + struct.pack("<III", 0xFFFD0002, 8, 28)
        + image
    )


def make_cursor_set(path: Path) -> Path:
    path.mkdir(parents=True)
    for filename in WINDOWS_FILENAMES.values():
        (path / filename).write_bytes(cur())
    return path


def fake_convert_role_files(
    role_files,
    output_directory,
    *,
    output_names=None,
    overwrite=False,
):
    del overwrite
    output = Path(output_directory)
    converted = {}
    for role in CursorRole:
        if role not in role_files:
            continue
        name = role.value if output_names is None else output_names[role]
        path = output / name
        path.write_bytes(xcursor())
        converted[role] = path.resolve()
    return MappingProxyType(converted)


def hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def staging_artifacts(output: Path) -> list[Path]:
    if not output.exists():
        return []
    return [
        child
        for child in output.iterdir()
        if ".staging-" in child.name or child.name.endswith(".owner.json")
    ]


try:
    BACKEND_AVAILABLE = (
        importlib.util.find_spec("win2xcur") is not None
        and version("win2xcur") == "0.2.1"
    )
except PackageNotFoundError:
    BACKEND_AVAILABLE = False


class SyntheticBatchTests(unittest.TestCase):
    def test_empty_input_is_a_reported_failure_without_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "empty"
            source.mkdir()
            output = root / "output"

            result = convert_batch(source, output)

            self.assertFalse(result.success)
            self.assertEqual(result.set_count, 0)
            self.assertEqual(result.source_count, 0)
            self.assertEqual(result.exit_code, ExitCode.FAILURE)
            self.assertIn("NO_CURSOR_SETS", {item.code for item in result.diagnostics})
            self.assertFalse(output.exists())

    def test_damaged_set_does_not_block_later_valid_sets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "collection"
            make_cursor_set(source / "01 Good")
            damaged = make_cursor_set(source / "02 Damaged")
            (damaged / WINDOWS_FILENAMES[CursorRole.NORMAL]).write_bytes(b"corrupt")
            make_cursor_set(source / "03 Good")
            output = root / "output"
            before = hashes(source)

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=fake_convert_role_files
            ):
                result = convert_batch(source, output)

            self.assertFalse(result.success)
            self.assertEqual(result.set_count, 3)
            self.assertEqual(result.source_count, 51)
            self.assertEqual(result.success_count, 2)
            self.assertEqual(result.failure_count, 1)
            self.assertEqual(result.converted_source_count, 34)
            self.assertEqual([item.success for item in result.sets], [True, False, True])
            self.assertFalse((output / "02 Damaged").exists())
            self.assertEqual(hashes(source), before)
            self.assertEqual(staging_artifacts(output), [])
            for item in result.sets:
                if item.success:
                    validation = validate_theme(item.conversion.output)
                    self.assertTrue(
                        validation.valid,
                        "\n".join(entry.format() for entry in validation.diagnostics),
                    )

    def test_duplicate_folder_names_are_refused_without_renaming_or_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "collection"
            make_cursor_set(source / "first" / "Duplicate")
            make_cursor_set(source / "second" / "Duplicate")
            before = hashes(source)

            for output_name in ("output-one", "output-two"):
                with mock.patch(
                    "src.pipeline.convert_role_files",
                    side_effect=fake_convert_role_files,
                ):
                    result = convert_batch(source, root / output_name)
                self.assertFalse(result.success)
                self.assertIn(
                    "BATCH_THEME_ID_COLLISION", {item.code for item in result.diagnostics}
                )
                self.assertFalse((root / output_name).exists())

            self.assertEqual(hashes(source), before)

    def test_display_names_do_not_change_exact_source_folder_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "wincur"
            names = {"VS", "Ichika Cursor animation", "Café 歌姫 Cursor", "Long " * 40}
            for name in names:
                make_cursor_set(source / name)

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=fake_convert_role_files
            ), mock.patch("src.pipeline._batch_display_name", return_value="Shared Name"):
                result = convert_batch(source, root / "output")

            self.assertTrue(
                result.success,
                "\n".join(
                    diagnostic.format()
                    for item in result.sets
                    for diagnostic in item.conversion.diagnostics
                ),
            )
            self.assertEqual({path.name for path in result.output.iterdir()}, names)
            for item in result.sets:
                self.assertEqual(item.conversion.output.name, item.source.name)
                report = json.loads(
                    (item.conversion.output / "conversion-report.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(report["theme"]["id"], item.source.name)
                self.assertEqual(report["theme"]["display_name"], "Shared Name")
                self.assertTrue(validate_theme(item.conversion.output).valid)

    def test_repeated_execution_refuses_existing_themes_unless_overwrite_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "collection"
            make_cursor_set(source / "Alpha")
            make_cursor_set(source / "Beta")
            output = root / "output"

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=fake_convert_role_files
            ):
                first = convert_batch(source, output)
            output_before = hashes(output)

            with mock.patch("src.pipeline.convert_role_files") as converter:
                second = convert_batch(source, output)

            self.assertTrue(first.success)
            self.assertFalse(second.success)
            self.assertEqual(second.failure_count, 2)
            converter.assert_not_called()
            self.assertEqual(hashes(output), output_before)

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=fake_convert_role_files
            ):
                third = convert_batch(source, output, overwrite=True)

            self.assertTrue(third.success)
            self.assertEqual(
                tuple(item.theme_id for item in first.sets),
                tuple(item.theme_id for item in third.sets),
            )
            self.assertEqual(staging_artifacts(output), [])


class BatchCliTests(unittest.TestCase):
    def test_batch_handler_prints_per_set_and_aggregate_failure_summary(self) -> None:
        successful_conversion = ConversionResult(
            source=Path("source/good"),
            output=Path("output/good"),
            success=True,
            converted_roles=(CursorRole.NORMAL,),
        )
        failed_conversion = ConversionResult(
            source=Path("source/bad"),
            output=None,
            success=False,
            diagnostics=(
                Diagnostic(
                    DiagnosticSeverity.ERROR,
                    "INJECTED_FAILURE",
                    "damaged set",
                ),
            ),
        )
        batch = BatchConversionResult(
            source=Path("source"),
            output=Path("output"),
            sets=(
                BatchSetResult(
                    source=Path("source/good"),
                    display_name="Good",
                    theme_id="good",
                    source_count=17,
                    conversion=successful_conversion,
                ),
                BatchSetResult(
                    source=Path("source/bad"),
                    display_name="Bad",
                    theme_id="bad",
                    source_count=17,
                    conversion=failed_conversion,
                ),
            ),
        )
        stdout = StringIO()
        stderr = StringIO()

        with mock.patch("cursor_theme.convert_batch", return_value=batch) as converter:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = cursor_theme.main(
                    [
                        "batch",
                        "--input",
                        "source",
                        "--output",
                        "output",
                        "--overwrite",
                    ]
                )

        self.assertEqual(result, ExitCode.FAILURE)
        self.assertIn("[SUCCESS] Good", stdout.getvalue())
        self.assertIn("Sets discovered: 2", stdout.getvalue())
        self.assertIn("Source cursors accounted: 34", stdout.getvalue())
        self.assertIn("Sets published: 1", stdout.getvalue())
        self.assertIn("Sets failed: 1", stdout.getvalue())
        self.assertIn("[FAILED] Bad", stderr.getvalue())
        self.assertIn("INJECTED_FAILURE", stderr.getvalue())
        converter.assert_called_once_with(
            Path("source"), Path("output"), overwrite=True
        )


@unittest.skipUnless(
    BACKEND_AVAILABLE,
    "requires the project .venv with win2xcur==0.2.1",
)
class RealBatchTests(unittest.TestCase):
    def test_all_real_sets_convert_and_account_for_eighty_five_sources(self) -> None:
        source = PROJECT_ROOT / "wincur"
        before = hashes(source)
        expected_ids = {
            "ani file-animation-MMJ",
            "ani file-animation-N25",
            "Ichika Cursor animation",
            "Kanade Cursor animation",
            "VS",
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "output"

            result = convert_batch(source, output)

            self.assertTrue(
                result.success,
                "\n".join(
                    diagnostic.format()
                    for item in result.sets
                    for diagnostic in item.conversion.diagnostics
                ),
            )
            self.assertEqual(result.set_count, 5)
            self.assertEqual(result.source_count, 85)
            self.assertEqual(result.converted_source_count, 85)
            self.assertEqual(result.success_count, 5)
            self.assertEqual(result.failure_count, 0)
            self.assertEqual({item.theme_id for item in result.sets}, expected_ids)
            self.assertEqual(staging_artifacts(output), [])
            for item in result.sets:
                self.assertEqual(item.conversion.output.name, item.source.name)
                self.assertEqual(item.source_count, 17)
                self.assertEqual(len(item.conversion.converted_roles), 17)
                report = json.loads(
                    (item.conversion.output / "conversion-report.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(report["summary"]["input_count"], 17)
                self.assertEqual(report["summary"]["converted_count"], 17)
                validation = validate_theme(item.conversion.output)
                self.assertTrue(
                    validation.valid,
                    "\n".join(entry.format() for entry in validation.diagnostics),
                )
        self.assertEqual(hashes(source), before)


if __name__ == "__main__":
    unittest.main()
