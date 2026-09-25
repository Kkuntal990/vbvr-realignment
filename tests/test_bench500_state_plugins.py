"""Family recovery plugins (``recovery_plugins.py``, interface doc section 2 "Family plugins").

O-24's dominoes are outlined slabs that turn red and tip onto their neighbour. The generic
recovery split O-24/00001 into 156 fragments (fill, outline, number and chroma-bleed colours of
every domino) that bound to the "TOO FAR" bracket and the caption and failed placement,
silhouette, colour and visibility on all five domains. The synthetic chain below is drawn the
way the generator draws it -- filled outline rectangle, inset fill, later dominoes on top, a
green ellipse over the fallen ones -- and goes through the real MPEG-4 encoder.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "bench500"))

import compile_plans as cp  # noqa: E402
import extract_state as es  # noqa: E402
import recovery_plugins as rp  # noqa: E402

SIZE = 256
GROUND = (242, 244, 241)
OUTLINE = (31, 33, 29)
BLUE = (39, 127, 182)
RED = (229, 74, 56)
BROWN = (135, 90, 40)
GREEN = (45, 201, 111)
SUB = 4
N_FRAMES = 36
# Outer rectangles (edge coordinates): 10 x 44 px, 2 px outline, standing on y = 200. The fifth
# stands past a gap the chain cannot bridge. At 256 px through mp4v the antialiased edges blur
# by about a pixel, hence the 1 px size and 4 degree tolerances (the 800 x 400 bench clips
# recover their 17 x 71 outer rectangles exactly and every rest angle at 73.0 degrees).
X0S = (30.0, 52.0, 74.0, 96.0, 170.0)
Y0, Y1, WIDTH, OUTLINE_PX = 156.0, 200.0, 10.0, 2.0
RED_FROM = (3, 8, 13, 18)  # the frame each falling domino turns red and starts to tip
REST_DEG = 73.0
ELLIPSE_FROM = 28


def tip_angle(i: int, f: int) -> float:
    """Ground-truth clockwise tip angle of domino ``i`` at frame ``f`` (15 degrees a frame)."""
    if i >= len(RED_FROM) or f <= RED_FROM[i]:
        return 0.0
    return min(REST_DEG, 15.0 * (f - RED_FROM[i]))


def corners(i: int, theta: float, inset: float = 0.0) -> np.ndarray:
    """Rectangle corners (edge coordinates) rotated clockwise about the bottom-left corner."""
    h = Y1 - Y0
    rel = [(inset, -inset), (WIDTH - inset, -inset), (WIDTH - inset, inset - h), (inset, inset - h)]
    c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
    return np.array([(X0S[i] + dx * c - dy * s, Y1 + dx * s + dy * c) for dx, dy in rel])


def fill(frame: np.ndarray, pts_edge: np.ndarray, rgb: tuple[int, int, int]) -> None:
    """Antialiased polygon fill of edge-coordinate points."""
    pts = np.round((pts_edge - 0.5) * (1 << SUB)).astype(np.int32)
    cv2.fillPoly(frame, [pts], rgb, cv2.LINE_AA, SUB)


def paint_domino_chain(frame: np.ndarray, f: int) -> None:
    """Ground line, five dominoes in paint order, then the stop ellipse over the fallen ones."""
    frame[:] = GROUND
    cv2.rectangle(frame, (0, 199), (SIZE - 1, 202), BROWN, -1)
    for i in range(len(X0S)):
        theta = tip_angle(i, f)
        red = i < len(RED_FROM) and f >= RED_FROM[i]
        fill(frame, corners(i, theta), OUTLINE)
        fill(frame, corners(i, theta, OUTLINE_PX), RED if red else BLUE)
    if f >= ELLIPSE_FROM:
        cv2.ellipse(frame, (95, 190), (40, 22), 0, 0, 360, GREEN, 2, cv2.LINE_AA)


def run_chain(tmp_path: Path, family: str) -> tuple[dict[str, Any], Path]:
    """Encode the chain and run the full recovery under ``family``."""
    clip = tmp_path / "chain.mp4"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"mp4v"), 16.0, (SIZE, SIZE))
    assert writer.isOpened()
    for f in range(N_FRAMES):
        frame = np.zeros((SIZE, SIZE, 3), np.uint8)
        paint_domino_chain(frame, f)
        writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    writer.release()
    out = tmp_path / "state"
    meta = {"family": family, "sample": "00000", "split": "In-Domain_50", "source": str(clip)}
    state = es.extract(lambda: es.iter_video_frames(clip), out, meta, fps=16.0)
    return state, out


def near(rgb: list[int], ref: tuple[int, int, int], tol: float = 40.0) -> bool:
    """RGB colours within ``tol``."""
    return float(np.linalg.norm(np.subtract(rgb, ref, dtype=float))) <= tol


def test_plugin_registry_is_family_scoped() -> None:
    assert es.family_plugin("O-24") is rp.domino_chain
    assert es.family_plugin("G-13") is None and es.family_plugin("") is None


def test_domino_chain_recovers_one_rigid_rect_per_colour_phase(tmp_path: Path) -> None:
    state, out = run_chain(tmp_path, "O-24")
    assert state["plugin"]["name"] == "domino_chain" and state["plugin"]["dominoes"] == 5
    plugin_tracks = [t for t in state["tracks"] if t.get("plugin")]
    # Five blue phases and four red ones, painted before every generic track.
    assert [t["id"] for t in plugin_tracks] == [f"t{i}" for i in range(9)]
    assert all(t["rigid"] and t["shape_class"] == "rect" for t in plugin_tracks)
    for t in plugin_tracks:
        assert np.allclose(t["size_px"], [WIDTH, Y1 - Y0], atol=1.0), t["size_px"]
    by_domino: dict[int, dict[str, dict[str, Any]]] = {}
    for t in plugin_tracks:
        by_domino.setdefault(t["plugin"]["domino"], {})[t["plugin"]["phase"]] = t
    for i, start in enumerate(RED_FROM):
        blue, red = by_domino[i + 1]["blue"], by_domino[i + 1]["red"]
        assert abs(red["birth"] - start) <= 1 and blue["death"] == red["birth"] - 1
        assert near(red["rgb"], RED, 1) and near(blue["rgb"], BLUE, 1)
        last = red["frames"][-1]
        assert abs(-last["angle"] - REST_DEG) <= 4.0, last["angle"]  # state angles are CCW
        truth = corners(i, REST_DEG).mean(axis=0)
        assert math.hypot(last["cx"] - truth[0], last["cy"] - truth[1]) <= 2.5
        assert {"f": red["birth"], "kind": "recolour", "tracks": [blue["id"], red["id"]]} in (
            state["events"]
        )
    assert set(by_domino[5]) == {"blue"} and by_domino[5]["blue"]["death"] == N_FRAMES - 1
    # Masks are the visible parts in paint order: no two plugin tracks share a pixel.
    with np.load(out / "masks.npz") as npz:
        bits = [np.unpackbits(npz[t["id"]], axis=-1)[..., :SIZE] for t in plugin_tracks]
    assert int(np.stack(bits).astype(np.int32).sum(axis=0).max()) == 1
    # The generic recovery never saw a domino: no blue or red fragment besides the plugin's ...
    generic = [t for t in state["tracks"] if not t.get("plugin")] + state["static_layers"]
    assert not [g for g in generic if near(g["rgb"], BLUE) or near(g["rgb"], RED)], [
        (g["id"], g["rgb"], g.get("shape_class")) for g in generic
    ]
    # ... while the annotation drawn over the fallen dominoes is still recovered whole.
    greens = [t for t in state["tracks"] if near(t["rgb"], GREEN)]
    assert greens and min(abs(t["birth"] - ELLIPSE_FROM) for t in greens) <= 1
    assert max(max(e["area"] for e in t["frames"]) for t in greens) >= 300
    assert state["roundtrip"]["pass"] is True


def test_other_families_take_the_generic_route(tmp_path: Path) -> None:
    """The same clip under another family id: no plugin, dominoes come out as colour tracks."""
    state, _out = run_chain(tmp_path, "X-0")
    assert "plugin" not in state and not [t for t in state["tracks"] if t.get("plugin")]
    assert [t for t in state["tracks"] if near(t["rgb"], RED)]


def test_plugin_size_sets_the_compiled_footprint_not_the_turning_box() -> None:
    """A tipped 10 x 44 slab's axis-aligned box is ~40 px on its short side; the block the
    engine builds must stay 10 px thick (O-24's red phases compiled 2.2x deeper than blue)."""
    frames = [
        {"f": f, "cx": 50.0, "cy": 50.0, "bbox": [30, 30, 30 + side, 70], "area": 400}
        for f, side in enumerate((10, 40, 42, 42))
    ]
    track = {"id": "t0", "rgb": list(RED), "shape_class": "rect", "rigid": True, "frames": frames}
    state = {"width": SIZE, "height": SIZE, "frames": 4, "static_layers": [], "tracks": [track]}
    median = cp.state_layers(state)[0].footprint_px  # the median box short side
    track["size_px"] = [10.0, 44.0]
    assert cp.state_layers(state)[0].footprint_px == 10.0 and median > 30.0
