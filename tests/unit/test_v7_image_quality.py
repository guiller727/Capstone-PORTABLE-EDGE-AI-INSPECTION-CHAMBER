"""
V7 regression tests: the capture quality gate (main_software/vision/quality.py,
config.QUALITY - thresholds unchanged, marked TUNE) on variants of the REAL back photo.
They record what the gate catches today and what it does NOT check (uneven light,
low contrast) - see docs/v5_weakness_review.md section 3.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "main_software"))
import config as C                                     # noqa: E402
from vision.quality import check_quality               # noqa: E402

PHOTO = REPO / "dummy_dataset" / "real" / "pcbx_back_sideB.png"


@pytest.fixture(scope="module")
def img():
    im = cv2.imread(str(PHOTO))
    if im is None or im.size < 1000:
        pytest.skip("real photo not available (git lfs pull)")
    return im


def gate(im):
    ok, metrics, reasons = check_quality(im, C.QUALITY)
    return ok, " ".join(reasons)


def test_normal_image_passes(img):
    assert gate(img)[0]


def test_dark_image_rejected(img):
    ok, why = gate(cv2.convertScaleAbs(img, alpha=0.30))
    assert not ok and "too dark" in why


def test_overexposed_image_rejected(img):
    ok, why = gate(cv2.convertScaleAbs(img, alpha=2.5))
    assert not ok and "over-exposed" in why


def test_blurry_image_rejected(img):
    ok, why = gate(cv2.GaussianBlur(img, (0, 0), 3))
    assert not ok and "blurry" in why


def test_uneven_illumination_is_not_checked_by_the_gate(img):
    h, w = img.shape[:2]
    grad = (0.25 + 0.75 * np.arange(w) / w)[None, :, None]
    assert gate(np.clip(img * grad, 0, 255).astype(np.uint8))[0]      # known gap: passes the gate


def test_low_contrast_is_not_checked_by_the_gate(img):
    m = img.mean()
    low = np.clip((img.astype(np.float32) - m) * 0.35 + m, 0, 255).astype(np.uint8)
    assert gate(low)[0]                                               # known gap: passes the gate


def test_bright_background_can_hide_a_dark_board(img):
    """W6: the gate measures the frame centre, background included. A dark board on a
    bright tray can pass even though the same board alone is rejected as too dark."""
    dark = cv2.convertScaleAbs(img, alpha=0.30)
    assert not gate(dark)[0]
    frame = np.full((img.shape[0] * 2, img.shape[1] * 2, 3), 230, np.uint8)
    y, x = img.shape[0] // 2, img.shape[1] // 2
    frame[y:y + img.shape[0] // 2, x:x + img.shape[1]] = dark[: img.shape[0] // 2]
    assert gate(frame)[0]
