"""G-24/00003 videos checked against their composite: every tool's place, turned as built.

``g24_tools.py`` writes ``design/composite.json`` (per frame: each tool's centre and state, the
share of every start and end place the hand or the carried tool covers) and ``design/g24_masks.npz``
(each tool's mask at its start and at its silhouette place). The check, on a video in ``draws/``:

* at every still moment (the middle of each hover, the first and the last frames) and at a frame
  every ``EVERY`` between, each tool must lie where the composite has it: at its start place until
  it moves, at its silhouette place after (its own mask there must differ from the bare place and
  match the tool's shape, so a tool that turned, tilted or slid sideways fails), and its other
  place must be bare;
* a tool that lies somewhere must also keep its own colour there (nothing was dragged over it);
* a place the hand or the carried tool covers in the composite at that frame, or that is skin-
  coloured in the video (its hand a little early or late), is not judged;
* at the still moments nothing tool-sized may appear anywhere else (a duplicate tool, a second
  hand) away from the hand's own place.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g24_check.py draw20.still.mp4
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

ITEM = "G-24/00003"
EVERY = 2  # frames between sampled frames
CHANGE = 28.0  # grey levels a pixel of a tool differs from the bare place (tone removed)
COLOUR = 40.0  # most a lying tool's mean colour may differ from the composite's (tone removed)
PRESENT, ABSENT = 0.5, 0.25  # share of a tool's mask that differs from the bare place
SHAPE = 0.45  # least overlap of the changed pixels with the tool's own mask
HAND_SHARE = 0.10  # a place this much skin-coloured has the hand over it, and is not judged
STRAY_PX = 450  # a new blob this large away from the hand is a tool (a handle is about 1,000)


def skin_of(frame: np.ndarray) -> np.ndarray:
    """Pixels coloured like skin (none of the tools, silhouettes or the mat are)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return ((hue >= 3) & (hue <= 21) & (sat >= 70) & (sat <= 190) & (val >= 70)).astype(np.uint8)


def blur(frame: np.ndarray) -> np.ndarray:
    """A slightly smoothed float copy (grain gone)."""
    return cv2.GaussianBlur(frame.astype(np.float32), (0, 0), 1.0)


def place_changed(
    draw: np.ndarray,
    bare: np.ndarray,
    comp: np.ndarray,
    mask: np.ndarray,
    others: np.ndarray,
    where: tuple[int, int, int, int],
) -> tuple[float, float, float]:
    """Where a tool's own place differs from the bare place, in the draw's own tone.

    ``draw``, ``bare`` and ``comp`` (the composite's own frame) are smoothed frames; ``where`` is a
    box around the place, which is all that is looked at. Returns the share of the mask that
    differs from the bare place, the overlap of everything that differs near the mask with the
    mask, and the mean colour difference from the composite inside the mask (a tool that something
    else was dragged over, or that changed colour, is far from it).
    """
    x0, y0, x1, y1 = where
    mask, others = mask[y0:y1, x0:x1], others[y0:y1, x0:x1]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29))
    ring = (cv2.dilate(mask, kernel) > 0) & (cv2.dilate(mask, np.ones((9, 9), np.uint8)) == 0)
    ring &= others == 0
    apart = draw[y0:y1, x0:x1] - bare[y0:y1, x0:x1]
    if ring.sum() > 200:
        apart = apart - np.median(apart[ring], axis=0)
    change = np.abs(apart).max(axis=2)
    share = float((change[mask > 0] > CHANGE).mean())
    near = cv2.dilate(mask, np.ones((21, 21), np.uint8)) > 0
    seen = (change > CHANGE) & near
    union = float((seen | (mask > 0)).sum())
    from_comp = draw[y0:y1, x0:x1] - comp[y0:y1, x0:x1]
    if ring.sum() > 200:
        from_comp = from_comp - np.median(from_comp[ring], axis=0)
    colour = float(np.abs(from_comp[mask > 0]).mean())
    return share, float((seen & (mask > 0)).sum()) / max(union, 1.0), colour


def check(video: Path, out: Path | None = None) -> dict:
    """Judge ``video`` against the composite; write ``<video>.check.json`` (or ``out``)."""
    folder = restage.item_dir(ITEM)
    report = json.loads((folder / "design" / "composite.json").read_text())
    masks = np.load(folder / "design" / "g24_masks.npz")
    mine = restage.read_frames(video)
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    count = min(len(mine), len(theirs))
    first, last = blur(theirs[0]), blur(theirs[-1])
    tools = report["tools"]
    start = [masks[f"{k}_start"] for k in range(len(tools))]
    end = [masks[f"{k}_end"] for k in range(len(tools))]
    # where the tool lies on its silhouette: the end mask, grown to take in the carried shape
    union = np.zeros_like(start[0])
    for k in range(len(tools)):
        union |= start[k] | end[k]
    away = {}
    for k in range(len(tools)):
        rest = np.zeros_like(union)
        for j in range(len(tools)):
            if j != k:
                rest |= cv2.dilate(start[j] | end[j], np.ones((15, 15), np.uint8))
        away[k] = rest

    where = []
    for k in range(len(tools)):
        row = []
        for mask in (start[k], end[k]):
            ys, xs = np.nonzero(mask)
            row.append(
                (
                    max(xs.min() - 24, 0),
                    max(ys.min() - 24, 0),
                    min(xs.max() + 25, 1280),
                    min(ys.max() + 25, 720),
                )
            )
        where.append(row)
    stills = sorted({5, *[c - 1 for c in report["cuts"]], *report["cuts"], count - 8, count - 1})
    sampled = sorted({*range(0, count, EVERY), *stills})
    failures: list[dict] = []
    judged = under_hand = 0
    margins = {
        "present_share_min": 1.0,
        "shape_min": 1.0,
        "absent_share_max": 0.0,
        "colour_max": 0.0,
    }
    detail = []
    for k in sampled:
        if k >= count:
            continue
        smooth = blur(mine[k])
        wanted_frame = blur(theirs[k])
        skin = skin_of(mine[k])
        for j, tool in enumerate(tools):
            state = report["states"][k][j]
            if state in ("moving", "arriving"):
                continue
            hidden = report["covered"][k][2 * j : 2 * j + 2]  # start place, end place
            for place, mask, covered, wanted in (
                ("start", start[j], hidden[0], state == "start"),
                ("end", end[j], hidden[1], state == "end"),
            ):
                if covered > 0.05:
                    continue
                if skin[cv2.dilate(mask, np.ones((13, 13), np.uint8)) > 0].mean() > HAND_SHARE:
                    under_hand += 1  # the hand is there in this video (its timing differs a little)
                    continue
                reference = last if place == "start" else first
                share, shape, colour = place_changed(
                    smooth,
                    reference,
                    wanted_frame,
                    mask,
                    away[j],
                    where[j][0 if place == "start" else 1],
                )
                judged += 1
                if wanted:
                    ok = share >= PRESENT and shape >= SHAPE and colour <= COLOUR
                    margins["colour_max"] = max(margins["colour_max"], colour)
                    margins["present_share_min"] = min(margins["present_share_min"], share)
                    margins["shape_min"] = min(margins["shape_min"], shape)
                else:
                    ok = share <= ABSENT
                    margins["absent_share_max"] = max(margins["absent_share_max"], share)
                if not ok:
                    failures.append(
                        {
                            "frame": k,
                            "tool": tool["name"],
                            "place": place,
                            "tool_should_be_there": wanted,
                            "differs": round(share, 2),
                            "shape": round(shape, 2),
                            "colour": round(colour, 1),
                            "still": k in stills,
                        }
                    )
        if k in stills:
            detail.append(stray(mine[k], theirs[k], report["hand"][k], union, k))
    strays = [d for d in detail if d["stray_px_max"] >= STRAY_PX]
    result = {
        "item": ITEM,
        "video": str(video.name),
        "frames": count,
        "frames_wanted": len(theirs),
        "judged_places": judged,
        "places_under_the_hand": under_hand,
        "failures": len(failures),
        "failures_at_still_moments": sum(f["still"] for f in failures),
        "margins": {k: round(v, 3) for k, v in margins.items()},
        "limits": {
            "present_share_min": PRESENT,
            "shape_min": SHAPE,
            "absent_share_max": ABSENT,
            "colour_max": COLOUR,
        },
        "failed": failures[:30],
        "still_frames": stills,
        "stray_blob_px_max": max((d["stray_px_max"] for d in detail), default=0),
        "stray_frames": [d["frame"] for d in strays],
    }
    result["places_kept"] = bool(not failures and not strays and count >= len(theirs) - 2)
    path = out or video.with_suffix(".check.json")
    path.write_text(json.dumps(result, indent=1))
    return result


def stray(
    draw: np.ndarray, comp: np.ndarray, hand: list | None, places: np.ndarray, k: int
) -> dict:
    """The largest blob in which the draw differs strongly from the composite away from the
    hand and from the tools' own places (a duplicate tool, a second hand, a vanished one)."""
    apart = draw.astype(np.float32) - comp.astype(np.float32)
    apart -= cv2.GaussianBlur(apart, (0, 0), 40)
    big = (np.abs(apart).sum(axis=2) > 110).astype(np.uint8)
    big = cv2.morphologyEx(big, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    ignore = cv2.dilate(places, np.ones((29, 29), np.uint8)) > 0
    if hand is not None:  # the hand and its forearm run from the pads down to the bottom edge
        x, y = hand
        cv2.rectangle(big, (max(x - 120, 0), max(y - 60, 0)), (x + 120, 720), 0, -1)
        big[ignore] = 0
    else:
        big[ignore] = 0
    count, _, stats, _ = cv2.connectedComponentsWithStats(big, 8)
    largest = int(stats[1:, cv2.CC_STAT_AREA].max()) if count > 1 else 0
    return {"frame": k, "stray_px_max": largest}


if __name__ == "__main__":
    folder = restage.item_dir(ITEM) / "draws"
    for name in sys.argv[1:]:
        video = Path(name) if "/" in name else folder / name
        r = check(video)
        print(
            r["video"],
            "frames",
            r["frames"],
            "/",
            r["frames_wanted"],
            "places judged",
            r["judged_places"],
            "failures",
            r["failures"],
            "at stills",
            r["failures_at_still_moments"],
            "stray px",
            r["stray_blob_px_max"],
            "places_kept",
            r["places_kept"],
        )
        for f in r["failed"][:6]:
            print("   ", f)
