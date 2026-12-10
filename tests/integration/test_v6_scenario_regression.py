"""
V6 regression: four V5 validation scenarios through BOTH applications with the
real V5 NCNN model (Test Software on the simulated chamber capture, and the Main
Software capture path on the same images). Expected results are the ones in
dummy_dataset/scenarios/scenarios.py. Skipped if ncnn/ultralytics are missing.
Images are DIGITALLY SIMULATED from the two real photos (see evidence/v5_validation/report.md).
"""
import importlib
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
pytest.importorskip("ncnn")
pytest.importorskip("ultralytics")


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("v6")
    sys.path.insert(0, str(REPO / "dummy_dataset" / "tools"))
    sys.path.insert(0, str(REPO / "tests" / "validation"))
    make = importlib.import_module("make_scenarios")
    run = importlib.import_module("run_v5_validation")
    ids = {"A01", "B01", "E05", "H01"}
    make.OUT = run.GEN = tmp / "generated"
    make.main(ids)
    run.OUT, run.WORK = tmp / "out", tmp / "work"
    import config as C
    saved = {k: getattr(C, k) for k in ("LOGS_DIR", "SAVE_RAW_IMAGES", "INSPECTION_MODE", "LED_SETTLE_S",
                                        "CAMERAS", "LIGHTING", "ACTIVE_PROFILE")}
    try:
        rows = run.main(ids)
    finally:
        for k, v in saved.items():
            setattr(C, k, v)
    return {r["id"]: r for r in rows}


@pytest.mark.parametrize("sid", ["A01", "B01", "E05"])
def test_main_and_test_software_agree_and_are_correct(results, sid):
    r = results[sid]
    assert r["runs"]["MAIN"]["correct"], r["runs"]["MAIN"]["why"]
    assert r["runs"]["TS-chamber"]["correct"], r["runs"]["TS-chamber"]["why"]
    assert r["consistent_main_vs_test"]


def test_blurred_capture_is_review_in_main_software(results):
    m = results["H01"]["runs"]["MAIN"]
    assert m["verdict"] == "REVIEW"
    assert any("capture unusable" in f for f in m["sides"]["bottom"]["flags"])
