"""Task 11 tests for safe single-set staging, orchestration, and publication."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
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
from src.mapping import load_mapping  # noqa: E402
from src.models import (  # noqa: E402
    ConversionResult,
    CursorRole,
    Diagnostic,
    DiagnosticSeverity,
    ExitCode,
)
from src.pipeline import (  # noqa: E402
    PipelineError,
    convert_set,
    create_staging_directory,
    publish_theme,
)
from src.validation import ThemeValidationResult, validate_theme  # noqa: E402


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


def png(width: int, height: int) -> bytes:
    def chunk(chunk_id: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(chunk_id + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + chunk_id + payload + struct.pack(">I", checksum)

    rows = b"".join(b"\0" + b"\x00\x00\x00\x00" * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def cur() -> bytes:
    payload = png(8, 8)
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


def make_source(root: Path) -> Path:
    source = root / "source set"
    source.mkdir()
    for filename in WINDOWS_FILENAMES.values():
        (source / filename).write_bytes(cur())
    return source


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


def staging_artifacts(output: Path) -> list[str]:
    if not output.exists():
        return []
    return sorted(
        child.name
        for child in output.iterdir()
        if ".staging-" in child.name or child.name.endswith(".owner.json")
    )


try:
    BACKEND_AVAILABLE = (
        importlib.util.find_spec("win2xcur") is not None and version("win2xcur") == "0.2.1"
    )
except PackageNotFoundError:
    BACKEND_AVAILABLE = False


class StagingAndPublicationTests(unittest.TestCase):
    def test_owned_staging_publishes_atomically_and_unowned_directory_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "output"
            staging = create_staging_directory(output, "example-theme")
            (staging / "payload").write_text("new", encoding="utf-8")

            destination = publish_theme(staging, output / "example-theme")

            self.assertEqual(destination, (output / "example-theme").resolve())
            self.assertEqual((destination / "payload").read_text(encoding="utf-8"), "new")
            self.assertEqual(staging_artifacts(output), [])

            unowned = output / ".example-theme.staging-user"
            unowned.mkdir()
            with self.assertRaisesRegex(PipelineError, "ownership marker"):
                publish_theme(unowned, output / "other-theme")
            self.assertTrue(unowned.is_dir())

    def test_staging_symlink_is_refused_even_when_target_is_owned(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            staging = create_staging_directory(output, "example-theme")
            staging_link = output / "staging-link"
            staging_link.symlink_to(staging.name, target_is_directory=True)

            with self.assertRaisesRegex(PipelineError, "must not be a symlink"):
                publish_theme(staging_link, output / "example-theme")

            self.assertTrue(staging.is_dir())
            self.assertTrue(staging_link.is_symlink())

    def test_default_publication_refuses_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            destination = output / "example-theme"
            destination.mkdir()
            (destination / "sentinel").write_text("old", encoding="utf-8")
            staging = create_staging_directory(output, "example-theme")
            (staging / "payload").write_text("new", encoding="utf-8")

            with self.assertRaisesRegex(PipelineError, "already exists"):
                publish_theme(staging, destination)

            self.assertEqual((destination / "sentinel").read_text(encoding="utf-8"), "old")
            self.assertTrue(staging.is_dir())

    def test_overwrite_cleanup_failure_rolls_back_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            destination = output / "example-theme"
            destination.mkdir()
            (destination / "sentinel").write_text("old", encoding="utf-8")
            staging = create_staging_directory(output, "example-theme")
            (staging / "payload").write_text("new", encoding="utf-8")

            with mock.patch("src.pipeline.shutil.rmtree", side_effect=PermissionError("busy")):
                with self.assertRaisesRegex(PipelineError, "existing destination restored"):
                    publish_theme(staging, destination, overwrite=True)

            self.assertEqual((destination / "sentinel").read_text(encoding="utf-8"), "old")
            self.assertFalse((destination / "payload").exists())
            self.assertEqual((staging / "payload").read_text(encoding="utf-8"), "new")

    def test_explicit_overwrite_replaces_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            destination = output / "example-theme"
            destination.mkdir()
            (destination / "sentinel").write_text("old", encoding="utf-8")
            staging = create_staging_directory(output, "example-theme")
            (staging / "payload").write_text("new", encoding="utf-8")

            published = publish_theme(staging, destination, overwrite=True)

            self.assertEqual((published / "payload").read_text(encoding="utf-8"), "new")
            self.assertFalse((published / "sentinel").exists())
            self.assertFalse(any(".backup-" in child.name for child in output.iterdir()))
            self.assertEqual(staging_artifacts(output), [])

    def test_publication_rename_failure_restores_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            destination = output / "example-theme"
            destination.mkdir()
            (destination / "sentinel").write_text("old", encoding="utf-8")
            staging = create_staging_directory(output, "example-theme")
            (staging / "payload").write_text("new", encoding="utf-8")
            real_replace = os.replace
            calls = 0

            def fail_second_replace(source, target):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise PermissionError("publication denied")
                return real_replace(source, target)

            with mock.patch("src.pipeline.os.replace", side_effect=fail_second_replace):
                with self.assertRaisesRegex(PipelineError, "atomically publish"):
                    publish_theme(staging, destination, overwrite=True)

            self.assertEqual((destination / "sentinel").read_text(encoding="utf-8"), "old")
            self.assertTrue(staging.is_dir())
            self.assertFalse(any(".backup-" in child.name for child in output.iterdir()))


class SyntheticPipelineTests(unittest.TestCase):
    def test_complete_single_set_is_packaged_validated_and_published(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = make_source(root)
            output = root / "output"
            before = hashes(source)

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=fake_convert_role_files
            ):
                result = convert_set(source, "Synthetic Theme", output)

            self.assertTrue(result.success, "\n".join(item.format() for item in result.diagnostics))
            self.assertEqual(result.output, (output / source.name).resolve())
            self.assertEqual(result.converted_roles, tuple(CursorRole))
            self.assertEqual(hashes(source), before)
            self.assertEqual(staging_artifacts(output), [])
            validation = validate_theme(result.output)
            self.assertTrue(
                validation.valid,
                "\n".join(item.format() for item in validation.diagnostics),
            )
            report = json.loads(
                (result.output / "conversion-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["summary"]["input_count"], 17)
            self.assertEqual(report["summary"]["converted_count"], 17)
            self.assertEqual(report["summary"]["failed_count"], 0)
            self.assertEqual(report["theme"]["id"], source.name)
            self.assertEqual(report["theme"]["display_name"], "Synthetic Theme")

    def test_destination_collision_is_refused_before_conversion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = make_source(root)
            output = root / "output"
            destination = output / source.name
            destination.mkdir(parents=True)
            sentinel = destination / "sentinel"
            sentinel.write_text("unchanged", encoding="utf-8")

            with mock.patch("src.pipeline.convert_role_files") as converter:
                result = convert_set(source, "Synthetic Theme", output)

            self.assertFalse(result.success)
            self.assertIn("DESTINATION_EXISTS", {item.code for item in result.diagnostics})
            converter.assert_not_called()
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged")
            self.assertEqual(staging_artifacts(output), [])

    def test_failures_in_each_staged_phase_leave_no_partial_output(self) -> None:
        validation_failure = ThemeValidationResult(
            theme=Path("staging"),
            diagnostics=(
                Diagnostic(
                    DiagnosticSeverity.ERROR,
                    "INJECTED_INVALID_THEME",
                    "injected validation failure",
                ),
            ),
            cursors={},
        )
        cases = (
            (
                "conversion",
                ("src.pipeline.convert_role_files", RuntimeError("conversion stopped")),
                None,
                "CURSOR_CONVERSION_FAILED",
            ),
            (
                "packaging",
                ("src.pipeline.create_aliases", RuntimeError("packaging stopped")),
                fake_convert_role_files,
                "ALIAS_PACKAGING_FAILED",
            ),
            (
                "validation",
                ("src.pipeline.validate_theme", validation_failure),
                fake_convert_role_files,
                "VALIDATION_FAILED",
            ),
            (
                "publication",
                ("src.pipeline.publish_theme", RuntimeError("publication stopped")),
                fake_convert_role_files,
                "PUBLICATION_FAILED",
            ),
        )
        for name, (target, injected), converter, expected_code in cases:
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as temporary_directory:
                    root = Path(temporary_directory)
                    source = make_source(root)
                    output = root / "output"
                    output.mkdir()
                    unrelated = output / ".synthetic-theme.staging-user"
                    unrelated.mkdir()
                    (unrelated / "keep").write_text("user", encoding="utf-8")
                    before = hashes(source)

                    conversion_patch = (
                        mock.patch("src.pipeline.convert_role_files", side_effect=converter)
                        if converter is not None
                        else mock.patch("src.pipeline.convert_role_files", side_effect=injected)
                    )
                    if name == "validation":
                        injection_patch = mock.patch(target, return_value=injected)
                    elif name == "conversion":
                        injection_patch = mock.patch("src.pipeline.load_mapping", wraps=load_mapping)
                    else:
                        injection_patch = mock.patch(target, side_effect=injected)
                    with conversion_patch, injection_patch:
                        result = convert_set(source, "Synthetic Theme", output)

                    self.assertFalse(result.success)
                    self.assertIn(expected_code, {item.code for item in result.diagnostics})
                    self.assertFalse((output / source.name).exists())
                    self.assertEqual(hashes(source), before)
                    self.assertTrue((unrelated / "keep").is_file())
                    owned_artifacts = [
                        name
                        for name in staging_artifacts(output)
                        if name != unrelated.name
                    ]
                    self.assertEqual(owned_artifacts, [])

    def test_keyboard_interrupt_cleans_owned_staging_and_propagates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = make_source(root)
            output = root / "output"
            before = hashes(source)

            with mock.patch(
                "src.pipeline.convert_role_files", side_effect=KeyboardInterrupt
            ):
                with self.assertRaises(KeyboardInterrupt):
                    convert_set(source, "Synthetic Theme", output)

            self.assertEqual(hashes(source), before)
            self.assertFalse((root / "output").exists())


class ConvertCliTests(unittest.TestCase):
    def test_convert_handler_reports_success_and_failure_exit_codes(self) -> None:
        success = ConversionResult(
            source=Path("source"),
            output=Path("output/theme"),
            success=True,
            converted_roles=(CursorRole.NORMAL,),
        )
        failure = ConversionResult(
            source=Path("source"),
            output=None,
            success=False,
            diagnostics=(
                Diagnostic(
                    DiagnosticSeverity.ERROR,
                    "INJECTED_FAILURE",
                    "conversion failed",
                ),
            ),
        )
        for expected, expected_code, message in (
            (success, ExitCode.SUCCESS, "Theme converted and validated"),
            (failure, ExitCode.FAILURE, "INJECTED_FAILURE"),
        ):
            with self.subTest(success=expected.success):
                stdout = StringIO()
                stderr = StringIO()
                with mock.patch("cursor_theme.convert_set", return_value=expected):
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        result = cursor_theme.main(
                            [
                                "convert",
                                "--input",
                                "source",
                                "--name",
                                "Theme",
                                "--output",
                                "output",
                            ]
                        )
                self.assertEqual(result, expected_code)
                self.assertIn(message, stdout.getvalue() + stderr.getvalue())


@unittest.skipUnless(BACKEND_AVAILABLE, "requires the project .venv with win2xcur==0.2.1")
class RealVsPipelineTests(unittest.TestCase):
    def test_real_vs_set_converts_validates_and_preserves_sources(self) -> None:
        source = PROJECT_ROOT / "wincur" / "VS"
        before = hashes(source)
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "output"

            result = convert_set(source, "Virtual Singer Task 11", output)

            self.assertTrue(result.success, "\n".join(item.format() for item in result.diagnostics))
            self.assertEqual(len(result.converted_roles), 17)
            self.assertTrue(result.output.is_dir())  # type: ignore[union-attr]
            validation = validate_theme(result.output)  # type: ignore[arg-type]
            self.assertTrue(
                validation.valid,
                "\n".join(item.format() for item in validation.diagnostics),
            )
            report = json.loads(
                (result.output / "conversion-report.json").read_text(encoding="utf-8")  # type: ignore[operator]
            )
            self.assertEqual(report["summary"]["input_count"], 17)
            self.assertEqual(report["summary"]["converted_count"], 17)
            self.assertEqual(staging_artifacts(output), [])
        self.assertEqual(hashes(source), before)


if __name__ == "__main__":
    unittest.main()
