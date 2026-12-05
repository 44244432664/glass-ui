import {dockCss} from './css.js';

/** Dock module: contributes CSS only (docs/decisions/ADR-001). */
export class DockModule {
    enable({theme, compat, log}) {
        theme.setFragment('dock', dockCss);
        // Diagnostic only: if Ubuntu Dock is active but no container exists, our selectors
        // are probably out of date (Ubuntu Dock update). The CSS is harmless either way.
        if (compat.get('ubuntuDock').containers().length === 0)
            log.warn('Ubuntu Dock is active but no dock container was found; check lib/compat/selectors.js');
    }

    disable() {
        // ModuleManager removes the 'dock' fragment; nothing else to undo.
    }
}
