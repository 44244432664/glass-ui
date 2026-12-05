import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk?version=4.0';
import GLib from 'gi://GLib';
import {TOKEN_SPEC, TWEAK_SECTIONS} from '../theme/tokens.js';
import {resolveTokens} from '../theme/resolve.js';
import {readOverrides, writeOverride, resetOverrides, resetSection} from './overrides.js';

// One group of sliders per TWEAK_SECTIONS entry, each with its own Reset (sliders only:
// on/off switches live in other settings keys and are never touched here).
export function buildAppearancePage(settings, cleanups) {
    const page = new Adw.PreferencesPage({title: 'Appearance', icon_name: 'applications-graphics-symbolic'});
    const intro = new Adw.PreferencesGroup({
        description: 'Changes apply immediately and are kept on top of the preset and profile.',
    });
    const resetAll = new Gtk.Button({label: 'Reset all', valign: Gtk.Align.CENTER});
    intro.header_suffix = resetAll;
    resetAll.connect('clicked', () => resetOverrides(settings));
    page.add(intro);

    let updating = false;
    const controls = [];
    const sectionResets = [];
    const cancel = control => {
        if (control.source)
            GLib.Source.remove(control.source);
        control.source = 0;
    };

    for (const [section, info] of Object.entries(TWEAK_SECTIONS)) {
        const entries = Object.entries(TOKEN_SPEC).filter(([, s]) => s.tweak?.section === section);
        if (!entries.length)
            continue;
        const group = new Adw.PreferencesGroup({title: info.title, description: info.description});
        const sectionReset = new Gtk.Button({
            label: 'Reset', valign: Gtk.Align.CENTER, tooltip_text: `Restore the default ${info.title.toLowerCase()} sliders`,
        });
        sectionReset.add_css_class('flat');
        sectionReset.connect('clicked', () => resetSection(settings, section));
        group.header_suffix = sectionReset;
        sectionResets.push({section, button: sectionReset});
        page.add(group);

        for (const [key, spec] of entries) {
            const row = new Adw.ActionRow({title: spec.tweak.label});
            const scale = new Gtk.Scale({
                orientation: Gtk.Orientation.HORIZONTAL,
                hexpand: true, width_request: 220, draw_value: true, digits: spec.int ? 0 : 2,
                adjustment: new Gtk.Adjustment({lower: spec.min, upper: spec.max, step_increment: spec.tweak.step}),
            });
            const reset = new Gtk.Button({icon_name: 'edit-undo-symbolic', tooltip_text: 'Reset', valign: Gtk.Align.CENTER});
            reset.add_css_class('flat');
            const control = {key, scale, reset, source: 0};
            controls.push(control);
            row.add_suffix(scale);
            row.add_suffix(reset);
            group.add(row);
            scale.connect('value-changed', () => {
                if (updating)
                    return;
                cancel(control);
                control.source = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 150, () => {
                    control.source = 0;
                    const rounded = spec.min + Math.round((scale.get_value() - spec.min) / spec.tweak.step) * spec.tweak.step;
                    writeOverride(settings, key, spec.int ? Math.round(rounded) : Number(rounded.toFixed(4)));
                    return GLib.SOURCE_REMOVE;
                });
            });
            reset.connect('clicked', () => writeOverride(settings, key, undefined));
            cleanups.push(() => cancel(control));
        }
    }

    const sync = () => {
        updating = true;
        try {
            const {tokens} = resolveTokens({
                presetId: settings.get_string('active-preset'),
                userPresetsJson: settings.get_string('user-presets'),
                overridesJson: settings.get_string('token-overrides'),
                profile: settings.get_string('quality-profile'),
            });
            const overrides = readOverrides(settings);
            for (const c of controls) {
                cancel(c);
                c.scale.set_value(tokens[c.key]);
                c.reset.sensitive = Object.hasOwn(overrides, c.key);
            }
            for (const {section, button} of sectionResets) {
                button.sensitive = Object.keys(overrides)
                    .some(key => TOKEN_SPEC[key]?.tweak?.section === section);
            }
        } finally {
            updating = false;
        }
    };
    sync();
    for (const key of ['token-overrides', 'active-preset', 'quality-profile', 'user-presets']) {
        const id = settings.connect(`changed::${key}`, sync);
        cleanups.push(() => settings.disconnect(id));
    }
    return page;
}
