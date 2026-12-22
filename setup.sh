#!/usr/bin/env bash
# One-time setup. Run from any shell, including fish:   bash setup.sh
# Creates a virtual environment in ~/venvs/pmem, installs packages, and checks everything.
cd "$(dirname "$0")" || exit 1
VENV="$HOME/venvs/pmem"
PY="$VENV/bin/python"

if ! "$PY" -m pip --version >/dev/null 2>&1; then
    echo "== Creating the virtual environment in $VENV"
    if ! python3 -m venv "$VENV"; then
        echo
        echo "Ubuntu is missing the venv package. Run this, then run setup.sh again:"
        echo "    sudo apt install python3-venv"
        exit 1
    fi
fi

echo "== Installing packages"
"$PY" -m pip install --quiet --disable-pip-version-check -r requirements.txt || exit 1

echo "== Checking this computer and the API key"
"$PY" check_setup.py --ping-api

echo "== Dry run with fake models"
"$PY" run.py --dry-run || exit 1

echo
echo "Setup finished. In each new fish terminal, first run:"
echo "    source ~/venvs/pmem/bin/activate.fish"
