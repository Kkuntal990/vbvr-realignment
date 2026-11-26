"""Gate G1: does a task record reproduce its abstract source video?

For every checked frame the record is rasterised and compared with the decoded source frame:

* **frame count** must equal the source's;
* **agreement** per entity: share of the entity's visible (occlusion-aware) mask whose
  source pixels are within ``COLOR_TOL`` of the entity's colour on that frame;
* **unexplained** pixels: source pixels whose colour matches neither the rasterised record
  at that pixel nor any entity drawn within ``EXPLAIN_RADIUS`` px. The score is the area of
  the largest connected unexplained blob after a 3 x 3 opening (anti-aliasing and codec
  noise are thin). This is what catches a record that is missing an element, which
  pixel-recovery silently did in the eval set.

Thresholds are starting values. They must be calibrated: a correct adapter must pass and a
deliberately broken record (see :func:`perturb`) must fail; ``tests/blender_train`` holds
those controls.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from think_gen.blender_train.raster import entity_mask, render, visible_masks
from think_gen.blender_train.record import TaskRecord

COLOR_TOL = 60.0  # Euclidean RGB distance
FG_TOL = 60.0  # distance from background that counts as foreground
EXPLAIN_RADIUS = 6
EDGE_BAND = 3  # px either side of an entity boundary
THIN_PX = 5  # strokes at most this wide get 1 px registration tolerance
MIN_AGREEMENT = {"task": 0.6, "marker": 0.5, "static": 0.4}
MIN_FRAME_AGREEMENT = {"task": 0.3, "marker": 0.25, "static": 0.2}
MAX_UNEXPLAINED_BLOB = 150  # px at 1024^2
MIN_MASK_PX = 12


@dataclass
class ClipResult:
    """G1 outcome for one clip."""

    clip_id: str
    passed: bool
    source_frames: int
    record_frames: int
    agreement: dict[str, float] = field(default_factory=dict)
    worst_frame_agreement: dict[str, float] = field(default_factory=dict)
    max_unexplained: int = 0
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Plain-dict form."""
        return asdict(self)


def decode(path: Path) -> list[np.ndarray]:
    """Decode every frame of a video as RGB uint8 arrays."""
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames


def check_frames(rec: TaskRecord, total: int, extra: int = 16) -> list[int]:
    """Frames to compare: first, last, every event frame and ``extra`` evenly spaced."""
    fs = {0, total - 1}
    fs.update(int(e["frame"]) for e in rec.events if 0 <= int(e["frame"]) < total)
    fs.update(round(k * (total - 1) / (extra - 1)) for k in range(extra))
    return sorted(fs)


def _dist(img: np.ndarray, color: tuple[int, int, int]) -> np.ndarray:
    return np.linalg.norm(img.astype(np.float32) - np.asarray(color, np.float32), axis=-1)


def compare_frame(
    rec: TaskRecord, frame: int, src: np.ndarray
) -> tuple[dict[str, float | None], int]:
    """Per-entity agreement and largest unexplained blob (px) on one frame."""
    masks = visible_masks(rec, frame)
    kernel = np.ones((3, 3), np.uint8)
    near_kernel = np.ones((2 * EXPLAIN_RADIUS + 1,) * 2, np.uint8)
    edge_kernel = np.ones((2 * EDGE_BAND + 1,) * 2, np.uint8)
    agree: dict[str, float | None] = {}
    # Opt-in, stricter only (G-37/G-38): ``g1_explain_tol`` explains source pixels by the
    # background and by the raster within a tighter colour distance. With COLOR_TOL a fill
    # within 60 RGB of the background (pale cells on white, 171 of 10,000 G-37 clips) is
    # "explained" as background, so a missing cell passed the drop control. Entity-near
    # explanation and the edge band keep COLOR_TOL. Default: COLOR_TOL (old behaviour).
    explain_tol = min(COLOR_TOL, float(rec.scene.get("g1_explain_tol", COLOR_TOL)))
    explained = _dist(src, rec.background) <= explain_tol
    raster = np.asarray(render(rec, frame))
    explained |= _dist(src, raster) <= explain_tol
    # Colour-match maps are memoised per frame: identical results, but a family with many
    # entities of one colour (G-41: 32 black cost glyphs) no longer recomputes a full-frame
    # distance per entity (~90 -> ~6 maps per frame).
    close_cache: dict[tuple, np.ndarray] = {}

    def close(c: tuple) -> np.ndarray:
        if c not in close_cache:
            close_cache[c] = _dist(src, c) <= COLOR_TOL
        return close_cache[c]

    # Same memoisation for the opt-in stricter agreement maps (``g1_agree_tol``): identical
    # results; G-37/G-38 score ~30 cells of one colour per frame (~30 -> 2 maps per frame).
    tol_cache: dict[tuple, np.ndarray] = {}

    def close_tol(c: tuple, tol: float) -> np.ndarray:
        if (c, tol) not in tol_cache:
            tol_cache[(c, tol)] = _dist(src, c) <= tol
        return tol_cache[(c, tol)]

    for e in rec.entities:
        m = masks[e.id]
        if e.attrs.get("translucent"):
            # The source draws the entity see-through (O-55: alpha-blended voxels), so it is
            # seen through entities drawn after it: measure its whole outline, not the sliver
            # that the record's draw order leaves visible.
            m = entity_mask(rec, e, frame)
        color = tuple(e.state(frame).get("color", e.color or (0, 0, 0)))
        if m.any():
            m8 = m.astype(np.uint8)
            near = cv2.dilate(m8, near_kernel).astype(bool)
            # Opt-in, stricter only (O-87): ``g1_near_tol`` also tightens the explanation of
            # pixels near an entity of a close colour. With ``g1_explain_tol`` alone, a pale
            # dye 36 RGB from the water it fills is still "explained" by the water entity
            # around it, so a missing dye passed the drop control. Default: COLOR_TOL.
            near_tol = min(COLOR_TOL, float(rec.scene.get("g1_near_tol", COLOR_TOL)))
            close_near = close(color) if near_tol >= COLOR_TOL else close_tol(color, near_tol)
            explained |= near & close_near
            # Outlines and anti-aliasing live on the boundary; a missing element's interior
            # does not, so a boundary band keeps the missing-element control sharp.
            grown = cv2.dilate(m8, edge_kernel).astype(bool)
            explained |= grown & ~cv2.erode(m8, edge_kernel).astype(bool)
            if e.attrs.get("outlined"):
                # Compound symbols are drawn as overlapping primitives, each with a dark
                # outline, leaving dark seams inside the footprint (O-12 L/plus/cross/T).
                dark = src.astype(np.int32).sum(-1) < 0.6 * sum(color) + 30
                explained |= grown & dark
        if e.attrs.get("g1_explain_only"):
            # The entity explains its pixels but its colour is not measurable in the source
            # (O-19: a 3 px stroke within a few degrees of horizontal loses most of its chroma
            # to 4:2:0 subsampling), so it gets no agreement score.
            agree[e.id] = None
            continue
        if (
            e.attrs.get("g1_skip_outline_sliver")
            and m.any()
            and not cv2.erode(m.astype(np.uint8), edge_kernel).any()
        ):
            # Opt-in (G-3): the entity is almost wholly covered by shapes drawn after it and
            # what is left visible lies inside its own boundary band, where the source shows
            # its dark outline, not its fill. No agreement on that frame; the frames where it
            # is visible still score it, and a missing entity still leaves an unexplained blob.
            agree[e.id] = None
            continue
        margin = int(e.attrs.get("g1_occluder_margin_px", 0))
        if margin and m.any():
            # Opt-in (G-166): the entity's visible pixels within ``margin`` px of the part that
            # entities drawn after it hide are not scored. A red ellipse growing over a 4-12 px
            # black line leaves slivers of line along its edge, where 4:2:0 chroma blending and
            # 1 px registration of the ellipse decide the colour (a correct record scored 0.13
            # on such a frame). The rest of the entity, and every frame where nothing covers
            # it, is scored as before; it still explains its pixels, and a missing entity
            # still leaves an unexplained blob. Default 0: no change.
            hid = (entity_mask(rec, e, frame) & ~m).astype(np.uint8)
            if hid.any():
                grow = np.ones((2 * margin + 1,) * 2, np.uint8)
                m = m & ~cv2.dilate(hid, grow).astype(bool)
                if m.sum() < MIN_MASK_PX:
                    agree[e.id] = None
                    continue
        if m.sum() > 400:
            m = cv2.erode(m.astype(np.uint8), kernel).astype(bool)
        if m.sum() < MIN_MASK_PX:
            agree[e.id] = None
            continue
        match = close(color)
        agree_tol = min(COLOR_TOL, float(rec.scene.get("g1_agree_tol", COLOR_TOL)))
        if agree_tol < COLOR_TOL:
            # Opt-in, stricter only (O-37): a slow colour fade between near colours moves less
            # than COLOR_TOL in the late control's delay (grey -> purple: 31 RGB in 7 of 24
            # frames), so the timing control passed. Families whose fills are flat and
            # measured close to the record (O-37: within ~5 RGB) score agreement tighter.
            # Explanation of pixels keeps COLOR_TOL.
            match = close_tol(color, agree_tol)
        if e.state(frame).get("alpha") is not None:
            # Opt-in (G-43): a partly transparent state is compared with the composited
            # raster (its colour blended over whatever lies beneath), not its own colour.
            match = _dist(src, raster) <= COLOR_TOL
        if e.geom.params.get("width", 99) <= THIN_PX:
            # Thin strokes: a 1 px registration error would otherwise dominate the score.
            match = cv2.dilate(match.astype(np.uint8), kernel).astype(bool)
        agree[e.id] = float(match[m].mean())
    for x0, y0, x1, y1 in rec.scene.get("g1_ignore", []):
        explained[int(y0) : int(y1), int(x0) : int(x1)] = True
    # Opening removes codec and anti-aliasing specks. A 3 x 3 opening also erases a whole
    # missing 3 px diagonal stroke, so families whose task state IS a thin stroke may ask
    # for a smaller (stricter) opening with ``rec.scene["g1_open_px"]`` (O-19 rays).
    k = int(rec.scene.get("g1_open_px", 3))
    opening = kernel if k == 3 else np.ones((k, k), np.uint8)
    bad = cv2.morphologyEx((~explained).astype(np.uint8), cv2.MORPH_OPEN, opening)
    n, _, stats, _ = cv2.connectedComponentsWithStats(bad, connectivity=8)
    blob = int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0
    return agree, blob


def glyph_mismatch(rec: TaskRecord, e: Any, frame: int, src: np.ndarray) -> int:
    """Largest blob (px) where printed text and the source disagree, for opt-in entities.

    Opt-in ``attrs["g1_glyph_max_px"]`` (O-33 caption, O-34 dot numbers): agreement and the
    unexplained-blob check cannot tell one digit from its neighbour (a wrong count "Count: 5"
    for "Count: 4" passed G1: the 6 px explain radius covers the other glyph). Here the
    entity's own (unoccluded) mask is compared with the source pixels of its colour inside
    the mask's box + 3 px, with 1 px registration tolerance both ways and a 3 x 3 opening.
    """
    m = entity_mask(rec, e, frame)
    if not m.any():
        return 0
    color = tuple(e.state(frame).get("color", e.color or (0, 0, 0)))
    s = _dist(src, color) <= COLOR_TOL
    if e.attrs.get("g1_glyph_nearest"):
        # Opt-in (G-200): text in a colour within COLOR_TOL of the background (434 of 50,012
        # G-200 numbers) made every background pixel of the window count as ink. A source
        # pixel counts only if it is nearer the entity's colour than the background.
        # Default: every pixel within COLOR_TOL.
        s &= _dist(src, color) < _dist(src, tuple(rec.background))
    if e.attrs.get("g1_glyph_exclusive"):
        # Opt-in (O-45): the entity touches others of the same colour (a row of overlapping
        # light-blue shapes), whose pixels inside the window are not a mismatch. Source
        # pixels within 2 px of any other visible entity are left out; the entity's own
        # outline is still compared. Default: every pixel of the colour in the window.
        other = np.zeros_like(m)
        for o in rec.entities:
            if o is not e and o.state(frame).get("visible", True):
                other |= entity_mask(rec, o, frame)
        s &= ~cv2.dilate(other.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ys, xs = np.nonzero(m)
    win = np.zeros_like(m)
    # Opt-in (G-6): ``g1_glyph_pad_px`` widens the comparison window beyond the record mask's
    # box (default 3 px). A record shape drawn SMALLER than the source leaves the excess
    # outside a 3 px window, so the comparison only saw shapes drawn too large.
    p = int(e.attrs.get("g1_glyph_pad_px", 3))
    win[max(0, ys.min() - p) : ys.max() + p + 1, max(0, xs.min() - p) : xs.max() + p + 1] = True
    k = np.ones((3, 3), np.uint8)
    # Opt-in (O-45): ``g1_glyph_tol_px`` widens the registration tolerance (default 1 px) for
    # shapes whose dark outline is drawn 3-4 px into the fill (filled shapes, not text).
    t = int(e.attrs.get("g1_glyph_tol_px", 1))
    kt = k if t == 1 else np.ones((2 * t + 1,) * 2, np.uint8)
    md = cv2.dilate(m.astype(np.uint8), kt).astype(bool)
    sd = cv2.dilate(s.astype(np.uint8), kt).astype(bool)
    if e.attrs.get("g1_glyph_isolated"):
        # Opt-in (G-200): other entities cross or touch the text on some frames (the answer
        # circle grows across the digits; two numbers 150 px apart can touch), so the source
        # hides glyph pixels there or adds another entity's ink. Pixels within 2 px of any
        # other visible entity are left out of the comparison, both ways (``g1_glyph_exclusive``
        # drops only the source side, which reported the hidden digits as missing).
        # Default: the whole window is compared.
        other = np.zeros_like(m)
        for o in rec.entities:
            if o is not e and o.state(frame).get("visible", True):
                other |= entity_mask(rec, o, frame)
        win &= ~cv2.dilate(other.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    bad = (((m & ~sd) | (s & ~md)) & win).astype(np.uint8)
    bad = cv2.morphologyEx(bad, cv2.MORPH_OPEN, k)
    n, _, stats, _ = cv2.connectedComponentsWithStats(bad, connectivity=8)
    return int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0


def check_clip(
    rec: TaskRecord, video: Path, calibrate: Any = None, extra: Any = None
) -> ClipResult:
    """Run G1 on one record against its source video.

    ``calibrate(rec, first_frame)`` lets an adapter fill fields its parameters do not carry
    (e.g. O-23 piece size) from the source first frame; it must not touch timing or state.

    Opt-in ``extra(rec, frames) -> list[str]`` (an adapter's ``g1_check``; G-141, G-143):
    a family check of a task fact the pixel comparison cannot resolve (a polygon's number of
    sides, the number of dots in a box), read from the decoded RGB source frames and compared
    with the record. Every returned string is a failure reason. Default: none.
    """
    frames = decode(video)
    if calibrate is not None and frames:
        rec = calibrate(rec, frames[0])
    res = ClipResult(rec.clip_id, False, len(frames), rec.frames)
    if len(frames) != rec.frames:
        res.reasons.append(f"frame count {rec.frames} != source {len(frames)}")
    total = min(len(frames), rec.frames)
    if total == 0:
        res.reasons.append("no frames decoded")
        return res
    per: dict[str, list[float]] = {e.id: [] for e in rec.entities}
    glyphs = [e for e in rec.entities if e.attrs.get("g1_glyph_max_px") is not None]
    worst_glyph = {e.id: 0 for e in glyphs}
    for f in check_frames(rec, total):
        agree, unexplained = compare_frame(rec, f, frames[f])
        res.max_unexplained = max(res.max_unexplained, unexplained)
        for k, v in agree.items():
            if v is not None:
                per[k].append(v)
        for e in glyphs:
            s = e.state(f)
            # Opt-in (O-45): ``g1_glyph_opaque_only`` skips frames where the text is part of
            # a dissolve (``alpha`` < 1): it is grey there, not its colour, so the glyph
            # comparison would measure the dissolve. Default: every visible frame.
            if e.attrs.get("g1_glyph_opaque_only") and float(s.get("alpha", 1.0)) < 1.0:
                continue
            if s.get("visible", True):
                worst_glyph[e.id] = max(worst_glyph[e.id], glyph_mismatch(rec, e, f, frames[f]))
    for e in glyphs:
        if worst_glyph[e.id] > int(e.attrs["g1_glyph_max_px"]):
            res.reasons.append(f"{e.id}: glyph mismatch {worst_glyph[e.id]} px")
    roles = {e.id: e.role for e in rec.entities}
    for k, vals in per.items():
        if not vals:
            s0 = rec.entity(k).state(0)
            on_canvas = 0 <= s0["x"] < 1024 and 0 <= s0["y"] < 1024
            # An explain-only entity is never scored by design (O-10 thin task strokes); its
            # presence is still enforced by the unexplained-blob check.
            explain_only = rec.entity(k).attrs.get("g1_explain_only")
            if roles[k] == "task" and on_canvas and not explain_only:
                res.reasons.append(f"{k}: never visible")
            continue
        res.agreement[k] = round(float(np.median(vals)), 3)
        res.worst_frame_agreement[k] = round(float(min(vals)), 3)
        if res.agreement[k] < MIN_AGREEMENT[roles[k]]:
            res.reasons.append(f"{k}: median agreement {res.agreement[k]}")
        if res.worst_frame_agreement[k] < MIN_FRAME_AGREEMENT[roles[k]]:
            res.reasons.append(f"{k}: worst-frame agreement {res.worst_frame_agreement[k]}")
    if res.max_unexplained > MAX_UNEXPLAINED_BLOB:
        res.reasons.append(f"unexplained blob {res.max_unexplained} px")
    if extra is not None:
        res.reasons.extend(extra(rec, frames))
    res.passed = not res.reasons
    return res


def perturb(rec: TaskRecord, kind: str) -> TaskRecord:
    """Negative controls: a broken copy of ``rec`` that G1 must reject.

    ``drop``   remove the first task entity (a missing element) and its ``part_of`` parts;
    ``shift``  move every task entity 40 px right on every frame (wrong geometry);
    ``late``   delay all task tracks by a fifth of the clip (wrong timing);
    ``recolor`` give the first task entity a far-away colour (wrong identity): its RGB
               inverse, or with ``rec.scene["g1_recolor_corner"]`` the farthest corner of
               the RGB cube (families with mid-grey task colours).
    """
    r = copy.deepcopy(rec)
    tasks = [e for e in r.entities if e.role == "task"]
    if kind == "drop":
        r.entities.remove(tasks[0])
        # Opt-in: parts drawn as separate entities (``attrs["part_of"]``, e.g. G-29's black
        # dot rim over its fill) go with the element, or the "missing" element is still drawn.
        r.entities = [e for e in r.entities if e.attrs.get("part_of") != tasks[0].id]
    elif kind == "shift":
        for e in tasks:
            for s in e.track:
                s["x"] += 40
    elif kind == "late":
        d = max(1, r.frames // 5)
        for e in tasks:
            e.track = [e.track[0]] * d + e.track[: r.frames - d]
    elif kind == "recolor":
        c = tasks[0].color or (0, 0, 0)
        tasks[0].color = tuple(255 - v for v in c)
        if r.scene.get("g1_recolor_corner"):
            # Opt-in: 255 - v is no change for a mid-grey (128 -> 127), so the control is
            # vacuous there; the farthest RGB-cube corner is >= 221 away from any colour.
            tasks[0].color = tuple(0 if v >= 128 else 255 for v in c)
        for s in tasks[0].track:
            s.pop("color", None)
    else:
        raise ValueError(kind)
    return r
