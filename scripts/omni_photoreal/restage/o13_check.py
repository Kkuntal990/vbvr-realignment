"""O-13/00000 board videos checked against their composite: where each board is, and when it moves.

For every third frame of the video and every still moment the check compares the video with the
composite (``design/composite.mp4`` and its report ``composite.json``). A board is followed by
template matching: the top three fifths of the board in the composite (the hand holds the bottom
edge) is looked for in the video, within 40 px, after the video's overall colour shift is taken
off; what is reported is how far the video's board lies from the composite's, less how far the
row's first board (which never moves) lies from its own place.

* at the still moments and at the end each board is where the composite has it;
* a board the composite does not move (for three frames either side) does not move: the board
  laid between the arrows never moves once laid, the last board stays level with the row from
  the moment it is laid until the pull begins and stays where the pull left it, so it moves only
  in the frames of the pull (a board that the composite moves must match the composite's places
  within four frames either side);
* the last board is level with the row before the pull and lower by the planned drop after it
  (its height against the row's first board, which has not moved all along, and the difference
  between the two moments is the planned drop);
* exactly the planned number of boards (cork tops of at least 80 x 80 px) in every sampled frame;
* nothing else on the bench changes: no blob of changed pixels away from the hand and the board
  it moves.

The boolean is ``boards_kept``. Calibration: the composite re-encoded must pass and each wrong
video (the last board never pulled down, the last board dropping by itself when the hand is away,
the middle board pulled away and put back, a board nobody laid) must fail.

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o13_check.py NAME.mp4 [...]
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o13_check.py --calibrate
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import o13_boards  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

ITEM = o13_boards.ITEM
W, H = restage.SIZE
STEP = 3  # every third frame is looked at
LAG = 3  # frames either side over which a board counts as moving in the composite
LAG_MOVE = 10  # frames by which the video may run behind the composite while a board moves
MOVING = 2.5  # px by which the composite's board must differ within LAG frames to be moving
STATIC_LIMIT = 6.0  # px a board that the composite does not move may be off (x and top)
MOVING_LIMIT = 12.0  # px a moving board may be off the composite's places within LAG + 1 frames
LEVEL_LIMIT = 8.0  # px the last board's height above the row may differ from the composite's
DROP_LIMIT = 10.0  # px the drop between the two moments may differ from the planned drop
HAND_GROW = 21  # px round the composite's hand that are not looked at for cork
CHANGED = 14.0  # CIE76 (smoothed) that counts as changed
STRAY_AREA = 1500  # px of a changed blob (after opening) that is "piece-sized"
STRAY_PX = 6000  # and the most changed px that may remain
KEEP_OUT = 31  # px round the hand and the moving board that are not compared with the composite
ZONE = (340, 430, 985, 720)  # the bottom row: where the boards are counted
BOARD_MIN = 80  # px: the least width and height of a cork top that counts as a board
AREA_MIN = 9000  # px of a cork top that counts as a board
SPECK = 1500  # px of cork that is not noise
SEARCH = 75  # px each way in which a board is looked for
MATCH_MIN = 0.5  # correlation below which a board was not found


def delta_e(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-pixel CIE76 distance between two BGR images, smoothed a little."""
    lab_a = cv2.cvtColor(a.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    lab_b = cv2.cvtColor(b.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    return cv2.GaussianBlur(np.linalg.norm(lab_a - lab_b, axis=2), (0, 0), 2.0)


def tone_shift(mine: np.ndarray, theirs: np.ndarray, keep_out: np.ndarray) -> np.ndarray:
    """The smooth colour shift of this frame of the video from the composite.

    Omni may light the whole bench a little differently. It is measured outside the hand and the
    moving board, smoothed, and added to the composite (or taken off the video) before they are
    compared.
    """
    weight = cv2.resize((1 - keep_out).astype(np.float32), (W // 4, H // 4),
                        interpolation=cv2.INTER_AREA) + 1e-3  # fmt: skip
    apart = cv2.resize(mine.astype(np.float32) - theirs.astype(np.float32), (W // 4, H // 4),
                       interpolation=cv2.INTER_AREA)  # fmt: skip
    tone = cv2.GaussianBlur(apart * weight[..., None], (0, 0), 14)
    tone /= cv2.GaussianBlur(weight, (0, 0), 14)[..., None]
    return cv2.resize(tone, (W, H), interpolation=cv2.INTER_LINEAR)


def grown(mask: np.ndarray, size: int) -> np.ndarray:
    """A quarter-size mask at full size, grown by ``size`` px."""
    full = cv2.resize(mask, (W, H), interpolation=cv2.INTER_NEAREST)
    return cv2.dilate(full, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))


def cork_top(frame: np.ndarray, skin: np.ndarray, window: tuple) -> list:
    """Cork-coloured regions in ``window`` (x0, y0, x1, y1), the hand left out: boxes and areas.

    Returns ``(x, y, w, h, area)`` of each region (gaps under 20 px closed), the largest first.
    """
    x0, y0, x1, y1 = (int(v) for v in window)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 <= x0 or y1 <= y0:
        return []
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    (h0, h1), (s0, s1), v0 = o13_boards.CORK
    mask = ((h >= h0) & (h <= h1) & (s >= s0) & (s <= s1) & (v >= v0)
            & (skin[y0:y1, x0:x1] == 0)).astype(np.uint8)  # fmt: skip
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    found = [(int(stats[k, 0]) + x0, int(stats[k, 1]) + y0, int(stats[k, 2]), int(stats[k, 3]),
              int(stats[k, 4])) for k in range(1, count) if stats[k, 4] >= SPECK]  # fmt: skip
    return sorted(found, key=lambda f: -f[4])


def template_box(centre: list[float], size: list[float], scale: float) -> tuple[int, int, int, int]:
    """The part of a board used to follow it: its top three fifths (the hand holds the bottom)."""
    w, h = size[0] * scale, size[1] * scale
    return (int(centre[0] - w / 2 + 10), int(centre[1] - h / 2 + 8),
            int(centre[0] + w / 2 - 10), int(centre[1] + 0.1 * h))  # fmt: skip


def gray(frame: np.ndarray) -> np.ndarray:
    """A frame as float32 grey."""
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)


def follow(seen: np.ndarray, reference: np.ndarray, box: tuple) -> dict | None:
    """Where the board of ``reference`` (cut at ``box``) lies in ``seen``, as a shift in px.

    The template is the board's top three fifths in the reference frame; it is searched for in
    the video frame within ``SEARCH`` px. Returns ``{"dx", "dy", "score"}`` or None when too little
    of the board is in the picture.
    """
    x0, y0, x1, y1 = box
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 - x0 < 60 or y1 - y0 < 40:
        return None
    sx0, sy0 = max(x0 - SEARCH, 0), max(y0 - SEARCH, 0)
    sx1, sy1 = min(x1 + SEARCH, W), min(y1 + SEARCH, H)
    template = reference[y0:y1, x0:x1]
    if template.std() < 4.0:
        return None
    response = cv2.matchTemplate(seen[sy0:sy1, sx0:sx1], template, cv2.TM_CCOEFF_NORMED)
    _, score, _, where = cv2.minMaxLoc(response)
    return {"dx": float(where[0] + sx0 - x0), "dy": float(where[1] + sy0 - y0),
            "score": float(score)}  # fmt: skip


def board_count(frame: np.ndarray, skin: np.ndarray) -> int:
    """How many cork tops of board size lie in the bottom row's zone."""
    found = cork_top(frame, skin, ZONE)
    return sum(1 for x, y, w, h, area in found if min(w, h) >= BOARD_MIN and area >= AREA_MIN)


def check(video: Path, out: Path) -> dict:
    """Compare ``video`` with the composite of the item."""
    folder = restage.item_dir(ITEM) / "design"
    report = json.loads((folder / "composite.json").read_text())
    masks = np.load(folder / "o13_layers.npz")
    layers, hands = masks["layers"], masks["hands"]
    mine = restage.read_frames(video)
    theirs = restage.read_frames(folder / "composite.mp4")
    count = min(len(mine), len(theirs))
    boards = report["boards"]
    size = report["board_size"]
    pause, pull = report["marks"]["pause"], report["marks"]["pull"]
    grey_c = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in theirs]
    skin_c = [grown(hands[k], HAND_GROW) for k in range(len(theirs))]
    count_c = [board_count(theirs[k], skin_c[k]) for k in range(len(theirs))]
    row_box = tuple(report.get("row_box", o13_boards.ROW_BOX))

    def box(k: int, r: int) -> tuple | None:
        """Where the composite has board ``r`` in frame ``k`` (the part used to follow it)."""
        centre = report["centres"][k][r]
        if centre is None:
            return None
        return template_box(centre, size[boards[r]], report["scales"][k][r])

    def moving(k: int, r: int) -> bool:
        """Whether the composite moves board ``r`` within ``LAG`` frames of frame ``k``."""
        here = report["centres"][k][r]
        for j in range(max(k - LAG, 0), min(k + LAG, len(theirs) - 1) + 1):
            there = report["centres"][j][r]
            if here is None or there is None:
                return True
            if np.hypot(here[0] - there[0], here[1] - there[1]) > MOVING:
                return True
        return False

    sampled = sorted(set(range(0, count, STEP)) | set(report["stills"]) | {count - 1}
                     | set(range(pause[0], pull[1] + 4, 2)))  # fmt: skip
    sampled = [k for k in sampled if k < count]
    worst = {"static": 0.0, "moving": 0.0, "level": 0.0, "drop": 0.0, "count_gap": 0,
             "stray_px": 0, "stray_blobs": 0, "match_min": 1.0}  # fmt: skip
    bad: list[dict] = []
    stills = []
    r_last = boards.index("last")
    level_pause, level_end = [], []
    for k in sampled:
        keep_out = grown(layers[k], KEEP_OUT)
        skin = grown(hands[k], HAND_GROW)
        tone = tone_shift(mine[k], theirs[k], keep_out)
        seen = np.clip(mine[k].astype(np.float32) - tone, 0, 255).astype(np.uint8)
        seen_grey = cv2.cvtColor(seen, cv2.COLOR_BGR2GRAY)
        problems: list[str] = []
        # the board that has not moved all along (the row's first), the reference for the others
        anchor = follow(seen_grey, grey_c[0], row_box)
        drift = (0.0, 0.0) if anchor is None else (anchor["dx"], anchor["dy"])
        shift: dict[int, tuple[float, float]] = {}
        for r, name in enumerate(boards):
            here = box(k, r)
            if here is None:
                continue
            if not moving(k, r):
                got = follow(seen_grey, grey_c[k], here)
                if got is None:
                    continue  # too little of the board is in the picture to follow it
                worst["match_min"] = min(worst["match_min"], got["score"])
                gap = float(np.hypot(got["dx"] - drift[0], got["dy"] - drift[1]))
                shift[r] = (got["dx"] - drift[0], got["dy"] - drift[1])
                worst["static"] = max(worst["static"], gap)
                if got["score"] < MATCH_MIN:
                    problems.append(f"{name} board not found (match {got['score']:.2f})")
                elif gap > STATIC_LIMIT:
                    problems.append(f"{name} board off its place by {gap:.0f} px while still "
                                    "in the composite")  # fmt: skip
            else:
                found = []
                for j in range(max(k - LAG_MOVE, 0), min(k + LAG + 1, len(theirs) - 1) + 1):
                    ref = box(j, r)
                    got = None if ref is None else follow(seen_grey, grey_c[j], ref)
                    if got is not None and got["score"] >= MATCH_MIN:
                        shift_j = (got["dx"] - drift[0], got["dy"] - drift[1])
                        found.append((float(np.hypot(*shift_j)), got["score"]))
                visible = [j for j in range(max(k - LAG_MOVE, 0), k + 1)
                           if box(j, r) is not None
                           and follow(grey_c[j], grey_c[j], box(j, r)) is not None]  # fmt: skip
                # a board that has just come into the picture may be late: nothing to say yet
                if len(visible) == k + 1 - max(k - LAG_MOVE, 0):
                    if not found:
                        problems.append(f"{name} board not found while it moves")
                    else:
                        best = min(f[0] for f in found)
                        worst["moving"] = max(worst["moving"], best)
                        if best > MOVING_LIMIT:
                            problems.append(f"{name} board {best:.0f} px off the composite's "
                                            "places")  # fmt: skip
        # the last board against the row: level before the pull, lower by the drop after it
        if r_last in shift:
            level = shift[r_last][1]
            if not moving(k, r_last):
                worst["level"] = max(worst["level"], abs(level))
                if abs(level) > LEVEL_LIMIT:
                    problems.append(f"last board {level:+.0f} px from its height against the row")
            if pause[0] + 1 <= k < pause[1]:
                level_pause.append(level)
            if k >= pull[1] + 6:
                level_end.append(level)
        # exactly the planned number of boards
        number = board_count(seen, skin)
        wanted = {
            count_c[j] for j in range(max(k - LAG_MOVE, 0), min(k + LAG, len(theirs) - 1) + 1)
        }
        gap = min(abs(number - w) for w in wanted)
        worst["count_gap"] = max(worst["count_gap"], gap)
        if gap:
            problems.append(f"{number} boards, composite {count_c[k]}")
        # nothing else on the bench has changed
        free = 1 - keep_out
        toned = np.clip(theirs[k].astype(np.float32) + tone, 0, 255).astype(np.uint8)
        changed = ((delta_e(mine[k], toned) > CHANGED) & (free > 0)).astype(np.uint8)
        changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        blobs, _, stats, _ = cv2.connectedComponentsWithStats(changed, 8)
        areas = [int(stats[j, cv2.CC_STAT_AREA]) for j in range(1, blobs)]
        stray_blobs, stray_px = int(sum(a >= STRAY_AREA for a in areas)), int(sum(areas))
        worst["stray_blobs"] = max(worst["stray_blobs"], stray_blobs)
        worst["stray_px"] = max(worst["stray_px"], stray_px)
        if stray_blobs or stray_px >= STRAY_PX:
            problems.append(f"{stray_blobs} changed blobs, {stray_px} px away from the hand")
        if problems:
            bad.append({"frame": k, "problems": problems})
        if k in report["stills"] or k == count - 1:
            stills.append({"frame": k, "ok": not problems})
    # the drop between the pause (level with the row) and the end: the planned one
    dropped = None
    if level_pause and level_end:
        dropped = report["drop_px"] + float(np.median(level_end) - np.median(level_pause))
        worst["drop"] = abs(dropped - report["drop_px"])
        if worst["drop"] > DROP_LIMIT:
            said = f"the last board dropped {dropped:.0f} px, planned {report['drop_px']}"
            bad.append({"frame": pull[1], "problems": [said]})
    else:
        bad.append({"frame": pull[0], "problems": ["the last board could not be followed"]})
    result = {
        "item": ITEM, "video": video.name, "frames": count, "frames_wanted": len(theirs),
        "sampled": len(sampled), "drop_planned": report["drop_px"],
        "drop_measured": None if dropped is None else round(dropped, 1),
        "worst": {k: round(float(v), 3) for k, v in worst.items()},
        "stills_ok": [s["ok"] for s in stills], "bad_frames": len(bad), "bad": bad[:12],
    }  # fmt: skip
    result["boards_kept"] = bool(not bad and count >= len(theirs) - 2)
    out.write_text(json.dumps(result, indent=1))
    return result


def calibrate() -> None:
    """The check on the composite (must pass) and on deliberately wrong videos (must fail)."""
    folder = restage.item_dir(ITEM) / "design"
    calib = folder / "calib"
    calib.mkdir(exist_ok=True)
    right = calib / "composite_copy.mp4"
    restage.prepare.write_video(restage.read_frames(folder / "composite.mp4"), right, restage.FPS)
    paths = [right]
    for variant in o13_boards.VARIANTS:
        if variant == "right":
            continue
        path = calib / f"wrong_{variant}.mp4"
        if not path.exists():
            o13_boards.build(variant, path)
        paths.append(path)
    for path in paths:
        r = check(path, path.with_suffix(".check.json"))
        first = r["bad"][0] if r["bad"] else None
        print(ITEM, path.name, "boards_kept", r["boards_kept"], "bad frames", r["bad_frames"],
              "drop", r["drop_measured"], "worst", r["worst"], "first", first)  # fmt: skip


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("videos", nargs="*", help="names in draws/")
    parser.add_argument("--calibrate", action="store_true", help="composite and wrong videos")
    args = parser.parse_args()
    if args.calibrate:
        calibrate()
        return
    folder = restage.item_dir(ITEM) / "draws"
    for name in args.videos:
        r = check(folder / name, folder / f"{name[:-4]}.check.json")
        stills = "".join("Y" if v else "n" for v in r["stills_ok"])
        print(ITEM, name, "boards_kept", r["boards_kept"], "bad frames", r["bad_frames"],
              "drop", r["drop_measured"], "worst", r["worst"], "stills", stills)  # fmt: skip


if __name__ == "__main__":
    main()
