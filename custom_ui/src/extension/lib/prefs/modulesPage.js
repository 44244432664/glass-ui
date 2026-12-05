import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import {MODULE_INFO} from '../core/moduleInfo.js';

export function buildModulesPage(settings) {
    const page = new Adw.PreferencesPage({title: 'Modules', icon_name: 'view-grid-symbolic'});
    const group = new Adw.PreferencesGroup({description: 'Turning a module off restores the stock look of that part.'});
    page.add(group);
    for (const info of MODULE_INFO) {
        const row = new Adw.SwitchRow({title: info.title, subtitle: info.description});
        settings.bind(info.settingsKey, row, 'active', Gio.SettingsBindFlags.DEFAULT);
        group.add(row);
    }
    return page;
}
