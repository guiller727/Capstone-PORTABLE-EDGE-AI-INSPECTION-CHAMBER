"""
V7 regression tests: partial visibility (Phase 2) and wrong-component handling (Phase 4).

They pin down the CURRENT rules (decision_engine.evaluate_side + hungarian_match).
Behaviour that the project wants but that is NOT implemented yet (because no safe,
evidence-based threshold exists - see docs/v5_weakness_review.md section 2) is
written as `xfail(strict=True)`: if someone implements it, these tests start passing
and pytest reports XPASS, so the documentation and the tests must be updated together.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main_software"))
from inspection import decision_engine as de                       # noqa: E402
from inspection.component_matching import hungarian_match          # noqa: E402
from vision.coordinate_extraction import Observed                  # noqa: E402

# A small golden reference: one elongated part (like JMP02 / a resistor) and neighbours.
GOLD = [
    {"id": "R1", "class": "resistor", "x_mm": 20.0, "y_mm": 10.0, "w_mm": 2.0, "h_mm": 5.0, "tol_mm": 1.5},
    {"id": "C1", "class": "smd_capacitor", "x_mm": 40.0, "y_mm": 10.0, "w_mm": 2.0, "h_mm": 1.2, "tol_mm": 1.5},
    {"id": "D1", "class": "diode", "x_mm": 60.0, "y_mm": 10.0, "w_mm": 2.0, "h_mm": 4.0, "tol_mm": 1.5},
]
T_HIGH = 0.50


def obs(cls, x, y, w, h, conf=0.9):
    px, py = (x + 2.5) * 10, (y + 2.5) * 10
    return Observed(cls, conf, x, y, w, h, (px - w * 5, py - h * 5, px + w * 5, py + h * 5))


def evaluate(*observed):
    observed = list(observed)
    return de.evaluate_side("bottom", GOLD, observed, hungarian_match(GOLD, observed), t_high=T_HIGH)


GOOD_C1 = obs("smd_capacitor", 40, 10, 2, 1.2)
GOOD_D1 = obs("diode", 60, 10, 2, 4)


def status(res, cid):
    return {c.id: c for c in res.components + res.extras}[cid].status


# ------------------------------------------------------------------ Phase 2: partial visibility
def test_1_fully_visible_ok():
    r = evaluate(obs("resistor", 20, 10, 2, 5), GOOD_C1, GOOD_D1)
    assert r.verdict == "PASS" and status(r, "R1") == "OK"


def test_detected_box_size_is_recorded_but_not_used():
    r = evaluate(obs("resistor", 20, 10, 1.9, 4.6), GOOD_C1, GOOD_D1)
    c = [c for c in r.components if c.id == "R1"][0]
    assert (c.det_w_mm, c.det_h_mm, c.ref_w_mm, c.ref_h_mm) == (1.9, 4.6, 2.0, 5.0)


def test_2_slightly_covered_stays_ok():
    # 15 % of the length hidden: visible box 4.25 mm, centre moves 0.375 mm (inside 1.5 mm)
    r = evaluate(obs("resistor", 20, 10.375, 2, 4.25), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "OK" and r.verdict == "PASS"


def test_3_significantly_covered_centre_inside_tol_is_currently_pass():
    # 50 % hidden: visible box 2.5 mm, centre moves 1.25 mm (still inside 1.5 mm) -> PASS today
    r = evaluate(obs("resistor", 20, 11.25, 2, 2.5), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "OK" and r.verdict == "PASS"


@pytest.mark.xfail(strict=True, reason="not implemented: no size/visibility rule (needs real-capture evidence)")
def test_3_significantly_covered_should_be_review():
    r = evaluate(obs("resistor", 20, 11.25, 2, 2.5), GOOD_C1, GOOD_D1)
    assert r.verdict == "REVIEW"


def test_4_incomplete_box_beyond_tolerance_is_currently_misplaced():
    # the H04 case (JMP02 half hidden): box half as long, centre moved 3.1 mm -> MISPLACED (FAIL)
    r = evaluate(obs("resistor", 20, 13.1, 2, 2.6), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "MISPLACED" and r.verdict == "FAIL"


@pytest.mark.xfail(strict=True, reason="not implemented: partly visible box inside the golden footprint "
                                       "should be REVIEW, not MISPLACED")
def test_4_incomplete_box_inside_footprint_should_be_review():
    r = evaluate(obs("resistor", 20, 11.25, 2, 2.5), GOOD_C1, GOOD_D1)   # box lies inside R1's footprint
    assert status(r, "R1") == "UNCERTAIN"


def test_5_correct_centre_much_smaller_box_is_currently_pass():
    r = evaluate(obs("resistor", 20, 10, 1.0, 2.0), GOOD_C1, GOOD_D1)   # 20 % of the golden area
    assert status(r, "R1") == "OK" and r.verdict == "PASS"


@pytest.mark.xfail(strict=True, reason="not implemented: much smaller box at the right place should be REVIEW")
def test_5_correct_centre_much_smaller_box_should_be_review():
    r = evaluate(obs("resistor", 20, 10, 1.0, 2.0), GOOD_C1, GOOD_D1)
    assert r.verdict == "REVIEW"


def test_6_wrong_position_full_box_is_fail_and_must_stay_fail():
    r = evaluate(obs("resistor", 20, 12.0, 2, 5), GOOD_C1, GOOD_D1)      # 2.0 mm > 1.5 mm
    assert status(r, "R1") == "MISPLACED" and r.verdict == "FAIL"


def test_7_wrong_box_size_correct_location_is_ok():
    # larger boxes occur on GOOD boards too (up to 1.17x area measured; 1.5x width on a
    # low-contrast part), so a size-only rule must not FAIL this
    r = evaluate(obs("resistor", 20, 10, 3.0, 6.0), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "OK" and r.verdict == "PASS"


# ------------------------------------------------------------------ Phase 4: wrong components
def test_resistor_where_capacitor_expected_is_wrong_type():
    r = evaluate(obs("resistor", 20, 10, 2, 5), obs("resistor", 40, 10, 2, 1.2), GOOD_D1)
    assert status(r, "C1") == "WRONG_TYPE" and r.verdict == "FAIL"


def test_capacitor_where_resistor_expected_is_wrong_type():
    r = evaluate(obs("smd_capacitor", 20, 10, 2, 1.2), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "WRONG_TYPE" and r.verdict == "FAIL"


def test_diode_where_resistor_expected_is_wrong_type_when_confident():
    r = evaluate(obs("diode", 20, 10, 2, 4), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "WRONG_TYPE"


def test_uncertain_wrong_class_is_review_not_wrong_type():
    # the D03 case: a diode at R10 seen as "resistor 0.33" -> the model is unsure -> REVIEW
    r = evaluate(obs("diode", 20, 10, 2, 4, conf=0.33), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "UNCERTAIN" and r.verdict == "REVIEW"


def test_wrong_part_below_t_low_is_missing():
    # the D01 case: nothing reached t_low at R1 -> the detector never reports it -> MISSING
    r = evaluate(GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "MISSING" and r.verdict == "FAIL"


def test_correct_part_far_away_is_missing_plus_extra():
    # beyond the match gate (3 x 1.5 = 4.5 mm): R1 MISSING and the moved resistor EXTRA
    r = evaluate(obs("resistor", 20, 16.0, 2, 5), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "MISSING" and r.verdict == "FAIL"
    assert any(e.status == "EXTRA" for e in r.extras)


def test_correct_part_inside_gate_is_misplaced():
    r = evaluate(obs("resistor", 20, 13.0, 2, 5), GOOD_C1, GOOD_D1)
    assert status(r, "R1") == "MISPLACED"


def test_extra_part_is_review_and_low_conf_extra_is_logged_only():
    r = evaluate(obs("resistor", 20, 10, 2, 5), GOOD_C1, GOOD_D1, obs("resistor", 80, 10, 2, 5))
    assert r.verdict == "REVIEW" and [e.status for e in r.extras] == ["EXTRA"]
    r = evaluate(obs("resistor", 20, 10, 2, 5), GOOD_C1, GOOD_D1, obs("resistor", 80, 10, 2, 5, conf=0.3))
    assert r.verdict == "PASS" and [e.status for e in r.extras] == ["NOISE"]


def test_duplicate_box_is_ignored():
    r = evaluate(obs("resistor", 20, 10, 2, 5), obs("resistor", 20.1, 10, 2, 5, conf=0.8), GOOD_C1, GOOD_D1)
    assert r.verdict == "PASS" and [e.status for e in r.extras] == ["DUPLICATE"]


def test_fail_beats_review():
    r = evaluate(obs("resistor", 20, 10, 2, 5, conf=0.4), GOOD_D1)          # R1 uncertain, C1 missing
    assert r.verdict == "FAIL"
