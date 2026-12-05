import {switcherCss} from './css.js';

/**
 * Alt+Tab / Super+Tab switcher: contributes CSS only. The popups are created fresh each
 * time a shortcut is pressed and pick up the current stylesheet, so there is nothing to
 * patch or undo in the shell.
 */
export class SwitcherModule {
    enable({theme}) {
        theme.setFragment('switcher', switcherCss);
    }

    disable() {
        // ModuleManager removes the 'switcher' fragment; nothing else to undo.
    }
}
