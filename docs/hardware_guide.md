# Hardware guide

All values below are read from `main_software/config.py`. Lines marked `# TUNE` there must be measured on the real chamber. **None of this hardware has been tested by the software yet.** Use the Hardware Test Software (§6) first.

The original mechanical/electrical design notes are in `history/A_Hardware.md`.

## 1. Parts

| Part | Used as |
|---|---|
| Raspberry Pi 5, 4 GB | runs everything (NCNN inference on the CPU) |
| 2 × Raspberry Pi Camera Module 3 (IMX708) | `lower` on **CAM/DISP0** (looks up), `upper` on **CAM/DISP1** (looks down). Pi 5 needs the *Standard-Mini* (22-pin) camera cables. |
| 2 × WS2812B strip, 24 LEDs each | `top` strip lights the upper camera's view, `bottom` strip the lower camera's view |
| 5 V LED supply + 3.3 V→5 V level shifter (data) | LED power; common ground with the Pi |
| Push button, drawer/door switch, status LED | START (GPIO17, pin 11), door (GPIO27, pin 13), status LED (GPIO22, pin 15) |
| Waveshare 7 inch HDMI LCD (B), code 10829 | 800 × 480 panel (the UI is checked at 800 × 400 and 800 × 480) |
| Matte nest / tray | **near-white or near-black** (see §5) |

## 2. Cameras (`config.CAMERAS`)

| | upper | lower |
|---|---|---|
| connector / `camera_num` | CAM1 / 1 | CAM0 / 0 |
| still size | 2304 × 1296 (2 × 2 binned) | same |
| controls | ExposureTime 8000 µs, AnalogueGain 1.0, AWB off with ColourGains (1.8, 1.6), manual focus LensPosition 8.0 dioptres (= 0.125 m) | same |
| LED strip (`led`) | `top` | `bottom` |
| flush frames after LED on | 2 | 2 |

* Check the numbering on the Pi with `rpicam-hello --list-cameras`. libcamera normally reports CAM0 as 0 and CAM1 as 1.
* If the numbering differs, change `camera_num`. The Hardware Test Software shows which camera is which.
* Both cameras are **opened once and stay open** for the session. Captures are **sequential**: upper, then lower, one LED strip at a time (`CAMERA_ORDER`).

## 3. Lighting (`config.LIGHTING`)

* Backend `ws2812_spi`: one data line from **SPI0 MOSI = GPIO10 (pin 19)** at 6.4 MHz.
  * The WS2812 waveform is generated as SPI bytes (`lighting/led_controller.py`), because the PWM/DMA method does not work the same way on the Pi 5's RP1 chip.
  * Enable SPI (`install_pi.sh` does it).
* The two strips are **chained**: LEDs 1–24 = `top`, LEDs 25–48 = `bottom`, colour order GRB, white at brightness 0.6 (keep < 0.8 for current and heat).
* `LedController.light(side)` sends **one frame** with only that strip on. The Main Software never lights both strips during inspection.
* `LED_SETTLE_S = 0.30` s between LED on and capture (TUNE).
* Alternative backend `gpio_mosfet` (two plain white strips on GPIO12/13 through MOSFETs) and `dummy` (no hardware).

## 4. Display

* Native resolution 800 × 480. The Main Software runs full screen (`FULLSCREEN = True`) and picks its text sizes from the screen height (`gui/theme.py`).
* Waveshare's setup notes for the Raspberry Pi set the HDMI mode with `hdmi_cvt 800 480 60 6 0 0 0`. On Pi 5 / Bookworm the panel is normally detected automatically. If not, add `video=HDMI-A-1:800x480@60` to `/boot/firmware/cmdline.txt` (verify on the Pi).

## 5. Tray / background

The automatic board outline search (`vision/board_alignment.py`) needs strong contrast between board and background. In simulation:
* a **near-white** (≈230) or **near-black** (≈15) background worked for both sides at all four angles;
* **mid-grey (120–180) and coloured backgrounds failed for Side A**.

Check the real nest with the Hardware Test Software's orientation test before mounting the final material.

A 90°-rotated board needs 115 mm + margin of vertical field of view. At 2304 × 1296 that is about ≤ 11 px/mm, still above the 10 px/mm inspection canvas. Confirm with the camera height in the chamber.

## 6. Hardware Test Software (check before inspection)

`hardware_test_software/run_hardware_test.sh`. Stop the Main Software first: only one program can own the cameras and the SPI LEDs.

| Name in the program | Hardware (from config) |
|---|---|
| Camera 0 | `lower` camera, CAM0 |
| Camera 1 | `upper` camera, CAM1 |
| LED 0 | `bottom` strip, LEDs 25–48 (lights Camera 0's view) |
| LED 1 | `top` strip, LEDs 1–24 (lights Camera 1's view) |

Tests:
* Camera 0, Camera 1 (detect, open, live preview, still, save, release);
* Both cameras (open together, capture one after the other, no interference);
* LED 0 / LED 1 on, off and test (verified by the brightness of the paired camera, else by the operator);
* **Full sequence:** LED 0 ON → Camera 0 → LED 0 OFF → LED 1 ON → Camera 1 → LED 1 OFF → both images shown. A failed capture switches all LEDs off. Both strips are never on together; this is enforced by `SafeLeds` and recorded.
* **Orientation test:** 8 guided placements (front up / back up – physically flipped – × 0/90/180/270°). Each runs the full sequence and the Main Software's own analysis (side identification, rotation, inspection verdict).

Note: the user-facing step order (Camera 0 first) differs from the Main Software's inspection order (`CAMERA_ORDER` = upper/Camera 1 first). Both are sequential with one strip on at a time. Sides are identified from the markings, not from the camera.

Results: `hardware_test_software/output/<date_time>/` (images, `results.jsonl`) and `output/hardware_test.log`.
