// Every foreign selector / actor name we depend on. Ubuntu Dock v90 + Yaru (GNOME 46).
// If an update renames something, change it HERE only and note it in docs/compatibility.md.
export const ROOT = '#uiGroup'; // prefix: raises specificity above Yaru / Ubuntu Dock rules

export const UBUNTU_DOCK_UUID = 'ubuntu-dock@ubuntu.com';

export const DOCK = {
    containerName: 'dashtodockContainer',
    container: `${ROOT} #dashtodockContainer`,
    positions: ['bottom', 'top', 'left', 'right'],
    dash: '#dash',
    background: '.dash-background',
    item: '.dash-item-container',
    appIcon: '.overview-tile',
    showApps: '.show-apps',
    icon: '.overview-icon',
    runningDot: '.app-grid-running-dot',
    separator: '.dash-separator',
    running: '.running',
    focused: '.focused',
};

// Alt+Tab (window switcher) and Super+Tab (app switcher) popups, plus the window
// thumbnails list: all are SwitcherPopup.SwitcherList boxes added to Main.uiGroup (GNOME 46).
// Yaru paints the list and every .item-box nearly opaque, so both are restated here.
export const SWITCHER = {
    list: `${ROOT} .switcher-list`,
    item: '.item-box',
    separator: '.separator',
};

export const PANEL = {
    panel: `${ROOT} #panel`,
    button: '.panel-button',
    overviewPseudo: ':overview',
};

// Menus that slide down from the top bar (calendar, Quick Settings, wifi...). PanelMenu.Button
// gives their menu the 'panel-menu' class; the visible surface is the .popup-menu-content box.
// Yaru paints most widgets inside with OPAQUE greys, so each group below gets translucent
// fills. Our stylesheet outranks the theme whatever the specificity, so every state we
// keep (hover, checked, today...) must be restated by us (docs/compatibility.md).
export const PANEL_MENU = {
    content: `${ROOT} .panel-menu .popup-menu-content`,
    // Raised cards (calendar grid, events, notifications, Quick Settings submenus).
    cards: ['.calendar', '.datemenu-today-button', '.message', '.events-button',
        '.world-clocks-button', '.weather-button', '.quick-toggle-menu'],
    // Filled buttons: generic buttons (e.g. notifications "Clear"), round icon buttons,
    // Quick Settings toggles and their arrows.
    buttons: ['.button', '.icon-button', '.quick-toggle', '.quick-toggle-arrow'],
    // Buttons whose :checked state is the accent fill (an enabled Quick Settings toggle).
    toggles: ['.quick-toggle', '.quick-toggle-arrow'],
    // Flat buttons: calendar cells and headers, slider icons.
    flat: ['.calendar .calendar-day', '.calendar .calendar-day-heading',
        '.calendar .calendar-month-label', '.calendar .pager-button', '.icon-button.flat'],
    item: '.popup-menu-item',
    today: '.calendar .calendar-day.calendar-today',
    // Style class PanelMenu.Button puts on `menu.actor` (GNOME 46): the BoxPointer itself, or its
    // wrapper in Quick Settings (ADR-007).
    boxClass: 'panel-menu',
    // Our own water-drop actor under an opening menu (T-026); styled like the menu glass.
    dropClass: 'ubuntu-glass-popup-drop',
    drop: `${ROOT} .ubuntu-glass-popup-drop`,
};
