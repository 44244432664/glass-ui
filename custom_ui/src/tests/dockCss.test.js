import {dockCss} from '../extension/lib/dock/css.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';
import {equal, ok} from './assert.js';

const css = (opts = {}) => dockCss(resolveTokens(opts).tokens);

export const tests = {
    'capsule rule uses the uiGroup root': () => {
        ok(css().includes('#uiGroup #dashtodockContainer #dash .dash-background {'));
    },
    'default radius and lit glass gradient': () => {
        const out = css();
        ok(out.includes('border-radius: 20px;'));
        ok(out.includes('background-gradient-direction: vertical;'));
        ok(out.includes('background-gradient-start: rgba(147, 148, 151, 0.606);'), 'top');
        ok(out.includes('background-gradient-end: rgba(105, 107, 111, 0.524);'), 'bottom');
        ok(out.includes('border: 1px solid rgba(255, 255, 255, 0.28);'), 'rim');
    },
    'base capsule rule has no shadow; positions add it': () => {
        const capsule = css().split('}')[0];
        ok(capsule.includes('box-shadow: none;'));
    },
    'shadow is an inset shade on the edge facing the screen edge': () => {
        const out = css();
        const rule = pos => out.split('}').find(r => r.includes(`#dashtodockContainer.${pos} #dash .dash-background {`));
        ok(rule('bottom').includes('box-shadow: inset 0px -6px 8px -2px rgba(0, 0, 0, 0.35);'), 'bottom');
        ok(rule('top').includes('box-shadow: inset 0px 6px 8px -2px'), 'top');
        ok(rule('left').includes('box-shadow: inset 6px 0px 8px -2px'), 'left');
        ok(rule('right').includes('box-shadow: inset -6px 0px 8px -2px'), 'right');
    },
    'no outer dock shadow at any gap (Ubuntu Dock clips it)': () => {
        for (const gap of [0, 4, 8, 12]) {
            const out = css({overridesJson: JSON.stringify({tokenSchema: 1, tokens: {dockGap: gap}})});
            const shadows = out.split('}').filter(r => r.includes('.dash-background {'))
                .map(r => /box-shadow: ([^;]+);/.exec(r)?.[1]).filter(Boolean);
            ok(shadows.every(v => v === 'none' || v.startsWith('inset ')), `gap ${gap}`);
        }
    },
    'shade follows the shadow strength token and turns off at zero': () => {
        const off = css({overridesJson: JSON.stringify({tokenSchema: 1, tokens: {glassShadowAlpha: 0}})});
        ok(!off.includes('inset 0px -6px'), 'off');
    },
    'border is one shorthand for all sides': () => {
        const out = css();
        ok(out.includes('border: 1px solid'));
        ok(!out.includes('border-left'));
    },
    'running dot uses GNOME 46 class': () => {
        ok(css().includes('.app-grid-running-dot'));
    },
    'four edge-gap rules': () => {
        equal((css().match(/margin-(bottom|top|left|right):/g) ?? []).length, 4);
    },
    'no pre-GNOME-46 selectors': () => {
        ok(!css().includes('app-well-app'));
    },
    'reduced motion gives 0ms transitions': () => {
        ok(css({reducedMotion: true}).includes('transition-duration: 0ms;'));
    },
    'subtle preset changes the radius': () => {
        ok(css({presetId: 'subtle'}).includes('border-radius: 14px;'));
    },
};
