#!/usr/bin/env bash
# Build the extension zip into build/. Usage: build.sh  (prints the zip path)
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
uuid='ubuntu-glass@Luma'
mkdir -p "$root/build"
gnome-extensions pack "$root/src/extension" \
    --extra-source=lib \
    --schema=schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml \
    --out-dir="$root/build" --force
echo "$root/build/$uuid.shell-extension.zip"
