"""PHYSICAL tests - only on the Raspberry Pi with the chamber connected:
    PCBX_PHYSICAL=1 python -m pytest tests/hardware/test_physical_rig.py -v
Skipped everywhere else. LEDs light up during these tests."""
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
    from hwtest import procedures as P
    res = P.led_test(rig, index, hold_s=1.0)
    assert res.status == "PASS", res.summary


def test_sequence(rig):
    from hwtest import procedures as P
    res = P.sequence_test(rig)
    assert res.status == "PASS", res.summary
    assert not res.data["both_leds_ever_on"]
