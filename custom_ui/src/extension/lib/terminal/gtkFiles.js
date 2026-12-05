import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import {CSS_FILE_NAME, withImportBlock, withoutImportBlock} from './css.js';

// GTK 3 reads ~/.config/gtk-3.0/gtk.css when an app starts. We own one file next to it and
// a marked @import block inside it; the rest of gtk.css is never changed.
const gtkDir = () => GLib.build_filenamev([GLib.get_user_config_dir(), 'gtk-3.0']);
const fileIn = name => Gio.File.new_for_path(GLib.build_filenamev([gtkDir(), name]));

function readText(file) {
    try {
        const [, bytes] = file.load_contents(null);
        return new TextDecoder().decode(bytes);
    } catch (e) {
        if (e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
            return null;
        throw e;
    }
}

// Flags NONE (not REPLACE_DESTINATION): if gtk.css is a symlink, its target is written
// and the link is kept. A temporary file + rename keeps a crash from leaving it half written.
function writeText(file, text) {
    file.replace_contents(new TextEncoder().encode(text), null, false,
        Gio.FileCreateFlags.PRIVATE, null);
}

/** Write our CSS file (only if it changed) and make sure gtk.css imports it. */
export function installCss(css) {
    GLib.mkdir_with_parents(gtkDir(), 0o700);
    const own = fileIn(CSS_FILE_NAME);
    if (readText(own) !== css)
        writeText(own, css);
    const gtk = fileIn('gtk.css');
    const current = readText(gtk);
    const wanted = withImportBlock(current ?? '');
    if (current !== wanted)
        writeText(gtk, wanted);
}

/** Remove our @import block from gtk.css and delete our CSS file. Safe to call twice. */
export function uninstallCss() {
    const gtk = fileIn('gtk.css');
    const current = readText(gtk);
    if (current !== null) {
        const rest = withoutImportBlock(current);
        if (rest !== current) {
            if (rest.trim() === '')
                gtk.delete(null);
            else
                writeText(gtk, rest);
        }
    }
    try {
        fileIn(CSS_FILE_NAME).delete(null);
    } catch (e) {
        if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND))
            throw e;
    }
}
