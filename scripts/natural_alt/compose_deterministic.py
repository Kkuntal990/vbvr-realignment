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
    frame: np.ndarray, centroid: tuple[float, float], near_px: float | None = 12.0
) -> np.ndarray:
    """Return the object-mask component at ``centroid`` in an abstract frame.

    Args:
        frame: Abstract BGR frame.
        centroid: A point inside, or very near, the wanted component.
        near_px: If the point is not on a component, accept the nearest one only within this
            many pixels; None accepts the nearest at any distance. A vanished object must
            return an EMPTY mask, never its neighbour -- returning the neighbour is how the
            O-15 ball was painted over with background on 2026-09-05.

    Returns:
        Boolean mask of that component (empty if none qualifies).
    """
    m = abstract_state.object_mask(frame)
    n, labels = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
    x, y = int(round(centroid[0])), int(round(centroid[1]))
    h, w = m.shape
    x, y = min(max(x, 0), w - 1), min(max(y, 0), h - 1)
    lab = labels[y, x]
    if lab == 0:
        ys, xs = np.nonzero(m)
        if len(xs) == 0:
            return np.zeros_like(m)
        d2 = (xs - x) ** 2 + (ys - y) ** 2
        k = int(np.argmin(d2))
        if near_px is not None and d2[k] > near_px**2:
            return np.zeros_like(m)
        lab = labels[ys[k], xs[k]]
    return labels == lab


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

    # Sprites for objects present at the start: plate_first under their frame-0 mask.
    start_sprites = []
    hsv0 = cv2.cvtColor(frames[0], cv2.COLOR_BGR2HSV)
    for t in starters:
        m0 = track_mask(frames[0], t.centroids[0])  # type: ignore[arg-type]
        # Restrict the sprite to the track's own hue: an annotation arrow touching the ball,
        # or an agent standing on its start pad, is a different hue and must not travel.
        start_sprites.append((t, soft_mask(m0 & hue_match(hsv0, t.hue, HUE_TOL))))

    final_objects = abstract_state.object_mask(frames[-1])
    out_frames: list[np.ndarray] = []
    for i, af in enumerate(frames):
        canvas = bg.copy()
        # Objects present at the start, translated along their track.
        for t, alpha in start_sprites:
            c = t.centroids[i]
            if c is None:
                continue
            c0 = t.centroids[0]
            assert c0 is not None
            dx, dy = int(round(c[0] - c0[0])), int(round(c[1] - c0[1]))
            if add_shadow and (dx or dy):
                shadow(canvas, alpha, dx, dy)
            paste(canvas, first, alpha, dx, dy)
        # Objects that appear during the clip: plate_final revealed under this frame's mask.
        # A growing line or a laid trail keeps its pixels in place, so the final plate is
        # sampled at zero offset; a moving overlap region (two discs sliding together) is
        # sampled at the offset from where it is now to where the final plate has it.
        for t in appearing:
            c = t.centroids[i]
            if c is None:
                continue
            m_now = track_mask(af, c)
            if not m_now.any():
                continue
            in_place = (m_now & final_objects).sum() / m_now.sum() >= 0.8
            if in_place:
                paste(canvas, final, soft_mask(m_now), 0, 0)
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
