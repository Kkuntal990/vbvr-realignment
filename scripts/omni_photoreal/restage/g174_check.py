"""G-174/00004 videos checked against their composite: every bowl where it should be.

``g174_bowls.py`` writes ``design/composite.json`` (per frame: every bowl's centre, size scale and
state, the share of each start and end place the tongs or the carried bowl cover, the tongs' tip),
``design/bare.png`` (the bare counter) and ``design/composite.mp4``. In the composite every bowl
keeps the first photograph's sprite from start to end (no bowl is replaced by the last
photograph's pixels). The check, on a video in ``draws/``, looks at the first photograph's eight
bowl places and the seven places of the line, in every ``EVERY``-th frame and in every frame of
the still moments:

* a place the composite has a bowl in (a bowl not yet moved at its start place, a moved one at
  its end place) must show that bowl, in its colours: the video differs from the composite there
  by at most ``COMPOSITE_DIFF`` grey levels (the place's own tone shift taken out), the contents
  (the middle of the bowl) by at most ``CONTENT_DIFF``, and it differs from the bare counter by at
  least ``PRESENT_DIFF`` (so a missing bowl fails);
* every other place (a moved bowl's old place, a bowl's end place before it arrives, the taken-out
  bowl's place) must look as the composite has it, bare;
* a place the tongs or the carried bowl cover in the composite at that frame is not judged, nor is
  a bowl in the middle of its move;
* at the still moments nothing bowl-sized may appear anywhere else (a duplicate bowl, a second
  pair of tongs): no blob of ``STRAY_PX`` px in which the video differs strongly from the
  composite away from every place and the tongs;
* no bowl changes its look at any time: in every sampled frame (the carried ones too) the colour
  of a bowl's contents and of the upper part of its rim, in CIE Lab, differs from the composite's
  by at most ``CONTENT_DE`` and ``RIM_DE``; the largest drift of each bowl from its own colour in
  the first frame is reported;
* in the end the seven bowls stand in one row, left to right from the largest to the smallest
  (the sizes of the plan; each rim in the video is within ``RIM_PX`` px, on average, of the
  composite's).

``order_kept`` is the verdict. ``--calibrate`` runs it on the composite (it must pass), on the
composite with a tone shift and a blur (it must pass) and on deliberately wrong videos made from
the composite (two bowls swapped, a bowl missing for a second, a bowl emptied, the pink bowl
gaining a blue rim as it lands; each must fail).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g174_check.py draw20.still.mp4
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g174_check.py --calibrate
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

ITEM = "G-174/00004"
EVERY = 3  # frames between sampled frames
COMPOSITE_DIFF = 30.0  # most mean grey difference of a place from the composite's
CONTENT_DIFF = 34.0  # the same for the middle of a bowl
PRESENT_DIFF = 6.0  # least difference of a bowl's place from the bare counter
STRAY_PX = 450  # a blob this large away from everything is a bowl or a pair of tongs
RIM_PX = 3.5  # most mean distance of a bowl's rim from the composite's rim at the end
CONTENT_DE = 14.0  # most Lab distance of a bowl's contents from the composite's
RIM_DE = 14.0  # the same for the upper part of its rim
HEIGHT, WIDTH = restage.SIZE[1], restage.SIZE[0]


def smooth(frame: np.ndarray) -> np.ndarray:
    """A slightly smoothed float copy (grain gone)."""
    return cv2.GaussianBlur(frame.astype(np.float32), (0, 0), 1.0)


def ellipse(ell: list[float], grow: float = 0.0) -> np.ndarray:
    """A boolean mask of an ellipse ``(cx, cy, rx, ry)`` grown by ``grow`` px."""
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    cv2.ellipse(mask, (round(ell[0]), round(ell[1])), (round(ell[2] + grow), round(ell[3] + grow)),
                0, 0, 360, 1, -1)  # fmt: skip
    return mask > 0


class Place:
    """A bowl place with its window and masks (inner, ring of counter, contents), made once."""

    def __init__(self, ell: list[float], others: np.ndarray) -> None:
        self.ell = ell
        r = 26
        top, bottom = max(int(ell[1] - ell[3]) - r, 0), min(int(ell[1] + ell[3]) + r, HEIGHT)
        left, right = max(int(ell[0] - ell[2]) - r, 0), min(int(ell[0] + ell[2]) + r, WIDTH)
        self.window = (slice(top, bottom), slice(left, right))
        crop = lambda m: m[self.window]  # noqa: E731
        self.inner = crop(ellipse(ell))
        self.ring = crop(ellipse(ell, 22) & ~ellipse(ell, 9) & ~others)
        self.middle = crop(ellipse([ell[0], ell[1], ell[2] * 0.55, ell[3] * 0.55]))

    def diffs(self, draw: np.ndarray, comp: np.ndarray, bare: np.ndarray,
              tongs: list | None) -> tuple[float, float, float]:  # fmt: skip
        """How this place of the video differs from the composite's and from the bare counter.

        Returns the mean grey difference from the composite over the whole place, over its middle
        (the bowl's contents), and from the bare counter over the whole place; each with the tone
        shift measured on a ring of counter round the place (clear of every other place and, when
        the tongs are near, of them) taken out.
        """
        ring = self.ring
        if tongs is not None:
            ring = ring.copy()
            y0, x0 = self.window[0].start, self.window[1].start
            ring[:, : max(int(tongs[0]) - 90 - x0, 0)] = ring[:, : max(int(tongs[0]) - 90 - x0, 0)]
            cut = max(int(tongs[1]) - 30 - y0, 0)
            xa, xb = int(tongs[0]) - 90 - x0, int(tongs[0]) + 90 - x0
            ring[cut:, max(xa, 0) : max(xb, 0)] = False
        out = []
        for reference, mask in ((comp, self.inner), (comp, self.middle), (bare, self.inner)):
            apart = draw[self.window] - reference[self.window]
            if ring.sum() > 150:
                apart = apart - np.median(apart[ring], axis=0)
            out.append(float(np.abs(apart[mask]).max(axis=1).mean()))
        return out[0], out[1], out[2]


def edges(frame: np.ndarray) -> np.ndarray:
    """Edge pixels of a (smoothed, float) frame: Canny on its grey levels."""
    grey = cv2.cvtColor(np.clip(frame, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    return cv2.Canny(grey, 18, 54) > 0


def rim_chamfer(video: np.ndarray, comp: np.ndarray, ell: list[float]) -> float:
    """How far the rim of the bowl at a place is from the composite's rim (px, mean).

    The edge pixels of both frames in a band round the rim (from 8 px inside to 6 px outside the
    place's outline); the mean distance from each one's edges to the nearest edge of the other,
    the larger of the two. A bowl of another size or place, or another bowl, is several px off.
    """
    zone = ellipse(ell, 6) & ~ellipse([ell[0], ell[1], ell[2] - 8, ell[3] - 8])
    ev, ec = edges(video) & zone, edges(comp) & zone
    if ec.sum() < 12:
        return 0.0  # the composite has no rim to follow here
    to_video = cv2.distanceTransform((~edges(video)).astype(np.uint8), cv2.DIST_L2, 3)
    to_comp = cv2.distanceTransform((~edges(comp)).astype(np.uint8), cv2.DIST_L2, 3)
    forward = float(to_video[ec].mean())
    backward = float(to_comp[ev].mean()) if ev.sum() >= 12 else forward
    return max(forward, backward)


def bowl_colours(frame: np.ndarray, report: dict, k: int, i: int) -> tuple | None:
    """A bowl's colours in frame ``k``: Lab medians of its contents and of its upper rim.

    The bowl is where the composite has it (its centre and size scale in that frame); the rim is
    the band between 0.80 and 0.95 of its radius above the line a fifth of its height under its
    centre (the tongs hold the lower rim). None when the bowl is not in the picture.
    """
    if report["states"][k][i] == "gone":
        return None
    cx, cy = report["centres"][k][i]
    scale = report["scales"][k][i]
    _, _, rx, ry = report["bowls"][i]["first_ellipse"]
    rx, ry = rx * scale, ry * scale
    x0, x1 = max(int(cx - rx) - 3, 0), min(int(cx + rx) + 4, WIDTH)
    y0, y1 = max(int(cy - ry) - 3, 0), min(int(cy + ry) + 4, HEIGHT)
    crop = cv2.cvtColor(frame[y0:y1, x0:x1].astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    q = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    contents = q < 0.45**2
    rim = (q > 0.80**2) & (q < 0.95**2) & (yy < cy + 0.2 * ry)
    if contents.sum() < 20 or rim.sum() < 20:
        return None
    return np.median(crop[contents], axis=0), np.median(crop[rim], axis=0)


def stray(draw: np.ndarray, comp: np.ndarray, ignore: np.ndarray) -> int:
    """The largest blob where the video differs strongly from the composite outside ``ignore``."""
    apart = draw - comp
    apart -= cv2.GaussianBlur(apart, (0, 0), 40)
    big = (np.abs(apart).sum(axis=2) > 110).astype(np.uint8)
    big = cv2.morphologyEx(big, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    big[ignore] = 0
    count, _, stats, _ = cv2.connectedComponentsWithStats(big, 8)
    return int(stats[1:, cv2.CC_STAT_AREA].max()) if count > 1 else 0


def check(video: Path, out: Path | None = None) -> dict:
    """Judge ``video`` against the composite; write ``<video>.check.json`` (or ``out``)."""
    folder = restage.item_dir(ITEM) / "design"
    report = json.loads((folder / "composite.json").read_text())
    bare = smooth(cv2.imread(str(folder / "bare.png")))
    mine, theirs = restage.read_frames(video), restage.read_frames(folder / "composite.mp4")
    count = min(len(mine), len(theirs))
    bowls = report["bowls"]
    still_frames = {
        k
        for m in report["moves"]
        for k in range(*(m["frames"]["still"][0:1] + [m["frames"]["still"][1] + 1]))
    }
    sampled = sorted({*range(0, count, EVERY), *still_frames, 5, count - 1} & set(range(count)))
    places = [(i, 0, b["first_ellipse"]) for i, b in enumerate(bowls)]
    places += [(i, 1, b["last_ellipse"]) for i, b in enumerate(bowls) if b["last_ellipse"]]
    everything = np.zeros((HEIGHT, WIDTH), bool)
    for _, _, ell in places:
        everything |= ellipse(ell, 14)
    objects = {}
    for i, which, ell in places:
        others = np.zeros((HEIGHT, WIDTH), bool)
        for j, which2, ell2 in places:
            if (j, which2) != (i, which):
                others |= ellipse(ell2, 4)
        objects[(i, which)] = Place(ell, others)
    look = {"content_de_max": 0.0, "rim_de_max": 0.0}
    drift: dict[str, dict[str, float]] = {b["name"]: {"content": 0.0, "rim": 0.0} for b in bowls}
    start_colours: dict[str, tuple] = {}
    comp_colours: dict[str, tuple] = {}
    failures: list[dict] = []
    margins = {"composite_diff_max": 0.0, "content_diff_max": 0.0, "present_diff_min": 999.0,
               "stray_px_max": 0.0}  # fmt: skip
    judged = skipped = 0
    for k in sampled:
        draw, comp = smooth(mine[k]), smooth(theirs[k])
        for i, which, ell in places:
            state = report["states"][k][i]
            if state in ("moving", "arriving") or report["covered"][k][2 * i + which] > 0.05:
                skipped += 1
                continue
            d_comp, d_mid, d_bare = objects[(i, which)].diffs(draw, comp, bare, report["tongs"][k])
            judged += 1
            present = (state == "start" and which == 0) or (state == "end" and which == 1)
            margins["composite_diff_max"] = max(margins["composite_diff_max"], d_comp)
            margins["content_diff_max"] = max(margins["content_diff_max"], d_mid)
            if present:
                margins["present_diff_min"] = min(margins["present_diff_min"], d_bare)
            bad = (
                d_comp > COMPOSITE_DIFF
                or d_mid > CONTENT_DIFF
                or (present and d_bare < PRESENT_DIFF)
            )
            if bad:
                failures.append(
                    {
                        "frame": k,
                        "bowl": bowls[i]["name"],
                        "place": ["start", "end"][which],
                        "wanted": "bowl" if present else "bare",
                        "d_comp": round(d_comp, 1),
                        "d_content": round(d_mid, 1),
                        "d_bare": round(d_bare, 1),
                        "still": k in still_frames,
                    }
                )
        for i, b in enumerate(bowls):  # no bowl changes its look
            if b["last_ellipse"] is None:
                continue
            c_mine = bowl_colours(mine[k], report, k, i)
            c_comp = bowl_colours(theirs[k], report, k, i)
            if c_mine is None or c_comp is None:
                continue
            comp_ref = comp_colours.setdefault(b["name"], c_comp)
            if max(float(np.linalg.norm(c_comp[n] - comp_ref[n])) for n in (0, 1)) > 6.0:
                continue  # the tongs or another bowl cover it in the composite itself
            start_colours.setdefault(b["name"], c_mine)
            de_content = float(np.linalg.norm(c_mine[0] - c_comp[0]))
            de_rim = float(np.linalg.norm(c_mine[1] - c_comp[1]))
            look["content_de_max"] = max(look["content_de_max"], de_content)
            look["rim_de_max"] = max(look["rim_de_max"], de_rim)
            first_c = start_colours[b["name"]]
            own = drift[b["name"]]
            own["content"] = max(own["content"], float(np.linalg.norm(c_mine[0] - first_c[0])))
            own["rim"] = max(own["rim"], float(np.linalg.norm(c_mine[1] - first_c[1])))
            if de_content > CONTENT_DE or de_rim > RIM_DE:
                failures.append({"frame": k, "bowl": b["name"], "what": "bowl changed its look",
                                 "content_de": round(de_content, 1), "rim_de": round(de_rim, 1),
                                 "still": k in still_frames})  # fmt: skip
        if k in still_frames:
            ignore = everything
            tongs = report["tongs"][k]
            if tongs is not None:
                ignore = ignore.copy()
                ignore[:, max(int(tongs[0]) - 150, 0) : int(tongs[0]) + 150] = True
            blob = stray(draw, comp, ignore)
            margins["stray_px_max"] = max(margins["stray_px_max"], blob)
            if blob >= STRAY_PX:
                failures.append({"frame": k, "what": "something bowl-sized appears elsewhere",
                                 "px": blob, "still": True})  # fmt: skip
    # the end: seven bowls in a row, largest to smallest
    final_k = count - 2
    final, final_comp = smooth(mine[final_k]), smooth(theirs[final_k])
    order = sorted((b for b in bowls if b["last_ellipse"]), key=lambda b: b["place"])
    planned = [b["size_px_last"] for b in order]
    chamfers = [rim_chamfer(final, final_comp, b["last_ellipse"]) for b in order]
    # the composite's sizes are the plan's, largest to smallest; the video's rims must follow them
    ordered = all(planned[j + 1] <= planned[j] + 0.5 for j in range(len(planned) - 1))
    ordered = ordered and all(c <= RIM_PX for c in chamfers)
    if not ordered:
        failures.append({"frame": final_k, "what": "row not as the plan (largest to smallest)",
                         "rim_px": [round(c, 1) for c in chamfers]})  # fmt: skip
    result = {
        "item": ITEM, "video": video.name, "frames": count, "frames_wanted": len(theirs),
        "sampled": len(sampled), "places_judged": judged, "places_skipped": skipped,
        "failures": len(failures),
        "failures_at_still_moments": sum(bool(f.get("still")) for f in failures),
        "margins": {k: round(v, 2) for k, v in margins.items()},
        "limits": {"composite_diff": COMPOSITE_DIFF, "content_diff": CONTENT_DIFF,
                   "present_diff": PRESENT_DIFF, "stray_px": STRAY_PX, "rim_px": RIM_PX},
        "end_rim_distance_px": [round(c, 2) for c in chamfers],
        "planned_widths_px": planned, "row_ordered": bool(ordered),
        "look_de_max": {k: round(v, 2) for k, v in look.items()},
        "look_limits": {"content_de": CONTENT_DE, "rim_de": RIM_DE},
        "drift_from_own_first_frame_de": {
            n: {k: round(v, 1) for k, v in d.items()} for n, d in drift.items()
        },
        "failed": failures[:30],
    }  # fmt: skip
    result["order_kept"] = bool(not failures and count >= len(theirs) - 2)
    path = out or video.with_suffix(".check.json")
    path.write_text(json.dumps(result, indent=1))
    return result


# ---- calibration
def surgery(
    name: str, frames: list[np.ndarray], report: dict, bare: np.ndarray
) -> list[np.ndarray]:
    """The composite's frames made wrong in one named way (or only slightly different)."""
    out = [f.copy() for f in frames]
    bowls = {b["name"]: b for b in report["bowls"]}
    if name == "tone_and_blur":
        return [cv2.GaussianBlur(np.clip(f.astype(np.float32) * 0.985 - 2, 0, 255).astype(np.uint8),
                                 (0, 0), 1.2) for f in out]  # fmt: skip
    if name == "wrong_two_swapped":  # pink and orange stand each other's place from landing on
        a, b = bowls["pink"], bowls["orange"]
        landing = next(m for m in report["moves"] if m["bowl"] == "orange")["frames"]["release"]
        for k in range(landing, len(out)):
            ea, eb = a["last_ellipse"], b["last_ellipse"]
            pa = (slice(int(ea[1] - 34), int(ea[1] + 34)), slice(int(ea[0] - 34), int(ea[0] + 34)))
            pb = (slice(int(eb[1] - 34), int(eb[1] + 34)), slice(int(eb[0] - 34), int(eb[0] + 34)))
            ca, cb = out[k][pa].copy(), out[k][pb].copy()
            out[k][pa], out[k][pb] = cb, ca
        return out
    if name == "wrong_bowl_missing_a_second":  # the green bowl is gone from its place for 24 frames
        e = bowls["green"]["last_ellipse"]
        still = next(m for m in report["moves"] if m["bowl"] == "green")["frames"]["still"]
        mask = np.zeros(out[0].shape[:2], np.uint8)
        cv2.ellipse(
            mask, (round(e[0]), round(e[1])), (round(e[2] + 12), round(e[3] + 12)), 0, 0, 360, 1, -1
        )
        soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 3)[..., None]
        for k in range(still[0] - 6, still[0] + 18):
            out[k] = np.clip(out[k] * (1 - soft) + bare * soft, 0, 255).astype(np.uint8)
        return out
    if name == "wrong_bowl_emptied":  # the brown bowl's contents are white from landing on
        e = bowls["brown"]["last_ellipse"]
        landing = next(m for m in report["moves"] if m["bowl"] == "brown")["frames"]["release"]
        mask = np.zeros(out[0].shape[:2], np.uint8)
        cv2.ellipse(
            mask,
            (round(e[0]), round(e[1])),
            (round(e[2] * 0.62), round(e[3] * 0.62)),
            0,
            0,
            360,
            1,
            -1,
        )
        soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 1.5)[..., None]
        for k in range(landing, len(out)):
            out[k] = np.clip(
                out[k] * (1 - soft) + np.float32([236, 238, 240]) * soft, 0, 255
            ).astype(np.uint8)
        return out
    if name == "wrong_pink_blue_rim":  # the pink bowl gains a blue rim as it lands
        e = bowls["pink"]["last_ellipse"]
        landing = next(m for m in report["moves"] if m["bowl"] == "pink")["frames"]["release"]
        outer = np.zeros(out[0].shape[:2], np.uint8)
        inner = np.zeros(out[0].shape[:2], np.uint8)
        cv2.ellipse(outer, (round(e[0]), round(e[1])), (round(e[2]), round(e[3])), 0, 0, 360, 1, -1)
        cv2.ellipse(inner, (round(e[0]), round(e[1])), (round(e[2] * 0.84), round(e[3] * 0.84)),
                    0, 0, 360, 1, -1)  # fmt: skip
        soft = cv2.GaussianBlur((outer - inner).astype(np.float32), (0, 0), 1.0)[..., None]
        for k in range(landing, len(out)):
            out[k] = np.clip(out[k] * (1 - soft) + np.float32([170, 80, 30]) * soft, 0, 255).astype(
                np.uint8
            )
        return out
    raise ValueError(name)


def calibrate() -> None:
    """The composite passes (also a little blurred and toned); three wrong videos fail."""
    folder = restage.item_dir(ITEM)
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "design" / "composite.mp4")
    bare = cv2.imread(str(folder / "design" / "bare.png")).astype(np.float32)
    (folder / "draws").mkdir(parents=True, exist_ok=True)
    cases = ["composite", "tone_and_blur", "wrong_two_swapped", "wrong_bowl_missing_a_second",
             "wrong_bowl_emptied", "wrong_pink_blue_rim"]  # fmt: skip
    for name in cases:
        if name == "composite":
            video = folder / "design" / "composite.mp4"
        else:
            video = folder / "draws" / f"{name}.mp4"
            prepare.write_video(surgery(name, frames, report, bare), video, restage.FPS)
        result = check(video, folder / "draws" / f"{name}.check.json")
        print(name, "order_kept", result["order_kept"], "failures", result["failures"],
              "margins", result["margins"], "look", result["look_de_max"],
              "rims", result["end_rim_distance_px"])  # fmt: skip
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
            print(
                path.name, "frames", r["frames"], "/", r["frames_wanted"], "places judged",
                r["places_judged"], "failures", r["failures"], "at stills",
                r["failures_at_still_moments"], "margins", r["margins"], "look", r["look_de_max"],
                "rims", r["end_rim_distance_px"], "order_kept", r["order_kept"],
            )  # fmt: skip
            for failure in r["failed"][:6]:
                print("    ", failure)
