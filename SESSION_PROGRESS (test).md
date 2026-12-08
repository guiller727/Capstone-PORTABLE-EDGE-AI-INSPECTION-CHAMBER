# SESSION PROGRESS — V5 (JMP02 + model update)

Last updated: 2026-12-08, about 00:30 (Asia/Manila).

Reports:
- V5: `docs/V5_PCBX_JMP02_AND_MODEL_IMPROVEMENT.md`
- V5 capture and annotation guide: `docs/V5_PCBX_IMAGE_CAPTURE_AND_ANNOTATION_GUIDE.md`
- Earlier versions: `docs/V4_*`, `docs/V3_*`

## Status

| Item | Status |
|---|---|
| V4 audit + annotation review | **Done.** 9 back boxes tightened; no missing labels or class errors found. Still needs team review in Label Studio. |
| JMP02 | **Done.** Class `jumper` and Side A golden entry (tolerance 1.5 mm); checked in pcb_x_v5; 7 logic tests. |
| Dataset research | **Done.** Kaggle CC0 set and Roboflow jumper set identified, but both are blocked here. Allow the domains in claude.ai Settings → Capabilities, or download them yourself. |
| Training | **Done.** Leak-free fold A/B runs and the final model, all from V4. A leaky fold run was found, discarded and labeled. |
| Evaluation | **Done.** Held out: V5 17/37 (12 OK), V4 16/37 (13 OK), V3 4/37. JMP02 held out: not detected. Public test mAP50: 0.845 / 0.839 / 0.624. |
| NCNN + integration | **Done.** pcb_x_v5 installed; it is the Test Program default; `main.py --profile pcb_x_v5`; V4 kept as backup. |
| Tests | 65 passed (+2 GUI tests need a display) |
| **Blocked** | Validation on unseen physical boards and real jumper-removed boards: no images exist yet. Pi 5 not measured. |

## Checkpoints

- V5: `v5_work/weights/` — `v5_pcbx_yolo26n.pt`, `v5_foldA_last.pt`, `v5_foldB_last.pt`, `SHA256SUMS.txt`
- V4 and V3 backups: unchanged, in `v4_work/` and `v3_work/`

## Resume

```bash
cd pcbx_inspection
(cd ../v5_work && sha256sum -c weights/SHA256SUMS.txt)
python -m pytest -q tests
python test_program.py                 # pcb_x_v5
```

New images:
1. Annotate them and review in Label Studio.
2. Add them to `training/pcbx_v5/annotations/pcbx_annotations.json` with a `capture_id`.
3. Run `build_v5_dataset.py --test-captures ...`, then `train_v5.py`, then `eval_pcbx.py`.
4. Export to NCNN, then `check_ncnn_parity.py`, then install into the profile.

## Environment

- `/home/claude/venv`: Python 3.13, ultralytics 8.4.218, ncnn; no Tk.
- `/home/claude/ctkvenv`: Tk, for GUI tests and screenshots on Xvfb :99.
- V5 datasets: `/home/claude/v5/datasets/{foldA,foldB,foldall}`. They can be rebuilt with `build_v5_dataset.py`, seed 0.
