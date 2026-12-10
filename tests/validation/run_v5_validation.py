#!/usr/bin/env python3
"""
run_v5_validation.py - run every scenario through BOTH applications and compare
with the expected results written in dummy_dataset/scenarios/scenarios.py.

    python dummy_dataset/tools/make_scenarios.py         # once: generate the images
    python tests/validation/run_v5_validation.py         # -> evidence/v5_validation/

Three runs per scenario (same profile, models, golden reference, tolerances):
  TS-photo    Test Software (FileInspectionSystem.inspect_files) on the edited phone
              photos with the hand-marked board corners (how the Test Software is used today)
  TS-chamber  Test Software on the simulated chamber captures, automatic board outline
  MAIN        Main Software capture path (InspectionSystem.inspect, dual mode) with the
              config's "file" camera backend reading the same simulated chamber captures
              and the "dummy" LED backend. Not --simulate: the capture quality gate and
              retries run exactly as on the chamber.
TS-chamber and MAIN receive identical images, so their results must agree.

Nothing is tuned here: thresholds, tolerances and rules come from the profile/config.
"""
import copy
import json
import shutil
import sys
import time
from pathlib import Path

import cv2

REPO = Path(__file__).resolve().parents[2]
MAIN_DIR = REPO / "main_software"
sys.path.insert(0, str(MAIN_DIR))
sys.path.insert(0, str(REPO / "dummy_dataset" / "scenarios"))
import config as C                                    # noqa: E402
from scenarios import SCENARIOS                       # noqa: E402

GEN = REPO / "dummy_dataset" / "scenarios" / "generated"
CORNERS = json.loads((REPO / "dummy_dataset" / "real" / "corners.json").read_text())
OUT = REPO / "evidence" / "v5_validation"
WORK = Path("/tmp/pcbx_v5_validation")


def summarize(out):
    if out.get("state") != "RESULT":
        return {"verdict": out.get("state"), "message": out.get("message", ""), "sides": {}}
    res = {"verdict": out["verdict"], "sides": {}, "notes": out.get("notes", [])}
    for side, sr in out["side_results"].items():
        info = out.get("side_info", {}).get(side, {})
        parts = {c.id: {k: getattr(c, k, None) for k in
                        ("status", "detected_class", "conf", "dx_mm", "dy_mm", "offset_mm", "tol_mm")}
                 for c in sr.components}
        extras = [{"status": c.status, "cls": c.detected_class, "conf": c.conf, "x": c.x_mm, "y": c.y_mm}
                  for c in sr.extras if c.status in ("EXTRA", "NOISE")]
        res["sides"][side] = {"verdict": sr.verdict, "inspected": sr.inspected, "flags": sr.flags,
                              "parts": parts, "extras": extras,
                              "rotation": info.get("rotation_deg"), "status": info.get("status"),
                              "id": info.get("identification", ""), "id_method": info.get("id_method"),
                              "camera": info.get("camera")}
    return res


def judge(sc, r):
    """Return (correct, reason). Uses only the pre-written expectation."""
    exp = sc["expect"]
    want = exp.get("verdict")
    if want == "BY_OFFSET":
        side, cid = exp["shift"][0], exp["shift"][1]
        p = r["sides"].get(side, {}).get("parts", {}).get(cid)
        if not p or p["offset_mm"] is None:
            want = "FAIL"
        else:
            want = "FAIL" if p["offset_mm"] > p["tol_mm"] else "PASS"
    if r["verdict"] != want:
        return False, f"verdict {r['verdict']} (expected {want})"
    for key, st in exp.get("parts", {}).items():
        side, cid = key.split(":")
        s = r["sides"].get(side, {})
        if cid == "*":
            if s.get("inspected", True):
                return False, f"{side} was inspected (expected S2 REVIEW)"
            continue
        got = s.get("parts", {}).get(cid, {}).get("status")
        if got != st:
            return False, f"{cid} {got} (expected {st})"
    return True, ""


def outcome(sc, r):
    """correct | reason_differs | safe_review | false_pass | false_fail | other"""
    if r["correct"]:
        return "correct"
    want, got = sc["expect"].get("verdict"), r["verdict"]
    if want == "BY_OFFSET":
        want = "FAIL" if "expected FAIL" in r["why"] else "PASS"
    if got == want:
        return "reason_differs"
    if want == "FAIL" and got == "REVIEW":
        return "safe_review"
    if got == "PASS":
        return "false_pass"
    if got == "FAIL":
        return "false_fail"
    return "other"


def save_overlays(out, tag):
    for side, ov in (out.get("overlays") or {}).items():
        small = cv2.resize(ov, (720, 300), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(OUT / "overlays" / f"{tag}_{side}.jpg"), small, [cv2.IMWRITE_JPEG_QUALITY, 82])


def main(only=None):
    from inspection.file_inspection import FileInspectionSystem
    from inspection.runner import InspectionSystem
    shutil.rmtree(WORK, ignore_errors=True)
    (OUT / "overlays").mkdir(parents=True, exist_ok=True)
    C.LOGS_DIR = WORK / "logs"
    C.SAVE_RAW_IMAGES = False
    C.INSPECTION_MODE = "dual"
    C.LED_SETTLE_S = 0.0
    cams = copy.deepcopy(C.CAMERAS)
    for cam in cams:                                   # config-level input change only
        cams[cam]["backend"] = "file"
        cams[cam]["simulate_folder"] = str(WORK / "cam" / cam)
        (WORK / "cam" / cam).mkdir(parents=True)
        shutil.copy(GEN / "A01" / f"{cam}.png", WORK / "cam" / cam / "000.png")
    C.CAMERAS = cams
    C.LIGHTING = dict(C.LIGHTING, backend="dummy")

    systems = {}

    def get(profile):
        if profile not in systems:
            C.ACTIVE_PROFILE = profile
            ts = FileInspectionSystem(profile_name=profile)
            ts_prod = FileInspectionSystem(profile_name=profile, single_side_verdict=False)
            ms = InspectionSystem(simulate=False, profile_name=profile)
            for s in (ts, ts_prod, ms):
                problems = s.start()
                assert not problems, problems
            systems[profile] = (ts, ts_prod, ms)
        return systems[profile]

    results = []
    for sc in SCENARIOS:
        if only and sc["id"] not in only:
            continue
        d = GEN / sc["id"]
        ts, ts_prod, ms = get(sc["profile"])
        row = {"id": sc["id"], "category": sc["category"], "title": sc["title"],
               "expected": sc["expect"].get("verdict"), "requirement": sc["requirement"],
               "note": sc["note"], "runs": {}}
        # --- Test Software on the edited photos (hand-marked corners)
        if sc["photo_runs"]:
            f, b = d / "front.png", d / "back.png"
            corners = {str(f): CORNERS["pcbx_front_sideA.png"], str(b): CORNERS["pcbx_back_sideB.png"]}
            out = ts.inspect_files([f, b], corners=corners)
            row["runs"]["TS-photo"] = summarize(out)
            save_overlays(out, f"{sc['id']}_TS-photo")
        # --- Test Software on the simulated chamber captures (automatic outline)
        files = [d / "upper.png"] + ([] if sc["main_drop"] == "lower" else [d / "lower.png"])
        system = ts_prod if sc["main_drop"] else ts      # incomplete case: production rule
        row["runs"]["TS-chamber"] = summarize(system.inspect_files(files))
        # --- Main Software capture path on the same captures
        for cam in ("upper", "lower"):
            dst = WORK / "cam" / cam / "000.png"
            if sc["main_drop"] == cam:
                dst.write_bytes(b"not an image")           # camera returns no usable frame
            else:
                shutil.copy(d / f"{cam}.png", dst)
            ms.cameras[cam].open()
        t0 = time.perf_counter()
        out = ms.inspect(door_closed=True)
        row["runs"]["MAIN"] = summarize(out)
        row["runs"]["MAIN"]["seconds"] = round(time.perf_counter() - t0, 2)
        save_overlays(out, f"{sc['id']}_MAIN")
        for name, r in row["runs"].items():
            r["correct"], r["why"] = judge(sc, r)
            r["outcome"] = outcome(sc, r)
        v = {n: r["verdict"] for n, r in row["runs"].items()}
        row["consistent_main_vs_test"] = v["MAIN"] == v["TS-chamber"]
        results.append(row)
        print(f"{sc['id']:4} exp {row['expected']:9} " + "  ".join(
            f"{n} {r['verdict']:6}{'' if r['correct'] else ' X'}" for n, r in row["runs"].items()))
    (OUT / "results.json").write_text(json.dumps(results, indent=1, default=str))
    return results


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
