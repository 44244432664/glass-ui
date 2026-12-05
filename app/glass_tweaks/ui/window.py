"""Main window: sidebar on the left, settings page on the right (like GNOME Tweaks)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from .cursor_page import CursorPage
from .glass_page import GlassPage
from .maintenance_page import MaintenancePage
from .widgets import TaskDialog


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="Glass Tweaks", default_width=940, default_height=700)
        self.set_size_request(360, 400)

        self.glass_page = GlassPage(self)
        self.cursor_page = CursorPage(self)
        self.maintenance_page = MaintenancePage(self, self._refresh_all)
        pages = [
            ("glass", "Glass UI", "preferences-desktop-appearance-symbolic", self.glass_page),
            ("cursors", "Cursors", "input-mouse-symbolic", self.cursor_page),
            ("maintenance", "Maintenance", "emblem-system-symbolic", self.maintenance_page),
        ]

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        sidebar_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        sidebar_list.add_css_class("navigation-sidebar")
        self._titles: dict[str, str] = {}
        for name, title, icon, widget in pages:
            if widget is not self.glass_page:  # Glass UI brings its own header bars (subpages)
                widget = Adw.ToolbarView(content=widget)
                widget.add_top_bar(Adw.HeaderBar())
            self.stack.add_named(widget, name)
            self._titles[name] = title
            box = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
            box.append(Gtk.Image(icon_name=icon))
            box.append(Gtk.Label(label=title, xalign=0))
            row = Gtk.ListBoxRow(child=box)
            row.page_name = name
            sidebar_list.append(row)

        menu = Gio.Menu()
        menu.append("Refresh", "win.refresh")
        menu.append("About Glass Tweaks", "app.about")
        refresh = Gio.SimpleAction.new("refresh", None)
        refresh.connect("activate", lambda *_: self._refresh_all())
        self.add_action(refresh)

        sidebar_header = Adw.HeaderBar()
        sidebar_header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                               primary=True, tooltip_text="Main Menu"))
        sidebar_view = Adw.ToolbarView()
        sidebar_view.add_top_bar(sidebar_header)
        sidebar_view.set_content(Gtk.ScrolledWindow(child=sidebar_list,
                                                    hscrollbar_policy=Gtk.PolicyType.NEVER))

        self.content_page = Adw.NavigationPage(title="Glass UI", child=self.stack, tag="content")

        self.split = Adw.NavigationSplitView(
            sidebar=Adw.NavigationPage(title="Glass Tweaks", child=sidebar_view),
            content=self.content_page,
            min_sidebar_width=200, max_sidebar_width=260,
        )
        self.toasts = Adw.ToastOverlay(child=self.split)
        self.set_content(self.toasts)

        breakpoint = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 600sp"))
        breakpoint.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(breakpoint)

        def on_row_selected(_list, row):
            if row is None:
                return
            if row.page_name != "glass":
                self.glass_page.show_main()
            self.stack.set_visible_child_name(row.page_name)
            self.content_page.set_title(self._titles[row.page_name])

        sidebar_list.connect("row-selected", on_row_selected)
        sidebar_list.connect("row-activated", lambda *_: self.split.set_show_content(True))
        sidebar_list.select_row(sidebar_list.get_row_at_index(0))

    # ---- services used by pages -------------------------------------------------
    def toast(self, message: str, undo: Callable[[], None] | None = None) -> None:
        toast = Adw.Toast(title=GLib.markup_escape_text(message), timeout=4)
        if undo is not None:
            toast.set_button_label("Undo")
            toast.connect("button-clicked", lambda *_: undo())
        self.toasts.add_toast(toast)

    def confirm(self, heading: str, body: str, action_label: str,
                on_accept: Callable[[], None], destructive: bool = False) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("ok", action_label)
        dialog.set_response_appearance(
            "ok", Adw.ResponseAppearance.DESTRUCTIVE if destructive else Adw.ResponseAppearance.SUGGESTED
        )
        dialog.set_default_response("cancel" if destructive else "ok")
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, response: on_accept() if response == "ok" else None)
        dialog.present(self)

    def run_task(self, title: str, steps, on_finished=None) -> None:
        TaskDialog(title, steps, on_finished).start(self)

    def open_folder(self, path: Path) -> None:
        launcher = Gtk.FileLauncher.new(Gio.File.new_for_path(str(path)))
        launcher.launch(self, None, None, None)

    def _refresh_all(self) -> None:
        self.glass_page.refresh_state()
        self.cursor_page.refresh()
