import {Scope} from './scope.js';
import {createLogger} from './logger.js';

/**
 * Starts and stops feature modules according to their settings toggle and
 * compat availability. A module that throws in enable() is disposed and stays
 * off until its toggle changes. ctx: {settings, theme?, compat?}.
 */
export class ModuleManager {
    #defs;
    #ctx;
    #running = new Map();
    #failed = new Set();
    #scope = null;
    #compatListener = 0;
    #log = createLogger('modules');

    constructor(defs, ctx) {
        this.#defs = defs;
        this.#ctx = ctx;
    }

    enable() {
        this.#scope = new Scope(this.#log);
        const schema = this.#ctx.settings.settings_schema;
        for (const def of this.#defs) {
            if (!schema.has_key(def.settingsKey)) {
                this.#log.error(`schema has no key ${def.settingsKey}; module ${def.id} stays off`);
                this.#failed.add(def.id);
            }
        }
        this.#scope.connect(this.#ctx.settings, 'changed', (_settings, key) => {
            const def = this.#defs.find(d => d.settingsKey === key);
            if (!def || !schema.has_key(key))
                return;
            this.#failed.delete(def.id);
            this.sync();
        });
        if (this.#ctx.compat) {
            this.#compatListener = this.#ctx.compat.subscribe(() => this.sync());
            this.#scope.add(() => this.#ctx.compat.unsubscribe(this.#compatListener));
        }
        this.sync();
        this.#log.log(`enabled; running: ${[...this.#running.keys()].join(', ') || 'none'}`);
    }

    disable() {
        for (const id of [...this.#running.keys()].reverse())
            this.#stop(id);
        this.#failed.clear();
        this.#scope?.dispose();
        this.#scope = null;
        this.#log.log('disabled');
    }

    sync() {
        for (const def of this.#defs) {
            const want = this.#wanted(def);
            const on = this.#running.has(def.id);
            if (want && !on)
                this.#start(def);
            else if (!want && on)
                this.#stop(def.id);
        }
    }

    #wanted(def) {
        if (this.#failed.has(def.id))
            return false;
        if (!this.#ctx.settings.get_boolean(def.settingsKey))
            return false;
        return (def.requires ?? []).every(req => this.#ctx.compat?.isAvailable(req) ?? false);
    }

    #start(def) {
        const log = createLogger(def.id);
        const scope = new Scope(log);
        let module = null;
        try {
            module = def.create();
            module.enable({...this.#ctx, scope, log});
            this.#running.set(def.id, {module, scope});
            log.debug('enabled');
        } catch (e) {
            log.error(`enable failed; module stays off: ${e}`);
            console.error(e);
            try {
                module?.disable();
            } catch (e2) {
                log.warn(`disable after failed enable also failed: ${e2}`);
            }
            scope.dispose();
            this.#ctx.theme?.removeFragment(def.id);
            this.#failed.add(def.id);
        }
    }

    #stop(id) {
        const entry = this.#running.get(id);
        this.#running.delete(id);
        try {
            entry.module.disable();
        } catch (e) {
            createLogger(id).error(`disable failed: ${e}`);
        }
        entry.scope.dispose();
        this.#ctx.theme?.removeFragment(id);
    }
}
