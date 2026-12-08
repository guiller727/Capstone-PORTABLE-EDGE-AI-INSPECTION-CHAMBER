#!/usr/bin/env python3
"""
train_v5.py - train the V5 PCB X detector (13 classes incl. jumper, one model for both sides).

  python train_v5.py --data <dataset>/data.yaml --name v5_foldA --epochs 25
  python train_v5.py --data <dataset>/data.yaml --name v5_all   --epochs 30

Starts from the V4 PCB X checkpoint (transfer learning: backbone and head already
trained on PCB X; the class layer is rebuilt for the 13 V5 classes).
Geometric and colour augmentation is done offline by build_v4_dataset.py, so
the online augmentation is mild and NEVER mirrors (silkscreen text would be
mirrored - not a real image).
"""
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
V3 = HERE.parent.parent / "v4_work" / "weights" / "v4_pcbx_yolo26n.pt"   # V5 starts from the V4 model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--project", default=str(HERE.parent.parent / "v5_work" / "runs"))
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
