import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';
import {buildGeneralPage} from './lib/prefs/generalPage.js';
import {buildModulesPage} from './lib/prefs/modulesPage.js';
import {buildPresetsPage} from './lib/prefs/presetsPage.js';
import {buildAppearancePage} from './lib/prefs/appearancePage.js';

export default class UbuntuGlassPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        const settings = this.getSettings();
        window._settings = settings;
        const cleanups = [];
        window.add(buildGeneralPage(settings, cleanups));
        window.add(buildModulesPage(settings));
        window.add(buildAppearancePage(settings, cleanups));
        window.add(buildPresetsPage(settings, window, cleanups));
        window.connect('close-request', () => {
            for (const fn of cleanups.splice(0).reverse())
                fn();
            window._settings = null;
            return false;
        });
    }
}
