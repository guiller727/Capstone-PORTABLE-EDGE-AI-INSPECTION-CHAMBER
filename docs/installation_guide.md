# Installation guide

## 1. Get the code (any machine)

```bash
git lfs install                      # once per machine: models and images are Git LFS files
git clone <repo-url> Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER
cd Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER
git lfs pull                         # only needed if the clone was made without LFS
```

**Check the models arrived:** `main_software/models/pcb_x_v5/top/best_ncnn_model/model.ncnn.bin` must be several MB, not about 130 bytes (an LFS pointer). Checksums are in `training/checkpoints/*/SHA256SUMS.txt`.

## 2. Raspberry Pi 5 (Main Software + Hardware Test Software)

Raspberry Pi OS 64-bit (Bookworm) with desktop, updated:
```bash
cd main_software
chmod +x install_pi.sh run_pcbx.sh ../hardware_test_software/run_hardware_test.sh
./install_pi.sh          # apt: picamera2, tk, gpiozero/lgpio; enables SPI; venv ~/pcbx-venv
                         # (--system-site-packages), numpy pinned to the system version,
                         # CPU-only torch, then requirements.txt (ultralytics==8.4.218, ncnn, spidev ...)
sudo reboot
```

**Lighting (current):** plug the two USB light bars into their **own** two-port USB wall charger, not into the Pi (`hardware/usb_lighting.md`). `config.py` is already set to `LIGHTING["backend"] = "dummy"`, so nothing else is needed. `install_pi.sh` still enables SPI for the inactive WS2812B alternative; that is harmless.

Then:
```bash
source ~/pcbx-venv/bin/activate
cd ~/Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER
python -m pytest -q                                   # all software tests (no hardware needed)
hardware_test_software/run_hardware_test.sh           # 1) hardware check
cd main_software && python main.py --profile pcb_x_v5 --windowed   # 2) Main Software
```

* **Select the profile once:** Settings → Profile & model → `pcb_x_v5` → *Use this profile*. It is saved in `main_software/config/settings.json`; after that `./run_pcbx.sh` starts the appliance with V5.
* **Before the first real inspection:**
  * measure the `# TUNE` values in `config.py`;
  * lens calibration: `python tools/calibrate_camera.py --camera upper|lower`;
  * check readiness: `python tools/check_profile.py`.
* **Autostart:** `deploy/pcbx.desktop` (desktop autostart; `install_pi.sh` writes a copy with this machine's path) or `deploy/pcbx.service` (systemd user service). Both expect the repository at `~/Capstone-PORTABLE-EDGE-AI-INSPECTION-CHAMBER`. Edit the path if yours differs.

## 3. PC: Test Software, tests, development (Windows / Linux / macOS)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt      # = test_software/requirements_pc.txt
python test_software/test_program.py --windowed
python -m pytest -q
```

* **tkinter:** included with the python.org installers. On Linux: `sudo apt install python3-tk`.
* **Tested with:** Python 3.12 (with Tk) and 3.13 (without Tk; the GUI tests are then skipped).
* **Main Software on a PC without hardware:** put images into `main_software/sim_images/upper/` and `lower/`, then run `python main_software/main.py --simulate --windowed --profile pcb_x_v5`.
* **Hardware Test Software on a PC:** `python hardware_test_software/hardware_test.py --simulate`.

## 4. Training machine

See `training_guide.md`. Install PyTorch for your GPU first, then `pip install -r training/requirements.txt`.
