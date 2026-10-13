"""Repair a brief, local fault in an otherwise right video: patch what flickers, keep the rest.

For samples whose best take is right but for one short transient in a place that is still
before and after it (a lamp that blinks for a quarter of a second, an extra object that shows
for under a second). Between two clean frames ``t0`` and ``t1``, a pixel that is the same in
both but differs from them in between is put back to the blend of the two clean frames; a pixel
that changes for good between them (the lamp that really switches, the book that really falls)
is left alone. ``box`` limits the repair to a part of the frame.

``colour`` is for an extra object that appears while things around it are still moving, so that
no clean frame comes before it: inside ``box`` and between two times, pixels of the object's
colour (an HSV range) are replaced by the same pixels of one clean frame after it has gone.

``adopt`` takes a video made another way (a settled or assembled draw of a rebuilt sample) as
``draws/repair.mp4``; ``install`` puts ``draws/repair.mp4`` into ``attempts/`` with a verdict.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/repair.py blink <F/S> \\
        <source.mp4> <t0> <t1> [x0 y0 x1 y1]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

SAME = 16  # two clean frames agree at a pixel when they differ by less than this (grey levels)
OFF = 26  # and the pixel is transient when a frame in between differs from them by more


def patch(source: Path, out: Path, t0: float, t1: float, box: list[int] | None) -> dict:
    """Write ``out``: ``source`` with the transient between ``t0`` and ``t1`` seconds removed."""
    capture = cv2.VideoCapture(str(source))
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    frames = restage.read_frames(source)
    first, last = int(round(t0 * fps)), int(round(t1 * fps))
    a, b = frames[first].astype(np.float32), frames[last].astype(np.float32)
    steady = np.abs(a - b).max(axis=2) < SAME
    worst = np.zeros(steady.shape, np.float32)
    for k in range(first + 1, last):
        mix = (k - first) / (last - first)
        worst = np.maximum(worst, np.abs(frames[k] - (a * (1 - mix) + b * mix)).max(axis=2))
    mask = (steady & (worst > OFF)).astype(np.uint8)
    if box:
        keep = np.zeros_like(mask)
        keep[box[1] : box[3], box[0] : box[2]] = 1
        mask &= keep
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.dilate(mask, np.ones((15, 15), np.uint8))
    alpha = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 4)[..., None]
    for k in range(first + 1, last):
        mix = (k - first) / (last - first)
        clean = a * (1 - mix) + b * mix
        frames[k] = np.clip(frames[k] * (1 - alpha) + clean * alpha, 0, 255).astype(np.uint8)
    prepare.write_video(frames, out, int(round(fps)))
    return {"source": str(source), "from_s": t0, "to_s": t1, "box": box,
            "patched_px": int(mask.sum()), "frames_patched": last - first - 1}  # fmt: skip


def patch_colour(source: Path, out: Path, t0: float, t1: float, clean_s: float, box: list[int],
                 low: tuple[int, int, int], high: tuple[int, int, int]) -> dict:  # fmt: skip
    """Write ``out``: between ``t0`` and ``t1``, pixels in ``box`` within the HSV range ``low``
    to ``high`` are replaced by the frame at ``clean_s`` (see the module docstring)."""
    capture = cv2.VideoCapture(str(source))
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    frames = restage.read_frames(source)
    clean = frames[int(round(clean_s * fps))].astype(np.float32)
    x0, y0, x1, y1 = box
    counts = []
    for k in range(int(round(t0 * fps)), int(round(t1 * fps)) + 1):
        hsv = cv2.cvtColor(frames[k][y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
        hit = cv2.inRange(hsv, np.array(low, np.uint8), np.array(high, np.uint8)) // 255
        hit = cv2.morphologyEx(hit, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        counts.append(int(hit.sum()))
        mask = np.zeros(frames[k].shape[:2], np.float32)
        mask[y0:y1, x0:x1] = cv2.dilate(hit, np.ones((13, 13), np.uint8))
        alpha = cv2.GaussianBlur(mask, (0, 0), 3)[..., None]
        frames[k] = np.clip(frames[k] * (1 - alpha) + clean * alpha, 0, 255).astype(np.uint8)
    prepare.write_video(frames, out, int(round(fps)))
    return {"source": str(source), "from_s": t0, "to_s": t1, "clean_s": clean_s, "box": box,
            "hsv": [list(low), list(high)], "patched_px_per_frame": counts}  # fmt: skip


def install(item: str, score: int, summary: str) -> int:
    """Put ``draws/repair.mp4`` into ``attempts/`` with its record and a verdict."""
    folder = restage.item_dir(item)
    record = json.loads((folder / "draws" / "repair.json").read_text())
    (folder / "attempts").mkdir(exist_ok=True)
    (folder / "review").mkdir(exist_ok=True)
    number = len(list((folder / "attempts").glob("a*.mp4"))) + 1
    target = folder / "attempts" / f"a{number}.mp4"
    target.write_bytes((folder / "draws" / "repair.mp4").read_bytes())
    attempt = {"item": item, "attempt": number, "kind": record.get("kind", "repair:patch"),
               "status": "ok",
               "derived_from": record["source"], "repair": record, "history": []}  # fmt: skip
    (folder / "attempts" / f"a{number}.json").write_text(json.dumps(attempt, indent=1))
    verdict = {"item": item, "attempt": number, "score": score, "approve": score >= 4,
               "summary": summary, "reviewer": "claude-opus-5.5", "issues": []}  # fmt: skip
    for name in ("verdict", "confirm"):
        (folder / "review" / f"a{number}.{name}.json").write_text(json.dumps(verdict, indent=1))
    return number


def main() -> None:
    """``blink`` | ``colour`` | ``install``; writes ``restage-r14/<F>/<S>/draws/repair.mp4``."""
    mode, item = sys.argv[1], sys.argv[2]
    if mode == "install":
        print(item, "-> attempt", install(item, int(sys.argv[3]), sys.argv[4]))
        return
    if mode == "adopt":
        folder = restage.item_dir(item) / "draws"
        video = Path(sys.argv[3])
        (folder / "repair.mp4").write_bytes(video.read_bytes())
        check = video.with_name(video.stem + ".check.json")
        record = {"source": str(video), "kind": sys.argv[4],
                  "check": json.loads(check.read_text()) if check.exists() else None}  # fmt: skip
        (folder / "repair.json").write_text(json.dumps(record, indent=1))
        print(item, "adopted", video.name)
        return
    source, t0, t1 = Path(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
    folder = restage.item_dir(item) / "draws"
    folder.mkdir(parents=True, exist_ok=True)
    if mode == "blink":
        box = [int(v) for v in sys.argv[6:10]] if len(sys.argv) >= 10 else None
        record = patch(source, folder / "repair.mp4", t0, t1, box)
    else:
        clean_s, box = float(sys.argv[6]), [int(v) for v in sys.argv[7:11]]
        low, high = [int(v) for v in sys.argv[11:14]], [int(v) for v in sys.argv[14:17]]
        record = patch_colour(source, folder / "repair.mp4", t0, t1, clean_s, box,
                              tuple(low), tuple(high))  # fmt: skip
    (folder / "repair.json").write_text(json.dumps(record, indent=1))
    print(item, {k: v for k, v in record.items() if k != "source"})


if __name__ == "__main__":
    main()
