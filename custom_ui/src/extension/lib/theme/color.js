// Pure colour helpers: hex parsing, rgba() text, compositing and WCAG 2.x contrast.

const HEX_RE = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i;

const clamp01 = v => Math.min(1, Math.max(0, v));

/** '#rrggbb' (any case) -> {r, g, b} in 0–255, or null. */
export function parseHex(hex) {
    if (typeof hex !== 'string')
        return null;
    const m = HEX_RE.exec(hex);
    if (!m)
        return null;
    return {r: parseInt(m[1], 16), g: parseInt(m[2], 16), b: parseInt(m[3], 16)};
}

function requireHex(hex) {
    const c = parseHex(hex);
    if (!c)
        throw new Error(`bad colour: ${JSON.stringify(hex)}`);
    return c;
}

const toHex2 = v => Math.round(v).toString(16).padStart(2, '0');

/** '#rrggbb' + alpha -> 'rgba(r, g, b, a)'; alpha clamped to 0–1, 3 decimals. Throws on a bad colour. */
export function rgba(hex, alpha) {
    const {r, g, b} = requireHex(hex);
    const a = Math.round(clamp01(alpha) * 1000) / 1000;
    return `rgba(${r}, ${g}, ${b}, ${a})`;
}

/** fg drawn at alpha over an opaque bg -> '#rrggbb'. */
export function compositeOver(fgHex, alpha, bgHex) {
    const fg = requireHex(fgHex);
    const bg = requireHex(bgHex);
    const a = clamp01(alpha);
    const mix = (f, b) => toHex2(f * a + b * (1 - a));
    return `#${mix(fg.r, bg.r)}${mix(fg.g, bg.g)}${mix(fg.b, bg.b)}`;
}

/** Translucent top layer over a translucent bottom layer -> {hex, alpha} of the result. */
export function stackOver(topHex, topAlpha, bottomHex, bottomAlpha) {
    const top = requireHex(topHex);
    const bottom = requireHex(bottomHex);
    const ta = clamp01(topAlpha);
    const ba = clamp01(bottomAlpha) * (1 - ta);
    const alpha = ta + ba;
    if (alpha === 0)
        return {hex: topHex.toLowerCase(), alpha: 0};
    const mix = (t, b) => toHex2((t * ta + b * ba) / alpha);
    return {hex: `#${mix(top.r, bottom.r)}${mix(top.g, bottom.g)}${mix(top.b, bottom.b)}`, alpha};
}

function linear(v) {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

/** WCAG 2.x relative luminance of '#rrggbb'. */
export function relativeLuminance(hex) {
    const {r, g, b} = requireHex(hex);
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

/** WCAG 2.x contrast ratio, 1–21. */
export function contrastRatio(hexA, hexB) {
    const la = relativeLuminance(hexA);
    const lb = relativeLuminance(hexB);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}
