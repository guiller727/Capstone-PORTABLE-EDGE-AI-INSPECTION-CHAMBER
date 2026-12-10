# Changelog

## V7 – weakness review, always-on USB lighting, hardware-test preparation (2026-12-10)

### Changed (software)
- `main_software/config.py`: `LIGHTING["backend"] = "dummy"`. The current lighting is two USB light bars on their own charger, always on, not connected to the Pi. The `ws2812_spi`/`gpio_mosfet` settings are kept, inactive. With `dummy`, no GPIO/SPI is opened and LED calls in the capture sequence are no-ops.
- `main_software/inspection/decision_engine.py`: `ComponentResult` records the detected box size (`det_w_mm`, `det_h_mm`). **Information only:** no rule uses it; it is evidence for a future partial-visibility rule.
- `hardware_test_software/`:
  - external-lighting mode, selected from config: no LED controls; `ExternalLighting` refuses LED commands; COMBINED CAPTURE test; Lighting checklist (manual, nothing assumed);
  - every captured picture is saved as PNG and read back before a camera counts as working; open/capture durations and the stabilization delay are reported;
  - the orientation test uses the combined capture;
  - the switched-LED tests remain for the inactive backends.

### Added
- Tests:
  - `tests/unit/test_v7_inspection_behaviour.py`: partial-visibility scenarios 1–7 (3 strict `xfail` = wanted but not implemented) and wrong-component handling;
  - `tests/unit/test_v7_image_quality.py`;
  - `tests/integration/test_v7_board_visibility.py`;
  - `tests/hardware/test_v7_external_lighting.py`.
- Validation scenarios A06–A09 (flip + rotation), appended. The earlier 53 results are unchanged.
- Docs:
  - `docs/v5_weakness_review.md` (W1–W11 root causes);
  - `docs/hardware/usb_lighting.md` (arrangement, connection diagram, power checklist, optical validation);
  - `docs/hardware/LED_SYNCHRONIZATION_FUTURE.md` (documentation only);
  - `docs/v5_1_capture_and_comparison_plan.md`;
  - updated handoff, hardware, testing and installation guides, READMEs, V7 addendum to the validation report.

### Unchanged on purpose
- V5 model, NCNN files and checkpoints (SHA-256 verified), golden references, tolerances, thresholds, class mappings, decision rules, camera configuration, Main/Test Software UI. No retraining.

## V6 – repository clean-up, V5 validation, Hardware Test Software (2026-12-10)

### Repository (moved, nothing deleted)
- `pcbx_inspection/` → `main_software/` (Main Software + shared core). `test_program.py`, `gui/test_interface.py`, run scripts, `requirements_pc.txt` → `test_software/`. `tests/` → `tests/unit|integration|hardware|validation`.
- `v3_work/`, `v4_work/`, `v5_work/` → `training/history/v3|v4|v5/`. Their weights (V4/V5 final + fold checkpoints, V3 public best/last; the `.pt` files were missing from the previous upload) → `training/checkpoints/` with SHA256SUMS (verified).
- `v5_work/test_images` → `dummy_dataset/real/` (2 real photos) and `dummy_dataset/synthetic/v5_edited/`. Old docs → `docs/history/`; screenshots → `docs/images/`.
- Removed only duplicates: the root copies of `V5_PCBX_*.md` (identical to the copies in `docs/`). `SESSION_PROGRESS*.md` → `docs/history/`.
- New: `LICENSE` (MIT), `.gitattributes` (Git LFS for `*.pt`, `*.ncnn.bin`, dataset images), rewritten `.gitignore`, root `requirements.txt`, `pytest.ini`.
- Paths updated: Test Software launcher (imports `../main_software`, file arguments made absolute), `install_pi.sh`, `deploy/*`, training scripts (`train_v4/5.py`, dataset builders' `--public` default no longer points to a build-machine path), notebook/export text.

### Fix (found by validation)
- `main_software/inspection/file_inspection.py`: the Test Software's single-side verdict was also applied when **two** images were given and one could not be used (e.g. board not found), so a board could PASS on one side only. Now it is applied only when fewer images than sides are selected. Regression test `tests/integration/test_v3_test_program.py::test_two_files_one_unusable_is_not_a_single_side_pass`.

### New
- `hardware_test_software/`: camera 0/1, both-camera, LED 0/1, full LED + camera sequence, four-orientation test. Window for 800x400, console mode, `--simulate`. Mapping read from `config.py`; LEDs can never be on together (`SafeLeds`). Tests: `tests/hardware/` (+ physical tests behind `PCBX_PHYSICAL=1`).
- V5 validation: `dummy_dataset/scenarios/` (53 scenarios, expected results written first), generator `dummy_dataset/tools/`, runner `tests/validation/`, results `evidence/v5_validation/`, regression `tests/integration/test_v6_scenario_regression.py`.
- Documentation rewritten from the code: `README.md`, `docs/*.md` (overview, architecture, installation, inspection logic, hardware, training, testing, technical handoff), folder READMEs.

### Unchanged on purpose
- V5 model and NCNN files, golden references, thresholds, tolerances, decision rules, camera/LED/GPIO configuration, GUI layout. No V5.1 was trained (reasons in `evidence/v5_validation/report.md`).

## UI readability for the 7-inch Waveshare HDMI LCD (B), code 10829 (visual only)

- New `pcbx_inspection/gui/theme.py`: text sizes in pixels, in three steps chosen from the window height (800x400/800x480, 1024x600, 1920x1080). Same font families and weights as before (DejaVu Sans; DejaVu Sans Mono in the Settings editors). At 800x400: title 19 px, PASS/FAIL/REVIEW 28, START 27, INSPECT IMAGE 21, side headers 14, findings list and details 13, counts 14, buttons 14, Select image(s) 15, small info 11.
- `gui/interface.py`, `gui/test_interface.py`, `gui/corner_dialog.py`: font values replaced by the theme sizes; on small screens a few list rows / detail lines / paddings are reduced so every control stays on screen; long side-header and footer text clips instead of widening the window; the Test Program status text is shortened so the TEST PROGRAM label stays visible; SIDE column 6 px wider so "FRONT" fits (same total width).
- `gui/settings_window.py`, `gui/history_window.py`: window size limited to the screen; the Tolerances list and Golden JSON editor can shrink so their buttons stay visible at 800x400.
- No buttons, callbacks, colours, layout order, models, inference, thresholds, tolerances, golden references, camera or file-selection code changed. Tests: 65 passed + 2 skipped (no Tk), 67 passed (with Tk) — same as before. Screenshots: `ui_preview_v2/`.

## V5 — JMP02 jumper + model update

Details: `docs/V5_PCBX_JMP02_AND_MODEL_IMPROVEMENT.md`; capture/annotation guide: `docs/V5_PCBX_IMAGE_CAPTURE_AND_ANNOTATION_GUIDE.md`.

### New
- `training/pcbx_v5/` — 13-class annotations (9 back boxes tightened, JMP02 added, review log), Label Studio review config/tasks, `build_v5_dataset.py` (jumper class + focus crops), `train_v5.py`, `eval_pcbx.py`.
- `pcbx_inspection/models/pcb_x_v5/` — V5 NCNN model, class_map, golden reference with JMP02 (tolerance 1.5 mm).
- `v5_work/` — weights, runs (incl. the discarded leaky fold run, labeled), evaluations, test images, Test Program records.
- `tests/test_v5_jumper.py` (7 tests).

### Modified
- `test_program.py` — default profile pcb_x_v5, else pcb_x_v4.

### Unchanged on purpose
- Thresholds, tolerances (except the new jumper entry), matching/decision code, GUI, `main.py` default profile, V3/V4 profiles and weights.

## V4 — PCB X-specific dataset and model

Details and all measurements: `docs/V4_PCBX_DATASET_AND_RETRAINING.md`; capture plan: `docs/V4_PCBX_IMAGE_CAPTURE_PLAN.md`.

### New
- `training/pcbx_v4/` — PCB X annotations (36 boxes, 12 classes), Label Studio config + pre-filled review tasks, `build_v4_dataset.py` (capture-id split, 2-fold spatial hold-out, realistic augmentation, public-data merge), `train_v4.py`, `eval_pcbx.py` (component-level PCB X evaluation).
- `pcbx_inspection/models/pcb_x_v4/` — V4 profile: 12-class YOLO26n NCNN for both sides via per-side class_map; golden reference from the reviewed annotations.
- `v4_work/` — weights (final, fold A, fold B), runs, evaluations, test images, Test Program results.
- `tests/test_v4_pcbx.py` (4 tests).

### Modified
- `test_program.py` — defaults to `pcb_x_v4` when installed (`--profile` still overrides).

### Unchanged on purpose
- Decision rules, thresholds, tolerances, golden-matching code, GUI, `main.py` default profile, V3 demo profile and weights.

## V3 — public-dataset model, NCNN integration, Test Program

Details and all measured results: `docs/V3_DATASETS_MODEL_AND_TEST_PROGRAM.md`.

### New
- `pcbx_inspection/test_program.py`, `inspection/file_inspection.py`, `gui/test_interface.py`, `gui/corner_dialog.py`, `run_test_program.sh/.bat`, `requirements_pc.txt` — Test Program: same window and pipeline as `main.py`, images from the file manager, hand-marked corners when the outline is not found, records in `logs/test_program/`.
- `training/public_data/` — `prepare_public_dataset.py` (standardize + tile + split), `evaluate_mapped.py` (P/R/mAP/confusion/speed for any model via class map), `check_ncnn_parity.py`.
- `models/pcb_x_public_demo/` — DEMO profile built from two phone photos, with the trained YOLO26n NCNN model.
- `v3_work/` — weights (`best.pt`, `last.pt`, SHA-256), training config/logs/plots, evaluation JSON, test images (incl. digitally EDITED defect images), Test Program results.
- Tests: `tests/test_v3_test_program.py` (15), `tests/test_v3_gui_test_program.py` (1).

### Modified (additive, V2 behaviour unchanged without `class_map`)
- `vision/component_detection.py`, `inspection/profile.py`, `inspection/runner.py` — optional `class_map` in metadata.json.
- `inspection/decision_engine.py` — `NOT_CHECKED` status, rule R10 (REVIEW, never FAIL; a side with unchecked parts cannot PASS).
- `gui/overlay.py`, `gui/interface.py` — NOT_CHECKED display.
- `tools/check_profile.py`, `tools/benchmark.py`, `tools/build_golden_reference.py` — class_map aware; `tools/build_board_profile.py` — `--corners`.

## V2 — two Camera Module 3, PCB identification, profiles, tolerance UI

Base: the V1 `PCBX_Capstone_Package.zip`. Capstone title, objectives, scope,
golden-reference approach and PASS / FAIL / REVIEW classification unchanged.
Full explanation: `docs/01_V2_Evaluation_and_Changes.md` (§4 lists every module).

### Hardware
- Cameras: **2 × Raspberry Pi Camera Module 3 Standard** (CAM0 lower, CAM1 upper). EMEET/Arducam dropped; USB-webcam code kept as optional fallback.
- Storage: 32 GB high-endurance microSD evaluated as sufficient.
- Wiring, GPIO, LEDs, buttons: unchanged. Docs updated (cable type and orientation, camera tests).

### New
- `vision/identification.py` — FRONT/BACK identification from printed markings (front first), 0/180° decision, optional barcode marker, whole-board fallback; unknown/ambiguous → REVIEW.
- `inspection/profile.py` + `models/pcb_x/` — PCB profile folder (metadata, golden reference, board profile, `top/` and `bottom/` models; NCNN preferred, `.pt` fallback).
- Dual mode (one insertion, flipped insertion handled automatically) and flip mode (one camera, prompt, same-side detection, FINISH).
- GUI: Settings window (profile/model status, inspection settings, tolerance editor, golden JSON editor, restore backup), History window (HTML report, CSV export), live preview, side info, flagged-parts table, NOT READY list.
- `config/settings.json` — GUI-editable, validated settings.
- `storage/report.py` — HTML inspection report.
- `tools/check_profile.py` — deployment check incl. sample inference.
- Tests: `tests/test_v2_scenarios.py` (15 required cases + extras), `tests/test_gui_smoke.py`.
- Docs: `01_V2_Evaluation_and_Changes`, `PCB_IDENTIFICATION_AND_ORIENTATION`, `GOLDEN_REFERENCE_AND_TOLERANCES`, `DATASET_LABELING`, `MODEL_TRAINING`, `MODEL_INTEGRATION`, `TROUBLESHOOTING`.

### Modified
- Cameras renamed by position (`upper`/`lower`); one aligner per camera that knows both sides.
- Golden reference schema v2: both sides in one file, thresholds per side, default/class/component tolerances incl. X/Y, `required` flag, validation, atomic save with backups and revision; revision + hash recorded in every result.
- Decision engine: per-axis tolerance, optional parts, R9 ambiguous match, S2 side-level REVIEW reasons (side not identified, orientation ambiguous, capture unusable, model missing, conflicting identification).
- Runner never crashes on missing camera/model/golden — collects problems (NOT READY).
- Model loading validated (exists, loads, class list equals profile).
- Front class list: + `film_capacitor`, + `ceramic_capacitor`, − `terminal_block` (matches the real board; **confirm with your adviser**).
- `capture_dataset.py` sorts images by identified side; `build_board_profile.py` creates identification markers; `build_golden_reference.py` writes into the profile with safe save; `export.py --profile-dir` installs trained models; notebook packages in profile layout.
- Result CSV: new columns (cameras, mode, profile, golden revision/hash, notes); an existing V1 CSV is kept as `results_v1.csv`.

### Removed
- `references/examples/` (V1 per-side formats) → replaced by `models/pcb_x/*.example.json`.
- `tests/test_alignment_synthetic.py` → replaced by the V2 scenario tests (same scenarios plus 90°, barcode, flipped).

### Not included on purpose
- No trained model, no real golden reference, no real board profile: they must be created from your own PCB X images (`*.example.json` show the format with rough positions).

## V1
Initial package: Raspberry Pi application, training workflow, hardware/testing documentation.
