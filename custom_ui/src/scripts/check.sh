#!/usr/bin/env bash
# Read-only static checks for the whole repo. Usage: bash src/scripts/check.sh
# Prints PASS / FAIL / SKIP per check; exits 1 if any check failed.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"

uuid='ubuntu-glass@Luma'
python='../.venv/bin/python3'  # shared tweaks/.venv
[[ -x "$python" ]] || python='python3'
schema_file='schemas/org.gnome.shell.extensions.ubuntu-glass.gschema.xml'
failed=0
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; failed=1; }
skip() { echo "SKIP  $1 ($2)"; }

# 1. ESLint
if [[ -x node_modules/.bin/eslint ]]; then
    if node_modules/.bin/eslint --no-error-on-unmatched-pattern src eslint.config.js; then pass eslint; else fail eslint; fi
else
    skip eslint 'run npm install'
fi

# 2. shellcheck
if [[ -x ../.venv/bin/shellcheck ]]; then
    mapfile -t scripts < <(find src/scripts -name '*.sh' | sort)
    if ../.venv/bin/shellcheck "${scripts[@]}"; then pass shellcheck; else fail shellcheck; fi
else
    skip shellcheck 'pip install -r ../requirements.txt into ../.venv'
fi

# 3. metadata.json is valid JSON with our UUID
if [[ -f src/extension/metadata.json ]]; then
    if "$python" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["uuid"]==sys.argv[2], d["uuid"]' \
        src/extension/metadata.json "$uuid"; then pass metadata; else fail metadata; fi
else
    skip metadata 'no metadata.json yet'
fi

# 4. Schema compiles (into a temp dir, never into src/)
if [[ -f "src/extension/$schema_file" ]]; then
    if glib-compile-schemas --strict --targetdir="$tmp" src/extension/schemas; then pass schemas; else fail schemas; fi
else
    skip schemas 'no schema yet'
fi

# 5. Unit tests (plain gjs, no shell needed)
if [[ -f src/tests/run.js ]]; then
    if gjs -m src/tests/run.js; then pass unit-tests; else fail unit-tests; fi
else
    skip unit-tests 'no src/tests/run.js yet'
fi

# 6. gnome-extensions pack succeeds
if [[ -f src/extension/metadata.json ]]; then
    pack_args=(--force --out-dir="$tmp")
    [[ -d src/extension/lib ]] && pack_args+=(--extra-source=lib)
    [[ -f "src/extension/$schema_file" ]] && pack_args+=(--schema="$schema_file")
    if gnome-extensions pack src/extension "${pack_args[@]}"; then pass pack; else fail pack; fi
else
    skip pack 'no extension yet'
fi

exit "$failed"
