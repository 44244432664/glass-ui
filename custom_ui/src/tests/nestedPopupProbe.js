// T-018 spike. Run only via nested-ctl.sh after nested.sh --test:
//   bash src/scripts/nested-ctl.sh gjs -m src/tests/nestedPopupProbe.js
// Measures, in the nested shell only, the facts ADR-007 relies on (curve, geometry timing,
// menu-switch order, clipping). It temporarily wraps BoxPointer.open/close and always restores them.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const cwd = GLib.get_current_dir();
if (GLib.getenv('XDG_CONFIG_HOME') !== `${cwd}/.nested/config` ||
    GLib.getenv('XDG_DATA_HOME') !== `${cwd}/.nested/data`)
    throw new Error('Run this test via src/scripts/nested-ctl.sh, never on the live session');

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
const screenshot = file => bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
    'org.gnome.Shell.Screenshot', 'Screenshot', new GLib.Variant('(bbs)', [false, false, file]),
    new GLib.VariantType('(bs)'), 0, 10000, null).deep_unpack();
const show = (title, value) => print(`${title}: ${JSON.stringify(value, null, 1)}`);
// Run an async function inside the shell (Eval scope: Main, GLib, Gio, Meta, Shell, global).
const inShell = (fn, arg = null) => `(${fn.toString()})(${JSON.stringify(arg)})`;

// The functions below run inside the shell: `Main` and `GLib` come from the Eval scope there.
/* global Main */

// Probe A: does a cubic bézier with y1 > 1 overshoot a scale transition?
const curveProbe = async ({mode, bezier}) => {
    const gi = async n => globalThis.imports?.gi?.[n] ?? (await import(`gi://${n}`)).default;
    const St = await gi('St');
    const Clutter = await gi('Clutter');
    const Graphene = await gi('Graphene');
    const a = new St.Widget({width: 10, height: 10});
    Main.uiGroup.add_child(a);
    a.ease({scale_y: 2, duration: 400, mode: Clutter.AnimationMode[mode]});
    const t = a.get_transition('scale-y');
    const hasBezier = typeof t?.set_cubic_bezier_progress === 'function';
    if (bezier && hasBezier)
        t.set_cubic_bezier_progress(new Graphene.Point({x: 0.38, y: 1.21}), new Graphene.Point({x: 0.22, y: 1}));
    const samples = [];
    for (let i = 0; i < 25; i++) {
        await new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 20, () => {
            r();
            return GLib.SOURCE_REMOVE;
        }));
        samples.push(Math.round(a.scale_y * 1000) / 1000);
    }
    a.destroy();
    return {mode, bezierCalled: bezier && hasBezier, hasBezier, max: Math.max(...samples), last: samples.at(-1), samples};
};

// Survey: how every top-bar menu is built (which actor is the BoxPointer, where `panel-menu` sits).
const surveyMenus = () => Object.entries(Main.panel.statusArea).filter(([, b]) => b.menu?.box).map(([key, b]) => {
    const m = b.menu;
    const bp = m._boxPointer;
    return {key, menu: m.constructor.name, actorIsBoxPointer: m.actor === bp, actorCtor: m.actor.constructor.name,
        panelMenuOnActor: m.actor.has_style_class_name('panel-menu'), panelMenuOnBoxPointer: bp.has_style_class_name('panel-menu'),
        glassIsBinChild: bp.bin.get_child() === m.box, glassFirstLevelChildren: m.box.get_n_children()};
});

// Probe B: wrap BoxPointer.open/close (nested shell only) and log glass geometry and call order.
// The card filters on `this.has_style_class_name('panel-menu')`; Quick Settings fails that test
// (its menu.actor is a wrapper widget around the BoxPointer), so every BoxPointer is logged with
// both flags and the filter result is reported separately.
const installHook = async () => {
    const BP = await import('resource:///org/gnome/shell/ui/boxpointer.js');
    const proto = BP.BoxPointer.prototype;
    const state = {origOpen: proto.open, origClose: proto.close, log: [], pending: [], stagePending: []};
    const rect = a => {
        const e = a.get_transformed_extents();
        return {x: Math.round(e.origin.x), y: Math.round(e.origin.y), w: Math.round(e.size.width), h: Math.round(e.size.height)};
    };
    const which = bp => {
        if (bp === Main.panel.statusArea.dateMenu.menu._boxPointer)
            return 'date';
        if (bp === Main.panel.statusArea.quickSettings.menu._boxPointer)
            return 'quickSettings';
        return 'other';
    };
    const flags = bp => ({selfPanelMenu: bp.has_style_class_name('panel-menu'),
        parentPanelMenu: !!bp.get_parent()?.has_style_class_name('panel-menu'), ctor: bp.constructor.name});
    const sub = (r, bp) => r && r.x !== null ? {x: r.x - Math.round(bp.translation_x), y: r.y - Math.round(bp.translation_y), w: r.w, h: r.h} : r;
    proto.open = function (animate, onComplete) {
        const tCall = GLib.get_monotonic_time();
        state.origOpen.call(this, animate, onComplete);
        const f = flags(this);
        if (!f.selfPanelMenu && !f.parentPanelMenu)
            return;
        const glass = this.bin.get_child();
        const entry = {ev: 'open', which: which(this), ...f, tCall, t: GLib.get_monotonic_time(), animate,
            atOpen: rect(glass), hasAlloc: glass.has_allocation(), mapped: glass.mapped,
            bpTranslationAtOpen: [this.translation_x, this.translation_y], bpOpacityAtOpen: this.opacity,
            boxPointerAtOpen: rect(this), children: glass.get_children().length,
            borderVisible: this._border?.visible ?? null, muteInputAtOpen: this._muteInput,
            sourceX: this._sourceActor ? Math.round(this._sourceActor.get_transformed_position()[0]) : null,
            allocs: []};
        entry.atOpenAdj = sub(entry.atOpen, this);
        let paintId = 0;
        try {
            paintId = global.stage.connect('before-paint', () => {
                entry.firstPaintMs ??= Math.round((GLib.get_monotonic_time() - entry.t) / 1000);
                global.stage.disconnect(paintId);
                paintId = 0;
            });
        } catch (e) {
            entry.paintSignalError = String(e);
        }
        state.stagePending.push(() => {
            if (paintId)
                global.stage.disconnect(paintId);
            paintId = 0;
        });
        const id = glass.connect('notify::allocation', () => {
            if (entry.final === undefined && entry.allocs.length < 8) {
                const r = rect(glass);
                entry.allocs.push({ms: Math.round((GLib.get_monotonic_time() - entry.t) / 1000), rect: r,
                    adj: sub(r, this), bpTranslation: [this.translation_x, this.translation_y]});
            }
        });
        state.pending.push([glass, id]);
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 400, () => {
            entry.final = rect(glass);
            entry.boxPointerFinal = rect(this);
            entry.bpTranslationFinal = [this.translation_x, this.translation_y];
            entry.mutedAfter = this._muteInput;
            return GLib.SOURCE_REMOVE;
        });
        state.log.push(entry);
    };
    proto.close = function (animate, onComplete) {
        const f = flags(this);
        if (f.selfPanelMenu || f.parentPanelMenu)
            state.log.push({ev: 'close', which: which(this), ...f, tCall: GLib.get_monotonic_time(), animate});
        return state.origClose.call(this, animate, onComplete);
    };
    globalThis.__glassPopupProbe = state;
    return {
        installed: true,
        stockOpen: /POPUP_ANIMATION_TIME/.test(state.origOpen.toString()),
        stockClose: /POPUP_ANIMATION_TIME/.test(state.origClose.toString()),
        qsActorCtor: Main.panel.statusArea.quickSettings.menu.actor.constructor.name,
        qsBoxPointerCtor: Main.panel.statusArea.quickSettings.menu._boxPointer.constructor.name,
        dateActorIsBoxPointer: Main.panel.statusArea.dateMenu.menu.actor === Main.panel.statusArea.dateMenu.menu._boxPointer,
    };
};

// Temporarily make the calendar glass taller, to see whether a stale allocation is still reported.
const spacer = async add => {
    const gi = async n => globalThis.imports?.gi?.[n] ?? (await import(`gi://${n}`)).default;
    const St = await gi('St');
    const box = Main.panel.statusArea.dateMenu.menu.box;
    if (add) {
        globalThis.__glassSpacer = new St.Widget({height: 120});
        box.add_child(globalThis.__glassSpacer);
    } else if (globalThis.__glassSpacer) {
        globalThis.__glassSpacer.destroy();
        delete globalThis.__glassSpacer;
    }
    return box.get_children().length;
};

const restoreHook = async () => {
    const gi = async n => globalThis.imports?.gi?.[n] ?? (await import(`gi://${n}`)).default;
    const GObject = await gi('GObject');
    const s = globalThis.__glassPopupProbe;
    if (!s)
        return 'nothing to restore';
    const BP = await import('resource:///org/gnome/shell/ui/boxpointer.js');
    BP.BoxPointer.prototype.open = s.origOpen;
    BP.BoxPointer.prototype.close = s.origClose;
    for (const undo of s.stagePending)
        undo();
    for (const [g, id] of s.pending) {
        try {
            if (GObject.signal_handler_is_connected(g, id))
                g.disconnect(id);
        } catch {
            // the menu actor may be gone already
        }
    }
    delete globalThis.__glassPopupProbe;
    return 'restored';
};

// Probe C: geometry of the glass vs. its BoxPointer, including the BoxPointer's paint volume.
const describeGlass = () => {
    const menu = Main.panel.statusArea.dateMenu.menu;
    const rect = a => {
        const e = a.get_transformed_extents();
        return {x: Math.round(e.origin.x), y: Math.round(e.origin.y), w: Math.round(e.size.width), h: Math.round(e.size.height)};
    };
    let paintVolume = null;
    try {
        const pv = menu.actor.get_paint_volume();
        if (pv) {
            const o = pv.get_origin();
            paintVolume = {x: Math.round(o.x), y: Math.round(o.y), w: Math.round(pv.get_width()), h: Math.round(pv.get_height())};
        }
    } catch (e) {
        paintVolume = String(e);
    }
    return {isOpen: menu.isOpen, visible: menu.actor.visible, opacity: menu.actor.opacity,
        glass: rect(menu.box), boxPointer: rect(menu.actor), boxPointerPaintVolumeLocal: paintVolume,
        offscreenRedirect: menu.actor.get_offscreen_redirect(), scale: menu.box.scale_x,
        translation: [menu.box.translation_x, menu.box.translation_y]};
};

const same = (a, b) => !!a && !!b && a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h;

const loop = new GLib.MainLoop(null, false);
let failed = false;
(async () => {
    let hooked = false;
    try {
        print('== Probe A: curve ==');
        for (const [mode, bezier] of [['EASE_OUT_QUAD', false], ['EASE_OUT_QUAD', true], ['EASE_OUT_BACK', false]]) {
            const r = probe(inShell(curveProbe, {mode, bezier}));
            show(`A ${mode} bezier=${bezier}`, r);
        }

        print('== Survey: top-bar menus ==');
        print(JSON.stringify(probe(inShell(surveyMenus)), null, 1));

        print('== Probe B: geometry timing and switch order ==');
        show('install', probe(inShell(installHook)));
        hooked = true;
        const steps = [
            ['calendar first open', 'Main.panel.statusArea.dateMenu.menu.open(-1)'],
            ['calendar close', 'Main.panel.statusArea.dateMenu.menu.close(-1)'],
            ['calendar second open', 'Main.panel.statusArea.dateMenu.menu.open(-1)'],
            ['switch calendar -> quick settings (first QS open)',
                'Main.panel.menuManager._changeMenu(Main.panel.statusArea.quickSettings.menu)'],
            ['quick settings close', 'Main.panel.statusArea.quickSettings.menu.close(-1)'],
            ['quick settings second open', 'Main.panel.statusArea.quickSettings.menu.open(-1)'],
            ['switch quick settings -> calendar',
                'Main.panel.menuManager._changeMenu(Main.panel.statusArea.dateMenu.menu)'],
            ['calendar close', 'Main.panel.statusArea.dateMenu.menu.close(-1)'],
            ['calendar +120px spacer', inShell(spacer, true)],
            ['calendar open, taller than before', 'Main.panel.statusArea.dateMenu.menu.open(-1)'],
            ['calendar close', 'Main.panel.statusArea.dateMenu.menu.close(-1)'],
            ['calendar spacer removed', inShell(spacer, false)],
            ['calendar open, back to normal size', 'Main.panel.statusArea.dateMenu.menu.open(-1)'],
            ['calendar close (end)', 'Main.panel.statusArea.dateMenu.menu.close(-1)'],
        ];
        for (const [label, code] of steps) {
            print(`step: ${label}`);
            probe(code);
            await wait(700);
        }
        const log = probe('globalThis.__glassPopupProbe.log');
        print(JSON.stringify(log, null, 1));
        let n = 0;
        for (const e of log.filter(x => x.ev === 'open')) {
            n++;
            // "Adj" = transformed extents minus the BoxPointer's own SLIDE translation (GNOME's, not geometry).
            print(`open#${n} ${e.which} animate=${e.animate}: atOpenAdj==final ${same(e.atOpenAdj, e.final)} ` +
                `(raw ${same(e.atOpen, e.final)}); firstAllocAdj==final ${same(e.allocs[0]?.adj, e.final)} ` +
                `(raw ${same(e.allocs[0]?.rect, e.final)}); firstPaint@${e.firstPaintMs ?? 'none'}ms allocBeforePaint=${e.allocs[0] ? e.allocs[0].ms <= (e.firstPaintMs ?? Infinity) : 'n/a'}; allocFires=${e.allocs.length} first@${e.allocs[0]?.ms ?? 'never'}ms; ` +
                `hasAlloc=${e.hasAlloc} mapped=${e.mapped}; children=${e.children} border=${e.borderVisible} ` +
                `mutedAfter=${e.mutedAfter} selfPM=${e.selfPanelMenu} parentPM=${e.parentPanelMenu}`);
        }
        const opens = log.filter(x => x.ev === 'open');
        const closes = log.filter(x => x.ev === 'close');
        for (const [to, from] of [['quickSettings', 'date'], ['date', 'quickSettings']]) {
            const o = opens.filter(x => x.which === to && x.animate === 2).at(-1);
            const c = o && closes.find(x => x.which === from && x.animate === 2 && x.tCall >= o.tCall);
            print(`switch ${from} -> ${to}: open(FADE) called ${o ? 'yes' : 'NOT SEEN'}, close(FADE) of old ${c ? 'yes' : 'NOT SEEN'}` +
                (o && c ? `; open called ${c.tCall - o.tCall} us before close; open-first=${o.tCall < c.tCall}` : ''));
        }
    } catch (e) {
        printerr(`${e}: ${e.stack}`);
        failed = true;
    } finally {
        if (hooked) {
            try {
                show('restore', probe(inShell(restoreHook)));
            } catch (e) {
                printerr(`RESTORE FAILED: ${e}`);
                failed = true;
            }
        }
    }

    try {
        print('== Probe C: clipping ==');
        const G = 'Main.panel.statusArea.dateMenu.menu.box';
        const menuUp = info => info.isOpen && info.visible && info.opacity === 255;
        // A focus change in the nested shell (apps still starting) can close the popup: verify, retry.
        const shot = async (name, setup) => {
            for (let attempt = 1; attempt <= 4; attempt++) {
                probe('(() => { const m = Main.panel.statusArea.dateMenu.menu; if (!m.isOpen) m.open(-1); })()');
                probe(setup);
                await wait(700);
                const before = probe(inShell(describeGlass));
                const file = `${cwd}/.nested/${name}.png`;
                const [ok, used] = screenshot(file);
                const after = probe(inShell(describeGlass));
                if (menuUp(before) && menuUp(after)) {
                    print(`${name} (attempt ${attempt}): ${JSON.stringify(after)} screenshot ok=${ok} ${used}`);
                    return;
                }
                print(`${name}: menu was not open and visible during the screenshot (attempt ${attempt}); retrying`);
            }
            throw new Error(`${name}: could not keep the menu open for a screenshot`);
        };
        probe('Main.panel.statusArea.dateMenu.menu.open(-1)');
        await wait(700);
        await shot('popup-base', `${G}.scale_x = ${G}.scale_y = 1`);
        await shot('popup-scale', `${G}.scale_x = ${G}.scale_y = 1.1`);
        await shot('popup-scale-1_3', `${G}.scale_x = ${G}.scale_y = 1.3`);
        await shot('popup-translate', `${G}.scale_x = ${G}.scale_y = 1; ${G}.translation_x = 200`);
        await shot('popup-translate-neg', `${G}.translation_x = -200`);
        await shot('popup-translate-y', `${G}.translation_x = 0; ${G}.translation_y = 200`);
        probe(`${G}.scale_x = ${G}.scale_y = 1; ${G}.translation_x = 0; ${G}.translation_y = 0`);
        show('reset', probe(inShell(describeGlass)));
        probe('Main.panel.statusArea.dateMenu.menu.close(-1)');
        await wait(400);
    } catch (e) {
        printerr(`${e}: ${e.stack}`);
        failed = true;
        try {
            probe('(() => { const m = Main.panel.statusArea.dateMenu.menu; m.box.scale_x = m.box.scale_y = 1; ' +
                'm.box.translation_x = m.box.translation_y = 0; m.close(-1); })()');
        } catch (e2) {
            printerr(`RESET FAILED: ${e2}`);
        }
    } finally {
        loop.quit();
    }
})();
loop.run();
if (failed)
    throw new Error('popup probe failed');
