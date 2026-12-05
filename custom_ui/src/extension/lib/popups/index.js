import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';
import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import {PANEL_MENU} from '../compat/selectors.js';
import {popupMotion} from '../theme/popupMotion.js';
import {easeWithCurve, resetGlass} from './ease.js';

/**
 * Liquid top-bar menus (plan P-08, ADR-007). GNOME keeps owning each menu's BoxPointer
 * (opacity, translation, visibility, input muting, callbacks). This module only transforms
 * and fades the glass box inside it, fades the glass's first-level children, and (water-drop
 * style, amendment A1) shows a short-lived drop actor of its own under the menu. It undoes all
 * of it when GNOME hides the menu or the module stops.
 */
export class PopupsModule {
    #compat = null;
    #log = null;
    #motion = null;
    #tracked = new Map(); // glass -> {pivot: {x, y}, destroyId, allocationId, children: [{actor, destroyId}], drops: Set}
    #broken = false;
    #current = null; // glass of the menu we last animated open
    #lastTarget = null; // on-screen rect the last morph is heading to

    enable({theme, compat, scope, log}) {
        this.#compat = compat.get('popups');
        this.#log = log;

        const update = tokens => {
            this.#motion = popupMotion(tokens, this.#compat.closeLimitMs);
        };
        update(theme.tokens);
        const listener = theme.subscribe(update);
        scope.add(() => theme.unsubscribe(listener));

        // Scope cleans up newest first: injections are removed, then every glass is reset.
        scope.add(() => this.#releaseAll());

        const injections = new InjectionManager();
        scope.add(() => injections.clear());
        const module = this;
        injections.overrideMethod(this.#compat.prototype, 'open', original => function (animate, onComplete) {
            original.call(this, animate, onComplete);
            module.#safely(() => module.#onOpen(this, animate));
        });
        injections.overrideMethod(this.#compat.prototype, 'close', original => function (animate, onComplete) {
            const glass = module.#compat.glassOf(this);
            if (!glass || !module.#tracked.has(glass)) {
                original.call(this, animate, onComplete);
                return;
            }
            original.call(this, animate, () => {
                module.#safely(() => module.#release(glass));
                onComplete?.();
            });
            module.#safely(() => module.#onClose(this, glass, animate));
        });
    }

    disable() {
        // Everything is registered in the scope.
    }

    #onOpen(box, animate) {
        const m = this.#motion;
        if (this.#broken || !m.enabled || !animate || !this.#compat.isPanelMenu(box))
            return;
        const glass = this.#compat.glassOf(box);
        if (!glass)
            return;
        this.#release(glass); // a close may have been interrupted by this open
        const entry = this.#track(glass);
        const from = this.#morphSource(glass, animate, m);
        if (from)
            this.#morphIn(box, glass, entry, from, m);
        else if (!m.drop || !this.#dripAndExpand(box, glass, entry, m))
            this.#growFromBar(box, glass, entry, m);
        this.#current = glass;
        this.#fadeInChildren(glass, entry, m);
    }

    #onClose(box, glass, animate) {
        const m = this.#motion;
        if (this.#broken || !m.enabled || !animate)
            return;
        if (this.#isSwitchAway(glass, animate, m)) {
            this.#flowToward(glass, this.#lastTarget, m);
            return;
        }
        if (m.drop) {
            this.#shrinkIntoDrop(box, glass, m);
            return;
        }
        easeWithCurve(glass, {scale_x: m.closeTo.scaleX, scale_y: m.closeTo.scaleY}, {
            duration: m.closeMs,
            curve: m.closeCurve,
            fallbackMode: Clutter.AnimationMode.EASE_IN_CUBIC,
        });
    }

    // The old menu's glass rect when GNOME switches menus: it opens the new one with FADE only,
    // before it closes the old one (ADR-007).
    #morphSource(glass, animate, m) {
        const {SLIDE, FADE} = this.#compat.Animation;
        const old = this.#current;
        if (!m.morph || (animate & SLIDE) || !(animate & FADE))
            return null;
        if (!old || old === glass || !old.mapped || !this.#tracked.has(old))
            return null;
        const rect = old.get_transformed_extents();
        return rect.size.width > 0 && rect.size.height > 0 && Number.isFinite(rect.origin.x + rect.origin.y) ? rect : null;
    }

    #isSwitchAway(glass, animate, m) {
        const {SLIDE} = this.#compat.Animation;
        return m.morph && !(animate & SLIDE) && this.#current !== null &&
            this.#current !== glass && this.#lastTarget !== null;
    }

    // New glass: start on top of the old glass (same place and size), flow to its own rect.
    // Geometry B (ADR-007): the rect may be stale at open time, so measure again, once, in the
    // first allocation. Measuring needs the glass untransformed, so each pass resets it first.
    #morphIn(box, glass, entry, from, m) {
        const clamp = v => Math.min(m.morphScale.max, Math.max(m.morphScale.min, v));
        const apply = () => {
            for (const name of ['scale-x', 'scale-y', 'translation-x', 'translation-y'])
                glass.remove_transition(name);
            glass.set({scale_x: 1, scale_y: 1, translation_x: 0, translation_y: 0});
            glass.set_pivot_point(0, 0);
            const to = glass.get_transformed_extents();
            if (!(to.size.width > 0 && to.size.height > 0 && Number.isFinite(to.origin.x + to.origin.y)))
                return; // no allocation yet: the notify handler calls this again
            this.#lastTarget = to;
            glass.set({
                translation_x: from.origin.x - to.origin.x,
                translation_y: from.origin.y - to.origin.y,
                scale_x: clamp(from.size.width / to.size.width),
                scale_y: clamp(from.size.height / to.size.height),
            });
            easeWithCurve(glass, {translation_x: 0, translation_y: 0, scale_x: 1, scale_y: 1}, {
                duration: m.openMs,
                curve: m.openCurve,
                fallbackMode: Clutter.AnimationMode[m.openMode],
            });
        };
        this.#lastTarget = null;
        entry.allocationId = glass.connect('notify::allocation', () => {
            glass.disconnect(entry.allocationId);
            entry.allocationId = 0;
            this.#safely(apply);
        });
        apply();
    }

    // Old glass: slide its centre to the new glass's centre while GNOME fades it out.
    #flowToward(glass, target, m) {
        const from = glass.get_transformed_extents();
        const centre = r => [r.origin.x + r.size.width / 2, r.origin.y + r.size.height / 2];
        const [fx, fy] = centre(from);
        const [tx, ty] = centre(target);
        easeWithCurve(glass, {
            translation_x: glass.translation_x + tx - fx,
            translation_y: glass.translation_y + ty - fy,
        }, {
            duration: m.closeMs,
            curve: m.openCurve,
            fallbackMode: Clutter.AnimationMode[m.openMode],
        });
    }

    #growFromBar(box, glass, entry, m) {
        this.#lastTarget = null; // a normal open is not a morph
        this.#placePivot(box, glass); // best guess now: exact when the size did not change
        // Geometry B (ADR-007): when the size changed, the right rect arrives with the first
        // allocation, before the first paint.
        entry.allocationId = glass.connect('notify::allocation', () => {
            glass.disconnect(entry.allocationId);
            entry.allocationId = 0;
            this.#safely(() => this.#placePivot(box, glass));
        });
        glass.set({scale_x: m.openFrom.scaleX, scale_y: m.openFrom.scaleY});
        easeWithCurve(glass, {scale_x: 1, scale_y: 1}, {
            duration: m.openMs,
            curve: m.openCurve,
            fallbackMode: Clutter.AnimationMode[m.openMode], // 'EASE_OUT_BACK' by default (ADR-007)
        });
    }

    // Water drop (amendment A1): a small glass drop drips out of the bar under the button,
    // then the glass grows out of it, starting at the drop's size. The drop swells and fades
    // out under the glass. Phases follow each other through ease `delay` and `onStopped`, no
    // timers. False when no drop can be placed: the caller grows the glass from the bar instead.
    #dripAndExpand(box, glass, entry, m) {
        const d = m.drop;
        const drop = this.#makeDrop(box, entry, m, {scale_x: 0.15, scale_y: 0.15, translation_y: 0, opacity: 0});
        if (!drop)
            return false;
        this.#lastTarget = null; // a normal open is not a morph
        drop.ease({
            scale_x: 1, scale_y: d.stretchY, translation_y: this.#sag(box, d), opacity: 255,
            duration: d.dripMs,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: finished => this.#safely(() => {
                if (!finished) {
                    this.#dropDone(entry, drop);
                    return;
                }
                drop.ease({
                    scale_x: d.popScale, scale_y: d.popScale, opacity: 0,
                    duration: d.popMs,
                    mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                    onStopped: () => this.#safely(() => this.#dropDone(entry, drop)),
                });
            }),
        });

        const size = drop.width;
        const expand = delay => {
            glass.set(this.#dropScale(glass, size, d));
            easeWithCurve(glass, {scale_x: 1, scale_y: 1}, {
                duration: d.expandMs,
                delay,
                curve: m.openCurve,
                fallbackMode: Clutter.AnimationMode[m.openMode], // 'EASE_OUT_BACK' (ADR-007)
            });
        };
        this.#placePivot(box, glass);
        glass.opacity = 0;
        expand(d.dripMs);
        glass.ease({opacity: 255, duration: d.glassFadeMs, delay: d.dripMs, mode: Clutter.AnimationMode.EASE_OUT_QUAD});

        // Geometry B (ADR-007): a changed size arrives with the first allocation, before the
        // first paint. Re-place the pivot and, if the size changed, restart from the new start
        // scale, keeping the expand on schedule.
        const openedAt = GLib.get_monotonic_time();
        const [width, height] = [glass.width, glass.height];
        entry.allocationId = glass.connect('notify::allocation', () => {
            glass.disconnect(entry.allocationId);
            entry.allocationId = 0;
            this.#safely(() => {
                this.#placePivot(box, glass);
                if (glass.width === width && glass.height === height)
                    return;
                glass.remove_transition('scale-x');
                glass.remove_transition('scale-y');
                const elapsedMs = (GLib.get_monotonic_time() - openedAt) / 1000;
                expand(Math.max(0, Math.round(d.dripMs - elapsedMs)));
            });
        });
        return true;
    }

    // Close in the drop style: the glass shrinks back to the drop's size and fades, while a new
    // drop fades in under the button and retracts into the bar. Ends by closeMs (≤ GNOME's 150 ms).
    #shrinkIntoDrop(box, glass, m) {
        const d = m.drop;
        const entry = this.#tracked.get(glass);
        for (const old of [...entry.drops])
            this.#dropDone(entry, old);
        const drop = this.#makeDrop(box, entry, m, {
            scale_x: 1.3, scale_y: d.stretchY, translation_y: this.#sag(box, d), opacity: 0,
        });
        const size = drop?.width ?? Math.round(d.sizePx * this.#compat.scaleFactor);
        easeWithCurve(glass, {...this.#dropScale(glass, size, d), opacity: 0}, {
            duration: m.closeMs,
            curve: m.closeCurve,
            fallbackMode: Clutter.AnimationMode.EASE_IN_CUBIC,
        });
        drop?.ease({
            opacity: 255,
            duration: d.closeDropDelayMs,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onStopped: finished => this.#safely(() => {
                if (!finished) {
                    this.#dropDone(entry, drop);
                    return;
                }
                drop.ease({
                    scale_x: 0.3, scale_y: 0.1, translation_y: 0, opacity: 0,
                    duration: d.closeDropMs,
                    mode: Clutter.AnimationMode.EASE_IN_QUAD,
                    onStopped: () => this.#safely(() => this.#dropDone(entry, drop)),
                });
            }),
        });
    }

    // A drop actor hanging from the button, just below the menu in uiGroup, or null.
    #makeDrop(box, entry, m, start) {
        const anchor = this.#compat.dropAnchorOf(box);
        if (!anchor)
            return null;
        const size = Math.round(m.drop.sizePx * this.#compat.scaleFactor);
        const edge = this.#compat.barEdgeOf(box); // 0: hangs down from a top bar
        const drop = new St.Widget({style_class: PANEL_MENU.dropClass, reactive: false, width: size, height: size});
        drop.set_pivot_point(0.5, edge);
        drop.set_position(Math.round(anchor.x - size / 2), Math.round(edge ? anchor.y - size : anchor.y));
        drop.set(start);
        if (!this.#compat.addOverlayBelow(drop, box)) {
            drop.destroy();
            return null;
        }
        entry.drops.add(drop);
        drop.connect('destroy', () => entry.drops.delete(drop));
        return drop;
    }

    // Each drop is destroyed exactly once: on finish, on interrupt, on release.
    #dropDone(entry, drop) {
        if (!entry.drops.delete(drop))
            return;
        drop.remove_all_transitions();
        drop.destroy();
    }

    #sag(box, d) {
        const sag = Math.round(d.sagPx * this.#compat.scaleFactor);
        return this.#compat.barEdgeOf(box) ? -sag : sag;
    }

    // Glass scale at which it covers the (stretched) drop.
    #dropScale(glass, size, d) {
        const fit = (target, length) => length > 0 ? Math.min(1, Math.max(d.minScale, target / length)) : d.minScale;
        return {scale_x: fit(size, glass.width), scale_y: fit(size * d.stretchY, glass.height)};
    }

    // Pivot on the glass edge nearest the bar, under the centre of the button that opened it.
    // Measured from the untransformed glass (its parent's position + its allocation), so it is
    // right even while the glass is scaled.
    #placePivot(box, glass) {
        const source = this.#compat.sourceActorOf(box);
        const parent = glass.get_parent();
        let x = 0.5;
        if (source && parent && glass.width > 0) {
            const [parentX] = parent.get_transformed_position();
            const [sourceX] = source.get_transformed_position();
            const [sourceWidth] = source.get_transformed_size();
            x = Math.min(1, Math.max(0, (sourceX + sourceWidth / 2 - parentX - glass.x) / glass.width));
        }
        glass.set_pivot_point(x, this.#compat.barEdgeOf(box));
    }

    #fadeInChildren(glass, entry, m) {
        const children = glass.get_children()
            .filter(child => child.visible && child.opacity === 255 && !child.get_transition('opacity'))
            .slice(0, m.maxStaggered);
        children.forEach((child, i) => {
            const destroyId = child.connect('destroy', () => {
                entry.children = entry.children.filter(c => c.actor !== child);
            });
            entry.children.push({actor: child, destroyId});
            child.opacity = 0;
            easeWithCurve(child, {opacity: 255}, {
                duration: m.contentMs,
                delay: m.contentDelayMs + i * m.staggerMs,
                curve: m.contentCurve,
                fallbackMode: Clutter.AnimationMode.EASE_OUT_CUBIC,
            });
        });
    }

    #track(glass) {
        const [x, y] = glass.get_pivot_point();
        const entry = {pivot: {x, y}, destroyId: 0, allocationId: 0, children: [], drops: new Set()};
        entry.destroyId = glass.connect('destroy', () => this.#tracked.delete(glass));
        this.#tracked.set(glass, entry);
        return entry;
    }

    #release(glass) {
        const entry = this.#tracked.get(glass);
        if (!entry)
            return;
        this.#tracked.delete(glass);
        if (this.#current === glass)
            this.#current = null;
        glass.disconnect(entry.destroyId);
        if (entry.allocationId)
            glass.disconnect(entry.allocationId);
        for (const {actor, destroyId} of entry.children) {
            actor.disconnect(destroyId);
            actor.remove_transition('opacity');
            actor.opacity = 255;
        }
        for (const drop of [...entry.drops])
            this.#dropDone(entry, drop);
        resetGlass(glass, entry.pivot);
    }

    #releaseAll() {
        for (const glass of [...this.#tracked.keys()])
            this.#release(glass);
    }

    // Our part must never break a menu: on the first error, reset everything and leave
    // menus to GNOME's own motion until the module is restarted.
    #safely(fn) {
        try {
            fn();
        } catch (e) {
            if (!this.#broken)
                this.#log.warn(`popup motion failed; menus use GNOME's own motion until restart: ${e}`);
            this.#broken = true;
            try {
                this.#releaseAll();
            } catch (e2) {
                this.#log.warn(`reset after failure also failed: ${e2}`);
            }
        }
    }
}
