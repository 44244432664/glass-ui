import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';
import {PANEL_BG_CLASS} from './constants.js';

/**
 * Non-reactive glass capsule drawn BEHIND the transparent, full-size top panel.
 * Sibling of panelBox in uiGroup, bound to panelBox's geometry and inset by the gaps.
 * The panel itself is not moved or resized by this class, so hitboxes are unchanged.
 */
export class PanelBackground {
    #panelBox;
    #uiGroup;
    #actor = null;
    #constraints = null;
    #bindings = [];

    constructor({panelBox, uiGroup}) {
        this.#panelBox = panelBox;
        this.#uiGroup = uiGroup;
    }

    enable() {
        this.#actor = new St.Widget({
            style_class: PANEL_BG_CLASS,
            reactive: false,
            can_focus: false,
            track_hover: false,
        });
        this.#uiGroup.insert_child_below(this.#actor, this.#panelBox);
        const bind = coordinate => {
            const c = new Clutter.BindConstraint({source: this.#panelBox, coordinate, offset: 0});
            this.#actor.add_constraint(c);
            return c;
        };
        this.#constraints = {
            x: bind(Clutter.BindCoordinate.X),
            y: bind(Clutter.BindCoordinate.Y),
            width: bind(Clutter.BindCoordinate.WIDTH),
            height: bind(Clutter.BindCoordinate.HEIGHT),
        };
        for (const prop of ['visible', 'opacity', 'translation-y']) {
            this.#bindings.push(this.#panelBox.bind_property(
                prop, this.#actor, prop, GObject.BindingFlags.SYNC_CREATE));
        }
    }

    /** Insets in logical px (tokens). Constraint offsets are physical px: scale them. */
    setInsets(gapX, gapY) {
        if (!this.#constraints)
            return;
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        this.#constraints.x.offset = gapX * scale;
        this.#constraints.width.offset = -2 * gapX * scale;
        this.#constraints.y.offset = gapY * scale;
        this.#constraints.height.offset = -2 * gapY * scale;
    }

    disable() {
        for (const binding of this.#bindings)
            binding.unbind();
        this.#bindings = [];
        this.#actor?.destroy(); // its constraints are destroyed with it
        this.#actor = null;
        this.#constraints = null;
    }
}
