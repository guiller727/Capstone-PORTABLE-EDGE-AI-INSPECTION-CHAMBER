"""
V7: an image that cannot be reliably inspected must never PASS - checked through the
real V5 pipeline (Test Software path; the Main Software uses the same analysis code).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
pytest.importorskip("ncnn")
pytest.importorskip("ultralytics")
REAL = REPO / "dummy_dataset" / "real"


@pytest.fixture(scope="module")
def ts():
    sys.path.insert(0, str(REPO / "main_software"))
    from inspection.file_inspection import FileInspectionSystem
    s = FileInspectionSystem(profile_name="pcb_x_v5", single_side_verdict=True)
    assert not s.start()
    return s


def test_partially_obscured_pcb_is_not_pass(ts, tmp_path):
    corners = json.loads((REAL / "corners.json").read_text())["pcbx_back_sideB.png"]
    img = cv2.imread(str(REAL / "pcbx_back_sideB.png"))
    q = np.float32(corners)
    left = np.int32([q[0], (q[0] + q[1]) / 2, (q[3] + q[2]) / 2, q[3]])     # left half of the board
    cv2.fillPoly(img, [left], (128, 132, 135))
    p = tmp_path / "half_covered.png"
    cv2.imwrite(str(p), img)
    out = ts.inspect_files([p], corners={str(p): corners})
    assert out["verdict"] in ("FAIL", "REVIEW")


def test_image_without_identifiable_pcb_is_not_pass(ts, tmp_path):
    p = tmp_path / "no_board.png"
    cv2.imwrite(str(p), np.full((1296, 2304, 3), 200, np.uint8))
    out = ts.inspect_files([p])
    assert out.get("verdict") != "PASS"
    assert out["state"] in ("NO_BOARD", "RESULT")
