# V5.1 preparation: capture checklist, dataset split, V5 vs V5.1 comparison

**V5.1 has NOT been trained.** V5 (`main_software/models/pcb_x_v5`, `training/checkpoints/v5/`) stays the baseline and must not be overwritten. V5.1 goes into a **new** profile folder, e.g. `pcb_x_v5_1`.

## 1. Before capturing

1. The final chamber, cameras and **lighting** must be fixed first. Training images must be taken under exactly the lighting that will be used for inspection.
   * Currently: both USB bars on.
   * Optical validation O1–O10 passed (`hardware/usb_lighting.md`).
2. Focus, exposure and white balance are set and written into `config.py`.
3. Give each physical board an **ID** (sticker: `B01`, `B02`, …), and each capture session an ID (`S01`, date).
4. Capture with the Hardware Test **Combined capture**, or with `main_software/tools/capture_dataset.py`. Name or record the files with board ID, session, side, orientation, flipped yes/no and defect.

## 2. Capture checklist

Tick each line, and write down board IDs and counts.

### 2.1 Good PCB X boards (target ≥ 10 physical boards; ≥ 3 kept for the test set)

| ☐ | What | Per board |
|---|---|---|
| ☐ | Both sides (upper and lower camera) | every capture gives both |
| ☐ | 4 rotations: 0°, 90° CW, 180°, 270° CW | 4 |
| ☐ | Normal and **physically flipped** insertion (back side up) | × 2 → 8 captures = 16 images |
| ☐ | A second capture session on another day (re-inserted) | repeat for ≥ 3 boards |
| ☐ | Slightly different but acceptable conditions: board slightly off-centre, door re-closed, bars warmed up 30 min | 2–3 extra |

### 2.2 Defective boards (rework a sacrificial board; photograph before and after each change)

| ☐ | Defect | Why (V5 weakness) | Target |
|---|---|---|---|
| ☐ | **D7 removed** (pads and outline visible) | W1, false PASS | ≥ 3 boards × 4 orientations |
| ☐ | Other required parts removed: R9, R1, C8 or C4, IC1, JMP02, one electrolytic | B-scenarios | ≥ 2 each |
| ☐ | **Extra small resistor** (loose 0805/1206) at 3 places, incl. near R9 and on silkscreen text | W2, false PASS | ≥ 6 |
| ☐ | Wrong part: capacitor at a resistor footprint, resistor at a capacitor footprint, resistor at a diode footprint | W7 | ≥ 2 each |
| ☐ | Misplaced: resistor and SMD capacitor shifted ≈ 1 mm and ≈ 2 mm (one end soldered) | W4, tolerance | ≥ 2 each |
| ☐ | Partly covered: IC1 half under tape, JMP02 half covered, a resistor half covered | W5 | ≥ 2 each |
| ☐ | Reversed diode (D5/D7) and swapped R3/R4: **only if the team decides polarity/values are required** (W9) | W9 | – |
| ☐ | Multiple defects on one board (e.g. missing D7 + extra resistor + shifted C7) | combined | ≥ 3 |

### 2.3 Image-quality examples (for the quality gate, NOT for training detections)

| ☐ | Case | How |
|---|---|---|
| ☐ | Normal, both bars on | the good captures above |
| ☐ | Dark | one bar unplugged; exposure halved |
| ☐ | Over-exposed | exposure doubled |
| ☐ | Blurry | `LensPosition` deliberately wrong |
| ☐ | Uneven illumination | one bar partly covered |
| ☐ | Low contrast | diffuser plus a reduced exposure |
| ☐ | Cross-illumination / reflections actually seen in the chamber | whatever O3–O6 showed |

## 3. Annotation rules

* Use the **existing 13 classes** (`training/pcbx_v5/annotations/classes.txt`, Label Studio config `training/pcbx_v5/label_studio/`). No new classes without a written reason.
* Label every visible part, including **extra** parts (with their real class) and parts at wrong positions. Do **not** label empty footprints.
* Small parts (R9, C11, D7): tight boxes, checked at 200 % zoom. A second person reviews every D7 and R9 box.
* Partly covered parts: label only the visible part, and write the board ID in the review log.
* Keep the per-image log: board ID, session, side, rotation, flipped, defects present.

## 4. Splitting the data by physical board

| Set | Boards | Use |
|---|---|---|
| Train | ~70 % of the good boards + most defect boards | training |
| Validation | ~15 % of the boards (whole boards) | choosing epochs / thresholds |
| **Test (untouched)** | ≥ 3 good boards + at least one board per defect type, **whole boards, never used before the final comparison** | V5 vs V5.1 |

**Rules:**
* All images of one physical board (all sides, orientations, sessions) go into **one** set.
* Near-identical images (the same board re-inserted) never cross sets.
* Write the board IDs and sessions of each set into `training/datasets/<name>/SPLIT.md` before training.

**Why:** images of the same board share the same parts, solder, scratches and silkscreen. If they are spread across sets, the model is "tested" on boards it has already seen, and metrics look far better than they will be on new boards. That is exactly the leakage found and discarded in V5 (`training/history/v5/` "LEAKY" run).

## 5. V5 vs V5.1 comparison procedure (same test images for both)

| What | Tool | Notes |
|---|---|---|
| Precision, recall, mAP50, mAP50-95, per-class | `training/validate.py --weights <model> --dataset <test data.yaml> --split test` | run for V5 and V5.1 with identical arguments |
| Small-part detection (R9, C11, D7, …) | per-class output + `training/pcbx_v5/eval_pcbx.py --images <test canvases>` (good boards: same layout as the golden annotation) | per part: OK / UNCERTAIN / WRONG / MISSED |
| Missing, wrong, extra, misplaced detection; false PASS, false FAIL, REVIEW behaviour; Main vs Test agreement | the inspection-level runner `tests/validation/run_v5_validation.py` applied to the **real** test boards | **needs a small extension (not built yet):** a manifest of real test images with the expected result per board, in the same format as `dummy_dataset/scenarios/scenarios.py`, and `--profile` to choose V5 or V5.1 |
| Position accuracy | `dx_mm`, `dy_mm`, `offset_mm` in the results (and shifted-part boards with a measured shift) | |
| Partial visibility | `det_w_mm`, `det_h_mm` vs `ref_w_mm`, `ref_h_mm` in the results | evidence for the W5 rule |
| Inference time on the Raspberry Pi 5 | `main_software/tools/benchmark.py` with each profile | only once the Pi is available |

**Decision rule:**
* V5.1 replaces V5 as the active profile only if, on the untouched test boards:
  * false PASS does not increase (it should go down, especially W1/W2);
  * false FAIL does not increase meaningfully;
  * per-class recall of the small parts does not drop.
* Training metrics alone are never enough.
* Write the results into a new report and keep V5 selectable in Settings.
