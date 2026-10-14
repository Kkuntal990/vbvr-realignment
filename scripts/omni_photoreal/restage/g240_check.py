"""G-240/00004 ring videos checked against their composite: every ring, every coaster, no extras.

For every third frame of the video and every still moment the check compares the video with the
composite (``design/composite.mp4`` and its report ``composite.json``). The evidence for a ring is
"thin dark structure that the first photograph does not have": the black-hat of the V channel
(a 15 px kernel keeps bands thinner than that: the rubber ring, not a hand's shadow or the mat)
minus the first photograph's. Pixels within ``HAND_GROW`` px of the composite's hand are left out.

* every ring that is wholly in the picture (carried, lowered or lying on its coaster) has the
  composite's width within 6 percent and its middle within 14 px of the composite's, measured the
  same way on both videos;
* a ring on its coaster is wholly there (it darkens at least half as much of its band as the
  composite's does) and a coaster that has not had its ring yet has none: at the still moments,
  at the end and in every other frame;
* the four pieces (triangle, pentagon, teal and yellow coaster) match the composite, so a doubled
  coaster fails; nothing else on the mat differs from the composite by more than a smooth change
  of light: no blob of changed pixels away from the hand and the ring;
* nothing ring-like appears anywhere the composite has none.

The boolean is ``rings_kept``. Calibration: the composite re-encoded must pass and each wrong video
(a ring 30 percent larger that shrinks to fit, the yellow ring as large as the teal one's, a
doubled coaster, the rings on the triangle and the pentagon, no second ring) must fail.

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g240_check.py NAME.mp4 [...]
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g240_check.py --calibrate
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g240_rings  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

ITEM = g240_rings.ITEM
W, H = restage.SIZE
STEP = 3  # every third frame is looked at
KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))  # black-hat: bands thinner than it
EVIDENCE = 22  # black-hat gain over the first photograph that marks a ring pixel
HAND_GROW = 21  # px round the composite's hand that are not looked at for rings
SIZE_TOLERANCE = 0.06  # of the composite's width
SIZE_SLACK = 2.0  # px, the blur of the two edges
POSITION_LIMIT = 14.0  # px between the middles of a ring in the video and in the composite
SET_SHARE = 0.50  # a ring on its coaster darkens at least this share of the composite's band
BARE_SHARE = 0.25  # and a coaster without a ring at most this share
PIECE_LIMIT = 13.0  # CIE76, mean over a piece's inner patch, video against composite
CHANGED = 14.0  # CIE76 (smoothed) that counts as changed
STRAY_AREA = 1500  # px of a changed blob (after opening) that is "piece-sized"
STRAY_PX = 6000  # and the most changed px that may remain
EXTRA_EVIDENCE = 38  # gain that counts as a ring-like thing where the composite has none ...
EXTRA_PX = 300  # ... when this many px have it
KEEP_OUT = 31  # px round the hand and the carried ring that are not compared with the composite


def value(frame: np.ndarray) -> np.ndarray:
    """The V channel of HSV."""
    return frame.max(axis=2)


def thin_dark(frame: np.ndarray) -> np.ndarray:
    """Black-hat of the V channel: how much darker a pixel is than its surroundings, if thin."""
    return cv2.morphologyEx(value(frame), cv2.MORPH_BLACKHAT, KERNEL).astype(np.int16)


def delta_e(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-pixel CIE76 distance between two BGR images, smoothed a little."""
    lab_a = cv2.cvtColor(a.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    lab_b = cv2.cvtColor(b.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    return cv2.GaussianBlur(np.linalg.norm(lab_a - lab_b, axis=2), (0, 0), 2.0)


def tone_shift(mine: np.ndarray, theirs: np.ndarray, keep_out: np.ndarray) -> np.ndarray:
    """The smooth colour shift of this frame of the video from the composite.

    Omni may light the whole table a little differently. It is measured outside the hand and the
    ring, smoothed, and added to the composite before the two are compared.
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


def ring_band(gain: np.ndarray, skin: np.ndarray, centre: list[float],
              half: tuple[float, float]) -> dict | None:  # fmt: skip
    """The ring near ``centre``: the extent of its evidence (None if there is none).

    ``gain`` is the black-hat gain over the first photograph and ``skin`` the (grown) hand mask.
    """
    x, y = int(round(centre[0])), int(round(centre[1]))
    hx, hy = int(round(half[0])), int(round(half[1]))
    x0, x1, y0, y1 = max(x - hx, 0), min(x + hx, W), max(y - hy, 0), min(y + hy, H)
    mask = ((gain[y0:y1, x0:x1] > EVIDENCE) & (skin[y0:y1, x0:x1] == 0)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = [k for k in range(1, count) if stats[k, cv2.CC_STAT_AREA] >= 25]
    if not keep:
        return None
    xs0 = min(stats[k, cv2.CC_STAT_LEFT] for k in keep)
    xs1 = max(stats[k, cv2.CC_STAT_LEFT] + stats[k, cv2.CC_STAT_WIDTH] for k in keep)
    ys0 = min(stats[k, cv2.CC_STAT_TOP] for k in keep)
    return {"width": float(xs1 - xs0), "x": x0 + (xs0 + xs1) / 2.0, "top": float(y0 + ys0)}


def band_share(gain: np.ndarray, skin: np.ndarray, band: np.ndarray, full: float) -> float:
    """How much of the composite's ring band (its gain, free of the hand) the video darkens."""
    use = (band > 0) & (skin == 0)
    if use.sum() < 0.3 * (band > 0).sum():
        return 1.0  # the hand covers most of it: nothing to say
    return float(np.clip(gain[use], 0, None).mean() / full)


def check(video: Path, out: Path) -> dict:
    """Compare ``video`` with the composite of the item."""
    folder = restage.item_dir(ITEM) / "design"
    report = json.loads((folder / "composite.json").read_text())
    masks = np.load(folder / "g240_layers.npz")
    layers, hands = masks["layers"], masks["hands"]
    mine = restage.read_frames(video)
    theirs = restage.read_frames(folder / "composite.mp4")
    count = min(len(mine), len(theirs))
    sampled = sorted(set(range(0, count, STEP)) | set(report["stills"]) | {count - 1}
                     | {m["lower"][1] + 1 for m in report["moves"]})  # fmt: skip
    sampled = [k for k in sampled if k < count]
    rings = report["rings"]
    first = theirs[0]
    gain_first = thin_dark(first)
    # each ring's band: where the composite, once both rings lie on their coasters, is darker
    settled = thin_dark(theirs[report["settled"]]) - gain_first
    bands, full = {}, {}
    for name in rings:
        cx, cy = report["coasters"][name]
        ow, oh = report["ring_outer"][name]
        window = np.zeros((H, W), np.uint8)
        axes = (int(ow / 2 + 8), int(oh / 2 + 8))
        cv2.ellipse(window, (int(cx), int(cy)), axes, 0, 0, 360, 1, -1)
        bands[name] = ((settled > EVIDENCE) & (window > 0)).astype(np.uint8)
        full[name] = float(settled[bands[name] > 0].mean())
    worst = {"size": 0.0, "position": 0.0, "piece": 0.0, "stray_px": 0, "stray_blobs": 0,
             "extra_px": 0, "set_share_min": 9.0, "bare_share_max": 0.0}  # fmt: skip
    bad: list[dict] = []
    stills = []
    for k in sampled:
        keep_out = grown(layers[k], KEEP_OUT)
        skin = grown(hands[k], HAND_GROW)
        tone = tone_shift(mine[k], theirs[k], keep_out)
        toned = np.clip(theirs[k].astype(np.float32) + tone, 0, 255).astype(np.uint8)
        gain_mine = thin_dark(mine[k]) - gain_first
        gain_theirs = thin_dark(theirs[k]) - gain_first
        problems: list[str] = []
        for r, name in enumerate(rings):
            state = report["states"][k][r]
            if state == "absent":
                share = band_share(gain_mine, skin, bands[name], full[name])
                worst["bare_share_max"] = max(worst["bare_share_max"], share)
                if share > BARE_SHARE:
                    problems.append(f"{name} coaster has a ring before its move ({share:.2f})")
                continue
            if report["inside"][k][r]:
                scale = report["scales"][k][r] or 1.0
                ow, oh = report["ring_outer"][name]
                half = (ow * scale / 2 + 22, oh * scale / 2 + 22)
                a = ring_band(gain_mine, skin, report["centres"][k][r], half)
                b = ring_band(gain_theirs, skin, report["centres"][k][r], half)
                if a is None or b is None:
                    problems.append(f"{name} ring not found")
                else:
                    size = max(abs(a["width"] - b["width"]) - SIZE_SLACK, 0.0) / b["width"]
                    place = float(np.hypot(a["x"] - b["x"], a["top"] - b["top"]))
                    worst["size"] = max(worst["size"], size)
                    worst["position"] = max(worst["position"], place)
                    if size > SIZE_TOLERANCE:
                        problems.append(f"{name} ring width {a['width']:.0f} px, "
                                        f"composite {b['width']:.0f} px")  # fmt: skip
                    if place > POSITION_LIMIT:
                        problems.append(f"{name} ring {place:.0f} px from its place")
            if state == "set":
                share = band_share(gain_mine, skin, bands[name], full[name])
                worst["set_share_min"] = min(worst["set_share_min"], share)
                if share < SET_SHARE:
                    problems.append(f"{name} coaster lacks its ring ({share:.2f})")
        # the pieces: the inner patch of each against the composite, away from the hand and ring
        free = 1 - keep_out
        difference = delta_e(mine[k], toned)
        for piece in report["pieces"]:
            patch = np.zeros((H, W), np.uint8)
            cv2.ellipse(patch, tuple(int(v) for v in piece["centre"]),
                        (piece["rx"], piece["ry"]), 0, 0, 360, 1, -1)  # fmt: skip
            use = (patch > 0) & (free > 0)
            if use.sum() < 0.5 * (patch > 0).sum():
                continue
            gap = float(difference[use].mean())
            worst["piece"] = max(worst["piece"], gap)
            if gap > PIECE_LIMIT:
                problems.append(f"{piece['name']} differs from the composite ({gap:.1f})")
        # nothing piece-sized has changed away from the hand and the ring
        changed = ((difference > CHANGED) & (free > 0)).astype(np.uint8)
        changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        blobs, _, stats, _ = cv2.connectedComponentsWithStats(changed, 8)
        areas = [int(stats[j, cv2.CC_STAT_AREA]) for j in range(1, blobs)]
        stray_blobs, stray_px = int(sum(a >= STRAY_AREA for a in areas)), int(sum(areas))
        worst["stray_blobs"] = max(worst["stray_blobs"], stray_blobs)
        worst["stray_px"] = max(worst["stray_px"], stray_px)
        if stray_blobs or stray_px >= STRAY_PX:
            problems.append(f"{stray_blobs} changed blobs, {stray_px} px away from the hand")
        # nothing ring-like that the composite does not have
        own = cv2.dilate((gain_theirs > EVIDENCE).astype(np.uint8), np.ones((15, 15), np.uint8))
        extra = ((gain_mine > EXTRA_EVIDENCE) & (own == 0) & (free > 0)).astype(np.uint8)
        extra = cv2.morphologyEx(extra, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        worst["extra_px"] = max(worst["extra_px"], int(extra.sum()))
        if extra.sum() >= EXTRA_PX:
            problems.append(f"{int(extra.sum())} ring-like px where the composite has none")
        if problems:
            bad.append({"frame": k, "problems": problems})
        if k in report["stills"] or k == count - 1:
            stills.append({"frame": k, "ok": not problems})
    result = {
        "item": ITEM, "video": video.name, "frames": count, "frames_wanted": len(theirs),
        "sampled": len(sampled), "worst": {k: round(float(v), 3) for k, v in worst.items()},
        "stills_ok": [s["ok"] for s in stills], "bad_frames": len(bad), "bad": bad[:12],
    }  # fmt: skip
    result["rings_kept"] = bool(not bad and count >= len(theirs) - 2)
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
    for variant in g240_rings.VARIANTS:
        if variant == "right":
            continue
        path = calib / f"wrong_{variant}.mp4"
        if not path.exists():
            g240_rings.build(variant, path)
        paths.append(path)
    for path in paths:
        r = check(path, path.with_suffix(".check.json"))
        first = r["bad"][0] if r["bad"] else None
        print(ITEM, path.name, "rings_kept", r["rings_kept"], "bad frames", r["bad_frames"],
              "worst", r["worst"], "first", first)  # fmt: skip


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
        print(ITEM, name, "rings_kept", r["rings_kept"], "bad frames", r["bad_frames"],
              "worst", r["worst"], "stills", stills)  # fmt: skip


if __name__ == "__main__":
    main()
