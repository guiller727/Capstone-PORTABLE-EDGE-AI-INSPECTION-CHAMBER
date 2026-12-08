#!/usr/bin/env python3
"""
eval_pcbx.py (V5 copy of the V4 script, unchanged logic) - component-level evaluation on real PCB X canvases.

For every annotated component in the evaluated region it reports what the
inspection program would see:
  OK         same-class detection, IoU >= 0.5 with the annotation, conf >= 0.5
  UNCERTAIN  same as OK but 0.25 <= conf < 0.5       (-> REVIEW in the program)
  WRONG      best overlapping detection (conf >= 0.25) has another class
  MISSED     nothing usable
and false positives (conf >= 0.25 boxes in the region that overlap no part).

  --region heldout   fold A/B: only the components NOT used for training (honest part)
  --region all       every component (for the final model this is TRAINING DATA: it
                     only shows that the model fits what it was trained on)

  python eval_pcbx.py --model best.pt --fold A --region heldout --out evalA.json
  python eval_pcbx.py --model v3.pt --class-map "resistor=resistor,capacitor=smd_capacitor,diode=diode,ic=ic8,connector=connector" ...
"""
import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SPLIT_X = {"top": 690, "bottom": 600}


def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--annotations", default=str(HERE / "annotations" / "pcbx_annotations.json"))
    ap.add_argument("--fold", choices=["A", "B", "all"], default="all")
    ap.add_argument("--region", choices=["heldout", "all"], default="heldout")
    ap.add_argument("--images", nargs="*", help="other canvases with the same annotations "
                    "(e.g. digitally edited copies); default: the annotated canvases")
    ap.add_argument("--class-map", default="", help="model=v4 class pairs; default identity")
    ap.add_argument("--imgsz", type=int, nargs=2, default=[512, 1216])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from ultralytics import YOLO
    m = YOLO(a.model, task="detect")
    cmap = dict(p.split("=") for p in a.class_map.split(",")) if a.class_map else None
    ann = json.loads(Path(a.annotations).read_text())
    base = Path(a.annotations).parent
    held_reg = {"A": "R", "B": "L"}.get(a.fold)
    rows, fps, times = [], [], []
    for im in ann["images"]:
        side = im["side"]
        img = cv2.imread(str(base / im["file"]))
        t0 = time.perf_counter()
        r = m.predict(img, imgsz=a.imgsz, conf=0.01, verbose=False)[0]
        times.append(time.perf_counter() - t0)
        dets = []
        for b, c, s in zip(r.boxes.xyxy.numpy(), r.boxes.cls.numpy().astype(int), r.boxes.conf.numpy()):
            name = m.names[c]
            name = cmap.get(name) if cmap is not None else name
            dets.append((name, float(s), [float(v) for v in b]))

        def in_region(x1, x2):
            cx = (x1 + x2) / 2
            if a.region == "all" or held_reg is None:
                return True
            return (cx >= SPLIT_X[side]) if held_reg == "R" else (cx < SPLIT_X[side])
        comps = [b for b in im["boxes"] if in_region(b["x1"], b["x2"])]
        used = set()
        for b in comps:
            gt = [b["x1"], b["y1"], b["x2"], b["y2"]]
            same = [(s, iou(gt, d), j) for j, (n, s, d) in enumerate(dets) if n == b["class"] and iou(gt, d) >= 0.5]
            other = [(s, n) for n, s, d in dets if n != b["class"] and s >= 0.25 and iou(gt, d) >= 0.5]
            best = max(same, default=None)
            if best and best[0] >= 0.5:
                st = "OK"
            elif best and best[0] >= 0.25:
                st = "UNCERTAIN"
            elif other:
                st = "WRONG"
            else:
                st = "MISSED"
            if best and best[0] >= 0.25:
                used.add(best[2])
            rows.append({"image": im["file"], "side": side, "id": b["id"], "class": b["class"], "status": st,
                         "conf": round(best[0], 3) if best else None, "iou": round(best[1], 3) if best else None,
                         "wrong_as": max(other)[1] if (st == "WRONG") else None})
        for j, (n, s, d) in enumerate(dets):
            if s < 0.25 or j in used or not in_region(d[0], d[2]):
                continue
            if any(iou([b["x1"], b["y1"], b["x2"], b["y2"]], d) >= 0.3 for b in im["boxes"]):
                continue                      # overlaps a real part (possibly a duplicate) - not a phantom
            fps.append({"image": im["file"], "class": n, "conf": round(s, 3), "box": [round(v) for v in d]})
    per = {}
    for r in rows:
        p = per.setdefault(r["class"], {"n": 0, "OK": 0, "UNCERTAIN": 0, "WRONG": 0, "MISSED": 0})
        p["n"] += 1
        p[r["status"]] += 1
    tot = {k: sum(p[k] for p in per.values()) for k in ("n", "OK", "UNCERTAIN", "WRONG", "MISSED")}
    out = {"model": a.model, "fold": a.fold, "region": a.region, "imgsz": a.imgsz,
           "components": tot["n"], "summary": tot,
           "coverage_conf>=0.25": round((tot["OK"] + tot["UNCERTAIN"]) / max(tot["n"], 1), 3),
           "coverage_conf>=0.5": round(tot["OK"] / max(tot["n"], 1), 3),
           "false_positives_conf>=0.25": len(fps),
           "ms_per_canvas_this_machine": round(1000 * float(np.mean(times)), 1),
           "per_class": per, "components_detail": rows, "false_positives": fps}
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("fold", "region", "components", "summary", "coverage_conf>=0.25",
                                          "coverage_conf>=0.5", "false_positives_conf>=0.25")}))
    for k, v in sorted(per.items()):
        print(f"  {k:18s} {v}")


if __name__ == "__main__":
    main()
