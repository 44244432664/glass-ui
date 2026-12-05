#!/usr/bin/env bash
# Create or verify the project-local Python environment. This script never
# invokes sudo and never installs into the base/system interpreter.

set -uo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(dirname -- "$SCRIPT_DIR")"
# Shared with custom_ui: the environment lives in the parent tweaks folder.
VENV_DIR="${CURSOR_VENV_DIR:-$(dirname -- "$PROJECT_ROOT")/.venv}"
REQUIREMENTS_FILE="${CURSOR_REQUIREMENTS_FILE:-$SCRIPT_DIR/requirements.txt}"
BASE_PYTHON="${CURSOR_PYTHON:-python3}"
MODE="install"

usage() {
    cat <<'EOF'
Usage: bootstrap.sh [--check]

Without options, create/reuse .venv and install missing pinned dependencies.
With --check, verify the existing environment without creating or changing it.
EOF
}

case "${1:-}" in
    "") ;;
    --check) MODE="check" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown option: $1" >&2; usage >&2; exit 2 ;;
esac

if (( $# > 1 )); then
    echo "error: too many arguments" >&2
    usage >&2
    exit 2
fi

if [[ ! -f "$REQUIREMENTS_FILE" ]]; then
    echo "error: requirements file not found: $REQUIREMENTS_FILE" >&2
    exit 1
fi

VENV_PYTHON="$VENV_DIR/bin/python"

check_requirements() {
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH="$SCRIPT_DIR" \
        "$VENV_PYTHON" -m src.bootstrap --requirements "$REQUIREMENTS_FILE"
}

if [[ "$MODE" == "check" ]]; then
    if [[ ! -d "$VENV_DIR" ]]; then
        echo "error: virtual environment does not exist: $VENV_DIR" >&2
        exit 1
    fi
    if [[ ! -x "$VENV_PYTHON" ]]; then
        echo "error: virtual environment Python is missing or not executable: $VENV_PYTHON" >&2
        exit 1
    fi
    echo "Checking virtual environment: $VENV_DIR"
    check_requirements
    exit $?
fi

if [[ -e "$VENV_DIR" && ! -d "$VENV_DIR" ]]; then
    echo "error: virtual environment path exists but is not a directory: $VENV_DIR" >&2
    exit 1
fi

if [[ ! -d "$VENV_DIR" ]]; then
    if ! command -v "$BASE_PYTHON" >/dev/null 2>&1; then
        echo "error: Python interpreter not found: $BASE_PYTHON" >&2
        exit 1
    fi
    echo "Creating virtual environment: $VENV_DIR"
    if ! "$BASE_PYTHON" -m venv "$VENV_DIR"; then
        cat >&2 <<EOF
error: failed to create the virtual environment.
On Ubuntu, ensure Python venv support is installed (package: python3-venv).
No system package was installed automatically.
EOF
        exit 1
    fi
else
    echo "Reusing virtual environment: $VENV_DIR"
fi

if [[ ! -x "$VENV_PYTHON" ]]; then
    echo "error: virtual environment Python is missing or not executable: $VENV_PYTHON" >&2
    exit 1
fi

if ! "$VENV_PYTHON" -m pip --version >/dev/null 2>&1; then
    echo "error: pip is unavailable inside $VENV_DIR" >&2
    echo "Recreate the environment after ensuring python3-venv is installed." >&2
    exit 1
fi

if check_requirements; then
    echo "Pinned Python requirements are already satisfied; skipping installation."
else
    echo "Installing pinned Python requirements into: $VENV_DIR"
    if ! "$VENV_PYTHON" -m pip install \
        --disable-pip-version-check \
        --no-cache-dir \
        --requirement "$REQUIREMENTS_FILE"; then
        cat >&2 <<EOF
error: pip could not install the required packages.
Check network/index access, proxy settings, and the preceding pip error.
The base/system Python environment was not modified.
EOF
        exit 1
    fi
    if ! check_requirements; then
        echo "error: installed packages did not pass version/import verification" >&2
        exit 1
    fi
fi

cat <<EOF
Bootstrap complete.
Python: $VENV_PYTHON
Next check: "$VENV_PYTHON" "$SCRIPT_DIR/cursor_theme.py" doctor
EOF
