import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk?version=4.0';
import Gio from 'gi://Gio';
import {listPresets, DEFAULT_PRESET_ID} from '../theme/presets.js';
import {parseJsonObject} from '../theme/resolve.js';
import {slugify, serializePreset, parsePresetFile, presetFromCurrent, addUserPreset, removeUserPreset} from '../theme/presetIO.js';

export function buildPresetsPage(settings, window, cleanups) {
    const page = new Adw.PreferencesPage({title: 'Presets', icon_name: 'document-save-symbolic'});
    const saveGroup = new Adw.PreferencesGroup({title: 'Save current look'});
    const entry = new Adw.EntryRow({title: 'Name', show_apply_button: true});
    saveGroup.add(entry);
    page.add(saveGroup);
    const userGroup = new Adw.PreferencesGroup({title: 'Your presets'});
    page.add(userGroup);
    const files = new Adw.PreferencesGroup({title: 'Files'});
    page.add(files);
    let alive = true;
    const cancellable = new Gio.Cancellable();
    cleanups.push(() => { alive = false; cancellable.cancel(); });
    const toast = title => {
        if (alive)
            window.add_toast(new Adw.Toast({title}));
    };
    const guard = fn => {
        try {
            if (alive)
                fn();
        } catch (e) {
            if (!e.matches?.(Gtk.DialogError, Gtk.DialogError.DISMISSED) &&
                !e.matches?.(Gtk.DialogError, Gtk.DialogError.CANCELLED) &&
                !e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                toast(e.message);
        }
    };
    const current = name => presetFromCurrent(name, {
        presetId: settings.get_string('active-preset'),
        userPresetsJson: settings.get_string('user-presets'),
        overridesJson: settings.get_string('token-overrides'),
    });
    const activate = preset => {
        const {json, id} = addUserPreset(settings.get_string('user-presets'), preset);
        settings.set_string('user-presets', json);
        settings.set_string('active-preset', id);
        settings.set_string('token-overrides', '{}');
    };
    entry.connect('apply', () => guard(() => {
        activate(current(entry.text));
        entry.text = '';
        toast('Saved');
    }));
    let rows = [];
    const rebuild = () => {
        for (const row of rows)
            userGroup.remove(row);
        rows = [];
        const presets = listPresets(parseJsonObject(settings.get_string('user-presets'), 'user-presets', []));
        for (const p of presets.filter(p => !p.builtin)) {
            const row = new Adw.ActionRow({title: p.name});
            const button = new Gtk.Button({icon_name: 'user-trash-symbolic', tooltip_text: 'Delete preset', valign: Gtk.Align.CENTER});
            row.add_suffix(button);
            userGroup.add(row);
            rows.push(row);
            button.connect('clicked', () => guard(() => {
                const dialog = new Adw.AlertDialog({heading: 'Delete preset?', body: p.name,
                    default_response: 'cancel', close_response: 'cancel'});
                dialog.add_response('cancel', 'Cancel');
                dialog.add_response('delete', 'Delete');
                dialog.set_response_appearance('delete', Adw.ResponseAppearance.DESTRUCTIVE);
                dialog.connect('response', (_d, response) => guard(() => {
                    if (response !== 'delete')
                        return;
                    const json = removeUserPreset(settings.get_string('user-presets'), p.id);
                    if (settings.get_string('active-preset') === p.id)
                        settings.set_string('active-preset', DEFAULT_PRESET_ID);
                    settings.set_string('user-presets', json);
                    toast('Deleted');
                }));
                dialog.present(window);
            }));
        }
    };
    rebuild();
    const id = settings.connect('changed::user-presets', rebuild);
    cleanups.push(() => settings.disconnect(id));
    const exportButton = new Gtk.Button({label: 'Export active preset…', halign: Gtk.Align.START});
    const importButton = new Gtk.Button({label: 'Import…', halign: Gtk.Align.START});
    files.add(exportButton);
    files.add(importButton);
    exportButton.connect('clicked', () => guard(() => {
        const active = listPresets(parseJsonObject(settings.get_string('user-presets'), 'user-presets', []))
            .find(p => p.id === settings.get_string('active-preset'));
        const preset = current(active?.name ?? 'Glass Dark');
        const dialog = new Gtk.FileDialog({title: 'Export preset', initial_name: `${slugify(preset.name)}.json`});
        dialog.save(window, cancellable, (d, result) => guard(() => {
            const file = d.save_finish(result);
            file.replace_contents(new TextEncoder().encode(serializePreset(preset)), null, false,
                Gio.FileCreateFlags.REPLACE_DESTINATION, cancellable);
            toast('Exported');
        }));
    }));
    importButton.connect('clicked', () => guard(() => {
        const filter = new Gtk.FileFilter({name: 'JSON presets'});
        filter.add_pattern('*.json');
        const filters = new Gio.ListStore({item_type: Gtk.FileFilter});
        filters.append(filter);
        const dialog = new Gtk.FileDialog({title: 'Import preset', filters, default_filter: filter});
        dialog.open(window, cancellable, (d, result) => guard(() => {
            const file = d.open_finish(result);
            const [, contents] = file.load_contents(cancellable);
            const {preset, warnings} = parsePresetFile(new TextDecoder().decode(contents));
            activate(preset);
            toast(`Imported ${preset.name}${warnings.length ? ` (${warnings.length} settings adjusted or ignored)` : ''}`);
        }));
    }));
    return page;
}
