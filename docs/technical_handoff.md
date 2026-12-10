# Technical handoff – PCB X Inspection System

Written for the next developer. It describes the code **as it is** (December 2026, after the V6 repository clean-up). Other documents:
* `project_overview.md` – what and why
* `system_architecture.md` – how the parts fit
* `inspection_logic.md` – the decision rules
* `hardware_guide.md`
* `installation_guide.md`
* `training_guide.md`
* `testing_guide.md`

`history/` holds the earlier version reports (V2–V5). They are correct for their time, but their paths (`pcbx_inspection/`, `v5_work/` …) are from before the clean-up.

## 1. State of the project

| Area | State |
|---|---|
| Software (all three programs) | Complete. Automated tests pass on a PC (Linux, Python 3.12/3.13). |
| Model | **V5**, YOLO26n, 13 classes, NCNN. Trained on **one photo per side** of one good board. Held-out accuracy: 17/37 parts detected (`training/history/v5/eval/`). |
| Inspection pipeline | Validated with 53 **digitally simulated** scenarios in both applications (`evidence/v5_validation/report.md`). Main and Test Software agree on 52/53 runs. |
| Physical hardware | **Not tested.** No Pi, camera, LED or LCD test has been run by this software yet. |
| Known weaknesses | Missing D7 → false PASS; extra/moved tiny parts not seen; partly hidden parts; value/polarity not inspected. All listed in the validation report. |

## 2. Directory tree (important files only)

```text
main_software/                      MAIN SOFTWARE + shared core (run from anywhere; main.py chdirs here)
  main.py                           entry point: --simulate --windowed --mode dual|flip --profile NAME
  config.py                         ALL hardware/pipeline settings (cameras, LEDs, GPIO, thresholds); # TUNE lines
  config/settings.example.json      GUI-editable overrides (real file settings.json is git-ignored)
  run_pcbx.sh  install_pi.sh  deploy/   Pi launcher (auto-restart), one-time installer, autostart/systemd files
  camera/        base.py, picam_camera.py (Picamera2/CSI), uvc_camera.py (USB fallback), file_camera.py (images)
  lighting/      led_controller.py: WS2812B over SPI (6.4 MHz bit encoding), gpio_mosfet, dummy
  hardware/      inputs.py: START button, drawer switch, status LED (gpiozero)
  vision/        preprocessing (CLAHE), quality (sharpness/exposure gate), calibration (lens),
                 board_alignment (outline -> homography -> canvas, 0/90/180/270), identification
                 (markers, whole-board template fallback), fiducials (mounting holes, fine alignment),
                 component_detection (Ultralytics YOLO, NCNN or .pt), coordinate_extraction (px -> mm)
  inspection/    runner.py (InspectionSystem: capture -> align -> detect -> match -> decide -> log),
                 file_inspection.py (FileInspectionSystem for files), component_matching.py (Hungarian),
                 decision_engine.py (rules R1-R10, S1-S2), golden_reference.py, profile.py
  gui/           interface.py (operator window App), settings_window.py, history_window.py,
                 corner_dialog.py, overlay.py, theme.py (text sizes for 800x400 ... 1920x1080)
  storage/       result_logger.py (CSV + JSON per board), image_logger.py, report.py (HTML)
  tools/         bring-up tools: test_cameras/test_leds/test_inputs, calibrate_camera, build_board_profile,
                 build_golden_reference, capture_dataset, check_profile, run_offline, benchmark, test_alignment
  models/        one folder per PROFILE: metadata.json, golden_reference.json, board_profile.json,
                 templates/, top/ and bottom/ (best.pt + best_ncnn_model/)
  references/calibration/           per-chamber lens calibration (git-ignored; created on the Pi)
  logs/                             inspection records (git-ignored)
test_software/
  test_program.py                   entry point; inserts ../main_software into sys.path and chdirs there
  test_interface.py                 TestApp = App + file selection, corners, lens choice
  run_test_program.sh/.bat  requirements_pc.txt
hardware_test_software/
  hardware_test.py                  entry point: window, --cli TESTS, --simulate, --settle, --led-hold
  hwtest/hardware.py                camera/LED mapping from config, SafeLeds (never both on), Rig
  hwtest/procedures.py              camera, both-cameras, LED, full-sequence, orientation tests
  hwtest/gui.py                     800x400 window + orientation dialog
  hwtest/sim.py                     simulated cameras (used by --simulate and tests)
training/
  pcbx_v5/   build_v5_dataset.py, train_v5.py, eval_pcbx.py, annotations/ (13 classes), label_studio/
  pcbx_v4/   the V4 equivalents
  public_data/  public-dataset preparation, mapped evaluation, NCNN parity check
  export.py train.py validate.py common.py configs/ tools/ PCBX_YOLO_Training.ipynb (Colab)
  checkpoints/v3|v4|v5/             .pt files + SHA256SUMS.txt (Git LFS)
  history/v3|v4|v5/                 training runs, logs, evaluations, Test Program records
dummy_dataset/
  real/                             the 2 real photos + corners.json (hand-marked board corners)
  scenarios/scenarios.py            53 validation scenarios with pre-written expected results
  scenarios/manifest.json           scenario list + SHA-256 of every generated image
  tools/scenario_lib.py, make_scenarios.py   simulated-image generator (images -> scenarios/generated/, git-ignored)
  synthetic/v5_edited/              older V5 edited / rotated images
tests/
  conftest.py synthetic.py          fully simulated installation (fake detector) for fast tests
  unit/  integration/  hardware/  validation/ (run_v5_validation.py -> evidence/v5_validation/)
evidence/          v5_validation/ (report, results, overlays), hardware_test_simulation/
docs/              this documentation; images/ (screenshots); history/ (V2-V5 reports)
```

## 3. Data flow of one inspection (Main Software, dual mode)

`gui/interface.py` START → worker thread → `InspectionSystem.inspect()`:
1. For `CAMERA_ORDER` ("upper", then "lower"):
   * `capture(cam)`: LED strip of that camera on → `LED_SETTLE_S` → flush frames → grab → LED off;
   * `check_quality` (up to 3 attempts; if still unusable, that side is REVIEW "capture unusable").
2. `analyze()`: lens undistortion → board outline → homography → **side identification** (markers, else whole-board template) → orientation correction (0/90/180/270) → fiducial fine alignment → 1200 × 500 px canvas (10 px/mm).
3. `finalize()` assigns each analysed image to the side it shows. Two images of the same side → REVIEW "conflicting identification".
4. `inspect_side()`: CLAHE → YOLO (NCNN) at `t_low` → detections in mm → Hungarian matching against the golden reference → `decision_engine.evaluate_side()` → side verdict.
5. `combine()`: FAIL > REVIEW > PASS → board verdict → `_log()` writes overlays, canvases, `result.json`, `logs/results.csv`.

The Test Software runs steps 2–5 on files (`FileInspectionSystem.inspect_files`), optionally with hand-marked corners. Two differences:
* there is no capture quality gate (it only warns);
* with fewer images than sides it can give a single-side verdict (option, on by default).

## 4. Configuration that matters

* `main_software/config.py` – cameras (`camera_num`, size, manual exposure/focus, `led` pairing), `LIGHTING`, `LED_SETTLE_S`, GPIO pins, `QUALITY`, `ALIGN`, `MATCH`, fallback thresholds, `FULLSCREEN`/`WINDOW_SIZE`.
  * `ACTIVE_PROFILE` defaults to `"pcb_x"` (the empty template). Select `pcb_x_v5` in Settings or with `--profile`.
* `main_software/models/pcb_x_v5/golden_reference.json` – per side: `thresholds` (t_low 0.25, t_high 0.50), `default_tolerance` (2.0 mm front, 1.5 mm back), components with per-part overrides (T1 2.5, IC1 2.0, JMP02 1.5 mm). Editable in Settings → Tolerances / Golden JSON (validated, backed up).
* `config/settings.json` (git-ignored) – only the whitelisted keys in `config.OVERRIDABLE`.

## 5. Changes made in V6 (this clean-up)

All listed in `CHANGELOG.md`. The only behavioural code change to the inspection is the **Test Software single-side fix** (`inspection/file_inspection.py`). It is a false-PASS bug found during validation, and now has a regression test. Everything else is new code (Hardware Test Software, validation tooling) or moved files and paths. No threshold, tolerance, rule, model or camera/LED setting was changed.

## 6. Open items for the team

1. Run the Hardware Test Software on the Pi: cameras, LEDs, sequence, 8 placements. Record the results in `docs/testing_guide.md` §5.
2. Check the chamber nest colour: the automatic outline search needs a near-white or near-black background (validation W10).
3. Capture real boards (capture list in `evidence/v5_validation/report.md`), retrain as V5.1, and validate on held-out real boards.
4. Decide whether resistor values and diode polarity must be inspected (not implemented).
5. Tune `QUALITY` and `LED_SETTLE_S` on real captures (marked `# TUNE`).
