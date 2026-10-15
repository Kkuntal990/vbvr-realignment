"""G-135 videos checked against their composite: six parked vehicles still, one ring on the answer.

A ringed video (``draws/<name>.mp4``, made by ``g135_lot.py ring <draw>``: an Omni draw, or the
still scene, with the ring drawn on top) is measured against ``design/composite.json``, the empty
painted lot (``design/empty.png``) and the composite. ``kept`` is true only if every one of
these holds:

* ``vehicles_stable``: in EVERY frame each of the six vehicles is found where the composite has
  it. A vehicle is what differs from the empty lot (tone-matched, so a wavering daylight is not
  a change) inside its window (its box grown by ``GROW`` px, the ring's band cut out); the same
  estimator runs on the composite, and in every frame each edge of the vehicle's box is within
  ``EDGE_PX`` of the composite's and its area within ``AREA_BAND`` of the composite's. A vehicle
  that grows, shrinks, moves, vanishes or is redrawn bigger fails; in every fourth frame the
  vehicle's own pixels must also still match the composite's (``TEXTURE``) and the ground
  round its footprint (its halo, the answer's inside the ring) must not have changed
  (``HALO_MAX``: a vehicle that grew or moved covers it);
* ``nothing_else``: no other vehicle-sized change from the composite anywhere on the lot
  (outside the six windows, the ring's band and the kerb strip) in more than ``EXTRA_FRAMES``
  frames;
* ``size_order``: the sizes hold as built (composite.json: in each kind small < big < bigger,
  the answer exactly the row's big size, each same-kind decoy at least 15% off it) and as the
  video shows them (each vehicle's built length scaled by how long its box is in the video
  against the composite's: every same-kind pair stays ordered like the built one, and the
  answer's stays within 12% of the row's big);
* ``ring_in_place``: from the end of the stroke on, the ring is one connected piece lying on
  the planned path (at least 90% of its pixels within ``PATH_PX`` of it, at least 95% of the
  path covered); the planned ring encloses the answer vehicle whole and no other vehicle;
* ``ring_stroke``: it appears as a stroke that grows, not at once, at the planned time (none
  before the planned start, a first mark within ``START_SLACK`` frames of it, at least
  ``GROW_FRAMES`` frames between a tenth and nine tenths round, no jump above ``JUMP``, a full
  turn at the end);
* ``no_other_red``: no other ring-like red-and-white mark anywhere else, in any frame.

Run from the worktree root:

    export PYTHONPATH=src
    .venv/bin/python scripts/omni_photoreal/restage/g135_check.py scene           # image edits
    .venv/bin/python scripts/omni_photoreal/restage/g135_check.py G-135/00000 still.ring draw1.ring
    .venv/bin/python scripts/omni_photoreal/restage/g135_check.py selftest G-135/00000
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g135_lot as builder  # noqa: E402
import g193_check as base  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

W, H, FPS = builder.W, builder.H, builder.FPS
HALF = base.HALF
GROW = 24  # px: window round a vehicle (its shadow and a vehicle grown by up to ~15% fit in it;
# the neighbours' windows stay apart: vehicles are 58 px from each other)
EDGE_PX = 12.0  # an edge of a vehicle's box may differ from the composite's by this
AREA_BAND = (0.80, 1.25)  # the vehicle's changed area, against the composite's
TEXTURE = 0.60  # share of a vehicle's own pixels that must still match the composite
SPECK = 8  # half-size px: smaller pieces inside a window are not part of a vehicle
OTHER_PX = 1200.0  # px: a change this large outside the windows is "something else"
EXTRA_FRAMES = 3
KERB_PX = 62  # rows above this are the kerb or planting strip (left out of "nothing else")
ZONE_PX = 10.0  # the ring's band (half width) cut out of the vehicle tests
INSIDE_PX = 12.0  # the answer vehicle is measured inside the ring, this far in from its centre line
LENGTH_GAP = 0.15  # a same-kind decoy's length differs from the row's big by at least this
MEASURED_GAP = 0.03  # a measured length is "larger" by at least this
MEASURED_ANSWER = 0.12  # the answer's measured length against the row's big
PATH_PX = 3.5  # a ring pixel lies within this of the planned path
ON_PATH, PATH_COVER = 0.90, 0.95
START_SLACK, GROW_FRAMES, JUMP = 3, 8, 0.30
OTHER_RED_PX = 25
EVERY = 4  # texture and halo tests: every fourth frame (and the last)
HALO_PX = 3  # half-size px: a vehicle's footprint is grown by this for its halo
HALO_MAX = 0.03  # share of a halo that may differ from the composite's (the Omni draws: 0.000)
ENCLOSE = 0.995  # share of the answer inside the planned ring (and at most 1 - this of another)


# ---- the ring in a frame
def ring_marks(frame: np.ndarray, baseline: np.ndarray | None = None) -> np.ndarray:
    """Ring-like pixels of a frame: pure strong red next to white, not already in the composite."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 7) | (hsv[..., 0] >= 173)) & (hsv[..., 1] >= 160) & (hsv[..., 2] >= 140)
    red &= (frame[..., 0] <= 115) & (frame[..., 1] <= 115)
    white = ((hsv[..., 1] < 100) & (hsv[..., 2] > 195)).astype(np.uint8)
    marks = red & (cv2.dilate(white, np.ones((5, 5), np.uint8)) > 0)
    return marks if baseline is None else marks & ~baseline


class Lot:
    """A sample's composite plan and the pictures the tracker compares against."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.plan = json.loads((folder / "design" / "composite.json").read_text())
        self.vehicles = self.plan["vehicles"]
        self.boxes = [v["box"] for v in self.vehicles]
        self.empty = base.shrink(cv2.imread(str(folder / "design" / "empty.png")))
        self.empty_blur = cv2.GaussianBlur(self.empty, (0, 0), 1.5)
        label = cv2.imread(str(folder / "design" / "parked_label.png"), cv2.IMREAD_GRAYSCALE)
        self.label = label
        self.small_label = cv2.resize(
            label, self.empty.shape[1::-1], interpolation=cv2.INTER_NEAREST
        )
        self.ring = self.plan["ring"]
        self.path = builder.ring_path(self.ring)
        zone = np.zeros(self.empty.shape[:2], np.uint8)
        points = np.round(self.path * HALF).astype(np.int32)[None]
        cv2.polylines(zone, points, False, 1, int(round(2 * ZONE_PX * HALF)))
        self.ring_zone = zone > 0
        # The answer vehicle sits inside the ring, so its window is cut to the ring's inside
        # (12 px in from the stroke's centre line, clear of the stroke and its shadow): a vehicle
        # that grows fills that space, and the ring does not hide it.
        xs, ys = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        inside = builder.pill_sd(xs, ys, self.ring) <= -INSIDE_PX
        inside = cv2.resize(inside.astype(np.uint8), self.empty.shape[1::-1], cv2.INTER_NEAREST) > 0
        self.answer = next(v["index"] for v in self.vehicles if v["is_answer"])
        self.windows = [
            base.window_mask([b], GROW) & (inside if n == self.answer else ~self.ring_zone)
            for n, b in enumerate(self.boxes)
        ]
        # the halo of a vehicle: its window less its own footprint (grown 3 half-size px): a
        # vehicle that grows or moves changes the composite's pixels there
        grown = np.ones((2 * HALO_PX + 1, 2 * HALO_PX + 1), np.uint8)
        self.halos = [
            window & ~(cv2.dilate((self.small_label == n + 1).astype(np.uint8), grown) > 0)
            for n, window in enumerate(self.windows)
        ]
        everything = base.window_mask(self.boxes, 34)
        self.keep = ~everything & ~self.ring_zone
        lot_rows = np.zeros(self.empty.shape[:2], bool)
        lot_rows[int(KERB_PX * HALF) :] = True
        wide = base.window_mask(self.boxes, GROW + 6)
        self.elsewhere = lot_rows & ~wide & ~self.ring_zone
        # the ring's planned path as a thin line (distance map for "on the planned path")
        thin = np.zeros((H, W), np.uint8)
        cv2.polylines(thin, np.round(self.path).astype(np.int32)[None], False, 1, 1)
        self.path_dist = cv2.distanceTransform((thin == 0).astype(np.uint8), cv2.DIST_L2, 3)
        self.path_zone = self.path_dist <= 16
        self.kinds = [v["kind"] for v in self.vehicles]
        self._cache: dict[int, dict] = {}

    def measure(self, frame: np.ndarray) -> dict:
        """Per vehicle the box and area of what differs from the empty lot in its window, and the
        largest change elsewhere on the lot (px, full size)."""
        mask = base.changed(base.shrink(frame), self.empty, self.empty_blur, self.keep)
        found = []
        for window in self.windows:
            sub = (mask > 0) & window
            count, labels, stats, _ = cv2.connectedComponentsWithStats(sub.astype(np.uint8), 8)
            keep = [k for k in range(1, count) if stats[k, 4] >= SPECK]
            if not keep:
                found.append(None)
                continue
            x0 = min(stats[k, 0] for k in keep)
            y0 = min(stats[k, 1] for k in keep)
            x1 = max(stats[k, 0] + stats[k, 2] for k in keep)
            y1 = max(stats[k, 1] + stats[k, 3] for k in keep)
            area = sum(stats[k, 4] for k in keep)
            found.append({"box": [x0 / HALF, y0 / HALF, (x1 - x0) / HALF, (y1 - y0) / HALF],
                          "area": area / HALF**2})  # fmt: skip
        return {"vehicles": found}

    def stray(self, frame: np.ndarray, reference: np.ndarray) -> float:
        """The largest change (px, full size) between a frame and the composite's (tone-matched)
        anywhere on the lot outside the vehicle windows, the ring's band and the kerb strip: an
        added vehicle or an object that appeared shows here, shadows the composite has do not."""
        ref = base.shrink(reference)
        mask = base.changed(base.shrink(frame), ref, cv2.GaussianBlur(ref, (0, 0), 1.5), self.keep)
        other = base.patches(((mask > 0) & self.elsewhere).astype(np.uint8))
        return max([a for a, _ in other] or [0.0])

    def measure_ref(self, frame: np.ndarray) -> dict:
        """``measure`` of a composite frame (cached by object: the composite is still)."""
        key = id(frame)
        if key not in self._cache:
            self._cache[key] = self.measure(frame)
        return self._cache[key]

    def compare(self, frame: np.ndarray, reference: np.ndarray) -> tuple[list[float], list[float]]:
        """Per vehicle, against the composite (tone-matched): 1 minus the share of its planned
        pixels in which the frame differs (``match``), and the share of its halo that differs
        (``halo``: a vehicle that grew or moved changes the ground round its footprint)."""
        ref = base.shrink(reference)
        mask = base.changed(base.shrink(frame), ref, cv2.GaussianBlur(ref, (0, 0), 1.5), self.keep)
        match, halo = [], []
        for k in range(len(self.boxes)):
            planned = (self.small_label == k + 1) & ~self.ring_zone
            share = float((mask[planned] > 0).mean()) if planned.any() else 0.0
            match.append(round(1.0 - share, 3))
            ring = self.halos[k]
            halo.append(round(float((mask[ring] > 0).mean()), 3) if ring.any() else 0.0)
        return match, halo


def built_sizes(plan: dict) -> dict:
    """The sizes as built: the order within each kind, the answer's size, the decoys' gap."""
    vehicles = plan["vehicles"]
    order = {"small": 0, "big": 1, "bigger": 2}
    bad = []
    for a in vehicles:
        for b in vehicles:
            if a["kind"] == b["kind"] and order[a["size"]] < order[b["size"]]:
                if not a["length_px"] < b["length_px"]:
                    bad.append((a["model"], b["model"], "order"))
    row_big = vehicles[1]["length_px"]
    answer = next(v for v in vehicles if v["is_answer"])
    if abs(answer["length_px"] - row_big) > 1.0:
        bad.append((answer["model"], "answer length differs from the row's big"))
    if [v["size"] for v in vehicles[:3]] != ["small", "big", "small"]:
        bad.append("row is not small, big, small")
    if abs(vehicles[0]["length_px"] - vehicles[2]["length_px"]) > 1.0:
        bad.append("row smalls differ")
    for v in vehicles[3:]:
        if v["is_answer"]:
            continue
        if v["kind"] == vehicles[1]["kind"] and (
            abs(v["length_px"] - row_big) / row_big < LENGTH_GAP
        ):
            bad.append((v["model"], "same-kind decoy too close to the row's big"))
    enclosed = [round(float(v["inside_ring_share"]), 4) for v in vehicles]
    ring_ok = all(
        (s >= ENCLOSE if v["is_answer"] else s <= 1 - ENCLOSE) for v, s in zip(vehicles, enclosed)
    )
    return {"ok": not bad and ring_ok, "problems": bad,
            "lengths_px": [v["length_px"] for v in vehicles], "inside_ring": enclosed}  # fmt: skip


def judge(frames: list[np.ndarray], folder: Path, composite: list[np.ndarray] | None = None,
          lot: Lot | None = None) -> dict:  # fmt: skip
    """Measure the frames of one video against ``folder``'s composite and lot."""
    lot = lot or Lot(folder)
    reference = composite if composite is not None else restage.read_frames(
        folder / "design" / "composite.mp4")  # fmt: skip
    timing = lot.ring
    wanted = lot.plan["frames"]
    count = min(len(frames), wanted)
    start, end = timing["start_frame"], timing["end_frame"]
    baseline = (
        cv2.dilate(ring_marks(reference[0]).astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    )
    n_vehicles = len(lot.boxes)

    # ---- vehicles, every frame; the ring, every frame
    edge_worst = [0.0] * n_vehicles
    area_lo, area_hi = [9.0] * n_vehicles, [0.0] * n_vehicles
    lost = [0] * n_vehicles
    extra, elsewhere = 0, []
    lengths: list[list[float]] = [[] for _ in range(n_vehicles)]
    cover, other_red, fits = [], [], {}
    sample_points = lot.path[:: max(len(lot.path) // 240, 1)]
    wide = lot.path_zone
    for k in range(count):
        mine, theirs = (
            lot.measure(frames[k]),
            lot.measure_ref(reference[min(k, len(reference) - 1)]),
        )
        for n in range(n_vehicles):
            a, b = mine["vehicles"][n], theirs["vehicles"][n]
            if a is None or b is None:
                lost[n] += 1
                continue
            edge = max(
                abs(a["box"][0] - b["box"][0]), abs(a["box"][1] - b["box"][1]),
                abs(a["box"][0] + a["box"][2] - b["box"][0] - b["box"][2]),
                abs(a["box"][1] + a["box"][3] - b["box"][1] - b["box"][3]),
            )  # fmt: skip
            edge_worst[n] = max(edge_worst[n], edge)
            ratio = a["area"] / max(b["area"], 1.0)
            area_lo[n], area_hi[n] = min(area_lo[n], ratio), max(area_hi[n], ratio)
            lengths[n].append(a["box"][2])
        stray = lot.stray(frames[k], reference[min(k, len(reference) - 1)])
        extra += stray >= OTHER_PX
        elsewhere.append(round(stray))
        everywhere = ring_marks(frames[k])
        marks = everywhere & wide
        other_red.append(int((everywhere & ~baseline & ~wide).sum()))
        dist = cv2.distanceTransform((~marks).astype(np.uint8), cv2.DIST_L2, 3)
        near = dist[np.round(sample_points[:, 1]).astype(int).clip(0, H - 1),
                    np.round(sample_points[:, 0]).astype(int).clip(0, W - 1)]  # fmt: skip
        cover.append(float((near <= 3.5).mean()))
        if (k >= end + 3 and (k - end) % 6 == 0) or k == count - 1:
            on = float((lot.path_dist[marks] <= PATH_PX).mean()) if marks.any() else 0.0
            grown = cv2.dilate(marks.astype(np.uint8), np.ones((5, 5), np.uint8))
            pieces, _, stats, _ = cv2.connectedComponentsWithStats(grown, 8)
            fits[k] = {"pieces": int(sum(stats[m, 4] >= 150 for m in range(1, pieces))),
                       "on_path": round(on, 3), "marks": int(marks.sum())}  # fmt: skip
    cover = np.array(cover)
    before = cover[: max(start - START_SLACK, 0)]
    seen = int(np.argmax(cover > 0.04)) if (cover > 0.04).any() else -1
    growing = int(((cover > 0.1) & (cover < 0.9)).sum())
    jump = float(np.max(np.diff(cover))) if count > 1 else 0.0
    middle = float(cover[min(start + int(0.5 * (end - start)), count - 1)])
    stroke_ok = bool(
        (before.size == 0 or float(before.max()) <= 0.04) and seen >= 0
        and abs(seen - start) <= START_SLACK and growing >= GROW_FRAMES and jump <= JUMP
        and float(cover[-1]) >= PATH_COVER and 0.2 <= middle <= 0.8
    )  # fmt: skip
    place_ok = bool(fits) and all(
        f["pieces"] == 1 and f["on_path"] >= ON_PATH for f in fits.values()
    ) and float(cover[-1]) >= PATH_COVER  # fmt: skip
    built = built_sizes(lot.plan)

    # ---- the vehicles' own pixels, a few frames
    sampled = sorted(set(range(0, count, EVERY)) | {count - 1})
    compared = [lot.compare(frames[k], reference[min(k, len(reference) - 1)]) for k in sampled]
    texture = [min(v) for v in zip(*[m for m, _ in compared])]
    halo = [max(v) for v in zip(*[h for _, h in compared])]
    stable = all(
        lost[n] == 0 and edge_worst[n] <= EDGE_PX
        and AREA_BAND[0] <= area_lo[n] and area_hi[n] <= AREA_BAND[1] and texture[n] >= TEXTURE
        and halo[n] <= HALO_MAX
        for n in range(n_vehicles)
    )  # fmt: skip
    # ---- sizes as the video shows them
    # a measured length is the built one scaled by how the video's box compares with the
    # composite's (a box measured as "what differs from the empty lot" includes the vehicle's
    # shadow, so absolute box widths are not lengths; the ratio to the composite's is)
    reference_box = lot.measure_ref(reference[0])["vehicles"]
    median = [
        float(np.median(v)) / max(r["box"][2], 1.0) * lot.vehicles[n]["length_px"]
        if v and r else 0.0
        for n, (v, r) in enumerate(zip(lengths, reference_box))
    ]  # fmt: skip
    problems = []
    order = {"small": 0, "big": 1, "bigger": 2}
    for a in range(n_vehicles):
        for b in range(n_vehicles):
            va, vb = lot.vehicles[a], lot.vehicles[b]
            if va["kind"] == vb["kind"] and order[va["size"]] < order[vb["size"]]:
                if not median[a] * (1 + MEASURED_GAP) < median[b]:
                    problems.append((va["model"], vb["model"], round(median[a]), round(median[b])))
    answer = next(v["index"] for v in lot.vehicles if v["is_answer"])
    if median[1] and abs(median[answer] - median[1]) / median[1] > MEASURED_ANSWER:
        problems.append(("answer", round(median[answer]), "row big", round(median[1])))
    size_ok = built["ok"] and not problems
    result = {
        "frames": count, "frames_wanted": wanted,
        "kept": False,
        "vehicles_stable": bool(stable),
        "nothing_else_changed": bool(extra <= EXTRA_FRAMES),
        "size_order_ok": bool(size_ok),
        "ring_in_place": bool(place_ok), "ring_stroke_ok": bool(stroke_ok),
        "no_other_red": bool(max(other_red) <= OTHER_RED_PX),
        "numbers": {
            "vehicle_edge_px_max": [round(v, 1) for v in edge_worst],
            "vehicle_area_ratio_min": [round(v, 3) for v in area_lo],
            "vehicle_area_ratio_max": [round(v, 3) for v in area_hi],
            "vehicle_texture_min": texture,
            "vehicle_halo_change_max": halo,
            "vehicle_lost_frames": lost,
            "vehicle_length_px_measured": [round(v, 1) for v in median],
            "elsewhere_change_px_max": max(elsewhere),
            "elsewhere_change_frames": int(extra),
            "ring_first_frame": seen, "ring_planned_start_frame": start,
            "ring_frames_growing": growing, "ring_max_jump": round(jump, 3),
            "ring_cover_at_middle": round(middle, 2), "ring_cover_last": round(float(cover[-1]), 3),
            "ring_before_start_max": round(float(before.max()) if before.size else 0.0, 3),
            "other_red_px_max": int(max(other_red)),
        },  # fmt: skip
        "built_sizes": built, "measured_size_problems": problems, "ring_fits": fits,
    }  # fmt: skip
    result["failed"] = [
        name for name in ("vehicles_stable", "nothing_else_changed", "size_order_ok",
                          "ring_in_place", "ring_stroke_ok", "no_other_red")
        if not result[name]
    ]  # fmt: skip
    result["kept"] = not result["failed"] and count >= wanted - 2
    return result


def check(item: str, name: str, folder: str = "draws") -> dict:
    """Judge ``<folder>/<name>.mp4`` and write ``<folder>/<name>.check.json``."""
    root = restage.item_dir(item)
    result = {"item": item, "video": name,
              **judge(restage.read_frames(root / folder / f"{name}.mp4"), root)}  # fmt: skip
    (root / folder / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


def summary(r: dict) -> dict:
    """The check's key numbers, without the long lists."""
    return {"kept": r["kept"], "failed": r["failed"], "frames": r["frames"],
            **{k: v for k, v in r["numbers"].items() if not isinstance(v, list)}}  # fmt: skip


# ---- the scene's image-model edit: accepted only if nothing moved
SCENE_DIFF = 50.0
OVERLAP, MATCHED, COLOUR_SHIFT = 0.9, 0.3, 30.0  # as for G-193
LINE_KEPT, LINE_SHIFT = 0.35, 2.5
NEW_THING = 1300.0  # px: a change this large in the aisle is "a vehicle added"
ADDED_COLOUR, ADDED_LIGHT, ADDED_DARK = 25.0, 30.0, 0.30  # Lab: colour, lighter, much darker
OVERLAP_SMALL = 0.85  # a vehicle under 60 px across (a motorbike): its box is 30 px high, so a
# 2 px shift or a 6% scale on the edge match already costs 0.1 of the overlap


def line_profile(image: np.ndarray, kind: str, orient: str, pos: int, span: tuple,
                 blocked: np.ndarray) -> dict | None:  # fmt: skip
    """Contrast and centre of a painted line, over the stretch where no vehicle is near.

    ``orient`` "h" is a horizontal line at row ``pos`` over columns ``span``, "v" a vertical one
    at column ``pos`` over rows ``span``. "white" reads brightness, "yellow" reads yellow-ness.
    The profile across the line is 15 pixels, the mean over the free stretch; the ground is its
    outer pixels; the centre is the contrast-weighted mean offset.
    """
    if kind == "yellow":
        b, g, r = (image[..., k].astype(np.float32) for k in range(3))
        values = (r + g) / 2 - b
    else:
        values = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    a, z = span
    if orient == "h":
        free = [x for x in range(a, z) if not blocked[pos - 7 : pos + 8, x].any()]
        if len(free) < 30:
            return None
        profile = values[pos - 7 : pos + 8][:, free].mean(axis=1)
    else:
        free = [y for y in range(a, z) if not blocked[y, pos - 7 : pos + 8].any()]
        if len(free) < 30:
            return None
        profile = values[free][:, pos - 7 : pos + 8].mean(axis=0)
    ground = float(np.mean(np.r_[profile[:3], profile[-3:]]))
    excess = np.clip(profile - ground, 0, None)
    if excess.sum() < 1e-3:
        return {"rows": len(free), "contrast": 0.0, "centre": None}
    offsets = np.arange(-7, 8)
    return {"rows": len(free), "contrast": float(excess.max()),
            "centre": float((excess * offsets).sum() / excess.sum())}  # fmt: skip


def align_vertical(own: np.ndarray, edit: np.ndarray, saved: dict, blocked: np.ndarray
                   ) -> tuple[np.ndarray, dict]:  # fmt: skip
    """``edit`` with the image model's slight vertical stretch taken out.

    The model returns the picture a little stretched about its middle (about 1% from top to
    bottom: a painted line at the bottom moves 3 px, one at the top barely). The four long
    painted lines are found in both pictures; their offsets are fitted with a shift and a
    scale along y, and the edit is sampled back through the fit. Nothing is moved per object.
    """
    rows, shifts = [], []
    for bank in ("row", "cand"):
        kind = builder.BANK_COLOUR[bank]
        edges = saved["edges"][bank]
        span = (int(edges[0]) + 8, int(edges[-1]) - 8)
        for y in (builder.BANK_Y0[bank], builder.BANK_Y0[bank] + builder.BAY_PX):
            a = line_profile(own, kind, "h", int(round(y)), span, blocked)
            b = line_profile(edit, kind, "h", int(round(y)), span, blocked)
            if a and b and a["centre"] is not None and b["centre"] is not None:
                rows.append(round(y) - H / 2)
                shifts.append(b["centre"] - a["centre"])
    if len(rows) < 2:
        return edit, {"shift_px": 0.0, "scale": 1.0, "lines": len(rows)}
    scale, shift = np.polyfit(rows, shifts, 1)
    ys = np.arange(H, dtype=np.float32)
    map_y = (ys + shift + scale * (ys - H / 2))[:, None] * np.ones((1, W), np.float32)
    map_x = np.arange(W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
    fixed = cv2.remap(edit, map_x, map_y.astype(np.float32), cv2.INTER_CUBIC,
                      borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    return fixed, {
        "shift_px": round(float(shift), 2),
        "scale": round(float(1 + scale), 4),
        "lines": len(rows),
        "offsets_px": [round(float(v), 2) for v in shifts],
    }


def scene_report(folder: Path, edit: np.ndarray) -> tuple[dict, np.ndarray]:
    """Did the edited scene keep every vehicle, painted line and empty place? The report, and the
    edited scene with the model's vertical stretch taken out (the one that is judged)."""
    design = folder / "design"
    own = cv2.imread(str(design / "scene_own.png"))
    empty = cv2.imread(str(design / "empty.png"))
    saved = json.loads((design / "scene.json").read_text())
    label = cv2.imread(str(design / "parked_label.png"), cv2.IMREAD_GRAYSCALE)
    boxes = [v["box"] for v in saved["vehicles"]]
    windows = base.window_mask(boxes, 34)
    keep = ~windows
    blocked = cv2.dilate((label > 0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    edit, stretch = align_vertical(own, edit, saved, blocked)
    small_0 = base.shrink(empty)
    blur_0 = cv2.GaussianBlur(small_0, (0, 0), 1.5)
    mask_edit = base.changed(base.shrink(edit), small_0, blur_0, keep, SCENE_DIFF)
    mask_own = base.changed(base.shrink(own), small_0, blur_0, keep, SCENE_DIFF)
    lab = cv2.resize(label, small_0.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    lab_edit = cv2.cvtColor(base.shrink(edit).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(
        np.float32
    )
    lab_own = cv2.cvtColor(base.shrink(own).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    report: dict = {"vehicles": [], "lines": [], "ok": True, "stretch": stretch}
    report["ok"] &= abs(stretch["scale"] - 1) <= 0.03 and abs(stretch["shift_px"]) <= 6
    for k, entry in enumerate(saved["vehicles"]):
        planned = cv2.dilate((lab == k + 1).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        core = cv2.erode((lab == k + 1).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        seen = planned & (mask_own > 0)
        recall = float((seen & (mask_edit > 0)).sum() / max(seen.sum(), 1))
        shift = float(np.hypot(*(lab_edit[core][:, 1:].mean(0) - lab_own[core][:, 1:].mean(0))))
        found = base.box_match(own, edit, entry["box"])
        floor = OVERLAP_SMALL if min(entry["box"][2:]) < 60 else OVERLAP
        good = found["overlap"] >= floor and found["match"] >= MATCHED and shift <= COLOUR_SHIFT
        report["vehicles"].append({
            "index": k, "model": entry["model"], "overlap": round(found["overlap"], 3),
            "edge_match": round(found["match"], 3), "shift_px": found["shift_px"],
            "scale": found["scale"], "mask_recall": round(recall, 3),
            "colour_shift_ab": round(shift, 1), "ok": bool(good),
        })  # fmt: skip
        report["ok"] &= good
    for bank in ("row", "cand"):
        kind = builder.BANK_COLOUR[bank]
        edges = saved["edges"][bank]
        y0 = int(round(builder.BANK_Y0[bank]))
        y1 = int(round(builder.BANK_Y0[bank] + builder.BAY_PX))
        span_x = (int(edges[0]) + 8, int(edges[-1]) - 8)
        stretches = [("h", y0, span_x), ("h", y1, span_x)]
        stretches += [("v", int(round(x)), (y0 + 8, y1 - 8)) for x in edges]
        for orient, pos, span in stretches:
            a = line_profile(own, kind, orient, pos, span, blocked)
            b = line_profile(edit, kind, orient, pos, span, blocked)
            good = bool(a and b and b["contrast"] >= LINE_KEPT * a["contrast"]
                        and a["contrast"] > 0 and a["centre"] is not None
                        and b["centre"] is not None
                        and abs(b["centre"] - a["centre"]) <= LINE_SHIFT)  # fmt: skip
            report["lines"].append({"bank": bank, "orient": orient, "pos": pos, "pasted": a,
                                    "edited": b, "ok": good})  # fmt: skip
            report["ok"] &= good
    aisle = np.zeros(mask_edit.shape, bool)
    top = int((builder.BANK_Y0["row"] + builder.BAY_PX + 12) * HALF)
    bottom = int((builder.BANK_Y0["cand"] - 12) * HALF)
    aisle[top:bottom] = True
    # "a vehicle was added" is read from colour and brightness, not from shadow: the edit lights
    # the tall vehicles by the sun and their shadows fall into the aisle (darker, same colour)
    fixed = np.clip(base.tone_matched(base.shrink(edit), small_0, keep), 0, 255).astype(np.uint8)
    lab_fixed = cv2.cvtColor(fixed, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_empty = cv2.cvtColor(small_0.astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_fixed, lab_empty = (cv2.GaussianBlur(v, (0, 0), 1.5) for v in (lab_fixed, lab_empty))
    d_light = lab_fixed[..., 0] - lab_empty[..., 0]
    d_colour = np.hypot(
        lab_fixed[..., 1] - lab_empty[..., 1], lab_fixed[..., 2] - lab_empty[..., 2]
    )
    added = (
        (d_colour > ADDED_COLOUR)
        | (d_light > ADDED_LIGHT)
        | ((lab_fixed[..., 0] < ADDED_DARK * lab_empty[..., 0]) & (d_light < -40))
    )
    added = cv2.morphologyEx(added.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    added[windows & ~aisle] = 0
    big = max([a for a, _ in base.patches(added * aisle)] or [0.0])
    report["aisle_shadow_change_px"] = round(
        max([a for a, _ in base.patches((mask_edit * aisle).astype(np.uint8))] or [0.0])
    )
    report["aisle_largest_change_px"] = round(big)
    report["aisle_ok"] = bool(big < NEW_THING)
    report["ok"] &= report["aisle_ok"]
    report["ground_gain"] = round(float(np.clip(
        base.shrink(edit).mean(axis=2)[keep].mean() / base.shrink(empty).mean(axis=2)[keep].mean(),
        0.85, 1.25)), 3)  # fmt: skip
    return report, edit


def accept_scene(sample: str) -> dict:
    """Judge ``design/scene_edit1..3.png`` in turn; the first accepted becomes ``scene.png``.

    ``scene.json`` records the outcome. If none of the tries made so far is accepted the built
    scene stays; after the third it is final.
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
        judged, aligned = scene_report(folder, cv2.imread(str(path)))
        report = {"try": number, **judged}
        tries.append(report)
        if report["ok"]:
            cv2.imwrite(str(design / "scene.png"), aligned)
            saved.update(scene="edited", gain=round(saved["gain"] * report["ground_gain"], 4))
            break
    saved["edit"] = tries
    if saved["scene"] != "edited":
        if len(tries) >= builder.TRIES:
            saved["edit_done"] = True
        shutil.copy(design / "scene_own.png", design / "scene.png")
    (design / "scene.json").write_text(json.dumps(saved, indent=1))
    return saved


# ---- calibration: the composite with the ring must pass, deliberately wrong videos must fail
def with_vehicle(scene: np.ndarray, empty: np.ndarray, lot: Lot, k: int, scale: float = 1.0,
                 shift: tuple[float, float] = (0, 0), keep: bool = True) -> np.ndarray:  # fmt: skip
    """The scene with vehicle ``k`` scaled about its centre and moved, or removed."""
    mask = cv2.dilate((lot.label == k + 1).astype(np.uint8), np.ones((9, 9), np.uint8))
    out = np.where(mask[..., None] > 0, empty, scene)
    if not keep:
        return out
    x, y, w, h = lot.boxes[k]
    cx, cy = x + w / 2, y + h / 2
    matrix = np.float32(
        [[scale, 0, cx - scale * cx + shift[0]], [0, scale, cy - scale * cy + shift[1]]]
    )
    moved = cv2.warpAffine(np.where(mask[..., None] > 0, scene, 0), matrix, (W, H))
    alpha = cv2.warpAffine(mask.astype(np.float32), matrix, (W, H))[..., None]
    return np.clip(out * (1 - alpha) + moved * alpha, 0, 255).astype(np.uint8)


def selftest(item: str) -> None:
    """The ringed composite must pass; every deliberately wrong video built from it must fail."""
    folder = restage.item_dir(item)
    lot = Lot(folder)
    plan = lot.plan
    scene = cv2.imread(str(folder / "design" / "scene.png"))
    empty = cv2.imread(str(folder / "design" / "empty.png"))
    count = plan["frames"]
    still = [scene] * count
    answer = next(v["index"] for v in lot.vehicles if v["is_answer"])
    other = next(v["index"] for v in lot.vehicles if v["bank"] == "cand" and v["index"] != answer)
    neighbour = next(
        v["index"]
        for v in lot.vehicles
        if v["bank"] == "cand" and abs(v["slot"] - lot.vehicles[answer]["slot"]) == 1
    )

    def ring_of(k: int, grow: float = 0.0, shrink_by: float = 0.0) -> dict:
        r = builder.ring_for(lot.label == k + 1)
        r = {**r, "hx": r["hx"] + grow - shrink_by, "hy": r["hy"] + grow - shrink_by}
        r["corner"] = 0.7 * r["hy"]
        return r

    def ringed(frames: list[np.ndarray], rings: list[dict], late: int = 0, at_once: bool = False
              ) -> list[np.ndarray]:  # fmt: skip
        out = []
        for k, frame in enumerate(frames):
            progress = builder.ring_progress(k - late)
            progress = 1.0 if at_once and progress > 0 else progress
            for r in rings:
                frame = builder.draw_ring(frame, r, progress)
            out.append(frame)
        return out

    good = ring_of(answer)
    cases: dict[str, list[np.ndarray]] = {"still + ring (must pass)": ringed(still, [good])}
    cases["ring on another candidate"] = ringed(still, [ring_of(other)])
    cases["ring too small (cuts the vehicle)"] = ringed(still, [ring_of(answer, shrink_by=12)])
    cases["ring round two vehicles"] = ringed(still, [ring_of(answer, grow=70)])
    cases["two rings"] = ringed(still, [good, ring_of(other)])
    cases["ring appears at once"] = ringed(still, [good], at_once=True)
    cases["ring a second late"] = ringed(still, [good], late=24)
    cases["no ring"] = still
    for label, k, kwargs in (
        ("answer 1.3x larger", answer, {"scale": 1.3}),
        ("a row vehicle 0.75x smaller", 1, {"scale": 0.75}),
        ("a decoy moved 25 px", other, {"shift": (25, 0)}),
        ("a neighbour vanished", neighbour, {"keep": False}),
        ("answer vanished", answer, {"keep": False}),
    ):
        edited = with_vehicle(scene, empty, lot, k, **kwargs)
        cases[label] = ringed([edited] * count, [good])
    ghost = scene.copy()  # a vehicle appearing in the aisle (a copy of the row's big one)
    x, y, w, h = lot.boxes[1]
    aisle_y = int((builder.BANK_Y0["row"] + builder.BAY_PX + builder.BANK_Y0["cand"]) / 2 - h / 2)
    ghost[aisle_y : aisle_y + h, x : x + w] = scene[y : y + h, x : x + w]
    cases["a vehicle appears in the aisle"] = ringed([ghost] * count, [good])
    half = count // 2  # a vehicle grows half way through
    big = with_vehicle(scene, empty, lot, answer, scale=1.3)
    cases["answer grows at 2.5 s"] = ringed([scene] * half + [big] * (count - half), [good])
    for label, frames in cases.items():
        r = judge(frames, folder, still, lot)
        print(f"{label:36s} kept={r['kept']!s:5s} failed={r['failed']}")


if __name__ == "__main__":
    if sys.argv[1] == "scene":
        for sample in sys.argv[2:] or builder.SAMPLES:
            result = accept_scene(sample)
            print(
                sample, result["scene"],
                json.dumps(result["edit"], indent=1) if "-v" in sys.argv else [
                    (t["try"], t["ok"],
                     [v["overlap"] for v in t["vehicles"]],
                     sum(not line["ok"] for line in t["lines"]), t["aisle_largest_change_px"])
                    for t in result["edit"]],
            )  # fmt: skip
    elif sys.argv[1] == "selftest":
        selftest(sys.argv[2])
    else:
        for each in sys.argv[2:]:
            print(sys.argv[1], each, summary(check(sys.argv[1], each)))
