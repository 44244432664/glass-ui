import St from 'gi://St';
import * as BoxPointer from 'resource:///org/gnome/shell/ui/boxpointer.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {PANEL_MENU} from './selectors.js';

// POPUP_ANIMATION_TIME in GNOME 46 ui/boxpointer.js (not exported). See ADR-007.
const GNOME_POPUP_MS = 150;

/** GNOME's BoxPointer internals used by the popups module. Nothing else may name them. */
export class PopupsAdapter {
    #available = false;

    get available() {
        return this.#available;
    }

    enable() {
        const proto = BoxPointer.BoxPointer?.prototype;
        const anim = BoxPointer.PopupAnimation;
        this.#available = typeof proto?.open === 'function' &&
            typeof proto?.close === 'function' &&
            anim?.NONE === 0 && anim?.SLIDE === 1 && anim?.FADE === 2;
    }

    disable() {
        this.#available = false;
    }

    /** The prototype whose open/close the popups module wraps. */
    get prototype() {
        return BoxPointer.BoxPointer.prototype;
    }

    get Animation() {
        return BoxPointer.PopupAnimation;
    }

    get closeLimitMs() {
        return GNOME_POPUP_MS;
    }

    /** True for top-bar menus: the class is on the BoxPointer, or on its parent (Quick Settings). */
    isPanelMenu(boxPointer) {
        return boxPointer.has_style_class_name(PANEL_MENU.boxClass) ||
            boxPointer.get_parent()?.has_style_class_name(PANEL_MENU.boxClass) === true;
    }

    /** The visible glass (menu.box, .popup-menu-content), or null. */
    glassOf(boxPointer) {
        return boxPointer.bin?.get_child() ?? null;
    }

    /** The top-bar button the menu belongs to, or null. */
    sourceActorOf(boxPointer) {
        return boxPointer._sourceActor ?? null;
    }

    /** Pivot y for a menu: its edge nearest the bar (0 = top edge). */
    barEdgeOf(boxPointer) {
        return boxPointer.arrowSide === St.Side.BOTTOM ? 1 : 0;
    }

    /** Logical px → physical px factor of the stage (HiDPI). */
    get scaleFactor() {
        return St.ThemeContext.get_for_stage(global.stage).scale_factor;
    }

    /**
     * Add `actor` to uiGroup just below the menu (the BoxPointer, or its wrapper in Quick
     * Settings: the menu's ancestor that is a child of uiGroup). False, and nothing added,
     * when the menu is not in uiGroup. The caller destroys the actor, which removes it.
     */
    addOverlayBelow(actor, boxPointer) {
        const uiGroup = Main.layoutManager.uiGroup;
        let top = boxPointer;
        while (top && top.get_parent() !== uiGroup)
            top = top.get_parent();
        if (!top)
            return false;
        uiGroup.insert_child_below(actor, top);
        return true;
    }

    /**
     * Where the water drop hangs (stage coords): x = centre of the button, y = its edge on the
     * menu's side (bottom for top-bar menus). Null when the menu has no source button.
     */
    dropAnchorOf(boxPointer) {
        const source = this.sourceActorOf(boxPointer);
        if (!source)
            return null;
        const [x, y] = source.get_transformed_position();
        const [width, height] = source.get_transformed_size();
        if (!Number.isFinite(x + y + width + height))
            return null;
        return {x: x + width / 2, y: this.barEdgeOf(boxPointer) === 1 ? y : y + height};
    }
}
