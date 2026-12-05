import {parseTerminalColor, terminalGtkCss, transparencyPercent} from './css.js';
import {installCss, uninstallCss} from './gtkFiles.js';
import {TerminalCorners} from './corners.js';
import {
    openDefaultProfile, readTransparency, writeTransparency, isTransparencyState, readBackgroundColor,
} from './profile.js';

const SAVED_KEY = 'terminal-saved-profile';

/**
 * GNOME Terminal glass (docs/decisions/ADR-006). Terminal is a separate GTK 3 process:
 *  - the default profile's background transparency follows terminalAlpha (live in open
 *    windows). The user's previous values are stored in SAVED_KEY first and written back
 *    on disable; a stored value that survived a crash is restored, never overwritten.
 *  - GTK CSS for the window frame (title bar, tabs, corners, shadow) goes to our own file,
 *    imported from ~/.config/gtk-3.0/gtk.css by a marked block. GTK reads it at app start.
 *  - the bottom corners are rounded from the shell (corners.js): GTK cannot clip them.
 * Colours: the profile's own background colour, so the original colour scheme is kept.
 */
export class TerminalModule {
    #settings = null;
    #log = null;
    #profile = null;
    #installed = false;
    #corners = null;

    enable({settings, theme, scope, log}) {
        this.#settings = settings;
        this.#log = log;

        this.#profile = openDefaultProfile();
        if (this.#profile) {
            this.#saveOriginal();
            for (const key of ['background-color', 'use-theme-colors'])
                scope.connect(this.#profile.settings, `changed::${key}`, () => this.#apply(theme.tokens));
        } else {
            log.warn('no GNOME Terminal profile found; only the GTK window style is applied');
        }

        this.#corners = new TerminalCorners(log);
        this.#corners.enable(theme.tokens);

        const listener = theme.subscribe(tokens => this.#apply(tokens));
        scope.add(() => theme.unsubscribe(listener));
        this.#apply(theme.tokens);
    }

    disable() {
        this.#corners?.disable();
        this.#corners = null;
        if (this.#installed) {
            try {
                uninstallCss();
            } catch (e) {
                this.#log?.error(`could not remove the Terminal GTK style: ${e.message}`);
            }
            this.#installed = false;
        }
        if (this.#profile)
            this.#restoreOriginal();
        this.#profile = null;
        this.#settings = null;
        this.#log = null;
    }

    #apply(tokens) {
        if (!tokens)
            return;
        if (this.#profile) {
            writeTransparency(this.#profile.settings, {
                useTransparentBackground: true,
                useThemeTransparency: false,
                transparencyPercent: transparencyPercent(tokens),
            });
        }
        const color = this.#profile ? readBackgroundColor(this.#profile.settings) : null;
        const bg = parseTerminalColor(color) ?? tokens.colorSurface;
        installCss(terminalGtkCss(tokens, bg));
        this.#installed = true;
        this.#corners?.setTokens(tokens);
    }

    #readSaved() {
        try {
            const saved = JSON.parse(this.#settings.get_string(SAVED_KEY) || 'null');
            if (saved?.uuid === this.#profile.uuid && isTransparencyState(saved.state))
                return saved.state;
        } catch (e) {
            this.#log.warn(`ignoring unreadable ${SAVED_KEY}: ${e.message}`);
        }
        return null;
    }

    #saveOriginal() {
        if (this.#readSaved())
            return; // Left over from a session that ended without disable(): keep the real original.
        const saved = {uuid: this.#profile.uuid, state: readTransparency(this.#profile.settings)};
        this.#settings.set_string(SAVED_KEY, JSON.stringify(saved));
    }

    #restoreOriginal() {
        const state = this.#readSaved();
        if (state)
            writeTransparency(this.#profile.settings, state);
        this.#settings.set_string(SAVED_KEY, '');
    }
}
