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
def cutouts(sheet: np.ndarray, min_area: int = 4000) -> list[dict[str, Any]]:
    """Objects photographed on a pure green ground: pixels, alpha and box, row by row.

    The ground is where green clearly beats red and blue. Green fringes are removed from the kept
    pixels (green limited to the larger of red and blue) and the alpha is drawn in a pixel.
    """
    b, g, r = (sheet[..., k].astype(np.int16) for k in range(3))
    ground = (g - np.maximum(r, b) > 40) & (g > 90)
    solid = cv2.morphologyEx((~ground).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(solid, 8)
    clean = sheet.copy()
    clean[..., 1] = np.minimum(g, np.maximum(r, b)).astype(np.uint8)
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
def polish(item: str, draw: int) -> dict[str, Any]:
    """One Omni edit of ``design/composite.mp4`` into ``draws/draw<k>.mp4`` (+ ``.json``)."""
    folder = item_dir(item)
    out = folder / "draws"
    if (out / f"draw{draw}.json").exists():
        return json.loads((out / f"draw{draw}.json").read_text())
    spec = json.loads((folder / "design" / "polish.json").read_text())
    references = [folder / "design" / name for name in spec.get("references", [])]
    body = client.video_edit_request(
        folder / "design" / "composite.mp4", spec["prompt"], reference=references or None,
        task="edit",
    )  # fmt: skip
    pool = keys()
    first = int(hashlib.sha256(f"{item}|restage|{draw}".encode()).hexdigest(), 16) % len(pool)
    out.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "item": item,
        "draw": draw,
        "kind": "restage:composite-edit",
        "text": spec["prompt"],
        "references": spec.get("references", []),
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
            logger.error("%s draw %d: %s", item, draw, exc)
            continue  # unknown outcome: one more key, never the same request on the same key
        except client.GoogleApiError as exc:
            record["errors"].append(str(exc)[:300])
            logger.error("%s draw %d: %s", item, draw, exc)
            break
        raw = out / f"draw{draw}.raw.mp4"
        raw.write_bytes(client.output_bytes(response, "video", key))
        trim(raw, out / f"draw{draw}.mp4", float(spec["duration_s"]))
        record.update(status="ok", interaction_id=response.get("id"),
                      elapsed_s=round(time.time() - started, 1))  # fmt: skip
        break
    (out / f"draw{draw}.json").write_text(json.dumps(record, indent=1))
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
                        record.get("elapsed_s") or record["errors"][-1:])  # fmt: skip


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
    edit = commands.add_parser("polish", help="Omni edit of composites")
    edit.add_argument("--items", nargs="+", required=True)
    edit.add_argument("--draws", nargs="+", type=int, default=[1])
    edit.add_argument("--workers", type=int, default=4)
    look = commands.add_parser("sheet", help="contact sheet: composite above its draws")
    look.add_argument("--item", required=True)
    look.add_argument("--count", type=int, default=6)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    if args.command == "photos":
        stage_photos(args.jobs, args.workers)
    elif args.command == "polish":
        stage_polish(args.items, args.draws, args.workers)
    else:
        folder = item_dir(args.item)
        videos = [folder / "design" / "composite.mp4", *sorted(folder.glob("draws/draw?.mp4"))]
        print(sheet(videos, folder / "sheet.jpg", args.count))


if __name__ == "__main__":
    main()
