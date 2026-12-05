import {BUILTIN_PRESETS, DEFAULT_PRESET_ID, findPreset, listPresets} from '../extension/lib/theme/presets.js';
import {deepEqual, equal, ok} from './assert.js';

export const tests = {
    'listPresets returns built-ins first': () => {
        const list = listPresets({});
        deepEqual(list.map(p => p.id), ['glass-dark', 'subtle']);
        ok(list.every(p => p.builtin));
    },
    'user presets follow, sorted by name': () => {
        const list = listPresets({b: {name: 'Zeta', tokens: {}}, a: {name: 'Alpha', tokens: {}}});
        deepEqual(list.map(p => p.id), ['glass-dark', 'subtle', 'a', 'b']);
        equal(list[2].builtin, false);
    },
    'user preset with a built-in id is not listed twice': () => {
        const list = listPresets({'glass-dark': {name: 'Fake', tokens: {}}});
        equal(list.filter(p => p.id === 'glass-dark').length, 1);
        equal(list.find(p => p.id === 'glass-dark').name, 'Glass Dark');
    },
    'findPreset falls back on a malformed user preset': () => {
        const warnings = [];
        const p = findPreset('bad', {bad: {name: 'Bad', tokens: 'oops'}}, warnings);
        equal(p, BUILTIN_PRESETS[DEFAULT_PRESET_ID]);
        equal(warnings.length, 1);
    },
    'findPreset returns a valid user preset': () => {
        const warnings = [];
        const p = findPreset('mine', {mine: {name: 'Mine', tokenSchema: 1, tokens: {radiusDock: 3}}}, warnings);
        equal(p.name, 'Mine');
        equal(p.tokens.radiusDock, 3);
        deepEqual(warnings, []);
    },
};
