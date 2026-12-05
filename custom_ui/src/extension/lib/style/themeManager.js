import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import St from 'gi://St';
import {resolveTokens} from '../theme/resolve.js';
import {Listeners} from '../core/listeners.js';
import {Scope} from '../core/scope.js';
import {createLogger} from '../core/logger.js';

const THEME_KEYS = new Set(['quality-profile', 'active-preset', 'user-presets', 'token-overrides']);
const CACHE_DIR_NAME = 'ubuntu-glass';
const FILE_PREFIX = 'theme-';

function currentTheme() {
    // Always fetch fresh: the shell replaces the theme object on reload.
    return St.ThemeContext.get_for_stage(global.stage).get_theme();
}

/**
 * Builds one stylesheet from module fragments and loads it (docs/decisions/ADR-002).
 * Modules call setFragment(id, tokens => cssText) / removeFragment(id), and may
 * subscribe(tokens => ...) for values they need outside CSS.
 */
export class ThemeManager {
    #settings;
    #scope = null;
    #fragments = new Map();
    #listeners = new Listeners();
    #tokens = null;
    #cacheDir = '';
    #file = null;
    #hash = '';
    #idleId = 0;
    #log = createLogger('theme');

    constructor(settings) {
        this.#settings = settings;
    }

    get tokens() {
        return this.#tokens;
    }

    enable() {
        this.#scope = new Scope(this.#log);
        this.#cacheDir = GLib.build_filenamev([GLib.get_user_cache_dir(), CACHE_DIR_NAME]);
        GLib.mkdir_with_parents(this.#cacheDir, 0o700);
        this.#deleteOwnFiles();

        this.#scope.connect(this.#settings, 'changed', (_s, key) => {
            if (THEME_KEYS.has(key))
                this.#invalidate();
        });
        this.#scope.connect(St.Settings.get(), 'notify::enable-animations', () => this.#invalidate());
        this.#scope.connect(St.ThemeContext.get_for_stage(global.stage), 'changed',
            () => this.#ensureLoaded());

        this.#recompute();
        this.#apply();
    }

    disable() {
        this.#scope?.dispose();
        this.#scope = null;
        this.#idleId = 0;
        if (this.#file) {
            currentTheme().unload_stylesheet(this.#file);
            this.#deleteFile(this.#file);
        }
        this.#file = null;
        this.#hash = '';
        this.#fragments.clear();
        this.#listeners.clear();
        this.#tokens = null;
    }

    setFragment(id, fragmentFn) {
        this.#fragments.set(id, fragmentFn);
        this.#queueApply();
    }

    removeFragment(id) {
        if (this.#fragments.delete(id))
            this.#queueApply();
    }

    subscribe(fn) {
        return this.#listeners.add(fn);
    }

    unsubscribe(id) {
        this.#listeners.remove(id);
    }

    #invalidate() {
        this.#recompute();
        this.#listeners.emit(this.#tokens);
        this.#queueApply();
    }

    #recompute() {
        const s = this.#settings;
        const {tokens, warnings} = resolveTokens({
            presetId: s.get_string('active-preset'),
            userPresetsJson: s.get_string('user-presets'),
            profile: s.get_string('quality-profile'),
            overridesJson: s.get_string('token-overrides'),
            reducedMotion: !St.Settings.get().enable_animations,
        });
        for (const w of warnings)
            this.#log.warn(w);
        this.#tokens = tokens;
    }

    #queueApply() {
        if (this.#idleId || !this.#scope)
            return;
        this.#idleId = this.#scope.idle(() => {
            this.#idleId = 0;
            this.#apply();
            return GLib.SOURCE_REMOVE;
        });
    }

    #apply() {
        const parts = [
            '/* ubuntu-glass: generated, do not edit (docs/decisions/ADR-002). */',
            `/* tokens: ${JSON.stringify(this.#tokens)} */`,
        ];
        for (const [id, fragmentFn] of this.#fragments) {
            try {
                parts.push(`/* ${id} */\n${fragmentFn(this.#tokens)}`);
            } catch (e) {
                this.#log.error(`fragment ${id} failed: ${e}`);
            }
        }
        const css = parts.join('\n');
        const hash = GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, css, -1).slice(0, 16);
        if (hash === this.#hash)
            return;

        const file = Gio.File.new_for_path(
            GLib.build_filenamev([this.#cacheDir, `${FILE_PREFIX}${hash}.css`]));
        file.replace_contents(new TextEncoder().encode(css), null, false,
            Gio.FileCreateFlags.REPLACE_DESTINATION, null);
        try {
            currentTheme().load_stylesheet(file);
        } catch (e) {
            this.#log.error(`stylesheet rejected, keeping previous one: ${e.message}`);
            this.#deleteFile(file);
            return;
        }
        const old = this.#file;
        this.#file = file;
        this.#hash = hash;
        if (old) {
            currentTheme().unload_stylesheet(old);
            this.#deleteFile(old);
        }
    }

    // Called on theme context 'changed'. Only re-load if our sheet went missing:
    // load_stylesheet itself emits 'changed', so reloading blindly would loop.
    #ensureLoaded() {
        if (!this.#file)
            return;
        const loaded = currentTheme().get_custom_stylesheets().some(f => f.equal(this.#file));
        if (loaded)
            return;
        this.#log.debug('stylesheet missing after theme change; loading again');
        currentTheme().load_stylesheet(this.#file);
    }

    #deleteFile(file) {
        try {
            file.delete(null);
        } catch (e) {
            this.#log.debug(`could not delete ${file.get_path()}: ${e.message}`);
        }
    }

    // Remove leftovers from a crashed session. Only our own theme-*.css files.
    #deleteOwnFiles() {
        const dir = Gio.File.new_for_path(this.#cacheDir);
        const children = dir.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
        let info;
        while ((info = children.next_file(null))) {
            const name = info.get_name();
            if (name.startsWith(FILE_PREFIX) && name.endsWith('.css'))
                this.#deleteFile(dir.get_child(name));
        }
        children.close(null);
    }
}
