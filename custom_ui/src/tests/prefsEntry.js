import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
if (GLib.getenv('XDG_CONFIG_HOME') !== `${GLib.get_current_dir()}/.nested/config` ||
    GLib.getenv('XDG_DATA_HOME') !== `${GLib.get_current_dir()}/.nested/data`)
    throw new Error('Run via nested-ctl.sh, never on the live desktop');
Adw.init();
Gio.Resource.load('/usr/share/gnome-shell/org.gnome.Shell.Extensions.src.gresource')._register();
const path=`${GLib.get_current_dir()}/.nested/data/gnome-shell/extensions/ubuntu-glass@Luma`;
const {default: Preferences}=await import(`file://${path}/prefs.js`);
const [,bytes]=Gio.File.new_for_path(`${path}/metadata.json`).load_contents(null);
const metadata=JSON.parse(new TextDecoder().decode(bytes));
metadata.path=path;metadata.dir=Gio.File.new_for_path(path);
const prefs=new Preferences(metadata);
const window=new Adw.PreferencesWindow();
prefs.fillPreferencesWindow(window);
window.present();
print('PASS installed prefs.js loaded and filled window');
const loop=new GLib.MainLoop(null,false);
let failed=false;
GLib.timeout_add(0,500,()=>{window.close();if(window._settings!==null){failed=true;printerr('FAIL prefs settings retained');}else{print('PASS prefs close cleanup');}loop.quit();return GLib.SOURCE_REMOVE;});
loop.run();

if(failed)throw new Error('prefs close failed');
