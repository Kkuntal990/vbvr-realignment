#!/usr/bin/env python3
"""Approach 2 -- the deterministic composite: no generative video step at all.

The one way to guarantee that a video contains no object the source does not, and that
every object is where the source puts it, is to *assemble* the video rather than generate
it.  Everything here comes from three gated plates and the abstract clip's own state:

* ``plate_bg``    -- the ground with every object removed (the canvas for every frame);
* ``plate_first`` -- the objects as they look at frame 0 (sprites for anything present at
  the start, cut out under the abstract mask and translated along the abstract track);
* ``plate_final`` -- the objects as they look at the end (sprites for anything that
  appears during the clip -- trail markers, a growing beam, a merged disc -- revealed
  under the abstract mask of each frame).

Motion, timing, count, appearance and disappearance are therefore the abstract clip's,
frame for frame, because the abstract clip is literally the mask sequence.  Appearance is
the plates'.  A soft contact shadow under moving sprites is the one synthetic addition,
and it is optional.

This is Class 1 of docs/natural-restyle-techniques-survey.md.  Its ceiling is "lifeless"
-- no secondary motion, no deformation -- and its floor is *exactly correct*.  It is the
control arm the two generative approaches are compared against, and the fallback that
ships if they cannot beat it on the gate.

Example:
    python scripts/natural_alt/compose_deterministic.py \\
        --plates /tmp/plates50/O-15/curling_house --abstract /tmp/abstract/O-15/00/abstract \\
        --out /tmp/a2/O-15/curling_house/composite_16fps.mp4 --shadow
"""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402

logger = logging.getLogger(__name__)

FEATHER_PX = 3
SEED_COLOURS = 3  # colour seeds per object for the object-vs-background test
HUE_TOL = abstract_state.HUE_TOL
SPRITE_PAD_PX = 4
SHADOW_ALPHA = 0.35
SHADOW_OFFSET = (4, 6)
SHADOW_BLUR = 21


def soft_mask(mask: np.ndarray, pad: int = SPRITE_PAD_PX, feather: int = FEATHER_PX) -> np.ndarray:
    """Grow a binary mask slightly and feather its edge, returning alpha in [0, 1].

    Args:
        mask: Boolean mask.
        pad: Dilation radius in pixels.
        feather: Blur radius in pixels.

    Returns:
        Float32 alpha.
    """
    m = mask.astype(np.uint8) * 255
    if pad:
        m = cv2.dilate(m, np.ones((2 * pad + 1, 2 * pad + 1), np.uint8))
    if feather:
        m = cv2.GaussianBlur(m, (2 * feather + 1, 2 * feather + 1), 0)
    return m.astype(np.float32) / 255.0


def plate_diff(plate: np.ndarray, bg: np.ndarray, threshold: int = 40) -> np.ndarray:
    """Pixels where a plate differs from the object-free background plate: its objects.

    Args:
        plate: BGR plate with objects.
        bg: BGR background plate.
        threshold: Summed |BGR| difference.

    Returns:
        Boolean mask, lightly opened to drop texture noise.
    """
    d = np.abs(plate.astype(np.int16) - bg.astype(np.int16)).sum(-1) > threshold
    d = cv2.morphologyEx(d.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    d = cv2.morphologyEx(d, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    return d.astype(bool)


def grow(mask: np.ndarray, frac: float = 0.6, floor_px: int = 8) -> np.ndarray:
    """Dilate an abstract object mask by a fraction of its own radius, so the plate's
    (larger) real object fits inside the search region.

    Args:
        mask: Boolean mask.
        frac: Fraction of the equivalent radius to grow by.
        floor_px: Minimum growth.

    Returns:
        Boolean mask.
    """
    r = int(max(floor_px, frac * np.sqrt(mask.sum() / np.pi)))
    return cv2.dilate(mask.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)).astype(bool)


def paste(canvas: np.ndarray, sprite: np.ndarray, alpha: np.ndarray, dx: int, dy: int) -> None:
    """Alpha-composite ``sprite`` onto ``canvas`` shifted by ``(dx, dy)``, in place.

    Args:
        canvas: BGR uint8 target.
        sprite: BGR uint8 source, same size as canvas.
        alpha: Float alpha, same size as canvas, defined in sprite space.
        dx: Horizontal shift in pixels.
        dy: Vertical shift in pixels.
    """
    h, w = canvas.shape[:2]
    m = np.zeros_like(alpha)
    s = np.zeros_like(sprite)
    ys, ye = max(0, dy), min(h, h + dy)
    xs, xe = max(0, dx), min(w, w + dx)
    if ye <= ys or xe <= xs:
        return
    m[ys:ye, xs:xe] = alpha[ys - dy : ye - dy, xs - dx : xe - dx]
    s[ys:ye, xs:xe] = sprite[ys - dy : ye - dy, xs - dx : xe - dx]
    a = m[..., None]
    canvas[:] = (canvas * (1 - a) + s * a).astype(np.uint8)


def shadow(canvas: np.ndarray, alpha: np.ndarray, dx: int, dy: int) -> None:
    """Darken the canvas under a sprite's footprint, offset and blurred, in place.

    Args:
        canvas: BGR uint8 target.
        alpha: Sprite alpha in sprite space.
        dx: Sprite horizontal shift.
        dy: Sprite vertical shift.
    """
    h, w = canvas.shape[:2]
    m = np.zeros_like(alpha)
    ox, oy = dx + SHADOW_OFFSET[0], dy + SHADOW_OFFSET[1]
    ys, ye = max(0, oy), min(h, h + oy)
    xs, xe = max(0, ox), min(w, w + ox)
    if ye <= ys or xe <= xs:
        return
    m[ys:ye, xs:xe] = alpha[ys - oy : ye - oy, xs - ox : xe - ox]
    m = cv2.GaussianBlur(m, (SHADOW_BLUR, SHADOW_BLUR), 0) * SHADOW_ALPHA
    canvas[:] = (canvas * (1 - m[..., None])).astype(np.uint8)


def track_mask(
    frame: np.ndarray,
    centroid: tuple[float, float],
    near_px: float | None = 14.0,
    splits: list[tuple[abstract_state.Component, np.ndarray]] | None = None,
) -> np.ndarray:
    """Return the hue-split object component at ``centroid`` in an abstract frame.

    Args:
        frame: Abstract BGR frame.
        centroid: The track's centroid in this frame.
        near_px: Maximum centroid distance to accept; None means 14 px.

    Returns:
        Boolean mask of that component (empty if none is within reach). A vanished object
        must return an EMPTY mask, never its neighbour.
    """
    return abstract_state.mask_near(
        frame, centroid, near_px if near_px is not None else 14.0, splits
    )


def hue_match(hsv: np.ndarray, hue: float, tol: float) -> np.ndarray:
    """Boolean mask of pixels whose hue is within ``tol`` of ``hue`` (circular, 0-180).

    Args:
        hsv: HSV image.
        hue: Target hue.
        tol: Tolerance.

    Returns:
        Boolean mask.
    """
    d = np.abs(hsv[..., 0].astype(np.float32) - hue)
    d = np.minimum(d, 180.0 - d)
    return d <= tol


def mover_footprint(
    track: abstract_state.Track,
    m0: np.ndarray,
    regions: list[tuple[abstract_state.Track, np.ndarray]],
    diff_first: np.ndarray,
    lab_first: np.ndarray,
    frame0: np.ndarray,
    splits0: list[tuple[abstract_state.Component, np.ndarray]],
    lab_bg: np.ndarray | None = None,
) -> np.ndarray:
    """The plate pixels that belong to a moving object, however much bigger than its disc.

    The change-blob around the abstract position is taken from a generously grown region;
    where that blob also overlaps a static object's region (an agent on its start pad), the
    two are separated by plate colour, seeded from pixels that surely belong to each.

    Args:
        track: The mover.
        m0: Its abstract mask at frame 0.
        regions: All starters' grown regions.
        diff_first: Plate-vs-background change mask.
        lab_first: The first plate in LAB, float32.
        frame0: Abstract first frame.
        splits0: Split components of frame 0.

    Returns:
        Boolean footprint.
    """
    wide = grow(m0, frac=1.6, floor_px=14)
    blob = wide & diff_first
    if lab_bg is not None:
        blob = closer_to_object(lab_first, lab_bg, blob, m0)
        blob = cv2.morphologyEx(
            blob.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
        ).astype(bool)
    # keep the piece connected to the mover's own pixels
    n, labels = cv2.connectedComponents(blob.astype(np.uint8), connectivity=8)
    own_labels = set(np.unique(labels[m0 & blob])) - {0}
    if own_labels:
        blob = np.isin(labels, list(own_labels))
    overlapping = [
        (o, reg)
        for o, reg in regions
        if o is not track and (reg & blob).any() and not _track_moves(o)
    ]
    if not overlapping:
        return blob
    seed_me = np.median(lab_first[m0 & blob].reshape(-1, 3), axis=0)
    out = blob.copy()
    for o, reg in overlapping:
        om = track_mask(frame0, o.centroids[0], splits=splits0)  # type: ignore[arg-type]
        sure_other = om & ~wide
        if not sure_other.any():
            sure_other = om & ~m0
        if not sure_other.any():
            continue
        seed_o = np.median(lab_first[sure_other].reshape(-1, 3), axis=0)
        contested = blob & reg
        px = lab_first[contested]
        mine = np.linalg.norm(px - seed_me, axis=1) <= np.linalg.norm(px - seed_o, axis=1)
        sel = np.zeros_like(blob)
        sel[contested] = mine
        out &= ~contested | sel
    # a colour split can leave specks; keep the main piece
    n, labels = cv2.connectedComponents(out.astype(np.uint8), connectivity=8)
    own_labels = set(np.unique(labels[m0 & out])) - {0}
    return np.isin(labels, list(own_labels)) if own_labels else out


def closer_to_object(
    lab_plate: np.ndarray, lab_bg: np.ndarray, candidate: np.ndarray, seed_mask: np.ndarray
) -> np.ndarray:
    """Keep candidate pixels whose plate colour is nearer the object's seed than the
    background plate's colour at the same pixel.

    "Differs from the background plate" alone leaks: a regenerated background differs
    subtly everywhere (an ice sheet re-rendered), and a mover's footprint grew to four
    times its size that way on 2026-09-06.

    Args:
        lab_plate: Plate in LAB, float32.
        lab_bg: Background plate in LAB, float32.
        candidate: Boolean mask of pixels under consideration.
        seed_mask: Pixels that surely belong to the object (the abstract mask).

    Returns:
        Boolean mask, subset of ``candidate``.
    """
    if not (seed_mask & candidate).any():
        return candidate
    sure = lab_plate[seed_mask & candidate].reshape(-1, 3).astype(np.float32)
    # a real object has several colours (a curling stone: green handle, pale granite, dark
    # rim); one median seed loses every part that happens to resemble the ground
    k = int(min(SEED_COLOURS, max(1, len(sure) // 40)))
    if k > 1:
        _, _, centres = cv2.kmeans(
            sure, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
            3, cv2.KMEANS_PP_CENTERS,
        )  # fmt: skip
    else:
        centres = np.median(sure, axis=0, keepdims=True)
    px = lab_plate[candidate]
    d_obj = np.min(np.linalg.norm(px[:, None, :] - centres[None, :, :], axis=2), axis=1)
    d_bg = np.linalg.norm(px - lab_bg[candidate], axis=1)
    out = np.zeros_like(candidate)
    out[candidate] = d_obj < d_bg
    return out


def _track_moves(track: abstract_state.Track) -> bool:
    """True when a track's centroid ever leaves its start by more than a few pixels."""
    c0 = track.centroids[0]
    if c0 is None:
        return True
    return any(c is not None and np.hypot(c[0] - c0[0], c[1] - c0[1]) > 6 for c in track.centroids)


def compose(
    plates_dir: Path,
    abstract_dir: Path,
    out_path: Path,
    fps: float | None = None,
    add_shadow: bool = False,
) -> Path:
    """Assemble the deterministic natural video.

    Args:
        plates_dir: Directory holding ``plate_first.png``, ``plate_bg.png``, ``plate_final.png``.
        abstract_dir: The abstract item dir with ``ground_truth.mp4``.
        out_path: Output mp4.
        fps: Frame rate to stamp; defaults to the abstract clip's.
        add_shadow: Add a soft contact shadow under moving sprites.

    Returns:
        ``out_path``.

    Raises:
        FileNotFoundError: If a plate is missing.
        RuntimeError: If ffmpeg fails.
    """
    first = cv2.imread(str(plates_dir / "plate_first.png"))
    bg = cv2.imread(str(plates_dir / "plate_bg.png"))
    final = cv2.imread(str(plates_dir / "plate_final.png"))
    if first is None or bg is None or final is None:
        raise FileNotFoundError(f"missing plate under {plates_dir}")

    frames, src_fps = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    h, w = frames[0].shape[:2]
    for name, img in (("first", first), ("bg", bg), ("final", final)):
        if img.shape[:2] != (h, w):
            logger.info("resizing plate_%s to %dx%d", name, w, h)
    first = cv2.resize(first, (w, h), interpolation=cv2.INTER_AREA)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_AREA)
    final = cv2.resize(final, (w, h), interpolation=cv2.INTER_AREA)

    tracks = abstract_state.track_objects(frames)
    starters = [t for t in tracks if t.present_at_start and t.centroids[0] is not None]
    appearing = [t for t in tracks if not t.present_at_start]
    splits = [abstract_state.split_components(f) for f in frames]

    # A plate object is whatever differs from the object-free background plate near where
    # the abstract clip says the object is. The abstract mask only says WHERE; the plate
    # decides the footprint -- a box-shaped robot is larger than the disc it replaced, and
    # cutting the disc out of it leaves most of the robot behind on its start pad.
    diff_first = plate_diff(first, bg)
    diff_final = plate_diff(final, bg)
    regions: list[tuple[abstract_state.Track, np.ndarray]] = []
    for t in starters:
        m0 = track_mask(frames[0], t.centroids[0], splits=splits[0])  # type: ignore[arg-type]
        regions.append((t, grow(m0)))

    # Contested pixels (an agent standing on its pad) go to the object that MOVES, else to
    # the smaller one; the other keeps only what is left.
    def _moves(t: abstract_state.Track) -> bool:
        c0 = t.centroids[0]
        return any(
            c is not None and np.hypot(c[0] - c0[0], c[1] - c0[1]) > 6
            for c in t.centroids  # type: ignore[index]
        )

    order = sorted(
        range(len(regions)), key=lambda i: (not _moves(regions[i][0]), regions[i][0].areas[0])
    )
    # Movers claim their footprints first; the union of those footprints is then inpainted
    # out of the first plate so a static object a mover stood on (the start pad) can be cut
    # clean from the same plate. Movers are pasted last, so at frame 0 they cover the fill.
    claimed = np.zeros(frames[0].shape[:2], bool)
    mover_masks: list[np.ndarray] = []
    lab_first = cv2.cvtColor(first, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_bg = cv2.cvtColor(bg, cv2.COLOR_BGR2LAB).astype(np.float32)
    for i in order:
        t, region = regions[i]
        if not _moves(t):
            continue
        m0 = track_mask(frames[0], t.centroids[0], splits=splits[0])  # type: ignore[arg-type]
        m = (
            mover_footprint(t, m0, regions, diff_first, lab_first, frames[0], splits[0], lab_bg)
            & ~claimed
        )
        claimed |= m
        mover_masks.append(m)
    mover_union = np.zeros_like(claimed)
    for m in mover_masks:
        mover_union |= m
    fill = cv2.dilate(mover_union.astype(np.uint8), np.ones((5, 5), np.uint8))
    first_clean = cv2.inpaint(first, fill, 7, cv2.INPAINT_TELEA) if fill.any() else first

    start_sprites = []
    mover_by_id = {}
    k = 0
    for i in order:
        if _moves(regions[i][0]):
            mover_by_id[regions[i][0].track_id] = mover_masks[k]
            k += 1
    for i in order:
        t, region = regions[i]
        if _moves(t):
            start_sprites.append((t, soft_mask(mover_by_id[t.track_id], pad=2), first))
        else:
            # statics: their own-coloured pixels in the first plate, mover footprint filled in
            m0 = track_mask(frames[0], t.centroids[0], splits=splits[0])  # type: ignore[arg-type]
            mask = closer_to_object(lab_first, lab_bg, region & diff_first, m0)
            mask |= fill.astype(bool) & region & grow(m0, frac=0.3, floor_px=4)
            start_sprites.append((t, soft_mask(mask & ~mover_union, pad=2), first_clean))

    final_objects = abstract_state.object_mask(frames[-1])
    out_frames: list[np.ndarray] = []
    for i, af in enumerate(frames):
        canvas = bg.copy()
        # Objects present at the start, translated along their track.
        for t, alpha, src in sorted(start_sprites, key=lambda item: _moves(item[0])):
            c = t.centroids[i]
            if c is None:
                continue
            c0 = t.centroids[0]
            assert c0 is not None
            dx, dy = int(round(c[0] - c0[0])), int(round(c[1] - c0[1]))
            if add_shadow and (dx or dy):
                shadow(canvas, alpha, dx, dy)
            paste(canvas, src, alpha, dx, dy)
        # Objects that appear during the clip: plate_final revealed under this frame's mask.
        # A growing line or a laid trail keeps its pixels in place, so the final plate is
        # sampled at zero offset; a moving overlap region (two discs sliding together) is
        # sampled at the offset from where it is now to where the final plate has it.
        for t in appearing:
            c = t.centroids[i]
            if c is None:
                continue
            m_now = track_mask(af, c, splits=splits[i])
            if not m_now.any():
                continue
            in_place = (m_now & final_objects).sum() / m_now.sum() >= 0.8
            if in_place:
                paste(canvas, final, soft_mask(grow(m_now) & diff_final, pad=2), 0, 0)
            else:
                cf = next((p for p in reversed(t.centroids) if p is not None), c)
                dx, dy = int(round(c[0] - cf[0])), int(round(c[1] - cf[1]))
                shifted = np.roll(np.roll(m_now, -dy, 0), -dx, 1)
                paste(canvas, final, soft_mask(shifted), dx, dy)
        # A track that ends is an object that vanished (collected, absorbed); nothing is
        # drawn for it afterwards. With per-hue components, a different-coloured object it
        # touched stays its own track, so no "merge" handling is needed -- and a handler that
        # painted whatever now sits at the old spot erased a passing agent on 2026-09-05.
        out_frames.append(canvas)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    rate = fps or src_fps
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{rate}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(out_path),
    ]  # fmt: skip
    proc = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in out_frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {out_path}")
    logger.info("composite -> %s (%d frames @ %.0f fps)", out_path, len(out_frames), rate)
    return out_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plates", required=True)
    parser.add_argument("--abstract", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--fps", type=float, default=None)
    parser.add_argument("--shadow", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Compose one video.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    compose(Path(args.plates), Path(args.abstract), Path(args.out), args.fps, args.shadow)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
