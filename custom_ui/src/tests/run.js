import System from 'system';
import * as listeners from './listeners.test.js';
import * as scope from './scope.test.js';
import * as moduleInfo from './moduleInfo.test.js';
import * as tokens from './tokens.test.js';
import * as color from './color.test.js';
import * as resolve from './resolve.test.js';
import * as css from './css.test.js';
import * as presets from './presets.test.js';
import * as dockCss from './dockCss.test.js';
import * as panelCss from './panelCss.test.js';
import * as presetIO from './presetIO.test.js';
import * as surfaces from './surfaces.test.js';
import * as switcherCss from './switcherCss.test.js';
import * as terminalCss from './terminalCss.test.js';
import * as popupMotion from './popupMotion.test.js';

// Add new suites here.
const suites = {listeners, scope, moduleInfo, tokens, color, resolve, css, presets, dockCss, panelCss, presetIO, surfaces, switcherCss, terminalCss, popupMotion};

let passed = 0;
let failed = 0;
for (const [suite, mod] of Object.entries(suites)) {
    for (const [name, fn] of Object.entries(mod.tests)) {
        try {
            fn();
            passed++;
            print(`ok    ${suite}: ${name}`);
        } catch (e) {
            failed++;
            printerr(`FAIL  ${suite}: ${name}\n      ${e.message}`);
        }
    }
}
print(`${passed} passed, ${failed} failed`);
System.exit(failed ? 1 : 0);
