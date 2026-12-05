import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {Compat} from './lib/compat/index.js';
import {ModuleManager} from './lib/core/moduleManager.js';
import {MODULES} from './lib/core/registry.js';
import {ThemeManager} from './lib/style/themeManager.js';

export default class UbuntuGlassExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._compat = new Compat();
        this._compat.enable();
        this._theme = new ThemeManager(this._settings);
        this._theme.enable();
        this._modules = new ModuleManager(MODULES, {
            settings: this._settings,
            theme: this._theme,
            compat: this._compat,
        });
        this._modules.enable();
    }

    disable() {
        this._modules?.disable();
        this._modules = null;
        this._theme?.disable();
        this._theme = null;
        this._compat?.disable();
        this._compat = null;
        this._settings = null;
    }
}
