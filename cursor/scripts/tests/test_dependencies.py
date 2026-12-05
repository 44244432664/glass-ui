"""Task 02 tests for read-only environment and dependency diagnostics."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
CLI = SCRIPTS_DIR / "cursor_theme.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cursor_theme  # noqa: E402
from src.dependencies import (  # noqa: E402
    DependencyStatus,
    EnvironmentReport,
    check_native_dependencies,
    check_python_dependencies,
    collect_environment,
)
from src.models import ExitCode  # noqa: E402


def available(name: str, *, required: bool = True) -> DependencyStatus:
    return DependencyStatus(name=name, available=True, required=required, version="1.0")


def missing(name: str, *, required: bool = True) -> DependencyStatus:
    return DependencyStatus(name=name, available=False, required=required, detail="not found")


def make_report(
    *,
    python_dependencies: tuple[DependencyStatus, ...] | None = None,
    native_dependencies: tuple[DependencyStatus, ...] | None = None,
    optional_tools: tuple[DependencyStatus, ...] | None = None,
) -> EnvironmentReport:
    return EnvironmentReport(
        python_executable=Path("/usr/bin/python3"),
        python_version="3.12.0",
        python_implementation="CPython",
        operating_system="Test Linux",
        machine="x86_64",
        session_type="wayland",
        desktop="GNOME",
        python_dependencies=python_dependencies or (available("win2xcur"),),
        native_dependencies=native_dependencies or (available("MagickWand"),),
        optional_tools=optional_tools or (available("xcursorgen", required=False),),
    )


class PythonDependencyTests(unittest.TestCase):
    @patch("src.dependencies.metadata.version", return_value="9.9")
    @patch("src.dependencies.import_module")
    def test_reports_imported_packages_and_versions(self, import_module, _version) -> None:
        import_module.return_value = SimpleNamespace(__file__="/test/package.py")

        results = check_python_dependencies()

        self.assertEqual([result.name for result in results], ["win2xcur", "numpy", "Wand"])
        self.assertTrue(all(result.available for result in results))
        self.assertTrue(all(result.version == "9.9" for result in results))

    @patch("src.dependencies.import_module", side_effect=ImportError("dependency missing"))
    def test_distinguishes_failed_python_imports(self, _import_module) -> None:
        results = check_python_dependencies()

        self.assertTrue(all(not result.available for result in results))
        self.assertTrue(all("ImportError" in (result.detail or "") for result in results))
        self.assertTrue(all(result.required for result in results))

    @patch("src.dependencies.metadata.version", side_effect=Exception("metadata failure"))
    @patch("src.dependencies.import_module")
    def test_metadata_error_is_reported_without_hiding_successful_import(self, import_module, _version) -> None:
        import_module.return_value = SimpleNamespace(__file__="/test/package.py")

        results = check_python_dependencies()

        self.assertTrue(all(result.available for result in results))
        self.assertTrue(all("version lookup failed" in (result.detail or "") for result in results))


class NativeDependencyTests(unittest.TestCase):
    @patch("src.dependencies.ctypes.util.find_library", return_value=None)
    def test_reports_missing_shared_libraries(self, _find_library) -> None:
        results = check_native_dependencies()

        self.assertEqual([result.name for result in results], ["MagickWand", "Xcursor"])
        self.assertTrue(all(not result.available for result in results))
        self.assertTrue(all("not found" in (result.detail or "") for result in results))

    @patch("src.dependencies.ctypes.CDLL", side_effect=OSError("wrong architecture"))
    @patch("src.dependencies.ctypes.util.find_library", return_value="libexample.so")
    def test_reports_libraries_that_are_found_but_fail_to_load(self, _find_library, _cdll) -> None:
        results = check_native_dependencies()

        self.assertTrue(all(not result.available for result in results))
        self.assertTrue(all("could not load" in (result.detail or "") for result in results))
        self.assertTrue(all("wrong architecture" in (result.detail or "") for result in results))

    @patch("src.dependencies.ctypes.CDLL")
    @patch("src.dependencies.ctypes.util.find_library", return_value="libexample.so")
    def test_loadable_libraries_are_available(self, _find_library, cdll) -> None:
        results = check_native_dependencies()

        self.assertTrue(all(result.available for result in results))
        self.assertTrue(cdll.called)


class EnvironmentReportTests(unittest.TestCase):
    def test_missing_optional_xcursorgen_does_not_block_readiness(self) -> None:
        report = make_report(optional_tools=(missing("xcursorgen", required=False),))

        self.assertTrue(report.ready)
        self.assertEqual(report.missing_required, ())

    def test_missing_python_package_is_distinct_from_missing_native_library(self) -> None:
        report = make_report(
            python_dependencies=(missing("win2xcur"),),
            native_dependencies=(missing("MagickWand"),),
        )

        self.assertFalse(report.ready)
        self.assertEqual(
            [dependency.name for dependency in report.missing_required],
            ["win2xcur", "MagickWand"],
        )

    def test_collect_environment_smoke_test_on_current_computer(self) -> None:
        report = collect_environment()

        self.assertEqual(report.python_executable, Path(sys.executable))
        self.assertEqual(len(report.python_dependencies), 3)
        self.assertEqual(len(report.native_dependencies), 2)
        self.assertGreaterEqual(len(report.optional_tools), 1)

    @patch("cursor_theme.collect_environment")
    def test_doctor_returns_success_when_required_dependencies_exist(self, collect) -> None:
        collect.return_value = make_report(optional_tools=(missing("xcursorgen", required=False),))
        stdout = StringIO()

        with redirect_stdout(stdout):
            result = cursor_theme.main(["doctor"])

        self.assertEqual(result, ExitCode.SUCCESS)
        self.assertIn("Result: READY", stdout.getvalue())
        self.assertIn("xcursorgen (optional)", stdout.getvalue())

    @patch("cursor_theme.collect_environment")
    def test_doctor_returns_failure_and_names_missing_requirements(self, collect) -> None:
        collect.return_value = make_report(
            python_dependencies=(missing("win2xcur"),),
            native_dependencies=(missing("MagickWand"),),
        )
        stdout = StringIO()

        with redirect_stdout(stdout):
            result = cursor_theme.main(["doctor"])

        self.assertEqual(result, ExitCode.FAILURE)
        self.assertIn("Python packages:", stdout.getvalue())
        self.assertIn("Native libraries:", stdout.getvalue())
        self.assertIn("missing required dependencies: win2xcur, MagickWand", stdout.getvalue())

    def test_doctor_does_not_write_to_current_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = os.environ.copy()
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            result = subprocess.run(
                [sys.executable, str(CLI), "doctor"],
                cwd=temporary_directory,
                env=environment,
                capture_output=True,
                check=False,
                text=True,
            )

            self.assertIn(result.returncode, (ExitCode.SUCCESS, ExitCode.FAILURE))
            self.assertEqual(list(Path(temporary_directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
