import {rule, px} from '../style/css.js';
import {rgba} from '../theme/color.js';
import {PANEL_MENU} from '../compat/selectors.js';

/**
 * Menus that drop down from the top bar share the capsule's glass (same tokens).
 *
 * Our stylesheet outranks Yaru for every node it matches, whatever the specificity
 * (verified nested 2026-12-04). So each widget group gets ALL of its states here:
 * leaving one out would flatten Yaru's version of it. Among our own rules, later
 * rules win ties, so accent states (checked, today) come last.
 */
export function panelMenuCss(t) {
    const in_ = (selectors, ...states) => selectors.flatMap(sel =>
        (states.length ? states : ['']).map(state => `${PANEL_MENU.content} ${sel}${state}`));
    const tint = alpha => ({'background-color': rgba(t.colorHighlight, alpha)});
    const accent = {'background-color': t.colorAccent, 'color': t.colorSurface};
    const {cards, buttons, toggles, flat, item, today} = PANEL_MENU;
    return [
        rule(PANEL_MENU.content, {
            'background-color': rgba(t.colorSurface, t.surfaceAlpha),
            'border': `${px(t.borderWidth)} solid ${rgba(t.colorHighlight, t.borderAlpha)}`,
            'border-radius': px(t.radiusPanel),
            'box-shadow': `0 ${px(t.shadowOffsetY)} ${px(t.shadowBlur)} ${rgba(t.colorShadow, t.shadowAlpha)}`,
            'color': t.colorText,
        }),
        // The water drop under an opening menu (T-026): the same glass, fully round.
        rule(PANEL_MENU.drop, {
            'background-color': rgba(t.colorSurface, t.surfaceAlpha),
            'border': `${px(t.borderWidth)} solid ${rgba(t.colorHighlight, t.borderAlpha)}`,
            'border-radius': '999px',
            'padding': '0',
        }),
        // Cards: light tint over the glass instead of opaque grey.
        rule(in_(cards), tint(t.hoverAlpha)),
        rule(in_(cards, ':hover', ':focus'), tint(t.activeAlpha)),
        rule(in_(cards, ':active'), tint(Math.min(1, t.activeAlpha + t.hoverAlpha))),
        // Filled buttons.
        rule(in_(buttons), tint(t.hoverAlpha)),
        rule(in_(buttons, ':hover', ':focus'), tint(t.activeAlpha)),
        rule(in_(buttons, ':active', ':checked'), tint(Math.min(1, t.activeAlpha + t.hoverAlpha))),
        // Flat buttons: clear until hovered.
        rule(in_(flat), {'background-color': 'transparent'}),
        rule(in_(flat, ':hover', ':focus'), tint(t.hoverAlpha)),
        rule(in_(flat, ':active', ':selected', ':checked'), tint(t.activeAlpha)),
        // Menu rows (wifi networks, submenu items): transparent at rest in Yaru already.
        rule(in_([item], ':hover', ':focus'), tint(t.hoverAlpha)),
        rule(in_([item], ':active', ':checked'), tint(t.activeAlpha)),
        // Accent states last: an enabled toggle, today's date.
        rule(in_(toggles, ':checked'), accent),
        rule(in_([today]), accent),
    ];
}
