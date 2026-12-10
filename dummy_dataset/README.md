# Dummy dataset

| Folder | Content | Real or simulated |
|---|---|---|
| `real/` | `pcbx_front_sideA.png`, `pcbx_back_sideB.png` + `corners.json` (hand-marked board corners) | **real** phone photos of one good PCB X. These are also the V5 **training** images |
| `synthetic/v5_edited/` | earlier V5 test images: `EDITED_*` (parts painted out/moved), `*_ROT90/180/270` (rotated copies) + `corners_all.json` | **digitally simulated** |
| `scenarios/scenarios.py` | 53 validation scenarios (good, missing, misplaced, wrong part, tolerance, resistor, combined, REVIEW) with expected results written before testing | definitions |
| `scenarios/manifest.json` | the scenario list + SHA-256 of every generated image | record |
| `scenarios/generated/` | generated images (git-ignored, ~850 MB): `front.png`/`back.png` edited photos, `upper.png`/`lower.png` simulated chamber captures | **digitally simulated** |
| `tools/scenario_lib.py`, `tools/make_scenarios.py` | the generator | – |

```bash
python dummy_dataset/tools/make_scenarios.py            # all scenarios (deterministic)
python dummy_dataset/tools/make_scenarios.py B01 E03    # some
```

**Rules:** simulated images test the inspection **pipeline**. They are not physical defects and never prove real-world accuracy. The real photos are never changed (edits are written to new files). Do not train on images used for validation.

Simulation limits (see `evidence/v5_validation/report.md`):
* painted-out parts leave no realistic empty pads;
* simulated chamber captures cut off parts that overhang the board edge;
* lighting is a simple gain.
