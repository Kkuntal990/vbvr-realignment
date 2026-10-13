"""O-65 animal videos checked against their composites: who stands where, and who walks.

The composite (``design/composite.json``) says where every animal is in every frame. At each
still moment (the first pause, both sides of the cut in the middle of every pause between two
walks, and the last frame) every animal must stand where the composite has it and look like
the composite's animal there, and nothing animal-sized may be anywhere else. While an animal
walks it must be near its planned place (within 0.4 s of the plan in time) and keep its size.
The last row is then in the size order the sample asks for.

Colours are compared in Lab after the video's overall tone shift is taken out (Omni re-lights
the scene a little), on a blurred picture so that a step of the legs is not a difference.

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o65_check.py 1 O-65/00000
    (the first argument is the draw's name: ``1`` is draws/draw1.mp4, ``20.still`` is
    draws/draw20.still.mp4)
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o65_check.py assemble \\
        O-65/00000 21 1 2 3
    (draws/draw21.mp4 from the part of each walk that passes best)
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

BLUR = 2.0  # px, before colours are compared
PRESENT = 0.5  # the animal's region must be at least this far from the empty landscape ...
SAME = 0.6  # ... as the composite's own, and no further than this share of that from the composite
SAME_FLOOR = 11.0  # Lab units that a region may always differ from the composite by
NCC_MIN = 0.35  # the animal's shape (luminance) must still correlate with the composite's
STRAY_DE, STRAY_AREA = 26.0, 1400  # a changed patch of this size outside every animal is a stray
EVERY = 2  # walking frames sampled
SCALES = (0.85, 0.92, 1.0, 1.08, 1.17)  # sizes a walker is searched at (share of the composite's)
CORR_MIN = 0.35  # correlation of a walker's details with the composite's at its best match
FIRST_STILL = 5  # a frame of the pause before the first walk
NEAR = 0.12  # a walker's middle may be this share of its width (plus 15 px) off the plan's
LAG = 10  # ... at some frame within this many frames of the one looked at (0.4 s)
GROUND_TOL = 0.12  # and its feet this share of its height (plus 12 px)
SIZE_TOL = 0.15  # and its height this share (plus 6 px) from the composite's own
WALK_SHARE, SIZE_SHARE, MIN_SAMPLED = 0.85, 0.85, 5


def lab(frame: np.ndarray) -> np.ndarray:
    """A blurred BGR frame as Lab (L 0-100)."""
    return cv2.GaussianBlur(cv2.cvtColor(frame.astype(np.float32) / 255, cv2.COLOR_BGR2Lab),
                            (0, 0), BLUR)  # fmt: skip


def clipped(box: list[int], grow: int = 0) -> tuple[int, int, int, int]:
    """A box (x0, y0, x1, y1) grown by ``grow`` and cut to the frame."""
    x0, y0, x1, y1 = box
    w, h = restage.SIZE
    return max(x0 - grow, 0), max(y0 - grow, 0), min(x1 + grow, w), min(y1 + grow, h)


def evened(mine: np.ndarray, theirs: np.ndarray, boxes: list[list[int]]) -> np.ndarray:
    """``mine`` with the video's overall tone taken out: a gain and an offset per Lab channel.

    They are fitted to the pixels away from the animals (trimmed twice), so that the little
    re-lighting Omni does to a whole scene is not read as a difference.
    """
    keep = np.ones(mine.shape[:2], bool)
    for box in boxes:
        x0, y0, x1, y1 = clipped(box, 30)
        keep[y0:y1, x0:x1] = False
    a, b = theirs[keep][::9], mine[keep][::9]
    out = np.empty_like(mine)
    for c in range(3):
        use = np.ones(len(a), bool)
        for _ in range(3):
            gain, offset = np.polyfit(a[use, c], b[use, c], 1)
            miss = np.abs(b[:, c] - (gain * a[:, c] + offset))
            use = miss < max(2.5 * float(np.median(miss[use])), 1.0)
        gain = float(np.clip(gain, 0.6, 1.6)) if abs(gain) > 1e-3 else 1.0
        out[..., c] = (mine[..., c] - offset) / gain
    return out


def silhouette(frame: np.ndarray, plate: np.ndarray, box: list[int], shrink: int) -> np.ndarray:
    """Where an animal is inside ``box`` of a composite frame: what differs from the plate.

    Returns a full-frame mask, narrowed by ``shrink`` px so that edges and thin legs fall away.
    """
    x0, y0, x1, y1 = clipped(box)
    mask = np.zeros(frame.shape[:2], np.uint8)
    apart = np.abs(frame[y0:y1, x0:x1].astype(int) - plate[y0:y1, x0:x1].astype(int)).sum(axis=2)
    mask[y0:y1, x0:x1] = apart > 36
    if shrink > 0:
        mask = cv2.erode(mask, np.ones((2 * shrink + 1, 2 * shrink + 1), np.uint8))
    return mask.astype(bool)


def ncc(a: np.ndarray, b: np.ndarray) -> float:
    """Normalised correlation of two vectors (1 when they agree up to gain and offset)."""
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))


def standing(mine: np.ndarray, theirs: np.ndarray, plate: np.ndarray, frame_c: np.ndarray,
             plate_bgr: np.ndarray, box: list[int], height: int) -> dict:  # fmt: skip
    """How well one animal stands where the composite has it (``mine`` is tone-corrected)."""
    mask = silhouette(frame_c, plate_bgr, box, int(np.clip(0.025 * height, 2, 5)))
    if mask.sum() < 30:
        return {"present": False, "same": False, "ncc": 0.0, "d_comp": None, "d_plate": None}
    d_comp = float(np.linalg.norm(mine[mask] - theirs[mask], axis=1).mean())
    d_plate = float(np.linalg.norm(mine[mask] - plate[mask], axis=1).mean())
    d_ref = float(np.linalg.norm(theirs[mask] - plate[mask], axis=1).mean())
    x0, y0, x1, y1 = clipped(box)
    sub = mask[y0:y1, x0:x1]
    shape = ncc(mine[y0:y1, x0:x1, 0][sub], theirs[y0:y1, x0:x1, 0][sub])
    return {
        "present": bool(d_plate >= PRESENT * d_ref),
        "same": bool(d_comp <= max(SAME_FLOOR, SAME * d_ref) and shape >= NCC_MIN),
        "ncc": round(shape, 3),
        "d_comp": round(d_comp, 1),
        "d_plate": round(d_plate, 1),
    }


def strays(mine: np.ndarray, plate: np.ndarray, boxes: list[list[int]], ground: float) -> int:
    """Animal-sized changed patches away from every animal (cast shadows included)."""
    apart = np.linalg.norm(mine - plate, axis=2) > STRAY_DE
    keep = np.ones(apart.shape, bool)
    keep[: max(int(ground) - 340, 0)] = False  # nothing animal-sized stands in the sky
    for box in boxes:
        x0, y0, x1, y1 = clipped(box, 26)
        keep[y0 : y1 + 14, x0:x1] = False
    patch = cv2.morphologyEx(
        (apart & keep).astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)
    )
    count, _, stats, _ = cv2.connectedComponentsWithStats(patch, 8)
    return int(sum(stats[k, cv2.CC_STAT_AREA] >= STRAY_AREA for k in range(1, count)))


def detail(frame: np.ndarray) -> np.ndarray:
    """Lab minus its own local mean: what is left is edges and texture, not the animal's tone."""
    return frame - cv2.GaussianBlur(frame, (0, 0), 6)


def follow(frame: np.ndarray, reference: np.ndarray, mask: np.ndarray, box: list[int]) -> dict:
    """Find the composite's walker in ``frame`` (both Lab, tone-corrected) near its plan.

    The walker's picture in the composite (``reference`` inside ``box``, only where ``mask``
    says it is the animal) is searched for in ``frame`` around its planned place at a few sizes,
    by normalised correlation of the pictures' details (an animal of nearly the colour of the
    grass behind it still has its outline). Returns where the best match sits (middle x and
    feet y), the size it matched at (share of the composite's) and its correlation.
    """
    x0, y0, x1, y1 = clipped(box)
    w = x1 - x0
    keep = mask[y0:y1, x0:x1]
    template = detail(reference)[y0:y1, x0:x1]
    wx0, wy0, wx1, wy1 = clipped([x0 - int(0.7 * w) - 10, y0 - 30, x1 + int(0.7 * w) + 10, y1 + 30])
    window = detail(frame)[wy0:wy1, wx0:wx1]
    best: dict | None = None
    for scale in SCALES:
        t = cv2.resize(template, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        m = cv2.resize(keep.astype(np.float32), (t.shape[1], t.shape[0])) > 0.5
        if t.shape[0] >= window.shape[0] or t.shape[1] >= window.shape[1] or m.sum() < 20:
            continue
        weight = np.repeat(m[..., None].astype(np.float32), 3, axis=2)
        score = cv2.matchTemplate(window, t, cv2.TM_CCORR_NORMED, mask=weight)
        _, high, _, where = cv2.minMaxLoc(score)
        if best is None or high > best["corr"]:
            best = {
                "corr": float(high),
                "scale": scale,
                "x": wx0 + where[0] + t.shape[1] / 2,
                "feet": wy0 + where[1] + t.shape[0],
            }
    if best is None:
        return {"found": False}
    best.update(found=True, cx=(x0 + x1) / 2, feet_wanted=y1)
    return best


def check(item: str, draw: str) -> dict:
    """Compare ``draws/draw<draw>.mp4`` with ``design/composite.json`` and write the verdict."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    mine = restage.read_frames(folder / "draws" / f"draw{draw}.mp4")
    theirs = restage.read_frames(folder / "design" / "composite.mp4")
    plate_bgr = cv2.resize(cv2.imread(str(folder / "design" / "plate.png")), restage.SIZE)
    plate = lab(plate_bgr)
    count = min(len(mine), len(theirs))
    animals, places, ground = report["animals"], report["places"], report["ground"]
    heights = [a["height"] for a in animals]
    answer_order = heights == sorted(heights, reverse=not report["ascending"])
    cuts = report["cuts"]
    # per part (one walk each): the first frame of its pause before the walk, the last frame
    # of its pause after it (a part that ends with its animal still late is a jump at the cut)
    firsts = [FIRST_STILL, *cuts]
    lasts = [c - 1 for c in cuts] + [count - 1]
    stops = [min(f, count - 1) for pair in zip(firsts, lasts) for f in pair]

    states, still_strays, worst = [], [], {}
    for k in stops:
        boxes = [p["box"] for p in places[k]]
        frame = lab(mine[k])
        reference = lab(theirs[k])
        frame = evened(frame, reference, boxes)
        row = [standing(frame, reference, plate, theirs[k], plate_bgr, boxes[i], heights[i])
               for i in range(len(animals))]  # fmt: skip
        states.append([bool(r["present"] and r["same"]) for r in row])
        still_strays.append(strays(frame, plate, boxes, ground))
        for i, r in enumerate(row):
            for key in ("d_comp", "ncc"):
                if r[key] is not None:
                    pick = max if key == "d_comp" else min
                    worst[key] = pick(worst.get(key, r[key]), r[key])

    walks = []
    for i, a in enumerate(animals):
        walk = a["walk"]
        if not walk:
            continue
        seen = near = sized = still_ok = 0
        sizes, misses = [], []
        for k in range(walk["moving"][0], min(walk["moving"][1], count), EVERY):
            boxes = [p["box"] for p in places[k]]
            planned = boxes[i]
            reference = lab(theirs[k])
            frame = evened(lab(mine[k]), reference, boxes)
            mask = silhouette(theirs[k], plate_bgr, planned, 0)
            seen += 1
            got = follow(frame, reference, mask, planned)
            if not got["found"]:
                continue
            # Omni walks at its own pace: the walker may be where the plan has it within LAG frames
            ahead = range(max(k - LAG, 0), min(k + LAG + 1, count))
            dx = min(abs(got["x"] - (places[j][i]["box"][0] + places[j][i]["box"][2]) / 2)
                     for j in ahead)  # fmt: skip
            dy = abs(got["feet"] - got["feet_wanted"])
            tall = planned[3] - planned[1]
            looks = got["corr"] >= CORR_MIN
            near += bool(looks and dx <= NEAR * (planned[2] - planned[0]) + 15
                         and dy <= GROUND_TOL * tall + 12)  # fmt: skip
            sized += bool(looks and abs(got["scale"] - 1) <= SIZE_TOL + 0.005)
            sizes.append(got["scale"])
            misses.append(dx)
            # the animals that stand must stay (the prompt says they stay perfectly still)
            row = [standing(frame, reference, plate, theirs[k], plate_bgr, boxes[j], heights[j])
                   for j in range(len(animals)) if j != i]  # fmt: skip
            still_ok += all(r["present"] and r["same"] for r in row)
        walks.append({
            "animal": i,
            "species": a["species"],
            "sampled": seen,
            "near_share": round(near / max(seen, 1), 3),
            "size_share": round(sized / max(seen, 1), 3),
            "size_median": round(float(np.median(sizes)), 2) if sizes else None,
            "miss_px_median": round(float(np.median(misses)), 1) if misses else None,
            "others_kept_share": round(still_ok / max(seen, 1), 3),
        })  # fmt: skip

    by_animal = {w["animal"]: w for w in walks}
    parts = []
    for k, animal in enumerate(report["order"]):
        walk = by_animal.get(animal)
        parts.append({
            "part": k,
            "animal": animal,
            "stills_right": bool(all(states[2 * k]) and all(states[2 * k + 1])),
            "stray_free": bool(still_strays[2 * k] == 0 and still_strays[2 * k + 1] == 0),
            "walk_ok": bool(
                walk is not None and walk["sampled"] >= MIN_SAMPLED
                and walk["near_share"] >= WALK_SHARE and walk["size_share"] >= SIZE_SHARE
            ),
            "walk_score": round(min(walk["near_share"], walk["size_share"]), 3) if walk else 0.0,
            "others_kept": walk["others_kept_share"] if walk else 0.0,
        })  # fmt: skip

    result = {
        "item": item,
        "draw": draw,
        "frames": count,
        "frames_wanted": len(theirs),
        "answer_order_in_composite": answer_order,
        "stills": stops,
        "states_right": states,
        "strays_at_stills": still_strays,
        "worst_d_comp": worst.get("d_comp"),
        "worst_ncc": worst.get("ncc"),
        "walks": walks,
        "parts": parts,
    }
    result["order_kept"] = bool(
        answer_order
        and all(all(s) for s in states)
        and max(still_strays) == 0
        and all(w["sampled"] >= MIN_SAMPLED and w["near_share"] >= WALK_SHARE
                and w["size_share"] >= SIZE_SHARE for w in walks)
        and count >= len(theirs) - 2
    )  # fmt: skip
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


def assemble(item: str, draws: list[int], number: int) -> dict:
    """Draw ``number`` from the part of each segment that passes this check best.

    The parts of a part-by-part draw are independent Omni requests (one walk each), so the parts
    of different draws can be joined. For every part the draw is chosen whose walker follows its
    plan best, then the one whose pauses are right and free of strays, then the one whose
    standing animals stayed (``restage.keep_still`` puts the stills of the composite back, so a
    standing animal that Omni moved matters less than a walker that is late, too large or gone).
    ``restage.best_parts`` scores a part by its distance from the composite instead, which does
    not see a walker that is late, too large or gone.
    """
    folder = restage.item_dir(item)
    spec = json.loads((folder / "design" / "polish.json").read_text())
    composite = restage.read_frames(folder / "design" / "composite.mp4")
    bounds = [0, *spec["cuts"], len(composite)]
    verdicts = {d: check(item, str(d)) for d in draws}
    clips, chosen = [], []
    for k in range(len(bounds) - 1):
        want = bounds[k + 1] - bounds[k]
        ready = {}
        for d in draws:
            raw = folder / "draws" / f"draw{d}.part{k}.raw.mp4"
            clip = restage.fitted(restage.read_frames(raw), want) if raw.exists() else []
            if len(clip) == want:
                ready[d] = clip
        rank = {
            d: (
                verdicts[d]["parts"][k]["walk_ok"],
                verdicts[d]["parts"][k]["walk_score"],
                verdicts[d]["parts"][k]["stills_right"] and verdicts[d]["parts"][k]["stray_free"],
                verdicts[d]["parts"][k]["others_kept"],
            )
            for d in ready
        }
        best = max(rank, key=lambda d: rank[d])
        scores = {str(d): list(map(float, v)) for d, v in rank.items()}
        chosen.append({"part": k, "draw": best, "scores": scores})
        clips.append(ready[best])
    prepare.write_video(
        restage.join_parts(clips, spec["cuts"]), folder / "draws" / f"draw{number}.mp4", restage.FPS
    )
    first = json.loads((folder / "draws" / f"draw{chosen[0]['draw']}.json").read_text())
    record = {"item": item, "draw": number, "kind": "restage:composite-edit, best parts by check",
              "text": first["text"], "started": first["started"], "status": "ok",
              "key": first["key"], "interaction_id": first.get("interaction_id"),
              "elapsed_s": first.get("elapsed_s"), "parts_from": chosen, "errors": []}  # fmt: skip
    (folder / "draws" / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return record


if __name__ == "__main__":
    if sys.argv[1] == "assemble":  # assemble ITEM NUMBER DRAW...
        for part in assemble(sys.argv[2], [int(v) for v in sys.argv[4:]], int(sys.argv[3]))[
            "parts_from"
        ]:
            print(sys.argv[2], "part", part["part"], "draw", part["draw"], part["scores"])
        sys.exit()
    for name in sys.argv[2:]:
        r = check(name, sys.argv[1])
        print(
            r["item"],
            "draw",
            r["draw"],
            "frames",
            r["frames"],
            "/",
            r["frames_wanted"],
            "stills",
            ["".join("Y" if v else "n" for v in s) for s in r["states_right"]],
            "strays",
            r["strays_at_stills"],
            "walks",
            [
                (w["species"], w["near_share"], w["size_share"], w["others_kept_share"])
                for w in r["walks"]
            ],
            "kept",
            r["order_kept"],
        )
