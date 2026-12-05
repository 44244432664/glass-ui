import GLib from 'gi://GLib';
import GObject from 'gi://GObject';

/**
 * Cleanup ledger. Everything a module creates is registered here and undone,
 * newest first, by dispose(). See docs/architecture.md §3.
 */
export class Scope {
    #cleanups = [];
    #sources = new Set();
    #disposed = false;
    #log;

    constructor(log = null) {
        this.#log = log;
    }

    get disposed() {
        return this.#disposed;
    }

    /** Register any cleanup function. */
    add(fn) {
        if (this.#disposed)
            throw new Error('Scope already disposed');
        this.#cleanups.push(fn);
    }

    /** obj.connect() that is disconnected on dispose (skipped if obj was destroyed). */
    connect(obj, signal, handler) {
        const id = obj.connect(signal, handler);
        let alive = true;
        let destroyId = 0;
        if (obj instanceof GObject.Object &&
            GObject.signal_lookup('destroy', obj.constructor.$gtype)) {
            destroyId = obj.connect('destroy', () => {
                alive = false;
            });
        }
        this.add(() => {
            if (!alive)
                return;
            obj.disconnect(id);
            if (destroyId)
                obj.disconnect(destroyId);
        });
        return id;
    }

    /** GLib.idle_add that is removed on dispose. callback returns GLib.SOURCE_REMOVE/CONTINUE. */
    idle(callback, priority = GLib.PRIORITY_DEFAULT_IDLE) {
        const id = GLib.idle_add(priority, () => this.#runSource(id, callback));
        this.#sources.add(id);
        return id;
    }

    /** GLib.timeout_add (milliseconds) that is removed on dispose. */
    timeout(ms, callback) {
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => this.#runSource(id, callback));
        this.#sources.add(id);
        return id;
    }

    /** Cancel a source created by idle()/timeout() early. Safe to call twice. */
    removeSource(id) {
        if (this.#sources.delete(id))
            GLib.Source.remove(id);
    }

    /** add_style_class_name() that is undone on dispose. */
    addStyleClass(actor, name) {
        actor.add_style_class_name(name);
        this.add(() => actor.remove_style_class_name(name));
    }

    /** Destroy this actor on dispose. Returns the actor. */
    adopt(actor) {
        this.add(() => actor.destroy());
        return actor;
    }

    dispose() {
        if (this.#disposed)
            return;
        this.#disposed = true;
        for (const id of this.#sources)
            GLib.Source.remove(id);
        this.#sources.clear();
        while (this.#cleanups.length) {
            const fn = this.#cleanups.pop();
            try {
                fn();
            } catch (e) {
                this.#log?.warn(`cleanup failed: ${e.message}`);
            }
        }
    }

    #runSource(id, callback) {
        let keep = false;
        try {
            keep = callback() === GLib.SOURCE_CONTINUE;
        } catch (e) {
            this.#log?.error(e);
        }
        if (!keep)
            this.#sources.delete(id);
        return keep ? GLib.SOURCE_CONTINUE : GLib.SOURCE_REMOVE;
    }
}
