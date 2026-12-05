"""Task 03 tests for local virtual-environment bootstrap behavior."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
BOOTSTRAP = SCRIPTS_DIR / "bootstrap.sh"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from src.bootstrap import (  # noqa: E402
    PinnedRequirement,
    check_pinned_requirements,
    parse_pinned_requirements,
)


class RequirementHelperTests(unittest.TestCase):
    def test_parses_exact_pins_and_import_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "requirements.txt"
            path.write_text("# comment\nwin2xcur==0.2.1\nWand==0.6.13\n", encoding="utf-8")

            requirements = parse_pinned_requirements(path)

        self.assertEqual(requirements[0], PinnedRequirement("win2xcur", "0.2.1", "win2xcur"))
        self.assertEqual(requirements[1], PinnedRequirement("Wand", "0.6.13", "wand"))

    def test_rejects_unpinned_requirement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "requirements.txt"
            path.write_text("numpy>=1.26\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "exact"):
                parse_pinned_requirements(path)

    @patch("src.bootstrap.import_module", return_value=SimpleNamespace())
    @patch("src.bootstrap.metadata.version", return_value="1.2.3")
    def test_matching_version_and_import_are_satisfied(self, _version, _import) -> None:
        requirement = PinnedRequirement("example", "1.2.3", "example")

        status = check_pinned_requirements((requirement,))[0]

        self.assertTrue(status.satisfied)

    @patch("src.bootstrap.metadata.version", return_value="2.0")
    def test_version_mismatch_is_not_satisfied(self, _version) -> None:
        requirement = PinnedRequirement("example", "1.2.3", "example")

        status = check_pinned_requirements((requirement,))[0]

        self.assertFalse(status.satisfied)
        self.assertIn("requires 1.2.3", status.detail or "")


class BootstrapScriptTests(unittest.TestCase):
    def run_bootstrap(
        self,
        *arguments: str,
        venv: Path,
        requirements: Path,
        extra_environment: dict[str, str] | None = None,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment.update(
            {
                "CURSOR_VENV_DIR": str(venv),
                "CURSOR_REQUIREMENTS_FILE": str(requirements),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )
        if extra_environment:
            environment.update(extra_environment)
        return subprocess.run(
            ["bash", str(BOOTSTRAP), *arguments],
            cwd=cwd,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
        )

    def create_fake_venv_python(self, venv: Path) -> Path:
        python = venv / "bin" / "python"
        python.parent.mkdir(parents=True)
        python.write_text(
            textwrap.dedent(
                """\
                #!/usr/bin/env bash
                printf '%s\n' "$*" >> "${FAKE_LOG:?}"
                if [[ "$*" == *"-m pip --version"* ]]; then
                    exit "${FAKE_PIP_VERSION_STATUS:-0}"
                fi
                if [[ "$*" == *"-m pip install"* ]]; then
                    if [[ "${FAKE_PIP_INSTALL_STATUS:-0}" == "0" ]]; then
                        : > "${FAKE_STATE:?}"
                    fi
                    exit "${FAKE_PIP_INSTALL_STATUS:-0}"
                fi
                if [[ "$*" == *"-m src.bootstrap"* ]]; then
                    [[ -f "${FAKE_STATE:?}" ]]
                    exit $?
                fi
                exit 99
                """
            ),
            encoding="utf-8",
        )
        python.chmod(python.stat().st_mode | stat.S_IXUSR)
        return python

    def fake_environment(self, root: Path) -> dict[str, str]:
        return {
            "FAKE_LOG": str(root / "calls.log"),
            "FAKE_STATE": str(root / "requirements-ready"),
        }

    def test_check_is_read_only_when_environment_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv = root / "absent venv"
            requirements = root / "requirements.txt"
            requirements.write_text("example==1.0\n", encoding="utf-8")

            result = self.run_bootstrap("--check", venv=venv, requirements=requirements)

            self.assertEqual(result.returncode, 1)
            self.assertFalse(venv.exists())

    def test_existing_environment_is_reused_without_pip_install(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv = root / "existing venv"
            requirements = root / "requirements.txt"
            requirements.write_text("example==1.0\n", encoding="utf-8")
            self.create_fake_venv_python(venv)
            environment = self.fake_environment(root)
            Path(environment["FAKE_STATE"]).touch()

            first = self.run_bootstrap(
                venv=venv, requirements=requirements, extra_environment=environment
            )
            second = self.run_bootstrap(
                venv=venv, requirements=requirements, extra_environment=environment
            )

            calls = Path(environment["FAKE_LOG"]).read_text(encoding="utf-8")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertNotIn("-m pip install", calls)
            self.assertIn("skipping installation", second.stdout)

    def test_pip_failure_including_offline_failure_is_actionable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv = root / "venv"
            requirements = root / "requirements.txt"
            requirements.write_text("example==1.0\n", encoding="utf-8")
            self.create_fake_venv_python(venv)
            environment = self.fake_environment(root)
            environment["FAKE_PIP_INSTALL_STATUS"] = "1"

            result = self.run_bootstrap(
                venv=venv, requirements=requirements, extra_environment=environment
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("network/index access", result.stderr)
            self.assertIn("system Python environment was not modified", result.stderr)

    def test_missing_pip_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv = root / "venv"
            requirements = root / "requirements.txt"
            requirements.write_text("example==1.0\n", encoding="utf-8")
            self.create_fake_venv_python(venv)
            environment = self.fake_environment(root)
            environment["FAKE_PIP_VERSION_STATUS"] = "1"

            result = self.run_bootstrap(
                venv=venv, requirements=requirements, extra_environment=environment
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("pip is unavailable", result.stderr)

    def test_missing_venv_support_is_reported_without_system_install(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv = root / "venv"
            requirements = root / "requirements.txt"
            requirements.write_text("example==1.0\n", encoding="utf-8")

            result = self.run_bootstrap(
                venv=venv,
                requirements=requirements,
                extra_environment={"CURSOR_PYTHON": "/bin/false"},
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("python3-venv", result.stderr)
            self.assertIn("No system package was installed automatically", result.stderr)

    def test_real_offline_pip_install_in_path_with_spaces(self) -> None:
        with tempfile.TemporaryDirectory(prefix="cursor bootstrap ") as temporary_directory:
            root = Path(temporary_directory)
            wheelhouse = root / "wheel house"
            wheelhouse.mkdir()
            wheel = wheelhouse / "bootstrap_smoke-1.0-py3-none-any.whl"
            with zipfile.ZipFile(wheel, "w") as archive:
                archive.writestr("bootstrap_smoke/__init__.py", "VALUE = 'installed'\n")
                archive.writestr(
                    "bootstrap_smoke-1.0.dist-info/METADATA",
                    "Metadata-Version: 2.1\nName: bootstrap-smoke\nVersion: 1.0\n",
                )
                archive.writestr(
                    "bootstrap_smoke-1.0.dist-info/WHEEL",
                    "Wheel-Version: 1.0\nGenerator: task-03-test\nRoot-Is-Purelib: true\n"
                    "Tag: py3-none-any\n",
                )
                archive.writestr("bootstrap_smoke-1.0.dist-info/RECORD", "")

            requirements = root / "requirements file.txt"
            requirements.write_text("bootstrap-smoke==1.0\n", encoding="utf-8")
            venv = root / "local environment"
            environment = {
                "PIP_NO_INDEX": "1",
                # A file URI preserves spaces; pip treats whitespace in the raw
                # PIP_FIND_LINKS value as a separator between locations.
                "PIP_FIND_LINKS": wheelhouse.as_uri(),
            }

            result = self.run_bootstrap(
                venv=venv,
                requirements=requirements,
                extra_environment=environment,
                cwd=root,
            )

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((venv / "bin" / "python").is_file())
            verification = subprocess.run(
                [str(venv / "bin" / "python"), "-c", "import bootstrap_smoke"],
                capture_output=True,
                check=False,
                text=True,
            )
            self.assertEqual(verification.returncode, 0, verification.stderr)


if __name__ == "__main__":
    unittest.main()
