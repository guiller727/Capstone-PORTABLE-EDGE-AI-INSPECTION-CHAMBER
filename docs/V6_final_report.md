# V6 final report – clean-up, validation, Hardware Test Software

Date: 2026-12-10. Everything here was run on a Linux PC (Python 3.12 with Tk, Python 3.13 without Tk).

> **No Raspberry Pi, camera, LED strip or LCD was available.** All hardware results below come from **simulation** and are marked as such.

## A. Repository clean-up

**Final structure:** see `technical_handoff.md` §2 (full tree with file roles).

**Top level:** `README.md`, `LICENSE` (MIT), `CHANGELOG.md`, `.gitignore`, `.gitattributes`, `requirements.txt`, `pytest.ini`, plus the folders:
* `docs/`
* `main_software/`
* `test_software/`
* `hardware_test_software/`
* `training/`
* `dummy_dataset/`
* `tests/`
* `evidence/`

**Moved:**

| From | To |
|---|---|
| `pcbx_inspection/` | `main_software/` |
| `pcbx_inspection/test_program.py`, `run_test_program.*`, `requirements_pc.txt`, `gui/test_interface.py` | `test_software/` |
| `pcbx_inspection/tests/` | `tests/unit`, `tests/integration` (+ new `tests/hardware`, `tests/validation`) |
| `v3_work/`, `v4_work/`, `v5_work/` (runs, eval, logs, test-program records) | `training/history/v3|v4|v5/` |
| weights (missing from the upload, restored from the V4/V5 build and verified against `SHA256SUMS.txt`) | `training/checkpoints/v3|v4|v5/` |
| `v5_work/test_images/` | `dummy_dataset/real/` (2 real photos) + `dummy_dataset/synthetic/v5_edited/` |
| `docs/*.md`, `SESSION_PROGRESS*.md`, old `README.md` | `docs/history/` |
| `docs/test_program_screenshots*`, `ui_preview_v2/` | `docs/images/` |

**Removed:** only exact duplicates, the root copies of `V5_PCBX_IMAGE_CAPTURE_AND_ANNOTATION_GUIDE.md` and `V5_PCBX_JMP02_AND_MODEL_IMPROVEMENT.md` (byte-identical to the copies in `docs/`, now in `docs/history/`). Logs, caches and generated test images are git-ignored, not committed. No checkpoint or model was deleted.

**Retained:**
* all four profiles (`pcb_x`, `pcb_x_public_demo`, `pcb_x_v4`, `pcb_x_v5` = latest), with NCNN files;
* all checkpoints, including the V4/V5 fold models and the V3 public model;
* all annotations, training scripts and evaluation records (including the labelled LEAKY run).

**GitHub preparation (checked with `git add` on a fresh repository):**
* 706 files, 40 of them in Git LFS (`*.pt`, `*.ncnn.bin`, dataset images), 266 MB in total;
* largest non-LFS file 1.6 MB;
* no settings file, secret or generated image staged.

The repository was delivered without `.git`, so you can push it to your own GitHub repository (`git lfs install` first).

**Entry points checked after the move:**
* `main_software/main.py`: starts; on a PC it reports NOT READY because the Pi packages are missing, as designed;
* `test_software/test_program.py`: GUI and CLI; CLI PASS on the real photos;
* `hardware_test_software/hardware_test.py`: GUI, CLI, `--simulate`;
* `main_software/tools/check_profile.py`, `training/export.py`, `training/pcbx_v5/build_v5_dataset.py`, `train_v5.py`: `--help` works.

**Tests:** 86 in total. With Tk: 80 passed, 6 skipped (physical). Without Tk: 78 passed, 8 skipped.

**Install and launch:** `installation_guide.md`. Note: `config.py` defaults to the empty `pcb_x` template. Select `pcb_x_v5` once in Settings or with `--profile`.

## B. V5 inspection validation

Full report: `evidence/v5_validation/report.md`. Every scenario for both applications: `evidence/v5_validation/results_table.md`.

* 53 scenarios. Expected results were written first, and every image was digitally simulated from the two real training photos.
* Each scenario ran three ways:
  * Test Software on the photo;
  * Test Software on a simulated chamber capture;
  * Main Software capture path on the same capture.
* **Main vs Test Software on identical images: 52/53 agree.** The exception is the Main Software's quality gate on a blurred capture.
* **Main Software:**
  * 38 correct;
  * 5 correct verdict with a different defect reason;
  * 1 safe REVIEW instead of FAIL;
  * 1 other;
  * **6 false PASS:** missing D7, extra tiny resistor, dark image, half-taped IC, low-contrast C11 (acceptable per note), hidden markers (acceptable per note);
  * **2 false FAIL:** half-hidden JMP02, V3 profile.
* **Correct:** all good-board cases (0/90/180/270°, flipped insertion); 13/14 missing parts; tolerance steps (coordinate error ≤ 0.33 mm); combined defects (FAIL wins over REVIEW); camera failure → REVIEW; blurred capture → REVIEW (Main).
* **Weaknesses and causes:** report table W1–W11. Most come from the training data (one photo per side). One is inspection logic: only the box centre is compared. One was a real bug: the Test Software single-side rule, **fixed** with a regression test.
* **No V5.1 was trained.** Any new samples would be edits of the same two photos and could only be validated on more of the same edits; the reasoning is in the report. The capture list for V5.1 is in the report.

## C. Hardware testing

| Test | Simulation (PC) | Physical Raspberry Pi |
|---|---|---|
| Camera 0 | PASS | **not run** |
| Camera 1 | PASS | **not run** |
| Both cameras in one session | PASS | **not run** |
| LED 0 / LED 1 (verified by camera brightness) | PASS / PASS; dead-LED fault → FAIL; no camera → REVIEW or operator answer | **not run** |
| Full sequence LED0 → Cam0 → LED1 → Cam1 | PASS; exact order recorded; never both LEDs on; capture fault → LEDs off + FAIL | **not run** |
| Four orientations × front/back (flipped) | 8/8 PASS: sides identified, rotations 0/270/180/90, inspection PASS (simulated chamber images) | **not run** |

What the simulation does **not** prove:
* whether the cameras are numbered as configured;
* whether the WS2812B timing over SPI on the Pi 5 drives the real strips;
* whether light leaks between the two sides;
* whether exposure, focus and the nest background suit the real chamber.

**Known hardware-related limits:**
* The automatic outline needs a near-white or near-black nest; mid-grey failed for Side A in simulation.
* A 90° placement needs about 125 mm of vertical field of view.
* The Hardware Test and Main Software cannot run at the same time (both need the cameras and SPI).
* The user-facing sequence uses Camera 0 first; the Main Software captures upper (Camera 1) first. Both are sequential with one strip lit at a time.

## D. Screenshots and evidence

| What | Where |
|---|---|
| Main + Test Software at 800 × 400: PASS (A01), FAIL (B01 missing R1, G05 combined), REVIEW (D03 uncertain part, H01 blurred capture) | `evidence/screenshots/` |
| Annotated inspection overlays for every scenario (PASS/FAIL/REVIEW) | `evidence/v5_validation/overlays/` |
| Hardware Test Software (ready, LED test, sequence PASS, orientation dialog and result) at 800 × 400 / 800 × 480 / 1024 × 600 | `evidence/hardware_test_simulation/` (**simulation**) |
| Hardware Test console run + saved captures and `results.jsonl` | `evidence/hardware_test_simulation/cli_all_simulation.txt`, `cli_output/` (**simulation**) |
| Captured Side A / Side B images from the real cameras, camera/LED results on the Pi | **not available**: to be added in `evidence/hardware_physical/` |
