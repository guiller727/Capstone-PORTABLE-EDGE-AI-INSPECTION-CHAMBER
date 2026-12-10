# Hardware Test Software

Checks the chamber hardware on the Raspberry Pi 5 **before** it is used for inspection. It is independent of the Main and Test Software: it only reuses their camera drivers, `config.py` and the image analysis from `../main_software`, and changes nothing there. **Stop the Main Software first**: only one program can use the cameras.

```bash
./run_hardware_test.sh                       # window (800x400 and up)
./run_hardware_test.sh --cli all             # console: every test for the configured lighting (exit 0 = all PASS)
./run_hardware_test.sh --cli combined --settle 0.4
./run_hardware_test.sh --cli checklist       # asks y / n / ? for each lighting item
python hardware_test.py --simulate           # on a PC: simulated cameras, results labelled SIMULATION
```

## Lighting mode (read from `main_software/config.py`)

**Current: `LIGHTING["backend"] = "dummy"` → external-lighting mode.**
* Two USB light bars on their own USB charger, always on, not connected to the Pi (`../docs/hardware/usb_lighting.md`).
* The program has **no LED controls** and sends **no LED commands**: `ExternalLighting.on()` raises an error, and the tests check that the command count stays 0.
* It **cannot** tell whether the bars are lit, except through the camera images. Physical lighting is confirmed by a person in the **Lighting checklist**.

| Button / CLI | Checks | PASS / FAIL / REVIEW |
|---|---|---|
| Camera 0 / `camera0`, Camera 1 / `camera1` | detected (libcamera), opened, live preview, still captured, **saved as PNG and read back**, released; open/capture times | PASS only with a readable saved picture that passes the quality gate. REVIEW = picture captured but blank-looking or not usable (focus/exposure/lighting) |
| Both cameras / `both` | both open at once, sequential capture, Camera 0 again after Camera 1, pictures differ, both saved and read back | |
| **COMBINED CAPTURE** / `combined` | both lights on externally → stabilization delay (*settle s*) → Camera 0 → Camera 1 → lights stay on. Reports open/capture durations, delay, image paths, quality values, `led_commands_sent` = 0 | FAIL = camera init/access/capture error. REVIEW = captured but not usable (e.g. a bar is off) |
| **Lighting checklist** / `checklist` | software config (automatic) + operator: separate charger on, bars not on the Pi, LED Bar 0 lit, LED Bar 1 lit, saved images reviewed | PASS only if a person confirmed every item; REVIEW if any item was not checked; FAIL if any is "No" |
| Orientation test (window) | 8 guided placements: FRONT up and BACK up (**physically flipped**) × 0/90/180/270°. Each runs the combined capture + the Main Software's analysis (side per camera, rotation correction, golden reference, inspection verdict) | PASS only if all 8 are correct and the 4 rotations per face differ |
| Preview | live picture of one camera (no light switching) | – |

| Name | Hardware |
|---|---|
| Camera 0 / LED Bar 0 | `lower` camera (CSI CAM0) / the light bar on its side |
| Camera 1 / LED Bar 1 | `upper` camera (CSI CAM1) / the light bar on its side |

**Inactive alternative: `ws2812_spi` or `gpio_mosfet` backend.** The program shows the switched-LED controls instead: LED N ON/OFF, LED N test (verified by the brightness rise in the paired camera), and the LED 0 → Camera 0 → LED 0 OFF → LED 1 → Camera 1 → LED 1 OFF sequence (`--cli led0 led1 sequence`). See `../docs/hardware/LED_SYNCHRONIZATION_FUTURE.md`.

Output: `output/<date_time>/` (PNG/JPEG images, `results.jsonl`), log `output/hardware_test.log` (git-ignored).

Tests of this program:
* `tests/hardware/test_v7_external_lighting.py` (current lighting);
* `tests/hardware/test_hardware_test_software.py` (switched alternative). Both are simulated.
* Physical: `PCBX_PHYSICAL=1 python -m pytest tests/hardware/test_physical_rig.py -v` on the Pi.

**Status:** run only in simulation so far (`evidence/hardware_test_simulation/`). **Not yet run on the physical chamber.** No hardware compatibility is claimed until it has been.
