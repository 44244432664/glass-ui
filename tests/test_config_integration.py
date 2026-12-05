"""Runs config_integration.py on a private display, bus, HOME and in-memory GSettings."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("config_integration.py")


@unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("dbus-run-session"),
                     "needs xvfb-run and dbus-run-session")
class ConfigIntegrationTest(unittest.TestCase):
    def test_glass_and_cursor_config(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith(("XDG_", "DBUS_", "WAYLAND_", "DISPLAY"))}
            env.update(
                HOME=home,
                XDG_DATA_HOME=f"{home}/.local/share",
                XDG_CONFIG_HOME=f"{home}/.config",
                XDG_CACHE_HOME=f"{home}/.cache",
                XDG_RUNTIME_DIR=home,
                GSETTINGS_BACKEND="memory",
                GDK_BACKEND="x11",
                GTK_A11Y="none",
                NO_AT_BRIDGE="1",
                PYTHONDONTWRITEBYTECODE="1",
            )
            done = subprocess.run(
                ["dbus-run-session", "--", "xvfb-run", "-a", "-s", "-screen 0 1280x1024x24",
                 "/usr/bin/python3", "-u", str(SCRIPT)],
                env=env, capture_output=True, text=True, timeout=600,
            )
        if done.returncode != 0:
            sys.stderr.write(done.stdout + done.stderr)
        self.assertEqual(done.returncode, 0, done.stdout[-4000:])
        # GTK/GLib assertion warnings mean a widget was misused; they preceded crashes.
        self.assertNotIn("assertion '", done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
