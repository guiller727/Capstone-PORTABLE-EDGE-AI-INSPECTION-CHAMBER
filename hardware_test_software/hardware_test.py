#!/usr/bin/env python3
"""
hardware_test.py - PCB X HARDWARE TEST SOFTWARE.

Checks the chamber hardware on the Raspberry Pi 5 before it is used for inspection:
both Camera Module 3 units, both WS2812B LED strips, the full LED + camera
sequence, and the four PCB placement orientations. Independent of the Main and
Test Software (it only reuses their drivers, config and analysis code from
../main_software; nothing there is changed).

    python hardware_test.py                     # window (800x400 and up)
    python hardware_test.py --simulate          # no hardware: simulated cameras/LEDs (results labelled SIMULATION)
    python hardware_test.py --cli all           # console: camera0 camera1 both led0 led1 sequence
    python hardware_test.py --cli led0 --led-hold 3
    python hardware_test.py --cli sequence --settle 0.4

Output: hardware_test_software/output/<date_time>/ (images, results.jsonl, log.txt).
"""
import argparse
import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN_DIR = HERE.parent / "main_software"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(MAIN_DIR))
os.chdir(MAIN_DIR)

import config as C                                       # noqa: E402
from hwtest import procedures as P                       # noqa: E402

OUTPUT_ROOT = HERE / "output"


def make_rig(args):
    if args.simulate:
        from hwtest.sim import make_sim_rig
        return make_sim_rig()
    from hwtest.hardware import Rig
    return Rig(simulate=False)


def ask(question):
    if not sys.stdin.isatty():
        return None
    a = input(f"{question} [y/n/?] ").strip().lower()
    return True if a.startswith("y") else False if a.startswith("n") else None


def run_cli(args):
    out_dir = P.new_output_dir(OUTPUT_ROOT)
    mode = "SIMULATION" if args.simulate else "HARDWARE"
    print(f"PCB X Hardware Test - {mode} - output {out_dir}")
    rig = make_rig(args)
    s = rig.slots
    print(f"  Camera 0 = '{s[0].name}' (CAM0), lit by LED 0 = '{s[0].led}' strip")
    print(f"  Camera 1 = '{s[1].name}' (CAM1), lit by LED 1 = '{s[1].led}' strip")
    print(f"  LED backend {rig.leds.backend}, settle {C.LED_SETTLE_S} s")
    tests = ["camera0", "camera1", "both", "led0", "led1", "sequence"] if "all" in args.cli else args.cli
    worst = "PASS"
    try:
        for t in tests:
            if t.startswith("camera"):
                res = P.camera_test(rig, int(t[-1]), preview_s=args.preview)
            elif t == "both":
                res = P.both_cameras_test(rig)
            elif t.startswith("led"):
                res = P.led_test(rig, int(t[-1]), hold_s=args.led_hold, confirm=ask)
            elif t == "sequence":
                res = P.sequence_test(rig, settle_s=args.settle)
            else:
                print("unknown test", t)
                continue
            res.data["mode"] = mode
            P.save(res, out_dir)
            print(f"\n[{res.status:6}] {res.name}: {res.summary}")
            for sec, text, ok in res.steps:
                print(f"   {sec:7.3f}s {'  ' if ok else '!!'} {text}")
            order = {"PASS": 0, "REVIEW": 1, "FAIL": 2}
            worst = max(worst, res.status, key=order.get)
    finally:
        rig.close()
        print(f"\nLEDs off, cameras released. Overall: {worst} ({mode}). Results: {out_dir}")
    return {"PASS": 0, "REVIEW": 1, "FAIL": 2}[worst]


def main():
    ap = argparse.ArgumentParser(description="PCB X Hardware Test Software")
    ap.add_argument("--simulate", action="store_true", help="simulated cameras and LEDs (no hardware)")
    ap.add_argument("--cli", nargs="+", metavar="TEST",
                    help="console mode: all | camera0 camera1 both led0 led1 sequence")
    ap.add_argument("--settle", type=float, default=None, help="LED settle time before capture, s "
                    f"(default config LED_SETTLE_S = {C.LED_SETTLE_S})")
    ap.add_argument("--led-hold", type=float, default=2.0, help="how long an LED test keeps the LED on, s")
    ap.add_argument("--preview", type=float, default=2.0, help="live preview length in camera tests, s")
    ap.add_argument("--windowed", action="store_true")
    args = ap.parse_args()
    if args.settle is not None:
        C.LED_SETTLE_S = args.settle
    OUTPUT_ROOT.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(OUTPUT_ROOT / "hardware_test.log"),
                                  logging.StreamHandler()] if args.cli else
                        [logging.FileHandler(OUTPUT_ROOT / "hardware_test.log")])
    if args.cli:
        sys.exit(run_cli(args))
    from hwtest.gui import HardwareTestApp
    HardwareTestApp(make_rig(args), simulate=args.simulate, fullscreen=C.FULLSCREEN and not args.windowed,
                    output_root=OUTPUT_ROOT).run()


if __name__ == "__main__":
    main()
