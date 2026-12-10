"""
inspection/file_inspection.py - the inspection engine used by the Test Program.

It is the SAME InspectionSystem as the camera program (it subclasses it). Only
the image source changes:

    Original program : Pi camera -> capture()  -> process()/finalize() -> results
    Test Program     : image file -> load_image() -> analyze()/finalize()  -> results

Everything after the image is loaded is inherited unchanged: lens correction
(optional, see `lens`), board outline, side identification from the markers
(front first, then back), 0/90/180/270 orientation correction, fine alignment
on the mounting holes, CLAHE/gamma preprocessing, YOLO (NCNN) detection, mm
coordinates, Hungarian matching with the golden reference, tolerances, the
PASS / FAIL / REVIEW rules, overlays, and the CSV/JSON/JPEG records.

Differences that are only about the image source:
  * no cameras, LEDs, GPIO, door switch or live preview are opened;
  * images are read from files (JPEG/PNG/BMP/TIFF; phone photos are rotated
    upright from their EXIF tag first);
  * the image quality check is still run, but a poor score is reported as a
    note instead of triggering a re-capture (a file cannot be re-captured);
  * records go to logs/test_program/<date>/<board id>/ so test runs never mix
    with production records;
  * `single_side_verdict=True` (default): when you inspect only one image, the
    board verdict is computed from the side(s) you actually gave it. With False
    the production rule applies (a side without an image -> REVIEW).
"""
import logging
import time
from pathlib import Path

import cv2
import numpy as np

import config as C
from inspection import decision_engine as de
from inspection.runner import Analysis, InspectionSystem
from lighting import LedController
from storage import ResultLogger
from vision.board_alignment import NO_BOARD, BoardAligner, order_corners
from vision.calibration import Undistorter
from vision.quality import check_quality

log = logging.getLogger(__name__)

IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")
LENS_CHOICES = {
    "none": "No lens correction (phone photos, scans, saved canvases)",
    "upper": "Upper camera calibration (images saved by the chamber's upper camera)",
    "lower": "Lower camera calibration (images saved by the chamber's lower camera)",
}


class ImageLoadError(RuntimeError):
    pass


def load_image(path) -> np.ndarray:
    """Read an image file as BGR uint8. Applies the EXIF orientation of phone
    photos, converts grey/alpha images, and refuses non-images clearly."""
    path = Path(path)
    if not path.is_file():
        raise ImageLoadError(f"File not found: {path}")
    if path.suffix.lower() not in IMAGE_TYPES:
        raise ImageLoadError(f"{path.name}: not a supported image type ({', '.join(IMAGE_TYPES)})")
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
            return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    except Exception as exc:                          # fall back to OpenCV
        data = np.fromfile(str(path), np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if img is None:
            raise ImageLoadError(f"{path.name}: cannot be read as an image ({exc})") from exc
        return img


class FileBoardAligner(BoardAligner):
    """The production BoardAligner plus one Test-Program-only option: the board
    corners can be given by hand (clicked on the image) when the automatic
    outline search fails - typical for phone photos on a patterned desk mat,
    which the chamber's matte nest avoids. Everything after the corners
    (identification, orientation, fiducials, detection) is unchanged."""
    manual_quad = None          # 4 (x, y) in the image AFTER lens correction (see corner_view)

    def coarse_homography(self, img):
        if self.manual_quad is None:
            return super().coarse_homography(img)
        quad = np.float32(self.manual_quad).reshape(4, 2)
        quad = order_corners(quad)
        H = cv2.getPerspectiveTransform(quad, self.cv.board_corners_px())
        return H, quad.tolist(), "manual corners"


class FileInspectionSystem(InspectionSystem):
    """InspectionSystem whose images come from files instead of cameras."""

    def __init__(self, profile_name=None, load_models=True, lens="none",
                 single_side_verdict=True):
        super().__init__(simulate=True, load_models=load_models, profile_name=profile_name)
        self.lens = lens if lens in LENS_CHOICES else "none"
        self.single_side_verdict = single_side_verdict
        self.result_logger = ResultLogger(C.LOGS_DIR / "test_program")
        self.warnings = []

    # ------------------------------------------------------------------ start-up
    def needed_cameras(self):
        return []                                     # no cameras in the Test Program

    def start(self, progress=lambda msg: None):
        """Load profile + models only. A missing model for ONE side is a warning
        (that side's images are reported REVIEW 'model not available', exactly
        as in the camera program); a missing profile/golden/board profile or
        no model at all makes the Test Program 'not ready'."""
        self.problems, self.warnings = [], []
        self.leds = LedController(C.LIGHTING, simulate=True)
        progress(f"Loading profile {self.profile_name}...")
        self.problems += self.load_profile()
        if self.load_models and self.profile is not None:
            model_problems = self.load_detectors(progress)
            if self.detectors:
                self.warnings += model_problems
            else:
                self.problems += model_problems
        self._make_file_aligner()
        self.ready = not self.problems
        progress("Ready - select an image" if self.ready else
                 f"NOT READY: {len(self.problems)} problem(s)")
        return self.problems

    def set_lens(self, lens):
        self.lens = lens if lens in LENS_CHOICES else "none"
        self._make_file_aligner()

    def _make_file_aligner(self):
        """Aligner for file images: the production BoardAligner with the chosen
        lens correction (or none)."""
        if self.profile is None:
            return
        und, fixed = None, None
        if self.lens in C.CAMERAS:
            und = Undistorter(C.CALIBRATION_DIR / C.CAMERAS[self.lens]["calibration_file"])
            fixed = und.extra.get("fixed_homography")
        self.aligners["file"] = FileBoardAligner("file", self.canvas, self.board_profile, C.ALIGN,
                                                 und, self.profile.dir, fixed_H=fixed,
                                                 order=C.SIDE_SEARCH_ORDER)

    def corner_view(self, img):
        """The image on which board corners must be marked (lens-corrected if a
        lens correction is selected)."""
        al = self.aligners.get("file")
        return al.und.apply(img) if al is not None and al.und is not None else img

    # ------------------------------------------------------------------ inspection
    def inspect_files(self, paths, progress=lambda m: None, corners=None):
        """Inspect one or two image files (e.g. front and back of the same board).
        corners: optional {path: [[x, y] * 4]} board corners marked by hand."""
        corners = {str(Path(k)): v for k, v in (corners or {}).items()}
        if not self.ready:
            return {"state": "NOT_READY", "message": "; ".join(self.problems)[:400]}
        paths = [Path(p) for p in paths if p]
        if not paths:
            return {"state": "ERROR", "message": "Select an image first."}
        if len(paths) > 2:
            return {"state": "ERROR", "message": "Select one image (one side) or two images "
                                                 "(front and back of the same board)."}
        t_start = time.perf_counter()
        board_id, folder = self._new_ids()
        folder = C.LOGS_DIR / "test_program" / folder.parent.name / board_id
        raw, quality, analyses, notes = {}, {}, [], []
        for i, p in enumerate(paths):
            key = f"file{i + 1}"
            progress(f"Reading {p.name}...")
            try:
                img = load_image(p)
            except ImageLoadError as exc:
                return {"state": "ERROR", "message": str(exc)}
            ok, metrics, reasons = check_quality(img, C.QUALITY)
            raw[key], quality[key] = img, {**metrics, "file": str(p)}
            if not ok:
                notes.append(f"{p.name}: image quality warning - " + "; ".join(reasons))
            progress(f"Identifying side and aligning {p.name}...")
            aligner = self.aligners["file"]
            aligner.manual_quad = corners.get(str(p))
            try:
                a = Analysis("file", raw=img, align=aligner.align(img))
            finally:
                aligner.manual_quad = None
            if corners.get(str(p)):
                notes.append(f"{p.name}: board corners marked by hand")
            a.quality = quality[key]
            a.file = p
            analyses.append(a)
        align_s = time.perf_counter() - t_start
        if all(a.align is not None and a.align.status == NO_BOARD for a in analyses):
            return {"state": "NO_BOARD", "timing": {"align_s": round(align_s, 3)},
                    "message": "No PCB outline found in the selected image(s). Use an image "
                               "showing the whole board on a contrasting background, "
                               "or mark the board corners by hand.",
                    "analyses": analyses, "files": [str(p) for p in paths]}
        out = self.finalize(analyses, notes)
        for side, info in out["side_info"].items():   # show which file gave which side
            a = next((x for x in analyses if x.side == side), None)
            if a is not None:
                info["camera"] = a.file.name
        # Single-side rule: only when FEWER images than sides were selected. If an image
        # was given for every side but one could not be used (e.g. board not found),
        # that side stays REVIEW - otherwise the board could PASS on one side alone.
        if self.single_side_verdict and len(paths) < len(out["side_results"]):
            given = [s for s, sr in out["side_results"].items() if sr.inspected]
            if given and len(given) < len(out["side_results"]):
                out["verdict"] = de.combine([out["side_results"][s] for s in given])
                out["notes"].append("Single-side test: the verdict covers only "
                                    + " and ".join(C.SIDE_LABELS[s] for s in given)
                                    + ". The other side was not provided.")
        out.update(board_id=board_id, folder=folder, raw=raw, quality=quality, mode="test",
                   files=[str(p) for p in paths])
        out["timing"]["align_s"] = round(align_s, 3)
        out["timing"]["total_s"] = round(time.perf_counter() - t_start, 3)
        self._log(out)
        return out
