"""
V3 tests - Test Program (images from files) and the model class_map /
NOT_CHECKED integration. All SIMULATED (synthetic boards, fake detectors).
"""
import json

import cv2
import numpy as np
import pytest

from inspection import decision_engine as de
from inspection.file_inspection import FileInspectionSystem, ImageLoadError, load_image
from tests import synthetic as S
from tests.conftest import FakeDetector

A = lambda **kw: S.camera_image(S.board_texture("top", **kw))          # noqa: E731
B = lambda **kw: S.camera_image(S.board_texture("bottom", **kw))       # noqa: E731


def file_system(sim, top=None, bottom=None, **kw):
    s = FileInspectionSystem(load_models=False, **kw)
    s.start()
    s.detectors = {"top": top or FakeDetector("top"), "bottom": bottom or FakeDetector("bottom")}
    s.problems = [p for p in s.problems if "model" not in p.lower()]
    s.ready = not s.problems
    return s


def save(tmp_path, name, img):
    p = tmp_path / name
    cv2.imwrite(str(p), img)
    return p


# ------------------------------------------------------------------ image loading
def test_load_image_errors(tmp_path):
    with pytest.raises(ImageLoadError):
        load_image(tmp_path / "missing.png")
    bad = tmp_path / "notes.txt"
    bad.write_text("x")
    with pytest.raises(ImageLoadError):
        load_image(bad)
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not a jpeg")
    with pytest.raises(ImageLoadError):
        load_image(broken)


def test_load_image_applies_exif_rotation(tmp_path):
    from PIL import Image
    arr = np.zeros((20, 40, 3), np.uint8)
    arr[:, :20] = 255
    im = Image.fromarray(arr)
    exif = Image.Exif()
    exif[0x0112] = 6                                  # rotate 90 CW when shown
    p = tmp_path / "phone.jpg"
    im.save(p, exif=exif)
    assert load_image(p).shape[:2] == (40, 20)


# ------------------------------------------------------------------ the Test Program
def test_two_files_front_and_back_pass(sim, tmp_path):
    s = file_system(sim)
    out = s.inspect_files([save(tmp_path, "a.png", A()), save(tmp_path, "b.png", B())])
    assert out["state"] == "RESULT" and out["verdict"] == "PASS"
    assert out["side_info"]["top"]["camera"] == "a.png"
    assert out["side_info"]["bottom"]["camera"] == "b.png"
    assert out["mode"] == "test" and "test_program" in str(out["folder"])
    assert (out["folder"] / "result.json").exists() or any(out["folder"].iterdir())


def test_file_order_does_not_matter(sim, tmp_path):
    s = file_system(sim)
    out = s.inspect_files([save(tmp_path, "b.png", B()), save(tmp_path, "a.png", A())])
    assert out["verdict"] == "PASS" and out["side_info"]["top"]["camera"] == "a.png"


def test_single_back_image_single_side_verdict(sim, tmp_path):
    s = file_system(sim)
    out = s.inspect_files([save(tmp_path, "b.png", B())])
    assert out["side_results"]["bottom"].verdict == "PASS"
    assert out["verdict"] == "PASS"
    assert any("Single-side test" in n for n in out["notes"])


def test_two_files_one_unusable_is_not_a_single_side_pass(sim, tmp_path):
    """Regression (V6): two images were given, the front one shows no board. The
    single-side rule must NOT turn this into a PASS from the back side alone."""
    s = file_system(sim)
    blank = np.full((600, 900, 3), 128, np.uint8)
    out = s.inspect_files([save(tmp_path, "blank.png", blank), save(tmp_path, "b.png", B())])
    assert out["side_results"]["bottom"].verdict == "PASS"
    assert out["side_results"]["top"].verdict == "REVIEW"
    assert out["verdict"] == "REVIEW"
    assert not any("Single-side test" in n for n in out["notes"])


def test_single_image_production_rule(sim, tmp_path):
    s = file_system(sim, single_side_verdict=False)
    out = s.inspect_files([save(tmp_path, "b.png", B())])
    assert out["verdict"] == "REVIEW"                 # front not captured -> REVIEW


def test_rotated_file_is_corrected(sim, tmp_path):
    s = file_system(sim)
    out = s.inspect_files([save(tmp_path, "r.png", S.camera_image(S.board_texture("top"),
                                                                   rotate180=True))])
    assert out["side_info"]["top"]["rotation_deg"] == 180 and out["verdict"] == "PASS"


def test_missing_component_in_file_fails(sim, tmp_path):
    s = file_system(sim, bottom=FakeDetector("bottom", drop=[0]))
    out = s.inspect_files([save(tmp_path, "b.png", B())])
    assert out["verdict"] == "FAIL"


def test_no_board_in_file(sim, tmp_path):
    s = file_system(sim)
    out = s.inspect_files([save(tmp_path, "empty.png", np.full((900, 1600, 3), 30, np.uint8))])
    assert out["state"] == "NO_BOARD"


def test_manual_corners_used_when_given(sim, tmp_path):
    board = S.board_texture("top", ppm=10)            # canvas-like image: board fills it
    img = cv2.copyMakeBorder(board, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=(25, 25, 25))
    h, w = board.shape[:2]
    corners = [[100, 100], [100 + w, 100], [100 + w, 100 + h], [100, 100 + h]]
    p = save(tmp_path, "m.png", img)
    s = file_system(sim)
    out = s.inspect_files([p], corners={str(p): corners})
    assert out["state"] == "RESULT"
    assert any("corners marked by hand" in n for n in out["notes"])
    assert s.aligners["file"].manual_quad is None     # never leaks into the next image


def test_select_another_without_restart(sim, tmp_path):
    s = file_system(sim)
    first = s.inspect_files([save(tmp_path, "a.png", A())])
    second = s.inspect_files([save(tmp_path, "b.png", B())])
    assert first["board_id"] != second["board_id"]
    assert "top" in [k for k, v in first["side_results"].items() if v.inspected]
    assert "bottom" in [k for k, v in second["side_results"].items() if v.inspected]


def test_more_than_two_files_refused(sim, tmp_path):
    s = file_system(sim)
    p = save(tmp_path, "a.png", A())
    assert s.inspect_files([p, p, p])["state"] == "ERROR"


# ------------------------------------------------------------------ R10 NOT_CHECKED
def _side_result(status_cls):
    comps = [{"id": "C1", "class": "electrolytic_cap", "x_mm": 10, "y_mm": 10},
             {"id": "VAR1", "class": "varistor", "x_mm": 20, "y_mm": 10}]
    sr = de.SideResult("top", status_cls)
    return sr, comps


def test_not_checked_turns_pass_into_review_and_never_fail():
    sr, comps = _side_result(de.PASS)
    de.add_not_checked(sr, comps[1:])
    assert sr.verdict == de.REVIEW
    assert [c.status for c in sr.components] == [de.NOT_CHECKED]
    assert any(f.startswith("R10") for f in sr.flags)
    sr2, _ = _side_result(de.FAIL)
    de.add_not_checked(sr2, comps[1:])
    assert sr2.verdict == de.FAIL                     # a real FAIL stays FAIL


def test_uncovered_classes_reported_not_checked(sim, tmp_path):
    det = FakeDetector("top")
    det.uncovered = {"varistor", "fuse"}
    s = file_system(sim, top=det)
    out = s.inspect_files([save(tmp_path, "a.png", A())])
    sr = out["side_results"]["top"]
    nc = [c for c in sr.components if c.status == de.NOT_CHECKED]
    assert nc and {c.expected_class for c in nc} <= {"varistor", "fuse"}
    assert not [c for c in sr.components if c.status == de.MISSING]
    assert sr.verdict == de.REVIEW


# ------------------------------------------------------------------ class_map in metadata
def test_profile_class_map_and_ncnn_name_check(sim):
    from inspection.profile import ModelError, Profile
    import config as C
    meta = json.loads((sim.profile_dir / "metadata.json").read_text())
    meta["sides"]["bottom"]["model"]["class_map"] = {"resistor": "resistor", "capacitor": "smd_capacitor",
                                                     "diode": "diode", "ic": "ic8", "led": None}
    (sim.profile_dir / "metadata.json").write_text(json.dumps(meta))
    prof = Profile(C.MODELS_DIR, "pcb_x")
    assert prof.class_map("bottom")["ic"] == "ic8" and prof.class_map("top") is None
    nc = sim.profile_dir / "bottom" / "best_ncnn_model"
    nc.mkdir(parents=True)
    for f in ("model.ncnn.param", "model.ncnn.bin"):
        (nc / f).write_text("x")
    (nc / "metadata.yaml").write_text("names:\n  0: resistor\n  1: capacitor\n  2: diode\n  3: ic\n  4: led\n")
    prof.check_model_files("bottom")                  # listed in class_map -> accepted
    (nc / "metadata.yaml").write_text("names:\n  0: resistor\n  1: switch\n")
    with pytest.raises(ModelError):
        prof.check_model_files("bottom")
