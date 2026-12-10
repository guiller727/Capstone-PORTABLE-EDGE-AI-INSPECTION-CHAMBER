"""
hwtest/procedures.py - the hardware tests. Each returns a TestResult:

  PASS    the hardware operation succeeded and was verified
  FAIL    the operation failed (not detected, cannot open, no frame, LED not lighting ...)
  REVIEW  the hardware was found but the result could not be completed or verified
          (e.g. frame captured but too dark/blurred; LED switched but nobody/nothing
          could confirm the light)

No inspection code is changed: the orientation test only CALLS the Main
Software's analysis (InspectionSystem.process) on the captured images.
"""
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

import config as C
from hwtest.hardware import external_lighting_configured
from vision.quality import check_quality

PASS, FAIL, REVIEW = "PASS", "FAIL", "REVIEW"
LED_MIN_RISE = 12.0          # grey levels: brightness rise that counts as "the LED lights the view"


@dataclass
class TestResult:
    name: str
    status: str = REVIEW
    summary: str = ""
    steps: list = field(default_factory=list)     # (seconds since start, text, ok)
    images: dict = field(default_factory=dict)    # label -> BGR image
    data: dict = field(default_factory=dict)
    t0: float = field(default_factory=time.perf_counter)

    def step(self, text, ok=True):
        self.steps.append((round(time.perf_counter() - self.t0, 3), text, ok))

    def done(self, status, summary):
        self.status, self.summary = status, summary
        return self

    def to_dict(self):
        return {"name": self.name, "status": self.status, "summary": self.summary,
                "steps": self.steps, "data": self.data, "images": sorted(self.images)}


def new_output_dir(root):
    d = Path(root) / datetime.now().strftime("%Y%m%d_%H%M%S")
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(result: TestResult, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = result.name.lower().replace(" ", "_").replace("/", "-")
    for label, img in result.images.items():
        if label in result.data.get("files", {}):
            continue                                   # already saved + verified by _store()
        cv2.imwrite(str(out_dir / f"{stem}_{label}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    with open(out_dir / "results.jsonl", "a") as f:
        f.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"),
                            **result.to_dict()}, default=str) + "\n")
    return result


def _mean_center(img):
    h, w = img.shape[:2]
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(g[h // 4: 3 * h // 4, w // 4: 3 * w // 4].mean())


def _stem(name):
    for ch in "()+/":
        name = name.replace(ch, " ")
    return "_".join(name.lower().split())


def _store(r, label, img, out_dir):
    """Check the frame is a real picture, save it as PNG and READ IT BACK.
    Returns (status, text): PASS, REVIEW (blank-looking frame) or FAIL."""
    if img is None or getattr(img, "size", 0) == 0 or img.ndim < 2:
        return FAIL, f"{label}: empty frame"
    if float(img.std()) < 2.0:
        return REVIEW, f"{label}: frame is uniform (std {float(img.std()):.1f}) - lens covered or no light?"
    if out_dir is None:
        return PASS, f"{label}: {img.shape[1]}x{img.shape[0]} (not saved: no output folder)"
    path = Path(out_dir) / f"{_stem(r.name)}_{label}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), img):
        return FAIL, f"{label}: could not write {path}"
    back = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if back is None or back.shape != img.shape:
        return FAIL, f"{label}: saved file {path} cannot be read back"
    r.data.setdefault("files", {})[label] = str(path)
    return PASS, f"{label}: saved and re-read OK -> {path}"


def _quality(img):
    ok, metrics, reasons = check_quality(img, C.QUALITY)
    return ok, {k: round(float(v), 3) for k, v in metrics.items()}, reasons


# ------------------------------------------------------------------ A/B camera N
def camera_test(rig, index, preview_s=2.0, light=True, on_frame=None, out_dir=None):
    """Detect -> open -> live preview -> still capture -> save + read back -> release.
    A camera is only PASS when a real, readable picture was saved - not when it merely opens.
    External lighting (USB bars): no LED command is sent; the bars must already be on."""
    slot = rig.slots[index]
    r = TestResult(f"Camera {index} test")
    r.data["camera"] = slot.label
    found, detail = rig.detect(index)
    r.step(f"detect {slot.label}: {detail}", found)
    if not found:
        return r.done(FAIL, f"{slot.label} not detected - {detail}")
    switch = light and not rig.external
    r.data["lighting"] = rig.leds.backend
    try:
        rig.release(index)
        t0 = time.perf_counter()
        rig.open(index)
        r.data["open_s"] = round(time.perf_counter() - t0, 3)
        r.step(f"opened in {r.data['open_s']:.2f} s (exposure/focus/white balance from config)")
    except Exception as exc:
        r.step(f"open failed: {exc}", False)
        return r.done(FAIL, f"{slot.label} detected but cannot be opened: {exc}")
    try:
        frames, t_end = 0, time.perf_counter() + preview_s
        if switch:
            rig.leds.on(slot.led, f"LED {index} on for preview")
        while time.perf_counter() < t_end:
            img = rig.cams[index].capture(fresh=False)
            frames += 1
            if on_frame:
                on_frame(index, img)
        rig.leds.all_off(f"LED {index} off after preview")
        r.data["preview_frames"] = frames
        r.data["preview_fps"] = round(frames / max(preview_s, 1e-6), 1)
        r.step(f"live preview: {frames} frames in {preview_s:.1f} s")
        t0 = time.perf_counter()
        img = rig.capture(index, light=switch)
        r.data["capture_s"] = round(time.perf_counter() - t0, 3)
        r.images["still"] = img
        r.step(f"still captured {img.shape[1]}x{img.shape[0]} in {r.data['capture_s']:.2f} s")
    except Exception as exc:
        rig.leds.all_off("error")
        r.step(f"capture failed: {exc}", False)
        rig.release(index)
        return r.done(FAIL, f"{slot.label} opened but did not deliver a frame: {exc}")
    st, text = _store(r, "still", img, out_dir)
    r.step(text, st == PASS)
    try:
        rig.release(index)
        r.step("camera released")
    except Exception as exc:
        r.step(f"release failed: {exc}", False)
        return r.done(REVIEW, f"{slot.label} captured, but did not close cleanly: {exc}")
    if st != PASS:
        return r.done(st, f"{slot.label}: {text}")
    ok, metrics, reasons = _quality(img)
    r.data["quality"] = metrics
    if not ok:
        r.step("image quality: " + "; ".join(reasons), False)
        return r.done(REVIEW, f"{slot.label} works, but the image is not usable yet: "
                              + "; ".join(reasons) + " (focus / exposure / lighting)")
    r.step("image quality OK")
    return r.done(PASS, f"{slot.label} detected, opened, previewed, captured, saved + re-read, released")


# ------------------------------------------------------------------ C both cameras
def both_cameras_test(rig, light=True, out_dir=None):
    """Both cameras OPEN at the same time in one session; frames captured one after the other."""
    r = TestResult("Both cameras accessible")
    for i in (0, 1):
        found, detail = rig.detect(i)
        r.step(f"detect Camera {i}: {detail}", found)
        if not found:
            return r.done(FAIL, f"Camera {i} not detected - {detail}")
    try:
        for i in (0, 1):
            rig.release(i)
        rig.open(0)
        r.step("Camera 0 open")
        rig.open(1)
        r.step("Camera 1 open (Camera 0 still open)")
    except Exception as exc:
        r.step(f"opening both failed: {exc}", False)
        for i in (0, 1):
            rig.release(i)
        return r.done(FAIL, f"the two cameras cannot be open together: {exc}")
    try:
        imgs = {}
        for i in (0, 1):
            t0 = time.perf_counter()
            imgs[i] = rig.capture(i, light=light and not rig.external)
            r.data[f"camera{i}_capture_s"] = round(time.perf_counter() - t0, 3)
            r.images[f"camera{i}"] = imgs[i]
            r.step(f"Camera {i} frame {imgs[i].shape[1]}x{imgs[i].shape[0]} in "
                   f"{r.data[f'camera{i}_capture_s']:.2f} s (other camera still open)")
        again = rig.capture(0, light=light and not rig.external)
        r.step("Camera 0 captured again after Camera 1 (no interference)")
    except Exception as exc:
        rig.leds.all_off("error")
        r.step(f"capture failed: {exc}", False)
        return r.done(FAIL, f"both cameras opened, but sequential capture failed: {exc}")
    for i in (0, 1):
        st, text = _store(r, f"camera{i}", imgs[i], out_dir)
        r.step(text, st == PASS)
        if st != PASS:
            return r.done(st, text)
    same = imgs[0].shape == imgs[1].shape and float(np.abs(imgs[0].astype(int) - imgs[1]).mean()) < 1.0
    r.data["frames_identical"] = bool(same)
    r.data["camera0_repeat_shape"] = list(again.shape)
    if same:
        r.step("Camera 0 and Camera 1 frames are identical - same device opened twice?", False)
        return r.done(REVIEW, "two cameras opened but both returned the same picture - check the numbering")
    return r.done(PASS, "Camera 0 and Camera 1 open in the same session; sequential capture works")


# ------------------------------------------------------------------ D/E LED N
def led_test(rig, index, hold_s=2.0, confirm=None):
    """LED N on for hold_s, then off. Verified with Camera N's view (brightness rise)
    when that camera works, else by the operator via confirm(question) -> True/False/None."""
    slot = rig.slots[index]
    strip = slot.led
    r = TestResult(f"LED {index} test")
    if rig.external:
        return r.done(REVIEW, "not applicable: the USB light bars are powered externally and cannot be "
                              "switched by the Pi - use the Lighting checklist")
    r.data["strip"] = strip
    cam_ok = True
    try:
        rig.open(index)
    except Exception as exc:
        cam_ok = False
        r.step(f"Camera {index} not available for verification ({exc})", False)
    try:
        rig.leds.all_off("before LED test")
        base = rig.cams[index].capture(fresh=True) if cam_ok else None
        other = 1 - index
        other_cam = other in rig.cams
        base_o = rig.cams[other].capture(fresh=True) if other_cam else None
        rig.leds.on(strip, f"LED {index} ON")
        r.step(f"LED {index} ON ('{strip}' strip); other strip off")
        time.sleep(C.LED_SETTLE_S)
        lit = rig.cams[index].capture(fresh=True) if cam_ok else None
        lit_o = rig.cams[other].capture(fresh=True) if other_cam else None
        time.sleep(max(0.0, hold_s - C.LED_SETTLE_S))
        rig.leds.all_off(f"LED {index} OFF")
        r.step(f"LED {index} OFF after {hold_s:.1f} s")
        time.sleep(C.LED_SETTLE_S)
        after = rig.cams[index].capture(fresh=True) if cam_ok else None
    except Exception as exc:
        rig.leds.all_off("error")
        r.step(f"error: {exc}", False)
        return r.done(FAIL, f"LED {index} could not be switched: {exc}")
    finally:
        rig.leds.all_off("end of LED test")
    if cam_ok:
        b, l_, a = _mean_center(base), _mean_center(lit), _mean_center(after)
        r.data.update(brightness_off=round(b, 1), brightness_on=round(l_, 1), brightness_after=round(a, 1))
        r.images.update(off=base, on=lit)
        if base_o is not None:
            r.data["crosstalk_other_camera"] = round(_mean_center(lit_o) - _mean_center(base_o), 1)
        on_ok, off_ok = l_ - b >= LED_MIN_RISE, l_ - a >= LED_MIN_RISE
        r.step(f"Camera {index} brightness off {b:.0f} -> on {l_:.0f} -> off {a:.0f}", on_ok and off_ok)
        if on_ok and off_ok:
            return r.done(PASS, f"LED {index} lights Camera {index}'s view (+{l_ - b:.0f}) and switches off")
        if not on_ok:
            return r.done(FAIL, f"no brightness change when LED {index} switched on (+{l_ - b:.0f}); "
                                "check 5 V supply, data line (GPIO10), level shifter, color_order")
        return r.done(FAIL, f"LED {index} did not switch off (still +{l_ - a:.0f})")
    answer = confirm(f"Did LED {index} ('{strip}' strip) light up and then switch off?") if confirm else None
    r.step(f"operator answer: {answer}", bool(answer))
    if answer is True:
        return r.done(PASS, f"LED {index} switched on and off (confirmed by the operator)")
    if answer is False:
        return r.done(FAIL, f"operator saw no correct light from LED {index}")
    return r.done(REVIEW, f"LED {index} was switched, but the light could not be verified")


# ------------------------------------------------------------------ F full sequence
def sequence_test(rig, settle_s=None, on_step=None):
    """LED 0 ON -> Camera 0 -> LED 0 OFF -> LED 1 ON -> Camera 1 -> LED 1 OFF -> show both."""
    settle = C.LED_SETTLE_S if settle_s is None else float(settle_s)
    r = TestResult("Full LED + camera sequence")
    if rig.external:
        return r.done(REVIEW, "not applicable with external always-on lighting - use the combined "
                              "capture test")
    r.data["settle_s"] = settle

    def say(text, ok=True):
        r.step(text, ok)
        if on_step:
            on_step(text)

    n0 = len(rig.leds.events)
    try:
        rig.leds.all_off("sequence start")
        for i in (0, 1):
            rig.open(i)
        say("both cameras open")
        for i in (0, 1):
            strip = rig.slots[i].led
            assert not any(rig.leds.state.values()), "an LED was still on"
            say(f"Step {i + 1}: LED {i} ON")
            rig.leds.on(strip, f"sequence: LED {i} ON")
            time.sleep(settle)
            say(f"Step {i + 1}: Camera {i} capture (after {settle:.2f} s)")
            img = rig.cams[i].capture(fresh=True)
            r.images[f"camera{i}"] = img
            rig.leds.all_off(f"sequence: LED {i} OFF")
            say(f"Step {i + 1}: LED {i} OFF")
    except Exception as exc:
        rig.leds.all_off("sequence error - all off")
        say(f"error: {exc} - both LEDs switched off", False)
        return r.done(FAIL, f"sequence stopped: {exc}")
    finally:
        rig.leds.all_off("sequence end")
    ev = rig.leds.events[n0:]
    r.data["led_events"] = [(round(e.t - ev[0].t, 3), e.state, e.why) for e in ev]
    both = any(e.state["top"] and e.state["bottom"] for e in ev)
    r.data["both_leds_ever_on"] = both
    say("Step 3: both LEDs OFF; images shown")
    problems = []
    for i in (0, 1):
        ok, metrics, reasons = _quality(r.images[f"camera{i}"])
        r.data[f"camera{i}_quality"] = metrics
        if not ok:
            problems.append(f"Camera {i}: " + "; ".join(reasons))
    if both:
        return r.done(FAIL, "both LEDs were on at the same time")
    if problems:
        return r.done(REVIEW, "sequence ran, but " + " | ".join(problems))
    return r.done(PASS, "LED 0 -> Camera 0 -> LED 1 -> Camera 1 completed; both LEDs off")


# ------------------------------------------------------------------ external lighting (current)
def combined_capture_test(rig, settle_s=None, on_step=None, out_dir=None):
    """CURRENT PROTOTYPE: both USB light bars ON externally -> stabilization delay ->
    Camera 0 capture -> Camera 1 capture -> both bars stay ON. No LED command is sent.
    PASS = both cameras delivered readable, saved, usable pictures. It does NOT prove the
    bars are lit as intended or that the lighting is good - that is the Lighting
    checklist and the optical validation (docs/hardware/usb_lighting.md)."""
    settle = C.LED_SETTLE_S if settle_s is None else float(settle_s)
    r = TestResult("Combined capture (both lights on)")
    r.data.update(settle_s=settle, lighting=rig.leds.backend)

    def say(text, ok=True):
        r.step(text, ok)
        if on_step:
            on_step(text)

    if not rig.external:
        return r.done(REVIEW, "this test is for external always-on lighting (config LIGHTING backend "
                              "'dummy'); with switched LEDs use the full sequence")
    n_cmd = getattr(rig.leds, "commands", 0)
    say("Both USB light bars must be ON (external USB charger) - not controlled by this software")
    try:
        for i in (0, 1):
            t0 = time.perf_counter()
            rig.open(i)
            r.data[f"camera{i}_open_s"] = round(time.perf_counter() - t0, 3)
        say("Camera 0 and Camera 1 open")
    except Exception as exc:
        say(f"camera initialisation / access error: {exc}", False)
        return r.done(FAIL, f"cameras could not be opened: {exc}")
    say(f"stabilization delay {settle:.2f} s")
    time.sleep(settle)
    for i in (0, 1):
        try:
            t0 = time.perf_counter()
            img = rig.cams[i].capture(fresh=True)
            r.data[f"camera{i}_capture_s"] = round(time.perf_counter() - t0, 3)
        except Exception as exc:
            say(f"Camera {i} capture failed: {exc}", False)
            return r.done(FAIL, f"Camera {i} capture failed: {exc} (lights stay on - nothing switched)")
        r.images[f"camera{i}"] = img
        say(f"Camera {i} captured {img.shape[1]}x{img.shape[0]} in {r.data[f'camera{i}_capture_s']:.2f} s")
        st, text = _store(r, f"camera{i}", img, out_dir)
        say(text, st == PASS)
        if st != PASS:
            return r.done(st, text)
    say("both light bars remain ON (no LED command was sent)")
    r.data["led_commands_sent"] = getattr(rig.leds, "commands", 0) - n_cmd
    problems = []
    for i in (0, 1):
        ok, metrics, reasons = _quality(r.images[f"camera{i}"])
        r.data[f"camera{i}_quality"] = metrics
        if not ok:
            problems.append(f"Camera {i}: " + "; ".join(reasons))
    if problems:
        return r.done(REVIEW, "pictures captured, but not usable: " + " | ".join(problems)
                      + " - check that both light bars are ON, focus and exposure")
    return r.done(PASS, "Camera 0 and Camera 1 captured readable, usable pictures with the external "
                        "lights on (illumination itself: see the Lighting checklist)")


CHECKLIST = [
    ("software", "Software lighting configuration: LIGHTING backend is 'dummy' (no LED control)"),
    ("charger", "The separate two-port USB wall charger is plugged in and switched on "
                "(it is NOT the Raspberry Pi's power supply)"),
    ("not_on_pi", "Neither light bar is connected to the Raspberry Pi's USB ports or GPIO pins"),
    ("bar0", "LED Bar 0 (Camera 0's side) is lit: cool white, even along its length, no visible flicker"),
    ("bar1", "LED Bar 1 (Camera 1's side) is lit: cool white, even along its length, no visible flicker"),
    ("images", "Saved combined-capture images reviewed: board evenly lit, no glare hiding small parts, "
               "no strong light from the other side, no bright holes"),
]


def lighting_checklist(rig, answer):
    """Manual verification of the external lighting. `answer(item_text)` returns True / False / None
    (None = not checked). Only the software item is checked automatically."""
    r = TestResult("Lighting checklist")
    states = {}
    for key, text in CHECKLIST:
        if key == "software":
            ok = rig.external and external_lighting_configured()
            states[key] = "software-verified" if ok else "WRONG"
            r.step(f"{text}: {'verified in software' if ok else 'NOT dummy - check config.py'}", ok)
            continue
        a = answer(text)
        states[key] = {True: "confirmed by operator", False: "NOT OK (operator)", None: "not checked"}[a]
        r.step(f"{text}: {states[key]}", a is True)
    r.data["items"] = states
    if any(v.startswith("NOT") or v == "WRONG" for v in states.values()):
        return r.done(FAIL, "lighting not as specified: " + ", ".join(k for k, v in states.items()
                                                                     if v.startswith("NOT") or v == "WRONG"))
    if any(v == "not checked" for v in states.values()):
        return r.done(REVIEW, "not all lighting items were checked by a person")
    return r.done(PASS, "lighting configuration verified in software; charger, both bars and image "
                        "illumination confirmed by the operator")


# ------------------------------------------------------------------ G orientation
class Analyzer:
    """The Main Software's own analysis of two captured images (no capture, no LEDs)."""

    PREFERRED = ("pcb_x_v5", "pcb_x_v4")      # same choice as the Test Software

    def __init__(self, profile=None):
        from inspection.runner import InspectionSystem
        if profile is None:
            usable = lambda n: (C.MODELS_DIR / n / "golden_reference.json").exists()   # noqa: E731
            profile = C.ACTIVE_PROFILE if usable(C.ACTIVE_PROFILE) else \
                next((n for n in self.PREFERRED if usable(n)), C.ACTIVE_PROFILE)
        self.profile = profile
        self.system = InspectionSystem(simulate=True, profile_name=profile)
        self.problems = self.system.load_profile()
        if not self.problems:
            self.problems += self.system.load_detectors()

    def analyze(self, images_by_index, slots):
        raw = {slots[i].name: img for i, img in images_by_index.items()}
        return self.system.process(raw)


def orientation_record(out, placement, slots):
    """One placement: what the Main Software found in each camera image.
    placement = {"face_up": "front"|"back", "angle": 0|90|180|270} (declared by the operator)."""
    upper = next(s for s in slots.values() if s.name == "upper")
    expected = {"upper": "top" if placement["face_up"] == "front" else "bottom"}
    expected["lower"] = "bottom" if expected["upper"] == "top" else "top"
    rec = {"placement": placement, "state": out.get("state"), "verdict": out.get("verdict"), "cameras": {}}
    for a in out.get("analyses", []):
        al = a.align
        rec["cameras"][a.camera] = {
            "expected_side": expected.get(a.camera), "side": a.side,
            "status": al.status if al else "no image", "rotation_deg": al.rotation_deg if al else None,
            "id_method": (al.identification or {}).get("method") if al else None,
            "fiducials": f"{al.fiducials_found}/{al.fiducials_expected}" if al else None}
    if out.get("state") == "RESULT":
        for side, sr in out["side_results"].items():
            rec.setdefault("sides", {})[side] = {
                "verdict": sr.verdict, "inspected": sr.inspected,
                "not_ok": [f"{c.id} {c.status}" for c in sr.components if c.status != "OK"][:8]}
    ok_sides = all(c["side"] == c["expected_side"] and c["status"] in ("ok", "coarse")
                   for c in rec["cameras"].values())
    rec["sides_identified"] = ok_sides and len(rec["cameras"]) == 2
    rec["upper_camera_index"] = upper.index
    return rec


def orientation_summary(records):
    """PASS if every placement identified both sides correctly, the same face-up shows
    four different rotation corrections for the four angles, and the good board PASSes."""
    r = TestResult("Four-orientation test")
    r.data["records"] = records
    problems = []
    for rec in records:
        p = rec["placement"]
        tag = f"{p['face_up']} up, {p['angle']} deg"
        if not rec["sides_identified"]:
            problems.append(f"{tag}: sides not identified as expected "
                            f"{ {k: (v['side'], v['status']) for k, v in rec['cameras'].items()} }")
        if rec.get("verdict") != "PASS":
            problems.append(f"{tag}: inspection verdict {rec.get('verdict') or rec.get('state')}")
        if rec.get("error"):
            problems.append(f"{tag}: analysis not possible - {rec['error'][:120]}")
        r.step(f"{tag}: sides {'OK' if rec['sides_identified'] else 'WRONG'}, rotation "
               + ", ".join(f"{k} {v['rotation_deg']}" for k, v in rec["cameras"].items())
               + f", verdict {rec.get('verdict')}", rec["sides_identified"])
    for face in ("front", "back"):
        rots = {rec["placement"]["angle"]: rec["cameras"].get("upper", {}).get("rotation_deg")
                for rec in records if rec["placement"]["face_up"] == face}
        if len(rots) == 4 and len(set(rots.values())) != 4:
            problems.append(f"{face} up: the four placements did not give four different "
                            f"rotation corrections {rots}")
    if not records:
        return r.done(REVIEW, "no placement captured")
    if problems:
        if any("analysis not possible" in p for p in problems):
            return r.done(REVIEW, "; ".join(problems[:2]))
        return r.done(FAIL if any("not identified" in p for p in problems) else REVIEW,
                      "; ".join(problems[:4]))
    done = {(x["placement"]["face_up"], x["placement"]["angle"]) for x in records}
    if len(done) < 8:
        return r.done(REVIEW, f"{len(done)} of 8 placements done; all of them correct")
    return r.done(PASS, "all 8 placements (front/back up x 0/90/180/270) identified, "
                        "orientation-corrected and inspected PASS")
