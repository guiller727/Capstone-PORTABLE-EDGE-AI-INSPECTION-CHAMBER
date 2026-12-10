"""PHYSICAL tests - only on the Raspberry Pi with the chamber connected:
    PCBX_PHYSICAL=1 python -m pytest tests/hardware/test_physical_rig.py -v
Skipped everywhere else. With the CURRENT lighting (config backend "dummy") both USB
light bars must be switched on at their own charger before starting; the LED tests are
then skipped (nothing to switch) and the combined capture test runs instead."""
import os

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("PCBX_PHYSICAL") != "1",
                                reason="physical hardware test (set PCBX_PHYSICAL=1 on the Pi)")


@pytest.fixture(scope="module")
def rig():
    from hwtest.hardware import Rig
    r = Rig(simulate=False)
    yield r
    r.close()


@pytest.mark.parametrize("index", [0, 1])
def test_camera(rig, index):
    from hwtest import procedures as P
    res = P.camera_test(rig, index, preview_s=1.0)
    assert res.status == "PASS", res.summary


def test_both_cameras(rig):
    from hwtest import procedures as P
    assert P.both_cameras_test(rig).status == "PASS"


@pytest.mark.parametrize("index", [0, 1])
def test_led(rig, index):
    if rig.external:
        pytest.skip("external always-on USB lights: not switchable")
    from hwtest import procedures as P
    res = P.led_test(rig, index, hold_s=1.0)
    assert res.status == "PASS", res.summary


def test_combined_capture(rig, tmp_path):
    if not rig.external:
        pytest.skip("switched LEDs: see test_sequence")
    from hwtest import procedures as P
    res = P.combined_capture_test(rig, out_dir=tmp_path)
    assert res.status == "PASS", res.summary
    assert res.data["led_commands_sent"] == 0


def test_sequence(rig):
    if rig.external:
        pytest.skip("external always-on USB lights: see test_combined_capture")
    from hwtest import procedures as P
    res = P.sequence_test(rig)
    assert res.status == "PASS", res.summary
    assert not res.data["both_leds_ever_on"]
