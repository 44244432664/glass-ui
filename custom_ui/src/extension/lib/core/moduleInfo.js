// One entry per feature module. settingsKey MUST exist in the schema
// (a missing key crashes the shell); src/tests/moduleInfo.test.js checks this.
// requires: compat feature ids (see lib/compat/index.js) that must be available.
export const MODULE_INFO = [
    {
        id: 'dock',
        settingsKey: 'module-dock',
        title: 'Dock',
        description: 'Glass capsule look for Ubuntu Dock',
        requires: ['ubuntuDock'],
    },
    {
        id: 'panel',
        settingsKey: 'module-panel',
        title: 'Top bar',
        description: 'Floating glass top bar',
        requires: ['panel'],
    },
    {
        id: 'switcher',
        settingsKey: 'module-switcher',
        title: 'Window switcher',
        description: 'Glass look for the Alt+Tab and Super+Tab popup',
        requires: [],
    },
    {
        id: 'terminal',
        settingsKey: 'module-terminal',
        title: 'Terminal',
        description: 'Dark glass for GNOME Terminal: see-through background, glass title bar, deeper shadow',
        requires: [],
    },
    {
        id: 'popups',
        settingsKey: 'module-popups',
        title: 'Liquid popups',
        description: 'Top-bar menus pour out of the bar and settle with a soft elastic motion',
        requires: ['popups'],
    },
];
