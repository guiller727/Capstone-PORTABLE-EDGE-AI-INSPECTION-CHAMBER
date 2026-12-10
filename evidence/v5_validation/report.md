# V5 inspection validation (Test Software and Main Software)

Date: 2026-12-10. Model: V5 (`main_software/models/pcb_x_v5`, YOLO26n, 13 classes, NCNN). Thresholds, tolerances and rules unchanged (t_low 0.25, t_high 0.50; tolerance 2.0 mm front / 1.5 mm back, T1 2.5 mm, IC1 2.0 mm, JMP02 1.5 mm).

## Read this first: what these results can and cannot show

* **Only two real photos exist** (one per side of one good board), and they are the **V5 training images**. A PASS on them is training fit, not accuracy.
* **Every defect image is digitally simulated** (`dummy_dataset/tools/scenario_lib.py`): parts painted out, moved, swapped, blurred and so on, on those same two photos. They test the **pipeline** (alignment, coordinates, matching, rules, both applications). They are **not** physical defect samples and **not** evidence of real-world model accuracy.
* **"Chamber" images are simulated too**: the board pixels of the photo placed on a plain near-white background at the camera's 2304 × 1296 resolution, in four orientations. No image from the real chamber cameras exists yet.
* No Raspberry Pi, camera or LED was used. The Main Software ran its **real capture path** (`InspectionSystem.inspect`, dual mode, quality gate and retries active) with the config's `file` camera backend and `dummy` LED backend. It did not run with `--simulate`.

## How it was run

* `dummy_dataset/scenarios/scenarios.py`: 53 boards. Each has a FRONT and a BACK image and an **expected result written before running**, from the documented rules (R1–R10, S1–S2). Where the project requirement asks for more than the system checks, the gap is written down too (`requirement`).
* `dummy_dataset/tools/make_scenarios.py` generates the images deterministically. `manifest.json` lists every scenario and the SHA-256 of every image.
* `tests/validation/run_v5_validation.py` does three runs per board:
  * **TS-photo:** Test Software on the edited photos, with hand-marked corners.
  * **TS-chamber:** Test Software on the simulated chamber captures, with automatic board outline.
  * **MAIN:** Main Software capture path on the same chamber captures.
* Raw results: `results.json`. Full table: `results_table.md`. Annotated overlays: `overlays/`.

## Summary

| | Test SW (photo) | Test SW (chamber) | Main SW |
|---|---|---|---|
| runs | 48* | 53 | 53 |
| correct (verdict and reason) | 33 | 37 | 38 |
| correct verdict, different reason | 4 | 5 | 5 |
| REVIEW where FAIL was expected (safe) | 2 | 1 | 1 |
| **false PASS** | **6** | **6** | **6** |
| **false FAIL** | 3 | 3 | 2 |
| other | 0 | 1 | 1 |

\*53 scenarios. The four orientation/flip scenarios (A02–A05) and the camera-failure scenario (H07) have no photo run: they only exist as chamber captures.

**Main vs Test Software on identical images: 52 of 53 runs agree.** The only difference is H01 (blurred capture). The Main Software's capture quality gate rejects the image, so that side is REVIEW. The Test Software has no quality gate (it shows a warning note), so it inspects the blurred image and FAILs it. This is a documented design difference, not a bug: the Test Software is a tool for checking chosen files.

## Results by requirement group

The table matches the one in the task. Every scenario is in `results_table.md`.

| Scenario | Expected | Actual (Main = Test chamber) | Correct? |
|---|---|---|---|
| Good Side A + Side B, 0° (A01) | PASS | PASS | ✅ (training image) |
| Good board 90° / 180° / 270° / flipped insertion (A02–A05) | PASS | PASS, PASS, PASS, PASS | ✅ |
| Missing resistor R1 / R4 / R9 / RSENSE / RFB2 (B01–B05) | FAIL | FAIL (each reported MISSING) | ✅ |
| Missing capacitor C8 / C4 / C3 / C13 (B06, B07, B11, B13) | FAIL | FAIL | ✅ |
| Missing diode D5 (B08) | FAIL | FAIL | ✅ |
| **Missing diode D7 (B09)** | FAIL | **PASS** | ❌ **false PASS** (see W1) |
| Missing IC1 / VAR1 (B10, B12) | FAIL | FAIL | ✅ |
| Missing jumper JMP02 (B14) | FAIL | FAIL | ✅ |
| Wrong component at R1 / C8 (D01, D02) | FAIL | FAIL (D01 reported MISSING, not WRONG_TYPE) | ✅ verdict |
| Wrong component at R10 (D03) | FAIL | REVIEW (R10 UNCERTAIN 0.33) | ⚠️ safe |
| Wrong component at D5 (D04) | FAIL | FAIL (photo run: REVIEW) | ✅ verdict |
| Resistor off its pads / capacitor on another position (C01, C02) | FAIL | FAIL | ✅ |
| Outside tolerance R1 +1.8 / +3.0 mm, C3 +3.0 mm, R9 +2.5 mm (E04, E05, E10, E07) | FAIL | FAIL | ✅ |
| Inside tolerance R1 +0.5 / +1.0, C3 +1.0 (E01, E02, E08) | PASS | PASS | ✅ |
| At the tolerance boundary R1 1.5 mm / C3 2.0 mm (E03, E09) | by measured offset | PASS (measured 1.17–1.22 / 1.82–1.89 mm) | ✅ by rule (see W4) |
| R9 +1.0 mm, inside (E06) | PASS | REVIEW (R9 confidence 0.32) | ❌ false REVIEW (photo run PASS) |
| Combined defects (G01–G06) | FAIL | FAIL, FAIL, FAIL, FAIL, FAIL, FAIL | ✅ (FAIL wins over REVIEW) |
| Blurred image (H01) | REVIEW | Main REVIEW (quality gate); Test SW FAIL | ✅ Main / ❌ Test SW |
| Dark image, 30 % exposure (H02) | REVIEW | PASS | ❌ (see W6) |
| Part partly covered (H03 IC1 tape, H04 JMP02 half) | REVIEW | PASS / **FAIL** | ❌ (see W5) |
| Low contrast C11 (H05) | REVIEW or confident PASS | PASS (C11 0.70+) | acceptable (pre-written note) |
| Orientation markers hidden (H06) | REVIEW | PASS, identified by the whole-board template fallback | acceptable (pre-written note) |
| Incomplete inspection: lower camera fails (H07) | REVIEW | REVIEW (S2 capture unusable) | ✅ |
| Unsupported classes, V3 public profile (H08) | REVIEW | FAIL | front side correct (15 parts NOT_CHECKED → REVIEW); back FAIL because the V3 model misses parts it should know |
| Extra resistor beside R9 (F01) | REVIEW | **PASS** | ❌ **false PASS** (see W2) |
| R3 / R4 swapped, same package (C03) | PASS by design | PASS | ⚠️ requirement gap: values are not read |
| D5 reversed polarity (C04) | PASS by design | PASS | ⚠️ requirement gap: polarity not inspected |

## Measurements

**Coordinate conversion (applied shift vs measured shift, relative to the same part on the good board):** 54 measurements. Mean absolute error 0.09 mm, maximum 0.33 mm. Pixel-to-mm conversion, alignment and fiducial refinement are correct.

**Localization on the good board (TS-photo):** worst-case centre offset per class: resistor 0.12 mm, smd_capacitor 0.08 mm, diode 0.09 mm, ic8 0.11 mm, jumper 0.05 mm, all others ≤ 0.21 mm. Lowest confidence: resistor 0.73–0.77 (R9), smd_capacitor 0.73.

**Diagnostic experiments** (run after the scenarios, to find causes; images not kept):

| Experiment | Result |
|---|---|
| D7 body painted plain board-green (pads and outline kept) | still detected as D7, 0.62 → PASS |
| Same for D5, R1 | MISSING → FAIL (correct) |
| Extra copy of R1 / D5 on open board | EXTRA → REVIEW (correct) |
| Extra copy of R9 (1.6 × 1.8 mm) on open board | not detected → PASS |

## Weaknesses found, and their causes

| # | Weakness | Cause (investigated) | Effect |
|---|---|---|---|
| W1 | Missing **D7** is not detected | **Too little training data, plus context reliance.** V5 has seen D7 once. It still "finds" D7 when only the silkscreen outline and pads remain. D5 and R1 do not show this. | **False PASS** for a missing D7 |
| W2 | **Small parts away from their trained position** are not detected (extra R9 copy; R10 moved 6 mm; R9 moved 2.5 mm) | **Too little data:** one example per position. The model has learned positions and context more than the part's appearance. Larger parts (R1, D5) do generalize. | Extra small parts → false PASS; misplaced small parts → MISSING instead of MISPLACED (still FAIL) |
| W3 | R9 confidence is fragile (0.73 on the good board; 0.32 after a 1 mm shift) | Small-object detection limit at 10 px/mm (R9 ≈ 16 × 18 px) plus too little data | False REVIEW (safe) |
| W4 | Measured shift of small resistors is 15–20 % shorter than the real shift (1.8 mm → 1.56 mm) | Localization pulled toward the trained position (the box partly follows the pads left behind) | Shifts just above tolerance can PASS. Large parts are accurate (C3 error ≤ 0.12 mm) |
| W5 | Partly hidden parts: tape over half of IC1 → PASS; half of JMP02 hidden → **FAIL (MISPLACED)** instead of REVIEW | **Inspection logic:** rules compare only the box centre, never the box size. A half-visible part has a shifted centre. | False FAIL (JMP02) / PASS on a partly visible part |
| W6 | Dark image (30 % exposure) → PASS | Not an error in itself: all parts were still detected with high confidence after CLAHE. The quality gate's `min_mean` 40 is below the dark frame's mean (46). | Expected REVIEW not given; thresholds are marked TUNE in `config.py` |
| W7 | Wrong part often reported as MISSING (D01) or UNCERTAIN (D03), seldom as WRONG_TYPE | The model rarely recognizes a foreign part at a trained position with confidence | Verdict still FAIL or safe REVIEW |
| W8 | Test Software inspects blurred files (FAIL instead of REVIEW) | By design it only warns about image quality | Test Software only; the Main Software is correct |
| W9 | Value / marking and polarity are not inspected (C03, C04) | Not implemented: the model detects the part class only | Requirement gap |
| W10 | Automatic board outline fails on mid-grey and coloured backgrounds for the **front** side (works on near-white and near-black) | Outline search (`vision/board_alignment.py`, Otsu threshold) and the front side's mixed colours | **Hardware requirement:** the chamber nest must be near-white or near-black. Verify with the Hardware Test Software (orientation test). |
| W11 (fixed) | Test Software: two images given, one unusable → the board could PASS on one side | Bug: the "verdict from the given side(s) only" option also applied when an image was given for both sides | **Fixed** in `inspection/file_inspection.py` (only when fewer images than sides are given) + regression test `test_two_files_one_unusable_is_not_a_single_side_pass` |

Simulation artifacts (not system weaknesses): the chamber renders cut parts that overhang the board edge (C5/C6 offset ≈ 1 mm in chamber runs vs 0.07 mm on the photo). The D04 photo and chamber runs differ because of resampling.

## Phase 4: retrain V5.1?

**Decision: no V5.1 was trained.** The causes of W1–W4 and W7 are the training data (one photo per side; each part seen once, at one position). The only way to add samples now would be synthetic edits of the same two photos. A model trained on them:
* would learn the generator's artifacts (inpainting smears, paste seams);
* could only be validated on more synthetic edits of the same two photos, which is not independent validation;
* would give numbers that look better but are not evidence of real-world improvement, which the task forbids claiming.

W5 is inspection logic. A possible rule ("detected box much smaller than the golden box → REVIEW as partly hidden") is documented in `docs/inspection_logic.md` §8 as a proposal. It is **not implemented**, because its threshold could only be tuned on these synthetic images.

V5 stays the active model and is unchanged. What is needed instead is listed in the capture list below.

## Capture list for the team (needed before V5.1)

Capture with the **chamber cameras** (Hardware Test Software → "Full sequence" saves both images), with the final nest and LEDs. At least **10 good PCB X boards**, each:

1. Both sides, 4 tray orientations (0/90/180/270°), normal and flipped insertion: 16 images per board.
2. Real defect boards (or a sacrificial board you can rework), with each defect photographed before and after:
   * D7 removed; R9 removed; one SMD capacitor (C8 or C4) removed; IC1 removed; JMP02 removed (holes visible);
   * R3/R4 or RFB1/RFB2 swapped (different values) – to decide if value reading is needed;
   * D5 or D7 reversed;
   * a resistor and an SMD capacitor shifted about 1 mm and about 2 mm on their pads (solder only one end);
   * an extra loose 0805 resistor lying on the board in 3 places;
   * IC1 half covered with tape;
   * one board slightly dirty / flux residue.
3. 3 captures per board at LED brightness 0.4 / 0.6 / 0.8, and one with the lens deliberately out of focus (to tune the `QUALITY` limits).
4. Keep 3 good boards and half of the defect images **out of training** as the validation set.

Annotation: use `training/pcbx_v5/label_studio/` (13 classes). Retrain from `training/checkpoints/v5/v5_pcbx_yolo26n.pt` with `training/pcbx_v5/train_v5.py` and call the result V5.1.


---

## V7 addendum (2026-12-10)

* **4 scenarios added** (appended, so the earlier 53 images are byte-identical, per the SHA-256 in `manifest.json`):
  * A06–A08: good board **physically flipped and rotated** 90/180/270°;
  * A09: missing R1 on a flipped + 90° board.
* **Results:** A06–A09 correct in both applications.
  * After a flip, the upper camera's image is identified as Side B (bottom) and inspected against the **back** golden reference, with the rotation corrected (270/180/90). In A09, R1 is reported MISSING.
  * Rotating one side by 180° (A03) and flipping (A05) are handled as different cases, as they should be.
* **Re-run of all 57 scenarios after the V7 changes:** verdicts and part statuses of the original 53 are **identical** to V6. Main vs Test agree on 56/57 (H01 by design).
* **Main Software outcomes (57):** 42 correct, 5 correct verdict with a different reason, 1 safe REVIEW, **6 false PASS (unchanged)**, 2 false FAIL, 1 other.
* **Root-cause review of every weakness, with new regression tests:** `docs/v5_weakness_review.md`.
  * Correction to W6 above: the quality gate measures the **central 60 % of the frame** (background included), not the whole frame.
  * Correction to the stale V6 manifest: C03, G06, H01 and H02 had been regenerated after the V6 harness fixes; `manifest.json` now lists their current checksums.
