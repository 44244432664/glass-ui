"""“Maintenance” page: backups, uninstall, health checks."""

from __future__ import annotations

from gi.repository import Adw, Gtk

from .. import paths
from ..backend import cursors, glass


class MaintenancePage(Adw.PreferencesPage):
    def __init__(self, window, on_changed) -> None:
        super().__init__(title="Maintenance", icon_name="emblem-system-symbolic")
        self.window = window
        self.on_changed = on_changed

        safety = Adw.PreferencesGroup(title="Safety")
        self._button_row(
            safety, "Back up settings",
            "Save your GNOME settings and enabled extensions to a dated folder in your home",
            "Back Up", self._backup,
        )
        self._button_row(
            safety, "Remove Glass UI",
            "Turn the extension off and delete its installed files. Your other settings stay.",
            "Remove…", self._uninstall, destructive=True,
        )
        self.add(safety)

        health = Adw.PreferencesGroup(title="Health checks")
        self._button_row(health, "Glass UI self-test", "Run the extension’s built-in tests",
                         "Run", lambda: self.window.run_task("Glass UI self-test", [glass.self_test_step()]))
        self._button_row(health, "Cursor converter check", "See whether everything it needs is present",
                         "Check", self._doctor)
        self._button_row(health, "Repair cursor converter",
                         "Re-create its Python packages in the app folder", "Repair",
                         self.window.cursor_page.run_setup)
        self.add(health)

        files = Adw.PreferencesGroup(title="Files")
        for title, path in (
            ("App folder", paths.ROOT),
            ("Glass UI source", paths.GLASS_EXTENSION),
            ("Cursor themes made here", paths.CURSOR_OUTPUT),
            ("Installed cursor themes", paths.data_home() / "icons"),
        ):
            row = Adw.ActionRow(title=title, subtitle=str(path), activatable=True)
            row.add_suffix(Gtk.Image(icon_name="folder-open-symbolic"))
            row.connect("activated", lambda _r, p=path: self.window.open_folder(p))
            files.add(row)
        self.add(files)

    @staticmethod
    def _button_row(group, title, subtitle, label, callback, destructive=False) -> None:
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
        if destructive:
            button.add_css_class("destructive-action")
        button.connect("clicked", lambda *_: callback())
        row.add_suffix(button)
        group.add(row)

    def _backup(self) -> None:
        def finished(ok: bool, last: str) -> None:
            if ok:
                self.window.toast(f"Backup saved to {last}")

        self.window.run_task("Backing up settings", [glass.backup_step()], finished)

    def _uninstall(self) -> None:
        self.window.confirm(
            heading="Remove Glass UI?",
            body="A settings backup is made first. Then the extension is turned off and its "
                 "installed files are deleted. Log out and back in to finish.",
            action_label="Remove",
            destructive=True,
            on_accept=lambda: self.window.run_task(
                "Removing Glass UI", [glass.backup_step(), glass.uninstall_step()],
                lambda ok, _l: self.on_changed(),
            ),
        )

    def _doctor(self) -> None:
        if not cursors.tools_ready():
            self.window.toast("The cursor converter isn’t set up yet — use Repair")
            return
        self.window.run_task("Cursor converter check", [cursors.doctor_step()])
