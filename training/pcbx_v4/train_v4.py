#!/usr/bin/env python3
"""
train_v4.py - train the V4 PCB X detector (12 classes, one model for both sides).

  python train_v4.py --data <dataset>/data.yaml --name v4_foldA --epochs 25
  python train_v4.py --data <dataset>/data.yaml --name v4_all   --epochs 30

Starts from the V3 public-data checkpoint (transfer learning: backbone already
tuned on PCB tiles; the detection head is rebuilt for the 12 V4 classes).
Geometric and colour augmentation is done offline by build_v4_dataset.py, so
the online augmentation is mild and NEVER mirrors (silkscreen text would be
mirrored - not a real image).
"""
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3 = HERE.parent / "checkpoints" / "v3" / "v3_public_best.pt"   # V3 public-data model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--project", default=str(HERE.parent / "runs" / "v4"))
    ap.add_argument("--model", default=str(V3))
    ap.add_argument("--epochs", type=int, default=25)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--freeze", type=int, default=10, help="0 = train everything (GPU)")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    from ultralytics import YOLO
    m = YOLO(a.model)
    m.train(data=a.data, imgsz=a.imgsz, epochs=a.epochs, batch=a.batch, workers=1, device=a.device,
            project=a.project, name=a.name, exist_ok=False, seed=0, deterministic=True,
            freeze=a.freeze or None, patience=100, plots=True, cache=False, amp=False,
            fliplr=0.0, flipud=0.0, degrees=0.0, mosaic=0.5, close_mosaic=5, mixup=0.0,
            scale=0.1, translate=0.05, hsv_h=0.01, hsv_s=0.3, hsv_v=0.2, save_period=5)


if __name__ == "__main__":
    main()
