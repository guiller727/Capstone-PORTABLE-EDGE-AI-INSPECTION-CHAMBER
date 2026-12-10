# V4 — PCB X image capture plan

This is what to capture next so the PCB X model can be trained **and honestly tested**.

Right now there is **one photo per side** of **one board**, taken with a phone on a patterned mat. That is enough to show the method works. It is not enough to prove that a good board passes, because any test photo would be the training photo.

## 1. How much to capture

| Phase | Boards | Images per side | Total | What it gives you |
|---|---|---|---|---|
| **Minimum to test honestly** | 3 good boards (or 1 board, 3 separate sessions) | 30 | 180 | Train on sessions 1–2, test on session 3. First real PASS/FAIL accuracy. |
| **Recommended first model** | 5–8 good boards + 2–3 boards with real defects | about 120 | about 250 | Enough examples for the one-off parts (T1, F1, VAR1, C13, L1, C10). Test on unseen boards. |
| **Production target** (your original plan) | 10+ boards | 250 | 500 | Stable detection under normal variation. |

Why so few one-off parts matters: the front has only **one** transformer, fuse, varistor, film capacitor and ceramic capacitor per board. Each image adds only one example of each. With the recommended plan you get about 120 examples of each per side.

You do not need 250 *nearly identical* images. Ten different situations with 25 images each is worth more than 250 shots of one situation.

## 2. Capture with the chamber (preferred)

Use the real chamber, cameras, LEDs and matte nest, so the training images look exactly like the images the inspection program sees:

```bash
cd pcbx_inspection
python tools/capture_dataset.py --board B03 --note good --count 5          # V2 tool
python tools/capture_dataset.py --board B11 --note missingR1 --count 10
```

Use one **capture session id** (`capture_id` in the annotation file) per board per day, for example
`B03_2026-12-10` (board id from `--board` + date). The V4 dataset builder splits by that id, so near-identical frames never end up in both train and test.

## 3. Shot list (per board, per side)

| # | Variation | How | Count |
|---|---|---|---|
| 1 | Normal | Board in the nest, normal LED level | 5 |
| 2 | Orientation | Turned 180° in the nest (the program corrects this) | 5 |
| 3 | Position | Shifted about 2–5 mm and rotated by up to ±3° inside the nest | 5 |
| 4 | Lighting | LED brightness −30 %, −15 %, +15 % (settings), and each LED strip alone | 5 |
| 5 | Focus / exposure | LensPosition ±0.5 from the calibrated value; exposure −1/+1 step | 4 |
| 6 | Reinsert | Take the board out and put it back (different small offsets) | 6 |

That makes **30 images per side per board session**.

**Defect boards** (desolder or leave out parts on spare boards; never edit images for the test set):

- missing parts on Side B: R1, C8, D3, IC1, R6, D7;
- missing parts on Side A: C3, C10, VAR1, F1, CN1;
- shifted or rotated parts: resistor bent 2 mm, electrolytic tilted;
- wrong part: a ceramic capacitor where a resistor belongs, a smaller electrolytic.

Capture 10 images per defect board per side.

If you must use a phone for now:
- shoot straight down from about 25–30 cm on a **plain dark matte** background (not the patterned mat);
- no flash;
- avoid reflections on the electrolytic caps;
- keep the whole board in the frame with a margin.

## 4. Annotation workflow

1. Import the images into Label Studio with `training/pcbx_v4/label_studio/labeling_config_v4.xml`. It has 12 classes plus a reference designator field (R1, C3, …).
2. To pre-fill boxes, use `tasks_pcbx_v4_preannotated.json` as an example of the format, or run the current V4 model and import its boxes as *predictions*. **Every box must be checked and corrected by a person.** Never train on unchecked pre-annotations.
3. Box rule: a tight box around the body as seen from above, including the SMD end terminations, the D8 tab and the IC1 pins. Leave out bare pads and silkscreen outlines.
4. Export, then convert to `training/pcbx_v4/annotations/pcbx_annotations.json`: one entry per image with `side`, `capture_id` and the boxes in canvas pixels. Then rebuild:
   ```bash
   python training/pcbx_v4/build_v4_dataset.py --fold all --test-captures b07_2026-12-12 \
          --val-captures b06_2026-12-12 --out datasets_v4/session_split
   python training/pcbx_v4/train_v4.py --data datasets_v4/session_split/data.yaml --name v4_sessions --epochs 60
   python training/pcbx_v4/eval_pcbx.py --model v4_work/runs/v4_sessions/weights/best.pt --region all ...
   ```

## 5. Parts that are hard to tell apart

| Pair | Why | How it is handled |
|---|---|---|
| resistor vs smd_capacitor (back) | Both are small rectangles. Resistors are black with printed codes; the capacitors are plain beige or grey. | Separate classes; needs many examples. The golden reference also checks the expected class at each position. |
| D8 (DPAK diode) vs ic8 / transistor | D8 is a TO-252 package that looks like a regulator. | Labeled `diode` (by its designator). The position in the golden reference resolves any confusion. |
| D7 (glass MELF) vs resistor | Glass body with a colour band | Labeled `diode`; collect more examples. |
| C10 (blue ceramic disc) vs VAR1 (blue varistor disc) | Same colour, similar shape | Separate classes. Different size and position; the golden position check catches a swap. |
| L1 (common-mode choke) vs T1 (transformer) | Both are wound parts | Separate classes (`inductor`, `transformer`). They are very different in size. |
| Resistor values (103 vs 1962 …) | Same package | Not separated by the detector. Use marking verification against golden crops (see the OCR discussion) if needed. |
