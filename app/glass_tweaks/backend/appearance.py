"""Glass UI appearance sliders, grouped by surface (top bar, pills, dock, motion).

Slider ranges, labels, sections and the effective values all come from the bundled
extension's own theme code (via appearance_helper.js), so they can never drift apart.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from gi.repository import Gio

from .. import paths

HELPER = Path(__file__).with_name("appearance_helper.js")
MOTION_SECTION = "motion"
# Motion tokens shown as a picker and a switch instead of sliders (no `tweak` in TOKEN_SPEC).
POPUP_KEYS = ("popupCurve", "popupMorph")


@dataclass
class Slider:
    key: str
    label: str
    section: str
    step: float
    min: float
    max: float
    int: bool
    default: float
    value: float


@dataclass
class Section:
    id: str
    title: str
    description: str
    sliders: list[Slider] = field(default_factory=list)


@dataclass
class Snapshot:
    schema: int
    sections: list[Section]
    overrides: dict
    warnings: list[str]
    # Motion choices that are not sliders. Empty when the extension copy predates them.
    popup_curves: list[dict] = field(default_factory=list)
    values: dict = field(default_factory=dict)
    defaults: dict = field(default_factory=dict)

    def slider(self, key: str) -> Slider | None:
        for section in self.sections:
            for s in section.sliders:
                if s.key == key:
                    return s
        return None


class AppearanceError(RuntimeError):
    pass


def load(settings: Gio.Settings) -> Snapshot:
    """Resolve the current look with the bundled extension code."""

    argv = [
        "gjs", "-m", str(HELPER), str(paths.GLASS_EXTENSION),
        settings.get_string("active-preset"), settings.get_string("user-presets"),
        settings.get_string("token-overrides"), settings.get_string("quality-profile"),
    ]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=15, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise AppearanceError(f"could not run gjs: {exc}") from exc
    if done.returncode != 0:
        raise AppearanceError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else "helper failed")
    try:
        data = json.loads(done.stdout)
    except ValueError as exc:
        raise AppearanceError("helper returned invalid data") from exc

    sections = {s["id"]: Section(s["id"], s["title"], s.get("description", "")) for s in data["sections"]}
    for raw in data["sliders"]:
        slider = Slider(**raw)
        if slider.section in sections:
            sections[slider.section].sliders.append(slider)
    return Snapshot(
        schema=int(data["schema"]),
        sections=[s for s in sections.values() if s.sliders],
        overrides=dict(data.get("overrides") or {}),
        warnings=list(data.get("warnings") or []),
        popup_curves=list(data.get("popupCurves") or []),
        values=dict(data.get("values") or {}),
        defaults=dict(data.get("defaults") or {}),
    )


def snap(slider: Slider, value: float) -> float | int:
    """Round a raw scale value to the slider's step, like the extension's own prefs."""

    steps = round((value - slider.min) / slider.step)
    rounded = min(slider.max, max(slider.min, slider.min + steps * slider.step))
    return int(round(rounded)) if slider.int else round(rounded, 4)


def encode(schema: int, overrides: dict) -> str:
    if not overrides:
        return "{}"
    return json.dumps({"tokenSchema": schema, "tokens": overrides}, separators=(",", ":"))


def with_value(overrides: dict, key: str, value) -> dict:
    out = dict(overrides)
    if value is None:
        out.pop(key, None)
    else:
        out[key] = value
    return out


def without_section(overrides: dict, section: Section) -> dict:
    """Overrides minus every control of one section: its sliders, plus the popup picker and
    morph switch for Motion. Other keys (custom colours, other sections) stay."""

    keys = {s.key for s in section.sliders}
    if section.id == MOTION_SECTION:
        keys.update(POPUP_KEYS)
    return {k: v for k, v in overrides.items() if k not in keys}
