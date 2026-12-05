// Design tokens: the ONLY place token values live (AGENT/rules/04-code.md §4).
// Renaming or removing a key: bump TOKEN_SCHEMA and add a migration in migrate.js.
export const TOKEN_SCHEMA = 2;

// Slider sections in Preferences, in display order. Each section has its own Reset.
export const TWEAK_SECTIONS = {
    panel: {title: 'Top bar', description: 'The glass capsule behind the top bar.'},
    pill: {title: 'Top bar buttons', description: 'The pills behind clock, menus and status icons.'},
    dock: {title: 'Dock', description: 'The glass capsule behind the dock icons.'},
    switcher: {title: 'Window switcher', description: 'The Alt+Tab and Super+Tab popup.'},
    terminal: {title: 'Terminal', description: 'GNOME Terminal windows. Title bar, corners and shadow apply to newly started Terminals.'},
    motion: {title: 'Motion', description: ''},
};

// Per-surface glass (schema 2). Bar and dock have the same knobs under their own prefix.
// lib/theme/glass.js turns them into colours: Lift = colorHighlight laid over the glass
// (the top of the vertical gradient also gets Sheen: light falls from above); Darkness =
// colorShadow laid over the result, so 1 is black glass whatever the lift.
function surfaceGlass(prefix, section, alpha = 0.42) {
    const t = (label, step) => ({label, step, section});
    return {
        [`${prefix}Alpha`]: {type: 'number', default: alpha, min: 0, max: 1, tweak: t('Opacity', 0.01)},
        [`${prefix}Darkness`]: {type: 'number', default: 0, min: 0, max: 1, tweak: t('Darkness', 0.01)},
        [`${prefix}Lift`]: {type: 'number', default: 0.18, min: 0, max: 0.5, tweak: t('Brightness', 0.01)},
        [`${prefix}Sheen`]: {type: 'number', default: 0.14, min: 0, max: 0.4, tweak: t('Glass shine', 0.01)},
        [`${prefix}RimAlpha`]: {type: 'number', default: 0.28, min: 0, max: 0.6, tweak: t('Edge highlight', 0.01)},
        [`${prefix}ShadowAlpha`]: {type: 'number', default: 0.5, min: 0, max: 0.8, tweak: t('Shadow strength', 0.01)},
    };
}

// type 'color': '#rrggbb'. type 'number': min/max, int rounds. type 'enum': values.
// tweak: shown as a slider in Preferences with this label, in TWEAK_SECTIONS[section].
export const TOKEN_SPEC = {
    // Palette: fixed dark palette for Phase 1 (light/wallpaper palette: Phase 5)
    colorSurface: {type: 'color', default: '#1b1d23'},
    colorText: {type: 'color', default: '#eef0f4'},
    colorTextMuted: {type: 'color', default: '#b4bac6'},
    colorAccent: {type: 'color', default: '#8fb3ff'},
    colorHighlight: {type: 'color', default: '#ffffff'},
    colorShadow: {type: 'color', default: '#000000'},
    // Glass
    // Drop-down menus from the top bar: plain glass (not the lit bar/dock glass).
    surfaceAlpha: {type: 'number', default: 0.42, min: 0.35, max: 1},
    borderAlpha: {type: 'number', default: 0.12, min: 0, max: 0.5},
    borderWidth: {type: 'number', default: 1, min: 0, max: 3, int: true},
    hoverAlpha: {type: 'number', default: 0.12, min: 0, max: 0.4},
    activeAlpha: {type: 'number', default: 0.22, min: 0, max: 0.5},
    shadowAlpha: {type: 'number', default: 0.35, min: 0, max: 0.8},
    shadowBlur: {type: 'number', default: 16, min: 0, max: 40, int: true},
    shadowOffsetY: {type: 'number', default: 4, min: 0, max: 16, int: true},
    // Top bar capsule. Near-clear by default (user choice 2026-12-04): text never sits on
    // it alone, the button pill below keeps text AA-readable.
    ...surfaceGlass('panel', 'panel'),
    panelShadowBlur: {type: 'number', default: 18, min: 0, max: 40, int: true,
        tweak: {label: 'Shadow softness', step: 1, section: 'panel'}},
    panelShadowOffsetY: {type: 'number', default: 6, min: 0, max: 16, int: true},
    radiusPanel: {type: 'number', default: 16, min: 0, max: 24, int: true,
        tweak: {label: 'Corner roundness', step: 1, section: 'panel'}},
    // Top-bar button pill. panelPillAlpha is a MINIMUM: resolve.js raises it as far as
    // needed for AA text contrast, and lowers panelPillLift if even that is not enough.
    panelPillAlpha: {type: 'number', default: 0, min: 0, max: 1,
        tweak: {label: 'Opacity', step: 0.01, section: 'pill'}},
    panelPillDarkness: {type: 'number', default: 0, min: 0, max: 1,
        tweak: {label: 'Darkness', step: 0.01, section: 'pill'}},
    panelPillLift: {type: 'number', default: 0.14, min: 0, max: 0.5,
        tweak: {label: 'Brightness', step: 0.01, section: 'pill'}},
    panelPillHoverAlpha: {type: 'number', default: 0.12, min: 0, max: 0.4,
        tweak: {label: 'Hover highlight', step: 0.01, section: 'pill'}},
    panelPillActiveAlpha: {type: 'number', default: 0.22, min: 0, max: 0.5,
        tweak: {label: 'Pressed highlight', step: 0.01, section: 'pill'}},
    // 16 is fully round at every allowed bar height (pill height ≤ 32 px).
    radiusPill: {type: 'number', default: 16, min: 0, max: 16, int: true,
        tweak: {label: 'Corner roundness', step: 1, section: 'pill'}},
    // Dock capsule. Its shadow is an inset shade (see DOCK_SHADE in glass.js).
    ...surfaceGlass('dock', 'dock'),
    radiusDock: {type: 'number', default: 20, min: 0, max: 32, int: true,
        tweak: {label: 'Corner roundness', step: 1, section: 'dock'}},
    dockHoverAlpha: {type: 'number', default: 0.12, min: 0, max: 0.4,
        tweak: {label: 'Icon hover highlight', step: 0.01, section: 'dock'}},
    dockActiveAlpha: {type: 'number', default: 0.22, min: 0, max: 0.5,
        tweak: {label: 'Focused app highlight', step: 0.01, section: 'dock'}},
    // Alt+Tab / Super+Tab switcher: 30% glass (user choice 2026-12-05) with an outer
    // shadow wrapping its rim. Nothing clips this popup, so a normal drop shadow works here.
    ...surfaceGlass('switcher', 'switcher', 0.3),
    switcherShadowBlur: {type: 'number', default: 24, min: 0, max: 40, int: true,
        tweak: {label: 'Shadow softness', step: 1, section: 'switcher'}},
    switcherShadowOffsetY: {type: 'number', default: 6, min: 0, max: 16, int: true},
    radiusSwitcher: {type: 'number', default: 24, min: 0, max: 32, int: true,
        tweak: {label: 'Corner roundness', step: 1, section: 'switcher'}},
    switcherHoverAlpha: {type: 'number', default: 0.1, min: 0, max: 0.4,
        tweak: {label: 'Hover highlight', step: 0.01, section: 'switcher'}},
    switcherSelectedAlpha: {type: 'number', default: 0.2, min: 0, max: 0.5,
        tweak: {label: 'Selected highlight', step: 0.01, section: 'switcher'}},
    // GNOME Terminal (lib/terminal): dark glass over the profile's own background colour.
    // terminalAlpha 0.6 = 40% profile transparency (user choice 2026-12-05: more see-through
    // than the previous 29%). The title bar, menu bar and tabs keep a thicker tint so their
    // labels stay readable; the shadow is drawn by GTK around the window (CSD).
    terminalAlpha: {type: 'number', default: 0.6, min: 0.3, max: 1,
        tweak: {label: 'Opacity', step: 0.01, section: 'terminal'}},
    terminalBarAlpha: {type: 'number', default: 0.72, min: 0.3, max: 1,
        tweak: {label: 'Title bar opacity', step: 0.01, section: 'terminal'}},
    terminalSheen: {type: 'number', default: 0.08, min: 0, max: 0.3,
        tweak: {label: 'Glass shine', step: 0.01, section: 'terminal'}},
    terminalRimAlpha: {type: 'number', default: 0.16, min: 0, max: 0.5,
        tweak: {label: 'Edge highlight', step: 0.01, section: 'terminal'}},
    terminalShadowAlpha: {type: 'number', default: 0.6, min: 0, max: 0.9,
        tweak: {label: 'Shadow strength', step: 0.01, section: 'terminal'}},
    terminalShadowBlur: {type: 'number', default: 30, min: 0, max: 48, int: true,
        tweak: {label: 'Shadow softness', step: 1, section: 'terminal'}},
    terminalShadowOffsetY: {type: 'number', default: 10, min: 0, max: 24, int: true},
    radiusTerminal: {type: 'number', default: 12, min: 0, max: 20, int: true,
        tweak: {label: 'Corner roundness', step: 1, section: 'terminal'}},
    // Shape
    radiusWindow: {type: 'number', default: 12, min: 0, max: 20, int: true},
    // Spacing scale
    spaceXs: {type: 'number', default: 4, min: 0, max: 32, int: true},
    spaceSm: {type: 'number', default: 8, min: 0, max: 32, int: true},
    spaceMd: {type: 'number', default: 12, min: 0, max: 32, int: true},
    spaceLg: {type: 'number', default: 16, min: 0, max: 32, int: true},
    // Layout. The panel grows by 2 × panelGap (user approved at most 8 px).
    panelBarHeight: {type: 'number', default: 32, min: 28, max: 32, int: true},
    panelGap: {type: 'number', default: 4, min: 0, max: 4, int: true,
        tweak: {label: 'Gap from screen edge', step: 1, section: 'panel'}},
    panelGapX: {type: 'number', default: 8, min: 0, max: 24, int: true},
    panelPillInset: {type: 'number', default: 3, min: 0, max: 6, int: true},
    dockGap: {type: 'number', default: 8, min: 0, max: 12, int: true,
        tweak: {label: 'Gap from screen edge', step: 1, section: 'dock'}},
    // Motion: 0 = shortest, 1 = longest duration inside each allowed range
    motionLength: {type: 'number', default: 0.4, min: 0, max: 1,
        tweak: {label: 'Animation length', step: 0.05, section: 'motion'}},
    easing: {type: 'enum', default: 'EASE_OUT_QUAD', values: ['EASE_OUT_QUAD', 'EASE_OUT_CUBIC', 'EASE_IN_OUT_QUAD']},
    // Liquid top-bar menus (plan P-08). 0 = GNOME's own popup animation.
    popupLiquid: {type: 'number', default: 0.6, min: 0, max: 1,
        tweak: {label: 'Liquid motion', step: 0.05, section: 'motion'}},
    // Menu-to-menu morph when moving along the bar: 0 off, 1 on. Set by the quality profile.
    popupMorph: {type: 'number', default: 0, min: 0, max: 1, int: true},
    // Open-curve style, index into POPUP_CURVE_STYLES. No `tweak`: the Glass Tweaks app shows a picker (T-025).
    popupCurve: {type: 'number', default: 3, min: 0, max: 3, int: true},
    // Open time of a top-bar menu, every style (ms). Rule 04 §5: open 150–500 ms (amendment A1);
    // the close stays ≤ 150 ms and follows durationPopup.
    popupOpenMs: {type: 'number', default: 380, min: 150, max: 500, int: true,
        tweak: {label: 'Popup open time', step: 10, section: 'motion'}},
};

// Allowed duration ranges in ms (AGENT/rules/04-code.md §5). Never go outside them.
export const DURATION_RANGES = {
    hover: [100, 150],
    popup: [150, 220],
    window: [160, 240],
    workspace: [180, 280],
};

// Cubic-bézier control points [x1, y1, x2, y2] (Material 3 Expressive motion tokens, as
// used by the Caelestia shell). y above 1 = the motion overshoots and settles back.
export const MOTION_CURVES = {
    // Shape (scale/translation). This is the curve at popupLiquid 0.6; popupMotion()
    // scales its overshoot (y1) with popupLiquid.
    spatial: [0.38, 1.21, 0.22, 1.0],
    // Content fade-in.
    effects: [0.34, 0.8, 0.34, 1.0],
    // Exit: starts slow, leaves fast.
    accelerate: [0.3, 0.0, 0.8, 0.15],
    // Open curve without overshoot (P-08 'settle', after Ryoku's morph curve).
    settle: [0.16, 1.0, 0.3, 1.0],
};

// Selectable open-curve styles. Saved overrides store the index: append, never reorder.
// The default is 'drop' (index 3, amendment A1). `curve` picks the bézier ('none' = no bézier,
// `mode` alone runs); `mode` is a Clutter.AnimationMode name, used directly or as the fallback
// when the bézier cannot be set. `drop`: the menu drips out of the bar first (POPUP_DROP).
export const POPUP_CURVE_STYLES = [
    {id: 'springy', title: 'Springy', curve: 'none', mode: 'EASE_OUT_BACK'},
    {id: 'soft', title: 'Soft overshoot', curve: 'spatial', mode: 'EASE_OUT_BACK'},
    {id: 'settle', title: 'Settle (no overshoot)', curve: 'settle', mode: 'EASE_OUT_CUBIC'},
    {id: 'drop', title: 'Water drop', curve: 'none', mode: 'EASE_OUT_BACK', drop: true},
];

// Water-drop open (plan P-08 amendment A1). Shares are of the open time, or of the close time
// for the close* keys. sizePx is logical px (the module multiplies by the scale factor).
export const POPUP_DROP = {
    sizePx: 24,             // drop diameter
    dripShare: 0.3,         // drip phase: the drop grows from a dot and hangs from the bar
    stretch: 0.6,           // hanging drop scale_y = 1 + stretch × popupLiquid
    sagPx: 6,               // and sags down by sagPx × popupLiquid
    glassFadeShare: 0.2,    // the glass fades in over this share of the expand phase
    popShare: 0.35,         // the drop swells and fades out under the glass over this share
    popScale: 1.6,
    minScale: 0.04,         // smallest glass start scale
    closeDropShare: 0.5,    // close: the drop fades in for this share, then retracts into the bar
};

// How strongly popupLiquid (0–1) shapes a top-bar menu's motion (plan P-08).
export const POPUP_LIQUID = {
    overshoot: 0.35,        // spatial y1 = 1 + overshoot × popupLiquid (0.6 → 1.21)
    openSquashX: 0.1,       // glass starts at scale_x = 1 − 0.1 × popupLiquid
    openSquashY: 0.35,      // glass starts at scale_y = 1 − 0.35 × popupLiquid
    closeSquashX: 0.04,     // glass ends its close at these scales
    closeSquashY: 0.2,
    closeShare: 0.75,       // close takes 75 % of the open time (exits are quicker)
    contentDelayShare: 0.3, // content starts fading in after 30 % of the open time
    staggerMs: 20,          // per child, × popupLiquid
    maxStaggered: 6,        // only the first 6 children of the glass are faded
    morphMinScale: 0.5,     // menu-switch morph: start scale is clamped to this range
    morphMaxScale: 2,
};

export function defaultTokens() {
    return Object.fromEntries(Object.entries(TOKEN_SPEC).map(([key, spec]) => [key, spec.default]));
}
