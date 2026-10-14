"""G-206/00003 videos checked against their composite: one rigid hoop, round the right post.

``g206_hoop.py`` writes ``design/composite.json`` (the hoop's rest box and width, its centre in
every frame, the frame it lands) and ``design/composite.mp4``. The check, on a video in
``draws/``, takes the hoop's red pixels (hue and saturation; the red things that stand still in
the first photograph are left out; only the wall and bench between the side racks is looked at)
and, in every sampled frame, requires:

* exactly one hoop when the composite has one in the picture, none before it enters;
* its centre within ``CENTRE_PX`` of the composite's (measured the same way on the composite
  itself; a hoop cut by the top edge is judged by its lower edge only), and its width within
  ``WIDTH_SHARE`` of the composite's, so a hoop that shrinks or grows on its way fails;
* at the end, the post's foot inside the hoop's ellipse and the hoop centred on the post;
* the five birdhouses (their boxes, the hoop's own pixels left out) matching the composite in
  every sampled frame (correlation of the smoothed grey picture);
* the first and the last frame close to the first and the last photograph.

``hoop_kept`` is the verdict. ``--calibrate`` makes the composite and three deliberately wrong
videos (the hoop 25 percent larger at the top and shrinking to rest, the hoop round another
birdhouse, two hoops) and checks that the first passes and the others fail.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g206_check.py draw1.mp4
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g206_check.py --calibrate
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

ITEM = "G-206/00003"
EVERY = 2  # frames between sampled frames
CORRIDOR = (300, 1100)  # x range looked at (the five birdhouses stand between 340 and 940)
CENTRE_PX = 14.0
WIDTH_SHARE = 0.06
HOUSE_CORR = 0.90  # least correlation of a birdhouse box with the composite's
ENDS_DIFF = 10.0  # most mean grey difference of the first / last frame from the photographs
MIN_AREA = 60  # px of red that make a hoop (or part of one at the top edge)


def red_mask(image: np.ndarray) -> np.ndarray:
    """Pixels coloured like the hoop's red plastic (hue, saturation, value)."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return (((hue <= 7) | (hue >= 168)) & (sat > 110) & (val > 90)).astype(np.uint8)


def hoops(frame: np.ndarray, static: np.ndarray) -> list[dict]:
    """The hoops in a frame: ``{"box": [x0, y0, x1, y1], "area": n}`` (one per cluster of red)."""
    mask = red_mask(frame) * (1 - static)
    mask[:, : CORRIDOR[0]] = 0
    mask[:, CORRIDOR[1] :] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    merged = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    count, labels = cv2.connectedComponents(merged, connectivity=8)
    found = []
    for k in range(1, count):
        ys, xs = np.nonzero((labels == k) & (mask > 0))
        if len(xs) >= MIN_AREA:
            found.append({"box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                          "area": int(len(xs))})  # fmt: skip
    return found


def smooth_grey(frame: np.ndarray) -> np.ndarray:
    """A smoothed grey float copy (grain gone)."""
    return cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)


def correlation(a: np.ndarray, b: np.ndarray, keep: np.ndarray) -> float:
    """Normalised correlation of two grey boxes over the pixels in ``keep``."""
    x, y = a[keep], b[keep]
    x, y = x - x.mean(), y - y.mean()
    return float((x * y).sum() / max(np.sqrt((x * x).sum() * (y * y).sum()), 1e-6))


def check(video: Path, out: Path | None = None) -> dict:
    """Judge ``video`` against the composite; write ``<video>.check.json`` (or ``out``)."""
    folder = restage.item_dir(ITEM)
    report = json.loads((folder / "design" / "composite.json").read_text())
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    mine = restage.read_frames(video)
    first = cv2.imread(str(restage.RUN.parent / "eval500-r12" / ITEM / "design/natural_first.png"))
    last = cv2.imread(str(restage.RUN.parent / "eval500-r12" / ITEM / "design/natural_last.png"))
    static = cv2.dilate(red_mask(first), np.ones((9, 9), np.uint8))
    count = min(len(mine), len(theirs))
    post_x, post_y = report["post_x"][0], 543.0
    rest = report["hoop"]["rest_centre"]
    sampled = sorted({*range(0, count, EVERY), count - 1})
    failures: list[dict] = []
    margins = {"centre_px_max": 0.0, "width_share_max": 0.0, "house_corr_min": 1.0}
    judged_width = 0
    boxes = report["houses"]
    for k in sampled:
        mine_hoops, comp_hoops = hoops(mine[k], static), hoops(theirs[k], static)
        wanted = len(comp_hoops)
        if len(mine_hoops) != wanted:
            failures.append(
                {"frame": k, "what": "hoops", "found": len(mine_hoops), "wanted": wanted}
            )
            continue
        keep_off = np.zeros(mine[k].shape[:2], np.uint8)
        for item in mine_hoops + comp_hoops:
            x0, y0, x1, y1 = item["box"]
            keep_off[max(y0 - 16, 0) : y1 + 17, max(x0 - 16, 0) : x1 + 17] = 1
        if wanted:
            a, b = mine_hoops[0]["box"], comp_hoops[0]["box"]
            cx_a, cx_b = (a[0] + a[2]) / 2, (b[0] + b[2]) / 2
            clipped = b[1] <= 1  # cut by the top edge: only the lower edge is judged
            centre_err = max(abs(cx_a - cx_b), abs(a[3] - b[3]) if clipped
                             else abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2))  # fmt: skip
            margins["centre_px_max"] = max(margins["centre_px_max"], centre_err)
            if centre_err > CENTRE_PX:
                failures.append({"frame": k, "what": "centre", "px": round(centre_err, 1),
                                 "found": a, "wanted": b})  # fmt: skip
            if not clipped:
                judged_width += 1
                share = abs((a[2] - a[0]) - (b[2] - b[0])) / (b[2] - b[0] + 1)
                margins["width_share_max"] = max(margins["width_share_max"], share)
                if share > WIDTH_SHARE:
                    failures.append(
                        {
                            "frame": k,
                            "what": "width",
                            "share": round(share, 3),
                            "found": a[2] - a[0] + 1,
                            "wanted": b[2] - b[0] + 1,
                        }
                    )
        grey_a, grey_b = smooth_grey(mine[k]), smooth_grey(theirs[k])
        for index, (x0, y0, x1, y1) in enumerate(boxes):
            keep = keep_off[y0:y1, x0:x1] == 0
            r = correlation(grey_a[y0:y1, x0:x1], grey_b[y0:y1, x0:x1], keep)
            margins["house_corr_min"] = min(margins["house_corr_min"], r)
            if r < HOUSE_CORR:
                failures.append(
                    {"frame": k, "what": "birdhouse", "house": index, "corr": round(r, 3)}
                )
    # the end: the hoop is round the right post
    final = hoops(mine[count - 1], static)
    ends = {}
    if len(final) == 1:
        x0, y0, x1, y1 = final[0]["box"]
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        inside = ((post_x - cx) / rx) ** 2 + ((post_y - cy) / ry) ** 2 < 0.5
        ends["round_post"] = bool(inside and abs(cx - post_x) <= CENTRE_PX
                                  and abs(cy - rest[1]) <= CENTRE_PX)  # fmt: skip
        ends["final_centre"] = [round(cx, 1), round(cy, 1)]
    else:
        ends["round_post"] = False
    if not ends["round_post"]:
        failures.append({"frame": count - 1, "what": "ends round the post", **ends})
    first_diff = float(np.abs(smooth_grey(mine[0]) - smooth_grey(first)).mean())
    last_diff = float(np.abs(smooth_grey(mine[count - 1]) - smooth_grey(last)).mean())
    if first_diff > ENDS_DIFF:
        failures.append({"frame": 0, "what": "first frame", "diff": round(first_diff, 2)})
    if last_diff > ENDS_DIFF:
        failures.append({"frame": count - 1, "what": "last frame", "diff": round(last_diff, 2)})
    result = {
        "item": ITEM, "video": video.name, "frames": count, "frames_wanted": len(theirs),
        "sampled": len(sampled), "widths_judged": judged_width, "failures": len(failures),
        "margins": {k: round(v, 3) for k, v in margins.items()},
        "limits": {"centre_px": CENTRE_PX, "width_share": WIDTH_SHARE, "house_corr": HOUSE_CORR,
                   "ends_diff": ENDS_DIFF},
        "ends": {**ends, "first_diff": round(first_diff, 2), "last_diff": round(last_diff, 2)},
        "failed": failures[:30],
    }  # fmt: skip
    result["hoop_kept"] = bool(not failures and count >= len(theirs) - 2)
    path = out or video.with_suffix(".check.json")
    path.write_text(json.dumps(result, indent=1))
    return result


def calibrate() -> None:
    """The composite passes; three deliberately wrong videos fail."""
    sys.path.insert(0, str(Path(__file__).parent))
    import g206_hoop

    folder = restage.item_dir(ITEM) / "draws"
    folder.mkdir(parents=True, exist_ok=True)
    cases = {
        "composite": None,
        "wrong_big_then_shrinking": {"top_scale": 1.25},
        "wrong_other_birdhouse": {"dx": -123.0},
        "wrong_two_hoops": {"second": True},
    }
    for name, plan in cases.items():
        if plan is None:
            video = restage.item_dir(ITEM) / "design" / "composite.mp4"
        else:
            frames, _ = g206_hoop.render(plan)
            video = folder / f"{name}.mp4"
            prepare.write_video(frames, video, restage.FPS)
        result = check(video, folder / f"{name}.check.json")
        print(name, "hoop_kept", result["hoop_kept"], "failures", result["failures"],
              "margins", result["margins"])  # fmt: skip
        for failure in result["failed"][:3]:
            print("    ", failure)


if __name__ == "__main__":
    if sys.argv[1:] == ["--calibrate"]:
        calibrate()
    else:
        drawings = restage.item_dir(ITEM) / "draws"
        for argument in sys.argv[1:]:
            path = Path(argument) if "/" in argument else drawings / argument
            r = check(path)
            print(path.name, "frames", r["frames"], "/", r["frames_wanted"], "failures",
                  r["failures"], "margins", r["margins"], "ends", r["ends"],
                  "hoop_kept", r["hoop_kept"])  # fmt: skip
            for failure in r["failed"][:6]:
                print("    ", failure)
