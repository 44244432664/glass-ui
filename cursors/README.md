# Cursor assets

- `windows/<theme>/`: Windows `.ani`/`.cur` inputs and their `install.inf` files.
  These input files can be deleted after conversion.
- `local/<theme>/`: generated Xcursor themes used by Glass Tweaks. Installation,
  preview and resizing use these files without needing the Windows inputs.
- `local/N25 animated/`, `local/virtual singer animated/`, and
  `local/references/`: original image assets and older raw Xcursor reference files.
  They are preserved separately from the five generated themes.

Conversion keeps the exact source folder name: `windows/<folder>` becomes
`local/<folder>`. `--name` only changes the display name. Animation, hotspots,
frame timing and relative aliases are preserved. No themes were regenerated or
resized during the move. Existing installed themes and GNOME settings are unchanged.

The converter code and Python environment stay in `../cursor/`. Its `wincur` and
`output` paths are compatibility links. The app and CLI use the canonical paths
here. If you delete the `windows` directory itself, recreate it before adding
new inputs directly; already converted local themes remain usable.
