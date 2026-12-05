"""“Glass UI” page: turn the extension on/off and change its look.

Laid out like GNOME/Windows Settings: the main page holds the switch, the style and a
list of parts (Top bar, Dock, …); each part opens its own page with its sliders."""

from __future__ import annotations

import time

from gi.repository import Adw, Gio, GLib, Gtk

from ..backend import appearance, glass

APPEARANCE_KEYS = ("token-overrides", "active-preset", "quality-profile", "user-presets")
NOTES = {
    "panelPillAlpha": "Raised automatically when text needs it to stay readable",
    "panelDarkness": "0% keeps the style’s own tint, 100% is black glass",
    "dockDarkness": "0% keeps the style’s own tint, 100% is black glass",
    "panelPillDarkness": "0% keeps the style’s own tint, 100% is black",
}


def _format(slider: appearance.Slider, value: float) -> str:
    if slider.key.endswith("Ms"):  # durations, e.g. popupOpenMs
        return f"{value:.0f} ms"
    return f"{value:.0f} px" if slider.int else f"{value * 100:.0f}%"


# One subpage per part. Sections listed under another id share that part's page
# (the top-bar buttons belong with the top bar). Unknown sections get a page of their own.
PAGE_OF = {"pill": "panel"}
GROUP_TITLES = {"pill": "Buttons"}
ICONS = {
    "panel": "video-display-symbolic",
    "dock": "view-app-grid-symbolic",
    "switcher": "focus-windows-symbolic",
    "terminal": "utilities-terminal-symbolic",
    "motion": "preferences-desktop-multitasking-symbolic",
}
# Per-part on/off switch: settings key, switch title, switch subtitle.
MODULES = {
    "panel": ("module-panel", "Glass top bar", "Floating glass top bar"),
    "dock": ("module-dock", "Glass dock", "Glass capsule around Ubuntu Dock"),
    "switcher": ("module-switcher", "Glass window switcher", "Glass Alt+Tab and Super+Tab popup"),
    "terminal": ("module-terminal", "Glass Terminal", "Dark glass for GNOME Terminal windows"),
    "motion": ("module-popups", "Liquid popups",
               "Top-bar menus grow out of the bar with a soft elastic motion. Off: GNOME’s own fade"),
}


def _with_header(content: Gtk.Widget) -> Adw.ToolbarView:
    view = Adw.ToolbarView(content=content)
    view.add_top_bar(Adw.HeaderBar())
    return view


class GlassPage(Adw.Bin):
    def __init__(self, window) -> None:
        super().__init__()
        self.window = window
        self.main = Adw.PreferencesPage()
        self.nav = Adw.NavigationView()
        self.nav.add(Adw.NavigationPage(title="Glass UI", tag="main", child=_with_header(self.main)))
        self.set_child(self.nav)
        self.shell = glass.ShellExtensions()
        self.settings = glass.load_settings()
        self._syncing = False

        self._build_extension_group()
        self._snapshot: appearance.Snapshot | None = None
        self._controls: dict[str, tuple[appearance.Slider, Gtk.Scale, Gtk.Button]] = {}
        self._section_resets: dict[str, Gtk.Button] = {}
        self._popup_curve_row: Adw.ComboRow | None = None
        self._popup_morph_row: Adw.SwitchRow | None = None
        self._subpages: dict[str, Adw.NavigationPage] = {}
        self._nav_rows: dict[str, Adw.ActionRow] = {}
        self._pending: dict[str, int] = {}
        self._edited_at: dict[str, float] = {}
        self._refresh_source = 0
        self.update_notice = None
        if self.settings is not None:
            self._build_look_group()
            self._build_parts()
        self._build_advanced_group()

        self.shell.connect_changed(self.refresh_state)
        self.refresh_state()

    # ---- extension on/off + install ----------------------------------------
    def _build_extension_group(self) -> None:
        group = Adw.PreferencesGroup(
            title="Glass UI",
            description="Frosted, rounded look for the top bar and dock. "
                        "It changes how things look, never how they work.",
        )
        self.enable_row = Adw.SwitchRow(title="Turn on Glass UI")
        self.enable_row.connect("notify::active", self._on_enable_toggled)
        group.add(self.enable_row)

        self.install_row = Adw.ActionRow(title="Extension files")
        self.install_button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.install_button.connect("clicked", self._on_install_clicked)
        self.install_row.add_suffix(self.install_button)
        group.add(self.install_row)
        self.main.add(group)

    def refresh_state(self) -> None:
        info = self.shell.info()
        self._syncing = True
        self.enable_row.set_active(info.installed and info.enabled)
        self._syncing = False
        self.enable_row.set_sensitive(info.installed and self.shell.available)
        self.enable_row.set_subtitle(info.label)

        bundled = glass.bundled_version()
        installed = glass.installed_version()
        if installed is None:
            self.install_row.set_subtitle(f"Not installed · version {bundled} is ready to install")
            self.install_button.set_label("Install")
            self.install_button.add_css_class("suggested-action")
        else:
            newer = bundled is not None and bundled > installed
            lagging = info.running_version is not None and info.running_version < installed
            self.install_row.set_subtitle(
                f"Installed version {installed}"
                + (f" · version {bundled} available" if newer else "")
                + (f" · still running version {info.running_version} until you log out" if lagging else "")
            )
            self.install_button.set_label("Update" if newer else "Reinstall")
            if newer:
                self.install_button.add_css_class("suggested-action")
            else:
                self.install_button.remove_css_class("suggested-action")
        if self.update_notice is not None:
            # Sliders write schema-2 tokens; an older copy ignores most of them. Compare with
            # what the shell is actually RUNNING too: on Wayland new files load only at login.
            running = info.running_version
            if installed is not None and bundled is not None and installed < bundled:
                self._notice_row.set_title("Update Glass UI to use these sliders")
                self._notice_row.set_subtitle(
                    "The installed copy is older and ignores most of them. Click Update above, "
                    "then log out and back in.")
                self.update_notice.set_visible(True)
            elif info.enabled and running is not None and bundled is not None and running < bundled:
                self._notice_row.set_title("Log out and back in to finish the update")
                self._notice_row.set_subtitle(
                    f"Version {installed} is installed, but your desktop is still running version "
                    f"{running}, which ignores most of these sliders. Your changes are saved "
                    "and will show after you log back in.")
                self.update_notice.set_visible(True)
            else:
                self.update_notice.set_visible(False)

    def _on_enable_toggled(self, row, _pspec) -> None:
        if self._syncing:
            return
        try:
            self.shell.set_enabled(row.get_active())
        except (GLib.Error, RuntimeError) as exc:
            self.window.toast(f"Could not change the extension: {getattr(exc, 'message', exc)}")
        GLib.timeout_add(400, lambda: self.refresh_state() and False)

    def _on_install_clicked(self, _button) -> None:
        self.window.confirm(
            heading="Install Glass UI?",
            body="Your GNOME settings are backed up first, then the bundled extension is "
                 "copied into your user folder. On Wayland, log out and back in to load "
                 "the new files. You can remove it any time from Maintenance.",
            action_label="Install",
            on_accept=self._install,
        )

    def _install(self) -> None:
        def finished(ok: bool, _last: str) -> None:
            self.refresh_state()
            if ok:
                self.window.toast("Installed. Log out and back in to load it.")

        self.window.run_task("Installing Glass UI", [glass.backup_step(), glass.install_step()], finished)

    # ---- look ----------------------------------------------------------------
    def _build_look_group(self) -> None:
        group = Adw.PreferencesGroup(title="Look")
        default_button = Gtk.Button(
            label="Default", valign=Gtk.Align.CENTER,
            tooltip_text="Go back to the original Glass UI look: Glass Dark, Balanced, "
                         "42% glass, every part on, no fine-tuning",
        )
        default_button.connect("clicked", self._on_default)
        group.set_header_suffix(default_button)

        self.preset_row = Adw.ComboRow(title="Style", subtitle="Colors, transparency and corners")
        self._preset_ids: list[str] = []
        self._presets: list[tuple[str, str]] | None = None
        self.preset_row.connect("notify::selected", self._on_preset_selected)
        group.add(self.preset_row)

        self.quality_row = Adw.ComboRow(title="Effects quality")
        self.quality_row.set_model(Gtk.StringList.new([label for _, label, _ in glass.QUALITY_PROFILES]))
        self.quality_row.connect("notify::selected", self._on_quality_selected)
        group.add(self.quality_row)

        reset_row = Adw.ActionRow(
            title="Undo all fine-tuning",
            subtitle="Every part’s sliders and any custom colors go back to the style’s defaults",
        )
        reset_button = Gtk.Button(label="Reset", valign=Gtk.Align.CENTER)
        reset_button.connect("clicked", self._on_reset_tokens)
        reset_row.add_suffix(reset_button)
        group.add(reset_row)
        self.main.add(group)

        for key in ("active-preset", "user-presets", "quality-profile"):
            self.settings.connect(f"changed::{key}", lambda *_: self._sync_look())
        self._sync_look()

    def _sync_look(self) -> None:
        self._syncing = True
        presets = glass.all_presets(self.settings)
        if presets != self._presets:
            # Replace the model only when the list changed: this also runs from inside the
            # row's own notify::selected (via changed::active-preset), and swapping the
            # model mid-notify makes GTK touch a freed object.
            self._presets = presets
            self._preset_ids = [pid for pid, _ in presets]
            self.preset_row.set_model(Gtk.StringList.new([name for _, name in presets]))
        active = self.settings.get_string("active-preset")
        if active in self._preset_ids:
            self.preset_row.set_selected(self._preset_ids.index(active))

        profile = self.settings.get_string("quality-profile")
        ids = [pid for pid, _, _ in glass.QUALITY_PROFILES]
        if profile in ids:
            index = ids.index(profile)
            self.quality_row.set_selected(index)
            self.quality_row.set_subtitle(glass.QUALITY_PROFILES[index][2])
        self._syncing = False

    def _on_preset_selected(self, row, _pspec) -> None:
        if self._syncing or row.get_selected() >= len(self._preset_ids):
            return
        self.settings.set_string("active-preset", self._preset_ids[row.get_selected()])

    def _on_quality_selected(self, row, _pspec) -> None:
        if self._syncing:
            return
        index = row.get_selected()
        if index < len(glass.QUALITY_PROFILES):
            self.settings.set_string("quality-profile", glass.QUALITY_PROFILES[index][0])

    def _on_default(self, _button) -> None:
        """Restore the setup from before Glass Tweaks: every look key at its schema default."""

        for source in self._pending.values():  # a slider mid-drag must not write afterwards
            GLib.source_remove(source)
        self._pending.clear()
        self._edited_at.clear()
        schema = self.settings.props.settings_schema
        keys = [key for key in glass.DEFAULT_KEYS if schema.has_key(key)]  # older installs lack newer keys
        previous = {key: self.settings.get_value(key) for key in keys}
        for key in keys:
            self.settings.reset(key)

        def undo() -> None:
            for key, value in previous.items():
                self.settings.set_value(key, value)

        self.window.toast("Glass UI is back to its original look", undo=undo)

    def _on_reset_tokens(self, _button) -> None:
        previous = self.settings.get_string("token-overrides")
        self.settings.reset("token-overrides")
        self.window.toast("Fine-tuning cleared", undo=lambda: self.settings.set_string("token-overrides", previous))

    # ---- parts: one row per part on the main page, one subpage each ----------------
    def show_main(self) -> None:
        """Back to the main Glass UI page (used when the sidebar switches pages)."""

        self.nav.pop_to_tag("main")

    def _has_key(self, key: str) -> bool:
        return self.settings.props.settings_schema.has_key(key)

    def _build_parts(self) -> None:
        self.update_notice = Adw.PreferencesGroup()
        notice = Adw.ActionRow(
            title="Update Glass UI to use these sliders",
            subtitle="The installed copy is older and ignores most of them. Click Update above, "
                     "then log out and back in.",
        )
        notice.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
        self._notice_row = notice
        self.update_notice.add(notice)
        self.update_notice.set_visible(False)

        try:
            self._snapshot = appearance.load(self.settings)
        except appearance.AppearanceError as exc:
            self._build_fallback_parts(exc)
            return

        self.main.add(self.update_notice)
        parts: dict[str, list[appearance.Section]] = {}
        for section in self._snapshot.sections:
            parts.setdefault(PAGE_OF.get(section.id, section.id), []).append(section)
        group = Adw.PreferencesGroup(title="Customize",
                                     description="Turn each part on or off and fine-tune how it looks")
        for part_id, sections in parts.items():
            main = next((s for s in sections if s.id == part_id), sections[0])
            page = self._build_subpage(part_id, main, sections)
            row = Adw.ActionRow(title=main.title, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=ICONS.get(part_id, "preferences-desktop-appearance-symbolic")))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda *_, p=page: self.nav.push(p))
            group.add(row)
            self._nav_rows[part_id] = row
        self.main.add(group)

        for key in APPEARANCE_KEYS:
            self.settings.connect(f"changed::{key}", lambda *_: self._schedule_refresh())
        for part_id in self._nav_rows:
            if part_id in MODULES and self._has_key(MODULES[part_id][0]):
                self.settings.connect(f"changed::{MODULES[part_id][0]}", lambda *_: self._update_nav_rows())
        self._apply_snapshot()

    def _build_subpage(self, part_id: str, main: appearance.Section,
                       sections: list[appearance.Section]) -> Adw.NavigationPage:
        prefs = Adw.PreferencesPage()
        module = MODULES.get(part_id)
        if module is not None and self._has_key(module[0]):
            group = Adw.PreferencesGroup(description=main.description)
            row = Adw.SwitchRow(title=module[1], subtitle=module[2])
            self.settings.bind(module[0], row, "active", 0)
            group.add(row)
            prefs.add(group)
        for section in sections:
            title = GROUP_TITLES.get(section.id, "Appearance")
            described = module is not None and self._has_key(module[0]) and section is main
            group = Adw.PreferencesGroup(title=title, description="" if described else section.description)
            reset = Gtk.Button(label="Reset", valign=Gtk.Align.CENTER,
                               tooltip_text=f"Restore the default {section.title.lower()} sliders")
            reset.add_css_class("flat")
            reset.connect("clicked", lambda *_, sid=section.id: self._reset_section(sid))
            group.set_header_suffix(reset)
            self._section_resets[section.id] = reset
            for slider in section.sliders:
                group.add(self._slider_row(slider))
            if section.id == appearance.MOTION_SECTION and self._snapshot.popup_curves:
                self._add_popup_rows(group)
            prefs.add(group)
        page = Adw.NavigationPage(title=main.title, tag=part_id, child=_with_header(prefs))
        self._subpages[part_id] = page
        return page

    def _build_fallback_parts(self, exc: Exception) -> None:
        """No sliders (helper failed): still offer the on/off switches on the main page."""

        group = Adw.PreferencesGroup(title="Where to apply it")
        for key, title, subtitle in MODULES.values():
            if self._has_key(key):
                row = Adw.SwitchRow(title=title, subtitle=subtitle)
                self.settings.bind(key, row, "active", 0)
                group.add(row)
        self.main.add(group)
        group = Adw.PreferencesGroup(title="Fine-tuning")
        group.add(Adw.ActionRow(title="Couldn’t load the sliders", subtitle=GLib.markup_escape_text(str(exc))))
        self.main.add(group)

    def _update_nav_rows(self) -> None:
        """Row subtitles on the main page: on/off and how many settings differ from the style."""

        if self._snapshot is None:
            return
        overrides = self._snapshot.overrides
        changed: dict[str, int] = {}
        for section in self._snapshot.sections:
            part = PAGE_OF.get(section.id, section.id)
            keys = {s.key for s in section.sliders}
            if section.id == appearance.MOTION_SECTION and self._popup_curve_row is not None:
                keys.update(appearance.POPUP_KEYS)
            changed[part] = changed.get(part, 0) + sum(k in overrides for k in keys)
        for part_id, row in self._nav_rows.items():
            bits = []
            module = MODULES.get(part_id)
            if module is not None and self._has_key(module[0]):
                bits.append("On" if self.settings.get_boolean(module[0]) else "Off")
            count = changed.get(part_id, 0)
            bits.append(f"{count} customized" if count else "Style defaults")
            row.set_subtitle(" · ".join(bits))

    def _slider_row(self, slider: appearance.Slider) -> Adw.ActionRow:
        row = Adw.ActionRow(title=slider.label)
        if slider.key in NOTES:
            row.set_subtitle(NOTES[slider.key])
        adjustment = Gtk.Adjustment(lower=slider.min, upper=slider.max,
                                    step_increment=slider.step, page_increment=slider.step * 10)
        # Fixed widths so every slider in a section lines up, whatever the label/value.
        value_label = Gtk.Label(width_chars=6, xalign=1, valign=Gtk.Align.CENTER)
        value_label.add_css_class("numeric")
        value_label.add_css_class("dim-label")
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adjustment,
                          draw_value=False, digits=0 if slider.int else 2,
                          width_request=240, valign=Gtk.Align.CENTER)
        scale.connect("value-changed", lambda sc, lbl=value_label, s=slider: lbl.set_label(_format(s, sc.get_value())))
        scale.connect("value-changed", lambda sc, s=slider: self._on_slider_changed(s, sc))
        value_label.set_label(_format(slider, slider.value))
        reset = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text=f"Restore default ({_format(slider, slider.default)})")
        reset.add_css_class("flat")
        reset.connect("clicked", lambda *_, s=slider: self._reset_slider(s))
        row.add_suffix(value_label)
        row.add_suffix(scale)
        row.add_suffix(reset)
        self._controls[slider.key] = (slider, scale, reset)
        return row

    def _add_popup_rows(self, group: Adw.PreferencesGroup) -> None:
        """Popup open-curve picker and menu-switch morph switch (tokens without a slider)."""

        curve = Adw.ComboRow(title="Popup open curve", subtitle="How menus overshoot when they open")
        curve.set_model(Gtk.StringList.new([c["title"] for c in self._snapshot.popup_curves]))
        curve.connect("notify::selected", self._on_popup_curve_selected)
        group.add(curve)
        self._popup_curve_row = curve

        morph = Adw.SwitchRow(title="Menu-switch morph",
                              subtitle="Menus slide into each other when you move along the bar")
        morph.connect("notify::active", self._on_popup_morph_toggled)
        group.add(morph)
        self._popup_morph_row = morph

    def _on_popup_curve_selected(self, row, _pspec) -> None:
        index = row.get_selected()
        if self._syncing or index >= len(self._snapshot.popup_curves):
            return
        # The default is stored as "no override", so Reset and the default look the same.
        value = None if index == self._snapshot.defaults.get("popupCurve") else index
        self._snapshot.values["popupCurve"] = index
        self._write(appearance.with_value(self._overrides(), "popupCurve", value))

    def _on_popup_morph_toggled(self, row, _pspec) -> None:
        if self._syncing:
            return
        # Always explicit: the default depends on the quality profile. Reset removes it.
        value = 1 if row.get_active() else 0
        self._snapshot.values["popupMorph"] = value
        self._write(appearance.with_value(self._overrides(), "popupMorph", value))

    def _overrides(self) -> dict:
        return dict(self._snapshot.overrides) if self._snapshot else {}

    def _write(self, overrides: dict) -> None:
        self._snapshot.overrides = overrides
        self.settings.set_string("token-overrides", appearance.encode(self._snapshot.schema, overrides))

    def _on_slider_changed(self, slider: appearance.Slider, scale: Gtk.Scale) -> None:
        if self._syncing:
            return
        self._edited_at[slider.key] = time.monotonic()
        if self._pending.get(slider.key):
            GLib.source_remove(self._pending[slider.key])

        def commit() -> bool:
            self._pending.pop(slider.key, None)
            value = appearance.snap(slider, scale.get_value())
            self._write(appearance.with_value(self._overrides(), slider.key, value))
            return GLib.SOURCE_REMOVE

        self._pending[slider.key] = GLib.timeout_add(150, commit)

    def _cancel_pending(self, key: str) -> None:
        """Drop a slider's not-yet-written drag so it can't overwrite a reset."""

        self._edited_at.pop(key, None)
        pending = self._pending.pop(key, None)
        if pending:
            GLib.source_remove(pending)

    def _reset_slider(self, slider: appearance.Slider) -> None:
        self._cancel_pending(slider.key)
        self._write(appearance.with_value(self._overrides(), slider.key, None))

    def _reset_section(self, section_id: str) -> None:
        section = next((s for s in self._snapshot.sections if s.id == section_id), None)
        if section is None:
            return
        for slider in section.sliders:
            self._cancel_pending(slider.key)
        previous = self._overrides()
        self._write(appearance.without_section(previous, section))
        self.window.toast(f"{section.title} sliders restored to default", undo=lambda: self._write(previous))

    def _schedule_refresh(self) -> None:
        if self._refresh_source:
            GLib.source_remove(self._refresh_source)
        self._refresh_source = GLib.timeout_add(120, self._refresh_sliders)

    def _refresh_sliders(self) -> bool:
        self._refresh_source = 0
        try:
            fresh = appearance.load(self.settings)
        except appearance.AppearanceError as exc:
            self.window.toast(f"Couldn’t read the look: {exc}")
            return GLib.SOURCE_REMOVE
        for section in fresh.sections:
            for slider in section.sliders:
                if slider.key in self._controls:
                    self._controls[slider.key][0].value = slider.value
        self._snapshot.overrides = fresh.overrides
        self._snapshot.values = fresh.values
        self._apply_snapshot()
        return GLib.SOURCE_REMOVE

    def _apply_snapshot(self) -> None:
        overrides = self._snapshot.overrides
        now = time.monotonic()
        self._syncing = True
        try:
            for key, (slider, scale, reset) in self._controls.items():
                # Don't yank a slider the user is still dragging.
                busy = key in self._pending or now - self._edited_at.get(key, 0) < 0.8
                if not busy:
                    scale.set_value(slider.value)
                reset.set_sensitive(key in overrides)
            values, defaults = self._snapshot.values, self._snapshot.defaults
            if self._popup_curve_row is not None:
                curve = values.get("popupCurve")
                if curve is None:
                    curve = defaults.get("popupCurve") or 0
                if 0 <= int(curve) < len(self._snapshot.popup_curves):
                    self._popup_curve_row.set_selected(int(curve))
            if self._popup_morph_row is not None:
                self._popup_morph_row.set_active(bool(values.get("popupMorph")))
        finally:
            self._syncing = False
        for section in self._snapshot.sections:
            changed = any(s.key in overrides for s in section.sliders)
            if section.id == appearance.MOTION_SECTION and self._popup_curve_row is not None:
                changed = changed or any(k in overrides for k in appearance.POPUP_KEYS)
            self._section_resets[section.id].set_sensitive(changed)
        self._update_nav_rows()

    # ---- advanced ------------------------------------------------------------
    def _build_advanced_group(self) -> None:
        group = Adw.PreferencesGroup(title="More")
        row = Adw.ActionRow(
            title="All Glass UI settings",
            subtitle="Every color and size, presets import/export",
            activatable=True,
        )
        row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
        row.connect("activated", self._on_open_prefs)
        group.add(row)
        self.main.add(group)

    def _on_open_prefs(self, _row) -> None:
        try:
            self.shell.open_prefs()
        except (GLib.Error, RuntimeError) as exc:
            self.window.toast(f"Could not open settings: {getattr(exc, 'message', exc)}")
