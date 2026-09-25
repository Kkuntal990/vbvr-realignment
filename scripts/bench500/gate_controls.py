#!/usr/bin/env python3
"""Positive and negative controls for ``gate_render.py``.

Two jobs:

1. **Synthetic render units.** ``build_fixture`` writes a complete, mutually consistent unit
   under an output root — ``state/<F>/<S>/{state.json,masks.npz}``, ``plans/<F>/<S>/<d>.json``,
   ``renders/<F>/<S>/<d>/{video.mp4,idpass.npz,render.json}`` and a bench-layout abstract clip —
   drawn with a textured ground, soft shadows, shading, a specular highlight and a real
   perspective camera, so the gates see the same kinds of nuisance a Blender render has.
   The camera maths here is written independently of the gate's.
2. **Corruptions.** ``corrupt_render`` turns any render dir (synthetic or a real Blender
   render) into a copy carrying exactly one defect. Each defect must fail exactly the gate
   meant to catch it, and the clean control must pass all of them.

Example:
    python scripts/bench500/gate_controls.py --synthetic /tmp/b500-controls
    python scripts/bench500/gate_controls.py --root outputs/bench500-blender --unit O-27/00000/0 \
        --out /tmp/b500-controls-o27
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_render as gr  # noqa: E402

logger = logging.getLogger(__name__)

CONTROL_EXPECTATIONS: dict[str, set[str]] = {
    "clean": set(),
    "displaced": {"placement"},
    "missing": {"presence"},
    "recoloured": {"colour"},
    "frame_count": {"format"},
    "black_frame": {"technical"},
    "flicker": {"stability"},
    "invisible": {"visibility"},
    "faint_mark": {"visibility"},
    # real-v2 rows (SPEC §4.4; implemented in gate_controls_real.py). ``model:`` rows need a
    # plan with a model binding, ``shadow_ring`` a tall ``proc:`` solid; on any other plan
    # they are skipped as uninformative, like ``faint_mark`` without a mark.
    "model_missing": {"presence"},
    "model_shrunk": {"embodiment"},
    "model_offset": {"embodiment"},
    "footprint_offset": {"placement", "embodiment"},
    "body_recoloured": {"colour"},
    "trim_recoloured": set(),  # negative: colour reads the material channel only
    "invisible_body": {"visibility"},
    "shadow_only": set(),  # negative: the body test excludes the model's own shadow
    "unplanned_occluder": {"embodiment"},
    "licence_stripped": {"asset_provenance"},
    "shadow_ring": set(),  # negative, proc: row: a darkened cast shadow is not invisibility
    # ---- v3 rows (GATE-ADAPTATION §6). They need --v3 AND a v2 plan; on anything else they are
    # skipped as uninformative. The first three are the ones that PROVE the change did what it
    # claims: the colour read moved off beauty pixels, and a declared bar is a bar.
    "specular_blowout": set(),  # negative: a highlight is not a wrong colour (albedo read)
    "albedo_recoloured": {"colour"},  # the pair: the read really is on the albedo
    "warm_key": set(),  # negative: a 3200 K key is lighting, and lighting is not a defect
    "moulding_body": set(),  # negative: an honest handle, honestly declared, passes
    "moulding_overclaimed": {"silhouette", "embodiment"},  # a declared bar waves nothing through
    "detached_part": {"identity"},  # one gated pass must be ONE object
}
V1_CONTROLS = (
    "clean",
    "displaced",
    "missing",
    "recoloured",
    "frame_count",
    "black_frame",
    "flicker",
    "invisible",
    "faint_mark",
)
# Rows whose EXPECTATION changes under v3, because the instrument changed and not because a bar
# was loosened. ``model_offset`` / ``footprint_offset`` / ``unplanned_occluder`` move the rendered
# body away from the geometry that describes it; v2 could only see that through ``embodiment``
# (its placement read compares the geometry to the plan, and the geometry is untouched), while
# v3's second placement read compares the ID pass to the PREDICTED rendered centroid and sees it
# directly. ``unplanned_occluder`` additionally changes the body's outline, which the appearance
# report now measures against the declared footprint.
CONTROL_EXPECTATIONS_V3: dict[str, set[str]] = {
    "model_offset": {"embodiment", "placement"},
    # NOTE the fixture: ``unplanned_occluder`` paints the occluder in ANOTHER BOUND PASS's
    # colour and gives it that pass's ID cells, so that pass really does become two objects
    # standing in two places. identity and placement failing on it is the correct reading, not
    # an over-trigger. (Its placement failure is not new: the v2 matrix shows it too -- one of
    # two pre-existing v2-control defects this work surfaced by running the matrix at all.)
    "unplanned_occluder": {"embodiment", "silhouette", "placement", "identity"},
    # A part 8 cells off the body changes the body's outline as well as its identity; the
    # silhouette read is a REPORT under v3, so it says so without vetoing.
    "detached_part": {"identity", "silhouette"},
}
V3_CONTROLS = (
    "specular_blowout",
    "albedo_recoloured",
    "warm_key",
    "moulding_body",
    "moulding_overclaimed",
    "detached_part",
)
V2_CONTROLS = tuple(
    k for k in CONTROL_EXPECTATIONS if k not in V1_CONTROLS and k not in V3_CONTROLS
)
# Gates a row may ALSO fail without being wrong: ``invisible_body`` paints the body in the
# ground's colour, so on a chromatic ground the hue is gone too (SPEC §4.4: "colour if
# achromatic ground; else attribution only").
CONTROL_ALLOWED_EXTRA: dict[str, set[str]] = {"invisible_body": {"colour"}}

# Share of the ink's chroma the faint_mark control keeps (hue kept, lightness is the ground's).
FAINT_MARK_CHROMA = 0.3
SYN_FAMILY = "SYN-1"
SYN_SAMPLE = "00000"
SYN_GENERATOR = "SYN-1_synthetic_gate_control_data-generator"
SYN_SPLIT = "In-Domain_50"


@dataclass
class SyntheticSpec:
    """Geometry of the synthetic unit."""

    width: int = 320
    height: int = 240
    frames: int = 30
    fps: float = 16.0
    camera_distance: float = 20.0
    view: str = "top_down"
    tilt_deg: float = 0.0
    camera_encoding: str = "engine"
    ray_compensated: bool = False
    mark: bool = False  # add a thin red answer ring painted on the ground (static layer s1)
    # How many thin answer rings (s1..sN, pass 4..4+N-1). ``mark=True`` means one; set ``marks``
    # to carry several, which is what the compounding arithmetic needs: ``aggregate`` FAILs a
    # gate if ANY layer fails and the verdict is PASS only if every gate passes, so a candidate's
    # pass probability is the PRODUCT over its marks and the bar each mark must clear is
    # ``target ** (1 / marks)`` (GATE-ADAPTATION §4). With one mark the harness cannot see that
    # at all.
    marks: int = 0

    @property
    def n_marks(self) -> int:
        """Number of answer rings the fixture carries (``mark`` is ``marks = 1``)."""
        return max(int(self.marks), 1 if self.mark else 0)

    # real-v2 unit: proc:hockey_puck mover (D16 body test), model:syn_crate target, geometry /
    # material passes and descriptors (gate_controls_real.py)
    real_v2: bool = False


def synthetic_camera(spec: SyntheticSpec) -> tuple[np.ndarray, np.ndarray, float]:
    """Look-at pinhole for the synthetic unit, derived in OpenCV axes (x right, y down, z fwd).

    Args:
        spec: Geometry; ``tilt_deg`` tilts the camera off the plane normal.

    Returns:
        ``(centre, rows, focal_px)`` where ``rows`` stacks the right, down and forward axes.
    """
    t = math.radians(spec.tilt_deg)
    dist = spec.camera_distance
    if spec.view == "side":
        centre = np.array([0.0, -dist * math.cos(t), dist * math.sin(t)])
        up = np.array([0.0, 0.0, 1.0])
    else:
        centre = np.array([0.0, -dist * math.sin(t), dist * math.cos(t)])
        up = np.array([0.0, 1.0, 0.0])
    fwd = -centre / np.linalg.norm(centre)
    right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    k = gr.WORLD_SIDE / max(spec.width, spec.height)
    return centre, np.stack([right, down, fwd]), dist / k


# --------------------------------------------------------------------------------------------
# video io
# --------------------------------------------------------------------------------------------


def write_video(
    path: Path, frames: Iterable[np.ndarray], fps: float, width: int, height: int
) -> None:
    """Encode BGR frames as H.264 yuv420p (ffmpeg) or MPEG-4 (OpenCV fallback).

    Args:
        path: Output ``.mp4``.
        frames: Iterable of ``(height, width, 3)`` uint8 BGR frames.
        fps: Frame rate.
        width: Frame width.
        height: Frame height.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    exe = shutil.which("ffmpeg")
    if exe is not None:
        cmd = [
            exe,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{width}x{height}",
            "-r",
            f"{fps}",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "12",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for frame in frames:
                proc.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
        finally:
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"ffmpeg failed writing {path}")
        return
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    for frame in frames:
        writer.write(frame)
    writer.release()


def save_diffcol(path: Path, frames: Sequence[int], rgb: np.ndarray) -> None:
    """Write a ``bench500-diffcol/v1`` albedo AOV at full resolution (``downsample = 1``).

    The synthetic fixture knows every material's base colour exactly, so its albedo is exact --
    which is what the ``specular_blowout`` / ``albedo_recoloured`` / ``warm_key`` rows need in
    order to separate the albedo read from the beauty read.
    """
    np.savez_compressed(
        path,
        schema=np.array("bench500-diffcol/v1"),
        frames=np.asarray(list(frames), dtype=np.int32),
        rgb=np.asarray(rgb, dtype=np.uint8),
        downsample=np.asarray(1, dtype=np.int32),
        width=np.asarray(int(rgb.shape[2]), dtype=np.int32),
        height=np.asarray(int(rgb.shape[1]), dtype=np.int32),
    )


def load_diffcol(path: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """``(frames, rgb)`` of a ``diffcol.npz``, or None."""
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as z:
        return np.asarray(z["frames"]), np.asarray(z["rgb"])


def save_idpass(path: Path, idp: gr.IdPass) -> None:
    """Write an ``IdPass`` in the canonical ``idpass.npz`` layout."""
    t, p = idp.count.shape
    packed = np.zeros((t, p, idp.hq, math.ceil(idp.wq / 8)), dtype=np.uint8)
    for f in range(t):
        for c in range(p):
            packed[f, c] = np.packbits(idp.mask(f, c), axis=-1)
    np.savez_compressed(
        path,
        pass_index=idp.pass_index.astype(np.int32),
        count=idp.count.astype(np.int32),
        centroid=idp.centroid.astype(np.float32),
        bbox=idp.bbox.astype(np.int32),
        mask_q=packed,
        shape=np.array([idp.height, idp.width, idp.hq, idp.wq], dtype=np.int32),
    )


def idpass_from_labels(labels: Iterable[np.ndarray], pass_indices: Sequence[int]) -> gr.IdPass:
    """Summarise full-resolution label maps into an ``IdPass`` (quarter masks at ≥ 50 % cover).

    Args:
        labels: Per-frame ``(H, W)`` integer label maps, 0 = background (consumed once).
        pass_indices: Pass indices to record.

    Returns:
        The summary.
    """
    rows_count, rows_cent, rows_bbox, rows_mask = [], [], [], []
    p = len(pass_indices)
    height = width = hq = wq = 0
    for lab in labels:
        height, width = lab.shape
        hq, wq = math.ceil(height / gr.QUARTER), math.ceil(width / gr.QUARTER)
        count = np.zeros(p, dtype=np.int64)
        cent = np.full((p, 2), np.nan)
        bbox = np.full((p, 4), -1, dtype=np.int64)
        packed = np.zeros((p, hq, math.ceil(wq / 8)), dtype=np.uint8)
        for c, pid in enumerate(pass_indices):
            m = lab == pid
            ys, xs = np.nonzero(m)
            if len(xs) == 0:
                continue
            count[c] = len(xs)
            cent[c] = [xs.mean(), ys.mean()]
            bbox[c] = [xs.min(), ys.min(), xs.max(), ys.max()]
            packed[c] = np.packbits(gr.block_downsample(m) >= 0.5, axis=-1)
        rows_count.append(count)
        rows_cent.append(cent)
        rows_bbox.append(bbox)
        rows_mask.append(packed)
    return gr.IdPass(
        np.asarray(pass_indices, dtype=np.int64),
        np.stack(rows_count),
        np.stack(rows_cent),
        np.stack(rows_bbox),
        height,
        width,
        hq,
        wq,
        mask_q=np.stack(rows_mask),
    )


# --------------------------------------------------------------------------------------------
# synthetic unit
# --------------------------------------------------------------------------------------------


def _disc(cx: float, cy: float, r: float, n: int) -> np.ndarray:
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], axis=1)


def _square(cx: float, cy: float, half: float) -> np.ndarray:
    return np.array(
        [
            [cx - half, cy - half],
            [cx + half, cy - half],
            [cx + half, cy + half],
            [cx - half, cy + half],
        ]
    )


def _fill(mask_shape: tuple[int, int], polys: Sequence[np.ndarray]) -> np.ndarray:
    canvas = np.zeros(mask_shape, dtype=np.uint8)
    cv2.fillPoly(canvas, [np.round(p).astype(np.int32) for p in polys], 1)
    return canvas.astype(bool)


def synthetic_scene(spec: SyntheticSpec) -> dict[str, Any]:
    """Abstract layers of the synthetic unit (state space)."""
    w, h, t = spec.width, spec.height, spec.frames
    inset, thick = 10, 3
    frame_outer = np.array(
        [[inset, inset], [w - inset, inset], [w - inset, h - inset], [inset, h - inset]]
    )
    frame_inner = np.array(
        [
            [inset + thick, inset + thick],
            [w - inset - thick, inset + thick],
            [w - inset - thick, h - inset - thick],
            [inset + thick, h - inset - thick],
        ]
    )
    line = np.array(
        [[20, 0.75 * h], [w - 20, 0.75 * h], [w - 20, 0.75 * h + thick], [20, 0.75 * h + thick]]
    )
    red = [(60.0 + (w - 120.0) * f / (t - 1), 0.46 * h + 10.0 * f / (t - 1)) for f in range(t)]
    scene: dict[str, Any] = {}
    n = spec.n_marks
    if n:
        thick = max(4.0, 0.016 * max(w, h))
        step = max(2.2 * thick, 0.055 * h)
        base = max(0.08 * h, 10.0)
        # Concentric rings about one centre: same ink, same ground, same scale, so N marks are
        # N independent draws of the SAME per-mark test and ``p ** N`` is the prediction.
        marks = [
            {
                "centre": (0.22 * w, 0.3 * h),
                "radius": base + i * step,
                "thick": thick,
                "rgb": [250, 120, 110],
            }
            for i in range(n)
        ]
        scene["marks"] = marks
        scene["mark"] = marks[0]
    return scene | {
        "structure": {
            "outer": frame_outer,
            "inner": frame_inner,
            "line": line,
            "rgb": [30, 30, 30],
        },
        "red": {"centres": red, "radius": max(0.05 * h, 8.0), "rgb": [210, 40, 40], "birth": 0},
        "blue": {
            "centre": (0.5 * w, 0.25 * h),
            "half": max(0.046 * h, 7.0),
            "rgb": [40, 70, 200],
            "birth": t // 3,
        },
    }


def _mark_rings(scene: dict[str, Any], index: int = 0) -> tuple[np.ndarray, np.ndarray]:
    m = (scene.get("marks") or [scene["mark"]])[index]
    half = m["thick"] / 2.0
    return (
        _disc(*m["centre"], m["radius"] + half, 96),
        _disc(*m["centre"], m["radius"] - half, 96),
    )


def _mark_layers(scene: dict[str, Any]) -> list[tuple[str, int, dict[str, Any]]]:
    """``(layer id, pass index, ring spec)`` of every answer ring in the scene."""
    marks = scene.get("marks") or ([scene["mark"]] if "mark" in scene else [])
    return [(f"s{i + 1}", MARK_PASS_0 + i, m) for i, m in enumerate(marks)]


def _structure_mask(
    scene: dict[str, Any], shape: tuple[int, int], scale: Callable[[np.ndarray], np.ndarray]
) -> np.ndarray:
    s = scene["structure"]
    outer = _fill(shape, [scale(s["outer"])])
    inner = _fill(shape, [scale(s["inner"])])
    return (outer & ~inner) | _fill(shape, [scale(s["line"])])


def build_state(spec: SyntheticSpec, source: str) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """State JSON and packed masks for the synthetic unit."""
    w, h, t = spec.width, spec.height, spec.frames
    sc = synthetic_scene(spec)
    ident = lambda p: p  # noqa: E731
    s_mask = _structure_mask(sc, (h, w), ident)
    masks = {"s0": np.packbits(s_mask[None], axis=-1)}
    red_frames, red_masks = [], np.zeros((t, h, w), dtype=bool)
    for f, (cx, cy) in enumerate(sc["red"]["centres"]):
        poly = _disc(cx, cy, sc["red"]["radius"], 32)
        m = _fill((h, w), [poly])
        red_masks[f] = m
        red_frames.append(
            {
                "f": f,
                "cx": cx,
                "cy": cy,
                "angle": 0.0,
                "area": int(m.sum()),
                "bbox": [
                    float(cx - sc["red"]["radius"]),
                    float(cy - sc["red"]["radius"]),
                    float(cx + sc["red"]["radius"]),
                    float(cy + sc["red"]["radius"]),
                ],
                "rgb": sc["red"]["rgb"],
                "polygon": poly.round(2).tolist(),
            }
        )
    blue_frames, blue_masks = [], np.zeros((t, h, w), dtype=bool)
    bx, by = sc["blue"]["centre"]
    bpoly = _square(bx, by, sc["blue"]["half"])
    bm = _fill((h, w), [bpoly])
    for f in range(sc["blue"]["birth"], t):
        blue_masks[f] = bm
        blue_frames.append(
            {
                "f": f,
                "cx": bx,
                "cy": by,
                "angle": 0.0,
                "area": int(bm.sum()),
                "bbox": bpoly.min(0).tolist() + bpoly.max(0).tolist(),
                "rgb": sc["blue"]["rgb"],
                "polygon": bpoly.tolist(),
            }
        )
    masks["t0"] = np.packbits(red_masks, axis=-1)
    masks["t1"] = np.packbits(blue_masks, axis=-1)
    extra_static = []
    for i, (lid, _pid, spec_m) in enumerate(_mark_layers(sc)):
        outer, inner = _mark_rings(sc, i)
        ring = _fill((h, w), [outer]) & ~_fill((h, w), [inner])
        masks[lid] = np.packbits(ring[None], axis=-1)
        extra_static.append(
            {
                "id": lid,
                "rgb": spec_m["rgb"],
                "shape_class": "ring",
                "polygons": [outer.round(2).tolist()],
                "holes": [inner.round(2).tolist()],
                "bbox": outer.min(0).tolist() + outer.max(0).tolist(),
                "area": int(ring.sum()),
                "thickness_px": float(spec_m["thick"]),
                "segments": [],
                "mask_key": lid,
            }
        )
    s = sc["structure"]
    state = {
        "schema": "bench500-state/v1",
        "family": SYN_FAMILY,
        "sample": SYN_SAMPLE,
        "split": SYN_SPLIT,
        "source": source,
        "source_sha256": "synthetic",
        "width": w,
        "height": h,
        "fps": spec.fps,
        "frames": t,
        "background": {"rgb": [255, 255, 255], "kind": "uniform"},
        "palette": [],
        "static_layers": [
            {
                "id": "s0",
                "rgb": s["rgb"],
                "shape_class": "grid",
                "polygons": [s["outer"].tolist(), s["line"].tolist()],
                "holes": [s["inner"].tolist()],
                "bbox": [0, 0, w, h],
                "area": int(s_mask.sum()),
                "thickness_px": 3.0,
                "segments": [],
                "mask_key": "s0",
            }
        ]
        + extra_static,
        "tracks": [
            {
                "id": "t0",
                "rgb": sc["red"]["rgb"],
                "shape_class": "disc",
                "rigid": True,
                "birth": 0,
                "death": t - 1,
                "frames": red_frames,
                "mask_key": "t0",
            },
            {
                "id": "t1",
                "rgb": sc["blue"]["rgb"],
                "shape_class": "square",
                "rigid": True,
                "birth": sc["blue"]["birth"],
                "death": t - 1,
                "frames": blue_frames,
                "mask_key": "t1",
            },
        ],
        "events": [{"f": sc["blue"]["birth"], "kind": "appear", "tracks": ["t1"]}],
        "roundtrip": {"mean_iou": 1.0, "min_iou": 1.0, "worst_frame": 0, "pass": True},
    }
    return state, masks


BINDINGS = [
    {
        "layer": "s0",
        "element": "e_structure",
        "archetype": "wall_strip",
        "pbr": None,
        "base_rgb": [30, 30, 30],
        "colour_rule": "free",
        "height_world": 0.2,
        "pass_index": 1,
        "answer_bearing": False,
    },
    {
        "layer": "t0",
        "element": "e_mover_red",
        "archetype": "stone_puck",
        "pbr": None,
        "base_rgb": [210, 40, 40],
        "colour_rule": "keep_hue",
        "height_world": 0.3,
        "pass_index": 2,
        "answer_bearing": True,
    },
    {
        "layer": "t1",
        "element": "e_target_blue",
        "archetype": "block",
        "pbr": None,
        "base_rgb": [40, 70, 200],
        "colour_rule": "keep_exact",
        "height_world": 0.4,
        "pass_index": 3,
        "answer_bearing": True,
    },
]
MARK_PASS_0 = 4
MARK_BINDING = {
    "layer": "s1",
    "element": "e_mark_ring",
    "archetype": "decal_paint",
    "shape_class": "ring",
    "pbr": None,
    "base_rgb": [250, 120, 110],
    "colour_rule": "keep_hue",
    "height_world": 0.0,
    "pass_index": MARK_PASS_0,
    "answer_bearing": True,
}


def mark_bindings(spec: SyntheticSpec) -> list[dict[str, Any]]:
    """One ``decal_paint`` answer-ring binding per mark the spec carries."""
    return [
        {**MARK_BINDING, "layer": f"s{i + 1}", "element": f"e_mark_ring_{i}", "pass_index": pid}
        for i, (_lid, pid, _m) in enumerate(_mark_layers(synthetic_scene(spec)))
    ]


GROUNDS = [(118, 128, 104), (150, 132, 108), (96, 110, 124), (132, 126, 120), (110, 96, 84)]


def build_plan(spec: SyntheticSpec, state_path: Path, domain: int) -> dict[str, Any]:
    """Plan JSON for one synthetic domain (v2 keys and bindings when ``spec.real_v2``)."""
    plan = _build_plan_v1(spec, state_path, domain)
    if spec.real_v2:
        import gate_controls_real as gcr

        extras = gcr.v2_plan_extras(spec)
        extras.pop("world_side_k", None)
        plan.update(extras)
        plan["bindings"] = gcr.v2_bindings(spec) + mark_bindings(spec)
    return plan


def _build_plan_v1(spec: SyntheticSpec, state_path: Path, domain: int) -> dict[str, Any]:
    return {
        "schema": "bench500-plan/v1",
        "family": SYN_FAMILY,
        "sample": SYN_SAMPLE,
        "domain_index": domain,
        "domain_key": f"syn_domain_{domain}",
        "seed": 1000 + domain,
        "status": "ready",
        "state": str(state_path),
        "output": {
            "width": spec.width,
            "height": spec.height,
            "fps": spec.fps,
            "frames": spec.frames,
        },
        "view": spec.view,
        "camera": {"mode": spec.view, "tilt_deg": spec.tilt_deg, "focal_mm": 72.0},
        "world": {"hdri": None, "hdri_strength": 1.0, "sun": {}, "back_light": False},
        "ground": {
            "pbr": None,
            "base_rgb": list(GROUNDS[domain % len(GROUNDS)]),
            "roughness": 0.5,
            "uv_scale": 4.0,
        },
        "bindings": BINDINGS + mark_bindings(spec),
        "dressing": {"enabled": True, "clearance": 0.22, "count": 10 * domain, "prompts": []},
        "unbound": [],
        "render": {
            "engine": "synthetic",
            "samples": 1,
            "denoise": False,
            "view_transform": "Standard",
        },
    }


def camera_record(
    spec: SyntheticSpec, centre: np.ndarray, rows: np.ndarray, focal: float
) -> dict[str, Any]:
    """``render.json`` camera block in one of two encodings.

    ``engine`` mirrors ``engine_geometry.CameraModel.to_dict`` (K, OpenCV R/t, P, centre,
    Blender matrix); ``blender`` carries only the Blender matrix and lens parameters, so the
    gate has to rebuild the intrinsics itself.
    """
    w, h = spec.width, spec.height
    matrix = np.eye(4)
    matrix[:3, 0], matrix[:3, 1], matrix[:3, 2] = rows[0], -rows[1], -rows[2]
    matrix[:3, 3] = centre
    k_mat = np.array([[focal, 0, w / 2.0 - 0.5], [0, focal, h / 2.0 - 0.5], [0, 0, 1.0]])
    trans = -rows @ centre
    if spec.camera_encoding == "blender":
        return {
            "mode": spec.view,
            "type": "PERSP",
            "matrix_world": matrix.tolist(),
            "lens_mm": focal / max(w, h) * 36.0,
            "sensor_width_mm": 36.0,
            "sensor_fit": "AUTO",
        }
    return {
        "mode": spec.view,
        "type": "PERSP",
        "tilt_deg": spec.tilt_deg,
        "focal_px": focal,
        "K": k_mat.tolist(),
        "R_world_to_cam_opencv": rows.tolist(),
        "t_world_to_cam_opencv": trans.tolist(),
        "P_world_to_pixel": (k_mat @ np.concatenate([rows, trans[:, None]], axis=1)).tolist(),
        "centre_world": centre.tolist(),
        "blender_matrix_world": matrix.tolist(),
        "pixel_convention": "opencv_index (pixel centre at integer coordinates)",
    }


def render_synthetic(spec: SyntheticSpec, plan: dict[str, Any], out_dir: Path) -> None:
    """Draw ``video.mp4``, ``idpass.npz`` and ``render.json`` for one synthetic domain.

    Objects are drawn at their top face (``height_world`` above the plane, toward the camera)
    through a look-at pinhole camera, with shading, a specular dot and a soft shadow; the ID
    pass is taken from the same label map.

    Args:
        spec: Geometry.
        plan: Plan JSON (bindings, ground colour, seed).
        out_dir: Render directory to create.
    """
    if spec.real_v2:
        import gate_controls_real as gcr

        gcr.render_synthetic_v2(spec, plan, out_dir)
        return
    w, h, t = spec.width, spec.height, spec.frames
    k = gr.WORLD_SIDE / max(w, h)
    centre, rows, focal = synthetic_camera(spec)
    cx0, cy0 = w / 2.0 - 0.5, h / 2.0 - 0.5
    sc = synthetic_scene(spec)
    heights = {b["layer"]: float(b["height_world"]) for b in plan["bindings"]}
    passes = {b["layer"]: int(b["pass_index"]) for b in plan["bindings"]}

    def to_pixels(points: np.ndarray, z: float) -> np.ndarray:
        # OpenCV index convention: pixel (u, v) has its centre at the integer.
        a = (points[:, 0] + 0.5 - w / 2.0) * k
        b = (h / 2.0 - points[:, 1] - 0.5) * k
        if spec.ray_compensated:
            z = 0.0
        if spec.view == "side":
            world = np.stack([a, np.full_like(a, -z), b], axis=1)
        else:
            world = np.stack([a, b, np.full_like(a, z)], axis=1)
        cam = (world - centre) @ rows.T
        return np.stack(
            [cx0 + focal * cam[:, 0] / cam[:, 2], cy0 + focal * cam[:, 1] / cam[:, 2]], axis=1
        )

    rng = np.random.default_rng(int(plan["seed"]))
    coarse = cv2.resize(
        rng.normal(0, 1, (h // 8, w // 8)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC
    )
    fine = rng.normal(0, 1, (h, w)).astype(np.float32)
    texture = 9.0 * coarse + 4.0 * cv2.GaussianBlur(fine, (0, 0), 0.8)
    ground = np.clip(
        np.array(plan["ground"]["base_rgb"][::-1], np.float32)[None, None] + texture[..., None],
        0,
        255,
    )
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vignette = 1.0 - 0.10 * (((xx - cx0) / w) ** 2 + ((yy - cy0) / h) ** 2)
    ground *= vignette[..., None]
    s_mask = _structure_mask(sc, (h, w), lambda p: to_pixels(p, heights["s0"]))
    labels: list[np.ndarray] = []
    frames: list[np.ndarray] = []
    for f in range(t):
        img = ground.copy()
        lab = np.zeros((h, w), dtype=np.int32)
        rcx, rcy = sc["red"]["centres"][f]
        r_poly = to_pixels(_disc(rcx, rcy, sc["red"]["radius"], 64), heights["t0"])
        r_mask = _fill((h, w), [r_poly])
        blue_on = f >= sc["blue"]["birth"]
        b_poly = to_pixels(_square(*sc["blue"]["centre"], sc["blue"]["half"]), heights["t1"])
        b_mask = _fill((h, w), [b_poly]) if blue_on else np.zeros((h, w), dtype=bool)
        shadow = np.zeros((h, w), dtype=np.float32)
        shadow[np.roll(np.roll(r_mask, 3, 0), 3, 1)] = 1.0
        if blue_on:
            shadow[np.roll(np.roll(b_mask, 4, 0), 4, 1)] = 1.0
        shadow = cv2.GaussianBlur(shadow, (0, 0), 2.0)
        img *= (1.0 - 0.35 * shadow)[..., None]
        for i, (lid, _pid, spec_m) in enumerate(_mark_layers(sc)):
            outer, inner = _mark_rings(sc, i)
            ring = _fill((h, w), [to_pixels(outer, 0.0)]) & ~_fill((h, w), [to_pixels(inner, 0.0)])
            img[ring] = np.array(spec_m["rgb"][::-1], np.float32)
            lab[ring] = passes[lid]
        img[s_mask] = np.array([30, 32, 34], np.float32) + 0.3 * texture[s_mask][:, None]
        lab[s_mask] = passes["s0"]
        if blue_on:
            shade = 1.0 + 0.03 * ((xx - b_poly[:, 0].mean()) / 20.0)
            col = np.array(sc["blue"]["rgb"][::-1], np.float32)
            img[b_mask] = col[None] * shade[b_mask][:, None]
            lab[b_mask] = passes["t1"]
        pc = r_poly.mean(axis=0)
        rad = np.abs(r_poly - pc).max()
        d = (-(xx - pc[0]) - (yy - pc[1])) / (rad * math.sqrt(2.0))
        shade = 1.0 + 0.12 * d
        col = np.array(sc["red"]["rgb"][::-1], np.float32)
        img[r_mask] = col[None] * shade[r_mask][:, None]
        spec_mask = ((xx - (pc[0] - 0.4 * rad)) ** 2 + (yy - (pc[1] - 0.4 * rad)) ** 2) <= 2.2**2
        img[spec_mask & r_mask] = (235, 240, 245)
        lab[r_mask] = passes["t0"]
        img = cv2.GaussianBlur(np.clip(img, 0, 255), (0, 0), 0.6)
        frames.append(np.clip(img + 0.5, 0, 255).astype(np.uint8))
        labels.append(lab)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_video(out_dir / "video.mp4", frames, spec.fps, w, h)
    save_idpass(out_dir / "idpass.npz", idpass_from_labels(labels, sorted(passes.values())))
    render = {
        "schema": "bench500-render/v1",
        "status": "complete",
        "plan_sha256": None,
        "seed": plan["seed"],
        "blender_version": "synthetic",
        "device": "cpu",
        "gpu_name": None,
        "camera": camera_record(spec, centre, rows, focal),
        "ray_compensated": spec.ray_compensated,
        "world_mapping": {
            "world_side": gr.WORLD_SIDE,
            "plane": "xz" if spec.view == "side" else "xy",
        },
        "dressing": {"count": int(plan["dressing"]["count"])},
        "timings": {"total_s": 1.5 + plan["domain_index"]},
    }
    (out_dir / "render.json").write_text(json.dumps(render, indent=2))


def abstract_frames(spec: SyntheticSpec) -> list[np.ndarray]:
    """Flat-colour abstract clip matching the synthetic state (bench look)."""
    w, h, t = spec.width, spec.height, spec.frames
    sc = synthetic_scene(spec)
    s_mask = _structure_mask(sc, (h, w), lambda p: p)
    out = []
    for f in range(t):
        img = np.full((h, w, 3), 255, np.uint8)
        for i, (_lid, _pid, spec_m) in enumerate(_mark_layers(sc)):
            outer, inner = _mark_rings(sc, i)
            img[_fill((h, w), [outer]) & ~_fill((h, w), [inner])] = spec_m["rgb"][::-1]
        img[s_mask] = sc["structure"]["rgb"][::-1]
        if f >= sc["blue"]["birth"]:
            img[_fill((h, w), [_square(*sc["blue"]["centre"], sc["blue"]["half"])])] = sc["blue"][
                "rgb"
            ][::-1]
        cx, cy = sc["red"]["centres"][f]
        img[_fill((h, w), [_disc(cx, cy, sc["red"]["radius"], 32)])] = sc["red"]["rgb"][::-1]
        out.append(img)
    return out


def build_fixture(
    root: Path,
    spec: SyntheticSpec | None = None,
    domains: dict[int, str] | None = None,
    bench: Path | None = None,
) -> dict[str, Any]:
    """Write a complete synthetic unit (state, plans, renders, abstract clip).

    Args:
        root: Output root (plays the role of ``outputs/bench500-blender``).
        spec: Geometry.
        domains: Domain index → control kind (``clean`` or a corruption name).
        bench: Bench mirror root for the abstract clip (default ``root/bench``).

    Returns:
        Paths written, keyed by purpose.
    """
    spec = spec or SyntheticSpec()
    domains = domains or {0: "clean"}
    bench = bench or root / "bench"
    clip_dir = bench / SYN_SPLIT / SYN_GENERATOR / SYN_SAMPLE
    clip_dir.mkdir(parents=True, exist_ok=True)
    abstract = abstract_frames(spec)
    write_video(clip_dir / "ground_truth.mp4", abstract, spec.fps, spec.width, spec.height)
    cv2.imwrite(str(clip_dir / "first_frame.png"), abstract[0])
    cv2.imwrite(str(clip_dir / "final_frame.png"), abstract[-1])
    (clip_dir / "prompt.txt").write_text(
        "A red disc slides right along the corridor while a blue square appears above it."
    )
    state_dir = root / "state" / SYN_FAMILY / SYN_SAMPLE
    state_dir.mkdir(parents=True, exist_ok=True)
    state, masks = build_state(spec, str(clip_dir / "ground_truth.mp4"))
    (state_dir / "state.json").write_text(json.dumps(state))
    np.savez_compressed(state_dir / "masks.npz", **masks)
    paths: dict[str, Any] = {
        "root": root,
        "bench": bench,
        "state": state_dir / "state.json",
        "units": {},
        "objects_dir": None,
        "assets_root": None,
    }
    if spec.real_v2:
        # The model's declared view values come from a clean render's own passes, through
        # measure_model.py -- the same functions the embodiment gate reads (SPEC §4.1).
        import gate_controls_real as gcr

        declare = root / "_declare"
        render_synthetic(spec, build_plan(spec, state_dir / "state.json", 0), declare)
        objects_dir, assets_root = gcr.write_descriptors(root, gcr.declare_from_render(declare))
        shutil.rmtree(declare, ignore_errors=True)
        paths["objects_dir"], paths["assets_root"] = objects_dir, assets_root
    for d, kind in sorted(domains.items()):
        plan = build_plan(spec, state_dir / "state.json", d)
        plan_path = root / "plans" / SYN_FAMILY / SYN_SAMPLE / f"{d}.json"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(json.dumps(plan, indent=2))
        render_dir = root / "renders" / SYN_FAMILY / SYN_SAMPLE / str(d)
        if kind == "clean":
            render_synthetic(spec, plan, render_dir)
        else:
            tmp = root / "_clean" / str(d)
            render_synthetic(spec, plan, tmp)
            corrupt_render(tmp, render_dir, kind, plan)
            shutil.rmtree(tmp)
        paths["units"][d] = {"plan": plan_path, "render": render_dir, "kind": kind}
    shutil.rmtree(root / "_clean", ignore_errors=True)
    return paths


# --------------------------------------------------------------------------------------------
# corruptions (work on any render dir)
# --------------------------------------------------------------------------------------------


def _answer_bindings(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Built, ID-passed bindings the gates treat as answer-bearing (flag, else colour rule)."""
    built = [
        b
        for b in plan.get("bindings", [])
        if b.get("pass_index") and b.get("build") is not False and not b.get("absorbed_by")
    ]
    flagged = [b for b in built if b.get("answer_bearing")]
    if flagged:
        return flagged
    return [
        b
        for b in built
        if b.get("answer_bearing") is None and b.get("colour_rule") in ("keep_hue", "keep_exact")
    ]


def _answer_passes(plan: dict[str, Any]) -> list[int]:
    return [int(b["pass_index"]) for b in _answer_bindings(plan)]


def _chromatic(rgb: Any) -> bool:
    """True when a colour has a hue a +40 degree shift visibly moves (HSV S >= 0.25, V >= 0.2)."""
    try:
        r, g, b = (float(c) / 255.0 for c in list(rgb)[:3])
    except (TypeError, ValueError):
        return False
    hi, lo = max(r, g, b), min(r, g, b)
    return hi >= 0.2 and hi > 0 and (hi - lo) / hi >= 0.25


def mark_target(plan: dict[str, Any]) -> int:
    """Pass index of the plan's thin answer mark (the ``faint_mark`` control's target).

    Raises:
        ValueError: When the plan has no answer-bearing decal ring/line or presented mark.
    """
    for b in _answer_bindings(plan):
        pres = b.get("presentation") or {}
        if pres.get("mark") or (
            b.get("archetype") in gr.MARK_DECAL_ARCHETYPES
            and b.get("shape_class") in gr.MARK_SHAPE_CLASSES
        ):
            return int(b["pass_index"])
    raise ValueError("plan has no thin answer mark")


def default_target(plan: dict[str, Any], idp: gr.IdPass | None = None) -> int:
    """Pass index a corruption targets.

    Prefers an answer-bearing ``keep_hue`` binding with a chromatic ``base_rgb`` -- a hue shift
    on a near-black groove or a thin grey line changes nothing measurable, so a control aimed
    there is uninformative -- and, among those, the one with the largest mean ID-pass area
    when ``idp`` is given (first in plan order otherwise). Falls back to the first
    answer-bearing ``keep_hue`` binding, then the first answer-bearing binding.

    Args:
        plan: The render's plan.
        idp: Its ID pass, used to rank candidates by visible area.

    Returns:
        Pass index.

    Raises:
        ValueError: When the plan has no answer-bearing binding with an ID pass.
    """
    answer = _answer_bindings(plan)
    if not answer:
        raise ValueError("plan has no bindings to corrupt")
    # A ``model:`` binding has its own rows (its position is read on the footprint channel,
    # so ``displaced`` would test embodiment, not placement): the v1 rows target the rest.
    non_model = [b for b in answer if not str(b.get("archetype", "")).startswith("model:")]
    answer = non_model or answer
    hue = [b for b in answer if b.get("colour_rule") == "keep_hue"]
    chromatic = [b for b in hue if _chromatic(b.get("expected_rgb") or b.get("base_rgb"))]
    pool = chromatic or hue or answer
    if idp is None or len(pool) == 1:
        return int(pool[0]["pass_index"])

    def area(b: dict[str, Any]) -> float:
        col = idp.column(int(b["pass_index"]))
        if col is None:
            return -1.0
        counts = idp.count[:, col]
        return float(counts[counts > 0].mean()) if (counts > 0).any() else 0.0

    return int(max(pool, key=lambda b: (area(b), -pool.index(b)))["pass_index"])


def corrupt_render(
    src: Path, dst: Path, kind: str, plan: dict[str, Any], target: int | None = None
) -> dict[str, Any]:
    """Copy a render dir with exactly one injected defect.

    Args:
        src: Clean render dir.
        dst: Output render dir (replaced).
        kind: A key of ``CONTROL_EXPECTATIONS``.
        plan: The render's plan (to find answer-bearing passes).
        target: Pass index to corrupt (default ``default_target``).

    Returns:
        Description of the corruption.
    """
    if kind not in CONTROL_EXPECTATIONS:
        raise ValueError(f"unknown control {kind}")
    if kind in V2_CONTROLS or kind in V3_CONTROLS:
        import gate_controls_real as gcr

        return gcr.corrupt_v2(src, dst, kind, plan, target)
    idp = gr.load_idpass(src / "idpass.npz")
    if target is None:
        target = mark_target(plan) if kind == "faint_mark" else default_target(plan, idp)
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    render = json.loads((src / "render.json").read_text())
    col = idp.column(target)
    if col is None:
        raise ValueError(f"pass {target} not in idpass")
    h, w = idp.height, idp.width
    fps = gr.video_fps(src / "video.mp4")
    info: dict[str, Any] = {"kind": kind, "target_pass": target}
    present = np.nonzero(idp.count[:, col] > 0)[0]
    frames_iter: Iterable[np.ndarray] = gr.iter_video(src / "video.mp4")

    def full_mask(f: int, grow: int) -> np.ndarray:
        m = gr.upsample_quarter(idp.mask(f, col), h, w).astype(np.uint8)
        return cv2.dilate(m, gr._kernel(grow)).astype(bool) if grow else m.astype(bool)

    if kind == "clean":
        shutil.copy2(src / "video.mp4", dst / "video.mp4")
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    for extra in ("matpass.npz", "geometry.npz", "diffcol.npz"):
        # v2/v3 engine files ride along untouched: the v1 rows corrupt the object pass and the
        # video. ``recoloured`` then re-corrupts the albedo below -- a wrong MATERIAL shows in
        # both channels, and under v3 the albedo is the one that is gated.
        if (src / extra).exists():
            shutil.copy2(src / extra, dst / extra)
    if kind == "clean":
        pass
    elif kind == "displaced":
        dx = int(gr.QUARTER * round(0.05 * w / gr.QUARTER))
        info["dx_px"] = dx

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in set(present.tolist()):
                    m = full_mask(f, 2)
                    obj = frame.copy()
                    frame = cv2.inpaint(frame, m.astype(np.uint8), 5, cv2.INPAINT_TELEA)
                    shifted = np.zeros_like(m)
                    shifted[:, dx:] = m[:, : w - dx]
                    src_rows, src_cols = np.nonzero(shifted)
                    frame[src_rows, src_cols] = obj[src_rows, src_cols - dx]
                yield frame

        write_video(dst / "video.mp4", gen(), fps, w, h)
        mq = _unpacked(idp)
        shift = dx // gr.QUARTER
        moved = np.zeros_like(mq[:, col])
        moved[..., shift:] = mq[:, col, :, : idp.wq - shift]
        mq[:, col] = moved
        idp.centroid[present, col, 0] += dx
        idp.bbox[present, col, 0] += dx
        idp.bbox[present, col, 2] += dx
        _save_unpacked(dst / "idpass.npz", idp, mq)
    elif kind == "missing":
        n = max(1, math.ceil(0.10 * len(present)))
        picks = [int(present[i]) for i in gr.evenly_spaced(len(present), n + 2)[1:-1]][:n]
        info["frames"] = picks

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f in picks:
                    frame = cv2.inpaint(
                        frame, full_mask(f, 2).astype(np.uint8), 5, cv2.INPAINT_TELEA
                    )
                yield frame

        write_video(dst / "video.mp4", gen(), fps, w, h)
        mq = _unpacked(idp)
        for f in picks:
            mq[f, col] = False
            idp.count[f, col] = 0
            idp.centroid[f, col] = np.nan
            idp.bbox[f, col] = -1
        _save_unpacked(dst / "idpass.npz", idp, mq)
    elif kind == "recoloured":
        info["hue_shift_deg"] = 40

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if idp.count[f, col] > 0 if f < idp.frames else False:
                    m = full_mask(f, 1)
                    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                    hue = hsv[..., 0].astype(np.int32)
                    hsv[..., 0] = np.where(m, (hue + 20) % 180, hue).astype(np.uint8)
                    frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
                yield frame

        write_video(dst / "video.mp4", gen(), fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
        # A wrong colour is a wrong MATERIAL, so it shows in the albedo too -- otherwise this
        # row would stop being informative the moment v3 gates colour off the AOV. The row that
        # moves ONLY the video is ``warm_key``, and it is a negative control.
        dc = load_diffcol(dst / "diffcol.npz")
        if dc is not None:
            dframes, drgb = dc
            out = drgb.copy()
            for i, f in enumerate(dframes.tolist()):
                if f >= idp.frames or idp.count[f, col] <= 0:
                    continue
                m = full_mask(int(f), 1)
                hsv = cv2.cvtColor(out[i][..., ::-1], cv2.COLOR_RGB2HSV)
                hue = hsv[..., 0].astype(np.int32)
                hsv[..., 0] = np.where(m, (hue + 20) % 180, hue).astype(np.uint8)
                out[i] = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
            save_diffcol(dst / "diffcol.npz", dframes, out)
            info["albedo_shifted"] = True
    elif kind == "frame_count":
        frames = list(frames_iter)
        info["frames_written"] = len(frames) - 1
        write_video(dst / "video.mp4", frames[:-1], fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    elif kind == "black_frame":
        black_at = idp.frames // 2
        info["frame"] = black_at

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                yield np.zeros_like(frame) if f == black_at else frame

        write_video(dst / "video.mp4", gen(), fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    elif kind == "flicker":
        info["odd_frame_gain"] = 0.90

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                yield (
                    np.clip(frame.astype(np.float32) * 0.90, 0, 255).astype(np.uint8)
                    if f % 2
                    else frame
                )

        write_video(dst / "video.mp4", gen(), fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    elif kind == "invisible":
        keep_cols = [c for c in (idp.column(p) for p in _answer_passes(plan)) if c is not None]
        samples = []
        for f, frame in enumerate(gr.iter_video(src / "video.mp4")):
            if f < idp.frames and idp.count[f, col] > 0:
                whole = full_mask(f, 0)
                inner = cv2.erode(whole.astype(np.uint8), gr._kernel(2)).astype(bool)
                inner = inner if inner.any() else whole  # thin objects have no interior
                if inner.any():
                    samples.append(frame[inner].astype(np.float64).mean(axis=0))
        if not samples:
            raise ValueError(f"pass {target} is never visible; cannot build the invisible control")
        colour = np.mean(samples, axis=0)
        info["ground_bgr"] = [round(float(c), 1) for c in colour]

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                keep = np.zeros((h, w), dtype=bool)
                if f < idp.frames:
                    for c in keep_cols:
                        if idp.count[f, c] > 0:
                            m = gr.upsample_quarter(idp.mask(f, c), h, w).astype(np.uint8)
                            keep |= cv2.dilate(m, gr._kernel(1)).astype(bool)
                out = np.empty_like(frame)
                out[:] = np.clip(colour + 0.5, 0, 255).astype(np.uint8)
                out[keep] = frame[keep]
                yield out

        write_video(dst / "video.mp4", gen(), fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    elif kind == "faint_mark":
        # G-219/00003 d1 (production 2026-09-15): the answer ring was drawn, in its hue, but at
        # the lightness of the dark pool under it -- present in the ID pass, invisible to a
        # viewer. Rebuild exactly that: each mark pixel takes the inpainted ground's lightness
        # and keeps its own hue angle at FAINT_MARK_CHROMA of its chroma.
        info["chroma_kept"] = FAINT_MARK_CHROMA

        def gen() -> Iterable[np.ndarray]:
            for f, frame in enumerate(frames_iter):
                if f < idp.frames and idp.count[f, col] > 0:
                    m = full_mask(f, 2)
                    ground = cv2.inpaint(frame, m.astype(np.uint8), 7, cv2.INPAINT_TELEA)
                    lab_ink = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
                    lab_ground = cv2.cvtColor(ground, cv2.COLOR_BGR2LAB).astype(np.float32)
                    mixed = lab_ink.copy()
                    mixed[..., 0] = lab_ground[..., 0]
                    mixed[..., 1:] = 128.0 + FAINT_MARK_CHROMA * (lab_ink[..., 1:] - 128.0)
                    faint = cv2.cvtColor(
                        np.clip(mixed + 0.5, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR
                    )
                    frame = frame.copy()
                    frame[m] = faint[m]
                yield frame

        write_video(dst / "video.mp4", gen(), fps, w, h)
        shutil.copy2(src / "idpass.npz", dst / "idpass.npz")
    (dst / "render.json").write_text(json.dumps({**render, "control": info}, indent=2))
    return info


def _unpacked(idp: gr.IdPass) -> np.ndarray:
    t, p = idp.count.shape
    out = np.zeros((t, p, idp.hq, idp.wq), dtype=bool)
    for f in range(t):
        for c in range(p):
            out[f, c] = idp.mask(f, c)
    return out


def _save_unpacked(path: Path, idp: gr.IdPass, masks: np.ndarray) -> None:
    packed = np.packbits(masks, axis=-1)
    np.savez_compressed(
        path,
        pass_index=idp.pass_index.astype(np.int32),
        count=idp.count.astype(np.int32),
        centroid=idp.centroid.astype(np.float32),
        bbox=idp.bbox.astype(np.int32),
        mask_q=packed,
        shape=np.array([idp.height, idp.width, idp.hq, idp.wq], dtype=np.int32),
    )


# --------------------------------------------------------------------------------------------
# control matrix
# --------------------------------------------------------------------------------------------


def _row_target(kind: str, plan: dict[str, Any]) -> None:
    """Raise ValueError when the plan lacks the binding a row needs (row skipped)."""
    if kind == "faint_mark":
        mark_target(plan)
    elif kind in V2_CONTROLS or kind in V3_CONTROLS:
        import gate_controls_real as gcr

        if kind in ("shadow_ring",) + gcr.PROC_ROWS:
            gcr.tall_proc_target(plan)
        else:
            gcr.model_target(plan)


def control_matrix(
    clean_render: Path,
    plan_path: Path,
    out: Path,
    state_path: Path | None = None,
    root: Path | None = None,
    kinds: Sequence[str] | None = None,
    objects_dir: Path | None = None,
    assets_root: Path | None = None,
    v3: bool = False,
) -> dict[str, Any]:
    """Corrupt a clean render every way, gate each copy, and tabulate verdicts.

    The clean copy is gated first; whatever it already fails is the baseline. A corruption row
    is ``ok`` when it fails exactly the baseline plus the gate meant to catch it (plus, for the
    rows in ``CONTROL_ALLOWED_EXTRA``, the gates that may legitimately follow), and is marked
    uninformative when that gate already fails on the clean copy (the abstract clip used as a
    positive control fails ``technical`` by design: a white diagram is brighter than 0.92). A
    row whose binding the plan lacks (``faint_mark`` without a mark, the ``model:`` rows on a
    plan without a model, ``shadow_ring`` without a tall ``proc:`` solid) is skipped as
    uninformative, never counted wrong.

    Args:
        clean_render: Clean render dir.
        plan_path: Its plan.
        out: Directory for corrupted copies and gate files.
        state_path: State override.
        root: Output root for state lookup.
        kinds: Controls to run (default: the v1 rows, plus the v2 rows on a v2 plan; ``clean``
            always runs first).
        objects_dir: Object descriptor directory (v2 plans).
        assets_root: Root the descriptors' asset paths resolve under (v2 plans).

    Returns:
        ``{"rows": [...], "baseline_failed": [...], "ok": bool, "gates": [...]}``.
    """
    plan = json.loads(plan_path.read_text())
    if kinds is None:
        import gate_real as real

        is_v2 = real.plan_is_v2(plan)
        kinds = (
            list(V1_CONTROLS)
            + (list(V2_CONTROLS) if is_v2 else [])
            + (list(V3_CONTROLS) if (is_v2 and v3) else [])
        )
    order = ["clean"] + [k for k in kinds if k != "clean"]
    rows = []
    baseline: set[str] = set()
    gates: tuple[str, ...] = gr.HARD_GATES
    for kind in order:
        dst = out / "renders" / kind
        try:
            _row_target(kind, plan)
        except ValueError as exc:
            rows.append(
                {
                    "control": kind,
                    "expected": sorted(baseline),
                    "failed": sorted(baseline),
                    "ok": True,
                    "informative": False,
                    "summary": f"skipped: {exc}",
                    "corruption": {"kind": kind, "skipped": str(exc)},
                    "values": {},
                }
            )
            continue
        info = corrupt_render(clean_render, dst, kind, plan)
        # A row may need its own object descriptors (the moulding rows declare what the body
        # they drew actually is, or overclaim it): they ship one beside the corrupted render.
        row_objects = Path(info["objects_dir"]) if info.get("objects_dir") else objects_dir
        unit = gr.load_unit(dst, plan_path, state_path, None, root, row_objects, assets_root)
        try:
            rec = gr.gate_unit(unit, v3=v3)
        finally:
            unit.masks.close()
        gr.write_json(out / "gates" / f"{kind}.json", rec)
        # v3 splits the marks into a gate and a report, and a control row names the MARK it must
        # move regardless of which block that mark now lives in -- otherwise moving a mark into
        # the report would silently disarm its own control.
        failed = set(rec["failed"]) | set(rec.get("appearance_failed") or [])
        if kind == "clean":
            if rec["verdict"] == gr.NOT_RENDERED:
                raise ValueError(f"clean control is not gateable: {rec['summary']}")
            baseline = failed
            gates = gr.hard_gates_for(rec) + gr.appearance_marks_for(rec)
        target = (CONTROL_EXPECTATIONS_V3.get(kind) if v3 else None) or CONTROL_EXPECTATIONS[kind]
        allowed = CONTROL_ALLOWED_EXTRA.get(kind, set())
        informative = not (target & baseline)
        expected = target | baseline
        rows.append(
            {
                "control": kind,
                "expected": sorted(expected),
                "allowed_extra": sorted(allowed),
                "failed": sorted(failed),
                "ok": (expected <= failed and (failed - expected) <= allowed)
                if informative
                else failed >= baseline,
                "informative": informative,
                "summary": rec["summary"],
                "corruption": info,
                "values": {
                    g: {**rec["hard"], **(rec.get("appearance") or {})}[g]["value"]
                    for g in gates
                    if g in {**rec["hard"], **(rec.get("appearance") or {})}
                },
                "verdict": rec["verdict"],
                "hard_failed": sorted(rec["failed"]),
                "appearance_failed": sorted(rec.get("appearance_failed") or []),
                "unexpected_pass": list(rec.get("unexpected_pass") or []),
            }
        )
    return {
        "rows": rows,
        "baseline_failed": sorted(baseline),
        "ok": all(r["ok"] for r in rows),
        "gates": list(gates),
    }


def format_matrix(result: dict[str, Any]) -> str:
    """Render the control matrix as a fixed-width table."""
    gates = tuple(result.get("gates") or gr.HARD_GATES)
    head = f"{'control':<19}" + "".join(f"{g[:5]:>7}" for g in gates) + "  as-expected"
    lines = [head]
    for row in result["rows"]:
        cells = "".join(f"{('FAIL' if g in row['failed'] else 'pass'):>7}" for g in gates)
        verdict = "yes" if row["ok"] else "NO"
        if not row.get("informative", True):
            verdict += " (uninformative: gate fails on clean)"
        lines.append(f"{row['control']:<19}{cells}  {verdict}")
    return "\n".join(lines)


def abstract_render(state_path: Path, plan: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    """Turn a real bench clip into a render dir: the abstract clip as a perfect re-staging.

    The video is the bench ``ground_truth.mp4`` itself, the ID pass is rasterised from the
    recovered state masks (static layers, then tracks, later painting over earlier) under the
    plan's pass indices, and the camera is a frame-filling one whose plane homography is the
    identity. Every placement, presence and silhouette error the gates then report comes from
    the state recovery or from the gate itself, never from a renderer, so running this over
    real states finds gate false-rejects before any GPU time is spent.

    Args:
        state_path: ``state.json`` (``masks.npz`` beside it).
        plan: Plan compiled for that state.
        out_dir: Render directory to create.

    Returns:
        ``{"passes": n, "layers": [...]}``.
    """
    state = json.loads(state_path.read_text())
    w, h, t = int(state["width"]), int(state["height"]), int(state["frames"])
    source = Path(state["source"])
    if not source.is_absolute() and not source.exists():
        source = gr.REPO_ROOT / source
    masks = gr.StateMasks(state_path.parent / "masks.npz", w, h, t)
    layers = gr.build_state_layers(state, masks)
    raw = {x["id"]: x for x in state.get("static_layers", [])}
    raw.update({x["id"]: x for x in state.get("tracks", [])})
    order = [x["id"] for x in state.get("static_layers", [])] + [
        x["id"] for x in state.get("tracks", [])
    ]
    bound = {
        b["layer"]: int(b["pass_index"])
        for b in plan.get("bindings", [])
        if b.get("pass_index") and b.get("build", True) is not False and b.get("layer") in layers
    }
    paint = [lid for lid in order if lid in bound]
    static_cache: dict[str, np.ndarray | None] = {}

    def frames() -> Iterable[np.ndarray]:
        for f in range(t):
            lab = np.zeros((h, w), dtype=np.int32)
            for lid in paint:
                layer = layers[lid]
                if not layer.present[f]:
                    continue
                if layer.kind == "static":
                    if lid not in static_cache:
                        static_cache[lid] = gr.state_mask(layer, 0, masks, raw[lid])
                    m = static_cache[lid]
                else:
                    m = gr.state_mask(layer, f, masks, raw[lid])
                if m is not None:
                    lab[m] = bound[lid]
            yield lab

    out_dir.mkdir(parents=True, exist_ok=True)
    save_idpass(out_dir / "idpass.npz", idpass_from_labels(frames(), [bound[x] for x in paint]))
    masks.close()
    shutil.copy2(source, out_dir / "video.mp4")
    view = str(plan.get("view", "top_down"))
    spec = SyntheticSpec(width=w, height=h, frames=t, fps=float(state["fps"]), view=view)
    centre, rows, focal = synthetic_camera(spec)
    render = {
        "schema": "bench500-render/v1",
        "status": "complete",
        "control": {"kind": "abstract_as_render", "source": str(source)},
        "camera": camera_record(spec, centre, rows, focal),
        "ray_compensated": True,
        "world_mapping": {"world_side": gr.WORLD_SIDE},
        "dressing": {"placed": 0},
        "timings": {"total_s": 0.0},
    }
    (out_dir / "render.json").write_text(json.dumps(render, indent=2))
    return {"passes": len(paint), "layers": paint}


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Arguments.

    Returns:
        0 when every control failed exactly its expected gate, 1 otherwise.
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--synthetic", type=Path, help="build a synthetic unit here and run controls")
    ap.add_argument("--root", type=Path)
    ap.add_argument("--unit", help="F/S/d of a clean real render under --root")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", type=Path, help="write the matrix JSON here")
    ap.add_argument(
        "--mark",
        action="store_true",
        help="give the synthetic unit a thin answer ring, so the faint_mark row is informative",
    )
    ap.add_argument(
        "--view", default="top_down", choices=("top_down", "side"), help="synthetic camera view"
    )
    ap.add_argument(
        "--real-v2",
        action="store_true",
        help="build the real-v2 synthetic unit (proc: puck, model: crate, geometry/material "
        "passes, descriptors) and run the v2 rows too",
    )
    ap.add_argument(
        "--abstract-state",
        type=Path,
        help="state.json of a bench sample: gate its own clip as a render (with --plan, --out)",
    )
    ap.add_argument("--plan", type=Path, help="plan compiled for --abstract-state")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.synthetic:
        paths = build_fixture(
            args.synthetic, SyntheticSpec(mark=args.mark, view=args.view, real_v2=args.real_v2)
        )
        unit = paths["units"][0]
        result = control_matrix(
            unit["render"],
            unit["plan"],
            args.synthetic / "controls",
            root=args.synthetic,
            objects_dir=paths["objects_dir"],
            assets_root=paths["assets_root"],
        )
    elif args.abstract_state and args.plan and args.out:
        clean = args.out / "abstract_render"
        abstract_render(args.abstract_state, json.loads(args.plan.read_text()), clean)
        result = control_matrix(clean, args.plan, args.out, state_path=args.abstract_state)
    elif args.root and args.unit and args.out:
        render_dir, plan_path, _ = gr.unit_paths(args.root, args.unit)
        result = control_matrix(render_dir, plan_path, args.out, root=args.root)
    else:
        ap.error(
            "give --synthetic DIR; --abstract-state, --plan and --out; or --root, --unit, --out"
        )
    print(format_matrix(result))
    for row in result["rows"]:
        print(f"{row['control']:<12} {row['summary']}")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2, default=str))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
