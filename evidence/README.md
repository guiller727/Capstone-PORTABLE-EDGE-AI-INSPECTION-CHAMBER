# Evidence

| Folder | What | Kind |
|---|---|---|
| `v5_validation/` | `report.md` (analysis), `results.json`, `results_table.md` (every scenario, both applications), `overlays/` (annotated canvases per scenario: `<id>_TS-photo_<side>.jpg`, `<id>_MAIN_<side>.jpg`) | simulated images, real software |
| `hardware_test_simulation/` | V7 Hardware Test Software (external USB lighting): screenshots at 800x400 / 800x480 (ready, combined capture, lighting checklist, orientation test), `cli_all_simulation.txt`, `cli_output/` (saved PNGs + `results.jsonl`); `v6_switched_leds/` = the earlier switched-LED version | **simulated hardware**: proves the program logic, not the hardware |
| `screenshots/` | Main and Test Software windows at 800x400 with PASS / FAIL / REVIEW examples (`sheet_PASS/FAIL/REVIEW*.png`, `main_<ID>`, `test_<ID>`; X01 = extra resistor) | simulated images, real software |

Physical hardware evidence will go to `hardware_physical/` once the tests in `docs/testing_guide.md` §4 have been run on the Pi.
