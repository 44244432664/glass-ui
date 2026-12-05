import {px, ms, rule} from '../extension/lib/style/css.js';
import {equal} from './assert.js';

export const tests = {
    'rule with one selector': () => {
        equal(rule('#a', {'border-radius': px(4)}), '#a {\n  border-radius: 4px;\n}');
    },
    'rule with two selectors': () => {
        equal(rule(['#a', '#b .c'], {color: 'red', 'border-width': px(1)}),
            '#a,\n#b .c {\n  color: red;\n  border-width: 1px;\n}');
    },
    'rule skips undefined and null values': () => {
        equal(rule('#a', {color: undefined, 'margin-top': null, padding: '0'}), '#a {\n  padding: 0;\n}');
    },
    'px rounds': () => {
        equal(px(3.6), '4px');
        equal(px(0), '0px');
    },
    'ms rounds': () => {
        equal(ms(120.4), '120ms');
    },
};
