# Third-party code in the Glass Tweaks AppImage

This AppImage is distributed under **GPL-3.0-or-later** (see `GPL-3.0.txt` and the repository
`LICENSE`) because it bundles win2xcur. Corresponding source for everything written for this
project is the `appimage` branch of this repository; the bundled libraries below are
unmodified releases from PyPI.

| Bundled | Version | License | Source |
|---|---|---|---|
| win2xcur | 0.2.1 | GPL-3.0-or-later | https://github.com/quantum5/win2xcur , https://pypi.org/project/win2xcur/0.2.1/ |
| Wand | 0.6.13 | MIT (`Wand-MIT.txt`) | https://github.com/emcconville/wand |
| AppImage runtime (type 2, embedded by appimagetool) | continuous build, 2026-12 | MIT | https://github.com/AppImage/type2-runtime |
| NumPy | 1.26.4 | BSD-3-Clause, plus OpenBLAS (BSD-3-Clause) and libgfortran/libquadmath (GPL-3.0 with GCC Runtime Library Exception / LGPL); see `NumPy-BSD-and-bundled-libs.txt` | https://github.com/numpy/numpy |

Not bundled, used from the host Ubuntu system: GTK 4, libadwaita, PyGObject (LGPL-2.1+),
GJS (MIT/LGPL-2.0+), ImageMagick (ImageMagick License), libXcursor and xcursorgen (MIT-style),
Python 3 (PSF).

## Source for the GPL component

The exact win2xcur 0.2.1 source archive that was bundled is included in this repository as
`licenses/source/win2xcur-0.2.1.tar.gz` (SHA-256
`109d0a102db2f996c2e77c4bfd0f4f02639d8681506b6e1be06891775689963d`, from PyPI). It is unmodified.
The source for everything written for this project is this repository's `appimage` branch.
