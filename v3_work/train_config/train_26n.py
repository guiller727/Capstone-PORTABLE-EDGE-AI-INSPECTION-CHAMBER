from ultralytics import YOLO
m = YOLO("yolo26n.pt")
m.train(data="/home/claude/v3/datasets/public_std/data.yaml", imgsz=640, epochs=12, batch=8,
        workers=1, device="cpu", project="/home/claude/v3/runs", name="pcbgen_yolo26n",
        exist_ok=True, seed=0, deterministic=True, patience=100, freeze=10, plots=True,
        mosaic=1.0, close_mosaic=3, fliplr=0.5, flipud=0.5, hsv_v=0.3, cache=False, amp=False)
