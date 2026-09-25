#!/usr/bin/env python3
"""Recover a family-agnostic latent state from one VBVR-Bench clip (``bench500-state/v1``).

The bench clips are abstract renders (few flat colours plus antialiasing) stored as low-bitrate
MPEG-4, so every frame carries codec noise, chroma bleed and edge ringing. The recovery runs in
five stages, all from ``ground_truth.mp4`` alone:

1. **Background** -- the colour mode of a 2 px border band over sampled frames.
2. **Palette** -- peaks of the colour histogram of *flat* pixels (3x3 range below a tolerance),
   then colours of thin structures that are never flat (1-2 px lines) found greedily among
   non-flat pixels that no mix of their neighbourhood's colours explains.
3. **Labelling** -- flat pixels take the nearest palette colour; an antialiased edge pixel is
   snapped to one end of the best mixing segment between its neighbourhood's flat colours (or a
   neighbourhood colour and a thin-line colour), so a 50 % grey between a black wall and a white
   floor becomes wall or floor, never a grey grid line. Pixels whose colour has not moved since
   they were last labelled keep their label (temporal hysteresis against codec flicker).
4. **Decomposition** -- a pixel whose label is constant (allowing short background flicker and
   occlusion by other colours) is static; static pixels are split by colour and connectivity
   into layers. Everything else, per frame, is split by colour into components that are linked
   into tracks by overlap, then recolour-by-overlap, then nearest centroid, with merge, split,
   appear and vanish events. Rigid tracks get a rotation angle by registration.
5. **Round trip** -- background + static polygons + per-frame track polygons are re-rasterised
   and compared with the labelled clip (colour-class IoU over non-background pixels) and with
   the decoded RGB (mean absolute error).

Coordinates: ``cx``/``cy`` are continuous (pixel ``(i, j)`` spans ``[i, i+1] x [j, j+1]``);
``polygons``, ``holes``, ``bbox`` and ``segments`` are integer pixel indices (vertices run
through boundary-pixel centres, so ``cv2.fillPoly`` reproduces the mask).

Outputs per sample: ``state.json``, ``masks.npz`` (bit-packed along the last axis; static layers
store one frame, tracks store every clip frame) and ``roundtrip.png`` (decoded | re-rasterised |
mismatch, worst frame).

Examples:
    # one clip, output written directly into --out (the run_shard.py contract)
    python scripts/bench500/extract_state.py --clip .../O-27_x/00000/ground_truth.mp4 \
        --family O-27 --sample 00000 --split Out-of-Domain_50 --out state/O-27/00000

    # a bench root, filtered and sharded, output under --out/<F>/<S>/
    python scripts/bench500/extract_state.py --bench outputs/bench500/vbvr-bench \
        --families O-27,G-15 --out outputs/bench500-blender/state-local --workers 3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import sys
import time
import traceback
import zipfile
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

SCHEMA = "bench500-state/v1"
SPLITS = ("In-Domain_50", "Out-of-Domain_50")
SHAPE_CLASSES = (
    "disc", "ring", "rect", "square", "triangle", "polygon", "line",
    "polyline", "arrow", "grid", "text", "dot", "region", "curve",
)  # fmt: skip
LINE_LIKE = ("line", "polyline", "arrow", "grid", "curve")
PASS_MIN_IOU = 0.85
PASS_MEAN_IOU = 0.93
MAX_PALETTE = 32  # the labeller packs neighbourhood colour sets into 32 bits
NEAR_FLAT_RADIUS = 4  # non-flat pixels this close to flat ground may be thin-line cores
LINE_OWN_DOMINANCE = 8.0  # own-colour pixels by which a line peak overrides a mix-gain winner
LINE_OWN_MIN_RGB = 80.0  # ... when it is at least this far from that winner
LINE_OWN_MIN_FRAME_FRAC = 0.005  # ... and covers this much of its best frame
NEIGHBOUR_OFFSETS = (
    (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1),
    (-2, -2), (-2, 0), (-2, 2), (0, -2), (0, 2), (2, -2), (2, 0), (2, 2),
)  # fmt: skip

FrameSource = Callable[[], Iterator[np.ndarray]]


@dataclass
class ExtractConfig:
    """Tunable thresholds of the recovery (defaults validated on the 20-family set)."""

    max_sample_frames: int = 24
    flat_tol: int = 14
    change_tol: int = 8
    bg_tol: float = 24.0
    palette_radius: float = 22.0
    min_peak_px: int = 12
    dup_radius: float = 48.0
    min_core_px: int = 4
    min_line_px: int = 16
    discover_mix_tol: float = 24.0
    line_dup_radius: float = 40.0
    transient_frac: float = 0.12
    transient_mix_tol: float = 12.0
    fade_mix_tol: float = 16.0
    fade_max_run: float = 3.0
    fade_min_provenance: float = 0.5
    fade_drift_luma: float = 4.0
    fade_drift_frac: float = 0.5
    max_residual_colours: int = 12
    mix_tol: float = 30.0
    out_penalty: float = 12.0
    mix_weight: float = 0.05
    chroma_evidence: float = 0.3
    static_noise_frac: float = 0.03
    coherent_px: int = 12
    group_gap: int = 1
    min_static_px: int = 3
    min_track_px: int = 5
    flicker_max_px: int = 400
    recolour_iou: float = 0.9
    link_gap: int = 2
    merge_memory: int = 120
    poly_eps: float = 0.5
    max_segments: int = 400


# --------------------------------------------------------------------------------------------
# decoding


def iter_video_frames(path: Path) -> Iterator[np.ndarray]:
    """Yield RGB frames of a video.

    Args:
        path: Video file.

    Yields:
        ``(H, W, 3)`` uint8 RGB frames.
    """
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {path}")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    finally:
        cap.release()


def video_fps(path: Path) -> float:
    """Container frame rate of a video (0.0 when unknown)."""
    cap = cv2.VideoCapture(str(path))
    try:
        return float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    finally:
        cap.release()


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sample_frames(source: FrameSource, max_frames: int) -> tuple[list[np.ndarray], list[int], int]:
    """Decode a clip once, keeping up to ``max_frames`` evenly spaced frames (first and last).

    Args:
        source: Frame source.
        max_frames: Frames to keep.

    Returns:
        Kept frames, their indices, and the exact frame count.
    """
    frames = list(source()) if max_frames <= 0 else None
    if frames is not None:
        return frames, list(range(len(frames))), len(frames)
    reservoir: dict[int, np.ndarray] = {}
    stride = 1
    count = 0
    last: np.ndarray | None = None
    for i, fr in enumerate(source()):
        count = i + 1
        last = fr
        if i % stride == 0:
            reservoir[i] = fr
            if len(reservoir) > 2 * max_frames:
                stride *= 2
                reservoir = {k: v for k, v in reservoir.items() if k % stride == 0}
    if last is None:
        raise RuntimeError("clip has no decodable frames")
    reservoir[count - 1] = last
    keys = sorted(reservoir)
    if len(keys) > max_frames:
        pick = np.unique(np.round(np.linspace(0, len(keys) - 1, max_frames)).astype(int))
        keys = [keys[i] for i in pick]
    return [reservoir[k] for k in keys], keys, count


# --------------------------------------------------------------------------------------------
# colour helpers


def quant5(rgb: np.ndarray) -> np.ndarray:
    """15-bit colour index (5 bits per channel)."""
    r = rgb[..., 0].astype(np.int32) >> 3
    g = rgb[..., 1].astype(np.int32) >> 3
    b = rgb[..., 2].astype(np.int32) >> 3
    return (r << 10) | (g << 5) | b


def quant6(rgb: np.ndarray) -> np.ndarray:
    """18-bit colour index (6 bits per channel)."""
    r = rgb[..., 0].astype(np.int32) >> 2
    g = rgb[..., 1].astype(np.int32) >> 2
    b = rgb[..., 2].astype(np.int32) >> 2
    return (r << 12) | (g << 6) | b


def bin_centres(bits: int) -> np.ndarray:
    """RGB centre of every quantisation bin, indexed like :func:`quant5`/:func:`quant6`."""
    n = 1 << bits
    step = 256 // n
    v = np.arange(n, dtype=np.float32) * step + (step - 1) / 2.0
    r, g, b = np.meshgrid(v, v, v, indexing="ij")
    return np.stack([r, g, b], axis=-1).reshape(-1, 3)


def local_range(rgb: np.ndarray) -> np.ndarray:
    """Max over channels of the 3x3 max-min range."""
    k = np.ones((3, 3), np.uint8)
    return (cv2.dilate(rgb, k) - cv2.erode(rgb, k)).max(axis=2)


def nearest_colour(cols: np.ndarray, palette: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nearest palette index and distance for many colours (chunked)."""
    out_i = np.empty(len(cols), np.int32)
    out_d = np.empty(len(cols), np.float32)
    pal = palette.astype(np.float32)
    for s in range(0, len(cols), 65536):
        c = cols[s : s + 65536].astype(np.float32)
        d2 = ((c[:, None, :] - pal[None, :, :]) ** 2).sum(-1)
        i = d2.argmin(1)
        out_i[s : s + len(c)] = i
        out_d[s : s + len(c)] = np.sqrt(d2[np.arange(len(c)), i])
    return out_i, out_d


FOLD_MIN_CHROMA_GAP = 20.0  # YUV chroma distance at which a nearest colour is unrelated


def palette_lut(centres: np.ndarray, palette: np.ndarray, cfg: ExtractConfig) -> np.ndarray:
    """Palette index of every colour-bin centre, folding off-palette mixes into a line end.

    ``prune_transient_mixes`` drops the flat intermediates of a fade on the promise that its
    pixels "snap to whichever end they are closer to", but nearest-colour snapping honours that
    only when an end IS the nearest palette colour. G-223's rings fade in from pale to near-black
    over white: a mid grey (120, 120, 120) is 110 RGB from green (46, 201, 110) and 206 from
    the ring's black, so 46 fade frames of ring became green and pink "segments" bound to the
    answer lines (G-223/00003: 26 phantom tracks, 5 of its 10 renders failing). A bin centre
    that lies within ``fade_mix_tol`` of the mixing line of two palette colours and is more
    than ``palette_radius`` further from every palette colour than from that line takes the
    line's nearer end; every other bin keeps its nearest colour.

    Args:
        centres: ``(N, 3)`` RGB bin centres.
        palette: ``(K, 3)`` palette (background first).
        cfg: Configuration.

    Returns:
        ``(N,)`` int32 palette indices.
    """
    idx, dist = nearest_colour(centres, palette)
    k = len(palette)
    far = np.flatnonzero(dist > cfg.palette_radius)
    if k < 3 or far.size == 0:
        return idx
    cols = centres[far].astype(np.float32)
    pal = palette.astype(np.float32)
    best_d = np.full(len(far), np.inf, np.float32)
    best_end = idx[far].copy()
    for a in range(k):
        for b in range(a + 1, k):
            seg = pal[b] - pal[a]
            l2 = max(float(seg @ seg), 1e-6)
            t = np.clip(((cols - pal[a]) @ seg) / l2, 0.0, 1.0)
            d = np.sqrt(((cols - pal[a] - t[:, None] * seg) ** 2).sum(-1))
            better = d < best_d
            best_d[better] = d[better]
            best_end[better] = np.where(t[better] < 0.5, a, b)
    # ... and only when the nearest colour's chroma is unrelated to the bin's (a grey snapping
    # to green or pink); a pink bin nearest a darker red keeps it, as before (G-250's fill).
    uv_bin = to_yuv(cols)[:, 1:]
    uv_near = to_yuv(pal[idx[far]])[:, 1:]
    chroma_gap = np.sqrt(((uv_bin - uv_near) ** 2).sum(-1))
    unrelated = chroma_gap > np.maximum(FOLD_MIN_CHROMA_GAP, 0.5 * np.sqrt((uv_near**2).sum(-1)))
    fold = (best_d <= cfg.fade_mix_tol) & (dist[far] > best_d + cfg.palette_radius) & unrelated
    out = idx.copy()
    out[far[fold]] = best_end[fold]
    return out


RGB_TO_YUV = np.array(
    [[0.299, 0.587, 0.114], [-0.169, -0.331, 0.5], [0.5, -0.419, -0.081]], np.float32
)


def to_yuv(rgb: np.ndarray) -> np.ndarray:
    """BT.601 full-range YUV of RGB colours (``(..., 3)`` float32)."""
    return np.asarray(rgb, np.float32) @ RGB_TO_YUV.T


def mix_distance(x: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Distance of colours to the 4:2:0 mixing box between ``a`` and each of ``b``.

    MPEG-4 stores luma at full resolution and chroma at half resolution, so the pixels of a thin
    edge between colours ``a`` and ``b`` mix luma and chroma by *different* fractions: a dark
    dash on a light floor shows as a grey band (dash luma, floor chroma) beside a tinted band
    (floor luma, dash chroma). The mixing set is therefore the box ``Y = Ya + s dY``,
    ``UV = UVa + t dUV`` with independent ``s, t`` in ``[0, 1]``. Membership follows the luma
    fraction ``s`` (full resolution, so it carries the geometry) unless the two colours share
    their luma, in which case it follows the chroma fraction ``t``.

    Args:
        x: ``(M, 3)`` RGB colours.
        a: ``(3,)`` RGB colour.
        b: ``(K, 3)`` RGB colours.

    Returns:
        ``(M, K)`` distances (YUV units) and ``(M, K)`` membership fractions toward ``b``.
    """
    xy, ay, by = to_yuv(x), to_yuv(a), to_yuv(b)
    d_y = by[:, 0] - ay[0]
    safe = np.where(np.abs(d_y) < 1e-3, 1e-3, d_y)
    s = np.clip((xy[:, 0:1] - ay[0]) / safe[None, :], 0.0, 1.0)
    e_y = xy[:, 0:1] - (ay[0] + s * d_y[None, :])
    d_uv = by[:, 1:] - ay[1:][None, :]
    l2 = np.maximum((d_uv**2).sum(-1), 1e-6)
    rel = xy[:, 1:] - ay[1:][None, :]
    t = np.clip((rel @ d_uv.T) / l2[None, :], 0.0, 1.0)
    e_uv = rel[:, None, :] - t[:, :, None] * d_uv[None, :, :]
    dist = np.sqrt(e_y**2 + (e_uv**2).sum(-1))
    luma_led = np.abs(d_y)[None, :] >= 24.0
    member = np.where(luma_led | (np.sqrt(l2)[None, :] < 12.0), s, t)
    return dist, member


def bits_to_rows(masks: np.ndarray, k: int) -> np.ndarray:
    """``(M, k)`` bool membership matrix from int64 bitmasks."""
    return ((masks[:, None] >> np.arange(k, dtype=np.int64)[None, :]) & 1).astype(bool)


def neighbour_sets(flat_labels: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Bitmask of flat labels in the 5x5 neighbourhood (16 taps) of pixels ``idx``.

    Args:
        flat_labels: ``(H, W)`` uint8 labels with 255 where the pixel is not flat.
        idx: Flat pixel indices.

    Returns:
        ``(N,)`` int64 bitmasks.
    """
    h, w = flat_labels.shape
    padded = cv2.copyMakeBorder(flat_labels, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=255)
    wp = w + 4
    ys, xs = np.divmod(idx, w)
    base = (ys + 2) * wp + (xs + 2)
    offs = np.array([dy * wp + dx for dy, dx in NEIGHBOUR_OFFSETS], np.int64)
    neigh = padded.ravel()[base[:, None] + offs[None, :]].astype(np.int64)
    bits = np.where(neigh != 255, np.left_shift(np.int64(1), neigh & 63), np.int64(0))
    return np.bitwise_or.reduce(bits, axis=1)


# --------------------------------------------------------------------------------------------
# background and palette


def estimate_background(frames: Sequence[np.ndarray], tol: float) -> tuple[np.ndarray, str]:
    """Background colour: the lightest of the border mode and any colour filling the frame.

    The border mode alone picks the walls of a maze whose outer wall touches the border, or the
    letterbox bars of a framed diagram, turning the actual floor into one giant static layer.
    Abstract renders almost always draw on a light ground, so among the border-mode colour and
    every colour covering at least a quarter of the sampled frames, the highest luma wins.

    Args:
        frames: Sampled RGB frames.
        tol: RGB radius that counts as one colour.

    Returns:
        ``(rgb float32, kind)`` with kind ``uniform`` when >= 90 % of the border matches the
        chosen colour, else ``mixed``.
    """
    bands = []
    for fr in frames:
        bands.extend([fr[:2].reshape(-1, 3), fr[-2:].reshape(-1, 3)])
        bands.extend([fr[:, :2].reshape(-1, 3), fr[:, -2:].reshape(-1, 3)])
    border = np.concatenate(bands)
    step = max(1, int(math.sqrt(frames[0].shape[0] * frames[0].shape[1] / 65536)))
    body = np.concatenate([fr[::step, ::step].reshape(-1, 3) for fr in frames])

    def cluster(px: np.ndarray, seed: np.ndarray) -> np.ndarray:
        centre = seed.astype(np.float64)
        pf = px.astype(np.float64)
        for _ in range(2):
            near = np.sqrt(((pf - centre) ** 2).sum(-1)) <= tol
            if near.any():
                centre = pf[near].mean(0)
        return centre

    def mode_colour(px: np.ndarray) -> np.ndarray:
        q = quant5(px)
        mode = np.bincount(q, minlength=1 << 15).argmax()
        return px[q == mode].astype(np.float64).mean(0)

    cands = [cluster(border, mode_colour(border))]
    rest = body.astype(np.float64)
    for _ in range(3):
        if len(rest) == 0:
            break
        c = cluster(rest, mode_colour(rest.astype(np.uint8)))
        near = np.sqrt(((rest - c) ** 2).sum(-1)) <= tol
        if near.sum() < 0.25 * len(body):
            break
        cands.append(c)
        rest = rest[~near]
    best = max(cands, key=lambda c: float(to_yuv(c)[0]))
    frac = float((np.sqrt(((border.astype(np.float64) - best) ** 2).sum(-1)) <= tol).mean())
    return best.astype(np.float32), ("uniform" if frac >= 0.9 else "mixed")


def _greedy_peaks(
    total: np.ndarray,
    per_frame: np.ndarray,
    mean_cols: np.ndarray,
    radius: float,
    min_px: int,
    exclude: np.ndarray,
    max_peaks: int,
) -> list[tuple[np.ndarray, int, int, int]]:
    """Greedy histogram peak extraction.

    Args:
        total: ``(B,)`` counts per bin.
        per_frame: ``(F, B)`` counts per sampled frame.
        mean_cols: ``(B, 3)`` mean colour of each bin.
        radius: RGB radius gathered into one peak.
        min_px: Required count of the peak in its best frame.
        exclude: ``(E, 3)`` colours whose neighbourhoods are removed first.
        max_peaks: Cap on returned peaks.

    Returns:
        ``(colour, total count, best-frame count, frames with >= min_px)`` per accepted peak,
        strongest first.
    """
    alive = total > 0
    for c in exclude:
        d = np.sqrt(((mean_cols - c[None, :]) ** 2).sum(-1))
        alive &= d > radius
    peaks: list[tuple[np.ndarray, int, int, int]] = []
    guard = 0
    while len(peaks) < max_peaks and guard < 4096:
        guard += 1
        live = np.flatnonzero(alive)
        if live.size == 0:
            break
        b = live[total[live].argmax()]
        if total[b] < min_px:
            break
        centre = mean_cols[b]
        for _ in range(2):
            d = np.sqrt(((mean_cols[live] - centre[None, :]) ** 2).sum(-1))
            mem = live[d <= radius]
            w = total[mem].astype(np.float64)
            centre = (mean_cols[mem] * w[:, None]).sum(0) / max(w.sum(), 1.0)
        d = np.sqrt(((mean_cols[live] - centre[None, :]) ** 2).sum(-1))
        mem = np.union1d(live[d <= radius], [b])
        pf = per_frame[:, mem].sum(1)
        best = int(pf.max())
        alive[mem] = False
        if best >= min_px:
            peaks.append(
                (centre.astype(np.float32), int(total[mem].sum()), best, int((pf >= min_px).sum()))
            )
    return peaks


def _core_ok(
    frames: Sequence[np.ndarray],
    flats: Sequence[np.ndarray],
    palette: np.ndarray,
    cand: int,
    min_core: int,
) -> bool:
    """True when palette entry ``cand`` owns a solid 3x3 core in some sampled frame."""
    centres = bin_centres(5)
    lut, _ = nearest_colour(centres, palette)
    k = np.ones((3, 3), np.uint8)
    scores = []
    for fr, flat in zip(frames, flats):
        lab = lut[quant5(fr)]
        m = ((lab == cand) & flat).astype(np.uint8)
        scores.append((int(m.sum()), m))
    scores.sort(key=lambda s: -s[0])
    for n, m in scores[:4]:
        if n < min_core:
            break
        if int(cv2.erode(m, k).sum()) >= min_core:
            return True
    return False


def rgb_segment_distance(x: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """RGB distance of one colour to the segment ``a -> b`` and the mix fraction."""
    seg = b - a
    l2 = float(max((seg**2).sum(), 1e-6))
    t = float(np.clip(((x - a) * seg).sum() / l2, 0.0, 1.0))
    return float(np.sqrt(((x - a - t * seg) ** 2).sum())), t


def prune_transient_mixes(
    palette: list[np.ndarray], presence: list[int], n_frames: int, cfg: ExtractConfig
) -> tuple[list[np.ndarray], int]:
    """Drop short-lived colours that sit on the mixing line of two other palette colours.

    Fades (a tile dissolving, a marker blending in) leave one flat intermediate colour per
    frame. Kept, each becomes a palette entry and every fading object a burst of one-frame
    tracks; dropped, the fading pixels snap to whichever end they are closer to, i.e. the
    object appears or vanishes at half opacity. A colour present for more than
    ``transient_frac`` of the sampled frames is never dropped, so a mixed colour that is the
    answer (O-16) survives.

    Args:
        palette: Colours, background first.
        presence: Sampled frames in which each colour reaches its support threshold.
        n_frames: Number of sampled frames.
        cfg: Configuration.

    Returns:
        Surviving colours and the number dropped.
    """
    limit = max(1, int(round(cfg.transient_frac * n_frames)))
    keep = list(range(len(palette)))
    dropped = 0
    for i in sorted(range(1, len(palette)), key=lambda j: presence[j]):
        if presence[i] > limit:
            continue
        others = [j for j in keep if j != i]
        hit = False
        for ai, a in enumerate(others):
            for b in others[ai + 1 :]:
                d, t = rgb_segment_distance(palette[i], palette[a], palette[b])
                if d <= cfg.transient_mix_tol and 0.1 <= t <= 0.9:
                    hit = True
                    break
            if hit:
                break
        if hit:
            keep.remove(i)
            dropped += 1
    return [palette[i] for i in keep], dropped


def build_palette(
    frames: Sequence[np.ndarray], cfg: ExtractConfig
) -> tuple[np.ndarray, str, dict[str, Any]]:
    """Background plus palette from sampled frames.

    Args:
        frames: Sampled RGB frames.
        cfg: Configuration.

    Returns:
        ``(palette (K,3) float32 with background at 0, background kind, diagnostics)``.
    """
    bg, bg_kind = estimate_background(frames, cfg.bg_tol)
    nb = 1 << 15
    flats = [local_range(fr) <= cfg.flat_tol for fr in frames]
    per_frame = np.zeros((len(frames), nb), np.int32)
    sums = np.zeros((nb, 3), np.float64)
    for i, (fr, flat) in enumerate(zip(frames, flats)):
        q = quant5(fr)[flat]
        px = fr[flat].astype(np.float64)
        per_frame[i] = np.bincount(q, minlength=nb)
        for c in range(3):
            sums[:, c] += np.bincount(q, weights=px[:, c], minlength=nb)
    total = per_frame.sum(0)
    mean_cols = np.where(total[:, None] > 0, sums / np.maximum(total[:, None], 1), 0).astype(
        np.float32
    )
    peaks = _greedy_peaks(
        total, per_frame, mean_cols, cfg.palette_radius, cfg.min_peak_px, bg[None, :], 64
    )
    palette = [bg]
    presence = [len(frames)]
    rejected_dups = 0
    for col, _tot, _best, present in peaks:
        if len(palette) >= MAX_PALETTE:
            break
        pal = np.stack(palette)
        d = np.sqrt(((pal - col[None, :]) ** 2).sum(-1))
        if d.min() <= cfg.palette_radius:
            continue
        if d.min() <= cfg.dup_radius:
            trial = np.vstack([pal, col[None, :]])
            if not _core_ok(frames, flats, trial, len(trial) - 1, cfg.min_core_px):
                rejected_dups += 1
                continue
        palette.append(col)
        presence.append(present)
    palette, n_transient = prune_transient_mixes(palette, presence, len(frames), cfg)
    n_flat = len(palette)
    residual = discover_line_colours(frames, flats, np.stack(palette), cfg)
    for col in residual:
        if len(palette) >= MAX_PALETTE:
            break
        palette.append(col)
    diag = {
        "flat_colours": n_flat - 1,
        "line_colours": len(palette) - n_flat,
        "rejected_duplicates": rejected_dups,
        "dropped_transient_mixes": n_transient,
    }
    return np.stack(palette).astype(np.float32), bg_kind, diag


def discover_line_colours(
    frames: Sequence[np.ndarray],
    flats: Sequence[np.ndarray],
    palette: np.ndarray,
    cfg: ExtractConfig,
) -> list[np.ndarray]:
    """Colours of structures that are never flat (thin lines), found greedily.

    A non-flat pixel is explained when it lies within ``discover_mix_tol`` of a segment between
    two flat colours of its neighbourhood, or between one of them and an already accepted line
    colour. Each round accepts the unexplained colour cluster that explains the most pixels.

    Args:
        frames: Sampled RGB frames.
        flats: Flat masks of those frames.
        palette: Palette found from flat pixels.
        cfg: Configuration.

    Returns:
        New colours, strongest first.
    """
    k = len(palette)
    centres5 = bin_centres(5)
    lut5, _ = nearest_colour(centres5, palette)
    keys_all = []
    near_kernel = np.ones((2 * NEAR_FLAT_RADIUS + 1, 2 * NEAR_FLAT_RADIUS + 1), np.uint8)
    for fi, (fr, flat) in enumerate(zip(frames, flats)):
        fl = np.where(flat, lut5[quant5(fr)], 255).astype(np.uint8)
        idx = np.flatnonzero(~flat)
        if idx.size == 0:
            continue
        masks = neighbour_sets(fl, idx)
        q = quant5(fr).ravel()[idx].astype(np.int64)
        # the core of a 1-3 px antialiased line has no flat pixel among its 16 taps (both
        # flanks are mixes too); it still counts as a thin structure when flat ground is close
        near = (cv2.dilate(flat.astype(np.uint8), near_kernel).ravel()[idx] > 0).astype(np.int64)
        keys_all.append((np.int64(fi) << 50) | (near << 47) | (q << 32) | masks)
    if not keys_all:
        return []
    ukeys, counts = np.unique(np.concatenate(keys_all), return_counts=True)
    fidx = (ukeys >> 50).astype(np.int64)
    combo = ukeys & ((np.int64(1) << 50) - 1)
    ucombo, inv = np.unique(combo, return_inverse=True)
    n_combo = len(ucombo)
    combo_total = np.bincount(inv, weights=counts, minlength=n_combo)
    q = ((ucombo >> 32) & 0x7FFF).astype(np.int64)
    near_flat = ((ucombo >> 47) & 1).astype(bool)
    cmask = ucombo & 0xFFFFFFFF
    cols = centres5[q]
    member = bits_to_rows(cmask, k)
    # a pixel with no flat tap (a thin-line core) may be a mix of any two palette colours
    member[cmask == 0] = True
    # best explanation distance using pairs inside the neighbourhood set
    best = np.full(n_combo, np.inf, np.float32)
    for a in range(k):
        rows = np.flatnonzero(member[:, a])
        if rows.size == 0:
            continue
        d, _ = mix_distance(cols[rows], palette[a], palette)
        d = np.where(member[rows], d, np.inf).min(1)
        best[rows] = np.minimum(best[rows], d)
    near_i, near_d = nearest_colour(cols, palette)
    explained = (best <= cfg.discover_mix_tol) | (near_d <= cfg.palette_radius)
    accepted: list[np.ndarray] = []
    structures: set[int] = set()
    frame_px = int(frames[0].shape[0] * frames[0].shape[1])
    n_frames = len(frames)
    for _ in range(cfg.max_residual_colours):
        un = np.flatnonzero(~explained & ((cmask != 0) | near_flat))
        if un.size == 0:
            break
        # cluster unexplained colours by 5-bit bin
        qb = q[un]
        per_frame = np.zeros((n_frames, 1 << 15), np.int32)
        sel = np.isin(inv, un)
        np.add.at(per_frame, (fidx[sel], q[inv[sel]]), counts[sel])
        tot = per_frame.sum(0)
        if tot.max() < cfg.min_line_px:
            break
        peaks = _greedy_peaks(
            tot, per_frame, centres5, cfg.palette_radius, cfg.min_line_px,
            np.zeros((0, 3), np.float32), 12,
        )  # fmt: skip
        if not peaks:
            break
        gains = []
        own = []
        for col, _tot, _best, _present in peaks:
            d, _ = mix_distance(cols[un], col, palette)
            dmin = np.where(member[un], d, np.inf).min(1)
            dself = np.sqrt(((cols[un] - col[None, :]) ** 2).sum(-1))
            gain = combo_total[un][(dmin <= cfg.discover_mix_tol) | (dself <= cfg.palette_radius)]
            gains.append(float(gain.sum()))
            own.append(float(combo_total[un][dself <= cfg.palette_radius].sum()))
        pick = int(np.argmax(gains))
        structure = False
        # a dark colour's mixing box with the ground spans every lighter grey, so it "explains" a
        # light 1 px lattice as its own antialias and wins on gain; but a stroke's antialias never
        # outnumbers the stroke by this much at this distance, over this much of a frame (G-13:
        # grid grey 525k own px vs black digits 6k, 330 RGB apart, 21980 px in its best frame =
        # 2.1 %; a codec-lightened dark line's core is 42 RGB off it; the edge-mix clusters of
        # G-136/G-138/G-140/G-147 that also out-count their winner hold <= 311 px = 0.03 %)
        dominant = int(np.argmax(own))
        far = float(np.sqrt(((peaks[dominant][0] - peaks[pick][0]) ** 2).sum()))
        if (
            own[dominant] >= LINE_OWN_DOMINANCE * max(own[pick], 1.0)
            and far > LINE_OWN_MIN_RGB
            and peaks[dominant][2] >= LINE_OWN_MIN_FRAME_FRAC * frame_px
        ):
            pick = dominant
            structure = True
        col = peaks[pick][0]
        pal_all = np.vstack([palette] + [c[None, :] for c in accepted]) if accepted else palette
        if np.sqrt(((pal_all - col[None, :]) ** 2).sum(-1)).min() > cfg.line_dup_radius:
            if structure:
                structures.add(len(accepted))
            accepted.append(col)
        d, _ = mix_distance(cols[un], col, palette)
        dmin = np.where(member[un], d, np.inf).min(1)
        dself = np.sqrt(((cols[un] - col[None, :]) ** 2).sum(-1))
        explained[un[(dmin <= cfg.discover_mix_tol) | (dself <= cfg.palette_radius)]] = True
        del qb
    return prune_mixed_colours(palette, accepted, cfg, structures)


def prune_mixed_colours(
    palette: np.ndarray,
    accepted: list[np.ndarray],
    cfg: ExtractConfig,
    structures: set[int] | None = None,
) -> list[np.ndarray]:
    """Drop line colours that are themselves mixes of a palette colour and another line colour.

    Greedy discovery can accept the mid tone of an antialiased outline before its true colour;
    once the true colour is in, the mid tone sits inside the mixing box and only fragments the
    outline. A colour discovery accepted as a structure (its own pixels dominated the round, see
    ``LINE_OWN_DOMINANCE``) is never pruned: G-13's light-grey 1 px lattice sits on the
    ground-to-black-digit line.

    Args:
        palette: Flat-pixel palette.
        accepted: Line colours in acceptance order.
        cfg: Configuration.
        structures: Indices into ``accepted`` of colours accepted as structures.

    Returns:
        The surviving line colours.
    """
    keep = list(accepted)
    flags = [i in (structures or set()) for i in range(len(accepted))]
    changed = True
    while changed and len(keep) > 1:
        changed = False
        for i, col in enumerate(keep):
            others = [c for j, c in enumerate(keep) if j != i]
            partners = np.vstack([palette] + [c[None, :] for c in others])
            for a in partners:
                d, m = mix_distance(col[None, :], a, np.stack(others))
                ok = (d[0] <= cfg.discover_mix_tol) & (m[0] >= 0.15) & (m[0] <= 0.85)
                ok &= not flags[i]
                if ok.any():
                    keep.pop(i)
                    flags.pop(i)
                    changed = True
                    break
            if changed:
                break
    return keep


# --------------------------------------------------------------------------------------------
# labelling


class Labeler:
    """Snap every pixel of a frame to a palette index, with antialiasing-aware edge handling."""

    def __init__(self, palette: np.ndarray, cfg: ExtractConfig) -> None:
        """Precompute the nearest-colour LUT.

        Args:
            palette: ``(K, 3)`` palette with the background at index 0.
            cfg: Configuration.
        """
        self.palette = palette.astype(np.float32)
        self.k = len(palette)
        self.cfg = cfg
        centres = bin_centres(6)
        self.lut = palette_lut(centres, self.palette, cfg).astype(np.uint8)
        self.centres = centres
        self.cache: dict[int, int] = {}
        self.ref: np.ndarray | None = None
        self.labels: np.ndarray | None = None

    def _resolve(self, keys: np.ndarray) -> np.ndarray:
        """Labels for (colour, neighbourhood set) keys not in the cache.

        Returns:
            ``(N,)`` int32 codes ``label | alt << 8``: ``label`` from the 4:2:0 mixing box, and
            ``alt`` from mixes whose chroma follows their luma fraction. A neutral grey is a
            luma-only mix of white with black *and* with a saturated dark colour; the two
            differ exactly when the choice needs a chroma witness nearby (see ``label``).
        """
        q = (keys >> 32).astype(np.int64)
        masks = keys & 0xFFFFFFFF
        cols = self.centres[q]
        nearest = self.lut[q].astype(np.int32)
        member = bits_to_rows(masks, self.k)
        # no flat pixel among the 16 taps (inside dense thin strokes): any pair may mix
        member[~member.any(1)] = True
        best = np.full(len(keys), np.inf, np.float32)
        best_alt = np.full(len(keys), np.inf, np.float32)
        lab = nearest.copy()
        alt = nearest.copy()
        cfg = self.cfg
        pal = self.palette
        yuv = to_yuv(pal)
        xyuv = to_yuv(cols)
        ar_all = np.arange(len(keys))
        for a in range(self.k):
            rows = np.flatnonzero(member[:, a])
            if rows.size == 0:
                continue
            d, t = mix_distance(cols[rows], pal[a], pal)
            seglen = np.sqrt(((yuv - yuv[a][None, :]) ** 2).sum(-1))
            penalty = (
                cfg.out_penalty * (~member[rows]).astype(np.float32)
                + cfg.mix_weight * np.minimum(t, 1.0 - t) * seglen[None, :]
            )
            score = d + penalty
            ar = ar_all[: len(rows)]
            j = score.argmin(1)
            s = score[ar, j]
            tj = t[ar, j]
            cand = np.where(tj < 0.5, a, j)
            better = s < best[rows]
            best[rows[better]] = s[better]
            lab[rows[better]] = cand[better]
            # chroma forced to the membership fraction: one mixing coefficient for Y, U and V
            forced = yuv[a][None, None, :] + t[:, :, None] * (yuv - yuv[a][None, :])[None]
            d_forced = np.sqrt(((xyuv[rows][:, None, :] - forced) ** 2).sum(-1))
            score_alt = d_forced + penalty
            ja = score_alt.argmin(1)
            sa = score_alt[ar, ja]
            cand_alt = np.where(t[ar, ja] < 0.5, a, ja)
            better_alt = sa < best_alt[rows]
            best_alt[rows[better_alt]] = sa[better_alt]
            alt[rows[better_alt]] = cand_alt[better_alt]
        limit = cfg.mix_tol + cfg.out_penalty
        lab = np.where(best <= limit, lab, nearest)
        alt = np.where(best_alt <= limit, alt, lab)
        return (lab | (alt << 8)).astype(np.int32)

    def _chroma_witness(
        self, frame: np.ndarray, idx: np.ndarray, lab: np.ndarray, alt: np.ndarray
    ) -> np.ndarray:
        """Whether a chroma-inconsistent label has a tinted pixel within 2 px.

        MPEG-4 subsamples chroma, so a thin coloured structure shows a grey band (its luma, the
        floor's chroma) *beside* a tinted band: the tint is the witness. Antialiased black text
        has the same grey band with no tint anywhere near, so it keeps the neutral reading.

        Args:
            frame: ``(H, W, 3)`` uint8 RGB.
            idx: Flat pixel indices whose two readings differ.
            lab: Mixing-box labels of those pixels.
            alt: Chroma-consistent labels of those pixels.

        Returns:
            ``(N,)`` bool, True where ``lab`` is kept.
        """
        h, w = frame.shape[:2]
        keep = np.zeros(len(idx), bool)
        pal_uv = to_yuv(self.palette)[:, 1:]
        ys, xs = np.divmod(idx, w)
        y0, y1 = max(int(ys.min()) - 2, 0), min(int(ys.max()) + 3, h)
        x0, x1 = max(int(xs.min()) - 2, 0), min(int(xs.max()) + 3, w)
        uv = to_yuv(frame[y0:y1, x0:x1])[..., 1:]
        k5 = np.ones((5, 5), np.uint8)
        pairs = (lab.astype(np.int32) << 8) | alt.astype(np.int32)
        for pair in np.unique(pairs):
            sel = np.flatnonzero(pairs == pair)
            a_uv, l_uv = pal_uv[pair & 0xFF], pal_uv[pair >> 8]
            direction = l_uv - a_uv
            norm2 = float((direction**2).sum())
            if norm2 < 144.0:  # the two readings share their chroma: nothing to witness
                keep[sel] = True
                continue
            proj = (((uv - a_uv) @ direction) / norm2).astype(np.float32)
            spread = cv2.dilate(proj, k5) - cv2.erode(proj, k5)
            keep[sel] = spread[ys[sel] - y0, xs[sel] - x0] >= self.cfg.chroma_evidence
        return keep

    def label(self, frame: np.ndarray) -> np.ndarray:
        """Label one frame.

        Args:
            frame: ``(H, W, 3)`` uint8 RGB.

        Returns:
            ``(H, W)`` uint8 palette indices.
        """
        h, w = frame.shape[:2]
        if self.ref is None or self.labels is None:
            recompute = np.ones((h, w), bool)
            labels = np.zeros((h, w), np.uint8)
        else:
            diff = cv2.absdiff(frame, self.ref).max(axis=2) >= self.cfg.change_tol
            if not diff.any():
                return self.labels.copy()
            recompute = cv2.dilate(diff.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            labels = self.labels.copy()
        q = quant6(frame)
        flat = local_range(frame) <= self.cfg.flat_tol
        fl = np.where(flat, self.lut[q], 255).astype(np.uint8)
        sel = recompute & flat
        labels[sel] = fl[sel]
        idx = np.flatnonzero(recompute & ~flat)
        if idx.size:
            masks = neighbour_sets(fl, idx)
            keys = (q.ravel()[idx].astype(np.int64) << 32) | masks
            ukeys, inv = np.unique(keys, return_inverse=True)
            out = np.empty(len(ukeys), np.int32)
            missing = []
            cache = self.cache
            for i, key in enumerate(ukeys.tolist()):
                v = cache.get(key)
                if v is None:
                    missing.append(i)
                else:
                    out[i] = v
            if missing:
                mi = np.asarray(missing, np.int64)
                res = self._resolve(ukeys[mi])
                out[mi] = res
                if len(cache) > 2_000_000:
                    cache.clear()
                cache.update(zip(ukeys[mi].tolist(), res.tolist()))
            codes = out[inv]
            px_lab = (codes & 0xFF).astype(np.uint8)
            px_alt = ((codes >> 8) & 0xFF).astype(np.uint8)
            conflict = np.flatnonzero(px_lab != px_alt)
            if conflict.size:
                keep = self._chroma_witness(
                    frame, idx[conflict], px_lab[conflict], px_alt[conflict]
                )
                px_lab[conflict[~keep]] = px_alt[conflict[~keep]]
            labels.ravel()[idx] = px_lab
        if self.ref is None:
            self.ref = frame.copy()
        else:
            self.ref[recompute] = frame[recompute]
        self.labels = labels
        return labels.copy()


def collapse_fades(
    labels: np.ndarray,
    palette: np.ndarray,
    cfg: ExtractConfig,
    drift: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Fold fade intermediates into their end colours, in place on ``labels``.

    A colour that lies on the RGB mixing line of two other palette colours and that holds a
    pixel for at most ``fade_max_run`` frames at a time (mean run length) is a dissolve step, not
    an element: its pixels take whichever end colour they are closer to. A mixed colour that
    persists (the answer of a colour-mixing task) has long runs and is kept.

    Short runs alone do not make a fade: a solid object that hops one cell per frame (the
    orange G-13 agent, which sits exactly on the yellow-red line) also renews its pixels every
    frame. A dissolve step is entered from and left to its own end colours or another
    intermediate, at the same pixel; so the colour folds only when at least
    ``fade_min_provenance`` of its pixel onsets and offsets (frames >= 1) border an end colour
    or another mixing-line colour. Measured on G-13/00000: the agent 0.19, its true antialias
    intermediates 0.87-1.00; O-47's sliding-tile blends 0.99-1.00.

    Long runs alone do not make an element either: a slow linear dissolve holds one palette
    colour on a pixel for many frames while the pixel's value keeps sliding along the mixing line
    (G-223/00001's answer ring fades from the ground to near-black over 38 frames, 6.5 luma per
    frame; its mid grey (55, 58, 55) ran 14.7 frames and became 26 grey and black fragment
    tracks). So a mixing-line colour also counts as a dissolve step when at least
    ``fade_drift_frac`` of the pixels that keep it from one frame to the next change luma by
    ``fade_drift_luma`` or more (``drift``); a solid colour, moving or not, keeps its pixels'
    values (codec noise, edges only).

    Args:
        labels: ``(T, H, W)`` labels, rewritten in place.
        palette: ``(K, 3)`` palette (background at 0).
        cfg: Configuration.
        drift: ``(K,)`` fraction of held pixels whose luma moved, per palette colour; None
            disables the drift test.

    Returns:
        The compacted palette and diagnostics.
    """
    k = len(palette)
    t_count = labels.shape[0]
    if k <= 2 or t_count < 3:
        return palette, {"folded_fades": 0}
    mapping = np.arange(k)
    folded: list[int] = []
    ends: dict[int, tuple[int, int]] = {}
    segments: dict[int, tuple[float, int, int, float]] = {}
    for c in range(1, k):
        best: tuple[float, int, int, float] | None = None
        for a in range(k):
            for b in range(a + 1, k):
                if c in (a, b):
                    continue
                d, t = rgb_segment_distance(palette[c], palette[a], palette[b])
                if d <= cfg.fade_mix_tol and 0.1 <= t <= 0.9 and (best is None or d < best[0]):
                    best = (d, a, b, t)
        if best is not None:
            segments[c] = best
    for c, best in segments.items():
        neighbours = np.zeros(256, bool)
        neighbours[[best[1], best[2], *[x for x in segments if x != c]]] = True
        prev = labels[0] == c
        n_px = int(prev.sum())
        starts = n_px
        transitions = bordered = 0
        for t in range(1, t_count):
            cur = labels[t] == c
            n_px += int(cur.sum())
            onset, offset = cur & ~prev, prev & ~cur
            starts += int(onset.sum())
            transitions += int(onset.sum()) + int(offset.sum())
            bordered += int((onset & neighbours[labels[t - 1]]).sum())
            bordered += int((offset & neighbours[labels[t]]).sum())
            prev = cur
        if n_px == 0:
            continue
        provenance = bordered / transitions if transitions else 1.0
        short = n_px / max(starts, 1) <= cfg.fade_max_run
        drifting = drift is not None and c < len(drift) and drift[c] >= cfg.fade_drift_frac
        if (short or drifting) and provenance >= cfg.fade_min_provenance:
            mapping[c] = best[1] if best[3] < 0.5 else best[2]
            ends[c] = (best[1], best[2]) if best[3] < 0.5 else (best[2], best[1])
            folded.append(c)
    if not folded:
        return palette, {"folded_fades": 0}
    # a dissolve step's ends are the colours that stay: re-aim each folded colour at the
    # nearest mixing line between two kept colours when one is within tolerance. Without this,
    # the drift test folds every grey of a long fade and each names another grey as its nearer
    # end; the chains then revisit and leave greys unfolded (O-45/00004: 1 grey -> 3)
    anchors = [i for i in range(k) if i not in folded]
    for c in folded:
        best_anchor: tuple[float, int, int, float] | None = None
        for ai, a in enumerate(anchors):
            for b in anchors[ai + 1 :]:
                d, t = rgb_segment_distance(palette[c], palette[a], palette[b])
                if d <= cfg.fade_mix_tol and (best_anchor is None or d < best_anchor[0]):
                    best_anchor = (d, a, b, t)
        if best_anchor is not None:
            _d, a, b, t = best_anchor
            mapping[c] = a if t < 0.5 else b
            ends[c] = (a, b) if t < 0.5 else (b, a)
    # follow fold chains; two intermediates can name each other as their nearer end, so a
    # chain that revisits a colour falls back to the far end, or the colour stays unfolded
    resolved = mapping.copy()
    for c in folded:
        target, seen = int(mapping[c]), {c}
        while target in folded and target not in seen:
            seen.add(target)
            target = int(mapping[target])
        if target in folded:
            far = ends[c][1]
            target = far if far not in folded else c
        resolved[c] = target
    mapping = resolved
    folded = [c for c in folded if mapping[c] != c]
    if not folded:
        return palette, {"folded_fades": 0}
    keep = [i for i in range(k) if i not in folded]
    new_id = {old: i for i, old in enumerate(keep)}
    lut = np.array([new_id[int(mapping[i])] for i in range(k)], np.uint8)
    for t in range(t_count):
        labels[t] = lut[labels[t]]
    return palette[keep], {"folded_fades": len(folded)}


# --------------------------------------------------------------------------------------------
# geometry


def thin_mask(mask: np.ndarray, max_iter: int = 64) -> np.ndarray:
    """Zhang-Suen thinning of a boolean mask."""
    img = np.pad(mask.astype(np.uint8), 1)
    for _ in range(max_iter):
        changed = False
        for step in (0, 1):
            p2, p3, p4 = img[:-2, 1:-1], img[:-2, 2:], img[1:-1, 2:]
            p5, p6, p7 = img[2:, 2:], img[2:, 1:-1], img[2:, :-2]
            p8, p9 = img[1:-1, :-2], img[:-2, :-2]
            c = img[1:-1, 1:-1]
            nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            seq = [p2, p3, p4, p5, p6, p7, p8, p9, p2]
            trans = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                m1, m2 = (p2 * p4 * p6) == 0, (p4 * p6 * p8) == 0
            else:
                m1, m2 = (p2 * p4 * p8) == 0, (p2 * p6 * p8) == 0
            rem = (c == 1) & (nb >= 2) & (nb <= 6) & (trans == 1) & m1 & m2
            if rem.any():
                c[rem] = 0
                changed = True
        if not changed:
            break
    return img[1:-1, 1:-1].astype(bool)


def mask_thickness(mask: np.ndarray) -> float:
    """Stroke thickness: twice the median distance-transform value on the ridge, minus one."""
    m = np.pad(mask.astype(np.uint8), 1)
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    ridge = (dt > 0) & (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8)) - 1e-6)
    if not ridge.any():
        return 0.0
    return float(max(1.0, 2.0 * np.median(dt[ridge]) - 1.0))


def hough_segments(mask: np.ndarray, thickness: float, cap: int) -> tuple[list[list[int]], float]:
    """Merged Hough segments of a mask's skeleton and the skeleton coverage they reach.

    Args:
        mask: Boolean crop.
        thickness: Stroke thickness.
        cap: Maximum segments returned (longest first).

    Returns:
        Segments ``[x1, y1, x2, y2]`` in crop coordinates and covered skeleton fraction.
    """
    skel = thin_mask(mask)
    n_skel = int(skel.sum())
    if n_skel < 2:
        return [], 0.0
    min_len = int(max(5, round(1.5 * thickness)))
    gap = int(max(2, round(thickness)))
    lines = cv2.HoughLinesP(
        skel.astype(np.uint8) * 255, 1, np.pi / 180, threshold=max(4, min_len // 2),
        minLineLength=min_len, maxLineGap=gap,
    )  # fmt: skip
    if lines is None:
        return [], 0.0
    segs = [list(map(float, ln)) for ln in np.asarray(lines).reshape(-1, 4)]
    segs.sort(key=lambda s: -math.hypot(s[2] - s[0], s[3] - s[1]))
    merged: list[list[float]] = []
    tol = max(2.0, thickness / 2.0 + 1.0)
    for s in segs:
        p1, p2 = np.array(s[:2]), np.array(s[2:])
        done = False
        for m in merged:
            q1, q2 = np.array(m[:2]), np.array(m[2:])
            u = q2 - q1
            lu = float(np.linalg.norm(u))
            if lu < 1e-6:
                continue
            u /= lu
            v = p2 - p1
            lv = float(np.linalg.norm(v))
            if lv < 1e-6 or abs(float(np.dot(u, v / lv))) < math.cos(math.radians(5.0)):
                continue
            nrm = np.array([-u[1], u[0]])
            if abs(float(np.dot(p1 - q1, nrm))) > tol or abs(float(np.dot(p2 - q1, nrm))) > tol:
                continue
            t1, t2 = float(np.dot(p1 - q1, u)), float(np.dot(p2 - q1, u))
            lo, hi = min(t1, t2), max(t1, t2)
            if hi < -gap or lo > lu + gap:
                continue
            lo, hi = min(lo, 0.0), max(hi, lu)
            m[:2] = list(q1 + lo * u)
            m[2:] = list(q1 + hi * u)
            done = True
            break
        if not done:
            merged.append(list(s))
    merged = merged[:cap]
    canvas = np.zeros(skel.shape, np.uint8)
    for m in merged:
        pt1 = (int(round(m[0])), int(round(m[1])))
        pt2 = (int(round(m[2])), int(round(m[3])))
        cv2.line(canvas, pt1, pt2, 1, max(3, int(round(thickness)) + 2))
    coverage = float((canvas.astype(bool) & skel).sum()) / n_skel
    return [[int(round(c)) for c in m] for m in merged], coverage


def arrow_head(mask: np.ndarray) -> bool:
    """True when an elongated mask has a widening head that tapers to a tip at one end."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 20:
        return False
    pts = np.stack([xs, ys], 1).astype(np.float64)
    pts -= pts.mean(0)
    evals, evecs = np.linalg.eigh(np.cov(pts.T))
    u = evecs[:, 1]
    s = pts @ u
    w = pts @ np.array([-u[1], u[0]])
    length = s.max() - s.min()
    if length < 14 or evals[1] < 4.0 * max(evals[0], 1e-6):
        return False
    nb = int(max(8, round(length)))
    bins = np.clip(((s - s.min()) / max(length, 1e-6) * (nb - 1)).round().astype(int), 0, nb - 1)
    lo = np.full(nb, np.inf)
    hi = np.full(nb, -np.inf)
    np.minimum.at(lo, bins, w)
    np.maximum.at(hi, bins, w)
    spread = np.where(np.isfinite(lo), hi - lo + 1.0, 0.0)
    shaft = float(np.median(spread[nb // 4 : 3 * nb // 4]))
    for prof in (spread, spread[::-1]):
        head_zone = prof[: int(0.4 * nb)]
        tail_zone = prof[int(0.6 * nb) :]
        peak = float(head_zone.max()) if head_zone.size else 0.0
        if peak < max(2.0 * shaft, shaft + 4.0):
            continue
        if tail_zone.size and float(tail_zone.max()) >= 0.7 * peak:
            continue
        wide = np.flatnonzero(head_zone >= 0.6 * peak)
        tip = float(prof[: max(1, int(0.04 * nb))].mean())
        if wide.size and wide[0] > 0 and tip <= 0.6 * peak:
            return True
    return False


def contours_of(mask: np.ndarray, eps: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Simplified outer contours and holes of a boolean crop."""
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    outers: list[np.ndarray] = []
    holes: list[np.ndarray] = []
    if hier is None:
        return outers, holes
    for c, h in zip(cs, hier[0]):
        ap = cv2.approxPolyDP(c, eps, True) if len(c) > 4 else c
        (holes if h[3] >= 0 else outers).append(ap.reshape(-1, 2))
    return outers, holes


def rasterise(
    shape: tuple[int, int],
    outers: Sequence[np.ndarray],
    holes: Sequence[np.ndarray],
    offset: tuple[int, int] = (0, 0),
) -> np.ndarray:
    """Rasterise outer polygons minus holes (hole borders stay filled) into a bool crop.

    Args:
        shape: ``(h, w)`` of the crop.
        outers: Outer polygons in absolute pixel indices.
        holes: Hole polygons in absolute pixel indices.
        offset: ``(x0, y0)`` of the crop.

    Returns:
        Boolean crop.
    """
    m = np.zeros(shape, np.uint8)
    ox, oy = offset
    shift = np.array([ox, oy])
    op = [(np.asarray(p) - shift).astype(np.int32).reshape(-1, 1, 2) for p in outers if len(p)]
    hp = [(np.asarray(p) - shift).astype(np.int32).reshape(-1, 1, 2) for p in holes if len(p)]
    if op:
        cv2.fillPoly(m, op, 1)
        cv2.polylines(m, op, True, 1)
    if hp:
        cv2.fillPoly(m, hp, 0)
        cv2.polylines(m, hp, True, 1)
    return m.astype(bool)


def orientation_deg(mask: np.ndarray) -> float | None:
    """Principal-axis orientation (degrees, counter-clockwise on screen) or None if isotropic."""
    mo = cv2.moments(mask.astype(np.uint8), binaryImage=True)
    if mo["m00"] <= 0:
        return None
    mu20, mu02, mu11 = mo["mu20"], mo["mu02"], mo["mu11"]
    common = math.sqrt(4 * mu11**2 + (mu20 - mu02) ** 2)
    lam1, lam2 = (mu20 + mu02 + common) / 2, (mu20 + mu02 - common) / 2
    if lam1 <= 0 or lam2 / lam1 > 0.85:
        return None
    return -math.degrees(0.5 * math.atan2(2 * mu11, mu20 - mu02))


def describe_shape(
    mask: np.ndarray,
    x0: int,
    y0: int,
    frame_hw: tuple[int, int],
    cfg: ExtractConfig,
    parts: int = 1,
) -> dict[str, Any]:
    """Shape class, simplified polygons, holes, thickness and (line-like) segments.

    Args:
        mask: Boolean crop of one layer.
        x0: Crop left in the frame.
        y0: Crop top in the frame.
        frame_hw: ``(H, W)`` of the frame.
        cfg: Configuration.
        parts: Number of separate pieces grouped into this layer (dashes, glyphs).

    Returns:
        Dict with ``shape_class``, ``polygons``, ``holes``, ``bbox``, ``area``,
        ``thickness_px`` and, for line-like classes, ``segments``.
    """
    fh, fw = frame_hw
    area = int(mask.sum())
    ys, xs = np.nonzero(mask)
    bbox = [int(xs.min()) + x0, int(ys.min()) + y0, int(xs.max()) + x0, int(ys.max()) + y0]
    outers, holes = contours_of(mask, cfg.poly_eps)
    shift = np.array([x0, y0])
    out: dict[str, Any] = {
        "polygons": [(p + shift).tolist() for p in outers],
        "holes": [(p + shift).tolist() for p in holes],
        "bbox": bbox,
        "area": area,
    }
    thickness = mask_thickness(mask)
    out["thickness_px"] = round(thickness, 2)
    bw, bh = bbox[2] - bbox[0] + 1, bbox[3] - bbox[1] + 1
    cls = _classify(mask, area, outers, holes, thickness, bw, bh, fh, fw)
    if parts >= 3:
        cls = _dashed_class(mask, cls, fh, fw, cfg)
    if cls in LINE_LIKE or cls == "_thin":
        segs, coverage = hough_segments(mask, thickness, cfg.max_segments)
        if cls == "_thin":
            cls = _thin_class(mask, segs, coverage, holes, area)
        out["segments"] = [[s[0] + x0, s[1] + y0, s[2] + x0, s[3] + y0] for s in segs]
    out["shape_class"] = cls
    return out


def _classify(
    mask: np.ndarray,
    area: int,
    outers: list[np.ndarray],
    holes: list[np.ndarray],
    thickness: float,
    bw: int,
    bh: int,
    fh: int,
    fw: int,
) -> str:
    """Primitive shape class, or ``_thin`` for thin structures resolved by segments."""
    frame_px = fh * fw
    if area <= max(12, int(3e-5 * frame_px)) and max(bw, bh) <= 8:
        return "dot"
    pts = np.concatenate(outers) if outers else np.stack(np.nonzero(mask)[::-1], 1)
    hull = cv2.convexHull(pts.astype(np.int32))
    hull_area = max(float(cv2.contourArea(hull)), 1.0)
    (_, _), (rw, rh), _ = cv2.minAreaRect(pts.astype(np.float32))
    rw, rh = max(rw, 1.0), max(rh, 1.0)
    aspect = max(rw, rh) / min(rw, rh)
    main = max(outers, key=lambda p: cv2.contourArea(p.reshape(-1, 1, 2))) if outers else pts
    main_area = float(cv2.contourArea(main.reshape(-1, 1, 2)))
    perim = max(float(cv2.arcLength(main.reshape(-1, 1, 2), True)), 1.0)
    # the contour runs through boundary-pixel centres: offset it outward by half a pixel
    filled = main_area + 0.5 * perim + 0.25 * math.pi
    circ = 4.0 * math.pi * filled / (perim + math.pi) ** 2
    solidity = min(1.0, area / (hull_area + 0.5 * perim))
    rect_fill = min(1.0, area / ((rw + 1) * (rh + 1)))
    big_holes = [h for h in holes if cv2.contourArea(h.reshape(-1, 1, 2)) >= max(6, 0.03 * filled)]
    extent = max(rw, rh) + 1
    text_max = max(10.0, 0.05 * max(fh, fw))
    ring_holes = [h for h in big_holes if cv2.contourArea(h.reshape(-1, 1, 2)) >= 0.15 * filled]
    if len(outers) == 1 and len(ring_holes) == 1 and circ >= 0.8:
        hole = ring_holes[0].reshape(-1, 1, 2)
        ha = float(cv2.contourArea(hole))
        hp = max(float(cv2.arcLength(hole, True)), 1.0)
        if 4.0 * math.pi * ha / hp**2 >= 0.7:
            return "ring"
    if len(big_holes) >= 4 and thickness <= 0.15 * extent:
        return "grid"
    thin = thickness <= max(3.0, 0.15 * extent)
    if not ring_holes and circ >= 0.82 and aspect <= 1.25 and len(outers) == 1:
        return "disc"
    if aspect >= 4.0 and rect_fill >= 0.6 and len(outers) == 1:
        return "arrow" if arrow_head(mask) else "line"
    if len(outers) >= 2 and max(bw, bh) <= 6 * text_max and min(bw, bh) <= text_max:
        sizes = [cv2.boundingRect(p.reshape(-1, 1, 2)) for p in outers]
        if all(max(s[2], s[3]) <= text_max for s in sizes):
            return "text"
    if thin and (solidity < 0.5 or big_holes):
        return "_thin"
    if len(outers) == 1 and not ring_holes:
        approx = cv2.approxPolyDP(main.reshape(-1, 1, 2), max(1.5, 0.03 * perim), True)
        nv = len(approx)
        if rect_fill >= 0.9:
            return "square" if aspect <= 1.15 else "rect"
        if nv == 3 and solidity >= 0.85:
            return "triangle"
        if area >= 0.03 * frame_px and solidity < 0.85:
            return "region"
        if max(bw, bh) <= text_max and (solidity < 0.75 or nv > 10):
            return "text"
        if aspect >= 2.0 and solidity < 0.8 and arrow_head(mask):
            return "arrow"
        if solidity >= 0.85:
            return "polygon"
    if max(bw, bh) <= text_max and area >= 4:
        return "text"
    if area >= 0.03 * frame_px:
        return "region"
    if thin:
        return "_thin"
    return "polygon" if solidity >= 0.85 else "region"


def _dashed_class(mask: np.ndarray, cls: str, fh: int, fw: int, cfg: ExtractConfig) -> str:
    """Class of a group of pieces: the closed outline for equal dashes, else text."""
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    areas = stats[1:, cv2.CC_STAT_AREA].astype(np.float64)
    if areas.size < 3:
        return cls
    text_max = max(10.0, 0.05 * max(fh, fw))
    sizes = np.maximum(stats[1:, cv2.CC_STAT_WIDTH], stats[1:, cv2.CC_STAT_HEIGHT])
    cv = float(areas.std() / max(areas.mean(), 1e-6))
    if cv <= 0.6 and float(np.median(sizes)) <= text_max:
        _, gap = grouping_params(fh, fw)
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * gap + 1, 2 * gap + 1))
        closed = cv2.morphologyEx(np.pad(mask.astype(np.uint8), gap), cv2.MORPH_CLOSE, ker)
        closed = closed[gap:-gap, gap:-gap].astype(bool)
        c_out, c_holes = contours_of(closed, cfg.poly_eps)
        ys, xs = np.nonzero(closed)
        c_cls = _classify(
            closed, int(closed.sum()), c_out, c_holes, mask_thickness(closed),
            int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1), fh, fw,
        )  # fmt: skip
        if c_cls == "_thin":
            segs, coverage = hough_segments(closed, mask_thickness(closed), cfg.max_segments)
            c_cls = _thin_class(closed, segs, coverage, c_holes, int(closed.sum()))
        return c_cls
    return "text" if float(np.median(sizes)) <= text_max else cls


def _thin_class(
    mask: np.ndarray, segs: list[list[int]], coverage: float, holes: list[np.ndarray], area: int
) -> str:
    """Resolve a thin structure into line, polyline, arrow, grid or curve."""
    if not segs:
        return "curve"
    lens = np.array([math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs])
    angs = np.array([math.degrees(math.atan2(s[3] - s[1], s[2] - s[0])) % 180 for s in segs])
    total = float(lens.sum())
    if len(segs) >= 6:
        hist = np.zeros(18)
        np.add.at(hist, (angs // 10).astype(int) % 18, lens)
        top = np.argsort(-hist)[:2]
        sep = abs(int(top[0]) - int(top[1])) % 18
        if (
            hist[top].sum() >= 0.8 * total
            and sep in (8, 9, 10)
            and (len(holes) >= 2 or len(segs) >= 10)
        ):
            return "grid"
    if coverage < 0.6:
        return "curve"
    if arrow_head(mask):
        return "arrow"
    if len(segs) >= 3 and lens[2] >= 0.15 * lens[0]:
        main = segs[0]
        tip_pts = [np.array(main[:2]), np.array(main[2:])]
        for tip in tip_pts:
            near = 0
            for s, ln in zip(segs[1:], lens[1:]):
                if ln > 0.6 * lens[0]:
                    continue
                ends = [np.array(s[:2]), np.array(s[2:])]
                if min(np.linalg.norm(e - tip) for e in ends) <= max(4.0, 0.08 * lens[0]):
                    near += 1
            if near >= 2:
                return "arrow"
    if len(segs) == 1 or lens[1] < 0.1 * lens[0]:
        return "line"
    return "polyline"


# --------------------------------------------------------------------------------------------
# decomposition


@dataclass
class Component:
    """One connected single-colour region of one frame."""

    frame: int
    label: int
    x0: int
    y0: int
    mask: np.ndarray
    area: int
    cx: float
    cy: float

    def pixel_index(self, width: int) -> np.ndarray:
        """Flat frame indices of the component's pixels."""
        ys, xs = np.nonzero(self.mask)
        return (ys + self.y0).astype(np.int64) * width + (xs + self.x0)


@dataclass
class Track:
    """A linked sequence of components."""

    tid: int
    comps: dict[int, Component] = field(default_factory=dict)
    last: int = -1
    ended: str | None = None
    merged_into: int | None = None
    born_by: str = "start"


def static_map(labels: np.ndarray, bg: int, k: int, cfg: ExtractConfig) -> np.ndarray:
    """Per-pixel static label (background where the pixel is dynamic).

    Args:
        labels: ``(T, H, W)`` palette indices.
        bg: Background index.
        k: Palette size.
        cfg: Configuration.

    Returns:
        ``(H, W)`` uint8 static label map.
    """
    t_count, h, w = labels.shape
    flat = labels.reshape(t_count, -1)
    first = flat[0]
    const = np.ones(h * w, bool)
    for t in range(1, t_count):
        const &= flat[t] == first
    s = np.where(const, first, bg).astype(np.uint8)
    idx = np.flatnonzero(~const)
    if idx.size == 0:
        return s.reshape(h, w)
    counts = np.zeros((idx.size, k), np.uint16)
    ar = np.arange(idx.size)
    for t in range(t_count):
        counts[ar, flat[t, idx]] += 1
    n_bg = counts[:, bg].astype(np.int64)
    fg = counts.copy()
    fg[:, bg] = 0
    mode = fg.argmax(1)
    n_mode = fg[ar, mode].astype(np.int64)
    tol = max(1, int(round(cfg.static_noise_frac * t_count)))
    cand = (n_bg <= tol) & (n_mode > 0) & (2 * n_mode >= t_count - n_bg)
    s[idx[cand]] = mode[cand]
    tolerated = idx[cand & (n_bg > 0)]
    if tolerated.size:
        demote = np.zeros(h * w, bool)
        k3 = np.ones((3, 3), np.uint8)
        for t in range(t_count):
            sub = tolerated[flat[t, tolerated] == bg]
            if sub.size < cfg.coherent_px:
                continue
            m = np.zeros(h * w, np.uint8)
            m[sub] = 1
            m = m.reshape(h, w)
            opened = cv2.morphologyEx(m, cv2.MORPH_OPEN, k3)
            if int(opened.sum()) < cfg.coherent_px:
                continue
            n, lab, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
            keep = np.flatnonzero(stats[:, cv2.CC_STAT_AREA] >= cfg.coherent_px)
            keep = keep[keep > 0]
            if keep.size:
                blob = np.isin(lab, keep).astype(np.uint8)
                demote |= ((cv2.dilate(blob, k3) > 0) & (m > 0)).ravel()
        s[demote] = bg
    s = s.reshape(h, w)
    demote_recoloured(labels, s, bg, cfg)
    return s


def demote_recoloured(labels: np.ndarray, s: np.ndarray, bg: int, cfg: ExtractConfig) -> int:
    """Return in-place recolours from the static map to the dynamic set (modifies ``s``).

    ``static_map`` tolerates occlusion (a pixel keeps its majority colour while a mover covers
    it), which also swallows a shape that changes colour where it stands: its majority colour
    becomes a static layer and the other colour a separate track, and the ``recolour`` event is
    lost. A static region is a recolour when, over a run of frames, a single other colour
    covers it with IoU >= ``recolour_iou`` inside a small margin (same footprint), and that
    colour is absent from a surrounding ring in the frames just before and after the run (it
    did not slide in or out, as an occluding mover would).

    Args:
        labels: ``(T, H, W)`` palette indices.
        s: ``(H, W)`` static label map, updated in place.
        bg: Background index.
        cfg: Configuration.

    Returns:
        Number of demoted regions.
    """
    t_count, h, w = labels.shape
    fg = s != bg
    if t_count < 2 or not fg.any():
        return 0
    occ = np.zeros((h, w), bool)
    for t in range(t_count):
        lt = labels[t]
        occ |= fg & (lt != s) & (lt != bg)
    if int(occ.sum()) < cfg.coherent_px:
        return 0
    demoted = 0
    k3 = np.ones((3, 3), np.uint8)
    for lab_id in np.unique(s[occ]):
        n, reg, stats, _ = cv2.connectedComponentsWithStats(
            (s == lab_id).astype(np.uint8), connectivity=8
        )
        occ_count = np.bincount(reg[occ], minlength=n)
        for r in range(1, n):
            area = int(stats[r, cv2.CC_STAT_AREA])
            if area < cfg.min_track_px or occ_count[r] < cfg.recolour_iou * area:
                continue
            x, y, bw, bh = (int(v) for v in stats[r, :4])
            pad = max(2, int(0.5 * max(bw, bh)))
            x0, y0 = max(x - pad, 0), max(y - pad, 0)
            x1, y1 = min(x + bw + pad, w), min(y + bh + pad, h)
            region = reg[y0:y1, x0:x1] == r
            near = cv2.dilate(region.astype(np.uint8), k3, iterations=2) > 0
            ring = ~near
            crop = labels[:, y0:y1, x0:x1]
            covered = np.full(t_count, -1, np.int32)
            for t in range(t_count):
                vals = crop[t][region]
                counts = np.bincount(vals, minlength=int(lab_id) + 1)
                counts[bg] = 0
                counts[lab_id] = 0
                c = int(counts.argmax())
                if counts[c] < cfg.recolour_iou * area:
                    continue
                cm = (crop[t] == c).astype(np.uint8)
                nc, cl, cst, _ = cv2.connectedComponentsWithStats(cm, connectivity=8)
                hit = np.bincount(cl[region], minlength=nc)
                hit[0] = 0
                q = int(hit.argmax())
                comp = cl == q
                outside = int((comp & ~near).sum())
                inter = int(hit[q])
                union = area + int(cst[q, cv2.CC_STAT_AREA]) - inter
                if outside == 0 and inter / max(union, 1) >= cfg.recolour_iou:
                    covered[t] = c
            if (covered < 0).all():
                continue
            t = 0
            while t < t_count:
                if covered[t] < 0:
                    t += 1
                    continue
                c, t0 = int(covered[t]), t
                while t < t_count and covered[t] == c:
                    t += 1
                t1 = t - 1
                slid = False
                for tb in (t0 - 1, t1 + 1):
                    if 0 <= tb < t_count and int((crop[tb][ring] == c).sum()) >= 0.2 * area:
                        slid = True
                if not slid:
                    s[y0:y1, x0:x1][region] = bg
                    demoted += 1
                    break
    return demoted


def frame_components(
    lab: np.ndarray,
    s: np.ndarray,
    bg: int,
    band: np.ndarray,
    frame: int,
    cfg: ExtractConfig,
) -> list[Component]:
    """Dynamic components of one frame, split by colour, with flicker removed.

    Args:
        lab: ``(H, W)`` labels of the frame.
        s: Static label map.
        bg: Background index.
        band: Boundary band of the static map (where flicker lives).
        frame: Frame index.
        cfg: Configuration.

    Returns:
        Components.
    """
    h, w = lab.shape
    idx = np.flatnonzero((lab != s) & (lab != bg))
    if idx.size == 0:
        return []
    labs = lab.ravel()[idx]
    comps: list[Component] = []
    k3 = np.ones((3, 3), np.uint8)
    small_px, small_gap = grouping_params(h, w)
    for k in np.unique(labs):
        sub = idx[labs == k]
        ys, xs = np.divmod(sub, w)
        y0, x0 = int(ys.min()), int(xs.min())
        crop = np.zeros((int(ys.max()) - y0 + 1, int(xs.max()) - x0 + 1), np.uint8)
        crop[ys - y0, xs - x0] = 1
        for bx, by, m, parts in group_mask(crop, cfg.group_gap, small_px, small_gap):
            area = int(m.sum())
            if area < cfg.min_track_px:
                continue
            gx, gy = x0 + bx, y0 + by
            if area <= cfg.flicker_max_px:
                in_band = band[gy : gy + m.shape[0], gx : gx + m.shape[1]][m].mean()
                if in_band >= 0.8 and not cv2.erode(m.astype(np.uint8), k3).any():
                    continue
            ys_m, xs_m = np.nonzero(m)
            cx = float(xs_m.mean()) + gx + 0.5
            cy = float(ys_m.mean()) + gy + 0.5
            comps.append(Component(frame, int(k), gx, gy, m, area, cx, cy))
    return comps


def link_tracks(
    comps_by_frame: list[list[Component]], width: int, height: int, cfg: ExtractConfig
) -> tuple[list[Track], list[dict[str, Any]]]:
    """Link per-frame components into tracks.

    Matching order per frame: same-colour overlap (largest first; extra successors are splits,
    extra predecessors are merges), different-colour overlap with IoU >= 0.5 (recolour),
    revival of a track merged into a split parent, nearest centroid within a gate (same colour,
    up to ``link_gap`` frames back), then new tracks (appear).

    Args:
        comps_by_frame: Components per frame.
        width: Frame width.
        height: Frame height.
        cfg: Configuration.

    Returns:
        Tracks (internal ids) and events (internal ids).
    """
    tracks: list[Track] = []
    events: list[dict[str, Any]] = []
    prev_map = np.zeros(width * height, np.int32)
    prev: list[Component] = []
    prev_tid: list[int] = []
    prev_idx: list[np.ndarray] = []
    diag = math.hypot(width, height)

    def same_colour_arrival(c: Component, t: int, continued: set[int]) -> bool:
        # A component that covers another colour's object is that object recoloured only when
        # no track of its own colour, last seen on the previous frame and not continued here,
        # could have arrived within the centroid gate: G-45/00004's green agent jumped 70 px
        # onto the yellow key it collects, and the recolour link carried the key's track on as
        # the agent (a green puck sat on the key for 25 frames, 120 deg off the abstract).
        for tr in tracks:
            if tr.ended is not None or tr.tid in continued or tr.last != t - 1:
                continue
            lc = tr.comps[tr.last]
            if lc.label != c.label or not 0.5 <= c.area / max(lc.area, 1) <= 2.0:
                continue
            gate = max(3.0 * math.sqrt(max(lc.area, 1)), 0.08 * diag)
            if math.hypot(c.cx - lc.cx, c.cy - lc.cy) <= gate:
                return True
        return False

    for t, comps in enumerate(comps_by_frame):
        cur_idx = [c.pixel_index(width) for c in comps]
        assign: list[int | None] = [None] * len(comps)
        edges: list[tuple[int, int, int]] = []
        other: list[tuple[int, int, int]] = []
        for ci, (c, pix) in enumerate(zip(comps, cur_idx)):
            if not prev:
                break
            hits = prev_map[pix]
            hits = hits[hits > 0]
            if hits.size == 0:
                continue
            for pj, ov in zip(*np.unique(hits - 1, return_counts=True)):
                (edges if prev[pj].label == c.label else other).append((int(ov), ci, int(pj)))
        edges.sort(reverse=True)
        continued: set[int] = set()
        succ_of: dict[int, list[int]] = {}
        pred_of: dict[int, list[int]] = {}
        for ov, ci, pj in edges:
            succ_of.setdefault(pj, []).append(ci)
            pred_of.setdefault(ci, []).append(pj)
            tid = prev_tid[pj]
            if assign[ci] is None and tid not in continued:
                assign[ci] = tid
                continued.add(tid)
        # merges: a predecessor whose track did not continue but overlaps an assigned component
        for pj, cis in succ_of.items():
            tid = prev_tid[pj]
            if tid in continued:
                continue
            survivor = next((assign[ci] for ci in cis if assign[ci] is not None), None)
            if survivor is not None:
                tr = tracks[tid]
                tr.ended, tr.merged_into = "merge", survivor
                continued.add(tid)
                events.append({"f": t, "kind": "merge", "tracks": [survivor, tid]})
        # recolour
        other.sort(reverse=True)
        for ov, ci, pj in other:
            tid = prev_tid[pj]
            if assign[ci] is not None or tid in continued or pj in succ_of:
                continue
            union = comps[ci].area + prev[pj].area - ov
            if ov / max(union, 1) >= 0.5 and not same_colour_arrival(comps[ci], t, continued):
                assign[ci] = tid
                continued.add(tid)
                events.append({"f": t, "kind": "recolour", "tracks": [tid]})
        # splits (with revival of tracks merged into the parent)
        for ci, pjs in pred_of.items():
            if assign[ci] is not None:
                continue
            parent = prev_tid[pjs[0]]
            c = comps[ci]
            best, best_cost = None, math.inf
            for tr in tracks:
                if (
                    tr.merged_into != parent
                    or tr.ended != "merge"
                    or t - tr.last > cfg.merge_memory
                ):
                    continue
                lc = tr.comps[tr.last]
                if lc.label != c.label or not 0.6 <= c.area / max(lc.area, 1) <= 1.6:
                    continue
                cost = math.hypot(c.cx - lc.cx, c.cy - lc.cy)
                if cost <= 3.0 * math.sqrt(lc.area) + 8 and cost < best_cost:
                    best, best_cost = tr, cost
            if best is not None:
                best.ended, best.merged_into = None, None
                assign[ci] = best.tid
                continued.add(best.tid)
                events.append({"f": t, "kind": "split", "tracks": [parent, best.tid]})
            else:
                tr = Track(len(tracks), born_by="split")
                tracks.append(tr)
                assign[ci] = tr.tid
                continued.add(tr.tid)
                events.append({"f": t, "kind": "split", "tracks": [parent, tr.tid]})
        # nearest centroid against recently seen, unfinished tracks of the same colour
        pending = [ci for ci in range(len(comps)) if assign[ci] is None]
        if pending:
            cands = [
                tr for tr in tracks
                if tr.ended is None and tr.tid not in continued and 0 < t - tr.last <= cfg.link_gap
            ]  # fmt: skip
            pairs = []
            for ci in pending:
                c = comps[ci]
                for tr in cands:
                    lc = tr.comps[tr.last]
                    if lc.label != c.label or not 0.5 <= c.area / max(lc.area, 1) <= 2.0:
                        continue
                    dist = math.hypot(c.cx - lc.cx, c.cy - lc.cy)
                    gate = max(3.0 * math.sqrt(max(lc.area, 1)), 0.08 * diag)
                    if dist <= gate:
                        pairs.append((dist, ci, tr.tid))
            pairs.sort()
            for _dist, ci, tid in pairs:
                if assign[ci] is None and tid not in continued:
                    assign[ci] = tid
                    continued.add(tid)
        for ci in range(len(comps)):
            if assign[ci] is None:
                tr = Track(len(tracks), born_by="start" if t == 0 else "appear")
                tracks.append(tr)
                assign[ci] = tr.tid
                if t > 0:
                    events.append({"f": t, "kind": "appear", "tracks": [tr.tid]})
        for ci, c in enumerate(comps):
            tr = tracks[assign[ci]]  # type: ignore[index]
            tr.comps[t] = c
            tr.last = t
        for pix in prev_idx:
            prev_map[pix] = 0
        for ci, pix in enumerate(cur_idx):
            prev_map[pix] = ci + 1
        prev, prev_idx = comps, cur_idx
        prev_tid = [int(a) for a in assign]  # type: ignore[arg-type]
    n_frames = len(comps_by_frame)
    for tr in tracks:
        if tr.ended is None and tr.last < n_frames - 1:
            tr.ended = "vanish"
            events.append({"f": tr.last + 1, "kind": "vanish", "tracks": [tr.tid]})
    return tracks, events


def _canvas(c: Component, side: int, scale: float) -> np.ndarray:
    """Component mask centred on its centroid in a ``side x side`` float canvas."""
    mat = np.float32(
        [
            [scale, 0, side / 2.0 - scale * (c.cx - 0.5 - c.x0)],
            [0, scale, side / 2.0 - scale * (c.cy - 0.5 - c.y0)],
        ]
    )
    return cv2.warpAffine(c.mask.astype(np.float32), mat, (side, side), flags=cv2.INTER_LINEAR)


def _soft_iou(a: np.ndarray, b: np.ndarray) -> float:
    """IoU of two soft masks."""
    return float(np.minimum(a, b).sum() / max(np.maximum(a, b).sum(), 1e-6))


def track_rotation(track: Track, frames: list[int]) -> tuple[list[float], float, bool]:
    """Registered rotation per frame, the worst registered IoU, and isotropy.

    Args:
        track: Track.
        frames: Its present frames, sorted.

    Returns:
        Angles (degrees, counter-clockwise on screen, 0 at the first frame), minimum IoU of
        each frame against the rotated first frame, and whether the shape is rotation-invariant.
    """
    radius = 0.0
    for f in frames:
        c = track.comps[f]
        h, w = c.mask.shape
        r = max(
            math.hypot(c.cx - 0.5 - c.x0, c.cy - 0.5 - c.y0),
            math.hypot(c.x0 + w - (c.cx - 0.5), c.y0 + h - (c.cy - 0.5)),
            math.hypot(c.cx - 0.5 - c.x0, c.y0 + h - (c.cy - 0.5)),
            math.hypot(c.x0 + w - (c.cx - 0.5), c.cy - 0.5 - c.y0),
        )
        radius = max(radius, r)
    side_full = int(math.ceil(2 * radius + 4))
    scale = min(1.0, 72.0 / max(side_full, 1))
    side = max(8, int(math.ceil(side_full * scale)))
    centre = (side / 2.0, side / 2.0)
    ref = _canvas(track.comps[frames[0]], side, scale)

    def rot(img: np.ndarray, ang: float) -> np.ndarray:
        mat = cv2.getRotationMatrix2D(centre, ang, 1.0)
        return cv2.warpAffine(img, mat, (side, side), flags=cv2.INTER_LINEAR)

    iso = min(_soft_iou(rot(ref, a), ref) for a in (30.0, 45.0, 72.0)) >= 0.93
    angles = [0.0]
    worst = 1.0
    ang = 0.0
    for f in frames[1:]:
        cur = _canvas(track.comps[f], side, scale)
        base = _soft_iou(rot(ref, ang), cur)
        if not iso and base < 0.97:
            cands = ang + np.arange(-45.0, 45.1, 3.0)
            scores = [_soft_iou(rot(ref, a), cur) for a in cands]
            coarse = float(cands[int(np.argmax(scores))])
            fine = coarse + np.arange(-3.0, 3.01, 0.5)
            fscores = [_soft_iou(rot(ref, a), cur) for a in fine]
            j = int(np.argmax(fscores))
            if fscores[j] > base + 0.01:
                ang, base = float(fine[j]), fscores[j]
        angles.append(round(ang, 2))
        worst = min(worst, base)
    return angles, worst, iso


def group_mask(
    mask: np.ndarray, gap: int, small_px: int, small_gap: int
) -> list[tuple[int, int, np.ndarray, int]]:
    """Split a binary crop into groups: pixels within ``gap`` join, and small groups (dashes,
    glyphs, outline fragments) within ``small_gap`` of each other join too.

    Args:
        mask: ``(h, w)`` uint8/bool crop.
        gap: Joining distance for every pixel.
        small_px: Area at or below which a group counts as small.
        small_gap: Joining distance between small groups.

    Returns:
        ``(x0, y0, tight bool sub-mask, parts)`` per group; ``parts`` counts the merged groups.
    """
    m = mask.astype(np.uint8)
    grown = cv2.dilate(m, np.ones((2 * gap + 1, 2 * gap + 1), np.uint8)) if gap > 0 else m
    n, cl, stats, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    if n <= 1:
        return []
    areas = np.bincount(cl[m > 0], minlength=n)
    parent = np.arange(n)
    small = np.flatnonzero((areas > 0) & (areas <= small_px))
    small = small[small > 0]
    if small.size >= 2 and small_gap > gap:
        sm = (np.isin(cl, small) & (m > 0)).astype(np.uint8)
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * small_gap + 1, 2 * small_gap + 1))
        n2, cl2 = cv2.connectedComponents(cv2.dilate(sm, ker), connectivity=8)
        if n2 - 1 < small.size:
            ys, xs = np.nonzero(sm)
            first = {}
            for lab, g2 in zip(cl[ys, xs].tolist(), cl2[ys, xs].tolist()):
                first.setdefault(lab, g2)
            rep_of: dict[int, int] = {}
            for lab in small.tolist():
                g2 = first.get(lab)
                if g2 is None:
                    continue
                parent[lab] = rep_of.setdefault(g2, lab)
    groups: dict[int, list[int]] = {}
    for lab in range(1, n):
        if areas[lab] > 0:
            groups.setdefault(int(parent[lab]), []).append(lab)
    out: list[tuple[int, int, np.ndarray, int]] = []
    for members in groups.values():
        x0 = min(int(stats[i, 0]) for i in members)
        y0 = min(int(stats[i, 1]) for i in members)
        x1 = max(int(stats[i, 0] + stats[i, 2]) for i in members)
        y1 = max(int(stats[i, 1] + stats[i, 3]) for i in members)
        sub_cl = cl[y0:y1, x0:x1]
        sub = (np.isin(sub_cl, members) if len(members) > 1 else sub_cl == members[0]) & (
            m[y0:y1, x0:x1] > 0
        )
        ys, xs = np.nonzero(sub)
        if ys.size == 0:
            continue
        ty, tx = int(ys.min()), int(xs.min())
        tight = sub[ty : int(ys.max()) + 1, tx : int(xs.max()) + 1]
        out.append((x0 + tx, y0 + ty, tight, len(members)))
    return out


def grouping_params(h: int, w: int) -> tuple[int, int]:
    """``(small_px, small_gap)`` scaled to the frame size."""
    return max(64, int(2e-4 * h * w)), max(3, int(round(0.005 * max(h, w))))


def boundary_band(s: np.ndarray) -> np.ndarray:
    """Pixels whose 3x3 neighbourhood in the static map holds more than one label."""
    k = np.ones((3, 3), np.uint8)
    return cv2.dilate(s, k) != cv2.erode(s, k)


# --------------------------------------------------------------------------------------------
# outputs


def write_masks_npz(path: Path, arrays: Iterator[tuple[str, np.ndarray]]) -> None:
    """Stream arrays into an ``.npz`` (zip of ``.npy``) without holding them all in memory."""
    tmp = path.with_suffix(".npz.tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for key, arr in arrays:
            with zf.open(f"{key}.npy", "w", force_zip64=True) as f:
                np.lib.format.write_array(f, np.ascontiguousarray(arr), allow_pickle=False)
    os.replace(tmp, path)


def _rgb(col: np.ndarray) -> list[int]:
    """Palette colour as an int list."""
    return [int(round(float(v))) for v in col]


def _round_poly(points: Sequence[Sequence[int]]) -> list[list[int]]:
    """Polygon as nested int lists."""
    return [[int(p[0]), int(p[1])] for p in points]


@dataclass
class SampleResult:
    """Summary of one extraction."""

    family: str
    sample: str
    status: str
    out_dir: str
    seconds: float = 0.0
    frames: int = 0
    width: int = 0
    height: int = 0
    palette: int = 0
    static_layers: int = 0
    tracks: int = 0
    events: int = 0
    mean_iou: float | None = None
    min_iou: float | None = None
    dynamic_mean_iou: float | None = None
    mean_abs_err: float | None = None
    passed: bool | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready dict."""
        return dict(self.__dict__)


def family_plugin(family: str) -> Callable[[list[np.ndarray]], Any] | None:
    """The family's recovery plugin (``recovery_plugins.PLUGINS``), or None."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import recovery_plugins

    return recovery_plugins.plugin_for(family)


def merge_plugin(
    run: Any, palette: np.ndarray, labels: np.ndarray, n_frames: int, cfg: ExtractConfig
) -> Any:
    """``recovery_plugins.merge_into_state`` with this module's polygon and palette limits."""
    import recovery_plugins

    return recovery_plugins.merge_into_state(
        run, palette, labels, n_frames, cfg.poly_eps, MAX_PALETTE
    )


def extract(
    source: FrameSource,
    out_dir: Path,
    meta: dict[str, Any],
    cfg: ExtractConfig | None = None,
    fps: float = 0.0,
) -> dict[str, Any]:
    """Run the full recovery on a frame source and write ``state.json``/``masks.npz``/png.

    Args:
        source: Re-iterable frame source (called once per decoding pass).
        out_dir: Directory receiving the three outputs.
        meta: ``family``, ``sample``, ``split``, ``source``, ``source_sha256``.
        cfg: Configuration.
        fps: Clip frame rate.

    Returns:
        The state document.
    """
    cfg = cfg or ExtractConfig()
    timings: dict[str, float] = {}
    t0 = time.time()
    # A family plugin (recovery_plugins.py) fits its objects first and erases them, so the
    # generic recovery below sees only what the plugin does not model; the round trip still
    # compares the finished state with the original clip.
    original = source
    plugin = family_plugin(str(meta.get("family", "")))
    plugin_run = None
    if plugin is not None:
        plugin_run = plugin(list(source()))
        clean_frames = plugin_run.clean_frames
        source = lambda: iter(clean_frames)  # noqa: E731
        timings["plugin"] = time.time() - t0
    samples, _sample_idx, n_frames = sample_frames(source, cfg.max_sample_frames)
    h, w = samples[0].shape[:2]
    palette, bg_kind, pal_diag = build_palette(samples, cfg)
    del samples
    timings["palette"] = time.time() - t0
    k = len(palette)
    bg = 0

    t1 = time.time()
    labeler = Labeler(palette, cfg)
    labels = np.empty((n_frames, h, w), np.uint8)
    got = 0
    held = np.zeros(256, np.int64)
    drifted = np.zeros(256, np.int64)
    prev_luma: np.ndarray | None = None
    for i, fr in enumerate(source()):
        if i >= n_frames:
            break
        labels[i] = labeler.label(fr)
        luma = to_yuv(fr[..., :3])[..., 0]
        if prev_luma is not None:
            same = labels[i] == labels[i - 1]
            kept = labels[i][same]
            moved = np.abs(luma[same] - prev_luma[same]) >= cfg.fade_drift_luma
            held += np.bincount(kept, minlength=256)
            drifted += np.bincount(kept[moved], minlength=256)
        prev_luma = luma
        got = i + 1
    if got != n_frames:
        labels = labels[:got]
        n_frames = got
    drift = drifted / np.maximum(held, 1)
    palette, fade_diag = collapse_fades(labels, palette, cfg, drift=drift[: len(palette)])
    pal_diag.update(fade_diag)
    k = len(palette)
    timings["label"] = time.time() - t1

    t2 = time.time()
    smap = static_map(labels, bg, k, cfg)
    band = boundary_band(smap)
    timings["static"] = time.time() - t2

    # static layers
    t3 = time.time()
    static_layers: list[dict[str, Any]] = []
    static_masks: list[tuple[str, np.ndarray]] = []
    small_px, small_gap = grouping_params(h, w)
    raw_static: list[tuple[int, int, int, int, np.ndarray, int]] = []
    for lab_id in range(k):
        if lab_id == bg:
            continue
        m = (smap == lab_id).astype(np.uint8)
        if not m.any():
            continue
        for bx, by, sub, parts in group_mask(m, cfg.group_gap, small_px, small_gap):
            area = int(sub.sum())
            if area >= cfg.min_static_px:
                raw_static.append((area, lab_id, bx, by, sub, parts))
    if plugin_run is not None:  # crumbs of the erasure itself (a plate strip no frame shows)
        raw_static = [r for r in raw_static if not plugin_run.static_artefact(r[2], r[3], r[4])]
    raw_static.sort(key=lambda r: -r[0])
    for i, (area, lab_id, bx, by, sub, parts) in enumerate(raw_static):
        sid = f"s{i}"
        desc = describe_shape(sub, bx, by, (h, w), cfg, parts=parts)
        layer = {
            "id": sid,
            "rgb": _rgb(palette[lab_id]),
            "palette_id": lab_id,
            "shape_class": desc["shape_class"],
            "polygons": desc["polygons"],
            "holes": desc["holes"],
            "bbox": desc["bbox"],
            "area": desc["area"],
            "thickness_px": desc["thickness_px"],
        }
        if "segments" in desc:
            layer["segments"] = desc["segments"]
        if parts > 1:
            layer["parts"] = parts
        layer["mask_key"] = sid
        static_layers.append(layer)
        static_masks.append((sid, (bx, by, sub)))  # type: ignore[arg-type]
    timings["static_layers"] = time.time() - t3

    # tracks
    t4 = time.time()
    comps_by_frame = [frame_components(labels[f], smap, bg, band, f, cfg) for f in range(n_frames)]
    tracks_raw, events_raw = link_tracks(comps_by_frame, w, h, cfg)
    del comps_by_frame
    tracks_raw = [tr for tr in tracks_raw if tr.comps]
    if plugin_run is not None:
        tracks_raw = [
            tr
            for tr in tracks_raw
            if not plugin_run.track_artefact({f: (c.x0, c.y0, c.mask) for f, c in tr.comps.items()})
        ]
    tracks_raw.sort(key=lambda tr: (min(tr.comps), tr.tid))
    offset = len(plugin_run.tracks) if plugin_run is not None else 0  # plugin tracks paint first
    remap = {tr.tid: i + offset for i, tr in enumerate(tracks_raw)}
    tracks: list[dict[str, Any]] = []
    for tr in tracks_raw:
        fs = sorted(tr.comps)
        areas = np.array([tr.comps[f].area for f in fs], np.float64)
        lab_counts = np.bincount([tr.comps[f].label for f in fs], minlength=k)
        main_label = int(lab_counts.argmax())
        ratio = float(np.percentile(areas, 95) / max(np.percentile(areas, 5), 1.0))
        rigid = False
        angles: list[float] | None = None
        if len(fs) == 1:
            rigid, angles = True, [0.0]
        elif ratio <= 1.3:
            angles, worst, _iso = track_rotation(tr, fs)
            rigid = worst >= 0.75
        rep_f = fs[int(np.argsort(areas)[len(areas) // 2])] if rigid else fs[int(areas.argmax())]
        rep = tr.comps[rep_f]
        desc = describe_shape(rep.mask, rep.x0, rep.y0, (h, w), cfg)
        frames_out = []
        prev_ori: float | None = None
        for j, f in enumerate(fs):
            c = tr.comps[f]
            outers, holes = contours_of(c.mask, cfg.poly_eps)
            shift = np.array([c.x0, c.y0])
            outers = [p + shift for p in outers]
            holes = [p + shift for p in holes]
            ys, xs = np.nonzero(c.mask)
            if rigid and angles is not None:
                ang = angles[j]
            else:
                ori = orientation_deg(c.mask)
                if ori is None:
                    ang = prev_ori if prev_ori is not None else 0.0
                else:
                    if prev_ori is not None:
                        ori += 180.0 * round((prev_ori - ori) / 180.0)
                    ang = ori
                prev_ori = ang
            entry: dict[str, Any] = {
                "f": int(f),
                "cx": round(c.cx, 2),
                "cy": round(c.cy, 2),
                "angle": round(float(ang), 2),
                "area": int(c.area),
                "bbox": [
                    int(xs.min()) + c.x0, int(ys.min()) + c.y0,
                    int(xs.max()) + c.x0, int(ys.max()) + c.y0,
                ],
                "rgb": _rgb(palette[c.label]),
                "polygon": _round_poly(max(outers, key=len)) if outers else [],
            }  # fmt: skip
            if c.label != main_label:
                entry["palette_id"] = int(c.label)
            if len(outers) > 1 or holes:
                entry["polygons"] = [_round_poly(p) for p in outers]
                entry["holes"] = [_round_poly(p) for p in holes]
            frames_out.append(entry)
        track = {
            "id": f"t{remap[tr.tid]}",
            "rgb": _rgb(palette[main_label]),
            "palette_id": main_label,
            "shape_class": desc["shape_class"],
            "rigid": bool(rigid),
            "birth": int(fs[0]),
            "death": int(fs[-1]),
            "thickness_px": desc["thickness_px"],
        }
        if "segments" in desc:
            track["segments_frame"] = int(rep_f)
            track["segments"] = desc["segments"]
        track["frames"] = frames_out
        track["mask_key"] = track["id"]
        tracks.append(track)
    events = []
    for ev in sorted(events_raw, key=lambda e: (e["f"], e["kind"])):
        ids = [f"t{remap[t]}" for t in ev["tracks"] if t in remap]
        if ids:
            events.append({"f": int(ev["f"]), "kind": ev["kind"], "tracks": ids})
    timings["tracks"] = time.time() - t4

    plugin_record = None
    plugin_masks: list[tuple[str, np.ndarray]] = []
    if plugin_run is not None:
        merged = merge_plugin(plugin_run, palette, labels, n_frames, cfg)
        palette, k = merged.palette, len(merged.palette)
        tracks = merged.tracks + tracks
        events = sorted(merged.events + events, key=lambda e: (e["f"], e["kind"]))
        plugin_masks, plugin_record = merged.masks, merged.record

    # palette fractions
    counts = np.zeros(k, np.int64)
    for f in range(n_frames):
        counts += np.bincount(labels[f].ravel(), minlength=k)
    fracs = counts / max(counts.sum(), 1)
    palette_out = [
        {"id": i, "rgb": _rgb(palette[i]), "frac": round(float(fracs[i]), 5)} for i in range(k)
    ]

    # round trip
    t5 = time.time()
    rt, worst_panels = roundtrip(
        original, labels, palette, bg, static_layers, tracks, (h, w), n_frames
    )
    timings["roundtrip"] = time.time() - t5

    state: dict[str, Any] = {
        "schema": SCHEMA,
        "family": meta.get("family", ""),
        "sample": meta.get("sample", ""),
        "split": meta.get("split", ""),
        "source": meta.get("source", ""),
        "source_sha256": meta.get("source_sha256", ""),
        "width": int(w),
        "height": int(h),
        "fps": float(fps),
        "frames": int(n_frames),
        "background": {"rgb": _rgb(palette[bg]), "kind": bg_kind},
        "palette": palette_out,
        "static_layers": static_layers,
        "tracks": tracks,
        "events": events,
        "roundtrip": rt,
    }
    if plugin_record is not None:
        state["plugin"] = plugin_record
    t6 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)

    def mask_arrays() -> Iterator[tuple[str, np.ndarray]]:
        for sid, (bx, by, sub) in static_masks:  # type: ignore[misc]
            full = np.zeros((1, h, w), bool)
            full[0, by : by + sub.shape[0], bx : bx + sub.shape[1]] = sub
            yield sid, np.packbits(full, axis=-1)
        yield from plugin_masks
        for tr in tracks_raw:
            arr = np.zeros((n_frames, h, (w + 7) // 8), np.uint8)
            for f, c in tr.comps.items():
                mh, mw = c.mask.shape
                block = np.zeros((mh, w), bool)
                block[:, c.x0 : c.x0 + mw] = c.mask
                arr[f, c.y0 : c.y0 + mh] = np.packbits(block, axis=-1)
            yield f"t{remap[tr.tid]}", arr

    write_masks_npz(out_dir / "masks.npz", mask_arrays())
    timings["masks"] = time.time() - t6
    state["diagnostics"] = {
        "palette": pal_diag,
        "seconds": {key: round(v, 3) for key, v in timings.items()},
    }
    tmp = out_dir / "state.json.tmp"
    tmp.write_text(json.dumps(state, separators=(",", ":")))
    os.replace(tmp, out_dir / "state.json")
    cv2.imwrite(str(out_dir / "roundtrip.png"), worst_panels)
    return state


def roundtrip(
    source: FrameSource,
    labels: np.ndarray,
    palette: np.ndarray,
    bg: int,
    static_layers: list[dict[str, Any]],
    tracks: list[dict[str, Any]],
    hw: tuple[int, int],
    n_frames: int,
) -> tuple[dict[str, Any], np.ndarray]:
    """Re-rasterise the state and compare it with the labelled and decoded clip.

    Args:
        source: Frame source (for the RGB error).
        labels: ``(T, H, W)`` labels.
        palette: Palette.
        bg: Background index.
        static_layers: Static layer dicts.
        tracks: Track dicts.
        hw: ``(H, W)``.
        n_frames: Frame count.

    Returns:
        Round-trip dict and the BGR comparison image of the worst frame.
    """
    h, w = hw
    k = len(palette)
    pal_u8 = np.clip(np.round(palette), 0, 255).astype(np.uint8)
    canvas = np.full((h, w), bg, np.uint8)
    for layer in static_layers:
        x0, y0, x1, y1 = layer["bbox"]
        m = rasterise(
            (y1 - y0 + 1, x1 - x0 + 1),
            [np.asarray(p) for p in layer["polygons"]],
            [np.asarray(p) for p in layer["holes"]],
            (x0, y0),
        )
        canvas[y0 : y1 + 1, x0 : x1 + 1][m] = layer["palette_id"]
    per_frame: list[list[tuple[dict[str, Any], int]]] = [[] for _ in range(n_frames)]
    for tr in tracks:
        for e in tr["frames"]:
            if e["f"] < n_frames:
                per_frame[e["f"]].append((e, int(e.get("palette_id", tr["palette_id"]))))
    smap_mask = canvas != bg
    ious = np.ones(n_frames)
    dyn_ious = np.ones(n_frames)
    errs = np.zeros(n_frames)
    inter_k = np.zeros(k, np.int64)
    union_k = np.zeros(k, np.int64)
    worst = (2.0, 0, None, None, None)
    for f, frame in enumerate(source()):
        if f >= n_frames:
            break
        r = canvas.copy()
        dyn = np.zeros((h, w), bool)
        for e, lab_id in per_frame[f]:
            x0, y0, x1, y1 = e["bbox"]
            outers = e.get("polygons") or [e["polygon"]]
            m = rasterise(
                (y1 - y0 + 1, x1 - x0 + 1),
                [np.asarray(p) for p in outers],
                [np.asarray(p) for p in e.get("holes", [])],
                (x0, y0),
            )
            r[y0 : y1 + 1, x0 : x1 + 1][m] = lab_id
            dyn[y0 : y1 + 1, x0 : x1 + 1] |= m
        lab = labels[f]
        same = r == lab
        nl = lab != bg
        nr = r != bg
        inter = int((same & nl).sum())
        union = int(nl.sum()) + int(nr.sum()) - inter
        ious[f] = inter / union if union else 1.0
        ldyn = (lab != canvas) & nl | (dyn & nl)
        di = int((same & dyn & nl).sum())
        du = int((dyn | ldyn).sum())
        dyn_ious[f] = di / du if du else 1.0
        inter_k += np.bincount(lab[same & nl], minlength=k)[:k]
        union_k += np.bincount(lab[nl], minlength=k)[:k] + np.bincount(r[nr], minlength=k)[:k]
        union_k -= np.bincount(lab[same & nl], minlength=k)[:k]
        rgb = pal_u8[r]
        errs[f] = float(cv2.absdiff(rgb, frame).mean())
        if ious[f] < worst[0]:
            worst = (ious[f], f, frame.copy(), rgb, ~same)
    per_class = {
        str(i): round(float(inter_k[i] / union_k[i]), 4) for i in range(k) if union_k[i] > 0
    }
    wf = int(worst[1])
    rt = {
        "mean_iou": round(float(ious.mean()), 4),
        "min_iou": round(float(ious.min()), 4),
        "worst_frame": wf,
        "pass": bool(ious.min() >= PASS_MIN_IOU and ious.mean() >= PASS_MEAN_IOU),
        "dynamic_mean_iou": round(float(dyn_ious.mean()), 4),
        "dynamic_min_iou": round(float(dyn_ious.min()), 4),
        "mean_abs_err": round(float(errs.mean()), 3),
        "per_class_iou": per_class,
        "static_px_frac": round(float(smap_mask.mean()), 5),
    }
    img = _panels(worst[2], worst[3], worst[4], wf, float(worst[0]))
    return rt, img


def _panels(
    frame: np.ndarray | None,
    rgb: np.ndarray | None,
    mismatch: np.ndarray | None,
    f: int,
    iou: float,
) -> np.ndarray:
    """Decoded | re-rasterised | mismatch overlay, scaled to at most 384 px high (BGR)."""
    if frame is None or rgb is None or mismatch is None:
        return np.zeros((8, 8, 3), np.uint8)
    over = (frame.astype(np.float32) * 0.35 + 160).astype(np.uint8)
    over[mismatch] = (255, 0, 0)
    h, w = frame.shape[:2]
    s = min(1.0, 384.0 / h, 512.0 / w)
    size = (max(1, int(round(w * s))), max(1, int(round(h * s))))
    tiles = [cv2.resize(x, size, interpolation=cv2.INTER_NEAREST) for x in (frame, rgb, over)]
    sep = np.full((size[1], 4, 3), 40, np.uint8)
    img = np.hstack([tiles[0], sep, tiles[1], sep, tiles[2]])
    bar = np.full((22, img.shape[1], 3), 20, np.uint8)
    cv2.putText(
        bar, f"frame {f}  iou {iou:.3f}  decoded | state | mismatch", (4, 16),
        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (235, 235, 235), 1, cv2.LINE_AA,
    )  # fmt: skip
    return cv2.cvtColor(np.vstack([bar, img]), cv2.COLOR_RGB2BGR)


# --------------------------------------------------------------------------------------------
# sample discovery, sharding and CLI


@dataclass
class Unit:
    """One bench sample to process."""

    clip: Path
    family: str
    sample: str
    split: str
    out_dir: Path


def parse_sample_dir(sample_dir: Path) -> tuple[str, str, str]:
    """``(family, sample, split)`` from ``.../<split>/<F>_<name>_data-generator/<S>``."""
    gen = sample_dir.parent.name
    split = sample_dir.parent.parent.name
    return gen.split("_", 1)[0], sample_dir.name, split


def discover_units(
    bench: Path, out_root: Path, families: set[str] | None, samples: set[str] | None
) -> list[Unit]:
    """Every sample under a bench root, filtered.

    Args:
        bench: Bench root holding the split directories.
        out_root: Output root (``<out>/<F>/<S>``).
        families: Family ids to keep, or None for all.
        samples: Sample ids to keep, or None for all.

    Returns:
        Units sorted by family then sample.
    """
    units: list[Unit] = []
    for split in SPLITS:
        root = bench / split
        if not root.is_dir():
            continue
        for gen in sorted(root.iterdir()):
            fam = gen.name.split("_", 1)[0]
            if not gen.is_dir() or (families and fam not in families):
                continue
            for sdir in sorted(gen.iterdir()):
                if samples and sdir.name not in samples:
                    continue
                clip = sdir / "ground_truth.mp4"
                if clip.exists():
                    units.append(Unit(clip, fam, sdir.name, split, out_root / fam / sdir.name))
    units.sort(key=lambda u: (u.family, u.sample))
    return units


def clip_cost(clip: Path) -> int:
    """Estimated work: frames x pixels from the container header."""
    cap = cv2.VideoCapture(str(clip))
    try:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        hh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        cap.release()
    return max(n, 1) * max(w * hh, 1)


def shard_units(units: list[Unit], shard_index: int, num_shards: int) -> list[Unit]:
    """Deterministic cost-balanced shard: sort by cost (desc) and deal round-robin."""
    if num_shards <= 1:
        return units
    ranked = sorted(units, key=lambda u: (-clip_cost(u.clip), u.family, u.sample))
    return [u for i, u in enumerate(ranked) if i % num_shards == shard_index]


def run_unit(unit: Unit, overwrite: bool, cfg: ExtractConfig) -> SampleResult:
    """Extract one unit, catching errors into the result."""
    res = SampleResult(unit.family, unit.sample, "ok", str(unit.out_dir))
    state_path = unit.out_dir / "state.json"
    t0 = time.time()
    try:
        if state_path.exists() and not overwrite:
            state = json.loads(state_path.read_text())
            res.status = "reused"
        else:
            cv2.setNumThreads(1)
            meta = {
                "family": unit.family,
                "sample": unit.sample,
                "split": unit.split,
                "source": str(unit.clip),
                "source_sha256": sha256_file(unit.clip),
            }
            state = extract(
                lambda: iter_video_frames(unit.clip), unit.out_dir, meta, cfg,
                fps=video_fps(unit.clip),
            )  # fmt: skip
        rt = state["roundtrip"]
        res.frames, res.width, res.height = state["frames"], state["width"], state["height"]
        res.palette = len(state["palette"])
        res.static_layers, res.tracks = len(state["static_layers"]), len(state["tracks"])
        res.events = len(state["events"])
        res.mean_iou, res.min_iou = rt["mean_iou"], rt["min_iou"]
        res.dynamic_mean_iou = rt.get("dynamic_mean_iou")
        res.mean_abs_err = rt.get("mean_abs_err")
        res.passed = rt["pass"]
    except Exception as exc:  # noqa: BLE001 - one bad clip must not stop a shard
        res.status = "error"
        res.error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=6)}"
        logger.error("%s/%s failed: %s", unit.family, unit.sample, exc)
    res.seconds = round(time.time() - t0, 2)
    return res


def _worker(args: tuple[Unit, bool]) -> dict[str, Any]:
    """Pool entry point."""
    unit, overwrite = args
    return run_unit(unit, overwrite, ExtractConfig()).to_dict()


def build_parser() -> argparse.ArgumentParser:
    """CLI parser."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--clip", type=Path, help="one ground_truth.mp4; outputs go into --out")
    src.add_argument("--sample-dir", type=Path, help="one bench sample dir; outputs go into --out")
    src.add_argument("--bench", type=Path, help="bench root; outputs go into --out/<F>/<S>")
    ap.add_argument("--family", default=None, help="family id for --clip (inferred if omitted)")
    ap.add_argument("--sample", default=None, help="sample id for --clip (inferred if omitted)")
    ap.add_argument("--split", default=None, help="split for --clip (inferred if omitted)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--families", default=None, help="comma-separated family ids (--bench)")
    ap.add_argument("--samples", default=None, help="comma-separated sample ids (--bench)")
    ap.add_argument("--shard-index", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--summary", type=Path, default=None, help="JSONL summary path (--bench)")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; exits 1 if any unit errored."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = ExtractConfig()
    if args.clip or args.sample_dir:
        clip = args.clip or args.sample_dir / "ground_truth.mp4"
        fam, sample, split = parse_sample_dir(clip.parent)
        unit = Unit(clip, args.family or fam, args.sample or sample, args.split or split, args.out)
        res = run_unit(unit, args.overwrite, cfg)
        logger.info("%s", json.dumps({k: v for k, v in res.to_dict().items() if k != "error"}))
        if res.error:
            logger.error("%s", res.error)
        return 1 if res.status == "error" else 0
    families = set(args.families.split(",")) if args.families else None
    samples = set(args.samples.split(",")) if args.samples else None
    units = discover_units(args.bench, args.out, families, samples)
    units = shard_units(units, args.shard_index, args.num_shards)
    logger.info("shard %d/%d: %d units", args.shard_index, args.num_shards, len(units))
    summary = args.summary or (
        args.out / "_index" / f"shard-{args.shard_index:03d}-of-{args.num_shards:03d}.jsonl"
    )
    summary.parent.mkdir(parents=True, exist_ok=True)
    n_err = 0
    jobs = [(u, args.overwrite) for u in units]
    with summary.open("a") as fh:
        if args.workers > 1:
            import multiprocessing as mp

            with mp.get_context("spawn").Pool(args.workers, maxtasksperchild=8) as pool:
                for rec in pool.imap_unordered(_worker, jobs):
                    n_err += rec["status"] == "error"
                    fh.write(json.dumps(rec) + "\n")
                    fh.flush()
                    logger.info(
                        "%s/%s %s pass=%s iou=%s/%s %.1fs", rec["family"], rec["sample"],
                        rec["status"], rec["passed"], rec["mean_iou"], rec["min_iou"],
                        rec["seconds"],
                    )  # fmt: skip
        else:
            for job in jobs:
                rec = _worker(job)
                n_err += rec["status"] == "error"
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                logger.info(
                    "%s/%s %s pass=%s iou=%s/%s %.1fs", rec["family"], rec["sample"],
                    rec["status"], rec["passed"], rec["mean_iou"], rec["min_iou"], rec["seconds"],
                )  # fmt: skip
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
