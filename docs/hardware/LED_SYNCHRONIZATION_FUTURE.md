# Future feature (documentation only): sequential LED–camera synchronisation

**Status: NOT active. Not to be implemented until the team decides to change the lighting hardware.**

The current USB light bars run from their own charger and **cannot be switched independently by the Raspberry Pi software**. The current application uses `LIGHTING` backend `dummy` (`usb_lighting.md`).

## 1. Proposed sequence

```text
LED 0 ON → Camera 0 captures its side → LED 0 OFF → LED 1 ON → Camera 1 captures its side → LED 1 OFF
```

Each camera sees its side lit only by its own light. The other side is dark during its capture.

## 2. Continuous vs sequential illumination

| | Continuous, both on (current) | Sequential (future) |
|---|---|---|
| Light reaching the opposite camera (edges, holes) | possible: must be checked optically | none during each capture |
| Hardware | 2 USB bars + charger, no wiring to the Pi | switchable lights + driver hardware + wiring to the Pi |
| Software | no LED control (`dummy`) | LED backend switching per capture |
| Time per board | one stabilisation delay | a settle delay per camera (≈ 0.3 s each, to be measured) |
| Failure modes | glare / cross-illumination | wiring, driver, timing, an LED left on after a crash |
| Training data | all captures with both lights on | all captures with sequential lighting; V5.1 data from one mode does **not** transfer to the other |

**Advantages of sequential:**
* no cross-illumination;
* more controlled, repeatable lighting per side;
* each light can be checked automatically (brightness rise in its camera).

**Disadvantages:**
* more hardware and wiring;
* the timing must be right;
* a software or driver fault can leave a light on or off;
* slightly slower.

## 3. Requirements if adopted

**Hardware:**
* Lights that can be switched by a 3.3 V logic signal, for example:
  * a white COB strip or USB bar switched by a logic-level MOSFET module rated for the light's voltage and current;
  * or addressable LEDs (WS2812B with a level shifter and its own 5 V supply).
* A common ground between the light supply and the Pi.
* Power separate from the Pi's USB ports.

**Software:** already present but inactive.
* `main_software/lighting/led_controller.py` (`ws2812_spi`, `gpio_mosfet`);
* the capture sequence in `inspection/runner.py` (`leds.light(side)` before each capture, `all_off()` after);
* the Hardware Test Software's switched-LED tests (LED 0/1 test, full sequence), used automatically when the backend is not `dummy`.

Adopting it means:
1. Choose and wire the hardware.
2. Set `LIGHTING["backend"]` and the pins or counts in `config.py`.
3. Run the tests in §6.

No new code should be needed for the two existing backends.

## 4. Exposure and stabilisation

* **`LED_SETTLE_S`** (now 0.30 s, TUNE): the time from LED on to capture. It must cover the light's rise time and the camera's frame pipeline. The code flushes `flush_frames` (2) frames after switching, so the captured frame was exposed with the light on.
* **Fixed exposure:** manual `ExposureTime`/`AnalogueGain` (no auto-exposure) keeps both cameras' images consistent.
* **Flicker / PWM:** if a light is dimmed by PWM, the Camera Module 3's line-by-line readout can show bands. Use full on/off, or a PWM frequency far above 1/exposure time.

## 5. Possible timing issues

* The light needs time to reach full brightness → too-dark first frame. Mitigation: settle delay + frame flush.
* A frame already in the camera's buffer was exposed before the switch. Mitigation: `capture(fresh=True)` flushes frames.
* An exception between ON and OFF. Mitigation: `try/finally all_off()` (already in the runner and the Hardware Test).
* Pi boot: GPIO pins may float briefly. Mitigation: pull-down resistors on the driver inputs.

## 6. Tests required before adopting it

1. Hardware Test: LED 0 / LED 1 tests PASS (brightness rise ≥ 12 grey levels in the paired camera); note the cross-talk value.
2. Full sequence PASS, with the order recorded and both LEDs never on together.
3. Optical checks O1–O10 (`usb_lighting.md` §4) repeated with sequential lighting; compare with the continuous results.
4. Orientation test: 8 placements PASS.
5. Main Software: 10 good boards × 4 orientations; timing per board.
6. Re-collect training images under the new lighting before any model comparison.

## 7. Why continuous USB bars are the current approach

* The simplest hardware: no wiring to the Pi, no drivers, no switching code to debug.
* The Pi's power budget is not affected.
* The capture software works unchanged (`dummy` backend).
* It can be checked quickly in the real chamber. If cross-illumination proves unacceptable (§4 of `usb_lighting.md`), this document is the starting point for the change.
