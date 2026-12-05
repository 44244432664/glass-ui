import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import {Scope} from '../core/scope.js';
import {cornerUniforms} from './css.js';

// GNOME Terminal ids: GTK application id / Wayland app_id, X11 WM_CLASS, server binary name.
const TERMINAL_IDS = new Set(['org.gnome.terminal', 'gnome-terminal', 'gnome-terminal-server']);
const EFFECT_NAME = 'ubuntu-glass-terminal-corners';

// Bottom of the window only (from `fade` above the frame's bottom edge down): GTK already
// rounds the title bar, and its shadow above that is kept.
//  - inside the rounded frame: the window, antialiased along the bottom arcs;
//  - past the arc inside the frame (Terminal's square background): cleared;
//  - outside the frame (GTK's shadow): smoothly faded out over `fade`, gone at and below
//    the bottom edge, so no shadow shows under the window or beside its bottom corners.
//    GTK's 1 px side rim is kept above the corner arcs;
//  - a 1 px light rim along the bottom edge and arcs (replaces GTK's ring there).
const DECLARATIONS = `
uniform vec4 bounds;
uniform vec2 size;
uniform float radius;
uniform float fade;
uniform float rim_alpha;
`;
const CODE = `
vec2 p = cogl_tex_coord_in[0].xy * size;
float dy = bounds.w - p.y;
if (dy < fade) {
    float top = bounds.w - radius;
    bool strip = p.y > top;
    vec2 c = vec2(clamp(p.x, bounds.x + radius, bounds.z - radius), min(p.y, top));
    float d = length(p - c) - radius;
    float inside = clamp(0.5 - d, 0.0, 1.0);
    bool inFrame = p.x >= bounds.x && p.x <= bounds.z && p.y <= bounds.w;
    float keep = inFrame ? 0.0 : (!strip && d < 1.0) ? 1.0 : smoothstep(0.0, fade, dy);
    float rim = strip ? clamp(1.0 - abs(d - 0.5), 0.0, 1.0) * rim_alpha : 0.0;
    vec4 outside = vec4(vec3(rim), rim) + cogl_color_out * keep * (1.0 - rim);
    cogl_color_out = cogl_color_out * inside + outside * (1.0 - inside);
}
`;
const CornersEffect = GObject.registerClass(
    class UbuntuGlassTerminalCornersEffect extends Shell.GLSLEffect {
        vfunc_build_pipeline() {
            this.add_glsl_snippet(Shell.SnippetHook.FRAGMENT, DECLARATIONS, CODE, false);
        }

        setUniforms(u) {
            const set = (name, values) =>
                this.set_uniform_float(this.get_uniform_location(name), values.length, values);
            set('bounds', u.bounds);
            set('size', u.size);
            set('radius', [u.radius]);
            set('fade', [u.fade]);
            set('rim_alpha', [u.rimAlpha]);
            this.queue_repaint();
        }
    });

function isTerminal(win) {
    const ids = [win.get_wm_class(), win.get_wm_class_instance(), win.get_gtk_application_id()];
    return ids.some(id => id && TERMINAL_IDS.has(id.toLowerCase()));
}

const isFlat = win => win.get_maximized() !== 0 || win.is_fullscreen();

/**
 * Rounds the bottom corners of GNOME Terminal windows from the shell and keeps the bottom
 * edge free of shadow. GTK 3 cannot clip Terminal's own square background to a curve. One offscreen effect per Terminal window,
 * switched off while maximized, tiled or fullscreen. Signals and timers only, no polling.
 */
export class TerminalCorners {
    #scope = null;
    #log;
    #tokens = null;
    #tracked = new Map(); // MetaWindow -> {effect, scope}

    constructor(log) {
        this.#log = log;
    }

    enable(tokens) {
        this.#scope = new Scope(this.#log);
        this.#tokens = tokens;
        this.#scope.connect(global.window_manager, 'map', (_wm, actor) => this.#track(actor));
        for (const actor of global.get_window_actors())
            this.#track(actor);
    }

    setTokens(tokens) {
        this.#tokens = tokens;
        for (const win of this.#tracked.keys())
            this.#update(win);
    }

    disable() {
        for (const {scope} of this.#tracked.values())
            scope.dispose();
        this.#tracked.clear();
        this.#scope?.dispose();
        this.#scope = null;
        this.#tokens = null;
    }

    #track(actor) {
        const win = actor?.meta_window;
        if (!win || this.#tracked.has(win) || !isTerminal(win))
            return;
        const scope = new Scope(this.#log);
        const effect = new CornersEffect();
        actor.add_effect_with_name(EFFECT_NAME, effect);
        let alive = true;
        scope.add(() => {
            if (alive)
                actor.remove_effect(effect);
        });
        this.#tracked.set(win, {effect, scope});

        const update = () => this.#update(win);
        for (const signal of ['size-changed', 'notify::maximized-horizontally',
            'notify::maximized-vertically', 'notify::fullscreen', 'notify::appears-focused'])
            scope.connect(win, signal, update);
        scope.connect(actor, 'destroy', () => {
            alive = false;
            this.#tracked.get(win)?.scope.dispose();
            this.#tracked.delete(win);
        });
        update();
    }

    #update(win) {
        const entry = this.#tracked.get(win);
        if (!entry || !this.#tokens)
            return;
        const u = cornerUniforms(this.#tokens, win.get_frame_rect(), win.get_buffer_rect(),
            {flat: isFlat(win), focused: win.appears_focused});
        entry.effect.enabled = u.enabled;
        if (u.enabled)
            entry.effect.setUniforms(u);
    }
}
