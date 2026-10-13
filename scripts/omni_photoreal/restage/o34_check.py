"""O-34/00004 videos checked against the composite: where the string is, and where it is not.

Usage (from the worktree root; a name is a video in ``draws/``, e.g. ``draw3`` or ``draw20.still``,
or a path):

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o34_check.py draw1 draw20
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o34_check.py --assemble 1 2 3 \
        --number 20
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o34_check.py --settle draw20 \
        draw20.still

The string must be where the composite has it and nowhere else:

* at every still moment (the middle of the 8-frame pauses after each segment) and in the last
  frame, inside each segment's band the string is there (the composite's own string pixels are
  red in the video too) for the segments laid by then, and absent for the later ones;
* in every second frame the stretches laid so far stay (nothing fades, moves or goes missing) and
  there is no red line anywhere else on the lawn: red the composite does not have, away from
  the string and the spool (a 4-1-5 line standing before the spool has been to head 4);
* the last frame is close to the last photograph, and no object stands in it that the last
  photograph does not have (the cane that did not leave).

``tool_kept`` (not part of ``string_kept``) asks for the spool where the composite has it at every
still moment, and for none once the cane has left.

The part-by-part draws (one Omni request per segment of the clip) are judged part by part as
well: ``--assemble`` joins, for every part, the draw whose part keeps the string and the tool, and
among those the one nearest the composite. ``restage best-parts`` scores a part by its mean pixel
distance from the composite, which on this lawn is the re-rendered grass and says nothing about a
thin string, so this does the choosing instead.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

SOURCE = restage.RUN.parent / "eval500-r12" / "O-34" / "00004" / "design"
ITEM = "O-34/00004"
BAND = 8  # px either side of a segment's line
SPOOL_ZONE = 36  # px around the composite's spool where red (the spool itself) is not judged
LAWN = (slice(150, 720), slice(250, 1010))  # rows, columns where the lawn and the string are
EVERY = 2
PRESENT, ABSENT_PX, KEPT_ALWAYS = 0.80, 15, 0.60
STRAY_PX, STRAY_LONG = 30, 20  # a stray red line: area of long thin bits of new red, their length
LAST_LIMIT = 14.0  # mean absolute colour distance (tone shift removed) of the last frame
PATCH_LIMIT = 30.0  # the strongest 8 blocks of a still frame's difference from the composite
TOOL_NEAR = 34  # px between the spool and the composite's at a still moment
TOOL_FRAMES, CANE_ZONE = 6, 45  # frames of slack for the tool, and the width of its cane's zone
FOLDER = restage.item_dir(ITEM)


def red(frame: np.ndarray) -> np.ndarray:
    """Pixels of a strong red (the string, the spool, a flower) on a green lawn."""
    f = frame.astype(np.int16)
    return (f[..., 2] - f[..., 1] > 50) & (f[..., 2] > 130)


def warm(frame: np.ndarray) -> np.ndarray:
    """Pixels at least a little red against the lawn: where a string is, even in another tone."""
    f = frame.astype(np.int16)
    return (f[..., 2] - f[..., 1] > 25) & (f[..., 2] > 100)


def faint(frame: np.ndarray) -> np.ndarray:
    """Pixels that are even a dull red or brown against the lawn (a thread, a leaf, the cane)."""
    f = frame.astype(np.int16)
    return (f[..., 2] - f[..., 1] > 32) & (f[..., 2] > 90)


def band(segment: dict, shape: tuple) -> np.ndarray:
    """A mask of the pixels within ``BAND`` px of a segment's line."""
    mask = np.zeros(shape[:2], np.uint8)
    a, b = np.float32(segment["a"]), np.float32(segment["b"])
    cv2.line(mask, tuple(int(v) for v in a), tuple(int(v) for v in b), 1, 2 * BAND + 1)
    return mask.astype(bool)


def zone(shape: tuple, at: list | None, radius: int = SPOOL_ZONE) -> np.ndarray:
    """A disc around the spool (empty when the spool is out of the frame)."""
    mask = np.zeros(shape[:2], np.uint8)
    if at is not None:
        cv2.circle(mask, (int(at[0]), int(at[1])), radius, 1, -1)
    return mask.astype(bool)


def tone_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute colour distance of two frames with their overall tone difference removed."""
    d = a.astype(np.float32) - b.astype(np.float32)
    return float(np.abs(d - d.mean(axis=(0, 1))).mean())


def patch(a: np.ndarray, b: np.ndarray) -> float:
    """How strongly two still frames differ in a patch: the mean of their 8 worst 24-px blocks.

    The slow tone difference is taken out first; what is left in a few blocks is an object that
    one has and the other has not (the grass re-rendered everywhere stays far below it).
    """
    d = a.astype(np.float32) - b.astype(np.float32)
    d -= cv2.GaussianBlur(d, (0, 0), 40)
    blocks = cv2.resize(
        np.abs(d).mean(axis=2),
        (restage.SIZE[0] // 24, restage.SIZE[1] // 24),
        interpolation=cv2.INTER_AREA,
    )
    return float(np.sort(blocks.ravel())[-8:].mean())


def spools(frame: np.ndarray) -> list[tuple[float, float]]:
    """Centres of the red blobs thick enough to be a spool (the thin string opens away)."""
    thick = cv2.morphologyEx(red(frame).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(thick, 8)
    return [(float(centres[k][0]), float(centres[k][1])) for k in range(1, count)
            if stats[k][4] >= 120]  # fmt: skip


class Judge:
    """One video's frames against the composite, with every measure of this module."""

    def __init__(self, mine: list[np.ndarray]) -> None:
        self.report = json.loads((FOLDER / "design" / "composite.json").read_text())
        self.mine = mine
        self.theirs = restage.read_frames(FOLDER / "design" / "composite.mp4")
        self.last = cv2.imread(str(SOURCE / "natural_last.png"))
        self.count = min(len(mine), len(self.theirs))
        self.shape = self.theirs[0].shape
        self.segments = self.report["segments"]
        self.bands = [band(s, self.shape) for s in self.segments]
        self.lawn = np.zeros(self.shape[:2], bool)
        self.lawn[LAWN] = True
        self.cuts = [0, *self.report["cuts"], len(self.theirs)]
        self.laid_at = [0, *[s["laid"] for s in self.report["stills"]]]  # segments down in part k
        self.wide, self.grown = np.ones((7, 7), np.uint8), np.ones((11, 11), np.uint8)
        self.open = np.ones((9, 9), np.uint8)

    def stand(self, k: int, laid: int) -> dict:
        """Present/absent state of every segment and of the spool in frame ``k``."""
        k = min(k, self.count - 1)
        at = self.report["spool"][k]
        spool = zone(self.shape, at)
        seen = cv2.dilate(warm(self.mine[k]).astype(np.uint8), self.wide).astype(bool)
        reference = red(self.theirs[k])
        out: dict = {"frame": k, "laid": laid, "present": [], "extra_px": []}
        for j, region in enumerate(self.bands):
            if j < laid:
                wanted = reference & region & ~spool
                share = float(seen[wanted].mean()) if wanted.sum() >= 20 else 1.0
                out["present"].append(round(share, 3))
                out["extra_px"].append(0)
            else:
                extra = red(self.mine[k]) & region & ~spool
                out["present"].append(None)
                out["extra_px"].append(int(extra.sum()))
        # thick red blobs: the composite's own (the spool and the static red things of the scene,
        # a toy, flowers) must all be in the video, and the video may have no others
        wanted_blobs, found_blobs = spools(self.theirs[k]), spools(self.mine[k])

        def near(a: tuple, group: list) -> bool:
            return any(np.hypot(a[0] - b[0], a[1] - b[1]) <= TOOL_NEAR for b in group)

        out["tool_ok"] = bool(
            all(near(b, found_blobs) for b in wanted_blobs)
            and not any(not near(b, wanted_blobs) for b in found_blobs)
        )
        out["patch"] = round(patch(self.mine[k], self.theirs[k]), 2)
        out["string_ok"] = bool(
            all(s is None or s >= PRESENT for s in out["present"])
            and all(e <= ABSENT_PX for e in out["extra_px"])
            and out["patch"] <= PATCH_LIMIT
        )
        return out

    def tool(self, k: int) -> np.ndarray:
        """Where the tool is, or is within a few frames of being, in the composite."""
        mask = np.zeros(self.shape[:2], np.uint8)
        for j in range(max(k - TOOL_FRAMES, 0), min(k + TOOL_FRAMES, self.count - 1) + 1, 2):
            at = self.report["spool"][j]
            if at is not None:
                cv2.circle(mask, (int(at[0]), int(at[1])), SPOOL_ZONE, 1, -1)
                pole = np.float32(self.report["pole"]) - np.float32(at)
                end = np.float32(at) + pole / np.linalg.norm(pole) * 1000
                cv2.line(mask, (int(at[0]), int(at[1])), (int(end[0]), int(end[1])), 1, CANE_ZONE)
        return mask.astype(bool)

    def over(self, lo: int, hi: int) -> tuple[float, int]:
        """Over frames ``lo..hi`` (every second): the least share of laid string that stayed, and
        the most area of stray red lines (new red away from the string and the spool)."""
        kept, strays = 1.0, 0
        for k in range(lo, min(hi, self.count), EVERY):
            spool = zone(self.shape, self.report["spool"][k])
            seen = cv2.dilate(warm(self.mine[k]).astype(np.uint8), self.wide).astype(bool)
            reference = red(self.theirs[k]) & self.lawn & ~spool
            for region in self.bands:
                wanted = reference & region
                if wanted.sum() >= 30:
                    kept = min(kept, float(seen[wanted].mean()))
            allowed = cv2.dilate(warm(self.theirs[k]).astype(np.uint8), self.grown).astype(bool)
            # the tool (spool and cane, where the composite has it around now, Omni being a little
            # early or late) is not a line; nor is a thick red blob, the spool
            blob = cv2.morphologyEx(red(self.mine[k]).astype(np.uint8), cv2.MORPH_OPEN, self.open)
            blob = cv2.dilate(blob, np.ones((9, 9), np.uint8)).astype(bool)
            new = faint(self.mine[k]) & self.lawn & ~(allowed | self.tool(k) | blob)
            new = cv2.morphologyEx(new.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
            total, _, stats, _ = cv2.connectedComponentsWithStats(new, 8)
            area = sum(
                int(stats[i][4])
                for i in range(1, total)
                if max(stats[i][2], stats[i][3]) >= STRAY_LONG
            )
            strays = max(strays, area)
        return kept, strays

    def part(self, index: int) -> dict:
        """Part ``index`` of a part-by-part draw: its end frames and what lies between."""
        lo, hi = self.cuts[index], self.cuts[index + 1]
        start = self.stand(lo, self.laid_at[index])
        end = self.stand(hi - 1, self.laid_at[index + 1] if index < len(self.laid_at) - 1 else 4)
        kept, strays = self.over(lo, hi)
        ok = bool(
            start["string_ok"] and end["string_ok"] and (index == 0 or start["tool_ok"])
            and end["tool_ok"] and kept >= KEPT_ALWAYS and strays <= STRAY_PX
        )  # fmt: skip
        score = round(strays / 50 + (1 - kept) * 10 + end["patch"] / 10, 3)
        return {"part": index, "frames": [lo, hi], "kept_min": round(kept, 3),
                "stray_px": strays, "start": start["string_ok"] and start["tool_ok"],
                "end": end["string_ok"] and end["tool_ok"], "patch_end": end["patch"],
                "ok": ok, "score": score}  # fmt: skip

    def video(self) -> dict:
        """Every measure of the whole video."""
        stills = [self.stand(s["frame"], s["laid"]) for s in self.report["stills"]]
        ending = self.stand(self.count - 1, len(self.segments))
        kept, strays = self.over(0, self.count)
        last_distance = tone_distance(self.mine[self.count - 1], self.last)
        patch_last = patch(self.mine[self.count - 1], self.last)
        result = {
            "item": ITEM,
            "frames": self.count,
            "frames_wanted": len(self.theirs),
            "stills": stills,
            "end": ending,
            "stills_ok": [s["string_ok"] for s in stills] + [ending["string_ok"]],
            "laid_kept_min_share": round(kept, 3),
            "stray_red_px_max": int(strays),
            "first_frame_distance": round(tone_distance(self.mine[0], self.theirs[0]), 2),
            "last_frame_distance": round(last_distance, 2),
            "last_frame_patch": round(patch_last, 2),
            "tool_ok": [s["tool_ok"] for s in stills] + [ending["tool_ok"]],
            "parts": [self.part(k) for k in range(len(self.cuts) - 1)],
        }
        result["string_kept"] = bool(
            all(result["stills_ok"])
            and kept >= KEPT_ALWAYS
            and strays <= STRAY_PX
            and last_distance <= LAST_LIMIT
            and patch_last <= PATCH_LIMIT
            and self.count >= len(self.theirs) - 2
        )
        result["tool_kept"] = bool(all(result["tool_ok"]))
        return result


def check(name: str) -> dict:
    """Compare ``draws/<name>.mp4`` (or a path) with the composite; write ``<name>.check.json``."""
    video = Path(name) if "/" in name else FOLDER / "draws" / f"{name}.mp4"
    result = Judge(restage.read_frames(video)).video()
    result["video"] = video.name
    video.with_suffix(".check.json").write_text(json.dumps(result, indent=1))
    return result


def line(result: dict) -> str:
    """One line for the terminal."""
    stills = "".join("Y" if ok else "n" for ok in result["stills_ok"])
    tools = "".join("Y" if ok else "n" for ok in result["tool_ok"])
    parts = "".join("Y" if p["ok"] else "n" for p in result["parts"])
    return (
        f"{result['video']}: frames {result['frames']}/{result['frames_wanted']} stills {stills} "
        f"tool {tools} parts {parts} kept_min {result['laid_kept_min_share']} "
        f"stray_max {result['stray_red_px_max']} last_dist {result['last_frame_distance']} "
        f"last_patch {result['last_frame_patch']} string_kept {result['string_kept']} "
        f"tool_kept {result['tool_kept']}"
    )


def settle(name: str) -> dict:
    """``draws/<name>.mp4`` with everything still taken back from the composite (``.still.mp4``)."""
    exact = FOLDER / "design" / "composite.exact.mp4"  # lossless: no codec flicker read as motion
    return restage.keep_still(
        FOLDER / "draws" / f"{name}.mp4",
        exact if exact.exists() else FOLDER / "design" / "composite.mp4",
        FOLDER / "draws" / f"{name}.still.mp4",
        hold=False,
    )


def assemble(draws: list[int], number: int) -> dict:
    """Join into ``draws/draw<number>.mp4`` the best kept part of each segment over ``draws``.

    The draws are judged as they will be used, settled (``settle``: the still parts of the
    composite put back), so a part counts as kept when what Omni draws where things move is
    right; it must also be free of false lines as Omni drew it (the raw video), since a settled
    part can keep a remnant of one. Among the kept parts the lowest ``score`` (least stray red,
    most string kept, smallest patch at its end) is taken. A part no draw keeps is taken from the
    draw that comes nearest and reported as not kept. The last part, the empty lawn after the
    cane has gone, is the composite's own frames: Omni brings the cane back into a lawn that only
    holds still (6 of 6 takes).
    """
    spec = json.loads((FOLDER / "design" / "polish.json").read_text())
    cuts = spec["cuts"]
    composite = restage.read_frames(FOLDER / "design" / "composite.mp4")
    reports, clips = {}, {}
    for draw in draws:
        if not (FOLDER / "draws" / f"draw{draw}.still.mp4").exists():
            settle(f"draw{draw}")
        raw = restage.read_frames(FOLDER / "draws" / f"draw{draw}.mp4")
        settled = Judge(restage.read_frames(FOLDER / "draws" / f"draw{draw}.still.mp4")).video()
        drawn = Judge(raw).video()  # what Omni itself drew: a false line is not forgiven
        reports[draw] = []
        for a, b in zip(settled["parts"], drawn["parts"]):
            reports[draw].append({**a, "raw_stray_px": b["stray_px"],
                                  "ok": bool(a["ok"] and b["stray_px"] <= STRAY_PX),
                                  "score": round(a["score"] + b["stray_px"] / 50, 3)})  # fmt: skip
        clips[draw] = raw
    chosen, pieces = [], []
    for k in range(len(cuts) + 1):
        lo, hi = ([0, *cuts, len(composite)][k], [0, *cuts, len(composite)][k + 1])
        if k == len(cuts):
            pieces.append(composite[lo:hi])
            chosen.append({"part": k, "draw": "composite", "ok": True})
            continue
        options = sorted(draws, key=lambda d: (not reports[d][k]["ok"], reports[d][k]["score"]))
        best = options[0]
        pieces.append(clips[best][lo:hi])
        chosen.append({"part": k, "draw": best, "ok": reports[best][k]["ok"],
                       "scores": {str(d): reports[d][k]["score"] for d in draws},
                       "kept": {str(d): reports[d][k]["ok"] for d in draws}})  # fmt: skip
    prepare.write_video(restage.join_parts(pieces, cuts), FOLDER / "draws" / f"draw{number}.mp4",
                        restage.FPS)  # fmt: skip
    first = json.loads((FOLDER / "draws" / f"draw{chosen[0]['draw']}.json").read_text())
    record = {"item": ITEM, "draw": number, "kind": "restage:composite-edit, best parts (o34)",
              "text": first["text"], "started": first["started"], "status": "ok",
              "key": first["key"], "interaction_id": first.get("interaction_id"),
              "elapsed_s": first.get("elapsed_s"), "parts_from": chosen, "errors": []}  # fmt: skip
    (FOLDER / "draws" / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="videos to check (draw3, draw20.still, a path)")
    parser.add_argument("--assemble", nargs="+", type=int, help="draws to take parts from")
    parser.add_argument("--number", type=int, default=20)
    parser.add_argument("--settle", nargs="+", help="draws to settle (keep_still), e.g. draw20")
    args = parser.parse_args()
    for each in args.settle or []:
        print(each, settle(each))
    if args.assemble:
        for part in assemble(args.assemble, args.number)["parts_from"]:
            print("part", part["part"], "draw", part["draw"], "kept", part["ok"],
                  "scores", part.get("scores"), "kept by", part.get("kept"))  # fmt: skip
    for each in args.names:
        print(line(check(each)))
