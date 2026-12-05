// Quality profiles change cost-related tokens only (docs/architecture.md §4).
export const PROFILE_KEYS = [
    'shadowAlpha', 'shadowBlur', 'shadowOffsetY',
    'panelShadowAlpha', 'panelShadowBlur', 'panelShadowOffsetY', 'dockShadowAlpha',
    'switcherShadowAlpha', 'switcherShadowBlur',
    'terminalShadowAlpha', 'terminalShadowBlur',
    'motionLength',
    'popupLiquid', 'popupMorph',
];

export const PROFILES = {
    eco: {
        shadowAlpha: 0.2, shadowBlur: 8, shadowOffsetY: 2,
        panelShadowAlpha: 0.3, panelShadowBlur: 8, panelShadowOffsetY: 2, dockShadowAlpha: 0.3,
        switcherShadowAlpha: 0.3, switcherShadowBlur: 8,
        terminalShadowAlpha: 0.35, terminalShadowBlur: 12,
        motionLength: 0,
        popupLiquid: 0, popupMorph: 0,
    },
    balanced: {},
    high: {popupMorph: 1},
};
