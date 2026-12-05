import {parseHex, rgba, compositeOver, relativeLuminance, contrastRatio, stackOver} from '../extension/lib/theme/color.js';
import {deepEqual, equal, ok, throws} from './assert.js';

export const tests = {
    'black on white is 21:1': () => {
        ok(Math.abs(contrastRatio('#000000', '#ffffff') - 21) < 0.01);
    },
    'same colour is 1:1': () => {
        equal(contrastRatio('#336699', '#336699'), 1);
    },
    'contrast is symmetric': () => {
        equal(contrastRatio('#ffffff', '#123456'), contrastRatio('#123456', '#ffffff'));
    },
    'rgba formats': () => {
        equal(rgba('#ff0000', 0.5), 'rgba(255, 0, 0, 0.5)');
    },
    'rgba clamps and rounds alpha': () => {
        equal(rgba('#000000', 2), 'rgba(0, 0, 0, 1)');
        equal(rgba('#000000', -1), 'rgba(0, 0, 0, 0)');
        equal(rgba('#000000', 0.12345), 'rgba(0, 0, 0, 0.123)');
    },
    'rgba throws on a bad colour': () => {
        throws(() => rgba('red', 1));
    },
    'compositeOver half black on white': () => {
        equal(compositeOver('#000000', 0.5, '#ffffff'), '#808080');
    },
    'compositeOver full alpha is fg': () => {
        equal(compositeOver('#1b1d23', 1, '#ffffff'), '#1b1d23');
    },
    'parseHex rejects junk': () => {
        equal(parseHex('nope'), null);
        equal(parseHex('#12345'), null);
        equal(parseHex(42), null);
    },
    'parseHex is case-insensitive': () => {
        deepEqual(parseHex('#FfA0b1'), {r: 255, g: 160, b: 177});
    },
    'luminance endpoints': () => {
        equal(relativeLuminance('#000000'), 0);
        ok(Math.abs(relativeLuminance('#ffffff') - 1) < 1e-9);
    },
    'stackOver half white over half black': () => {
        deepEqual(stackOver('#ffffff', 0.5, '#000000', 0.5), {hex: '#aaaaaa', alpha: 0.75});
    },
    'stackOver opaque top hides the bottom': () => {
        deepEqual(stackOver('#123456', 1, '#ffffff', 0.7), {hex: '#123456', alpha: 1});
    },
    'stackOver over nothing is the top layer': () => {
        deepEqual(stackOver('#ffffff', 0.12, '#1b1d23', 0), {hex: '#ffffff', alpha: 0.12});
    },
};
