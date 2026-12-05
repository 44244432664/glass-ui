import {px} from './css.js';
import {rgba} from '../theme/color.js';
import {glassGradient} from '../theme/glass.js';

/** CSS properties of a glass surface ('panel' or 'dock'): gradient + rim. */
export function glassSurface(t, surface) {
    const {top, bottom} = glassGradient(t, surface);
    return {
        // Fallback and what Ubuntu Dock reads for its own transparency logic; St paints
        // the gradient instead when one is set.
        'background-color': rgba(bottom.hex, bottom.alpha),
        'background-gradient-direction': 'vertical',
        'background-gradient-start': rgba(top.hex, top.alpha),
        'background-gradient-end': rgba(bottom.hex, bottom.alpha),
        'border': `${px(t.borderWidth)} solid ${rgba(t.colorHighlight, t[`${surface}RimAlpha`])}`,
    };
}
