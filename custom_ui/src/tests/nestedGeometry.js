// Run only via nested-ctl.sh after nested.sh --test.
import Gtk from 'gi://Gtk?version=4.0';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
Gtk.init();
const nestedConfig = `${GLib.get_current_dir()}/.nested/config`;
if (GLib.getenv('XDG_CONFIG_HOME') !== nestedConfig ||
    GLib.getenv('XDG_DATA_HOME') !== `${GLib.get_current_dir()}/.nested/data`)
    throw new Error('Run this test via src/scripts/nested-ctl.sh, never on the live session');
const bus=Gio.bus_get_sync(Gio.BusType.SESSION,null);
const probe = code => {
    const [ok, value]=bus.call_sync('org.gnome.Shell','/org/gnome/Shell','org.gnome.Shell','Eval',new GLib.Variant('(s)',[code]),new GLib.VariantType('(bs)'),0,10000,null).deep_unpack();
    if(!ok) throw new Error(value); return value?JSON.parse(value):null;
};
const wait=ms=>new Promise(resolve=>GLib.timeout_add(0,ms,()=>{resolve();return GLib.SOURCE_REMOVE;}));
const assert=(v,m)=>{if(!v)throw new Error(m);print(`PASS ${m}`);};
const win=new Gtk.Window({title:'Glass geometry probe',default_width:400,default_height:300});
const loop=new GLib.MainLoop(null,false); let failed=false;
(async()=>{
    try{
        win.present(); await wait(800); win.maximize(); await wait(1000);
        const rect=probe('(() => {const w=global.get_window_actors().map(a=>a.meta_window).find(w=>w.title==="Glass geometry probe"); return {frame:{y:w.get_frame_rect().y},work:{y:global.workspace_manager.get_active_workspace().get_work_area_for_monitor(0).y}};})()');
        print(JSON.stringify(rect)); assert(rect.frame.y===40 && rect.work.y===40,'maximized window and work area respect 40px panel');
        win.fullscreen(); await wait(1000);
        assert(probe('!Main.layoutManager.panelBox.visible && !Main.layoutManager.uiGroup.get_children().find(a=>a.style_class==="ubuntu-glass-panel-bg").visible'),'fullscreen hides panel and capsule');
        win.unfullscreen(); await wait(1000);
        assert(probe('Main.layoutManager.panelBox.visible && Main.layoutManager.uiGroup.get_children().find(a=>a.style_class==="ubuntu-glass-panel-bg").visible'),'exit fullscreen restores panel and capsule');
        probe('Main.overview.show()'); await wait(700);
        assert(probe('(() => {const b=Main.layoutManager.uiGroup.get_children().find(a=>a.style_class==="ubuntu-glass-panel-bg");const p=Main.layoutManager.panelBox; return b.x===p.x+8 && b.y===p.y+4 && b.translation_y===p.translation_y;})()'),'Overview keeps capsule aligned');
        probe('Main.overview.hide()');
    }catch(e){printerr(`${e}: ${e.stack}`);failed=true;}
    finally{win.destroy();loop.quit();}
})();loop.run();if(failed)throw new Error('geometry failed');
