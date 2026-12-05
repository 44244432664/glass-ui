import {TOKEN_SCHEMA} from './tokens.js';
import {migrateTokens} from './migrate.js';
import {parseJsonObject, validateTokens} from './resolve.js';
import {BUILTIN_PRESETS, findPreset} from './presets.js';

export const PRESET_FILE_FORMAT = 'ubuntu-glass-preset';
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

export function slugify(name) {
    return String(name).toLowerCase().replace(/[^a-z0-9]+/g, '-')
        .slice(0, 40).replace(/^-+|-+$/g, '') || 'preset';
}

export function uniqueId(base, takenIds) {
    const taken = new Set([...Object.keys(BUILTIN_PRESETS), ...takenIds]);
    let id = base;
    for (let n = 2; taken.has(id); n++)
        id = `${base}-${n}`;
    return id;
}

export function serializePreset({name, tokens}) {
    return JSON.stringify({format: PRESET_FILE_FORMAT, tokenSchema: TOKEN_SCHEMA, name, tokens}, null, 2);
}

export function parsePresetFile(text) {
    let data;
    try {
        data = JSON.parse(text);
    } catch {
        throw new Error('Invalid JSON file.');
    }
    if (!isObject(data) || data.format !== PRESET_FILE_FORMAT)
        throw new Error('This is not an Ubuntu Glass preset.');
    if (typeof data.name !== 'string' || !data.name.trim())
        throw new Error('Preset name is required.');
    if (!isObject(data.tokens))
        throw new Error('Preset tokens must be an object.');
    const warnings = [];
    const tokens = validateTokens(migrateTokens(data.tokens, data.tokenSchema, warnings), warnings, 'preset');
    return {preset: {name: data.name.trim(), tokenSchema: TOKEN_SCHEMA, tokens}, warnings};
}

export function presetFromCurrent(name, {presetId, userPresetsJson, overridesJson}) {
    if (typeof name !== 'string' || !name.trim())
        throw new Error('Preset name is required.');
    const warnings = [];
    const preset = findPreset(presetId, parseJsonObject(userPresetsJson, 'user-presets', warnings), warnings);
    const overrides = parseJsonObject(overridesJson, 'token-overrides', warnings);
    const tokens = {
        ...validateTokens(migrateTokens(preset.tokens, preset.tokenSchema, warnings), warnings, 'preset'),
        ...validateTokens(migrateTokens(overrides.tokens ?? {}, overrides.tokenSchema, warnings), warnings, 'overrides'),
    };
    return {name: name.trim(), tokenSchema: TOKEN_SCHEMA, tokens};
}

export function addUserPreset(userPresetsJson, preset) {
    const {preset: validated} = parsePresetFile(serializePreset(preset));
    const presets = parseJsonObject(userPresetsJson, 'user-presets', []);
    const id = uniqueId(slugify(validated.name), Object.keys(presets));
    return {json: JSON.stringify({...presets, [id]: validated}), id};
}

export function removeUserPreset(userPresetsJson, id) {
    if (Object.hasOwn(BUILTIN_PRESETS, id))
        throw new Error('Built-in presets cannot be deleted.');
    const presets = parseJsonObject(userPresetsJson, 'user-presets', []);
    delete presets[id];
    return JSON.stringify(presets);
}
