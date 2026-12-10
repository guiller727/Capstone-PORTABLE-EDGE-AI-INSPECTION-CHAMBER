# Hardware Test Software

Checks the chamber hardware on the Raspberry Pi 5 **before** it is used for inspection. It is independent of the Main and Test Software: it only reuses their camera/LED drivers, `config.py` and the image analysis from `../main_software`, and changes nothing there. **Stop the Main Software first**: only one program can use the cameras and the SPI LEDs.

```bash
./run_hardware_test.sh                     # window (800x400 and larger)
./run_hardware_test.sh --cli all           # console: camera0 camera1 both led0 led1 sequence (exit 0 = all PASS)
./run_hardware_test.sh --cli sequence --settle 0.4
python hardware_test.py --simulate         # on a PC: simulated cameras/LEDs, results labelled SIMULATION
```

## Numbering (read from `main_software/config.py`, nothing assumed)

| In this program | Hardware |
|---|---|
| Camera 0 | `lower` camera, CSI CAM0 (`camera_num` 0) |
| Camera 1 | `upper` camera, CSI CAM1 (`camera_num` 1) |
| LED 0 | the strip that lights Camera 0 = `bottom` strip, LEDs 25–48 |
| LED 1 | the strip that lights Camera 1 = `top` strip, LEDs 1–24 |

The two WS2812B strips are one chained data line on SPI0 MOSI (GPIO10). "Independent channels" means separately addressed LED ranges. Both are switched by `SafeLeds` (`hwtest/hardware.py`), which never turns both on and records every change.

## Tests and results

| Button / CLI | Checks | PASS / FAIL / REVIEW |
|---|---|---|
| Camera 0 / `camera0`, Camera 1 / `camera1` | detected (libcamera), opened, live preview, still captured, saved, shown, released | REVIEW = works but the image fails the quality gate (focus/exposure) |
| Both cameras / `both` | both open at once, sequential capture, Camera 0 again after Camera 1, pictures differ | |
| LED N ON / OFF | manual switching (the other strip is switched off) | – |
| LED N test / `ledN` | on for *LED hold s*, then off. Verified by the brightness rise in Camera N; if no camera, the operator answers | REVIEW = switched but not verifiable |
| FULL SEQUENCE / `sequence` | LED 0 ON → Camera 0 → LED 0 OFF → LED 1 ON → Camera 1 → LED 1 OFF → both images shown; *settle s* configurable; any error → all LEDs off | REVIEW = images captured but not usable |
| Orientation test | 8 guided placements: FRONT up and BACK up (physically flipped) × 0/90/180/270°. Each runs the full sequence plus the Main Software's analysis (side per camera, rotation correction, inspection verdict) | PASS only if all 8 are correct and the 4 rotations per face differ |

Output: `output/<date_time>/` (JPEG images, `results.jsonl`), log `output/hardware_test.log` (git-ignored).

Tests of this program: `tests/hardware/` (simulated). Physical: `PCBX_PHYSICAL=1 python -m pytest tests/hardware/test_physical_rig.py -v` on the Pi.

**Status:** only run in simulation so far (`evidence/hardware_test_simulation/`). Not yet run on the physical chamber.
