# V3 — Public PCB datasets, model training, NCNN integration and the Test Program

This document covers everything added in V3. Every number below comes from an actual run. The raw outputs are in `v3_work/`, so each figure can be checked. Anything that was **not** measured, such as Raspberry Pi speed, is labeled that way.

## 0. Summary

| Item | Result |
|---|---|
| Public datasets reviewed | 7 (table in §1). One was used for training, one pretrained model was used for comparison. |
| Trained model | YOLO26n, 8 standard classes, 12 epochs on CPU |
| Test split (11 photos / 67 tiles / 389 boxes, never used in training) | **P 0.730 · R 0.554 · mAP50 0.614 · mAP50-95 0.337** (.pt) |
| Same, NCNN | P 0.680 · R 0.552 · mAP50 0.597 · mAP50-95 0.344 (difference caused by input padding, see §4) |
| NCNN vs PyTorch, same input tensor | box coordinates differ by ≤ 0.006 px, class scores by ≤ 6×10⁻⁶ |
| NCNN vs PyTorch, 10 PCB X canvases | 146/146 boxes matched, IoU 1.000, confidence difference < 0.0001 |
| Speed (this x86 PC, 2 CPU cores) | about 95–110 ms per side (NCNN, 512×1216). **Pi 5 not measured** — run `tools/benchmark.py` on the Pi. |
| On real PCB X photos | **Not good enough for production.** Back side: 7–9 of 21 parts found. Front side: 0 of 8 mappable parts found (§5). |
| Integration | `class_map` in metadata.json; parts the model cannot detect are reported **NOT_CHECKED → REVIEW**, never FAIL (rule R10) |
| Test Program | `test_program.py`. Same window, profile, models, alignment, detection, golden comparison and decision rules as `main.py`; images come from files. 15 + 1 tests pass. |

**Main conclusion.** Public PCB datasets are useful for building and testing the pipeline and as a starting point. They do **not** replace your own labeled chamber images of PCB X:
- Varistor, fuse, transformer and film capacitor appear in **no** public dataset found.
- Even the SMD back side is missed too often, because public photos differ from PCB X in lighting, scale and component styles.

The plan of about 250 labeled chamber images per side (`DATASET_LABELING.md`) still stands. The V3 tools let you train, compare, export and test those models the same way.

---

## 1. Dataset research

Access note: from the build machine only GitHub and PyPI were reachable. Roboflow, Kaggle, Hugging Face and the university sites were blocked, so only GitHub-hosted data could be downloaded and measured. The other sources were reviewed from their papers and pages.

| Dataset | Size | Annotation | Classes | Resolution / quality | Licence | Fit for PCB X | Used |
|---|---|---|---|---|---|---|---|
| **wangshnegqi/pcb-component-detection-dataset-yolo** (GitHub) | 130 images (117 train / 13 val) | YOLO boxes | 10: Resistor, Capacitor, Diode, LED, IC, Connector, Switch/Button, Header, Crystal, Debug/TP | Phone photos, mixed: hobby boards, some 3D renders and breadboards. Only 43 crystal and few diode boxes. | Data **CC BY 4.0**, weights/docs Apache-2.0 | SMD resistor/capacitor/IC/diode: partly. Front-side power parts: no. | **Yes — training data** |
| **ParsaVictor/pcb-component-detection-yolo26** (GitHub; data on Roboflow Universe `parsa-karkooti/pcb-wik5v-zonih`) | 458 boards, 108k boxes (per its README) | YOLO boxes | 13 (incl. Electrolytic Capacitor, Inductor, Transistor, Oscillator) | High-resolution photos tiled at 1024 px. Its own test-split mAP50 is 0.432 for 13 classes (per its README). | Code and weights **MIT**, data **CC BY 4.0** | Has electrolytic capacitor and inductor, but no varistor, fuse, transformer or film capacitor | **Yes — pretrained YOLO26s comparison model** |
| FICS-PCB (University of Florida; Lu et al. 2020) | 9,912 images of 31 boards, 77,347 components | Boxes | IC, capacitor, resistor, inductor, transistor, diode | DSLR and digital microscope, several lighting conditions and scales | CC BY (paper); download needs registration at trust-hub.org | Good for SMD passives. Registration and size made it impractical here. | No (documented) |
| FPIC (University of Florida; Jessurun et al. 2022) | 261 images of 93 PCBs, > 71,000 instances | Polygons (components, text) | Many designator-based classes (C, R, U, L, D, F, T, J, …) | Very high resolution (up to about 8k) | Registration required (physicaldb.ece.ufl.edu) | Includes F (fuse) and T (transformer) designators. A promising **second step** if you register. | No (documented) |
| FPIC-Component (Dataset Ninja; Makwana et al.) | 6,260 crops, 29,639 objects, 25 classes | Instance segmentation | C, R, U, J, L, Q, D, F, T, V, … | Crops from FPIC | Follows FPIC terms | As above | No (documented) |
| RF100 "Printed Circuit Board" (Roboflow 100) | 615 images | YOLO/COCO boxes | Many fine classes | Mixed; 640 px exports make SMD parts tiny | CC BY 4.0 | Usable with Roboflow access and the merge script | No (Roboflow blocked here) |
| Hugging Face ParsaVictor/pcb-component-detection | Same data as the Parsa repo | — | — | — | CC BY 4.0 | — | No (blocked) |

The wsq repository also ships a YOLOv8s checkpoint. It was **not** scored on our test split, because our test photos were taken from its training split.

### Attribution (required by CC BY 4.0)

- Training data: *PCB Component Detection Dataset and YOLO Model*, GitHub wangshnegqi/pcb-component-detection-dataset-yolo, CC BY 4.0. It was changed for this project: classes were renamed and merged, and images were tiled.
- Comparison model: ParsaVictor/pcb-component-detection-yolo26 (MIT), trained on CC BY 4.0 data from Roboflow Universe.
- Models trained or exported with Ultralytics carry the AGPL-3.0 licence unless you hold an Ultralytics Enterprise licence. This is fine for academic use; check it before any commercial use.

## 2. Class standardization and merging

`training/public_data/prepare_public_dataset.py` → `datasets/public_std/data.yaml`

| Source class | Standard class |
|---|---|
| Resistor | resistor |
| Capacitor | capacitor |
| Diode | diode |
| LED | led |
| IC | ic |
| Connector, Header | connector |
| Switch/Button | switch |
| Crystal | crystal |
| Debug/TP | (dropped: test pads are not components) |

**Tiling:** native resolution, 640 px tiles, overlap 0. A box is kept if at least 50 % of it lies inside the tile. Only every 4th empty tile is kept. Tiling keeps parts at roughly the same pixel size as the chamber's 10 px/mm canvas.

**Split:**
- The source val split stays as val.
- Source-train photos with `md5(stem) % 10 == 0` become **test**.
- Tiles of one photo never cross splits.

| Split | Photos | Tiles | Boxes |
|---|---|---|---|
| train | 106 | 715 | capacitor 1500, resistor 1047, ic 649, connector 302, led 92, diode 66, switch 59, crystal 43 |
| val | 13 | 142 | 185 |
| test | 11 | 67 | 389 |

To merge another dataset, such as FPIC or RF100 after you download it, add its class names to `SOURCE_MAP` in the script and run it again with `--src` pointing to that dataset.

## 3. Training

| Setting | Value |
|---|---|
| Model | `yolo26n.pt` (COCO-pretrained), first 10 layers frozen |
| imgsz / batch / epochs | 640 / 8 / 12 |
| Augmentation | mosaic 1.0 (off for the last 3 epochs), fliplr 0.5, flipud 0.5, hsv_v 0.3 |
| Device | CPU (2 cores), about 4 min per epoch; seed 0, deterministic |
| Files | `v3_work/train_config/train_26n.py`, `args.yaml`, `results.csv`; plots in `v3_work/run_logs/` |
| Weights | `v3_work/weights/best.pt` (5.4 MB). Checksums in `SHA256SUMS.txt` |

Why these settings: the build machine has no GPU, and a full unfrozen run was estimated at about 11 h. With a GPU (e.g. Colab), train without `freeze` and for 100+ epochs (`training/train.py`, `PCBX_YOLO_Training.ipynb`). Validation mAP50 was still rising at epoch 12 (0.370 → 0.379 → 0.381).

### Evaluation (`training/public_data/evaluate_mapped.py`, same code for every model)

Test split, conf 0.001, Ultralytics `ap_per_class`.

| Class | n | YOLO26n (ours) P / R / mAP50 / mAP50-95 | YOLO26s (Parsa, mapped) mAP50 / mAP50-95 |
|---|---|---|---|
| resistor | 119 | 0.607 / 0.756 / 0.763 / 0.314 | 0.135 / 0.038 |
| capacitor | 159 | 0.791 / 0.761 / 0.796 / 0.325 | 0.476 / 0.158 |
| diode | 2 | — / 0.000 / 0.000 / 0.000 | 0.000 / 0.000 |
| led | 7 | 0.553 / 0.429 / 0.390 / 0.202 | 0.048 / 0.014 |
| ic | 51 | 0.768 / 0.778 / 0.818 / 0.529 | 0.628 / 0.412 |
| connector | 36 | 0.619 / 0.766 / 0.744 / 0.508 | 0.297 / 0.196 |
| switch | 8 | 0.841 / 0.665 / 0.846 / 0.457 | 0.000 / 0.000 |
| crystal | 7 | 0.658 / 0.278 / 0.555 / 0.361 | 0.285 / 0.146 |
| **all** | 389 | **0.730 / 0.554 / 0.614 / 0.337** | **0.234 / 0.120** |
| speed here | | 107 ms per 640 tile (.pt) | 231 ms |

How to read this:
- Our model is scored on data from the **same source** it was trained on (in-domain), so it has an advantage over the Parsa model on this test.
- The test split is small: only 2 diodes and 7 LEDs. Treat per-class figures for rare classes as unreliable.
- Validation-split metrics at epoch 12 were lower: P 0.409, R 0.520, mAP50 0.381. The val split is a different set of 13 photos, so the two splits disagree a lot, which also points to high variance.

Confusion matrix (conf 0.25, IoU 0.45; rows = predicted, columns = true; full matrix in `v3_work/eval/eval_ours_yolo26n_test.json`):
- Main confusions are resistor↔capacitor (16 capacitors predicted as resistor, 3 the other way).
- 2 diodes were predicted as IC.
- The largest error is **background**: 52 false resistor and 40 false capacitor detections, and 25 resistors and 24 capacitors missed.

## 4. NCNN export and verification

```bash
python -c "from ultralytics import YOLO; YOLO('v3_work/weights/best.pt').export(format='ncnn', imgsz=[512,1216])"
python training/public_data/check_ncnn_parity.py --pt best.pt --ncnn best_ncnn_model \
       --imgsz 512 1216 --conf 0.1 --images <canvases...> --out parity.json
```

**Output:** `model.ncnn.param` (26 KB), `model.ncnn.bin` (9.7 MB, FP32) and `metadata.yaml` (class names, imgsz).

**Layers used:** Convolution, ConvolutionDepthWise, Swish, Split, Concat, Slice, Reshape, BinaryOp, MatMul, Softmax, Permute, Pooling, Interp, Sigmoid, MemoryData. All of these are standard NCNN layers with ARM implementations.

**Checks done:**
1. **Raw output, same input tensor:** the ncnn Python API compared with PyTorch. Box coordinates differ by at most 0.006 px and class scores by at most 5.2×10⁻⁶. This is the real numerical check.
2. **Through the pipeline on 10 PCB X canvases** (5 images, each also turned 180°), 512×1216: 146 of 146 boxes matched, mean IoU 1.000, largest confidence difference < 0.0001 (`v3_work/eval/parity_pcbx_canvases.json`).
3. **Test-split mAP50 with NCNN:** 0.597 vs 0.614 for the .pt. The NCNN model has a fixed 512×1216 input, while the .pt pads each image differently, so the inputs are not identical. In the inspection program both always receive the same 1200×500 canvas (check 2), so this does not affect inspection.

**Raspberry Pi 5 compatibility:**
- **Checked:** PyPI has `ncnn` aarch64 wheels for Python 3.11 (Raspberry Pi OS Bookworm) and 3.13 (Trixie), version 1.0.20261020.
- **Checked:** `requirements.txt` pins `ultralytics==8.4.218`, the same version used for training and export.
- **Not tested on a Pi:** speed, temperature and RAM. On this x86 PC, `tools/benchmark.py` gave 94–108 ms per side and about 1.0 GB RSS for the process with both models loaded. The Pi 5 is expected to be slower. Measure it with:
  ```bash
  python tools/benchmark.py            # on the Pi, inside ~/pcbx-venv
  python tools/check_profile.py --profile pcb_x_public_demo
  ```

## 5. Results on real PCB X photos

The two phone photos (front and back) are in `v3_work/test_images/`. The automatic outline search fails on both, because the board is on a patterned mat and the chamber's matte nest is missing. The board corners were therefore marked by hand (`corners.json`). Three **digitally edited** copies remove one part each (R1, IC1, C3). They are a stand-in for real defects and are named `EDITED_…`.

Recall against the hand-measured golden reference, on the 10 px/mm canvas:

| Model | Back, of 21 parts | Front, of the mappable parts |
|---|---|---|
| YOLO26n (ours), 512×1216, conf 0.25 / 0.1 | 6 / 7 | 0 of 8 |
| YOLO26n (ours), 800×1920, conf 0.25 / 0.1 | 8 / 9 | 0 of 8 |
| YOLO26s (Parsa), 512×1216, conf 0.25 / 0.1 | 11 / 12 | 2 / 5 of 10 |

Test Program results (demo profile, our NCNN model):

| Image(s) | Verdict | What happened |
|---|---|---|
| Front + back (good board) | **FAIL** | Back: 3 OK, 11 UNCERTAIN, 7 **false MISSING** (C11, R10, R9, C4, C7, RFB2, R6). Front: all 15 parts NOT_CHECKED → REVIEW. |
| Back, R1 removed | FAIL | R1 changed from UNCERTAIN to **MISSING** ✔ |
| Back, IC1 removed | FAIL | IC1 changed from OK to **MISSING** ✔ |
| Front, C3 removed | REVIEW | Not detectable: the front side is NOT_CHECKED (no usable model). It is correctly shown as REVIEW, not PASS. |

Per-part table: `v3_work/test_program_results/back_component_table.txt`.

**What this shows:**
- The pipeline works end to end on real photos: identification (3/3 and 4/4 holes, markers 1.00), orientation, NCNN detection, golden comparison and the decision rules.
- Removing a part the model can see changes that part to MISSING.
- With a public-data model the **good** board fails, because the model misses parts. That is the false-FAIL risk the capstone must avoid, and the reason for training on your own chamber images.
- R10 makes sure undetectable front parts are never passed silently.

## 6. Integration into the original program

Changes are additive. A profile without `class_map` behaves exactly like V2. All 39 V2 tests still pass.

| File | Change |
|---|---|
| `vision/component_detection.py` | `Detector(..., class_map=None)`. With a map, every model class must be listed (a wrong model is still refused). Detections are renamed; `null` drops a class. `uncovered` = profile classes the model cannot produce. |
| `inspection/profile.py` | `class_map(side)`; the NCNN class-name check uses the map |
| `inspection/runner.py` | passes the map; golden parts of uncovered classes → `add_not_checked` |
| `inspection/decision_engine.py` | `NOT_CHECKED` status, rule **R10**: counts as REVIEW and is never a FAIL; a side with NOT_CHECKED parts cannot PASS |
| `gui/overlay.py`, `gui/interface.py` | NOT_CHECKED drawn as a grey dashed box and listed in the findings |
| `tools/check_profile.py`, `tools/benchmark.py`, `tools/build_golden_reference.py` | understand `class_map` |
| `tools/build_board_profile.py` | `--corners x1 y1 … x4 y4` for photos where the outline is not found |

Example `metadata.json` (demo profile, back side):

```json
"model": {
  "ncnn": "bottom/best_ncnn_model", "pt": "bottom/best.pt", "imgsz": [512, 1216],
  "class_map": {"resistor": "resistor", "capacitor": "smd_capacitor", "diode": "diode",
                "ic": "ic8", "led": null, "connector": null, "switch": null, "crystal": null}
}
```

**The front side of the demo profile maps every class to `null` on purpose.** The model found 0 of 8 front parts on the real photo, so mapping capacitor → electrolytic_cap would only cause false FAILs.

Models trained on **your** labels (`DATASET_LABELING.md`) use the profile class names directly and need **no** `class_map`. Install them into `models/pcb_x` exactly as in `MODEL_INTEGRATION.md`.

### The demo profile `models/pcb_x_public_demo/` (demo only)

- `board_profile.json` and templates were built with `tools/build_board_profile.py --corners` from the two photos.
  - Holes: 3 front, 4 back.
  - Markers: sharp_logo and ul_mark_EP08_94V0 on the front; rsense_label and jmp02_label on the back.
  - Several candidate markers were rejected because they look too similar after a 180° turn.
- `golden_reference.json` was **measured by hand** on one photo per side: 15 front and 21 back parts. It is not statistically derived from several boards.
- Purpose: to exercise the Test Program and the integration. **Do not use it for real decisions.**

## 7. The Test Program

`pcbx_inspection/test_program.py`, plus `inspection/file_inspection.py`, `gui/test_interface.py` and `gui/corner_dialog.py`.

- **Same code as the camera program.**
  - `FileInspectionSystem` subclasses the real `InspectionSystem`, and `TestApp` subclasses the real `App`.
  - Only the image source differs, so identification, orientation, alignment, detection, golden matching, tolerances, rules and verdicts are the same objects.
  - Nothing is copied.
- **What is different on screen:**
  - **Select image(s)…** (Ctrl+O) opens the file manager. You can pick 1 image (one side) or 2 images (front and back, in any order).
  - A preview and the file names are shown.
  - **INSPECT IMAGE** (Enter) runs the inspection.
  - **Corners…** lets you mark the board corners by hand. It is offered automatically when the board outline is not found.
  - **Clear** empties the selection.
  - Lens correction can be set to none, upper camera or lower camera (for images saved by the chamber).
  - "Verdict from the given side(s) only" can be switched on or off.
  - FINISH and the live preview are hidden.
  - A new image can be selected at any time without restarting.
- **Records** go to `logs/test_program/<date>/<id>/` (result.json and the image), separate from production logs.
- **Hardware:** none needed. It runs on the Pi or on a Windows, Linux or macOS laptop (`requirements_pc.txt`).

```bash
cd pcbx_inspection
python test_program.py                                   # window, ACTIVE_PROFILE (pcb_x)
python test_program.py --profile pcb_x_public_demo       # demo profile
./run_test_program.sh  |  run_test_program.bat           # launchers (Pi / Windows)
python test_program.py --profile pcb_x_public_demo --corners ../v3_work/test_images/corners.json \
       --cli ../v3_work/test_images/pcbx_front_sideA.png ../v3_work/test_images/pcbx_back_sideB.png
python test_program.py --production-rule ...             # a missing side counts as REVIEW (as in the chamber)
python main.py                                           # original camera program, unchanged
```

Screenshots: `docs/test_program_screenshots/`.
- 01: ready
- 02: front + back
- 03: IC1 removed
- 04: board not found
- 05: corner dialog

## 8. Retraining or replacing the model

1. **Your own data (recommended):** label chamber images in Label Studio with the profile class names (`DATASET_LABELING.md`), then `training/train.py` → `training/export.py --profile-dir ../pcbx_inspection/models/pcb_x`. No class_map is needed.
2. **Start from the public model:** fine-tune `v3_work/weights/best.pt` on your data. Its 8 classes differ from the profile, so either relabel to the profile names, or keep the standard names and add a `class_map`.
3. **More public data:** extend `SOURCE_MAP`, rebuild with `prepare_public_dataset.py`, then train:
   ```bash
   python -c "from ultralytics import YOLO; YOLO('yolo26n.pt').train(data='datasets/public_std/data.yaml', imgsz=640, epochs=100, batch=16)"
   ```
4. Always run `evaluate_mapped.py` on the test split, then `check_ncnn_parity.py`, then `tools/check_profile.py`, then `tools/benchmark.py` on the Pi.

## 9. Limitations and what needs the real hardware

- **Not tested here (needs the Pi and chamber):**
  - Camera Module 3 capture, LEDs, GPIO, the drawer switch and the LCD;
  - Pi 5 inference time, temperature and RAM;
  - automatic outline detection on the matte chamber nest;
  - lens calibration files (none exist yet, so images are not undistorted).
- **The public model does not cover front-side parts:** varistor, fuse, transformer and film capacitor. Ceramic vs electrolytic capacitor also cannot be separated, because one model class maps to only one profile class.
- **The test split is small** (11 photos) and in-domain for our model. Real-world accuracy on PCB X is far lower (§5).
- **Phone photos** need hand-marked corners, and their perspective adds about 2 mm of position error. Two demo markers have a weak 180° separation (0.46 and 0.55).
