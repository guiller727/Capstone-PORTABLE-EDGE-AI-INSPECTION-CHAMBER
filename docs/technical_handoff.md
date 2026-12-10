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

## 1. State of the project (V7, December 2026)

| Area | State |
|---|---|
| Software (all three programs) | Complete. Automated tests pass on a PC (Linux, Python 3.12/3.13). |
| Model | **V5**, YOLO26n, 13 classes, NCNN, unchanged (SHA-256 verified). Trained on **one photo per side** of one board. Held-out accuracy 17/37 parts. **V5.1 not trained** (plan: `v5_1_capture_and_comparison_plan.md`). |
| Inspection pipeline | Validated with 57 **digitally simulated** scenarios in both applications (`evidence/v5_validation/`). Main and Test agree on 56/57. Weakness analysis: `v5_weakness_review.md`. |
| Lighting | **Current prototype:** 2 USB light bars on their own charger, always on, `LIGHTING` backend `dummy` (`hardware/usb_lighting.md`). Not built or tested yet. |
| Physical hardware | **Not tested.** No Pi, camera, light-bar or LCD test has been run. |

### 1.1 What is verified, and how

| Level | What |
|---|---|
| 1. Implemented and verified in software (automated tests) | rules R1–R10 / S1–S2, matching, quality gate behaviour, single-side fix, dummy lighting (no LED hardware touched, 0 LED commands), Hardware Test logic, UI fits 800 × 400 |
| 2. Tested with simulation | V5 on 57 simulated scenarios (edited photos + simulated chamber captures); Main Software capture path with `file` cameras; Hardware Test with simulated cameras (`--simulate`) |
| 3. Tested with actual captured images | only the two real phone photos (the V5 training images): good board PASS, which is training fit, not accuracy |
| 4. Tested on physical Raspberry Pi hardware | **nothing yet** |
| 5. Proposed future features (not implemented) | sequential LED–camera synchronisation (`hardware/LED_SYNCHRONIZATION_FUTURE.md`); partial-visibility size rule; board-region quality gate (`v5_weakness_review.md` §2, §3); real-board validation manifest (`v5_1_capture_and_comparison_plan.md` §5) |
| 6. Still requires validation | cameras and numbering on the Pi; optical validation with both lights on; `QUALITY`/exposure/focus calibration; tray contrast; inference time on the Pi; model accuracy on new boards |

## 2. Directory tree (important files only)

```text
main_software/                      MAIN SOFTWARE + shared core (run from anywhere; main.py chdirs here)
  main.py                           entry point: --simulate --windowed --mode dual|flip --profile NAME
  config.py                         ALL hardware/pipeline settings (cameras, LEDs, GPIO, thresholds); # TUNE lines
  config/settings.example.json      GUI-editable overrides (real file settings.json is git-ignored)
  run_pcbx.sh  install_pi.sh  deploy/   Pi launcher (auto-restart), one-time installer, autostart/systemd files
  camera/        base.py, picam_camera.py (Picamera2/CSI), uvc_camera.py (USB fallback), file_camera.py (images)
  lighting/      led_controller.py: dummy (CURRENT: external USB bars), ws2812_spi, gpio_mosfet (inactive)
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
  hwtest/hardware.py                camera mapping from config; ExternalLighting (current, no LED commands),
                                    SafeLeds (switched alternative, never both on); Rig
  hwtest/procedures.py              camera, both-cameras, combined capture, lighting checklist, orientation;
                                    LED / full-sequence tests (switched alternative only)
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
docs/              this documentation; hardware/ (usb_lighting.md, LED_SYNCHRONIZATION_FUTURE.md);
                   v5_weakness_review.md; v5_1_capture_and_comparison_plan.md; images/; history/ (V2-V5)
```

## 3. Data flow of one inspection (Main Software, dual mode)

`gui/interface.py` START → worker thread → `InspectionSystem.inspect()`:
1. For `CAMERA_ORDER` ("upper", then "lower"):
   * `capture(cam)`: `leds.light()` (a no-op with the current `dummy` lighting; the USB bars are always on) → `LED_SETTLE_S` stabilization delay → flush frames → grab → `leds.all_off()` (no-op);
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

## 5. Changes

**V6:** repository clean-up, documentation, validation tooling, Hardware Test Software, the Test Software single-side fix (see `CHANGELOG.md`).

**V7 (this revision):**
* `config.py`: `LIGHTING["backend"] = "dummy"` for the always-on USB bars (the other backends' settings kept, inactive).
* `inspection/decision_engine.py`: the detected box size (`det_w_mm`, `det_h_mm`) is recorded in every result. Information only, **no rule uses it**.
* Hardware Test Software: external-lighting mode (no LED controls; combined capture; lighting checklist; save-and-read-back of every picture; timing diagnostics).
* New tests: partial visibility, wrong component, quality gate, board visibility, external lighting.
* 4 new flip + rotation scenarios.

No threshold, tolerance, class mapping, golden reference, rule or model was changed.

## 6. Open items for the team

1. Buy the light bars and charger; fill in the power table P1–P10 (`hardware/usb_lighting.md` §3).
2. Run the Hardware Test Software on the Pi: Camera 0/1, Both cameras, Combined capture, Lighting checklist, Orientation test (`testing_guide.md` §4). Record the results.
3. Optical validation O1–O10 with both lights on; decide whether the lighting is acceptable.
4. Calibrate focus, exposure and the `QUALITY` limits (`v5_weakness_review.md` §3.4); check the tray contrast.
5. Capture real boards per `v5_1_capture_and_comparison_plan.md`, split by board, then train and compare V5.1. Keep V5.
6. Decide whether resistor values / diode polarity must be inspected (W9).
7. Until V5.1: check **D7** and look for **loose small parts** by eye (W1, W2: known false PASS cases).
