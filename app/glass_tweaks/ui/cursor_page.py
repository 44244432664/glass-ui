"""“Cursors” page: pick, preview, convert, install and resize cursor themes."""

from __future__ import annotations

import shutil
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from .. import paths, xcursor
from ..backend import cursors
from .widgets import CursorPreview


class CursorPage(Gtk.Box):
    title = "Cursors"

    def __init__(self, window) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.interface = Gio.Settings.new(cursors.INTERFACE_SCHEMA)
        self._syncing = False
        self._theme_ids: list[str] = []
        self._dynamic_rows: dict[Adw.PreferencesGroup, list[Gtk.Widget]] = {}

        self.banner = Adw.Banner(
            title="Cursor converter isn’t set up yet", button_label="Set Up"
        )
        self.banner.connect("button-clicked", lambda *_: self.run_setup())
        self.append(self.banner)

        self.page = Adw.PreferencesPage(vexpand=True)
        self.append(self.page)

        self._build_active_group()
        self._build_converted_group()
        self._build_sources_group()

        self.interface.connect("changed::cursor-theme", lambda *_: self._sync_active())
        self.interface.connect("changed::cursor-size", lambda *_: self._sync_active())
        self.refresh()

    # ---- helpers -------------------------------------------------------------
    def refresh(self) -> None:
        self.banner.set_revealed(not cursors.tools_ready())
        self._sync_active()
        self._fill_converted()
        self._fill_sources()

    def _replace_rows(self, group: Adw.PreferencesGroup, rows: list[Gtk.Widget]) -> None:
        for old in self._dynamic_rows.get(group, []):
            group.remove(old)
        for row in rows:
            group.add(row)
        self._dynamic_rows[group] = rows

    def _require_tools(self) -> bool:
        if cursors.tools_ready():
            return True
        self.window.toast("Set up the cursor converter first")
        self.banner.set_revealed(True)
        return False

    def run_setup(self) -> None:
        self.window.confirm(
            heading="Set up the cursor converter?",
            body="This downloads three Python packages (win2xcur, Wand, NumPy) into the "
                 "app’s own folder. Nothing is installed system-wide.",
            action_label="Set Up",
            on_accept=lambda: self.window.run_task(
                "Setting up cursor tools", [cursors.setup_step(), cursors.doctor_step()],
                lambda ok, _l: self.refresh(),
            ),
        )

    # ---- active theme ----------------------------------------------------------
    def _build_active_group(self) -> None:
        group = Adw.PreferencesGroup(
            title="Mouse pointer",
            description="Some apps only pick up a new pointer after you reopen them.",
        )
        self.theme_row = Adw.ComboRow(title="Pointer style", enable_search=True)
        self.theme_row.connect("notify::selected", self._on_theme_selected)
        group.add(self.theme_row)

        self.size_row = Adw.ComboRow(title="Pointer size")
        self.size_row.set_model(Gtk.StringList.new([self._size_label(s) for s in cursors.CURSOR_SIZES]))
        self.size_row.connect("notify::selected", self._on_size_selected)
        group.add(self.size_row)

        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                           min_children_per_line=3, max_children_per_line=6,
                           column_spacing=6, row_spacing=6,
                           margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.previews: list[tuple[list[str], CursorPreview]] = []
        for label, names in cursors.PREVIEW_ROLES:
            preview = CursorPreview(size=56)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            box.append(preview)
            caption = Gtk.Label(label=label)
            caption.add_css_class("caption")
            caption.add_css_class("dim-label")
            box.append(caption)
            flow.append(box)
            self.previews.append((names, preview))
        card = Gtk.Frame(child=flow, margin_top=12)
        card.add_css_class("view")
        group.add(card)
        self.page.add(group)

    @staticmethod
    def _size_label(size: int) -> str:
        names = {24: "Default", 32: "Medium", 48: "Large", 64: "Larger", 96: "Largest"}
        return f"{names.get(size, '')} ({size} px)".strip()

    def _sync_active(self) -> None:
        self._syncing = True
        themes = cursors.installed_themes()
        current = self.interface.get_string("cursor-theme")
        ids = list(themes)
        if current and current not in themes:
            ids.insert(0, current)
        if ids != self._theme_ids or self.theme_row.get_model() is None:
            # Only swap the model when the list changed: this also runs from inside the
            # row's own notify::selected, where replacing it makes GTK touch a freed object.
            self._theme_ids = ids
            self.theme_row.set_model(Gtk.StringList.new(ids))
        if current in self._theme_ids:
            self.theme_row.set_selected(self._theme_ids.index(current))

        size = self.interface.get_int("cursor-size")
        if size in cursors.CURSOR_SIZES:
            self.size_row.set_selected(cursors.CURSOR_SIZES.index(size))
            self.size_row.set_subtitle("")
        else:
            self.size_row.set_subtitle(f"Currently {size} px")
        self._syncing = False

        theme_dir = themes.get(current)
        for names, preview in self.previews:
            path = xcursor.find_in_theme(theme_dir, names) if theme_dir else None
            preview.load(path, target_size=max(size, 24))

    def _on_theme_selected(self, row, _pspec) -> None:
        if self._syncing or row.get_selected() >= len(self._theme_ids):
            return
        self.interface.set_string("cursor-theme", self._theme_ids[row.get_selected()])

    def _on_size_selected(self, row, _pspec) -> None:
        if self._syncing or row.get_selected() >= len(cursors.CURSOR_SIZES):
            return
        self.interface.set_int("cursor-size", cursors.CURSOR_SIZES[row.get_selected()])

    # ---- converted themes ------------------------------------------------------
    def _build_converted_group(self) -> None:
        self.converted_group = Adw.PreferencesGroup(
            title="My cursor themes",
            description="Themes made from Windows cursors. “Use” installs it for you and switches to it.",
        )
        self.page.add(self.converted_group)

    def _fill_converted(self) -> None:
        current = self.interface.get_string("cursor-theme")
        rows: list[Gtk.Widget] = []
        themes = cursors.converted_themes()
        for theme in themes:
            rows.append(self._converted_row(theme, current))
        if not themes:
            rows.append(Adw.ActionRow(title="No themes yet", subtitle="Convert a Windows cursor set below"))
        self._replace_rows(self.converted_group, rows)

    def _converted_row(self, theme: cursors.ConvertedTheme, current: str) -> Adw.ActionRow:
        installed = cursors.is_user_installed(theme.theme_id)
        in_use = installed and current == theme.theme_id
        status = "In use" if in_use else ("Installed" if installed else "Not installed")
        title = theme.name.replace("_", " ")
        row = Adw.ActionRow(title=GLib.markup_escape_text(title),
                            subtitle=GLib.markup_escape_text(f"{theme.theme_id} · {status}"))

        preview = CursorPreview(size=36)
        preview.set_valign(Gtk.Align.CENTER)
        preview.load(xcursor.find_in_theme(theme.path, ["default", "left_ptr"]))
        row.add_prefix(preview)

        use = Gtk.Button(label="In Use" if in_use else "Use", valign=Gtk.Align.CENTER,
                         sensitive=not in_use)
        if not in_use:
            use.add_css_class("suggested-action")
        use.connect("clicked", lambda *_: self._use_theme(theme, installed))
        row.add_suffix(use)

        actions = Gio.SimpleActionGroup()
        for name, handler in (
            ("resize", lambda *_: self._resize_dialog(theme)),
            ("reinstall", lambda *_: self._reinstall(theme)),
            ("validate", lambda *_: self._validate(theme)),
            ("open", lambda *_: self.window.open_folder(theme.path)),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            actions.add_action(action)
        row.insert_action_group("theme", actions)

        menu = Gio.Menu()
        menu.append("Change Size…", "theme.resize")
        menu.append("Reinstall", "theme.reinstall")
        menu.append("Check for Problems", "theme.validate")
        menu.append("Open Folder", "theme.open")
        more = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu,
                              valign=Gtk.Align.CENTER, tooltip_text="More")
        more.add_css_class("flat")
        row.add_suffix(more)
        return row

    def _activate_step(self, theme_id: str):
        def activate() -> str:
            self.interface.set_string("cursor-theme", theme_id)
            return f"Pointer style set to “{theme_id}”."
        return ("Switch to the new pointer", activate)

    def _use_theme(self, theme: cursors.ConvertedTheme, installed: bool) -> None:
        if installed:
            self.interface.set_string("cursor-theme", theme.theme_id)
            self.window.toast(f"Now using {theme.name.replace('_', ' ')}")
            self._fill_converted()
            return
        if not self._require_tools():
            return
        self.window.run_task(
            "Installing cursor theme",
            [cursors.install_step(theme.path, overwrite=False), self._activate_step(theme.theme_id)],
            lambda ok, _l: self.refresh(),
        )

    def _reinstall(self, theme: cursors.ConvertedTheme) -> None:
        if self._require_tools():
            self.window.run_task("Reinstalling cursor theme",
                                 [cursors.install_step(theme.path, overwrite=True)],
                                 lambda ok, _l: self.refresh())

    def _validate(self, theme: cursors.ConvertedTheme) -> None:
        if self._require_tools():
            self.window.run_task("Checking cursor theme", [cursors.validate_step(theme.path)])

    def _resize_dialog(self, theme: cursors.ConvertedTheme) -> None:
        if not self._require_tools():
            return
        dialog = Adw.AlertDialog(
            heading="Change Size",
            body=f"Redraw every pointer in “{theme.name.replace('_', ' ')}” at a new size. "
                 "Making it smaller and then bigger again loses detail; convert again to get the original back.",
        )
        box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        box.add_css_class("boxed-list")
        size_row = Adw.SpinRow.new_with_range(16, 256, 8)
        size_row.set_title("Size in pixels")
        size_row.set_value(48)
        crisp_row = Adw.SwitchRow(title="Keep pixels sharp", subtitle="Best for pixel-art pointers")
        box.append(size_row)
        box.append(crisp_row)
        dialog.set_extra_child(box)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("resize", "Resize")
        dialog.set_response_appearance("resize", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("resize")

        def on_response(_dialog, response: str) -> None:
            if response != "resize":
                return
            steps = [cursors.resize_step(theme.path, int(size_row.get_value()), crisp_row.get_active())]
            if cursors.is_user_installed(theme.theme_id):
                steps.append(cursors.install_step(theme.path, overwrite=True))
            self.window.run_task("Resizing cursor theme", steps, lambda ok, _l: self.refresh())

        dialog.connect("response", on_response)
        dialog.present(self.window)

    # ---- Windows sources -------------------------------------------------------
    def _build_sources_group(self) -> None:
        self.sources_group = Adw.PreferencesGroup(
            title="Windows cursor sets",
            description="Folders of .ani / .cur files. Convert one to make a Linux theme.",
        )
        add = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text="Add a folder of Windows cursors")
        add.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="Add Folder"))
        add.add_css_class("flat")
        add.connect("clicked", self._on_add_folder)
        self.sources_group.set_header_suffix(add)
        self.page.add(self.sources_group)

    def _fill_sources(self) -> None:
        rows: list[Gtk.Widget] = []
        for source in cursors.source_sets():
            state = "converted" if source.converted else "not converted yet"
            row = Adw.ActionRow(title=GLib.markup_escape_text(source.name),
                                subtitle=f"{source.count} cursor files · {state}")
            row.add_prefix(Gtk.Image(icon_name="folder-symbolic"))
            button = Gtk.Button(label="Convert Again" if source.converted else "Convert",
                                valign=Gtk.Align.CENTER)
            if not source.converted:
                button.add_css_class("suggested-action")
            button.connect("clicked", lambda *_, s=source: self._convert(s))
            row.add_suffix(button)
            rows.append(row)
        if not rows:
            rows.append(Adw.ActionRow(title="No cursor sets", subtitle="Use “Add Folder” to pick one"))
        self._replace_rows(self.sources_group, rows)

    def _convert(self, source: cursors.SourceSet) -> None:
        if not self._require_tools():
            return

        def run() -> None:
            self.window.run_task(
                "Converting cursors",
                [cursors.convert_step(source.path, overwrite=source.converted)],
                lambda ok, _l: self.refresh(),
            )

        if source.converted:
            self.window.confirm(
                heading="Convert again?",
                body=f"The existing “{source.name}” theme will be replaced, including any size "
                     "change you made. Installed copies stay as they are until you reinstall.",
                action_label="Replace",
                on_accept=run,
                destructive=True,
            )
        else:
            run()

    def _on_add_folder(self, _button) -> None:
        dialog = Gtk.FileDialog(title="Choose a folder with Windows cursors (.ani / .cur)")
        dialog.select_folder(self.window, None, self._on_folder_chosen)

    def _on_folder_chosen(self, dialog: Gtk.FileDialog, result) -> None:
        try:
            folder = dialog.select_folder_finish(result)
        except GLib.Error:
            return  # cancelled
        path = Path(folder.get_path() or "")
        if not path.is_dir() or not cursors.folder_has_cursors(path):
            self.window.toast("That folder has no .ani or .cur files")
            return
        target = paths.CURSOR_SOURCES / path.name
        if target.exists():
            self.window.toast(f"A set named “{path.name}” already exists")
            return
        try:
            shutil.copytree(path, target, symlinks=False)
        except OSError as exc:
            self.window.toast(f"Could not copy the folder: {exc}")
            return
        self.refresh()
        self._convert(cursors.SourceSet(target.name, target, 0))
