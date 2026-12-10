"""Hardware Test Software logic for the INACTIVE switched-LED alternative (ws2812_spi /
gpio_mosfet), on SIMULATED cameras/LEDs (hwtest/sim.py). The current lighting (external
USB bars, backend "dummy") is tested in test_v7_external_lighting.py.
These prove the program's behaviour (order, LED safety, error handling), not the hardware."""
import pytest

import config as C
from hwtest import procedures as P
from hwtest.hardware import camera_slots, led_ranges
from hwtest.sim import make_sim_rig


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(C, "LED_SETTLE_S", 0.0)


def test_mapping_comes_from_main_config():
    s = camera_slots()
    for i in (0, 1):
        assert s[i].cfg["camera_num"] == i and s[i].led == C.CAMERAS[s[i].name]["led"]
    assert s[0].led != s[1].led
    r = led_ranges()
    assert r["top"] == (1, C.LIGHTING["top_count"])
    assert r["bottom"][0] == C.LIGHTING["top_count"] + 1


def test_mapping_rejects_duplicate_camera_numbers():
    bad = {k: dict(v, camera_num=0) for k, v in C.CAMERAS.items()}
    with pytest.raises(ValueError):
        camera_slots(bad)


def test_sequence_exact_order_and_never_both_on():
    rig = make_sim_rig(external=False)
    try:
        res = P.sequence_test(rig, settle_s=0.0)
        assert res.status == "PASS", res.summary
        steps = [t for _, t, _ in res.steps if t.startswith("Step")]
        assert steps == ["Step 1: LED 0 ON", "Step 1: Camera 0 capture (after 0.00 s)", "Step 1: LED 0 OFF",
                         "Step 2: LED 1 ON", "Step 2: Camera 1 capture (after 0.00 s)", "Step 2: LED 1 OFF",
                         "Step 3: both LEDs OFF; images shown"]
        on = [e[1] for e in res.data["led_events"] if any(e[1].values())]
        assert [k for st in on for k, v in st.items() if v] == [rig.slots[0].led, rig.slots[1].led]
        assert not res.data["both_leds_ever_on"]
        assert rig.leds.state == {"top": False, "bottom": False}
    finally:
        rig.close()


def test_capture_failure_switches_leds_off_and_fails():
    rig = make_sim_rig(external=False, broken_cameras={1})
    try:
        res = P.sequence_test(rig, settle_s=0.0)
        assert res.status == "FAIL" and "camera0" in res.images and "camera1" not in res.images
        assert rig.leds.state == {"top": False, "bottom": False}
    finally:
        rig.close()


def test_led_verified_by_camera_and_dead_led_fails():
    rig = make_sim_rig(external=False, dead_leds={"top"})
    try:
        ok = P.led_test(rig, [i for i in (0, 1) if rig.slots[i].led == "bottom"][0], hold_s=0.0)
        dead = P.led_test(rig, [i for i in (0, 1) if rig.slots[i].led == "top"][0], hold_s=0.0)
        assert ok.status == "PASS", ok.summary
        assert dead.status == "FAIL" and "no brightness change" in dead.summary
    finally:
        rig.close()


def test_led_without_camera_needs_operator():
    rig = make_sim_rig(external=False, missing_cameras={0, 1})
    try:
        assert P.led_test(rig, 0, hold_s=0.0).status == "REVIEW"
        assert P.led_test(rig, 0, hold_s=0.0, confirm=lambda q: True).status == "PASS"
        assert P.led_test(rig, 1, hold_s=0.0, confirm=lambda q: False).status == "FAIL"
        assert rig.leds.state == {"top": False, "bottom": False}
    finally:
        rig.close()


def test_camera_tests_and_both_cameras():
    rig = make_sim_rig(external=False, missing_cameras={1})
    try:
        assert P.camera_test(rig, 0, preview_s=0.0).status == "PASS"
        assert P.camera_test(rig, 1, preview_s=0.0).status == "FAIL"
        assert P.both_cameras_test(rig).status == "FAIL"
    finally:
        rig.close()


def test_orientation_analysis_uses_main_software():
    pytest.importorskip("ncnn")
    rig = make_sim_rig(external=False)
    an = P.Analyzer()
    assert not an.problems, an.problems
    recs = []
    try:
        for face, ang in (("front", 90), ("back", 180)):
            rig.scene.face_up, rig.scene.angle = face, ang
            seq = P.sequence_test(rig, settle_s=0.0)
            out = an.analyze({i: seq.images[f"camera{i}"] for i in (0, 1)}, rig.slots)
            recs.append(P.orientation_record(out, {"face_up": face, "angle": ang}, rig.slots))
    finally:
        rig.close()
    assert all(r["sides_identified"] and r["verdict"] == "PASS" for r in recs), recs
    assert recs[1]["cameras"]["upper"]["side"] == "bottom"          # physically flipped board
    summary = P.orientation_summary(recs)
    assert summary.status == "REVIEW" and "2 of 8" in summary.summary
