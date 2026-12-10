# Test Software – inspect PCB images from files

Same profile, NCNN model, golden reference, tolerances and inspection code as the Main Software. They are imported from `../main_software` at start-up. Only the image source differs: files instead of the chamber cameras. No camera, LED or GPIO is needed; it runs on Windows, Linux, macOS or the Pi.

```bash
pip install -r requirements_pc.txt                    # or the repository's requirements.txt
python test_program.py --windowed                     # choose 1 or 2 images with "Select image(s)..."
python test_program.py --cli FRONT.png BACK.png --corners corners.json   # console
python test_program.py --profile pcb_x_v4             # another profile (default: newest of pcb_x_v5, pcb_x_v4)
```

| Option | Meaning |
|---|---|
| `--images A B` | pre-select files in the window |
| `--cli A [B]` | no window; prints the verdict, parts and record folder |
| `--corners FILE` | hand-marked board corners `{"file name": [[x, y] x 4]}`, needed for photos where the outline is not found (patterned backgrounds); the window has a *Corners...* dialog |
| `--lens upper/lower` | apply that chamber camera's lens calibration |
| `--production-rule` | a side without an image is REVIEW (as in the chamber). Default: with ONE image the verdict covers only that side |

Differences from the Main Software:
* **no capture quality gate**: blurred or dark files are only warned about;
* the optional single-side verdict.

Records go to `../main_software/logs/test_program/<date>/<board_id>/`.

Files: `test_program.py` (entry), `test_interface.py` (window = Main Software window + file controls), `run_test_program.sh` / `.bat`.
