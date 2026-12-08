#!/usr/bin/env python3
"""Write an erase_ratio_location JSON file (UTF-8 without BOM) from boxes.

Usage:
    python write_boxes_json.py out.json --box x0,y0,x1,y1 [--box ...]

Coordinates are normalized 0..1 relative to frame width/height:
x = pixel_x / frame_width, y = pixel_y / frame_height.
Order in each box: top_left_x, top_left_y, bottom_right_x, bottom_right_y.
"""

import argparse
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", help="output JSON file path")
    ap.add_argument("--box", action="append", default=[],
                    help="normalized box, e.g. 0.02,0.70,0.42,0.80")
    args = ap.parse_args()

    boxes = []
    for raw in args.box:
        vals = [float(v) for v in raw.split(",")]
        if len(vals) != 4:
            sys.exit(f"bad box (need 4 numbers): {raw}")
        x0, y0, x1, y1 = vals
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            sys.exit(f"box out of [0,1] range: {raw}")
        boxes.append({
            "top_left_x": x0, "top_left_y": y0,
            "bottom_right_x": x1, "bottom_right_y": y1,
        })

    if not boxes:
        sys.exit("no --box given")

    Path(args.out).write_text(json.dumps(boxes, ensure_ascii=False), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
