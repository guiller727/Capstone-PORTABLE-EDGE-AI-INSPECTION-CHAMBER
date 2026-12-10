"""
scenario_lib.py - build DIGITALLY SIMULATED PCB X test images from the two real photos.

Every simulated image starts from a real photo in dummy_dataset/real/ and is
changed in board millimetres through the same photo -> canvas homography the
inspection uses (FileBoardAligner with the hand-marked corners). The edit is
done on the 10 px/mm canvas and blended back into the photo, so everything
outside the edited area stays the original pixels.

These images are for testing the inspection PIPELINE (coordinates, matching,
rules, both applications). They are NOT physical defect samples and are never
proof of real-world model accuracy.

Edits (all positions/sizes in mm, golden-reference ids):
  remove(id)              part painted out (inpainting; a real removal would leave pads/holes)
  move(id, dx, dy)        part cut out and pasted dx/dy mm away
  swap(a, b)              parts a and b exchange places
  replace(id, donor)      part painted out, the donor part's pixels pasted at its centre
  rotate180(id)           part turned 180 deg in place (polarity)
  obscure(id, frac)       the upper `frac` of the part covered by a grey "tape" patch
  obscure_board(id)       the upper half of the part painted out with board colour
  low_contrast(id, a)     part blended a*100 % into a blurred version of itself
  duplicate(id, dx, dy)   an extra copy of the part pasted dx/dy mm away
  hide_markers()          the side's identification markers painted out
Whole-image effects: blur(sigma_px), exposure(gain), (applied to the photo).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
MAIN_DIR = REPO / "main_software"
REAL_DIR = REPO / "dummy_dataset" / "real"
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

PPM, MARGIN = 10.0, 2.5           # inspection canvas: 10 px/mm, 2.5 mm margin
REAL = {"top": "pcbx_front_sideA.png", "bottom": "pcbx_back_sideB.png"}


def mm2px(v):
    return (v + MARGIN) * PPM


class SideSource:
    """One real photo + its photo->canvas homography + golden components."""

    def __init__(self, side, system):
        from inspection.golden_reference import resolved_components
        self.side = side
        self.path = REAL_DIR / REAL[side]
        self.photo = cv2.imread(str(self.path), cv2.IMREAD_COLOR)
        corners = json.loads((REAL_DIR / "corners.json").read_text())[REAL[side]]
        al = system.aligners["file"]
        al.manual_quad = corners
        try:
            res = al.align(self.photo)
        finally:
            al.manual_quad = None
        assert res.side == side and res.H is not None, (side, res.status, res.message)
        self.H = res.H                         # photo -> canvas (after fine alignment)
        self.size = (res.canvas.shape[1], res.canvas.shape[0])
        self.canvas = cv2.warpPerspective(self.photo, self.H, self.size, flags=cv2.INTER_AREA)
        self.comps = {c["id"]: c for c in resolved_components(system.golden["sides"][side])}
        self.markers = system.board_profile["sides"][side].get("markers", [])


def _box(c, pad=0.6):
    x0, y0 = mm2px(c["x_mm"] - c["w_mm"] / 2 - pad), mm2px(c["y_mm"] - c["h_mm"] / 2 - pad)
    x1, y1 = mm2px(c["x_mm"] + c["w_mm"] / 2 + pad), mm2px(c["y_mm"] + c["h_mm"] / 2 + pad)
    return int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))


class Editor:
    """Edits on the canvas; render() blends them back into the photo."""

    def __init__(self, src: SideSource):
        self.src = src
        self.cv = src.canvas.copy()
        self.mask = np.zeros(self.cv.shape[:2], np.float32)
        self.photo_fx = []

    # --- helpers
    def _mark(self, x0, y0, x1, y1):
        self.mask[max(0, y0 - 6):y1 + 6, max(0, x0 - 6):x1 + 6] = 1.0

    def _inpaint(self, x0, y0, x1, y1):
        m = np.zeros(self.cv.shape[:2], np.uint8)
        m[y0:y1, x0:x1] = 255
        self.cv = cv2.inpaint(self.cv, m, 9, cv2.INPAINT_TELEA)
        self._mark(x0, y0, x1, y1)

    def _paste(self, patch, cx, cy):
        h, w = patch.shape[:2]
        x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
        alpha = np.zeros((h, w), np.float32)
        alpha[3:-3, 3:-3] = 1.0
        alpha = cv2.GaussianBlur(alpha, (7, 7), 2)[..., None]
        roi = self.cv[y0:y0 + h, x0:x0 + w].astype(np.float32)
        self.cv[y0:y0 + h, x0:x0 + w] = (alpha * patch + (1 - alpha) * roi).astype(np.uint8)
        self._mark(x0, y0, x0 + w, y0 + h)

    def _patch(self, cid, pad=0.6):
        x0, y0, x1, y1 = _box(self.src.comps[cid], pad)
        return self.cv[y0:y1, x0:x1].astype(np.float32).copy(), (x0, y0, x1, y1)

    # --- component edits
    def remove(self, cid):
        self._inpaint(*_box(self.src.comps[cid]))
        return self

    def move(self, cid, dx, dy):
        c = self.src.comps[cid]
        patch, box = self._patch(cid)
        self._inpaint(*box)
        self._paste(patch, mm2px(c["x_mm"] + dx), mm2px(c["y_mm"] + dy))
        return self

    def swap(self, a, b):
        """Parts a and b exchange places (both patches taken before either is pasted)."""
        ca, cb = self.src.comps[a], self.src.comps[b]
        pa, boxa = self._patch(a)
        pb, boxb = self._patch(b)
        self._inpaint(*boxa)
        self._inpaint(*boxb)
        self._paste(pa, mm2px(cb["x_mm"]), mm2px(cb["y_mm"]))
        self._paste(pb, mm2px(ca["x_mm"]), mm2px(ca["y_mm"]))
        return self

    def replace(self, cid, donor):
        c = self.src.comps[cid]
        patch, _ = self._patch(donor)
        self._inpaint(*_box(c))
        self._paste(patch, mm2px(c["x_mm"]), mm2px(c["y_mm"]))
        return self

    def duplicate(self, cid, dx, dy):
        c = self.src.comps[cid]
        patch, _ = self._patch(cid)
        self._paste(patch, mm2px(c["x_mm"] + dx), mm2px(c["y_mm"] + dy))
        return self

    def rotate180(self, cid):
        patch, (x0, y0, x1, y1) = self._patch(cid)
        self.cv[y0:y1, x0:x1] = cv2.rotate(patch, cv2.ROTATE_180).astype(np.uint8)
        self._mark(x0, y0, x1, y1)
        return self

    def obscure(self, cid, frac=0.5, color=(128, 132, 135)):
        x0, y0, x1, y1 = _box(self.src.comps[cid], pad=0.3)
        y1 = int(y0 + (y1 - y0) * frac)
        self.cv[y0:y1, x0:x1] = color
        self.cv[y0:y1, x0:x1] = cv2.GaussianBlur(self.cv[y0:y1, x0:x1], (3, 3), 1)
        self._mark(x0, y0, x1, y1)
        return self

    def obscure_board(self, cid, frac=0.5):
        """The upper `frac` of the part painted out with the surrounding board (inpainting)."""
        x0, y0, x1, y1 = _box(self.src.comps[cid], pad=0.3)
        self._inpaint(x0, y0, x1, int(y0 + (y1 - y0) * frac))
        return self

    def low_contrast(self, cid, a=0.7):
        patch, (x0, y0, x1, y1) = self._patch(cid, pad=0.2)
        blur = cv2.GaussianBlur(self.cv, (0, 0), 12)[y0:y1, x0:x1].astype(np.float32)
        self.cv[y0:y1, x0:x1] = ((1 - a) * patch + a * blur).astype(np.uint8)
        self._mark(x0, y0, x1, y1)
        return self

    def hide_markers(self):
        for m in self.src.markers:
            c = {"x_mm": m["x_mm"], "y_mm": m["y_mm"], "w_mm": m["w_mm"], "h_mm": m["h_mm"]}
            self._inpaint(*_box(c, pad=1.0))
        return self

    # --- whole-photo effects (applied after the canvas edits are blended in)
    def blur(self, sigma_px):
        self.photo_fx.append(("blur", sigma_px))
        return self

    def exposure(self, gain):
        self.photo_fx.append(("exposure", gain))
        return self

    def render(self):
        """Edited photo (same size as the real photo)."""
        photo = self.src.photo.copy()
        if self.mask.any():
            h, w = photo.shape[:2]
            m = cv2.GaussianBlur(self.mask, (0, 0), 2.0)
            inv = cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR
            ed = cv2.warpPerspective(self.cv, self.src.H, (w, h), flags=inv)
            wm = cv2.warpPerspective(m, self.src.H, (w, h), flags=inv)[..., None]
            photo = (wm * ed + (1 - wm) * photo).astype(np.uint8)
        for kind, v in self.photo_fx:
            if kind == "blur":
                photo = cv2.GaussianBlur(photo, (0, 0), v)
            elif kind == "exposure":
                photo = np.clip(photo.astype(np.float32) * v, 0, 255).astype(np.uint8)
        return photo


# ---------------------------------------------------------------- chamber-like capture
FRAME = (2304, 1296)              # Camera Module 3 2x2-binned still size used by the chamber
CHAMBER_PPM = 10.5                # board scale in the simulated capture (>= canvas 10 px/mm)


def chamber_capture(src: SideSource, photo, rot_deg=0.0, offset=(0, 0), seed=0, photo_fx=None,
                    bg=(230, 230, 228)):
    """Simulated chamber image: the board pixels of `photo` (real or edited) placed on a
    plain matte background (near-white: on mid-grey or coloured backgrounds the automatic
    outline search fails for the FRONT side - see evidence/v5_validation/report.md) at camera resolution, rotated by rot_deg (counter-clockwise
    as seen in the image) and shifted by offset px. Background noise from `seed`."""
    rng = np.random.default_rng(seed)
    W, H = FRAME
    s, mb = CHAMBER_PPM, 0.2
    bw, bh = (115 + 2 * mb) * s, (45 + 2 * mb) * s
    # canvas (10 px/mm, 2.5 mm margin) -> board image (s px/mm, mb margin)
    T = np.array([[s / PPM, 0, (mb - MARGIN) * s], [0, s / PPM, (mb - MARGIN) * s], [0, 0, 1]])
    A = cv2.getRotationMatrix2D((bw / 2, bh / 2), rot_deg, 1.0)
    A[:, 2] += (W / 2 - bw / 2 + offset[0], H / 2 - bh / 2 + offset[1])
    A = np.vstack([A, [0, 0, 1]])
    G = A @ T @ src.H                                   # photo -> frame
    board = cv2.warpPerspective(photo, G, (W, H), flags=cv2.INTER_AREA)
    quad = np.float32([[0, 0], [bw, 0], [bw, bh], [0, bh]]).reshape(-1, 1, 2)
    quad = cv2.perspectiveTransform(quad, A).reshape(-1, 2)
    mask = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(mask, np.int32(np.round(quad)), 255)
    mask = cv2.GaussianBlur(mask, (3, 3), 0).astype(np.float32)[..., None] / 255
    yy, xx = np.mgrid[0:H, 0:W]
    shade = 1.0 - 0.08 * (((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    back = np.empty((H, W, 3), np.float32)
    back[:] = bg
    back *= shade[..., None]
    back += rng.normal(0, 2.0, back.shape)
    out = mask * board + (1 - mask) * back
    out += rng.normal(0, 1.5, out.shape)
    out = np.clip(out, 0, 255).astype(np.uint8)
    for kind, v in photo_fx or ():          # lighting / focus act on the WHOLE camera frame
        if kind == "blur":
            out = cv2.GaussianBlur(out, (0, 0), v * s / 22.0)   # same blur in mm as on the photo
        elif kind == "exposure":
            out = np.clip(out.astype(np.float32) * v, 0, 255).astype(np.uint8)
    return out


def make_system(profile="pcb_x_v5"):
    """A FileInspectionSystem without models (for alignment / golden data only)."""
    from inspection.file_inspection import FileInspectionSystem
    s = FileInspectionSystem(profile_name=profile, load_models=False)
    s.start()
    return s
