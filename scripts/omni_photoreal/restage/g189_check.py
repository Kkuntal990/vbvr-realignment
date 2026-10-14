"""G-189/00004 videos checked against the composite: where the yarn is, and where it is not.

Usage (from the worktree root; a name is a video in ``draws/``, e.g. ``draw3`` or ``draw20.still``,
or a path):

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g189_check.py draw1 draw20
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g189_check.py --assemble 1 2 3 \
        --number 20
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g189_check.py --settle draw20
    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/g189_check.py --calibrate

The yarn must be where the composite has revealed it and nowhere else. In every second frame
(Omni may lead or lag the composite by ``LAG`` frames):

* the yarn is there along the stretch from the top rod to a spool's radius above the spool (the
  composite's own yarn pixels are red in the video too), at least ``PRESENT`` of them;
* the yarn is absent ahead of the spool: nothing of the yarn's red lies on the line beyond the
  spool (more than ``LEAD`` px past where the spool is, or may be) nor beyond the rods, which is
  what a yarn that comes in early, all at once, or grows faster than the tool would show;
* nothing of the yarn's red stands anywhere else (a second yarn, a second spool), away from what
  the composite has in red and from the spool;
* at the still moments (the start, the pauses at the two rods, the empty bench after the cane has
  gone) and in the last frame nothing else differs from the composite in a patch, and the last
  frame is close to the last photograph.

``yarn_kept`` is all of that. ``tool_kept`` (not part of ``yarn_kept``) asks for the spool where the
composite has it at the pauses and for none once the cane has left.

A take that is right but for a few frames in which the yarn dims or goes missing (the tool's
withdrawal shades it) is repaired, not thrown away: ``settle`` (keep_still, then ``repair``)
puts the yarn's zone back from the composite's own pixels, outside the composite's tool, in every
frame whose share present is under ``REPAIR_SHARE`` or that shows more than ``REPAIR_AHEAD`` px
of it ahead of the tool, and a part needing more than ``MAX_REPAIRED`` such frames is not kept.

The part-by-part draws (one Omni request per part between the cuts) are judged part by part:
``--assemble`` joins, for every part, the draw whose part keeps the yarn and the tool, and among
those the one nearest the composite; a part with no such draw (and the empty bench after the cane
has gone, where Omni brings the cane back) is the composite's own frames. ``--calibrate`` writes
videos that must fail (the whole yarn from the start, the yarn revealed twice as fast as the
spool, a second yarn elsewhere) and one that must pass (the composite softened and re-toned),
and checks them.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import prepare, restage

ITEM = "G-189/00004"
SOURCE = restage.RUN.parent / "eval500-r12" / "G-189" / "00004" / "design"
FOLDER = restage.item_dir(ITEM)
BAND = 7  # px either side of the yarn's line
LAG, LEAD = 3, 14  # frames Omni may lead or lag; px beyond the spool where yarn is not allowed
SPOOL_ZONE, DUE_BACK = 15, 12  # px: red about the spool is not judged; yarn due this far behind it
EVERY = 2
PRESENT, ABSENT_PX, STRAY_PX = 0.80, 20, 30
LAST_LIMIT, PATCH_LIMIT = 14.0, 30.0  # tone distance of the last frame; worst-8-blocks patch
TOOL_NEAR = 34  # px between the spool and the composite's at a pause


def strong(frame: np.ndarray) -> np.ndarray:
    """Pixels of the yarn's red (r - g > 90): not the orange of the wood."""
    f = frame.astype(np.int16)
    return (f[..., 2] - f[..., 1] > 90) & (f[..., 2] > 140) & (f[..., 2] - f[..., 0] > 60)


def warm(frame: np.ndarray) -> np.ndarray:
    """Pixels at least a little red against the pale mat: where yarn is, even in another tone."""
    f = frame.astype(np.int16)
    return (f[..., 2] - f[..., 1] > 45) & (f[..., 2] > 110)


def tone_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute colour distance of two frames with their overall tone difference removed."""
    d = a.astype(np.float32) - b.astype(np.float32)
    return float(np.abs(d - d.mean(axis=(0, 1))).mean())


def patch(a: np.ndarray, b: np.ndarray) -> float:
    """How strongly two still frames differ in a patch: the mean of their 8 worst 24-px blocks."""
    d = a.astype(np.float32) - b.astype(np.float32)
    d -= cv2.GaussianBlur(d, (0, 0), 40)
    blocks = cv2.resize(
        np.abs(d).mean(axis=2),
        (restage.SIZE[0] // 24, restage.SIZE[1] // 24),
        interpolation=cv2.INTER_AREA,
    )
    return float(np.sort(blocks.ravel())[-8:].mean())


def blobs(frame: np.ndarray) -> list[tuple[float, float]]:
    """Centres of the red blobs on the mat thick enough to be a spool (the thin yarn opens away)."""
    f = frame[285:485, 340:940].astype(np.int16)
    red = (f[..., 2] - f[..., 1] > 70) & (f[..., 2] > 130) & (f[..., 2] - f[..., 0] > 45)
    thick = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(thick, 8)
    return [(float(centres[k][0]) + 340, float(centres[k][1]) + 285) for k in range(1, count)
            if stats[k][4] >= 50]  # fmt: skip


class Judge:
    """One video's frames against the composite, with every measure of this module."""

    def __init__(self, mine: list[np.ndarray]) -> None:
        self.report = json.loads((FOLDER / "design" / "composite.json").read_text())
        mark = np.load(FOLDER / "design" / "mark.npz")
        self.along, self.core = mark["along"], mark["core"]
        self.line = mark["across"] <= BAND
        self.length = self.report["mark"]["length"]
        self.laid, self.track = self.report["laid"], self.report["spool"]
        self.mine = mine
        self.theirs = restage.read_frames(FOLDER / "design" / "composite.mp4")
        self.last = cv2.imread(str(SOURCE / "natural_last.png"))
        self.count = min(len(mine), len(self.theirs))
        self.shape = self.theirs[0].shape
        self.cuts = [0, *self.report["cuts"], len(self.theirs)]
        self.stills = self.report["stills"]
        self.wide, self.grown = np.ones((5, 5), np.uint8), np.ones((9, 9), np.uint8)

    def zone(self, k: int) -> np.ndarray:
        """Where the spool is, or is within ``LAG`` frames of being, in the composite."""
        mask = np.zeros(self.shape[:2], np.uint8)
        for j in range(max(k - LAG, 0), min(k + LAG, len(self.track) - 1) + 1):
            if self.track[j] is not None:
                cv2.circle(mask, (int(self.track[j][0]), int(self.track[j][1])), SPOOL_ZONE, 1, -1)
        return mask.astype(bool)

    def frame(self, k: int) -> dict:
        """The yarn's measures in frame ``k``: share present, red ahead of the spool, strays."""
        k = min(k, self.count - 1)
        lo = self.laid[max(k - LAG, 0)]
        hi = self.laid[min(k + LAG, len(self.laid) - 1)]
        spool = self.zone(k)
        due = self.core & (self.along <= lo - DUE_BACK) & ~spool
        seen = cv2.dilate(warm(self.mine[k]).astype(np.uint8), self.wide).astype(bool)
        share = float(seen[due].mean()) if due.sum() >= 20 else None
        absent = self.line & ((self.along >= hi + LEAD) | (self.along <= -6))
        absent &= (self.along <= self.length + 40) & ~spool
        ahead = int((strong(self.mine[k]) & absent).sum())
        # red anywhere else: not what the composite has (the yarn so far, the spool, the pencil's
        # eraser), not the spool's zone, not the yarn's own line (judged above)
        allowed = cv2.dilate(strong(self.theirs[k]).astype(np.uint8), self.grown).astype(bool)
        allowed |= spool | (self.line & (self.along > -30) & (self.along < self.length + 30))
        new = strong(self.mine[k]) & ~allowed
        new = cv2.morphologyEx(new.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        total, _, stats, _ = cv2.connectedComponentsWithStats(new, 8)
        stray = sum(int(stats[i][4]) for i in range(1, total) if stats[i][4] >= 30)
        ok = bool((share is None or share >= PRESENT) and ahead <= ABSENT_PX and stray <= STRAY_PX)
        return {"frame": k, "laid": round(self.laid[k], 1), "share": None if share is None
                else round(share, 3), "ahead_px": ahead, "stray_px": stray, "ok": ok}  # fmt: skip

    def tool_ok(self, k: int) -> bool:
        """The composite's spool is in the video near where it is, and no other red blob is."""
        k = min(k, self.count - 1)
        wanted, found = blobs(self.theirs[k]), blobs(self.mine[k])

        def near(a: tuple, group: list) -> bool:
            return any(np.hypot(a[0] - b[0], a[1] - b[1]) <= TOOL_NEAR for b in group)

        return bool(all(near(b, found) for b in wanted)
                    and not any(not near(b, wanted) for b in found))  # fmt: skip

    def sampled(self, lo: int, hi: int) -> list[dict]:
        """Measures in every second frame of ``lo..hi`` and in its last."""
        ks = list(range(lo, min(hi, self.count), EVERY))
        if hi - 1 not in ks and hi - 1 < self.count:
            ks.append(hi - 1)
        return [self.frame(k) for k in ks]

    def part(self, index: int) -> dict:
        """Part ``index`` of a part-by-part draw: its sampled frames, pauses and its last frame."""
        lo, hi = self.cuts[index], self.cuts[index + 1]
        rows = self.sampled(lo, hi)
        pauses = [s for s in self.stills if lo <= s["frame"] < hi]
        tools = [self.tool_ok(s["frame"]) for s in pauses]
        patches = [patch(self.mine[min(s["frame"], self.count - 1)],
                         self.theirs[min(s["frame"], self.count - 1)]) for s in pauses]  # fmt: skip
        end = min(hi, self.count) - 1
        patch_end = patch(self.mine[end], self.theirs[end])
        shares = [r["share"] for r in rows if r["share"] is not None]
        ahead = max(r["ahead_px"] for r in rows)
        stray = max(r["stray_px"] for r in rows)
        ok = bool(
            all(r["ok"] for r in rows) and all(tools) and max(patches + [patch_end]) <= PATCH_LIMIT
        )
        kept = min(shares) if shares else 1.0
        score = round(stray / 50 + ahead / 50 + (1 - kept) * 10 + patch_end / 10, 3)
        return {"part": index, "frames": [lo, hi], "share_min": round(kept, 3),
                "ahead_px_max": ahead, "stray_px_max": stray,
                "patch_max": round(max(patches + [patch_end]), 2),
                "tools_ok": tools, "ok": ok, "score": score}  # fmt: skip

    def video(self) -> dict:
        """Every measure of the whole video."""
        rows = self.sampled(0, self.count)
        pauses = [self.stills[i] for i in range(len(self.stills))]
        tools = [self.tool_ok(s["frame"]) for s in pauses]
        patches = [patch(self.mine[s["frame"]], self.theirs[s["frame"]]) for s in pauses
                   if s["frame"] < self.count]  # fmt: skip
        patches.append(patch(self.mine[min(5, self.count - 1)], self.theirs[5]))
        last = self.mine[self.count - 1]
        result = {
            "item": ITEM,
            "frames": self.count,
            "frames_wanted": len(self.theirs),
            "share_min": round(min((r["share"] for r in rows if r["share"] is not None),
                                   default=1.0), 3),
            "ahead_px_max": max(r["ahead_px"] for r in rows),
            "stray_px_max": max(r["stray_px"] for r in rows),
            "bad_frames": [r["frame"] for r in rows if not r["ok"]],
            "patch_stills_max": round(max(patches), 2),
            "first_frame_distance": round(tone_distance(self.mine[0], self.theirs[0]), 2),
            "last_frame_distance": round(tone_distance(last, self.last), 2),
            "last_frame_patch": round(patch(last, self.last), 2),
            "tool_ok": tools,
            "parts": [self.part(k) for k in range(len(self.cuts) - 1)],
            "samples": rows,
        }  # fmt: skip
        result["yarn_kept"] = bool(
            not result["bad_frames"]
            and result["patch_stills_max"] <= PATCH_LIMIT
            and result["last_frame_distance"] <= LAST_LIMIT
            and result["last_frame_patch"] <= PATCH_LIMIT
            and self.count >= len(self.theirs) - 2
        )
        result["tool_kept"] = bool(all(tools))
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
    tools = "".join("Y" if ok else "n" for ok in result["tool_ok"])
    parts = "".join("Y" if p["ok"] else "n" for p in result["parts"])
    return (
        f"{result['video']}: frames {result['frames']}/{result['frames_wanted']} parts {parts} "
        f"tool {tools} share_min {result['share_min']} ahead_max {result['ahead_px_max']} "
        f"stray_max {result['stray_px_max']} bad {len(result['bad_frames'])} "
        f"patch {result['patch_stills_max']} last_dist {result['last_frame_distance']} "
        f"last_patch {result['last_frame_patch']} yarn_kept {result['yarn_kept']} "
        f"tool_kept {result['tool_kept']}"
    )


REPAIR_SHARE, REPAIR_AHEAD, MAX_REPAIRED = 0.90, 4, 16


class Reference:
    """The composite's exact frames, and what each would show without the tool (its mark only)."""

    def __init__(self) -> None:
        self.report = json.loads((FOLDER / "design" / "composite.json").read_text())
        mark = np.load(FOLDER / "design" / "mark.npz")
        self.mask = mark["mask"].astype(np.float32)
        self.reach = np.clip(mark["along"], 0.0, self.report["mark"]["length"])
        self.total = self.report["mark"]["length"]
        self.progress = self.report["laid"]
        self.first = cv2.imread(str(SOURCE / "natural_first.png")).astype(np.float32)
        self.last = cv2.imread(str(SOURCE / "natural_last.png")).astype(np.float32)
        self.exact = restage.read_frames(FOLDER / "design" / "composite.exact.mp4")
        spread = (self.mask > 0.02).astype(np.uint8)
        self.zone = cv2.dilate(spread, np.ones((7, 7), np.uint8)).astype(bool)
        self.near = cv2.dilate(spread, np.ones((31, 31), np.uint8)).astype(bool)
        self.near &= ~cv2.dilate(spread, np.ones((9, 9), np.uint8)).astype(bool)

    def bare(self, k: int) -> np.ndarray:
        """Frame ``k`` as the builder made it before the tool was drawn."""
        start = self.report["fade_from"]
        fade = (
            float(np.clip((k - start + 1) / (len(self.exact) - start), 0, 1)) if k >= start else 0.0
        )
        base = self.first * (1 - fade) + self.last * fade
        done = self.progress[k]
        if done > 0:
            gate = np.clip((done - self.reach) / 2.0 + 0.5, 0, 1)
            if done >= self.total - 0.01:
                gate = np.ones_like(gate)
            alpha = (self.mask * gate)[..., None]
            base = base * (1 - alpha) + self.last * alpha
        return base

    def patched(self, frame: np.ndarray, k: int) -> np.ndarray:
        """``frame`` with the mark's zone put back from the composite (not under its tool)."""
        exact = self.exact[k].astype(np.float32)
        tool = (np.abs(exact - self.bare(k)).max(axis=2) > 10).astype(np.uint8)
        tool = cv2.dilate(tool, np.ones((5, 5), np.uint8)).astype(bool)
        apart = frame.astype(np.float32) - exact
        usable = self.near & ~tool & (np.abs(apart).max(axis=2) < 40)
        shift = apart[usable].mean(axis=0) if usable.sum() > 50 else np.zeros(3, np.float32)
        alpha = cv2.GaussianBlur((self.zone & ~tool).astype(np.float32), (0, 0), 1.2)[..., None]
        return np.clip(frame * (1 - alpha) + (exact + shift) * alpha, 0, 255).astype(np.uint8)


def repair(frames: list[np.ndarray]) -> tuple[list[np.ndarray], list[int]]:
    """Frames with the mark put back from the composite where it faded or came in early.

    A take that is right but for a few frames in which the mark dims or goes missing (the tool's
    withdrawal shades it) is repaired from the composite's own pixels rather than thrown away:
    every frame whose share present is under ``REPAIR_SHARE`` or that has more than
    ``REPAIR_AHEAD`` px of the mark's colour ahead of the tool gets the mark's zone from the
    composite (outside the composite's own tool). Returns the frames and the repaired indices.
    """
    judge, reference = Judge(frames), Reference()
    fixed, done = list(frames), []
    for k in range(judge.count):
        row = judge.frame(k)
        if (row["share"] is not None and row["share"] < REPAIR_SHARE) or row[
            "ahead_px"
        ] > REPAIR_AHEAD:
            fixed[k] = reference.patched(frames[k], k)
            done.append(k)
    return fixed, done


def settle(name: str) -> dict:
    """``draws/<name>.mp4`` with everything still taken back from the composite (``.still.mp4``).

    Then ``repair``: the frames in which the mark went wrong get it back from the composite
    (their indices are in ``<name>.still.repair.json``).
    """
    exact = FOLDER / "design" / "composite.exact.mp4"  # lossless: no codec flicker read as motion
    out = FOLDER / "draws" / f"{name}.still.mp4"
    result = restage.keep_still(
        FOLDER / "draws" / f"{name}.mp4",
        exact if exact.exists() else FOLDER / "design" / "composite.mp4",
        out,
        hold=False,
    )
    fixed, done = repair(restage.read_frames(out))
    if done:
        prepare.write_video(fixed, out, restage.FPS)
    (FOLDER / "draws" / f"{name}.still.repair.json").write_text(json.dumps({"repaired": done}))
    return {**result, "repaired": done}


def assemble(draws: list[int], number: int, composite_parts: list[int]) -> dict:
    """Join into ``draws/draw<number>.mp4`` the best kept part over ``draws``.

    The draws are judged as they will be used: settled (``settle``: the still parts of the
    composite put back, the yarn repaired in the few frames where it went wrong; a part needing
    more than ``MAX_REPAIRED`` repaired frames is not kept). Raw (as Omni drew it) measures only
    add to the score. Among the kept parts the lowest ``score`` is taken; a part no draw keeps,
    a part in ``composite_parts`` (looked at and refused by eye) and the last part (the empty
    bench, where Omni brings the cane back) are the composite's own frames.
    """
    spec = json.loads((FOLDER / "design" / "polish.json").read_text())
    cuts = spec["cuts"]
    composite = restage.read_frames(FOLDER / "design" / "composite.mp4")
    bounds = [0, *cuts, len(composite)]
    reports, clips = {}, {}
    for draw in draws:
        record = FOLDER / "draws" / f"draw{draw}.still.repair.json"
        if not record.exists():
            settle(f"draw{draw}")
        repaired = json.loads(record.read_text())["repaired"]
        raw = restage.read_frames(FOLDER / "draws" / f"draw{draw}.mp4")
        settled = Judge(restage.read_frames(FOLDER / "draws" / f"draw{draw}.still.mp4")).video()
        drawn = Judge(raw).video()
        reports[draw] = []
        for a, b in zip(settled["parts"], drawn["parts"]):
            lo, hi = a["frames"]
            fixed = len([k for k in repaired if lo <= k < hi])
            score = round(a["score"] + b["score"] / 2 + fixed / 20, 3)
            reports[draw].append({**a, "raw_stray_px": b["stray_px_max"],
                                  "raw_ahead_px": b["ahead_px_max"], "repaired": fixed,
                                  "ok": bool(a["ok"] and fixed <= MAX_REPAIRED),
                                  "score": score})  # fmt: skip
        clips[draw] = raw
    chosen, pieces = [], []
    for k in range(len(bounds) - 1):
        lo, hi = bounds[k], bounds[k + 1]
        options = sorted(draws, key=lambda d: (not reports[d][k]["ok"], reports[d][k]["score"]))
        best = options[0]
        if k == len(cuts) or k in composite_parts or not reports[best][k]["ok"]:
            pieces.append(composite[lo:hi])
            chosen.append({"part": k, "draw": "composite", "ok": True,
                           "scores": {str(d): reports[d][k]["score"] for d in draws},
                           "kept": {str(d): reports[d][k]["ok"] for d in draws}})  # fmt: skip
            continue
        pieces.append(clips[best][lo:hi])
        chosen.append({"part": k, "draw": best, "ok": reports[best][k]["ok"],
                       "scores": {str(d): reports[d][k]["score"] for d in draws},
                       "kept": {str(d): reports[d][k]["ok"] for d in draws}})  # fmt: skip
    prepare.write_video(restage.join_parts(pieces, cuts), FOLDER / "draws" / f"draw{number}.mp4",
                        restage.FPS)  # fmt: skip
    used = next((c["draw"] for c in chosen if c["draw"] != "composite"), draws[0])
    first = json.loads((FOLDER / "draws" / f"draw{used}.json").read_text())
    record = {"item": ITEM, "draw": number, "kind": "restage:composite-edit, best parts (g189)",
              "text": first["text"], "started": first["started"], "status": "ok",
              "key": first["key"], "interaction_id": first.get("interaction_id"),
              "elapsed_s": first.get("elapsed_s"), "parts_from": chosen, "errors": []}  # fmt: skip
    (FOLDER / "draws" / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return record


def calibrate() -> list[dict]:
    """Videos that must fail and one that must pass, built from the composite, and their checks."""
    composite = restage.read_frames(FOLDER / "design" / "composite.mp4")
    report = json.loads((FOLDER / "design" / "composite.json").read_text())
    mark = np.load(FOLDER / "design" / "mark.npz")
    mask, along = mark["mask"].astype(np.float32), mark["along"]
    last = cv2.imread(str(SOURCE / "natural_last.png")).astype(np.float32)
    length = report["mark"]["length"]
    reach = np.clip(along, 0.0, length)
    laid = report["laid"]

    def put(frame: np.ndarray, alpha: np.ndarray, pixels: np.ndarray) -> np.ndarray:
        a = alpha[..., None]
        return np.clip(frame.astype(np.float32) * (1 - a) + pixels * a, 0, 255).astype(np.uint8)

    first = cv2.imread(str(SOURCE / "natural_first.png")).astype(np.float32)
    early = [put(f, mask, last) for f in composite]
    gone = []  # the yarn never drawn: the first photograph's pixels where it should be
    for k, f in enumerate(composite):
        gate = (
            np.ones_like(mask)
            if laid[k] >= length - 0.01
            else np.clip((laid[k] - reach) / 2 + 0.5, 0, 1)
        )
        gone.append(put(f, mask * gate, first) if laid[k] > 0 else f)
    fast = []
    for k, f in enumerate(composite):
        front = min(2 * laid[k], length)
        gate = np.clip((front - reach) / 2.0 + 0.5, 0, 1) * (along > laid[k] - 1)
        fast.append(put(f, mask * gate * (front > 0), last) if front > 0 else f)
    shift = np.float32([[1, 0, 170], [0, 1, 0]])
    size = (1280, 720)
    second_mask = cv2.warpAffine(mask, shift, size)
    second_pixels = cv2.warpAffine(last, shift, size)
    second = [put(f, second_mask, second_pixels) if k >= 20 else f for k, f in enumerate(composite)]
    soft = [np.clip(cv2.GaussianBlur(f, (0, 0), 0.8).astype(np.float32) * 1.05 + (-4, 3, 5), 0, 255)
            .astype(np.uint8) for f in composite]  # fmt: skip
    results = []
    out = FOLDER / "draws"
    out.mkdir(exist_ok=True)
    for name, frames in (("calib_early", early), ("calib_fast", fast), ("calib_second", second),
                         ("calib_gone", gone), ("calib_soft", soft)):  # fmt: skip
        prepare.write_video(frames, out / f"{name}.mp4", restage.FPS)
        results.append(check(name))
    results.append(check(str(FOLDER / "design" / "composite.mp4")))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="videos to check (draw3, draw20.still, a path)")
    parser.add_argument("--assemble", nargs="+", type=int, help="draws to take parts from")
    parser.add_argument("--number", type=int, default=20)
    parser.add_argument(
        "--composite-parts",
        nargs="*",
        type=int,
        default=[],
        help="parts to take from the composite whatever the check says",
    )
    parser.add_argument("--settle", nargs="+", help="draws to settle (keep_still), e.g. draw20")
    parser.add_argument("--calibrate", action="store_true", help="check the must-fail videos")
    args = parser.parse_args()
    for each in args.settle or []:
        print(each, settle(each))
    if args.assemble:
        for part in assemble(args.assemble, args.number, args.composite_parts)["parts_from"]:
            print("part", part["part"], "draw", part["draw"], "scores", part.get("scores"),
                  "kept by", part.get("kept"))  # fmt: skip
    for each in args.names:
        print(line(check(each)))
    if args.calibrate:
        for each in calibrate():
            print(line(each))
