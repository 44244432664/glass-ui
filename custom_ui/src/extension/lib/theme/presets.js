import {TOKEN_SCHEMA} from './tokens.js';

export const DEFAULT_PRESET_ID = 'glass-dark';

// A preset is the *look*: {name, tokenSchema, tokens}. Missing tokens use defaults.
export const BUILTIN_PRESETS = {
    'glass-dark': {name: 'Glass Dark', tokenSchema: TOKEN_SCHEMA, tokens: {}},
    'subtle': {
        name: 'Subtle',
        tokenSchema: TOKEN_SCHEMA,
        tokens: {
            surfaceAlpha: 0.88, borderAlpha: 0.06, hoverAlpha: 0.08, radiusPanel: 12, radiusDock: 14, shadowAlpha: 0.2,
            panelAlpha: 0.88, dockAlpha: 0.88, panelPillHoverAlpha: 0.08, dockHoverAlpha: 0.08,
        },
    },
};

export function findPreset(id, userPresets, warnings) {
    if (Object.hasOwn(BUILTIN_PRESETS, id))
        return BUILTIN_PRESETS[id];
    const p = userPresets && Object.hasOwn(userPresets, id) ? userPresets[id] : null;
    if (p && typeof p === 'object' && p.tokens && typeof p.tokens === 'object') {
        const tokenSchema = Number.isInteger(p.tokenSchema) ? p.tokenSchema : TOKEN_SCHEMA;
        return {name: String(p.name ?? id), tokenSchema, tokens: p.tokens};
    }
    warnings.push(`preset ${id} not found; using ${DEFAULT_PRESET_ID}`);
    return BUILTIN_PRESETS[DEFAULT_PRESET_ID];
}

// [{id, name, builtin}] with built-ins first, then user presets sorted by name.
export function listPresets(userPresets) {
    const builtin = Object.entries(BUILTIN_PRESETS).map(([id, p]) => ({id, name: p.name, builtin: true}));
    const user = Object.entries(userPresets ?? {})
        .filter(([id]) => !Object.hasOwn(BUILTIN_PRESETS, id))
        .map(([id, p]) => ({id, name: String(p?.name ?? id), builtin: false}))
        .sort((a, b) => a.name.localeCompare(b.name));
    return [...builtin, ...user];
}
