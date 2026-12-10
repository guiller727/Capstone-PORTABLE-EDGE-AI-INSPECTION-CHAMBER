# Chamber lighting (current prototype): two always-on USB light bars

Status:
* **decided design**, software configured (`LIGHTING` backend `dummy`);
* **not yet built or tested in the chamber**. Everything below marked ☐ must be checked by the team. Nothing here was measured on real hardware.

## 1. Arrangement

| Item | Choice |
|---|---|
| Lights | 2 × USB COB/LED light bar, cool white ≈ 6000–6500 K, frosted cover / diffuser |
| LED Bar 0 | mounted on **Camera 0's side** (`lower` camera, CSI CAM0, looks up at the board's underside) |
| LED Bar 1 | mounted on **Camera 1's side** (`upper` camera, CSI CAM1, looks down) |
| Power | 1 × two-port USB **wall charger**, separate from the Raspberry Pi's 27 W supply; each bar on its own port |
| Control | **none**: both bars are ON whenever the charger has mains power, whether the Pi is running or not |
| Software | `main_software/config.py`: `LIGHTING["backend"] = "dummy"` |

```text
 mains ──► [ Two-port USB wall charger ] ──USB port 1──► LED Bar 0 (Camera 0 side)
                                         └─USB port 2──► LED Bar 1 (Camera 1 side)

 mains ──► [ Raspberry Pi 27 W USB-C supply ] ──► Raspberry Pi 5 ──CSI CAM0──► Camera 0 (lower)
                                                                └─CSI CAM1──► Camera 1 (upper)
                                                                └─HDMI/USB──► Waveshare 7" LCD

 No wire between the light bars and the Pi (no USB, no GPIO, no shared ground needed).
```

**Do not power the bars from the Pi's USB ports.** Those ports share one current limit (1.6 A with the 27 W supply) with the display and other USB devices. Lighting there would compete with them and could cause undervoltage during inspection.

## 2. What the software does with this lighting

* **Main Software:** `LedController` uses the `_Dummy` driver: no GPIO or SPI is opened, and LED calls in the capture sequence are no-ops (a debug log line).
  * Cameras capture one after the other (`CAMERA_ORDER`: upper, then lower) with both bars on.
  * `LED_SETTLE_S` (0.30 s) still runs before each capture; it now acts as a short stabilization delay.
  * The LED brightness setting in Settings has no effect.
* **Hardware Test Software:** detects the `dummy` backend and runs in **external-lighting mode**:
  * no LED buttons;
  * any LED command raises an error, and the tests check that none is sent;
  * a manual **Lighting checklist** and a **Combined capture** test are offered.
* **Test Software:** unaffected (files only).
* **Cannot do:** the Pi **cannot** switch the bars off, dim them, or detect whether they are lit, other than through the camera images.
* **Inactive alternatives:** the `ws2812_spi` and `gpio_mosfet` backends remain in the code but are not used. See `LED_SYNCHRONIZATION_FUTURE.md`.

## 3. Power – check before buying and before connecting

The exact light-bar and charger models are not chosen yet, so **no numbers are assumed here**. Fill in this table from the product labels and datasheets:

| # | Check | Where to find it | Value | OK? |
|---|---|---|---|---|
| P1 | Light bar input voltage (must be 5 V USB) | label / listing | | ☐ |
| P2 | Light bar power or current (W or A), each | label / listing; or measure with a USB power meter | | ☐ |
| P3 | Combined current of both bars (P2 × 2) | | | ☐ |
| P4 | Charger total output rating (W) | charger label | | ☐ |
| P5 | Charger output **per port when both ports are used** (often lower than the single-port maximum; look for "total" or "shared" on the label) | label / datasheet | | ☐ |
| P6 | P5 ≥ each bar's current **with margin (≥ 25 %)**, and P4 ≥ P3 with margin | | | ☐ |
| P7 | USB cables: rated for the current, length fits the chamber, strain relief | | | ☐ |
| P8 | Connectors seated firmly; no adapter that limits current | | | ☐ |
| P9 | Bars and cables stay cool to the touch after 30 min on, inside the closed chamber | measure | | ☐ |
| P10 | No visible flicker. Also check camera images for dark bands; a cheap driver can flicker invisibly | Hardware Test images | | ☐ |

**Do not assume a two-port charger gives its full rated current on both ports at once.** Many split the total between the ports.

## 4. Optical validation in the real chamber (both lights on)

Both bars light the board from both sides at the same time. That can cause:
* light around the PCB edges and through holes;
* glare;
* uneven light and shadows;
* light from one side reaching the opposite camera.

The team must check this **before** accepting the arrangement and before collecting V5.1 training images.

**Procedure** (Pi, final chamber, good board, door closed):

1. Hardware Test → **Combined capture** (both lights on → stabilization delay → Camera 0 → Camera 1). Images are saved as PNG in `hardware_test_software/output/<time>/`.
2. Repeat for the good board front-up and back-up (flipped), at 0° and 90°.
3. Check each image against the table and record the result.

| # | Check | How | Result | Notes / image |
|---|---|---|---|---|
| O1 | Camera 0 image usable with both lights on | quality values in the test result (sharpness, mean, saturated) + by eye | ☐ | |
| O2 | Camera 1 image usable with both lights on | same | ☐ | |
| O3 | No bright spots from light through PCB holes (mounting holes, through-hole pads) | zoom into the PNG | ☐ | |
| O4 | Light from the other side does not wash out the board edge or cause lens flare | compare: same image with the *other* bar unplugged | ☐ | |
| O5 | Small parts and markings stay readable (R9, C11, D7 area, IC1 text) | zoom | ☐ | |
| O6 | No reflection hides a small part (solder joints, metal cans, electrolytic tops) | by eye | ☐ | |
| O7 | Even light across the board (no dark corner) | by eye; corners vs centre | ☐ | |
| O8 | Exposure and white balance stable over 10 repeated captures | compare `mean` in 10 results; colours by eye | ☐ | |
| O9 | Both cameras give similar quality under the same lighting | compare O1/O2 values | ☐ | |
| O10 | Images still work with the inspection pipeline | Hardware Test **Orientation test**: all 8 placements correct, good board PASS | ☐ | |

**Comparing with one bar unplugged (O4)** is the simplest way to see the effect of the opposite light, since the software cannot switch the bars.

**If the result is not acceptable**, try these physical changes one at a time, and record the reason and the before/after images:
* move or angle the bars away from the opposite camera's line of sight;
* add or strengthen the diffusers;
* add a partition or light shield around the board edge between the two sides (leave the camera views clear);
* use matte, non-reflective interior surfaces (black or near-white; mind the board-outline contrast, `v5_weakness_review.md` W10);
* adjust camera angle or height;
* adjust `ExposureTime`, `AnalogueGain` and `ColourGains` in `config.py` (TUNE), then re-run O1–O10.

If simultaneous lighting cannot be made acceptable, the sequential alternative is documented in `LED_SYNCHRONIZATION_FUTURE.md`. Changing to it is a hardware decision, not a software switch.

## 5. Calibration after the lighting is accepted

See `../v5_weakness_review.md` §3.4 (quality-gate limits) and `../hardware_guide.md` (focus, exposure, lens calibration).
