import {rule, px, ms} from '../style/css.js';
import {glassSurface} from '../style/glassCss.js';
import {rgba} from '../theme/color.js';
import {DOCK_SHADE} from '../theme/glass.js';
import {DOCK} from '../compat/selectors.js';

// Inset offset per dock position: the shade gathers on the edge facing the screen edge.
const SHADE_DIRECTION = {
    bottom: [0, -1],
    top: [0, 1],
    left: [1, 0],
    right: [-1, 0],
};

const MARGIN_FOR_POSITION = {
    bottom: 'margin-bottom',
    top: 'margin-top',
    left: 'margin-left',
    right: 'margin-right',
};

// Inset shade instead of an outer shadow: see DOCK_SHADE in theme/glass.js for why.
function dockShade(t, pos) {
    const alpha = t.dockShadowAlpha * DOCK_SHADE.alphaScale;
    if (alpha <= 0)
        return 'none';
    const [dx, dy] = SHADE_DIRECTION[pos];
    const {offset, blur, spread} = DOCK_SHADE;
    return `inset ${px(dx * offset)} ${px(dy * offset)} ${px(blur)} ${px(spread)} ${rgba(t.colorShadow, alpha)}`;
}

/** CSS fragment for Ubuntu Dock. t = resolved tokens (lib/theme/resolve.js). */
export function dockCss(t) {
    const dash = `${DOCK.container} ${DOCK.dash}`;
    const item = `${dash} ${DOCK.item}`;
    const iconOf = button => `${item} ${button} ${DOCK.icon}`;
    const hoverIconOf = button => `${item} ${button}:hover ${DOCK.icon}`;
    return [
        // Glass capsule (same glass as the top bar). The border MUST be the same on all
        // four sides: Ubuntu Dock copies the top border onto the left side as an inline style.
        rule(`${dash} ${DOCK.background}`, {
            ...glassSurface(t, 'dock'),
            'border-radius': px(t.radiusDock),
            'box-shadow': 'none',
        }),
        // Gap between the capsule and the screen edge, for every dock position.
        ...DOCK.positions.map(pos => rule(
            `${DOCK.container}.${pos} ${DOCK.dash} ${DOCK.background}`,
            {[MARGIN_FOR_POSITION[pos]]: px(t.dockGap), 'box-shadow': dockShade(t, pos)})),
        // Icon backgrounds: none at rest, highlight on hover, stronger when focused.
        rule([iconOf(DOCK.appIcon), iconOf(DOCK.showApps)], {
            'background-color': 'transparent',
            'border-radius': px(Math.max(0, t.radiusDock - t.spaceSm)),
            'transition-duration': ms(t.durationHover),
        }),
        rule([hoverIconOf(DOCK.appIcon), hoverIconOf(DOCK.showApps)], {
            'background-color': rgba(t.colorHighlight, t.dockHoverAlpha),
        }),
        rule(`${item} ${DOCK.appIcon}${DOCK.focused} ${DOCK.icon}`, {
            'background-color': rgba(t.colorHighlight, t.dockActiveAlpha),
        }),
        // Ubuntu Dock paints its DOTS indicator with this node's background-color.
        rule(`${item} ${DOCK.appIcon} ${DOCK.runningDot}`, {
            'background-color': t.colorAccent,
        }),
        rule(`${dash} ${DOCK.separator}`, {
            'background-color': rgba(t.colorHighlight, t.borderAlpha),
        }),
    ].join('\n');
}
