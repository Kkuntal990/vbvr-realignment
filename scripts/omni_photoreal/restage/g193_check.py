"""G-193 videos checked against their composites: one motorbike into the yellow bay, lot unchanged.

The motorbike of ``draws/<name>.mp4`` is found frame by frame as what differs from the lot with its
five parked vehicles (``design/scene.png``, its tone put back to the scene's wherever Omni
re-lit the ground; the parked vehicles' windows and the motorbike's planned footprint are left
out of the tone fit). The same tracker runs on the composite, so where the draw's motorbike is,
and how large, is compared with what the tracker sees in the composite, and its centre with the
planned one. ``sequence_kept`` is true only if

* in every frame in which the composite has the motorbike (at least half in the picture) the
  tracker sees exactly one vehicle-sized mover;
* its centre is within 45 px of the planned one in at least 95% of the frames in which the
  composite has it whole in the picture;
* its area is within 30% of the composite's in every sampled frame (every fourth: a mover that
  starts large and shrinks, or grows, fails);
* it ends inside the sixth (yellow) bay, near the planned end;
* each of the five parked vehicles matches the composite in the first, middle and last frames
  (the share of the vehicle's planned pixels in which the video differs from the composite);
* nothing else of vehicle size appears anywhere (in more than a few frames).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_check.py G-193/00000 \\
        draw1 draw1.still
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_check.py settle \\
        G-193/00000 draw1 draw2          # writes draws/draw<k>.still.mp4, then checks both
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g193_check.py selftest \\
        G-193/00000
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g193_parking as builder  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

HALF = 0.5  # the tracker works at half the frame's size
DIFF = 70.0  # summed colour difference (3 channels, 0-255 each) from the scene that is "vehicle"
MERGE = 7  # half-size pixels: pieces of one vehicle closer than this are one patch
SIGMA = 30.0  # half-size pixels: the smoothness of the tone fit
MOVER_SHARE = 0.25  # a patch is a mover at this share of the motorbike's full area
OTHER_SHARE = 0.35  # ... and a second vehicle elsewhere at this share
POS_TOL = 45.0  # px: the planned centre
HITS = 0.95  # share of the whole-in-picture frames that must be within POS_TOL
AREA_BAND = 0.30  # the area may differ by this from the composite's, in every sampled frame
SAMPLE_EVERY = 4  # frames between area samples
WHOLE, HALF_IN = 0.9, 0.5  # share of the motorbike in the picture: whole, and the least that counts
ONE_TOL = 0.02  # share of the frames in which the count of movers may differ from one
EXTRA_FRAMES = 3  # frames in which another vehicle-sized change may be seen
PARKED_MATCH = 0.6  # a parked vehicle: 1 - (its planned area in which the video differs) at least
GROW = 16  # px: window round a parked vehicle's box
DISC = 75  # px: round the motorbike's planned centre, left out of the tone fit and window tests


def shrink(image: np.ndarray) -> np.ndarray:
    """A frame at ``HALF`` of its size, float."""
    size = (int(image.shape[1] * HALF), int(image.shape[0] * HALF))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def window_mask(boxes: list[list[int]], grow: int) -> np.ndarray:
    """Half-size mask of the boxes, each grown by ``grow`` px."""
    mask = np.zeros((int(restage.SIZE[1] * HALF), int(restage.SIZE[0] * HALF)), bool)
    for x, y, w, h in boxes:
        x0, y0 = max(int((x - grow) * HALF), 0), max(int((y - grow) * HALF), 0)
        mask[y0 : int((y + h + grow) * HALF) + 1, x0 : int((x + w + grow) * HALF) + 1] = True
    return mask


def disc_mask(centre: list[float], radius: float) -> np.ndarray:
    """Half-size mask of a disc round a full-size point."""
    shape = (int(restage.SIZE[1] * HALF), int(restage.SIZE[0] * HALF))
    mask = np.zeros(shape, np.uint8)
    cv2.circle(mask, (int(centre[0] * HALF), int(centre[1] * HALF)), int(radius * HALF), 1, -1)
    return mask.astype(bool)


def tone_matched(small: np.ndarray, base: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``small`` with its smooth tone put back to ``base``'s, learnt where ``keep`` is set.

    Omni re-lights what it polishes; the gain is the ratio of the two pictures' blurred colours
    over the ground that has no vehicle on it, so a change that is local (a vehicle moved, added
    or lost) is not taken out.
    """
    k = keep[..., None].astype(np.float32)
    weight = cv2.GaussianBlur(k[..., 0], (0, 0), SIGMA)[..., None]
    a = cv2.GaussianBlur(small * k, (0, 0), SIGMA)
    b = cv2.GaussianBlur(base * k, (0, 0), SIGMA)
    gain = np.clip((a + 1e-3) / (b + 1e-3), 0.6, 1.6)
    return small / np.where(weight > 0.02, gain, 1.0)


def changed(small: np.ndarray, base_small: np.ndarray, base_blur: np.ndarray, keep: np.ndarray,
            threshold: float = DIFF) -> np.ndarray:  # fmt: skip
    """Mask (half size) of where a frame differs from the base picture after the tone fit."""
    fixed = tone_matched(small, base_small, keep)
    difference = np.abs(cv2.GaussianBlur(fixed, (0, 0), 1.5) - base_blur).sum(axis=2)
    mask = (difference > threshold).astype(np.uint8)
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def patches(mask: np.ndarray) -> list[tuple[float, np.ndarray]]:
    """(area, centre) in full-size pixels of every patch of a change mask (pieces merged)."""
    merged = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (MERGE, MERGE)))
    count, labels, _, _ = cv2.connectedComponentsWithStats(merged, 8)
    found = []
    for k in range(1, count):
        ys, xs = np.nonzero((labels == k) & (mask > 0))
        if len(xs) >= 6:
            found.append((float(len(xs)) / HALF**2, np.array([xs.mean(), ys.mean()]) / HALF))
    return found


def load(video: Path) -> list[np.ndarray]:
    """The frames of a video at the run's size."""
    return restage.read_frames(video)


class Lot:
    """A sample's composite plan and the pictures the tracker compares against."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.plan = json.loads((folder / "design" / "composite.json").read_text())
        self.scene = shrink(cv2.imread(str(folder / "design" / "scene.png")))
        self.scene_blur = cv2.GaussianBlur(self.scene, (0, 0), 1.5)
        label = cv2.imread(str(folder / "design" / "parked_label.png"), cv2.IMREAD_GRAYSCALE)
        label = cv2.resize(label, self.scene.shape[1::-1], interpolation=cv2.INTER_NEAREST)
        self.planned = [label == k + 1 for k in range(len(self.plan["parked"]))]
        self.boxes = [p["box"] for p in self.plan["parked"]]
        self.parked_windows = window_mask(self.boxes, GROW)
        self.length = float(self.plan["arriving"]["sprite_px"][0])
        self.centres = np.array(self.plan["centres"])
        self.share = (
            np.array(self.plan["visible_area_px"], float) / self.plan["arriving"]["full_area_px"]
        )
        self.bay = self.plan["bays"]["designated_box"]

    def keep(self, k: int) -> np.ndarray:
        """Ground with no vehicle planned on it in frame ``k`` (half size)."""
        free = ~self.parked_windows
        return free & ~disc_mask(self.centres[min(k, len(self.centres) - 1)], DISC)

    def track(self, frames: list[np.ndarray]) -> list[list[tuple[float, np.ndarray]]]:
        """Every patch of every frame (outside the parked vehicles' windows)."""
        out = []
        for k, frame in enumerate(frames[: len(self.centres)]):
            keep = self.keep(k)
            mask = changed(shrink(frame), self.scene, self.scene_blur, keep)
            mask[self.parked_windows] = 0
            out.append(patches(mask))
        return out

    def parked_match(self, frame: np.ndarray, reference: np.ndarray, k: int) -> list[float]:
        """Per parked vehicle: 1 minus the share of its planned pixels (and the ring round it)
        in which the frame differs from the composite's, after the tone fit."""
        base = shrink(reference)
        mask = changed(shrink(frame), base, cv2.GaussianBlur(base, (0, 0), 1.5), self.keep(k))
        out = []
        for box, planned in zip(self.boxes, self.planned):
            window = window_mask([box], GROW) & ~disc_mask(self.centres[k], DISC)
            out.append(
                round(1.0 - float(min((mask[window] > 0).sum() / max(planned.sum(), 1), 1)), 3)
            )
        return out


def judge(frames: list[np.ndarray], folder: Path, composite: list[np.ndarray] | None = None,
          lot: Lot | None = None) -> dict:  # fmt: skip
    """Track and judge the frames of one video against ``folder``'s composite and scene."""
    lot = lot or Lot(folder)
    reference = composite if composite is not None else load(folder / "design" / "composite.mp4")
    wanted = len(lot.centres)
    count = min(len(frames), wanted)
    mine, theirs = lot.track(frames), lot.track(reference)
    # the motorbike as the composite's own tracker sees it, per frame
    target: list[tuple[float, np.ndarray] | None] = []
    for k in range(count):
        near = [p for p in theirs[k] if np.linalg.norm(p[1] - lot.centres[k]) <= 1.5 * lot.length]
        target.append(max(near, key=lambda p: p[0]) if near else None)
    full = float(np.median([t[0] for k, t in enumerate(target) if t and lot.share[k] >= WHOLE]))
    in_picture = [k for k in range(count) if lot.share[k] >= HALF_IN]
    whole = [k for k in range(count) if lot.share[k] >= WHOLE]
    movers, track, miss, ratios, extra, per_ratio = [], [], [], [], 0, {}
    for k in range(count):
        big = [p for p in mine[k] if p[0] >= MOVER_SHARE * full]
        movers.append(len(big))
        near = [p for p in mine[k] if np.linalg.norm(p[1] - lot.centres[k]) <= 1.5 * lot.length]
        pick = max(near, key=lambda p: p[0]) if near else None
        track.append(None if pick is None else [round(float(v), 1) for v in pick[1]])
        elsewhere = [
            p for p in mine[k]
            if np.linalg.norm(p[1] - lot.centres[k]) > 1.5 * lot.length
            and p[0] >= OTHER_SHARE * full
        ]  # fmt: skip
        extra += bool(elsewhere)
        if k in whole:
            miss.append(
                float(np.linalg.norm(pick[1] - lot.centres[k])) if pick is not None else np.inf
            )
            if k % SAMPLE_EVERY == 0 and target[k] is not None:
                ratio = pick[0] / target[k][0] if pick is not None else 0.0
                per_ratio[k] = round(float(ratio), 3)
                ratios.append(ratio)
    not_one = sum(movers[k] != 1 for k in in_picture)
    within = float(np.mean([m <= POS_TOL for m in miss])) if miss else 0.0
    last = track[count - 1] if count else None
    end_planned = float(np.linalg.norm(np.array(last) - lot.centres[-1])) if last else None
    bx, by, bw, bh = lot.bay
    end_in_bay = bool(last and bx <= last[0] <= bx + bw and by <= last[1] <= by + bh)
    ious = {}
    for name, k in (("first", 0), ("middle", count // 2), ("last", count - 1)):
        ious[name] = lot.parked_match(frames[k], reference[k], k)
    flat = [v for per in ious.values() for v in per]
    result = {
        "frames": count,
        "frames_wanted": wanted,
        "mover_area_px_full": round(full, 1),
        "not_exactly_one_frames": int(not_one),
        "in_picture_frames": len(in_picture),
        "within_45px_share": round(within, 3),
        "miss_px_median": round(float(np.median([m for m in miss if np.isfinite(m)])), 1)
        if any(np.isfinite(m) for m in miss) else None,
        "end_from_planned_px": None if end_planned is None else round(end_planned, 1),
        "end_in_sixth_bay": end_in_bay,
        "area_ratio_min": round(float(min(ratios)), 3) if ratios else None,
        "area_ratio_max": round(float(max(ratios)), 3) if ratios else None,
        "area_ratio_median": round(float(np.median(ratios)), 3) if ratios else None,
        "area_ratio_by_frame": per_ratio,
        "extra_vehicle_frames": int(extra),
        "parked_match": ious,
        "parked_match_min": round(min(flat), 3) if flat else None,
        "track": track,
    }  # fmt: skip
    low, high = 1 - AREA_BAND, 1 + AREA_BAND
    failed = [
        name
        for name, ok in (
            ("length", count >= wanted - 2),
            ("one_mover", not_one <= ONE_TOL * max(len(in_picture), 1)),
            ("position", within >= HITS),
            ("size", bool(ratios) and all(low <= r <= high for r in ratios)),
            ("end_in_bay", end_in_bay and end_planned is not None and end_planned <= POS_TOL),
            ("parked", bool(flat) and min(flat) >= PARKED_MATCH),
            ("elsewhere", extra <= EXTRA_FRAMES),
        )
        if not ok
    ]
    result["failed"] = failed
    result["sequence_kept"] = not failed
    return result


# ---- the scene's image-model edit: accepted only if nothing moved
SCENE_DIFF = 50.0  # summed colour difference from the empty lot that is "a vehicle is here"
OVERLAP = 0.9  # a parked vehicle's box and its planned box: intersection over union
MATCHED = 0.3  # ... found by an edge match at least this good
COLOUR_SHIFT = 30.0  # Lab a-b distance a vehicle's colour may move
LINE_KEPT = 0.35  # a painted line keeps this share of its contrast over the ground
LINE_SHIFT = 2.5  # px: the most a line's centre may move
NEW_THING = 1300.0  # px: a change this large in the aisle or the yellow bay is "a vehicle added"
LINES = builder.BAYS + 1  # painted side lines: five white, the two of the yellow bay


def line_profile(image: np.ndarray, kind: str, x: int, vehicles: np.ndarray) -> dict | None:
    """Contrast and centre of a vertical painted line, over the rows where no vehicle is near.

    ``kind`` "white" reads brightness, "yellow" reads yellow-ness ((R+G)/2 - B). The profile
    across the line (15 columns) is the mean over the free rows; the ground is its outer
    columns; the centre is the contrast-weighted mean column.
    """
    if kind == "yellow":
        b, g, r = (image[..., k].astype(np.float32) for k in range(3))
        values = (r + g) / 2 - b
    else:
        values = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    rows = [y for y in range(80, 366) if not vehicles[y, x - 7 : x + 8].any()]
    if len(rows) < 30:
        return None
    profile = values[rows][:, x - 7 : x + 8].mean(axis=0)
    ground = float(np.mean(np.r_[profile[:3], profile[-3:]]))
    excess = np.clip(profile - ground, 0, None)
    if excess.sum() < 1e-3:
        return {"rows": len(rows), "contrast": 0.0, "centre": None}
    columns = np.arange(-7, 8)
    return {"rows": len(rows), "contrast": float(excess.max()),
            "centre": float((excess * columns).sum() / excess.sum())}  # fmt: skip


def sun_of(edit: np.ndarray, empty: np.ndarray, label: np.ndarray, keep: np.ndarray) -> dict:
    """Where the edited scene's shadows fall (unit vector, image axes) and how far (big car, px).

    A shadow is what is darker than the empty lot (tone fit as elsewhere). Each vehicle's shadow
    is read in the ring of 45 px round it, closer to it than to any other vehicle; the direction
    is the mean offset of the shadow's weight from the vehicle's centre, and the reach is how far
    the shadow extends beyond the vehicle along it.
    """
    small_e, small_0 = shrink(edit), shrink(empty)
    fixed = tone_matched(small_e, small_0, keep)
    dark = np.clip(
        cv2.GaussianBlur(small_0.mean(axis=2), (0, 0), 1.5)
        - cv2.GaussianBlur(fixed.mean(axis=2), (0, 0), 1.5) - 6.0, 0, None)  # fmt: skip
    lab = cv2.resize(label, small_e.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    _, nearest = cv2.distanceTransformWithLabels(
        (lab == 0).astype(np.uint8), cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_CCOMP
    )
    near_d = cv2.distanceTransform((lab == 0).astype(np.uint8), cv2.DIST_L2, 3)
    total, reaches = np.zeros(2), []
    for k in range(1, int(lab.max()) + 1):
        ys, xs = np.nonzero(lab == k)
        centre = np.array([xs.mean(), ys.mean()])
        own = nearest[int(ys.mean()), int(xs.mean())]
        ring = (nearest == own) & (near_d > 0) & (near_d <= 45 * HALF)
        wy, wx = np.nonzero(ring)
        w = dark[ring]
        if w.sum() < 1e-3:
            continue
        offset = np.array([(wx * w).sum(), (wy * w).sum()]) / w.sum() - centre
        total += offset * w.sum()
        direction = offset / (np.linalg.norm(offset) + 1e-6)
        far = (dark[ring] > 25) & True
        if far.any() and len(xs) > 4000 * HALF**2 * 0.5:  # a big car
            beyond = (np.stack([wx[far], wy[far]], 1) - centre) @ direction
            vehicle = (np.stack([xs, ys], 1) - centre) @ direction
            reaches.append(float((beyond.max() - vehicle.max()) / HALF))
    unit = total / (np.linalg.norm(total) + 1e-6)
    return {"sun": [round(float(v), 4) for v in unit],
            "reach_big_px": round(float(np.median(reaches)), 1) if reaches else None}  # fmt: skip


def edges(image: np.ndarray) -> np.ndarray:
    """Edge strength of a picture (blurred gradient magnitude): kept when a scene is re-lit."""
    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.2)
    return np.hypot(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))


def box_match(own: np.ndarray, edit: np.ndarray, box: list[int]) -> dict:
    """Where a pasted vehicle's box is in the edited scene: found by matching its edge picture.

    The pasted vehicle's edges (box grown by 4 px) are searched for in the edited scene within
    14 px and at scales 0.94 to 1.06; the matched box is the planned box moved and scaled by the
    best match. ``overlap`` is the intersection over union of the planned and matched boxes.
    """
    x, y, w, h = box
    pad, reach = 4, 14
    template = edges(own)[y - pad : y + h + pad, x - pad : x + w + pad]
    area = edges(edit)[y - pad - reach : y + h + pad + reach, x - pad - reach : x + w + pad + reach]
    best = (-1.0, 0.0, 0.0, 1.0)
    for scale in (0.94, 0.97, 1.0, 1.03, 1.06):
        size = (int(round(template.shape[1] * scale)), int(round(template.shape[0] * scale)))
        scaled = cv2.resize(template, size, interpolation=cv2.INTER_AREA)
        result = cv2.matchTemplate(area, scaled, cv2.TM_CCOEFF_NORMED)
        _, score, _, at = cv2.minMaxLoc(result)
        if score > best[0]:
            # centre of the matched template, relative to the planned box's centre
            best = (score, at[0] + size[0] / 2 - area.shape[1] / 2,
                    at[1] + size[1] / 2 - area.shape[0] / 2, scale)  # fmt: skip
    score, dx, dy, scale = best
    mw, mh = w * scale, h * scale
    overlap_w = max(min(w / 2, dx + mw / 2) - max(-w / 2, dx - mw / 2), 0.0)
    overlap_h = max(min(h / 2, dy + mh / 2) - max(-h / 2, dy - mh / 2), 0.0)
    inter = overlap_w * overlap_h
    return {"overlap": inter / (w * h + mw * mh - inter), "match": score,
            "shift_px": [round(dx, 1), round(dy, 1)], "scale": scale}  # fmt: skip


def scene_report(folder: Path, edit: np.ndarray) -> dict:
    """Did the edited scene keep every parked vehicle, painted line and empty place?"""
    design = folder / "design"
    own = cv2.imread(str(design / "scene_own.png"))
    empty = cv2.imread(str(design / "empty.png"))
    saved = json.loads((design / "scene.json").read_text())
    vehicles = cv2.imread(str(design / "parked_label.png"), cv2.IMREAD_GRAYSCALE)
    boxes = [p["box"] for p in saved["parked"]]
    windows = window_mask(boxes, 34)
    keep = ~windows
    small_0 = shrink(empty)
    blur_0 = cv2.GaussianBlur(small_0, (0, 0), 1.5)
    mask_edit = changed(shrink(edit), small_0, blur_0, keep, SCENE_DIFF)
    mask_own = changed(shrink(own), small_0, blur_0, keep, SCENE_DIFF)
    lab = cv2.resize(vehicles, small_0.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    lab_edit = cv2.cvtColor(shrink(edit).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_own = cv2.cvtColor(shrink(own).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    report: dict = {"vehicles": [], "lines": [], "ok": True}
    for k, entry in enumerate(saved["parked"]):
        planned = cv2.dilate((lab == k + 1).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        core = cv2.erode((lab == k + 1).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        # the vehicle as the pasted scene shows it (a grey roof on grey tarmac is partly missed
        # whatever is done): how much of that is still there in the edited scene
        seen = planned & (mask_own > 0)
        recall = float((seen & (mask_edit > 0)).sum() / max(seen.sum(), 1))
        shift = float(np.hypot(*(lab_edit[core][:, 1:].mean(0) - lab_own[core][:, 1:].mean(0))))
        found = box_match(own, edit, entry["box"])
        mine = found["overlap"]
        good = mine >= OVERLAP and found["match"] >= MATCHED and shift <= COLOUR_SHIFT
        report["vehicles"].append({
            "bay": entry["bay"], "model": entry["model"], "overlap": round(mine, 3),
            "edge_match": round(found["match"], 3), "shift_px": found["shift_px"],
            "scale": found["scale"], "mask_recall": round(recall, 3),
            "colour_shift_ab": round(shift, 1), "ok": bool(good),
        })  # fmt: skip
        report["ok"] &= good
    near = cv2.dilate((vehicles > 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    for k in range(LINES):
        kind = "yellow" if k >= LINES - 2 else "white"
        x = int(builder.ROW_X0 + k * builder.BAY_W)
        a, b = line_profile(own, kind, x, near), line_profile(edit, kind, x, near)
        good = bool(a and b and b["contrast"] >= LINE_KEPT * a["contrast"] and a["contrast"] > 0
                    and a["centre"] is not None and b["centre"] is not None
                    and abs(b["centre"] - a["centre"]) <= LINE_SHIFT)  # fmt: skip
        report["lines"].append({"x": x, "kind": kind, "pasted": a, "edited": b, "ok": good})
        report["ok"] &= good
    # the yellow bay's back line (horizontal): yellow-ness on it over the rows just above it
    bx, by, bw, _ = builder.bay_box(builder.BAYS - 1)
    columns = slice(int(bx) + 12, int(bx + bw) - 12)

    def back_contrast(image: np.ndarray) -> float:
        b, g, r = (image[..., k].astype(np.float32) for k in range(3))
        yellowness = (r + g) / 2 - b
        return float(yellowness[int(by) - 3 : int(by) + 4, columns].mean()
                     - yellowness[int(by) - 14 : int(by) - 8, columns].mean())  # fmt: skip

    back = [back_contrast(own), back_contrast(edit)]
    back_ok = back[0] > 0 and back[1] >= LINE_KEPT * back[0]
    report["yellow_back_line"] = {"pasted": round(back[0], 1), "edited": round(back[1], 1),
                                  "ok": bool(back_ok)}  # fmt: skip
    report["ok"] &= bool(back_ok)
    # empty places: the aisle and the yellow bay (a bike is about 3600 px, so a change a third of
    # that is a vehicle; a shadow or a re-rendered texture is smaller). The changes elsewhere
    # (kerb, hedge and wall strip, the margins) are only reported: the edit re-draws that ground.
    aisle = np.zeros(mask_edit.shape, bool)
    aisle[int(400 * HALF) :] = True
    bay = np.zeros(mask_edit.shape, bool)
    bay[
        int((by + 6) * HALF) : int((by + 294) * HALF),
        int((bx + 6) * HALF) : int((bx + bw - 6) * HALF),
    ] = True
    outside = mask_edit.copy()
    outside[windows & ~aisle & ~bay] = 0
    big = {
        name: max([a for a, _ in patches(outside * region)] or [0.0])
        for name, region in (("aisle", aisle), ("yellow_bay", bay), ("elsewhere", ~aisle & ~bay))
    }
    report["empty"] = {f"{k}_largest_change_px": round(v) for k, v in big.items()}
    report["empty"]["ok"] = bool(big["aisle"] < NEW_THING and big["yellow_bay"] < NEW_THING)
    report["ok"] &= report["empty"]["ok"]
    report["ground_gain"] = round(float(
        np.clip(shrink(edit).mean(axis=2)[keep].mean() / shrink(empty).mean(axis=2)[keep].mean(),
                0.85, 1.25)), 3)  # fmt: skip
    report["shadows"] = sun_of(edit, empty, vehicles, keep)
    return report


def accept_scene(sample: str) -> dict:
    """Judge ``design/scene_edit1..3.png`` in turn; the first accepted becomes ``scene.png``.

    ``scene.json`` records the outcome (and, if accepted, the shadow direction and reach read
    off the edited scene, so the motorbike's shadow and shading match it). If none of the tries
    made so far is accepted the built scene stays; after the third it is final.
    """
    folder = restage.item_dir(f"{builder.FAMILY}/{sample}")
    design = folder / "design"
    saved = json.loads((design / "scene.json").read_text())
    saved.pop("edit_done", None)
    saved.update(scene="own")
    tries = []
    for number in range(1, builder.TRIES + 1):
        path = design / f"scene_edit{number}.png"
        if not path.exists():
            break
        report = {"try": number, **scene_report(folder, cv2.imread(str(path)))}
        tries.append(report)
        if report["ok"] and sample in builder.PASTED_AFTER_ALL:
            saved["edit_note"] = builder.PASTED_AFTER_ALL[sample]  # accepted, but not used
            tries[-1]["kept_out"] = saved["edit_note"]
            break
        if report["ok"]:
            shutil.copy(path, design / "scene.png")
            reach = report["shadows"]["reach_big_px"] or builder.REACH["large"]
            saved.update(
                scene="edited", sun=report["shadows"]["sun"],
                gain=round(saved["gain"] * report["ground_gain"], 4),
                reach={"large": reach, "medium": round(reach * 0.77, 1),
                       "small": round(reach * 0.62, 1)},
            )  # fmt: skip
            break
    saved["edit"] = tries
    if saved["scene"] != "edited":
        if len(tries) >= builder.TRIES or "edit_note" in saved:
            saved["edit_done"] = True
        shutil.copy(design / "scene_own.png", design / "scene.png")
    (design / "scene.json").write_text(json.dumps(saved, indent=1))
    return saved


def check(item: str, name: str) -> dict:
    """Judge ``draws/<name>.mp4`` and write ``draws/<name>.check.json``."""
    folder = restage.item_dir(item)
    result = judge(load(folder / "draws" / f"{name}.mp4"), folder)
    result = {"item": item, "draw": name, **result}
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


def summary(r: dict) -> dict:
    """The check's key numbers, without the long per-frame lists."""
    drop = ("track", "area_ratio_by_frame", "parked_match")
    return {k: v for k, v in r.items() if k not in drop}


def settle(item: str, draws: list[str]) -> None:
    """Write ``draws/<name>.still.mp4`` (what is still taken from the composite) and check both."""
    folder = restage.item_dir(item)
    for name in draws:
        out = folder / "draws" / f"{name}.still.mp4"
        stray = restage.keep_still(folder / "draws" / f"{name}.mp4",
                                   folder / "design" / "composite.mp4", out)  # fmt: skip
        print(item, name, "settled", stray)
        for each in (name, f"{name}.still"):
            print(item, each, summary(check(item, each)))


def selftest(item: str) -> None:
    """The composite must pass; deliberately wrong videos built from it must fail."""
    folder = restage.item_dir(item)
    lot = Lot(folder)
    plan = lot.plan
    composite = load(folder / "design" / "composite.mp4")
    scene = cv2.imread(str(folder / "design" / "scene.png"))
    empty = cv2.imread(str(folder / "design" / "empty.png"))
    sun, gain = tuple(plan["light_unit"]), plan["gain"]
    sprite = builder.sprite_of(plan["arriving"]["model"])
    centres, headings = lot.centres, np.array(plan["headings"])
    count = len(composite)
    side = plan["arriving"]["side"]
    path = builder.drive_path(side, lot.length)
    drive = builder.plan_drive(path)
    cases: dict[str, list[np.ndarray]] = {"composite (must pass)": composite}

    def sized(scales: np.ndarray) -> list[np.ndarray]:
        return builder.render(scene, sprite, centres, headings, sun, gain, scales=scales)[0]

    cases["motorbike 1.5x larger"] = sized(np.full(count, 1.5))
    cases["starts 1.6x and shrinks"] = sized(np.linspace(1.6, 1.0, count))
    cases["starts small and grows 1.5x"] = sized(np.linspace(1.0, 1.5, count))
    car = builder.sprite_of("small_white")
    cases["a small car arrives instead"] = builder.render(
        scene, car, centres, headings, sun, gain, reach=builder.REACH["medium"])[0]  # fmt: skip
    near, near_head, _ = builder.positions(path, drive, count, limit=0.55 * path["lane"])
    cases["stops in the aisle"] = builder.render(scene, sprite, near, near_head, sun, gain)[0]
    cases["delayed 0.6 s"] = [composite[0]] * 14 + composite[: count - 14]
    cases["no motorbike"] = [composite[0]] * count
    k = 3  # the second big car (bay 4)
    x, y, w, h = lot.boxes[k]
    removed = []
    for frame in composite:
        frame = frame.copy()
        frame[y - 20 : y + h + 20, x - 20 : x + w + 20] = empty[
            y - 20 : y + h + 20, x - 20 : x + w + 20
        ]
        removed.append(frame)
    cases["parked big car removed"] = removed
    other = "left" if side == "right" else "right"
    other_sprite = builder.sprite_of(
        "rider_b" if plan["arriving"]["model"] == "rider_a" else "rider_a"
    )
    other_path = builder.drive_path(other, float(other_sprite["alpha"].shape[1]))
    c2, h2, _ = builder.positions(other_path, builder.plan_drive(other_path), count)
    second = builder.render(scene, other_sprite, c2, h2, sun, gain)[0]
    cases["a second motorbike"] = [
        np.where((np.abs(a.astype(np.int16) - scene) > 12).any(axis=2, keepdims=True), a, b)
        for a, b in zip(second, composite)
    ]
    for label, frames in cases.items():
        r = judge(frames, folder, composite, lot)
        print(
            f"{label:30s} kept={r['sequence_kept']!s:5s} failed={r['failed']} "
            f"within={r['within_45px_share']} ratio={r['area_ratio_min']}..{r['area_ratio_max']} "
            f"end={r['end_from_planned_px']} bay={r['end_in_sixth_bay']} "
            f"match_min={r['parked_match_min']} extra={r['extra_vehicle_frames']}"
        )


if __name__ == "__main__":
    if sys.argv[1] == "scene":
        for sample in sys.argv[2:] or builder.SAMPLES:
            result = accept_scene(sample)
            print(
                sample,
                result["scene"],
                json.dumps(result["edit"], indent=1)
                if "-v" in sys.argv
                else [
                    (t["try"], t["ok"], [v["overlap"] for v in t["vehicles"]])
                    for t in result["edit"]
                ],
            )
    elif sys.argv[1] == "selftest":
        selftest(sys.argv[2])
    elif sys.argv[1] == "settle":
        settle(sys.argv[2], sys.argv[3:])
    else:
        for each in sys.argv[2:]:
            print(sys.argv[1], each, summary(check(sys.argv[1], each)))
