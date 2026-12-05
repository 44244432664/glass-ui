# Glass Tweaks

A small GNOME-Tweaks-style app that puts two tools in one window:

- **Glass UI**: the *Glass UI for Ubuntu* GNOME Shell extension (from `custom_ui`).
- **Cursors**: the Windows `.ani`/`.cur` → Linux cursor theme converter (from `cursor`).

Built with GTK 4 + libadwaita on the system Python, so there's nothing to install.
Ubuntu 24.04 ships everything it needs, apart from the three converter packages in
`requirements.txt` (see **Maintenance → Repair cursor converter**).

> **This is the `appimage` branch: GPL-3.0-or-later** (see [`LICENSE`](LICENSE)).
> `main` holds the same source under **MIT**. This branch adds the AppImage packaging
> (`packaging/build-appimage.sh`) and is GPL because that build
> bundles win2xcur, which is GPL. Details in [Licenses and third-party code](#licenses-and-third-party-code).

## Build the AppImage

The ready-made file is in `releases/`; run `chmod +x` on it if needed. To rebuild:

```bash
# needs appimagetool on PATH, mksquashfs, rsync, ImageMagick, and a populated .venv
packaging/build-appimage.sh      # -> dist/Glass_Tweaks-<version>-x86_64.AppImage
```

The AppImage bundles the app, the Glass UI extension, the cursor converter and win2xcur,
Wand and NumPy; GTK 4, libadwaita, PyGObject, gjs and ImageMagick come from Ubuntu.
Converted cursors are stored in `~/.local/share/glass-tweaks/cursors/`.

## Trademarks

Glass UI for Ubuntu and Glass Tweaks are independent projects. They are not affiliated with,
endorsed by or sponsored by Canonical Ltd. or the GNOME Foundation. Ubuntu is a registered
trademark of Canonical Ltd.; GNOME is a trademark of the GNOME Foundation. The names are used
only to say what the software works with.

## Start it

```bash
./glass-tweaks
```

To add it to your app grid (writes one file to `~/.local/share/applications`):

```bash
./install-desktop-entry.sh            # add
./install-desktop-entry.sh --remove   # remove
```

## What each page does

| Page | You can |
|---|---|
| **Glass UI** | Turn the extension on/off · install/update it · pick a style and effects quality · turn each part (top bar, dock, window switcher, Terminal, liquid popups) on or off · fine-tune the **top bar**, its **button pills** and the **dock** separately · open the full extension settings |
| **Cursors** | Pick the pointer style and size with a live animated preview · “Use” a converted theme (installs it for you and switches to it) · change a theme’s size · convert a Windows cursor set · add your own folder of `.ani`/`.cur` files |
| **Maintenance** | Back up GNOME settings · remove Glass UI · run health checks · open the relevant folders |

Long jobs open a progress window with a **Details** log. Closing it cancels the job.

### Fine-tuning the glass

The Glass UI page lists each part under **Customize**, like GNOME Settings. Each row shows
whether that part is on and how many of its sliders you changed; click it to open that
part's own page with its on/off switch and sliders. Every change applies immediately:

| Page | Sliders |
|---|---|
| **Top bar** | Opacity · Darkness · Brightness · Glass shine · Edge highlight · Shadow strength · Shadow softness · Corner roundness · Gap from screen edge |
| **Top bar → Buttons** (pills) | Opacity · Darkness · Brightness · Hover highlight · Pressed highlight · Corner roundness |
| **Dock** | Opacity · Darkness · Brightness · Glass shine · Edge highlight · Shadow strength · Corner roundness · Gap from screen edge · Icon hover highlight · Focused app highlight |
| **Window switcher** | Opacity (30% by default) · Darkness · Brightness · Glass shine · Edge highlight · Shadow strength · Shadow softness · Corner roundness · Hover highlight · Selected highlight |
| **Terminal** (on/off: Glass Terminal) | Opacity · Title bar opacity · Glass shine · Edge highlight · Shadow strength · Shadow softness · Corner roundness |
| **Motion** (on/off: Liquid popups) | Animation length · Liquid motion · Popup open time · Popup open curve · Menu-switch morph |

- **Reset** in a group's header restores that group's sliders only. Other sections
  and the on/off switches are untouched, and the confirmation offers Undo.
- The ↶ button on a row restores just that slider.
- "Undo all fine-tuning" (under Look) clears every slider and custom colour at once.
- **Default** (top right of Look) returns Glass UI to its original look from before this
  app: Glass Dark style, Balanced effects, 42% glass, every part on, no fine-tuning.
  Saved presets are kept, and the confirmation offers Undo.
- The pill **Opacity** is a minimum: the extension raises it on its own when the
  top bar gets so clear that its text would stop being readable.

The sliders need Glass UI **version 2** (bundled here). If an older copy is installed,
the page says so: click **Update**, then log out and back in.
Older saved settings and presets are converted automatically and keep their look.

## Safety

- Nothing uses `sudo` or touches system folders. Everything is written to your user
  folders: `~/.local/share/gnome-shell/extensions`, `~/.local/share/icons`, `~/.icons`.
- Installing or removing Glass UI makes a settings backup first
  (`~/gnome-ui-backup-<date>/`). Removal never bulk-restores settings: the
  backup's `README.txt` shows how to restore one part at a time.
- On Wayland, a newly installed or updated extension loads after you log out and back in.
- Changing the pointer style or size uses the same GNOME setting as GNOME Tweaks
  (`org.gnome.desktop.interface cursor-theme` / `cursor-size`). Some apps only show a
  new pointer after you reopen them.

## Layout

```text
tweaks/
├── glass-tweaks               # launcher
├── install-desktop-entry.sh
├── app/glass_tweaks/          # the app (Python, GTK 4 / libadwaita)
│   ├── backend/glass.py       #   extension settings, D-Bus state, install commands
│   ├── backend/cursors.py     #   theme discovery, converter commands
│   ├── xcursor.py             #   tiny Xcursor reader for previews
│   ├── runner.py              #   runs command steps without freezing the UI
│   └── ui/                    #   window, pages, dialogs
├── custom_ui/                # Glass UI project, original internal layout
│   ├── src/                  #   extension, scripts, tests
│   ├── docs/, plan/, tasks/  #   project documentation and task history
│   └── package.json          #   optional development tooling
├── cursor/                   # cursor project, original internal layout
│   └── scripts/              #   converter, tests, documentation
├── .venv/                    # the one Python environment for both projects
├── requirements.txt          #   its packages (converter + Glass UI dev tooling)
├── packaging/                # AppImage build (this branch)
├── LICENSE                   # MIT on main, GPL-3.0-or-later on appimage
├── cursors/                  # all cursor assets (not in the repository)
│   ├── windows/              #   .ani/.cur sets and installer metadata (disposable)
│   └── local/                #   generated Xcursor themes and reference assets
├── components/               # compatibility links to the two projects
├── migration-backup/         # original source archives and file manifest
└── tests/test_core.py
```

The projects now live here. The newer Glass UI version 2 code used by this app
is preserved; the older source versions are saved in `migration-backup/`.
The original project files keep their internal paths. The old `components/glass-ui`
and `components/cursor-tool` paths are compatibility links.

Cursor assets from `Downloads/cursor` are consolidated in `cursors/`.
Each `windows/<folder>` converts to `local/<folder>` with the same folder name;
`--name` still changes only the display name. Windows input files may be deleted
after conversion: existing local themes remain usable. The converter's Python
environment is the shared `tweaks/.venv`.

The old `cursor/wincur` and `cursor/output` paths are compatibility links to
`cursors/windows` and `cursors/local`, so existing commands still work. Original
image and Xcursor reference packages are retained under `local`; the older raw
Kanade output is in `local/references/Kanade Cursor animation/output`.
The app resolves project paths from its own location, so launching from another
working directory works. Existing desktop entries still point at `glass-tweaks`.

The migration is complete: the old `Downloads/custom_ui` and `Downloads/cursor`
folders no longer exist. Glass UI's local development state moved with it into
`custom_ui/` (`node_modules/` for ESLint, `.nested/` nested-shell home and logs,
`.audit/` machine audits; all git-ignored). Both projects use the shared `.venv`.
Historical reports retain the paths recorded when they ran.

## Licenses and third-party code

This is a summary, not legal advice. Check each project's own license text before
redistributing.

### This project

| Branch | What it is | License |
|---|---|---|
| `main` | Source: the app, Glass UI extension, cursor converter wrapper, tests | **MIT** (`LICENSE`) |
| `appimage` | `main` + `packaging/` to build an AppImage that bundles win2xcur, Wand and NumPy | **GPL-3.0-or-later** (`LICENSE`) |

The built AppImage is committed on the `appimage` branch only, as
`releases/Glass_Tweaks-0.1.0-x86_64.AppImage` (GPL-3.0-or-later; the unmodified win2xcur source is in `licenses/source/`; it carries its license texts
inside, under `opt/glass-tweaks/licenses/`, and in `licenses/` here). `main` has no binary. To rebuild it, use
`packaging/build-appimage.sh` on the `appimage` branch (needs `appimagetool` on `PATH`, `mksquashfs`, `rsync`, ImageMagick and a
populated `.venv`). Cursor image sets (`cursors/windows`, `cursors/local`) are not in the repo:
they are third-party artwork whose licenses are unknown.

### Code this project uses

| Component | Used for | License | How it is used |
|---|---|---|---|
| [win2xcur](https://github.com/quantum5/win2xcur) 0.2.1 | `.ani`/`.cur` to Xcursor conversion | **GPL-3.0-or-later** | `pip` dependency, imported by `cursor/scripts`; bundled in the AppImage |
| [Wand](https://docs.wand-py.org/) 0.6.13 | ImageMagick bindings | MIT | `pip` dependency; bundled in the AppImage |
| [NumPy](https://numpy.org/) 1.26.4 | Image arrays | BSD-3-Clause (its wheel also ships OpenBLAS, BSD-3-Clause, and libgfortran/libquadmath, GPL-3.0 with the GCC Runtime Library Exception / LGPL) | `pip` dependency; bundled in the AppImage |
| shellcheck-py 0.11.0.1 | Glass UI dev linting only | MIT wrapper; ShellCheck itself is GPL-3.0 | dev tooling, never shipped |
| GTK 4, libadwaita, PyGObject | The app's window | LGPL-2.1-or-later | system packages, not bundled |
| GJS | Runs the extension's unit tests and appearance helper | MIT and LGPL-2.0-or-later | system package, not bundled |
| ImageMagick (MagickWand) | Image work behind Wand | ImageMagick License (Apache-2.0-style) | system package, not bundled |
| libXcursor, xcursorgen | Cursor format support and validation | MIT-style | system packages, not bundled |
| Python 3 | Runtime | PSF License | system Python |

### Why `main` is MIT but the AppImage is GPL

win2xcur is GPL-3.0-or-later and `cursor/scripts` imports it. The MIT-licensed source files
here can be published under MIT on their own, but a program that combines them with win2xcur
is a GPL work when distributed. The `appimage` branch is that combined distribution, so it is
GPL-3.0-or-later, and anyone receiving an AppImage is entitled to the corresponding source
(this repository). If you only run from source (`./glass-tweaks` with your own `.venv`), you
install win2xcur yourself and nothing is redistributed.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The app's **Maintenance → Health checks** page also runs the extension's own unit
tests and the converter's dependency check.

## If the cursor converter breaks

Its Python packages live in the shared `tweaks/.venv`. If you move the
`tweaks` folder and the converter stops working, use **Maintenance → Repair cursor
converter**. It recreates that environment and downloads win2xcur, Wand and NumPy.
To (re)create the full environment, including Glass UI's ShellCheck tooling:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
