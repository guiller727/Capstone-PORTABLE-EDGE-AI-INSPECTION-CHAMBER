# Testing guide

Three kinds of testing, kept strictly apart:

| Kind | What it proves | Where |
|---|---|---|
| **Software tests** (automated) | code logic: rules, matching, alignment, GUI, both apps, Hardware Test logic | `tests/` – run anywhere |
| **Simulated validation** | the inspection pipeline on digitally edited images of the 2 real photos | `tests/validation/`, `evidence/v5_validation/` |
| **Physical tests** | the real chamber: cameras, LEDs, real boards | Pi only – **not done yet** |

Results from simulated images or simulated hardware are never evidence of real-world accuracy or working hardware.

## 1. Automated tests

```bash
python -m pytest -q                       # from the repository root
```

| Folder | Content |
|---|---|
| `tests/unit/` | matching + decision rules (`test_matching_decision.py`), JMP02 rules (`test_v5_jumper.py`) |
| `tests/integration/` | simulated installation scenarios (`test_v2_scenarios.py`), Test Software (`test_v3_test_program.py`, incl. the V6 single-side regression), GUIs (`test_gui_smoke.py`, `test_v3_gui_test_program.py`, need a display), V4 profile/annotations (`test_v4_pcbx.py`), **V5 model scenario regression in both apps** (`test_v6_scenario_regression.py`, needs ncnn + ultralytics) |
| `tests/hardware/` | Hardware Test Software on simulated cameras/LEDs (order of steps, never both LEDs on, LEDs off after a failure, dead LED detected, orientation analysis). `test_physical_rig.py` runs **only** with `PCBX_PHYSICAL=1` on the Pi |
| `tests/validation/` | the full V5 validation runner (not collected by pytest) |

Expected on a PC with Tk: everything passes. The physical tests are skipped. Without Tk, the 2 GUI tests are skipped too.

## 2. V5 simulated validation (both applications)

```bash
python dummy_dataset/tools/make_scenarios.py        # ~1 min, writes dummy_dataset/scenarios/generated/ (~850 MB)
python tests/validation/run_v5_validation.py        # ~1.5 min -> evidence/v5_validation/results.json + overlays/
python tests/validation/make_report_table.py        # -> results_table.md
```

* **Scenarios** (`dummy_dataset/scenarios/scenarios.py`, expected results written before running):
  * good board in 4 orientations and flipped;
  * missing parts (resistors, capacitors, diodes, IC, JMP02);
  * misplaced, wrong and swapped parts;
  * tolerance steps (inside / boundary / outside);
  * resistor-specific cases;
  * combined defects;
  * REVIEW conditions.
* **Each scenario runs three ways:**
  * Test Software on the edited photo with corners;
  * Test Software on a simulated chamber capture;
  * Main Software capture path on the same capture.
* The analysis is in `evidence/v5_validation/report.md`.

## 3. Hardware Test Software

* **On a PC:** `python hardware_test_software/hardware_test.py --simulate` (window) or `--simulate --cli all`. The output is labelled **SIMULATION**. Evidence from this simulation: `evidence/hardware_test_simulation/`.
* **On the Pi (stop the Main Software first):**
  ```bash
  hardware_test_software/run_hardware_test.sh                 # window
  hardware_test_software/run_hardware_test.sh --cli all       # console, exit code 0 = all PASS
  PCBX_PHYSICAL=1 python -m pytest tests/hardware/test_physical_rig.py -v
  ```

## 4. Physical acceptance tests (to do on the Pi)

| # | Test | Pass criterion |
|---|---|---|
| H1 | Camera 0, Camera 1 | PASS: detected, preview, still sharp and exposed (quality gate) |
| H2 | Both cameras | PASS: both open together, sequential capture, different pictures |
| H3 | Lighting checklist (external USB bars) | PASS only when a person confirmed: separate charger on, bars not on the Pi, LED Bar 0 lit, LED Bar 1 lit, saved images reviewed |
| H4 | Combined capture (both lights on) | PASS: both cameras deliver readable, saved, usable images; 0 LED commands; then optical checks O1–O10 in `hardware/usb_lighting.md` §4 |
| H5 | 8 placements | PASS: correct side per camera, 4 different rotation corrections per face, verdict PASS for a good board |
| H6 | Main Software, 10 good boards × 4 orientations | all PASS (or REVIEW with a stated reason) |
| H7 | Main Software, real defect boards (capture list in the validation report) | FAIL for each confirmed defect |
| H8 | Timing and temperature | `tools/benchmark.py`; record the inspection time per board |

## 5. Results record (fill in on the Pi)

| Date | Test | Result | Notes / file |
|---|---|---|---|
| | | | |
