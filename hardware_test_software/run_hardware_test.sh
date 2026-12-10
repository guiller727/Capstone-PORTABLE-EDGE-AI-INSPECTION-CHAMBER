#!/usr/bin/env bash
# run_hardware_test.sh - start the HARDWARE TEST SOFTWARE on the Raspberry Pi.
#   ./run_hardware_test.sh                 # window
#   ./run_hardware_test.sh --cli all       # console
#   ./run_hardware_test.sh --simulate      # no hardware (results labelled SIMULATION)
# Stop the Main Software first: two programs cannot open the same cameras / SPI LEDs.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HOME/pcbx-venv"
# shellcheck disable=SC1091
[ -f "$VENV/bin/activate" ] && source "$VENV/bin/activate"
exec python "$HERE/hardware_test.py" "$@"
