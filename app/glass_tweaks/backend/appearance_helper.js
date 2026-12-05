// Read-only bridge to the bundled extension's theme code, so the app never duplicates
// token ranges or the resolve rules. Prints one JSON object on stdout.
// Usage: gjs -m appearance_helper.js EXTENSION_DIR PRESET USER_PRESETS_JSON OVERRIDES_JSON PROFILE
import GLib from 'gi://GLib';

const [extensionDir, presetId, userPresetsJson, overridesJson, profile] = ARGV;
const load = path => import(GLib.filename_to_uri(`${extensionDir}/lib/theme/${path}`, null));

// POPUP_CURVE_STYLES is optional: an older extension copy lacks it, and the app then shows no picker.
const {TOKEN_SCHEMA, TOKEN_SPEC, TWEAK_SECTIONS, POPUP_CURVE_STYLES = []} = await load('tokens.js');
const {resolveTokens, parseJsonObject} = await load('resolve.js');
const {migrateTokens} = await load('migrate.js');

const {tokens, warnings} = resolveTokens({presetId, userPresetsJson, overridesJson, profile});
const stored = parseJsonObject(overridesJson, 'token-overrides', []);
const storedSchema = Number.isInteger(stored.tokenSchema) ? stored.tokenSchema : TOKEN_SCHEMA;

const sliders = Object.entries(TOKEN_SPEC)
    .filter(([, spec]) => spec.tweak)
    .map(([key, spec]) => ({
        key, label: spec.tweak.label, section: spec.tweak.section, step: spec.tweak.step,
        min: spec.min, max: spec.max, int: Boolean(spec.int), default: spec.default,
        value: tokens[key],
    }));

print(JSON.stringify({
    schema: TOKEN_SCHEMA,
    sections: Object.entries(TWEAK_SECTIONS).map(([id, s]) => ({id, ...s})),
    sliders,
    // Stored overrides migrated to the current schema: safe to edit and write back.
    overrides: migrateTokens(stored.tokens ?? {}, storedSchema, []),
    warnings,
    // Choices that are not sliders (Motion section): the open-curve picker and the morph switch.
    popupCurves: POPUP_CURVE_STYLES.map(({id, title}) => ({id, title})),
    values: {popupCurve: tokens.popupCurve ?? null, popupMorph: tokens.popupMorph ?? null},
    defaults: {
        popupCurve: TOKEN_SPEC.popupCurve?.default ?? null,
        popupMorph: TOKEN_SPEC.popupMorph?.default ?? null,
    },
}));
