import {
    parseTerminalColor, transparencyPercent, terminalGtkCss, withImportBlock, withoutImportBlock, CSS_FILE_NAME,
    cornerUniforms, shadowExtents,
} from '../extension/lib/terminal/css.js';
import {resolveTokens} from '../extension/lib/theme/resolve.js';
import {compositeOver, contrastRatio} from '../extension/lib/theme/color.js';
import {equal, ok} from './assert.js';

const BG = '#252525'; // the user's "Luma" profile background, rgb(37,37,37)
const opts = tokens => ({overridesJson: JSON.stringify({tokenSchema: 2, tokens})});
const css = (o = {}, bg = BG) => terminalGtkCss(resolveTokens(o).tokens, bg);
const ruleOf = (out, selectorStart) => {
    const at = out.indexOf(`${selectorStart}`);
    ok(at >= 0, `no rule ${selectorStart}`);
    return out.slice(at, out.indexOf('}', at));
};
const shadowOf = (out, sel) => /box-shadow: ([^;]+);/.exec(ruleOf(out, sel))?.[1];

export const tests = {
    'terminal colour strings parse to hex': () => {
        equal(parseTerminalColor('rgb(37,37,37)'), '#252525');
        equal(parseTerminalColor('rgba(37, 37, 37, 0.5)'), '#252525');
        equal(parseTerminalColor('#1E1E2E'), '#1e1e2e');
        equal(parseTerminalColor('rgb(300,0,0)'), null);
        equal(parseTerminalColor('blue'), null);
        equal(parseTerminalColor(null), null);
    },
    'default is more see-through than the old 29%': () => {
        const pct = transparencyPercent(resolveTokens({}).tokens);
        equal(pct, 40);
        ok(pct > 29);
    },
    'opacity slider maps to profile transparency': () => {
        equal(transparencyPercent(resolveTokens(opts({terminalAlpha: 1})).tokens), 0);
        equal(transparencyPercent(resolveTokens(opts({terminalAlpha: 0.75})).tokens), 25);
        equal(transparencyPercent(resolveTokens(opts({terminalAlpha: 0})).tokens), 70, 'clamped to min 0.3');
    },
    'focused window gets a deep shadow with a light rim': () => {
        equal(shadowOf(css(), 'terminal-window decoration {'),
            '0 10px 30px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.16)');
    },
    'unfocused window shadow is lighter, with a transparent copy of the focused one': () => {
        equal(shadowOf(css(), 'terminal-window decoration:backdrop'),
            '0 10px 30px transparent, 0 6px 18px rgba(0, 0, 0, 0.36), 0 0 0 1px rgba(255, 255, 255, 0.096)');
    },
    'shadow extents: offset, blur and spread per side, union of layers': () => {
        equal(JSON.stringify(shadowExtents('0 10px 30px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.16)')),
            JSON.stringify({top: 20, right: 30, bottom: 40, left: 30}));
        equal(JSON.stringify(shadowExtents('inset 0 1px rgba(255, 255, 255, 0.16)')),
            JSON.stringify({top: 0, right: 0, bottom: 0, left: 0}), 'inset layers take no room');
        equal(JSON.stringify(shadowExtents('none')), JSON.stringify({top: 0, right: 0, bottom: 0, left: 0}));
    },
    'focus change never changes the window size (default, eco, high)': () => {
        for (const profile of ['balanced', 'eco', 'high']) {
            const out = css({profile});
            equal(JSON.stringify(shadowExtents(shadowOf(out, 'terminal-window decoration:backdrop'))),
                JSON.stringify(shadowExtents(shadowOf(out, 'terminal-window decoration {'))), profile);
        }
    },
    'focus change never changes the window size for any shadow slider value': () => {
        for (const blur of [0, 1, 7, 18, 30, 48]) {
            for (const offset of [0, 3, 10, 24]) {
                for (const alpha of [0, 0.05, 0.6, 0.9]) {
                    const out = css(opts({terminalShadowBlur: blur, terminalShadowOffsetY: offset, terminalShadowAlpha: alpha}));
                    const focused = shadowExtents(shadowOf(out, 'terminal-window decoration {'));
                    const unfocused = shadowExtents(shadowOf(out, 'terminal-window decoration:backdrop'));
                    equal(JSON.stringify(unfocused), JSON.stringify(focused), `blur ${blur} offset ${offset} alpha ${alpha}`);
                }
            }
        }
    },
    'unfocused rules change only colours, never sizes': () => {
        const sizing = /\b(padding|margin|border-width|border(?:-(?:top|right|bottom|left))?\s*:\s*\d|min-height|min-width|font-size|font\s*:)/;
        const out = css();
        for (const block of out.split('}')) {
            const [selectors, body = ''] = block.split('{');
            if (selectors.includes(':backdrop'))
                ok(!sizing.test(body), `size property in a :backdrop rule: ${selectors.trim()}`);
        }
    },
    'zero shadow keeps only the rim': () => {
        equal(shadowOf(css(opts({terminalShadowAlpha: 0})), 'terminal-window decoration {'),
            '0 0 0 1px rgba(255, 255, 255, 0.16)');
    },
    'eco profile softens the shadow': () => {
        equal(shadowOf(css({profile: 'eco'}), 'terminal-window decoration {'),
            '0 10px 12px rgba(0, 0, 0, 0.35), 0 0 0 1px rgba(255, 255, 255, 0.16)');
    },
    'title bar is glass in the profile colour, lit at the top': () => {
        const bar = ruleOf(css(), 'terminal-window .titlebar');
        ok(bar.includes('rgba(37, 37, 37, 0.72))'), 'bottom = profile colour at bar opacity');
        ok(bar.includes('background-color: transparent;'));
        ok(bar.includes('border-radius: 12px 12px 0 0;'));
        ok(bar.includes('terminal-window headerbar:backdrop'), 'backdrop keeps the glass');
    },
    'a different profile colour changes the glass colour': () => {
        ok(css({}, '#1e1e2e').includes('rgba(30, 30, 46, 0.72)'));
    },
    'menubar and tabs share the bar tint': () => {
        const strip = ruleOf(css(), 'terminal-window menubar');
        ok(strip.includes('terminal-window notebook > header'));
        ok(strip.includes('background-color: rgba(37, 37, 37, 0.72);'));
    },
    'maximized, tiled and fullscreen windows lose radius and shadow': () => {
        const out = css();
        for (const s of ['maximized', 'fullscreen', 'tiled', 'tiled-left'])
            ok(out.includes(`terminal-window.${s} decoration`), s);
        ok(/terminal-window\.tiled-right decoration \{\n {2}box-shadow: none;/.test(out));
    },
    'title text stays AA-readable over a white backdrop': () => {
        const t = resolveTokens({}).tokens;
        const behind = compositeOver(BG, t.terminalBarAlpha, '#ffffff');
        ok(contrastRatio(t.colorText, behind) >= 4.5, `${contrastRatio(t.colorText, behind)}`);
    },
    'window frame is rounded on all four corners': () => {
        ok(ruleOf(css(), 'terminal-window decoration {').includes('border-radius: 12px;'));
    },
    'title bar buttons are glass, not theme-filled': () => {
        const btn = ruleOf(css(), 'terminal-window .titlebar button');
        ok(btn.includes('background-color: rgba(255, 255, 255, 0.06);'));
        ok(btn.includes('background-image: none;'));
        ok(css().includes('terminal-window headerbar button:hover'));
    },
    'corner uniforms map the frame inside the buffer': () => {
        const t = resolveTokens({}).tokens;
        const u = cornerUniforms(t, {x: 130, y: 90, width: 800, height: 500}, {x: 100, y: 70, width: 860, height: 560});
        equal(u.enabled, true);
        equal(JSON.stringify(u.bounds), '[30,20,830,520]');
        equal(JSON.stringify(u.size), '[860,560]');
        equal(u.radius, 12);
        equal(u.rimAlpha, 0.16);
        equal(u.cornerShadow, undefined, 'no shadow is painted at the bottom');
        equal(u.fade, 40, 'side shadow fades over offset + blur');
    },
    'corner effect is off for flat windows and zero radius': () => {
        const t = resolveTokens({}).tokens;
        const r = {x: 0, y: 0, width: 400, height: 300};
        equal(cornerUniforms(t, r, r, {flat: true}).enabled, false);
        equal(cornerUniforms(resolveTokens(opts({radiusTerminal: 0})).tokens, r, r).enabled, false);
    },
    'unfocused corners use the lighter shadow and rim': () => {
        const t = resolveTokens({}).tokens;
        const r = {x: 0, y: 0, width: 400, height: 300};
        const u = cornerUniforms(t, r, r, {focused: false});
        ok(Math.abs(u.rimAlpha - 0.096) < 1e-9);
        equal(u.fade, 24);
    },
    'corner radius never exceeds half the window': () => {
        const t = resolveTokens({}).tokens;
        const r = {x: 0, y: 0, width: 16, height: 10};
        equal(cornerUniforms(t, r, r).radius, 5);
        equal(cornerUniforms(t, r, r).fade, 10, 'fade never exceeds the window');
    },
    'import block is added once and removed cleanly': () => {
        const user = '@define-color accent_color #c2c1ff;\n\n@import "thunar.css";\n';
        const added = withImportBlock(user);
        ok(added.startsWith(user), 'user content kept');
        ok(added.includes(`@import url("${CSS_FILE_NAME}");`));
        equal(withImportBlock(added), added, 'idempotent');
        equal(withoutImportBlock(added), user, 'round trip');
        equal(withoutImportBlock(user), user, 'no block: unchanged');
    },
    'import block on an empty or unterminated file': () => {
        equal(withoutImportBlock(withImportBlock('')), '');
        equal(withoutImportBlock(withImportBlock('a {}')), 'a {}\n');
    },
};
