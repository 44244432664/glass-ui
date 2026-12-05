import * as Config from 'resource:///org/gnome/shell/misc/config.js';

export const TESTED_MAJORS = [46];
export const SHELL_MAJOR = Number.parseInt(Config.PACKAGE_VERSION, 10);

export function warnIfUntested(log) {
    if (!TESTED_MAJORS.includes(SHELL_MAJOR))
        log.warn(`GNOME Shell ${Config.PACKAGE_VERSION} is untested; run the upgrade checklist (docs/architecture.md §6)`);
}
