"""
hwtest/gui.py - Hardware Test Software window (made for the 800x400 / 800x480 LCD).

Same look as the Main Software (colours, fonts from main_software/gui/theme.py):
  title bar   PCB X Hardware Test | HARDWARE or SIMULATION | status
  banner      PASS / FAIL / REVIEW + the last test's name
  left        Camera 0 and Camera 1 pictures (live preview / last capture)
  right       test buttons, LED switches, FULL SEQUENCE, orientation test,
              settle / LED-hold times, log, Open output, Exit
Tests run in one worker thread; Tkinter is only touched in the main thread.
"""
import os
import platform
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import messagebox

import cv2
from PIL import Image, ImageTk

import config as C
from gui import theme
from gui.theme import (F_BANNER, F_BAR, F_BAR_BOLD, F_DETAILS, F_SIDE, F_SMALL, F_START, F_TITLE,
                       apply_typography)
from hwtest import procedures as P

BG, PANEL = "#263238", "#37474f"
COLORS = {"PASS": "#1f9d3a", "FAIL": "#c62828", "REVIEW": "#ef8c00", "READY": "#455a64", "BUSY": "#1565c0"}
PLACEMENTS = [(face, ang) for face in ("front", "back") for ang in (0, 90, 180, 270)]


class HardwareTestApp:
    def __init__(self, rig, simulate=False, fullscreen=True, output_root=None):
        self.rig, self.simulate = rig, simulate
        self.out_dir = P.new_output_dir(output_root)
        self.jobs, self.ui = queue.Queue(), queue.Queue()
        self.busy, self.preview_on = False, None
        self.root = tk.Tk()
        self.root.title("PCB X Hardware Test")
        if fullscreen:
            self.root.attributes("-fullscreen", True)
        else:
            self.root.geometry(f"{C.WINDOW_SIZE[0]}x{C.WINDOW_SIZE[1]}")
        apply_typography(self.root, None if fullscreen else C.WINDOW_SIZE)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.exit)
        self._build()
        threading.Thread(target=self._worker, daemon=True).start()
        self.root.after(50, self._poll)
        s = rig.slots
        if rig.external:
            self.log(f"Camera 0 = {s[0].name} (CAM0) | Camera 1 = {s[1].name} (CAM1)")
            self.log("Lighting: external USB bars (always on) - this program sends no LED commands")
        else:
            self.log(f"Camera 0 = {s[0].name} (CAM0), LED 0 = '{s[0].led}' strip | "
                     f"Camera 1 = {s[1].name} (CAM1), LED 1 = '{s[1].led}' strip")
            self.log(f"LED backend: {rig.leds.backend}")
        self.log(f"Output: {self.out_dir}")

    # ------------------------------------------------------------------ layout
    def _build(self):
        r = self.root
        top = tk.Frame(r, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="PCB X Hardware Test", fg="white", bg=BG, font=F_TITLE).pack(
            side="left", padx=8, pady=theme.PAD["title"])
        tk.Label(top, text="SIMULATION - no hardware" if self.simulate else "HARDWARE",
                 fg="#ffd54f" if self.simulate else "#a5d6a7", bg=BG, font=F_BAR_BOLD).pack(side="left", padx=8)
        self.status = tk.Label(top, text="Ready", fg="#cfd8dc", bg=BG, font=F_BAR)
        self.status.pack(side="right", padx=8)
        self.banner = tk.Label(r, text="READY", fg="white", bg=COLORS["READY"], font=F_BANNER, height=1)
        self.banner.pack(fill="x", padx=6, pady=(0, 3))
        body = tk.Frame(r, bg=BG)
        body.pack(fill="both", expand=True, padx=6, pady=2)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(body, bg=BG, width=theme.RIGHT_W)
        right.pack(side="right", fill="y", padx=(6, 0))
        right.pack_propagate(False)

        self.img_labels, self.imgs = {}, {}
        for i in (0, 1):
            s = self.rig.slots[i]
            hdr = tk.Frame(left, bg=BG)
            hdr.pack(fill="x")
            tk.Label(hdr, text=f"Camera {i}", fg="white", bg=BG, font=F_SIDE).pack(side="left")
            how = (f"LED Bar {i} side (external, always on)" if self.rig.external
                   else f"lit by LED {i} ('{s.led}' strip)")
            tk.Label(hdr, text=f"{s.name} camera (CAM{i}) - {how}",
                     fg="#b0bec5", bg=BG, font=F_SMALL, anchor="w", width=1).pack(
                side="left", padx=6, fill="x", expand=True)
            lab = tk.Label(left, bg=PANEL, text="no image yet", fg="#90a4ae", font=F_SMALL)
            lab.pack(fill="both", expand=True, pady=(0, 3))
            self.img_labels[i] = lab

        def row(parent=right):
            f = tk.Frame(parent, bg=BG)
            f.pack(fill="x", pady=1)
            return f

        def btn(f, text, cmd, **kw):
            b = tk.Button(f, text=text, command=cmd, **kw)
            b.pack(side="left", expand=True, fill="x")
            return b

        out = self.out_dir
        f = row()
        btn(f, "Camera 0", lambda: self.start_test(P.camera_test, self.rig, 0, on_frame=self.frame, out_dir=out))
        btn(f, "Camera 1", lambda: self.start_test(P.camera_test, self.rig, 1, on_frame=self.frame, out_dir=out))
        btn(f, "Both cameras", lambda: self.start_test(P.both_cameras_test, self.rig, out_dir=out))
        if self.rig.external:
            # CURRENT: USB light bars on their own charger - nothing to switch, no LED controls
            tk.Label(right, text="Lighting: external USB light bars, always ON (backend dummy). "
                                 "Not switched by this program - check them by eye.",
                     fg="#ffd54f", bg=BG, font=F_SMALL, justify="left", anchor="w",
                     wraplength=theme.RIGHT_W - 10).pack(fill="x", pady=1)
            f = row()
            btn(f, "Lighting checklist...", self.checklist)
            self.preview_btn = btn(f, "Preview: off", self.toggle_preview)
            self.seq_btn = tk.Button(right, text="COMBINED CAPTURE", font=F_START, bg="#1565c0", fg="white",
                                     activebackground="#0d47a1", height=1,
                                     command=lambda: self.start_test(P.combined_capture_test, self.rig,
                                                                     settle_s=self.settle.get(),
                                                                     on_step=self.status_msg, out_dir=out))
        else:
            # inactive alternative: switched WS2812B / MOSFET LEDs
            for i in (0, 1):
                f = row()
                btn(f, f"LED {i} ON", lambda i=i: self.led(i, True))
                btn(f, f"LED {i} OFF", lambda i=i: self.led(i, False))
                btn(f, f"LED {i} test", lambda i=i: self.start_test(P.led_test, self.rig, i,
                                                                    hold_s=self.hold.get(), confirm=self.ask))
            self.seq_btn = tk.Button(right, text="FULL SEQUENCE", font=F_START, bg="#1565c0", fg="white",
                                     activebackground="#0d47a1", height=1,
                                     command=lambda: self.start_test(P.sequence_test, self.rig,
                                                                     settle_s=self.settle.get(),
                                                                     on_step=self.status_msg))
        self.seq_btn.pack(fill="x", pady=theme.PAD["start"])
        f = row()
        btn(f, "Orientation test...", self.orientation)
        if not self.rig.external:
            self.preview_btn = btn(f, "Preview: off", self.toggle_preview)
        f = row()
        self.settle = tk.DoubleVar(value=C.LED_SETTLE_S)
        self.hold = tk.DoubleVar(value=2.0)
        spins = (("settle s", self.settle, 3.0),) if self.rig.external else \
            (("settle s", self.settle, 3.0), ("LED hold s", self.hold, 30.0))
        for text, var, hi in spins:
            tk.Label(f, text=text, fg="white", bg=BG, font=F_SMALL).pack(side="left", padx=(4, 2))
            tk.Spinbox(f, from_=0.0, to=hi, increment=0.1, textvariable=var, width=4,
                       font=F_SMALL).pack(side="left")
        self.logbox = tk.Listbox(right, height=3, font=F_SMALL, bg=PANEL, fg="#eceff1",
                                 highlightthickness=0, borderwidth=0)
        self.logbox.pack(fill="both", expand=True, pady=(2, 1))
        f = row()
        btn(f, "Open output", self.open_output)
        if not self.rig.external:
            btn(f, "All LEDs OFF", lambda: self.led(None, False))
        btn(f, "Exit", self.exit)
        self.buttons = [w for w in right.winfo_children()]

    # ------------------------------------------------------------------ helpers
    def log(self, text):
        self.logbox.insert("end", time.strftime("%H:%M:%S ") + text)
        self.logbox.see("end")

    def status_msg(self, text):                 # callable from the worker
        self.ui.put(("status", text))

    def frame(self, index, img):                # callable from the worker
        self.ui.put(("image", (index, img)))

    def ask(self, question):                    # worker -> main thread dialog -> answer
        ev, box = threading.Event(), {}
        self.ui.put(("ask", (question, ev, box)))
        ev.wait()
        return box.get("answer")

    def _show(self, index, img):
        lab = self.img_labels[index]
        w, h = max(lab.winfo_width(), 50), max(lab.winfo_height(), 30)
        ih, iw = img.shape[:2]
        s = min(w / iw, h / ih)
        small = cv2.resize(img, (max(1, int(iw * s)), max(1, int(ih * s))), interpolation=cv2.INTER_AREA)
        photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
        lab.configure(image=photo, text="")
        self.imgs[index] = photo

    def _set_banner(self, status, text):
        self.banner.configure(text=f"{status} - {text}" if status in COLORS and status != "BUSY" else text,
                              bg=COLORS.get(status, COLORS["READY"]))

    # ------------------------------------------------------------------ actions
    def start_test(self, fn, *args, **kw):
        if self.busy:
            return
        self.preview_on = None
        self.busy = True
        self._set_banner("BUSY", "running...")
        self.jobs.put((fn, args, kw))

    def led(self, index, on):
        def job():
            if index is None or not on:
                self.rig.leds.all_off("manual OFF")
                return "LEDs off"
            self.rig.leds.on(self.rig.slots[index].led, f"manual LED {index} ON")
            return f"LED {index} ('{self.rig.slots[index].led}' strip) ON - the other strip is off"
        self.jobs.put(("manual", job))

    def toggle_preview(self):
        if self.busy:
            return
        nxt = {None: 0, 0: 1, 1: None}[self.preview_on]
        self.preview_on = nxt
        self.preview_btn.configure(text="Preview: off" if nxt is None else f"Preview: Cam {nxt}")
        if nxt is not None:
            self.jobs.put(("preview", nxt))
        else:
            self.jobs.put(("manual", lambda: (self.rig.leds.all_off("preview off"), "preview off")[1]))

    def open_output(self):
        path = str(self.out_dir)
        try:
            if platform.system() == "Windows":
                os.startfile(path)                   # noqa: S606
            else:
                subprocess.Popen(["xdg-open" if platform.system() == "Linux" else "open", path])
        except Exception:
            messagebox.showinfo("Output", path, parent=self.root)

    def checklist(self):
        if not self.busy:
            ChecklistDialog(self)

    def orientation(self):
        if self.busy:
            return
        OrientationDialog(self)

    def exit(self):
        self.preview_on = None
        self.jobs.put(None)
        try:
            self.rig.close()                         # LEDs off, cameras released
        finally:
            self.root.destroy()

    # ------------------------------------------------------------------ threads
    def _worker(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            try:
                if job[0] == "manual":
                    self.ui.put(("log", job[1]()))
                elif job[0] == "preview":
                    idx = job[1]
                    if not self.rig.external:
                        self.rig.leds.on(self.rig.slots[idx].led, f"preview Camera {idx}")
                    while self.preview_on == idx:
                        self.frame(idx, self.rig.open(idx).capture(fresh=False))
                        time.sleep(1.0 / max(1, C.PREVIEW_FPS))
                    self.rig.leds.all_off("preview stopped")
                else:
                    fn, args, kw = job
                    res = fn(*args, **kw)
                    res.data["mode"] = "SIMULATION" if self.simulate else "HARDWARE"
                    P.save(res, self.out_dir)
                    self.ui.put(("result", res))
            except Exception as exc:                 # never leave a light on
                self.rig.leds.all_off("error")
                self.ui.put(("error", str(exc)))

    def _poll(self):
        try:
            while True:
                kind, val = self.ui.get_nowait()
                if kind == "image":
                    self._show(*val)
                elif kind == "status":
                    self.status.configure(text=val[:40])
                elif kind == "log":
                    self.log(val)
                elif kind == "ask":
                    q, ev, box = val
                    box["answer"] = messagebox.askyesnocancel("Confirm", q + "\n\nYes / No / Cancel = not sure",
                                                             parent=self.root)
                    ev.set()
                elif kind == "error":
                    self.busy = False
                    self._set_banner("FAIL", val[:60])
                    self.log("ERROR " + val)
                elif kind == "result":
                    self.busy = False
                    res = val
                    for label, img in res.images.items():
                        if label.startswith("camera") or label == "still":
                            idx = int(label[-1]) if label != "still" else int(res.name.split()[1])
                            self._show(idx, img)
                    if res.name.startswith("LED") and "on" in res.images:
                        self._show(int(res.name.split()[1]), res.images["on"])
                    self._set_banner(res.status, res.name)
                    self.status.configure(text=res.status + (" (simulation)" if self.simulate else ""))
                    self.log(f"{res.status} {res.name}: {res.summary}")
                    for _, text, ok in res.steps:
                        if not ok:
                            self.log("   ! " + text)
                elif kind == "orient":
                    val()
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    def run(self):
        self.root.mainloop()


class ChecklistDialog:
    """Manual lighting checklist (external USB light bars). Each item: Yes / No / Not checked."""

    def __init__(self, app):
        self.app = app
        self.top = tk.Toplevel(app.root, bg=BG)
        self.top.title("Lighting checklist")
        self.top.transient(app.root)
        W, H = theme.SCREEN
        self.top.geometry(f"{min(780, W - 10)}x{min(380, H - 20)}+5+10")
        self.vars = {}
        for key, text in P.CHECKLIST:
            f = tk.Frame(self.top, bg=BG)
            f.pack(fill="x", padx=6, pady=1)
            if key == "software":
                ok = app.rig.external
                tk.Label(f, text=("OK  " if ok else "NO  ") + text + " (checked automatically)",
                         fg="#a5d6a7" if ok else "#ef9a9a", bg=BG, font=F_SMALL, anchor="w",
                         justify="left", wraplength=min(760, W - 30)).pack(fill="x")
                continue
            v = tk.StringVar(value="?")
            self.vars[key] = v
            for val, lab in (("y", "Yes"), ("n", "No"), ("?", "Not checked")):
                tk.Radiobutton(f, text=lab, variable=v, value=val, bg=BG, fg="white", selectcolor=PANEL,
                               font=F_SMALL, activebackground=BG).pack(side="right")
            tk.Label(f, text=text, fg="white", bg=BG, font=F_SMALL, anchor="w", justify="left",
                     wraplength=min(500, W - 280)).pack(side="left", fill="x", expand=True)
        b = tk.Frame(self.top, bg=BG)
        b.pack(fill="x", padx=6, pady=6)
        tk.Button(b, text="Save checklist", font=F_BAR_BOLD, bg="#1565c0", fg="white",
                  command=self.finish).pack(side="left", expand=True, fill="x")
        tk.Button(b, text="Cancel", command=self.top.destroy).pack(side="left", expand=True, fill="x")

    def finish(self):
        texts = {text: key for key, text in P.CHECKLIST}
        conv = {"y": True, "n": False, "?": None}
        res = P.lighting_checklist(self.app.rig, lambda text: conv[self.vars[texts[text]].get()])
        res.data["mode"] = "SIMULATION" if self.app.simulate else "HARDWARE"
        P.save(res, self.app.out_dir)
        self.app.ui.put(("result", res))
        self.top.destroy()


class OrientationDialog:
    """Guides the operator through 8 placements: FRONT up and BACK up (physically
    flipped), each at 0/90/180/270 deg (rotated in the tray). Each placement runs the
    full LED + camera sequence and the Main Software's analysis of both images."""

    def __init__(self, app):
        self.app, self.i, self.records = app, 0, []
        self.top = tk.Toplevel(app.root, bg=BG)
        self.top.title("Four-orientation test")
        self.top.transient(app.root)
        W, H = theme.SCREEN
        self.top.geometry(f"{min(760, W - 20)}x{min(330, H - 40)}+10+20")
        self.msg = tk.Label(self.top, fg="white", bg=BG, font=F_SIDE, justify="left", anchor="w",
                            wraplength=min(740, W - 40))
        self.msg.pack(fill="x", padx=8, pady=6)
        self.res = tk.Label(self.top, fg="#cfd8dc", bg=PANEL, font=F_DETAILS, justify="left", anchor="nw",
                            wraplength=min(740, W - 40), height=6)
        self.res.pack(fill="both", expand=True, padx=8)
        f = tk.Frame(self.top, bg=BG)
        f.pack(fill="x", padx=8, pady=6)
        self.cap = tk.Button(f, text="Capture + analyse", font=F_BAR_BOLD, bg="#1565c0", fg="white",
                             command=self.capture)
        self.cap.pack(side="left", expand=True, fill="x")
        tk.Button(f, text="Skip", command=self.next).pack(side="left", expand=True, fill="x")
        tk.Button(f, text="Finish", command=self.finish).pack(side="left", expand=True, fill="x")
        self.analyzer = None
        self.show()

    def placement(self):
        face, ang = PLACEMENTS[self.i]
        return {"face_up": face, "angle": ang}

    def show(self):
        if self.i >= len(PLACEMENTS):
            return self.finish()
        p = self.placement()
        flip = " (PHYSICALLY FLIPPED: back side faces the upper camera)" if p["face_up"] == "back" else ""
        self.msg.configure(text=f"Placement {self.i + 1} of 8: put the GOOD board {p['face_up'].upper()} side "
                                f"up{flip}, rotated {p['angle']} deg clockwise from the normal position "
                                "(long edge left-right, 'SHARP' text at the bottom). Close the door, "
                                "then press Capture.")

    def capture(self):
        p = self.placement()
        self.cap.configure(state="disabled")
        self.res.configure(text="capturing and analysing...")
        app = self.app
        settle = app.settle.get()                   # read Tk variables in the main thread only
        if app.simulate:
            app.rig.scene.face_up, app.rig.scene.angle = p["face_up"], p["angle"]

        def job():
            if app.rig.external:
                seq = P.combined_capture_test(app.rig, settle_s=settle, out_dir=app.out_dir)
            else:
                seq = P.sequence_test(app.rig, settle_s=settle)
            if self.analyzer is None:
                self.analyzer = P.Analyzer()
            if self.analyzer.problems:
                return seq, {"placement": p, "state": "NOT_READY", "cameras": {},
                             "sides_identified": False, "error": "; ".join(self.analyzer.problems)}
            imgs = {i: seq.images[f"camera{i}"] for i in (0, 1) if f"camera{i}" in seq.images}
            out = self.analyzer.analyze(imgs, app.rig.slots) if len(imgs) == 2 else {"state": "NO_IMAGES"}
            return seq, P.orientation_record(out, p, app.rig.slots)

        def run():
            try:
                seq, rec = job()
            except Exception as exc:
                app.rig.leds.all_off("error")
                seq, rec = None, {"placement": p, "state": f"error: {exc}", "cameras": {},
                                  "sides_identified": False}
            app.ui.put(("orient", lambda: self.done(seq, rec)))
        threading.Thread(target=run, daemon=True).start()

    def done(self, seq, rec):
        self.cap.configure(state="normal")
        if seq is not None:
            for i in (0, 1):
                if seq.images.get(f"camera{i}") is not None:
                    self.app._show(i, seq.images[f"camera{i}"])
        self.records.append(rec)
        cams = "; ".join(f"{k}: {v['side']} rot {v['rotation_deg']} ({v['status']})"
                         for k, v in rec.get("cameras", {}).items())
        self.res.configure(text=f"{rec['placement']['face_up']} up {rec['placement']['angle']} deg -> "
                                f"sides {'OK' if rec.get('sides_identified') else 'NOT OK'} | {cams} | "
                                f"inspection {rec.get('verdict') or rec.get('state')}")
        self.app.log(f"orientation {rec['placement']}: sides "
                     f"{'OK' if rec.get('sides_identified') else 'NOT OK'}, verdict {rec.get('verdict')}")
        self.next()

    def next(self):
        self.i += 1
        if self.i < len(PLACEMENTS):
            self.show()
        else:
            self.finish()

    def finish(self):
        res = P.orientation_summary(self.records)
        res.data["mode"] = "SIMULATION" if self.app.simulate else "HARDWARE"
        P.save(res, self.app.out_dir)
        self.app.ui.put(("result", res))
        self.top.destroy()
