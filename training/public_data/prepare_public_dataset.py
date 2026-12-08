"""
prepare_public_dataset.py - turn the public GitHub dataset into a YOLO dataset with
our standard class names, tiled at NATIVE resolution.

Source (CC BY 4.0): https://github.com/wangshnegqi/pcb-component-detection-dataset-yolo
    git clone --depth 1 https://github.com/wangshnegqi/pcb-component-detection-dataset-yolo

Why tiles: the photos are up to ~4000 px wide and SMD parts are only ~12-100 px
across. Shrinking a whole board to 640 px makes them a few pixels wide. On the
PCB X canvas (10 px/mm) a 1206 resistor is ~32 x 16 px, so we tile the photos
into 640 px pieces WITHOUT resizing, keeping parts at a similar pixel size.

Split: the source's own 'val' images -> val; a fixed 10 % of the source 'train'
images (chosen by file-name hash, i.e. by board photo, never by tile) -> test;
the rest -> train. Tiles of one photo never end up in two splits.

Usage:
    python prepare_public_dataset.py --src <clone>/dataset --out datasets/public_std
"""
import argparse
import hashlib
import shutil
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import yaml

# ---- class standardisation (source name -> standard name; None = dropped)
STD_CLASSES = ["resistor", "capacitor", "diode", "led", "ic", "connector", "switch", "crystal"]
SOURCE_MAP = {
    "Resistor": "resistor", "Capacitor": "capacitor", "Diode": "diode", "LED": "led",
    "IC": "ic", "Connector": "connector", "Header": "connector",
    "Switch/Button": "switch", "Crystal": "crystal", "Debug/TP": None,
}
TILE, OVERLAP, MIN_KEEP = 640, 0.25, 0.5


def tiles_for(w, h, overlap=OVERLAP):
    if w <= TILE * 1.25 and h <= TILE * 1.25:
        return [(0, 0, w, h)]
    step = int(TILE * (1 - overlap))
    xs = list(range(0, max(w - TILE, 0) + 1, step)) or [0]
    ys = list(range(0, max(h - TILE, 0) + 1, step)) or [0]
    if xs[-1] + TILE < w:
        xs.append(w - TILE)
    if ys[-1] + TILE < h:
        ys.append(h - TILE)
    return [(x, y, min(TILE, w), min(TILE, h)) for y in ys for x in xs]


def read_labels(path, names, w, h):
    out = []
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        p = line.split()
        if len(p) != 5:
            continue
        std = SOURCE_MAP.get(names[int(p[0])])
        if std is None:
            continue
        cx, cy, bw, bh = (float(v) for v in p[1:])
        out.append((STD_CLASSES.index(std), (cx - bw / 2) * w, (cy - bh / 2) * h,
                    (cx + bw / 2) * w, (cy + bh / 2) * h))
    return out


def split_of(src_split, stem):
    if src_split == "val":
        return "val"
    return "test" if int(hashlib.md5(stem.encode()).hexdigest(), 16) % 10 == 0 else "train"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--overlap", type=float, default=OVERLAP,
                    help="tile overlap (0.25 default; 0 = fewer tiles, faster CPU training)")
    a = ap.parse_args()
    names = yaml.safe_load((a.src / "data.yaml").read_text())["names"]
    if a.out.exists():
        shutil.rmtree(a.out)
    stats = {s: Counter() for s in ("train", "val", "test")}
    n_img = Counter()
    n_tiles = Counter()
    for src_split in ("train", "val"):
        for img_path in sorted((a.src / "images" / src_split).iterdir()):
            img = cv2.imread(str(img_path))
            if img is None:
                continue
            h, w = img.shape[:2]
            split = split_of(src_split, img_path.stem)
            n_img[split] += 1
            boxes = read_labels(a.src / "labels" / src_split / (img_path.stem + ".txt"), names, w, h)
            for k, (x0, y0, tw, th) in enumerate(tiles_for(w, h, a.overlap)):
                lines = []
                for c, x1, y1, x2, y2 in boxes:
                    ix1, iy1 = max(x1, x0), max(y1, y0)
                    ix2, iy2 = min(x2, x0 + tw), min(y2, y0 + th)
                    if ix2 <= ix1 or iy2 <= iy1:
                        continue
                    if (ix2 - ix1) * (iy2 - iy1) < MIN_KEEP * (x2 - x1) * (y2 - y1):
                        continue
                    lines.append(f"{c} {((ix1+ix2)/2-x0)/tw:.6f} {((iy1+iy2)/2-y0)/th:.6f} "
                                 f"{(ix2-ix1)/tw:.6f} {(iy2-iy1)/th:.6f}")
                    stats[split][STD_CLASSES[c]] += 1
                if not lines and k % 4:                           # keep only some empty tiles
                    continue
                name = f"{img_path.stem}_t{k:02d}"
                (a.out / "images" / split).mkdir(parents=True, exist_ok=True)
                (a.out / "labels" / split).mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(a.out / "images" / split / f"{name}.jpg"),
                            img[y0:y0 + th, x0:x0 + tw], [cv2.IMWRITE_JPEG_QUALITY, 92])
                (a.out / "labels" / split / f"{name}.txt").write_text("\n".join(lines))
                n_tiles[split] += 1
    (a.out / "data.yaml").write_text(yaml.safe_dump({
        "path": str(a.out.resolve()), "train": "images/train", "val": "images/val",
        "test": "images/test", "names": {i: n for i, n in enumerate(STD_CLASSES)}}, sort_keys=False))
    report = ["split  photos  tiles  boxes-per-class"]
    for s in ("train", "val", "test"):
        report.append(f"{s:5s}  {n_img[s]:6d}  {n_tiles[s]:5d}  {dict(stats[s])}")
    (a.out / "dataset_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
