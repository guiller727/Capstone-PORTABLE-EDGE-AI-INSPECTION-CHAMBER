# Hardware guide

All values below are read from `main_software/config.py`. Lines marked `# TUNE` there must be measured on the real chamber. **None of this hardware has been tested by the software yet.** Use the Hardware Test Software (§6) first.

The original mechanical/electrical design notes are in `history/A_Hardware.md`.

## 1. Parts

| Part | Used as |
|---|---|
| Raspberry Pi 5, 4 GB | runs everything (NCNN inference on the CPU) |
| 2 × Raspberry Pi Camera Module 3 (IMX708) | `lower` on **CAM/DISP0** (looks up), `upper` on **CAM/DISP1** (looks down). Pi 5 needs the *Standard-Mini* (22-pin) camera cables. |
| 2 × USB COB/LED light bar, cool white ≈ 6000–6500 K, frosted diffuser | **current lighting**: LED Bar 0 on Camera 0's side, LED Bar 1 on Camera 1's side, always on |
| 1 × two-port USB wall charger (separate from the Pi supply) | powers the two light bars; not connected to the Pi |
| Push button, drawer/door switch, status LED | START (GPIO17, pin 11), door (GPIO27, pin 13), status LED (GPIO22, pin 15) |
| Waveshare 7 inch HDMI LCD (B), code 10829 | 800 × 480 panel (the UI is checked at 800 × 400 and 800 × 480) |
| Matte nest / tray | **near-white or near-black** (see §5) |

## 2. Cameras (`config.CAMERAS`)

| | upper | lower |
|---|---|---|
| connector / `camera_num` | CAM1 / 1 | CAM0 / 0 |
| still size | 2304 × 1296 (2 × 2 binned) | same |
| controls | ExposureTime 8000 µs, AnalogueGain 1.0, AWB off with ColourGains (1.8, 1.6), manual focus LensPosition 8.0 dioptres (= 0.125 m) | same |
| LED strip (`led`) – only used by the inactive switched-LED backends | `top` | `bottom` |
| frames discarded before each capture (`flush_frames`) | 2 | 2 |

* Check the numbering on the Pi with `rpicam-hello --list-cameras`. libcamera normally reports CAM0 as 0 and CAM1 as 1.
* If the numbering differs, change `camera_num`. The Hardware Test Software shows which camera is which.
* Both cameras are **opened once and stay open** for the session. Captures are **sequential**: upper, then lower (`CAMERA_ORDER`), with both USB light bars on (current lighting).

## 3. Lighting (current prototype: always-on USB light bars)

Full details, power checks and the optical validation: **`hardware/usb_lighting.md`**.

* Two USB light bars on their own two-port USB wall charger, ON continuously. They are not connected to the Pi (no USB, no GPIO).
* `config.py`: `LIGHTING["backend"] = "dummy"`. The software never switches lights. The capture sequence's LED calls are no-ops, and `LED_SETTLE_S` (0.30 s) acts as a stabilization delay before each capture.
* Cameras still capture one after the other (upper, then lower) with both lights on.
* **Must be verified in the chamber:** light leaking to the opposite camera, glare and bright holes (`hardware/usb_lighting.md` §4).

**Inactive alternatives** (code kept, not used): `ws2812_spi` and `gpio_mosfet`. Their settings stay in `config.LIGHTING`. See `hardware/LED_SYNCHRONIZATION_FUTURE.md`.
* `ws2812_spi`: two chained WS2812B strips (24 + 24 LEDs, GRB) on SPI0 MOSI GPIO10, 6.4 MHz.
* `gpio_mosfet`: two plain strips on GPIO12/13 through MOSFET modules.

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

`hardware_test_software/run_hardware_test.sh`. Stop the Main Software first: only one program can own the cameras.

With the current lighting (`dummy` backend) the program runs in **external-lighting mode**:

| Test | Checks |
|---|---|
| Camera 0 / Camera 1 | detected (libcamera), opened, live preview, still captured, **saved as PNG and read back**, released; open/capture time; quality values |
| Both cameras | both open at once, sequential capture, Camera 0 again after Camera 1, pictures differ, both saved and read back |
| **Combined capture** | both lights on (externally) → stabilization delay → Camera 0 → Camera 1 → lights stay on. Durations, image paths, quality values; **0 LED commands sent** |
| **Lighting checklist** | software config (automatic) + operator confirms: charger on, bars not on the Pi, LED Bar 0 lit, LED Bar 1 lit, saved images reviewed |
| Orientation test | 8 guided placements (front up / back up – physically flipped – × 0/90/180/270°). Each runs the combined capture and the Main Software's analysis: side per camera, rotation correction, inspection verdict |

| Name in the program | Hardware (from config) |
|---|---|
| Camera 0 | `lower` camera, CAM0 |
| Camera 1 | `upper` camera, CAM1 |
| LED Bar 0 | the bar on Camera 0's side |
| LED Bar 1 | the bar on Camera 1's side |

**Status meanings:**
* **PASS** = the operation succeeded and was verified.
* **FAIL** = it failed.
* **REVIEW** = the hardware was found but the result could not be completed or verified. Example: lights cannot be confirmed by software, so the checklist stays REVIEW until a person answers.

A camera is never PASS just because it opens; it must deliver a readable, saved picture.

Results: `hardware_test_software/output/<date_time>/` (PNG images, `results.jsonl`) and `output/hardware_test.log`.

With a switched-LED backend (inactive alternative), the program shows the LED 0/1 ON/OFF/test buttons and the LED 0 → Camera 0 → LED 1 → Camera 1 sequence instead.
