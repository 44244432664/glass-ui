"""Task 05 tests for safe Windows cursor INF parsing."""

from __future__ import annotations

import codecs
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.discovery import discover_cursor_sets  # noqa: E402
from src.inf_parser import (  # noqa: E402
    InfEncodingError,
    InfParseError,
    InfPathError,
    InfVariableError,
    parse_inf,
    read_inf_text,
    resolve_inf_variables,
    resolve_source_path,
)
from src.models import CursorRole  # noqa: E402


def write_cursor(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"cursor")
    return path


def registry_inf(*registry_lines: str, strings: str = "") -> str:
    joined = "\n".join(registry_lines)
    return (
        "[Version]\nSignature=\"$CHICAGO$\"\n"
        "[DefaultInstall]\nAddReg=Wreg\n"
        f"[Wreg]\n{joined}\n"
        f"[Strings]\n{strings}\n"
    )


class EncodingTests(unittest.TestCase):
    def test_reads_supported_encoding_fixtures(self) -> None:
        text = "[Strings]\nSCHEME_NAME=\"Café：Theme\"\n"
        fixtures = {
            "utf8-bom.inf": codecs.BOM_UTF8 + text.encode("utf-8"),
            "utf16-le.inf": codecs.BOM_UTF16_LE + text.encode("utf-16-le"),
            "utf16-be.inf": codecs.BOM_UTF16_BE + text.encode("utf-16-be"),
            "gb18030.inf": text.encode("gb18030"),
            "cp1252.inf": "[Strings]\nSCHEME_NAME=\"Café\"\n".encode("cp1252"),
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for name, data in fixtures.items():
                with self.subTest(name=name):
                    path = root / name
                    path.write_bytes(data)
                    decoded = read_inf_text(path)
                    self.assertIn("SCHEME_NAME", decoded)

    def test_reports_actionable_truncated_utf16(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "broken.inf"
            path.write_bytes(codecs.BOM_UTF16_LE + b"[")

            with self.assertRaisesRegex(InfEncodingError, "UTF-16"):
                read_inf_text(path)

    def test_missing_inf_names_filename_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "missing.inf"

            with self.assertRaisesRegex(FileNotFoundError, "filename-based role fallback"):
                read_inf_text(path)


class VariableTests(unittest.TestCase):
    def test_resolves_variables_case_insensitively_and_recursively(self) -> None:
        variables = {"Folder": '"Cursors"', "Pointer": '"%folder%\\Normal.ani"'}

        self.assertEqual(
            resolve_inf_variables("%POINTER%", variables),
            "Cursors\\Normal.ani",
        )

    def test_missing_variable_is_actionable(self) -> None:
        with self.assertRaisesRegex(InfVariableError, "%missing%"):
            resolve_inf_variables("%missing%", {})

    def test_variable_cycle_is_rejected(self) -> None:
        with self.assertRaisesRegex(InfVariableError, "cyclic"):
            resolve_inf_variables("%one%", {"one": "%two%", "two": "%one%"})


class SourcePathTests(unittest.TestCase):
    def test_resolves_case_insensitively_inside_input_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            expected = write_cursor(root / "Nested" / "Normal.ANI").resolve()

            result = resolve_source_path(root, "nested\\normal.ani")

            self.assertEqual(result, expected)

    def test_rejects_absolute_and_parent_traversal_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for reference in ("../outside.ani", "..\\outside.ani", "C:\\outside.ani", "/tmp/x.ani"):
                with self.subTest(reference=reference):
                    with self.assertRaises(InfPathError):
                        resolve_source_path(root, reference)

    def test_rejects_source_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target = write_cursor(root / "Normal.ani")
            (root / "Alias.ani").symlink_to(target)

            with self.assertRaisesRegex(InfPathError, "symlink"):
                resolve_source_path(root, "Alias.ani")


class ParserFixtureTests(unittest.TestCase):
    def test_parses_registry_role_and_ignores_executable_instructions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            normal = write_cursor(root / "Normal.ani").resolve()
            marker = root / "must-not-exist"
            text = registry_inf(
                'HKCU,"Control Panel\\Cursors",Arrow,0x00020000,"%pointer%"',
                strings='pointer="Normal.ani"\nSCHEME_NAME="Safe Theme"',
            )
            text += f'\n[RunPreSetupCommands]\ntouch "{marker}"\n'
            inf = root / "install.inf"
            inf.write_text(text, encoding="utf-8")

            parsed = parse_inf(inf)

            self.assertEqual(parsed.scheme_name, "Safe Theme")
            self.assertEqual(parsed.roles[CursorRole.NORMAL], normal)
            self.assertFalse(marker.exists())

    def test_strings_are_used_when_registry_section_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            normal = write_cursor(root / "Normal.ani").resolve()
            inf = root / "install.inf"
            inf.write_text(
                '[Version]\nSignature="$CHICAGO$"\n[Strings]\n'
                'pointer="Normal.ani"\nSCHEME_NAME="Fallback"\n',
                encoding="utf-8",
            )

            parsed = parse_inf(inf)

            self.assertTrue(parsed.used_strings_fallback)
            self.assertEqual(parsed.roles, {CursorRole.NORMAL: normal})

    def test_conflicting_duplicate_role_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_cursor(root / "One.ani")
            write_cursor(root / "Two.ani")
            inf = root / "install.inf"
            inf.write_text(
                registry_inf(
                    'HKCU,"Control Panel\\Cursors",Arrow,0x00020000,"One.ani"',
                    'HKCU,"Control Panel\\Cursors",Arrow,0x00020000,"Two.ani"',
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(InfParseError, "conflicting duplicate"):
                parse_inf(inf)

    def test_duplicate_string_variable_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            inf = root / "install.inf"
            inf.write_text(
                '[Version]\nSignature="$CHICAGO$"\n[Strings]\n'
                'pointer="One.ani"\nPOINTER="Two.ani"\n',
                encoding="utf-8",
            )

            with self.assertRaisesRegex(InfParseError, "duplicate assignment"):
                parse_inf(inf)

    def test_malformed_section_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            inf = Path(temporary_directory) / "install.inf"
            inf.write_text("[Strings\npointer=Normal.ani\n", encoding="utf-8")

            with self.assertRaisesRegex(InfParseError, "malformed section"):
                parse_inf(inf)

    def test_strings_fallback_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            base = Path(temporary_directory)
            root = base / "theme"
            root.mkdir()
            write_cursor(base / "outside.ani")
            inf = root / "install.inf"
            inf.write_text(
                '[Version]\nSignature="$CHICAGO$"\n[Strings]\n'
                'pointer="..\\outside.ani"\n',
                encoding="utf-8",
            )

            with self.assertRaisesRegex(InfPathError, "escapes"):
                parse_inf(inf)


class RealInfTests(unittest.TestCase):
    def test_all_real_inf_files_map_all_seventeen_roles(self) -> None:
        cursor_sets = discover_cursor_sets(PROJECT_ROOT / "wincur")
        expected_roles = set(CursorRole)

        for cursor_set in cursor_sets:
            with self.subTest(cursor_set=cursor_set.name):
                self.assertIsNotNone(cursor_set.inf_path)
                parsed = parse_inf(cursor_set.inf_path)  # type: ignore[arg-type]
                self.assertEqual(set(parsed.roles), expected_roles)
                self.assertEqual(len(parsed.roles), 17)
                self.assertTrue(all(path.parent == cursor_set.root for path in parsed.roles.values()))
                self.assertEqual(parsed.roles[CursorRole.NORMAL].name, "Normal.ani")
                self.assertEqual(parsed.roles[CursorRole.PERSON].name, "Person.ani")
                self.assertEqual(parsed.roles[CursorRole.PIN].name, "Pin.ani")

    def test_n25_gb18030_name_is_decoded_without_replacement(self) -> None:
        inf = PROJECT_ROOT / "wincur" / "ani file-animation-N25" / "install.inf"

        parsed = parse_inf(inf)

        self.assertEqual(parsed.scheme_name, "Nightcord at 25：00")
        self.assertNotIn("�", parsed.scheme_name)


if __name__ == "__main__":
    unittest.main()
