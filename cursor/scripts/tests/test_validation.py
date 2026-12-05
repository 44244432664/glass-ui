"""Task 10 tests for independent Xcursor and complete-theme validation."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
CLI = SCRIPTS_DIR / "cursor_theme.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.mapping import load_mapping  # noqa: E402
from src.models import CursorFrame, CursorMetadata, CursorRole, ExitCode  # noqa: E402
from src.theme import (  # noqa: E402
    ConversionReportEntry,
    create_aliases,
    write_conversion_report,
    write_index_theme,
)
from src.validation import (  # noqa: E402
    REQUIRED_ROLES,
    XcursorInspectionError,
    compare_cursor_metadata,
    inspect_xcursor,
    validate_aliases,
    validate_theme,
)


Image = tuple[int, int, int, int, int, int, bytes]


def xcursor_blob(frames: tuple[tuple[Image, ...], ...]) -> bytes:
    chunks: list[tuple[int, bytes]] = []
    for frame in frames:
        for nominal, width, height, hotspot_x, hotspot_y, delay_ms, pixel in frame:
            if len(pixel) != 4:
                raise ValueError("pixel must be one BGRA value")
            image_header = struct.pack(
                "<IIIIIIIII",
                36,
                0xFFFD0002,
                nominal,
                1,
                width,
                height,
                hotspot_x,
                hotspot_y,
                delay_ms,
            )
            chunks.append((nominal, image_header + pixel * (width * height)))
    file_header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(chunks))
    offset = 16 + len(chunks) * 12
    toc: list[bytes] = []
    for nominal, chunk in chunks:
        toc.append(struct.pack("<III", 0xFFFD0002, nominal, offset))
        offset += len(chunk)
    return file_header + b"".join(toc) + b"".join(chunk for _, chunk in chunks)


def write_xcursor(
    path: Path,
    *,
    width: int = 8,
    height: int = 8,
    hotspot_x: int = 1,
    hotspot_y: int = 2,
    delay_ms: int = 0,
) -> None:
    path.write_bytes(
        xcursor_blob(
            (
                (
                    (
                        width,
                        width,
                        height,
                        hotspot_x,
                        hotspot_y,
                        delay_ms,
                        b"\x00\x00\x00\x00",
                    ),
                ),
            )
        )
    )


def source_metadata(source: Path) -> CursorMetadata:
    return CursorMetadata(
        source_path=source,
        format="cur",
        frames=(
            CursorFrame(
                width=8,
                height=8,
                hotspot_x=1,
                hotspot_y=2,
                delay_ms=0,
                nominal_size=8,
                sequence_index=0,
                image_index=0,
            ),
        ),
        frame_count=1,
        step_count=1,
        playback_order=(0,),
        delays_ms=(0.0,),
    )


def build_valid_theme(root: Path, *, include_optional: bool = False) -> Path:
    config = load_mapping()
    source_root = root / "source"
    source_root.mkdir()
    theme = root / "valid-theme"
    write_index_theme(theme, "Valid Theme")
    roles = tuple(CursorRole) if include_optional else REQUIRED_ROLES
    entries: list[ConversionReportEntry] = []
    source_files: list[Path] = []
    aliases: dict[str, str] = {}
    for role in roles:
        role_mapping = config.roles[role]
        source = source_root / f"{role.value}.cur"
        source.write_bytes(b"source")
        source_files.append(source)
        output = theme / "cursors" / role_mapping.canonical
        write_xcursor(output)
        aliases.update({alias: role_mapping.canonical for alias in role_mapping.aliases})
        entries.append(
            ConversionReportEntry(
                source=source,
                success=True,
                role=role,
                canonical_name=role_mapping.canonical,
                output=output,
                aliases=role_mapping.aliases,
                custom=role_mapping.custom,
                metadata=source_metadata(source),
            )
        )
    create_aliases(theme / "cursors", aliases)
    write_conversion_report(
        theme,
        theme_id="valid-theme",
        display_name="Valid Theme",
        source_root=source_root,
        source_files=source_files,
        entries=entries,
    )
    return theme


class XcursorInspectionTests(unittest.TestCase):
    def test_parses_complete_animated_multisize_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "animated"
            path.write_bytes(
                xcursor_blob(
                    (
                        (
                            (16, 16, 16, 1, 2, 83, b"\x00\x00\x00\x00"),
                            (32, 32, 33, 3, 4, 83, b"\x20\x10\x08\x40"),
                        ),
                        (
                            (16, 16, 16, 5, 6, 116, b"\x00\x00\x00\xff"),
                            (32, 32, 33, 7, 8, 116, b"\x01\x02\x03\xff"),
                        ),
                    )
                )
            )

            metadata = inspect_xcursor(path)

            self.assertEqual(metadata.format, "xcursor")
            self.assertEqual(metadata.frame_count, 2)
            self.assertEqual(metadata.step_count, 2)
            self.assertEqual(metadata.playback_order, (0, 1))
            self.assertEqual(metadata.delays_ms, (83.0, 116.0))
            self.assertEqual(
                [
                    (
                        frame.sequence_index,
                        frame.nominal_size,
                        frame.width,
                        frame.height,
                        frame.hotspot_x,
                        frame.hotspot_y,
                    )
                    for frame in metadata.frames
                ],
                [
                    (0, 16, 16, 16, 1, 2),
                    (0, 32, 32, 33, 3, 4),
                    (1, 16, 16, 16, 5, 6),
                    (1, 32, 32, 33, 7, 8),
                ],
            )

    def test_signature_alone_corrupt_headers_and_truncated_pixels_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            valid = xcursor_blob(
                (((8, 8, 8, 1, 2, 0, b"\x00\x00\x00\x00"),),)
            )
            cases = {
                "signature-only": b"Xcur",
                "wrong-version": valid[:8] + struct.pack("<I", 2) + valid[12:],
                "truncated-pixels": valid[:-1],
                "trailing-data": valid + b"garbage",
            }
            for name, data in cases.items():
                with self.subTest(name=name):
                    path = root / name
                    path.write_bytes(data)
                    with self.assertRaises(XcursorInspectionError):
                        inspect_xcursor(path)

    def test_out_of_bounds_hotspot_and_unpremultiplied_pixel_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            hotspot = root / "hotspot"
            hotspot.write_bytes(
                xcursor_blob((((8, 8, 8, 8, 0, 0, b"\x00\x00\x00\x00"),),))
            )
            alpha = root / "alpha"
            alpha.write_bytes(
                xcursor_blob((((8, 8, 8, 0, 0, 0, b"\xff\x00\x00\x80"),),))
            )

            with self.assertRaisesRegex(XcursorInspectionError, "hotspot"):
                inspect_xcursor(hotspot)
            with self.assertRaisesRegex(XcursorInspectionError, "premultiplied"):
                inspect_xcursor(alpha)


class MetadataComparisonTests(unittest.TestCase):
    def test_reordered_playback_and_submillisecond_rounding_compare_cleanly(self) -> None:
        source = CursorMetadata(
            source_path=Path("source.ani"),
            format="ani",
            frames=(
                CursorFrame(16, 16, 1, 1, nominal_size=16, sequence_index=0),
                CursorFrame(16, 16, 2, 2, nominal_size=16, sequence_index=1),
            ),
            frame_count=2,
            step_count=3,
            playback_order=(1, 0, 1),
            delays_ms=(5000 / 60, 7000 / 60, 11000 / 60),
        )
        generated = CursorMetadata(
            source_path=Path("generated"),
            format="xcursor",
            frames=(
                CursorFrame(16, 16, 2, 2, delay_ms=83, nominal_size=16, sequence_index=0),
                CursorFrame(16, 16, 1, 1, delay_ms=116, nominal_size=16, sequence_index=1),
                CursorFrame(16, 16, 2, 2, delay_ms=183, nominal_size=16, sequence_index=2),
            ),
            frame_count=3,
            step_count=3,
            playback_order=(0, 1, 2),
            delays_ms=(83, 116, 183),
        )

        self.assertEqual(compare_cursor_metadata(source, generated), ())

    def test_dimension_hotspot_and_timing_mismatches_are_actionable(self) -> None:
        source = source_metadata(Path("source.cur"))
        generated = CursorMetadata(
            source_path=Path("generated"),
            format="xcursor",
            frames=(
                CursorFrame(
                    7,
                    8,
                    2,
                    3,
                    delay_ms=2,
                    nominal_size=8,
                    sequence_index=0,
                ),
            ),
            frame_count=1,
            step_count=1,
            playback_order=(0,),
            delays_ms=(2,),
        )

        diagnostics = compare_cursor_metadata(source, generated)
        codes = {item.code for item in diagnostics}

        self.assertIn("DIMENSION_MISMATCH", codes)
        self.assertIn("HOTSPOT_MISMATCH", codes)
        self.assertIn("DELAY_MISMATCH", codes)
        self.assertTrue(all(item.message for item in diagnostics))


class AliasValidationTests(unittest.TestCase):
    def test_detects_broken_cycle_and_escaping_links(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            cursors = root / "cursors"
            cursors.mkdir()
            (root / "outside").write_bytes(b"outside")
            (cursors / "broken").symlink_to("missing")
            (cursors / "cycle-a").symlink_to("cycle-b")
            (cursors / "cycle-b").symlink_to("cycle-a")
            (cursors / "escape").symlink_to("../outside")

            diagnostics = validate_aliases(cursors)
            codes = {item.code for item in diagnostics}

            self.assertIn("BROKEN_ALIAS", codes)
            self.assertIn("ALIAS_CYCLE", codes)
            self.assertIn("ALIAS_ESCAPES_CURSOR_DIR", codes)

    def test_validates_explicit_copy_alias_contents(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cursors = Path(temporary_directory)
            (cursors / "default").write_bytes(b"canonical")
            (cursors / "left_ptr").write_bytes(b"canonical")

            self.assertEqual(
                validate_aliases(cursors, {"left_ptr": "default"}),
                (),
            )
            (cursors / "left_ptr").write_bytes(b"changed")
            self.assertIn(
                "ALIAS_COPY_MISMATCH",
                {item.code for item in validate_aliases(cursors, {"left_ptr": "default"})},
            )


class ThemeValidationTests(unittest.TestCase):
    def test_known_good_theme_with_standard_roles_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))

            result = validate_theme(theme)

            self.assertTrue(result.valid, "\n".join(item.format() for item in result.diagnostics))
            self.assertEqual(len(result.cursors), len(REQUIRED_ROLES))
            self.assertEqual(result.diagnostics, ())

    def test_missing_required_canonical_role_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))
            (theme / "cursors" / "default").unlink()

            result = validate_theme(theme)
            codes = {item.code for item in result.diagnostics}

            self.assertFalse(result.valid)
            self.assertIn("MISSING_CANONICAL_CURSOR", codes)
            self.assertIn("MISSING_REQUIRED_ROLE", codes)
            self.assertIn("MISSING_EXAMPLE_CURSOR", codes)

    def test_corrupt_and_truncated_canonical_files_are_detected(self) -> None:
        for corruption in ("header", "truncate"):
            with self.subTest(corruption=corruption):
                with tempfile.TemporaryDirectory() as temporary_directory:
                    theme = build_valid_theme(Path(temporary_directory))
                    default = theme / "cursors" / "default"
                    data = default.read_bytes()
                    if corruption == "header":
                        default.write_bytes(b"Xcur" + data[4:12])
                    else:
                        default.write_bytes(data[:-1])

                    result = validate_theme(theme)

                    self.assertFalse(result.valid)
                    self.assertIn("INVALID_XCURSOR", {item.code for item in result.diagnostics})

    def test_altered_dimensions_hotspots_and_timing_are_detected(self) -> None:
        cases = {
            "dimensions": (7, 8, 1, 2, 0, "DIMENSION_MISMATCH"),
            "hotspot": (8, 8, 2, 2, 0, "HOTSPOT_MISMATCH"),
            "timing": (8, 8, 1, 2, 5, "DELAY_MISMATCH"),
        }
        for name, (width, height, hotspot_x, hotspot_y, delay, expected_code) in cases.items():
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as temporary_directory:
                    theme = build_valid_theme(Path(temporary_directory))
                    write_xcursor(
                        theme / "cursors" / "default",
                        width=width,
                        height=height,
                        hotspot_x=hotspot_x,
                        hotspot_y=hotspot_y,
                        delay_ms=delay,
                    )

                    result = validate_theme(theme)

                    self.assertFalse(result.valid)
                    self.assertIn(expected_code, {item.code for item in result.diagnostics})

    def test_alias_cycle_and_escape_make_complete_theme_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))
            cursors = theme / "cursors"
            (cursors / "cycle-a").symlink_to("cycle-b")
            (cursors / "cycle-b").symlink_to("cycle-a")
            (cursors / "escape").symlink_to("../../outside")

            result = validate_theme(theme)
            codes = {item.code for item in result.diagnostics}

            self.assertFalse(result.valid)
            self.assertIn("ALIAS_CYCLE", codes)
            self.assertIn("ALIAS_ESCAPES_CURSOR_DIR", codes)

    def test_report_source_accounting_mismatch_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))
            report_path = theme / "conversion-report.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["summary"]["input_count"] += 1
            report_path.write_text(json.dumps(report), encoding="utf-8")

            result = validate_theme(theme)

            self.assertFalse(result.valid)
            self.assertIn(
                "SOURCE_ACCOUNTING_MISMATCH",
                {item.code for item in result.diagnostics},
            )


class ValidateCliTests(unittest.TestCase):
    def run_cli(self, theme: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), "validate", str(theme)],
            capture_output=True,
            check=False,
            text=True,
        )

    def test_validate_cli_returns_zero_for_good_theme(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))

            result = self.run_cli(theme)

            self.assertEqual(result.returncode, ExitCode.SUCCESS, result.stderr)
            self.assertIn("Theme is valid", result.stdout)
            self.assertIn("Canonical cursors inspected: 15", result.stdout)

    def test_validate_cli_returns_nonzero_and_actionable_error_for_bad_theme(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = build_valid_theme(Path(temporary_directory))
            default = theme / "cursors" / "default"
            default.write_bytes(default.read_bytes()[:-1])

            result = self.run_cli(theme)

            self.assertEqual(result.returncode, ExitCode.FAILURE)
            self.assertIn("INVALID_XCURSOR", result.stderr)
            self.assertIn("truncated Xcursor pixel data", result.stderr)
            self.assertIn("Theme validation failed", result.stderr)


if __name__ == "__main__":
    unittest.main()
