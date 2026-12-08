#!/usr/bin/env python3
"""
check_ncnn_parity.py - verify an exported NCNN model against its .pt:
for every image, match boxes (same class, IoU>=0.5) and report box-count
difference, mean IoU of matched pairs and the largest confidence difference.
Also times both backends on this machine.

  python check_ncnn_parity.py --pt best.pt --ncnn best_ncnn_model --imgsz 512 1216 \
      --images canvas1.jpg canvas2.jpg dataset/images/test/*.jpg --out parity.json
"""
import argparse, json, time
from pathlib import Path
import numpy as np


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1]); x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - i + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pt", required=True); ap.add_argument("--ncnn", required=True)
    ap.add_argument("--imgsz", type=int, nargs="+", default=[640])
    ap.add_argument("--images", nargs="+", required=True)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--out", default="parity.json")
    a = ap.parse_args()
    from ultralytics import YOLO
    imgsz = a.imgsz if len(a.imgsz) == 2 else a.imgsz[0]
    mp, mn = YOLO(a.pt), YOLO(a.ncnn, task="detect")
    for m in (mp, mn):
        m.predict(a.images[0], imgsz=imgsz, conf=a.conf, verbose=False)
    rows, tp, tn = [], [], []
    for f in a.images:
        t0 = time.perf_counter(); rp = mp.predict(f, imgsz=imgsz, conf=a.conf, verbose=False)[0]; tp.append(time.perf_counter() - t0)
        t0 = time.perf_counter(); rn = mn.predict(f, imgsz=imgsz, conf=a.conf, verbose=False)[0]; tn.append(time.perf_counter() - t0)
        P = list(zip(rp.boxes.xyxy.numpy(), rp.boxes.cls.numpy(), rp.boxes.conf.numpy()))
        N = list(zip(rn.boxes.xyxy.numpy(), rn.boxes.cls.numpy(), rn.boxes.conf.numpy()))
        used, ious, dconf = set(), [], []
        for bp, cp, sp in P:
            best, bj = 0, None
            for j, (bn, cn, sn) in enumerate(N):
                if j not in used and cn == cp:
                    v = iou(bp, bn)
                    if v > best: best, bj = v, j
            if bj is not None and best >= 0.5:
                used.add(bj); ious.append(best); dconf.append(abs(float(sp) - float(N[bj][2])))
        rows.append({"image": Path(f).name, "pt_boxes": len(P), "ncnn_boxes": len(N), "matched": len(ious),
                     "mean_iou": round(float(np.mean(ious)), 4) if ious else None,
                     "max_conf_diff": round(float(max(dconf)), 4) if dconf else None})
        print(rows[-1])
    tot_p = sum(r["pt_boxes"] for r in rows); tot_n = sum(r["ncnn_boxes"] for r in rows); tot_m = sum(r["matched"] for r in rows)
    summ = {"images": len(rows), "pt_boxes": tot_p, "ncnn_boxes": tot_n, "matched": tot_m,
            "match_rate_vs_pt": round(tot_m / max(tot_p, 1), 4),
            "max_conf_diff": max((r["max_conf_diff"] or 0) for r in rows),
            "pt_ms_per_image_this_machine": round(1000 * float(np.mean(tp)), 1),
            "ncnn_ms_per_image_this_machine": round(1000 * float(np.mean(tn)), 1),
            "imgsz": imgsz, "conf": a.conf}
    Path(a.out).write_text(json.dumps({"summary": summ, "images": rows}, indent=2))
    print("SUMMARY", json.dumps(summ))


if __name__ == "__main__":
    main()
