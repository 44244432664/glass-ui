import Gio from 'gi://Gio';

// GNOME Terminal's own GSettings (gnome-terminal 3.52). Looked up at runtime: if Terminal
// is not installed the schemas are missing and the profile part is skipped.
const LIST_SCHEMA = 'org.gnome.Terminal.ProfilesList';
const PROFILE_SCHEMA = 'org.gnome.Terminal.Legacy.Profile';
const profilePath = uuid => `/org/gnome/terminal/legacy/profiles:/:${uuid}/`;

// The only profile keys this extension writes. Everything else (colours, font, ...) is untouched.
const KEYS = {
    useTransparentBackground: 'use-transparent-background',
    useThemeTransparency: 'use-theme-transparency',
    transparencyPercent: 'background-transparency-percent',
};

function hasSchema(id) {
    return Gio.SettingsSchemaSource.get_default()?.lookup(id, true) !== null;
}

/** {uuid, settings} of the default Terminal profile, or null if there is none. */
export function openDefaultProfile() {
    if (!hasSchema(LIST_SCHEMA) || !hasSchema(PROFILE_SCHEMA))
        return null;
    const uuid = new Gio.Settings({schema_id: LIST_SCHEMA}).get_string('default');
    if (!/^[0-9a-f-]+$/i.test(uuid))
        return null;
    return {uuid, settings: new Gio.Settings({schema_id: PROFILE_SCHEMA, path: profilePath(uuid)})};
}

/** The transparency state we may change, as a plain object (stored to restore it later). */
export function readTransparency(settings) {
    return {
        useTransparentBackground: settings.get_boolean(KEYS.useTransparentBackground),
        useThemeTransparency: settings.get_boolean(KEYS.useThemeTransparency),
        transparencyPercent: settings.get_int(KEYS.transparencyPercent),
    };
}

/** Write a transparency state; keys that already hold the value are not written. */
export function writeTransparency(settings, state) {
    if (settings.get_boolean(KEYS.useTransparentBackground) !== state.useTransparentBackground)
        settings.set_boolean(KEYS.useTransparentBackground, state.useTransparentBackground);
    if (settings.get_boolean(KEYS.useThemeTransparency) !== state.useThemeTransparency)
        settings.set_boolean(KEYS.useThemeTransparency, state.useThemeTransparency);
    if (settings.get_int(KEYS.transparencyPercent) !== state.transparencyPercent)
        settings.set_int(KEYS.transparencyPercent, state.transparencyPercent);
}

/** True if a stored state (parsed JSON) has the shape readTransparency() returns. */
export function isTransparencyState(value) {
    return value !== null && typeof value === 'object' &&
        typeof value.useTransparentBackground === 'boolean' &&
        typeof value.useThemeTransparency === 'boolean' &&
        Number.isInteger(value.transparencyPercent) &&
        value.transparencyPercent >= 0 && value.transparencyPercent <= 100;
}

/** '#rrggbb'-able colour string of the profile background, or null when it follows the theme. */
export function readBackgroundColor(settings) {
    if (settings.get_boolean('use-theme-colors'))
        return null;
    return settings.get_string('background-color');
}
