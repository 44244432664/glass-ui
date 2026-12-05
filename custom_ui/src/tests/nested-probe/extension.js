import GLib from 'gi://GLib';

// Never packed into the production extension. Refuse the live desktop.
export default class NestedProbe {
    enable() {
        if (!GLib.get_user_config_dir().endsWith('/.nested/config') ||
            !GLib.get_user_data_dir().endsWith('/.nested/data'))
            throw new Error('Probe requires the isolated .nested environment');
        this._previous = global.context.unsafe_mode;
        global.context.unsafe_mode = true;
    }

    disable() {
        global.context.unsafe_mode = this._previous ?? false;
    }
}
