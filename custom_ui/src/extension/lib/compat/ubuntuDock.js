import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {UBUNTU_DOCK_UUID, DOCK} from './selectors.js';

/** Tracks whether Ubuntu Dock is active. Calls onChange() when that flips. */
export class UbuntuDockAdapter {
    #onChange;
    #log;
    #signalId = 0;
    #available = false;

    constructor(onChange, log) {
        this.#onChange = onChange;
        this.#log = log;
    }

    get available() {
        return this.#available;
    }

    enable() {
        this.#signalId = Main.extensionManager.connect('extension-state-changed', (_m, ext) => {
            if (ext?.uuid === UBUNTU_DOCK_UUID)
                this.#update();
        });
        this.#update();
    }

    disable() {
        if (this.#signalId)
            Main.extensionManager.disconnect(this.#signalId);
        this.#signalId = 0;
        this.#available = false;
    }

    /** Dock container actors currently on stage (one per monitor with a dock). */
    containers() {
        return Main.layoutManager.uiGroup.get_children()
            .filter(actor => actor.name === DOCK.containerName);
    }

    #update() {
        const now = Main.extensionManager.lookup(UBUNTU_DOCK_UUID)?.state === ExtensionState.ACTIVE;
        if (now === this.#available)
            return;
        this.#available = now;
        this.#log.debug(`Ubuntu Dock ${now ? 'active' : 'inactive'}`);
        this.#onChange();
    }
}
