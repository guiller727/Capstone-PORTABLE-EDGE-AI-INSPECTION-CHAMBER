"""
scenarios.py - the V5 validation scenarios (one entry = one board = a FRONT and a BACK image).

Written BEFORE running the tests. `expect` is what the documented inspection
rules (main_software/inspection/decision_engine.py, R1-R10, S1-S2) must
produce. When the project requirement asks for more than the system is
designed to check (e.g. resistor VALUE or diode POLARITY), `requirement`
records what the requirement wants, so the gap is reported instead of hidden.

Images: front/back = list of edits applied to the REAL photo of that side
(empty list = the unchanged real photo). Every edited image is DIGITALLY
SIMULATED (see dummy_dataset/tools/scenario_lib.py) - not a physical defect.

expect["verdict"]: PASS / FAIL / REVIEW, or "BY_OFFSET" for tolerance-boundary
cases, where the correct verdict depends on the offset the system actually
measured (FAIL if measured offset > tolerance, else PASS).
expect["parts"]: {"side:ID": status} that must appear (MISSING, WRONG_TYPE,
MISPLACED, UNCERTAIN, EXTRA, AMBIGUOUS, OK, NOT_CHECKED), or "side:*": "S2"
for a side that must be REVIEW without component results.
orient: chamber placement angle in degrees (counter-clockwise in the image) per side.
"""

T, B = "top", "bottom"   # top = FRONT / Side A, bottom = BACK / Side B


def S(id, cat, title, front=(), back=(), expect=None, requirement=None, orient=(0, 0),
      flipped=False, main_drop=None, profile="pcb_x_v5", photo_runs=True, note=""):
    return dict(id=id, category=cat, title=title, front=list(front), back=list(back),
                expect=expect or {}, requirement=requirement, orient=list(orient),
                flipped=flipped, main_drop=main_drop, profile=profile,
                photo_runs=photo_runs, note=note)


def missing(side, cid):
    return {f"{side}:{cid}": "MISSING"}


SCENARIOS = [
    # ---------------------------------------------------------------- A. good boards
    S("A01", "A good", "Good board, both sides, 0 deg", expect={"verdict": "PASS"},
      note="The real photos are the V5 TRAINING images: PASS here is training fit, not accuracy."),
    S("A02", "A good", "Good board rotated 90 deg in the tray", orient=(90, 90), photo_runs=False,
      expect={"verdict": "PASS"}),
    S("A03", "A good", "Good board rotated 180 deg in the tray", orient=(180, 180), photo_runs=False,
      expect={"verdict": "PASS"}),
    S("A04", "A good", "Good board rotated 270 deg in the tray", orient=(270, 270), photo_runs=False,
      expect={"verdict": "PASS"}),
    S("A05", "A good", "Good board inserted flipped (back side faces the upper camera)",
      flipped=True, photo_runs=False, expect={"verdict": "PASS"}),

    # ---------------------------------------------------------------- B. missing parts
    S("B01", "B missing", "Missing resistor R1", back=[("remove", "R1")],
      expect={"verdict": "FAIL", "parts": missing(B, "R1")}),
    S("B02", "B missing", "Missing resistor R4 (small, next to R3)", back=[("remove", "R4")],
      expect={"verdict": "FAIL", "parts": missing(B, "R4")}),
    S("B03", "B missing", "Missing resistor R9 (smallest, 1.6 x 1.8 mm)", back=[("remove", "R9")],
      expect={"verdict": "FAIL", "parts": missing(B, "R9")}),
    S("B04", "B missing", "Missing resistor RSENSE (next to the 'RSENSE' silkscreen marker)",
      back=[("remove", "RSENSE")], expect={"verdict": "FAIL", "parts": missing(B, "RSENSE")}),
    S("B05", "B missing", "Missing resistor RFB2 (in a tight cluster with C7/RFB1)",
      back=[("remove", "RFB2")], expect={"verdict": "FAIL", "parts": missing(B, "RFB2")}),
    S("B06", "B missing", "Missing SMD capacitor C8", back=[("remove", "C8")],
      expect={"verdict": "FAIL", "parts": missing(B, "C8")}),
    S("B07", "B missing", "Missing SMD capacitor C4", back=[("remove", "C4")],
      expect={"verdict": "FAIL", "parts": missing(B, "C4")}),
    S("B08", "B missing", "Missing diode D5", back=[("remove", "D5")],
      expect={"verdict": "FAIL", "parts": missing(B, "D5")}),
    S("B09", "B missing", "Missing diode D7 (glass diode)", back=[("remove", "D7")],
      expect={"verdict": "FAIL", "parts": missing(B, "D7")}),
    S("B10", "B missing", "Missing IC IC1", back=[("remove", "IC1")],
      expect={"verdict": "FAIL", "parts": missing(B, "IC1")}),
    S("B11", "B missing", "Missing electrolytic capacitor C3 (front)", front=[("remove", "C3")],
      expect={"verdict": "FAIL", "parts": missing(T, "C3")}),
    S("B12", "B missing", "Missing varistor VAR1 (front)", front=[("remove", "VAR1")],
      expect={"verdict": "FAIL", "parts": missing(T, "VAR1")}),
    S("B13", "B missing", "Missing film capacitor C13 (front)", front=[("remove", "C13")],
      expect={"verdict": "FAIL", "parts": missing(T, "C13")}),
    S("B14", "B missing", "Missing jumper JMP02 (front)", front=[("remove", "JMP02")],
      expect={"verdict": "FAIL", "parts": missing(T, "JMP02")}),

    # ---------------------------------------------------------------- C. misplaced
    S("C01", "C misplaced", "Resistor R10 placed 6 mm off its pads (onto empty board)",
      back=[("move", "R10", 0.0, 6.0)],
      expect={"verdict": "FAIL", "parts": missing(B, "R10")},
      note="6 mm is beyond the 4.5 mm match gate (3 x tol): reported MISSING + unexpected resistor."),
    S("C02", "C misplaced", "Capacitor C7 placed on RFB2's position (RFB2 absent)",
      back=[("remove", "RFB2"), ("move", "C7", -0.3, 2.8)],
      expect={"verdict": "FAIL"},
      note="Either C7 MISSING/MISPLACED or RFB2 WRONG_TYPE - any confirmed defect must FAIL."),
    S("C03", "C misplaced", "Resistors R3 and R4 swapped (same package, different value)",
      back=[("swap", "R3", "R4")],
      expect={"verdict": "PASS"},
      requirement="FAIL if the values differ - but the model detects the CLASS 'resistor' only; "
                  "printed values are not read, so a same-package swap cannot be detected."),
    S("C04", "C misplaced", "Diode D5 rotated 180 deg (reversed polarity)", back=[("rotate180", "D5")],
      expect={"verdict": "PASS"},
      requirement="FAIL (reversed diode) - component orientation/polarity is not inspected."),

    # ---------------------------------------------------------------- D. wrong component
    S("D01", "D wrong part", "SMD capacitor (C11) fitted at resistor R1", back=[("replace", "R1", "C11")],
      expect={"verdict": "FAIL", "parts": {f"{B}:R1": "WRONG_TYPE"}},
      note="REVIEW (UNCERTAIN) is also acceptable behaviour if the model is not confident."),
    S("D02", "D wrong part", "Resistor (R9) fitted at SMD capacitor C8", back=[("replace", "C8", "R9")],
      expect={"verdict": "FAIL", "parts": {f"{B}:C8": "WRONG_TYPE"}}),
    S("D03", "D wrong part", "Glass diode (D7) fitted at resistor R10", back=[("replace", "R10", "D7")],
      expect={"verdict": "FAIL", "parts": {f"{B}:R10": "WRONG_TYPE"}}),
    S("D04", "D wrong part", "Resistor (RFB1) fitted at diode D5", back=[("replace", "D5", "RFB1")],
      expect={"verdict": "FAIL", "parts": {f"{B}:D5": "WRONG_TYPE"}}),

    # ---------------------------------------------------------------- E. tolerance (R1 tol 1.5 mm, C3 tol 2.0 mm)
    S("E01", "E tolerance", "R1 shifted +0.5 mm (inside, 1/3 tol)", back=[("move", "R1", 0.5, 0.0)],
      expect={"verdict": "PASS", "shift": (B, "R1", 0.5, 0.0)}),
    S("E02", "E tolerance", "R1 shifted +1.0 mm (inside, 2/3 tol)", back=[("move", "R1", 1.0, 0.0)],
      expect={"verdict": "PASS", "shift": (B, "R1", 1.0, 0.0)}),
    S("E03", "E tolerance", "R1 shifted +1.5 mm (exactly at tolerance)", back=[("move", "R1", 1.5, 0.0)],
      expect={"verdict": "BY_OFFSET", "shift": (B, "R1", 1.5, 0.0)}),
    S("E04", "E tolerance", "R1 shifted +1.8 mm (slightly outside, 1.2 x tol)",
      back=[("move", "R1", 1.8, 0.0)], expect={"verdict": "FAIL", "shift": (B, "R1", 1.8, 0.0),
                                                 "parts": {f"{B}:R1": "MISPLACED"}}),
    S("E05", "E tolerance", "R1 shifted +3.0 mm (well outside, 2 x tol)", back=[("move", "R1", 3.0, 0.0)],
      expect={"verdict": "FAIL", "shift": (B, "R1", 3.0, 0.0), "parts": {f"{B}:R1": "MISPLACED"}}),
    S("E06", "E tolerance", "R9 shifted 1.0 mm down (inside)", back=[("move", "R9", 0.0, 1.0)],
      expect={"verdict": "PASS", "shift": (B, "R9", 0.0, 1.0)}),
    S("E07", "E tolerance", "R9 shifted 2.5 mm down (outside)", back=[("move", "R9", 0.0, 2.5)],
      expect={"verdict": "FAIL", "shift": (B, "R9", 0.0, 2.5), "parts": {f"{B}:R9": "MISPLACED"}}),
    S("E08", "E tolerance", "C3 shifted +1.0 mm (inside, tol 2.0)", front=[("move", "C3", 1.0, 0.0)],
      expect={"verdict": "PASS", "shift": (T, "C3", 1.0, 0.0)}),
    S("E09", "E tolerance", "C3 shifted +2.0 mm (exactly at tolerance)", front=[("move", "C3", 2.0, 0.0)],
      expect={"verdict": "BY_OFFSET", "shift": (T, "C3", 2.0, 0.0)}),
    S("E10", "E tolerance", "C3 shifted +3.0 mm (outside)", front=[("move", "C3", 3.0, 0.0)],
      expect={"verdict": "FAIL", "shift": (T, "C3", 3.0, 0.0), "parts": {f"{T}:C3": "MISPLACED"}}),

    # ---------------------------------------------------------------- F. resistor-specific
    S("F01", "F resistor", "Extra resistor copy 2.5 mm beside R9 (on bare board / silkscreen)",
      back=[("duplicate", "R9", 2.6, 0.0)],
      expect={"verdict": "REVIEW", "parts": {f"{B}:R9": "OK"}},
      note="Unexpected part -> EXTRA (R7) -> REVIEW; R9 itself must still be matched OK."),
    S("F02", "F resistor", "R4 and R3 both missing (silkscreen 'R4'/'R3' text left behind)",
      back=[("remove", "R4"), ("remove", "R3")],
      expect={"verdict": "FAIL", "parts": {**missing(B, "R4"), **missing(B, "R3")}},
      note="Checks that the printed labels are not detected as resistors."),

    # ---------------------------------------------------------------- G. combined
    S("G01", "G combined", "Missing R3 + C7 shifted 3 mm",
      back=[("remove", "R3"), ("move", "C7", 3.0, 0.0)],
      expect={"verdict": "FAIL", "parts": {**missing(B, "R3"), f"{B}:C7": "MISPLACED"}}),
    S("G02", "G combined", "Missing D2 + R1 shifted 2.5 mm",
      back=[("remove", "D2"), ("move", "R1", 2.5, 0.0)],
      expect={"verdict": "FAIL", "parts": {**missing(B, "D2"), f"{B}:R1": "MISPLACED"}}),
    S("G03", "G combined", "Wrong part at R1 + JMP02 low contrast (front)",
      front=[("low_contrast", "JMP02", 0.75)], back=[("replace", "R1", "C11")],
      expect={"verdict": "FAIL"}, note="FAIL must win over any REVIEW on the other side."),
    S("G04", "G combined", "Multiple missing: R1, R9, D1", back=[("remove", "R1"), ("remove", "R9"), ("remove", "D1")],
      expect={"verdict": "FAIL", "parts": {**missing(B, "R1"), **missing(B, "R9"), **missing(B, "D1")}}),
    S("G05", "G combined", "Missing JMP02 (front) + R10 shifted 3 mm (back)",
      front=[("remove", "JMP02")], back=[("move", "R10", 3.0, 0.0)],
      expect={"verdict": "FAIL", "parts": {**missing(T, "JMP02"), f"{B}:R10": "MISPLACED"}}),
    S("G06", "G combined", "Blurred front + missing R1 (back)", front=[("blur", 6.0)],
      back=[("remove", "R1")], expect={"verdict": "FAIL", "parts": missing(B, "R1")},
      note="Precedence FAIL > REVIEW."),

    # ---------------------------------------------------------------- H. REVIEW conditions
    S("H01", "H review", "Blurred back image (Gaussian sigma 6 px)", back=[("blur", 6.0)],
      expect={"verdict": "REVIEW"}, requirement="REVIEW (never PASS/FAIL on an unusable image)"),
    S("H02", "H review", "Dark back image (30 % exposure)", back=[("exposure", 0.30)],
      expect={"verdict": "REVIEW"}),
    S("H03", "H review", "IC1 half covered by a foreign object (grey tape)", back=[("obscure", "IC1", 0.5)],
      expect={"verdict": "REVIEW"}, requirement="REVIEW (part partly hidden - cannot be verified)"),
    S("H04", "H review", "JMP02 half hidden (upper half painted out)", front=[("obscure_board", "JMP02")],
      expect={"verdict": "REVIEW"}, requirement="REVIEW (V5 report section 6 known issue: gave FAIL)"),
    S("H05", "H review", "C11 low contrast (75 % blended into the board)", back=[("low_contrast", "C11", 0.75)],
      expect={"verdict": "REVIEW"}, requirement="REVIEW if the detection becomes uncertain; PASS acceptable "
                                                  "if still confidently detected"),
    S("H06", "H review", "Front identification markers hidden (orientation uncertain)",
      front=[("hide_markers",)], expect={"verdict": "REVIEW"},
      note="Whole-board template fallback may still identify the side; then PASS is legitimate."),
    S("H07", "H review", "Incomplete inspection: lower camera returns no image", main_drop="lower",
      photo_runs=False, expect={"verdict": "REVIEW", "parts": {f"{B}:*": "S2"}}),
    S("H08", "H review", "Unsupported classes: good board with the V3 public-data profile",
      profile="pcb_x_public_demo", expect={"verdict": "REVIEW"},
      note="Classes the model cannot detect are NOT_CHECKED (R10) -> never PASS."),

    # ---------------------------------------------------------------- added in V7 (appended so the
    # generator's per-position jitter of the earlier 53 scenarios stays identical)
    S("A06", "A good", "Good board flipped AND rotated 90 deg", flipped=True, orient=(90, 90),
      photo_runs=False, expect={"verdict": "PASS"}),
    S("A07", "A good", "Good board flipped AND rotated 180 deg", flipped=True, orient=(180, 180),
      photo_runs=False, expect={"verdict": "PASS"}),
    S("A08", "A good", "Good board flipped AND rotated 270 deg", flipped=True, orient=(270, 270),
      photo_runs=False, expect={"verdict": "PASS"}),
    S("A09", "A good", "Missing R1 on a board flipped and rotated 90 deg (back faces the upper camera)",
      back=[("remove", "R1")], flipped=True, orient=(90, 90), photo_runs=False,
      expect={"verdict": "FAIL", "parts": missing(B, "R1")},
      note="Checks that the BACK golden reference is applied to the upper camera's image after a flip."),
]
