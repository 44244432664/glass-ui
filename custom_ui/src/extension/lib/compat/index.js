import {Listeners} from '../core/listeners.js';
import {createLogger} from '../core/logger.js';
import {warnIfUntested} from './shell.js';
import {UbuntuDockAdapter} from './ubuntuDock.js';
import {PanelAdapter} from './panel.js';
import {PopupsAdapter} from './popups.js';

/** Feature ids: 'ubuntuDock', 'panel', 'popups'. Used by MODULE_INFO[].requires. */
export class Compat {
    #listeners = new Listeners();
    #adapters = new Map();
    #log = createLogger('compat');

    enable() {
        warnIfUntested(this.#log);
        this.#adapters.set('ubuntuDock', new UbuntuDockAdapter(() => this.#listeners.emit(), this.#log));
        this.#adapters.set('panel', new PanelAdapter());
        this.#adapters.set('popups', new PopupsAdapter());
        for (const adapter of this.#adapters.values())
            adapter.enable();
    }

    disable() {
        for (const adapter of this.#adapters.values())
            adapter.disable();
        this.#adapters.clear();
        this.#listeners.clear();
    }

    isAvailable(featureId) {
        return this.#adapters.get(featureId)?.available ?? false;
    }

    get(featureId) {
        return this.#adapters.get(featureId) ?? null;
    }

    subscribe(fn) {
        return this.#listeners.add(fn);
    }

    unsubscribe(id) {
        this.#listeners.remove(id);
    }
}
