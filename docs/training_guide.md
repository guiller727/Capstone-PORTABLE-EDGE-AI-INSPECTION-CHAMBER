# Training guide

Detailed reference: `training/README.md`. Version history and measurements: `history/V3_*`, `history/V4_*`, `history/V5_*`.

## 1. Where things are

| Path | Content |
|---|---|
| `training/pcbx_v5/annotations/` | 37 PCB X boxes, 13 classes (`classes.txt`), the two canvas images, review log |
| `training/pcbx_v5/label_studio/` | Label Studio config (13 classes) + review tasks |
| `training/pcbx_v5/build_v5_dataset.py` | builds a YOLO dataset (tiles, focus crops for rare parts, folds A/B/all) |
| `training/pcbx_v5/train_v5.py` | training (YOLO26n); `--model` default `checkpoints/v4/v4_pcbx_yolo26n.pt` (how V5 was made) |
| `training/pcbx_v5/eval_pcbx.py` | held-out evaluation per part |
| `training/export.py` | export to NCNN into a profile folder |
| `training/public_data/` | public dataset preparation, mapped evaluation, NCNN parity check |
| `training/checkpoints/` | V3 (public), V4, V5 weights incl. fold models + SHA256SUMS (Git LFS) |
| `training/history/v3`, `v4`, `v5` | earlier runs, logs, evaluations (V5 incl. the discarded "LEAKY" run, labelled) |

Datasets (`training/datasets/`), new runs (`training/runs/`) and exports are git-ignored and rebuilt by the scripts.

## 2. Current model facts

* **V5:** YOLO26n, 13 classes, trained by transfer from V4 on the **two** PCB X photos (+ focus crops).
* **Held-out parts** (2-fold spatial cross-validation): 17/37 detected (12 OK), V4 16/37, V3 4/37.
* **Training-fit check** on the two training photos: 37/37 OK. This is not accuracy.
* The V6 simulated validation shows that the model partly relies on **position/context** (`evidence/v5_validation/report.md`). This is why no V5.1 was trained from the same two photos.

## 3. Making V5.1 (when real captures exist)

1. Capture with the chamber (the Hardware Test "Full sequence" or `main_software/tools/capture_dataset.py`), following the capture list in the validation report. **Keep a held-out set of whole boards** (never split one board across training and validation).
2. Annotate in Label Studio with `training/pcbx_v5/label_studio/labeling_config_v5.xml`, using the same 13 class names.
3. Build the dataset (extend `build_v5_dataset.py` with the new images), then train from V5:
   ```bash
   cd training/pcbx_v5
   python build_v5_dataset.py --fold all --out ../datasets/pcbx_v5_1/all    # --public: public dataset (optional mix-in)
   python train_v5.py --data ../datasets/pcbx_v5_1/all/data.yaml --name v5_1_all \
          --model ../checkpoints/v5/v5_pcbx_yolo26n.pt --device 0          # --device cpu without a GPU
   ```
4. Evaluate on the **held-out real boards** and compare with V5 (`eval_pcbx.py`). Also rerun `tests/validation/run_v5_validation.py` with the new profile.
5. Export to NCNN into a **new** profile folder (e.g. `main_software/models/pcb_x_v5_1`) with `training/export.py --profile-dir`. Copy `metadata.json`, `golden_reference.json`, `board_profile.json` and `templates/` from `pcb_x_v5`.
6. Check NCNN parity (`training/public_data/check_ncnn_parity.py`) and run `main_software/tools/check_profile.py`.
7. Keep `pcb_x_v5` and its checkpoint unchanged. Record the comparison in a new `docs/` report.

Keep `ultralytics==8.4.218` identical on the training machine and the Pi.
