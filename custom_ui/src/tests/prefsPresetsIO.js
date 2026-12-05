// Nested-only GTK test: preset save / export / delete / import through the real GTK
// file chooser, built-in protection, invalid imports and cancelled dialogs.
// Run: bash src/scripts/nested-ctl.sh env GTK_USE_PORTAL=0 gjs -m src/tests/prefsPresetsIO.js
import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk?version=4.0';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {buildPresetsPage} from '../extension/lib/prefs/presetsPage.js';
import {removeUserPreset} from '../extension/lib/theme/presetIO.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';

const root = GLib.get_current_dir();
if (GLib.getenv('XDG_CONFIG_HOME') !== `${root}/.nested/config` ||
    GLib.getenv('XDG_DATA_HOME') !== `${root}/.nested/data`)
    throw new Error('Run this test via src/scripts/nested-ctl.sh, never on the live session');

Adw.init();
const source = Gio.SettingsSchemaSource.new_from_directory(
    `${root}/.nested/data/gnome-shell/extensions/ubuntu-glass@Luma/schemas`,
    Gio.SettingsSchemaSource.get_default(), false);
const settings = new Gio.Settings({settings_schema: source.lookup('org.gnome.shell.extensions.ubuntu-glass', true)});
const KEYS = ['quality-profile', 'active-preset', 'token-overrides', 'user-presets', 'module-dock', 'module-panel'];
const saved = new Map(KEYS.map(k => [k, settings.get_value(k)]));
const snapshot = () => JSON.stringify(KEYS.map(k => settings.get_value(k).print(true)));

const dir = Gio.File.new_for_path(`${root}/.nested/state/preset-io-test`);
GLib.mkdir_with_parents(dir.get_path(), 0o700);
const fileIn = name => dir.get_child(name);
const writeFile = (name, text) => fileIn(name).replace_contents(new TextEncoder().encode(text), null, false,
    Gio.FileCreateFlags.REPLACE_DESTINATION, null);

settings.set_string('user-presets', '{}');
settings.set_string('active-preset', 'glass-dark');
settings.set_string('token-overrides', '{}');

const cleanups = [];
const window = new Adw.PreferencesWindow();
const toasts = [];
const addToast = window.add_toast.bind(window);
window.add_toast = toast => {
    toasts.push(toast.title);
    addToast(toast);
};
const page = buildPresetsPage(settings, window, cleanups);
window.add(page);
window.present();

const descendants = w => {
    const all = [w];
    for (let c = w.get_first_child(); c; c = c.get_next_sibling())
        all.push(...descendants(c));
    return all;
};
let passed = 0;
const assert = (value, label) => {
    if (!value)
        throw new Error(`FAIL ${label}`);
    passed++;
    print(`PASS ${label}`);
};
const delay = ms => new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
    resolve();
    return GLib.SOURCE_REMOVE;
}));
const lastToast = () => toasts[toasts.length - 1] ?? '';
const button = label => descendants(page).find(w => w instanceof Gtk.Button && w.label === label);
const trashButtons = () => descendants(page).filter(w => w instanceof Gtk.Button && w.icon_name === 'user-trash-symbolic');
const rowTitles = () => descendants(page).filter(w => w instanceof Adw.ActionRow).map(r => r.title);
const chooser = () => Gtk.Window.list_toplevels()
    .find(w => w instanceof Gtk.FileChooserDialog && w.get_mapped());
const dumpToplevels = () => Gtk.Window.list_toplevels()
    .map(w => `${w.constructor.name}:${w.title}:mapped=${w.get_mapped()}:visible=${w.visible}`).join(' | ');
const effectiveLook = () => resolveTokens({
    presetId: settings.get_string('active-preset'),
    userPresetsJson: settings.get_string('user-presets'),
    overridesJson: settings.get_string('token-overrides'),
}).tokens;

async function openChooser(label) {
    button(label).emit('clicked');
    for (let i = 0; i < 60 && !chooser(); i++)
        await delay(100);
    const c = chooser();
    if (!c)
        print(`DEBUG toplevels: ${dumpToplevels()}`);
    assert(Boolean(c), `${label} opens the GTK file chooser`);
    await delay(300);
    return c;
}

// Press one of the chooser's own buttons, like a user would.
function press(c, pattern) {
    const b = descendants(c).find(w => w instanceof Gtk.Button && pattern.test(w.label ?? '') && w.get_mapped());
    assert(Boolean(b), `chooser has a visible ${b?.label ?? String(pattern)} button`);
    b.activate();
}

// Point the chooser at a file in the isolated test folder. Refuse to accept anything
// else: the nested shell isolates XDG dirs, not $HOME, so a wrong folder is a real one.
async function selectInTestDir(c, name) {
    c.set_file(fileIn(name));
    await delay(500);
    const chosen = c.get_file()?.get_path();
    if (chosen !== fileIn(name).get_path()) {
        press(c, /^_?Cancel$/);
        throw new Error(`FAIL chooser selected ${chosen}, not the isolated test file; cancelled`);
    }
    passed++;
    print(`PASS chooser points at the isolated test file (${name})`);
}

async function exportTo(name) {
    const c = await openChooser('Export active preset…');
    await selectInTestDir(c, name);
    press(c, /^_?Save$/);
    for (let i = 0; i < 30 && !fileIn(name).query_exists(null); i++)
        await delay(100);
    await delay(300);
}

async function importFrom(name) {
    const c = await openChooser('Import…');
    await selectInTestDir(c, name);
    const before = toasts.length;
    press(c, /^_?Open$/);
    for (let i = 0; i < 30 && toasts.length === before; i++)
        await delay(100);
    await delay(300);
}

async function cancelChooser(label) {
    const c = await openChooser(label);
    press(c, /^_?Cancel$/);
    await delay(500);
    assert(!chooser(), `${label} chooser closed by Cancel`);
}

const loop = new GLib.MainLoop(null, false);
let failed = false;
(async () => {
    try {
        await delay(300);
        // 1. Built-ins are not deletable.
        assert(trashButtons().length === 0, 'no delete button for built-in presets');
        assert(!rowTitles().includes('Glass Dark') && !rowTitles().includes('Subtle'),
            'built-ins are not listed as deletable user presets');
        let threw = false;
        try {
            removeUserPreset('{}', 'glass-dark');
        } catch {
            threw = true;
        }
        assert(threw, 'removeUserPreset refuses a built-in id');

        // 2. Save a look (preset + slider overrides).
        settings.set_string('active-preset', 'subtle');
        settings.set_string('token-overrides', JSON.stringify({tokenSchema: 1, tokens: {radiusDock: 26, shadowAlpha: 0.5}}));
        const look = JSON.stringify(effectiveLook());
        const entry = descendants(page).find(w => w instanceof Adw.EntryRow);
        entry.text = 'Round Trip';
        entry.emit('apply');
        await delay(200);
        assert(settings.get_string('active-preset') === 'round-trip', 'save activates the new preset');
        assert(JSON.stringify(effectiveLook()) === look, 'saved preset reproduces the look');
        assert(rowTitles().includes('Round Trip') && trashButtons().length === 1, 'saved preset listed with delete button');

        // 3. Export through the real file chooser.
        await exportTo('round-trip.json');
        assert(fileIn('round-trip.json').query_exists(null), 'export writes the chosen file');
        const [, bytes] = fileIn('round-trip.json').load_contents(null);
        const data = JSON.parse(new TextDecoder().decode(bytes));
        assert(data.format === 'ubuntu-glass-preset' && data.name === 'Round Trip' && data.tokens.radiusDock === 26,
            'exported file has format, name and tokens');
        assert(lastToast() === 'Exported', 'export shows "Exported" toast');

        // 4. Delete with confirmation (cancel first, then confirm).
        trashButtons()[0].emit('clicked');
        await delay(200);
        let dialog = window.get_visible_dialog();
        assert(dialog instanceof Adw.AlertDialog, 'delete asks for confirmation');
        dialog.emit('response', 'cancel');
        dialog.close();
        await delay(300);
        assert(settings.get_string('active-preset') === 'round-trip', 'cancelled delete keeps the preset');
        trashButtons()[0].emit('clicked');
        await delay(200);
        dialog = window.get_visible_dialog();
        dialog.emit('response', 'delete');
        dialog.close();
        await delay(300);
        assert(!JSON.parse(settings.get_string('user-presets'))['round-trip'], 'confirmed delete removes the preset');
        assert(settings.get_string('active-preset') === 'glass-dark', 'deleting the active preset falls back to Glass Dark');

        // 5. Import the exported file and compare the look.
        await importFrom('round-trip.json');
        assert(settings.get_string('active-preset') === 'round-trip', 'import activates the imported preset');
        assert(settings.get_string('token-overrides') === '{}', 'import clears slider overrides');
        assert(JSON.stringify(effectiveLook()) === look, 'imported look equals the saved look');
        assert(lastToast() === 'Imported Round Trip', 'import shows "Imported" toast without warnings');

        // 6. Invalid imports: error toast, no data loss.
        writeFile('invalid.json', '{ not json');
        writeFile('not-a-preset.json', JSON.stringify({hello: 'world'}));
        writeFile('unknown-token.json', JSON.stringify({format: 'ubuntu-glass-preset', tokenSchema: 1,
            name: 'Odd Tokens', tokens: {radiusDock: 99, fooBar: 1, colorAccent: 'blue', radiusPanel: 10}}));
        let before = snapshot();
        await importFrom('invalid.json');
        assert(lastToast() === 'Invalid JSON file.', 'invalid JSON shows an error toast');
        assert(snapshot() === before, 'invalid JSON changes no setting');
        await importFrom('not-a-preset.json');
        assert(lastToast() === 'This is not an Ubuntu Glass preset.', 'non-preset JSON shows an error toast');
        assert(snapshot() === before, 'non-preset JSON changes no setting');
        await importFrom('unknown-token.json');
        assert(/^Imported Odd Tokens \(3 settings adjusted or ignored\)$/.test(lastToast()),
            `unknown/bad tokens import with a warning toast (got "${lastToast()}")`);
        const odd = JSON.parse(settings.get_string('user-presets'))['odd-tokens'];
        const cleaned = odd?.tokens.radiusDock === 32 && odd.tokens.radiusPanel === 10 &&
            !('fooBar' in odd.tokens) && !('colorAccent' in odd.tokens);
        assert(cleaned, 'out-of-range value clamped, unknown and bad tokens dropped');
        assert(Boolean(JSON.parse(settings.get_string('user-presets'))['round-trip']), 'earlier preset kept (no data loss)');

        // 7. Cancelled dialogs change nothing.
        before = snapshot();
        const files = () => {
            const e = dir.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
            const names = [];
            let info;
            while ((info = e.next_file(null)))
                names.push(info.get_name());
            return names.sort().join(',');
        };
        const filesBefore = files();
        await cancelChooser('Export active preset…');
        assert(snapshot() === before && files() === filesBefore, 'cancelled export changes no setting and writes no file');
        await cancelChooser('Import…');
        assert(snapshot() === before, 'cancelled import changes no setting');
        print(`PRESETS IO PASS (${passed} checks)`);
    } catch (e) {
        printerr(`${e.message}\n${e.stack}`);
        failed = true;
    } finally {
        for (const fn of cleanups.splice(0).reverse())
            fn();
        for (const [k, v] of saved)
            settings.set_value(k, v);
        Gio.Settings.sync();
        for (const name of ['round-trip.json', 'invalid.json', 'not-a-preset.json', 'unknown-token.json']) {
            try {
                fileIn(name).delete(null);
            } catch {
                // already removed
            }
        }
        window.destroy();
        loop.quit();
    }
})();
loop.run();
if (failed)
    throw new Error('presets IO test failed');
