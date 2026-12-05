import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk?version=4.0';
import {listPresets} from '../theme/presets.js';
import {parseJsonObject} from '../theme/resolve.js';

export function buildGeneralPage(settings, cleanups) {
    const page = new Adw.PreferencesPage({title: 'General', icon_name: 'preferences-system-symbolic'});
    const group = new Adw.PreferencesGroup();
    page.add(group);
    const profiles = ['eco', 'balanced', 'high'];
    const profile = new Adw.ComboRow({
        title: 'Quality profile',
        subtitle: 'Eco: lighter shadows, shortest animations. Balanced: default. High: reserved for optional effects in later phases.',
        model: Gtk.StringList.new(['Eco', 'Balanced', 'High']),
    });
    const preset = new Adw.ComboRow({title: 'Preset'});
    group.add(profile);
    group.add(preset);
    let updating = false;
    let presets = [];
    const sync = () => {
        updating = true;
        try {
            profile.selected = Math.max(0, profiles.indexOf(settings.get_string('quality-profile')));
            presets = listPresets(parseJsonObject(settings.get_string('user-presets'), 'user-presets', []));
            preset.model = Gtk.StringList.new(presets.map(p => p.name));
            preset.selected = Math.max(0, presets.findIndex(p => p.id === settings.get_string('active-preset')));
        } finally {
            updating = false;
        }
    };
    sync();
    profile.connect('notify::selected', () => {
        if (!updating && profiles[profile.selected])
            settings.set_string('quality-profile', profiles[profile.selected]);
    });
    preset.connect('notify::selected', () => {
        if (!updating && presets[preset.selected])
            settings.set_string('active-preset', presets[preset.selected].id);
    });
    for (const key of ['quality-profile', 'active-preset', 'user-presets']) {
        const id = settings.connect(`changed::${key}`, sync);
        cleanups.push(() => settings.disconnect(id));
    }
    return page;
}
