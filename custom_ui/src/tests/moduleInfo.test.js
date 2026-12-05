import GLib from 'gi://GLib';
import {MODULE_INFO} from '../extension/lib/core/moduleInfo.js';
import {equal, ok} from './assert.js';

function readSchema() {
    const here = GLib.path_get_dirname(GLib.filename_from_uri(import.meta.url)[0]);
    const path = GLib.build_filenamev([here, '..', 'extension', 'schemas',
        'org.gnome.shell.extensions.ubuntu-glass.gschema.xml']);
    const [, bytes] = GLib.file_get_contents(path);
    return new TextDecoder().decode(bytes);
}

export const tests = {
    'every module settingsKey exists in the schema': () => {
        const xml = readSchema();
        for (const info of MODULE_INFO)
            ok(xml.includes(`<key name="${info.settingsKey}"`), `missing schema key ${info.settingsKey}`);
    },
    'module ids are unique': () => {
        const ids = MODULE_INFO.map(i => i.id);
        equal(new Set(ids).size, ids.length);
    },
    'module settings keys are unique': () => {
        const keys = MODULE_INFO.map(i => i.settingsKey);
        equal(new Set(keys).size, keys.length);
    },
};
