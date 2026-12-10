"""
test_software/test_interface.py - operator screen of the TEST PROGRAM.

Same window as the camera program (it subclasses main_software gui.interface.App): banner,
FRONT/BACK panels with overlays, findings list + details box, operator
PASS/FAIL, counters, Settings and History. Only the image-source controls differ:

  right panel, top:  [ Select image(s)... ] [ Clear ]
                     file name(s) of the selection
                     Lens correction: none / upper camera / lower camera
                     [x] Verdict from the given side(s) only
  START  -> INSPECT IMAGE      (no FINISH, no live preview, no GPIO)

Select one image (one side of the board) or two images (front and back of the
same board). The side and orientation are identified automatically from the
markings, exactly as in the chamber. A new image can be selected at any time
without restarting.
"""
import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import config as C
from gui import theme
from gui.interface import App
from gui.overlay import message_image
from gui.theme import F_BAR_BOLD, F_BUTTON_BOLD, F_CONTROL, F_INSPECT, F_SMALL
from inspection.file_inspection import IMAGE_TYPES, LENS_CHOICES, load_image

log = logging.getLogger(__name__)
FILETYPES = [("Images", " ".join(f"*{e}" for e in IMAGE_TYPES)), ("All files", "*.*")]


class TestApp(App):
    def __init__(self, system, start_worker=True, initial_files=None, initial_dir=None):
        self.selected = []
        self.corners = {}                     # {path str: 4 corners} marked by hand
        self.initial_dir = Path(initial_dir) if initial_dir else Path.home()
        super().__init__(system, inputs=None, start_worker=start_worker)
        self.root.title(f"{C.BOARD_NAME} Inspection - TEST PROGRAM")
        self.root.bind("<Control-o>", lambda e: self.select_images())
        self.root.bind("<Return>", lambda e: self.request_start())
        if initial_files:
            self._set_selection([Path(p) for p in initial_files])

    # ================================================================== layout
    def _build(self):
        super()._build()
        # title bar: mark this as the test program
        tk.Label(self.profile_lbl.master, text="TEST PROGRAM", fg="#ffd54f",
                 bg="#263238", font=F_BAR_BOLD).pack(side="left", padx=8)
        right = self.flags.master
        box = tk.Frame(right, bg="#263238")
        box.pack(fill="x", pady=theme.PAD["box"], before=self.flags)
        row = tk.Frame(box, bg="#263238")
        row.pack(fill="x")
        self.select_btn = tk.Button(row, text="Select image(s)...", font=F_BUTTON_BOLD,
                                    bg="#00838f", fg="white", activebackground="#006064",
                                    command=self.select_images)
        self.select_btn.pack(side="left", expand=True, fill="x")
        tk.Button(row, text="Corners...", command=self.mark_corners).pack(side="left")
        tk.Button(row, text="Clear", command=lambda: self._set_selection([])).pack(side="left")
        self.file_lbl = tk.Label(box, text="No image selected", fg="#b0bec5", bg="#37474f",
                                 anchor="w", justify="left", wraplength=theme.RIGHT_W - 15,
                                 font=F_SMALL)
        self.file_lbl.pack(fill="x", pady=theme.PAD["files"])
        lens_row = tk.Frame(box, bg="#263238")
        lens_row.pack(fill="x")
        tk.Label(lens_row, text="Lens correction:", fg="white", bg="#263238",
                 font=F_SMALL).pack(side="left")
        self.lens_var = tk.StringVar(value=getattr(self.system, "lens", "none"))
        om = tk.OptionMenu(lens_row, self.lens_var, *LENS_CHOICES, command=self._lens_changed)
        om.configure(font=F_CONTROL, highlightthickness=0)
        if theme.PAD["menu"] is not None:
            om.configure(pady=theme.PAD["menu"])
        om.pack(side="left", fill="x", expand=True)
        self.single_var = tk.BooleanVar(value=getattr(self.system, "single_side_verdict", True))
        tk.Checkbutton(box, text="Verdict from the given side(s) only", variable=self.single_var,
                       command=self._single_changed, fg="white", bg="#263238",
                       selectcolor="#37474f", activebackground="#263238",
                       font=F_CONTROL).pack(anchor="w")
        self.details.configure(height=theme.DETAILS_LINES_TEST)   # text sizes: room for the file controls
        self.flags.configure(height=theme.TREE_ROWS_TEST)
        # file names make the side headers long: let them clip instead of widening the window
        for lbl in self.side_info.values():
            lbl.configure(width=1, anchor="w")
            lbl.pack_configure(fill="x", expand=True)
        # START -> INSPECT IMAGE; no FINISH / preview in the test program
        self.start_btn.configure(text="INSPECT IMAGE", font=F_INSPECT)
        self.finish_btn.pack_forget()
        self.preview_btn.configure(text="Open log folder", command=self._open_logs)

    # ================================================================== selection
    def select_images(self):
        files = filedialog.askopenfilenames(
            parent=self.root, title="Select one PCB image (one side) or two (front + back)",
            initialdir=str(self.initial_dir), filetypes=FILETYPES)
        if files:
            self._set_selection([Path(f) for f in files])

    def _set_selection(self, paths):
        if len(paths) > 2:
            messagebox.showwarning("Test Program", "Select at most two images: the front and "
                                   "the back of the same board.", parent=self.root)
            paths = paths[:2]
        good, bad = [], []
        previews = []
        for p in paths:
            try:
                previews.append(load_image(p))
                good.append(p)
            except Exception as exc:
                bad.append(str(exc))
        if bad:
            messagebox.showerror("Test Program", "\n".join(bad), parent=self.root)
        self.selected = good
        self.corners = {k: v for k, v in self.corners.items() if Path(k) in good}
        if good:
            self.initial_dir = good[0].parent
        self.file_lbl.configure(text="\n".join(
            f"{i + 1}. {p.name}" + ("   [corners marked]" if str(p) in self.corners else "")
            for i, p in enumerate(good))
                                or "No image selected")
        # preview: image 1 in the upper panel, image 2 in the lower panel (the real
        # side is identified when you press INSPECT IMAGE)
        for i, side in enumerate(("top", "bottom")):
            if i < len(previews):
                self._show_image(side, previews[i])
                self.side_info[side].configure(
                    text=f"SELECTED: {good[i].name} - side identified on inspection")
            else:
                self._show_image(side, message_image("No image" if good else
                                                     "Select image(s)...", color=(150, 170, 180)))
                self.side_info[side].configure(text="")
        self._clear_flags()
        if good:
            self._set_banner("IMAGE SELECTED - PRESS INSPECT", "READY")
        self.status.configure(text=f"{len(good)} image(s) selected" if good else
                              "Select an image (Ctrl+O)")

    def mark_corners(self, only=None):
        """Mark the board corners by hand (only needed when the outline is not found)."""
        if not self.selected:
            messagebox.showinfo("Test Program", "Select an image first.", parent=self.root)
            return
        from gui.corner_dialog import CornerDialog
        for p in only or self.selected:
            try:
                img = self.system.corner_view(load_image(p))
            except Exception as exc:
                messagebox.showerror("Test Program", str(exc), parent=self.root)
                continue
            res = CornerDialog(self.root, img, f"Board corners - {p.name}",
                               self.corners.get(str(p))).show()
            if res:
                self.corners[str(p)] = res
            else:
                self.corners.pop(str(p), None)
        self._set_selection(list(self.selected))

    def _lens_changed(self, value):
        self.corners = {}                      # corners belong to one lens setting
        self.cmd_q.put(("lens", value))

    def _single_changed(self):
        self.system.single_side_verdict = bool(self.single_var.get())

    def _open_logs(self):
        from gui.history_window import _open
        folder = C.LOGS_DIR / "test_program"
        folder.mkdir(parents=True, exist_ok=True)
        _open(folder)

    # ================================================================== actions
    def request_start(self):
        if self.busy or not self.system.ready:
            return
        if not self.selected:
            messagebox.showinfo("Test Program", "Select an image first (Select image(s)...).",
                                parent=self.root)
            return
        self.busy = True
        self.cmd_q.put(("inspect_files", list(self.selected), dict(self.corners)))

    # ================================================================== worker thread
    def _worker(self):
        try:
            self.system.start(progress=lambda m: self.ui_q.put(("status", m)))
        except Exception as exc:
            log.exception("start-up failed")
            self.system.problems = [f"start-up error: {exc}"]
            self.system.ready = False
        self.ui_q.put(("ready", None))
        while True:
            cmd = self.cmd_q.get()
            if cmd == "quit":
                self.system.close()
                return
            try:
                if isinstance(cmd, tuple) and cmd[0] == "inspect_files":
                    self.ui_q.put(("busy", None))
                    out = self.system.inspect_files(
                        cmd[1], progress=lambda m: self.ui_q.put(("status", m)), corners=cmd[2])
                    self.ui_q.put(("result", out))
                elif isinstance(cmd, tuple) and cmd[0] == "lens":
                    self.system.set_lens(cmd[1])
                    self.ui_q.put(("status", f"Lens correction: {cmd[1]}"))
                elif cmd == "reload":
                    self.system.reload(progress=lambda m: self.ui_q.put(("status", m)))
                    self.ui_q.put(("ready", None))
                elif cmd == "reload_golden":
                    probs = self.system.reload_golden()
                    self.ui_q.put(("status", "Golden reference reloaded" if not probs else probs[0]))
                    self.ui_q.put(("ready", None))
            except Exception as exc:
                log.exception("worker command %s crashed", cmd)
                self.ui_q.put(("result", {"state": "ERROR", "message": str(exc)}))

    # ================================================================== GUI thread
    def _on_ready(self, _):
        super()._on_ready(_)
        if self.system.ready:
            self._set_banner("READY - SELECT AN IMAGE", "READY")
            self.status.configure(text="Select an image (Ctrl+O), then INSPECT IMAGE")
            warn = getattr(self.system, "warnings", [])
            if warn:
                for w in warn:
                    self._add_flag(("SETUP", "", w, "", ""), "REVIEW", w)
                self.details.configure(text="Warning: " + warn[0])
            if self.selected:
                self._set_selection(self.selected)

    def _on_result(self, out):
        super()._on_result(out)
        files = out.get("files")
        if files:
            self.status.configure(text="Inspected: " + ", ".join(Path(f).name for f in files)[:theme.STATUS_CHARS])
        if out.get("state") == "NO_BOARD":
            self.details.configure(text=out.get("message", ""))
            if messagebox.askyesno("Board not found", "The board outline was not found "
                                   "automatically.\n\nMark the 4 board corners by hand and "
                                   "inspect again?", parent=self.root):
                self.mark_corners()
                if self.corners:
                    self.request_start()
