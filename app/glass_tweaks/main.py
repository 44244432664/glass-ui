"""Application entry point."""

from __future__ import annotations

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio  # noqa: E402

APP_ID = "dev.glasstweaks.GlassTweaks"
VERSION = "0.1.0"


class GlassTweaksApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None
        for name, callback, accels in (
            ("about", self._on_about, []),
            # Close the window (not quit()) so unapplied changes get the Apply prompt.
            ("quit", lambda *_: self.window.close() if self.window else self.quit(), ["<primary>q"]),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
            if accels:
                self.set_accels_for_action(f"app.{name}", accels)
        self.set_accels_for_action("win.refresh", ["F5", "<primary>r"])

    def do_activate(self) -> None:
        if self.window is None:
            from .ui.window import MainWindow

            self.window = MainWindow(self)
        self.window.present()

    def _on_about(self, *_args) -> None:
        about = Adw.AboutDialog(
            application_name="Glass Tweaks",
            application_icon="preferences-desktop-appearance",
            version=VERSION,
            comments="One place for the Glass UI for Ubuntu extension and your animated cursor themes.",
        )
        about.present(self.window)


def main() -> int:
    return GlassTweaksApp().run(sys.argv)
