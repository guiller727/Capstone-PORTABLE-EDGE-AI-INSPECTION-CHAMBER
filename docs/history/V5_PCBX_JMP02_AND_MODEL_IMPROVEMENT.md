# V5 — JMP02 jumper and PCB X model improvement

Every number here was measured; the raw files are in `v5_work/eval/`. The data limit is unchanged from V4: **one photo per side of one board**. The extra uploads are the same two shots at another resolution and are **not** used as extra samples.

## 0. Summary

| Item | Result |
|---|---|
| JMP02 | New class `jumper`. Annotated on Side A (canvas x 56.4–57.5 mm, y 22.3–36.0 mm), added to the golden reference with tolerance 1.5 mm. Checked in every Side A inspection with the V5 profile. |
| Annotation review | All 36 V4 boxes re-checked at 4× zoom. 9 Side B boxes were tightened because they included bare pads or solder blobs (`review_log_v5.json`). No class errors found. **Not yet reviewed by your team.** |
| Model | One YOLO26n with 13 classes for both sides. Trained by transfer from V4, with focus crops for rare and single parts. NCNN matches PyTorch: 184/184 boxes, box diff ≤ 0.003 px, score diff ≤ 3e-5. |
| Held-out PCB X parts (honest measure) | **V5 17/37 detected (12 OK) vs V4 16/37 (13 OK) vs V3 4/37 (3 OK).** V5 is **not better than V4** on parts it has not seen. JMP02 held out: **not detected.** |
| Public test (5 shared classes) | V5 mAP50 0.845, V4 0.839, V3 0.624 |
| Training-fit check (the two training photos) | 37/37 OK, JMP02 confidence 0.87. Not an accuracy measure. |
| Inspection logic for JMP02 | 7 new tests pass: present → OK; absent → FAIL; low confidence → REVIEW; moved → not PASS; a wire elsewhere is not accepted as JMP02; model without the class → REVIEW. |
| **Unseen physical boards** | **Not tested; none exist yet.** |
| **Pi 5** | **Not tested.** |

**Bottom line:** V5 adds JMP02 to the inspection and does not lose anything compared with V4. It cannot become reliably better than V4 from the same single photo. What it needs is new physical captures (`V5_PCBX_IMAGE_CAPTURE_AND_ANNOTATION_GUIDE.md`).

## 1. V4 audit (starting point)

**V4 held-out weaknesses** (V4 report §4.2):
- all single-instance Side A parts (transformer, fuse, varistor, film capacitor, ceramic capacitor), plus both inductors;
- most resistors in one fold;
- smd capacitors;
- IC1 called a diode;
- D7 confused once.

**Annotation review:** the 4× crop sheets showed 9 Side B boxes that included bare pads or solder blobs: R4, R3, C11, R1, R9, C7, RFB2, R6 and C8 were tightened (R1 refitted to include both terminations).
- No missing labels: Side A has 15 parts plus JMP02, Side B has 21. No wrong classes.
- Front boxes were already tight.

**Unchanged on purpose:**
- thresholds: t_low 0.25, t_high 0.5;
- tolerances: 2.0 mm front, 1.5 mm back, transformer 2.5 mm, ic8 2.0 mm;
- matching and decision rules, and the GUI.

## 2. JMP02

**Where it is:** JMP02 is a bare tinned wire on Side A, below C2 and left of T1, next to its silkscreen. In the photo it is about 1 mm wide, and its two solder ends are 13.7 mm apart. Box (canvas px): x 589–600, y 248–385.

On Side B only its two solder joints are visible (the "JMP02" silkscreen there is already used as an orientation marker). A solder joint is not a component, so JMP02 is **not** added to Side B.

**Tolerance:** 1.5 mm. The wire is held by two fixed holes and can only bow sideways a little, so 2 mm (the front default) would be looser than the part can physically move.

### Detection approach

| Option | Verdict |
|---|---|
| **YOLO box (chosen)** | The wire is straight and runs along the image axis, so a tight box (1.1 × 13.7 mm) covers wire, not board. It keeps one model and one NCNN file. |
| Higher input resolution | At 10 px/mm the wire is about 10 px wide, which YOLO can see. It was not tested: a 15 px/mm canvas costs about 2.25× inference time, and with one example nothing could be measured. Try it once real images exist. |
| Segmentation / oriented boxes | Only needed for diagonal or curved links. PCB X's link is straight. |
| ROI rule check (e.g. "bright straight line between the two holes") | A possible second opinion for missing or half-hidden cases. Not implemented: thresholds tuned on one photo would be fitted to that photo. Worth adding after real J6–J8 images exist (guide §2). |

**Not confused with traces:** a jumper detection is only accepted when it matches the JMP02 golden position within 1.5 mm. A "jumper" box anywhere else is reported as an unexpected part, never as JMP02 (tested).

### JMP02 results

| Case | How tested | Result | Meaning |
|---|---|---|---|
| Installed (good board) | Real photo, **training image** | OK, conf 0.87 → PASS | Training fit only |
| Installed, held out | Fold B never saw a jumper | **Not detected** | One example cannot teach a class |
| Missing | **Digitally edited** (wire painted out) | MISSING → **FAIL** | Pipeline works. Not proof: the painting also hides the two holes, which a real removal would leave visible |
| Moved 6 mm | Edited | MISSING + "unexpected jumper at (62.9, 29.0) mm" → **FAIL** | Correct |
| Half hidden | Edited (upper half painted out) | Detected (0.79) but centre shifted 3.1 mm → MISPLACED → **FAIL** | **Should be REVIEW. See §6.** |
| Low contrast | Edited (wire blended 70 % into the board) | OK, conf 0.67 → PASS | |
| Rotated 90°/180°/270° | Rotated photos | PASS | Orientation works |
| Inspection rules | `tests/test_v5_jumper.py` (7 tests) | all pass | Checks the decisions, not the detector |

**No real jumper-removed board exists.** Per the task, the edited images are not proof of detection.

## 3. Dataset

**PCB X:** `training/pcbx_v5/annotations/` contains 37 boxes in 13 classes, a review log, and Label Studio files (`labeling_config_v5.xml`, `tasks_pcbx_v5_review.json`) with a per-box "box OK / corrected / wrong class" choice.

**Builder** `build_v5_dataset.py` = the V4 builder plus:
- the jumper class;
- **focus crops** (class balancing): extra crops that always contain a single, rare or small part (film capacitor, ceramic capacitor, varistor, fuse, transformer, inductor, connector, jumper, ic8, smd capacitor). These add training views of those parts, not more copies of the common ones.

Augmentation is the same as V4: realistic only, **no mirroring** (it would mirror the text), no unrealistic changes to the jumper.

**Public data:** the same 291 usable wsq tiles (CC BY 4.0). All mapped tiles in that set are used; tiles containing LED, switch or crystal are dropped.

### Additional public datasets searched

| Dataset | Relevant content | Licence | Downloadable here | Use |
|---|---|---|---|---|
| Kaggle "pcb-fault-detection" (CC0, 1,410 images) | Transformer, Mov (varistor), Cap1–4, Resistor, MOSFET | CC0 1.0 | **No** (kaggle.com refused by the workspace proxy, re-checked for V5) | Best Side A match. See the guide §5 to download it or allow the domain |
| Roboflow "pcb_component_detection" (project2-ccajc) | 23 classes incl. **Jumper**, Resistor Jumper, Electrolytic Capacitor, Inductor | CC BY 4.0 | No (Roboflow blocked) | The only public set found with a **jumper** class |
| ElectroCom61 (Mendeley) | 2,121 images, 61 classes of loose components photographed in a lab | see page | No | Loose parts, not on PCBs. Low value for in-board detection |
| Hardware-assurance PCB set (TIB, Zhao et al. 2024) | Semantic PCB images with annotated components | see DOI | No | Optional |

No dataset with glass fuses or box-type film capacitors was found. For those parts, PCB X images remain the only source.

## 4. Training

| Run | Starts from | Data | Epochs | Note |
|---|---|---|---|---|
| `v5_foldA` | **V4 fold A** model | left halves + public | 25 | Leak-free: the starting model never saw the held-out right halves |
| `v5_foldB` | **V4 fold B** model | right halves + public | 20 | Leak-free |
| `v5_all` (deployed) | V4 final model | everything + public | 25 | `v5_work/weights/v5_pcbx_yolo26n.pt` |

Common settings: YOLO26n, freeze=10, imgsz 640, batch 8, CPU, seed 0, mosaic 0.5, no flips. `last.pt` is used throughout, because the validation split holds only public data.

**Caught and fixed:** the first fold A run started from the V4 **final** model, which had trained on the held-out parts. It scored 11/13, but that was leakage. The run is kept as `v5_work/runs/LEAKY_v5_foldA_init_from_v4_all` and its result is not used. The leak-free run scores 7/13.

**One model for both sides is kept:**
- same NCNN size (9.7 MB) and speed as V4;
- shared features help with so few images;
- separate models would each see half the data.

## 5. V3 / V4 / V5 comparison

### Public test split (wsq, 11 photos, the 5 classes all three share)

Only 2 diodes in this set, so the diode AP inflates all means.

| Metric | V3 | V4 | V5 |
|---|---|---|---|
| mAP50 | 0.624 | 0.839 | **0.845** |
| mAP50-95 | 0.335 | 0.512 | **0.516** |
| Precision | 0.757 | **0.790** | 0.787 |
| Recall | 0.612 | 0.786 | **0.796** |

### PCB X images, held out

2-fold spatial hold-out on the V5 annotations, the same ground truth for all three. det = conf ≥ 0.25; OK = conf ≥ 0.5.

| Metric | V3 | V4 | V5 |
|---|---|---|---|
| Side A detection coverage | 0/16 | 5/16 (4 OK) | 5/16 (4 OK) |
| Side B detection coverage | 4/21 (3 OK) | 11/21 (9 OK) | 12/21 (8 OK) |
| All parts | 4/37 | 16/37 | 17/37 |
| JMP02 held out | N/A (no class) | N/A (no class) | not detected (0/1) |
| JMP02 on the training photo | N/A | N/A | OK 0.87 |

### Per class, held out

| Class | n | V3 det (OK) | V4 det (OK) | V5 det (OK) |
|---|---|---|---|---|
| diode | 7 | 0 (0) | 6 (5) | 6 (5) |
| resistor | 9 | 3 (2) | 5 (4) | 4 (2) |
| smd_capacitor | 4 | 0 (0) | 0 (0) | **2 (1)** |
| ic8 | 1 | 1 (1) | 0 (0) | 0 (0) |
| electrolytic_cap | 6 | 0 (0) | 4 (3) | 4 (3) |
| connector | 2 | 0 (0) | 1 (1) | 1 (1) |
| transformer, fuse, varistor, film_capacitor, ceramic_capacitor, jumper | 1 each | 0 | 0 | 0 |
| inductor | 2 | 0 | 0 | 0 |

### Unseen physical boards and Pi 5

| Item | V3 | V4 | V5 |
|---|---|---|---|
| Unseen physical board evaluation | not tested | not tested | **not tested (no images exist)** |
| Actual Pi 5 performance | not measured | not measured | **not measured** |

### Size and speed on this PC

| Item | V3 | V4 | V5 |
|---|---|---|---|
| Model size | 5.45 MB `.pt` / 9.72 MB NCNN | 5.46 / 9.72 MB | 5.46 / 9.72 MB |
| NCNN inference, this x86 PC, same session (top / bottom) | — | 92 / 108 ms | 107 / 107 ms |
| Process RSS, both sides loaded (this PC) | — | 963 MB | 1000 MB |

The models are the same architecture; the speed differences between runs on this shared CPU are noise.

## 6. Open issues (honest)

1. **No generalisation gain over V4.** Spatial folds of one photo leave the single-instance parts with zero training examples in their test fold. Only new boards change that.
2. **Half-hidden jumper gives FAIL (MISPLACED), not REVIEW.** A partly visible wire produces a shorter box whose centre moves. Proposed rule, not implemented without real data to tune it: for elongated classes (jumper), if the detected length is under about 70 % of the golden length while the box still overlaps the golden box, report UNCERTAIN (REVIEW) instead of MISPLACED.
3. **Edited images are not proof.** The removed-JMP02 image also hides the two holes, which a real board would show.
4. **The annotations are Claude's drafts.** Review them in Label Studio.

## 7. Files and how to run

| What | Where |
|---|---|
| Annotations, review log, Label Studio | `training/pcbx_v5/annotations/`, `training/pcbx_v5/label_studio/` |
| Builder / training / evaluation | `training/pcbx_v5/build_v5_dataset.py`, `train_v5.py`, `eval_pcbx.py` |
| Weights (final, fold A, fold B) + SHA-256 | `v5_work/weights/` |
| Runs, evaluations, test images, Test Program logs | `v5_work/runs/`, `v5_work/eval/`, `v5_work/test_images/`, `v5_work/test_program_results/` |
| **V5 profile** (NCNN `.param`/`.bin`, `.pt`, class_map, golden with JMP02) | `pcbx_inspection/models/pcb_x_v5/` |
| V4 backup (unchanged; does **not** check JMP02) | `pcbx_inspection/models/pcb_x_v4/` |
| Screenshots | `docs/test_program_screenshots_v5/` |

```bash
cd pcbx_inspection
python test_program.py                        # Test Program: pcb_x_v5 (else pcb_x_v4) by default
python test_program.py --profile pcb_x_v4     # V4 backup
python main.py --profile pcb_x_v5             # camera program with V5 (or choose it in Settings)
python tools/check_profile.py --profile pcb_x_v5
python -m pytest -q tests                     # 65 tests (+2 GUI tests that need a display)
```
