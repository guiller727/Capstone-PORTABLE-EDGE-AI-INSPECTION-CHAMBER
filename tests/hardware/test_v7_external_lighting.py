"""V7: Hardware Test Software with the CURRENT lighting - two USB light bars on their own
charger, always on, config LIGHTING backend "dummy". Simulated cameras (hwtest/sim.py):
these prove the program logic only, never the physical hardware."""
import pytest

import config as C
from hwtest import procedures as P
from hwtest.hardware import ExternalLighting, Rig, external_lighting_configured
from hwtest.sim import make_sim_rig


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(C, "LED_SETTLE_S", 0.0)


def test_config_selects_dummy_backend_and_external_mode():
    assert C.LIGHTING["backend"] == "dummy"
    assert external_lighting_configured()
    rig = make_sim_rig()
    try:
        assert rig.external and isinstance(rig.leds, ExternalLighting)
    finally:
        rig.close()


def test_external_mode_never_touches_led_hardware(monkeypatch):
    import lighting.led_controller as lc

    def boom(*a, **k):
        raise AssertionError("LedController must not be created with external lighting")
    monkeypatch.setattr(lc.LedController, "__init__", boom)
    import hwtest.hardware as hw
    monkeypatch.setattr(hw, "LedController", lc.LedController)
    rig = Rig(simulate=True, camera_factory=lambda slot: None)
    assert rig.external
    rig.close()


def test_led_switching_is_refused():
    rig = make_sim_rig()
    try:
        with pytest.raises(RuntimeError):
            rig.leds.on("top")
        assert P.led_test(rig, 0).status == "REVIEW"            # not applicable
        assert P.sequence_test(rig).status == "REVIEW"          # not applicable
    finally:
        rig.close()


def test_combined_capture_saves_readable_images_and_sends_no_led_command(tmp_path):
    rig = make_sim_rig()
    try:
        res = P.combined_capture_test(rig, settle_s=0.0, out_dir=tmp_path)
    finally:
        rig.close()
    assert res.status == "PASS", res.summary
    assert res.data["led_commands_sent"] == 0 and rig.leds.commands == 0
    for i in (0, 1):
        assert (tmp_path / f"combined_capture_both_lights_on_camera{i}.png").stat().st_size > 1000
        assert f"camera{i}_capture_s" in res.data
    order = [t for _, t, _ in res.steps]
    assert order.index("stabilization delay 0.00 s") < next(k for k, t in enumerate(order) if t.startswith("Camera 0 captured"))
    assert next(k for k, t in enumerate(order) if t.startswith("Camera 0 captured")) < \
        next(k for k, t in enumerate(order) if t.startswith("Camera 1 captured"))


def test_unplugged_bar_gives_review_not_pass(tmp_path):
    rig = make_sim_rig(dead_leds={"bottom"})            # Camera 0's bar not lit
    try:
        res = P.combined_capture_test(rig, settle_s=0.0, out_dir=tmp_path)
    finally:
        rig.close()
    assert res.status == "REVIEW" and "Camera 0" in res.summary


def test_camera_failure_is_fail_with_diagnostics(tmp_path):
    rig = make_sim_rig(broken_cameras={1})
    try:
        res = P.combined_capture_test(rig, settle_s=0.0, out_dir=tmp_path)
        cam = P.camera_test(rig, 1, preview_s=0.0, out_dir=tmp_path)
    finally:
        rig.close()
    assert res.status == "FAIL" and "Camera 1 capture failed" in res.summary
    assert cam.status == "FAIL"


def test_missing_camera_is_fail():
    rig = make_sim_rig(missing_cameras={0})
    try:
        assert P.camera_test(rig, 0, preview_s=0.0).status == "FAIL"
        assert P.both_cameras_test(rig).status == "FAIL"
    finally:
        rig.close()


def test_camera_test_passes_only_with_a_saved_readable_picture(tmp_path):
    rig = make_sim_rig()
    try:
        ok = P.camera_test(rig, 0, preview_s=0.0, out_dir=tmp_path)
    finally:
        rig.close()
    assert ok.status == "PASS" and (tmp_path / "camera_0_test_still.png").exists()
    blank = P.TestResult("x")
    assert P._store(blank, "still", __import__("numpy").zeros((10, 10, 3), "uint8"), tmp_path)[0] == "REVIEW"


def test_lighting_checklist_needs_a_person():
    rig = make_sim_rig()
    try:
        assert P.lighting_checklist(rig, lambda q: None).status == "REVIEW"     # nobody checked
        assert P.lighting_checklist(rig, lambda q: True).status == "PASS"
        assert P.lighting_checklist(rig, lambda q: "Bar 1" not in q).status == "FAIL"
    finally:
        rig.close()
