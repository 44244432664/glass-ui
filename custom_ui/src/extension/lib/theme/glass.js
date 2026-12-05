// Pure colour maths for the bar/dock glass and the top-bar pills. No GNOME imports:
// used by resolve.js (contrast), the CSS builders and the unit tests.
import {compositeOver, stackOver} from './color.js';

/** colorShadow laid over an opaque colour by `darkness` (0 = unchanged, 1 = colorShadow). */
function darken(t, hex, darkness) {
    return darkness > 0 ? compositeOver(t.colorShadow, darkness, hex) : hex;
}

/**
 * Glass gradient of one surface: {top, bottom}, each {hex, alpha}.
 * surface = 'panel' (top bar capsule) or 'dock'; reads that surface's tokens.
 */
export function glassGradient(t, surface) {
    const alpha = t[`${surface}Alpha`];
    const darkness = t[`${surface}Darkness`];
    const lift = amount => {
        const lit = stackOver(t.colorHighlight, Math.min(1, amount), t.colorSurface, alpha);
        return {hex: darken(t, lit.hex, darkness), alpha: lit.alpha};
    };
    const base = t[`${surface}Lift`];
    return {top: lift(base + t[`${surface}Sheen`]), bottom: lift(base)};
}

/** Opaque pill colour: colorSurface brightened by panelPillLift, then darkened. */
export function pillColor(t) {
    const lit = stackOver(t.colorHighlight, t.panelPillLift, t.colorSurface, 1).hex;
    return darken(t, lit, t.panelPillDarkness);
}

/**
 * Inset shadow that paints the pill. St draws one box-shadow per node and a background
 * would also fill the transparent borders that inset the pill, so the fill IS the shadow.
 * The hole is kept small and above the text: a lit band at the top, the solid part
 * (shadowed side) below, while the text area stays fully covered.
 * innerHeight = pill height in px (bar height minus both pill insets).
 */
export function pillBevel(innerHeight) {
    const spread = Math.max(0, Math.floor(innerHeight / 2) - 2);
    return {offsetY: -Math.round(innerHeight / 3), blur: 4, spread};
}

/**
 * Dock shadow as an INSET shade along the edge that faces the screen edge.
 * No outer shadow works on this dock (nested, 2026-12-04): Ubuntu Dock clips the dock box
 * to exactly the capsule's width, so a normal shadow is cut into hard lines at the ends,
 * and St draws a negative-spread shadow (the only way to stay inside that clip) as a
 * square-cornered box, which showed as square "feet" under the rounded corners. An inset
 * shade follows border-radius and never leaves the capsule, so nothing can be clipped.
 * alphaScale: share of dockShadowAlpha (the shade sits on glass, not on the wallpaper).
 */
export const DOCK_SHADE = {offset: 6, blur: 8, spread: -2, alphaScale: 0.7};
