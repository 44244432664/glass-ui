"""Appearance sliders: helper bridge to the bundled extension, rounding, section reset."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from glass_tweaks.backend import appearance  # noqa: E402


class FakeSettings:
    def __init__(self, **values):
        self.values = {"active-preset": "glass-dark", "user-presets": "{}",
                       "token-overrides": "{}", "quality-profile": "balanced", **values}

    def get_string(self, key):
        return self.values[key]


class AppearanceTests(unittest.TestCase):
    def test_sections_are_separate_per_surface(self):
        snap = appearance.load(FakeSettings())
        ids = [s.id for s in snap.sections]
        self.assertEqual(ids, ["panel", "pill", "dock", "switcher", "terminal", "motion"])
        for sid in ("panel", "dock"):
            labels = [s.label for s in next(x for x in snap.sections if x.id == sid).sliders]
            for label in ("Opacity", "Darkness", "Brightness", "Glass shine", "Shadow strength"):
                self.assertIn(label, labels, sid)
        self.assertEqual(snap.slider("panelAlpha").value, 0.42)
        self.assertEqual(snap.warnings, [])

    def test_old_overrides_come_back_migrated(self):
        old = json.dumps({"tokenSchema": 1, "tokens": {"glassLift": 0.3, "radiusDock": 10}})
        snap = appearance.load(FakeSettings(**{"token-overrides": old}))
        self.assertEqual(snap.overrides, {"radiusDock": 10, "panelLift": 0.3, "dockLift": 0.3})
        self.assertEqual(snap.slider("dockLift").value, 0.3)

    def test_section_reset_keeps_other_sections(self):
        snap = appearance.load(FakeSettings())
        overrides = {"panelAlpha": 0.8, "dockAlpha": 0.5, "colorAccent": "#ff0000"}
        panel = next(s for s in snap.sections if s.id == "panel")
        self.assertEqual(appearance.without_section(overrides, panel),
                         {"dockAlpha": 0.5, "colorAccent": "#ff0000"})

    def test_snap_rounds_to_step_and_range(self):
        snap = appearance.load(FakeSettings())
        self.assertEqual(appearance.snap(snap.slider("panelAlpha"), 0.4234), 0.42)
        self.assertEqual(appearance.snap(snap.slider("radiusDock"), 99), 32)
        self.assertIsInstance(appearance.snap(snap.slider("radiusDock"), 12.6), int)

    def test_popup_choices_come_from_the_extension(self):
        snap = appearance.load(FakeSettings())
        self.assertEqual([c["title"] for c in snap.popup_curves],
                         ["Springy", "Soft overshoot", "Settle (no overshoot)", "Water drop"])
        self.assertEqual(snap.values["popupCurve"], 3)
        self.assertEqual(snap.defaults, {"popupCurve": 3, "popupMorph": 0})
        self.assertEqual(snap.values["popupMorph"], 0)  # balanced: morph off by default
        high = appearance.load(FakeSettings(**{"quality-profile": "high"}))
        self.assertEqual(high.values["popupMorph"], 1)
        stored = json.dumps({"tokenSchema": 2, "tokens": {"popupCurve": 1, "popupMorph": 1}})
        chosen = appearance.load(FakeSettings(**{"token-overrides": stored}))
        self.assertEqual(chosen.values, {"popupCurve": 1, "popupMorph": 1})
        self.assertEqual(chosen.overrides, {"popupCurve": 1, "popupMorph": 1})

    def test_popup_open_time_slider_reaches_500_ms(self):
        slider = appearance.load(FakeSettings()).slider("popupOpenMs")
        self.assertEqual((slider.section, slider.min, slider.max, slider.step, slider.default),
                         ("motion", 150, 500, 10, 380))
        self.assertTrue(slider.int)
        self.assertEqual(appearance.snap(slider, 498), 500)
        self.assertEqual(appearance.snap(slider, 999), 500)

    def test_motion_reset_drops_popup_choices_only(self):
        snap = appearance.load(FakeSettings())
        overrides = {"popupCurve": 1, "popupMorph": 1, "popupOpenMs": 500,
                     "motionLength": 0.8, "dockAlpha": 0.5}
        motion = next(s for s in snap.sections if s.id == "motion")
        self.assertEqual(appearance.without_section(overrides, motion), {"dockAlpha": 0.5})
        dock = next(s for s in snap.sections if s.id == "dock")
        self.assertEqual(appearance.without_section(overrides, dock),
                         {"popupCurve": 1, "popupMorph": 1, "popupOpenMs": 500, "motionLength": 0.8})

    def test_popup_choices_encode_like_sliders(self):
        overrides = appearance.with_value({}, "popupCurve", 0)
        overrides = appearance.with_value(overrides, "popupMorph", 1)
        self.assertEqual(json.loads(appearance.encode(2, overrides)),
                         {"tokenSchema": 2, "tokens": {"popupCurve": 0, "popupMorph": 1}})
        self.assertEqual(appearance.with_value(overrides, "popupCurve", None), {"popupMorph": 1})

    def test_snapshot_without_popup_fields_still_works(self):
        snap = appearance.Snapshot(schema=2, sections=[], overrides={}, warnings=[])
        self.assertEqual((snap.popup_curves, snap.values, snap.defaults), ([], {}, {}))

    def test_encode_writes_current_schema(self):
        self.assertEqual(appearance.encode(2, {}), "{}")
        self.assertEqual(json.loads(appearance.encode(2, {"dockAlpha": 0.5})),
                         {"tokenSchema": 2, "tokens": {"dockAlpha": 0.5}})


if __name__ == "__main__":
    unittest.main()
