// Run only via nested-ctl.sh after nested.sh --test.
import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk?version=4.0';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {buildGeneralPage} from '../extension/lib/prefs/generalPage.js';
import {buildModulesPage} from '../extension/lib/prefs/modulesPage.js';
import {buildPresetsPage} from '../extension/lib/prefs/presetsPage.js';
import {buildAppearancePage} from '../extension/lib/prefs/appearancePage.js';
const nestedConfig = `${GLib.get_current_dir()}/.nested/config`;
if (GLib.getenv('XDG_CONFIG_HOME') !== nestedConfig ||
    GLib.getenv('XDG_DATA_HOME') !== `${GLib.get_current_dir()}/.nested/data`)
    throw new Error('Run this test via src/scripts/nested-ctl.sh, never on the live session');
Adw.init();
const source = Gio.SettingsSchemaSource.new_from_directory(`${GLib.get_current_dir()}/.nested/data/gnome-shell/extensions/ubuntu-glass@Luma/schemas`, Gio.SettingsSchemaSource.get_default(), false);
const settings = new Gio.Settings({settings_schema: source.lookup('org.gnome.shell.extensions.ubuntu-glass', true)});
const keys = ['quality-profile', 'active-preset', 'token-overrides', 'user-presets', 'module-dock', 'module-panel'];
const saved = new Map(keys.map(k => [k, settings.get_value(k)]));
settings.set_string('user-presets', '{}');
const cleanups = [];
const general = buildGeneralPage(settings, cleanups);
const modules = buildModulesPage(settings);
const appearance = buildAppearancePage(settings, cleanups);
const window = new Adw.PreferencesWindow();
const presets = buildPresetsPage(settings, window, cleanups);
for (const page of [general, modules, appearance, presets]) window.add(page);
window.present();
function descendants(w) {
    const all = [w];
    for (let c = w.get_first_child(); c; c = c.get_next_sibling()) all.push(...descendants(c));
    return all;
}
function assert(v, label) { if (!v) throw new Error(label); print(`PASS ${label}`); }
const delay = ms => new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {resolve(); return GLib.SOURCE_REMOVE;}));
const loop = new GLib.MainLoop(null, false);
let failed = false;
(async () => {
    try {
        const combos = descendants(general).filter(w => w instanceof Adw.ComboRow);
        settings.set_string('quality-profile', 'eco');
        await delay(100);
        assert(combos[0].selected === 0, 'external profile sync');
        combos[0].selected = 2;
        assert(settings.get_string('quality-profile') === 'high', 'combo writes profile');
        settings.set_string('token-overrides', '{}');
        settings.set_string('active-preset', 'subtle');
        await delay(100);
        const scales = descendants(appearance).filter(w => w instanceof Gtk.Scale);
        const radius = scales.find(w => w.get_adjustment().upper === 32);
        assert(radius.get_value() === 14, 'preset refreshes effective radius');
        radius.set_value(23);
        await delay(250);
        assert(JSON.parse(settings.get_string('token-overrides')).tokens.radiusDock === 23, 'debounced slider writes');
        const entry = descendants(presets).find(w => w instanceof Adw.EntryRow);
        entry.text = 'Test look'; entry.emit('apply');
        await delay(150);
        const id = settings.get_string('active-preset');
        assert(id === 'test-look', 'save activates user preset');
        assert(settings.get_string('token-overrides') === '{}', 'save clears overrides');
        assert(JSON.parse(settings.get_string('user-presets'))[id].tokens.radiusDock === 23, 'save captures effective look');
        const trash = descendants(presets).find(w => w instanceof Gtk.Button && w.icon_name === 'user-trash-symbolic');
        trash.emit('clicked'); await delay(150);
        const dialog = window.get_visible_dialog();
        assert(dialog instanceof Adw.AlertDialog, 'delete requires confirmation');
        dialog.emit('response', 'cancel'); dialog.close(); await delay(300);
        assert(settings.get_string('active-preset') === id, 'cancel delete keeps look');
        trash.emit('clicked'); await delay(150);
        const deletion = window.get_visible_dialog(); deletion.emit('response', 'delete'); deletion.close(); await delay(300);
        assert(settings.get_string('active-preset') === 'glass-dark', 'delete active preset falls back');
        assert(!JSON.parse(settings.get_string('user-presets'))[id], 'delete removes user preset');
        radius.set_value(23); await delay(250);
        const exportButton = descendants(presets).find(w => w instanceof Gtk.Button && w.label === 'Export active preset…');
        const importButton = descendants(presets).find(w => w instanceof Gtk.Button && w.label === 'Import…');
        const chooser = () => Gtk.Window.list_toplevels().find(w => w instanceof Gtk.FileChooserDialog);
        const beforeCancel = settings.get_string('user-presets');
        exportButton.emit('clicked'); await delay(700);
        assert(Boolean(chooser()), 'export opens GTK file dialog');
        chooser().response(Gtk.ResponseType.CANCEL); await delay(500);
        assert(settings.get_string('user-presets') === beforeCancel, 'cancel export leaves settings unchanged');
        importButton.emit('clicked'); await delay(700);
        assert(Boolean(chooser()), 'import opens GTK file dialog');
        chooser().response(Gtk.ResponseType.CANCEL); await delay(500);
        assert(settings.get_string('user-presets') === beforeCancel, 'cancel import leaves settings unchanged');
        radius.set_value(25);
        for (const fn of cleanups.splice(0).reverse()) fn();
        await delay(250);
        assert(JSON.parse(settings.get_string('token-overrides')).tokens.radiusDock === 23, 'close cleanup cancels pending slider');
        const switches = descendants(modules).filter(w => w instanceof Adw.SwitchRow);
        switches[0].active = false;
        assert(!settings.get_boolean('module-dock'), 'module switch writes setting');
        print('PREFS SMOKE PASS');
    } catch (e) { printerr(`${e}: ${e.stack}`); failed = true; }
    finally {
        for (const fn of cleanups.splice(0).reverse()) fn();
        for (const [k,v] of saved) settings.set_value(k,v);
        Gio.Settings.sync();
        window.destroy(); loop.quit();
    }
})();
loop.run();
if (failed) throw new Error('prefs smoke failed');
