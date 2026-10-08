"""Round 12 pilot: per-step keyframes, one short Omni clip per step, joined into one video.

Owner, 2026-10-02: "let's do step 3 with per-step keyframes. First do with 5 failed videos and
5 successful ones too. So we know the method does not regress our successful videos."

Why: with the first and last photographs pinned, Omni hits both ends (median similarity 0.999 on
the 32 sub-4 videos of round 11) but fakes the middle -- 364 of 369 reviewer issues were
mid-video: boxes relabel instead of sliding (O-47), elbows bend instead of turning (O-44), balls
rise far too high (O-62). Anchoring every step boundary with a composed photograph
(``composed.py`` keyframes: the first photograph's own objects at the Blender pose of that moment)
leaves each clip a single slide, turn or placement.

Per item (``runs/<run>/<F>/<S>/``, a copy of the round-11 item without its attempts):

* ``design/steps.json``: ``{"frames": ["natural_first.png", "composed_k1.png", ...,
  "composed_last.png"], "steps": [{"prompt": "...", "seconds": 4}, ...], "actor": "..."}``, one
  step per pair of consecutive frames; ``actor`` describes the one hand used in every step.
* review ``keys-r<k>``: a reviewer approves the keyframe strip (``design/keyframes_preview.jpg``)
  before any Omni spend.
* ``segments/s<i>_a<n>.mp4``: Omni image-to-video from frame i to frame i+1 with the step prompt.
* ``attempts/a<n>.mp4``: the steps joined at the item's original length (``fit_plan``: still
  openings and endings trimmed, moves played faster, never slower), reviewed as
  one video (``review/a<n>.request.json``, Kind 2 of the rubric) with a grid per step; the verdict
  names ``bad_steps`` and gives ``step_prompts`` for them, and only those steps are made again.
  For an item that round 11 already accepted, the request also carries that video's grid and
  verdict, and the reviewer says whether the new video is ``better``, ``same`` or ``worse``.

Usage::

    PYTHONPATH=src python -m think_gen.omni_photoreal.stepwise --run steps-pilot \\
        --items O-47/00004 ... [--max-attempts 3]
"""

import argparse
import concurrent.futures
import json
import logging
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, planned, sources
from think_gen.omni_photoreal.campaign import (
    CALL_TIMEOUT_S,
    Events,
    Health,
    duration_of,
    frame_at,
    read_json,
    video_metrics,
    video_sheet,
    write_json,
)
from think_gen.omni_photoreal.detailed import bench_dir
from think_gen.omni_photoreal.run import OUTPUTS, RUN_ROOT

logger = logging.getLogger(__name__)

SOURCE_RUN = "real20-r11"
COPY = ("design", "guide", "plan", "abstract-white", "band", "blender_first.png", "prep.json")
MAX_KEY_ROUNDS = 2
END_MISS = 0.3  # a clip whose end differs this much from its keyframe is drawn again
START_MISS = 0.012  # share of pixels by which a clip's first frame may differ from its keyframe
MAX_REDRAWS = 2  # two draws both missed on the G-45 maze steps (0.5-0.64) and went to review


def start_miss(clip: Path, frame_from: Path) -> float:
    """Share of pixels in which a step clip's first frame differs from the keyframe it had to
    start on. Omni sometimes opens on a restaged picture (a closer view, an extra bowl and a
    second hand: G-174/00000 step 4 differed in 2.4% of pixels, clean clips under 0.33%)."""
    want = cv2.imread(str(frame_from))
    got = frame_at(clip, 0.0)
    if got.shape[:2] != want.shape[:2]:
        got = cv2.resize(got, (want.shape[1], want.shape[0]))
    a = cv2.GaussianBlur(cv2.cvtColor(want, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
    b = cv2.GaussianBlur(cv2.cvtColor(got, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32)
    return round(float((np.abs(a - b) > 20).mean()), 4)


def end_miss(clip: Path, frame_from: Path, frame_to: Path) -> float | None:
    """How far a step clip's last frame is from the keyframe it had to end on, measured only
    where the two keyframes of the step differ and relative to that difference: 0 is the end
    keyframe, about 1 the start keyframe. Omni sometimes ignores the last frame (G-13/00000: the
    toy stopped on the wrong coaster, 0.73, or a square short, 0.47; good clips 0.06-0.16), and
    the joined video then jumps at the step boundary. None when the keyframes do not differ."""

    def grey(image: np.ndarray, like: np.ndarray | None = None) -> np.ndarray:
        if like is not None and image.shape[:2] != like.shape[:2]:
            image = cv2.resize(image, (like.shape[1], like.shape[0]))
        return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(
            np.float32
        )

    a, b = grey(cv2.imread(str(frame_from))), grey(cv2.imread(str(frame_to)))
    last = grey(frame_at(clip, max(duration_of(clip) - 0.06, 0)), like=a)
    changed = cv2.dilate((np.abs(a - b) > 20).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    if changed.sum() < 50:
        return None
    return round(float(np.abs(last - b)[changed].mean() / np.abs(a - b)[changed].mean()), 3)


def seed_item(run: str, key: str, source: str = SOURCE_RUN) -> Path:
    """Copy a single-take item (frames, guide, plan) into the pilot run, without its attempts."""
    src = RUN_ROOT / source / key
    dst = RUN_ROOT / run / key
    if dst.exists():
        return dst
    dst.mkdir(parents=True)
    for name in COPY:
        path = src / name
        if path.is_dir():
            subprocess.run(["cp", "-R", str(path), str(dst / name)], check=True)
        elif path.exists():
            (dst / name).write_bytes(path.read_bytes())
    final = read_json(src / "final.json") or {}
    write_json(dst / "round11.json", {"final": final, "item_dir": str(src)})
    return dst


FADE_S = 0.125  # 3 frames of crossfade at each step boundary
LEAD_IN_S = 0.25  # still frames kept before the first move
LEAD_OUT_S = 0.5  # still frames kept after the last move (more if the length needs it)
GAP_FRAMES = 3  # hand-free frames kept on each side of a step boundary
MAX_SPEEDUP = 4.0  # beyond this a hand move reads as fast-forward; logged, not refused


def active_range(video: Path) -> tuple[int, int, int]:
    """(first moving frame, last moving frame, frame count): frames where a visible patch differs
    from the clip's own first / last frame. Counted per pixel at 320x180 -- a whole-frame mean
    missed a thin clock hand and a 40 px ball and trimmed real motion (2026-10-05)."""
    probe = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=320:180,format=gray",
         "-f", "rawvideo", "-"], capture_output=True, check=True,
    ).stdout  # fmt: skip
    frames = np.frombuffer(probe, np.uint8).reshape(-1, 180, 320).astype(np.int16)
    changed_first = (np.abs(frames - frames[0]) > 18).mean(axis=(1, 2))
    changed_last = (np.abs(frames - frames[-1]) > 18).mean(axis=(1, 2))
    moving_a = np.nonzero(changed_first > 0.0008)[0]
    moving_b = np.nonzero(changed_last > 0.0008)[0]
    a = int(moving_a[0]) if len(moving_a) else 0
    b = int(moving_b[-1]) if len(moving_b) else len(frames) - 1
    if b <= a:
        a, b = 0, len(frames) - 1
    return max(0, a - 1), min(len(frames) - 1, b + 1), len(frames)


def fit_plan(
    segments: list[Path], plays: list[float | None], target: float
) -> list[dict[str, float]]:
    """How each clip is cut and timed so the joined video lasts ``target`` seconds (the item's
    original length; owner 2026-10-05: "let's stick to original length of the videos only").

    Each clip keeps its moving part plus ``GAP_FRAMES`` still frames at each step boundary (with
    none, the hand leaving one step was dissolved into the hand entering the next and seemed to
    teleport), a short lead-in on the first clip and the rest on the last; still frames play at
    normal speed. Moving parts are only ever sped up: physics steps (``play_seconds``) to their
    real timing, the others sharing the remaining time in proportion to how long Omni took; time
    still left over is the last clip's rest (its last frame held, with fresh grain).
    Per clip: ``start``, ``head`` / ``moving`` / ``tail`` (frames), ``stretch`` (output/input time
    of the moving part, <= 1), ``loop_s``, ``out_s``, ``speed``."""
    fps = 24.0
    ranges = [active_range(seg) for seg in segments]
    last_i = len(segments) - 1
    plan = []
    for i, (a, b, n) in enumerate(ranges):
        head = min(a, int(round(LEAD_IN_S * fps)) if i == 0 else GAP_FRAMES)
        tail = 0 if i == last_i else min(n - 1 - b, GAP_FRAMES)
        plan.append({"start": a - head, "head": head, "moving": b - a + 1, "tail": tail,
                     "frames": n, "stretch": 1.0, "loop_s": 0.0})  # fmt: skip
    overlap = FADE_S * sum(1 for c in plan[1:] if c["head"] >= 2)
    still = sum(c["head"] + c["tail"] for c in plan) / fps
    fixed = 0.0
    for c, play in zip(plan, plays):
        if play:
            c["stretch"] = min(1.0, play / (c["moving"] / fps))
            fixed += c["moving"] * c["stretch"] / fps
    free = [i for i, p in enumerate(plays) if not p]
    budget = target + overlap - still - LEAD_OUT_S - fixed
    total_free = sum(plan[j]["moving"] for j in free) / fps
    if free and budget > 0:
        need = max(1.0, total_free / budget)
        # whole-number speed-ups only: 2x drops every other frame evenly (smooth, sharp); 1.6x
        # dropped unevenly (stutter) and 2-frame averaging doubled every carried object
        # (O-46/00003, 2026-10-05); the time a rounded-up speed frees goes to the final rest
        # a need just over a whole number rounds down (2.01x -> 2x, not 3x) only when the
        # overrun fits in half the final rest: rounding 1.15x down to 1x ran 1.1 s over and the
        # length cap cut the last step mid-move (O-44/00001, 2026-10-06)
        low = max(1.0, float(np.floor(need)))
        fits = total_free / low - budget <= LEAD_OUT_S / 2
        speed = low if fits else float(np.ceil(need))
        for j in free:
            plan[j]["stretch"] = 1.0 / speed

    def length(c: dict[str, float]) -> float:
        return (c["head"] + c["moving"] * c["stretch"] + c["tail"]) / fps + c["loop_s"]

    used = sum(length(c) for c in plan) - overlap
    rest = max(0.0, target - used)
    # time freed by rounding the speed-up up goes first to hand-free pauses at the joins (up to
    # 0.25 s each, from the clips' own still frames): put all at the end, the hand left and
    # came back within a frame or two (O-47/00000, 2026-10-05)
    spare = max(0.0, rest - LEAD_OUT_S)
    for i in range(last_i):
        for c, side, room in ((plan[i], "tail", plan[i]["frames"] - 1 - (plan[i]["start"]
                               + plan[i]["head"] + plan[i]["moving"] + plan[i]["tail"] - 1)),
                              (plan[i + 1], "head", plan[i + 1]["start"])):  # fmt: skip
            add = int(min(room, 3, round(spare * fps / 2)))
            if add <= 0:
                continue
            c[side] += add
            if side == "head":
                c["start"] -= add
            spare -= add / fps
    overlap = FADE_S * sum(1 for c in plan[1:] if c["head"] >= 2)  # pauses may add fades
    used = sum(length(c) for c in plan) - overlap
    rest = max(0.0, target - used)
    last = plan[-1]
    available = last["frames"] - (last["start"] + last["head"] + last["moving"])
    last["tail"] = max(0, min(available, int(round(rest * fps))))
    last["loop_s"] = round(max(0.0, rest - last["tail"] / fps), 3)
    for c in plan:
        c["out_s"] = round(length(c), 3)
        c["speed"] = round(1 / c["stretch"], 2)
        if c["speed"] > MAX_SPEEDUP:
            logger.warning("step plays %.1fx faster than Omni made it", c["speed"])
    return plan


def join(
    segments: list[Path],
    out: Path,
    plays: list[float | None] | None = None,
    target: float | None = None,
) -> list[dict[str, float]] | None:
    """Join the step clips with a 3-frame crossfade at each boundary (both sides show the same
    keyframe there; a hard cut flickered, O-46/00004 2026-10-02). With ``target`` the joined video
    lasts exactly that long (``fit_plan``): a piecewise time map per clip, still frames at normal
    speed, sped-up moves averaged over the frames they skip (motion blur; dropping frames
    stuttered, O-46/00004 2026-10-05), and a rest that runs out continued by looping the clip's
    last frame held with fresh grain (a frozen frame stopped the grain dead; looping the tail
    replayed a still-settling ball as a tremble, O-62 2026-10-05). Without ``target`` each
    clip plays whole, a step with ``play_seconds`` retimed to it. Returns the fit plan."""
    plays = plays or [None] * len(segments)
    plan = fit_plan(segments, plays, target) if target else None
    inputs, chains, lengths = [], [], []
    for i, (seg, play) in enumerate(zip(segments, plays)):
        inputs += ["-i", str(seg)]
        if plan:
            c = plan[i]
            h, m, f = c["head"], c["moving"], c["stretch"]
            kept = h + m + c["tail"]
            # 1.2-2x: average two frames (dropping every 3rd-4th stuttered, O-6/00001); above
            # 2x averaging stacks see-through copies (O-47, O-46/00003, 2026-10-05), so the
            # frames stay sharp -- such a step should be made faster by Omni instead
            mix = ""  # no frame averaging: it stacks see-through copies (see fit_plan)
            loop = ""
            expr = f"if(lt(N,{h}),N,if(lt(N,{h + m}),{h}+(N-{h})*{f},{h}+{m}*{f}+(N-{h + m})))"
            chains.append(
                f"[{i}:v]trim=start_frame={c['start']}:end_frame={c['start'] + kept},{mix}{loop}"
                f"setpts='({expr})/(24*TB)',fps=24,scale=1280:720,setsar=1"
                + (
                    f",tpad=stop_mode=clone:stop_duration={c['loop_s']:.3f}"
                    # grain only on the held frames (on the whole step it raised the grain at
                    # the cut, O-53/00003 2026-10-05)
                    f",noise=alls=3:allf=t:enable='gte(t,{c['out_s'] - c['loop_s']:.3f})'"
                    if c["loop_s"]
                    else ""
                )
                + f",trim=duration={c['out_s']:.4f},settb=1/24[v{i}]"
            )
            lengths.append(c["out_s"])
        else:
            length = duration_of(seg)
            factor = f"{play / length:.5f}*" if play else ""
            lengths.append(play or length)
            chains.append(
                f"[{i}:v]setpts={factor}(PTS-STARTPTS),fps=24,scale=1280:720,setsar=1[v{i}]"
            )
    # crossfade only where the next clip opens on still frames; a clip that opens mid-move (the
    # hand already in frame) gets a plain cut -- a fade drew that hand see-through (O-47/00000,
    # 2026-10-05)
    last, offset = "v0", 0.0
    for i in range(1, len(segments)):
        fade = not plan or plan[i]["head"] >= 2
        if fade:
            offset += lengths[i - 1] - FADE_S
            chains.append(
                f"[{last}][v{i}]xfade=transition=fade:duration={FADE_S}:offset={offset:.4f}[x{i}]"
            )
        else:
            offset += lengths[i - 1]
            chains.append(f"[{last}][v{i}]concat=n=2:v=1:a=0,settb=1/24[x{i}]")
        last = f"x{i}"
    graph = ";".join(chains)
    limit = ["-t", f"{target:.3f}"] if target else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph,
                    "-map", f"[{last}]", *limit, "-an", "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(out)], check=True)  # fmt: skip
    return plan


class Pilot:
    """File-driven loop over the pilot items (restartable, like the round-11 controller)."""

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.root = RUN_ROOT / args.run
        self.root.mkdir(parents=True, exist_ok=True)
        self.events = Events(self.root / "events.log")
        self.health = Health(self.events)
        self.keys = [k for k in client.load_keys() if k.name not in args.skip_keys]
        self.lock = threading.Lock()
        self.inflight: set[str] = set()
        self.pool = concurrent.futures.ThreadPoolExecutor(args.omni_workers)
        self.items = sources.load_items(OUTPUTS)

    def rotated(self, seed: str) -> list[client.Key]:
        """Keys rotated by a stable function of ``seed``."""
        n = sum(map(ord, seed)) % len(self.keys)
        return self.keys[n:] + self.keys[:n]

    # ---- Omni
    def segment(self, d: Path, key: str, i: int, n: int, prompt: str, seconds: int) -> None:
        """Step ``i`` of attempt ``n``: Omni from frame i to frame i+1 (each call cut at
        ``CALL_TIMEOUT_S`` and moved to the next key, as in round 11)."""
        spec = read_json(d / "design" / "steps.json")
        frames = [d / "design" / f for f in spec["frames"]]
        # no dot in the stem: with_suffix() turned "s0.a1" into "s0.mp4", so the loop never found
        # its own clip and made O-62/00000's two steps three times each (2026-10-02)
        seg = d / "segments" / f"s{i}_a{n}"
        seg.parent.mkdir(exist_ok=True)
        # one hand for every step: separate clips gave the arm a white sleeve, then a grey linen
        # one (O-46/00004, 2026-10-02); ``actor`` in steps.json pins it
        actor = spec.get("actor")
        # a self-driving item has no ``actor``; matching words in the prompt instead dropped the
        # actor from hand prompts that say "never moves by itself" (2026-10-07)
        if actor and actor.lower() not in prompt.lower():
            prompt = f"{prompt.rstrip()} Whenever a hand appears it is {actor}."
        text = (
            f"{prompt.rstrip()} {planned.LAST_TAIL}" if planned.LAST_TAIL not in prompt else prompt
        )
        body = client.video_generate_request(
            frames[i], text, last=frames[i + 1], duration_s=seconds, thinking="high"
        )
        seg.with_suffix(".request.json").write_text(json.dumps(client.sanitize(body), indent=1))
        history = []
        redraws = 0
        try:
            for k in self.rotated(f"{key}{i}{n}"):
                self.health.wait()
                started = time.monotonic()
                try:
                    response, log = client.interact(
                        body, k, timeout=CALL_TIMEOUT_S, attempts=2, base_delay=60.0
                    )
                    video = client.output_bytes(response, "video", k)
                except (client.GoogleApiError, client.UnknownOutcomeError, RuntimeError) as exc:
                    history.append({"key": k.name, "error": str(exc)[:300],
                                    "elapsed_s": round(time.monotonic() - started, 1)})  # fmt: skip
                    api_error = isinstance(exc, client.GoogleApiError)
                    if api_error and exc.status in (401, 403):
                        continue  # this key is unusable (key-05: service account disabled)
                    if api_error and exc.status not in client.RETRYABLE:
                        break
                    self.health.record(False, str(exc))
                    continue
                self.health.record(True)
                seg.with_suffix(".mp4").write_bytes(video)
                miss = end_miss(seg.with_suffix(".mp4"), frames[i], frames[i + 1])
                opened = start_miss(seg.with_suffix(".mp4"), frames[i])
                off = (miss is not None and miss > END_MISS) or opened > START_MISS
                if off and redraws < MAX_REDRAWS:
                    redraws += 1  # the clip did not start or end on its keyframes: draw it again
                    seg.with_suffix(".mp4").rename(seg.parent / f"{seg.name}.miss{redraws}.mp4")
                    history.append({"key": k.name, "end_miss": miss, "start_miss": opened})
                    self.events.emit(
                        "SEG_MISS", item=key, step=i, attempt=n, end_miss=miss, start_miss=opened
                    )
                    continue
                write_json(seg.with_suffix(".json"), {
                    "step": i, "attempt": n, "prompt": text, "seconds": seconds, "key": k.name,
                    "elapsed_s": round(time.monotonic() - started, 1), "history": history,
                    "made": datetime.now().isoformat(timespec="seconds"), "end_miss": miss,
                    "start_miss": opened,
                })  # fmt: skip
                self.events.emit("SEG_OK", item=key, step=i, attempt=n)
                return
            write_json(seg.with_suffix(".failed.json"), {"history": history})
            self.events.emit("SEG_FAIL", item=key, step=i, attempt=n)
        finally:
            with self.lock:
                self.inflight.discard(f"{key}:{i}:{n}")

    # ---- reviews
    def keys_request(self, d: Path, key: str, rnd: int) -> None:
        """Ask a reviewer to approve the keyframe strip before Omni."""
        spec = read_json(d / "design" / "steps.json")
        req = {
            "kind": "keyframes", "item": key, "round": rnd,
            "task": (bench_dir(self.items[key]) / "prompt.txt").read_text().strip(),
            "strip": str(d / "design" / "keyframes_preview.jpg"),
            "frames": [str(d / "design" / f) for f in spec["frames"]],
            "steps": spec["steps"],
            "previous": [read_json(d / "review" / f"keys-r{k}.verdict.json")
                         for k in range(1, rnd)],
            "verdict_path": str(d / "review" / f"keys-r{rnd}.verdict.json"),
        }  # fmt: skip
        (d / "review").mkdir(exist_ok=True)
        write_json(d / "review" / f"keys-r{rnd}.request.json", req)
        self.events.emit("KEYS_REVIEW", item=key, round=rnd)

    def video_request(self, d: Path, key: str, n: int, used: list[int]) -> None:
        """Join the current step clips into attempt ``n`` and ask for a video review."""
        spec = read_json(d / "design" / "steps.json")
        segs = [d / "segments" / f"s{i}_a{a}.mp4" for i, a in enumerate(used)]
        out = d / "attempts" / f"a{n}.mp4"
        out.parent.mkdir(exist_ok=True)
        # every video keeps the item's original length (owner, 2026-10-05)
        target = float((read_json(d / "prep.json") or {}).get("duration_s", 0)) or None
        plan = join(segs, out, [step.get("play_seconds") for step in spec["steps"]], target)
        record = {"attempt": n, "segments": used, "target_s": target, "fit_plan": plan}
        write_json(d / "attempts" / f"a{n}.json", record)
        rdir = d / "review"
        times = video_sheet(out, rdir / f"a{n}.grid.jpg")
        step_grids = []
        for i, seg in enumerate(segs):
            g = rdir / f"a{n}.step{i}.grid.jpg"
            video_sheet(seg, g, n=8)
            step_grids.append(str(g))
        last_png = rdir / f"a{n}.last.png"
        cv2.imwrite(str(last_png), frame_at(out, max(duration_of(out) - 0.1, 0)))
        frames = [d / "design" / f for f in spec["frames"]]
        r11 = read_json(d / "round11.json") or {}
        r11_final = r11.get("final", {})
        compare = None
        if r11_final.get("status") == "ok" and r11_final.get("score", 0) >= 4:
            src = Path(r11["item_dir"])
            compare = {
                "video": str(src / r11_final["video"]),
                "grid": str(src / "review" / f"a{r11_final['attempt']}.grid.jpg"),
                "verdict": read_json(src / "review" / f"a{r11_final['attempt']}.verdict.json"),
            }
        req = {
            "kind": "video", "mode": "stepwise", "item": key, "attempt": n,
            "video": str(out), "grid": str(rdir / f"a{n}.grid.jpg"), "grid_times": times,
            "video_last_frame": str(last_png),
            "natural_first": str(frames[0]), "natural_last": str(frames[-1]),
            "keyframes": [str(f) for f in frames],
            "keyframes_strip": str(d / "design" / "keyframes_preview.jpg"),
            "blender_last": str(d / "design" / "guide_last.png"),
            "steps": [{"prompt": (read_json(s.with_suffix(".json")) or {}).get("prompt"),
                       "segment": str(s), "grid": g} for s, g in zip(segs, step_grids)],
            "metrics": video_metrics(out, frames[0], frames[-1]),
            "round11_accepted": compare,
            "previous_verdicts": [read_json(rdir / f"a{k}.verdict.json") for k in range(1, n)],
            "attempts_left": self.args.max_attempts - n,
            "verdict_path": str(rdir / f"a{n}.verdict.json"),
        }  # fmt: skip
        write_json(rdir / f"a{n}.request.json", req)
        self.events.emit("VIDEO_REVIEW", item=key, attempt=n, steps=len(segs))

    # ---- state machine
    def next_action(self, key: str) -> tuple[str, Any] | None:
        """What this item needs next, from its files."""
        d = self.root / key
        if (d / "final.json").exists() or not (d / "design" / "steps.json").exists():
            return None
        spec = read_json(d / "design" / "steps.json")
        rdir = d / "review"
        rnd = 1
        while (rdir / f"keys-r{rnd}.verdict.json").exists():
            v = read_json(rdir / f"keys-r{rnd}.verdict.json") or {}
            if v.get("approve"):
                break
            if rnd >= MAX_KEY_ROUNDS or not (rdir / f"keys-r{rnd}.applied").exists():
                return None  # the coordinator rebuilds the keyframes and marks it applied
            rnd += 1
        else:
            if not (rdir / f"keys-r{rnd}.request.json").exists():
                return ("keys_request", rnd)
            return None
        n = 1
        while (rdir / f"a{n}.verdict.json").exists():
            n += 1
        redo = n > 1 and (rdir / f"a{n - 1}.redo").exists()  # coordinator: remake every step
        # coordinator: join the last attempt's clips again (after a joiner fix), no Omni call
        rejoin = n > 1 and (rdir / f"a{n - 1}.rejoin").exists()
        if n > 1 and not (redo or rejoin):  # the last attempt was reviewed
            v = read_json(rdir / f"a{n - 1}.verdict.json") or {}
            if v.get("action") == "accept" or n - 1 >= self.args.max_attempts:
                self.finalize(key, d)
                return None
        if (rdir / f"a{n}.request.json").exists():
            return None  # waiting for the reviewer
        # which clip each step uses in attempt n: the newest, except bad steps get a new clip
        steps = spec["steps"]
        prev = read_json(d / "attempts" / f"a{n - 1}.json") if n > 1 else None
        if rejoin:
            return ("video_request", (n, prev["segments"]))
        bad = (
            set(read_json(rdir / f"a{n - 1}.verdict.json").get("bad_steps", [])) if n > 1 else None
        )
        prompts = (
            (read_json(rdir / f"a{n - 1}.verdict.json") or {}).get("step_prompts", {})
            if n > 1
            else {}
        )
        if redo:  # every step again, from the steps.json prompts (not the last reviewer's)
            bad = set()
            prompts = {}
        used, todo = [], []
        for i, step in enumerate(steps):
            if prev is None:
                want = 1
            elif bad is not None and (i in bad or not bad):  # no list: remake every step
                want = n
            else:
                want = prev["segments"][i]
            used.append(want)
            if not (d / "segments" / f"s{i}_a{want}.mp4").exists():
                text = prompts.get(str(i)) or prompts.get(i) or step["prompt"]
                todo.append((i, want, text, int(step.get("seconds", 4))))
        if todo:
            return ("segments", todo)
        return ("video_request", (n, used))

    def finalize(self, key: str, d: Path) -> None:
        """Best-scored attempt (ties: the last reviewer's ``best_attempt``)."""
        verdicts = {}
        n = 1
        while (d / "review" / f"a{n}.verdict.json").exists():
            verdicts[n] = read_json(d / "review" / f"a{n}.verdict.json")
            n += 1
        # only videos at the item's original length count (owner, 2026-10-05); earlier
        # full-length attempts would otherwise win on score alone
        fitted = {
            k: v for k, v in verdicts.items()
            if (read_json(d / "attempts" / f"a{k}.json") or {}).get("target_s")
        }  # fmt: skip
        verdicts = fitted or verdicts
        best = max(verdicts, key=lambda k: (verdicts[k].get("score", 0), k))
        hint = verdicts[max(verdicts)].get("best_attempt")
        if hint in verdicts and verdicts[hint].get("score", 0) == verdicts[best].get("score", 0):
            best = hint
        v = verdicts[best]
        write_json(d / "final.json", {
            "status": "ok", "attempt": best, "score": v.get("score", 0),
            "video": f"attempts/a{best}.mp4", "summary": v.get("summary", ""),
            "vs_round11": v.get("vs_round11"),
        })  # fmt: skip
        self.events.emit("FINAL", item=key, attempt=best, score=v.get("score", 0),
                         vs_round11=v.get("vs_round11"))  # fmt: skip

    def run(self) -> None:
        """Loop until every item is final."""
        self.events.emit("START", items=len(self.args.items))
        while True:
            open_items = 0
            listed = self.root / "items.txt"  # the coordinator adds seeded items here, live
            for key in listed.read_text().split() if listed.exists() else []:
                if key not in self.args.items and (self.root / key).exists():
                    self.args.items.append(key)
                    self.events.emit("ADDED", item=key)
            for key in self.args.items:
                d = self.root / key
                if not (d / "final.json").exists():
                    open_items += 1
                with self.lock:
                    busy = any(k.startswith(f"{key}:") for k in self.inflight)
                if busy:
                    continue
                try:
                    action = self.next_action(key)
                    if action is None:
                        continue
                    kind, payload = action
                    if kind == "keys_request":
                        self.keys_request(d, key, payload)
                    elif kind == "video_request":
                        self.video_request(d, key, *payload)
                    elif kind == "segments":
                        for i, n, text, seconds in payload:
                            with self.lock:
                                if len(self.inflight) >= self.args.omni_workers:
                                    break
                                self.inflight.add(f"{key}:{i}:{n}")
                            self.pool.submit(self.segment, d, key, i, n, text, seconds)
                except Exception as exc:  # noqa: BLE001 -- the loop must not die
                    self.events.emit("ERROR", item=key, error=repr(exc)[:200].replace(" ", "_"))
            if open_items == 0:
                self.events.emit("DONE", total=len(self.args.items))
                return
            time.sleep(15)


def refit(run: str, key: str) -> dict[str, Any]:
    """The item's final stepwise video rebuilt at its original length (``prep.json``
    ``duration_s``) from the same clips -- no Omni call -- as ``attempts/fit.mp4``, with a review
    request ``review/fit.request.json`` (owner 2026-10-05: keep the original length)."""
    d = RUN_ROOT / run / key
    final = read_json(d / "final.json")
    n = final["attempt"]
    used = read_json(d / "attempts" / f"a{n}.json")["segments"]
    spec = read_json(d / "design" / "steps.json")
    target = float(read_json(d / "prep.json")["duration_s"])
    segs = [d / "segments" / f"s{i}_a{a}.mp4" for i, a in enumerate(used)]
    plays = [step.get("play_seconds") for step in spec["steps"]]
    out = d / "attempts" / "fit.mp4"
    plan = join(segs, out, plays, target)
    write_json(d / "attempts" / "fit.json", {"from_attempt": n, "segments": used,
                                             "target_s": target, "plan": plan})  # fmt: skip
    rdir = d / "review"
    times = video_sheet(out, rdir / "fit.grid.jpg")
    last_png = rdir / "fit.last.png"
    cv2.imwrite(str(last_png), frame_at(out, max(duration_of(out) - 0.1, 0)))
    frames = [d / "design" / f for f in spec["frames"]]
    r11 = read_json(d / "round11.json") or {}
    r11_final = r11.get("final", {})
    src = Path(r11.get("item_dir", ""))
    req = {
        "kind": "video", "mode": "stepwise-fit", "item": key, "attempt": "fit",
        "video": str(out), "grid": str(rdir / "fit.grid.jpg"), "grid_times": times,
        "video_last_frame": str(last_png), "natural_first": str(frames[0]),
        "natural_last": str(frames[-1]), "blender_last": str(d / "design" / "guide_last.png"),
        "keyframes_strip": str(d / "design" / "keyframes_preview.jpg"),
        "target_s": target, "fit_plan": plan,
        "unfitted": {"video": str(d / final["video"]),
                     "verdict": read_json(rdir / f"a{n}.verdict.json")},
        "round11": {"video": str(src / r11_final["video"]) if r11_final.get("video") else None,
                    "grid": str(src / "review" / f"a{r11_final['attempt']}.grid.jpg")
                    if r11_final.get("attempt") else None,
                    "score": r11_final.get("score")},
        "metrics": video_metrics(out, frames[0], frames[-1]),
        "verdict_path": str(rdir / "fit.verdict.json"),
    }  # fmt: skip
    write_json(rdir / "fit.request.json", req)
    return {"item": key, "seconds": round(duration_of(out), 2), "target": target,
            "speeds": [c["speed"] for c in plan]}  # fmt: skip


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", default="steps-pilot")
    parser.add_argument("--items", nargs="+", required=True)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--omni-workers", type=int, default=3)
    parser.add_argument("--seed-only", action="store_true", help="copy the items, then stop")
    parser.add_argument(
        "--source-run", default=SOURCE_RUN, help="single-take run the items are copied from"
    )
    parser.add_argument(
        "--pause-minutes", type=float, nargs="+", default=list(Health.minutes),
        help="Omni pauses after repeated failures, escalating",
    )  # fmt: skip
    parser.add_argument(
        "--refit", action="store_true", help="rebuild final videos at their original length"
    )
    parser.add_argument(
        "--skip-keys", nargs="*", default=["key-05"], help="key names not to use (key-05: 401)"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Health.minutes = tuple(args.pause_minutes)
    if args.refit:
        for key in args.items:
            print(json.dumps(refit(args.run, key)))
        return
    for key in args.items:
        seed_item(args.run, key, args.source_run)
    if args.seed_only:
        return
    Pilot(args).run()


if __name__ == "__main__":
    main()
