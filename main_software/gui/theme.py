"""Text sizes for the Main Program and the Test Program (visual only).

Readability on the 7-inch Waveshare HDMI LCD (B), code 10829 (800x400 / 800x480),
without changing the look: every font keeps the family and weight it had before
("DejaVu Sans", the Settings editors "DejaVu Sans Mono"); only the size changes.

Sizes are in pixels (negative Tk sizes), so they are the same on every screen
whatever DPI it reports, and none is smaller than the original point size was on
a ~96-dpi screen. Three steps, chosen from the window height:
    compact  < 520 px  (800x400, 800x480)
    standard < 800 px  (1024x600)
    large   >= 800 px  (1920x1080)

The few spacing values below (list rows, detail lines, paddings) only exist so the
larger text still fits on 800x400 without anything being cut off.
"""
import tkinter.font as tkfont

UI = "DejaVu Sans"          # family used by the original code
MONO = "DejaVu Sans Mono"   # Settings text editors (original family)

# role: (family, weight, (compact, standard, large) px)  — original size in comments
_ROLES = {
    "F_TITLE":       (UI, "bold",   (19, 20, 26)),   # 14 pt bold  "PCB X Inspection"
    "F_BAR":         (UI, "normal", (13, 14, 17)),   # 10 pt       profile / status
    "F_BAR_BOLD":    (UI, "bold",   (13, 14, 17)),   # 10 pt bold  TEST PROGRAM, corner dialog
    "F_BANNER":      (UI, "bold",   (28, 36, 44)),   # 26 pt bold  PASS / FAIL / REVIEW (28 px: the one step that
                                                   #   had to give a little so 800x400 fits; still above the suggested 20-26 px)
    "F_SIDE":        (UI, "bold",   (14, 15, 19)),   # 10 pt bold  FRONT - Side A / BACK - Side B
    "F_INFO":        (UI, "normal", (11, 12, 15)),   # 8 pt        side info line
    "F_SMALL":       (UI, "normal", (11, 12, 15)),   # 8 pt        footer, file list, lens label
    "F_TABLE":       (UI, "normal", (13, 14, 17)),   # 9 pt        findings / component names
    "F_HEAD":        (UI, "bold",   (13, 14, 17)),   # Tk default heading
    "F_DETAILS":     (UI, "normal", (13, 14, 17)),   # 9 pt        details box
    "F_START":       (UI, "bold",   (27, 28, 34)),   # 20 pt bold  START
    "F_INSPECT":     (UI, "bold",   (21, 24, 30)),   # 16 pt bold  INSPECT IMAGE
    "F_COUNT":       (UI, "normal", (14, 15, 18)),   # 10 pt       PASS/FAIL/REVIEW counts
    "F_BUTTON_BOLD": (UI, "bold",   (15, 16, 18)),   # 11 pt bold  Select image(s)...
    "F_CONTROL":     (UI, "normal", (12, 14, 16)),   # 8 pt        lens menu, "Verdict from..." check box
    "F_TEXT":        (MONO, "normal", (12, 13, 16)), # 9 pt mono   Settings editors
}
# Tk's default fonts (all buttons and menus without their own font): size only.
_DEFAULT_PX = (14, 14, 17)

# Font lists are filled in by apply_typography() before any widget is created.
F_TITLE = []; F_BAR = []; F_BAR_BOLD = []; F_BANNER = []; F_SIDE = []; F_INFO = []
F_SMALL = []; F_TABLE = []; F_HEAD = []; F_DETAILS = []; F_START = []; F_INSPECT = []
F_COUNT = []; F_BUTTON_BOLD = []; F_CONTROL = []; F_TEXT = []

# TREE_ROW, TREE_ROWS (main), TREE_ROWS_TEST, DETAILS_LINES (main), DETAILS_LINES_TEST, STATUS_CHARS
_SPACING = {
    "compact":  (20, 2, 2, 3, 2, 10),
    "standard": (22, 7, 4, 5, 3, 22),
    "large":    (26, 9, 6, 5, 4, 70),
}
# original values: title pady 4, START pady (5, 2), row pady 2, test box pady (0, 4), file list pady (2, 2),
# lens menu pady = Tk default (None keeps it)
_PADS = {
    "compact":  {"title": 1, "start": (1, 0), "row": 1, "box": (0, 1), "files": (0, 0), "menu": 0},
    "standard": {"title": 4, "start": (5, 2), "row": 2, "box": (0, 4), "files": (2, 2), "menu": None},
    "large":    {"title": 4, "start": (5, 2), "row": 2, "box": (0, 4), "files": (2, 2), "menu": None},
}
_RIGHT_W = {"compact": 330, "standard": 330, "large": 470}   # original 330
_COL_W = (56, 48, 128, 46, 46)   # original (50, 52, 130, 46, 46), same total; SIDE +6 px so "FRONT" fits

TIER = "standard"; SCREEN = (1024, 600)
TREE_ROW, TREE_ROWS, TREE_ROWS_TEST, DETAILS_LINES, DETAILS_LINES_TEST, STATUS_CHARS = _SPACING[TIER]
PAD = dict(_PADS[TIER]); RIGHT_W = 330; COL_W = _COL_W


def tier_for(height):
    return "compact" if height < 520 else "standard" if height < 800 else "large"


def apply_typography(root, window_size=None):
    """Call once right after tk.Tk(). window_size=None means full screen."""
    global TIER, SCREEN, TREE_ROW, TREE_ROWS, TREE_ROWS_TEST, DETAILS_LINES, DETAILS_LINES_TEST
    global STATUS_CHARS, PAD, RIGHT_W, COL_W
    SCREEN = tuple(window_size) if window_size else (root.winfo_screenwidth(), root.winfo_screenheight())
    TIER = tier_for(SCREEN[1])
    i = ("compact", "standard", "large").index(TIER)
    (TREE_ROW, TREE_ROWS, TREE_ROWS_TEST, DETAILS_LINES, DETAILS_LINES_TEST,
     STATUS_CHARS) = _SPACING[TIER]
    PAD = dict(_PADS[TIER])
    RIGHT_W = _RIGHT_W[TIER]
    COL_W = tuple(round(w * RIGHT_W / 330) for w in _COL_W)
    g = globals()
    for name, (family, weight, sizes) in _ROLES.items():
        g[name][:] = [family, -sizes[i], weight]
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkCaptionFont", "TkSmallCaptionFont",
                 "TkIconFont", "TkTooltipFont", "TkHeadingFont", "TkFixedFont"):
        try:
            tkfont.nametofont(name, root=root).configure(size=-_DEFAULT_PX[i])   # size only
        except Exception:
            pass
    return TIER


def fit_geometry(width, height):
    """Original window size, limited to the screen (Settings / History on 800x400)."""
    w, h = min(width, SCREEN[0]), min(height, SCREEN[1])
    return f"{w}x{h}+0+0" if (w, h) != (width, height) else f"{w}x{h}"
