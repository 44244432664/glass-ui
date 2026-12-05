import {rule, px, ms} from '../style/css.js';
import {glassSurface} from '../style/glassCss.js';
import {rgba} from '../theme/color.js';
import {SWITCHER} from '../compat/selectors.js';

// Text sits on 30% glass, often over a bright window: a soft dark halo keeps app names
// readable. St inherits text-shadow, so setting it on the list covers every label.
const TEXT_SHADOW_ALPHA = 0.6;

/**
 * CSS fragment for the Alt+Tab / Super+Tab switcher. t = resolved tokens.
 * Same lit glass as the top bar and dock; the shadow is a normal outer shadow (spread 1px,
 * so it wraps the rim on every side): nothing clips this popup, unlike the dock.
 */
export function switcherCss(t) {
    const item = `${SWITCHER.list} ${SWITCHER.item}`;
    const shadow = t.switcherShadowAlpha > 0
        ? `0 ${px(t.switcherShadowOffsetY)} ${px(t.switcherShadowBlur)} 1px ${rgba(t.colorShadow, t.switcherShadowAlpha)}`
        : 'none';
    const selected = [`${item}:selected`, `${item}:highlighted`, `${item}:checked`];
    return [
        rule(SWITCHER.list, {
            ...glassSurface(t, 'switcher'),
            'color': t.colorText,
            'border-radius': px(t.radiusSwitcher),
            'padding': px(t.spaceMd),
            'box-shadow': shadow,
            'text-shadow': `0 1px 2px ${rgba(t.colorShadow, TEXT_SHADOW_ALPHA)}`,
        }),
        // Yaru fills every tile with its opaque background; tiles are clear on glass here.
        rule(item, {
            'color': t.colorText,
            'background-color': 'transparent',
            'border-radius': px(Math.max(4, t.radiusSwitcher - t.spaceMd)),
            'transition-duration': ms(t.durationHover),
        }),
        rule([`${item}:hover`, `${item}:focus`], {
            'background-color': rgba(t.colorHighlight, t.switcherHoverAlpha),
        }),
        rule([...selected, ...selected.map(s => `${s}:hover`)], {
            'background-color': rgba(t.colorHighlight, t.switcherSelectedAlpha),
        }),
        rule(`${SWITCHER.list} ${SWITCHER.separator}`, {
            'background-color': rgba(t.colorHighlight, t.borderAlpha),
        }),
    ].join('\n');
}
