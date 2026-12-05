import {switcherCss} from '../extension/lib/switcher/css.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';
import {glassGradient} from '../extension/lib/theme/glass.js';
import {rgba} from '../extension/lib/theme/color.js';
import {equal, ok} from './assert.js';

const opts = tokens => ({overridesJson: JSON.stringify({tokenSchema: 1, tokens})});
const css = (o = {}) => switcherCss(resolveTokens(o).tokens);
const listRule = out => out.split('}')[0];
const shadowOf = out => /box-shadow: ([^;]+);/.exec(listRule(out))?.[1];

export const tests = {
    'popup rule uses the uiGroup root': () => {
        ok(css().startsWith('#uiGroup .switcher-list {'));
    },
    'default opacity is 30%': () => {
        equal(resolveTokens({}).tokens.switcherAlpha, 0.3);
    },
    'glass gradient comes from the switcher tokens': () => {
        const t = resolveTokens({}).tokens;
        const {top, bottom} = glassGradient(t, 'switcher');
        ok(listRule(css()).includes(`background-gradient-end: ${rgba(bottom.hex, bottom.alpha)};`), 'bottom');
        ok(listRule(css()).includes(`background-gradient-start: ${rgba(top.hex, top.alpha)};`), 'top');
        ok(bottom.alpha < glassGradient(t, 'panel').bottom.alpha, 'thinner than the top bar');
        ok(top.alpha > bottom.alpha, 'lit top');
    },
    'opacity slider changes the fill, not the rim': () => {
        const out = css(opts({switcherAlpha: 0.6}));
        ok(out !== css(), 'switcher changed');
        ok(listRule(out).includes('border: 1px solid rgba(255, 255, 255, 0.28);'), 'rim');
    },
    'outer shadow border wraps the rim': () => {
        equal(shadowOf(css()), '0 6px 24px 1px rgba(0, 0, 0, 0.5)');
    },
    'shadow follows its tokens and turns off at zero': () => {
        equal(shadowOf(css(opts({switcherShadowAlpha: 0.2, switcherShadowBlur: 10}))), '0 6px 10px 1px rgba(0, 0, 0, 0.2)');
        equal(shadowOf(css(opts({switcherShadowAlpha: 0}))), 'none');
    },
    'eco profile softens the shadow': () => {
        equal(shadowOf(css({profile: 'eco'})), '0 6px 8px 1px rgba(0, 0, 0, 0.3)');
    },
    'item tiles are clear; hover and selection are light washes': () => {
        const out = css();
        ok(out.includes('#uiGroup .switcher-list .item-box {\n  color: #eef0f4;\n  background-color: transparent;'));
        ok(/\.item-box:hover,\n[^{]*\.item-box:focus \{\n {2}background-color: rgba\(255, 255, 255, 0\.1\);/.test(out), 'hover');
        ok(/\.item-box:selected,[^{]*\{\n {2}background-color: rgba\(255, 255, 255, 0\.2\);/.test(out), 'selected');
    },
    'corner roundness token and inner radius': () => {
        const out = css(opts({radiusSwitcher: 16}));
        ok(listRule(out).includes('border-radius: 16px;'));
        ok(out.includes('.item-box {\n  color: #eef0f4;\n  background-color: transparent;\n  border-radius: 4px;'), 'inner = 16 - 12');
    },
    'separator follows the preset border alpha': () => {
        ok(css({presetId: 'subtle'}).includes('.separator {\n  background-color: rgba(255, 255, 255, 0.06);'));
    },
};
