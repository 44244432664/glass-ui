import {popupMotion} from '../extension/lib/theme/popupMotion.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';
import {POPUP_CURVE_STYLES, TOKEN_SCHEMA} from '../extension/lib/theme/tokens.js';
import {deepEqual, equal, ok} from './assert.js';

const LIMIT = 150;
const motion = (opts = {}) => popupMotion(resolveTokens(opts).tokens, LIMIT);
const withTokens = tokens => ({overridesJson: JSON.stringify({tokenSchema: TOKEN_SCHEMA, tokens})});

export const tests = {
    'defaults: timings': () => {
        const m = motion();
        equal(m.enabled, true, 'enabled');
        equal(m.morph, false, 'morph');
        equal(m.openMs, 380, 'openMs (popupOpenMs, T-026)');
        equal(m.closeMs, 134, 'closeMs');
        equal(m.contentDelayMs, 194, 'contentDelayMs (drip 114 + 30 % of the 266 ms expand)');
        equal(m.contentMs, 186, 'contentMs');
        equal(m.staggerMs, 12, 'staggerMs');
        equal(m.maxStaggered, 6, 'maxStaggered');
    },
    'defaults: Water drop style (EASE_OUT_BACK, no bézier)': () => {
        const m = motion();
        equal(m.style, 'drop', 'style');
        equal(m.openCurve, null, 'openCurve');
        equal(m.openMode, 'EASE_OUT_BACK', 'openMode');
    },
    'popupCurve 0: Springy (EASE_OUT_BACK, no bézier, no drop)': () => {
        const m = motion(withTokens({popupCurve: 0}));
        equal(m.style, 'springy', 'style');
        equal(m.openCurve, null, 'openCurve');
        equal(m.openMode, 'EASE_OUT_BACK', 'openMode');
        equal(m.contentDelayMs, 114, 'contentDelayMs (30 % of 380)');
    },
    'popupCurve 1: soft bézier overshoot': () => {
        const m = motion(withTokens({popupCurve: 1}));
        deepEqual(m.openCurve, [0.38, 1.21, 0.22, 1]);
        equal(m.openMode, 'EASE_OUT_BACK', 'openMode');
    },
    'popupCurve 2: settle without overshoot': () => {
        const m = motion(withTokens({popupCurve: 2}));
        deepEqual(m.openCurve, [0.16, 1, 0.3, 1]);
        equal(m.openMode, 'EASE_OUT_CUBIC', 'openMode');
    },
    'four curve styles, each titled; the old three keep their index': () => {
        equal(POPUP_CURVE_STYLES.length, 4, 'count');
        deepEqual(POPUP_CURVE_STYLES.map(s => s.id), ['springy', 'soft', 'settle', 'drop']);
        for (const style of POPUP_CURVE_STYLES)
            ok(typeof style.title === 'string' && style.title.length > 0, `${style.id} title`);
    },
    'defaults: open and close scales': () => {
        const m = motion();
        deepEqual(m.openFrom, {scaleX: 0.94, scaleY: 0.79});
        deepEqual(m.closeTo, {scaleX: 0.976, scaleY: 0.88});
    },
    'reduced motion disables everything': () => {
        const m = motion({reducedMotion: true});
        equal(m.enabled, false, 'enabled');
        equal(m.morph, false, 'morph');
    },
    'popupLiquid 0 disables': () => {
        equal(motion(withTokens({popupLiquid: 0})).enabled, false);
    },
    'profiles: eco off, high morphs, balanced does not': () => {
        equal(motion({profile: 'eco'}).enabled, false, 'eco enabled');
        equal(motion({profile: 'high'}).morph, true, 'high morph');
        equal(motion({profile: 'balanced'}).morph, false, 'balanced morph');
    },
    'popupMorph override on balanced': () => {
        equal(motion(withTokens({popupMorph: 1})).morph, true);
    },
    'longest motion: open is popupOpenMs, close capped at the limit': () => {
        const m = motion(withTokens({motionLength: 1}));
        equal(m.openMs, 380, 'openMs');
        equal(m.closeMs, 150, 'closeMs');
    },
    'drop: default phases': () => {
        deepEqual(motion().drop, {
            sizePx: 24, dripMs: 114, expandMs: 266, stretchY: 1.36, sagPx: 4, glassFadeMs: 53,
            popMs: 93, popScale: 1.6, minScale: 0.04, closeDropDelayMs: 67, closeDropMs: 67,
        });
    },
    'popupOpenMs slider bounds: 150 and 500': () => {
        equal(motion(withTokens({popupOpenMs: 150})).openMs, 150, 'min');
        equal(motion(withTokens({popupOpenMs: 500})).openMs, 500, 'max');
        equal(motion(withTokens({popupOpenMs: 900})).openMs, 500, 'clamped to max');
        equal(motion(withTokens({popupOpenMs: 10})).openMs, 150, 'clamped to min');
    },
    'drop is null for styles 0-2': () => {
        for (const popupCurve of [0, 1, 2])
            equal(motion(withTokens({popupCurve})).drop, null, `style ${popupCurve}`);
    },
    'drop shares add up, close within the limit for every style and open time': () => {
        for (const popupCurve of [0, 1, 2, 3]) {
            for (const popupOpenMs of [150, 250, 380, 500]) {
                for (const motionLength of [0, 0.4, 1]) {
                    const m = motion(withTokens({popupCurve, popupOpenMs, motionLength}));
                    const at = `style ${popupCurve}, ${popupOpenMs} ms, length ${motionLength}`;
                    ok(m.closeMs <= LIMIT, `closeMs ${m.closeMs} at ${at}`);
                    equal(m.contentDelayMs + m.contentMs, m.openMs, `content ends with the open at ${at}`);
                    if (!m.drop)
                        continue;
                    equal(m.drop.dripMs + m.drop.expandMs, m.openMs, `drip + expand at ${at}`);
                    equal(m.drop.closeDropDelayMs + m.drop.closeDropMs, m.closeMs, `close drop at ${at}`);
                    ok(m.contentDelayMs >= m.drop.dripMs, `content after the drip at ${at}`);
                }
            }
        }
    },
    'reduced motion and Eco: no drop motion at all': () => {
        equal(motion({reducedMotion: true}).openMs, 0, 'reduced motion openMs');
        equal(motion({reducedMotion: true}).enabled, false, 'reduced motion');
        equal(motion({profile: 'eco'}).enabled, false, 'eco');
    },
    'popupLiquid 1: strongest overshoot and squash': () => {
        const soft = motion(withTokens({popupLiquid: 1, popupCurve: 1}));
        equal(soft.openCurve[1], 1.35, 'y1');
        equal(soft.openFrom.scaleY, 0.65, 'soft scaleY');
        equal(motion(withTokens({popupLiquid: 1})).openFrom.scaleY, 0.65, 'default scaleY');
    },
    'scales stay in (0, 1] and close within the limit': () => {
        for (const popupLiquid of [0.05, 0.25, 0.5, 0.75, 1]) {
            const m = motion(withTokens({popupLiquid}));
            for (const v of [m.openFrom.scaleX, m.openFrom.scaleY])
                ok(v > 0 && v <= 1, `scale ${v} at ${popupLiquid}`);
            ok(m.closeMs <= LIMIT, `closeMs ${m.closeMs} at ${popupLiquid}`);
        }
    },
};
