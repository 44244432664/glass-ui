"""Task 01 tests for the CLI contract and shared data structures."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
CLI = SCRIPTS_DIR / "cursor_theme.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cursor_theme  # noqa: E402
from src.models import (  # noqa: E402
    ConversionResult,
    CursorFrame,
    CursorMetadata,
    CursorRole,
    CursorSet,
    Diagnostic,
    DiagnosticSeverity,
    ExitCode,
)


class CliContractTests(unittest.TestCase):
    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *arguments],
            capture_output=True,
            check=False,
            text=True,
        )

    def test_top_level_help_lists_every_planned_command(self) -> None:
        result = self.run_cli("--help")

        self.assertEqual(result.returncode, ExitCode.SUCCESS)
        for command in ("doctor", "inspect", "convert", "batch", "resize", "validate", "install"):
            self.assertIn(command, result.stdout)

    def test_every_subcommand_has_help(self) -> None:
        for command in ("doctor", "inspect", "convert", "batch", "resize", "validate", "install"):
            with self.subTest(command=command):
                result = self.run_cli(command, "--help")
                self.assertEqual(result.returncode, ExitCode.SUCCESS)
                self.assertIn("usage:", result.stdout)

    def test_missing_subcommand_is_a_usage_error(self) -> None:
        result = self.run_cli()

        self.assertEqual(result.returncode, ExitCode.USAGE_ERROR)
        self.assertIn("required", result.stderr)

    def test_missing_required_command_argument_is_a_usage_error(self) -> None:
        result = self.run_cli("convert")

        self.assertEqual(result.returncode, ExitCode.USAGE_ERROR)
        self.assertIn("--input", result.stderr)

    def test_project_folder_defaults_are_independent_of_working_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            original_directory = Path.cwd()
            try:
                os.chdir(temporary_directory)
                args = cursor_theme.build_parser().parse_args(["batch"])
                single = cursor_theme.build_parser().parse_args(
                    ["convert", "--input", "wincur/VS"]
                )
            finally:
                os.chdir(original_directory)

        self.assertEqual(args.input, SCRIPTS_DIR.parent.parent / "cursors" / "windows")
        self.assertEqual(args.output, SCRIPTS_DIR.parent.parent / "cursors" / "local")
        self.assertEqual(single.output, args.output)
        self.assertIsNone(single.name)

    def test_unknown_command_is_a_usage_error(self) -> None:
        result = self.run_cli("unknown")

        self.assertEqual(result.returncode, ExitCode.USAGE_ERROR)
        self.assertIn("invalid choice", result.stderr)

    def test_install_command_is_implemented(self) -> None:
        result = self.run_cli("install", "missing-theme")

        self.assertEqual(result.returncode, ExitCode.FAILURE)
        self.assertIn("THEME_VALIDATION_FAILED", result.stderr)

    def test_main_can_be_called_without_exiting_the_process(self) -> None:
        stderr = StringIO()
        with redirect_stderr(stderr):
            result = cursor_theme.main(["install", "missing-theme"])

        self.assertEqual(result, ExitCode.FAILURE)
        self.assertIn("THEME_VALIDATION_FAILED", stderr.getvalue())

    def test_imports_have_no_application_filesystem_side_effects(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(SCRIPTS_DIR)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, "-c", "import cursor_theme; import src.dependencies; import src.models"],
                cwd=temporary_directory,
                env=environment,
                capture_output=True,
                check=False,
                text=True,
            )

            self.assertEqual(result.returncode, ExitCode.SUCCESS, result.stderr)
            self.assertEqual(list(Path(temporary_directory).iterdir()), [])


class SharedModelTests(unittest.TestCase):
    def test_shared_models_can_represent_a_conversion(self) -> None:
        frame = CursorFrame(32, 33, 0, 0, delay_ms=83.333, sequence_index=0)
        metadata = CursorMetadata(
            source_path=Path("Person.ani"),
            format="ani",
            frames=(frame,),
            frame_count=1,
            step_count=1,
        )
        cursor_set = CursorSet(
            root=Path("theme"),
            name="Example",
            cursor_files=(metadata.source_path,),
            roles={CursorRole.PERSON: metadata.source_path},
        )
        diagnostic = Diagnostic(
            DiagnosticSeverity.INFO,
            "CURSOR_INSPECTED",
            "Cursor metadata loaded",
            metadata.source_path,
        )
        result = ConversionResult(
            source=cursor_set.root,
            output=Path("output/example"),
            success=True,
            converted_roles=(CursorRole.PERSON,),
            diagnostics=(diagnostic,),
        )

        self.assertEqual(result.exit_code, ExitCode.SUCCESS)
        self.assertEqual(cursor_set.roles[CursorRole.PERSON], Path("Person.ani"))
        self.assertIn("CURSOR_INSPECTED", diagnostic.format())

    def test_frame_rejects_out_of_bounds_hotspot(self) -> None:
        with self.assertRaises(ValueError):
            CursorFrame(32, 32, 32, 0)

    def test_cursor_set_roles_are_immutable(self) -> None:
        cursor_set = CursorSet(
            root=Path("theme"),
            name="Example",
            roles={CursorRole.NORMAL: Path("Normal.ani")},
        )

        with self.assertRaises(TypeError):
            cursor_set.roles[CursorRole.HELP] = Path("Help.ani")  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
