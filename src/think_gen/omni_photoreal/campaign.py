"""Round 11 campaign (owner, 2026-09-30): the best method on 20 more families, with reviewers.

Owner: "focus on only the best method (both) ... 20 more families ... use previous turn to
improvise if necessary (max 3 tries) ... high quality natural videos with enough details in the
background ... have a reviewer check first frame, last frame before sending to omni ... a review
round before deciding to use previous turn ... if omni starts failing, wait and try again."

Per item (one VBVR bench sample), every step is derived from files, so the controller can be
stopped and restarted at any time (the WorldReasonBench campaign's design):

1. **prep** -- natural first frame (real everyday objects, detailed background; Gemini 3.1 Pro
   layout check, 3 tries), planned prompt, detailed end state, natural last frame (Pro check, 5
   tries; a second round of 5 if none passes, else the item stops without a video).
2. **frame review** -- a Claude reviewer approves the first and last frames, or names the one to
   redo with a note that is added to its image prompt (at most two review rounds).
3. **Omni** -- image-to-video from the first + last photographs and the planned prompt with the
   end state (the "both" arm: 63 of 64 right endings in round 10 when the last frame passed).
4. **video review** -- a Claude reviewer scores the video and accepts it, asks for a previous-turn
   correction (``previous_interaction_id``) or a regeneration; at most ``--max-attempts`` videos
   (3 by default), the best-scored is the item's final video.

Reopening (owner, 2026-10-01: more draws for the score-3 items): move an item's ``final.json``
aside, write the next prompt to ``review/reopen-prompt.txt`` and its extra draws to
``review/reopen.json`` (``{"extra_attempts": 2}``); its frames and earlier attempts are kept.

Omni health: each call is cut at ``CALL_TIMEOUT_S`` and moved to the next key; after
``PAUSE_AFTER`` failed calls in a row all Omni work pauses (15 -> 30 -> 60 min) and resumes.

Usage::

    PYTHONPATH=src caffeinate -i python -m think_gen.omni_photoreal.campaign --run real20-r11 \\
        --families G-8 G-25 ...
"""

import argparse
import concurrent.futures
import json
import logging
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, planned, prepare, sources
from think_gen.omni_photoreal.detailed import abstract_guide, bench_dir
from think_gen.omni_photoreal.run import OUTPUTS, RUN_ROOT

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
MAX_FRAME_ROUNDS = 3
MAX_LAST_ROUNDS = 2
MAX_PREP_FAILURES = 3
MAX_NO_DRAW = 4
CALL_TIMEOUT_S = 480.0
PAUSE_AFTER = 4
PAUSE_MINUTES = (15, 30, 60)
PREP_WAIT_MIN = 10
REOPEN_FIRST = "reopen-first-prompt.txt"  # a composer's prompt for its composed frames
MAX_POOL = 128
# a person's face and shoulder came into the corner in 2 of the first 4 videos (2026-10-07)
HANDS_ONLY = (
    "If a hand appears, only the hand and forearm ever enter the frame: no head, face, shoulder "
    "or body is visible at any edge at any time."
)


def transient(exc: BaseException) -> bool:
    """A capacity or network failure (503 "high demand", 429, a timeout), not a real error."""
    if isinstance(exc, client.UnknownOutcomeError):
        return True
    if isinstance(exc, client.GoogleApiError):
        return exc.status in client.RETRYABLE
    text = str(exc)
    return any(w in text for w in ("503", "429", "high demand", "Timeout", "URLError"))


RUBRIC = Path(__file__).resolve().parents[3] / "docs" / "omni-r11-review-rubric.md"


# --------------------------------------------------------------------------- bookkeeping


def read_json(path: Path) -> Any:
    """JSON at ``path`` or None."""
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return None


def write_json(path: Path, data: Any) -> None:
    """Atomic JSON write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.replace(path)


class Events:
    """Append-only one-line event log for a monitor."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def emit(self, event: str, **fields: Any) -> None:
        """Write ``<time> EVENT k=v ...``."""
        parts = " ".join(f"{k}={v}" for k, v in fields.items())
        line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {event} {parts}".rstrip()
        with self.lock, self.path.open("a") as fh:
            fh.write(line + "\n")
        logger.info(line)


class Health:
    """Consecutive Omni failures pause every Omni worker (15 -> 30 -> 60 min by default)."""

    minutes: tuple[float, ...] = PAUSE_MINUTES

    def __init__(self, events: Events) -> None:
        self.events = events
        self.lock = threading.Lock()
        self.fails = self.level = 0
        self.pause_until = 0.0
        self.paused = False

    def record(self, ok: bool, reason: str = "") -> None:
        """Count one finished Omni call."""
        with self.lock:
            if ok:
                self.fails = self.level = 0
                return
            self.fails += 1
            if self.fails >= PAUSE_AFTER:
                minutes = self.minutes[min(self.level, len(self.minutes) - 1)]
                self.pause_until = time.time() + 60 * minutes
                self.level += 1
                self.fails = 0
                self.paused = True
                self.events.emit("OMNI_PAUSE", minutes=minutes, last_error=reason[:80])

    def wait(self) -> None:
        """Block while paused."""
        while True:
            with self.lock:
                remaining = self.pause_until - time.time()
                if remaining <= 0:
                    if self.paused:
                        self.paused = False
                        self.events.emit("OMNI_RESUME")
                    return
            time.sleep(min(30.0, remaining))


# --------------------------------------------------------------------------- review media


def frame_at(video: Path, t: float) -> np.ndarray:
    """One decoded frame (BGR) at ``t`` seconds."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
         "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def duration_of(video: Path) -> float:
    """Clip length in seconds (ffprobe; frame count / fps where ffprobe is not installed)."""
    if shutil.which("ffprobe") is None:
        cap = cv2.VideoCapture(str(video))
        frames, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS)
        cap.release()
        return float(frames / fps) if fps else 0.0
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
         str(video)], capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    return float(out.strip() or 0)


def labelled(image: np.ndarray, label: str, size: tuple[int, int]) -> np.ndarray:
    """``image`` resized to ``size`` with a label bar on top."""
    im = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    bar = np.full((26, size[0], 3), 255, np.uint8)
    cv2.putText(bar, label, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
    return np.vstack([bar, im])


def grid(tiles: list[np.ndarray], cols: int) -> np.ndarray:
    """Tiles (same size) in a grid, padded with white."""
    blank = np.full_like(tiles[0], 255)
    while len(tiles) % cols:
        tiles = tiles + [blank]
    return np.vstack([np.hstack(tiles[i : i + cols]) for i in range(0, len(tiles), cols)])


def frames_sheet(item_dir: Path, abstract: Path, out: Path) -> None:
    """Rendering vs natural first and last frames, plus the abstract clip's first and last."""
    d = item_dir / "design"
    size = (512, 288)
    abstract_frames = prepare.read_frames(abstract)
    tiles = [
        labelled(cv2.imread(str(d / "guide_first.png")), "Blender FIRST (layout reference)", size),
        labelled(cv2.imread(str(d / "natural_first.png")), "NATURAL FIRST (sent to Omni)", size),
        labelled(abstract_frames[0], "VBVR abstract first", size),
        labelled(cv2.imread(str(d / "guide_last.png")), "Blender LAST (target end state)", size),
        labelled(cv2.imread(str(d / "natural_last.png")), "NATURAL LAST (sent to Omni)", size),
        labelled(abstract_frames[-1], "VBVR abstract last", size),
    ]
    cv2.imwrite(str(out), grid(tiles, 3), [cv2.IMWRITE_JPEG_QUALITY, 88])


def video_sheet(video: Path, out: Path, n: int = 12) -> list[float]:
    """``n`` evenly spaced frames of ``video`` with their times."""
    length = duration_of(video)
    times = list(np.linspace(0, max(length - 0.15, 0.1), n))
    tiles = [labelled(frame_at(video, t), f"t = {t:.1f} s", (480, 270)) for t in times]
    cv2.imwrite(str(out), grid(tiles, 4), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return [round(float(t), 2) for t in times]


def similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Normalised grey correlation at 64x36."""

    def z(im: np.ndarray) -> np.ndarray:
        g = cv2.cvtColor(cv2.resize(im, (64, 36), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        g = g.astype(float)
        return (g - g.mean()) / (g.std() + 1e-6)

    return round(float((z(a) * z(b)).mean()), 3)


def video_metrics(video: Path, first: Path, last: Path) -> dict[str, Any]:
    """Start/end similarity to the natural frames and possible cuts (8 fps grey diffs)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vf", "fps=8,scale=64:36,format=gray",
         "-f", "rawvideo", "-"], capture_output=True, check=True,
    ).stdout  # fmt: skip
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 36, 64).astype(float)
    diffs = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    med = float(np.median(diffs)) + 1e-6
    length = duration_of(video)
    return {
        "start_similarity": similarity(frame_at(video, 0), cv2.imread(str(first))),
        "end_similarity": similarity(frame_at(video, max(length - 0.1, 0)), cv2.imread(str(last))),
        "possible_cuts": [
            round((i + 1) / 8, 2) for i, d in enumerate(diffs) if d > 25 and d > 6 * med
        ],
        "duration_s": round(length, 2),
    }


# --------------------------------------------------------------------------- campaign


class Campaign:
    """File-driven state machine over the items of the chosen families."""

    def __init__(self, items: list[sources.Item], args: argparse.Namespace) -> None:
        self.items = items
        self.args = args
        self.root = RUN_ROOT / args.run
        self.root.mkdir(parents=True, exist_ok=True)
        self.events = Events(self.root / "events.log")
        self.health = Health(self.events)
        self.keys = [k for k in client.load_keys() if k.name not in args.skip_keys]
        self.inflight: set[str] = set()
        self.lock = threading.Lock()
        # pools are sized for the largest limit ``workers.json`` may set while the run is going
        self.prep_pool = concurrent.futures.ThreadPoolExecutor(max(args.prep_workers, MAX_POOL))
        self.omni_pool = concurrent.futures.ThreadPoolExecutor(max(args.omni_workers, MAX_POOL))
        self.last_queue_emit = 0.0
        self.max_attempts = args.max_attempts
        self.max_frame_rounds = args.max_frame_rounds

    def dir(self, item: sources.Item) -> Path:
        """Item directory."""
        return self.root / item.family / item.sample

    def rotated(self, seed: str) -> list[client.Key]:
        """Keys rotated by a stable function of ``seed``."""
        n = sum(map(ord, seed)) % len(self.keys)
        return self.keys[n:] + self.keys[:n]

    def state(self, d: Path) -> dict[str, Any]:
        """Mutable per-item counters."""
        return read_json(d / "state.json") or {}

    def bump(self, d: Path, field: str, **extra: Any) -> int:
        """Increment ``state[field]`` (and set ``extra``); return the new value."""
        st = self.state(d)
        st[field] = st.get(field, 0) + 1
        st.update(extra)
        write_json(d / "state.json", st)
        return st[field]

    # ---- stage 1: frames, plan, end state
    def do_prep(self, item: sources.Item) -> None:
        """First frame, plan, end state and last frame for one item (all cached on disk)."""
        d = self.dir(item)
        keys = self.rotated(item.key)
        dur = planned.duration_for(item)
        try:
            planned.make_first_frame(item, d, keys)
            plan = planned.make_plan(item, d, keys, dur)
            end = planned.make_end_state(item, d, keys, dur)
            planned.make_last_frame(d, keys)
            if not planned.last_frame_passed(d):
                rounds = self.bump(d, "last_rounds")
                if rounds < MAX_LAST_ROUNDS:
                    self.clear_last(d, keep_notes=True)
                    planned.make_last_frame(d, keys)
            planned.align_last(d)  # undo the image model's 0.9% vertical stretch
            write_json(
                d / "prep.json",
                {
                    "duration_s": dur,
                    "last_passed": bool(planned.last_frame_passed(d)),
                    "plan_words": plan.get("words"),
                    "end_leaks": end.get("leaks"),
                },
            )
            self.events.emit("PREPPED", item=item.key, last_passed=planned.last_frame_passed(d))
        except Exception as exc:  # noqa: BLE001 -- a worker must never die silently
            if transient(exc):  # capacity: wait and try again later, never give up on it
                st = self.state(d)
                wait = self.args.prep_wait
                st.update(retry_after=time.time() + 60 * wait, last_error=repr(exc)[:300])
                write_json(d / "state.json", st)
                self.events.emit("PREP_WAIT", item=item.key, minutes=wait)
            else:
                n = self.bump(d, "prep_failures", last_error=repr(exc)[:300])
                self.events.emit(
                    "PREP_FAIL", item=item.key, n=n, error=repr(exc)[:120].replace(" ", "_")
                )
        finally:
            with self.lock:
                self.inflight.discard(f"prep:{item.key}")

    @staticmethod
    def clear_last(d: Path, keep_notes: bool = True) -> None:
        """Delete the natural last frame and its tries so it is made again."""
        for path in (d / "design").glob("natural_last*"):
            path.unlink()
        if not keep_notes:
            (d / "design" / "reviewer_last.txt").unlink(missing_ok=True)

    @staticmethod
    def clear_first(d: Path) -> None:
        """Delete the natural first frame and everything made from it."""
        for path in (d / "design").glob("natural_first*"):
            path.unlink()
        Campaign.clear_last(d)
        shutil.rmtree(d / "plan", ignore_errors=True)
        (d / "prep.json").unlink(missing_ok=True)

    # ---- stage 2: frame review
    def frames_request(self, item: sources.Item, rnd: int) -> None:
        """Sheet and request for the frame reviewer."""
        d = self.dir(item)
        rdir = d / "review"
        rdir.mkdir(exist_ok=True)
        sheet = rdir / f"frames-r{rnd}.sheet.jpg"
        frames_sheet(d, abstract_guide(item, d), sheet)
        plan = read_json(d / "plan" / "plan.json") or {}
        design_file = read_json(d / "design" / "design.json") or {}
        request = {
            "kind": "frames",
            "item": item.key,
            "round": rnd,
            "task": (bench_dir(item) / "prompt.txt").read_text().strip(),
            "sheet": str(sheet),
            "natural_first": str(d / "design" / "natural_first.png"),
            "natural_last": str(d / "design" / "natural_last.png"),
            "blender_first": str(d / "design" / "guide_first.png"),
            "blender_last": str(d / "design" / "guide_last.png"),
            "objects": [
                {k: o.get(k) for k in ("role", "rendered_as", "real_object", "real_look", "where")}
                for o in design_file.get("objects", [])
            ],
            "setting": design_file.get("setting"),
            "auto_check_last_passed": bool(planned.last_frame_passed(d)),
            "composed": read_json(d / "design" / "composite.json"),
            "composer_first_prompt": (
                (rdir / REOPEN_FIRST).read_text().strip()
                if (rdir / REOPEN_FIRST).exists()
                else None
            ),
            "auto_checks": {
                "first": read_json(d / "design" / "natural_first_checks.json"),
                "last": read_json(d / "design" / "natural_last_checks.json"),
            },
            "plan_solution": plan.get("solution"),
            "previous_frame_verdicts": [
                read_json(rdir / f"frames-r{k}.verdict.json") for k in range(1, rnd)
            ],
            "verdict_path": str(rdir / f"frames-r{rnd}.verdict.json"),
        }
        write_json(rdir / f"frames-r{rnd}.request.json", request)
        self.events.emit("FRAMES_REVIEW", item=item.key, round=rnd)

    # ---- stage 3: Omni
    def omni_prompt(self, d: Path) -> str:
        """The planned prompt with the end state and the first/last-frame tail (the both arm).

        The frame reviewer may correct the planner (a route through an obstacle, the wrong piece,
        a mechanism that cannot end in the last photograph), so round one is not spent on a
        known-wrong plan (G-15/00000, 2026-10-07). Its latest ``first_prompt`` replaces the
        planned prompt; else its latest ``prompt_note`` is appended. A whole rewritten prompt
        worked where the appended correction left Omni two conflicting routes (G-41/00003)."""
        plan = read_json(d / "plan" / "plan.json")
        end = read_json(d / "plan" / "end_state.json")
        rounds = sorted(
            int(v.name.split("-r")[1].split(".")[0])
            for v in (d / "review").glob("frames-r*.verdict.json")
        )
        # Composed frames (round two) come with the composer's own prompt: it replaces what
        # earlier rounds said, and only a review of the composed frames may override it.
        reopen = d / "review" / REOPEN_FIRST
        since = (read_json(d / "design" / "composite.json") or {}).get("round", 0)
        if reopen.exists():
            rounds = [r for r in rounds if r >= since]
        verdicts = [read_json(d / "review" / f"frames-r{r}.verdict.json") or {} for r in rounds]
        rewrites = [v["first_prompt"].strip() for v in verdicts if v.get("first_prompt")]
        notes = [v["prompt_note"].strip() for v in verdicts if v.get("prompt_note")]
        if reopen.exists() and not rewrites:
            rewrites = [reopen.read_text().strip()]
            if notes:
                rewrites = [
                    f"{rewrites[0]} Correction, which overrides anything above that "
                    f"disagrees: {notes[-1]}"
                ]
        if rewrites:
            text = rewrites[-1].replace(planned.LAST_TAIL, "").rstrip()
        else:
            text = planned.with_end_state(plan["omni_prompt"], end["end_state"])
            text = text.replace("Use this image as the starting frame.", "").rstrip()
            if notes:
                text = (
                    f"{text} Correction, which overrides anything above that disagrees: {notes[-1]}"
                )
        if HANDS_ONLY not in text:
            text = f"{text} {HANDS_ONLY}"
        return f"{text} {planned.LAST_TAIL}"

    def call_omni(
        self, body: dict[str, Any], keys: list[client.Key]
    ) -> tuple[bytes, str, dict[str, Any]]:
        """POST on each key in turn (cut at CALL_TIMEOUT_S); return (mp4, interaction id, log)."""
        history = []
        for key in keys:
            self.health.wait()
            started = time.monotonic()
            try:
                response, log = client.interact(
                    body, key, timeout=CALL_TIMEOUT_S, attempts=2, base_delay=60.0
                )
                video = client.output_bytes(response, "video", key)
            except (client.GoogleApiError, client.UnknownOutcomeError, RuntimeError) as exc:
                history.append(
                    {"key": key.name, "error": str(exc)[:300],
                     "elapsed_s": round(time.monotonic() - started, 1)}
                )  # fmt: skip
                if isinstance(exc, client.GoogleApiError) and exc.status not in client.RETRYABLE:
                    break  # a request problem (e.g. a policy block), not API health
                self.health.record(False, str(exc))
                continue
            self.health.record(True)
            log.update(key=key.name, elapsed_s=round(time.monotonic() - started, 1))
            log["history"] = history
            return video, str(response.get("id", "")), log
        raise RuntimeError(json.dumps(history)[:1500])

    def do_attempt(
        self, item: sources.Item, n: int, kind: str, text: str, prev: dict[str, Any] | None
    ) -> None:
        """Attempt ``n``: generate/regenerate from both frames, or correct the previous video."""
        d = self.dir(item)
        adir = d / "attempts"
        adir.mkdir(exist_ok=True)
        record: dict[str, Any] = {
            "item": item.key, "attempt": n, "kind": kind, "text": text,
            "started": datetime.now().isoformat(timespec="seconds"),
        }  # fmt: skip
        try:
            if kind == "correct" and prev and prev.get("interaction_id"):
                body = client.continue_request(prev["interaction_id"], text)
                keys = [k for k in self.keys if k.name == prev["key"]]  # stored per project
                record["previous_interaction_id"] = prev["interaction_id"]
            else:
                prep = read_json(d / "prep.json")
                body = client.video_generate_request(
                    d / "design" / "natural_first.png",
                    text,
                    last=d / "design" / "natural_last.png",
                    duration_s=prep["duration_s"],
                    thinking="high",
                )
                keys = self.rotated(f"{item.key}{n}")
            (adir / f"a{n}.request.json").write_text(json.dumps(client.sanitize(body), indent=1))
            video, interaction_id, log = self.call_omni(body, keys)
            mp4 = adir / f"a{n}.mp4"
            mp4.write_bytes(video)
            record.update(
                status="ok", key=log["key"], interaction_id=interaction_id,
                elapsed_s=log["elapsed_s"], history=log.get("history", []),
            )  # fmt: skip
            write_json(adir / f"a{n}.json", record)
            self.video_request(item, n)
            self.events.emit("GEN_OK", item=item.key, attempt=n, kind=kind, s=log["elapsed_s"])
        except Exception as exc:  # noqa: BLE001
            text_exc = str(exc)
            if "HTTP 400" in text_exc and "blocked" in text_exc.lower():
                self.bump(d, "blocked", last_error=text_exc[:500])
                self.events.emit("BLOCKED", item=item.key, attempt=n)
            else:
                k = self.bump(d, "no_draw", last_error=text_exc[:500])
                self.events.emit(
                    "GEN_FAIL", item=item.key, attempt=n, no_draw=k,
                    error=text_exc[:100].replace(" ", "_"),
                )  # fmt: skip
        finally:
            with self.lock:
                self.inflight.discard(f"omni:{item.key}")

    # ---- stage 4: video review
    def video_request(self, item: sources.Item, n: int) -> None:
        """Grid, metrics and request for the video reviewer."""
        d = self.dir(item)
        rdir = d / "review"
        rdir.mkdir(exist_ok=True)
        rec = read_json(d / "attempts" / f"a{n}.json")
        video = d / "attempts" / f"a{n}.mp4"
        sheet = rdir / f"a{n}.grid.jpg"
        times = video_sheet(video, sheet)
        last_png = rdir / f"a{n}.last.png"
        cv2.imwrite(str(last_png), frame_at(video, max(duration_of(video) - 0.1, 0)))
        plan = read_json(d / "plan" / "plan.json") or {}
        request = {
            "kind": "video",
            "item": item.key,
            "attempt": n,
            "attempt_kind": rec["kind"],
            "video": str(video),
            "grid": str(sheet),
            "grid_times": times,
            "video_last_frame": str(last_png),
            "natural_first": str(d / "design" / "natural_first.png"),
            "natural_last": str(d / "design" / "natural_last.png"),
            "blender_last": str(d / "design" / "guide_last.png"),
            "frames_sheet": str(max(rdir.glob("frames-r*.sheet.jpg"), default=Path(""))),
            "plan": {k: plan.get(k) for k in ("solution", "mechanism", "camera", "final_state")},
            "prompt_used": rec["text"],
            "metrics": video_metrics(
                video, d / "design" / "natural_first.png", d / "design" / "natural_last.png"
            ),
            "previous_verdicts": [read_json(rdir / f"a{k}.verdict.json") for k in range(1, n)],
            "attempts_left": self.cap(d) - n,
            "verdict_path": str(rdir / f"a{n}.verdict.json"),
        }
        write_json(rdir / f"a{n}.request.json", request)

    # ---- final
    def finalize(self, item: sources.Item, reason: str) -> None:
        """Best-scored attempt (ties go to the later one), or no video with a reason."""
        d = self.dir(item)
        best = None
        verdicts = {}
        for n in range(1, self.cap(d) + 1):
            v = read_json(d / "review" / f"a{n}.verdict.json")
            if v:
                verdicts[n] = v
                if best is None or v.get("score", 0) >= best[1]:
                    best = (n, v.get("score", 0), v.get("summary", ""))
        if best and verdicts:  # a tie goes to the attempt the last reviewer named best
            hint = verdicts[max(verdicts)].get("best_attempt")
            if hint in verdicts and verdicts[hint].get("score", 0) == best[1]:
                best = (hint, best[1], verdicts[hint].get("summary", ""))
        if best is None:
            write_json(d / "final.json", {"status": "no_video", "reason": reason})
            self.events.emit("FINAL", item=item.key, attempt=0, score=0, reason=reason)
        else:
            write_json(
                d / "final.json",
                {"status": "ok", "attempt": best[0], "score": best[1],
                 "video": f"attempts/a{best[0]}.mp4", "summary": best[2], "reason": reason},
            )  # fmt: skip
            self.events.emit("FINAL", item=item.key, attempt=best[0], score=best[1], reason=reason)
        done = sum((self.dir(i) / "final.json").exists() for i in self.items)
        if done % 5 == 0:
            self.events.emit("PROGRESS", final=done, total=len(self.items))

    def cap(self, d: Path) -> int:
        """Most videos this item may have: ``--max-attempts`` plus the extra draws a reopened
        item was given in ``review/reopen.json`` (round two, owner 2026-10-07: only the samples
        that failed round one get more)."""
        extra = (read_json(d / "review" / "reopen.json") or {}).get("extra_attempts", 0)
        return self.max_attempts + int(extra)

    def attempts(self, d: Path) -> list[dict[str, Any]]:
        """Attempt records that produced a video, in order."""
        out = []
        for n in range(1, self.cap(d) + 1):
            rec = read_json(d / "attempts" / f"a{n}.json")
            if rec and rec.get("status") == "ok":
                out.append(rec)
        return out

    def next_action(self, item: sources.Item) -> tuple[str, Any] | None:
        """What this item needs next, from its files."""
        d = self.dir(item)
        if (d / "final.json").exists():
            return None
        st = self.state(d)
        if not (d / "prep.json").exists():
            if st.get("retry_after", 0) > time.time():
                return None  # waiting out a capacity error
            if st.get("prep_failures", 0) >= MAX_PREP_FAILURES:
                self.finalize(item, "prep_failed")
                return None
            return ("prep", None)
        # A last frame that failed the automatic check still goes to the frame reviewer, who
        # decides (the Pro check passed a copy of the first frame and failed good ones, 10-01).
        # frame review rounds
        rdir = d / "review"
        # composed frames (round two) get the one review round their installer queued
        composed_round = (read_json(d / "design" / "composite.json") or {}).get("round", 0)
        rnd = 1
        while (rdir / f"frames-r{rnd}.verdict.json").exists():
            verdict = read_json(rdir / f"frames-r{rnd}.verdict.json") or {}
            if verdict.get("approve") and rnd >= composed_round:
                break  # an approval from before the frames were composed does not cover them
            if rnd >= max(self.max_frame_rounds, composed_round):
                self.finalize(item, "frames_rejected")
                return None
            if not (rdir / f"frames-r{rnd}.applied").exists():
                return ("redo_frames", (rnd, verdict))
            rnd += 1
        else:
            if not (rdir / f"frames-r{rnd}.request.json").exists():
                return ("frames_request", rnd)
            return None  # waiting for the frame reviewer
        if st.get("blocked"):
            self.finalize(item, "omni_blocked")
            return None
        if st.get("no_draw", 0) >= MAX_NO_DRAW:
            self.finalize(item, "omni_no_draw")
            return None
        done = self.attempts(d)
        if not done:
            return ("attempt", (1, "generate", self.omni_prompt(d), None))
        last = done[-1]
        n = last["attempt"]
        if not (rdir / f"a{n}.request.json").exists():
            return ("video_request", n)
        verdict = read_json(rdir / f"a{n}.verdict.json")
        if not verdict:
            return None  # waiting for the video reviewer
        action = verdict.get("action")
        if action == "accept" or n >= self.cap(d):
            self.finalize(item, "accepted" if action == "accept" else "max_attempts")
            return None
        composite = d / "design" / "composite.json"
        record = d / "attempts" / f"a{n}.json"
        if composite.exists() and record.stat().st_mtime < composite.stat().st_mtime:
            # the frames were composed after this video: start again from the composer's prompt
            return ("attempt", (n + 1, "regenerate", self.omni_prompt(d), None))
        if action == "correct" and verdict.get("correction") and last.get("interaction_id"):
            return ("attempt", (n + 1, "correct", verdict["correction"], last))
        reopen = d / "review" / "reopen-prompt.txt"
        rewrite = reopen.read_text().strip() if reopen.exists() else ""
        # a prompt written for the reopening after the last review replaces that review's own
        newer = bool(rewrite) and (
            reopen.stat().st_mtime > (rdir / f"a{n}.verdict.json").stat().st_mtime
        )
        prompt = (
            (rewrite if newer else "")
            or verdict.get("revised_prompt")
            or rewrite
            or self.omni_prompt(d)
        )
        if planned.LAST_TAIL not in prompt:
            prompt = f"{prompt.rstrip()} {planned.LAST_TAIL}"
        return ("attempt", (n + 1, "regenerate", prompt, None))

    def redo_frames(self, item: sources.Item, rnd: int, verdict: dict[str, Any]) -> None:
        """Apply a frame reviewer's rejection: clear the named frame(s), keep the note."""
        d = self.dir(item)
        redo = verdict.get("redo") or "both"
        if redo in ("first", "both"):
            note = verdict.get("first_note", "").strip()
            (d / "design" / "reviewer_first.txt").write_text(note)
            self.clear_first(d)
        if redo in ("last", "both"):
            note = verdict.get("last_note", "").strip()
            (d / "design" / "reviewer_last.txt").write_text(note)
            self.clear_last(d)
            (d / "prep.json").unlink(missing_ok=True)
        st = self.state(d)
        st.pop("last_rounds", None)
        write_json(d / "state.json", st)
        (d / "review" / f"frames-r{rnd}.applied").write_text(redo)
        self.events.emit("FRAMES_REDO", item=item.key, round=rnd, redo=redo)

    def pending_reviews(self) -> tuple[int, int, float]:
        """(unclaimed, claimed, age of the oldest unclaimed request in s)."""
        unclaimed = claimed = 0
        oldest = 0.0
        for req in self.root.glob("*/*/review/*.request.json"):
            if req.with_name(req.name.replace("request", "verdict")).exists():
                continue
            if req.with_name(req.name.replace("request.json", "claim")).exists():
                claimed += 1
            else:
                unclaimed += 1
                oldest = max(oldest, time.time() - req.stat().st_mtime)
        return unclaimed, claimed, oldest

    def run(self) -> None:
        """Main loop until every item is final."""
        self.events.emit("START", items=len(self.items))
        while True:
            open_items = 0
            with self.lock:
                inflight = set(self.inflight)
            # ``<run>/workers.json`` ({"prep": n, "omni": n}) changes the limits without a restart
            # (a restart loses the calls in flight)
            limits = read_json(self.root / "workers.json") or {}
            self.args.prep_workers = min(MAX_POOL, int(limits.get("prep", self.args.prep_workers)))
            self.args.omni_workers = min(MAX_POOL, int(limits.get("omni", self.args.omni_workers)))
            prep_busy = sum(1 for i in inflight if i.startswith("prep:"))
            omni_busy = sum(1 for i in inflight if i.startswith("omni:"))
            later, first, preps = [], [], []
            for item in self.items:
                if f"prep:{item.key}" in inflight or f"omni:{item.key}" in inflight:
                    open_items += 1
                    continue
                try:
                    action = self.next_action(item)
                except Exception as exc:  # noqa: BLE001
                    self.events.emit("ERROR", item=item.key, stage="next", error=repr(exc)[:150])
                    continue
                if not (self.dir(item) / "final.json").exists():
                    open_items += 1
                if action is None:
                    continue
                kind, payload = action
                try:
                    if kind == "prep":
                        preps.append(item)
                    elif kind == "frames_request":
                        self.frames_request(item, payload)
                    elif kind == "redo_frames":
                        self.redo_frames(item, *payload)
                    elif kind == "video_request":
                        self.video_request(item, payload)
                    elif kind == "attempt":
                        (later if payload[0] > 1 else first).append((item, payload))
                except Exception as exc:  # noqa: BLE001
                    self.events.emit("ERROR", item=item.key, stage=kind, error=repr(exc)[:150])
            # samples with fewer frame reviews go first, so one that was never reviewed is
            # prepared before any redo: in list order the redos of the early families kept every
            # worker and 51 late samples never started (2026-10-07)
            preps.sort(
                key=lambda it: len(list((self.dir(it) / "review").glob("frames-r*.verdict.json")))
            )
            for item in preps:
                if prep_busy >= self.args.prep_workers:
                    break
                with self.lock:
                    self.inflight.add(f"prep:{item.key}")
                self.prep_pool.submit(self.do_prep, item)
                prep_busy += 1
            # round by round (owner, 2026-10-07): every sample gets its first video before any
            # sample gets another; later attempts only use Omni slots no first attempt needs
            later.sort(key=lambda entry: entry[1][0])
            for item, payload in first + later:
                if omni_busy >= self.args.omni_workers:
                    break
                with self.lock:
                    self.inflight.add(f"omni:{item.key}")
                self.omni_pool.submit(self.do_attempt, item, *payload)
                omni_busy += 1
            with self.lock:  # for a clean restart: stop when this is empty
                write_json(self.root / "inflight.json", sorted(self.inflight))
            unclaimed, claimed, oldest = self.pending_reviews()
            now = time.time()
            if (
                unclaimed
                and (unclaimed >= self.args.review_batch or oldest > 300)
                and now - self.last_queue_emit > 240
            ):
                self.events.emit("REVIEW_QUEUE", pending=unclaimed, claimed=claimed)
                self.last_queue_emit = now
            if open_items == 0:
                self.events.emit("DONE", total=len(self.items))
                return
            time.sleep(15)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("--families", nargs="+", default=[])
    parser.add_argument("--items", nargs="+", default=[], help="F/S keys instead of families")
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    parser.add_argument("--max-frame-rounds", type=int, default=MAX_FRAME_ROUNDS)
    parser.add_argument(
        "--samples", nargs="+", default=["00000", "00001", "00002", "00003", "00004"]
    )
    parser.add_argument("--prep-workers", type=int, default=3)
    parser.add_argument("--omni-workers", type=int, default=3)
    parser.add_argument("--review-batch", type=int, default=6)
    parser.add_argument(
        "--skip-keys", nargs="*", default=["key-05"], help="key names not to use (key-05: 401)"
    )
    parser.add_argument("--items-file", help="a file of F/S keys, one per line")
    parser.add_argument(
        "--pause-minutes", type=float, nargs="+", default=list(PAUSE_MINUTES),
        help="Omni pauses after repeated failures, escalating (a 503 'high demand' answer is "
        "quick and free, so short pauses lose less than long ones when Omni is half up)",
    )  # fmt: skip
    parser.add_argument(
        "--max-guide-speed", type=float, default=1.0,
        help="play a native clip over 10 s up to this many times faster instead of refusing it",
    )  # fmt: skip
    parser.add_argument(
        "--max-backoff", type=float, default=client.MAX_BACKOFF_S,
        help="longest wait in seconds between retries of one API call",
    )  # fmt: skip
    parser.add_argument(
        "--min-attempts", type=int, default=0, help="least tries of one image or text call"
    )
    parser.add_argument(
        "--image-pro-attempts", type=int, default=client.IMAGE_PRO_ATTEMPTS,
        help="tries of a Nano Banana Pro call before the fallback image model is used",
    )  # fmt: skip
    parser.add_argument(
        "--prep-wait", type=float, default=PREP_WAIT_MIN,
        help="minutes a sample waits after its preparation ran out of tries",
    )  # fmt: skip
    args = parser.parse_args()
    client.MAX_BACKOFF_S = args.max_backoff
    client.MIN_ATTEMPTS_NON_VIDEO = args.min_attempts
    client.IMAGE_PRO_ATTEMPTS = args.image_pro_attempts
    prepare.MAX_GUIDE_SPEED = args.max_guide_speed
    Health.minutes = tuple(args.pause_minutes)
    if args.items_file:
        args.items = args.items + Path(args.items_file).read_text().split()
    root = RUN_ROOT / args.run
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(threadName)s %(message)s",
        handlers=[logging.FileHandler(root / "campaign.log"), logging.StreamHandler()],
    )
    all_items = sources.load_items(OUTPUTS)
    keys = args.items or [f"{f}/{s}" for f in args.families for s in args.samples]
    if not keys:
        parser.error("give --families or --items")
    items = [all_items[k] for k in keys]
    Campaign(items, args).run()


if __name__ == "__main__":
    main()
