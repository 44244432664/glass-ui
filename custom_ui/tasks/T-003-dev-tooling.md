---
id: T-003
title: Project-local dev tooling (ESLint, shellcheck, check.sh)
plan: P-00
status: review
depends_on: [T-001]
---

# T-003: Project-local dev tooling (ESLint, shellcheck, check.sh)

## What
Give every later task one command that runs all static checks:
`bash src/scripts/check.sh`. Install ESLint (npm devDependency, in the repo only) and
shellcheck (pip package `shellcheck-py`, into `.venv` only). Nothing is installed
system-wide. The user pre-approved this (project-local only; no prompt).

## Before you start
- Read `AGENT/rules/06-testing.md` §1, `AGENT/rules/04-code.md` §6, `tasks/README.md`.
- Check versions: `node --version` (needs ≥ 18; the machine has v24), `npm --version`,
  `.venv/bin/python3 --version`.

## Steps
1. Run (pre-approved; project-local only):
   ```bash
   cd /home/luma/Downloads/custom_ui
   npm install --save-dev eslint@^9 @eslint/js@^9 globals@^15
   .venv/bin/pip install shellcheck-py
   ```
   Changes: creates `package.json`, `package-lock.json`, `node_modules/` (git-ignored);
   adds `shellcheck-py` to `.venv`. Undo: `rm -rf node_modules package-lock.json` and
   `.venv/bin/pip uninstall -y shellcheck-py`.
2. Before running npm, create `package.json` with exactly:
   ```json
   {
     "name": "ubuntu-glass-ui",
     "private": true,
     "type": "module",
     "description": "Dev tooling only. The GNOME Shell extension itself has no npm dependencies.",
     "scripts": {
       "lint": "eslint --no-error-on-unmatched-pattern src",
       "check": "bash src/scripts/check.sh"
     }
   }
   ```
3. After a "yes", run the two install commands. Then confirm `.venv/bin/shellcheck --version` works.
4. Create `eslint.config.js` in the repo root:
   ```js
   import js from '@eslint/js';
   import globals from 'globals';

   // Globals GNOME Shell / GJS provide at runtime.
   const gjsGlobals = {
       global: 'readonly',
       log: 'readonly',
       logError: 'readonly',
       print: 'readonly',
       printerr: 'readonly',
       console: 'readonly',
       TextEncoder: 'readonly',
       TextDecoder: 'readonly',
   };

   // Modules that only exist inside the running shell.
   const shellOnly = [
       'gi://St', 'gi://Clutter', 'gi://Meta', 'gi://Shell', 'gi://Mtk',
       'resource:///org/gnome/shell/ui/main.js',
   ].map(name => ({name, message: 'Shell-only module: not allowed here.'}));

   // Modules that only exist in the prefs (GTK) process.
   const prefsOnly = ['gi://Gtk', 'gi://Adw', 'gi://Gdk']
       .map(name => ({name, message: 'GTK-only module: not allowed here.'}));

   export default [
       {ignores: ['node_modules/**', 'build/**', '.nested/**', '.venv/**']},
       js.configs.recommended,
       {
           files: ['**/*.js'],
           languageOptions: {
               ecmaVersion: 2022,
               sourceType: 'module',
               globals: gjsGlobals,
           },
           rules: {
               'no-restricted-globals': ['error', {name: 'imports', message: 'Use ES module imports (GNOME 45+).'}],
               'no-unused-vars': ['error', {argsIgnorePattern: '^_', varsIgnorePattern: '^_'}],
               'prefer-const': 'error',
               'no-var': 'error',
               'eqeqeq': ['error', 'smart'],
               'quotes': ['error', 'single', {avoidEscape: true, allowTemplateLiterals: true}],
               'semi': ['error', 'always'],
               'indent': ['error', 4, {SwitchCase: 1}],
               'no-console': 'off',
           },
       },
       {
           // Prefs run in a separate GTK process.
           files: ['src/extension/prefs.js', 'src/extension/lib/prefs/**/*.js'],
           rules: {'no-restricted-imports': ['error', {paths: shellOnly}]},
       },
       {
           // Pure modules: shared by shell, prefs and plain-gjs unit tests.
           files: [
               'src/extension/lib/theme/**/*.js',
               'src/extension/lib/style/css.js',
               'src/extension/lib/core/listeners.js',
               'src/extension/lib/core/logger.js',
               'src/extension/lib/core/moduleInfo.js',
           ],
           rules: {'no-restricted-imports': ['error', {paths: [...shellOnly, ...prefsOnly]}]},
       },
       {
           files: ['eslint.config.js'],
           languageOptions: {globals: globals.node},
       },
   ];
   ```
   Note: `quotes`, `semi` and `indent` are deprecated in ESLint 9 but still work. If ESLint
   prints only deprecation warnings, that is fine; record it in the Log.
5. Create `src/scripts/check.sh` (make it executable with `chmod +x`):
   ```bash
   #!/usr/bin/env bash
   # Read-only static checks for the whole repo. Usage: bash src/scripts/check.sh
   # Prints PASS / FAIL / SKIP per check; exits 1 if any check failed.
   set -euo pipefail

   root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
   cd "$root"

   uuid='ubuntu-glass@Luma'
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
   if [[ -x .venv/bin/shellcheck ]]; then
       mapfile -t scripts < <(find src/scripts -name '*.sh' | sort)
       if .venv/bin/shellcheck "${scripts[@]}"; then pass shellcheck; else fail shellcheck; fi
   else
       skip shellcheck 'pip install shellcheck-py into .venv'
   fi

   # 3. metadata.json is valid JSON with our UUID
   if [[ -f src/extension/metadata.json ]]; then
       if .venv/bin/python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["uuid"]==sys.argv[2], d["uuid"]' \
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
   ```
6. Run `bash src/scripts/check.sh`. Expected now: `PASS eslint`, `PASS shellcheck`, and SKIP
   for everything else. Fix any shellcheck finding in `check.sh` itself.

## Files allowed to change
- `package.json`, `package-lock.json` (new)
- `eslint.config.js` (new)
- `src/scripts/check.sh` (new)
- `node_modules/` (git-ignored), `.venv/` (git-ignored; only `shellcheck-py` added)

## Acceptance
- [ ] User said "yes" to step 1 before anything was installed
- [ ] `bash src/scripts/check.sh` exits 0, printing PASS for eslint and shellcheck and SKIP for the rest
- [ ] `git status --short` shows only `package.json`, `package-lock.json`, `eslint.config.js`, `src/` as new
- [ ] Nothing installed outside the repo and `.venv` (`npm ls -g --depth=0` unchanged)

## Rollback
`rm -rf node_modules package.json package-lock.json eslint.config.js src/scripts/check.sh`
and `.venv/bin/pip uninstall -y shellcheck-py`.

## Log
<!-- implementer appends: date, what was done, decisions, problems -->
2026-12-03: Installed eslint 9.39.5 (npm, project-local) and shellcheck-py 0.11.0 (.venv). Wrote package.json, eslint.config.js, src/scripts/check.sh. check.sh passes (eslint, shellcheck; rest SKIP). `npm ls -g` unchanged.

## Report
**Verified:** see Log (commands run and output checked).
**Not verified / needs the user:** nothing visual in this task. Awaiting reviewer sign-off (not self-signed).
