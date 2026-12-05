"""Run a list of steps one after another without blocking the UI.

A step is (label, argv) for a command, or (label, callable) for in-process work.
Output is streamed line by line; the first failing step stops the chain.
"""

from __future__ import annotations

from collections.abc import Callable

from gi.repository import Gio, GLib

Step = tuple[str, "list[str] | Callable[[], str | None]"]


class StepRunner:
    def __init__(self, steps: list[Step], on_output: Callable[[str], None],
                 on_done: Callable[[bool], None]) -> None:
        self._steps = list(steps)
        self._on_output = on_output
        self._on_done = on_done
        self._cancellable = Gio.Cancellable()
        self._process: Gio.Subprocess | None = None
        self.running = False
        self.last_line = ""

    def start(self) -> None:
        self.running = True
        self._next()

    def cancel(self) -> None:
        if not self.running:
            return
        self._cancellable.cancel()
        if self._process is not None:
            self._process.force_exit()

    def _emit(self, text: str) -> None:
        stripped = text.strip()
        if stripped:
            self.last_line = stripped
        self._on_output(text)

    def _finish(self, ok: bool) -> None:
        self.running = False
        self._process = None
        self._on_done(ok)

    def _next(self) -> None:
        if self._cancellable.is_cancelled():
            self._emit("Cancelled.\n")
            self._finish(False)
            return
        if not self._steps:
            self._finish(True)
            return
        label, action = self._steps.pop(0)
        self._emit(f"\n▶ {label}\n")

        if callable(action):
            try:
                message = action()
            except Exception as exc:  # report, never crash the UI
                self._emit(f"✖ {exc}\n")
                self._finish(False)
                return
            if message:
                self._emit(f"{message}\n")
            # Default priority, not idle: animated cursor previews keep redraws pending,
            # which can starve an idle callback and leave the task stuck on "Working…".
            GLib.idle_add(self._next_idle, priority=GLib.PRIORITY_DEFAULT)
            return

        launcher = Gio.SubprocessLauncher.new(
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
        )
        launcher.setenv("PYTHONDONTWRITEBYTECODE", "1", True)
        try:
            self._process = launcher.spawnv([str(arg) for arg in action])
        except GLib.Error as exc:
            self._emit(f"✖ could not start: {exc.message}\n")
            self._finish(False)
            return
        self._pending = b""
        self._read(self._process.get_stdout_pipe())

    def _next_idle(self) -> bool:
        self._next()
        return GLib.SOURCE_REMOVE

    def _read(self, stream: Gio.InputStream) -> None:
        # Chunked reads: an empty chunk is an unambiguous end-of-stream.
        stream.read_bytes_async(8192, GLib.PRIORITY_DEFAULT, self._cancellable, self._on_chunk, None)

    def _on_chunk(self, stream, result, _data) -> None:
        try:
            chunk = stream.read_bytes_finish(result).get_data() or b""
        except GLib.Error:
            chunk = b""
        if not chunk:
            if self._pending:
                self._emit(self._pending.decode("utf-8", errors="replace") + "\n")
                self._pending = b""
            if self._process is not None:
                self._process.wait_async(None, self._on_exit, None)
            return
        data = self._pending + chunk
        complete, _sep, self._pending = data.rpartition(b"\n")
        if _sep:
            self._emit(complete.decode("utf-8", errors="replace") + "\n")
        self._read(stream)

    def _on_exit(self, process: Gio.Subprocess, result, _data) -> None:
        try:
            process.wait_finish(result)
        except GLib.Error as exc:
            self._emit(f"✖ {exc.message}\n")
            self._finish(False)
            return
        if self._cancellable.is_cancelled():
            self._emit("Cancelled.\n")
            self._finish(False)
            return
        if not process.get_successful():
            code = process.get_exit_status() if process.get_if_exited() else "signal"
            self._emit(f"✖ failed (exit status {code})\n")
            self._finish(False)
            return
        self._emit("✔ done\n")
        self._next()
