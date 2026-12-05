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
            'src/extension/lib/*/css.js',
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
