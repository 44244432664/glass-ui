// Per-surface glass (token schema 2): top bar, pill and dock are tuned separately.
import {panelCss} from '../extension/lib/panel/css.js';
import {dockCss} from '../extension/lib/dock/css.js';
import {resolveTokens, textBackground} from '../extension/lib/theme/resolve.js';
import {migrateTokens} from '../extension/lib/theme/migrate.js';
import {TOKEN_SPEC, TWEAK_SECTIONS} from '../extension/lib/theme/tokens.js';
import {contrastRatio, relativeLuminance} from '../extension/lib/theme/color.js';
import {glassGradient} from '../extension/lib/theme/glass.js';
import {deepEqual, equal, ok} from './assert.js';

const v2 = tokens => resolveTokens({overridesJson: JSON.stringify({tokenSchema: 2, tokens})});
const capsuleRule = out => out.split('}').find(r => r.includes('.ubuntu-glass-panel-bg {'));
const dockRule = out => out.split('}')[0];

export const tests = {
    'every tweak names a known section, and every section has sliders': () => {
        const used = new Set();
        for (const [key, spec] of Object.entries(TOKEN_SPEC)) {
            if (!spec.tweak)
                continue;
            ok(Object.hasOwn(TWEAK_SECTIONS, spec.tweak.section), `${key} section`);
            used.add(spec.tweak.section);
        }
        deepEqual([...used].sort(), Object.keys(TWEAK_SECTIONS).sort());
    },
    'each surface has opacity, darkness, brightness and shadow sliders': () => {
        const labels = section => Object.values(TOKEN_SPEC)
            .filter(s => s.tweak?.section === section).map(s => s.tweak.label);
        for (const section of ['panel', 'dock'])
            for (const label of ['Opacity', 'Darkness', 'Brightness', 'Glass shine', 'Edge highlight', 'Shadow strength', 'Corner roundness'])
                ok(labels(section).includes(label), `${section} ${label}`);
        for (const label of ['Opacity', 'Darkness', 'Brightness', 'Hover highlight', 'Corner roundness'])
            ok(labels('pill').includes(label), `pill ${label}`);
    },
    'top bar opacity does not change the dock': () => {
        const base = resolveTokens().tokens;
        const t = v2({panelAlpha: 0.9}).tokens;
        ok(capsuleRule(panelCss(t)) !== capsuleRule(panelCss(base)), 'bar changed');
        equal(dockRule(dockCss(t)), dockRule(dockCss(base)), 'dock unchanged');
    },
    'dock opacity does not change the top bar': () => {
        const base = resolveTokens().tokens;
        const t = v2({dockAlpha: 0.9, dockLift: 0}).tokens;
        ok(dockRule(dockCss(t)) !== dockRule(dockCss(base)), 'dock changed');
        equal(capsuleRule(panelCss(t)), capsuleRule(panelCss(base)), 'bar unchanged');
    },
    'darkness 1 gives black glass at the same opacity': () => {
        const {top, bottom} = glassGradient(v2({dockDarkness: 1}).tokens, 'dock');
        equal(top.hex, '#000000');
        equal(bottom.hex, '#000000');
        equal(bottom.alpha, glassGradient(resolveTokens().tokens, 'dock').bottom.alpha);
    },
    'darker pill keeps panel text readable over white and black': () => {
        const {tokens} = v2({panelPillDarkness: 0.6, panelAlpha: 0});
        for (const backdrop of ['#ffffff', '#000000'])
            ok(contrastRatio(tokens.colorText, textBackground(tokens, backdrop)) >= 4.5, backdrop);
        ok(relativeLuminance(textBackground(tokens, '#000000')) <
            relativeLuminance(textBackground(resolveTokens().tokens, '#000000')), 'darker');
    },
    'clear top bar is allowed; the pill keeps text readable': () => {
        const {tokens, warnings} = v2({panelAlpha: 0});
        equal(tokens.panelAlpha, 0);
        deepEqual(warnings, []);
        ok(contrastRatio(tokens.colorText, textBackground(tokens, '#ffffff')) >= 4.5);
    },
    'pill hover is separate from dock hover': () => {
        const t = v2({panelPillHoverAlpha: 0.4}).tokens;
        equal(dockCss(t), dockCss(resolveTokens().tokens));
        ok(panelCss(t) !== panelCss(resolveTokens().tokens));
    },
    'dock shadow slider drives the dock shade only': () => {
        const t = v2({dockShadowAlpha: 0}).tokens;
        ok(!dockCss(t).includes('inset 0px -6px'), 'dock shade off');
        ok(capsuleRule(panelCss(t)).includes('rgba(0, 0, 0, 0.5)'), 'bar shadow kept');
    },
    'schema 1 shared tokens are copied to both surfaces': () => {
        const out = migrateTokens({surfaceAlpha: 0.6, glassLift: 0.3, glassShadowAlpha: 0.2, hoverAlpha: 0.1, radiusPill: 999}, 1, []);
        equal(out.panelAlpha, 0.6);
        equal(out.dockAlpha, 0.6);
        equal(out.surfaceAlpha, 0.6, 'menus keep it');
        equal(out.panelLift, 0.3);
        equal(out.dockLift, 0.3);
        equal(out.panelShadowAlpha, 0.2);
        equal(out.dockShadowAlpha, 0.2);
        equal(out.panelPillHoverAlpha, 0.1);
        equal(out.dockHoverAlpha, 0.1);
        equal(out.radiusPill, 16);
        equal(out.glassLift, undefined);
    },
    'schema 1 migration never overwrites a surface value': () => {
        equal(migrateTokens({glassLift: 0.3, dockLift: 0.05}, 1, []).dockLift, 0.05);
    },
    'eco profile lowers both surface shadows': () => {
        const {tokens} = resolveTokens({profile: 'eco'});
        equal(tokens.panelShadowAlpha, 0.3);
        equal(tokens.dockShadowAlpha, 0.3);
    },
};
