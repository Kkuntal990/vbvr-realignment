"""G-222 ringed videos checked against their composite: pumpkins still, one ring on the point.

A ringed video (``draws/<name>.mp4``, made by ``g222_pumpkins.py ring <draw>``: an Omni draw, or
the still scene, with the ring drawn on top) is measured against ``design/composite.json`` and the
composite's first frame (``design/first.png``, the scene without the ring). ``point_kept`` is true
only if every one of these holds:

* ``pumpkins``: in every sampled frame each pumpkin is where the composite has it: its outline's
  texture, matched against the composite's first frame (ring area left out), sits within
  ``SHIFT_PX`` of its place (correlation at least ``CORRELATION``), and the two touching ones keep
  their separation along their axis within ``SEPARATION_PX`` (so they still touch);
* ``ring_place``: once drawn, the ring is one ring: a single connected mark, its fitted centre
  within ``CENTRE_PX`` of the composite's contact point and its radius within ``RADIUS_PX`` of
  the planned one, in every sampled frame from the end of the stroke on;
* ``ring_stroke``: it appears as a stroke that grows, not all at once, at the planned time: no ring
  before the planned start (``START_SLACK`` frames), a first mark within ``START_SLACK`` frames of
  it near the top, at least ``GROW_FRAMES`` frames in which it is between a tenth and nine tenths
  round, no frame-to-frame jump above ``JUMP``, and a full turn at the end;
* ``no_other_red``: no other ring-like red-and-white mark anywhere else in any frame;
* ``nothing_else``: nothing else changes by more than a breeze could explain: outside the pumpkins
  and the ring (tone-matched, so a wavering daylight is not a change) at most ``CHANGED_SHARE`` of
  the picture differs strongly from the composite and no round solid pumpkin-sized blob appears;
  inside each pumpkin the mean change stays under ``INSIDE_CHANGE``.

``calibrate`` writes the ringed still (it must pass) and deliberately wrong videos (each must
fail): the ring 30 px off the point, the ring round the gap beside the third pumpkin (or beside
the pair, where the sample has no third), a pumpkin shifted 20 px from the middle of the clip, two
rings, the whole ring appearing at once, and the ring a second late.

Run from the worktree root:

    export PYTHONPATH=src
    .venv/bin/python scripts/omni_photoreal/restage/g222_check.py check G-222/00000 draw1.ring
    .venv/bin/python scripts/omni_photoreal/restage/g222_check.py calibrate G-222/00000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g222_pumpkins as build  # noqa: E402

from think_gen.omni_photoreal import prepare, restage  # noqa: E402

W, H, FPS = build.W, build.H, build.FPS
SHIFT_PX = 4.0  # a pumpkin's place, against the composite's
CORRELATION = 0.4  # texture correlation at that place (a re-textured pumpkin still scores well)
SEPARATION_PX = 4.0  # the touching pair's separation along its axis (they overlap by 1.5)
CENTRE_PX = 5.0  # the ring's centre, from the contact point
RADIUS_PX = 5.0  # the ring's radius, from the planned one
START_SLACK = 3  # frames: the stroke starts this close to the planned frame
GROW_FRAMES = 8  # frames in which the ring is between 10% and 90% round
JUMP = 0.30  # largest share of the turn that may appear between two consecutive frames
OTHER_RED_PX = 25  # ring-like pixels away from the ring that make "another mark"
CHANGED_SHARE = 0.12  # share of the rest of the picture that may differ strongly (sum > 90)
INSIDE_CHANGE = 60.0  # mean tone-matched change inside a pumpkin (sum of the three channels)
EVERY = 4  # pumpkin and background tests look at every 4th frame (and the last)
BINS = 72  # the ring's turn is read in 5-degree bins


def ring_marks(frame: np.ndarray, baseline: np.ndarray | None = None) -> np.ndarray:
    """Ring-like pixels of a frame: pure strong red next to white, not already in the composite.

    The ring is a saturated red stroke (blue and green low) with a fine white edge; an orange or
    pink skin is not red enough, a red leaf has no white beside it, and what the composite's own
    first frame has of that kind (``baseline``, grown a little) is not new.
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


def turn_covered(marks: np.ndarray, contact: tuple[float, float], radius: float) -> tuple:
    """Share of the turn (5-degree bins) with ring pixels near the planned ring, and the bins."""
    ys, xs = np.nonzero(marks)
    dx, dy = xs - contact[0], ys - contact[1]
    near = np.abs(np.hypot(dx, dy) - radius) <= 6
    angle = (np.degrees(np.arctan2(dy[near], dx[near])) + 360.0) % 360.0
    counts = np.bincount((angle // (360 / BINS)).astype(int) % BINS, minlength=BINS)
    covered = counts >= 3
    return float(covered.mean()), covered


YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def disc(shape: tuple, centre: tuple[float, float], radius: float) -> np.ndarray:
    """Boolean disc (the picture's size)."""
    return np.hypot(XX - centre[0], YY - centre[1]) <= radius


def check(item: str, name: str, folder: str = "draws") -> dict:
    """Measure ``<folder>/<name>.mp4`` against ``design/composite.json``; write ``.check.json``."""
    root = restage.item_dir(item)
    report = json.loads((root / "design" / "composite.json").read_text())
    reference = cv2.imread(str(root / "design" / "first.png"))
    frames = restage.read_frames(root / folder / f"{name}.mp4")
    ring = report["ring"]
    contact = tuple(report["contact"])
    radius, start, end = ring["radius_px"], ring["start_frame"], ring["end_frame"]
    masks = []
    for pumpkin in report["pumpkins"]:
        mask = np.zeros((H, W), np.uint8)
        cv2.fillPoly(mask, [np.round(np.array(pumpkin["polygon"])).astype(np.int32)], 1)
        masks.append(mask.astype(bool))
    i, j = report["touch"]
    axis = np.array(report["pumpkins"][j]["centre"]) - np.array(report["pumpkins"][i]["centre"])
    axis /= np.linalg.norm(axis)
    baseline = cv2.dilate(ring_marks(reference).astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    ring_zone = disc((H, W), contact, radius + 12)
    busy = np.zeros((H, W), bool)
    for mask in masks:
        busy |= cv2.dilate(mask.astype(np.uint8), np.ones((61, 61), np.uint8)) > 0
    outside = ~(busy | ring_zone)
    count = len(frames)

    # ---- ring: every frame
    cover, other_red, fits = [], [], {}
    near_ring = disc((H, W), contact, radius + 10)
    search = disc((H, W), contact, radius + 40)
    for k, frame in enumerate(frames):
        everywhere = ring_marks(frame)
        marks = everywhere & search  # the ring is read where it should be, the rest is "other"
        share, bins = turn_covered(marks, contact, radius)
        cover.append(share)
        other_red.append(int((everywhere & ~baseline & ~near_ring).sum()))
        if k >= end + 3 and (k - end) % 6 == 0 or k == count - 1:
            grown = cv2.dilate(marks.astype(np.uint8), np.ones((5, 5), np.uint8))
            pieces, labels, stats, _ = cv2.connectedComponentsWithStats(grown, 8)
            big = [m for m in range(1, pieces) if stats[m, 4] >= 150]
            ys, xs = np.nonzero(marks)
            if len(xs) >= 20:
                cx, cy, r = circle_fit(xs.astype(float), ys.astype(float))
            else:
                cx = cy = r = float("nan")
            fits[k] = {"pieces": len(big), "centre": [round(cx, 1), round(cy, 1)],
                       "radius": round(r, 1)}  # fmt: skip
    cover = np.array(cover)
    before = cover[: max(start - START_SLACK, 0)]
    first_seen = int(np.argmax(cover > 0.04)) if (cover > 0.04).any() else -1
    growing = int(((cover > 0.1) & (cover < 0.9)).sum())
    jump = float(np.max(np.diff(cover))) if count > 1 else 0.0
    middle = float(cover[min(start + int(0.5 * (end - start)), count - 1)])
    stroke_ok = (
        (before.size == 0 or float(before.max()) <= 0.04)
        and first_seen >= 0
        and abs(first_seen - start) <= START_SLACK
    )
    stroke_ok = bool(
        stroke_ok and growing >= GROW_FRAMES and jump <= JUMP and float(cover[-1]) >= 0.95
        and 0.2 <= middle <= 0.8
    )  # fmt: skip
    place_rows = []
    for k, fit in sorted(fits.items()):
        distance = float(np.hypot(fit["centre"][0] - contact[0], fit["centre"][1] - contact[1]))
        good = (
            fit["pieces"] == 1
            and not np.isnan(distance)
            and distance <= CENTRE_PX
            and abs(fit["radius"] - radius) <= RADIUS_PX
        )
        place_rows.append(
            {"frame": k, **fit, "centre_off_px": round(distance, 1), "ok": bool(good)}
        )
    place_ok = bool(place_rows) and all(row["ok"] for row in place_rows)
    other_ok = bool(max(other_red) <= OTHER_RED_PX)

    # ---- pumpkins and the rest: sampled frames
    sampled = sorted(set(range(0, count, EVERY)) | {count - 1})
    shifts = {k: [] for k in range(len(masks))}
    scores = {k: [] for k in range(len(masks))}
    axis_shift, changed, inside = [], [], []
    for k in sampled:
        toned = build.tone_matched(frames[k], reference, outside)
        as_image = np.clip(toned, 0, 255).astype(np.uint8)
        found = []
        for n, mask in enumerate(masks):
            dx, dy, score = build.registered(reference, as_image, mask & ~ring_zone)
            shifts[n].append(float(np.hypot(dx, dy)))
            scores[n].append(score)
            found.append(np.array([dx, dy]))
        axis_shift.append(float((found[j] - found[i]) @ axis))
        difference = np.abs(toned - reference.astype(np.float32)).sum(2)
        smooth = cv2.GaussianBlur(difference, (0, 0), 3)
        changed.append(float((smooth[outside] > 90).mean()))
        for mask in masks:
            core = cv2.erode(mask.astype(np.uint8), np.ones((21, 21), np.uint8)) > 0
            inside.append(float(difference[core & ~ring_zone].mean()))
        lump = build.lump_of_change(difference, busy | ring_zone)
        if lump["area"]:
            changed[-1] = max(changed[-1], 1.0)
    pumpkin_ok = bool(
        all(max(v) <= SHIFT_PX for v in shifts.values())
        and all(min(v) >= CORRELATION for v in scores.values())
        and max(abs(v) for v in axis_shift) <= SEPARATION_PX
    )  # fmt: skip
    rest_ok = bool(max(changed) <= CHANGED_SHARE and max(inside) <= INSIDE_CHANGE)
    result = {
        "item": item, "video": name, "frames": count,
        "point_kept": bool(pumpkin_ok and place_ok and stroke_ok and other_ok and rest_ok),
        "pumpkins_kept": pumpkin_ok, "ring_in_place": place_ok, "ring_stroke_ok": stroke_ok,
        "no_other_red": other_ok, "nothing_else_changed": rest_ok,
        "numbers": {
            "pumpkin_shift_px_max": [round(max(v), 2) for v in shifts.values()],
            "pumpkin_correlation_min": [round(min(v), 2) for v in scores.values()],
            "touching_separation_change_px_max": round(max(abs(v) for v in axis_shift), 2),
            "ring_first_frame": first_seen, "ring_planned_start_frame": start,
            "ring_frames_growing": growing, "ring_max_jump": round(jump, 3),
            "ring_cover_at_middle": round(middle, 2), "ring_cover_last": round(float(cover[-1]), 2),
            "ring_before_start_max": round(float(before.max()) if before.size else 0.0, 3),
            "ring_centre_off_px_max": max((r["centre_off_px"] for r in place_rows), default=None),
            "ring_pieces_last": fits.get(count - 1, {}).get("pieces"),
            "ring_radius_last": fits.get(count - 1, {}).get("radius"),
            "other_red_px_max": int(max(other_red)),
            "outside_changed_share_max": round(max(changed), 4),
            "inside_change_max": round(max(inside), 1),
        },
        "ring_fits": place_rows,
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
    report = json.loads((root / "design" / "composite.json").read_text())
    base = restage.read_frames(root / "design" / "composite.mp4")
    contact = np.array(report["contact"])
    count = len(base)
    centres = [np.array(p["centre"]) for p in report["pumpkins"]]
    i, j = report["touch"]
    third = report["third"]
    results = {}

    def ringed(frames: list, centre: tuple, when: callable = build.ring_progress) -> list:
        return [build.draw_ring(f, centre, when(k)) for k, f in enumerate(frames)]

    clean = ringed(base, tuple(contact))
    # the same stills as videos are written without re-encoding differences by going through mp4
    cases: dict[str, list] = {"composite": clean}
    offset = contact + np.array([30.0, 0.0])
    cases["ring_30px_off"] = ringed(base, tuple(offset))
    if third is not None:
        gap = (
            centres[third]
            + centres[
                i
                if np.linalg.norm(centres[third] - centres[i])
                < np.linalg.norm(centres[third] - centres[j])
                else j
            ]
        ) / 2
    else:  # no third pumpkin: the ground beside the contact, 70 px off the pair's axis
        along = (centres[j] - centres[i]) / np.linalg.norm(centres[j] - centres[i])
        gap = contact + np.array([-along[1], along[0]]) * 70.0
    cases["ring_round_gap"] = ringed(base, tuple(gap))
    twice = ringed(base, tuple(contact))
    cases["two_rings"] = [build.draw_ring(f, tuple(gap), build.ring_progress(k))
                          for k, f in enumerate(twice)]  # fmt: skip
    cases["ring_at_once"] = ringed(
        base, tuple(contact), lambda k: 1.0 if k >= report["ring"]["start_frame"] else 0.0
    )
    cases["ring_a_second_late"] = ringed(base, tuple(contact),
                                         lambda k: build.ring_progress(k - FPS))  # fmt: skip
    # a pumpkin shifted 20 px from the middle of the clip (the third one if there is one)
    moved = third if third is not None else j
    polygon = np.round(np.array(report["pumpkins"][moved]["polygon"])).astype(np.int32)
    mask = np.zeros((H, W), np.uint8)
    cv2.fillPoly(mask, [polygon], 255)
    hole = cv2.inpaint(base[0], cv2.dilate(mask, np.ones((9, 9), np.uint8)), 6, cv2.INPAINT_TELEA)
    push = np.float32([[1, 0, 20], [0, 1, 0]])
    slid = cv2.warpAffine(base[0], push, (W, H), flags=cv2.INTER_LINEAR)
    slid_mask = cv2.warpAffine(mask, push, (W, H)).astype(np.float32)[..., None] / 255
    shifted_frame = (hole * (1 - slid_mask) + slid * slid_mask).astype(np.uint8)
    cases["pumpkin_shifted_20px"] = [
        build.draw_ring(shifted_frame if k >= count // 2 else base[k], tuple(contact),
                        build.ring_progress(k))
        for k in range(count)
    ]  # fmt: skip
    for case, frames in cases.items():
        write(frames, root, case)
        results[case] = check(item, case, "calibration")
    verdict = {
        case: {"point_kept": r["point_kept"],
               "failed": [k for k in ("pumpkins_kept", "ring_in_place", "ring_stroke_ok",
                                      "no_other_red", "nothing_else_changed") if not r[k]]}
        for case, r in results.items()
    }  # fmt: skip
    verdict["calibrated"] = bool(
        verdict["composite"]["point_kept"]
        and not any(v["point_kept"] for case, v in verdict.items()
                    if case not in ("composite", "calibrated"))
    )  # fmt: skip
    (root / "calibration" / "calibration.json").write_text(json.dumps(verdict, indent=1))
    return verdict


if __name__ == "__main__":
    command, item, *rest = sys.argv[1:]
    if command == "calibrate":
        print(item, json.dumps(calibrate(item)))
    else:
        for video in rest:
            result = check(item, video)
            print(item, video, result["point_kept"], json.dumps(result["numbers"]))
