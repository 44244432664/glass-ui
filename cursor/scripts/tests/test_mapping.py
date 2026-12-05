"""Task 07 tests for role resolution and Xcursor alias planning."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
MAPPING_PATH = SCRIPTS_DIR / "cursor-map.json"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.discovery import discover_cursor_sets  # noqa: E402
from src.inf_parser import parse_inf  # noqa: E402
from src.mapping import (  # noqa: E402
    MappingError,
    build_alias_plan,
    load_mapping,
    resolve_roles,
)
from src.models import CursorRole, CursorSet, DiagnosticSeverity  # noqa: E402


WINDOWS_FILENAMES = {
    CursorRole.NORMAL: "Normal.ani",
    CursorRole.HELP: "Help.ani",
    CursorRole.WORKING: "Working.ani",
    CursorRole.BUSY: "Busy.ani",
    CursorRole.PRECISION: "Precision.ani",
    CursorRole.TEXT: "Text.ani",
    CursorRole.HANDWRITING: "Handwriting.ani",
    CursorRole.UNAVAILABLE: "Unavailable.ani",
    CursorRole.VERTICAL: "Vertical.ani",
    CursorRole.HORIZONTAL: "Horizontal.ani",
    CursorRole.DIAGONAL_1: "Diagonal1.ani",
    CursorRole.DIAGONAL_2: "Diagonal2.ani",
    CursorRole.MOVE: "Move.ani",
    CursorRole.ALTERNATE: "Alternate.ani",
    CursorRole.LINK: "Link.ani",
    CursorRole.PIN: "Pin.ani",
    CursorRole.PERSON: "Person.ani",
}


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"cursor")
    return path.resolve()


def write_modified_mapping(root: Path, modifier) -> Path:
    data = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    modifier(data)
    path = root / "mapping.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class MappingConfigurationTests(unittest.TestCase):
    def test_default_mapping_covers_every_role_and_key_directional_aliases(self) -> None:
        config = load_mapping()

        self.assertEqual(set(config.roles), set(CursorRole))
        self.assertIn("se-resize", config.roles[CursorRole.DIAGONAL_1].aliases)
        self.assertIn("ne-resize", config.roles[CursorRole.DIAGONAL_2].aliases)
        self.assertEqual(config.roles[CursorRole.PIN].canonical, "pin")
        self.assertTrue(config.roles[CursorRole.PIN].custom)
        self.assertEqual(config.roles[CursorRole.PERSON].canonical, "person")
        self.assertTrue(config.roles[CursorRole.PERSON].custom)

    def test_all_canonical_and_alias_names_are_globally_unique(self) -> None:
        config = load_mapping()
        names = [
            name.casefold()
            for role_mapping in config.roles.values()
            for name in (role_mapping.canonical, *role_mapping.aliases)
        ]

        self.assertEqual(len(names), len(set(names)))

    def test_rejects_alias_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = write_modified_mapping(
                Path(temporary_directory),
                lambda data: data["roles"]["normal"]["aliases"].append("pointer"),
            )

            with self.assertRaisesRegex(MappingError, "conflict"):
                load_mapping(path)

    def test_rejects_unsafe_output_name(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = write_modified_mapping(
                Path(temporary_directory),
                lambda data: data["roles"]["normal"].update(canonical="../escape"),
            )

            with self.assertRaisesRegex(MappingError, "unsafe"):
                load_mapping(path)

    def test_rejects_missing_and_unknown_roles(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            missing = write_modified_mapping(root, lambda data: data["roles"].pop("pin"))
            with self.assertRaisesRegex(MappingError, "missing roles"):
                load_mapping(missing)

            unknown = write_modified_mapping(
                root, lambda data: data["roles"].update(mystery=data["roles"]["pin"])
            )
            with self.assertRaisesRegex(MappingError, "unknown cursor role"):
                load_mapping(unknown)

    def test_rejects_malformed_json(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "mapping.json"
            path.write_text("{broken", encoding="utf-8")

            with self.assertRaisesRegex(MappingError, "could not load"):
                load_mapping(path)


class RoleResolutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_mapping()

    def test_filename_fallback_resolves_all_seventeen_roles_and_reports_each(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            files = tuple(touch(root / filename) for filename in WINDOWS_FILENAMES.values())
            cursor_set = CursorSet(root=root.resolve(), name="Fallback", cursor_files=files)

            resolution = resolve_roles(cursor_set, self.config)

            self.assertEqual(set(resolution.roles), set(CursorRole))
            self.assertTrue(all(source == "filename" for source in resolution.sources.values()))
            fallbacks = [item for item in resolution.diagnostics if item.code == "FILENAME_FALLBACK"]
            self.assertEqual(len(fallbacks), 17)
            self.assertTrue(all(item.severity is DiagnosticSeverity.WARNING for item in fallbacks))

    def test_filename_fallback_normalizes_case_and_separators(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            alternate = touch(root / "UP-ARROW.CUR")
            cursor_set = CursorSet(
                root=root.resolve(), name="Normalized", cursor_files=(alternate,)
            )

            resolution = resolve_roles(cursor_set, self.config)

            self.assertEqual(resolution.roles[CursorRole.ALTERNATE], alternate)
            self.assertEqual(resolution.sources[CursorRole.ALTERNATE], "filename")

    def test_inf_assignment_takes_precedence_over_filename_guess(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            guessed = touch(root / "Normal.ani")
            selected = touch(root / "Selected.ani")
            cursor_set = CursorSet(
                root=root.resolve(), name="Priority", cursor_files=(guessed, selected)
            )

            resolution = resolve_roles(
                cursor_set,
                self.config,
                inf_roles={CursorRole.NORMAL: selected},
            )

            self.assertEqual(resolution.roles[CursorRole.NORMAL], selected)
            self.assertEqual(resolution.sources[CursorRole.NORMAL], "inf")
            self.assertIn("INF_PRECEDENCE", {item.code for item in resolution.diagnostics})

    def test_unknown_inf_role_and_unknown_filename_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            unknown = touch(root / "Mystery.ani")
            cursor_set = CursorSet(root=root.resolve(), name="Unknown", cursor_files=(unknown,))

            resolution = resolve_roles(
                cursor_set,
                self.config,
                inf_roles={"mystery-role": unknown},
            )

            codes = {item.code for item in resolution.diagnostics}
            self.assertIn("UNKNOWN_INF_ROLE", codes)
            self.assertIn("UNKNOWN_CURSOR_FILE", codes)
            self.assertIn("MISSING_ROLE", codes)

    def test_ambiguous_filename_fallback_is_not_silently_selected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            files = (touch(root / "Normal.ani"), touch(root / "Arrow.cur"))
            cursor_set = CursorSet(root=root.resolve(), name="Ambiguous", cursor_files=files)

            resolution = resolve_roles(cursor_set, self.config)

            self.assertNotIn(CursorRole.NORMAL, resolution.roles)
            ambiguous = [
                item for item in resolution.diagnostics if item.code == "AMBIGUOUS_FILENAME_ROLE"
            ]
            self.assertEqual(len(ambiguous), 1)
            self.assertIs(ambiguous[0].severity, DiagnosticSeverity.ERROR)

    def test_inf_source_outside_discovered_files_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            normal = touch(root / "Normal.ani")
            outside = touch(root / "outside" / "Other.ani")
            cursor_set = CursorSet(root=root.resolve(), name="Set", cursor_files=(normal,))

            resolution = resolve_roles(
                cursor_set, self.config, inf_roles={CursorRole.NORMAL: outside}
            )

            self.assertEqual(resolution.sources[CursorRole.NORMAL], "filename")
            self.assertIn("INF_SOURCE_NOT_DISCOVERED", {d.code for d in resolution.diagnostics})

    def test_real_inf_assignments_resolve_without_filename_fallback(self) -> None:
        for cursor_set in discover_cursor_sets(PROJECT_ROOT / "wincur"):
            with self.subTest(cursor_set=cursor_set.name):
                parsed = parse_inf(cursor_set.inf_path)  # type: ignore[arg-type]
                resolution = resolve_roles(cursor_set, self.config, parsed.roles)

                self.assertEqual(set(resolution.roles), set(CursorRole))
                self.assertTrue(all(source == "inf" for source in resolution.sources.values()))
                self.assertNotIn(
                    "FILENAME_FALLBACK", {item.code for item in resolution.diagnostics}
                )


class AliasPlanTests(unittest.TestCase):
    def test_builds_canonical_alias_and_custom_name_plan(self) -> None:
        config = load_mapping()
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            resolved = {
                role: touch(root / WINDOWS_FILENAMES[role])
                for role in CursorRole
            }

            plan = build_alias_plan(resolved, config)

            self.assertEqual(len(plan.canonical_sources), 17)
            for role, role_mapping in config.roles.items():
                self.assertEqual(
                    plan.canonical_sources[role_mapping.canonical], resolved[role]
                )
                for alias in role_mapping.aliases:
                    self.assertEqual(plan.aliases[alias], role_mapping.canonical)
            self.assertEqual(plan.aliases["left_ptr"], "default")
            self.assertEqual(plan.aliases["se-resize"], "nwse-resize")
            self.assertEqual(plan.aliases["ne-resize"], "nesw-resize")
            self.assertEqual(plan.aliases["hand2"], "pointer")
            self.assertEqual(plan.custom_names, ("pin", "person"))


if __name__ == "__main__":
    unittest.main()
