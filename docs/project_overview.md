# Project overview

**Goal:** a portable inspection chamber in which an operator inserts a PCB X power-supply board, presses START, and within seconds gets PASS, FAIL or REVIEW, together with the list of missing, wrong or misplaced parts on both sides. It runs on a Raspberry Pi 5 without a network connection (edge AI).

**Board:** PCB X, 115 × 45 mm.
* **Side A (front):** 15 through-hole parts + jumper JMP02.
* **Side B (back):** 21 SMD parts.

**Operation:** one insertion; two cameras (above and below); two LED strips, one at a time; automatic side and orientation identification; YOLO26n detection (NCNN); golden-reference comparison in millimetres; rule-based verdict; record per board.

**Users:** QC operators at the partner company (operator window on a 7" touch display). Engineers use Settings (profile, tolerances, golden reference) and History (records, HTML report, CSV).

## Version history

| Version | Content |
|---|---|
| V1–V2 | Pi application, alignment, identification, rules, GUI, simulation (`history/00_*`, `01_*`, `C_*`) |
| V3 | public datasets, first model, NCNN, Test Program (`history/V3_*`) |
| V4 | PCB X annotations, PCB X model (`history/V4_*`) |
| V5 | jumper JMP02 class, annotation review, 13-class model (`history/V5_*`) |
| UI refinements | readability for the 7" 800 × 400/480 display (`images/ui_readability_800x400/`) |
| V6 (this) | repository reorganised for GitHub, documentation rewritten from the code, V5 validated in both apps with 53 simulated scenarios, Hardware Test Software, Test Software single-side fix |

## Honest limits (December 2026)

* One real board photographed once per side. All defect images are simulated.
* Model accuracy on new boards is unknown (held-out: 17/37 parts detected).
* No hardware test on the physical chamber yet.
* Values, markings and polarity are not inspected.
