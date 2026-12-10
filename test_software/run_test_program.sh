#!/usr/bin/env bash
# run_test_program.sh - start the TEST SOFTWARE (inspect PCB images chosen from
# files instead of the chamber cameras). Independent of the Main Software's
# run_pcbx.sh; uses the same code/models from ../main_software.
#   ./run_test_program.sh                       # window
#   ./run_test_program.sh --profile pcb_x_v4    # older profile
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HOME/pcbx-venv"
# shellcheck disable=SC1091
[ -f "$VENV/bin/activate" ] && source "$VENV/bin/activate"
exec python "$HERE/test_program.py" --windowed "$@"
