import {rule, px, ms} from '../style/css.js';
import {glassSurface} from '../style/glassCss.js';
import {rgba, stackOver} from '../theme/color.js';
import {pillColor, pillBevel} from '../theme/glass.js';
import {ROOT, PANEL} from '../compat/selectors.js';
import {PANEL_BG_CLASS} from './constants.js';
import {panelMenuCss} from './menuCss.js';

export function panelCss(t) {
    const button = `${PANEL.panel} ${PANEL.button}`;
    const insetY = px(t.panelGap + t.panelPillInset);
    const insetX = px(t.panelPillInset);
    // The pill is an inset box-shadow (glass.js pillBevel): St draws one box-shadow per
    // node, so hover/active use the highlight pre-blended over the resting pill colour.
    const bevel = pillBevel(t.panelBarHeight - 2 * t.panelPillInset);
    const pill = alpha => {
        const {hex, alpha: a} = stackOver(t.colorHighlight, alpha, pillColor(t), t.panelPillAlpha);
        return a > 0
            ? `inset 0 ${px(bevel.offsetY)} ${px(bevel.blur)} ${px(bevel.spread)} ${rgba(hex, a)}`
            : 'none';
    };
    return [
        // The real panel: transparent, taller by 2 × panelGap (user-approved, ≤ 8 px).
        rule(PANEL.panel, {
            'background-color': 'transparent',
            'height': px(t.panelBarHeight + 2 * t.panelGap),
        }),
        // The capsule drawn behind it: lit glass with a drop shadow.
        rule(`${ROOT} .${PANEL_BG_CLASS}`, {
            ...glassSurface(t, 'panel'),
            'border-radius': px(t.radiusPanel),
            'box-shadow': `0 ${px(t.panelShadowOffsetY)} ${px(t.panelShadowBlur)} ${rgba(t.colorShadow, t.panelShadowAlpha)}`,
        }),
        rule(button, {
            'color': t.colorText,
            'border-radius': px(t.radiusPill),
            'border-top': `${insetY} solid transparent`,
            'border-bottom': `${insetY} solid transparent`,
            'border-left': `${insetX} solid transparent`,
            'border-right': `${insetX} solid transparent`,
            'transition-duration': ms(t.durationHover),
            'box-shadow': pill(0),
        }),
        rule([`${button}:hover`, `${button}:focus`], {
            'box-shadow': pill(t.panelPillHoverAlpha),
        }),
        rule([`${button}:active`, `${button}:checked`], {
            'box-shadow': pill(t.panelPillActiveAlpha),
        }),
        ...panelMenuCss(t),
    ].join('\n');
}
