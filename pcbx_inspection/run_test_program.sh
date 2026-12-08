#!/usr/bin/env bash
# run_test_program.sh - start the TEST PROGRAM (inspect PCB images chosen from
# files instead of the chamber cameras). Independent of run_pcbx.sh / main.py.
#   ./run_test_program.sh                       # window
#   ./run_test_program.sh --profile pcb_x_public_demo
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HOME/pcbx-venv"
cd "$APP_DIR" || exit 1
# shellcheck disable=SC1091
[ -f "$VENV/bin/activate" ] && source "$VENV/bin/activate"
exec python test_program.py --windowed "$@"
