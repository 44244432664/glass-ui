// Pure helpers for the Terminal module: GTK 3 CSS for GNOME Terminal windows, the profile
// transparency value, and the managed @import block in ~/.config/gtk-3.0/gtk.css.
// No GNOME imports: used by lib/terminal/index.js and the unit tests.
import {rule, px} from '../style/css.js';
import {rgba, stackOver} from '../theme/color.js';

export const CSS_FILE_NAME = 'ubuntu-glass-terminal.css';
const BLOCK_BEGIN = '/* ubuntu-glass:terminal begin (added by the Ubuntu Glass extension; removed when its Terminal module is off) */';
const BLOCK_END = '/* ubuntu-glass:terminal end */';
const BLOCK_RE = /\n?\/\* ubuntu-glass:terminal begin[^]*?\/\* ubuntu-glass:terminal end \*\/\n?/g;

// GNOME Terminal's toplevel CSS node (gnome-terminal 3.52 resources/terminal.css).
const WIN = 'terminal-window';
// Window states that get no radius or shadow (AGENT/rules/05-performance.md §1).
const FLAT_STATES = ['maximized', 'fullscreen', 'tiled', 'tiled-top', 'tiled-bottom', 'tiled-left', 'tiled-right'];

const BACKDROP_SHADOW_SCALE = 0.6;
const DIVIDER_SCALE = 0.5;
const TAB_ACTIVE_ALPHA = 0.1;
const BUTTON_ALPHA = 0.06;
const BUTTON_HOVER_ALPHA = 0.14;

const toHex2 = v => Math.round(v).toString(16).padStart(2, '0');
const RGB_RE = /^rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*[\d.]+\s*)?\)$/i;
const HEX_RE = /^#([0-9a-f]{6})$/i;

/** GNOME Terminal colour string ('rgb(37,37,37)', 'rgba(..)', '#252525') -> '#rrggbb' or null. */
export function parseTerminalColor(text) {
    if (typeof text !== 'string')
        return null;
    const s = text.trim();
    const hex = HEX_RE.exec(s);
    if (hex)
        return `#${hex[1].toLowerCase()}`;
    const m = RGB_RE.exec(s);
    if (!m)
        return null;
    const channels = m.slice(1, 4).map(Number);
    if (channels.some(c => c > 255))
        return null;
    return `#${channels.map(toHex2).join('')}`;
}

/** Profile background-transparency-percent for the terminalAlpha token (0–100). */
export function transparencyPercent(t) {
    return Math.min(100, Math.max(0, Math.round((1 - t.terminalAlpha) * 100)));
}

const shadowGeometry = (t, scale) => ({
    y: Math.round(t.terminalShadowOffsetY * scale),
    blur: Math.round(t.terminalShadowBlur * scale),
});

/**
 * box-shadow for the window frame. GTK 3 reserves room around a client-side-decorated window
 * for its shadow, so the shadow's reach must be the same focused and unfocused. Otherwise every
 * focus change resizes the window (GNOME Terminal then snaps to whole rows and drifts smaller
 * on each switch). The lighter unfocused shadow therefore keeps a transparent copy of the
 * focused one, the way Adwaita does.
 */
function shadow(t, scale) {
    const alpha = t.terminalShadowAlpha * scale;
    const ring = `0 0 0 1px ${rgba(t.colorHighlight, t.terminalRimAlpha * scale)}`;
    if (t.terminalShadowAlpha <= 0)
        return ring;
    const layers = [];
    const full = shadowGeometry(t, 1);
    if (scale !== 1)
        layers.push(`0 ${px(full.y)} ${px(full.blur)} transparent`);
    const {y, blur} = shadowGeometry(t, scale);
    layers.push(`0 ${px(y)} ${px(blur)} ${rgba(t.colorShadow, alpha)}`, ring);
    return layers.join(', ');
}

/**
 * How far a CSS box-shadow value reaches past the box on each side, as GTK 3 computes the
 * window's shadow margin: the union over layers of blur + spread ± offset (inset layers and
 * the rest ignored). Exported for tests.
 */
export function shadowExtents(value) {
    const ext = {top: 0, right: 0, bottom: 0, left: 0};
    for (const layer of value.split(/,(?![^(]*\))/)) {
        if (/\binset\b/.test(layer))
            continue;
        const lengths = layer.replace(/\([^)]*\)/g, '').match(/-?\d+(?:\.\d+)?(?:px)?\b/g) ?? [];
        const [x = 0, y = 0, blur = 0, spread = 0] = lengths.map(n => parseFloat(n));
        const reach = blur + spread;
        ext.top = Math.max(ext.top, reach - y);
        ext.bottom = Math.max(ext.bottom, reach + y);
        ext.left = Math.max(ext.left, reach - x);
        ext.right = Math.max(ext.right, reach + x);
    }
    return ext;
}

/**
 * GTK 3 CSS for GNOME Terminal. t = resolved tokens; bg = '#rrggbb' terminal background
 * (the profile's own colour, so the original colour scheme is kept).
 * The text area's see-through tint is the profile's transparency, not CSS; this styles the
 * frame: rounded top corners, a stronger shadow with a light rim, and the title bar, menu
 * bar and tab strip as lit glass in the same colour.
 */
export function terminalGtkCss(t, bg) {
    const r = px(t.radiusTerminal);
    const top = stackOver(t.colorHighlight, t.terminalSheen, bg, t.terminalBarAlpha);
    const bar = rgba(bg, t.terminalBarAlpha);
    const glassBar = {
        'background-color': 'transparent',
        'background-image': `linear-gradient(to bottom, ${rgba(top.hex, top.alpha)}, ${bar})`,
        'box-shadow': `inset 0 1px ${rgba(t.colorHighlight, t.terminalRimAlpha)}`,
        'border-color': rgba(t.colorHighlight, t.terminalRimAlpha * DIVIDER_SCALE),
        'border-radius': `${r} ${r} 0 0`,
    };
    const titlebars = [`${WIN} .titlebar`, `${WIN} headerbar`];
    const flat = FLAT_STATES.map(s => `${WIN}.${s}`);
    return [
        `/* ubuntu-glass: generated, do not edit. Removed when the Terminal module is off. */`,
        // All four corners: the shadow and rim follow the curve. GTK cannot clip the terminal's
        // square background to it; the shell rounds the bottom corners (corners.js).
        rule(`${WIN} decoration`, {
            'border-radius': r,
            'box-shadow': shadow(t, 1),
        }),
        rule(`${WIN} decoration:backdrop`, {
            'box-shadow': shadow(t, BACKDROP_SHADOW_SCALE),
        }),
        rule([...titlebars, ...titlebars.map(s => `${s}:backdrop`)], glassBar),
        rule(titlebars.map(s => `${s} button`), {
            'background-color': rgba(t.colorHighlight, BUTTON_ALPHA),
            'background-image': 'none',
            'border-color': rgba(t.colorHighlight, t.terminalRimAlpha * DIVIDER_SCALE),
            'box-shadow': 'none',
        }),
        rule(titlebars.flatMap(s => [`${s} button:hover`, `${s} button:checked`]), {
            'background-color': rgba(t.colorHighlight, BUTTON_HOVER_ALPHA),
        }),
        rule([`${WIN} menubar`, `${WIN} notebook > header`], {
            'background-color': bar,
            'background-image': 'none',
            'box-shadow': 'none',
            'border-color': rgba(t.colorHighlight, t.terminalRimAlpha * DIVIDER_SCALE),
        }),
        rule(`${WIN} notebook > header tab:checked`, {
            'background-color': rgba(t.colorHighlight, TAB_ACTIVE_ALPHA),
        }),
        rule([...flat.map(s => `${s} decoration`), ...flat.flatMap(s => [`${s} .titlebar`, `${s} headerbar`])], {
            'border-radius': '0',
        }),
        rule(flat.map(s => `${s} decoration`), {
            'box-shadow': 'none',
        }),
    ].join('\n');
}

/**
 * Uniforms for the shell's bottom-corner effect on one Terminal window (corners.js).
 * frame / buffer: Meta rects {x, y, width, height} in logical px; the actor (and its
 * offscreen texture) covers the buffer rect, the visible window is the frame rect.
 * flat: maximized / tiled / fullscreen -> effect off (Rule 05: no work they don't need).
 */
export function cornerUniforms(t, frame, buffer, {flat = false, focused = true} = {}) {
    const x0 = frame.x - buffer.x;
    const y0 = frame.y - buffer.y;
    const radius = Math.min(t.radiusTerminal, frame.width / 2, frame.height / 2);
    const scale = focused ? 1 : BACKDROP_SHADOW_SCALE;
    return {
        enabled: !flat && radius > 0 && buffer.width > 0 && buffer.height > 0,
        bounds: [x0, y0, x0 + frame.width, y0 + frame.height],
        size: [buffer.width, buffer.height],
        radius,
        // The side shadow fades out over its own reach, so none is left beside the corners.
        fade: Math.min(frame.height,
            Math.max(radius, Math.round((t.terminalShadowOffsetY + t.terminalShadowBlur) * scale))),
        rimAlpha: t.terminalRimAlpha * scale,
    };
}

/** gtk.css text with our @import block appended once (an old copy of the block is replaced). */
export function withImportBlock(content) {
    const base = withoutImportBlock(content ?? '');
    const sep = base === '' || base.endsWith('\n') ? '' : '\n';
    return `${base}${sep}${BLOCK_BEGIN}\n@import url("${CSS_FILE_NAME}");\n${BLOCK_END}\n`;
}

/** gtk.css text without our @import block; everything else is kept byte for byte. */
export function withoutImportBlock(content) {
    return (content ?? '').replace(BLOCK_RE, match =>
        match.startsWith('\n') && match.endsWith('\n') ? '\n' : '');
}
