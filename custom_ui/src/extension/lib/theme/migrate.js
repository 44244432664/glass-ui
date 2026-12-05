import {TOKEN_SCHEMA} from './tokens.js';

// fromVersion -> (tokens) => tokens valid for fromVersion + 1.
// To rename a token: bump TOKEN_SCHEMA and add MIGRATIONS.set(oldVersion, fn).
const MIGRATIONS = new Map();

// 1 -> 2: the bar and dock stop sharing glass tokens. Each shared value is copied to both
// surfaces (unless a surface value is already there), so an old look stays the same.
// surfaceAlpha, hoverAlpha and activeAlpha stay too: menus still use them.
const SPLIT_V1 = {
    surfaceAlpha: ['panelAlpha', 'dockAlpha'],
    glassLift: ['panelLift', 'dockLift'],
    glassSheen: ['panelSheen', 'dockSheen'],
    glassRimAlpha: ['panelRimAlpha', 'dockRimAlpha'],
    glassShadowAlpha: ['panelShadowAlpha', 'dockShadowAlpha'],
    glassShadowBlur: ['panelShadowBlur'],
    glassShadowOffsetY: ['panelShadowOffsetY'],
    hoverAlpha: ['panelPillHoverAlpha', 'dockHoverAlpha'],
    activeAlpha: ['panelPillActiveAlpha', 'dockActiveAlpha'],
};
const DROPPED_V1 = ['glassLift', 'glassSheen', 'glassRimAlpha', 'glassShadowAlpha', 'glassShadowBlur', 'glassShadowOffsetY'];

MIGRATIONS.set(1, tokens => {
    const out = {...tokens};
    for (const [old, targets] of Object.entries(SPLIT_V1)) {
        if (!Object.hasOwn(tokens, old))
            continue;
        for (const key of targets) {
            if (!Object.hasOwn(out, key))
                out[key] = tokens[old];
        }
    }
    for (const key of DROPPED_V1)
        delete out[key];
    // Schema 1 meant "fully round" with 999; schema 2 caps at 16, which is the same look.
    if (typeof out.radiusPill === 'number' && out.radiusPill > 16)
        out.radiusPill = 16;
    return out;
});

export function migrateTokens(tokens, fromSchema, warnings) {
    let out = {...tokens};
    let version = Number.isInteger(fromSchema) ? fromSchema : TOKEN_SCHEMA;
    if (version > TOKEN_SCHEMA) {
        warnings.push(`tokens come from newer schema ${version}; unknown keys will be ignored`);
        return out;
    }
    while (version < TOKEN_SCHEMA) {
        const step = MIGRATIONS.get(version);
        if (step)
            out = step(out);
        version++;
    }
    return out;
}
