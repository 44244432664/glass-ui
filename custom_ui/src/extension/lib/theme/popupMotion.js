import {MOTION_CURVES, POPUP_CURVE_STYLES, POPUP_DROP as D, POPUP_LIQUID as L} from './tokens.js';

const round3 = v => Math.round(v * 1000) / 1000;

/**
 * Every number the popups module needs, from resolved tokens (plan P-08).
 * closeLimitMs: GNOME's own BoxPointer close time. Our close must end by then, because
 * GNOME hides the menu when its own close animation ends.
 */
export function popupMotion(t, closeLimitMs) {
    const amount = t.popupLiquid;
    // Reduced motion gives durationPopup 0: off, whatever popupOpenMs says.
    const openMs = t.durationPopup > 0 ? t.popupOpenMs : 0;
    const enabled = openMs > 0 && amount > 0;
    // The close follows durationPopup, not the (longer) open: it stays within GNOME's 150 ms.
    const closeMs = Math.min(Math.round(t.durationPopup * L.closeShare), closeLimitMs);
    const [x1, , x2, y2] = MOTION_CURVES.spatial;
    const style = POPUP_CURVE_STYLES[t.popupCurve] ?? POPUP_CURVE_STYLES[0];
    const openCurve = {
        none: null,
        spatial: [x1, round3(1 + L.overshoot * amount), x2, y2],
        settle: MOTION_CURVES.settle,
    }[style.curve];
    const drop = style.drop ? dropMotion(openMs, closeMs, amount) : null;
    const contentDelayMs = drop
        ? drop.dripMs + Math.round(drop.expandMs * L.contentDelayShare)
        : Math.round(openMs * L.contentDelayShare);
    return {
        enabled,
        morph: enabled && t.popupMorph === 1,
        style: style.id,
        openMs,
        closeMs,
        contentDelayMs,
        contentMs: openMs - contentDelayMs,
        staggerMs: Math.round(L.staggerMs * amount),
        maxStaggered: L.maxStaggered,
        openFrom: {scaleX: round3(1 - L.openSquashX * amount), scaleY: round3(1 - L.openSquashY * amount)},
        closeTo: {scaleX: round3(1 - L.closeSquashX * amount), scaleY: round3(1 - L.closeSquashY * amount)},
        openCurve, // null: run openMode alone (no bézier)
        openMode: style.mode, // Clutter.AnimationMode name for the open; the shell maps it
        contentCurve: MOTION_CURVES.effects,
        closeCurve: MOTION_CURVES.accelerate,
        morphScale: {min: L.morphMinScale, max: L.morphMaxScale},
        drop, // null unless the style is 'drop'
    };
}

// Water-drop phases (amendment A1): drip for dripMs, then the glass expands for expandMs.
function dropMotion(openMs, closeMs, amount) {
    const dripMs = Math.round(openMs * D.dripShare);
    const expandMs = openMs - dripMs;
    const closeDropDelayMs = Math.round(closeMs * D.closeDropShare);
    return {
        sizePx: D.sizePx,
        dripMs,
        expandMs,
        stretchY: round3(1 + D.stretch * amount),
        sagPx: Math.round(D.sagPx * amount),
        glassFadeMs: Math.round(expandMs * D.glassFadeShare),
        popMs: Math.round(expandMs * D.popShare),
        popScale: D.popScale,
        minScale: D.minScale,
        closeDropDelayMs,
        closeDropMs: closeMs - closeDropDelayMs,
    };
}
