"""
gui/corner_dialog.py - Test Program only: mark the 4 board corners on an image
by clicking, for photos where the automatic board-outline search fails (e.g. a
phone photo on a patterned desk mat). In the chamber this is never needed.

Click the 4 corners of the PCB in any order; right-click or "Reset" to start
again; "Use corners" to accept, "Skip" to leave this image automatic.
"""
import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

from gui import theme
from gui.theme import F_BAR_BOLD


class CornerDialog:
    MAX_W, MAX_H = 1000, 640

    def __init__(self, parent, image_bgr, title="Mark board corners", existing=None):
        self.result = None
        h, w = image_bgr.shape[:2]
        max_w = min(self.MAX_W, theme.SCREEN[0] - 20)    # fit the picture on small screens
        max_h = min(self.MAX_H, theme.SCREEN[1] - 110)
        self.s = min(max_w / w, max_h / h, 1.0)
        small = cv2.resize(image_bgr, (int(w * self.s), int(h * self.s)), interpolation=cv2.INTER_AREA)
        self.top = tk.Toplevel(parent)
        self.top.title(title)
        self.top.configure(bg="#263238")
        self.top.transient(parent)
        tk.Label(self.top, text="Click the 4 corners of the PCB (any order). Right-click = reset.",
                 fg="white", bg="#263238", font=F_BAR_BOLD).pack(fill="x", pady=4)
        self.photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
        self.cv = tk.Canvas(self.top, width=small.shape[1], height=small.shape[0],
                            highlightthickness=0, cursor="crosshair")
        self.cv.pack(padx=6)
        self.cv.create_image(0, 0, image=self.photo, anchor="nw")
        row = tk.Frame(self.top, bg="#263238")
        row.pack(fill="x", pady=6)
        self.ok_btn = tk.Button(row, text="Use corners", state="disabled", bg="#2e7d32", fg="white",
                                font=F_BAR_BOLD, command=self._ok)
        self.ok_btn.pack(side="right", padx=6)
        tk.Button(row, text="Skip", command=self._cancel).pack(side="right")
        tk.Button(row, text="Reset", command=self._reset).pack(side="right", padx=6)
        self.info = tk.Label(row, text="0 / 4", fg="#b0bec5", bg="#263238")
        self.info.pack(side="left", padx=6)
        self.pts = []
        self.cv.bind("<Button-1>", self._click)
        self.cv.bind("<Button-3>", lambda e: self._reset())
        self.top.protocol("WM_DELETE_WINDOW", self._cancel)
        for p in existing or []:
            self.pts.append(tuple(p))
        self._redraw()

    def _click(self, e):
        if len(self.pts) < 4:
            self.pts.append((e.x / self.s, e.y / self.s))
            self._redraw()

    def _reset(self):
        self.pts = []
        self._redraw()

    def _redraw(self):
        self.cv.delete("mark")
        sp = [(x * self.s, y * self.s) for x, y in self.pts]
        if len(sp) == 4:
            from vision.board_alignment import order_corners
            o = order_corners(np.float32(self.pts)) * self.s
            self.cv.create_polygon(*o.flatten().tolist(), outline="#00e676", fill="", width=2,
                                   tags="mark")
        for i, (x, y) in enumerate(sp):
            self.cv.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#ffeb3b", width=2, tags="mark")
            self.cv.create_text(x + 10, y - 10, text=str(i + 1), fill="#ffeb3b", tags="mark",
                                font=F_BAR_BOLD)
        self.info.configure(text=f"{len(self.pts)} / 4")
        self.ok_btn.configure(state="normal" if len(self.pts) == 4 else "disabled")

    def _ok(self):
        self.result = [list(map(float, p)) for p in self.pts]
        self.top.destroy()

    def _cancel(self):
        self.result = None
        self.top.destroy()

    def show(self):
        self.top.grab_set()
        self.top.wait_window()
        return self.result
