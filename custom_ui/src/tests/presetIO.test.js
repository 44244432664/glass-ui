import {slugify, uniqueId, serializePreset, parsePresetFile, presetFromCurrent, addUserPreset, removeUserPreset} from '../extension/lib/theme/presetIO.js';
import {TOKEN_SCHEMA} from '../extension/lib/theme/tokens.js';
import {findPreset, listPresets} from '../extension/lib/theme/presets.js';
import {equal, deepEqual, ok, throws} from './assert.js';

const look = {name: 'My Look!', tokenSchema: TOKEN_SCHEMA, tokens: {radiusDock: 24}};
export const tests = {
    'slugs normalize names and limit length': () => {
        equal(slugify('My Look!'), 'my-look');
        equal(slugify('***'), 'preset');
        equal(slugify('a'.repeat(60)).length, 40);
    },
    'unique IDs reserve built-ins and collisions': () => {
        equal(uniqueId('glass-dark', ['glass-dark-2']), 'glass-dark-3');
    },
    'file round trip preserves look': () => {
        deepEqual(parsePresetFile(serializePreset(look)).preset, look);
    },
    'invalid files fail before writes': () => {
        for (const text of ['x', '{}', 'null', '[]', JSON.stringify({format: 'wrong'}),
            serializePreset({name: '', tokens: {}}), serializePreset({name: 'X', tokens: []}),
            serializePreset({name: 'X', tokens: null})])
            throws(() => parsePresetFile(text));
    },
    'unknown and invalid tokens dropped and numbers clamped': () => {
        const {preset, warnings} = parsePresetFile(serializePreset({name: 'X', tokens: {
            unknownKey: 1, radiusDock: 999, colorText: 'bad',
        }}));
        deepEqual(preset.tokens, {radiusDock: 32});
        equal(warnings.length, 3);
    },
    'current look merges overrides without profile costs': () => {
        const preset = presetFromCurrent('Saved', {presetId: 'subtle', userPresetsJson: '{}',
            overridesJson: '{"tokenSchema":1,"tokens":{"radiusDock":23}}'});
        equal(preset.tokens.radiusDock, 23);
        equal(preset.tokens.shadowAlpha, 0.2);
        ok(!Object.hasOwn(preset.tokens, 'motionLength'));
    },
    'add remove and malformed storage recovery': () => {
        const {json, id} = addUserPreset('bad', look);
        equal(id, 'my-look');
        equal(removeUserPreset(json, id), '{}');
        throws(() => removeUserPreset(json, 'glass-dark'));
        throws(() => presetFromCurrent(' ', {}));
    },
    'prototype names work as user preset IDs': () => {
        const {json, id} = addUserPreset('{}', {...look, name: 'constructor'});
        equal(id, 'constructor');
        deepEqual(findPreset(id, JSON.parse(json), []).tokens, look.tokens);
        ok(listPresets(JSON.parse(json)).some(p => p.id === id && !p.builtin));
        equal(removeUserPreset(json, id), '{}');
    },
};
