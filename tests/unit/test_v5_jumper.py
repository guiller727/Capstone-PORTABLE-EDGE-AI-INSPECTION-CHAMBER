"""
V5 tests - JMP02 jumper inspection logic, using the REAL matching and decision
code (component_matching, decision_engine, golden_reference) with the real
pcb_x_v5 golden reference for Side A. Detections are constructed (no model run),
so these tests check the DECISIONS, not the detector's accuracy.

  jumper present at its position      -> OK            (side PASS)
  jumper absent                       -> MISSING       (side FAIL)
  jumper detected with low confidence -> UNCERTAIN     (side REVIEW, never PASS)
  jumper wire moved ~5 mm             -> MISPLACED/MISSING (side not PASS)
  a 'jumper' detection elsewhere      -> EXTRA         (not matched to JMP02)
  model without a jumper class        -> NOT_CHECKED   (side REVIEW)
"""
import json
from pathlib import Path

import pytest

import config as C
from inspection import decision_engine as de
from inspection.component_matching import hungarian_match
from inspection.golden_reference import resolved_components, thresholds
from vision.component_detection import Detection
from vision.coordinate_extraction import detections_to_mm

PROFILE = Path(__file__).resolve().parents[2] / "main_software" / "models" / "pcb_x_v5"
pytestmark = pytest.mark.skipif(not (PROFILE / "golden_reference.json").exists(),
                                reason="pcb_x_v5 profile not installed")
PPM, M = 10.0, 2.5


def golden():
    return json.loads((PROFILE / "golden_reference.json").read_text())


def perfect_detections(side_data, conf=0.9, skip=(), change=None):
    """One detection per golden part, exactly at its reference box."""
    change = change or {}
    out = []
    for c in side_data["components"]:
        if c["id"] in skip:
            continue
        x, y, w, h = c["x_mm"], c["y_mm"], c.get("w_mm", 2), c.get("h_mm", 2)
        x, y = x + change.get(c["id"], {}).get("dx", 0), y + change.get(c["id"], {}).get("dy", 0)
        p = change.get(c["id"], {}).get("conf", conf)
        cx, cy = (x + M) * PPM, (y + M) * PPM
        out.append(Detection(c["class"], p, cx - w * PPM / 2, cy - h * PPM / 2,
                             cx + w * PPM / 2, cy + h * PPM / 2))
    return out


def inspect(side_data, dets, uncovered=()):
    """Same steps as InspectionSystem.inspect_side after detection."""
    g = {"sides": {"top": side_data}}
    t_low, t_high = thresholds(g, "top", (C.T_LOW, C.T_HIGH))
    observed = detections_to_mm([d for d in dets if d.conf >= t_low], PPM, M)
    comps = resolved_components(side_data)
    unchecked = [c for c in comps if c["class"] in uncovered]
    comps = [c for c in comps if c["class"] not in uncovered]
    matches = hungarian_match(comps, observed, gate_factor=C.MATCH["gate_factor"],
                              gate_min_mm=C.MATCH["gate_min_mm"], class_penalty=C.MATCH["class_penalty"])
    sr = de.evaluate_side("top", comps, observed, matches, t_high, C.MATCH["duplicate_iou"], C.EXTRA_IS_FAIL)
    if unchecked:
        de.add_not_checked(sr, unchecked)
    return sr


def status(sr, cid):
    return next(c.status for c in sr.components if c.id == cid)


def test_jmp02_is_in_side_a_golden_only():
    g = golden()
    top = {c["id"]: c for c in g["sides"]["top"]["components"]}
    assert top["JMP02"]["class"] == "jumper"
    assert all(c["class"] != "jumper" for c in g["sides"]["bottom"]["components"])
    meta = json.loads((PROFILE / "metadata.json").read_text())
    assert "jumper" in meta["sides"]["top"]["classes"]
    assert meta["sides"]["top"]["model"]["class_map"]["jumper"] == "jumper"
    assert meta["sides"]["bottom"]["model"]["class_map"]["jumper"] is None


def test_jumper_present_pass():
    side = golden()["sides"]["top"]
    sr = inspect(side, perfect_detections(side))
    assert status(sr, "JMP02") == de.OK and sr.verdict == de.PASS


def test_jumper_missing_fail():
    side = golden()["sides"]["top"]
    sr = inspect(side, perfect_detections(side, skip={"JMP02"}))
    assert status(sr, "JMP02") == de.MISSING and sr.verdict == de.FAIL


def test_jumper_low_confidence_review():
    side = golden()["sides"]["top"]
    sr = inspect(side, perfect_detections(side, change={"JMP02": {"conf": 0.35}}))
    assert status(sr, "JMP02") == de.UNCERTAIN and sr.verdict == de.REVIEW


def test_jumper_moved_is_not_pass():
    side = golden()["sides"]["top"]
    sr = inspect(side, perfect_detections(side, change={"JMP02": {"dx": 5.0}}))
    assert status(sr, "JMP02") != de.OK and sr.verdict != de.PASS


def test_jumper_like_detection_elsewhere_is_not_jmp02():
    side = golden()["sides"]["top"]
    dets = perfect_detections(side, skip={"JMP02"})
    dets.append(Detection("jumper", 0.9, 100, 400, 111, 480))      # a 'wire' far from JMP02
    sr = inspect(side, dets)
    assert status(sr, "JMP02") == de.MISSING and sr.verdict == de.FAIL


def test_model_without_jumper_class_is_review():
    side = golden()["sides"]["top"]
    dets = perfect_detections(side, skip={"JMP02"})
    sr = inspect(side, dets, uncovered={"jumper"})
    assert status(sr, "JMP02") == de.NOT_CHECKED and sr.verdict == de.REVIEW
