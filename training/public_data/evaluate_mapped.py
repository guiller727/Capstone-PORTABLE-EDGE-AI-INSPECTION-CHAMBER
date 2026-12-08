#!/usr/bin/env python3
"""
training/public_data/evaluate_mapped.py - evaluate ANY YOLO detection model on a
YOLO-format test split whose class names may differ from the model's, through a
class map. The same code scores every model, so the comparison is fair.

    python training/public_data/evaluate_mapped.py \
        --model runs/pcbgen_yolo26n/weights/best.pt \
        --data datasets/public_std/data.yaml --split test --out eval_ours.json

    python training/public_data/evaluate_mapped.py --model fine_best.pt \
        --data datasets/public_std/data.yaml --split test \
        --map "Resistor=resistor,Capacitor=capacitor,Electrolytic Capacitor=capacitor,IC=ic,Diode=diode,LED=led,Oscillator=crystal,Connector=connector,Switch/Button=switch" \
        --out eval_parsa.json

Model classes not in --map (or mapped to nothing) are ignored. With no --map,
classes are matched by identical name. Reports per-class and overall P, R,
mAP50, mAP50-95 (Ultralytics' ap_per_class, COCO 101-point interpolation),
a confusion matrix, and the mean inference time per image on THIS machine.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import yaml


def read_labels(path, w, h):
    out = []
    if path.exists():
        for line in path.read_text().split("\n"):
            p = line.split()
            if len(p) == 5:
                c, cx, cy, bw, bh = int(p[0]), *map(float, p[1:])
                out.append([c, (cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h])
    return np.array(out, dtype=float).reshape(-1, 5)


def iou_matrix(a, b):
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]); ab = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (aa[:, None] + ab[None, :] - inter + 1e-9)


def match_tp(pred_boxes, pred_cls, gt_boxes, gt_cls, iouv):
    """Ultralytics-style TP matrix (n_pred x n_iou) - class must agree."""
    tp = np.zeros((len(pred_boxes), len(iouv)), bool)
    if len(pred_boxes) == 0 or len(gt_boxes) == 0:
        return tp
    iou = iou_matrix(gt_boxes, pred_boxes) * (gt_cls[:, None] == pred_cls[None, :])
    for i, t in enumerate(iouv):
        x = np.nonzero(iou >= t)
        if x[0].size:
            m = np.concatenate((np.stack(x, 1), iou[x[0], x[1]][:, None]), 1)
            m = m[m[:, 2].argsort()[::-1]]
            m = m[np.unique(m[:, 1], return_index=True)[1]]
            m = m[np.unique(m[:, 0], return_index=True)[1]]
            tp[m[:, 1].astype(int), i] = True
    return tp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--map", default="", help="model=dataset class pairs, comma separated")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.001)
    ap.add_argument("--out", default="eval.json")
    args = ap.parse_args()

    from ultralytics import YOLO
    from ultralytics.utils.metrics import ap_per_class

    d = yaml.safe_load(Path(args.data).read_text())
    root = Path(d.get("path", Path(args.data).parent))
    names = d["names"] if isinstance(d["names"], list) else [d["names"][k] for k in sorted(d["names"])]
    img_dir = root / d[args.split]
    lbl_dir = Path(str(img_dir).replace("/images", "/labels"))
    model = YOLO(args.model, task="detect")
    mnames = model.names
    cmap = {}
    if args.map:
        for pair in args.map.split(","):
            k, v = pair.split("=")
            cmap[k.strip()] = v.strip()
    else:
        cmap = {n: n for n in mnames.values() if n in names}
    mid_to_ds = {i: names.index(cmap[n]) for i, n in mnames.items() if cmap.get(n) in names}

    iouv = np.linspace(0.5, 0.95, 10)
    stats, times = [], []
    nc = len(names)
    conf_mat = np.zeros((nc + 1, nc + 1), int)          # rows = predicted, cols = true; last = background
    imgs = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    model.predict(str(imgs[0]), imgsz=args.imgsz, conf=args.conf, verbose=False)   # warm-up
    for p in imgs:
        t0 = time.perf_counter()
        r = model.predict(str(p), imgsz=args.imgsz, conf=args.conf, verbose=False, max_det=300)[0]
        times.append(time.perf_counter() - t0)
        h, w = r.orig_shape
        gt = read_labels(lbl_dir / (p.stem + ".txt"), w, h)
        b = r.boxes
        keep = [i for i, c in enumerate(b.cls.cpu().numpy().astype(int)) if c in mid_to_ds]
        pb = b.xyxy.cpu().numpy()[keep] if keep else np.zeros((0, 4))
        pc = np.array([mid_to_ds[c] for c in b.cls.cpu().numpy().astype(int)[keep]], int)
        pconf = b.conf.cpu().numpy()[keep] if keep else np.zeros(0)
        tp = match_tp(pb, pc, gt[:, 1:], gt[:, 0].astype(int), iouv)
        stats.append((tp, pconf, pc, gt[:, 0].astype(int)))
        # confusion matrix at conf 0.25, IoU 0.45 (class-agnostic matching)
        sel = pconf >= 0.25
        pbs, pcs = pb[sel], pc[sel]
        iou = iou_matrix(gt[:, 1:], pbs)
        used_p, used_g = set(), set()
        if iou.size:
            pairs = sorted(((iou[g, q], g, q) for g in range(len(gt)) for q in range(len(pbs))
                            if iou[g, q] >= 0.45), reverse=True)
            for _, g, q in pairs:
                if g in used_g or q in used_p:
                    continue
                used_g.add(g); used_p.add(q)
                conf_mat[pcs[q], int(gt[g, 0])] += 1
        for g in range(len(gt)):
            if g not in used_g:
                conf_mat[nc, int(gt[g, 0])] += 1
        for q in range(len(pbs)):
            if q not in used_p:
                conf_mat[pcs[q], nc] += 1

    tp = np.concatenate([s[0] for s in stats]); conf = np.concatenate([s[1] for s in stats])
    pcls = np.concatenate([s[2] for s in stats]); tcls = np.concatenate([s[3] for s in stats])
    res = ap_per_class(tp, conf, pcls, tcls, names=dict(enumerate(names)))
    p, r, ap50 = res[2], res[3], res[5][:, 0]
    ap = res[5].mean(1)
    ucls = res[6]
    per = {}
    for j, c in enumerate(ucls):
        per[names[int(c)]] = {"instances": int((tcls == c).sum()), "P": round(float(p[j]), 3),
                              "R": round(float(r[j]), 3), "mAP50": round(float(ap50[j]), 3),
                              "mAP50-95": round(float(ap[j]), 3)}
    covered = sorted({names[v] for v in mid_to_ds.values()})
    cov_idx = [j for j, c in enumerate(ucls) if names[int(c)] in covered]
    out = {
        "model": str(args.model), "data": str(args.data), "split": args.split,
        "images": len(imgs), "instances": int(len(tcls)),
        "model_classes": list(mnames.values()), "class_map": cmap,
        "classes_covered": covered,
        "overall_all_classes": {"P": round(float(p.mean()), 3), "R": round(float(r.mean()), 3),
                                "mAP50": round(float(ap50.mean()), 3),
                                "mAP50-95": round(float(ap.mean()), 3)},
        "overall_covered_classes": {"P": round(float(p[cov_idx].mean()), 3),
                                    "R": round(float(r[cov_idx].mean()), 3),
                                    "mAP50": round(float(ap50[cov_idx].mean()), 3),
                                    "mAP50-95": round(float(ap[cov_idx].mean()), 3)} if cov_idx else None,
        "per_class": per,
        "confusion_matrix": {"labels": names + ["background"], "rows_predicted_cols_true":
                             conf_mat.tolist(), "conf": 0.25, "iou": 0.45},
        "speed_ms_per_image_this_machine": round(1000 * float(np.mean(times)), 1),
        "imgsz": args.imgsz,
    }
    Path(args.out).write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("model", "images", "instances", "overall_all_classes",
                                          "overall_covered_classes", "speed_ms_per_image_this_machine")}, indent=1))
    for k, v in per.items():
        print(f"  {k:10s} n={v['instances']:4d}  P={v['P']:.3f} R={v['R']:.3f} "
              f"mAP50={v['mAP50']:.3f} mAP50-95={v['mAP50-95']:.3f}")


if __name__ == "__main__":
    main()
