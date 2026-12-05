# Third-party code

Status as of 2026-12-06, before the repository is made public.

## In the Glass UI extension (`src/extension`)

No third-party source code is copied or adapted. It was written for this project.

- It does **not** contain code from Blur My Shell, Dash to Dock, Rounded Window Corners Reborn,
  Burn My Windows or Caelestia. The only "blur" in the code is CSS `box-shadow` blur radius;
  there is no backdrop-blur effect (a static blur is a future plan only, see `architecture.md`).
- Dash to Dock (the Ubuntu Dock) is only *read*: the extension reads its public GSettings keys.
- Caelestia is a visual inspiration only.
- It imports GNOME Shell modules at runtime (`resource:///org/gnome/shell/...`), which are
  GPL-2.0-or-later and are not part of this repository.

## In Glass Tweaks (`app/`, `tests/`)

Written for this project. The one reused component is the Windows-cursor converter dependency:

| Component | License | Use |
|---|---|---|
| win2xcur 0.2.1 | GPL-3.0-or-later | imported by `cursor/scripts`; not copied into the source tree |
| Wand 0.6.13 | MIT | ImageMagick bindings |
| NumPy 1.26.4 | BSD-3-Clause | arrays |

See the top-level `README.md` for the full license table and branch policy.

If any code is ever copied or adapted, add it here with its source, version/commit, license
and files, and check that the license is compatible.
