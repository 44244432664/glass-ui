import * as Main from 'resource:///org/gnome/shell/ui/main.js';

/** The top panel actors our panel module needs. */
export class PanelAdapter {
    #available = false;

    get available() {
        return this.#available;
    }

    enable() {
        this.#available = Boolean(Main.panel && Main.layoutManager.panelBox);
    }

    disable() {
        this.#available = false;
    }

    get panel() {
        return Main.panel;
    }

    get panelBox() {
        return Main.layoutManager.panelBox;
    }

    get uiGroup() {
        return Main.layoutManager.uiGroup;
    }
}
