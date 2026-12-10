# V4 — PCB X-specific dataset, retraining and inspection accuracy

Every number here was measured, and the raw files are in `v4_work/eval/`. The most important limit:

> **Only one photo per side of one PCB X exists** (the other uploads are the same two shots at a different resolution: pixel correlation 0.999). A model trained on those photos and then "tested" on them would only be repeating its training data. So the honest measure of V4 on PCB X is a **2-fold spatial hold-out**: every component is tested once by a model that never saw that component. It is still optimistic (same board, same photo, same lighting).
>
> The PASS result of the final model on the two photos is a **training-fit check**, not proof of accuracy. Proving that a good board passes needs new photos (`V4_PCBX_IMAGE_CAPTURE_PLAN.md`).

## 1. Why V3 failed on a good PCB X (audit)

`v4_work/eval/`, audit in `v4_work/eval/audit_v3_rootcause.txt`, reproduced by `eval_pcbx.py` with the V3 model.

| Cause (Side B, 21 parts) | Parts | Explanation |
|---|---|---|
| Detected as the **wrong class** | 8: all 7 diodes and R10 | PCB X diodes (SMA/MELF/DPAK) look like ICs or resistors to a model trained on public photos. That set has only 66 diode boxes. |
| Detected only at **very low confidence (< 0.25)** | 6: R9, C4, C7, RFB2, RFB1, R6 | Small 0805/1206 parts on a green, glossy board under phone light: a domain gap. |
| **Low confidence** (0.25–0.5, UNCERTAIN) | 5 | as above |
| Not detected at all | 1: C11 | |
| Detected correctly (≥ 0.5) | 1: IC1 | |
| **Side A** | all 15 | 4 classes exist in no public data. The public "capacitor" class scored electrolytic capacitors at 0.01–0.02, and C13 (film capacitor) was called "switch" at 0.91. |

**Not the cause:**
- **Position:** every detection that existed was within about 1.5 mm of the golden position.
- **Decision logic:** a part only becomes MISSING when no same-class detection reaches `t_low`.

So the golden comparison and the tolerances were left unchanged. The problem was the model's training data.

## 2. Datasets

### Searched for PCB X-like parts (fuse, varistor, transformer, film/ceramic/electrolytic capacitors)

| Dataset | What it has | Licence | Downloadable here? | Verdict |
|---|---|---|---|---|
| **Kaggle "pcb-fault-detection" (A. Nayak, 2021)**, mirrored as Dataset Ninja "PCB Component Detection" | 1,410 images, 11,119 boxes. Classes: Transformer, Cap1–Cap4, MOSFET, **Mov (varistor)**, Resistor. Mostly one power-supply board type photographed many times. | **CC0 1.0** | **No:** Kaggle and Dataset Ninja are blocked from this workspace | **Best public match for Side A.** Download it yourself and merge (§7). Expect it to help transformer, varistor and electrolytic detection; it has no fuse or film capacitor. |
| HameedSalahuddin/pcb-components-detection-yolo-model (GitHub) | 45 e-waste classes incl. Fuse, Electrolytic, Ceramic, High-frequency transformer, MELF | Code MIT; data is a Roboflow export, **not in the repo** | Model only | Not used: no data, and its own validation mAP50 is only about 0.17 |
| Hugging Face Arshia82sbn/pcb-object-detection-dataset | 21 classes incl. transformer | see page | No (Hugging Face blocked) | Optional |
| Roboflow Universe projects (several "PCB component" sets, CC BY 4.0) | Mostly R/C/IC/LED/connector; some have Electrolytic Capacitor | CC BY 4.0 | No (Roboflow blocked) | Optional, needs an API key |
| V3 sources (wsq, Parsa; FICS-PCB, FPIC) | See `V3_DATASETS_MODEL_AND_TEST_PROGRAM.md` | CC BY 4.0 / MIT / registration | wsq yes | wsq kept as secondary SMD data |

I found **no** downloadable public dataset with a glass **fuse** or a box-type **film capacitor**. For those parts, PCB X images are the only source.

### The V4 training data

1. **PCB X annotations (primary):** `training/pcbx_v4/annotations/`
   - 2 canvases (front 15 parts, back 21 parts), 36 boxes in 12 classes.
   - The canvases are the 10 px/mm straightened images the inspection program actually feeds the detector, so part sizes in training equal part sizes at inspection.
   - Boxes were drawn by visual inspection at 2× zoom and every box was checked against the part. **The team must still review them** in Label Studio (`label_studio/labeling_config_v4.xml`, pre-filled tasks in `tasks_pcbx_v4_preannotated.json`). Box rule and the hard-to-separate pairs are in `V4_PCBX_IMAGE_CAPTURE_PLAN.md` §4–5.
2. **Public SMD data (secondary):** 300 train and 80 val tiles from the V3 wsq set (CC BY 4.0).
   - Mapping: resistor → resistor, capacitor → smd_capacitor, diode → diode, ic → ic8, connector → connector.
   - Tiles containing LED, switch or crystal are dropped, because those objects would otherwise be unlabeled.
3. **Augmentation:** `build_v4_dataset.py`, 90 augmented 640×500 crops per PCB X canvas. Only realistic changes:
   - rotation ≤ 3°, scale ± 8 %, corner jitter ± 0.8 mm (like alignment error), 180° turn;
   - brightness, contrast, gamma, white balance, mild blur, sensor noise, JPEG.
   - **No mirroring**, because it would mirror the silkscreen text.

**Classes (12, the profile names):** resistor, smd_capacitor, diode, ic8 (back); electrolytic_cap, film_capacitor, ceramic_capacitor, varistor, fuse, inductor, transformer, connector (front). JMP02 is not inspected, as agreed.

## 3. Model design

**One model with all 12 PCB X classes,** used for both sides through a per-side `class_map`. The other side's classes are mapped to `null`. Why one model instead of two:

| Option | Accuracy | Pi 5 4 GB | Maintenance |
|---|---|---|---|
| **One 12-class model (chosen)** | Shares features between sides; with few images this matters | one 9.7 MB NCNN file (installed once per side folder) | one training run, one export |
| Separate Side A / Side B models | Each sees only half the data | two files, same speed per side | two runs and two exports |
| Public-class model + class_map (V3) | Cannot learn PCB X-only classes | same | — |

The V2/V3 per-side profile structure is unchanged, so separate models remain possible later without code changes.

**Architecture:** YOLO26n, kept. It is the right size for a Pi 5 (about 80 ms per side on this PC). In V3, the public YOLO26s found more Side B parts (11–12 vs 6–9 of 21), but at about 2–3× the inference cost, and both were far from usable. With PCB X data, the training images matter more than model size. YOLO26s (`--model yolo26s.pt`) is worth comparing again once more chamber images exist.

**Resolution:** native 10 px/mm canvas at 512×1216. Smallest parts (0805) are about 20×12 px. A 15 px/mm canvas is a possible later experiment (cost about 2.25× inference time).

**Training** (`train_v4.py`):
- transfer learning from the V3 checkpoint, freeze=10, imgsz 640, batch 8, CPU, seed 0;
- mild online augmentation (no flips, mosaic 0.5);
- 25 epochs for the final model and fold A, 20 for fold B.

**Checkpoint rule:** the validation split contains only public data, so `best.pt` is chosen on public data. For PCB X, `last.pt` is used throughout, decided before looking at the PCB X results.

## 4. Results

### 4.1 V3 vs V4

| Metric | V3 | V4 | Notes |
|---|---|---|---|
| mAP50, public test split, the 5 shared classes | 0.624 | **0.839** | 11 photos, 367 boxes of these 5 classes, `evaluate_mapped.py`. Only 2 diodes, so the diode AP of 0.995 inflates the V4 mean. |
| mAP50-95 (same) | 0.335 | **0.512** | |
| Precision (same) | 0.757 | **0.790** | |
| Recall (same) | 0.612 | **0.786** | |
| **Side A detection coverage, held out** (conf ≥ 0.25 / OK ≥ 0.5) | 0/15 / 0/15 | **5/15 / 4/15** | 2-fold spatial hold-out (honest part) |
| **Side B detection coverage, held out** | 4/21 / 2/21 | **9/21 / 7/21** | same |
| Side A / B, training-fit check (final model on its own training photos) | 0/15, 4/21 (not trained on PCB X) | 15/15, 21/21 | **Not an accuracy measure** |
| Inference time, NCNN 512×1216, this x86 PC (`tools/benchmark.py`, 30 runs) | 82 / 81 ms (top/bottom) | 78 / 82 ms | Pi 5 not measured |
| Process RSS with both models loaded (this PC) | 1007 MB | 963 MB | Pi 5 not measured |
| Model size | 5.45 MB .pt, 9.72 MB NCNN .bin | 5.46 MB .pt, 9.72 MB NCNN .bin | |
| NCNN vs PyTorch (raw output) | box ≤ 0.006 px, score ≤ 6e-6 | box ≤ 0.004 px, score ≤ 6e-6; 180/180 boxes matched on 10 PCB X canvases | |

### 4.2 Per class, held-out PCB X parts

Each part was tested by the fold model that did not train on it. "det" = same class, IoU ≥ 0.5, conf ≥ 0.25. "OK" = conf ≥ 0.5.

| Class | n | V3 det (OK) | V4 det (OK) | V4 wrong / missed | Why |
|---|---|---|---|---|---|
| diode | 7 | 0 (0) | **6 (5)** | 1 / 0 | Learned from 3–4 PCB X diodes per fold. D7 (glass MELF) was confused once. |
| electrolytic_cap | 6 | 0 (0) | **4 (3)** | 1 / 1 | |
| connector | 2 | 0 (0) | 1 (1) | 0 / 1 | CN1 is small and white; only one other connector to learn from |
| resistor | 9 | 2 (1) | 2 (2) | 0 / 7 | Fold B trained on only 2 PCB X resistors, both in a different orientation from most test resistors |
| smd_capacitor | 4 | 1 (0) | 1 (0) | 0 / 3 | Plain beige chips with few examples |
| ic8 | 1 | 1 (1) | 0 (0) | 1 / 0 | IC1 was never seen in fold B (the only IC is in the left half); called diode |
| transformer, fuse, varistor, film_capacitor, ceramic_capacitor | 1 each | 0 | 0 | 0 / 1 each | **Zero training examples in that fold.** There is only one of each per board, and no public data. |
| inductor | 2 | 0 | 0 | 0 / 2 | Both inductors are in the same half, so zero examples in that fold |

In total, 14 of 36 held-out parts were detected (11 OK) vs 4 (2 OK) for V3. Limited to classes that had at least one PCB X training example in the fold: 14 of 28 (11 OK, 39 %).

This shows the method works: diodes went from 0/7 to 6/7 after seeing only a few examples. It also shows what is missing: **single-instance parts need more photos, not more tuning.**

### 4.3 Inspection results (Test Program, profile `pcb_x_v4`, NCNN)

All on the existing photos, so these are **training-fit and pipeline checks.** The EDITED images were never used for training, but the board around the removed part was.

| Image(s) | Verdict | Details |
|---|---|---|
| Front + back, good board | PASS | Side A 15/15 OK, Side B 21/21 OK (training fit) |
| Both turned 180° | PASS | Orientation corrected: rotation 180, holes 3/3 and 4/4 |
| Back turned 180° + front | PASS | |
| Back, R1 removed (edited) | **FAIL** | Only "R1 missing"; no other part was affected |
| Back, R1 removed, turned 180° | **FAIL** | R1 missing |
| Back, IC1 removed (edited) | **FAIL** | IC1 missing |
| Front, C3 removed (edited) | **FAIL** | C3 missing. V3 could only give REVIEW here. |

Logs: `v4_work/test_program_results/cli_runs.txt`. Screenshots: `docs/test_program_screenshots_v4/`.

### 4.4 What is not proven yet

- **A good board passing on a new image.** No independent PCB X image exists. Expect detection on new chamber images to be closer to the held-out figures (§4.2) than to the training fit, until more photos are added.
- **Misplaced-part detection** on real images: none were available.
- **Low-confidence and borderline cases** on real variation, and Pi 5 speed and memory.

The decision logic is unchanged:
- UNCERTAIN (0.25–0.5) → REVIEW;
- NOT_CHECKED → REVIEW;
- only a part with no usable detection → MISSING → FAIL.

No thresholds or tolerances were changed for V4, and there are no image-specific rules.

## 5. Files

| What | Where |
|---|---|
| Annotations (JSON, YOLO txt, canvases) | `training/pcbx_v4/annotations/` |
| Label Studio config and pre-filled review tasks | `training/pcbx_v4/label_studio/` |
| Dataset builder (capture-id split, spatial folds, augmentation) | `training/pcbx_v4/build_v4_dataset.py` |
| Training | `training/pcbx_v4/train_v4.py` |
| Component-level PCB X evaluation | `training/pcbx_v4/eval_pcbx.py` |
| V4 weights (final, fold A, fold B) and SHA-256 | `v4_work/weights/` |
| Training runs (args, results.csv, plots, all checkpoints) | `v4_work/runs/v4_all`, `v4_foldA`, `v4_foldB` |
| Evaluations | `v4_work/eval/` (`crossval_summary.txt`, `per_class_v3_vs_v4_heldout.txt`, `v4_public_test.json`, NCNN parity) |
| **V4 profile (new model installed)** | `pcbx_inspection/models/pcb_x_v4/` (`top|bottom/best_ncnn_model/model.ncnn.param/.bin`, `best.pt`, class_map, golden from the reviewed annotations) |
| V3 backup (unchanged) | `pcbx_inspection/models/pcb_x_public_demo/`, `v3_work/` |
| Tests | `pcbx_inspection/tests/test_v4_pcbx.py` (4) |

## 6. How to run

```bash
cd pcbx_inspection
python test_program.py                          # Test Program: uses pcb_x_v4 automatically when installed
python test_program.py --profile pcb_x_public_demo   # V3 model, for comparison
python main.py --profile pcb_x_v4               # camera program with the V4 model (or choose it in Settings)
python tools/check_profile.py --profile pcb_x_v4
```

`config.py` still defaults to `pcb_x`, the production profile for models trained on your chamber images.

## 7. Next retraining

1. Capture as in `V4_PCBX_IMAGE_CAPTURE_PLAN.md`, then annotate and review in Label Studio.
2. Add the images to `pcbx_annotations.json` with a `capture_id` per session.
3. Optionally merge the CC0 Kaggle power-supply dataset:
   - convert it to YOLO;
   - map Transformer → transformer, Mov → varistor, Cap1–Cap4 → electrolytic_cap (check each by eye first), Resistor → resistor;
   - drop MOSFET images or label MOSFETs as a new class;
   - add it like the public data in `build_v4_dataset.py`.
4. Build the dataset with `--test-captures <unseen board sessions>`, train (with a GPU: `--freeze 0 --epochs 100`), then run `eval_pcbx.py`, `check_ncnn_parity.py` and `check_profile.py`. On the Pi, run `tools/benchmark.py`.
5. Only then rebuild the golden reference from several good boards (`tools/build_golden_reference.py`) and install into `models/pcb_x`.
