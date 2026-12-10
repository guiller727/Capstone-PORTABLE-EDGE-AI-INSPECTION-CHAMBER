#!/usr/bin/env python3
"""
make_scenarios.py - generate the DIGITALLY SIMULATED V5 validation images.

    python dummy_dataset/tools/make_scenarios.py            # all scenarios
    python dummy_dataset/tools/make_scenarios.py B01 E03    # some

For every scenario in dummy_dataset/scenarios/scenarios.py it writes
dummy_dataset/scenarios/generated/<id>/:
    front.png, back.png      edited (or unchanged) phone photos; the board corners are
                             the same as the real photos (dummy_dataset/real/corners.json)
    upper.png, lower.png     simulated chamber captures (board on a plain background,
                             2304 x 1296) - what the chamber's upper/lower camera would see
and dummy_dataset/scenarios/manifest.json (scenario list + SHA-256 of every image).
Deterministic: the same inputs always give the same images. The images are not
committed to Git (regenerate them); the manifest is.
"""
import hashlib
import json
import sys
from pathlib import Path

import cv2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scenarios"))
import scenario_lib as L          # noqa: E402
from scenarios import SCENARIOS   # noqa: E402

OUT = HERE.parent / "scenarios" / "generated"
JITTER = [1.5, -2.0, 0.8, -1.2, 2.2, -0.6, 1.1, -1.7]


def apply(ed, ops):
    for op in ops:
        getattr(ed, op[0])(*op[1:])
    return ed


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(ids):
    system = L.make_system()
    srcs = {s: L.SideSource(s, system) for s in ("top", "bottom")}
    manifest = []
    for k, sc in enumerate(SCENARIOS):
        if ids and sc["id"] not in ids:
            continue
        d = OUT / sc["id"]
        d.mkdir(parents=True, exist_ok=True)
        photos, board_only, fx = {}, {}, {}
        for side, name in (("top", "front"), ("bottom", "back")):
            ed = apply(L.Editor(srcs[side]), sc[name])
            photos[side] = ed.render()
            cv2.imwrite(str(d / f"{name}.png"), photos[side])
            fx[side], ed.photo_fx = list(ed.photo_fx), []
            board_only[side] = ed.render()     # chamber frame gets the photo effects as a whole
        cams = {"upper": "top", "lower": "bottom"} if not sc["flipped"] else {"upper": "bottom", "lower": "top"}
        for i, (cam, side) in enumerate(cams.items()):
            rot = sc["orient"][0 if side == "top" else 1] + JITTER[(k + i) % len(JITTER)]
            img = L.chamber_capture(srcs[side], board_only[side], rot_deg=rot, photo_fx=fx[side],
                                    offset=(25 * ((k % 5) - 2), 12 * ((k % 3) - 1)), seed=k * 2 + i)
            cv2.imwrite(str(d / f"{cam}.png"), img)
        entry = {key: sc[key] for key in sc}
        entry["synthetic"] = bool(sc["front"] or sc["back"]) or sc["orient"] != [0, 0] or sc["flipped"]
        entry["files"] = {f: sha(d / f"{f}.png") for f in ("front", "back", "upper", "lower")}
        manifest.append(entry)
        print(sc["id"], sc["title"])
    if not ids:
        (HERE.parent / "scenarios" / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main(set(sys.argv[1:]))
