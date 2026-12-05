import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
// Runtime test only. The normal live session is forbidden.
if (GLib.getenv('XDG_CONFIG_HOME') !== `${GLib.get_current_dir()}/.nested/config` ||
    GLib.getenv('XDG_DATA_HOME') !== `${GLib.get_current_dir()}/.nested/data`)
    throw new Error('Run via nested-ctl.sh after nested.sh --test');
const bus = Gio.bus_get_sync(Gio.BusType.SESSION, null);
const call = code => {
    const [ok, result] = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval',
        new GLib.Variant('(s)', [code]), new GLib.VariantType('(bs)'), Gio.DBusCallFlags.NONE, 10000, null).deep_unpack();
    if (!ok) throw new Error(result);
    return result ? JSON.parse(result) : undefined;
};
const E = 'Main.extensionManager.lookup("ubuntu-glass@Luma").stateObj';
const bg = 'Main.layoutManager.uiGroup.get_children().filter(a=>a.style_class==="ubuntu-glass-panel-bg")';
const wait = ms => new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {resolve(); return GLib.SOURCE_REMOVE;}));
const assert = (value, label) => { if (!value) throw new Error(label); print(`PASS ${label}`); };
const settings = () => `${E}._settings`;
const set = (key, value) => call(`${settings()}.set_value(${JSON.stringify(key)}, new GLib.Variant(${typeof value === 'boolean' ? '"b"' : '"s"'}, ${JSON.stringify(value)}))`);
const toggle = async enabled => {
    call(`Main.extensionManager.${enabled ? 'enableExtension' : 'disableExtension'}("ubuntu-glass@Luma")`);
    await wait(1500);
};
const dockRadius = () => call(`(() => {
 const dock=${E}._compat.get("ubuntuDock").containers()[0];
 const walk=a=>a.has_style_class_name?.("dash-background")?a:a.get_children().map(walk).find(Boolean);
 return walk(dock).get_theme_node().get_border_radius(0);
})()`);
const hasDockCss = () => {
    const dir=Gio.File.new_for_path(`${GLib.get_current_dir()}/.nested/cache/ubuntu-glass`);
    const children=dir.enumerate_children('standard::name',0,null); const info=children.next_file(null); children.close(null);
    const [,contents]=dir.get_child(info.get_name()).load_contents(null);
    return new TextDecoder().decode(contents).includes('/* dock */');
};
const loop = new GLib.MainLoop(null, false);
let failed = false;
(async () => {
    try {
        set('module-dock', true); set('module-panel', true);
        set('active-preset', 'glass-dark'); set('quality-profile', 'balanced');
        set('token-overrides', '{}'); await wait(1500);
        assert(dockRadius() === 20, 'dock styled after isolated fixture setup');
        const dockSettings = call('new Gio.Settings({schema_id:"org.gnome.shell.extensions.dash-to-dock"}).list_keys().sort().map(k=>[k,new Gio.Settings({schema_id:"org.gnome.shell.extensions.dash-to-dock"}).get_value(k).print(true)])');
        await toggle(false);
        const stock = call('Main.panel.height');
        assert(stock === 32, 'stock panel height 32');
        for (let cycle=1; cycle<=3; cycle++) {
            await toggle(true);
            assert(call(`${bg}.length`) === 1, `cycle ${cycle} one capsule`);
            assert(call('Main.panel.height') === 40, `cycle ${cycle} panel height 40`);
            assert(call(`(() => { const b=${bg}[0]; return !b.reactive && b.x===8 && b.y===4 && b.width===1584 && b.height===32; })()`), `cycle ${cycle} inset geometry`);
            const picks = call(`(async () => {
            const {default: Clutter} = await import("gi://Clutter");
            return ["activities","dateMenu","quickSettings"].map(k=>{
                const button=Main.panel.statusArea[k]; const [x]=button.get_transformed_position();
                let a=global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE,x+button.width/2,0);
                while(a && a!==button) a=a.get_parent();
                return a===button;
            });
        })()`);
            assert(picks.every(Boolean), `cycle ${cycle} all top-edge buttons retain hitbox`);
            assert(call('Main.panel.statusArea.dateMenu.get_theme_node().get_border_width(0)') === 7, `cycle ${cycle} St parsed pill border 7px`);
            set('module-dock', false); await wait(1500);
            assert(!hasDockCss(), `cycle ${cycle} dock off removes CSS fragment`);
            set('module-dock', true); await wait(1500);
            assert(dockRadius() === 20, `cycle ${cycle} dock on restores radius`);
            set('module-panel', false); await wait(1500);
            assert(call(`${bg}.length`) === 0 && call('Main.panel.height') === stock, `cycle ${cycle} panel toggle cleans actor and height`);
            set('module-panel', true); await wait(1500);
            set('active-preset', 'subtle'); await wait(1500);
            assert(dockRadius() === 14, `cycle ${cycle} Subtle preset applied`);
            set('active-preset', 'glass-dark'); set('quality-profile', 'eco'); await wait(1500);
            assert(call(`${E}._theme.tokens.shadowAlpha`) === 0.2, `cycle ${cycle} Eco applied`);
            set('quality-profile', 'balanced');
            call('new Gio.Settings({schema_id:"org.gnome.desktop.interface"}).set_boolean("enable-animations",false)'); await wait(1500);
            assert(call(`${E}._theme.tokens.durationHover`) === 0, `cycle ${cycle} reduced motion applied`);
            call('new Gio.Settings({schema_id:"org.gnome.desktop.interface"}).set_boolean("enable-animations",true)');
            await toggle(false);
            assert(call(`${bg}.length`) === 0 && call('Main.panel.height') === stock, `cycle ${cycle} disable restores panel`);
            const cache = Gio.File.new_for_path(`${GLib.get_current_dir()}/.nested/cache/ubuntu-glass`).enumerate_children('standard::name',0,null);
            assert(cache.next_file(null) === null, `cycle ${cycle} cache empty`); cache.close(null);
        }
        const after = call('new Gio.Settings({schema_id:"org.gnome.shell.extensions.dash-to-dock"}).list_keys().sort().map(k=>[k,new Gio.Settings({schema_id:"org.gnome.shell.extensions.dash-to-dock"}).get_value(k).print(true)])');
        assert(JSON.stringify(after)===JSON.stringify(dockSettings), 'dock settings unchanged');
        print('LIFECYCLE PASS');
    } catch(e) { printerr(`${e}: ${e.stack}`); failed=true; }
    finally { loop.quit(); }
})();
loop.run();
if(failed) throw new Error('lifecycle failed');
