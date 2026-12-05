import {MODULE_INFO} from './moduleInfo.js';
import {DockModule} from '../dock/index.js';
import {PanelModule} from '../panel/index.js';
import {SwitcherModule} from '../switcher/index.js';
import {TerminalModule} from '../terminal/index.js';
import {PopupsModule} from '../popups/index.js';

// id -> () => module object with enable(ctx) and disable().
// Later tasks add one import + one line here.
const FACTORIES = {
    dock: () => new DockModule(),
    panel: () => new PanelModule(),
    switcher: () => new SwitcherModule(),
    terminal: () => new TerminalModule(),
    popups: () => new PopupsModule(),
};

// Only modules that have a factory are managed. Order = enable order.
export const MODULES = MODULE_INFO
    .filter(info => FACTORIES[info.id])
    .map(info => ({...info, create: FACTORIES[info.id]}));
