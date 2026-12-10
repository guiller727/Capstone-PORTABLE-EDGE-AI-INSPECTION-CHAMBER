# Inspection logic (as implemented)

Source of truth: `main_software/inspection/decision_engine.py`, `component_matching.py`, `runner.py` and the active profile (`main_software/models/pcb_x_v5/`).

## 1. Sides, cameras, naming

| Term | Meaning |
|---|---|
| `top` = **Side A** = FRONT | through-hole side ("SHARP" silkscreen), 16 golden parts incl. jumper JMP02 |
| `bottom` = **Side B** = BACK | SMD side ("T1" white block), 21 golden parts |
| `upper` camera | CSI **CAM1** (`camera_num` 1), above the tray, lit by the **top** LED strip |
| `lower` camera | CSI **CAM0** (`camera_num` 0), below the tray, lit by the **bottom** LED strip |

A camera does **not** decide the side. Every image is identified from the board's markings (`board_profile.json`):
* **Side A markers:** `sharp_logo`, `ul_mark_EP08_94V0`;
* **Side B markers:** `rsense_label`, `jmp02_label`;
* **fallback:** whole-board template.

So a board inserted flipped is inspected normally (`ALLOW_FLIPPED_INSERTION = True`).

## 2. From image to millimetres

1. Lens undistortion (`references/calibration/<camera>_camera.json`; skipped with a warning if missing).
2. Board outline (Otsu threshold + morphology, area 8–90 % of the frame, aspect within 15 %) → homography to a 115 × 45 mm board on a **1200 × 500 px canvas** (10 px/mm, 2.5 mm margin). The Test Software can use hand-marked corners instead.
   * The outline needs a contrasting background: in validation, near-white and near-black worked; mid-grey and coloured backgrounds failed for Side A.
3. Side identification and orientation: markers at 0/90/180/270°. If 0° and 180° score within 0.08 of each other, the result is "orientation ambiguous" → REVIEW.
4. Fine alignment on the mounting holes (fiducials, ≥ 2 found, RMS ≤ 0.35 mm). If fiducials are not found: `coarse` → a PASS becomes REVIEW (S1).
5. CLAHE (clip 2.0, 8 × 8) → YOLO.
   * Detections are converted to the box centre in mm: `x_mm = x_px / 10 − 2.5`.
   * The conversion was verified in validation: known shifts measured within 0.33 mm (mean 0.09 mm).

## 3. Model

* **YOLO26n**, one model for both sides (`top/` and `bottom/` hold the same weights). Input `imgsz [512, 1216]`.
* 13 classes: `electrolytic_cap, film_capacitor, ceramic_capacitor, varistor, fuse, inductor, transformer, connector, jumper` (Side A) and `resistor, smd_capacitor, diode, ic8` (Side B).
* Runs with **NCNN** (`best_ncnn_model/`) when present (`PREFER_NCNN = True`), else `best.pt`. NCNN vs PyTorch parity for V5: 184/184 boxes, box difference ≤ 0.003 px.
* The model detects the **class** of a part only. It does **not** read values or markings, and does not check polarity or rotation.

## 4. Matching (`component_matching.py`)

* Detections with confidence ≥ **t_low = 0.25** are matched to golden parts by the Hungarian algorithm.
* **Cost** = distance / tolerance + **2.0** × (class differs).
* **Gate:** a pairing is allowed only within max(3 × tolerance, 1.5 mm). With a 1.5 mm tolerance that is 4.5 mm; further away the part counts as missing.
* An unmatched detection overlapping a matched one of the same class (IoU ≥ 0.45) is a duplicate and is ignored.

## 5. Rules per expected part (first rule that applies)

| Rule | Condition | Status | Side effect |
|---|---|---|---|
| R1 | no detection within the gate (required part) | MISSING | FAIL |
| R1 | same, part marked `"required": false` | MISSING_OPTIONAL | REVIEW |
| R2 | matched, confidence < **t_high = 0.50** | UNCERTAIN | REVIEW |
| R3 | confident, different class | WRONG_TYPE | FAIL |
| R4 | confident, same class, offset > tolerance (radial, or per-axis tol_x/tol_y if set) | MISPLACED | FAIL |
| R9 | inside tolerance but also inside the tolerance of another part of the same class | AMBIGUOUS | REVIEW |
| R5 | otherwise | OK | – |
| R10 | the model cannot detect this class (e.g. V3 public model) | NOT_CHECKED | REVIEW at best |

Per unmatched detection:
* **R6** duplicate → ignored;
* **R7** confident extra part → EXTRA → REVIEW (FAIL if `EXTRA_IS_FAIL`);
* **R8** low-confidence extra → logged only.

**R2 comes before R4:** a misplaced part detected with low confidence is UNCERTAIN (REVIEW), not MISPLACED.

## 6. Side and board verdicts

* **Side:** any FAIL status → FAIL; otherwise any REVIEW status → REVIEW; otherwise PASS. S1 (coarse alignment) turns PASS into REVIEW.
* **S2:** a side that could not be inspected is REVIEW with its reason. Possible reasons:
  * capture unusable;
  * side not identified;
  * orientation ambiguous;
  * side not captured;
  * model not available;
  * conflicting identification.
* **Board:** FAIL > REVIEW > PASS. A confirmed defect is never hidden by an uncertainty elsewhere.
* **Main Software capture quality gate** (`config.QUALITY`, marked TUNE): sharpness ≥ 60 (variance of Laplacian), mean 40–215, ≤ 2 % saturated pixels. It is measured on the **central 60 % of the camera frame** (background included), with 2 retries. Limits: `v5_weakness_review.md` §3.
* The Test Software only warns about quality. With **fewer images than sides** and "Verdict from the given side(s) only" ticked, the verdict covers the given side only. (V6 fix: if an image was given for every side, an unusable one stays REVIEW.)

## 7. Tolerances and thresholds (pcb_x_v5)

| | Side A | Side B |
|---|---|---|
| t_low / t_high | 0.25 / 0.50 | 0.25 / 0.50 |
| default tolerance | 2.0 mm | 1.5 mm |
| overrides | T1 2.5 mm, JMP02 1.5 mm | IC1 2.0 mm |

These values are not final quality criteria: they must be agreed with the partner company (IPC-A-610 classes). Change them only in Settings → Tolerances (validated, with backup). Never change them to make a test pass.

## 8. Known limits of the logic, and a proposal (not implemented)

* **Partly hidden parts:** only the box **centre** is compared. A half-hidden elongated part (JMP02) has a shifted centre → MISPLACED → FAIL, where REVIEW would be correct. A half-covered IC can still PASS.
  * *Proposal:* if the detected box size differs from the golden `w_mm`/`h_mm` by more than a set fraction → UNCERTAIN (REVIEW).
  * Not implemented, because the fraction can only be tuned on real partly-hidden boards. Tuning it on simulated images would fit the simulation.
* **Values, markings, polarity:** not inspected (needs OCR, a classifier per value, or polarity markers in the golden reference).
* **Context reliance of V5:** with one training photo, the model partly recognizes *positions* rather than parts (missing D7 still "detected"). This needs real data, not rule changes.
