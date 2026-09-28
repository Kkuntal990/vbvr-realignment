"""Photographic composite guide: the natural first frame's own objects moved along guide paths.

Motion-transfer draws of G-5 (2026-09-28) followed the guide's paths but Omni re-drew what the
references left open: it added star stickers, rescaled an item, split one into two, or kept the
rendered look. The one thing that ever held small movers on their paths was a photographic
composite guide (O-15, 2026-09-08: 415 -> 28 px), with Omni owning only the polish. This module
builds that guide for families whose objects TRANSLATE (no rotation, no change of shape):

1. mover sprites: where the natural first frame differs from the environment plate (the same
   photograph with the movers removed), kept only where the Blender guide also changes later,
   so an image-model edit of a static object is never animated; shadows come along;
2. paths: each mover's Blender counterpart is found at its start and at its end, and in every
   frame it is searched for only along that straight segment, with progress kept monotonic (a
   free tracker lost G-5/00004's ball where it crossed the sketchbook);
3. frames: the background is the natural first frame with only the mover pixels taken from the
   environment plate (so a static object the image model also removed, like 00004's scissors,
   stays), and every sprite is pasted at its start plus the guide displacement (larger sprites
   first, so a ball passes over a book).

The owner rejected sprite composites as the FINAL video (2026-09-07, "half baked"); this is only
the edit source for Omni, which is asked to make it real footage.
"""

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import cleanup, prepare

logger = logging.getLogger(__name__)

SPRITE_DE = 18.0  # Lab distance natural-vs-environment that marks a mover pixel
GUIDE_DE = 12.0  # Lab distance guide-frame-0-vs-last that marks where a Blender mover started
MIN_AREA = 150  # pixels; smaller differences are image-model noise
ACROSS = 4  # px either side of the straight path searched per frame
OBJECT_DE = 15.0  # Lab distance from the median-filtered surface that marks an object pixel
ABSENT = 0.3  # template score under which the first frame does not show the mover there
ALIKE_DE = 30.0  # Lab distance to a mover's median colour under which a pixel is the mover's


@dataclass
class Sprite:
    """One mover: its pixels in the natural first frame and its path in guide frames."""

    label: int
    area: int
    bbox: tuple[int, int, int, int]
    start: tuple[float, float]
    path: list[tuple[float, float]]
    score_min: float

    def to_dict(self) -> dict:
        return asdict(self)


def sprite_masks(natural: np.ndarray, environment: np.ndarray) -> tuple[np.ndarray, int]:
    """Connected components of the natural-vs-environment difference (labels, count)."""
    diff = cleanup.delta(natural, environment) > SPRITE_DE
    mask = cv2.morphologyEx(diff.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = np.zeros(count, np.int32)
    next_label = 0
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] >= MIN_AREA:
            next_label += 1
            keep[index] = next_label
    return keep[labels], next_label


def objects_in(frame: np.ndarray) -> np.ndarray:
    """Pixels that stand out from the local surface (objects, markers) in a guide frame."""
    surface = cv2.medianBlur(frame, 41)
    return cleanup.delta(frame, surface) > OBJECT_DE


def locate_end(
    first: np.ndarray, last: np.ndarray, template: np.ndarray, changed: np.ndarray
) -> tuple:
    """Centre of the mover's end: the best match of ``template`` in the last frame, only where
    the guide changes between its first and last frame and the first frame does NOT match.

    Matching the last frame alone found the gift box's end on a static grey sketchbook
    (G-5/00002); a last-minus-first gain was inflated by negative correlation next to the ball's
    own start (00000, 00001).
    """
    h, w = template.shape[:2]
    last_scores = cv2.matchTemplate(last, template, cv2.TM_CCOEFF_NORMED)
    first_scores = cv2.matchTemplate(first, template, cv2.TM_CCOEFF_NORMED)
    centre_changed = changed[
        h // 2 : h // 2 + last_scores.shape[0], w // 2 : w // 2 + last_scores.shape[1]
    ]
    valid = centre_changed & (first_scores < ABSENT)
    scores = np.where(valid, last_scores, -1.0).astype(np.float32)
    _, best, _, (bx, by) = cv2.minMaxLoc(scores)
    return (bx + w / 2, by + h / 2), float(best)


def track(
    frames: list[np.ndarray], box: tuple[int, int, int, int], changed: np.ndarray
) -> tuple[list[tuple[float, float]], list[int], float]:
    """Path of the guide patch ``box`` (x, y, w, h at frame 0): centres, progress in px along the
    path, and the end score. The object is searched for only along the straight segment from its
    start to its end (G-5 paths are straight), and its progress never goes backwards."""
    x, y, w, h = box
    template = frames[0][y : y + h, x : x + w]
    start = (x + w / 2, y + h / 2)
    end, end_score = locate_end(frames[0], frames[-1], template, changed)
    length = max(1, int(round(np.hypot(end[0] - start[0], end[1] - start[1]))))
    ux, uy = (end[0] - start[0]) / length, (end[1] - start[1]) / length
    steps = np.arange(length + 1)
    margin = ACROSS + 2
    cx0 = max(0, int(min(start[0], end[0]) - w / 2) - margin)
    cy0 = max(0, int(min(start[1], end[1]) - h / 2) - margin)
    cx1 = min(frames[0].shape[1], int(max(start[0], end[0]) + w / 2) + margin + 1)
    cy1 = min(frames[0].shape[0], int(max(start[1], end[1]) + h / 2) + margin + 1)
    progress = []
    for frame in frames:
        scores = cv2.matchTemplate(frame[cy0:cy1, cx0:cx1], template, cv2.TM_CCOEFF_NORMED)
        best = np.full(len(steps), -1.0)
        for off in range(-ACROSS, ACROSS + 1):
            px = np.round(start[0] - w / 2 + steps * ux - off * uy).astype(int) - cx0
            py = np.round(start[1] - h / 2 + steps * uy + off * ux).astype(int) - cy0
            ok = (px >= 0) & (py >= 0) & (px < scores.shape[1]) & (py < scores.shape[0])
            vals = np.full(len(steps), -1.0)
            vals[ok] = scores[py[ok], px[ok]]
            best = np.maximum(best, vals)
        progress.append(int(np.argmax(best)))
    smooth = np.maximum.accumulate(
        np.array([int(np.median(progress[max(0, i - 2) : i + 3])) for i in range(len(progress))])
    )
    smooth[0] = 0
    path = [(start[0] + int(k) * ux, start[1] + int(k) * uy) for k in smooth]
    return path, [int(k) for k in smooth], round(end_score, 3)


def build_sprites(
    natural: np.ndarray, environment: np.ndarray, frames: list[np.ndarray]
) -> tuple[np.ndarray, list[Sprite]]:
    """Mover sprites (label image + paths) for a natural first frame over its guide frames."""
    labels, count = sprite_masks(natural, environment)
    started = cleanup.delta(frames[0], frames[-1]) > GUIDE_DE  # Blender movers at their start
    started = cv2.morphologyEx(started.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    blobs, blob_labels, blob_stats, _ = cv2.connectedComponentsWithStats(started, connectivity=8)
    found = []
    for label in range(1, count + 1):
        region = labels == label
        ys, xs = np.nonzero(region)
        pad = 12
        gx0, gy0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
        gx1 = min(natural.shape[1], int(xs.max()) + pad + 1)
        gy1 = min(natural.shape[0], int(ys.max()) + pad + 1)
        hits = np.bincount(blob_labels[gy0:gy1, gx0:gx1].ravel(), minlength=blobs)
        hits[0] = 0
        blob = int(np.argmax(hits))
        if hits[blob] < MIN_AREA / 3:  # nothing in the guide leaves this spot: not a mover
            continue
        guide_box = tuple(int(v) for v in blob_stats[blob, :4])
        path, progress, end_score = track(frames, guide_box, started.astype(bool))
        found.append((label, region, guide_box, path, progress, end_score))
    # Static things of the guide (visible at the end, away from every mover's end) never travel:
    # the image model sometimes removed a neighbour together with a mover (00004's scissors).
    static = objects_in(frames[-1])
    for _, _, (bx, by, bw, bh), path, _, _ in found:
        ex, ey = path[-1]
        static[
            max(0, int(ey - bh / 2) - 6) : int(ey + bh / 2) + 7,
            max(0, int(ex - bw / 2) - 6) : int(ex + bw / 2) + 7,
        ] = False
    static = cv2.dilate(static.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    movers = np.zeros(labels.shape, np.int32)
    sprites = []
    for label, region, _, path, _, end_score in found:
        body = region & ~static
        if body.sum() < MIN_AREA:
            continue
        # Give back the static-masked pixels that look like the mover itself (00002: the box
        # overlapped the Blender scissors, and a red sliver of it stayed behind); unlike ones
        # (the silver scissors) stay put.
        lab = cv2.cvtColor(natural, cv2.COLOR_BGR2LAB).astype(np.float32)
        colour = np.median(lab[body], axis=0)
        alike = np.sqrt(((lab - colour) ** 2).sum(axis=-1)) < ALIKE_DE
        region = body | (region & static & alike)
        ys, xs = np.nonzero(region)
        movers[region] = label
        box = (int(xs.min()), int(ys.min()), int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1)
        sprites.append(Sprite(label, int(region.sum()), box, path[0], path, end_score))
    return movers, sprites


def fill(natural: np.ndarray, environment: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """``natural`` with ``hole`` filled from ``environment``, seam-free (one clone per region)."""
    out = natural.copy()
    grown = cv2.dilate(hole.astype(np.uint8), np.ones((15, 15), np.uint8))
    count, regions, stats, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    height, width = natural.shape[:2]
    for index in range(1, count):
        x, y, w, h = (int(v) for v in stats[index, :4])
        if x < 2 or y < 2 or x + w > width - 2 or y + h > height - 2:  # clone needs a border
            part = regions == index
            out[part] = environment[part]
            continue
        mask = ((regions == index) * 255).astype(np.uint8)
        out = cv2.seamlessClone(environment, out, mask, (x + w // 2, y + h // 2), cv2.NORMAL_CLONE)
    return out


def render(
    environment: np.ndarray,
    natural: np.ndarray,
    labels: np.ndarray,
    sprites: list[Sprite],
    frame_count: int,
) -> list[np.ndarray]:
    """Composite frames: sprites translated by their guide displacement over the environment."""
    order = sorted(sprites, key=lambda s: -s.area)  # big flat things under small round ones
    alphas = {}
    for sprite in order:
        mask = (labels == sprite.label).astype(np.float32)
        alphas[sprite.label] = cv2.GaussianBlur(mask, (5, 5), 0)
    height, width = environment.shape[:2]
    out = []
    for t in range(frame_count):
        frame = environment.astype(np.float32)
        for sprite in order:
            dx = sprite.path[t][0] - sprite.start[0]
            dy = sprite.path[t][1] - sprite.start[1]
            shift = np.float32([[1, 0, dx], [0, 1, dy]])
            layer = cv2.warpAffine(natural, shift, (width, height), flags=cv2.INTER_LINEAR)
            alpha = cv2.warpAffine(alphas[sprite.label], shift, (width, height))[..., None]
            frame = frame * (1 - alpha) + layer.astype(np.float32) * alpha
        out.append(np.clip(frame, 0, 255).astype(np.uint8))
    return out


def build_composite(guide: Path, design_dir: Path, out_dir: Path) -> Path:
    """Write ``out_dir/guide.mp4`` (+ ``guide_first.png``, ``sprites.png``, ``composite.json``).

    Args:
        guide: The Blender guide video (1280x720, 24 fps) whose paths are followed.
        design_dir: Folder with ``natural_first.png`` and ``environment.png`` (stage 1).
        out_dir: Destination folder.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = prepare.read_frames(guide)
    natural = cv2.imread(str(design_dir / "natural_first.png"))
    environment = cleanup.align(cv2.imread(str(design_dir / "environment.png")), natural)
    labels, sprites = build_sprites(natural, environment, frames)
    if not sprites:
        raise RuntimeError(f"no mover sprites found for {guide}")
    # Background: the natural frame itself, with the mover pixels filled from the environment
    # plate by Poisson blending (a straight paste left ghost discs where the regenerated plate's
    # tone differs from the photograph's).
    background = fill(natural, environment, labels > 0)
    composite = render(background, natural, labels, sprites, len(frames))
    prepare.write_video(composite, out_dir / "guide.mp4")
    cv2.imwrite(str(out_dir / "guide_first.png"), composite[0])
    shown = natural.copy()
    for sprite in sprites:
        shown[labels == sprite.label] = (0.5 * shown[labels == sprite.label] + [0, 0, 127]).astype(
            np.uint8
        )
        for a, b in zip(sprite.path[:-1], sprite.path[1:]):
            cv2.line(shown, tuple(map(int, a)), tuple(map(int, b)), (0, 255, 255), 2)
    cv2.imwrite(str(out_dir / "sprites.png"), shown)
    spec = json.loads((guide.parent / "guide.json").read_text())
    spec["composite"] = {"sprites": [s.to_dict() for s in sprites], "source_guide": str(guide)}
    (out_dir / "guide.json").write_text(json.dumps(spec, indent=1))
    report = {
        "sprites": len(sprites),
        "end_match": [s.score_min for s in sprites],
        "areas": [s.area for s in sprites],
    }
    (out_dir / "composite.json").write_text(json.dumps(report, indent=1))
    logger.info("composite guide %s: %s", out_dir, report)
    return out_dir / "guide.mp4"
