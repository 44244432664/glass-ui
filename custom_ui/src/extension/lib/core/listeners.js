// Minimal callback list. Used instead of GObject signals for our own plain classes.
export class Listeners {
    #next = 1;
    #fns = new Map();

    add(fn) {
        const id = this.#next++;
        this.#fns.set(id, fn);
        return id;
    }

    remove(id) {
        this.#fns.delete(id);
    }

    emit(...args) {
        for (const fn of [...this.#fns.values()])
            fn(...args);
    }

    clear() {
        this.#fns.clear();
    }
}
