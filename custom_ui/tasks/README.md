# Task cards: how to use them

Read this once before your first task. Each card is self-contained, but the shared
facts and habits are here so they aren't repeated 17 times.

## Order

Do tasks in this order. Never start a task whose `depends_on` tasks are not `done`.

| Order | Task | Plan | Depends on | Touches the live desktop? |
|---|---|---|---|---|
| 1 | T-001 git init | P-00 | — | No |
| 2 | T-002 audit | P-00 | — | No (read-only) |
| 3 | T-003 dev tooling | P-00 | T-001 | No |
| 4 | T-004 safety scripts | P-00 | T-001, T-003 | No |
| 5 | T-005 backup + rollback test | P-00 | T-004 | Writes a backup dir + one key in our own dconf path |
| 6 | T-006 baseline benchmark | P-00 | T-002, T-003 | Opens terminal windows |
| 7 | T-007 extension skeleton | P-01 | P-00 done | No |
| 8 | T-017 build + nested-shell scripts | P-01 | T-007 | Nested shell |
| 9 | T-008 pure theme core | P-01 | T-007 | No |
| 10 | T-009 ThemeManager | P-01 | T-008, T-017 | Nested shell |
| 11 | T-010 compat layer | P-01 | T-007, T-017 | Nested shell |
| 12 | T-011 dock module | P-01 | T-009, T-010, T-017 | Nested shell |
| 13 | T-012 panel background technique + ADR-005 | P-01 | T-009, T-010, T-017 | Nested shell |
| 14 | T-013 panel module | P-01 | T-012 | Nested shell |
| 15 | T-014 prefs v1 | P-01 | T-008, T-011, T-013 | Opens the prefs window (nested) |
| 16 | T-015 presets save/import/export | P-01 | T-014 | Same |
| 17 | T-016 Phase 1 verification | P-01 | T-011, T-013, T-015 | **Live install + enable** |

### P-08 Liquid popups (approved 2026-12-05 with defaults: popups stay 150–220 ms, morph on High only)

| Order | Task | Plan | Depends on | Touches the live desktop? |
|---|---|---|---|---|
| 18 | T-018 spike: hook, curve, geometry probes → ADR-007 | P-08 | — | Nested shell; read-only list of live extensions |
| 19 | T-019 popup motion tokens + `popupMotion()` | P-08 | T-018 | No |
| 20 | T-020 wiring: schema key, compat adapter, empty module | P-08 | T-018 | Nested shell |
| 21 | T-021 `lib/popups/ease.js` | P-08 | T-018, T-020 | Nested shell |
| 22 | T-022 liquid open/close | P-08 | T-019, T-020, T-021 | Nested shell |
| 23 | T-023 menu-switch morph (High) | P-08 | T-022 | Nested shell |
| 24 | T-024 verification + docs | P-08 | T-022, T-023 | **FINAL GATE: live install + enable only on the user's yes** |
| 25 | T-025 Glass Tweaks: popup motion options | P-08 | T-019, T-022 | Opens the Glass Tweaks app (it reads the extension; changes only our schema) |
| 26 | T-026 water-drop popup open (P-08 A1) | P-08 | T-022, T-023, T-024 | Nested only; live install needs the user's yes |

T-019 and T-020 may be done in either order. If ADR-007 (from T-018) says the glass geometry
is not reliable at open time ("Geometry C") or the switch order is reversed, T-023 is dropped
and T-024 skips its morph checks.

## Approval policy (user instruction, 2026-12-03; overrides `AGENT/rules/02-safety.md` §2 per `AGENTS.md` §2)

**No approvals during implementation. At most one approval, after the new UI is built and
self-verified: the FINAL GATE in T-016 step 5.** The user may also answer "no" or say nothing;
then nothing is installed and the desktop stays stock.

Pre-approved, no prompt (all revertible, none touch the live desktop's behaviour):
- `git init -b main` (private, no remote, no push), `.gitignore`. **No commits** unless the user asks.
- Project-local installs: ESLint via npm into `node_modules/`, `shellcheck-py` into `.venv`.
- Nested GNOME Shell runs through `src/scripts/nested.sh` (isolated config; T-017 proves isolation).
- Backup (`backup.sh`), and the rollback test that writes only under our own dconf path.
- Baseline benchmark, including opening and closing terminal windows.

Still forbidden, no approval can come from a card (rule 02 §1): `sudo`, anything under `/usr`,
`/etc`, `/opt`, `/var`; writing any gsettings/dconf key outside our own schema; touching other
extensions' settings; disabling reduced motion, accessibility or screen lock; `dconf load` of a
whole tree; `pkill gnome-shell`; logging out for the user; installing apt/snap/flatpak packages.
If a task seems to need one of these: **stop, and put it in the final handoff**; don't ask mid-way.

**Visual and feel checks** (does it look right, is it smooth) can't be done by an agent. Do not
wait for them. Every task writes its "needs the user" items into its Report; T-016 merges them into
**one handoff list**. Anything an agent *can* check (log lines, files, Looking Glass values,
settings round-trips) must be checked by the agent.

**Nothing live happens before the FINAL GATE.** After the user's yes: install, enable, journal
check, A/B benchmark, then the user's visual checklist. A journal error from our code means:
disable immediately, report, stop.

**Handoff** (the final message after T-016): what was built; what was verified (with output);
what only the user can verify (one checklist); the backup path; the exact rollback; open
questions and offers (e.g. frame-time tools, updating `AGENTS.md` §7, the first commit).

## Fixed names (do not change)

| Thing | Value |
|---|---|
| Extension UUID | `ubuntu-glass@Luma` |
| GSettings schema id | `org.gnome.shell.extensions.ubuntu-glass` |
| Schema path | `/org/gnome/shell/extensions/ubuntu-glass/` |
| Schema file | `src/extension/schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml` |
| Cache dir (generated CSS) | `$XDG_CACHE_HOME/ubuntu-glass/` (normally `~/.cache/ubuntu-glass/`) |
| Log prefix | `[ubuntu-glass:<module>]`, always via `createLogger()` from `lib/core/logger.js` |
| Our CSS class prefix | `ubuntu-glass-` (e.g. `ubuntu-glass-panel-bg`) |
| Selector root | every selector we generate starts with `#uiGroup` (see `lib/compat/selectors.js`) |
| Target | GNOME Shell **46** only, Wayland session, Ubuntu 24.04 |

## How to work a card

1. Set `status: in-progress` in the card. Append a dated line to `## Log`.
2. Read **Before you start**. Every file listed there is required reading.
3. Do the **Steps** in order. No approval prompts: see the Approval policy below.
4. Change only the files under **Files allowed to change**. If you need another file,
   stop and tell the user. Don't do it silently.
5. Run `bash src/scripts/check.sh` (exists from T-003 onward) and fix everything it reports.
6. Tick the **Acceptance** boxes you actually verified. Leave the others unticked and say why.
7. Fill **Report** from `AGENT/templates/report.md`. Separate *verified*, *checked
   statically* and *not verified (needs the user)*.
8. Set `status: review`. Do **not** commit unless the user asks (then: one commit,
   message `T-0nn: <title>`, ending with the attribution lines the session requires).

Stop and write it into the Report (don't improvise, don't prompt) when:
- an API named in a card does not exist or behaves differently than the card says;
- a check fails and the fix is outside the card's files;
- the change is growing past ~300 lines.

## GJS cheat sheet (GNOME 46, ES modules)

```js
// Shell side (extension.js and lib/ except pure modules)
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import GObject from 'gi://GObject';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Config from 'resource:///org/gnome/shell/misc/config.js';            // Config.PACKAGE_VERSION === '46.0'
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js'; // ACTIVE = 1, INACTIVE = 2
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

// Prefs side (prefs.js and lib/prefs/): separate GTK4 process. NEVER import St, Clutter,
// Meta, Shell, Mtk or anything under resource:///org/gnome/shell/
import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';
import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';
```

- **Pure modules** (`lib/theme/`, `lib/style/css.js`, `lib/core/listeners.js`,
  `lib/core/logger.js`, `lib/core/moduleInfo.js`) import nothing from `gi://` except
  `GLib` if really needed. They run in plain `gjs` for unit tests and in prefs.
- No legacy `imports.*`. No top-level side effects (no actors, signals, timers or settings
  created at module load). Create everything in `enable()`.
- Style: 4-space indent, single quotes, semicolons, `const` by default, private fields `#x`
  are fine. ESLint enforces the rest.

## Pitfalls already found (read these)

1. **`settings.get_boolean('missing-key')` crashes the whole shell** (GSettings aborts).
   Every key we read must exist in the schema. A unit test (T-008) guards module keys.
2. **Loading a stylesheet emits the theme context `changed` signal.** Never reload the
   stylesheet *because of* `changed`. Only check whether ours is still loaded (T-009).
3. **Always call `St.ThemeContext.get_for_stage(global.stage).get_theme()` fresh.** The
   shell replaces the theme object on theme reload. Never store the theme object.
4. **Ubuntu Dock copies the dock background's top border onto the left side as an inline
   style.** Keep our dock border identical on all four sides (T-011).
5. **`Panel.vfunc_allocate` only lays out its three boxes.** Don't add children to
   `Main.panel` (T-012).
6. **The nested shell must use isolated config dirs** (`src/scripts/nested.sh` does this).
   Otherwise `gsettings`/`gnome-extensions` commands inside it change the *live* desktop.
7. **On Wayland a newly installed extension is only discovered after logout/login.**
   `Alt+F2 r` does not exist on Wayland.
8. **Timers:** `GLib.Source.remove()` on an already-finished source logs a critical.
   Use `Scope.idle()` / `Scope.timeout()` (T-007), which track this for you.
9. **CSS pixel values are scaled by St; Clutter constraint offsets are not.** Multiply
   constraint offsets by `St.ThemeContext.get_for_stage(global.stage).scale_factor`.

## Commands you will use

| Purpose | Command (from repo root) | Exists from |
|---|---|---|
| All static checks | `bash src/scripts/check.sh` | T-003 |
| Unit tests only | `gjs -m src/tests/run.js` | T-007 |
| Build zip | `bash src/scripts/build.sh` | T-017 |
| Run nested shell | `bash src/scripts/nested.sh` | T-017 |
| Talk to nested shell | `bash src/scripts/nested-ctl.sh <cmd…>` | T-017 |
| Backup | `bash src/scripts/backup.sh` | T-004 |
| Rollback | `bash src/scripts/rollback.sh [--dry-run] [BACKUP_DIR]` | T-004 |
