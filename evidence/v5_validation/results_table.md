| ID | Scenario | Expected | Test SW (photo) | Test SW (chamber) | Main SW | Outcome (Main) | Main = Test? |
|---|---|---|---|---|---|---|---|
| A01 | Good board, both sides, 0 deg | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| A02 | Good board rotated 90 deg in the tray | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A03 | Good board rotated 180 deg in the tray | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A04 | Good board rotated 270 deg in the tray | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A05 | Good board inserted flipped (back side faces the upper camera) | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| B01 | Missing resistor R1 | FAIL | **FAIL** (R1 MISSING) | **FAIL** (R1 MISSING) | **FAIL** (R1 MISSING) | ✅ correct | yes |
| B02 | Missing resistor R4 (small, next to R3) | FAIL | **FAIL** (R4 MISSING) | **FAIL** (R4 MISSING) | **FAIL** (R4 MISSING) | ✅ correct | yes |
| B03 | Missing resistor R9 (smallest, 1.6 x 1.8 mm) | FAIL | **FAIL** (R9 MISSING) | **FAIL** (R9 MISSING) | **FAIL** (R9 MISSING) | ✅ correct | yes |
| B04 | Missing resistor RSENSE (next to the 'RSENSE' silkscreen marker) | FAIL | **FAIL** (RSENSE MISSING) | **FAIL** (RSENSE MISSING) | **FAIL** (RSENSE MISSING) | ✅ correct | yes |
| B05 | Missing resistor RFB2 (in a tight cluster with C7/RFB1) | FAIL | **FAIL** (RFB2 MISSING) | **FAIL** (RFB2 MISSING) | **FAIL** (RFB2 MISSING) | ✅ correct | yes |
| B06 | Missing SMD capacitor C8 | FAIL | **FAIL** (C8 MISSING) | **FAIL** (C8 MISSING) | **FAIL** (C8 MISSING) | ✅ correct | yes |
| B07 | Missing SMD capacitor C4 | FAIL | **FAIL** (C4 MISSING) | **FAIL** (C4 MISSING) | **FAIL** (C4 MISSING) | ✅ correct | yes |
| B08 | Missing diode D5 | FAIL | **FAIL** (D5 MISSING) | **FAIL** (D5 MISSING) | **FAIL** (D5 MISSING) | ✅ correct | yes |
| B09 | Missing diode D7 (glass diode) | FAIL | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| B10 | Missing IC IC1 | FAIL | **FAIL** (IC1 MISSING) | **FAIL** (IC1 MISSING) | **FAIL** (IC1 MISSING) | ✅ correct | yes |
| B11 | Missing electrolytic capacitor C3 (front) | FAIL | **FAIL** (C3 MISSING) | **FAIL** (C3 MISSING) | **FAIL** (C3 MISSING) | ✅ correct | yes |
| B12 | Missing varistor VAR1 (front) | FAIL | **FAIL** (VAR1 MISSING) | **FAIL** (VAR1 MISSING) | **FAIL** (VAR1 MISSING) | ✅ correct | yes |
| B13 | Missing film capacitor C13 (front) | FAIL | **FAIL** (C13 MISSING, VAR1 UNCERTAIN) | **FAIL** (C13 MISSING, VAR1 UNCERTAIN) | **FAIL** (C13 MISSING, VAR1 UNCERTAIN) | ✅ correct | yes |
| B14 | Missing jumper JMP02 (front) | FAIL | **FAIL** (JMP02 MISSING) | **FAIL** (JMP02 MISSING) | **FAIL** (JMP02 MISSING) | ✅ correct | yes |
| C01 | Resistor R10 placed 6 mm off its pads (onto empty board) | FAIL | **FAIL** (R10 MISSING) | **FAIL** (R10 MISSING) | **FAIL** (R10 MISSING) | ✅ correct | yes |
| C02 | Capacitor C7 placed on RFB2's position (RFB2 absent) | FAIL | **FAIL** (C7 MISSING, RFB2 UNCERTAIN) | **FAIL** (C7 MISSING, RFB2 UNCERTAIN) | **FAIL** (C7 MISSING, RFB2 UNCERTAIN) | ✅ correct | yes |
| C03 | Resistors R3 and R4 swapped (same package, different value) | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| C04 | Diode D5 rotated 180 deg (reversed polarity) | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| D01 | SMD capacitor (C11) fitted at resistor R1 | FAIL | **FAIL** (R1 MISSING) | **FAIL** (R1 MISSING) | **FAIL** (R1 MISSING) | ✅ verdict (other reason) | yes |
| D02 | Resistor (R9) fitted at SMD capacitor C8 | FAIL | **FAIL** (C8 WRONG_TYPE) | **FAIL** (C8 WRONG_TYPE) | **FAIL** (C8 WRONG_TYPE) | ✅ correct | yes |
| D03 | Glass diode (D7) fitted at resistor R10 | FAIL | **REVIEW** (R10 UNCERTAIN) | **REVIEW** (R10 UNCERTAIN) | **REVIEW** (R10 UNCERTAIN) | ⚠️ REVIEW (safe) | yes |
| D04 | Resistor (RFB1) fitted at diode D5 | FAIL | **REVIEW** (D5 UNCERTAIN) | **FAIL** (D5 MISSING) | **FAIL** (D5 MISSING) | ✅ verdict (other reason) | yes |
| E01 | R1 shifted +0.5 mm (inside, 1/3 tol) | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| E02 | R1 shifted +1.0 mm (inside, 2/3 tol) | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| E03 | R1 shifted +1.5 mm (exactly at tolerance) | BY_OFFSET | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| E04 | R1 shifted +1.8 mm (slightly outside, 1.2 x tol) | FAIL | **FAIL** (R1 MISPLACED) | **FAIL** (R1 MISPLACED) | **FAIL** (R1 MISPLACED) | ✅ correct | yes |
| E05 | R1 shifted +3.0 mm (well outside, 2 x tol) | FAIL | **FAIL** (R1 MISPLACED) | **FAIL** (R1 MISPLACED) | **FAIL** (R1 MISPLACED) | ✅ correct | yes |
| E06 | R9 shifted 1.0 mm down (inside) | PASS | **PASS** | **REVIEW** (R9 UNCERTAIN) | **REVIEW** (R9 UNCERTAIN) | ❌ | yes |
| E07 | R9 shifted 2.5 mm down (outside) | FAIL | **FAIL** (R9 MISSING, C4 UNCERTAIN) | **FAIL** (R9 MISSING) | **FAIL** (R9 MISSING) | ✅ verdict (other reason) | yes |
| E08 | C3 shifted +1.0 mm (inside, tol 2.0) | PASS | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| E09 | C3 shifted +2.0 mm (exactly at tolerance) | BY_OFFSET | **PASS** | **PASS** | **PASS** | ✅ correct | yes |
| E10 | C3 shifted +3.0 mm (outside) | FAIL | **FAIL** (C3 MISPLACED) | **FAIL** (C3 MISPLACED) | **FAIL** (C3 MISPLACED) | ✅ correct | yes |
| F01 | Extra resistor copy 2.5 mm beside R9 (on bare board / silkscreen) | REVIEW | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| F02 | R4 and R3 both missing (silkscreen 'R4'/'R3' text left behind) | FAIL | **FAIL** (R4 MISSING, R3 MISSING) | **FAIL** (R4 MISSING, R3 MISSING) | **FAIL** (R4 MISSING, R3 MISSING) | ✅ correct | yes |
| G01 | Missing R3 + C7 shifted 3 mm | FAIL | **FAIL** (R3 MISSING, C7 UNCERTAIN) | **FAIL** (R3 MISSING, C7 UNCERTAIN) | **FAIL** (R3 MISSING, C7 UNCERTAIN) | ✅ verdict (other reason) | yes |
| G02 | Missing D2 + R1 shifted 2.5 mm | FAIL | **FAIL** (R1 MISPLACED, D2 MISSING) | **FAIL** (R1 MISPLACED, D2 MISSING) | **FAIL** (R1 MISPLACED, D2 MISSING) | ✅ correct | yes |
| G03 | Wrong part at R1 + JMP02 low contrast (front) | FAIL | **FAIL** (R1 MISSING) | **FAIL** (JMP02 UNCERTAIN, R1 MISSING) | **FAIL** (JMP02 UNCERTAIN, R1 MISSING) | ✅ correct | yes |
| G04 | Multiple missing: R1, R9, D1 | FAIL | **FAIL** (R1 MISSING, D1 MISSING, R9 MISSING…) | **FAIL** (R1 MISSING, D1 MISSING, R9 MISSING…) | **FAIL** (R1 MISSING, D1 MISSING, R9 MISSING…) | ✅ correct | yes |
| G05 | Missing JMP02 (front) + R10 shifted 3 mm (back) | FAIL | **FAIL** (JMP02 MISSING, R10 MISSING) | **FAIL** (JMP02 MISSING, R10 MISSING) | **FAIL** (JMP02 MISSING, R10 MISSING) | ✅ verdict (other reason) | yes |
| G06 | Blurred front + missing R1 (back) | FAIL | **FAIL** (L2 MISSING, L1 MISSING, C3 MISSING…) | **FAIL** (JMP02 MISSING, R1 MISSING) | **FAIL** (R1 MISSING, S2: capture unusable) | ✅ correct | yes |
| H01 | Blurred back image (Gaussian sigma 6 px) | REVIEW | **FAIL** (R4 MISSING, R3 MISSING, C11 MISSING…) | **FAIL** (R10 UNCERTAIN, R1 MISSING, C8 UNCERTAIN…) | **REVIEW** (S2: capture unusable) | ✅ correct | **no** |
| H02 | Dark back image (30 % exposure) | REVIEW | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| H03 | IC1 half covered by a foreign object (grey tape) | REVIEW | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| H04 | JMP02 half hidden (upper half painted out) | REVIEW | **FAIL** (JMP02 MISPLACED) | **FAIL** (JMP02 MISPLACED) | **FAIL** (JMP02 MISPLACED) | ❌ false FAIL | yes |
| H05 | C11 low contrast (75 % blended into the board) | REVIEW | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| H06 | Front identification markers hidden (orientation uncertain) | REVIEW | **PASS** | **PASS** | **PASS** | ❌ false PASS | yes |
| H07 | Incomplete inspection: lower camera returns no image | REVIEW | – | **REVIEW** (S2: side not captured) | **REVIEW** (S2: capture unusable) | ✅ correct | yes |
| H08 | Unsupported classes: good board with the V3 public-data profile | REVIEW | **FAIL** (F1 NOT_CHECKED, L2 NOT_CHECKED, C2 NOT_CHECKED…) | **FAIL** (F1 NOT_CHECKED, L2 NOT_CHECKED, C2 NOT_CHECKED…) | **FAIL** (F1 NOT_CHECKED, L2 NOT_CHECKED, C2 NOT_CHECKED…) | ❌ false FAIL | yes |
| A06 | Good board flipped AND rotated 90 deg | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A07 | Good board flipped AND rotated 180 deg | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A08 | Good board flipped AND rotated 270 deg | PASS | – | **PASS** | **PASS** | ✅ correct | yes |
| A09 | Missing R1 on a board flipped and rotated 90 deg (back faces the upper camera) | FAIL | – | **FAIL** (R1 MISSING) | **FAIL** (R1 MISSING) | ✅ correct | yes |
