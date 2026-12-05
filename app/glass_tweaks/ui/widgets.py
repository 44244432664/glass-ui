"""Small shared widgets: cursor preview and task dialog."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gdk, GLib, Gtk

from .. import xcursor
from ..runner import Step, StepRunner


def _texture(frame: xcursor.Frame) -> Gdk.Texture:
    return Gdk.MemoryTexture.new(
        frame.width, frame.height, Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
        GLib.Bytes.new(frame.pixels), frame.width * 4,
    )


class CursorPreview(Gtk.Picture):
    """Shows an Xcursor file; plays its animation only while visible."""

    def __init__(self, size: int = 40) -> None:
        super().__init__()
        self.set_size_request(size, size)
        self.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
        self.set_can_shrink(True)
        self._frames: list[tuple[Gdk.Texture, int]] = []
        self._index = 0
        self._timer = 0
        self.connect("map", lambda *_: self._schedule())
        self.connect("unmap", lambda *_: self._stop())

    def load(self, path: Path | None, target_size: int = 32) -> None:
        self._stop()
        self._frames = []
        self._index = 0
        if path is not None:
            try:
                frames = xcursor.read_frames(path, target_size)
                self._frames = [(_texture(f), max(f.delay_ms, 20)) for f in frames]
            except (OSError, ValueError):
                self._frames = []
        self.set_paintable(self._frames[0][0] if self._frames else None)
        if self.get_mapped():
            self._schedule()

    def _animations_enabled(self) -> bool:
        settings = Gtk.Settings.get_default()
        return settings is None or settings.get_property("gtk-enable-animations")

    def _schedule(self) -> None:
        self._stop()
        if len(self._frames) > 1 and self._animations_enabled():
            self._timer = GLib.timeout_add(self._frames[self._index][1], self._tick)

    def _tick(self) -> bool:
        self._timer = 0
        if not self._frames:
            return GLib.SOURCE_REMOVE
        self._index = (self._index + 1) % len(self._frames)
        self.set_paintable(self._frames[self._index][0])
        self._timer = GLib.timeout_add(self._frames[self._index][1], self._tick)
        return GLib.SOURCE_REMOVE

    def _stop(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0


class TaskDialog(Adw.Dialog):
    """Runs steps and shows live output. Closing it cancels a running task."""

    def __init__(self, title: str, steps: list[Step],
                 on_finished: Callable[[bool, str], None] | None = None) -> None:
        super().__init__(title=title, content_width=680, content_height=440)
        self._on_finished = on_finished

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=6, margin_bottom=18, margin_start=18, margin_end=18)
        status_box = Gtk.Box(spacing=10)
        self._spinner = Gtk.Spinner(spinning=True)
        self._icon = Gtk.Image(visible=False)
        self._status = Gtk.Label(label="Working…", xalign=0, wrap=True, hexpand=True)
        self._status.add_css_class("heading")
        status_box.append(self._spinner)
        status_box.append(self._icon)
        status_box.append(self._status)
        box.append(status_box)

        self._buffer = Gtk.TextBuffer()
        view = Gtk.TextView(buffer=self._buffer, editable=False, cursor_visible=False,
                            monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                            top_margin=8, bottom_margin=8, left_margin=10, right_margin=10)
        self._scroller = Gtk.ScrolledWindow(child=view, vexpand=True)
        self._scroller.add_css_class("card")
        details = Gtk.Expander(label="Details", child=self._scroller, vexpand=True)
        box.append(details)

        self._button = Gtk.Button(label="Cancel", halign=Gtk.Align.END)
        self._button.add_css_class("pill")
        self._button.connect("clicked", lambda *_: self.close())
        box.append(self._button)

        toolbar.set_content(box)
        self.set_child(toolbar)

        self._runner = StepRunner(steps, self._append, self._done)
        self.connect("closed", lambda *_: self._runner.cancel())

    def start(self, parent: Gtk.Widget) -> None:
        self.present(parent)
        self._runner.start()

    def _append(self, text: str) -> None:
        self._buffer.insert(self._buffer.get_end_iter(), text)
        adjustment = self._scroller.get_vadjustment()
        GLib.idle_add(lambda: adjustment.set_value(adjustment.get_upper()) and False)

    def _done(self, ok: bool) -> None:
        self._spinner.set_spinning(False)
        self._spinner.set_visible(False)
        self._icon.set_visible(True)
        if ok:
            self._icon.set_from_icon_name("emblem-ok-symbolic")
            self._icon.add_css_class("success")
            self._status.set_label("Done")
        else:
            self._icon.set_from_icon_name("dialog-error-symbolic")
            self._icon.add_css_class("error")
            self._status.set_label("Something went wrong — open Details to see why")
        self._button.set_label("Close")
        if self._on_finished is not None:
            self._on_finished(ok, self._runner.last_line)
