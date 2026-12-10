# V5 weakness review (W1–W11): causes, categories, actions

Basis:
* `evidence/v5_validation/report.md` (53 simulated scenarios, both applications);
* the source code;
* new measurements made for this review (box sizes, quality gate, decision rules), turned into regression tests:
  * `tests/unit/test_v7_inspection_behaviour.py`
  * `tests/unit/test_v7_image_quality.py`
  * `tests/integration/test_v7_board_visibility.py`

**No model was retrained.** No threshold, tolerance or rule was changed. The only code change in the inspection path is information-only: the detected box size (`det_w_mm`, `det_h_mm`) is now recorded in every result (§2).

**Evidence limits:** all measurements come from ONE physical good board (its two training photos, plus simulated edits and simulated chamber captures of them). They are good enough to find causes. They are **not** good enough to set new thresholds.

## 1. Summary table (false PASS first)

| W | Weakness (Main SW) | Root cause | Category | Fixable without retraining? | Recommended action |
|---|---|---|---|---|---|
| **W1** | **Missing D7 → false PASS** | V5 detects "D7" from the empty footprint: silkscreen outline and pads, conf 0.62–0.74. Trained on one photo, so the model learned the position's appearance, not the part. Matching and rules behave correctly. | YOLO model | **No.** A rule cannot tell an empty footprint from a part if the model reports a confident diode. | Real captures with D7 removed, plus more D7 examples, then V5.1 (capture list §7). Until then: **manual check of D7** in the operator procedure. |
| **W2** | **Extra tiny resistor (R9 size) → false PASS**; moved small parts → MISSING instead of MISPLACED | The model does not detect small parts away from trained positions. Larger extras (R1, D5 copies) are detected → EXTRA → REVIEW (rule R7 works). | YOLO model (small-object generalisation) | No | Real captures with loose 0805/1206 resistors at several places; V5.1. |
| **W6** | **Dark image (30 %) → PASS** | `check_quality()` (`vision/quality.py`) measures the **central 60 % of the whole frame**. A bright tray raises the mean (46 > `min_mean` 40), although the same board alone is rejected (mean 23, test `test_bright_background_can_hide_a_dark_board`). All parts were still detected with conf ≥ 0.5 after CLAHE, so this PASS was not wrong for that board, but it was based on a gate that did not look at the board. | Image-quality checking | Partly: the method can change, the thresholds cannot (they need real captures). | Proposal §3: measure quality on the board **canvas** after alignment. Calibrate `QUALITY` on real chamber captures (§3.3). Unchanged for now. |
| **W5** | **Partly hidden part:** half-taped IC1 → **PASS**; half-hidden JMP02 → FAIL (MISPLACED) instead of REVIEW | `evaluate_side()` (`inspection/decision_engine.py`) compares the box **centre, class and confidence only**. The detected size is never compared with the golden `w_mm`/`h_mm`. JMP02: visible box 51–53 % of the golden height, centre 3.1 mm off → MISPLACED. IC1: the model still draws the **full** IC box (108–115 % of golden size) under the tape. | Tolerance/localisation logic (JMP02); YOLO model (IC1) | JMP02 type: yes in principle (size rule), but **no safe threshold yet**. IC1 type: no (model). | §2: proposed rule documented, behaviour unchanged, detected size now recorded, 3 `xfail` tests mark the wanted behaviour. |
| W3 | R9 confidence fragile (0.73 good, 0.32 after a 1 mm shift) → false REVIEW (safe) | Small-object limit: R9 ≈ 16 × 18 px at 10 px/mm, one training example | YOLO model | No | More R9-size examples; optionally a higher canvas resolution in a future profile (needs retraining). |
| W4 | Small-resistor shift measured 15–20 % short (1.8 → 1.56 mm) | Localisation pulled toward the trained position (the box follows the pads left behind) | YOLO model (localisation) | No (tolerance logic is correct: conversion error ≤ 0.33 mm) | Shifted-part examples in V5.1 data; re-measure with `tests/validation`. Do not widen or tighten tolerances to compensate. |
| W7 | Wrong part reported as MISSING (D01) or UNCERTAIN (D03), seldom WRONG_TYPE | The **model** gives no detection ≥ t_low (→ R1 MISSING) or a low-confidence class (→ R2 UNCERTAIN, checked before R3 on purpose). Matching is correct: the 2.0 class penalty and the 3 × tol gate pair a confident wrong class with its position (tests `test_*_wrong_type`). | YOLO model | No; the rules are right not to call an uncertain detection WRONG_TYPE | Wrong-part examples in V5.1 data. The verdict is already safe (FAIL or REVIEW). |
| W8 | Test Software inspects blurred files (FAIL instead of REVIEW) | `FileInspectionSystem` only warns about quality. By design it inspects any chosen file. | Application behaviour | Yes (a design decision) | Keep (the tool must be able to inspect any file). The warning is shown. Documented as a known difference. |
| W9 | Resistor value / marking and diode polarity not inspected | Not implemented: the model detects classes only; the golden reference has no polarity | Requirement gap | No | Team decision (§7). Would need OCR or per-value classes and polarity annotations. |
| W10 | Outline search fails on mid-grey / coloured trays (Side A) | `vision/board_alignment.py` outline (Otsu threshold) needs strong contrast | Board localisation / hardware | Hardware choice | Near-white or near-black nest; verify in the chamber (hardware checklist). |
| W11 | Test Software single-side false PASS | Bug in `file_inspection.py` | Application behaviour | **Fixed in V6** + regression test | – |

**False-PASS cases, in priority order:**
* **W1, W2:** model; need real data.
* **W6:** quality-gate method; needs real captures to calibrate.
* **W5 (IC1):** model.

None of them can be fixed safely today by changing a threshold. Lowering `t_high` or tightening tolerances would not catch them and would add false FAILs.

## 2. Partial visibility (Phase 2)

**Current logic** (`decision_engine.evaluate_side`):
* match by centre distance (`hungarian_match`);
* then R2 confidence → R3 class → R4 centre offset vs `tol_mm` (or `tol_x/tol_y`);
* the detected `w_mm/h_mm` are computed (`vision/coordinate_extraction.Observed`) but **not used**.

**Measured** (V5, real photo + simulated chamber captures):

| Case | Detected / golden width | Detected / golden height | Result today |
|---|---|---|---|
| Good board, 37 parts × 6 images (222 boxes, **one physical board**) | 0.89 – 1.16 | 0.90 – 1.09 | OK (area 0.91 – 1.17) |
| JMP02 upper half hidden (H04) | 1.18 | **0.51 – 0.53** | MISPLACED, offset 3.1 mm → FAIL |
| IC1 half under tape (H03) | 1.14 – 1.15 | 1.08 – 1.09 | OK → PASS |
| C11 low contrast (H05) | 1.23 – 1.52 | 1.13 – 1.21 | OK |

**Proposed rule (not implemented).** If the detected box is much **smaller** than the golden box (area ratio below a limit) and lies inside the golden footprint (± tolerance), the result is UNCERTAIN → REVIEW instead of OK or MISPLACED. A full-size box outside tolerance stays MISPLACED (FAIL), so a real position defect is never turned into REVIEW.

**Why not implemented:**
* the only "good" distribution is one board in its training photos;
* the limit (somewhere between 0.53 and 0.91) cannot be justified from that;
* larger-than-golden boxes occur on good parts, so only "smaller" may be used;
* it would not catch the IC1 case at all.

**To implement later:**
1. Collect ≥ 10 good boards and real partly-covered parts with the chamber.
2. Read `det_w_mm/det_h_mm` from `result.json`.
3. Set the limit below the smallest good ratio with a margin.
4. Implement, and turn the three `xfail` tests into normal tests.

**Tests:** `tests/unit/test_v7_inspection_behaviour.py`, scenarios 1–7 (fully visible, slightly covered, significantly covered, incomplete box, smaller box at the right centre, wrong position, wrong size at the right place).

## 3. Image quality (Phase 3)

### 3.1 What exists

`check_quality()` runs on every capture in the Main Software (3 attempts, then the side is REVIEW "capture unusable"). It measures on the central 60 % of the frame:

| Check | Parameter (config.QUALITY, TUNE) |
|---|---|
| Sharpness (variance of Laplacian, image scaled to 800 px width) | `min_sharpness` 60 |
| Mean brightness | `min_mean` 40, `max_mean` 215 |
| Over-exposure (pixels ≥ 250) | `max_saturated_frac` 0.02 |

**Not checked:** contrast, uneven illumination, board-only exposure, glare spots.

**Other protections downstream** (both programs):
* board not found → NO_BOARD;
* side not identified / orientation ambiguous → S2 REVIEW;
* fiducials not found → S1 REVIEW;
* low detection confidence → R2 REVIEW.

### 3.2 Test cases (real back photo; `tests/unit/test_v7_image_quality.py`, `tests/integration/test_v7_board_visibility.py`)

| # | Case | Gate today | Pipeline result | Status |
|---|---|---|---|---|
| 1 | Normal | pass (sharpness 610, mean 78) | PASS | ✅ |
| 2 | Dark 30 % | **rejected** (mean 23, sharpness 56) | REVIEW in Main SW | ✅ on the board image; ❌ when a bright tray fills the frame (W6) |
| 3 | Over-exposed ×2.5 | rejected (13.9 % saturated) | REVIEW | ✅ |
| 4 | Blurry σ 3 | rejected (sharpness 18) | REVIEW (Main SW) | ✅ |
| 5 | Uneven light 25→100 % | **passes** | depends on detections | gap: needs real captures |
| 6 | Low contrast 35 % | **passes** (sharpness 76) | depends on detections | gap: needs real captures |
| 7 | Half of the PCB covered | – | FAIL / REVIEW (never PASS) | ✅ |
| 8 | No identifiable PCB | – | NO_BOARD / REVIEW (never PASS) | ✅ |

### 3.3 Which parameters need what

| Parameter | Can be checked with the available images | Needs real Pi camera captures | Needs the final lighting + camera calibration |
|---|---|---|---|
| Gate logic (does dark / blurred / saturated get rejected) | ✅ done (tests) | | |
| `min_sharpness`, `min_mean`, `max_mean`, `max_saturated_frac` values | | ✅ | ✅ |
| Board-region quality (proposal) | method only | ✅ | ✅ |
| Contrast / uniformity limits | | ✅ | ✅ |
| Camera `ExposureTime`, `AnalogueGain`, `ColourGains`, `LensPosition` | | ✅ | ✅ |

### 3.4 Calibration procedure (on the Pi, final chamber, both light bars on)

1. Set focus (`LensPosition`) and exposure so a good board is sharp and not clipped. Use the Hardware Test **Camera 0 / Camera 1** stills.
2. Capture ≥ 20 good-board images per camera: 4 orientations, both faces, several boards. Record `sharpness`, `mean`, `saturated_frac` (they appear in the Hardware Test results and in the Main Software log).
3. Capture deliberately bad images:
   * lens defocused;
   * one light bar unplugged;
   * a hand partly over the board;
   * exposure ×0.5 and ×2.
4. Choose each limit between the worst good and the best bad value, with a margin, and write the numbers and the reason into `config.py` and the testing record.
5. Re-run the V5 validation (`tests/validation`) and the Hardware Test; confirm no good image is rejected.
6. Only then decide whether a board-region check (W6 proposal) is still needed.

## 4. Wrong-component handling (Phase 4)

| Example | Where it is decided | Behaviour (test) | Origin of the V5 problem |
|---|---|---|---|
| Resistor where a capacitor is expected | R3 | WRONG_TYPE → FAIL (`test_resistor_where_capacitor_expected_is_wrong_type`) | – |
| Capacitor where a resistor is expected | R3 | WRONG_TYPE → FAIL | D01: V5 produced **no** detection ≥ 0.25 → MISSING (still FAIL) – model |
| Diode where a resistor is expected | R3 if conf ≥ 0.50, else R2 | WRONG_TYPE / UNCERTAIN | D03: V5 said "resistor 0.33" → REVIEW – model |
| Correct part at the wrong position | R4 inside the gate; R1 + R7 outside | MISPLACED / MISSING + EXTRA | small parts often not detected away from the trained place – model |
| Extra part | R7 (≥ t_high) / R8 (< t_high) | EXTRA → REVIEW / NOISE logged | tiny extras not detected – model |
| Part not detected at all | R1 | MISSING → FAIL | – |
| Duplicate box | R6 (IoU ≥ 0.45) | ignored | – |

**Conclusion:** the matching and rules are consistent with the project's rules. An uncertain detection is never called WRONG_TYPE (by design). The weak WRONG_TYPE reporting comes from the model. No change is safe or needed without new data.

## 5. Related documents

* `hardware/usb_lighting.md` – lighting hardware, power, optical validation
* `hardware/LED_SYNCHRONIZATION_FUTURE.md`
* `v5_1_capture_and_comparison_plan.md`
