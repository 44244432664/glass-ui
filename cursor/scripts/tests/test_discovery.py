"""Task 04 tests for deterministic, read-only cursor source discovery."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.discovery import (  # noqa: E402
    discover_cursor_files,
    discover_cursor_sets,
    should_ignore_path,
)


def touch(path: Path, content: bytes = b"cursor fixture") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


class DiscoveryFixtureTests(unittest.TestCase):
    def test_discovers_mixed_extensions_unicode_and_spaces(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            cursor_set = root / "仮想 歌手"
            expected = {
                touch(cursor_set / "Normal.ANI").resolve(),
                touch(cursor_set / "Link.CuR").resolve(),
            }
            touch(cursor_set / "preview.png")
            touch(cursor_set / ".DS_Store")
            touch(cursor_set / "._Busy.ani")

            discovered = discover_cursor_files(root)

            self.assertEqual(set(discovered), expected)

    def test_empty_tree_returns_empty_tuples(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)

            self.assertEqual(discover_cursor_files(root), ())
            self.assertEqual(discover_cursor_sets(root), ())

    def test_generated_directories_are_excluded_case_insensitively(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            expected = touch(root / "Source" / "Normal.ani").resolve()
            for directory in ("output", "OUTPUT", "build", "converted", ".venv"):
                touch(root / directory / "Ignored.ani")

            self.assertEqual(discover_cursor_files(root), (expected,))

    def test_symlinked_files_and_directories_are_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            original = touch(root / "real set" / "Normal.ani").resolve()
            (root / "real set" / "Alias.ani").symlink_to(original)
            (root / "linked set").symlink_to(root / "real set", target_is_directory=True)

            discovered = discover_cursor_files(root)

            self.assertEqual(discovered, (original,))

    def test_results_are_deterministic_and_casefold_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for relative in (
                "zeta/B.ani",
                "Alpha/c.ani",
                "Alpha/A.CUR",
                "zeta/a.ani",
            ):
                touch(root / relative)

            first = discover_cursor_files(root)
            second = discover_cursor_files(root)

            self.assertEqual(first, second)
            self.assertEqual(
                [path.relative_to(root).as_posix() for path in first],
                ["Alpha/A.CUR", "Alpha/c.ani", "zeta/a.ani", "zeta/B.ani"],
            )

    def test_groups_each_source_directory_and_associates_install_inf(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            first = root / "One"
            second = root / "Nested" / "二"
            touch(first / "Normal.ani")
            install_inf = touch(first / "INSTALL.INF", b"[Version]\n")
            touch(second / "Pointer.cur")

            sets = discover_cursor_sets(root)

            # Ordering is by relative path: Nested/二 precedes One.
            self.assertEqual([item.name for item in sets], ["二", "One"])
            by_name = {item.name: item for item in sets}
            self.assertEqual(by_name["One"].inf_path, install_inf.resolve())
            self.assertIsNone(by_name["二"].inf_path)
            self.assertEqual(by_name["One"].roles, {})

    def test_invalid_roots_raise_specific_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            regular_file = touch(root / "not-a-directory")

            with self.assertRaises(FileNotFoundError):
                discover_cursor_files(root / "missing")
            with self.assertRaises(NotADirectoryError):
                discover_cursor_files(regular_file)

    def test_ignore_policy_checks_the_paths_own_name(self) -> None:
        self.assertTrue(should_ignore_path("output"))
        self.assertTrue(should_ignore_path("/tmp/source/._Normal.ani"))
        self.assertTrue(should_ignore_path("/tmp/source/.DS_Store"))
        self.assertFalse(should_ignore_path("/tmp/output-parent/Normal.ani"))


class RealSourceInventoryTests(unittest.TestCase):
    def test_real_wincur_inventory_is_five_sets_and_eighty_five_ani_files(self) -> None:
        source_root = PROJECT_ROOT / "wincur"

        cursor_files = discover_cursor_files(source_root)
        cursor_sets = discover_cursor_sets(source_root)

        self.assertEqual(len(cursor_files), 85)
        self.assertTrue(all(path.suffix.casefold() == ".ani" for path in cursor_files))
        self.assertEqual(len(cursor_sets), 5)
        self.assertEqual(
            {item.name for item in cursor_sets},
            {
                "ani file-animation-MMJ",
                "ani file-animation-N25",
                "Ichika Cursor animation",
                "Kanade Cursor animation",
                "VS",
            },
        )
        self.assertTrue(all(len(item.cursor_files) == 17 for item in cursor_sets))
        self.assertTrue(all(item.inf_path is not None for item in cursor_sets))


if __name__ == "__main__":
    unittest.main()
