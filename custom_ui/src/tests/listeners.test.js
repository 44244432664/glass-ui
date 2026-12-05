import {Listeners} from '../extension/lib/core/listeners.js';
import {deepEqual, equal} from './assert.js';

export const tests = {
    'add + emit passes args': () => {
        const l = new Listeners();
        const got = [];
        l.add((a, b) => got.push([a, b]));
        l.emit(1, 'x');
        deepEqual(got, [[1, 'x']]);
    },
    'remove stops calls': () => {
        const l = new Listeners();
        let n = 0;
        const id = l.add(() => n++);
        l.emit();
        l.remove(id);
        l.emit();
        equal(n, 1);
    },
    'clear stops all': () => {
        const l = new Listeners();
        let n = 0;
        l.add(() => n++);
        l.add(() => n++);
        l.clear();
        l.emit();
        equal(n, 0);
    },
    'remove inside emit does not throw': () => {
        const l = new Listeners();
        let n = 0;
        const id = l.add(() => {
            n++;
            l.remove(id);
        });
        l.add(() => n++);
        l.emit();
        l.emit();
        equal(n, 3);
    },
};
