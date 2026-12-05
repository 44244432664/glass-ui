import St from 'gi://St';
import {PanelBackground} from './background.js';
import {panelCss} from './css.js';

/** Floating top bar: transparent full-size panel + glass capsule behind it (ADR-005). */
export class PanelModule {
    enable({theme, compat, scope}) {
        const panel = compat.get('panel');
        const background = new PanelBackground({panelBox: panel.panelBox, uiGroup: panel.uiGroup});
        scope.add(() => background.disable());
        background.enable();

        const applyInsets = tokens => background.setInsets(tokens.panelGapX, tokens.panelGap);
        applyInsets(theme.tokens);
        const listener = theme.subscribe(applyInsets);
        scope.add(() => theme.unsubscribe(listener));
        scope.connect(St.ThemeContext.get_for_stage(global.stage), 'notify::scale-factor',
            () => applyInsets(theme.tokens));

        theme.setFragment('panel', panelCss);
    }

    disable() {
        // Everything is registered in the scope; ModuleManager removes the fragment.
    }
}
