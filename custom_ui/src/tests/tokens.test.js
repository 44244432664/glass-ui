import {TOKEN_SPEC, DURATION_RANGES, defaultTokens} from '../extension/lib/theme/tokens.js';
import {validateTokens} from '../extension/lib/theme/resolve.js';
import {deepEqual, equal, ok} from './assert.js';

export const tests = {
    'defaults validate without warnings': () => {
        const warnings = [];
        const out = validateTokens(defaultTokens(), warnings, 'defaults');
        deepEqual(warnings, []);
        deepEqual(out, defaultTokens());
    },
    'number defaults are inside min/max': () => {
        for (const [key, spec] of Object.entries(TOKEN_SPEC)) {
            if (spec.type !== 'number')
                continue;
            ok(spec.min <= spec.default && spec.default <= spec.max, `${key} default out of range`);
            if (spec.int)
                equal(Number.isInteger(spec.default), true, `${key} int default`);
        }
    },
    'enum defaults are allowed values': () => {
        for (const [key, spec] of Object.entries(TOKEN_SPEC)) {
            if (spec.type === 'enum')
                ok(spec.values.includes(spec.default), `${key} enum default`);
        }
    },
    'every tweak has a label and positive step': () => {
        let count = 0;
        for (const [key, spec] of Object.entries(TOKEN_SPEC)) {
            if (!spec.tweak)
                continue;
            count++;
            ok(typeof spec.tweak.label === 'string' && spec.tweak.label.length > 0, `${key} label`);
            ok(spec.tweak.step > 0, `${key} step`);
            equal(spec.type, 'number', `${key} tweak type`);
        }
        ok(count >= 4, 'at least four tweakable tokens');
    },
    'duration ranges match the proposal': () => {
        deepEqual(DURATION_RANGES, {
            hover: [100, 150],
            popup: [150, 220],
            window: [160, 240],
            workspace: [180, 280],
        });
    },
    'panel growth is at most 8 px': () => {
        ok(TOKEN_SPEC.panelGap.max * 2 <= 8);
    },
};
