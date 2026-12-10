"""
hwtest/sim.py - SIMULATED cameras for running the Hardware Test Software without a Pi.

Every result produced with these is a SIMULATION result and is labelled so in the
GUI, the console and results.jsonl. It proves the program logic (order of steps,
LED safety, error handling, orientation analysis), never the hardware.

A simulated camera shows the real PCB X photo (dummy_dataset/real/) placed in a
simulated chamber (dummy_dataset/tools/scenario_lib.chamber_capture) and is dark
unless the LED strip paired with it is on - so the LED tests can be exercised. In
external-lighting mode (USB bars always on) it is always lit unless that bar is
"dead" (simulated unplugged bar).
Faults can be injected: dead_leds={"bottom"}, broken_cameras={1}, missing_cameras={0}.
"""
import sys
from pathlib import Path

import numpy as np

from camera.base import BaseCamera, CameraError

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "dummy_dataset" / "tools"))


class SimScene:
    """What is in the tray: which face is up and at which angle."""

    def __init__(self):
        self.face_up, self.angle = "front", 0
        self._lib = self._srcs = None
        self._cache = {}

    def _sources(self):
        if self._srcs is None:
            import scenario_lib as L
            system = L.make_system()
            self._lib, self._srcs = L, {s: L.SideSource(s, system) for s in ("top", "bottom")}
        return self._lib, self._srcs

    def frame(self, cam_name):
        side = "top" if (cam_name == "upper") == (self.face_up == "front") else "bottom"
        key = (cam_name, side, self.angle)
        if key not in self._cache:
            L, srcs = self._sources()
            self._cache[key] = L.chamber_capture(srcs[side], srcs[side].photo, rot_deg=self.angle + 1.2,
                                                 offset=(18, -9), seed=len(self._cache))
        return self._cache[key]


class SimCamera(BaseCamera):
    def __init__(self, slot, rig, scene, broken=False):
        super().__init__(slot.name, slot.cfg)
        self.slot, self.rig, self.scene, self.broken = slot, rig, scene, broken

    def open(self):
        self.is_open = True

    def capture(self, fresh=True):
        if not self.is_open:
            raise CameraError(f"{self.name} camera is not open")
        if self.broken:
            raise CameraError(f"{self.name}: no frame from camera (simulated fault)")
        img = self.scene.frame(self.name).astype(np.float32)
        if self.rig.external:                       # always-on USB bars; a "dead" bar = unplugged
            lit = self.slot.led not in self.rig.sim_dead_leds
        else:
            lit = self.rig.leds.state.get(self.slot.led) and self.slot.led not in self.rig.sim_dead_leds
        return (img * (1.0 if lit else 0.06)).astype(np.uint8)    # closed chamber: dark without its LED

    def close(self):
        self.is_open = False


def make_sim_rig(dead_leds=(), broken_cameras=(), missing_cameras=(), scene=None, external=None):
    """external=None: from config (backend "dummy" -> always-on external lights).
    dead_leds: strip names ("top"/"bottom") whose light is dead / bar unplugged."""
    from hwtest.hardware import Rig
    scene = scene or SimScene()
    holder = {}

    def factory(slot):
        if slot.index in missing_cameras:
            raise CameraError(f"CSI camera {slot.index} not detected (simulated fault)")
        return SimCamera(slot, holder["rig"], scene, broken=slot.index in broken_cameras)

    rig = Rig(simulate=True, camera_factory=factory, external=external)
    rig.sim_dead_leds, rig.scene = set(dead_leds), scene
    rig.sim_missing = set(missing_cameras)
    orig_detect = rig.detect
    rig.detect = lambda i: ((False, "simulated: camera missing") if i in rig.sim_missing else orig_detect(i))
    holder["rig"] = rig
    return rig
