"""Owner-directed re-stagings: an exact composite on a photograph, then one Omni polish.

The owner replaced the staging of four families whose samples no route had passed (2026-10-10):
O-2 as two stage spotlights that merge, O-39 as a toy car driving the maze, O-33 as round lights
to count, O-85 as machine parts turning in a factory. Each family has a builder under
``scripts/omni_photoreal/restage/`` that writes, per sample, into
``runs/restage-r14/<F>/<S>/design/``:

* ``composite.mp4``: the whole solution, built frame by frame from photographs, so the answer
  (route, colour, count, angle) holds by construction;
* ``first.png`` / ``last.png``: its first and last frames;
* ``polish.json``: ``{"prompt", "references": [...], "duration_s"}`` for the Omni pass.

This module is the shared part: the photographs (``photos``), the Omni edit of a composite
(``polish``, one request per draw, a timed-out request is never sent again on its key) and the
contact sheet of a draw beside its composite (``sheet``).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.omni_photoreal import client, design, prepare

logger = logging.getLogger(__name__)

RUN = Path(__file__).resolve().parents[3] / "outputs/omni-photoreal/runs/restage-r14"
SKIP_KEYS = ("key-05",)  # 401 since 10-05
SIZE = (prepare.OUT_W, prepare.OUT_H)
FPS = prepare.OUT_FPS
# The closing sentences of every polish prompt (the round-9 / rollpath source lock).
LOCK = (
    " This is a re-texture of the existing shot, not a new generation: keep the camera, framing "
    "and timing of Video1, and keep every object where Video1 has it in every frame. Static "
    "locked-off camera, one continuous shot, no scene cuts. Do not add, remove, enlarge or "
    "duplicate any object, and show no people or hands. No dialogue. No music. Keep everything "
    "else the same."
)


def keys() -> list[client.Key]:
    """The usable API keys."""
    return [key for key in client.load_keys() if key.name not in SKIP_KEYS]


def item_dir(item: str) -> Path:
    """Folder of ``F/S`` in the run."""
    return RUN / item


# ---- colour
def to_linear(srgb: np.ndarray) -> np.ndarray:
    """sRGB code values (0-255) to linear light (0-1)."""
    c = np.asarray(srgb, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(linear: np.ndarray) -> np.ndarray:
    """Linear light (0-1, clipped) to sRGB code values (uint8)."""
    c = np.clip(np.asarray(linear, np.float32), 0.0, 1.0)
    out = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


def ease(u: np.ndarray | float) -> np.ndarray | float:
    """Smooth start and stop on 0-1 (cosine)."""
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0.0, 1.0))


# ---- photographs
def photo(job: dict[str, Any], index: int) -> str:
    """One image-model photograph: ``{"out", "prompt", "sources"?, "size"?, "aspect"?}``."""
    out = Path(job["out"])
    if out.exists():
        return f"{out.name}: kept"
    out.parent.mkdir(parents=True, exist_ok=True)
    pool = keys()
    sources = [Path(p) for p in job.get("sources", [])]
    body = client.image_edit_request(sources, job["prompt"], job.get("aspect", "16:9"))
    size = tuple(job["size"]) if job.get("size") else None
    last: Exception | None = None
    for turn in range(len(pool)):  # an image request is safe to send again on another key
        key = pool[(index + turn) % len(pool)]
        try:
            design._image(body, key, out, size)
            return f"{out.name}: made ({key.name})"
        except (client.UnknownOutcomeError, client.GoogleApiError, RuntimeError) as exc:
            last = exc
            logger.warning("%s on %s: %s", out.name, key.name, str(exc)[:200])
    return f"{out.name}: FAILED {str(last)[:200]}"


def stage_photos(jobs_file: Path, workers: int) -> None:
    """Make every photograph of a jobs file (a JSON list), a few at a time."""
    jobs = json.loads(jobs_file.read_text())
    with ThreadPoolExecutor(workers) as pool:
        for line in pool.map(photo, jobs, range(len(jobs))):
            logger.info(line)


# ---- cut-outs on a chroma-green ground
def cutouts(sheet: np.ndarray, min_area: int = 4000, ground: str = "green") -> list[dict[str, Any]]:
    """Objects photographed on a pure green (or blue) ground: pixels, alpha and box, row by row.

    The ground is where its colour clearly beats the other two channels. Its fringes are removed
    from the kept pixels (that channel limited to the larger of the other two) and the alpha is
    drawn in a pixel. ``ground="blue"`` is for objects that are themselves green (apples, plants).
    """
    b, g, r = (sheet[..., k].astype(np.int16) for k in range(3))
    key, others = (g, np.maximum(r, b)) if ground == "green" else (b, np.maximum(r, g))
    ground_mask = (key - others > 40) & (key > 90)
    solid = cv2.morphologyEx((~ground_mask).astype(np.uint8), cv2.MORPH_OPEN,
                             np.ones((5, 5), np.uint8))  # fmt: skip
    count, labels, stats, _ = cv2.connectedComponentsWithStats(solid, 8)
    clean = sheet.copy()
    clean[..., 1 if ground == "green" else 0] = np.minimum(key, others).astype(np.uint8)
    found = []
    for k in range(1, count):
        x, y, w, h, area = stats[k]
        if area < min_area:
            continue
        mask = (labels[y : y + h, x : x + w] == k).astype(np.uint8)
        mask = cv2.erode(mask, np.ones((3, 3), np.uint8))
        alpha = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 0)
        found.append(
            {"bgr": clean[y : y + h, x : x + w].copy(), "alpha": alpha,
             "box": [int(x), int(y), int(w), int(h)]}
        )  # fmt: skip
    row = max(f["box"][3] for f in found) * 0.6 if found else 1.0
    found.sort(key=lambda f: (round((f["box"][1] + f["box"][3] / 2) / row), f["box"][0]))
    return found


def placed(
    sprite: dict[str, Any], centre: tuple[float, float], angle: float, scale: float, shape: tuple
) -> tuple[np.ndarray, np.ndarray]:
    """A cut-out on a full frame at ``centre``, turned ``angle`` degrees counter-clockwise."""
    h, w = sprite["alpha"].shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    matrix[:, 2] += (centre[0] - w / 2, centre[1] - h / 2)
    size = (shape[1], shape[0])
    area = cv2.INTER_AREA if scale < 0.6 else cv2.INTER_LINEAR
    bgr = cv2.warpAffine(sprite["bgr"], matrix, size, flags=area, borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpAffine(sprite["alpha"], matrix, size, flags=area)
    return bgr, alpha


def over(canvas: np.ndarray, layer: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """``layer`` over ``canvas`` (float or uint8 BGR) with a 0-1 ``alpha``."""
    a = alpha[..., None]
    return canvas * (1 - a) + layer.astype(np.float32) * a


def shadow(canvas: np.ndarray, alpha: np.ndarray, offset: tuple[int, int], blur: float,
           strength: float) -> np.ndarray:  # fmt: skip
    """A soft contact shadow of a cut-out's alpha, shifted by ``offset``."""
    matrix = np.float32([[1, 0, offset[0]], [0, 1, offset[1]]])
    moved = cv2.warpAffine(alpha, matrix, (alpha.shape[1], alpha.shape[0]))
    soft = cv2.GaussianBlur(moved, (0, 0), blur) * strength
    return canvas * (1 - soft[..., None])


# ---- Omni polish
def edit(video: Path, prompt: str, references: list[Path], tag: str) -> tuple[bytes | None, dict]:
    """One Omni edit of ``video``: the returned video's bytes (or None) and the call's record.

    ``tag`` picks the key. A request that times out is never sent again on its key: the next
    key is tried once, and a second timeout is the result.
    """
    body = client.video_edit_request(video, prompt, reference=references or None, task="edit")
    pool = keys()
    first = int(hashlib.sha256(tag.encode()).hexdigest(), 16) % len(pool)
    record: dict[str, Any] = {
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "error",
        "key": None,
        "interaction_id": None,
        "elapsed_s": None,
        "errors": [],
    }
    for key in (pool[first], pool[(first + 1) % len(pool)]):
        record["key"] = key.name
        started = time.time()
        try:
            response, _ = client.interact(body, key, attempts=3)
        except client.UnknownOutcomeError as exc:
            record["errors"].append(str(exc))
            logger.error("%s: %s", tag, exc)
            continue  # unknown outcome: one more key, never the same request on the same key
        except client.GoogleApiError as exc:
            record["errors"].append(str(exc)[:300])
            logger.error("%s: %s", tag, exc)
            break
        record.update(status="ok", interaction_id=response.get("id"),
                      elapsed_s=round(time.time() - started, 1))  # fmt: skip
        return client.output_bytes(response, "video", key), record
    return None, record


def polish(item: str, draw: int) -> dict[str, Any]:
    """One Omni edit of ``design/composite.mp4`` into ``draws/draw<k>.mp4`` (+ ``.json``).

    When ``design/polish.json`` names ``cuts`` (frames at which nothing moves), the composite is
    polished in the parts between them, each part its own request, and the parts are joined: a
    crane clip of five or six moves polished whole came back with invented containers (0 of 10).
    """
    folder = item_dir(item)
    out = folder / "draws"
    if (out / f"draw{draw}.json").exists():
        return json.loads((out / f"draw{draw}.json").read_text())
    spec = json.loads((folder / "design" / "polish.json").read_text())
    references = [folder / "design" / name for name in spec.get("references", [])]
    out.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {"item": item, "draw": draw, "kind": "restage:composite-edit"}
    record.update(text=spec["prompt"], references=spec.get("references", []))
    if spec.get("cuts"):
        record.update(polish_parts(folder, draw, spec))
    else:
        data, call = edit(folder / "design" / "composite.mp4", spec["prompt"], references,
                          f"{item}|restage|{draw}")  # fmt: skip
        record.update(call)
        if data is not None:
            raw = out / f"draw{draw}.raw.mp4"
            raw.write_bytes(data)
            trim(raw, out / f"draw{draw}.mp4", float(spec["duration_s"]))
    (out / f"draw{draw}.json").write_text(json.dumps(record, indent=1))
    return record


PART_MIN_FRAMES = 72  # a part shorter than three seconds is padded by holding its last frame
PART_SPARE = 4  # frames held at the end of every part, and the most a returned part may lack
SEAM_TONE = 12  # frames on each side of a cut over which the parts' tone is matched


def read_frames(video: Path) -> list[np.ndarray]:
    """Every frame of a video, at the run's size."""
    capture = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame if frame.shape[1] == SIZE[0] else cv2.resize(frame, SIZE))
    capture.release()
    return frames


def fitted(clip: list[np.ndarray], count: int) -> list[np.ndarray]:
    """``count`` frames of a returned part; up to ``PART_SPARE`` missing ones repeat its last."""
    if clip and 0 < count - len(clip) <= PART_SPARE:
        clip = clip + [clip[-1]] * (count - len(clip))
    return clip[:count]


def join_parts(clips: list[list[np.ndarray]], cuts: list[int]) -> list[np.ndarray]:
    """Polished parts joined in hard cuts, their tone matched across each cut.

    Around each cut the composite stands still, so only the tone has to meet: each part is
    shifted, fading over ``SEAM_TONE`` frames, to the mean colour the two parts have at the cut.
    (A cross-fade showed ghosts when a part ran a few frames late and a hand or a carried thing
    was still in the picture at its end.)
    """
    joined: list[np.ndarray] = [f for clip in clips for f in clip]
    for cut in cuts:
        before = joined[cut - 1].astype(np.float32)
        after = joined[cut].astype(np.float32)
        middle = (before.mean(axis=(0, 1)) + after.mean(axis=(0, 1))) / 2
        for side, own in ((-1, before), (1, after)):
            shift = middle - own.mean(axis=(0, 1))
            for step in range(SEAM_TONE):
                k = cut - 1 - step if side < 0 else cut + step
                if 0 <= k < len(joined):
                    weight = 1 - step / SEAM_TONE
                    joined[k] = np.clip(joined[k] + shift * weight, 0, 255).astype(np.uint8)
    return joined


def best_parts(folder: Path, draws: list[int], number: int,
               fallback: float | None = None) -> dict[str, Any]:  # fmt: skip
    """Assemble ``draws/draw<number>.mp4`` from the best-kept part of each segment over ``draws``.

    Every part of a part-by-part draw is its own Omni request, so parts of different draws can
    be combined. A part is scored by how far it is from the composite's own part (the 90th
    percentile over its frames of the mean absolute difference, each frame's overall tone shift
    taken out): a part in which Omni recoloured the carried thing, drew an oversize hand or
    added an object scores worse than one that only re-rendered the scene. With ``fallback``, a
    segment whose best part still scores above it is taken from the composite itself (Omni has
    no clean take of that move; the record says so).
    """
    spec = json.loads((folder / "design" / "polish.json").read_text())
    composite = read_frames(folder / "design" / "composite.mp4")
    bounds = [0, *spec["cuts"], len(composite)]
    chosen, clips = [], []
    for k in range(len(bounds) - 1):
        wanted = [f.astype(np.float32) for f in composite[bounds[k] : bounds[k + 1]]]
        scores = {}
        for draw in draws:
            raw = folder / "draws" / f"draw{draw}.part{k}.raw.mp4"
            clip = fitted(read_frames(raw), len(wanted)) if raw.exists() else []
            if len(clip) != len(wanted):
                continue
            apart = []
            for mine, theirs in zip(clip, wanted):
                difference = mine.astype(np.float32) - theirs
                difference -= difference.mean(axis=(0, 1))
                apart.append(float(np.abs(difference).mean()))
            # at its first and last frame a part is still: nothing there may differ in a patch
            # (an object Omni added, removed or recoloured shows as a few strongly changed blocks)
            ends = []
            for mine, theirs in ((clip[0], wanted[0]), (clip[-1], wanted[-1])):
                difference = mine.astype(np.float32) - theirs
                difference -= cv2.GaussianBlur(difference, (0, 0), 40)
                blocks = cv2.resize(np.abs(difference).mean(axis=2), (SIZE[0] // 24, SIZE[1] // 24),
                                    interpolation=cv2.INTER_AREA)  # fmt: skip
                ends.append(float(np.sort(blocks.ravel())[-8:].mean()))
            scores[draw] = (float(np.percentile(apart, 90)) + max(0.0, max(ends) - 12.0), clip)
        best = min(scores, key=lambda d: scores[d][0])
        entry = {"part": k, "draw": best,
                 "scores": {str(d): round(v[0], 2) for d, v in scores.items()}}  # fmt: skip
        if fallback is not None and scores[best][0] > fallback:
            entry["draw"] = "composite"
            clips.append(composite[bounds[k] : bounds[k + 1]])
        else:
            clips.append(scores[best][1])
        chosen.append(entry)
    prepare.write_video(
        join_parts(clips, spec["cuts"]), folder / "draws" / f"draw{number}.mp4", FPS
    )
    used = next((c["draw"] for c in chosen if c["draw"] != "composite"), draws[0])
    first = json.loads((folder / "draws" / f"draw{used}.json").read_text())
    record = {"item": first["item"], "draw": number, "kind": "restage:composite-edit, best parts",
              "text": first["text"], "started": first["started"], "status": "ok",
              "key": first["key"], "interaction_id": first.get("interaction_id"),
              "elapsed_s": first.get("elapsed_s"), "parts_from": chosen, "errors": []}  # fmt: skip
    (folder / "draws" / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return record


def polish_parts(folder: Path, draw: int, spec: dict[str, Any]) -> dict[str, Any]:
    """Polish the composite part by part (between ``spec["cuts"]``) and join into one draw."""
    frames = read_frames(folder / "design" / "composite.mp4")
    bounds = [0, *spec["cuts"], len(frames)]
    parts_dir = folder / "design" / "parts"
    parts_dir.mkdir(exist_ok=True)
    out = folder / "draws"
    item = f"{folder.parent.name}/{folder.name}"

    def one(index: int) -> tuple[list[np.ndarray] | None, dict]:
        start, stop = bounds[index], bounds[index + 1]
        clip = frames[start:stop]
        # Omni returns a frame more or less than it was given: always hold a few frames extra
        clip = clip + [clip[-1]] * max(PART_SPARE, PART_MIN_FRAMES - len(clip))
        # named by draw: two draws of one item run at once and must not write the same file
        source = parts_dir / f"draw{draw}.part{index}.mp4"
        prepare.write_video(clip, source, FPS)
        first = parts_dir / f"draw{draw}.part{index}_first.png"
        cv2.imwrite(str(first), clip[0])
        data, call = edit(source, spec["prompt"], [first], f"{item}|restage|{draw}|part{index}")
        call.update(part=index, frames=[start, stop])
        if data is None:
            return None, call
        raw = out / f"draw{draw}.part{index}.raw.mp4"
        raw.write_bytes(data)
        return fitted(read_frames(raw), stop - start), call

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, range(len(bounds) - 1)))
    calls = [call for _, call in results]
    record = {"parts": calls, "cuts": spec["cuts"], "status": "ok", "errors": [],
              "started": calls[0]["started"], "key": ",".join(str(c["key"]) for c in calls),
              "interaction_id": [c["interaction_id"] for c in calls],
              "elapsed_s": max((c["elapsed_s"] or 0) for c in calls)}  # fmt: skip
    if any(clip is None or len(clip) < bounds[k + 1] - bounds[k]
           for k, (clip, _) in enumerate(results)):  # fmt: skip
        record.update(
            status="error", errors=[e for c in calls for e in c["errors"]] or ["short part"]
        )
        return record
    joined = join_parts([clip for clip, _ in results], spec["cuts"])
    prepare.write_video(joined, out / f"draw{draw}.mp4", FPS)
    return record


def generate(item: str, draw: int) -> dict[str, Any]:
    """One Omni generation from ``design/first.png`` to ``design/last.png`` (``draws/gen<k>.mp4``).

    For a staging that needs a hand, which a composite cannot give: the two frames are still
    built exactly, and Omni makes the motion between them from ``generate.json``'s prompt.
    """
    folder = item_dir(item)
    out = folder / "draws"
    if (out / f"gen{draw}.json").exists():
        return json.loads((out / f"gen{draw}.json").read_text())
    spec = json.loads((folder / "design" / "generate.json").read_text())
    body = client.video_generate_request(folder / "design" / "first.png", spec["prompt"],
                                         last=folder / "design" / "last.png",
                                         duration_s=int(spec["duration_s"]))  # fmt: skip
    pool = keys()
    first = int(hashlib.sha256(f"{item}|generate|{draw}".encode()).hexdigest(), 16) % len(pool)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    record: dict[str, Any] = {"item": item, "draw": draw, "kind": "restage:first+last",
                              "text": spec["prompt"], "status": "error", "errors": [],
                              "started": now}  # fmt: skip
    for key in (pool[first], pool[(first + 1) % len(pool)]):
        record["key"] = key.name
        started = time.time()
        try:
            response, _ = client.interact(body, key, attempts=3)
        except client.UnknownOutcomeError as exc:
            record["errors"].append(str(exc))
            continue  # unknown outcome: one more key, never the same request on the same key
        except client.GoogleApiError as exc:
            record["errors"].append(str(exc)[:300])
            break
        (out / f"gen{draw}.mp4").write_bytes(client.output_bytes(response, "video", key))
        record.update(status="ok", interaction_id=response.get("id"),
                      elapsed_s=round(time.time() - started, 1))  # fmt: skip
        break
    (out / f"gen{draw}.json").write_text(json.dumps(record, indent=1))
    return record


def trim(video: Path, out: Path, seconds: float) -> None:
    """Copy ``video`` to ``out`` cut to ``seconds`` (re-encoded, frame exact, no sound)."""
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-t", f"{seconds:.3f}"]
    command += ["-an", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(command, check=True)


def stage_polish(items: list[str], draws: list[int], workers: int) -> None:
    """Polish every (item, draw), a few at a time."""
    work = [(item, draw) for draw in draws for item in items]
    with ThreadPoolExecutor(workers) as pool:
        for record in pool.map(lambda pair: polish(*pair), work):
            logger.info("%s draw %d: %s %s", record["item"], record["draw"], record["status"],
                        record.get("elapsed_s") or record.get("errors", [])[-1:])  # fmt: skip


# ---- looking
def frames_at(video: Path, count: int) -> list[np.ndarray]:
    """``count`` frames spread evenly over a video, first and last included."""
    capture = cv2.VideoCapture(str(video))
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    for index in np.linspace(0, max(total - 1, 0), count).round().astype(int):
        capture.set(cv2.CAP_PROP_POS_FRAMES, int(index))
        ok, frame = capture.read()
        if ok:
            frames.append(frame)
    capture.release()
    return frames


def sheet(videos: list[Path], out: Path, count: int = 6, width: int = 426) -> Path:
    """One row of ``count`` frames per video, stacked (composite above its draws)."""
    rows = []
    for video in videos:
        tiles = [
            cv2.resize(
                f, (width, int(f.shape[0] * width / f.shape[1])), interpolation=cv2.INTER_AREA
            )
            for f in frames_at(video, count)
        ]
        rows.append(np.hstack(tiles))
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return out


def restored(video: Path, composite: Path, corners: list, out: Path, grow: int = 3,
             pick: list[int] | None = None) -> Path:  # fmt: skip
    """``video`` with one flat, still region (a display, a card) taken from its composite.

    Omni keeps such a region in place but may redraw what is written on it (an 18 became a 19),
    so the composite's own pixels go back in, frame by frame, with a soft edge. ``pick[k]`` is
    the composite frame whose region goes into frame ``k`` (default: the same frame).
    """
    mask = np.zeros((SIZE[1], SIZE[0]), np.uint8)
    cv2.fillConvexPoly(mask, np.array(corners, np.int32), 255)
    mask = cv2.dilate(mask, np.ones((2 * grow + 1, 2 * grow + 1), np.uint8))
    alpha = cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), 1.5)[..., None]
    polished, source = cv2.VideoCapture(str(video)), cv2.VideoCapture(str(composite))
    originals = []
    while True:
        ok, original = source.read()
        if not ok:
            break
        originals.append(original)
    frames = []
    while len(frames) < len(originals):
        ok, frame = polished.read()
        if not ok:
            break
        if frame.shape[1] != SIZE[0]:
            frame = cv2.resize(frame, SIZE)
        original = originals[len(frames) if pick is None else pick[len(frames)]]
        frames.append(np.clip(frame * (1 - alpha) + original * alpha, 0, 255).astype(np.uint8))
    prepare.write_video(frames, out, FPS)
    return out


def keep_still(video: Path, composite: Path, out: Path, reach: int = 36, window: int = 10,
               sigma: float = 48.0, hold: bool = True) -> dict[str, Any]:  # fmt: skip
    """``video`` with everything that is still in its composite taken from the composite.

    Omni keeps what moves (a hand, a car, an arm) close to the composite but takes liberties
    with what stands still around it: a waiting book turns another colour for a second, a
    parcel vanishes, a container appears. So only the moving part of each frame stays Omni's:
    where the composite itself changes within ``window`` frames of this one, grown by ``reach``
    pixels (when nothing moves, the last such region is kept if ``hold``, which keeps a parked
    car Omni's; without it a still moment is the composite's alone, which keeps a parked machine
    whole). The rest is the composite's own pixels in Omni's tone (the smooth difference between
    the two videos, measured outside the moving region, is added back).

    Returns how far Omni strayed outside its region: the largest and the mean share of the
    still area in which it differed strongly from the composite (a hand or an object that Omni
    drew somewhere the composite has none; such a draw should not be used).
    """
    mine, theirs = read_frames(video), read_frames(composite)
    count = min(len(mine), len(theirs))
    half = (SIZE[0] // 2, SIZE[1] // 2)
    small = [cv2.resize(f, half, interpolation=cv2.INTER_AREA).astype(np.int16)
             for f in theirs[:count]]  # fmt: skip
    moving = np.zeros((count, half[1], half[0]), np.uint8)
    for k in range(count - 1):
        moving[k] = (np.abs(small[k + 1] - small[k]).max(axis=2) > 14).astype(np.uint8)
    total = np.concatenate([np.zeros((1, half[1], half[0]), np.int32),
                            np.cumsum(moving, axis=0, dtype=np.int32)])  # fmt: skip
    regions: list[np.ndarray | None] = []
    for k in range(count):
        lo, hi = max(k - window, 0), min(k + window + 1, count)
        region = (total[hi] - total[lo]) > 0
        regions.append(region if region.any() else None)
    held = next((r for r in regions if r is not None), np.zeros((half[1], half[0]), bool))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach + 1, reach + 1))  # half size
    frames, strayed = [], []
    for k in range(count):
        if regions[k] is not None:
            held = regions[k]
        elif not hold:
            held = np.zeros((half[1], half[0]), bool)
        grown = cv2.dilate(held.astype(np.uint8), kernel)
        alpha = cv2.GaussianBlur(cv2.resize(grown, SIZE).astype(np.float32), (0, 0), 7)[..., None]
        a, b = mine[k].astype(np.float32), theirs[k].astype(np.float32)
        quarter = (SIZE[0] // 4, SIZE[1] // 4)
        weight = cv2.resize(1 - alpha[..., 0], quarter, interpolation=cv2.INTER_AREA) + 1e-3
        apart = cv2.resize(a - b, quarter, interpolation=cv2.INTER_AREA)
        tone = cv2.GaussianBlur(apart * weight[..., None], (0, 0), sigma / 4)
        tone /= cv2.GaussianBlur(weight, (0, 0), sigma / 4)[..., None]
        still = b + cv2.resize(tone, SIZE, interpolation=cv2.INTER_LINEAR)
        outside = alpha[..., 0] < 0.05
        strayed.append(float((np.abs(a - still).sum(axis=2)[outside] > 110).mean()))
        frames.append(np.clip(a * alpha + still * (1 - alpha), 0, 255).astype(np.uint8))
    prepare.write_video(frames, out, FPS)
    return {"frames": count, "strayed_share_max": round(max(strayed), 4),
            "strayed_share_mean": round(float(np.mean(strayed)), 4),
            "strayed_frames": int(sum(v > 0.004 for v in strayed))}  # fmt: skip


def write_design(item: str, frames: list[np.ndarray], spec: dict[str, Any]) -> Path:
    """Save a sample's composite, its end frames and its polish request."""
    folder = item_dir(item) / "design"
    folder.mkdir(parents=True, exist_ok=True)
    prepare.write_video(frames, folder / "composite.mp4", FPS)
    cv2.imwrite(str(folder / "first.png"), frames[0])
    cv2.imwrite(str(folder / "last.png"), frames[-1])
    (folder / "polish.json").write_text(json.dumps(spec, indent=1))
    return folder


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    photos = commands.add_parser("photos", help="make the photographs of a jobs file")
    photos.add_argument("--jobs", type=Path, required=True)
    photos.add_argument("--workers", type=int, default=4)
    make = commands.add_parser("generate", help="Omni generation between built end frames")
    make.add_argument("--items", nargs="+", required=True)
    make.add_argument("--draws", nargs="+", type=int, default=[1])
    make.add_argument("--workers", type=int, default=4)
    edit = commands.add_parser("polish", help="Omni edit of composites")
    edit.add_argument("--items", nargs="+", required=True)
    edit.add_argument("--draws", nargs="+", type=int, default=[1])
    edit.add_argument("--workers", type=int, default=4)
    pick = commands.add_parser("best-parts", help="assemble a draw from the best part of each")
    pick.add_argument("--item", required=True)
    pick.add_argument("--draws", nargs="+", type=int, required=True)
    pick.add_argument("--number", type=int, default=20)
    pick.add_argument(
        "--fallback",
        type=float,
        default=None,
        help="take a segment from the composite when its best part scores above this",
    )
    look = commands.add_parser("sheet", help="contact sheet: composite above its draws")
    look.add_argument("--item", required=True)
    look.add_argument("--count", type=int, default=6)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    if args.command == "photos":
        stage_photos(args.jobs, args.workers)
    elif args.command == "polish":
        stage_polish(args.items, args.draws, args.workers)
    elif args.command == "best-parts":
        record = best_parts(item_dir(args.item), args.draws, args.number, args.fallback)
        for part in record["parts_from"]:
            logger.info("%s part %d: draw %s of %s", args.item, part["part"], part["draw"],
                        part["scores"])  # fmt: skip
    elif args.command == "generate":
        work = [(item, draw) for draw in args.draws for item in args.items]
        with ThreadPoolExecutor(args.workers) as pool:
            for record in pool.map(lambda pair: generate(*pair), work):
                logger.info("%s gen %d: %s %s", record["item"], record["draw"], record["status"],
                            record.get("elapsed_s") or record["errors"][-1:])  # fmt: skip
    else:
        folder = item_dir(args.item)
        videos = [folder / "design" / "composite.mp4", *sorted(folder.glob("draws/draw?.mp4"))]
        print(sheet(videos, folder / "sheet.jpg", args.count))


if __name__ == "__main__":
    main()
