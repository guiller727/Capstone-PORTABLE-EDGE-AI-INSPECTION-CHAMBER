"""
V4 tests: the PCB X dataset builder keeps held-out components out of training,
and the V4 profile's per-side class_map is consistent. No model run needed.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
V4 = ROOT / "training" / "pcbx_v4"
PROFILE = Path(__file__).resolve().parents[1] / "models" / "pcb_x_v4"


def test_annotations_complete():
    ann = json.loads((V4 / "annotations" / "pcbx_annotations.json").read_text())
    n = {im["side"]: len(im["boxes"]) for im in ann["images"]}
    assert n == {"top": 15, "bottom": 21}
    for im in ann["images"]:
        assert (V4 / "annotations" / im["file"]).exists()
        for b in im["boxes"]:
            assert b["class"] in ann["classes"] and b["x2"] > b["x1"] and b["y2"] > b["y1"]


@pytest.mark.parametrize("fold", ["A", "B"])
def test_fold_split_has_no_leak(tmp_path, fold):
    out = tmp_path / f"fold{fold}"
    subprocess.run([sys.executable, str(V4 / "build_v4_dataset.py"), "--fold", fold, "--out", str(out),
                    "--crops-per-image", "12", "--public-train", "0", "--public-val", "0"],
                   check=True, capture_output=True)
    rep = json.loads((out / "build_report.json").read_text())
    total = 0
    for im in rep["images"]:
        assert not set(im["train_components"]) & set(im["held_out_components"])
        assert im["held_out_components"], "each side must keep parts for testing"
        total += len(im["train_components"]) + len(im["held_out_components"])
    assert total == 36
    assert len(list((out / "images" / "train").glob("*.jpg"))) == 24


def test_v4_profile_class_maps():
    meta = json.loads((PROFILE / "metadata.json").read_text())
    golden = json.loads((PROFILE / "golden_reference.json").read_text())
    for side in ("top", "bottom"):
        cmap = meta["sides"][side]["model"]["class_map"]
        own = meta["sides"][side]["classes"]
        assert {v for v in cmap.values() if v} == set(own)          # every class covered
        assert {c["class"] for c in golden["sides"][side]["components"]} <= set(own)
        assert (PROFILE / side / "best_ncnn_model" / "model.ncnn.param").exists()
