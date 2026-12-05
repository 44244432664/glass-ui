"""Drive the Glass UI and Cursors page config functions in a real (isolated) app window.

Not run directly: test_config_integration.py starts it on a private X display, D-Bus
session, temporary HOME and in-memory GSettings, so nothing touches the real desktop.
Each check prints PASS/FAIL; the exit status is the number of failures.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

assert os.environ.get("GSETTINGS_BACKEND") == "memory", "run through test_config_integration.py"

from glass_tweaks import main as app_main  # noqa: E402,F401  (sets GTK/Adw versions)
from glass_tweaks import paths  # noqa: E402
from glass_tweaks.backend import appearance, cursors, glass  # noqa: E402
from glass_tweaks.main import GlassTweaksApp  # noqa: E402

from gi.repository import Gio, GLib  # noqa: E402

FAILURES: list[str] = []


def pump(seconds: float = 0.0, until=None, timeout: float = 30.0) -> None:
    """Run the main loop for `seconds`, or until `until()` is true (bounded by timeout)."""

    ctx = GLib.MainContext.default()
    end = time.monotonic() + (timeout if until else seconds)
    while time.monotonic() < end:
        if until is not None and until():
            return
        ctx.iteration(False)
        time.sleep(0.005)
    if until is not None and not until():
        raise AssertionError("timed out waiting for the main loop")


HAVE_ASSETS = (paths.CURSOR_OUTPUT / "VS" / "index.theme").exists() and (paths.CURSOR_SOURCES / "VS").is_dir()


def check(name: str, needs_assets: bool = False):
    def wrap(fn):
        if needs_assets and not HAVE_ASSETS:
            print(f"SKIP  {name} (cursor assets are not part of the repository)")
            return fn
        try:
            fn()
            print(f"PASS  {name}")
        except Exception:  # report every check, keep going
            FAILURES.append(name)
            print(f"FAIL  {name}")
            traceback.print_exc()
        return fn
    return wrap


def tokens(settings) -> dict:
    raw = settings.get_string("token-overrides")
    return json.loads(raw).get("tokens", {}) if raw != "{}" else {}


app = GlassTweaksApp()
app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
app.register(None)
app.activate()
window = app.window
gp = window.glass_page
cp = window.cursor_page
S = gp.settings


# ---- Glass UI (custom_ui) ----------------------------------------------------

@check("glass: settings load from the bundled schema when nothing is installed")
def _():
    assert S is not None
    assert glass.installed_version() is None
    assert glass.bundled_version() == 3
    assert gp._controls, "slider rows were not built"


@check("glass: style combo writes active-preset, and external changes sync back")
def _():
    gp.preset_row.set_selected(gp._preset_ids.index("subtle"))
    assert S.get_string("active-preset") == "subtle"
    S.set_string("active-preset", "glass-dark")
    pump(0.05)
    assert gp._preset_ids[gp.preset_row.get_selected()] == "glass-dark"


@check("glass: user presets appear in the style list, sorted by name")
def _():
    S.set_string("user-presets", json.dumps({
        "zeta": {"name": "Zeta"}, "alpha": {"name": "alpha one"}, "glass-dark": {"name": "Shadow"},
    }))
    pump(0.05)
    assert gp._preset_ids == ["glass-dark", "subtle", "alpha", "zeta"], gp._preset_ids
    gp.preset_row.set_selected(gp._preset_ids.index("zeta"))
    assert S.get_string("active-preset") == "zeta"


@check("glass: malformed user-presets never break the style list")
def _():
    for bad in ("not json", "[1, 2]", '"text"', '{"x": 5}', "null"):
        S.set_string("user-presets", bad)
        pump(0.05)
        assert gp._preset_ids[:2] == ["glass-dark", "subtle"], (bad, gp._preset_ids)
    S.reset("user-presets")
    S.reset("active-preset")
    pump(0.3)


@check("glass: effects quality combo writes quality-profile and subtitle")
def _():
    for index, (pid, _label, subtitle) in enumerate(glass.QUALITY_PROFILES):
        gp.quality_row.set_selected(index)
        assert S.get_string("quality-profile") == pid
        assert gp.quality_row.get_subtitle() == subtitle, gp.quality_row.get_subtitle()
    S.reset("quality-profile")
    pump(0.05)


@check("glass: each part's page has an on/off switch bound to its module key")
def _():
    from glass_tweaks.ui.glass_page import MODULES
    from gi.repository import Adw

    def switch_rows(widget):
        if isinstance(widget, Adw.SwitchRow):
            yield widget
        child = widget.get_first_child()
        while child is not None:
            yield from switch_rows(child)
            child = child.get_next_sibling()

    for part, (key, title, _sub) in MODULES.items():
        page = gp._subpages[part]
        row = next(r for r in switch_rows(page) if r.get_title() == title)
        S.set_boolean(key, False)
        pump(0.05)
        assert not row.get_active(), key
        assert gp._nav_rows[part].get_subtitle().startswith("Off"), gp._nav_rows[part].get_subtitle()
        row.set_active(True)
        assert S.get_boolean(key), key
        assert gp._nav_rows[part].get_subtitle().startswith("On"), key
        S.reset(key)


@check("glass: dragging a slider commits one snapped override after the debounce")
def _():
    slider, scale, reset = gp._controls["panelAlpha"]
    scale.set_value(0.6634)
    assert tokens(S) == {}, "wrote before debounce"
    pump(until=lambda: "panelAlpha" in tokens(S))
    assert tokens(S)["panelAlpha"] == 0.66, tokens(S)
    assert json.loads(S.get_string("token-overrides"))["tokenSchema"] == gp._snapshot.schema
    pump(0.5)  # refresh runs
    assert reset.get_sensitive()
    assert gp._section_resets["panel"].get_sensitive()
    assert not gp._section_resets["dock"].get_sensitive()


@check("glass: integer slider snaps to whole pixels within range")
def _():
    slider, scale, _ = gp._controls["radiusDock"]
    scale.set_value(slider.max + 50)  # Gtk clamps; snap must still be an int
    pump(until=lambda: "radiusDock" in tokens(S))
    value = tokens(S)["radiusDock"]
    assert isinstance(value, int) and value == slider.max, value


@check("glass: per-slider reset removes only that override")
def _():
    _, _, reset = gp._controls["radiusDock"]
    reset.emit("clicked")
    assert "radiusDock" not in tokens(S) and "panelAlpha" in tokens(S), tokens(S)


@check("glass: section reset clears that section only, Undo restores it")
def _():
    gp._write({"panelAlpha": 0.8, "dockAlpha": 0.5, "colorAccent": "#ff0000"})
    pump(0.5)
    gp._reset_section("panel")
    assert tokens(S) == {"dockAlpha": 0.5, "colorAccent": "#ff0000"}, tokens(S)
    gp._write({"panelAlpha": 0.8, "dockAlpha": 0.5, "colorAccent": "#ff0000"})
    assert tokens(S)["panelAlpha"] == 0.8


@check("glass: external token change moves the sliders (refresh)")
def _():
    gp._edited_at.clear()
    S.set_string("token-overrides", appearance.encode(gp._snapshot.schema, {"dockAlpha": 0.25}))
    pump(until=lambda: abs(gp._controls["dockAlpha"][1].get_value() - 0.25) < 1e-6)
    assert gp._snapshot.overrides == {"dockAlpha": 0.25}


@check("glass: switching style refreshes slider values from the new preset")
def _():
    S.reset("token-overrides")
    pump(0.4)
    before = gp._controls["panelAlpha"][0].value
    S.set_string("active-preset", "subtle")
    pump(0.5)
    after = gp._controls["panelAlpha"][0].value
    fresh = appearance.load(S).slider("panelAlpha").value
    assert after == fresh, (after, fresh)
    assert gp._controls["panelAlpha"][1].get_value() == fresh
    S.reset("active-preset")
    pump(0.4)
    assert before == gp._controls["panelAlpha"][0].value


@check("glass: 'Undo all fine-tuning' clears overrides")
def _():
    gp._write({"panelAlpha": 0.9})
    gp._on_reset_tokens(None)
    assert S.get_string("token-overrides") == "{}"


@check("glass: Default resets every look key, keeps saved presets, Undo restores")
def _():
    S.set_string("user-presets", json.dumps({"mine": {"name": "Mine"}}))
    S.set_string("active-preset", "mine")
    S.set_string("quality-profile", "eco")
    S.set_boolean("module-dock", False)
    gp._write({"panelAlpha": 0.9})
    before = {k: S.get_value(k) for k in glass.DEFAULT_KEYS}
    gp._on_default(None)
    for key in glass.DEFAULT_KEYS:
        assert S.get_user_value(key) is None, key
    assert json.loads(S.get_string("user-presets")) == {"mine": {"name": "Mine"}}
    for key, value in before.items():  # what the toast's Undo does
        S.set_value(key, value)
    assert S.get_string("active-preset") == "mine" and not S.get_boolean("module-dock")
    for key in (*glass.DEFAULT_KEYS, "user-presets"):
        S.reset(key)
    pump(0.4)


@check("glass: Default cancels a slider still being dragged")
def _():
    _, scale, _ = gp._controls["dockAlpha"]
    scale.set_value(0.77)
    gp._on_default(None)
    pump(0.4)
    assert S.get_string("token-overrides") == "{}", S.get_string("token-overrides")


@check("glass: section reset cancels a slider still being dragged")
def _():
    _, scale, _ = gp._controls["panelAlpha"]
    scale.set_value(0.77)
    gp._reset_section("panel")
    pump(0.4)
    assert "panelAlpha" not in tokens(S), tokens(S)


@check("glass: per-slider reset cancels a slider still being dragged")
def _():
    _, scale, reset = gp._controls["dockAlpha"]
    gp._write({"dockAlpha": 0.4})
    pump(0.4)
    scale.set_value(0.77)
    reset.emit("clicked")
    pump(0.4)
    assert "dockAlpha" not in tokens(S), tokens(S)


@check("glass: garbage token-overrides keep the page alive and sliders editable")
def _():
    gp._edited_at.clear()
    S.set_string("token-overrides", "{broken")
    pump(0.5)
    _, scale, _ = gp._controls["panelAlpha"]
    scale.set_value(0.5)
    pump(until=lambda: S.get_string("token-overrides").startswith('{"tokenSchema"'))
    assert tokens(S) == {"panelAlpha": 0.5}, tokens(S)
    S.reset("token-overrides")
    pump(0.4)


@check("glass: on/off switch without GNOME Shell shows a message, not a crash")
def _():
    assert not gp.shell.available
    gp.refresh_state()
    assert not gp.enable_row.get_sensitive()
    gp._on_enable_toggled(gp.enable_row, None)  # simulated toggle
    pump(0.5)


# ---- Cursors (cursor) --------------------------------------------------------
I = cp.interface


@check("cursor: pointer style combo writes cursor-theme")
def _():
    ids = cp._theme_ids
    assert ids, "no cursor themes found"
    target = next(t for t in ids if t != I.get_string("cursor-theme"))
    cp.theme_row.set_selected(ids.index(target))
    assert I.get_string("cursor-theme") == target


@check("cursor: pointer size combo writes cursor-size; odd sizes are shown")
def _():
    for index, size in enumerate(cursors.CURSOR_SIZES):
        cp.size_row.set_selected(index)
        assert I.get_int("cursor-size") == size
    I.set_int("cursor-size", 40)
    pump(0.05)
    assert cp.size_row.get_subtitle() == "Currently 40 px", cp.size_row.get_subtitle()
    I.reset("cursor-size")
    pump(0.05)


@check("cursor: a theme that is set but missing stays selectable")
def _():
    I.set_string("cursor-theme", "Not-There")
    pump(0.05)
    assert cp._theme_ids[0] == "Not-There"
    assert cp.theme_row.get_selected() == 0
    I.reset("cursor-theme")
    pump(0.05)


@check("cursor: 'Use' on a not-installed theme installs it and switches to it", needs_assets=True)
def _():
    theme = cursors.converted_themes()[0]
    assert not cursors.is_user_installed(theme.theme_id)
    done = []
    original = window.run_task

    def run_task(title, steps, on_finished=None):
        def finished(ok, last):
            done.append((ok, last))
            if on_finished:
                on_finished(ok, last)
        original(title, steps, finished)

    window.run_task = run_task
    try:
        cp._use_theme(theme, installed=False)
        pump(until=lambda: done, timeout=120)
    finally:
        window.run_task = original
    assert done[0][0], done
    assert cursors.is_user_installed(theme.theme_id)
    assert I.get_string("cursor-theme") == theme.theme_id
    assert cp._theme_ids[cp.theme_row.get_selected()] == theme.theme_id


@check("cursor: 'Use' on an installed theme switches immediately", needs_assets=True)
def _():
    theme = cursors.converted_themes()[0]
    I.reset("cursor-theme")
    cp._use_theme(theme, installed=True)
    assert I.get_string("cursor-theme") == theme.theme_id


@check("cursor: resize step rewrites a theme copy at the new size", needs_assets=True)
def _():
    from glass_tweaks import xcursor
    from glass_tweaks.runner import StepRunner

    with tempfile.TemporaryDirectory() as tmp:
        src = cursors.converted_themes()[0].path
        copy = Path(tmp) / src.name
        shutil.copytree(src, copy, symlinks=True)
        result = []
        runner = StepRunner([cursors.resize_step(copy, 48, crisp=False)],
                            lambda _t: None, lambda ok: result.append(ok))
        runner.start()
        pump(until=lambda: result, timeout=180)
        assert result == [True], runner.last_line
        frames = xcursor.read_frames(xcursor.find_in_theme(copy, ["default", "left_ptr"]), 48)
        assert frames[0].width == 48, frames[0].width


@check("cursor: adding a folder copies it into the source sets", needs_assets=True)
def _():
    original = paths.CURSOR_SOURCES
    with tempfile.TemporaryDirectory() as tmp:
        paths.CURSOR_SOURCES = Path(tmp) / "wincur"
        paths.CURSOR_SOURCES.mkdir()
        picked = Path(tmp) / "picked" / "My Set"
        shutil.copytree(original / "VS", picked)
        converted = []
        cp._convert = lambda source: converted.append(source)

        class Dialog:
            def select_folder_finish(self, _result):
                return Gio.File.new_for_path(str(picked))

        try:
            cp._on_folder_chosen(Dialog(), None)
            assert (paths.CURSOR_SOURCES / "My Set").is_dir()
            assert converted and converted[0].name == "My Set"
            assert {s.name for s in cursors.source_sets()} == {"My Set"}
            cp._on_folder_chosen(Dialog(), None)  # same name again: refused, no crash
            assert len(converted) == 1
        finally:
            paths.CURSOR_SOURCES = original
            del cp._convert
            cp.refresh()


@check("cursor: page refresh after all of the above")
def _():
    window._refresh_all()
    pump(0.2)


window.close()
app.quit()
print(f"\n{len(FAILURES)} failed" + (": " + ", ".join(FAILURES) if FAILURES else ""))
sys.exit(len(FAILURES))
