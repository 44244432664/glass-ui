import {TOKEN_SCHEMA, TOKEN_SPEC} from '../theme/tokens.js';
import {parseJsonObject} from '../theme/resolve.js';
import {migrateTokens} from '../theme/migrate.js';

// Overrides as current-schema tokens. Older saved overrides are migrated first, so a
// write never re-stamps old key names with the new schema number.
export function readOverrides(settings) {
    const parsed = parseJsonObject(settings.get_string('token-overrides'), 'token-overrides', []);
    const schema = Number.isInteger(parsed.tokenSchema) ? parsed.tokenSchema : TOKEN_SCHEMA;
    return migrateTokens(parsed.tokens ?? {}, schema, []);
}

function writeAll(settings, tokens) {
    settings.set_string('token-overrides', JSON.stringify({tokenSchema: TOKEN_SCHEMA, tokens}));
}

export function writeOverride(settings, key, value) {
    const tokens = readOverrides(settings);
    if (value === undefined)
        delete tokens[key];
    else
        tokens[key] = value;
    writeAll(settings, tokens);
}

/** Drop the overrides of every slider in one section. Other overrides are kept. */
export function resetSection(settings, section) {
    const tokens = readOverrides(settings);
    for (const [key, spec] of Object.entries(TOKEN_SPEC)) {
        if (spec.tweak?.section === section)
            delete tokens[key];
    }
    writeAll(settings, tokens);
}

export function resetOverrides(settings) {
    settings.set_string('token-overrides', '{}');
}
