import {TOKEN_SCHEMA, TOKEN_SPEC, DURATION_RANGES, defaultTokens} from './tokens.js';
import {PROFILES} from './profiles.js';
import {findPreset} from './presets.js';
import {migrateTokens} from './migrate.js';
import {parseHex, compositeOver, contrastRatio} from './color.js';
import {glassGradient, pillColor} from './glass.js';

const MIN_CONTRAST = 4.5; // WCAG AA body text

export function parseJsonObject(text, what, warnings) {
    let value;
    try {
        value = JSON.parse(text || '{}');
    } catch (e) {
        warnings.push(`${what}: invalid JSON (${e.message}); ignored`);
        return {};
    }
    if (value === null || typeof value !== 'object' || Array.isArray(value)) {
        warnings.push(`${what}: not a JSON object; ignored`);
        return {};
    }
    return value;
}

function validateValue(spec, value) {
    switch (spec.type) {
        case 'color':
            return typeof value === 'string' && parseHex(value) ? value.toLowerCase() : undefined;
        case 'number': {
            if (typeof value !== 'number' || !Number.isFinite(value))
                return undefined;
            const clamped = Math.min(spec.max, Math.max(spec.min, value));
            return spec.int ? Math.round(clamped) : clamped;
        }
        case 'enum':
            return spec.values.includes(value) ? value : undefined;
        default:
            return undefined;
    }
}

// Keeps only known keys with valid values (numbers are clamped). Pushes warnings.
export function validateTokens(partial, warnings, where) {
    const out = {};
    for (const [key, value] of Object.entries(partial ?? {})) {
        const spec = TOKEN_SPEC[key];
        if (!spec) {
            warnings.push(`${where}: unknown token ${key}; ignored`);
            continue;
        }
        const valid = validateValue(spec, value);
        if (valid === undefined) {
            warnings.push(`${where}: bad value for ${key}: ${JSON.stringify(value)}; ignored`);
            continue;
        }
        if (valid !== value && spec.type === 'number')
            warnings.push(`${where}: ${key} clamped ${value} -> ${valid}`);
        out[key] = valid;
    }
    return out;
}

// Colour behind top-bar text over a backdrop: backdrop, then the capsule glass (its
// lighter top end: the worst case for light text), then the pill.
export function textBackground(tokens, backdrop) {
    const {top} = glassGradient(tokens, 'panel');
    const capsule = compositeOver(top.hex, top.alpha, backdrop);
    return compositeOver(pillColor(tokens), tokens.panelPillAlpha, capsule);
}

function textContrastOk(tokens) {
    return ['#ffffff', '#000000'].every(backdrop =>
        contrastRatio(tokens.colorText, textBackground(tokens, backdrop)) >= MIN_CONTRAST);
}

const step = (value, delta) => Math.min(1, Math.max(0, Math.round((value + delta) * 100) / 100));

// Text sits on the capsule plus the button pill. Raises panelPillAlpha (never the glass)
// until that text meets AA over both white and black backdrops; if even an opaque pill
// is too light, dims panelPillLift. Both are derived, so this is silent; a warning means
// even an opaque, unlifted pill cannot reach 4.5:1.
function ensureContrast(tokens, warnings) {
    while (!textContrastOk(tokens) && tokens.panelPillAlpha < 1)
        tokens.panelPillAlpha = step(tokens.panelPillAlpha, 0.01);
    while (!textContrastOk(tokens) && tokens.panelPillLift > 0)
        tokens.panelPillLift = step(tokens.panelPillLift, -0.01);
    if (!textContrastOk(tokens))
        warnings.push('text contrast is below 4.5:1 even at full opacity; check colorText/colorSurface');
}

// durationHover, durationPopup, durationWindow, durationWorkspace (ms). 0 when reduced motion.
export function deriveDurations(motionLength, reducedMotion) {
    const out = {};
    for (const [name, [min, max]] of Object.entries(DURATION_RANGES)) {
        const key = `duration${name[0].toUpperCase()}${name.slice(1)}`;
        out[key] = reducedMotion ? 0 : Math.round(min + motionLength * (max - min));
    }
    return out;
}

export function resolveTokens({
    presetId = 'glass-dark',
    userPresetsJson = '{}',
    profile = 'balanced',
    overridesJson = '{}',
    reducedMotion = false,
} = {}) {
    const warnings = [];
    const userPresets = parseJsonObject(userPresetsJson, 'user-presets', warnings);
    const preset = findPreset(presetId, userPresets, warnings);
    const presetTokens = validateTokens(
        migrateTokens(preset.tokens, preset.tokenSchema, warnings), warnings, `preset ${presetId}`);

    let profileTokens = PROFILES[profile];
    if (!profileTokens) {
        warnings.push(`unknown profile ${profile}; using balanced`);
        profileTokens = PROFILES.balanced;
    }

    const overrides = parseJsonObject(overridesJson, 'token-overrides', warnings);
    const overrideSchema = Number.isInteger(overrides.tokenSchema) ? overrides.tokenSchema : TOKEN_SCHEMA;
    const overrideTokens = validateTokens(
        migrateTokens(overrides.tokens ?? {}, overrideSchema, warnings), warnings, 'token-overrides');

    const tokens = {...defaultTokens(), ...presetTokens, ...profileTokens, ...overrideTokens};
    ensureContrast(tokens, warnings);
    Object.assign(tokens, deriveDurations(tokens.motionLength, reducedMotion));
    return {tokens: Object.freeze(tokens), warnings};
}
