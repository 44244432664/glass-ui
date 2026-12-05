"""Task 13 tests for validated, non-activating user-local installation."""

from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock


SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cursor_theme  # noqa: E402
from src.install import InstallError, install_theme, resolve_install_directory  # noqa: E402
from src.mapping import load_mapping  # noqa: E402
from src.models import CursorFrame, CursorMetadata, CursorRole, ExitCode  # noqa: E402
from src.theme import (  # noqa: E402
    ConversionReportEntry,
    create_aliases,
    write_conversion_report,
    write_index_theme,
)
from src.validation import REQUIRED_ROLES, validate_theme  # noqa: E402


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


def build_valid_theme(root: Path, *, theme_id: str = "install-test-theme") -> Path:
    config = load_mapping()
    sources = root / "sources"
    sources.mkdir()
    theme = root / "generated-theme"
    write_index_theme(theme, "Install Test Theme")
    entries: list[ConversionReportEntry] = []
    source_files: list[Path] = []
    aliases: dict[str, str] = {}
    for role in REQUIRED_ROLES:
        role_mapping = config.roles[role]
        source = sources / f"{role.value}.cur"
        source.write_bytes(b"source")
        source_files.append(source)
        output = theme / "cursors" / role_mapping.canonical
        output.write_bytes(xcursor())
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
        theme_id=theme_id,
        display_name="Install Test Theme",
        source_root=sources,
        source_files=source_files,
        entries=entries,
    )
    return theme


def snapshot(root: Path) -> dict[str, tuple[str, str]]:
    result: dict[str, tuple[str, str]] = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[relative] = ("link", os.readlink(path))
        elif path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            result[relative] = ("file", digest)
    return result


def staging_artifacts(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return [child for child in root.iterdir() if ".install-" in child.name]


class InstallDirectoryTests(unittest.TestCase):
    def test_resolves_xdg_and_fallback_user_icon_directories_without_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            home = root / "home"
            xdg = root / "xdg"

            self.assertEqual(
                resolve_install_directory(
                    home_directory=home,
                    environment={"XDG_DATA_HOME": ""},
                ),
                home / ".local" / "share" / "icons",
            )
            self.assertEqual(
                resolve_install_directory(
                    home_directory=home,
                    environment={"XDG_DATA_HOME": str(xdg)},
                ),
                xdg / "icons",
            )
            self.assertEqual(
                resolve_install_directory(
                    home_directory=home,
                    environment={"XDG_DATA_HOME": "relative/data"},
                ),
                home / ".local" / "share" / "icons",
            )
            self.assertFalse(home.exists())
            self.assertFalse(xdg.exists())

    def test_explicit_symlinked_install_root_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            target = root / "target"
            target.mkdir()
            link = root / "icons"
            link.symlink_to(target, target_is_directory=True)

            with self.assertRaisesRegex(InstallError, "must not be a symlink"):
                resolve_install_directory(link)


class ThemeInstallationTests(unittest.TestCase):
    def test_default_user_install_validates_and_preserves_relative_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            before = snapshot(theme)
            home = root / "home"

            installed = install_theme(
                theme,
                home_directory=home,
                environment={"XDG_DATA_HOME": ""},
            )

            expected = home / ".local" / "share" / "icons" / "install-test-theme"
            self.assertEqual(installed, expected)
            self.assertEqual(snapshot(theme), before)
            self.assertEqual(snapshot(installed), before)
            lookup_alias = home / ".icons" / "install-test-theme"
            self.assertTrue(lookup_alias.is_symlink())
            self.assertEqual(lookup_alias.resolve(), installed)
            self.assertTrue((installed / "cursors" / "left_ptr").is_symlink())
            self.assertEqual(
                os.readlink(installed / "cursors" / "left_ptr"),
                "default",
            )
            validation = validate_theme(installed)
            self.assertTrue(
                validation.valid,
                "\n".join(item.format() for item in validation.diagnostics),
            )

    def test_default_install_preserves_foreign_legacy_lookup_entries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            home = root / "home"
            conflict = home / ".icons" / "install-test-theme"
            conflict.mkdir(parents=True)
            (conflict / "keep").write_text("existing theme", encoding="utf-8")

            with self.assertRaises(InstallError) as context:
                install_theme(theme, home_directory=home, environment={})

            self.assertEqual(context.exception.code, "INSTALL_LOOKUP_CONFLICT")
            self.assertEqual((conflict / "keep").read_text(), "existing theme")
            self.assertFalse((home / ".local/share/icons/install-test-theme").exists())

    def test_default_install_cleans_new_lookup_alias_after_copy_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            home = root / "home"
            with mock.patch("src.install.shutil.copy2", side_effect=PermissionError("denied")):
                with self.assertRaises(InstallError):
                    install_theme(theme, home_directory=home, environment={})

            alias = home / ".icons" / "install-test-theme"
            self.assertFalse(alias.is_symlink())
            self.assertFalse((home / ".local/share/icons/install-test-theme").exists())

    def test_default_xdg_install_and_overwrite_keep_legacy_lookup_working(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            home = root / "home"
            environment = {"HOME": str(home), "XDG_DATA_HOME": str(home / "custom-data")}

            first = install_theme(theme, environment=environment)
            second = install_theme(theme, environment=environment, overwrite=True)

            self.assertEqual(first, second)
            self.assertEqual(second, home / "custom-data/icons/install-test-theme")
            self.assertEqual((home / ".icons/install-test-theme").resolve(), second)

    def test_existing_destination_requires_explicit_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            icons = root / "home" / ".local" / "share" / "icons"
            installed = install_theme(theme, icons)
            sentinel = installed / "sentinel"
            sentinel.write_text("old installation", encoding="utf-8")
            unchanged = snapshot(installed)

            with self.assertRaisesRegex(InstallError, "collides with existing"):
                install_theme(theme, icons)

            self.assertEqual(snapshot(installed), unchanged)

            replaced = install_theme(theme, icons, overwrite=True)

            self.assertEqual(replaced, installed)
            self.assertFalse((replaced / "sentinel").exists())
            self.assertTrue(validate_theme(replaced).valid)
            self.assertEqual(staging_artifacts(icons), [])

    def test_publication_permission_error_restores_existing_installation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            icons = root / "icons"
            installed = install_theme(theme, icons)
            sentinel = installed / "sentinel"
            sentinel.write_text("keep", encoding="utf-8")
            real_replace = os.replace
            calls = 0

            def fail_second_replace(source, target):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise PermissionError("publication denied")
                return real_replace(source, target)

            with mock.patch("src.install.os.replace", side_effect=fail_second_replace):
                with self.assertRaisesRegex(InstallError, "atomically publish"):
                    install_theme(theme, icons, overwrite=True)

            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            self.assertEqual(staging_artifacts(icons), [])

    def test_staging_permission_error_leaves_no_partial_installation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            icons = root / "icons"
            icons.mkdir()

            with mock.patch(
                "src.install.tempfile.mkdtemp",
                side_effect=PermissionError("read-only"),
            ):
                with self.assertRaisesRegex(InstallError, "installation staging"):
                    install_theme(theme, icons)

            self.assertFalse((icons / "install-test-theme").exists())
            self.assertEqual(staging_artifacts(icons), [])

    def test_invalid_theme_is_rejected_before_install_directory_creation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            invalid = root / "invalid"
            invalid.mkdir()
            (invalid / "index.theme").write_text("invalid", encoding="utf-8")
            icons = root / "missing" / "icons"

            with self.assertRaises(InstallError) as context:
                install_theme(invalid, icons)

            self.assertEqual(context.exception.code, "THEME_VALIDATION_FAILED")
            self.assertTrue(context.exception.diagnostics)
            self.assertFalse(icons.exists())

    def test_installation_does_not_run_commands_or_change_desktop_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            theme = build_valid_theme(root)
            home = root / "home"
            dconf = home / ".config" / "dconf" / "user"
            dconf.parent.mkdir(parents=True)
            dconf.write_bytes(b"desktop-settings-sentinel")

            with mock.patch("subprocess.run") as run_command:
                with mock.patch("os.system") as system_command:
                    installed = install_theme(
                        theme,
                        home_directory=home,
                        environment={"XDG_DATA_HOME": ""},
                    )

            self.assertTrue(installed.is_dir())
            self.assertEqual(dconf.read_bytes(), b"desktop-settings-sentinel")
            run_command.assert_not_called()
            system_command.assert_not_called()


class InstallCliTests(unittest.TestCase):
    def test_install_cli_reports_success_and_forwards_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            installed = root / "icons" / "theme"
            stdout = StringIO()
            stderr = StringIO()

            with mock.patch("cursor_theme.install_theme", return_value=installed) as installer:
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    result = cursor_theme.main(
                        [
                            "install",
                            "generated/theme",
                            "--destination",
                            str(root / "icons"),
                            "--overwrite",
                        ]
                    )

            self.assertEqual(result, ExitCode.SUCCESS)
            self.assertIn("without activation", stdout.getvalue())
            self.assertEqual(stderr.getvalue(), "")
            installer.assert_called_once_with(
                Path("generated/theme"),
                root / "icons",
                overwrite=True,
            )

    def test_install_cli_returns_failure_and_prints_validation_diagnostics(self) -> None:
        diagnostic = validate_theme(Path("missing-theme")).diagnostics[0]
        failure = InstallError(
            "THEME_VALIDATION_FAILED",
            "theme failed validation",
            Path("missing-theme"),
            (diagnostic,),
        )
        stdout = StringIO()
        stderr = StringIO()

        with mock.patch("cursor_theme.install_theme", side_effect=failure):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = cursor_theme.main(["install", "missing-theme"])

        self.assertEqual(result, ExitCode.FAILURE)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("MISSING_THEME_DIRECTORY", stderr.getvalue())
        self.assertIn("THEME_VALIDATION_FAILED", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
