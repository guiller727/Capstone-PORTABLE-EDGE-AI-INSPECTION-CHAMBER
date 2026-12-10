"""
hwtest/hardware.py - the chamber hardware as the Hardware Test Software sees it.

Nothing here is guessed: cameras, LED strips, GPIO/SPI and the pairing between
them are read from main_software/config.py (the same file the Main Software uses),
and the drivers are the Main Software's own (camera/, lighting/led_controller.py).

Numbering used in this program
------------------------------
Camera N  = the CAMERAS entry whose "camera_num" is N (the Pi 5 CSI connector CAMN):
            default config: Camera 0 = "lower" (CAM0, looks up), Camera 1 = "upper" (CAM1, looks down).
LED N     = the LED strip that lights Camera N's view (CAMERAS[...]["led"]):
            default config: LED 0 = "bottom" strip, LED 1 = "top" strip.
The WS2812B strips are ONE data line (SPI0 MOSI, GPIO10, pin 19): the first
`top_count` LEDs are the "top" strip, the next `bottom_count` the "bottom" strip.
"Independent channels" therefore means independently addressed LED ranges on that
one line, switched by one SPI frame each (LedController.light()).

CURRENT PROTOTYPE (config LIGHTING backend "dummy"): two USB COB/LED light bars on
their own USB wall charger, ON continuously, not connected to the Pi. The program
then runs in EXTERNAL-LIGHTING mode: it never issues an LED command (ExternalLighting
raises if one is attempted), and "LED Bar N" means the bar on Camera N's side.
"""
import logging
import time
from dataclasses import dataclass, field

import config as C
from camera import CameraError, create_camera
from lighting.led_controller import LedController

log = logging.getLogger("hwtest")


@dataclass
class CameraSlot:
    index: int                 # 0 / 1 (CSI connector number)
    name: str                  # config key: "lower" / "upper"
    cfg: dict
    led: str                   # strip that lights this camera's view: "bottom" / "top"

    @property
    def label(self):
        return f"Camera {self.index} ({self.name}, CAM{self.index})"


def camera_slots(cameras=None):
    """{index: CameraSlot} from config.CAMERAS. Raises ValueError if the numbering is unusable."""
    cameras = cameras if cameras is not None else C.CAMERAS
    slots = {}
    for name, cfg in cameras.items():
        idx = int(cfg.get("camera_num", -1))
        if idx in slots:
            raise ValueError(f"camera_num {idx} used twice in config.CAMERAS")
        slots[idx] = CameraSlot(idx, name, cfg, cfg.get("led", "top"))
    if sorted(slots) != [0, 1]:
        raise ValueError(f"expected camera_num 0 and 1 in config.CAMERAS, found {sorted(slots)}")
    if slots[0].led == slots[1].led:
        raise ValueError("both cameras use the same LED strip in config.CAMERAS")
    return slots


def led_ranges(lighting=None):
    """{"top": (first, last), "bottom": (first, last)} 1-based LED positions on the data line."""
    lg = lighting if lighting is not None else C.LIGHTING
    nt, nb = int(lg.get("top_count", 0)), int(lg.get("bottom_count", 0))
    return {"top": (1, nt), "bottom": (nt + 1, nt + nb)}


@dataclass
class LedEvent:
    t: float
    state: dict                # {"top": bool, "bottom": bool} after the change
    why: str


class SafeLeds:
    """The Main Software's LedController with three guarantees for testing:
    * at most ONE strip is on at any time (on() switches the other off in the same frame),
    * every change is recorded (events) so a test can prove the order,
    * close()/all_off() always leave both strips off."""

    def __init__(self, lighting=None, simulate=False):
        self.ctrl = LedController(lighting if lighting is not None else C.LIGHTING, simulate=simulate)
        self.backend = self.ctrl.backend
        self.state = {"top": False, "bottom": False}
        self.events = []
        self._record("start (all off)")

    def _record(self, why):
        assert not (self.state["top"] and self.state["bottom"]), "both LED strips on"
        self.events.append(LedEvent(time.perf_counter(), dict(self.state), why))
        log.info("LEDs top=%s bottom=%s (%s)", self.state["top"], self.state["bottom"], why)

    def on(self, strip, why=""):
        self.ctrl.light(strip)                  # one SPI frame: this strip on, the other off
        self.state = {"top": strip == "top", "bottom": strip == "bottom"}
        self._record(why or f"{strip} on")

    def all_off(self, why="all off"):
        self.ctrl.all_off()
        self.state = {"top": False, "bottom": False}
        self._record(why)

    def close(self):
        try:
            self.all_off("close")
        finally:
            self.ctrl.close()


class ExternalLighting:
    """Lights powered and switched outside the Pi (USB charger). No commands exist:
    on() is a programming error; all_off()/close() do nothing (nothing to switch).
    `commands` stays 0 - the tests check this."""
    backend = "dummy (external USB light bars, always on)"

    def __init__(self):
        self.state, self.events, self.commands = {}, [], 0

    def on(self, strip, why=""):
        raise RuntimeError("LED switching is disabled: the USB light bars are powered externally "
                           "and cannot be controlled by the Raspberry Pi")

    def all_off(self, why=""):
        pass

    def close(self):
        pass


def external_lighting_configured(lighting=None):
    """True when config LIGHTING selects the dummy backend (= external always-on lights)."""
    return (lighting if lighting is not None else C.LIGHTING).get("backend") == "dummy"


@dataclass
class Rig:
    """Cameras (opened on demand, kept open for the session) + LEDs."""
    simulate: bool = False
    camera_factory: object = None          # (slot) -> camera; default: Main Software create_camera
    lighting: dict = None
    slots: dict = field(default_factory=dict)
    cams: dict = field(default_factory=dict)
    leds: SafeLeds = None
    external: bool = None                  # None = from config (backend "dummy" -> True)

    def __post_init__(self):
        self.slots = camera_slots()
        if self.external is None:
            self.external = external_lighting_configured(self.lighting)
        self.leds = ExternalLighting() if self.external else SafeLeds(self.lighting, simulate=self.simulate)

    def detect(self, index):
        """(found, detail). Real hardware: libcamera's camera list."""
        if self.camera_factory is not None or self.simulate:
            return True, "simulated camera"
        slot = self.slots[index]
        if slot.cfg.get("backend") != "picamera2":
            return True, f"backend {slot.cfg.get('backend')} (not a CSI camera)"
        from camera.picam_camera import list_csi_cameras
        info = list_csi_cameras()
        if index >= len(info):
            return False, (f"{len(info)} CSI camera(s) detected by libcamera; CAM{index} missing. "
                           "Check the ribbon cable and run: rpicam-hello --list-cameras")
        return True, f"{info[index].get('Model', '?')} at {info[index].get('Id', 'CAM%d' % index)}"

    def open(self, index):
        if index in self.cams and self.cams[index].is_open:
            return self.cams[index]
        slot = self.slots[index]
        cam = self.camera_factory(slot) if self.camera_factory else \
            create_camera(slot.name, slot.cfg, simulate=self.simulate)
        cam.open()
        self.cams[index] = cam
        return cam

    def release(self, index):
        cam = self.cams.pop(index, None)
        if cam is not None:
            cam.close()

    def capture(self, index, light=True, settle_s=None, fresh=True):
        """Capture from camera `index`; with light=True its LED is on only for the capture."""
        cam = self.open(index)
        if not light or self.external:           # external lights: nothing to switch
            if self.external and settle_s:
                time.sleep(settle_s)
            return cam.capture(fresh=fresh)
        try:
            self.leds.on(self.slots[index].led, f"LED {index} on for Camera {index}")
            time.sleep(C.LED_SETTLE_S if settle_s is None else settle_s)
            return cam.capture(fresh=fresh)
        finally:
            self.leds.all_off(f"LED {index} off after Camera {index}")

    def close(self):
        for idx in list(self.cams):
            try:
                self.release(idx)
            except Exception:                    # never leave the LEDs on because of a camera
                log.exception("release camera %s", idx)
        self.leds.close()


__all__ = ["CameraError", "CameraSlot", "ExternalLighting", "Rig", "SafeLeds", "camera_slots",
           "external_lighting_configured", "led_ranges"]
