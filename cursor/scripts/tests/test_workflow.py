"""Task 14 complete-workflow, reference-comparison, and documentation tests."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SCRIPTS_DIR.parent
CLI = SCRIPTS_DIR / "cursor_theme.py"
BOOTSTRAP = SCRIPTS_DIR / "bootstrap.sh"
README = SCRIPTS_DIR / "README.md"
CHECKLIST = SCRIPTS_DIR / "docs" / "UBUNTU-ACCEPTANCE.md"
TASK_DOC = SCRIPTS_DIR / "docs" / "TASK-14.md"
SOURCE_ROOT = PROJECT_ROOT / "wincur"
VS_SOURCE = SOURCE_ROOT / "VS"
REFERENCE = PROJECT_ROOT / "virtual singer animated" / "virtual singer animated"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.cursor_metadata import inspect_windows_cursor  # noqa: E402
from src.inf_parser import parse_inf  # noqa: E402
from src.mapping import load_mapping  # noqa: E402
from src.models import CursorRole, ExitCode  # noqa: E402
from src.pipeline import convert_set  # noqa: E402
from src.validation import compare_cursor_metadata, inspect_xcursor, validate_theme  # noqa: E402


try:
    BACKEND_AVAILABLE = (
        importlib.util.find_spec("win2xcur") is not None
        and version("win2xcur") == "0.2.1"
    )
except PackageNotFoundError:
    BACKEND_AVAILABLE = False


def snapshot(root: Path) -> dict[str, tuple[str, str]]:
    result: dict[str, tuple[str, str]] = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[relative] = ("link", os.readlink(path))
        elif path.is_file():
            result[relative] = (
                "file",
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
    return result


class DocumentationTests(unittest.TestCase):
    def test_readme_covers_complete_workflow_timing_and_troubleshooting(self) -> None:
        text = README.read_text(encoding="utf-8")
        required = (
            "bootstrap.sh --check",
            "cursor_theme.py doctor",
            "cursor_theme.py inspect",
            "cursor_theme.py convert",
            "cursor_theme.py batch",
            "cursor_theme.py validate",
            "cursor_theme.py install",
            "83.333",
            "83 ms",
            "80 ms",
            "Troubleshooting",
            "different working directory",
            "UBUNTU-ACCEPTANCE.md",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_manual_checklist_requires_approval_restore_and_complete_matrix(self) -> None:
        text = CHECKLIST.read_text(encoding="utf-8")
        required = (
            "explicit approval",
            "Wayland",
            "XWayland",
            "24",
            "32",
            "animation",
            "transparency",
            "click alignment",
            "text selection",
            "links",
            "busy states",
            "resize directions",
            "gsettings get",
            "Restore",
            "NOT RUN",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_task_document_records_reference_evidence_and_test_commands(self) -> None:
        text = TASK_DOC.read_text(encoding="utf-8")
        for phrase in (
            "104 regular Xcursor files",
            "17 canonical files",
            "90 relative aliases",
            "Busy",
            "32×33",
            "test_workflow.py",
            "147",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


@unittest.skipUnless(
    BACKEND_AVAILABLE,
    "requires the project .venv with win2xcur==0.2.1",
)
class ReferenceComparisonTests(unittest.TestCase):
    def test_fresh_vs_output_matches_sources_and_explains_reference_differences(self) -> None:
        source_before = snapshot(VS_SOURCE)
        reference_before = snapshot(REFERENCE)
        mapping = load_mapping()
        parsed = parse_inf(VS_SOURCE / "install.inf")

        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as temporary_directory:
            result = convert_set(
                VS_SOURCE,
                "Task 14 Reference Comparison",
                Path(temporary_directory) / "output",
            )
            self.assertTrue(
                result.success,
                "\n".join(item.format() for item in result.diagnostics),
            )
            self.assertTrue(validate_theme(result.output).valid)

            old_hotspot_mismatches: list[CursorRole] = []
            for role, source_path in parsed.roles.items():
                source = inspect_windows_cursor(source_path)
                canonical = mapping.roles[role].canonical
                generated = inspect_xcursor(result.output / "cursors" / canonical)
                self.assertEqual(compare_cursor_metadata(source, generated), ())
                self.assertTrue(
                    all(abs(delay - 83.3333333333) < 0.001 for delay in source.delays_ms)
                )
                self.assertEqual(set(generated.delays_ms), {83.0})

                old_path = REFERENCE / canonical
                if role in (CursorRole.PIN, CursorRole.PERSON):
                    self.assertFalse(old_path.exists())
                    continue
                self.assertTrue(old_path.is_file())
                previous = inspect_xcursor(old_path)
                self.assertEqual(set(previous.delays_ms), {80.0})
                source_hotspots = {
                    (frame.hotspot_x, frame.hotspot_y) for frame in source.frames
                }
                old_hotspots = {
                    (frame.hotspot_x, frame.hotspot_y) for frame in previous.frames
                }
                if source_hotspots != old_hotspots:
                    old_hotspot_mismatches.append(role)

            new_busy = inspect_xcursor(result.output / "cursors" / "wait")
            old_busy = inspect_xcursor(REFERENCE / "wait")
            self.assertEqual(new_busy.step_count, 12)
            self.assertEqual(old_busy.step_count, 24)
            person = inspect_xcursor(result.output / "cursors" / "person")
            self.assertIn((32, 33), {(item.width, item.height) for item in person.frames})
            self.assertGreaterEqual(len(old_hotspot_mismatches), 10)

        reference_entries = tuple(REFERENCE.iterdir())
        self.assertEqual(len(reference_entries), 104)
        self.assertTrue(all(path.is_file() and not path.is_symlink() for path in reference_entries))
        self.assertFalse((REFERENCE / "index.theme").exists())
        self.assertFalse((REFERENCE / "conversion-report.json").exists())
        self.assertEqual(snapshot(VS_SOURCE), source_before)
        self.assertEqual(snapshot(REFERENCE), reference_before)


@unittest.skipUnless(
    BACKEND_AVAILABLE,
    "requires the project .venv with win2xcur==0.2.1",
)
class CompleteWorkflowTests(unittest.TestCase):
    def run_command(
        self,
        command: list[str],
        *,
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            command,
            cwd=cwd,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=120,
        )

    def run_cli(self, *arguments: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        return self.run_command(
            [sys.executable, str(CLI), *arguments],
            cwd=cwd,
        )

    def assert_success(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(
            result.returncode,
            ExitCode.SUCCESS,
            result.stdout + result.stderr,
        )

    def test_every_command_runs_from_an_unrelated_directory_and_sources_stay_unchanged(self) -> None:
        source_before = snapshot(SOURCE_ROOT)
        reference_before = snapshot(REFERENCE)
        expected_batch_ids = {
            "ani file-animation-MMJ",
            "ani file-animation-N25",
            "Ichika Cursor animation",
            "Kanade Cursor animation",
            "VS",
        }

        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as temporary_directory:
            root = Path(temporary_directory)
            unrelated = root / "unrelated working directory"
            unrelated.mkdir()
            single_output = root / "single output"
            batch_output = root / "batch output"
            install_root = root / "user icons"

            check = self.run_command(
                ["bash", str(BOOTSTRAP), "--check"],
                cwd=unrelated,
            )
            self.assert_success(check)
            self.assert_success(self.run_cli("doctor", cwd=unrelated))
            inspection = self.run_cli("inspect", str(VS_SOURCE), cwd=unrelated)
            self.assert_success(inspection)
            self.assertIn("Cursor files: 17", inspection.stdout)

            conversion = self.run_cli(
                "convert",
                "--input",
                str(VS_SOURCE),
                "--name",
                "Task 14 Workflow VS",
                "--output",
                str(single_output),
                cwd=unrelated,
            )
            self.assert_success(conversion)
            theme = single_output / "VS"
            self.assertTrue(validate_theme(theme).valid)

            validation = self.run_cli("validate", str(theme), cwd=unrelated)
            self.assert_success(validation)
            installation = self.run_cli(
                "install",
                str(theme),
                "--destination",
                str(install_root),
                cwd=unrelated,
            )
            self.assert_success(installation)
            installed = install_root / "VS"
            self.assertTrue(validate_theme(installed).valid)
            self.assertTrue((installed / "cursors" / "left_ptr").is_symlink())

            batch = self.run_cli(
                "batch",
                "--input",
                str(SOURCE_ROOT),
                "--output",
                str(batch_output),
                cwd=unrelated,
            )
            self.assert_success(batch)
            self.assertIn("Source cursors accounted: 85", batch.stdout)
            self.assertIn("Sets published: 5", batch.stdout)
            self.assertEqual(
                {path.name for path in batch_output.iterdir()},
                expected_batch_ids,
            )
            for theme_id in expected_batch_ids:
                generated = batch_output / theme_id
                self.assertTrue(validate_theme(generated).valid)
                report = json.loads(
                    (generated / "conversion-report.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(report["summary"]["input_count"], 17)
                self.assertEqual(report["summary"]["failed_count"], 0)

            self.assertEqual(tuple(unrelated.iterdir()), ())

        self.assertEqual(snapshot(SOURCE_ROOT), source_before)
        self.assertEqual(snapshot(REFERENCE), reference_before)

    def test_default_batch_reads_project_wincur_from_an_unrelated_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = root / "output"
            batch = self.run_cli("batch", "--output", str(output), cwd=root)

            self.assert_success(batch)
            self.assertIn("Source cursors accounted: 85", batch.stdout)
            self.assertEqual(
                {path.name for path in output.iterdir()},
                {path.name for path in SOURCE_ROOT.iterdir() if path.is_dir()},
            )

    def test_single_conversion_without_display_name_keeps_source_folder_name(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = root / "output"
            conversion = self.run_cli(
                "convert", "--input", str(VS_SOURCE), "--output", str(output), cwd=root
            )

            self.assert_success(conversion)
            theme = output / "VS"
            self.assertTrue(validate_theme(theme).valid)
            report = json.loads((theme / "conversion-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["theme"]["id"], "VS")
            self.assertEqual(report["theme"]["display_name"], "VS")


if __name__ == "__main__":
    unittest.main()
