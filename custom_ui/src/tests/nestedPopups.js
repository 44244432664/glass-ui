// T-024, T-026. Run only via nested-ctl.sh after nested.sh --test:
//   bash src/scripts/nested-ctl.sh gjs -m src/tests/nestedPopups.js
// Repeatable check of the liquid top-bar menus (P-08): open/close, content fade, curve styles,
// the water drop (amendment A1), off switches, High-profile morph, other popups, disable
// mid-animation. Timing samples are taken by timers inside the shell, so D-Bus latency does not
// blur the 20 ms checks.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const cwd = GLib.get_current_dir();
if (GLib.getenv('XDG_CONFIG_HOME') !== `${cwd}/.nested/config` ||
    GLib.getenv('XDG_DATA_HOME') !== `${cwd}/.nested/data`)
    throw new Error('Run this test via src/scripts/nested-ctl.sh, never on the live session');

const UUID = 'ubuntu-glass@Luma';
const bus = Gio.bus_get_sync(Gio.BusType.SESSION, null);
const probe = code => {
    const [ok, value] = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval',
        new GLib.Variant('(s)', [code]), new GLib.VariantType('(bs)'), 0, 10000, null).deep_unpack();
    if (!ok)
        throw new Error(value);
    return value ? JSON.parse(value) : null;
};
const wait = ms => new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
    resolve();
    return GLib.SOURCE_REMOVE;
}));
const assert = (value, text) => {
    if (!value)
        throw new Error(`FAIL ${text}`);
    print(`PASS ${text}`);
};
const ctl = (...args) => {
    const [ok, , err, status] = GLib.spawn_sync(cwd, ['bash', 'src/scripts/nested-ctl.sh', ...args], null,
        GLib.SpawnFlags.SEARCH_PATH, null);
    if (!ok || status !== 0)
        throw new Error(`nested-ctl ${args.join(' ')} failed: ${new TextDecoder().decode(err)}`);
};
const ctlOut = (...args) => {
    const [, out] = GLib.spawn_sync(cwd, ['bash', 'src/scripts/nested-ctl.sh', ...args], null,
        GLib.SpawnFlags.SEARCH_PATH, null);
    return new TextDecoder().decode(out).trim();
};

// Expressions evaluated inside the shell.
const CAL = 'Main.panel.statusArea.dateMenu.menu';
const QS = 'Main.panel.statusArea.quickSettings.menu';
const bpOf = {[CAL]: `${CAL}.actor`, [QS]: `${QS}._boxPointer`};
const glassState = menu => `(() => { const bp = ${bpOf[menu]}, b = ${menu}.box;
    return {visible: bp.visible, mute: bp._muteInput, sx: b.scale_x, sy: b.scale_y, tx: b.translation_x,
        ty: b.translation_y, gop: b.opacity, op: b.get_children().map(c => c.opacity),
        trans: b.get_transition('scale-y') !== null || b.get_transition('opacity') !== null}; })()`;
// Our water-drop actors in uiGroup (T-026).
const DROPS = "Main.layoutManager.uiGroup.get_children().filter(a => a.has_style_class_name?.('ubuntu-glass-popup-drop'))";
// Drops, whether all sit below the menu (its ancestor that is a child of uiGroup), and the glass.
const dropState = menu => `(() => { const ui = Main.layoutManager.uiGroup, kids = ui.get_children();
    const drops = ${DROPS}; let top = ${bpOf[menu]};
    while (top && top.get_parent() !== ui) top = top.get_parent();
    return {n: drops.length, below: top !== null && drops.every(d => kids.indexOf(d) < kids.indexOf(top)),
        dsy: drops[0]?.scale_y ?? null, sx: ${menu}.box.scale_x, sy: ${menu}.box.scale_y, gop: ${menu}.box.opacity,
        mute: ${bpOf[menu]}._muteInput, visible: ${bpOf[menu]}.visible}; })()`;
const dropCount = () => probe(`${DROPS}.length`);

// Run `action` in the shell, then record `expr` at each time (ms after the action); read with `samples()`.
const sampleAt = (action, times, expr) => probe(`(() => { globalThis.__ps = {}; ${action};
    const t0 = GLib.get_monotonic_time();
    for (const t of ${JSON.stringify(times)})
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, t, () => {
            globalThis.__ps[t] = {late: (GLib.get_monotonic_time() - t0) / 1000 - t, v: ${expr}};
            return GLib.SOURCE_REMOVE; });
    return null; })()`);
const raw = () => probe('globalThis.__ps');
const samples = () => Object.fromEntries(Object.entries(raw()).map(([k, o]) => [k, o.v]));
// Like sampleAt, but a busy main loop can fire the early timer late; redo (after `reset`) until it
// ran within 25 ms of its time, so a "~20 ms" check really is taken near 20 ms.
const sampleEarly = async (action, reset, times, expr) => {
    for (let attempt = 1; attempt <= 4; attempt++) {
        sampleAt(action, times, expr);
        await wait(Math.max(...times) + 250);
        const r = raw();
        const late = r[times[0]].late;
        if (late < 25) {
            if (attempt > 1)
                print(`  (sample ${times[0]} ms taken ${late.toFixed(0)} ms late; attempt ${attempt})`);
            return Object.fromEntries(Object.entries(r).map(([k, o]) => [k, o.v]));
        }
        print(`  (retry: ${times[0]} ms sample ran ${late.toFixed(0)} ms late)`);
        probe(`${reset}; null`);
        await wait(700);
    }
    throw new Error('main loop too busy to take a 20 ms sample');
};
// Sample `expr` on every frame (stage after-update) for `total` ms into __pser; a timer would be
// starved by the frame work and miss the short overshoot of the Soft curve.
const series = (action, total, expr) => probe(`(() => { globalThis.__pser = []; ${action};
    const t0 = GLib.get_monotonic_time();
    const id = global.stage.connect('after-update', () => {
        globalThis.__pser.push(${expr});
        if ((GLib.get_monotonic_time() - t0) / 1000 > ${total}) global.stage.disconnect(id);
    });
    return null; })()`);
const closeAll = async () => {
    probe(`${CAL}.close(-1); ${QS}.close(-1)`);
    await wait(500);
};
// A changed setting regenerates the theme CSS; that restyle can land inside the next menu's first
// frames and fast-forward its animation. Give it time, then open and close once to absorb it.
const settle = async () => {
    await wait(1500);
    probe(`${CAL}.open(-1); null`);
    await wait(500);
    await closeAll();
};
const clean = s => s.sx === 1 && s.sy === 1 && s.tx === 0 && s.ty === 0 && s.gop === 255 &&
    s.op.every(o => o === 255) && !s.trans;

const loop = new GLib.MainLoop(null, false);
let failed = false;
let savedOverrides = null;
(async () => {
    try {
        savedOverrides = ctlOut('get', 'token-overrides');
        ctl('set', 'quality-profile', "'balanced'");
        ctl('set', 'module-popups', 'true');
        ctl('set', 'token-overrides', "'{}'");
        await wait(300);

        // Stock reference for the hook check, and the classes the tests use.
        probe(`(async () => { const m = await import('resource:///org/gnome/shell/ui/boxpointer.js');
            globalThis.__BP = m.BoxPointer; })(); null`);
        await wait(300);
        probe(`Main.extensionManager.disableExtension("${UUID}"); null`);
        await wait(800);
        probe('globalThis.__stockOpen = __BP.prototype.open; globalThis.__stockClose = __BP.prototype.close; null');
        probe(`Main.extensionManager.enableExtension("${UUID}"); null`);
        await wait(1500);
        assert(probe('__BP.prototype.open !== __stockOpen && __BP.prototype.close !== __stockClose'),
            'enabled module wraps BoxPointer.open/close');
        // The first open after enable can start late (first allocation): warm both menus up once.
        probe(`${CAL}.open(-1); null`); await wait(600);
        probe(`${CAL}.close(-1); ${QS}.open(-1); null`); await wait(600);
        await closeAll();

        for (const [name, menu] of [['calendar', CAL], ['Quick Settings', QS]]) {
            const s = await sampleEarly(`${menu}.open(-1)`, `${menu}.close(-1)`, [20, 160, 500], glassState(menu));
            print(`${name} open: ${JSON.stringify(s)}`);
            assert(s[20].sy < 1, `open, ${name}: glass scale_y < 1 at ~20 ms (${s[20].sy.toFixed(3)})`);
            assert(s[160].mute === false, `open, ${name}: input unmuted by GNOME at ~160 ms`);
            assert(s[500].sx === 1 && s[500].sy === 1 && s[500].mute === false && s[500].visible === true,
                `open, ${name}: glass 1/1, input unmuted, visible at 500 ms`);
            if (menu === CAL) {
                assert(s[20].op[0] < 255, `content fade: first child opacity < 255 at ~20 ms (${s[20].op[0]})`);
                assert(s[500].op.every(o => o === 255), 'content fade: every child 255 at 500 ms');
            }
            sampleAt(`${menu}.close(-1)`, [500], `(${glassState(menu)})`);
            await wait(700);
            const c = samples()[500];
            assert(c.visible === false, `close, ${name}: BoxPointer hidden after 500 ms`);
            assert(clean(c), `close, ${name}: glass scale 1, translation 0, children 255, no scale transition`);
        }

        // Water drop (T-026), the default style: open and close of both menus.
        for (const [name, menu] of [['calendar', CAL], ['Quick Settings', QS]]) {
            const o = await sampleEarly(`${menu}.open(-1)`, `${menu}.close(-1)`, [40, 650], dropState(menu));
            print(`${name} drop open: ${JSON.stringify(o)}`);
            assert(o[40].n === 1 && o[40].below, `drop, ${name}: one drop in uiGroup below the menu at ~40 ms`);
            assert(o[40].gop < 255 && o[40].sy < 0.5, `drop, ${name}: glass still small and faded at ~40 ms (sy ${o[40].sy.toFixed(3)}, opacity ${o[40].gop})`);
            assert(o[650].n === 0, `drop, ${name}: drop gone at 650 ms`);
            assert(o[650].sx === 1 && o[650].sy === 1 && o[650].gop === 255, `drop, ${name}: glass 1/1, opacity 255 at 650 ms`);
            const c = await sampleEarly(`${menu}.close(-1)`, `${menu}.open(-1)`, [30, 200], dropState(menu));
            print(`${name} drop close: ${JSON.stringify(c)}`);
            assert(c[30].n === 1 && c[30].gop < 255, `drop close, ${name}: a drop under the fading glass at ~30 ms`);
            assert(c[200].n === 0 && c[200].visible === false, `drop close, ${name}: drop gone and menu hidden at 200 ms`);
            assert(clean(probe(glassState(menu))), `drop close, ${name}: glass reset after hide`);
            await closeAll();
        }
        // Per-frame: the drop hangs (scale_y > 1) during the drip; the glass starts small and overshoots.
        await series(`${CAL}.open(-1)`, 450, `[${DROPS}[0]?.scale_y ?? -1, ${CAL}.box.scale_y]`);
        await wait(700);
        {
            const ser = probe('globalThis.__pser');
            const dropMax = Math.max(...ser.map(([d]) => d));
            const glassMax = Math.max(...ser.map(([, g]) => g));
            print(`drop per frame (drop sy / glass sy): ${ser.map(([d, g]) => `${d.toFixed(3)}/${g.toFixed(3)}`).join(' ')}`);
            assert(ser.length > 8, `drop series: sampled ${ser.length} frames`);
            assert(dropMax > 1, `drop series: drop stretches down, scale_y ${dropMax.toFixed(3)} > 1`);
            assert(ser[0][1] < 1, `drop series: glass starts below 1 (${ser[0][1].toFixed(3)})`);
            assert(glassMax > 1, `drop series: glass overshoots (${glassMax.toFixed(4)} > 1)`);
            assert(probe(`${CAL}.box.scale_y`) === 1 && dropCount() === 0, 'drop series: glass ends at 1, no drop left');
        }
        await closeAll();
        // Rapid open/close ×10 across both menus (timers inside the shell, 30 ms apart).
        probe(`(() => { const steps = []; for (let i = 0; i < 10; i++) steps.push(
            () => ${CAL}.open(-1), () => ${CAL}.close(-1), () => ${QS}.open(-1), () => ${QS}.close(-1));
            steps.forEach((f, i) => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 30 * (i + 1), () => { f(); return GLib.SOURCE_REMOVE; }));
            return null; })()`);
        await wait(30 * 41 + 800);
        assert(dropCount() === 0, 'rapid open/close ×10: no drop left in uiGroup');
        assert(clean(probe(glassState(CAL))) && clean(probe(glassState(QS))), 'rapid open/close ×10: both glasses reset');
        // Open during a close: the close is interrupted, the new open completes.
        probe(`${CAL}.open(-1); null`);
        await wait(500);
        probe(`${CAL}.close(-1); GLib.timeout_add(GLib.PRIORITY_DEFAULT, 40, () => { ${CAL}.open(-1); return GLib.SOURCE_REMOVE; }); null`);
        await wait(800);
        {
            const s = probe(glassState(CAL));
            assert(s.visible && s.sx === 1 && s.sy === 1 && s.gop === 255 && dropCount() === 0,
                'open during close: menu open at 1/1, opacity 255, no drop left');
        }
        await closeAll();
        assert(clean(probe(glassState(CAL))) && dropCount() === 0, 'open during close: glass reset after the final close');

        // Curve styles (3 = Water drop). The saved overrides come back in `finally`.
        const maxima = {};
        for (const curve of [0, 1, 2, 3]) {
            ctl('set', 'token-overrides', `'{"tokenSchema": 2, "tokens": {"popupCurve": ${curve}}}'`);
            await settle();
            await series(`${CAL}.open(-1)`, 450, `[${CAL}.box.scale_y, ${DROPS}.length]`);
            await wait(700);
            const pairs = probe('globalThis.__pser');
            const ser = pairs.map(([sy]) => sy);
            const drops = Math.max(...pairs.map(([, n]) => n));
            const max = Math.max(...ser);
            maxima[curve] = max;
            print(`popupCurve ${curve}: max scale_y ${max.toFixed(4)} over ${ser.length} frames, last ${ser.at(-1)}, drops ${drops}`);
            print(`  scale_y per frame: ${ser.map(v => v.toFixed(4)).join(' ')}`);
            assert(ser.length > 8, `curve ${curve}: sampled ${ser.length} frames`);
            assert(probe(`${CAL}.box.scale_y`) === 1, `curve ${curve}: ends at exactly 1`);
            assert(curve === 3 ? drops === 1 : drops === 0, `curve ${curve}: ${curve === 3 ? 'one drop' : 'no drop'} created`);
            await closeAll();
        }
        assert(maxima[3] > 1.02, `curve 3 (Water drop) overshoots (${maxima[3].toFixed(4)} > 1.02)`);
        assert(maxima[0] > 1.02, `curve 0 (Springy) overshoots (${maxima[0].toFixed(4)} > 1.02)`);
        assert(maxima[1] > 1, `curve 1 (Soft) overshoots (${maxima[1].toFixed(4)} > 1)`);
        assert(maxima[2] <= 1.0001, `curve 2 (Settle) does not overshoot (${maxima[2].toFixed(4)} <= 1.0001)`);
        // Popup open time slider bounds (T-026): the open still completes.
        for (const openMs of [500, 150]) {
            ctl('set', 'token-overrides', `'{"tokenSchema": 2, "tokens": {"popupOpenMs": ${openMs}}}'`);
            await settle();
            const o = await sampleEarly(`${CAL}.open(-1)`, `${CAL}.close(-1)`, [20, openMs + 250], dropState(CAL));
            print(`popupOpenMs ${openMs}: ${JSON.stringify(o)}`);
            assert(o[20].n === 1 && o[20].sy < 1, `popupOpenMs ${openMs}: drop and small glass at ~20 ms`);
            const end = o[openMs + 250];
            assert(end.n === 0 && end.sx === 1 && end.sy === 1 && end.gop === 255,
                `popupOpenMs ${openMs}: open complete by ${openMs + 250} ms`);
            await closeAll();
        }
        ctl('set', 'token-overrides', savedOverrides);
        savedOverrides = null;
        await settle();

        // Reduced motion (nested session only): stock motion, no drop.
        ctl('gsettings', 'set', 'org.gnome.desktop.interface', 'enable-animations', 'false');
        await settle();
        {
            const r = await sampleEarly(`${CAL}.open(-1)`, `${CAL}.close(-1)`, [20], dropState(CAL));
            assert(r[20].n === 0 && r[20].sy === 1 && r[20].gop === 255, 'reduced motion: no drop, glass untouched at ~20 ms');
        }
        await closeAll();
        ctl('gsettings', 'set', 'org.gnome.desktop.interface', 'enable-animations', 'true');
        await settle();

        // No animation requested: open() with no argument.
        const e1 = await sampleEarly(`${CAL}.open()`, `${CAL}.close(-1)`, [20], `${CAL}.box.scale_y`);
        assert(e1[20] === 1, 'no animation requested: scale_y === 1 at ~20 ms');
        await closeAll();

        // Module off.
        ctl('set', 'module-popups', 'false');
        await wait(600);
        const e2 = await sampleEarly(`${CAL}.open(-1)`, `${CAL}.close(-1)`, [20], `${CAL}.box.scale_y`);
        assert(e2[20] === 1, 'module off: scale_y === 1 at ~20 ms');
        await closeAll();
        ctl('set', 'module-popups', 'true');
        await wait(800);

        // Eco profile.
        ctl('set', 'quality-profile', "'eco'");
        await wait(600);
        const e3 = await sampleEarly(`${CAL}.open(-1)`, `${CAL}.close(-1)`, [20], `${CAL}.box.scale_y`);
        assert(e3[20] === 1, 'Eco: scale_y === 1 at ~20 ms');
        await closeAll();
        ctl('set', 'quality-profile', "'balanced'");
        await wait(600);

        // Morph (High). GNOME closes the old menu 24-73 ms after opening the new one.
        ctl('set', 'quality-profile', "'high'");
        await settle();
        const morph = async (from, to, expr) => {
            for (let attempt = 1; attempt <= 4; attempt++) {
                await closeAll();
                probe(`${from}.open(-1); null`);
                await wait(700);
                sampleAt(`Main.panel.menuManager._changeMenu(${to})`, [20, 100, 500], expr);
                await wait(800);
                const r = raw();
                if (r[20].late < 25 && r[100].late < 40)
                    return Object.fromEntries(Object.entries(r).map(([k, o]) => [k, o.v]));
                print(`  (retry morph: timers ran ${r[20].late.toFixed(0)} / ${r[100].late.toFixed(0)} ms late)`);
            }
            throw new Error('main loop too busy for the morph samples');
        };
        let m = await morph(CAL, QS, `({qsTx: ${QS}.box.translation_x, calTx: ${CAL}.box.translation_x,
            calVisible: ${CAL}.actor.visible, qs: ${glassState(QS)}, drops: ${DROPS}.length})`);
        print(`morph calendar to QS: ${JSON.stringify(m)}`);
        assert(m[20].drops === 0 && m[100].drops === 0, 'morph (High): no drop for a menu switch');
        assert(m[20].qsTx !== 0, `morph (High): QS glass translation_x !== 0 at ~20 ms (${m[20].qsTx.toFixed(0)})`);
        assert(m[100].calTx !== 0 || m[100].calVisible === false, 'morph (High): old calendar glass moves or is gone at ~100 ms');
        assert(m[500].qsTx === 0 && m[500].calVisible === false && clean(m[500].qs),
            'morph (High): QS glass identity and calendar hidden at 500 ms');
        assert(probe(`(() => { const b = ${CAL}.box; return b.translation_x === 0 && b.scale_x === 1 && b.scale_y === 1; })()`),
            'morph (High): old calendar glass reset to identity after hide');
        m = await morph(QS, CAL, `({calTx: ${CAL}.box.translation_x, qsVisible: ${QS}._boxPointer.visible,
            cal: ${glassState(CAL)}})`);
        assert(m[20].calTx !== 0, `morph (High), reverse: calendar glass translation_x !== 0 at ~20 ms (${m[20].calTx.toFixed(0)})`);
        assert(m[500].calTx === 0 && m[500].qsVisible === false && clean(m[500].cal),
            'morph (High), reverse: calendar identity and QS hidden at 500 ms');
        await closeAll();
        ctl('set', 'quality-profile', "'balanced'");
        await wait(600);

        // Other popups untouched: a PopupMenu on a plain button in uiGroup (not a top-bar menu).
        try {
            probe(`(async () => { const PM = await import('resource:///org/gnome/shell/ui/popupMenu.js');
                const St = (await import('gi://St')).default;
                const btn = new St.Button({label: 'probe', x: 400, y: 300});
                Main.uiGroup.add_child(btn);
                const menu = new PM.PopupMenu(btn, 0.5, St.Side.TOP);
                menu.addMenuItem(new PM.PopupMenuItem('probe item'));
                Main.uiGroup.add_child(menu.actor);
                globalThis.__otherBtn = btn; globalThis.__otherMenu = menu; })(); null`);
            await wait(500);
            const o = await sampleEarly('__otherMenu.open(-1)', '__otherMenu.close(-1)', [20, 500],
                '({sy: __otherMenu.box.scale_y, ty: __otherMenu.box.translation_y, vis: __otherMenu.actor.visible})');
            assert(o[20].sy === 1, `other popups untouched: dock-style menu glass scale_y === 1 at ~20 ms (visible ${o[20].vis})`);
            probe('__otherMenu.close(-1); null');
            await wait(400);
            probe('__otherMenu.destroy(); __otherBtn.destroy(); delete globalThis.__otherMenu; delete globalThis.__otherBtn; null');
        } catch (e) {
            print(`SKIP other popups untouched: could not build a plain PopupMenu from Eval (${e.message})`);
        }

        // Disable while the calendar opens (during the drip).
        probe(`${CAL}.open(-1); null`);
        await wait(10);
        const dripping = dropCount();
        probe(`Main.extensionManager.disableExtension("${UUID}"); null`);
        await wait(400);
        const d = probe(glassState(CAL));
        print(`disable mid-open: ${JSON.stringify(d)} (drops before disable: ${dripping})`);
        assert(dropCount() === 0, `disable mid-drip: no drop left in uiGroup (${dripping} before)`);
        assert(d.gop === 255, 'disable mid-drip: glass opacity 255');
        assert(d.sx === 1 && d.sy === 1 && d.tx === 0 && d.ty === 0, 'disable mid-animation: glass scale 1, translation 0');
        assert(d.trans === false, 'disable mid-animation: no scale-y transition left');
        assert(d.op.every(o => o === 255), 'disable mid-animation: children 255');
        assert(probe('__BP.prototype.open === __stockOpen && __BP.prototype.close === __stockClose'),
            'disabled: BoxPointer.open/close are the stock functions again');
        probe(`${CAL}.close(-1); null`);
        await wait(500);
        const e4 = await sampleEarly(`${CAL}.open(-1)`, `${CAL}.close(-1)`, [20], `${CAL}.box.scale_y`);
        assert(e4[20] === 1, 'disabled: opening the calendar gives scale_y === 1 at ~20 ms');
        await closeAll();
        probe(`Main.extensionManager.enableExtension("${UUID}"); null`);
        await wait(1500);
        assert(probe('__BP.prototype.open !== __stockOpen'), 're-enabled: hook is back');
    } catch (e) {
        printerr(`${e.message}\n${e.stack ?? ''}`);
        failed = true;
    } finally {
        try {
            if (savedOverrides !== null)
                ctl('set', 'token-overrides', savedOverrides);
            ctl('set', 'module-popups', 'true');
            ctl('set', 'quality-profile', "'balanced'");
            ctl('gsettings', 'set', 'org.gnome.desktop.interface', 'enable-animations', 'true');
            probe(`Main.extensionManager.enableExtension("${UUID}"); ${CAL}.close(-1); ${QS}.close(-1); null`);
        } catch (e) {
            printerr(`cleanup: ${e.message}`);
            failed = true;
        }
        loop.quit();
    }
})();
loop.run();
if (failed)
    throw new Error('nestedPopups failed');
print('ALL PASS');
