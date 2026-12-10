# System architecture

```text
                 +-------------------- main_software/ (shared core) --------------------+
                 | config.py   models/<profile>/   references/calibration/            |
                 |                                                                     |
 camera/  ---->  | vision/: quality -> calibration -> board_alignment (+identification,|
 (Picamera2,     |          fiducials) -> preprocessing -> component_detection (NCNN)  |
  file, uvc)     |          -> coordinate_extraction (px -> mm)                        |
 lighting/ ----> | inspection/: runner.InspectionSystem (capture sequence, sides)      |
 (dummy = USB)   |              component_matching (Hungarian) -> decision_engine      |
 hardware/ ----> |              golden_reference, profile                              |
 (button, door)  | storage/: result_logger (CSV/JSON), image_logger, report (HTML)     |
                 | gui/: interface.App, settings, history, overlay, theme              |
                 +---------------------------------------------------------------------+
                      ^                        ^                         ^
       main_software/main.py      test_software/test_program.py   hardware_test_software/hardware_test.py
       App + InspectionSystem     TestApp(App) +                  own window/CLI + camera/, lighting/,
       (cameras, LEDs, GPIO)      FileInspectionSystem (files)    InspectionSystem.process() for orientation
```

## Design decisions

* **One core, three entry points.** The Test Software subclasses the Main Software's window and inspection system, and only swaps the image source. That is why both give the same verdict on the same image (52/53 agreement in validation; the exception is the Main Software's capture quality gate). The Hardware Test Software reuses the drivers and the analysis but has its own window.
* **Side from the board, not from the camera.** Each image is identified by markers. This makes flipped insertion and four tray orientations possible without operator input.
* **Millimetre canvas.** All decisions happen in board millimetres on a fixed 10 px/mm canvas. Golden references and tolerances are therefore independent of the camera.
* **Rules, not a learned verdict.** The model only detects; PASS/FAIL/REVIEW come from documented rules (`inspection_logic.md`). Uncertainty becomes REVIEW.
* **Threading.** Tkinter only in the main thread. Camera, LEDs, inference and logging run in one worker thread; queues connect the two (all three GUIs).
* **Profiles.** Everything board-specific (classes, model, golden reference, markers, fiducials) lives in `models/<profile>/`. A new board or model version is a new folder; old ones stay as backups.
* **Hardware abstraction.** The camera backends (`picamera2`, `uvc`, `file`) and LED backends (`ws2812_spi`, `gpio_mosfet`, `dummy`) are selected in `config.py`. Simulation and validation use the `file`/`dummy` backends without code changes.

## Runtime on the Pi (estimated, not measured)

Measured on a PC: about 0.2 s NCNN inference per side and 0.5–0.9 s per two-sided file inspection. On the Pi 5 this is expected to be several times slower. Measure it with `tools/benchmark.py` (testing guide H8).
