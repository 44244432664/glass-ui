import {resolveTokens, deriveDurations, textBackground} from '../extension/lib/theme/resolve.js';
import {DURATION_RANGES, TOKEN_SPEC} from '../extension/lib/theme/tokens.js';
import {contrastRatio, relativeLuminance} from '../extension/lib/theme/color.js';
import {deepEqual, equal, ok, throws} from './assert.js';

const overrides = tokens => JSON.stringify({tokenSchema: 1, tokens});
const has = (warnings, text) => warnings.some(w => w.includes(text));
// Contrast of panel text on capsule glass + pill over a backdrop.
const textOnPill = (t, backdrop) => contrastRatio(t.colorText, textBackground(t, backdrop));

export const tests = {
    'defaults: no warnings, near-clear glass 0.42, lifted pill raised to 0.63': () => {
        const {tokens, warnings} = resolveTokens();
        deepEqual(warnings, []);
        equal(tokens.surfaceAlpha, 0.42);
        equal(tokens.panelPillLift, 0.14);
        equal(tokens.panelPillAlpha, 0.63);
    },
    'pill is brighter than before over a dark wallpaper': () => {
        const {tokens} = resolveTokens();
        // Phase-1 pill: plain colorSurface at 0.39 over a 0.42 capsule, i.e. #111215 on black.
        ok(relativeLuminance(textBackground(tokens, '#000000')) > relativeLuminance('#111215'));
    },
    'default panel text meets AA over white and black': () => {
        const {tokens} = resolveTokens();
        ok(textOnPill(tokens, '#ffffff') >= 4.5, 'over white');
        ok(textOnPill(tokens, '#000000') >= 4.5, 'over black');
    },
    'glass is never raised; the pill is, silently': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({surfaceAlpha: 0.35})});
        equal(tokens.surfaceAlpha, 0.35);
        equal(tokens.panelPillAlpha, 0.66);
        deepEqual(warnings, []);
        ok(textOnPill(tokens, '#ffffff') >= 4.5);
    },
    'dark, unlifted, opaque enough glass needs no pill': () => {
        const {tokens} = resolveTokens({overridesJson: overrides({surfaceAlpha: 0.88, glassLift: 0, glassSheen: 0})});
        equal(tokens.panelPillAlpha, 0);
    },
    'a higher pill minimum is kept': () => {
        const {tokens} = resolveTokens({overridesJson: overrides({panelPillAlpha: 0.8})});
        equal(tokens.panelPillAlpha, 0.8);
    },
    'a pill too bright for AA is dimmed, silently': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({panelPillLift: 0.5})});
        ok(tokens.panelPillLift < 0.5, 'lift lowered');
        equal(tokens.panelPillAlpha, 1);
        deepEqual(warnings, []);
        ok(textOnPill(tokens, '#ffffff') >= 4.5);
    },
    'very bright glass still keeps text readable': () => {
        const {tokens} = resolveTokens({overridesJson: overrides({glassLift: 0.5, glassSheen: 0.4})});
        ok(textOnPill(tokens, '#ffffff') >= 4.5, 'over white');
        ok(textOnPill(tokens, '#000000') >= 4.5, 'over black');
    },
    'override applies': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({radiusDock: 10})});
        equal(tokens.radiusDock, 10);
        deepEqual(warnings, []);
    },
    'override out of range is clamped with a warning': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({radiusDock: 99})});
        equal(tokens.radiusDock, TOKEN_SPEC.radiusDock.max);
        equal(tokens.radiusDock, 32);
        ok(has(warnings, 'clamped'));
    },
    'unknown token is ignored with a warning': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({fooBar: 1})});
        equal(tokens.fooBar, undefined);
        ok(has(warnings, 'unknown token fooBar'));
    },
    'bad colour value is ignored with a warning': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({colorAccent: 'blue'})});
        equal(tokens.colorAccent, TOKEN_SPEC.colorAccent.default);
        ok(has(warnings, 'bad value for colorAccent'));
    },
    'invalid JSON falls back to defaults': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: '{nope'});
        ok(has(warnings, 'invalid JSON'));
        equal(tokens.radiusDock, TOKEN_SPEC.radiusDock.default);
    },
    'non-object JSON is ignored': () => {
        const {warnings} = resolveTokens({overridesJson: '[1,2]'});
        ok(has(warnings, 'not a JSON object'));
    },
    'unknown preset falls back to Glass Dark': () => {
        const {tokens, warnings} = resolveTokens({presetId: 'missing'});
        ok(has(warnings, 'preset missing not found'));
        equal(tokens.surfaceAlpha, 0.42);
    },
    'built-in Subtle preset applies': () => {
        const {tokens} = resolveTokens({presetId: 'subtle'});
        equal(tokens.radiusDock, 14);
        equal(tokens.surfaceAlpha, 0.88);
    },
    'user preset is used when active': () => {
        const userPresetsJson = JSON.stringify({mine: {name: 'Mine', tokenSchema: 1, tokens: {radiusPanel: 6}}});
        const {tokens, warnings} = resolveTokens({presetId: 'mine', userPresetsJson});
        equal(tokens.radiusPanel, 6);
        deepEqual(warnings, []);
    },
    'eco lowers shadowAlpha to 0.2': () => {
        const {tokens} = resolveTokens({profile: 'eco'});
        equal(tokens.shadowAlpha, 0.2);
        equal(tokens.motionLength, 0);
    },
    'unknown profile warns and uses balanced': () => {
        const {tokens, warnings} = resolveTokens({profile: 'ultra'});
        ok(has(warnings, 'unknown profile'));
        equal(tokens.shadowAlpha, TOKEN_SPEC.shadowAlpha.default);
    },
    'override beats profile': () => {
        const {tokens} = resolveTokens({profile: 'eco', overridesJson: overrides({shadowAlpha: 0.5})});
        equal(tokens.shadowAlpha, 0.5);
    },
    'reduced motion zeroes all durations': () => {
        const {tokens} = resolveTokens({reducedMotion: true});
        equal(tokens.durationHover, 0);
        equal(tokens.durationPopup, 0);
        equal(tokens.durationWindow, 0);
        equal(tokens.durationWorkspace, 0);
    },
    'motionLength 0 gives range minimums': () => {
        const d = deriveDurations(0, false);
        equal(d.durationHover, DURATION_RANGES.hover[0]);
        equal(d.durationPopup, DURATION_RANGES.popup[0]);
        equal(d.durationWindow, DURATION_RANGES.window[0]);
        equal(d.durationWorkspace, DURATION_RANGES.workspace[0]);
    },
    'motionLength 1 gives range maximums': () => {
        const d = deriveDurations(1, false);
        equal(d.durationHover, DURATION_RANGES.hover[1]);
        equal(d.durationWorkspace, DURATION_RANGES.workspace[1]);
    },
    'default durations stay inside ranges': () => {
        const {tokens} = resolveTokens();
        for (const [name, [min, max]] of Object.entries(DURATION_RANGES)) {
            const v = tokens[`duration${name[0].toUpperCase()}${name.slice(1)}`];
            ok(v >= min && v <= max, `${name} ${v}`);
        }
    },
    'unreachable text contrast warns with an opaque pill': () => {
        const {tokens, warnings} = resolveTokens({overridesJson: overrides({colorText: '#777777'})});
        ok(has(warnings, 'contrast'));
        equal(tokens.panelPillAlpha, 1);
        equal(tokens.surfaceAlpha, 0.42);
    },
    'lighter surface colour gets a stronger pill, glass unchanged': () => {
        const {tokens} = resolveTokens({overridesJson: overrides({surfaceAlpha: 0.5, colorSurface: '#606060'})});
        equal(tokens.surfaceAlpha, 0.5);
        ok(tokens.panelPillAlpha > 0.39);
    },
    'newer token schema warns': () => {
        const {warnings} = resolveTokens({overridesJson: JSON.stringify({tokenSchema: 99, tokens: {}})});
        ok(has(warnings, 'newer schema'));
    },
    'returned tokens are frozen': () => {
        const {tokens} = resolveTokens();
        ok(Object.isFrozen(tokens));
        throws(() => {
            'use strict';
            tokens.radiusDock = 1;
        });
    },
};
