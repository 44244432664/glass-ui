"""Glass UI for Ubuntu extension: settings, state and install commands."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib

from .. import paths

UUID = "ubuntu-glass@Luma"
SCHEMA_ID = "org.gnome.shell.extensions.ubuntu-glass"
SCHEMA_XML = "org.gnome.shell.extensions.ubuntu-glass.gschema.xml"

# Mirrors BUILTIN_PRESETS in lib/theme/presets.js.
BUILTIN_PRESETS = [("glass-dark", "Glass Dark"), ("subtle", "Subtle")]

# Keys the "Default" button resets: the whole look, as it was before Glass Tweaks
# (backup of 2026-12-04 20:33 had none of them set). user-presets is kept on purpose:
# it is the user's saved library, not part of the current look.
DEFAULT_KEYS = ("active-preset", "quality-profile", "module-panel", "module-dock", "module-switcher",
                "module-terminal", "module-popups", "token-overrides")

QUALITY_PROFILES = [
    ("eco", "Eco", "Lightest effects, best for battery"),
    ("balanced", "Balanced", "Recommended"),
    ("high", "High", "Richest effects"),
]

# Values of ExtensionState in GNOME Shell 46 (misc/extensionUtils.js).
STATE_NAMES = {
    1: "Active",
    2: "Off",
    3: "Error",
    4: "Not compatible with this GNOME version",
    5: "Downloading",
    6: "Initialized",
    7: "Turning off",
    8: "Turning on",
    99: "Not installed",
}


def installed_dir() -> Path:
    return paths.data_home() / "gnome-shell" / "extensions" / UUID


def _read_version(extension_dir: Path) -> int | None:
    try:
        return int(json.loads((extension_dir / "metadata.json").read_text())["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def bundled_version() -> int | None:
    return _read_version(paths.GLASS_EXTENSION)


def installed_version() -> int | None:
    return _read_version(installed_dir())


def _compiled_bundled_schema_dir() -> Path | None:
    """Compile the bundled schema into the cache (never into the source tree)."""

    target = paths.cache_home() / "glass-tweaks" / "schemas"
    source = paths.GLASS_EXTENSION / "schemas" / SCHEMA_XML
    compiled = target / "gschemas.compiled"
    try:
        if compiled.exists() and compiled.stat().st_mtime >= source.stat().st_mtime:
            return target
        target.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["glib-compile-schemas", "--strict", f"--targetdir={target}", str(source.parent)],
            check=True, capture_output=True, timeout=20,
        )
        return target
    except (OSError, subprocess.SubprocessError):
        return None


def load_settings() -> Gio.Settings | None:
    """Settings for the extension: installed schema first, bundled copy as fallback.

    Both point at the same dconf path, so changes apply to the running extension.
    """

    candidates = [installed_dir() / "schemas"]
    bundled = _compiled_bundled_schema_dir()
    if bundled:
        candidates.append(bundled)
    for directory in candidates:
        if not (directory / "gschemas.compiled").exists():
            continue
        try:
            source = Gio.SettingsSchemaSource.new_from_directory(
                str(directory), Gio.SettingsSchemaSource.get_default(), False
            )
        except GLib.Error:
            continue
        schema = source.lookup(SCHEMA_ID, False)
        if schema is not None:
            return Gio.Settings.new_full(schema, None, None)
    return None


def user_presets(settings: Gio.Settings) -> list[tuple[str, str]]:
    try:
        raw = json.loads(settings.get_string("user-presets"))
    except ValueError:
        return []
    if not isinstance(raw, dict):
        return []
    builtin_ids = {pid for pid, _ in BUILTIN_PRESETS}
    items = [
        (pid, str(value.get("name", pid)) if isinstance(value, dict) else pid)
        for pid, value in raw.items()
        if pid not in builtin_ids
    ]
    return sorted(items, key=lambda item: item[1].lower())


def all_presets(settings: Gio.Settings) -> list[tuple[str, str]]:
    return BUILTIN_PRESETS + user_presets(settings)


@dataclass
class ExtensionInfo:
    installed: bool
    enabled: bool
    state: int
    error: str
    # Version the running GNOME Shell has loaded. On Wayland it only changes at login,
    # so it can lag behind the files on disk after an install or update.
    running_version: int | None = None

    @property
    def label(self) -> str:
        if not self.installed:
            return STATE_NAMES[99]
        if self.error:
            return f"Error: {self.error}"
        return STATE_NAMES.get(self.state, "Unknown")


class ShellExtensions:
    """Thin wrapper around the org.gnome.Shell.Extensions D-Bus service."""

    def __init__(self) -> None:
        self.proxy: Gio.DBusProxy | None = None
        try:
            self.proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None,
                "org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions",
                "org.gnome.Shell.Extensions", None,
            )
        except GLib.Error:
            self.proxy = None

    @property
    def available(self) -> bool:
        return self.proxy is not None and self.proxy.get_name_owner() is not None

    def info(self) -> ExtensionInfo:
        if not self.available:
            return ExtensionInfo(installed_dir().is_dir(), False, 99, "GNOME Shell is not reachable")
        try:
            (data,) = self.proxy.call_sync(
                "GetExtensionInfo", GLib.Variant("(s)", (UUID,)),
                Gio.DBusCallFlags.NONE, 3000, None,
            ).unpack()
        except GLib.Error as exc:
            return ExtensionInfo(installed_dir().is_dir(), False, 99, exc.message)
        if not data:
            return ExtensionInfo(False, False, 99, "")
        return ExtensionInfo(
            installed=True,
            enabled=bool(data.get("enabled", False)),
            state=int(data.get("state", 0)),
            error=str(data.get("error", "") or ""),
            running_version=int(data["version"]) if "version" in data else None,
        )

    def set_enabled(self, enabled: bool) -> None:
        if not self.available:
            raise RuntimeError("GNOME Shell is not reachable")
        method = "EnableExtension" if enabled else "DisableExtension"
        self.proxy.call_sync(method, GLib.Variant("(s)", (UUID,)), Gio.DBusCallFlags.NONE, 5000, None)

    def open_prefs(self) -> None:
        if not self.available:
            raise RuntimeError("GNOME Shell is not reachable")
        self.proxy.call_sync(
            "LaunchExtensionPrefs", GLib.Variant("(s)", (UUID,)), Gio.DBusCallFlags.NONE, 5000, None
        )

    def connect_changed(self, callback) -> int | None:
        if self.proxy is None:
            return None

        def on_signal(_proxy, _sender, signal, params):
            if signal in ("ExtensionStateChanged", "ExtensionStatusChanged"):
                uuid = params.unpack()[0]
                if uuid == UUID:
                    callback()

        return self.proxy.connect("g-signal", on_signal)


# ---- command steps (run by the task runner) ---------------------------------

def backup_step():
    return ("Back up GNOME settings", ["bash", str(paths.GLASS_SCRIPTS / "backup.sh")])


def install_step():
    return (
        "Build and install the extension",
        ["bash", str(paths.GLASS_SCRIPTS / "install.sh"), "--live", "--confirm"],
    )


def uninstall_step(dry_run: bool = False):
    argv = ["bash", str(paths.GLASS_SCRIPTS / "rollback.sh")]
    if dry_run:
        argv.append("--dry-run")
    return ("Preview uninstall" if dry_run else "Disable and remove the extension", argv)


def self_test_step():
    return ("Run Glass UI unit tests", ["gjs", "-m", str(paths.GLASS_TESTS / "run.js")])
