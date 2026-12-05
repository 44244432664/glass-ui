import {panelCss} from '../extension/lib/panel/css.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';
import {ok} from './assert.js';

const css = (tokens = {}) => panelCss(resolveTokens({
    overridesJson: JSON.stringify({tokenSchema: 1, tokens}),
}).tokens);

export const tests = {
    'button pills inset inside the capsule': () => {
        const out = css();
        ok(out.includes('border-top: 7px solid transparent;'));
        ok(out.includes('border-left: 3px solid transparent;'));
        ok(out.includes('border-radius: 16px;'), 'pill fully round');
    },
    'capsule is lit glass with a drop shadow': () => {
        const capsule = css().split('}').find(r => r.includes('.ubuntu-glass-panel-bg {'));
        ok(capsule.includes('background-gradient-start: rgba(147, 148, 151, 0.606);'), 'lit top');
        ok(capsule.includes('background-gradient-end: rgba(105, 107, 111, 0.524);'), 'bottom');
        ok(capsule.includes('border: 1px solid rgba(255, 255, 255, 0.28);'), 'rim');
        ok(capsule.includes('box-shadow: 0 6px 18px rgba(0, 0, 0, 0.5);'), 'shadow');
    },
    'resting pill is a lifted, bevelled inset fill': () => {
        // 26 px pill: hole 4 px tall, 9 px above centre, so the text area stays fully covered.
        ok(css().includes('box-shadow: inset 0 -9px 4px 11px rgba(59, 61, 66, 0.63);'));
    },
    'hover and active blend the highlight over the pill': () => {
        const out = css();
        ok(out.includes('inset 0 -9px 4px 11px rgba(94, 96, 100, 0.674)'), 'hover');
        ok(out.includes('inset 0 -9px 4px 11px rgba(120, 121, 124, 0.711)'), 'active');
    },
    'no pill when dark, unlifted glass is opaque enough': () => {
        const out = css({surfaceAlpha: 0.88, glassLift: 0, glassSheen: 0});
        ok(out.includes('box-shadow: none;'), 'resting');
    },
    'button pills respect reduced motion': () => {
        ok(panelCss(resolveTokens({reducedMotion: true}).tokens)
            .includes('transition-duration: 0ms;'));
    },
    'panel grows by two gaps': () => {
        ok(css().includes('height: 40px;'));
    },
    'top-bar menus keep their plain glass (not the lifted bar glass)': () => {
        const out = css();
        const menu = out.split('}').map(r => r.trim()).find(r => r.startsWith('#uiGroup .panel-menu .popup-menu-content {'));
        ok(menu, 'menu rule present');
        ok(menu.includes('background-color: rgba(27, 29, 35, 0.42);'), 'same glass as capsule');
        ok(menu.includes('border-radius: 16px;'), 'same radius token');
    },
    'menu widgets get translucent fills for every state': () => {
        const out = css();
        const menu = '#uiGroup .panel-menu .popup-menu-content';
        ok(out.includes(`${menu} .calendar .calendar-day {`) || out.includes(`${menu} .calendar .calendar-day,`), 'calendar cells');
        ok(out.includes(`${menu} .quick-toggle:hover`), 'toggle hover restated');
        ok(out.includes(`${menu} .events-button:hover`), 'card hover restated');
        ok(!/rgba\(\d+, \d+, \d+, 1\)/.test(out.slice(out.indexOf(menu))), 'no opaque rgba fills in menu rules');
    },
    'accent states come after the tints that would hide them': () => {
        const out = css();
        const menu = '#uiGroup .panel-menu .popup-menu-content';
        const checked = out.indexOf(`${menu} .quick-toggle:checked`);
        const today = out.indexOf(`${menu} .calendar .calendar-day.calendar-today`);
        ok(checked > out.indexOf(`${menu} .quick-toggle:hover`), 'checked after hover');
        ok(today > out.indexOf(`${menu} .calendar .calendar-day:hover`), 'today after hover');
        ok(out.slice(today).includes('background-color: #8fb3ff;'), 'today uses the accent token');
    },
    'panel rule uses the uiGroup root': () => {
        ok(css().includes('#uiGroup #panel {'));
    },
    'capsule class and radius': () => {
        const out = css();
        ok(out.includes('.ubuntu-glass-panel-bg'));
        ok(out.includes('border-radius: 16px;'));
    },
    'zero gap keeps stock height': () => {
        ok(css({panelGap: 0}).includes('height: 32px;'));
    },
    'panel is transparent': () => {
        ok(css().includes('background-color: transparent;'));
    },
};
