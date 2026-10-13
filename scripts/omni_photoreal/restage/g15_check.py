"""G-15 / G-16 off-road videos checked against their composites: one 4x4 on its route.

The car of a video in ``draws/`` (a raw draw or a settled one, by name) is found in every frame
as the blob that differs from the empty scene (``design/scene.png``, tone-matched where nothing
stands, so a re-lit picture is not a change) nearest where the composite's own car is. The
composite is run through the same tracker, so every number is against what the tracker sees in
the composite, not against a drawn rectangle: the blob is the car with its shadow, and a shadow
pulls its centre and its area the same way in both. Colour tells a car from a rock (a second
car must also have the car's body colour, learnt from the sprite); a shadow is told from the car
by keeping the ground's chroma. A video keeps its route (``route_kept``) only if nothing fails:

* ``lost``: the car is found within half a cell of the composite's car in at least 95% of the
  frames;
* ``end``: in the last frames it is within half a cell of the composite's parked car, i.e. on
  the red mat;
* ``size``: its blob's area is within 25% of the composite's (median over the clip), and within
  50% in all but 2% of the frames (a second car beside it, end to end, shows as a doubled blob);
* ``second_car``: no other car-sized, car-coloured blob appears more than 0.8 cell from the car
  (at most 2 frames);
* ``other``: nothing else car-sized changes inside the grid (at most 5% of the frames);
* ``obstacle``: the car's centre is never in an obstacle cell;
* ``objects``: every obstacle and mat is in its cell in the first, middle and last frames (the
  frames in which the car covers a mat are left out).

``calibrate`` runs the tracker on the composite (it must pass) and on three deliberately wrong
videos (it must fail): the route driven backwards, a lost obstacle (or mat), a second car.

Run from the worktree root:

    export PYTHONPATH=src
    .venv/bin/python scripts/omni_photoreal/restage/g15_check.py check G-15/00000 draw1
    .venv/bin/python scripts/omni_photoreal/restage/g15_check.py calibrate G-15/00000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g15_offroad as build  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

HALF = 0.5  # the tracker works at half the frame's size
CAR_DE = 110.0  # summed colour difference from the scene that is "changed"
LAB_TOL = 35.0  # chroma (Lab a, b) distance from the car's body colour that is "car-coloured"
CHROMA_SHIFT = 12.0  # a changed pixel whose chroma moved less than this from the ground's ...
DARKER = 10.0  # ... and darker than the ground by this (Lab L, 0-255): a shadow
SECOND_LIKE = 0.15  # share of a far car-sized blob that is car-coloured for it to be a second car
SIGMA = 30.0  # half-size pixels: the smooth scale over which a change of tone is not a change
MISS_CELLS = 0.5  # the car may be this far (cells) from the composite's car
SEEN = 0.95  # share of the frames in which it must be that near
SIZE_BAND = (0.75, 1.25)  # its area against the composite's (median over the clip)
SIZE_EVERY = (0.6, 1.5)  # ... and in each frame, outside which at most SIZE_OUT of them may be
SIZE_OUT = 0.02
SECOND_FRAMES = 2  # frames in which another car-coloured blob may be seen
OTHER_SHARE = 0.05  # share of the frames in which something else car-sized may change
KEPT = 0.6  # an object is kept when the video is nearer its scene than the bare ground by this


def load(item: str) -> dict:
    """Composite report, scene, bare ground and the car's colour of one item."""
    folder = build.design_dir(item)
    report = json.loads((folder / "composite.json").read_text())
    scene = cv2.imread(str(folder / "scene.png"))
    bare = cv2.imread(str(folder / "bare.png"))
    return {"report": report, "scene": scene, "bare": bare, "folder": folder}


def shrink(image: np.ndarray) -> np.ndarray:
    """A frame at ``HALF`` of its size, float."""
    size = (int(image.shape[1] * HALF), int(image.shape[0] * HALF))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def tone_matched(image: np.ndarray, reference: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``image`` with its smooth tone put back to ``reference``'s, learnt where ``keep`` is set."""
    weight = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), SIGMA)
    a = cv2.GaussianBlur(image * keep[..., None], (0, 0), SIGMA)
    b = cv2.GaussianBlur(reference * keep[..., None], (0, 0), SIGMA)
    gain = np.clip((a + 1e-3) / (b + 1e-3), 0.6, 1.6)
    return np.clip(image / np.where(weight[..., None] > 0.02, gain, 1.0), 0, 255)


def footprint(centre: np.ndarray, heading: float, size: list[int], grow: float = 1.0) -> np.ndarray:
    """Corners (full-frame px) of the car's rectangle."""
    turn = np.radians(heading)
    a = np.array([np.cos(turn), np.sin(turn)]) * size[0] * grow / 2
    b = np.array([-np.sin(turn), np.cos(turn)]) * size[1] * grow / 2
    return np.array([centre + a + b, centre + a - b, centre - a - b, centre - a + b])


def lab_of(image: np.ndarray) -> np.ndarray:
    """OpenCV Lab (float) of a float BGR image."""
    return cv2.cvtColor(np.clip(image, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(
        np.float32
    )


def body_colour(data: dict) -> np.ndarray:
    """The car's body colour (Lab): the median of the sprite's bright, saturated pixels.

    Taken from the sprite (at the composite's exposure) and not from the clip, where the car's
    shadow and the ground it falls on would pull it towards the ground.
    """
    sprite = build.car_sprite(data["report"]["family"])
    gain = build.exposure(data["bare"].astype(np.float32))
    bgr = np.clip(sprite["bgr"].astype(np.float32) * gain, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    body = (sprite["alpha"] > 0.95) & (hsv[..., 1] > 90) & (hsv[..., 2] > 130)
    return np.median(lab_of(bgr.astype(np.float32))[body], axis=0)


def keep_mask(data: dict, centre: np.ndarray | None) -> np.ndarray:
    """Half-size mask of the ground (no object, nothing near the car) the tone is learnt from."""
    keep = np.ones((int(restage.SIZE[1] * HALF), int(restage.SIZE[0] * HALF)), bool)
    for obj in data["report"]["objects"]:
        x, y, w, h = (int(v * HALF) for v in obj["box"])
        keep[max(y - 8, 0) : y + h + 8, max(x - 8, 0) : x + w + 8] = False
    if centre is not None:
        cv2.circle(keep.view(np.uint8), (int(centre[0] * HALF), int(centre[1] * HALF)),
                   int(1.6 * build.CELL * HALF), 0, -1)  # fmt: skip
    return keep


def find(data: dict, frame: np.ndarray, centre: np.ndarray, body: np.ndarray) -> list[dict]:
    """The blobs of a frame that differ from the scene: area, centre (full px), car-like share.

    ``carlike`` is the share of the blob that has the car's colour (Omni may shift it a little)
    and is not a shadow (a shadow darkens the ground and keeps its chroma; the car is brighter
    or another colour). A car on ground of its own colour has few such pixels, so the blob itself
    (the car with its shadow) is what is tracked and ``carlike`` only tells a car from, say, a
    rock.
    """
    small, scene = shrink(frame), shrink(data["scene"])
    toned = tone_matched(small, scene, keep_mask(data, centre))
    diff = cv2.GaussianBlur(np.abs(toned - scene).sum(axis=2), (0, 0), 1.2)
    pixel, ground = lab_of(toned), lab_of(scene)
    shift = np.sqrt(((pixel[..., 1:] - ground[..., 1:]) ** 2).sum(2))
    to_car = np.sqrt(((pixel[..., 1:] - body[1:]) ** 2).sum(2))
    shadow = (pixel[..., 0] < ground[..., 0] - DARKER) & (shift < CHROMA_SHIFT)
    carlike = (to_car <= LAB_TOL) & ~shadow
    mask = cv2.morphologyEx(
        (diff > CAR_DE).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
    )
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    return [
        {"area": float(stats[k, cv2.CC_STAT_AREA]) / HALF**2, "centre": centres[k] / HALF,
         "carlike": float(carlike[labels == k].mean())}
        for k in range(1, count)
    ]  # fmt: skip


def covered(report: dict, k: int, obj: dict) -> bool:
    """Does the planned car cover this object's mat in frame ``k``?"""
    if obj["kind"] == "obstacle":
        return False
    return bool(np.linalg.norm(np.array(report["centres"][k]) - obj["centre"]) < 0.95 * build.CELL)


def objects_kept(data: dict, frame: np.ndarray, k: int, centre: np.ndarray) -> list[dict]:
    """For each object not covered in frame ``k``: is the frame nearer its scene than the ground?"""
    scene, bare = data["scene"].astype(np.float32), data["bare"].astype(np.float32)
    keep = cv2.resize(keep_mask(data, centre).astype(np.uint8), restage.SIZE) > 0
    fixed = tone_matched_full(frame.astype(np.float32), scene, keep)
    rows = []
    for obj in data["report"]["objects"]:
        if covered(data["report"], k, obj):
            continue
        x, y, w, h = obj["box"]
        window = (slice(y, y + h), slice(x, x + w))
        object_pixels = np.abs(scene[window] - bare[window]).sum(axis=2) > 90
        if object_pixels.sum() < 20:
            continue
        near_scene = np.abs(fixed[window] - scene[window]).sum(axis=2)[object_pixels].mean()
        near_bare = np.abs(fixed[window] - bare[window]).sum(axis=2)[object_pixels].mean()
        rows.append({"kind": obj["kind"], "cell": obj["cell"], "frame": k,
                     "to_scene": round(float(near_scene), 1), "to_bare": round(float(near_bare), 1),
                     "kept": bool(near_scene < KEPT * near_bare)})  # fmt: skip
    return rows


def tone_matched_full(image: np.ndarray, reference: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """``tone_matched`` at full size (the smooth scale doubled)."""
    weight = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 2 * SIGMA)
    a = cv2.GaussianBlur(image * keep[..., None], (0, 0), 2 * SIGMA)
    b = cv2.GaussianBlur(reference * keep[..., None], (0, 0), 2 * SIGMA)
    gain = np.clip((a + 1e-3) / (b + 1e-3), 0.6, 1.6)
    return np.clip(image / np.where(weight[..., None] > 0.02, gain, 1.0), 0, 255)


def nearest(
    blobs: list[dict], target: np.ndarray, within: float, least: float = 0.0
) -> dict | None:
    """The blob (at least ``least`` px2) centred within ``within`` px of ``target`` that is both
    big and near: its area over one plus the square of its distance in half cells."""
    near = [
        b for b in blobs if b["area"] >= least and np.linalg.norm(b["centre"] - target) <= within
    ]
    if not near:
        return None

    def merit(blob: dict) -> float:
        return blob["area"] / (1 + (np.linalg.norm(blob["centre"] - target) / 34) ** 2)

    return max(near, key=merit)


def track_composite(data: dict, frames: list[np.ndarray], body: np.ndarray) -> list[tuple]:
    """(centre, area) of the car as the tracker sees it in each composite frame."""
    rows = []
    for k, frame in enumerate(frames):
        planned = np.array(data["report"]["centres"][k])
        best = nearest(find(data, frame, planned, body), planned, build.CELL)
        rows.append((best["centre"], best["area"]) if best else (planned, 0.0))
    return rows


def check_video(item: str, video: Path, out: Path | None = None) -> dict:
    """Track the car of ``video`` and compare with ``design/composite.json``; saves ``out``."""
    data = load(item)
    report = data["report"]
    cell = build.CELL
    frames = restage.read_frames(video)
    comp_frames = restage.read_frames(data["folder"] / "composite.mp4")
    body = body_colour(data)
    reference = track_composite(data, comp_frames, body)
    car_area = float(np.median([a for _, a in reference if a > 0]))
    count = min(len(frames), len(reference))
    rows: dict[str, list] = {"miss": [], "ratio": [], "second": [], "other": [], "track": [],
                             "ratio_frames": []}  # fmt: skip
    in_obstacle = 0
    obstacles = {tuple(c) for c in report["obstacle_cells"]}
    grid_zone = (build.LEFT - cell / 2, build.TOP - cell / 2, build.LEFT + build.SIDE + cell / 2,
                 build.TOP + build.SIDE + cell / 2)  # fmt: skip
    judged = {0, count // 2, count - 1}
    objects: list[dict] = []
    for k in range(count):
        target = reference[k][0]
        blobs = find(data, frames[k], np.array(report["centres"][k]), body)
        best = nearest(blobs, target, cell, 0.3 * car_area)
        if best is None:
            rows["miss"].append(np.inf)
            rows["track"].append(None)
            rows["ratio_frames"].append(None)
        else:
            rows["miss"].append(float(np.linalg.norm(best["centre"] - target)))
            rows["ratio"].append(best["area"] / max(reference[k][1], 1.0))
            rows["ratio_frames"].append(round(float(rows["ratio"][-1]), 2))
            rows["track"].append([round(float(v), 1) for v in best["centre"]])
            col = int((best["centre"][0] - build.LEFT) // cell)
            row = int((best["centre"][1] - build.TOP) // cell)
            in_obstacle += (row, col) in obstacles
        # the car's neighbours: a second car can stand a cell away, on the next mat
        here = best["centre"] if best is not None else target
        far = [
            b for b in blobs if b is not best and np.linalg.norm(b["centre"] - here) > 0.8 * cell
        ]
        rows["second"].append(
            any(b["area"] >= 0.5 * car_area and b["carlike"] >= SECOND_LIKE for b in far)
        )
        stray = []
        for blob in far:
            x, y = blob["centre"]
            inside = grid_zone[0] <= x <= grid_zone[2] and grid_zone[1] <= y <= grid_zone[3]
            on_object = any(
                o["box"][0] - 12 <= x <= o["box"][0] + o["box"][2] + 12
                and o["box"][1] - 12 <= y <= o["box"][1] + o["box"][3] + 12
                for o in report["objects"]
            )
            if inside and not on_object and blob["area"] >= 0.6 * car_area:
                stray.append(blob["area"])
        rows["other"].append(bool(stray))
        if k in judged:
            objects += objects_kept(data, frames[k], k, np.array(report["centres"][k]))
    miss = np.array(rows["miss"])
    # on the red mat at the end: where the tracker finds the car in the last frames, against where
    # it finds the composite's car (parked at the mat's centre); the shadow's pull cancels
    end = [t for t in rows["track"][-8:] if t]
    parked = np.median(np.array([c for c, _ in reference[-8:]]), axis=0)
    end_miss = float(np.linalg.norm(np.median(np.array(end), axis=0) - parked)) if end else None
    ratio = np.array(rows["ratio"]) if rows["ratio"] else np.array([0.0])
    outside = [
        r is not None and not SIZE_EVERY[0] <= r <= SIZE_EVERY[1] for r in rows["ratio_frames"]
    ]
    result = {
        "item": item,
        "video": str(video.relative_to(restage.RUN)),
        "frames": count,
        "frames_wanted": len(reference),
        "car_lost_frames": int(np.isinf(miss).sum()),
        "near_composite_share": round(float((miss <= MISS_CELLS * cell).mean()), 3),
        "miss_px_median": round(float(np.median(miss[np.isfinite(miss)])), 1)
        if np.isfinite(miss).any() else None,
        "miss_px_p95": round(float(np.percentile(miss[np.isfinite(miss)], 95)), 1)
        if np.isfinite(miss).any() else None,
        "end_miss_px": None if end_miss is None else round(end_miss, 1),
        "area_ratio_median": round(float(np.median(ratio)), 2),
        "area_ratio_p10_p90": [round(float(np.percentile(ratio, q)), 2) for q in (10, 90)],
        "second_car_frames": int(sum(rows["second"])),
        "other_changed_share": round(float(np.mean(rows["other"])), 3),
        "car_in_obstacle_frames": int(in_obstacle),
        "objects_checked": len(objects),
        "objects_lost": [o for o in objects if not o["kept"]],
        "area_ratio_outside_share": round(float(np.mean(outside)), 3),
        "area_ratio_frames": rows["ratio_frames"],
        "track": rows["track"],
    }  # fmt: skip
    failed = [
        name
        for name, ok in (
            ("length", count >= len(reference) - 2),
            ("lost", result["near_composite_share"] >= SEEN),
            ("end", end_miss is not None and end_miss <= MISS_CELLS * cell),
            ("size", SIZE_BAND[0] <= result["area_ratio_median"] <= SIZE_BAND[1]),
            ("size_frames", result["area_ratio_outside_share"] <= SIZE_OUT),
            ("second_car", result["second_car_frames"] <= SECOND_FRAMES),
            ("other", result["other_changed_share"] <= OTHER_SHARE),
            ("obstacle", in_obstacle == 0),
            ("objects", not result["objects_lost"]),
        )
        if not ok
    ]
    result["failed"] = failed
    result["route_kept"] = not failed
    (out or video.with_suffix(".check.json")).write_text(json.dumps(result, indent=1))
    return result


def check(item: str, name: str) -> dict:
    """Check ``draws/<name>.mp4`` of an item; writes ``draws/<name>.check.json``."""
    return check_video(item, restage.item_dir(item) / "draws" / f"{name}.mp4")


def calibrate(item: str) -> dict[str, dict]:
    """The composite must pass; a wrong route, a lost obstacle and a second car must fail."""
    data = load(item)
    report = data["report"]
    folder = restage.item_dir(item) / "calibration"
    folder.mkdir(exist_ok=True)
    scene, run = data["scene"], {"centres": np.array(report["centres"]),
                                 "heading": np.array(report["headings"])}  # fmt: skip
    family = item.split("/")[0]
    car = build.car_sprite(family)
    gain = build.exposure(data["bare"].astype(np.float32))
    sun = tuple(np.array(report["sun"]))
    made = {"composite": data["folder"] / "composite.mp4"}
    # 1. the wrong route: the car drives the route backwards (starts on the red mat)
    wrong = {"centres": run["centres"][::-1].copy(), "heading": (run["heading"][::-1] + 180.0)}
    prepared = [("wrong_route", scene, wrong)]
    # 2. a lost obstacle (or, in G-16, a lost mat): that object's pixels are the bare ground
    lost = scene.copy()
    target = next(o for o in report["objects"] if o["kind"] in ("obstacle", "checkpoint"))
    x, y, w, h = target["box"]
    lost[y - 6 : y + h + 6, x - 6 : x + w + 6] = data["bare"][y - 6 : y + h + 6, x - 6 : x + w + 6]
    prepared.append(("lost_object", lost, run))
    # 3. a second car, parked on a free cell
    used = {tuple(o["cell"]) for o in report["objects"]} | {tuple(p) for p in report["route_cells"]}
    free = max(
        ((r, c) for r in range(2, 8) for c in range(2, 8) if (r, c) not in used),
        key=lambda rc: min(np.linalg.norm(np.array(rc) - np.array(u)) for u in used),
    )  # the free cell farthest from everything: open ground, away from the route
    twin = np.array(build.centre_of(free))
    bgr, alpha = restage.placed(car, tuple(twin), 20.0, 1.0, scene.shape)
    second = build.cast(scene.astype(np.float32), alpha, sun, 0.26 * build.CELL, 2.0, 0.45)
    second = np.clip(restage.over(second, np.clip(bgr * gain, 0, 255), alpha), 0, 255)
    prepared.append(("second_car", second.astype(np.uint8), run))
    for name, base, path in prepared:
        frames = build.render(base, car, path, sun, gain, report.get("shadow_scale", 1.0))
        video = folder / f"{name}.mp4"
        restage.prepare.write_video(frames, video, restage.FPS)
        made[name] = video
    results = {}
    for name, video in made.items():
        out = folder / f"{name}.check.json"
        results[name] = check_video(item, video, out)
    return results


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "calibrate":
        for item_name in sys.argv[2:]:
            for key, r in calibrate(item_name).items():
                print(item_name, key, "route_kept", r["route_kept"], "failed", r["failed"],
                      {k: v for k, v in r.items() if k in ("near_composite_share", "end_miss_px",
                       "area_ratio_median", "second_car_frames", "other_changed_share",
                       "car_in_obstacle_frames", "objects_checked")})  # fmt: skip
    else:
        for name in sys.argv[3:]:
            r = check(sys.argv[2], name)
            print(
                sys.argv[2],
                name,
                "route_kept",
                r["route_kept"],
                "failed",
                r["failed"],
                {k: v for k, v in r.items() if k not in ("track", "objects_lost", "failed")},
            )
