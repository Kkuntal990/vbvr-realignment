"""State recovery for the bench500 Blender route (``extract_state.py``, interface doc section 2).

Every scene is a synthetic clip whose latent state is known exactly: flat colours drawn with
antialiasing, then written through the real MPEG-4 encoder and decoded again, so the recovery
sees the same codec noise, chroma bleed and edge ringing as a bench clip. The assertions are on
the contract (layers, tracks, events, masks, round trip), not on internal heuristics.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import extract_state as es  # noqa: E402

SIZE = 256
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
RED = (220, 40, 40)
BLUE = (40, 70, 210)
GREEN = (40, 170, 70)
SUB = 4  # cv2 fixed-point shift for sub-pixel antialiased drawing

Painter = Callable[[np.ndarray, int], None]


# --------------------------------------------------------------------------------------------
# synthetic clips
# --------------------------------------------------------------------------------------------


def write_clip(path: Path, painter: Painter, n_frames: int, size: int = SIZE) -> Path:
    """Render ``n_frames`` RGB frames with ``painter`` and encode them as MPEG-4.

    Args:
        path: Output ``.mp4`` path.
        painter: ``painter(frame, f)`` draws frame ``f`` in place on a white RGB canvas.
        n_frames: Frame count.
        size: Square frame side in pixels.

    Returns:
        The clip path.
    """
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 16.0, (size, size))
    assert writer.isOpened()
    for f in range(n_frames):
        frame = np.full((size, size, 3), WHITE, np.uint8)
        painter(frame, f)
        writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    writer.release()
    return path


def run_extract(tmp_path: Path, painter: Painter, n_frames: int) -> tuple[dict[str, Any], Path]:
    """Encode a scene, run the full recovery on the decoded clip and return the state.

    Args:
        tmp_path: Scratch directory.
        painter: Scene painter.
        n_frames: Frame count.

    Returns:
        The state document and the output directory.
    """
    clip = write_clip(tmp_path / "clip.mp4", painter, n_frames)
    out = tmp_path / "state"
    meta = {"family": "X-0", "sample": "00000", "split": "In-Domain_50", "source": str(clip)}
    state = es.extract(lambda: es.iter_video_frames(clip), out, meta, fps=es.video_fps(clip))
    return state, out


def colour_close(rgb: list[int], ref: tuple[int, int, int], tol: float = 30.0) -> bool:
    """True when two RGB colours are within ``tol`` (Euclidean)."""
    return float(np.linalg.norm(np.subtract(rgb, ref, dtype=float))) <= tol


def with_colour(
    items: list[dict[str, Any]], ref: tuple[int, int, int], tol: float = 30.0
) -> list[dict[str, Any]]:
    """Layers or tracks whose colour is within ``tol`` of ``ref``."""
    return [it for it in items if colour_close(it["rgb"], ref, tol)]


def disc_centre(f: int) -> tuple[float, float]:
    """Ground-truth centre of the moving disc in continuous pixel coordinates."""
    return 60.5 + 6.0 * f, 128.5


def aa_circle(frame: np.ndarray, cx: float, cy: float, r: float, rgb: tuple[int, int, int]) -> None:
    """Filled antialiased disc centred on a continuous-coordinate point."""
    s = 1 << SUB
    centre = (int(round((cx - 0.5) * s)), int(round((cy - 0.5) * s)))
    cv2.circle(frame, centre, int(round(r * s)), rgb, -1, cv2.LINE_AA, SUB)


def load_mask(out: Path, key: str) -> np.ndarray:
    """Unpack one ``masks.npz`` entry to a ``(frames, H, W)`` bool array."""
    with np.load(out / "masks.npz") as npz:
        packed = npz[key]
    return np.unpackbits(packed, axis=-1)[..., :SIZE].astype(bool)


# --------------------------------------------------------------------------------------------
# full recovery on encoded clips
# --------------------------------------------------------------------------------------------


def paint_static_and_disc(frame: np.ndarray, f: int) -> None:
    """Static black rect + static blue square + a red disc moving right."""
    cv2.rectangle(frame, (24, 24), (95, 71), BLACK, -1)
    cv2.rectangle(frame, (180, 180), (229, 229), BLUE, -1)
    aa_circle(frame, *disc_centre(f), 14.0, RED)


def test_static_layers_and_moving_rigid_disc(tmp_path: Path) -> None:
    """Static shapes become layers; the disc becomes one rigid track that follows the truth."""
    n = 20
    state, out = run_extract(tmp_path, paint_static_and_disc, n)

    assert state["schema"] == es.SCHEMA
    assert (state["width"], state["height"], state["frames"]) == (SIZE, SIZE, n)
    assert colour_close(state["background"]["rgb"], WHITE, 12)
    assert (out / "state.json").exists() and (out / "roundtrip.png").exists()
    assert json.loads((out / "state.json").read_text())["frames"] == n

    rects = with_colour(state["static_layers"], BLACK)
    squares = with_colour(state["static_layers"], BLUE)
    assert len(rects) == 1 and rects[0]["shape_class"] == "rect"
    assert len(squares) == 1 and squares[0]["shape_class"] == "square"
    x0, y0, x1, y1 = rects[0]["bbox"]
    assert abs(x0 - 24) <= 1 and abs(y0 - 24) <= 1 and abs(x1 - 95) <= 1 and abs(y1 - 71) <= 1
    assert abs(rects[0]["area"] - 72 * 48) <= 0.03 * 72 * 48
    assert not with_colour(state["static_layers"], RED), "the moving disc leaked into a layer"

    discs = with_colour(state["tracks"], RED)
    assert len(discs) == 1
    disc = discs[0]
    assert disc["shape_class"] == "disc" and disc["rigid"] is True
    assert (disc["birth"], disc["death"]) == (0, n - 1)
    assert [e["f"] for e in disc["frames"]] == list(range(n))
    for e in disc["frames"]:
        gx, gy = disc_centre(e["f"])
        assert abs(e["cx"] - gx) <= 1.0 and abs(e["cy"] - gy) <= 1.0, e["f"]
        assert abs(e["area"] - math.pi * 14.0**2) <= 0.12 * math.pi * 14.0**2
    assert all(not colour_close(t["rgb"], RED) for t in state["tracks"] if t is not disc)

    mask = load_mask(out, disc["mask_key"])
    assert mask.shape == (n, SIZE, SIZE)
    assert [int(m.sum()) for m in mask] == [e["area"] for e in disc["frames"]]
    static = load_mask(out, rects[0]["mask_key"])
    assert static.shape == (1, SIZE, SIZE) and int(static.sum()) == rects[0]["area"]

    rt = state["roundtrip"]
    assert rt["pass"] is True
    assert rt["min_iou"] >= 0.95 and rt["mean_iou"] >= 0.97
    assert rt["mean_abs_err"] < 6.0


def paint_appear_vanish_recolour(frame: np.ndarray, f: int) -> None:
    """A green square present on frames 6-13 and a fixed square that turns red to blue at 10."""
    if 6 <= f <= 13:
        cv2.rectangle(frame, (150, 40), (189, 79), GREEN, -1)
    cv2.rectangle(frame, (40, 150), (89, 199), RED if f < 10 else BLUE, -1)


def test_appear_vanish_and_recolour(tmp_path: Path) -> None:
    """Births and deaths are recorded as events; a recolour stays one track."""
    n = 20
    state, _out = run_extract(tmp_path, paint_appear_vanish_recolour, n)
    tracks = {t["id"]: t for t in state["tracks"]}
    events = state["events"]

    greens = with_colour(state["tracks"], GREEN)
    assert len(greens) == 1
    green = greens[0]
    assert (green["birth"], green["death"]) == (6, 13)
    assert green["shape_class"] == "square"
    assert {"f": 6, "kind": "appear", "tracks": [green["id"]]} in events
    assert {"f": 14, "kind": "vanish", "tracks": [green["id"]]} in events
    assert not with_colour(state["static_layers"], GREEN)

    changing = [
        t for t in state["tracks"] if abs(t["frames"][0]["cx"] - 65.0) < 2 and t is not green
    ]
    assert len(changing) == 1, [(t["id"], t["rgb"], t["birth"], t["death"]) for t in changing]
    sq = changing[0]
    assert (sq["birth"], sq["death"]) == (0, n - 1)
    by_f = {e["f"]: e for e in sq["frames"]}
    assert colour_close(by_f[9]["rgb"], RED) and colour_close(by_f[10]["rgb"], BLUE)
    assert {"f": 10, "kind": "recolour", "tracks": [sq["id"]]} in events
    assert set(tracks) == {green["id"], sq["id"]}
    assert state["roundtrip"]["pass"] is True
    assert state["roundtrip"]["min_iou"] >= 0.95


def paint_occluder(frame: np.ndarray, f: int) -> None:
    """A static blue square and a same-size green square sliding over it (aligned at f=6)."""
    cv2.rectangle(frame, (100, 100), (139, 139), BLUE, -1)
    x = 40 + 10 * f
    cv2.rectangle(frame, (x, 100), (x + 39, 139), GREEN, -1)


def test_sliding_occluder_does_not_demote_static(tmp_path: Path) -> None:
    """A same-size mover passing exactly over a static square is occlusion, not a recolour."""
    state, _out = run_extract(tmp_path, paint_occluder, 14)
    blues = with_colour(state["static_layers"], BLUE)
    assert len(blues) == 1 and blues[0]["bbox"] == [100, 100, 139, 139]
    greens = with_colour(state["tracks"], GREEN)
    assert len(greens) == 1 and (greens[0]["birth"], greens[0]["death"]) == (0, 13)
    assert not [e for e in state["events"] if e["kind"] == "recolour"]
    assert state["roundtrip"]["pass"] is True


def paint_thin_grid(frame: np.ndarray, f: int) -> None:
    """A 9x9 grid of 1 px antialiased dark lines with a dot moving along one cell row."""
    for i in range(9):
        p = 28 + 25 * i
        cv2.line(frame, (p, 28), (p, 228), BLACK, 1, cv2.LINE_AA)
        cv2.line(frame, (28, p), (228, p), BLACK, 1, cv2.LINE_AA)
    aa_circle(frame, 40.5 + 25.0 * (f // 4), 115.5, 7.0, RED)


def test_thin_antialiased_grid(tmp_path: Path) -> None:
    """A 1 px grid is one static grid layer with its segments, not a cloud of edge colours."""
    state, _out = run_extract(tmp_path, paint_thin_grid, 24)
    grids = with_colour(state["static_layers"], BLACK, 60)
    assert grids, [(s["rgb"], s["shape_class"]) for s in state["static_layers"]]
    main = max(grids, key=lambda s: s["area"])
    assert main["shape_class"] == "grid"
    assert main["thickness_px"] <= 3.0
    assert main["area"] >= 0.8 * 18 * 201
    assert len(main["segments"]) >= 18
    # antialiasing must not produce extra grey palette entries between the lines and the ground
    assert len(state["palette"]) <= 4, [p["rgb"] for p in state["palette"]]
    reds = with_colour(state["tracks"], RED)
    assert len(reds) == 1 and reds[0]["birth"] == 0 and reds[0]["death"] == 23
    assert state["roundtrip"]["pass"] is True


def paint_glyphs(frame: np.ndarray, f: int) -> None:
    """Static printed labels plus a label that changes digit halfway through."""
    cv2.putText(frame, "A3 B7", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BLACK, 1, cv2.LINE_AA)
    cv2.putText(frame, "K=2", (30, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BLACK, 1, cv2.LINE_AA)
    digit = "4" if f < 8 else "9"
    cv2.putText(frame, digit, (160, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, BLUE, 2, cv2.LINE_AA)


def test_text_like_glyphs(tmp_path: Path) -> None:
    """Printed glyphs are classified as text and survive the round trip."""
    state, _out = run_extract(tmp_path, paint_glyphs, 16)
    labels = with_colour(state["static_layers"], BLACK, 60)
    assert labels
    text_area = sum(s["area"] for s in labels if s["shape_class"] == "text")
    assert text_area >= 0.8 * sum(s["area"] for s in labels)
    bx0 = min(s["bbox"][0] for s in labels)
    by1 = max(s["bbox"][3] for s in labels)
    assert 26 <= bx0 <= 34 and 115 <= by1 <= 124
    assert with_colour(state["tracks"], BLUE), "the changing digit must be dynamic"
    assert state["roundtrip"]["pass"] is True


# --------------------------------------------------------------------------------------------
# round-trip threshold
# --------------------------------------------------------------------------------------------


def exact_scene(
    n: int,
) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]], list[dict[str, Any]]]:
    """A label clip with its exact state: static 10x10 square and a 12x12 square moving right.

    Returns:
        Labels ``(n, 64, 96)``, palette, static layers, tracks.
    """
    palette = np.array([WHITE, BLACK, RED], np.float32)
    labels = np.zeros((n, 64, 96), np.uint8)
    labels[:, 5:15, 5:15] = 1
    frames = []
    for f in range(n):
        x0 = 20 + f
        labels[f, 30:42, x0 : x0 + 12] = 2
        poly = [[x0, 30], [x0 + 11, 30], [x0 + 11, 41], [x0, 41]]
        frames.append({"f": f, "bbox": [x0, 30, x0 + 11, 41], "polygon": poly})
    static = [
        {
            "palette_id": 1,
            "bbox": [5, 5, 14, 14],
            "polygons": [[[5, 5], [14, 5], [14, 14], [5, 14]]],
            "holes": [],
        }
    ]
    tracks = [{"palette_id": 2, "frames": frames}]
    return labels, palette, static, tracks


def roundtrip_of(
    labels: np.ndarray,
    palette: np.ndarray,
    static: list[dict[str, Any]],
    tracks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run ``roundtrip`` on a label clip rendered to RGB."""
    rgb = np.clip(np.round(palette), 0, 255).astype(np.uint8)[labels]
    rt, _img = es.roundtrip(
        lambda: iter(rgb), labels, palette, 0, static, tracks, labels.shape[1:], len(labels)
    )
    return rt


def test_roundtrip_exact_state_is_perfect() -> None:
    """An exact state re-rasterises to the clip: IoU 1 and zero colour error."""
    labels, palette, static, tracks = exact_scene(8)
    rt = roundtrip_of(labels, palette, static, tracks)
    assert rt["mean_iou"] == 1.0 and rt["min_iou"] == 1.0 and rt["pass"] is True
    assert rt["dynamic_mean_iou"] == 1.0 and rt["mean_abs_err"] == 0.0


def test_roundtrip_fails_on_one_bad_frame() -> None:
    """A track missing from one frame fails ``min_iou`` even though the mean stays high."""
    labels, palette, static, tracks = exact_scene(40)
    tracks[0]["frames"] = [e for e in tracks[0]["frames"] if e["f"] != 17]
    rt = roundtrip_of(labels, palette, static, tracks)
    assert rt["worst_frame"] == 17
    assert rt["min_iou"] == pytest.approx(100 / 244, abs=1e-3)
    assert rt["mean_iou"] >= es.PASS_MEAN_IOU
    assert rt["pass"] is False


def test_roundtrip_fails_on_mean_below_threshold() -> None:
    """A state that is uniformly 10 % short passes ``min_iou`` but fails ``mean_iou``."""
    labels, palette, static, tracks = exact_scene(8)
    labels[:, 30:42, :] = 0
    tracks = []
    labels[:, 5:15, 5:15] = 1
    static[0]["bbox"] = [5, 5, 13, 14]
    static[0]["polygons"] = [[[5, 5], [13, 5], [13, 14], [5, 14]]]
    rt = roundtrip_of(labels, palette, static, tracks)
    assert rt["min_iou"] == pytest.approx(0.9, abs=1e-3)
    assert es.PASS_MIN_IOU <= rt["min_iou"] < es.PASS_MEAN_IOU
    assert rt["pass"] is False


def test_extract_state_cli_single_clip(tmp_path: Path) -> None:
    """The ``--clip`` CLI (the run_shard contract) writes state.json and masks.npz into --out."""
    clip_dir = tmp_path / "Out-of-Domain_50" / "X-9_synthetic_data-generator" / "00003"
    clip_dir.mkdir(parents=True)
    clip = write_clip(clip_dir / "ground_truth.mp4", paint_static_and_disc, 6)
    out = tmp_path / "out"
    assert es.main(["--clip", str(clip), "--out", str(out)]) == 0
    state = json.loads((out / "state.json").read_text())
    assert (state["family"], state["sample"], state["split"]) == (
        "X-9",
        "00003",
        "Out-of-Domain_50",
    )
    assert state["source_sha256"] == es.sha256_file(clip)
    assert (out / "masks.npz").exists()
    # reuse without --overwrite leaves the file untouched
    mtime = (out / "state.json").stat().st_mtime_ns
    assert es.main(["--clip", str(clip), "--out", str(out)]) == 0
    assert (out / "state.json").stat().st_mtime_ns == mtime


def test_collapse_fades_terminates_on_mutual_intermediates() -> None:
    """Two flickering intermediates that name each other as nearer end fold to their far ends.

    Regression: the fold-chain walk looped forever on O-47/00000 once both were folded.
    """
    palette = np.array(
        [WHITE, (0, 0, 0), (200, 0, 0), (60, 10, 0), (100, 10, 0)], np.float32
    )  # g1=3 sits nearer g2 on black-g2, g2=4 sits nearer g1 on red-g1
    labels = np.zeros((8, 8, 8), np.uint8)
    labels[:, :, :2] = 1
    labels[:, :, 6:] = 2
    labels[:, :, 3] = 1  # each intermediate flickers on a pixel held by one of its ends
    labels[:, :, 4] = 2
    for t in range(8):
        labels[t, t % 8, 3] = 3
        labels[t, (t + 4) % 8, 4] = 4
    new_pal, diag = es.collapse_fades(labels, palette, es.ExtractConfig())
    assert diag["folded_fades"] == 2
    assert new_pal.tolist() == palette[:3].tolist()
    assert set(np.unique(labels).tolist()) <= {0, 1, 2}
    assert labels[0, 0, 3] == 1 and labels[0, 4, 4] == 2


def test_collapse_fades_keeps_a_hopping_object_on_a_mixing_line() -> None:
    """A solid disc that jumps a cell per frame renews its pixels like a fade but is kept.

    Regression: G-13/00000's orange agent (252,164,0) lies 0.6 RGB from the yellow-red line
    and hops every 1-2 frames (mean run 2.6), so it was folded into yellow; the plan then
    painted the agent as a yellow decal. Its onsets come from the white ground, not from
    yellow or red.
    """
    palette = np.array([WHITE, (253, 254, 0), (251, 0, 0), (252, 164, 0)], np.float32)
    labels = np.zeros((8, 40, 40), np.uint8)
    labels[:, 2:8, 2:8] = 1  # a yellow cell
    labels[:, 30:36, 30:36] = 2  # a red cell
    for t in range(8):
        x = 10 + 3 * t  # the agent moves a whole body width per frame across white ground
        labels[t, 12:15, x : x + 3] = 3
    before = labels.copy()
    new_pal, diag = es.collapse_fades(labels, palette, es.ExtractConfig())
    assert diag["folded_fades"] == 0
    assert new_pal.tolist() == palette.tolist()
    assert np.array_equal(labels, before)


def test_fade_greys_fold_into_their_line_end_not_an_unrelated_colour() -> None:
    """G-223/00003: a ring fading in over white snapped its greys to the green and pink segments.

    46 fade frames became 37 phantom green/pink tracks bound to the answer lines. A grey on the
    white-black line whose nearest palette colour is an unrelated hue takes the nearer line end;
    a mix whose nearest colour shares its chroma (a pink bin nearest a darker red) keeps it.
    """
    cfg = es.ExtractConfig()
    palette = np.array(
        [
            [251, 253, 250],  # background
            [46, 201, 110],  # green segment
            [220, 163, 219],  # pink segment
            [0, 2, 0],  # the ring's final black
        ],
        dtype=np.float32,
    )
    bins = np.array(
        [
            [120, 120, 120],  # mid grey: nearest green (110 RGB), on white-black
            [205, 205, 205],  # pale grey: nearest pink (47 RGB), on white-black
            [60, 60, 60],  # dark grey
            [46, 201, 110],  # a palette colour itself
        ],
        dtype=np.float32,
    )
    near, _ = es.nearest_colour(bins, palette)
    assert near.tolist()[:2] == [1, 2]  # the old snapping
    assert es.palette_lut(bins, palette, cfg).tolist() == [3, 0, 3, 1]
    reds = np.array([[251, 253, 250], [199, 4, 8], [252, 0, 0]], dtype=np.float32)
    pink = np.array([[250, 120, 120]], dtype=np.float32)  # on white-red, nearest the dark red
    assert es.nearest_colour(pink, reds)[0].tolist() == [1]
    assert es.palette_lut(pink, reds, cfg).tolist() == [1]  # same chroma: unchanged


def paint_agent_collects_key(frame: np.ndarray, f: int) -> None:
    """A blue key sits still; a green agent of the same size jumps onto it at f=8 and leaves."""
    if f < 8:
        cv2.rectangle(frame, (150, 100), (181, 131), BLUE, -1)
        x = 30 + 12 * f  # approaches from the left, last seen 40 px short of the key
        cv2.rectangle(frame, (x, 100), (x + 31, 131), GREEN, -1)
    else:
        x = 150 + 8 * (f - 8)  # lands exactly on the key, then carries on to the right
        cv2.rectangle(frame, (x, 100), (x + 31, 131), GREEN, -1)


def test_arriving_same_colour_object_is_not_a_recolour_of_what_it_covers(tmp_path: Path) -> None:
    """G-45/00004: the agent jumping onto the key it collects became the key's track recoloured,
    so the key's place showed a green puck for the whole approach."""
    state, _out = run_extract(tmp_path, paint_agent_collects_key, 12)
    greens = with_colour(state["tracks"], GREEN)
    assert len(greens) == 1 and (greens[0]["birth"], greens[0]["death"]) == (0, 11), [
        (t["id"], t["rgb"], t["birth"], t["death"]) for t in state["tracks"]
    ]
    blues = with_colour(state["tracks"], BLUE)
    assert len(blues) == 1 and blues[0]["death"] == 7
    assert not [e for e in state["events"] if e["kind"] == "recolour"]


def test_collapse_fades_folds_a_long_held_grey_whose_pixels_keep_sliding() -> None:
    """G-223/00001: a slow dissolve holds one mid grey for ~15 frames per pixel.

    Its mean run is far above ``fade_max_run``, so only the luma drift of the held pixels tells
    the dissolve step (every held pixel darkens each frame) from a solid grey element (none do).
    """
    palette = np.array([WHITE, (0, 2, 0), (100, 102, 100)], np.float32)
    labels = np.zeros((20, 30, 30), np.uint8)
    labels[4:16, 10:20, 10:20] = 2  # the fading ring holds the grey for 12 frames
    labels[16:, 10:20, 10:20] = 1  # then reaches its black
    held = labels.copy()
    new_pal, diag = es.collapse_fades(labels, palette, es.ExtractConfig())
    assert diag["folded_fades"] == 0 and np.array_equal(labels, held)  # long runs alone: kept
    drift = np.array([0.0, 0.0, 0.93])
    new_pal, diag = es.collapse_fades(labels, palette, es.ExtractConfig(), drift=drift)
    assert diag["folded_fades"] == 1
    assert new_pal.tolist() == palette[:2].tolist()
    assert set(np.unique(labels[4:16, 10:20, 10:20]).tolist()) == {1}  # nearer end: the black
    solid = held.copy()
    new_pal, diag = es.collapse_fades(solid, palette, es.ExtractConfig(), drift=np.zeros(3))
    assert diag["folded_fades"] == 0 and np.array_equal(solid, held)  # a solid grey stays


def paint_slow_ring_fade(frame: np.ndarray, f: int) -> None:
    """A static red bar, and a ring fading from the ground to near-black over frames 4-40."""
    cv2.rectangle(frame, (20, 20), (60, 26), RED, -1)
    level = int(round(255 * (1.0 - min(max(f - 4, 0), 36) / 36.0)))
    if f >= 4:
        cv2.circle(frame, (150, 150), 50, (level, level, level), 6, cv2.LINE_AA)


def test_slow_ring_fade_is_one_dark_ring_not_grey_fragments(tmp_path: Path) -> None:
    """The G-223 answer ring: no mid-grey palette entry, no grey tracks, one dark ring."""
    state, _out = run_extract(tmp_path, paint_slow_ring_fade, 48)
    greys = [p["rgb"] for p in state["palette"] if 40 < max(p["rgb"]) < 215]
    assert not greys, [p["rgb"] for p in state["palette"]]
    dark = [t for t in state["tracks"] if max(t["rgb"]) < 60]
    assert dark and len(state["tracks"]) <= 4, [
        (t["rgb"], t["shape_class"], t["birth"], t["death"]) for t in state["tracks"]
    ]
    ring = max(dark, key=lambda t: len(t["frames"]))
    assert ring["death"] == 47 and 12 <= ring["birth"] <= 30
    assert state["roundtrip"]["pass"] is True


def paint_light_lattice_with_glyph(frame: np.ndarray, f: int) -> None:
    """G-13: a light-grey 1 px lattice, a yellow cell with a small black glyph, an orange hopper."""
    for i in range(6):
        p = 3 + 50 * i
        frame[:, p] = (196, 203, 196)
        frame[p, :] = (196, 203, 196)
    cv2.rectangle(frame, (54, 54), (102, 102), (253, 254, 0), -1)
    cv2.putText(frame, "1", (70, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (7, 5, 4), 2, cv2.LINE_AA)
    x = 128 + 50 * ((f // 3) % 2)
    aa_circle(frame, x + 0.5, 178.5, 16.0, (252, 164, 0))


def test_light_lattice_is_not_absorbed_as_a_dark_glyph_antialias(tmp_path: Path) -> None:
    """G-13's 1 px grey grid sits on the ground-to-black line of its digits.

    The black digits' mixing box "explained" every lattice pixel as their antialias, so the grid
    never entered the palette (no grid layer, nothing to build); the lattice outnumbers the
    digits' own pixels ~80x, which no antialias fringe does.
    """
    state, _out = run_extract(tmp_path, paint_light_lattice_with_glyph, 12)
    greys = [p["rgb"] for p in state["palette"] if colour_close(p["rgb"], (196, 203, 196), 20)]
    assert greys, [p["rgb"] for p in state["palette"]]
    lattice = with_colour(state["static_layers"], (196, 203, 196), 20)
    assert lattice and max(s["area"] for s in lattice) >= 1500
    assert with_colour(state["static_layers"], (7, 5, 4), 40)  # the glyph is still its own layer
    oranges = with_colour(state["tracks"], (252, 164, 0), 30)
    assert oranges and max(len(t["frames"]) for t in oranges) >= 11


def test_drifting_greys_of_one_fade_all_land_on_kept_ends() -> None:
    """O-45/00004: three greys of one dissolve named each other as nearer ends and stayed.

    Each grey lies on the line between its neighbours, so without re-aiming at kept colours the
    fold chains revisit and leave greys unfolded (tracks 70 -> 114); every grey must reach the
    ground or the black.
    """
    greys = [(180, 184, 180), (120, 124, 120), (60, 64, 60)]  # collinear, just off white-black
    palette = np.array([(251, 254, 251), (0, 2, 0), *greys], np.float32)
    labels = np.zeros((24, 20, 20), np.uint8)
    for step, colour in enumerate((2, 3, 4)):  # the digit darkens through the greys, 5 frames each
        labels[2 + 5 * step : 7 + 5 * step, 5:15, 5:15] = colour
    labels[17:, 5:15, 5:15] = 1
    drift = np.array([0.0, 0.0, 0.9, 0.9, 0.9])
    new_pal, diag = es.collapse_fades(labels, palette, es.ExtractConfig(), drift=drift)
    assert new_pal.tolist() == palette[:2].tolist(), new_pal.tolist()
    assert diag["folded_fades"] == 3
    assert set(np.unique(labels).tolist()) == {0, 1}
    assert (labels[2:7, 5:15, 5:15] == 0).all()  # the pale grey takes the ground
    assert (labels[12:17, 5:15, 5:15] == 1).all()  # the dark grey takes the black
