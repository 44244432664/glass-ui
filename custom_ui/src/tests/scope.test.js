import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import {Scope} from '../extension/lib/core/scope.js';
import {deepEqual, equal, ok, throws} from './assert.js';

function iterate(times = 5) {
    const ctx = GLib.MainContext.default();
    for (let i = 0; i < times; i++)
        ctx.iteration(false);
}

export const tests = {
    'cleanups run newest first': () => {
        const s = new Scope();
        const order = [];
        s.add(() => order.push(1));
        s.add(() => order.push(2));
        s.add(() => order.push(3));
        s.dispose();
        deepEqual(order, [3, 2, 1]);
    },
    'add after dispose throws': () => {
        const s = new Scope();
        s.dispose();
        throws(() => s.add(() => {}));
    },
    'dispose twice is a no-op': () => {
        const s = new Scope();
        let n = 0;
        s.add(() => n++);
        s.dispose();
        s.dispose();
        equal(n, 1);
        ok(s.disposed);
    },
    'throwing cleanup does not stop the others': () => {
        const warnings = [];
        const s = new Scope({warn: m => warnings.push(m), error: () => {}});
        let n = 0;
        s.add(() => n++);
        s.add(() => {
            throw new Error('boom');
        });
        s.add(() => n++);
        s.dispose();
        equal(n, 2);
        equal(warnings.length, 1);
    },
    'idle does not run after dispose': () => {
        const s = new Scope();
        let called = false;
        s.idle(() => {
            called = true;
            return GLib.SOURCE_REMOVE;
        });
        s.dispose();
        iterate();
        equal(called, false);
    },
    'idle runs once and later dispose is clean': () => {
        const s = new Scope();
        let n = 0;
        s.idle(() => {
            n++;
            return GLib.SOURCE_REMOVE;
        });
        iterate();
        equal(n, 1);
        // The finished source was dropped from the ledger, so this must not
        // call GLib.Source.remove() on it (which would log a critical).
        s.dispose();
    },
    'removeSource twice is safe': () => {
        const s = new Scope();
        let called = false;
        const id = s.timeout(10000, () => {
            called = true;
            return GLib.SOURCE_REMOVE;
        });
        s.removeSource(id);
        s.removeSource(id);
        s.dispose();
        equal(called, false);
    },
    'connect is disconnected on dispose': () => {
        const s = new Scope();
        const a = new Gio.SimpleAction({name: 'x'});
        let n = 0;
        s.connect(a, 'notify::enabled', () => n++);
        a.enabled = false;
        s.dispose();
        a.enabled = true;
        equal(n, 1);
    },
};
