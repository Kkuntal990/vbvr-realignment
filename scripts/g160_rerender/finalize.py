"""Assemble the G-160 deliverables from the fetched cluster renders.

outputs/g160-rerender-20260925/G-160/<S>/{video.mp4, render.json, first.png, last.png,
contact.jpg, ring_spec.json} for every re-rendered sample, plus before_after_last.jpg
(published last frame | re-rendered last frame | abstract final frame).

    .venv/bin/python scripts/g160_rerender/finalize.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "outputs/g160-rerender-20260925"
PUB = REPO / "outputs/natural-prompts-20260923/hf-snapshot-7de47ca/videos/G-160"
BENCH = next((REPO / "outputs/bench500/vbvr-bench/Out-of-Domain_50").glob("G-160_*"))


def last_frame(video: Path) -> Image.Image:
    """Decode the final frame of a clip."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-sseof",
            "-0.5",
            "-i",
            str(video),
            "-update",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-",
        ]
    )
    import io

    return Image.open(io.BytesIO(raw)).convert("RGB")


def main() -> None:
    info = json.loads((OUT / "cluster/patched/bundle.json").read_text())
    card = json.loads((OUT / "cluster/patched/src/cards.json").read_text())["cards"]["G-160-S1"]
    rows = []
    for s in info["targets"]:
        src = OUT / "cluster/videos/G-160-S1" / s
        dst = OUT / "G-160" / s
        dst.mkdir(parents=True, exist_ok=True)
        rep = json.loads((src / "render.json").read_text())
        assert rep["bundle_sha256"] == info["sha256"], (s, rep["bundle_sha256"])
        for name in ("video.mp4", "render.json", "first.png", "last.png", "contact.jpg"):
            shutil.copy2(src / name, dst / name)
        (dst / "ring_spec.json").write_text(json.dumps(card["answer_rings"][s], indent=1))
        tiles = [
            last_frame(PUB / s / "revised/video.mp4"),
            Image.open(dst / "last.png").convert("RGB"),
            Image.open(BENCH / s / "final_frame.png").convert("RGB"),
        ]
        rows.append((s, tiles))
    tw = 512
    sheet = Image.new("RGB", (tw * 3, (tw + 30) * len(rows)), "white")
    d = ImageDraw.Draw(sheet)
    for r, (s, tiles) in enumerate(rows):
        for c, (label, im) in enumerate(
            zip(("published (before)", "re-render (after)", "abstract final frame"), tiles)
        ):
            sheet.paste(im.resize((tw, tw), Image.LANCZOS), (c * tw, r * (tw + 30) + 30))
            d.text((c * tw + 8, r * (tw + 30) + 8), f"G-160 {s} - {label}", fill="black")
    sheet.save(OUT / "before_after_last.jpg", quality=92)
    print(OUT / "before_after_last.jpg")


if __name__ == "__main__":
    main()
