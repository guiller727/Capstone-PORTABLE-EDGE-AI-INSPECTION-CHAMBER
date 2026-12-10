"""
GUI smoke test of the TEST PROGRAM window (SIMULATED: synthetic board images,
fake detectors). Selects an image, inspects it, then selects another image and
inspects again without restarting. Skipped without tkinter or a display.
"""
import os

import cv2
import pytest

tk = pytest.importorskip("tkinter")
if os.name != "nt" and not os.environ.get("DISPLAY"):
    pytest.skip("no display", allow_module_level=True)

import config as C  # noqa: E402
from tests import synthetic as S  # noqa: E402
from tests.conftest import FakeDetector  # noqa: E402
from tests.integration.test_gui_smoke import pump  # noqa: E402


def test_test_program_window(sim, tmp_path, monkeypatch):
    from tkinter import messagebox
    for n in ("showinfo", "showerror", "showwarning"):
        monkeypatch.setattr(messagebox, n, lambda *a, **k: None)
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: False)
    monkeypatch.setattr(C, "FULLSCREEN", False)
    from test_interface import TestApp
    from inspection.file_inspection import FileInspectionSystem

    a, b = tmp_path / "front.png", tmp_path / "back.png"
    cv2.imwrite(str(a), S.camera_image(S.board_texture("top")))
    cv2.imwrite(str(b), S.camera_image(S.board_texture("bottom")))
    system = FileInspectionSystem(load_models=False)
    real_start = system.start

    def start(progress=lambda m: None):
        real_start(progress)
        system.detectors = {"top": FakeDetector("top"), "bottom": FakeDetector("bottom")}
        system.problems = [p for p in system.problems if "model" not in p.lower()]
        system.ready = not system.problems
        return system.problems
    system.start = start

    app = TestApp(system)
    try:
        assert pump(app, lambda: system.ready, 30)
        pump(app, lambda: False, 0.3)
        assert app.start_btn.cget("text") == "INSPECT IMAGE"
        assert not app.finish_btn.winfo_ismapped()
        app._set_selection([a])
        assert "front.png" in app.file_lbl.cget("text")
        app.request_start()
        assert pump(app, lambda: app.banner.cget("text") == "PASS", 60)
        app._set_selection([b])                        # another image, no restart
        app.request_start()
        assert pump(app, lambda: not app.busy and "back.png" in app.status.cget("text"), 60)
        assert app.banner.cget("text") == "PASS"
        app._set_selection([])
        assert app.selected == [] and "No image" in app.file_lbl.cget("text")
    finally:
        app.cmd_q.put("quit")
        app.root.destroy()
