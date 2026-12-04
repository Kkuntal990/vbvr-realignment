"""Long-running WorldReasonBench x Gemini Omni campaign: one best video per item.

Per item: planner v2 prompt -> Omni image-to-video -> review packet -> reviewer verdict (written by
a Claude reviewer sub-agent, see ``wrb_review.py`` and ``review_rubric.md``) -> accept, or one
Omni correction turn (``previous_interaction_id``), or a fresh regeneration. At most
``MAX_ATTEMPTS`` Omni videos per item; the best-scored attempt is the item's final video.

The controller keeps no state in memory that matters: every decision is derived from files under
``outputs/wrb-omni-full/<item>/`` on each pass, so it can be stopped and restarted at any time.

Omni health: every call is cut at ``CALL_TIMEOUT_S`` and retried on the next key; after
``PAUSE_AFTER`` consecutive failed calls all Omni work pauses (15 -> 30 -> 60 min) and resumes on
its own. Events worth a human's attention go to ``events.log`` (one line each) for a monitor.

Usage:
    caffeinate -i python scripts/worldreasonbench/wrb_campaign.py            # all 436 items
    python scripts/worldreasonbench/wrb_campaign.py --items wk/046 lr/064    # a subset
"""

import argparse
import concurrent.futures
import json
import logging
import subprocess
import sys
import threading
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import omni_client as client  # noqa: E402
import omni_wrb as wrb  # noqa: E402

logger = logging.getLogger(__name__)

OUT = wrb.ROOT / "outputs/wrb-omni-full"
MAX_ATTEMPTS = 3
CALL_TIMEOUT_S = 480.0
PAUSE_AFTER = 4
PAUSE_MINUTES = (15, 30, 60)
MAX_NO_DRAW = 4
DURATION_S = wrb.DURATION_S
KEYS = ["key-01", "key-02", "key-03", "key-04", "key-05"]
PAD_NOTE = (
    " Its original picture was letterboxed with blurred bands to fit the frame: the bands are not"
    " part of the scene, stay unchanged, and all action happens inside the original picture area."
)


# --------------------------------------------------------------------------- bookkeeping


class Events:
    """Append-only event log for the monitor (``events.log``) plus the Python log."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()

    def emit(self, event: str, **fields: Any) -> None:
        """Write one ``<time> EVENT k=v ...`` line."""
        parts = " ".join(f"{k}={v}" for k, v in fields.items())
        line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {event} {parts}".rstrip()
        with self.lock, self.path.open("a") as fh:
            fh.write(line + "\n")
        logger.info(line)


class Health:
    """Consecutive-failure counter that pauses every Omni worker when the API degrades."""

    def __init__(self, events: Events) -> None:
        self.events = events
        self.lock = threading.Lock()
        self.fails = 0
        self.level = 0
        self.pause_until = 0.0
        self.paused = False

    def record(self, ok: bool, reason: str = "") -> None:
        """Count one finished Omni call."""
        with self.lock:
            if ok:
                self.fails, self.level = 0, 0
                return
            self.fails += 1
            if self.fails >= PAUSE_AFTER:
                minutes = PAUSE_MINUTES[min(self.level, len(PAUSE_MINUTES) - 1)]
                self.pause_until = time.time() + 60 * minutes
                self.level += 1
                self.fails = 0
                self.paused = True
                self.events.emit("OMNI_PAUSE", minutes=minutes, last_error=reason[:80])

    def wait(self) -> None:
        """Block while paused; announce the resume once."""
        while True:
            with self.lock:
                remaining = self.pause_until - time.time()
                if remaining <= 0:
                    if self.paused:
                        self.paused = False
                        self.events.emit("OMNI_RESUME")
                    return
            time.sleep(min(30.0, remaining))


def read_json(path: Path) -> Any:
    """JSON at ``path`` or None."""
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return None


def write_json(path: Path, data: Any) -> None:
    """Atomic JSON write."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


def all_items() -> list[str]:
    """Every WorldReasonBench item id (``wk/000`` ... ``ib/099``), 436 in total."""
    items = []
    for dim, (split, _) in wrb.SPLITS.items():
        rows = json.loads((wrb.WRB / f"hf/full_{split}.json").read_text())
        items += [f"{dim}/{r['row_idx']:03d}" for r in rows]
    return items


# --------------------------------------------------------------------------- frames


def prepare_frame(src: Path, dest: Path) -> dict[str, Any]:
    """First frame on Omni's canvas: 16:9 (1280x720) or 9:16 (720x1280).

    Near-matching images (<= 10 % lost) are centre-cropped; the rest are fitted whole onto a
    blurred, slightly darkened cover-scaled copy of themselves, so no benchmark content is cut.
    """
    im = Image.open(src).convert("RGB")
    w, h = im.size
    aspect, size = ("16:9", (1280, 720)) if w >= h else ("9:16", (720, 1280))
    target = size[0] / size[1]
    ratio = w / h
    loss = 1 - min(ratio, target) / max(ratio, target)
    if loss <= 0.10:
        if ratio > target:
            nw = round(h * target)
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = round(w / target)
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        im.resize(size, Image.LANCZOS).save(dest)
        method = "crop"
    else:
        scale = max(size[0] / w, size[1] / h)
        bg = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        bg = bg.crop(
            ((bg.width - size[0]) // 2, (bg.height - size[1]) // 2,
             (bg.width - size[0]) // 2 + size[0], (bg.height - size[1]) // 2 + size[1])
        ).filter(ImageFilter.GaussianBlur(28))  # fmt: skip
        bg = Image.eval(bg, lambda v: int(v * 0.85))
        fit = min(size[0] / w, size[1] / h)
        fg = im.resize((round(w * fit), round(h * fit)), Image.LANCZOS)
        bg.paste(fg, ((size[0] - fg.width) // 2, (size[1] - fg.height) // 2))
        bg.save(dest)
        method = "pad"
    return {"aspect": aspect, "method": method, "src_size": [w, h], "crop_loss": round(loss, 3)}


def decode_gray(video: Path, fps: int = 8, size: tuple[int, int] = (64, 36)) -> np.ndarray:
    """Grey frames of ``video`` as float array (n, h, w)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vf",
         f"fps={fps},scale={size[0]}:{size[1]},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, np.uint8).reshape(-1, size[1], size[0]).astype(float)


def metrics(video: Path, first: Path, aspect: str) -> dict[str, Any]:
    """Automatic review signals: start similarity, possible cuts, motion."""
    size = (64, 36) if aspect == "16:9" else (36, 64)
    frames = decode_gray(video, 8, size)
    diffs = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    med = float(np.median(diffs)) + 1e-6
    cuts = [round((i + 1) / 8, 2) for i, d in enumerate(diffs) if d > 25 and d > 6 * med]
    ref = np.asarray(Image.open(first).convert("L").resize(size), float)

    def z(a: np.ndarray) -> np.ndarray:
        return (a - a.mean()) / (a.std() + 1e-6)

    start = float((z(frames[0]) * z(ref)).mean())
    return {
        "start_similarity": round(start, 3),
        "possible_cuts": cuts,
        "motion": round(float(diffs.mean()), 2),
        "motion_last_1s": round(float(diffs[-8:].mean()), 2),
        "frames_8fps": int(len(frames)),
    }


def review_images(video: Path, aspect: str, grid: Path, last: Path) -> None:
    """12-frame labelled grid and the full-resolution last frame."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
         str(video)], capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    duration = float(probe.strip() or DURATION_S)
    times = np.linspace(0, max(duration - 0.15, 0.1), 12)
    tile = (480, 270) if aspect == "16:9" else (216, 384)
    cols = 4 if aspect == "16:9" else 6
    rows = 12 // cols
    sheet = Image.new("RGB", (cols * tile[0], rows * (tile[1] + 18)), "white")
    draw = ImageDraw.Draw(sheet)
    for n, t in enumerate(times):
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
             "-f", "image2pipe", "-vcodec", "png", "-"],
            capture_output=True, check=True,
        ).stdout  # fmt: skip
        im = Image.open(BytesIO(raw)).convert("RGB").resize(tile)
        x, y = (n % cols) * tile[0], (n // cols) * (tile[1] + 18)
        sheet.paste(im, (x, y + 18))
        draw.text((x + 4, y + 3), f"t = {t:.1f} s", fill="black")
    sheet.save(grid, quality=85)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-sseof", "-0.1", "-i", str(video), "-frames:v", "1",
         str(last)], check=True,
    )  # fmt: skip


# --------------------------------------------------------------------------- Omni calls


def call_omni(
    body: dict[str, Any], keys: list[client.Key], health: Health
) -> tuple[bytes, str, dict[str, Any]]:
    """POST ``body`` on each key in turn (cut at CALL_TIMEOUT_S); return (mp4, id, log)."""
    history = []
    for key in keys:
        health.wait()
        started = time.monotonic()
        try:
            response, log = client.interact(
                body, key, timeout=CALL_TIMEOUT_S, attempts=2, base_delay=60.0
            )
            video = client.output_bytes(response, "video", key)
        except (client.GoogleApiError, client.UnknownOutcomeError, RuntimeError) as exc:
            entry = {"key": key.name, "error": str(exc)[:300],
                     "elapsed_s": round(time.monotonic() - started, 1)}  # fmt: skip
            history.append(entry)
            if isinstance(exc, client.GoogleApiError) and exc.status not in client.RETRYABLE:
                break  # a request problem (e.g. a policy block), not API health
            health.record(False, str(exc))
            continue
        health.record(True)
        log.update(elapsed_s=round(time.monotonic() - started, 1), history=history)
        return video, str(response.get("id", "")), log
    raise RuntimeError(json.dumps(history)[:1500])


def correction_request(previous_id: str, instruction: str) -> dict[str, Any]:
    """Text-only Omni turn on a stored interaction (no aspect ratio: it is an edit)."""
    return {
        "model": client.VIDEO_MODEL,
        "previous_interaction_id": previous_id,
        "input": client.envelope([{"type": "text", "text": instruction}]),
        "response_format": {"type": "video", "resolution": "720p", "delivery": "inline"},
        "store": True,
        "background": False,
    }


# --------------------------------------------------------------------------- campaign


class Campaign:
    """File-driven state machine over all items."""

    def __init__(self, items: list[str], args: argparse.Namespace) -> None:
        self.items = items
        self.args = args
        OUT.mkdir(parents=True, exist_ok=True)
        self.events = Events(OUT / "events.log")
        self.health = Health(self.events)
        keys = {k.name: k for k in client.load_keys()}
        self.keys = [keys[name] for name in KEYS if name in keys]
        self.inflight: set[str] = set()
        self.lock = threading.Lock()
        self.omni = concurrent.futures.ThreadPoolExecutor(args.omni_workers)
        self.planner = concurrent.futures.ThreadPoolExecutor(args.planner_workers)
        self.last_queue_emit = 0.0
        self.final_count = 0

    # ---- helpers
    def dir(self, item: str) -> Path:
        """Item directory."""
        return OUT / item.replace("/", "-")

    def rotated(self, seed: str) -> list[client.Key]:
        """Keys rotated by a stable hash of ``seed``."""
        n = sum(map(ord, seed)) % len(self.keys)
        return self.keys[n:] + self.keys[:n]

    def attempts(self, d: Path) -> list[dict[str, Any]]:
        """Attempt records that produced a video, in order."""
        out = []
        for n in range(1, MAX_ATTEMPTS + 1):
            rec = read_json(d / "attempts" / f"a{n}.json")
            if rec and rec.get("status") == "ok":
                out.append(rec)
        return out

    # ---- stage: prepare + plan
    def ensure_prepared(self, item: str) -> dict[str, Any]:
        """item.json + first_frame.png."""
        d = self.dir(item)
        meta = read_json(d / "item.json")
        if meta and (d / "first_frame.png").exists():
            return meta
        d.mkdir(parents=True, exist_ok=True)
        info = wrb.load_item(item)
        frame = prepare_frame(info["image"], d / "first_frame.png")
        meta = {
            "item": item, "sub_category": info["row"]["sub_category"],
            "difficult": info["row"]["video_prompt_difficult"],
            "easy": info["row"]["video_prompt_easy"],
            "source_image": str(info["image"].relative_to(wrb.ROOT)), **frame,
        }  # fmt: skip
        write_json(d / "item.json", meta)
        return meta

    def do_plan(self, item: str) -> None:
        """Planner v2 for one item (text call; safe to resend)."""
        d = self.dir(item)
        try:
            meta = self.ensure_prepared(item)
            size = (960, 540) if meta["aspect"] == "16:9" else (540, 960)
            seen = d / "first_frame_planner.jpg"
            Image.open(d / "first_frame.png").convert("RGB").resize(size).save(seen, quality=90)
            template, schema, _, _ = wrb.PLANNERS["v2"]
            text = template.format(task=meta["difficult"], dur=DURATION_S, reach=DURATION_S - 1.5)
            if meta["method"] == "pad":
                anchor = "The attached image is the exact first frame of the video."
                text = text.replace(anchor, anchor + PAD_NOTE, 1)
            errors = []
            for model in (client.TEXT_MODEL, wrb.FALLBACK_TEXT_MODEL):
                for key in self.rotated(item)[:2]:
                    body = client.json_request([seen], text, schema, model=model)
                    try:
                        response, log = client.interact(
                            body, key, timeout=600.0, attempts=2, base_delay=20.0
                        )
                        plan = json.loads(client.output_text(response))
                    except (client.GoogleApiError, client.UnknownOutcomeError, ValueError) as exc:
                        errors.append(f"{model}/{key.name}: {str(exc)[:160]}")
                        continue
                    plan.update(_model=model, _planner="v2", _log=log, _errors=errors,
                                _padded=meta["method"] == "pad")  # fmt: skip
                    write_json(d / "plan_v2.json", plan)
                    self.events.emit("PLANNED", item=item, model=model)
                    return
            self.events.emit("PLAN_FAIL", item=item, errors=len(errors))
            state = read_json(d / "state.json") or {}
            state["plan_failures"] = state.get("plan_failures", 0) + 1
            write_json(d / "state.json", state)
        except Exception as exc:  # noqa: BLE001 — a worker must never die silently
            self.events.emit("ERROR", item=item, stage="plan", error=repr(exc)[:200])

    # ---- stage: Omni attempt
    def do_attempt(self, item: str, n: int, kind: str, text: str, prev: dict | None) -> None:
        """Generate (kind generate/regenerate) or correct (kind correct) attempt ``n``."""
        d = self.dir(item)
        adir = d / "attempts"
        adir.mkdir(exist_ok=True)
        meta = read_json(d / "item.json")
        started = datetime.now().isoformat(timespec="seconds")
        record: dict[str, Any] = {"attempt": n, "kind": kind, "text": text, "started": started}
        try:
            if kind == "correct" and prev and prev.get("interaction_id"):
                body = correction_request(prev["interaction_id"], text)
                keys = [k for k in self.keys if k.name == prev["key"]]  # stored per project
                record["previous_interaction_id"] = prev["interaction_id"]
            else:
                body = client.video_generate_request(
                    d / "first_frame.png", text, aspect_ratio=meta["aspect"],
                    duration_s=DURATION_S, thinking="high",
                )  # fmt: skip
                keys = self.rotated(f"{item}{n}")
            video, interaction_id, log = call_omni(body, keys, self.health)
            mp4 = adir / f"a{n}.mp4"
            mp4.write_bytes(video)
            record.update(status="ok", key=log["key"], interaction_id=interaction_id,
                          elapsed_s=log["elapsed_s"], history=log.get("history", []),
                          video=str(mp4.relative_to(d)))  # fmt: skip
            write_json(adir / f"a{n}.json", record)
            self.make_review_request(item, n)
            self.events.emit("GEN_OK", item=item, attempt=n, kind=kind, s=log["elapsed_s"])
        except Exception as exc:  # noqa: BLE001
            state = read_json(d / "state.json") or {}
            if "HTTP 400" in str(exc) and "blocked" in str(exc).lower():  # policy refusal
                state["blocked"] = str(exc)[:500]
                write_json(d / "state.json", state)
                self.events.emit("BLOCKED", item=item, attempt=n, kind=kind)
                return
            state["no_draw"] = state.get("no_draw", 0) + 1
            state["last_error"] = str(exc)[:500]
            write_json(d / "state.json", state)
            error = str(exc)[:120].replace(" ", "_")
            self.events.emit(
                "GEN_FAIL", item=item, attempt=n, kind=kind, no_draw=state["no_draw"], error=error
            )
        finally:
            with self.lock:
                self.inflight.discard(item)

    def make_review_request(self, item: str, n: int) -> None:
        """Grid, last frame, metrics and the request JSON for the reviewer."""
        d = self.dir(item)
        rdir = d / "review"
        rdir.mkdir(exist_ok=True)
        meta = read_json(d / "item.json")
        plan = read_json(d / "plan_v2.json")
        rec = read_json(d / "attempts" / f"a{n}.json")
        video = d / rec["video"]
        grid, last = rdir / f"a{n}.grid.jpg", rdir / f"a{n}.last.png"
        review_images(video, meta["aspect"], grid, last)
        previous = [read_json(rdir / f"a{k}.verdict.json") for k in range(1, n)]
        request = {
            "item": item, "attempt": n, "kind": rec["kind"],
            "video": str(video), "grid": str(grid), "last_frame": str(last),
            "input_frame": str(d / "first_frame.png"), "padded": meta["method"] == "pad",
            "aspect": meta["aspect"], "sub_category": meta["sub_category"],
            "task": meta["difficult"],
            "plan": {k: plan.get(k) for k in ("solution", "mechanism", "camera", "final_state",
                                              "onscreen_text", "invariants", "omni_prompt")},
            "prompt_used": rec["text"],
            "metrics": metrics(video, d / "first_frame.png", meta["aspect"]),
            "previous_verdicts": [v for v in previous if v],
            "verdict_path": str(rdir / f"a{n}.verdict.json"),
        }  # fmt: skip
        write_json(rdir / f"a{n}.request.json", request)

    # ---- stage: finalize
    def finalize(self, item: str, reason: str) -> None:
        """Pick the best-scored attempt (ties go to the later one) and write final.json."""
        d = self.dir(item)
        best = None
        for n in range(1, MAX_ATTEMPTS + 1):
            v = read_json(d / "review" / f"a{n}.verdict.json")
            if v and (best is None or v.get("score", 0) >= best[1]):
                best = (n, v.get("score", 0), v.get("summary", ""))
        if best is None:
            write_json(d / "final.json", {"status": "no_video", "reason": reason})
            self.events.emit("FINAL", item=item, attempt=0, score=0, reason=reason)
        else:
            write_json(d / "final.json", {"status": "ok", "attempt": best[0], "score": best[1],
                                          "video": f"attempts/a{best[0]}.mp4",
                                          "summary": best[2], "reason": reason})  # fmt: skip
            self.events.emit("FINAL", item=item, attempt=best[0], score=best[1], reason=reason)
        self.final_count += 1
        if self.final_count % 10 == 0:
            done = sum((self.dir(i) / "final.json").exists() for i in self.items)
            self.events.emit("PROGRESS", final=done, total=len(self.items))

    # ---- scheduler
    def next_action(self, item: str) -> tuple[str, Any] | None:
        """What this item needs next, derived from its files."""
        d = self.dir(item)
        if (d / "final.json").exists():
            return None
        state = read_json(d / "state.json") or {}
        if not (d / "plan_v2.json").exists():
            if state.get("plan_failures", 0) >= 3:
                self.finalize(item, "plan_failed")
                return None
            return ("plan", None)
        if state.get("blocked"):
            self.finalize(item, "omni_blocked")
            return None
        if state.get("no_draw", 0) >= MAX_NO_DRAW:
            self.finalize(item, "omni_no_draw")
            return None
        done = self.attempts(d)
        if not done:
            return ("attempt", (1, "generate", read_json(d / "plan_v2.json")["omni_prompt"], None))
        last = done[-1]
        n = last["attempt"]
        if not (d / "review" / f"a{n}.request.json").exists():
            return ("request", n)
        verdict = read_json(d / "review" / f"a{n}.verdict.json")
        if not verdict:
            return None  # waiting for the reviewer
        action = verdict.get("action")
        if action == "accept" or n >= MAX_ATTEMPTS:
            self.finalize(item, "accepted" if action == "accept" else "max_attempts")
            return None
        if action == "correct" and verdict.get("correction") and last.get("interaction_id"):
            return ("attempt", (n + 1, "correct", verdict["correction"], last))
        prompt = verdict.get("revised_prompt") or read_json(d / "plan_v2.json")["omni_prompt"]
        return ("attempt", (n + 1, "regenerate", prompt, None))

    def pending_reviews(self) -> tuple[int, int, float]:
        """(unclaimed pending, claimed pending, age of oldest unclaimed in s)."""
        unclaimed = claimed = 0
        oldest = 0.0
        for req in OUT.glob("*/review/a*.request.json"):
            if req.with_name(req.name.replace("request", "verdict")).exists():
                continue
            if req.with_name(req.name.replace("request.json", "claim")).exists():
                claimed += 1
            else:
                unclaimed += 1
                oldest = max(oldest, time.time() - req.stat().st_mtime)
        return unclaimed, claimed, oldest

    def run(self) -> None:
        """Main loop: schedule planning and Omni work until every item has a final video."""
        self.events.emit("START", items=len(self.items), omni_workers=self.args.omni_workers)
        planner_busy = omni_busy = 0
        while True:
            open_items = 0
            with self.lock:
                inflight = set(self.inflight)
            planner_busy = sum(1 for i in inflight if i.startswith("plan:"))
            omni_busy = sum(1 for i in inflight if not i.startswith("plan:"))
            corrections, fresh = [], []
            for item in self.items:
                if item in inflight or f"plan:{item}" in inflight:
                    open_items += 1
                    continue
                action = self.next_action(item)
                if action is None:
                    if not (self.dir(item) / "final.json").exists():
                        open_items += 1
                    continue
                open_items += 1
                kind, payload = action
                if kind == "plan":
                    if planner_busy < self.args.planner_workers and self.plan_ahead_ok():
                        with self.lock:
                            self.inflight.add(f"plan:{item}")
                        self.planner.submit(self.plan_job, item)
                        planner_busy += 1
                elif kind == "request":
                    try:
                        self.make_review_request(item, payload)
                    except Exception as exc:  # noqa: BLE001
                        self.events.emit("ERROR", item=item, stage="request", error=repr(exc)[:200])
                elif kind == "attempt":
                    (corrections if payload[0] > 1 else fresh).append((item, payload))
            for item, payload in corrections + fresh:  # finish started items first
                if omni_busy >= self.args.omni_workers:
                    break
                with self.lock:
                    self.inflight.add(item)
                self.omni.submit(self.do_attempt, item, *payload)
                omni_busy += 1
            unclaimed, claimed, oldest = self.pending_reviews()
            now = time.time()
            if (
                unclaimed
                and (unclaimed >= self.args.review_batch or oldest > 300)
                and (now - self.last_queue_emit > 240)
            ):
                self.events.emit("REVIEW_QUEUE", pending=unclaimed, claimed=claimed)
                self.last_queue_emit = now
            if open_items == 0:
                self.events.emit("DONE", total=len(self.items))
                return
            time.sleep(15)

    def plan_job(self, item: str) -> None:
        """Planner wrapper that clears its inflight marker."""
        try:
            self.do_plan(item)
        finally:
            with self.lock:
                self.inflight.discard(f"plan:{item}")

    def plan_ahead_ok(self) -> bool:
        """Keep planning at most ``plan_ahead`` items ahead of the first Omni attempt."""
        planned = unvideoed = 0
        for item in self.items:
            d = self.dir(item)
            if (d / "plan_v2.json").exists():
                planned += 1
                if not (d / "attempts" / "a1.json").exists():
                    unvideoed += 1
        return unvideoed < self.args.plan_ahead


def main(argv: list[str] | None = None) -> int:
    """Run the campaign."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--items", nargs="*", help="default: all 436")
    parser.add_argument("--omni-workers", type=int, default=3)
    parser.add_argument("--planner-workers", type=int, default=3)
    parser.add_argument("--plan-ahead", type=int, default=12)
    parser.add_argument("--review-batch", type=int, default=10)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(OUT / "campaign.log"), logging.StreamHandler()]
        if OUT.exists()
        else None,
    )
    items = args.items or all_items()
    Campaign(items, args).run()
    return 0


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sys.exit(main())
