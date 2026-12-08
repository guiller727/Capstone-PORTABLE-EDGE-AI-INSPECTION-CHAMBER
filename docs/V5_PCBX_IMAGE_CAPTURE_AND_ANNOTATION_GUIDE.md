# V5 — PCB X image capture and annotation guide (with JMP02)

This guide adds to `V4_PCBX_IMAGE_CAPTURE_PLAN.md`; everything there still applies. The V5 data is the same as V4's: **one photo per side of one board**. V5 cannot be validated on unseen physical boards until the images below exist.

## 1. Minimum set to validate V5 (and JMP02)

| Group | Boards | Per side | Notes |
|---|---|---|---|
| Good boards, separate sessions | 3 (or 1 board × 3 days) | 30 | Same shot list as V4 §3. Use these for training and validation. |
| **Unseen good board for the final test** | 1–2 more | 30 | **Never used for training.** This is where "a good board PASSES" gets proven. |
| Defect boards (real, not edited) | 2–3 | 10 each | See §3 |

## 2. JMP02-specific shots (Side A)

JMP02 is a bare tinned wire link, about 13.7 mm long between its solder ends and about 1 mm wide in the image. It runs vertically below C2 and left of T1, next to the "JMP02" silkscreen (canvas x 56.4–57.5 mm, y 22.3–36.0 mm).

| # | Shot | How | Count per board |
|---|---|---|---|
| J1 | Installed correctly, normal light | Board in the nest, standard LED level | 5 |
| J2 | Camera position varied | Board shifted 2–5 mm and rotated ±3° in the nest; also turned 180° | 5 |
| J3 | Lighting varied | LED −30 %, −15 %, +15 %; one LED strip off (shadows along the wire) | 5 |
| J4 | Normal wire variation | If you have several boards: bowed, slightly raised, more or less solder at the ends | all boards |
| J5 | Connection points clear | Both solder ends sharp: check focus (LensPosition) on the wire | in every shot |
| J6 | **Jumper removed** | Only on a scrap or spare board: desolder JMP02, then capture J1–J3 | 10 |
| J7 | Jumper moved / wrong | Spare board: a wire in the wrong holes or bent across to a pad | 5 |
| J8 | Partly hidden / low contrast | A component lead or tape over part of the wire; dim light | 5 |

**Do not** edit photos to remove the wire for the test set. Edited images are only a pipeline check; real J6–J8 boards are the proof.

## 3. Other defect boards (from V4, still needed)

- **Side B missing:** R1, C8, D3, IC1, R6, D7.
- **Side A missing:** C3, C10, VAR1, F1, CN1, JMP02.
- **Shifted or tilted parts.**
- **Wrong part in a place.**

## 4. Annotation rules for V5 (13 classes)

Classes: resistor, smd_capacitor, diode, ic8, electrolytic_cap, film_capacitor, ceramic_capacitor, varistor, fuse, inductor, transformer, connector, **jumper**.

**General:**
- Draw a tight box around the visible body seen from above.
- For SMD chips, include the end terminations but not the bare solder pads, lead stubs or solder blobs.
- V5 corrected 9 boxes that had included pads (`training/pcbx_v5/annotations/review_log_v5.json`).

**Jumper:**
- Draw a box that follows the wire from one solder end to the other, about 1–1.5 mm wide.
- Do **not** include the "JMP02" text, nearby traces or surrounding board.
- A plain box is enough while the wire is straight and lies along an image axis, as it does on PCB X.
- Switch to oriented boxes (YOLO-OBB) or segmentation only if a board design has a diagonal or curved link. A plain box around a diagonal wire would mostly cover board, not wire.

**Workflow:**
1. In Label Studio, use config `training/pcbx_v5/label_studio/labeling_config_v5.xml` and import `tasks_pcbx_v5_review.json` as **predictions**.
2. For every box, choose "box OK", "box corrected" or "wrong class".
3. The pre-filled boxes are Claude's drafts. They are **not team-verified** until you mark them.

**Rebuild and retrain:**

```bash
python training/pcbx_v5/build_v5_dataset.py --fold all --test-captures <unseen board ids> \
       --val-captures <one board id> --out datasets_v5/session_split
python training/pcbx_v5/train_v5.py --data datasets_v5/session_split/data.yaml --name v5_sessions --epochs 60
python training/pcbx_v5/eval_pcbx.py --model v5_work/runs/v5_sessions/weights/best.pt --region all \
       --annotations <annotations of the unseen boards> --out v5_work/eval/unseen_boards.json
```

## 5. Getting the blocked public datasets

These sites are blocked from the build workspace:
- Kaggle "pcb-fault-detection" (the CC0 set with 1,410 images)
- Roboflow Universe (several CC BY 4.0 sets, including one with a **Jumper** class)

Two ways to get them:

1. **Download them yourself:**
   - Kaggle: free account → dataset page → Download.
   - Roboflow: free account → dataset → "Download dataset" → YOLOv8 format.

   Put them in `datasets_public/` and map their classes in `build_v5_dataset.py`. For the Kaggle set:

   | Kaggle class | V5 class |
   |---|---|
   | Transformer | transformer |
   | Mov | varistor |
   | Cap1–Cap4 | electrolytic_cap (check by eye) |
   | Resistor | resistor |
   | MOSFET | drop those images, or add a class |

2. **Allow the sites for Claude:** on claude.ai, a paid individual plan can add allowed domains under **Settings → Capabilities**; on Team or Enterprise plans an admin does it under Organization settings. Allow `kaggle.com`, `storage.googleapis.com` (Kaggle downloads) and/or `roboflow.com`, and the download can then be scripted here.
