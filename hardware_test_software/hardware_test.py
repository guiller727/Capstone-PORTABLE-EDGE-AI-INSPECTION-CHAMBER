#!/usr/bin/env python3
"""
hardware_test.py - PCB X HARDWARE TEST SOFTWARE.

Checks the chamber hardware on the Raspberry Pi 5 before it is used for inspection:
both Camera Module 3 units, the lighting, a combined capture of both cameras, and the
four PCB placement orientations.

Lighting mode follows main_software/config.py:
  backend "dummy"  (CURRENT): two USB light bars on their own USB charger, always on.
                   No LED controls; manual lighting checklist; combined capture test.
  "ws2812_spi" / "gpio_mosfet" (inactive alternatives): switched LED tests and the
                   LED 0 -> Camera 0 -> LED 1 -> Camera 1 sequence. Independent of the Main and
Test Software (it only reuses their drivers, config and analysis code from
../main_software; nothing there is changed).

    python hardware_test.py                     # window (800x400 and up)
    python hardware_test.py --simulate          # no hardware: simulated cameras/LEDs (results labelled SIMULATION)
    python hardware_test.py --cli all           # console, all tests for the configured lighting
    python hardware_test.py --cli combined --settle 0.4      # external lights (current)
    python hardware_test.py --cli checklist                  # manual lighting checklist (y/n/?)
    python hardware_test.py --cli led0 --led-hold 3          # switched LEDs only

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
    if rig.external:
        print(f"  Camera 0 = '{s[0].name}' (CAM0), Camera 1 = '{s[1].name}' (CAM1)")
        print(f"  Lighting: {rig.leds.backend} - both USB light bars must be ON from their own charger;")
        print("  this program cannot switch them and sends no LED commands.")
        default = ["camera0", "camera1", "both", "combined", "checklist"]
    else:
        print(f"  Camera 0 = '{s[0].name}' (CAM0), lit by LED 0 = '{s[0].led}' strip")
        print(f"  Camera 1 = '{s[1].name}' (CAM1), lit by LED 1 = '{s[1].led}' strip")
        default = ["camera0", "camera1", "both", "led0", "led1", "sequence"]
    print(f"  stabilization / LED settle delay {C.LED_SETTLE_S} s")
    tests = default if "all" in args.cli else args.cli
    worst = "PASS"
    try:
        for t in tests:
            if t.startswith("camera"):
                res = P.camera_test(rig, int(t[-1]), preview_s=args.preview, out_dir=out_dir)
            elif t == "both":
                res = P.both_cameras_test(rig, out_dir=out_dir)
            elif t == "combined":
                res = P.combined_capture_test(rig, settle_s=args.settle, out_dir=out_dir)
            elif t == "checklist":
                res = P.lighting_checklist(rig, ask)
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
        lights = "lights not controlled (external)" if rig.external else "LEDs off"
        print(f"\nCameras released, {lights}. Overall: {worst} ({mode}). Results: {out_dir}")
    return {"PASS": 0, "REVIEW": 1, "FAIL": 2}[worst]


def main():
    ap = argparse.ArgumentParser(description="PCB X Hardware Test Software")
    ap.add_argument("--simulate", action="store_true", help="simulated cameras and LEDs (no hardware)")
    ap.add_argument("--cli", nargs="+", metavar="TEST",
                    help="console mode: all | camera0 camera1 both combined checklist "
                         "(switched LEDs only: led0 led1 sequence)")
    ap.add_argument("--settle", type=float, default=None, help="stabilization / LED settle delay before capture, s "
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
