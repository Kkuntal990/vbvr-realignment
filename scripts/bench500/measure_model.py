#!/usr/bin/env python3
"""Measure an object's declared gate quantities with the gate's own instrument (SPEC §2.1, §4).

The ``measured`` block of an object descriptor (``configs/bench500/objects/<key>.json``) --
``view_class[tilt] = {cover, ratio, colourable}``, ``albedo_lab``, ``top_fill``,
``top_mean_rgb``, ``anchor``, ``faces``, ``bbox_m`` -- is what the ``embodiment`` and material
``colour`` gates compare a render against. SPEC §4.1: "one instrument for declared and
measured", so every quantity here is computed by the same functions ``gate_render`` /
``gate_real`` use on a production render (``embodiment_frame``, ``material_mask_q``,
``raster_quarter``, ``rgb_to_lab``); a change to a gate function invalidates every descriptor,
which record the ``gate_version`` they were measured under (a mismatch is an
``asset_provenance`` FAIL until re-measured).

Inputs are the model rendered ALONE on its proxy footprint (the shape classes it ``accepts``)
at the three view classes (tilt 0, 12 and 30 degrees), 4 spp, with the engine's quarter-res
object-index pass, material-index pass and geometry -- one probe directory per view::

    <probe-dir>/0/{idpass.npz, matpass.npz, geometry.npz[, render.json, frame_0000.png]}
    <probe-dir>/12/...
    <probe-dir>/30/...

Pilot scope (SPEC §5): no pilot staging binds a mesh, so ``--blend`` (render the probes with
Blender first) is a documented stub -- the probe render belongs to the engine's ``model:``
loader (it must set ``pass_index`` on every part and ``material.pass_index`` on colourable
slots, exactly as production does). ``--probe-dir`` and the mask-level API are complete and
tested; ``gate_controls.py`` declares its synthetic model through them.

Example:
    python scripts/bench500/measure_model.py --descriptor configs/bench500/objects/toy_car.json \\
        --probe-dir /outputs/bench500-blender/assets/probes/toy_car --pass-index 1
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_real as real  # noqa: E402
import gate_render as gr  # noqa: E402

logger = logging.getLogger(__name__)

MEASURE_TOOL = "measure_model.py"
VIEW_DIRS = ("0", "12", "30")
DEFAULT_PASS_INDEX = 1


@dataclass
class ViewMeasure:
    """Declared quantities of one view class (medians over the probe's frames)."""

    cover: float | None
    ratio: float | None
    colourable: float | None
    frames: int
    object_cells: float | None = None
    footprint_cells: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """The ``measured.view_class[<tilt>]`` entry."""
        d = asdict(self)
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def measure_masks(
    object_q: Sequence[np.ndarray],
    footprint_q: Sequence[np.ndarray],
    hull_q: Sequence[np.ndarray | None],
    material_q: Sequence[np.ndarray | None],
) -> ViewMeasure:
    """Declare ``cover`` / ``ratio`` / ``colourable`` from per-frame quarter masks.

    ``cover`` and ``ratio`` come from ``gate_real.embodiment_frame`` (the gate's own read, so
    a correct build reproduces them to within rasterisation noise); ``colourable`` is
    ``|material ∩ object| / |object|``, the material channel's share.

    Args:
        object_q: Per-frame object masks ``M``.
        footprint_q: Per-frame rasterised footprints ``F``.
        hull_q: Per-frame OBB hulls (None entries skip the inside read).
        material_q: Per-frame colourable-material masks (None = unmeasured).

    Returns:
        The view's medians (None where nothing measured).
    """
    covers, ratios, colourables, obj_cells, fp_cells = [], [], [], [], []
    for obj, fp, hull, mat in zip(object_q, footprint_q, hull_q, material_q):
        st = real.embodiment_frame(obj, fp, hull)
        if st is None:
            continue
        covers.append(st["cover"])
        ratios.append(st["extent"])
        obj_cells.append(st["object_cells"])
        fp_cells.append(st["footprint_cells"])
        if mat is not None and st["object_cells"] > 0:
            colourables.append(
                float((np.asarray(mat, bool) & np.asarray(obj, bool)).sum()) / st["object_cells"]
            )

    def med(vals: Sequence[float]) -> float | None:
        return float(np.median(vals)) if vals else None

    return ViewMeasure(
        med(covers), med(ratios), med(colourables), len(covers), med(obj_cells), med(fp_cells)
    )


def measure_passes(
    idpass: gr.IdPass,
    matpass: gr.IdPass | None,
    geometry: real.Geometry,
    pass_index: int,
    frames: Sequence[int] | None = None,
) -> ViewMeasure:
    """Declare one view from the engine's passes (what a probe directory holds).

    Args:
        idpass: Object-index pass of the probe render.
        matpass: Material-index pass, or None (``colourable`` stays None).
        geometry: The probe's ``geometry.npz``.
        pass_index: The model's pass index.
        frames: Frames to read (default: every frame the object pass shows it on).

    Returns:
        The view's declared values.

    Raises:
        GateInputError: When the pass index is absent from the object pass or the geometry.
    """
    col, gcol = idpass.column(pass_index), geometry.column(pass_index)
    if col is None:
        raise gr.GateInputError(f"pass {pass_index} absent from idpass")
    if gcol is None:
        raise gr.GateInputError(f"pass {pass_index} absent from geometry")
    w, h, hq, wq = geometry.width, geometry.height, idpass.hq, idpass.wq
    if frames is None:
        frames = [f for f in range(min(idpass.frames, geometry.frames)) if idpass.count[f, col] > 0]
    obj, fp, hull, mat = [], [], [], []
    for f in frames:
        poly = geometry.footprint_poly(f, gcol)
        if poly is None:
            continue
        obj.append(idpass.mask(f, col))
        fp.append(real.raster_quarter(poly, w, h, hq, wq))
        hp = geometry.hull(f, gcol)
        hull.append(None if hp is None else real.raster_quarter(hp, w, h, hq, wq))
        mat.append(real.material_mask_q(matpass, f, pass_index))
    return measure_masks(obj, fp, hull, mat)


def albedo_lab(rgb_pixels: np.ndarray) -> list[float] | None:
    """Median CIELAB of a model's colourable pixels at unit tint (``measured.albedo_lab``)."""
    pix = np.asarray(rgb_pixels, dtype=np.float64).reshape(-1, 3)
    if len(pix) < gr.COLOUR_MIN_PIXELS:
        return None
    lab = gr.rgb_to_lab(pix)
    return [round(float(v), 3) for v in np.median(lab, axis=0)]


def top_fill(object_q: np.ndarray, footprint_q: np.ndarray) -> float | None:
    """Share of the top-down footprint the silhouette fills (the ingest ``top_fill`` bar)."""
    fp = np.asarray(footprint_q, bool)
    if not fp.any():
        return None
    return round(float((np.asarray(object_q, bool) & fp).sum()) / float(fp.sum()), 4)


def measured_block(
    views: dict[str, ViewMeasure],
    albedo: list[float] | None = None,
    roughness_min: float | None = None,
    top_fill_value: float | None = None,
    top_mean_rgb: Sequence[float] | None = None,
    anchor: str = "base",
    faces: int | None = None,
    bbox_m: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Assemble the descriptor's ``measured`` block (SPEC §2.1), stamped with the gate version.

    Args:
        views: ``{"0": ..., "12": ..., "30": ...}`` view measures.
        albedo: ``albedo_lab``.
        roughness_min: Lowest roughness on a colourable material.
        top_fill_value: Top-down fill.
        top_mean_rgb: Mean top-down colour when not tintable.
        anchor: ``centroid`` (proc) or ``base`` (model), D3.
        faces: Face count after decimation.
        bbox_m: Bounding box in metres.

    Returns:
        The block.
    """
    return {
        "gate_version": gr.GATE_VERSION,
        "tool": MEASURE_TOOL,
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "view_class": {k: v.to_dict() for k, v in views.items()},
        "albedo_lab": albedo,
        "roughness_min": roughness_min,
        "top_fill": top_fill_value,
        "top_mean_rgb": None
        if top_mean_rgb is None
        else [round(float(c), 1) for c in top_mean_rgb],
        "anchor": anchor,
        "faces": faces,
        "bbox_m": None if bbox_m is None else [round(float(v), 4) for v in bbox_m],
    }


def measure_probe_dir(
    probe_dir: Path, pass_index: int
) -> tuple[dict[str, ViewMeasure], dict[str, Any]]:
    """Measure every view directory under a probe root.

    Args:
        probe_dir: Root holding ``0/``, ``12/``, ``30/`` (any subset).
        pass_index: The model's pass index in the probes.

    Returns:
        ``(views, extras)`` where extras carry ``albedo_lab`` / ``top_fill`` when a frame image
        and a top-down view exist.

    Raises:
        GateInputError: When no view directory holds an object pass and geometry.
    """
    views: dict[str, ViewMeasure] = {}
    extras: dict[str, Any] = {"albedo_lab": None, "top_fill": None}
    for name in VIEW_DIRS:
        vdir = probe_dir / name
        if not (vdir / "idpass.npz").exists() or not (vdir / "geometry.npz").exists():
            continue
        idp = gr.load_idpass(vdir / "idpass.npz")
        mat = gr.load_idpass(vdir / "matpass.npz") if (vdir / "matpass.npz").exists() else None
        geom = real.load_geometry(vdir / "geometry.npz")
        views[name] = measure_passes(idp, mat, geom, pass_index)
        if name == "0":
            col, gcol = idp.column(pass_index), geom.column(pass_index)
            if col is not None and gcol is not None:
                f0 = next((f for f in range(idp.frames) if idp.count[f, col] > 0), None)
                if f0 is not None:
                    fp = real.raster_quarter(
                        geom.footprint_poly(f0, gcol), geom.width, geom.height, idp.hq, idp.wq
                    )
                    extras["top_fill"] = top_fill(idp.mask(f0, col), fp)
                    frame = next(iter(sorted(vdir.glob("frame_*.png"))), None)
                    mm = real.material_mask_q(mat, f0, pass_index)
                    if frame is not None and mm is not None:
                        img = cv2.imread(str(frame), cv2.IMREAD_COLOR)
                        if img is not None:
                            sel = gr.upsample_quarter(
                                mm & idp.mask(f0, col), img.shape[0], img.shape[1]
                            )
                            extras["albedo_lab"] = albedo_lab(img[sel][..., ::-1])
    if not views:
        raise gr.GateInputError(
            f"no view directory with idpass.npz + geometry.npz under {probe_dir}"
        )
    return views, extras


def write_measured(descriptor_path: Path, block: dict[str, Any], out: Path | None = None) -> Path:
    """Write the ``measured`` block into a descriptor (in place unless ``out`` is given)."""
    desc = json.loads(descriptor_path.read_text())
    if desc.get("schema") != real.OBJECT_SCHEMA:
        raise gr.GateInputError(f"{descriptor_path}: schema {desc.get('schema')!r}")
    desc["measured"] = block
    target = out or descriptor_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(desc, indent=1) + "\n")
    return target


def render_probes(blend: Path, descriptor: dict[str, Any], probe_dir: Path) -> None:
    """Render the three probe views of a baked model (pilot stub, SPEC §5).

    The probe is the engine's job: the model appended from ``<id>.blend`` (one object named
    ``<id>``, Z-up, origin at base centre, metres), placed on its proxy footprint on an L* 85
    ground, ``pass_index`` on every part and ``material.pass_index`` on colourable slots, at
    tilts 0/12/30, writing ``idpass.npz`` / ``matpass.npz`` / ``geometry.npz`` per view. No
    pilot staging binds a mesh, so this remains a stub that names the seam.

    Raises:
        NotImplementedError: Always, until the engine's ``model:`` loader exposes a probe.
    """
    raise NotImplementedError(
        "measure_model --blend needs the engine's model: probe render "
        f"(blender_engine.py, SPEC §1 bake + §4 geometry outputs) for {blend} -> {probe_dir}; "
        "run it, then measure with --probe-dir"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Arguments.

    Returns:
        0 when the descriptor was written, 2 on an input error.
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--descriptor", type=Path, required=True, help="bench500-object/v1 JSON")
    ap.add_argument("--probe-dir", type=Path, help="root with 0/, 12/, 30/ probe renders")
    ap.add_argument("--blend", type=Path, help="baked <id>.blend to render the probes from")
    ap.add_argument("--pass-index", type=int, default=DEFAULT_PASS_INDEX)
    ap.add_argument("--out", type=Path, help="write here instead of in place")
    ap.add_argument("--roughness-min", type=float, default=None)
    ap.add_argument("--faces", type=int, default=None)
    ap.add_argument("--bbox-m", type=float, nargs=3, default=None)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        desc = json.loads(args.descriptor.read_text())
        if args.blend is not None:
            probe_dir = args.probe_dir or args.blend.parent / "probes"
            render_probes(args.blend, desc, probe_dir)
        elif args.probe_dir is None:
            ap.error("give --probe-dir (or --blend)")
        else:
            probe_dir = args.probe_dir
        views, extras = measure_probe_dir(probe_dir, args.pass_index)
        build_kind = (desc.get("build") or {}).get("kind")
        block = measured_block(
            views,
            albedo=extras["albedo_lab"],
            roughness_min=args.roughness_min,
            top_fill_value=extras["top_fill"],
            anchor="base" if build_kind == "model" else "centroid",
            faces=args.faces,
            bbox_m=args.bbox_m,
        )
        target = write_measured(args.descriptor, block, args.out)
    except (gr.GateInputError, OSError, ValueError, NotImplementedError) as exc:
        logger.error("%s", exc)
        return 2
    logger.info("%s: measured %s", target, sorted(views))
    return 0


if __name__ == "__main__":
    sys.exit(main())
