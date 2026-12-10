#!/usr/bin/env python3
"""
build_v5_dataset.py - V5 training set (V4 builder + jumper class + rare-part focus crops): PCB X annotations (primary) + mapped
public SMD data (secondary), split WITHOUT leakage.

Images are the 10 px/mm board canvases - exactly what the inspection program
feeds the detector - so component pixel sizes in training match inference.

Leakage rules
  * real captures are split by capture_id (one physical capture session never
    appears in two splits): --test-captures / --val-captures
  * with only ONE capture per side (the current situation) a 2-fold SPATIAL
    hold-out is available: --fold A trains on the left part of each canvas and
    tests on the right part (fold B the opposite). The test region is masked
    out of every training image, and test components are never augmented.
    This is optimistic (same photo, same lighting, same physical board) and is
    reported as such.
  * public data keeps its own train/val split (prepare_public_dataset.py).

Augmentation (offline, realistic only): small rotation (<=3 deg), scale
(+-8 %), corner jitter (+-0.8 mm, like the alignment error), 180 deg turn,
brightness/contrast/gamma/white balance, mild blur, sensor noise, JPEG.
No mirroring (it would mirror the silkscreen text, which never happens).

  python build_v5_dataset.py --fold A --out ../datasets/pcbx_v5/foldA
  python build_v5_dataset.py --fold all --out ../datasets/pcbx_v5/all
"""
import argparse
import json
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
CLASSES = ["resistor", "smd_capacitor", "diode", "ic8", "electrolytic_cap", "film_capacitor",
           "ceramic_capacitor", "varistor", "fuse", "inductor", "transformer", "connector", "jumper"]
# class balancing: parts with one instance per board (or hard/small ones) get extra crops that
# always contain them, so every crop batch sees them (not more copies of the easy parts)
FOCUS = {"film_capacitor", "ceramic_capacitor", "varistor", "fuse", "transformer", "inductor",
         "connector", "jumper", "ic8", "smd_capacitor"}
# public standardized classes -> V4 classes (None = tile dropped, the class would be unlabeled)
PUBLIC_MAP = {"resistor": "resistor", "capacitor": "smd_capacitor", "diode": "diode", "ic": "ic8",
              "connector": "connector", "led": None, "switch": None, "crystal": None}
# x (canvas px) dividing each side in two halves without cutting a component
SPLIT_X = {"top": 690, "bottom": 600}
CROP_W, CROP_H = 640, 500


def region_of(box, side):
    return "L" if (box["x1"] + box["x2"]) / 2 < SPLIT_X[side] else "R"


def augment(img, boxes, rng):
    """Return augmented image + boxes [(cls, x1, y1, x2, y2)]."""
    h, w = img.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    ang = rng.uniform(-3, 3)
    s = rng.uniform(0.92, 1.08)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, s)
    dst = cv2.transform(src[None], M)[0] + np.float32([[rng.uniform(-8, 8), rng.uniform(-8, 8)] for _ in range(4)])
    if rng.random() < 0.25:                                   # board turned 180 deg
        dst = dst[[2, 3, 0, 1]]
    H = cv2.getPerspectiveTransform(src, np.float32(dst))
    out = cv2.warpPerspective(img, H, (w, h), borderMode=cv2.BORDER_CONSTANT, borderValue=(20, 20, 20))
    nb = []
    for c, x1, y1, x2, y2 in boxes:
        p = cv2.perspectiveTransform(np.float32([[[x1, y1], [x2, y1], [x2, y2], [x1, y2]]]), H)[0]
        nb.append((c, p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max()))
    # photometric
    f = out.astype(np.float32) / 255.0
    f = np.clip((f - 0.5) * rng.uniform(0.8, 1.2) + 0.5, 0, 1) * rng.uniform(0.75, 1.25)
    f = np.clip(f, 0, 1) ** rng.uniform(0.85, 1.15)
    f *= np.float32([rng.uniform(0.93, 1.07) for _ in range(3)])
    out = np.clip(f * 255, 0, 255).astype(np.uint8)
    sig = rng.choice([0, 0, 0.6, 1.0])
    if sig:
        out = cv2.GaussianBlur(out, (0, 0), sig)
    n = rng.uniform(0, 4)
    if n > 0.5:
        out = np.clip(out + np.random.default_rng(rng.randrange(1 << 30)).normal(0, n, out.shape), 0, 255).astype(np.uint8)
    q = rng.randint(70, 95)
    out = cv2.imdecode(cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, q])[1], cv2.IMREAD_COLOR)
    return out, nb


def write_crops(img, boxes, stem, out_img, out_lbl, n_crops, rng, keep_frac=0.6, focus=None):
    h, w = img.shape[:2]
    written = 0
    for k in range(n_crops):
        if focus is not None:                      # window that contains the focus box
            fx1, fy1, fx2, fy2 = focus
            lo, hi = int(max(0, fx2 - CROP_W)), int(min(fx1, w - CROP_W))
            x0 = rng.randint(lo, max(lo, hi))
        else:
            x0 = rng.randint(0, max(0, w - CROP_W))
        y0 = rng.randint(0, max(0, h - CROP_H))
        crop = img[y0:y0 + CROP_H, x0:x0 + CROP_W]
        lines = []
        for c, x1, y1, x2, y2 in boxes:
            a = max(1e-6, (x2 - x1) * (y2 - y1))
            cx1, cy1 = max(x1, x0), max(y1, y0)
            cx2, cy2 = min(x2, x0 + CROP_W), min(y2, y0 + CROP_H)
            if cx2 <= cx1 or cy2 <= cy1 or (cx2 - cx1) * (cy2 - cy1) / a < keep_frac:
                continue
            lines.append(f"{c} {((cx1 + cx2) / 2 - x0) / CROP_W:.6f} {((cy1 + cy2) / 2 - y0) / CROP_H:.6f} "
                         f"{(cx2 - cx1) / CROP_W:.6f} {(cy2 - cy1) / CROP_H:.6f}")
        name = f"{stem}_c{k:03d}"
        cv2.imwrite(str(out_img / f"{name}.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (out_lbl / f"{name}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
        written += 1
    return written


def add_public(public_dir, out, split, limit, rng, stats):
    src = Path(public_dir)
    if limit <= 0 or not (src / "data.yaml").exists():
        print(f"public data skipped ({src} not found or limit 0)")
        return 0
    import yaml
    d = yaml.safe_load((src / "data.yaml").read_text())
    pnames = d["names"] if isinstance(d["names"], list) else [d["names"][k] for k in sorted(d["names"])]
    imgs = sorted((src / "images" / split).glob("*.jpg"))
    rng.shuffle(imgs)
    n = 0
    for p in imgs:
        if n >= limit:
            break
        lbl = src / "labels" / split / (p.stem + ".txt")
        rows = [r.split() for r in (lbl.read_text().split("\n") if lbl.exists() else []) if r.strip()]
        mapped, drop = [], False
        for r in rows:
            v4 = PUBLIC_MAP[pnames[int(r[0])]]
            if v4 is None:
                drop = True
                break
            mapped.append(f"{CLASSES.index(v4)} {' '.join(r[1:])}")
        if drop or not mapped:
            continue
        shutil.copy(p, out / "images" / split / f"pub_{p.name}")
        (out / "labels" / split / f"pub_{p.stem}.txt").write_text("\n".join(mapped) + "\n")
        for m in mapped:
            stats[split][CLASSES[int(m.split()[0])]] = stats[split].get(CLASSES[int(m.split()[0])], 0) + 1
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotations", default=str(HERE / "annotations" / "pcbx_annotations.json"))
    ap.add_argument("--public", default=str(HERE.parent / "datasets" / "public_std"),
                    help="public dataset from public_data/prepare_public_dataset.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fold", choices=["A", "B", "all"], default="all",
                    help="A: train left halves/test right; B: opposite; all: train on everything")
    ap.add_argument("--test-captures", nargs="*", default=[], help="capture_ids reserved for test")
    ap.add_argument("--val-captures", nargs="*", default=[], help="capture_ids reserved for val")
    ap.add_argument("--crops-per-image", type=int, default=90)
    ap.add_argument("--public-train", type=int, default=450)
    ap.add_argument("--public-val", type=int, default=80)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists - choose a new folder (nothing is overwritten)")
    for s in ("train", "val", "test"):
        (out / "images" / s).mkdir(parents=True)
        (out / "labels" / s).mkdir(parents=True)
    ann = json.loads(Path(a.annotations).read_text())
    base = Path(a.annotations).parent
    stats = {"train": {}, "val": {}, "test": {}}
    report = {"fold": a.fold, "seed": a.seed, "images": []}
    for im in ann["images"]:
        side = im["side"]
        img = cv2.imread(str(base / im["file"]))
        cid = im["capture_id"]
        split = "test" if cid in a.test_captures else "val" if cid in a.val_captures else "train"
        train_reg = {"A": "L", "B": "R"}.get(a.fold)
        boxes = [b for b in im["boxes"] if split != "train" or train_reg is None or region_of(b, side) == train_reg]
        held = [b for b in im["boxes"] if b not in boxes]
        if split == "train" and train_reg is not None:     # mask the held-out half
            x = SPLIT_X[side]
            if train_reg == "L":
                img[:, x:] = 114
            else:
                img[:, :x] = 114
        yb = [(CLASSES.index(b["class"]), b["x1"], b["y1"], b["x2"], b["y2"]) for b in boxes]
        stem = Path(im["file"]).stem
        n = 0
        if split == "train":
            for k in range(a.crops_per_image // 6):
                aimg, ab = augment(img, yb, rng)
                n += write_crops(aimg, ab, f"{stem}_a{k:02d}", out / "images/train", out / "labels/train", 6, rng)
                # focus crops: one per focus-class part every 3rd augmentation round
                if k % 3 == 0:
                    for j, (c, x1, y1, x2, y2) in enumerate(ab):
                        if CLASSES[c] in FOCUS and x2 - x1 < CROP_W:
                            n += write_crops(aimg, ab, f"{stem}_a{k:02d}_f{j:02d}", out / "images/train",
                                             out / "labels/train", 1, rng, focus=(x1, y1, x2, y2))
        else:   # held-out real capture: no augmentation, whole canvas
            cv2.imwrite(str(out / "images" / split / f"{stem}.png"), img)
            (out / "labels" / split / f"{stem}.txt").write_text("\n".join(
                f"{c} {(x1 + x2) / 2 / img.shape[1]:.6f} {(y1 + y2) / 2 / img.shape[0]:.6f} "
                f"{(x2 - x1) / img.shape[1]:.6f} {(y2 - y1) / img.shape[0]:.6f}" for c, x1, y1, x2, y2 in yb) + "\n")
            n = 1
        for b in boxes:
            stats[split][b["class"]] = stats[split].get(b["class"], 0) + (a.crops_per_image if split == "train" else 1)
        report["images"].append({"file": im["file"], "capture_id": cid, "split": split, "side": side,
                                 "train_components": [b["id"] for b in boxes],
                                 "held_out_components": [b["id"] for b in held], "written": n})
    report["public_train_tiles"] = add_public(a.public, out, "train", a.public_train, rng, stats)
    report["public_val_tiles"] = add_public(a.public, out, "val", a.public_val, rng, stats)
    report["class_instances_approx"] = stats
    (out / "data.yaml").write_text(
        f"path: {out.resolve()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        f"names:\n" + "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES)))
    (out / "build_report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "images"}, indent=1))
    for r in report["images"]:
        print(r["file"], r["split"], "train parts:", len(r["train_components"]), "held out:", r["held_out_components"])


if __name__ == "__main__":
    main()
