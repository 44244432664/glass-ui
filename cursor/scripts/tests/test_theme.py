"""Task 09 tests for Xcursor theme directories, aliases, and reports."""

from __future__ import annotations

import configparser
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.models import (  # noqa: E402
    CursorFrame,
    CursorMetadata,
    CursorRole,
    Diagnostic,
    DiagnosticSeverity,
)
from src.theme import (  # noqa: E402
    ConversionReportEntry,
    ThemeError,
    create_aliases,
    make_theme_id,
    write_conversion_report,
    write_index_theme,
)


class ThemeIdTests(unittest.TestCase):
    def test_unicode_names_are_stable_safe_and_bounded(self) -> None:
        self.assertEqual(make_theme_id("Café 歌姫 Cursor"), "cafe-cursor")
        pure_unicode = make_theme_id("歌姫カーソル")
        self.assertRegex(pure_unicode, r"^cursor-theme-[0-9a-f]{12}$")
        self.assertEqual(pure_unicode, make_theme_id("歌姫カーソル"))

        traversal = make_theme_id("../../Escape Theme")
        self.assertEqual(traversal, "escape-theme")
        self.assertNotIn("/", traversal)
        self.assertNotIn("..", traversal)

        long_id = make_theme_id("Very Long Theme " * 30)
        self.assertLessEqual(len(long_id), 80)
        self.assertRegex(long_id, r"^[a-z0-9][a-z0-9-]*$")

    def test_normalization_collision_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_root = Path(temporary_directory)
            existing_id = make_theme_id("Café Theme")
            (output_root / existing_id).mkdir()

            with self.assertRaisesRegex(ThemeError, "theme ID collision"):
                make_theme_id("Cafe Theme", existing_ids=output_root.iterdir())

    def test_empty_or_multiline_display_names_are_rejected(self) -> None:
        for name in ("", "   ", "name\nother"):
            with self.subTest(name=name):
                with self.assertRaises(ThemeError):
                    make_theme_id(name)


class IndexThemeTests(unittest.TestCase):
    def test_writes_unicode_metadata_and_creates_cursor_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = root / make_theme_id("歌姫 Cursor")

            index_path = write_index_theme(
                theme,
                "歌姫 Cursor",
                comment="Windows から変換したカーソル",
            )

            self.assertEqual(index_path, theme / "index.theme")
            self.assertTrue((theme / "cursors").is_dir())
            parser = configparser.ConfigParser(interpolation=None)
            parser.read(index_path, encoding="utf-8")
            metadata = parser["Icon Theme"]
            self.assertEqual(metadata["Name"], "歌姫 Cursor")
            self.assertEqual(metadata["Comment"], "Windows から変換したカーソル")
            self.assertEqual(metadata["Example"], "default")
            self.assertEqual(metadata["Inherits"], "Adwaita")

    def test_rejects_metadata_injection_and_existing_index(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            theme = Path(temporary_directory) / "theme"
            with self.assertRaisesRegex(ThemeError, "single line"):
                write_index_theme(theme, "Unsafe\nInherits=Outside")
            self.assertFalse(theme.exists())

            write_index_theme(theme, "Safe Theme")
            with self.assertRaisesRegex(ThemeError, "already exists"):
                write_index_theme(theme, "Other Theme")


class AliasTests(unittest.TestCase):
    def test_creates_relative_symlinks_to_canonical_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cursors = Path(temporary_directory)
            (cursors / "default").write_bytes(b"normal-xcursor")
            (cursors / "pointer").write_bytes(b"link-xcursor")

            created = create_aliases(
                cursors,
                {"left_ptr": "default", "arrow": "default", "hand2": "pointer"},
            )

            self.assertEqual(list(created), ["arrow", "hand2", "left_ptr"])
            for alias, target in {
                "left_ptr": "default",
                "arrow": "default",
                "hand2": "pointer",
            }.items():
                path = cursors / alias
                self.assertTrue(path.is_symlink())
                self.assertEqual(os.readlink(path), target)
                self.assertFalse(os.path.isabs(os.readlink(path)))
                self.assertEqual(path.resolve(), (cursors / target).resolve())
            with self.assertRaises(TypeError):
                created["watch"] = cursors / "wait"  # type: ignore[index]

    def test_explicit_copy_fallback_creates_regular_alias_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cursors = Path(temporary_directory)
            payload = b"Xcur-canonical"
            (cursors / "default").write_bytes(payload)

            created = create_aliases(
                cursors,
                {"left_ptr": "default", "arrow": "default"},
                use_symlinks=False,
            )

            self.assertTrue(all(path.is_file() for path in created.values()))
            self.assertTrue(all(not path.is_symlink() for path in created.values()))
            self.assertTrue(all(path.read_bytes() == payload for path in created.values()))

    def test_collisions_and_missing_targets_are_rejected_before_writes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            cursors = Path(temporary_directory)
            (cursors / "default").write_bytes(b"canonical")

            cases = (
                ({"DEFAULT": "default"}, "alias name collision"),
                ({"left_ptr": "missing"}, "target is missing"),
                ({"Alias": "default", "alias": "default"}, "alias name collision"),
                ({"../escape": "default"}, "unsafe alias name"),
            )
            for aliases, message in cases:
                with self.subTest(aliases=aliases):
                    with self.assertRaisesRegex(ThemeError, message):
                        create_aliases(cursors, aliases)
                    self.assertEqual(
                        sorted(path.name for path in cursors.iterdir()), ["default"]
                    )


class ConversionReportTests(unittest.TestCase):
    def make_theme(self, root: Path) -> tuple[Path, Path]:
        source_root = root / "source"
        source_root.mkdir()
        theme = root / "output" / "virtual-singer"
        theme.parent.mkdir()
        write_index_theme(theme, "Virtual Singer 歌姫")
        return source_root, theme

    def metadata(self, source: Path, *, width: int = 32, height: int = 33) -> CursorMetadata:
        return CursorMetadata(
            source_path=source,
            format="ani",
            frames=(
                CursorFrame(
                    width=width,
                    height=height,
                    hotspot_x=3,
                    hotspot_y=4,
                    delay_ms=5000 / 60,
                    nominal_size=width,
                    sequence_index=0,
                    image_index=0,
                ),
            ),
            frame_count=1,
            step_count=1,
            playback_order=(0,),
            delays_ms=(5000 / 60,),
        )

    def test_report_accounts_for_success_custom_failure_and_missing_result(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root, theme = self.make_theme(root)
            normal = source_root / "Normal.ani"
            pin = source_root / "Pin.ani"
            broken = source_root / "Broken.ani"
            unknown = source_root / "Mystery.ani"
            for source in (normal, pin, broken, unknown):
                source.write_bytes(b"source")
            default_output = theme / "cursors" / "default"
            pin_output = theme / "cursors" / "pin"
            default_output.write_bytes(b"Xcur-normal")
            pin_output.write_bytes(b"Xcur-pin")

            entries = (
                ConversionReportEntry(
                    source=normal,
                    success=True,
                    role=CursorRole.NORMAL,
                    canonical_name="default",
                    output=default_output,
                    aliases=("arrow", "left_ptr"),
                    metadata=self.metadata(normal, width=32, height=33),
                ),
                ConversionReportEntry(
                    source=pin,
                    success=True,
                    role=CursorRole.PIN,
                    canonical_name="pin",
                    output=pin_output,
                    custom=True,
                    metadata=self.metadata(pin, width=24, height=24),
                ),
                ConversionReportEntry(
                    source=broken,
                    success=False,
                    role=CursorRole.HELP,
                    canonical_name="help",
                    diagnostics=(
                        Diagnostic(
                            DiagnosticSeverity.ERROR,
                            "CONVERSION_FAILED",
                            "source cursor is corrupt",
                            broken,
                        ),
                    ),
                ),
            )

            report_path = write_conversion_report(
                theme,
                theme_id="virtual-singer",
                display_name="Virtual Singer 歌姫",
                source_root=source_root,
                source_files=(unknown, pin, normal, broken),
                entries=entries,
                diagnostics=(
                    Diagnostic(
                        DiagnosticSeverity.WARNING,
                        "PARTIAL_THEME",
                        "some inputs failed",
                        source_root,
                    ),
                ),
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))

            self.assertEqual(report["schema_version"], 1)
            self.assertEqual(report["theme"]["display_name"], "Virtual Singer 歌姫")
            self.assertEqual(report["theme"]["inherits"], ["Adwaita"])
            self.assertEqual(
                report["summary"],
                {
                    "input_count": 4,
                    "converted_count": 2,
                    "failed_count": 2,
                    "custom_role_count": 1,
                },
            )
            self.assertEqual(
                [item["source"] for item in report["inputs"]],
                ["Broken.ani", "Mystery.ani", "Normal.ani", "Pin.ani"],
            )
            by_source = {item["source"]: item for item in report["inputs"]}
            self.assertEqual(by_source["Normal.ani"]["output"], "cursors/default")
            self.assertEqual(by_source["Normal.ani"]["aliases"], ["arrow", "left_ptr"])
            image = by_source["Normal.ani"]["source_metadata"]["images"][0]
            self.assertEqual(
                (image["width"], image["height"], image["hotspot_x"], image["hotspot_y"]),
                (32, 33, 3, 4),
            )
            self.assertAlmostEqual(
                by_source["Normal.ani"]["source_metadata"]["delays_ms"][0],
                83.333333,
                places=5,
            )
            self.assertTrue(by_source["Pin.ani"]["custom"])
            self.assertEqual(by_source["Pin.ani"]["role"], "pin")
            self.assertEqual(
                by_source["Broken.ani"]["diagnostics"][0]["code"],
                "CONVERSION_FAILED",
            )
            self.assertEqual(
                by_source["Mystery.ani"]["diagnostics"][0]["code"],
                "MISSING_CONVERSION_RESULT",
            )
            self.assertEqual(report["diagnostics"][0]["code"], "PARTIAL_THEME")
            self.assertTrue((theme / "index.theme").is_file())
            self.assertTrue((theme / "cursors").is_dir())
            self.assertEqual(report_path, theme / "conversion-report.json")

    def test_report_rejects_output_escape_unknown_inputs_and_name_collisions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root, theme = self.make_theme(root)
            first = source_root / "First.ani"
            second = source_root / "Second.ani"
            outside_source = root / "Outside.ani"
            for source in (first, second, outside_source):
                source.write_bytes(b"source")
            outside_output = root / "escaped-output"
            outside_output.write_bytes(b"Xcur")

            with self.assertRaisesRegex(ThemeError, "outside cursors/ or misnamed"):
                write_conversion_report(
                    theme,
                    theme_id="safe-theme",
                    display_name="Safe Theme",
                    source_root=source_root,
                    source_files=(first,),
                    entries=(
                        ConversionReportEntry(
                            source=first,
                            success=True,
                            role=CursorRole.NORMAL,
                            canonical_name="default",
                            output=outside_output,
                        ),
                    ),
                )

            with self.assertRaisesRegex(ThemeError, "does not correspond"):
                write_conversion_report(
                    theme,
                    theme_id="safe-theme",
                    display_name="Safe Theme",
                    source_root=source_root,
                    source_files=(first,),
                    entries=(ConversionReportEntry(source=second, success=False),),
                )

            with self.assertRaisesRegex(ThemeError, "name collision"):
                write_conversion_report(
                    theme,
                    theme_id="safe-theme",
                    display_name="Safe Theme",
                    source_root=source_root,
                    source_files=(first, second),
                    entries=(
                        ConversionReportEntry(
                            source=first,
                            success=False,
                            canonical_name="default",
                        ),
                        ConversionReportEntry(
                            source=second,
                            success=False,
                            canonical_name="DEFAULT",
                        ),
                    ),
                )

            self.assertFalse((theme / "conversion-report.json").exists())

    def test_report_is_deterministic_and_requires_explicit_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_root, theme = self.make_theme(root)
            source = source_root / "Failed.ani"
            source.write_bytes(b"source")
            arguments = {
                "theme_id": "deterministic",
                "display_name": "Deterministic",
                "source_root": source_root,
                "source_files": (source,),
                "entries": (ConversionReportEntry(source=source, success=False),),
            }

            report_path = write_conversion_report(theme, **arguments)
            first = report_path.read_bytes()
            with self.assertRaisesRegex(ThemeError, "already exists"):
                write_conversion_report(theme, **arguments)
            write_conversion_report(theme, overwrite=True, **arguments)

            self.assertEqual(first, report_path.read_bytes())


if __name__ == "__main__":
    unittest.main()
