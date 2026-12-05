import Graphene from 'gi://Graphene';

// The glass properties this extension animates (plan P-08). GNOME never animates them: it fades
// and slides the BoxPointer, not the glass inside it. Opacity is ours since the water drop (T-026).
const GLASS_TRANSITIONS = ['scale-x', 'scale-y', 'translation-x', 'translation-y', 'opacity'];

// actor.ease() names each transition after its property, '_' → '-' (ui/environment.js).
const transitionName = prop => prop.replaceAll('_', '-');

/**
 * actor.ease() whose transitions follow a cubic-bézier curve [x1, y1, x2, y2]
 * (y may go above 1: the value overshoots and settles back).
 * options: {duration, delay = 0, curve, fallbackMode, onStopped}. `curve` may be null: then
 * fallbackMode alone runs. Otherwise fallbackMode is what runs if this Clutter cannot set a
 * bézier (see ADR-007).
 */
export function easeWithCurve(actor, props, {duration, delay = 0, curve, fallbackMode, onStopped}) {
    actor.ease({...props, duration, delay, mode: fallbackMode, onStopped});
    if (!curve)
        return; // no bézier: the named mode alone runs (ADR-007 default, EASE_OUT_BACK)
    const [x1, y1, x2, y2] = curve;
    const c1 = new Graphene.Point({x: x1, y: y1});
    const c2 = new Graphene.Point({x: x2, y: y2});
    for (const prop of Object.keys(props))
        actor.get_transition(transitionName(prop))?.set_cubic_bezier_progress?.(c1, c2);
}

/** Stop our transitions on the glass; back to scale 1, no translation, opacity 255, and `pivot` if given. */
export function resetGlass(glass, pivot = null) {
    for (const name of GLASS_TRANSITIONS)
        glass.remove_transition(name);
    glass.set({scale_x: 1, scale_y: 1, translation_x: 0, translation_y: 0, opacity: 255});
    if (pivot)
        glass.set_pivot_point(pivot.x, pivot.y);
}
