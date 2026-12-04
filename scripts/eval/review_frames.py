"""Frame sheets for blind reviewers: evenly spaced frames over a whole clip or a window.

Both endpoints are always included. Each tile is labelled with its frame index and time.
Tiles keep the video's own resolution unless ``--scale`` is given; ``--crop x,y,w,h``
(in video pixels) zooms into a region, e.g. a thin mark or a small object.

Examples (run with VBVR-EvalKit-natural's ``.venv-legacy/bin/python``):

    review_frames.py <packet_dir> --out /tmp/x/all.jpg                 # 24 frames, whole clip
    review_frames.py <packet_dir> --start 150 --end 180 --n 31 --out w.jpg  # every frame
    review_frames.py <packet_dir> --video ref --crop 100,40,120,90 --out ref-crop.jpg
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("packet", type=Path, help="packet folder")
    p.add_argument("--video", choices=["gen", "ref"], default="gen")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=-1, help="last frame index (default: last)")
    p.add_argument("--n", type=int, default=24, help="frames to show (endpoints included)")
    p.add_argument("--crop", help="x,y,w,h in video pixels")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    path = args.packet / ("video.mp4" if args.video == "gen" else "reference.mp4")
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise SystemExit(f"no frames decoded from {path}")
    last = len(frames) - 1
    end = last if args.end < 0 else min(args.end, last)
    start = max(0, min(args.start, end))
    n = max(2, min(args.n, end - start + 1))
    idx = sorted({round(start + k * (end - start) / (n - 1)) for k in range(n)})
    tiles = []
    for i in idx:
        img = frames[i]
        if args.crop:
            x, y, w, h = (int(v) for v in args.crop.split(","))
            img = img[y : y + h, x : x + w]
        if args.scale != 1.0:
            img = cv2.resize(
                img, None, fx=args.scale, fy=args.scale, interpolation=cv2.INTER_LANCZOS4
            )
        tiles.append((i, Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))))
    tw, th = tiles[0][1].size
    head = 18
    cols = min(args.cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 4), rows * (th + head + 4)), (30, 30, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 12)
    except OSError:
        font = ImageFont.load_default()
    for k, (i, img) in enumerate(tiles):
        r, c = divmod(k, cols)
        x0, y0 = c * (tw + 4), r * (th + head + 4)
        sheet.paste(img, (x0, y0 + head))
        tag = f"{'g' if args.video == 'gen' else 'r'}{i}  t={i / fps:.2f}s"
        draw.text((x0 + 2, y0 + 2), tag, fill=(255, 255, 0), font=font)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out, quality=92)
    print(f"{args.out}  frames {idx[0]}..{idx[-1]} of 0..{last} ({len(idx)} shown)")


if __name__ == "__main__":
    main()
