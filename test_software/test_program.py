#!/usr/bin/env python3
"""
test_program.py - PCB X TEST PROGRAM: inspect PCB images chosen from the file
manager instead of capturing them with the chamber cameras.

    python test_program.py                       # window, choose images with "Select image(s)..."
    python test_program.py --windowed            # not full screen
    python test_program.py --images front.jpg back.jpg   # pre-select files
    python test_program.py --lens upper          # images saved by the chamber's upper camera
    python test_program.py --cli front.jpg       # no window: print the result (and log it)
    python test_program.py --cli front.png --corners corners.json   # hand-marked corners
    python test_program.py --profile pcb_x_public_demo   # demo profile (public-data model)

Same profile, models (NCNN), golden reference, tolerances and inspection code as
main.py: this program imports them from ../main_software, so both programs always
inspect with the same code. Only the image source differs
(main_software/inspection/file_inspection.py).
Records are written to main_software/logs/test_program/. Runs on the Pi and on a laptop
(Windows/Linux/macOS) - no camera, LED or GPIO hardware is needed.
"""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN_DIR = HERE.parent / "main_software"        # shared application code, models and config
# File arguments are relative to where the user started the program: make them
# absolute before switching to the application folder.
_FILE_OPTS = ("--images", "--cli", "--corners")
_argv, _opt = [], None
for _a in sys.argv[1:]:
    if _a.startswith("-"):
        _opt = _a if _a in _FILE_OPTS else None
    elif _opt and Path(_a).exists():
        _a = str(Path(_a).resolve())
    _argv.append(_a)
sys.argv[1:] = _argv
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(MAIN_DIR))
os.chdir(MAIN_DIR)

import config as C                                   # noqa: E402
from storage import setup_app_logging               # noqa: E402


# Without --profile the Test Program uses the newest installed PCB X profile (V5, else V4).
# main.py keeps ACTIVE_PROFILE from config / Settings; start it with --profile pcb_x_v5 (or pcb_x_v4).
TEST_DEFAULT_PROFILES = ("pcb_x_v5", "pcb_x_v4")


def load_corners(path, files):
    """corners JSON: {"image path or file name": [[x, y] * 4]} -> {resolved path: corners}"""
    if not path:
        return None
    raw = json.loads(Path(path).read_text())
    out = {}
    for f in files:
        q = raw.get(str(f)) or raw.get(Path(f).name) or raw.get(str(Path(f).resolve()))
        if q:
            out[str(Path(f))] = q
    return out


def run_cli(system, files, corners=None):
    problems = system.start(progress=lambda m: print("  ..", m))
    for w in system.warnings:
        print("WARNING:", w)
    if problems:
        print("NOT READY:\n  - " + "\n  - ".join(problems))
        return 2
    out = system.inspect_files(files, progress=lambda m: print("  ..", m), corners=corners)
    if out.get("state") != "RESULT":
        print(f"{out.get('state')}: {out.get('message')}")
        return 1
    print(f"\nVERDICT: {out['verdict']}   ({out['board_id']}, {out['timing'].get('total_s')} s)")
    for side, sr in out["side_results"].items():
        info = out["side_info"].get(side, {})
        print(f"  {C.SIDE_LABELS[side]}: {sr.verdict}  file={info.get('camera', '-')}  "
              f"rotation={info.get('rotation_deg', '-')}  holes={info.get('fiducials', '-')}")
    for line in out.get("flagged", []):
        print("   -", line)
    for n in out.get("notes", []):
        print("  note:", n)
    print("  record:", out["folder"])
    print(json.dumps({"timing": out["timing"]}, indent=None))
    return 0


def main():
    ap = argparse.ArgumentParser(description="PCB X Test Program (images from files)")
    ap.add_argument("--images", nargs="+", help="pre-select 1 or 2 image files")
    ap.add_argument("--cli", nargs="+", metavar="IMAGE", help="no window: inspect and print")
    ap.add_argument("--corners", help="JSON file with hand-marked board corners per image "
                    "(keys: path or file name); only needed if the outline is not found")
    ap.add_argument("--lens", choices=["none", "upper", "lower"], default="none",
                    help="lens correction to apply (default none)")
    ap.add_argument("--production-rule", action="store_true",
                    help="a side without an image counts as REVIEW (as in the chamber)")
    ap.add_argument("--windowed", action="store_true")
    ap.add_argument("--profile", help="profile folder in models/ (default: pcb_x_v5, else pcb_x_v4, "
                    "else ACTIVE_PROFILE)")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    if args.profile:
        C.ACTIVE_PROFILE = args.profile
    else:
        for name in TEST_DEFAULT_PROFILES:             # the latest PCB X model that is installed
            if (C.MODELS_DIR / name / "metadata.json").exists():
                C.ACTIVE_PROFILE = name
                break
    if args.windowed:
        C.FULLSCREEN = False
    setup_app_logging(C.LOGS_DIR / "test_program", logging.DEBUG if args.debug else logging.INFO)

    from inspection.file_inspection import FileInspectionSystem
    system = FileInspectionSystem(profile_name=C.ACTIVE_PROFILE, lens=args.lens,
                                  single_side_verdict=not args.production_rule)
    if args.cli:
        sys.exit(run_cli(system, args.cli, load_corners(args.corners, args.cli)))

    from test_interface import TestApp
    start_dir = Path(args.images[0]).parent if args.images else (Path.home() / "Pictures"
                                                                 if (Path.home() / "Pictures").exists()
                                                                 else Path.home())
    app = TestApp(system, initial_files=args.images, initial_dir=start_dir)
    app.run()
    logging.info("Test Program closed")


if __name__ == "__main__":
    main()
