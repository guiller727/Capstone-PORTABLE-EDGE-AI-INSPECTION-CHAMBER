# PCB X Inspection System – Portable Edge-AI Inspection Chamber

Capstone project: a portable chamber that inspects the **PCB X** power-supply board with two cameras and an on-device AI model on a **Raspberry Pi 5**. It reports each board as **PASS**, **FAIL** or **REVIEW**.

> **Project status (December 2026).** The software is complete and tested on a PC. That includes 53 simulated inspection scenarios run through both applications (`evidence/v5_validation/report.md`).
> * The **V5 model was trained on one photo per side of one board**. Its accuracy on real, unseen boards is **unknown**.
> * Some defects are **not** reliably detected yet (for example a missing D7, or an extra tiny resistor).
> * **No test on the physical Raspberry Pi, cameras or LEDs has been done yet.** Use the Hardware Test Software first (`docs/testing_guide.md`).

## What it does

* **Two-sided inspection in one insertion:** the upper camera sees one face, the lower camera the other. Each image is identified as **Side A (front)** or **Side B (back)** from the board's own markings, so a board inserted upside-down or rotated (0/90/180/270°) is still inspected correctly.
* **Detection:** one **YOLO26n** model (13 component classes) runs with **NCNN** on the Pi's CPU.
* **Comparison with a golden reference:** every expected part (16 on Side A including jumper JMP02, 21 on Side B) is matched by position in millimetres and checked for presence, class and position tolerance.
* **Verdicts:** rule-based PASS / FAIL / REVIEW. Uncertain cases are never guessed: they go to REVIEW for a person to decide.
* **Logging:** every board gets a record (images, overlays, JSON, CSV) and an HTML report from the History window.

## The three programs

| Program | Folder | Use | Hardware |
|---|---|---|---|
| **Main Software** | `main_software/` | The chamber application: START button → both cameras → inspection → verdict | Raspberry Pi 5, 2 × Camera Module 3, WS2812B LEDs, 7" LCD |
| **Test Software** | `test_software/` | Inspect photos chosen from files (same models, golden reference and code as the Main Software) | Any PC (Windows/Linux/macOS) or the Pi |
| **Hardware Test Software** | `hardware_test_software/` | Check both cameras, a combined capture with the lights on, the lighting (checklist) and the 4 placement orientations | Raspberry Pi (or `--simulate` on a PC) |

The Test Software and the Hardware Test Software **import their inspection code, models and configuration from `main_software/`**, so all three always use the same code. Each program starts independently.

## Repository layout

```text
README.md  LICENSE  CHANGELOG.md  requirements.txt  pytest.ini  .gitignore  .gitattributes
docs/                    current documentation (start with technical_handoff.md); history/ = earlier reports
main_software/           Main Software + the shared core (config, models, vision, inspection, GUI)
test_software/           Test Software (file-based inspection)
hardware_test_software/  Hardware Test Software
training/                datasets builders, annotations, training/export scripts, checkpoints/, history/
dummy_dataset/           real photos + scenario definitions + generator for simulated test images
tests/                   unit/, integration/, hardware/, validation/
evidence/                validation results, screenshots, simulation outputs
```

Details of every folder and important file: [`docs/technical_handoff.md`](docs/technical_handoff.md).

## Requirements

**Hardware (chamber):** Raspberry Pi 5 (4 GB) with its own 27 W supply; 2 × Raspberry Pi Camera Module 3 (CSI CAM0 and CAM1); **lighting: 2 × USB COB/LED light bars (cool white, diffused) on a separate two-port USB wall charger, always on, not connected to the Pi** (`LIGHTING` backend `dummy`; details `docs/hardware/usb_lighting.md`); START button (GPIO17), drawer switch (GPIO27), optional status LED (GPIO22); Waveshare 7 inch HDMI LCD (B), code 10829 (800 × 480; the UI is also checked at 800 × 400). See `docs/hardware_guide.md`.

**Software:**
* Pi: Raspberry Pi OS 64-bit (Bookworm) and Python 3.11+; packages from `main_software/install_pi.sh`.
* PC: Python 3.10–3.13 with `requirements.txt`.
* Same `ultralytics==8.4.218` everywhere.

## Install and run

```bash
git lfs install                       # models, checkpoints and dataset images are stored with Git LFS
git clone <repo-url> ~/Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER
cd ~/Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER
```

**Raspberry Pi (Main Software + Hardware Test Software):**
```bash
cd main_software && chmod +x install_pi.sh run_pcbx.sh && ./install_pi.sh && sudo reboot
../hardware_test_software/run_hardware_test.sh        # 1) check cameras and LEDs first
python main.py --profile pcb_x_v5 --windowed          # 2) Main Software (or ./run_pcbx.sh for the appliance)
```
`config.py` ships with `ACTIVE_PROFILE = "pcb_x"`, an **empty template**. Choose **pcb_x_v5** once in *Settings → Profile & model → Use this profile* (it is saved to `config/settings.json`), or start with `--profile pcb_x_v5`. Otherwise the Main Software shows NOT READY.

**PC (Test Software):**
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python test_software/test_program.py --windowed       # pick images with "Select image(s)..."
python test_software/test_program.py --cli dummy_dataset/real/pcbx_front_sideA.png dummy_dataset/real/pcbx_back_sideB.png --corners dummy_dataset/real/corners.json
```

**Hardware Test Software without hardware:** `python hardware_test_software/hardware_test.py --simulate`

**Tests:** `python -m pytest -q` (86 tests: 80 run on a PC with Tk; the 6 physical tests run only on the Pi with `PCBX_PHYSICAL=1`). Full instructions: `docs/installation_guide.md` and `docs/testing_guide.md`.

## Inspection profiles (`main_software/models/`)

| Profile | Model | Status |
|---|---|---|
| **`pcb_x_v5`** | V5 YOLO26n, 13 classes incl. `jumper` (JMP02) | **Latest. Use this.** Trained on 1 photo per side. |
| `pcb_x_v4` | V4 YOLO26n, 12 classes | Previous version (backup / comparison) |
| `pcb_x_public_demo` | V3 model trained on public data (5 classes) | Demo only: 15 front parts are NOT_CHECKED |
| `pcb_x` | none (template + `*.example.json`) | Template for a new profile |

## Training / retraining

See `docs/training_guide.md`. In short:
1. Capture with the chamber (capture list in `evidence/v5_validation/report.md`).
2. Annotate in Label Studio (`training/pcbx_v5/label_studio/`).
3. Build the dataset with `training/pcbx_v5/build_v5_dataset.py`.
4. Train with `training/pcbx_v5/train_v5.py`, starting from `training/checkpoints/v5/v5_pcbx_yolo26n.pt`.
5. Export to NCNN with `training/export.py`.
6. Compare against V5 on held-out images before replacing it.

## Models and large files

Model weights (`*.pt`, `*.ncnn.bin`), checkpoints and dataset images are in the repository through **Git LFS** (`.gitattributes`); there is no separate download. If they were cloned without LFS (files of about 130 bytes), run `git lfs pull`. Checksums: `training/checkpoints/*/SHA256SUMS.txt`.

## Datasets and licences

* **PCB X images and annotations:** the project's own (two photos of one board), in `dummy_dataset/real/` and `training/pcbx_v*/annotations/`.
* **Public data used for V3 pre-training:** *PCB Component Detection Dataset* (GitHub `wangshnegqi/pcb-component-detection-dataset-yolo`), **CC BY 4.0**; it was changed for this project (classes renamed/merged, images tiled).
* **Comparison model only:** `ParsaVictor/pcb-component-detection-yolo26` (MIT; data CC BY 4.0). Details: `docs/history/V3_DATASETS_MODEL_AND_TEST_PROGRAM.md` §1.
* **Code licence:** MIT (`LICENSE`). **Note:** Ultralytics (YOLO) is AGPL-3.0, and Ultralytics states that models trained with it fall under AGPL-3.0 unless you have an Enterprise licence. This is fine for academic use; check it before any commercial use.
