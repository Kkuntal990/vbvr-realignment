"""G-136 ringed videos checked against their composite: objects and patches still, the right rings.

A ringed video (``draws/<name>.mp4``, made by ``g136_light.py ring <draw>``: an Omni draw, or the
still scene, with the rings drawn on top) is measured against ``design/composite.json`` and the
composite's first frame (``design/first.png``, the scene without a ring). ``answer_kept`` is true
only if every one of these holds:

* ``ring_count``: once every ring is drawn (from the end of the last planned stroke on) there are
  exactly as many complete rings as there are objects in the overlap (``rings`` of the composite),
  one in each planned object's zone, nothing else ring-like anywhere (``OTHER_RED_PX``), and the
  frame is the composite with exactly the planned rings on it: at most ``RESIDUAL_PX`` px differ
  strongly from that picture (a doubled, extra, off or missing ring all do);
* ``ring_place``: each ring's fitted centre is within ``CENTRE_PX`` of its planned object's
  centre AND of the object actually found in that frame, its radius within ``RADIUS_PX`` of the
  planned one, it is one connected mark and it has the weight of one ring (``MARK_RATIO``: a
  doubled ring weighs twice); no ring is on any other object;
* ``ring_stroke``: each ring is a stroke that grows at its planned time (no ring before its start
  by more than ``START_SLACK`` frames, first mark within ``START_SLACK`` of it, at least
  ``GROW_FRAMES`` frames between a tenth and nine tenths round, no jump above ``JUMP``, a full turn
  at the end), and they appear in the planned order;
* ``objects``: in every sampled frame every planned object is there (dark pixels at its place,
  centroid within ``PLACE_PX`` of the composite's own reading), the number found in the first
  frame equals the number in the last and equals the number planned, and nothing dark and new
  appears anywhere (``new_dark``);
* ``patches``: both patches keep IoU of ``IOU`` (``IOU_BOTH`` for their overlap) with the
  composite's in every sampled frame (tint classes read as log colour ratios, objects and rings
  left out);
* ``nothing_else``: outside the objects and the rings (tone-matched, so a wavering daylight is not
  a change) at most ``CHANGED_SHARE`` of the picture differs strongly from the composite.

``calibrate`` writes the ringed still (it must pass) and deliberately wrong videos (each must
fail): a ring 30 px off its object, a ring round a non-overlap object instead of an overlap one,
an extra ring, a missing ring, a ring drawn round an overlap object twice over, all rings at once,
the rings a second late, an object removed mid-clip, an object added mid-clip, an object moved 8
px mid-clip, a patch moved 8 px mid-clip, and a patch recoloured mid-clip.

Run from the worktree root:

    export PYTHONPATH=src
    .venv/bin/python scripts/omni_photoreal/restage/g136_check.py check G-136/00000 still.ring
    .venv/bin/python scripts/omni_photoreal/restage/g136_check.py calibrate G-136/00000
    .venv/bin/python scripts/omni_photoreal/restage/g136_check.py sheet G-136/00000=still.ring ...
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g136_light as build  # noqa: E402

from think_gen.omni_photoreal import prepare, restage  # noqa: E402

W, H, FPS = build.W, build.H, build.FPS
CENTRE_PX = 6.0  # a ring's fitted centre, from its object
RADIUS_PX = 4.0  # a ring's fitted radius, from the planned one
PLACE_PX = 3.5  # an object's centroid, from the composite's own reading of it
START_SLACK = 3  # frames: a stroke starts this close to its planned frame
GROW_FRAMES = 4  # frames in which a ring is between 10% and 90% round (0.4 s is ~10)
JUMP = 0.45  # largest share of the turn that may appear between two consecutive frames
OTHER_RED_PX = 25  # ring-like pixels outside every ring's zone that make "another mark"
RESIDUAL_PX = 40  # px of strong change from "composite + every planned ring" once all are drawn
MARK_RATIO = (0.6, 1.3)  # a ring's ring-like pixels against one drawn ring's (a doubled ring: ~2)
IOU = 0.97  # each pane's patch mask against the composite's
IOU_BOTH = 0.93  # the overlap's (narrow, a product of two reads: its edge speckles most)
CHANGED_SHARE = 0.10  # share of the rest of the picture that may differ strongly (sum > 90)
EVERY = 4  # object, patch and background tests look at every 4th frame (and the last)
BINS = 36  # a ring's turn is read in 10-degree bins (a 3 px stroke gives ~8 px per bin)
ZONE = build.RING_R + 10  # a ring is read inside this radius of its object

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def ring_marks(frame: np.ndarray, baseline: np.ndarray | None = None) -> np.ndarray:
    """Ring-like pixels of a frame: pure strong red next to white, not already in the composite.

    The ring is a saturated red stroke (blue and green low) with a fine white edge; a red patch of
    light has no white beside it except at its own edge, and what the composite's first frame has of
    that kind (``baseline``, grown) is not new.
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 7) | (hsv[..., 0] >= 173)) & (hsv[..., 1] >= 160) & (hsv[..., 2] >= 140)
    red &= (frame[..., 0] <= 115) & (frame[..., 1] <= 115)
    white = ((hsv[..., 1] < 100) & (hsv[..., 2] > 195)).astype(np.uint8)
    marks = red & (cv2.dilate(white, np.ones((5, 5), np.uint8)) > 0)
    return marks if baseline is None else marks & ~baseline


def circle_fit(xs: np.ndarray, ys: np.ndarray) -> tuple[float, float, float]:
    """Least-squares circle (centre x, centre y, radius) through points."""
    sol = np.linalg.lstsq(np.c_[2 * xs, 2 * ys, np.ones_like(xs)], xs**2 + ys**2, rcond=None)[0]
    return float(sol[0]), float(sol[1]), float(np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2))


def turn_covered(marks: np.ndarray, centre: tuple[float, float], radius: float) -> float:
    """Share of the turn (5-degree bins) that has ring pixels near the planned ring."""
    ys, xs = np.nonzero(marks)
    dx, dy = xs - centre[0], ys - centre[1]
    near = np.abs(np.hypot(dx, dy) - radius) <= 6
    angle = (np.degrees(np.arctan2(dy[near], dx[near])) + 360.0) % 360.0
    counts = np.bincount((angle // (360 / BINS)).astype(int) % BINS, minlength=BINS)
    return float((counts >= 3).mean())


def disc(centre: tuple[float, float], radius: float) -> np.ndarray:
    """Boolean disc (the picture's size)."""
    return np.hypot(XX - centre[0], YY - centre[1]) <= radius


def tone_matched(edit: np.ndarray, own: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``edit`` with its smooth tone put back to ``own``'s, learnt where ``keep`` is set."""
    small, sigma = (W // 8, H // 8), 50.0 / 8

    def shrink(image: np.ndarray) -> np.ndarray:
        return cv2.resize(image.astype(np.float32), small, interpolation=cv2.INTER_AREA)

    k = shrink(keep.astype(np.float32))
    weight = cv2.GaussianBlur(k, (0, 0), sigma)[..., None]
    a = cv2.GaussianBlur(shrink(edit) * k[..., None], (0, 0), sigma)
    b = cv2.GaussianBlur(shrink(own) * k[..., None], (0, 0), sigma)
    gain = np.clip((b + 1e-3) / (a + 1e-3), 0.6, 1.6)
    gain = cv2.resize(np.where(weight > 0.02, gain, 1.0).astype(np.float32), (W, H),
                      interpolation=cv2.INTER_LINEAR)  # fmt: skip
    return np.clip(edit.astype(np.float32) * gain, 0, 255)


def build_marks(reference: np.ndarray) -> np.ndarray:
    """Ring-like pixels of the ring-free reference frame (patch edges on a white floor), uint8."""
    return ring_marks(reference).astype(np.uint8)


def check(item: str, name: str, folder: str = "draws") -> dict:
    """Measure ``<folder>/<name>.mp4`` against ``design/composite.json``; write ``.check.json``."""
    root = restage.item_dir(item)
    record = json.loads((root / "design" / "composite.json").read_text())
    reference = cv2.imread(str(root / "design" / "first.png"))
    frames = restage.read_frames(root / folder / f"{name}.mp4")
    count = len(frames)
    objects = record["objects"]
    centres = np.array([o["centre"] for o in objects])
    radii = np.array([o["radius_px"] for o in objects])
    rings = record["rings"]
    radius = record["ring"]["radius_px"]
    ring_centres = [tuple(r["centre"]) for r in rings]
    zones = [disc(c, ZONE) for c in ring_centres]
    anywhere = np.zeros((H, W), bool)
    for centre in ring_centres:
        anywhere |= disc(centre, ZONE + 6)
    baseline = cv2.dilate(build_marks(reference), np.ones((15, 15), np.uint8)) > 0
    expected_px = []  # ring-like pixels of one complete ring in its zone, as drawn on the reference
    for n, centre in enumerate(ring_centres):
        drawn = build.draw_ring(reference, centre, 1.0)
        expected_px.append(max(int((ring_marks(drawn, baseline) & zones[n]).sum()), 1))
    regions = build.patch_regions(record)
    skip_objects = build.keep_out(record)
    base_centres = build.class_centres(reference, regions, skip_objects)
    base_labels = build.patch_labels(reference, base_centres)
    here = build.locate_objects(reference, centres, radii)
    last_end = max(r["end_frame"] for r in rings) if rings else 0
    ring_area = np.zeros((H, W), bool)  # where a ring's own stroke and shadow change the tint
    for centre in ring_centres:
        ring_area |= disc(centre, radius + 7)

    # ---- rings: every frame
    cover = [[] for _ in rings]
    other_red = []
    fits: dict[int, list[dict]] = {}
    marks_by_frame = []
    for k, frame in enumerate(frames):
        everywhere = ring_marks(frame, baseline)
        marks_by_frame.append(everywhere)
        other_red.append(int((everywhere & ~anywhere).sum()))
        for n, ring in enumerate(rings):
            inside = everywhere & zones[n]
            cover[n].append(turn_covered(inside, ring_centres[n], radius))
    for k in sorted(set(range(last_end + 3, count, 6)) | {count - 1}):
        if k < last_end:
            continue
        rows = []
        for n, ring in enumerate(rings):
            inside = marks_by_frame[k] & zones[n]
            grown = cv2.dilate(inside.astype(np.uint8), np.ones((5, 5), np.uint8))
            pieces, _, stats, _ = cv2.connectedComponentsWithStats(grown, 8)
            big = [m for m in range(1, pieces) if stats[m, 4] >= 120]
            ys, xs = np.nonzero(inside)
            if len(xs) >= 20:
                cx, cy, r = circle_fit(xs.astype(float), ys.astype(float))
            else:
                cx = cy = r = float("nan")
            rows.append({"ring": n, "pieces": len(big), "centre": [round(cx, 1), round(cy, 1)],
                         "radius": round(r, 1),
                         "mark_ratio": round(int(inside.sum()) / expected_px[n], 2)})  # fmt: skip
        fits[k] = rows

    # ---- rings: stroke, order, count, place
    stroke_rows, order_starts = [], []
    stroke_ok = True
    for n, ring in enumerate(rings):
        series = np.array(cover[n])
        start = ring["start_frame"]
        before = series[: max(start - START_SLACK, 0)]
        seen = int(np.argmax(series > 0.04)) if (series > 0.04).any() else -1
        growing = int(((series > 0.1) & (series < 0.9)).sum())
        jump = float(np.max(np.diff(series))) if count > 1 else 0.0
        good = (
            (before.size == 0 or float(before.max()) <= 0.04)
            and seen >= 0
            and abs(seen - start) <= START_SLACK
            and growing >= GROW_FRAMES
            and jump <= JUMP
            and float(series[-1]) >= 0.95
        )
        order_starts.append(seen)
        stroke_ok = stroke_ok and bool(good)
        stroke_rows.append({"ring": n, "object": ring["object"], "first_seen": seen,
                            "planned_start": start, "frames_growing": growing,
                            "max_jump": round(jump, 3), "cover_last": round(float(series[-1]), 2),
                            "before_start_max": round(float(before.max(initial=0.0)), 3),
                            "ok": bool(good)})  # fmt: skip
    stroke_ok = bool(stroke_ok and order_starts == sorted(order_starts) and -1 not in order_starts)
    last = frames[-1]
    last_marks = cv2.dilate(marks_by_frame[-1].astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    now = build.register_objects(last, reference, centres, radii, skip=last_marks)
    where = centres + now["shift"]  # each object as found in the last frame
    place_rows = []
    for k, rows in sorted(fits.items()):
        for row in rows:
            n = row["ring"]
            planned = np.array(ring_centres[n])
            got = np.array(row["centre"])
            off = float(np.hypot(*(got - planned))) if not np.isnan(got).any() else float("nan")
            seen_at = where[rings[n]["object"]]
            to_object = (
                float(np.hypot(*(got - seen_at))) if not np.isnan(got).any() else float("nan")
            )
            good = (
                row["pieces"] == 1 and not np.isnan(off) and off <= CENTRE_PX
                and to_object <= CENTRE_PX and abs(row["radius"] - radius) <= RADIUS_PX
                and MARK_RATIO[0] <= row["mark_ratio"] <= MARK_RATIO[1]
            )  # fmt: skip
            place_rows.append({"frame": k, **row, "centre_off_px": round(off, 1),
                               "object_off_px": round(to_object, 1), "ok": bool(good)})  # fmt: skip
    place_ok = bool(place_rows) and all(r["ok"] for r in place_rows)
    drawn = reference.copy()  # the composite with every planned ring complete
    for centre in ring_centres:
        drawn = build.draw_ring(drawn, centre, 1.0)
    residual = []
    for k in sorted(set(range(last_end + 3, count, 6)) | {count - 1}):
        if k < last_end:
            continue
        toned = tone_matched(frames[k], drawn, ~ring_area)
        gap = cv2.GaussianBlur(np.abs(toned - drawn.astype(np.float32)).sum(2), (0, 0), 1.0)
        strong = cv2.morphologyEx((gap > 200).astype(np.uint8), cv2.MORPH_OPEN,
                                  np.ones((3, 3), np.uint8))  # fmt: skip
        residual.append(int(strong.sum()))
    complete = int(sum(1 for n in range(len(rings)) if cover[n][-1] >= 0.95))
    spare = cv2.dilate((marks_by_frame[-1] & ~anywhere).astype(np.uint8), np.ones((5, 5), np.uint8))
    pieces, _, stats, _ = cv2.connectedComponentsWithStats(spare, 8)
    ring_total = complete + sum(1 for m in range(1, pieces) if stats[m, 4] >= 120)
    count_ok = bool(ring_total == len(rings) and complete == len(rings)
                    and max(other_red) <= OTHER_RED_PX and max(residual) <= RESIDUAL_PX
                    and all(r["pieces"] == 1 for r in fits[count - 1]))  # fmt: skip

    # ---- objects and patches: sampled frames
    sampled = sorted(set(range(0, count, EVERY)) | {count - 1})
    found_counts, place_worst, fresh_worst, ious, changed, score_min = {}, [], [], [], [], []
    for k in sampled:
        marks = cv2.dilate(marks_by_frame[k].astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        frame = frames[k]
        # a drawn ring (stroke, white edge, shadow) is put back to the ring-free floor before the
        # frame is read: its white edge would raise the local light and darken the floor round it
        clean = np.where(cv2.dilate(marks.astype(np.uint8), np.ones((9, 9), np.uint8))[..., None]
                         > 0, reference, frame)  # fmt: skip
        seen = build.locate_objects(clean, centres, radii)
        reg = build.register_objects(frame, reference, centres, radii, skip=marks)
        error = np.hypot(*reg["shift"].T)
        gone = (reg["score"] < build.SCORE_MIN) | ~seen["present"]
        fresh = build.new_dark(seen["foreign"], here["foreign"])
        found_counts[k] = int((~gone).sum()) + len(fresh)
        place_worst.append(float(error[~gone].max(initial=0.0)))
        fresh_worst.append(len(fresh) + int(gone.sum()))
        score_min.append(float(reg["score"].min()))
        skip = skip_objects | marks | ring_area
        ious.append(build.patch_iou(build.patch_labels(frame, base_centres), base_labels, skip))
        outside = ~skip
        toned = tone_matched(frame, reference, outside)
        difference = cv2.GaussianBlur(np.abs(toned - reference.astype(np.float32)).sum(2),
                                      (0, 0), 3)  # fmt: skip
        changed.append(float((difference[outside] > 90).mean()))
    total = len(objects)
    objects_ok = bool(
        max(place_worst) <= PLACE_PX and max(fresh_worst) == 0
        and found_counts[0] == total and found_counts[count - 1] == total
    )  # fmt: skip
    iou_min = {key: min(row[key] for row in ious) for key in ("a", "b", "ab")}
    patches_ok = bool(min(iou_min["a"], iou_min["b"]) >= IOU and iou_min["ab"] >= IOU_BOTH)
    rest_ok = bool(max(changed) <= CHANGED_SHARE)
    result = {
        "item": item, "video": name, "frames": count,
        "answer_kept": bool(count_ok and place_ok and stroke_ok and objects_ok and patches_ok
                            and rest_ok),
        "ring_count": count_ok, "ring_place": place_ok, "ring_stroke": stroke_ok,
        "objects": objects_ok, "patches": patches_ok, "nothing_else": rest_ok,
        "numbers": {
            "rings_expected": len(rings), "rings_complete": complete, "rings_counted": ring_total,
            "other_red_px_max": int(max(other_red)),
            "ring_residual_px_max": int(max(residual)),
            "objects_planned": total, "objects_found_first": found_counts[0],
            "objects_found_last": found_counts[count - 1],
            "object_place_error_px_max": round(max(place_worst), 2),
            "object_correlation_min": round(min(score_min), 3),
            "new_or_missing_max": int(max(fresh_worst)),
            "patch_iou_min": {k: round(v, 4) for k, v in iou_min.items()},
            "outside_changed_share_max": round(max(changed), 4),
            "ring_centre_off_px_max": max((r["centre_off_px"] for r in place_rows), default=None),
            "ring_object_off_px_max": max((r["object_off_px"] for r in place_rows), default=None),
        },
        "rings": stroke_rows, "ring_fits": place_rows,
    }  # fmt: skip
    (root / folder / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


# ---- calibration
def write(frames: list[np.ndarray], root: Path, name: str) -> None:
    """Save a calibration video."""
    out = root / "calibration"
    out.mkdir(parents=True, exist_ok=True)
    prepare.write_video(frames, out / f"{name}.mp4", FPS)


def calibrate(item: str) -> dict:
    """The ringed still must pass; every deliberately wrong video must fail."""
    root = restage.item_dir(item)
    record = json.loads((root / "design" / "composite.json").read_text())
    base = restage.read_frames(root / "design" / "composite.mp4")
    count = len(base)
    objects = record["objects"]
    rings = record["rings"]
    results = {}

    def with_rings(frames: list, plan: list[dict]) -> list:
        out = []
        for k, frame in enumerate(frames):
            for ring in plan:
                frame = build.draw_ring(frame, tuple(ring["centre"]),
                                        build.ring_progress(k, ring["start_s"]))  # fmt: skip
            out.append(frame)
        return out

    def moved(index: int, dx: float, dy: float, plan: list[dict] = rings) -> list:
        """The object ``index`` slid by (dx, dy) from the middle of the clip."""
        o = objects[index]
        radius = int(np.ceil(o["radius_px"])) + 4
        x, y = int(round(o["centre"][0])), int(round(o["centre"][1]))
        mask = np.zeros((H, W), np.uint8)
        cv2.circle(mask, (x, y), radius - 1, 255, -1)
        hole = cv2.inpaint(
            base[0], cv2.dilate(mask, np.ones((7, 7), np.uint8)), 5, cv2.INPAINT_TELEA
        )
        push = np.float32([[1, 0, dx], [0, 1, dy]])
        slid = cv2.warpAffine(base[0], push, (W, H), flags=cv2.INTER_LINEAR)
        slid_mask = cv2.warpAffine(mask, push, (W, H)).astype(np.float32)[..., None] / 255
        after = (hole * (1 - slid_mask) + slid * slid_mask).astype(np.uint8)
        return with_rings([after if k >= count // 2 else base[k] for k in range(count)], plan)

    other = next(o for o in objects if not o["in_overlap"] and not o["extra"]
                 and min(float(np.hypot(*(np.array(o["centre"]) - np.array(r["centre"]))))
                         for r in rings) > 45)  # fmt: skip
    cases: dict[str, list] = {"composite": with_rings(base, rings)}
    shifted = [dict(r, centre=[r["centre"][0] + 30.0, r["centre"][1]]) for r in rings]
    cases["ring_30px_off"] = with_rings(base, shifted)
    cases["ring_on_wrong_object"] = with_rings(
        base, [dict(rings[0], centre=other["centre"])] + rings[1:]
    )
    cases["extra_ring"] = with_rings(base, rings + [dict(rings[0], centre=other["centre"],
                                                         start_s=3.0, start_frame=72)])  # fmt: skip
    cases["missing_ring"] = with_rings(base, rings[:-1])
    cases["ring_twice"] = with_rings(base, rings + [dict(rings[0], centre=[
        rings[0]["centre"][0] + 14.0, rings[0]["centre"][1]], start_s=2.8)])  # fmt: skip
    cases["rings_all_at_once"] = [
        build.ringed([f], dict(record, rings=[dict(r, start_s=-5.0) for r in rings]))[0]
        for f in base
    ]  # fmt: skip
    cases["rings_a_second_late"] = with_rings(base, [dict(r, start_s=r["start_s"] + 1.0)
                                                     for r in rings])  # fmt: skip
    keep = next(o for o in objects if not o["extra"] and not o["in_overlap"])
    cases["object_moved_8px"] = moved(keep["index"], 8.0, 0.0)
    cases["overlap_object_moved_8px"] = moved(rings[0]["object"], 0.0, 8.0)
    # an object removed mid-clip: its disc inpainted from the floor round it
    o = objects[keep["index"]]
    mask = np.zeros((H, W), np.uint8)
    cv2.circle(mask, (int(round(o["centre"][0])), int(round(o["centre"][1]))),
               int(np.ceil(o["radius_px"])) + 4, 255, -1)  # fmt: skip
    blank = cv2.inpaint(base[0], mask, 6, cv2.INPAINT_TELEA)
    cases["object_removed"] = with_rings([blank if k >= count // 2 else base[k]
                                          for k in range(count)], rings)  # fmt: skip
    # an object added mid-clip: a copy of one, pasted 40 px away on the floor
    donor = np.array(keep["centre"])
    copy = base[0].copy()
    r = int(np.ceil(keep["radius_px"])) + 3
    px, py = int(round(donor[0])), int(round(donor[1]))
    tx, ty = px + 40, py + 40
    patch = base[0][py - r : py + r + 1, px - r : px + r + 1]
    if 0 <= ty - r and ty + r + 1 < H and 0 <= tx - r and tx + r + 1 < W:
        copy[ty - r : ty + r + 1, tx - r : tx + r + 1] = patch
    cases["object_added"] = with_rings([copy if k >= count // 2 else base[k]
                                        for k in range(count)], rings)  # fmt: skip
    # a patch moved 8 px, and a patch recoloured, from the middle of the clip
    polygon = np.round(np.array(record["patches"]["a"]["polygon"])).astype(np.int32)
    inside = np.zeros((H, W), np.uint8)
    cv2.fillPoly(inside, [polygon], 255)
    push = np.float32([[1, 0, 8], [0, 1, 0]])
    slid = cv2.warpAffine(
        base[0], push, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )
    weight = cv2.GaussianBlur(inside.astype(np.float32) / 255, (0, 0), 3)[..., None]
    cases["patch_moved_8px"] = with_rings([
        (slid * weight + base[0] * (1 - weight)).astype(np.uint8) if k >= count // 2 else base[k]
        for k in range(count)], rings)  # fmt: skip
    tinted = (
        base[0].astype(np.float32) * (1 - weight) + base[0].astype(np.float32)[..., ::-1] * weight
    )
    cases["patch_recoloured"] = with_rings([
        tinted.astype(np.uint8) if k >= count // 2 else base[k]
        for k in range(count)], rings)  # fmt: skip
    for case, frames in cases.items():
        write(frames, root, case)
        results[case] = check(item, case, "calibration")
    keys = ("ring_count", "ring_place", "ring_stroke", "objects", "patches", "nothing_else")
    verdict = {case: {"answer_kept": r["answer_kept"], "failed": [k for k in keys if not r[k]]}
               for case, r in results.items()}  # fmt: skip
    verdict["calibrated"] = bool(
        verdict["composite"]["answer_kept"]
        and not any(v["answer_kept"] for c, v in verdict.items()
                    if c not in ("composite", "calibrated"))
    )  # fmt: skip
    (root / "calibration" / "calibration.json").write_text(json.dumps(verdict, indent=1))
    return verdict


# ---- the contact sheet
def sheet(pairs: list[str], out: Path | None = None) -> Path:
    """One row per sample: first, middle and last frame, and the overlap of the last, zoomed."""
    rows = []
    for pair in pairs:
        item, name = pair.split("=")
        root = restage.item_dir(item)
        record = json.loads((root / "design" / "composite.json").read_text())
        video = root / "draws" / f"{name}.mp4"
        shots = restage.frames_at(video, 7)
        picks = [shots[0], shots[3], shots[-1]]
        tiles = [cv2.resize(f, (480, 270), interpolation=cv2.INTER_AREA) for f in picks]
        for tile, label in zip(tiles, ("first", "middle", "last")):
            cv2.putText(tile, f"{item} {label}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (0, 0, 0), 3, cv2.LINE_AA)  # fmt: skip
            cv2.putText(tile, f"{item} {label}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (255, 255, 255), 1, cv2.LINE_AA)  # fmt: skip
        centres = np.array([r["centre"] for r in record["rings"]])
        middle = centres.mean(axis=0)
        span = max(float(np.ptp(centres[:, 0])), float(np.ptp(centres[:, 1])), 40.0) + 120.0
        half = int(max(span / 2, 135))
        cx, cy = int(np.clip(middle[0], half, W - half)), int(np.clip(middle[1], half, H - half))
        crop = picks[-1][cy - half * 270 // 480 : cy + half * 270 // 480, cx - half : cx + half]
        tiles.append(cv2.resize(crop, (480, 270), interpolation=cv2.INTER_CUBIC))
        rows.append(np.hstack(tiles))
    target = out or restage.RUN / "G-136" / "contact_sheet.jpg"
    cv2.imwrite(str(target), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])
    return target


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "calibrate":
        for target in rest:
            print(target, json.dumps(calibrate(target)))
    elif command == "sheet":
        print(sheet(rest))
    else:
        item, *videos = rest
        for video in videos:
            result = check(item, video)
            print(item, video, result["answer_kept"], json.dumps(result["numbers"]))
