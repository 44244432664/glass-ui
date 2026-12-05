# Runtime Verification and Ready-to-Use Themes

Verified on 2026-11-13. The converter reads the project's `wincur/` folder and
publishes validated Linux Xcursor themes under `output/`, preserving each
source folder name exactly.

## Generated output

| Windows source folder | Linux theme folder and ID |
|---|---|
| `wincur/ani file-animation-MMJ` | `output/ani file-animation-MMJ` |
| `wincur/ani file-animation-N25` | `output/ani file-animation-N25` |
| `wincur/Ichika Cursor animation` | `output/Ichika Cursor animation` |
| `wincur/Kanade Cursor animation` | `output/Kanade Cursor animation` |
| `wincur/VS` | `output/VS` |

Each theme contains `index.theme`, `conversion-report.json`, 17 canonical
Xcursor files, and 90 relative cursor aliases. Display names from `install.inf`
are retained in metadata and do not rename the output folders.

The previous display-name-based output folders and their verification report
were moved to the backup recorded in `superseded_output_backup` in the
[machine-readable verification report](../../output/verification-report.json).

## Verification performed

- All **162 automated tests passed**.
- A default `batch` command run from `/tmp` used the project's `wincur/` and
  `output/` folders and converted all five sets, accounting for **85 sources**.
- Every generated theme passed independent binary, metadata, role, alias,
  animation timing, dimensions, hotspot, and source-accounting validation.
- The generated themes were installed into temporary user homes and discovered
  through normal system libXcursor lookup, including names with spaces and
  uppercase characters.
- All 107 cursor names per generated theme loaded at requested sizes 24 and
  32: **1,070 native-load checks**. Each loaded frame's dimensions, hotspot,
  delay, and pixel hash matched direct file loading.
- Additional automated native loading checks covered Unicode and long source
  folder names without renaming them.
- SHA-256 hashes of all 866 source/reference files in `wincur/`,
  `virtual singer animated/`, and `N25 animated/` remained unchanged.

Installation checks used temporary homes. Visual desktop checks were not
performed. Follow [`UBUNTU-ACCEPTANCE.md`](UBUNTU-ACCEPTANCE.md) for manual
animation, transparency, and click-alignment checks.

Requested sizes 24 and 32 select available source-sized images; conversion
does not resample or crop the original artwork.

## Generate, validate, and install

From the project root, regenerate existing themes explicitly:

```bash
.venv/bin/python scripts/cursor_theme.py batch --overwrite
.venv/bin/python scripts/cursor_theme.py validate "output/VS"
.venv/bin/python scripts/cursor_theme.py install "output/VS"
```

Installation uses the source folder name as its theme ID and does not activate
the theme. The [project README](../../README.md) describes activation.

## Repeat tests

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover \
  -s scripts/tests -p 'test_*.py' -q
```

Tests use temporary themes and homes and do not change the active desktop
cursor.
