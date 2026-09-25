#!/usr/bin/env python3
"""Per-unit glue between ``gate_render.gate_unit`` and the real-v2 machinery (SPEC §4).

``gate_render.gate_unit`` calls into this module only on the v2 path (``UnitInputs.v2``): layer
classification (``prepare_layers``), the model presence object read, the body-visibility and
material-channel verdict details, the ``embodiment`` and ``asset_provenance`` per-layer lists,
the per-layer annotation (``channel`` / ``expected`` / ``declared`` / ``attribution`` /
``predicted_visible_frames`` / ``unexpected_pass``) and the no-video ``--predict`` record.
Everything here is pure bookkeeping over ``gate_real``'s quantities; no threshold lives here.
"""

from __future__ import annotations

import logging
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_real as real  # noqa: E402
import gate_render as gr  # noqa: E402

logger = logging.getLogger(__name__)

PREDICT_MODE = "predict"


# --------------------------------------------------------------------------------------------
# layer preparation
# --------------------------------------------------------------------------------------------


def _layer_footprint_px(g: gr.GatedLayer, raw: dict[str, Any]) -> float:
    """Median short side (px) of the layer's state boxes, the v1 compiler's footprint."""
    if g.layer.kind == "static":
        boxes = [raw.get("bbox")]
    else:
        boxes = [e.get("bbox") for e in g.layer.entries.values()]
    shorts = []
    for box in boxes:
        if isinstance(box, (list, tuple)) and len(box) == 4:
            shorts.append(
                min(abs(float(box[2]) - float(box[0])), abs(float(box[3]) - float(box[1]))) + 1.0
            )
    return float(np.median(shorts)) if shorts else 0.0


def prepare_layers(
    u: gr.UnitInputs,
    gated: Sequence[gr.GatedLayer],
    raw_layers: dict[str, dict[str, Any]],
    width: int,
    height: int,
    world_side: float,
    tilt_deg: float,
    render_meta: dict[str, Any],
    v3: bool = False,
) -> None:
    """Classify every gated layer for the v2 gates (build kind, object kind, D16, descriptor).

    Args:
        u: Unit inputs (v2).
        gated: The gated layers (mutated in place).
        raw_layers: Raw state JSON layers by id.
        width: Native width.
        height: Native height.
        world_side: World extent of the larger abstract side.
        tilt_deg: Plan camera tilt (view-class interpolation of declared values).
        render_meta: Parsed ``render.json`` (``models[]`` entries).
        v3: Extend the footprint channel and the declared view from ``model:`` to ``proc:``
            (GATE-ADAPTATION §0.4). Off keeps v2's routing byte for byte.
    """
    k = world_side / max(width, height)
    camera_mode = str((u.plan.get("camera") or {}).get("mode") or u.plan.get("view") or "top_down")
    for g in gated:
        b = dict(g.binding)
        b["archetype"] = g.archetype  # the engine may have fallen back to another archetype
        g.build, g.build_name = real.archetype_build(g.archetype)
        g.kind = real.binding_kind(b)
        fp = b.get("footprint_world")
        if not isinstance(fp, (int, float)) or fp <= 0:
            fp = _layer_footprint_px(g, raw_layers.get(g.id) or {}) * k
        g.footprint_world = float(fp)
        g.body_test = real.body_test_applies(b, g.footprint_world)
        g.descriptor = real.descriptor_for(b, u.descriptors) if u.descriptors is not None else None
        # v3 (GATE-ADAPTATION §0.4, §5.2-3): the footprint channel, the declared view and
        # embodiment were all keyed on ``build == "model"``, so none of the real-v2 relief fired
        # for a ``proc:`` catalogue -- which is what natural-2500 is. ``geometry.npz`` is already
        # written for every rigid proc: solid (blender_engine.write_geometry); only the routing
        # was missing.
        real_builds = ("model", "proc") if v3 else ("model",)
        g.declared = real.declared_view(g.descriptor, tilt_deg) if g.build in real_builds else None
        if g.declared is not None:
            fp_view = ((g.descriptor or {}).get("footprint") or {}).get(camera_mode) or {}
            if fp_view.get("overhang_frac") is not None:
                g.declared = dict(g.declared)
                g.declared["overhang_frac"] = float(fp_view["overhang_frac"])
        pid = b.get("pass_index")
        if u.geometry is not None and pid:
            g.geom_col = u.geometry.column(int(pid))
            if g.geom_col is not None and g.build in real_builds:
                g.footprint_pass = real.footprint_idpass(u.geometry, g.geom_col, int(pid))
        if g.build == "model":
            g.model_entry = real.model_entry_for(render_meta, b, g.build_name)
        g.expected = real.layer_expectation(
            b, u.plan, g.layer.rgb, camera_mode, g.descriptor, g.declared
        )


def state_cover_fn(
    u: gr.UnitInputs,
    layers: dict[str, gr.StateLayer],
    raw_layers: dict[str, dict[str, Any]],
    gated: Sequence[gr.GatedLayer],
    homs: dict[str, np.ndarray | None],
    width: int,
    height: int,
    hq: int,
    wq: int,
) -> Callable[[int, int], np.ndarray | None]:
    """``(frame, geometry col) -> quarter cells`` of a footprint the ABSTRACT shows covered.

    The v1 state occlusion (another layer painted over this one in the bench clip) enters the
    predicted visibility (gate design §3.6) as cover cells: the layer's own state mask, where
    other present layers paint over it, warped through the layer's offset-0 homography into
    render quarter cells.
    """
    by_col = {g.geom_col: g for g in gated if g.geom_col is not None}
    static_cache: dict[str, np.ndarray | None] = {}

    def mask_of(layer: gr.StateLayer, f: int) -> np.ndarray | None:
        if layer.kind == "static":
            if layer.id not in static_cache:
                static_cache[layer.id] = gr.state_mask(layer, 0, u.masks, raw_layers[layer.id])
            return static_cache[layer.id]
        return gr.state_mask(layer, f, u.masks, raw_layers[layer.id])

    def fn(f: int, col: int) -> np.ndarray | None:
        g = by_col.get(col)
        if g is None or homs.get(g.id) is None or not g.layer.present[f]:
            return None
        own = mask_of(g.layer, f)
        if own is None or not own.any():
            return None
        covered = np.zeros_like(own)
        for other in layers.values():
            if other.id == g.id or not other.present[f]:
                continue
            m = mask_of(other, f)
            if m is not None:
                covered |= m
        covered &= own
        if not covered.any():
            return None
        return gr.warp_state_quarter(covered, homs[g.id], width, height, wq, hq)

    return fn


def visibility_for(
    u: gr.UnitInputs,
    gated: Sequence[gr.GatedLayer],
    extra_cover: Callable[[int, int], np.ndarray | None] | None,
    hq: int,
    wq: int,
    n_frames: int,
) -> real.Visibility:
    """Predicted visibility from ``geometry.npz`` when present, else the plan's compile-time
    ``occlusion.predicted_visible``, else nothing (every frame counts as visible)."""
    if u.geometry is not None:
        cols = [g.geom_col for g in gated if g.geom_col is not None]
        return real.predict_visibility(u.geometry, cols, hq, wq, extra_cover)
    pids = {g.id: int(g.binding["pass_index"]) for g in gated if g.binding.get("pass_index")}
    return real.plan_visibility(u.plan, pids, n_frames)


def shadow_union_fn(
    geometry: real.Geometry, idpass: gr.IdPass, width: int, height: int
) -> Callable[[int, Sequence[int]], np.ndarray]:
    """``(frame, idpass columns) -> quarter mask`` of those passes' cast shadows.

    ``stability`` adds it to its moving-object exclusion (SPEC §4.1): a sweeping cast shadow
    is not background flicker.
    """
    hq, wq = idpass.hq, idpass.wq
    gcol = {int(pid): geometry.column(int(pid)) for pid in idpass.pass_index.tolist()}
    cache: dict[tuple[int, int], np.ndarray | None] = {}

    def fn(f: int, cols: Sequence[int]) -> np.ndarray:
        out = np.zeros((hq, wq), dtype=bool)
        for c in cols:
            gc = gcol.get(int(idpass.pass_index[c]))
            if gc is None:
                continue
            key = (f, gc)
            if key not in cache:
                poly = geometry.shadow_poly(f, gc)
                cache[key] = (
                    None if poly is None else real.raster_quarter(poly, width, height, hq, wq)
                )
            if cache[key] is not None:
                out |= cache[key]
        return out

    return fn


# --------------------------------------------------------------------------------------------
# per-layer reads
# --------------------------------------------------------------------------------------------


def model_object_read(
    g: gr.GatedLayer,
    footprint_present: np.ndarray,
    u: gr.UnitInputs,
    vis: real.Visibility,
    n_frames: int,
) -> dict[str, Any]:
    """Presence, object read (gate design §3.2): the object pass inside footprint ∪ OBB hull.

    On every frame the footprint exists and the geometry predicts at least half visible, the
    object mask must hold ``MODEL_PRESENCE_MIN_PX`` full-resolution pixels inside the
    footprint united with the OBB hull; a model that never rendered (asset failed to load,
    scaled to nothing, sunk below the ground, ``pass_index`` lost on a part) reads absent here
    while its footprint channel is fine.

    Returns:
        ``{"agree", "frames_read", "disagree_frames", "min_px"}``.
    """
    geometry, idp = u.geometry, u.idpass
    assert geometry is not None and idp is not None and g.geom_col is not None
    w, h, hq, wq = geometry.width, geometry.height, idp.hq, idp.wq
    pid = int(g.binding.get("pass_index") or 0)
    read: list[int] = []
    disagree: list[int] = []
    min_px: float | None = None
    for f in range(min(n_frames, idp.frames, geometry.frames)):
        if not footprint_present[f] or not vis.is_visible(pid, f):
            continue
        read.append(f)
        region = real.raster_quarter(geometry.footprint_poly(f, g.geom_col), w, h, hq, wq)
        hull = geometry.hull(f, g.geom_col)
        if hull is not None:
            region |= real.raster_quarter(hull, w, h, hq, wq)
        obj = idp.mask(f, g.col) if g.col is not None else np.zeros_like(region)
        px = float((obj & region).sum()) * gr.QUARTER * gr.QUARTER
        min_px = px if min_px is None else min(min_px, px)
        if px < real.MODEL_PRESENCE_MIN_PX:
            disagree.append(f)
    agree = 1.0 - len(disagree) / len(read) if read else 1.0
    return {
        "agree": gr._round(agree),
        "frames_read": len(read),
        "disagree_frames": disagree[:20],
        "min_px": gr._round(min_px),
        "min_px_required": real.MODEL_PRESENCE_MIN_PX,
    }


def albedo_distance(
    albedo_bgr: np.ndarray | None,
    crop: tuple[int, int, int, int],
    sel: np.ndarray,
    target: Sequence[float],
    emissive: bool,
    mode: str = "hue_deg",
) -> float | None:
    """Colour distance of the DiffCol albedo over the same pixels the video was read on.

    v3 (GATE-ADAPTATION §3.1) makes this the PRIMARY colour read and the beauty read the
    attribution: albedo carries no specular, no key light and no view transform, so a hue
    measured on it is the material's hue. ``mode`` matches the video read's own
    (``hue_deg`` / ``delta_e00`` / ``achromatic_chroma``) so ``value`` and ``video_value`` are
    in the same units and compare directly.

    The one filter that is DROPPED on this channel is ``DIFFUSE_CLIP_LEVEL``: it exists to
    discard a pixel whose second-largest channel has clipped under a specular highlight, and
    albedo has no highlight to clip. Keeping it here is what starves the read -- 55 of the 273
    measured colour failures carry ``value: null`` for exactly that reason.

    Returns:
        The distance, or None when fewer than ``COLOUR_MIN_PIXELS`` survive (``starved``).
    """
    if albedo_bgr is None:
        return None
    y0, y1, x0, x1 = crop
    pix = albedo_bgr[y0:y1, x0:x1][..., ::-1][sel]
    if len(pix) < gr.COLOUR_MIN_PIXELS:
        return None
    tgt = np.asarray(target, dtype=np.float64)
    if mode == "achromatic_chroma":
        core = gr.achromatic_core(pix, tgt)
        if len(core) < gr.COLOUR_MIN_PIXELS:
            return None
        lab = gr.rgb_to_lab(core)
        return float(np.median(np.hypot(lab[:, 1], lab[:, 2])))
    hue, sat, val = gr.rgb_to_hsv(pix)
    t_h, t_s, t_v = gr.rgb_to_hsv(tgt)
    if mode == "delta_e00":
        keep = np.ones(len(pix), dtype=bool)
        if float(t_v) >= 0.12:
            keep &= val >= 0.06
        if keep.sum() < gr.COLOUR_MIN_PIXELS:
            return None
        return float(gr.delta_e00(np.median(gr.rgb_to_lab(pix[keep]), axis=0), gr.rgb_to_lab(tgt)))
    v_floor = gr.diffuse_val_floor(float(t_v))
    if emissive:
        keep = (sat >= gr.EMISSIVE_MIN_SAT) & (val >= v_floor)
    else:
        keep = (sat >= gr.pastel_sat_floor(float(t_s))) & (val >= v_floor)
    if keep.sum() < gr.COLOUR_MIN_PIXELS:
        return None
    w = sat[keep]
    ang = np.radians(hue[keep])
    mean_h = math.degrees(math.atan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum()))
    return gr.hue_distance(mean_h % 360.0, float(t_h))


def albedo_hue_distance(
    albedo_bgr: np.ndarray | None,
    crop: tuple[int, int, int, int],
    sel: np.ndarray,
    target: Sequence[float],
    emissive: bool,
) -> float | None:
    """v2 name for the hue-mode albedo read (``albedo_distance``, recorded never gated)."""
    return albedo_distance(albedo_bgr, crop, sel, target, emissive, "hue_deg")


def material_detail(
    g: gr.GatedLayer, shares: Sequence[float], albedo_dists: Sequence[float], col_thr: float
) -> dict[str, Any]:
    """Material-channel extras of a model's colour record (SPEC §4.1).

    ``colourable_share`` (median of ``|matpass ∩ M| / |M|``) must reach half the descriptor's
    declared colourable share for the view: a body whose paint went to the tyres, or whose
    body material fell back to the engine's default grey, has the right hue on the wrong
    pixels or on none. ``albedo_ok`` is the DiffCol read against the same bar.
    """
    declared = (g.declared or {}).get("colourable")
    share = float(np.median(shares)) if shares else None
    bar = None if declared is None else real.COLOURABLE_SHARE_FRACTION * float(declared)
    ok = None if share is None or bar is None else bool(share >= bar)
    albedo = None
    if albedo_dists:
        arr = np.asarray(albedo_dists, dtype=np.float64)
        albedo = max(float(np.percentile(arr, 90)), float(arr[-1]))
    return {
        "channel_pixels": "matpass == pass_index ∩ object mask, eroded one cell",
        "colourable_share": gr._round(share),
        "colourable_share_min": gr._round(bar),
        "declared_colourable": declared,
        "colourable_share_ok": ok,
        "albedo_value": gr._round(albedo, 3),
        "albedo_frames": len(albedo_dists),
        "albedo_ok": None if albedo is None else bool(albedo <= col_thr),
    }


def body_verdict(
    g: gr.GatedLayer,
    base: dict[str, Any],
    frames_here: Sequence[int],
    measurable: Sequence[int],
    hidden_frames: int,
    flags: Sequence[bool],
    seen: Sequence[dict[str, Any]],
    subres_note: str,
) -> dict[str, Any]:
    """The visibility record of a tall solid under the v2 body test (SPEC §4.1, D16).

    A frame reads when at least half of the body's viewing cells are distinct from their
    nearest true-ground neighbours (beyond the body's own shadow, OBB hull and every other
    pass) OR the body-median clears the same bars against the neighbour-median; the layer
    passes on ≥ ``VIS_MIN_FRAC`` of measured frames, with no reference relaxation. The record
    carries ``measured − predicted`` ΔL*; more than ``NOISE_VISIBILITY_L`` apart is an
    ``attribution: lighting`` note even on a PASS.
    """
    expected = g.expected.get("visibility") or {}
    if not frames_here:
        return gr.entry(
            "SKIP", None, gr.VIS_MIN_FRAC, ">=", **base, note="no co-present sampled frames"
        )
    if not measurable:
        note = (
            "every measurable frame is predicted at least half hidden (geometry)"
            if hidden_frames
            else subres_note
        )
        return gr.entry("SKIP", None, gr.VIS_MIN_FRAC, ">=", **base, note=note)
    if not flags:
        return gr.entry(
            "SKIP",
            None,
            gr.VIS_MIN_FRAC,
            ">=",
            **base,
            note="no frame resolves the body at viewing scale (sub-resolution)",
        )
    frac = float(np.mean(flags))
    dl = float(np.median([s["median_rule_delta_l"] for s in seen]))
    de = float(np.median([s["median_rule_de00"] for s in seen]))
    predicted = expected.get("delta_l")
    diff = None if not isinstance(predicted, (int, float)) else round(dl - float(predicted), 3)
    detail: dict[str, Any] = {
        "body_view": {
            "fraction": gr._round(frac),
            "frames": len(flags),
            "hidden_frames_skipped": hidden_frames,
            "median_delta_l": gr._round(dl, 3),
            "median_de00": gr._round(de, 3),
            "median_cell_delta_l": gr._round(
                float(np.median([s["median_delta_l"] for s in seen])), 3
            ),
            "median_cell_de00": gr._round(float(np.median([s["median_de00"] for s in seen])), 3),
            "median_rule_frames": int(sum(1 for s in seen if s.get("median_rule_used"))),
            "predicted_delta_l": predicted,
            "predicted_de00": expected.get("de00"),
            "measured_minus_predicted_l": diff,
            "rule": {
                "view_px": gr.MARK_VIEW_PX,
                "cell_delta_l_min": gr.MARK_VIEW_DELTA_L,
                "cell_chroma_de00_min": gr.MARK_VIEW_CHROMA_DE00,
                "min_distinct_cells": gr.MARK_VIEW_MIN_DISTINCT,
                "median_delta_l_min": gr.MARK_VIEW_DELTA_L,
                "median_de00_min": gr.MARK_VIEW_CHROMA_DE00,
                "support": "M ∪ shadow_poly ∪ other passes ∪ obb hull, grown 1 cell",
            },
        }
    }
    notes = []
    if diff is not None and abs(diff) > real.NOISE_VISIBILITY_L:
        notes.append("attribution: lighting (measured contrast far from the plan's prediction)")
    status = "PASS" if frac >= gr.VIS_MIN_FRAC else "FAIL"
    extra = {"note": "; ".join(notes)} if notes else {}
    if status == "FAIL":
        extra = {
            "note": "; ".join(notes + ["body not distinct from its true ground at viewing scale"])
        }
    return gr.entry(status, gr._round(frac), gr.VIS_MIN_FRAC, ">=", **base, **detail, **extra)


# --------------------------------------------------------------------------------------------
# embodiment and provenance per-layer lists
# --------------------------------------------------------------------------------------------


def embodiment_layers(
    u: gr.UnitInputs, gated: Sequence[gr.GatedLayer], vis: real.Visibility, v3: bool = False
) -> list[dict[str, Any]]:
    """Per-layer embodiment records of every ``model:`` and ``proc:`` binding (SPEC §4.1).

    v3 (GATE-ADAPTATION §2.5.1) extends the mark from ``model:`` to ``proc:``, because the whole
    point of embodiment is that a rich body is allowed to be rich and the natural-2500
    catalogue is ``proc:``. The asymmetry is deliberate: a ``model:`` binding with no measured
    descriptor is a FAIL (it claims a fetched asset that nothing vouches for), while a
    ``proc:`` binding with no measured view class SKIPs and keeps its silhouette record, which
    is then held to the DECLARED footprint IoU (§3.3) -- never to a FAIL for a missing
    measurement it was never promised.
    """
    out: list[dict[str, Any]] = []
    thr = real.EMBODIMENT_MIN_OK_FRAC
    builds = ("model", "proc") if v3 else ("model",)
    for g in gated:
        if g.build not in builds:
            continue
        model = g.build == "model"
        base = {"layer": g.id, "pass_index": g.binding.get("pass_index"), "archetype": g.archetype}

        def missing(why: str, **extra: Any) -> None:
            status = "FAIL" if model else "SKIP"
            out.append(gr.entry(status, None, thr, ">=", **base, note=why, **extra))

        if u.geometry is None or g.geom_col is None:
            missing(real.GEOMETRY_MISSING if u.geometry is None else "pass absent from geometry")
            continue
        if u.idpass is None or g.col is None:
            missing("idpass.npz missing" if u.idpass is None else "pass_index absent from idpass")
            continue
        bars = real.embodiment_bars(g.declared)
        if bars is None:
            why = (
                "descriptor missing"
                if g.descriptor is None
                else "descriptor has no measured view_class"
            )
            if not model:
                why += "; silhouette carries shape (declared footprint IoU)"
            missing(why, declared=g.declared)
            continue
        geometry, idp = u.geometry, u.idpass
        w, h, hq, wq = geometry.width, geometry.height, idp.hq, idp.wq
        pid = int(g.binding.get("pass_index") or 0)
        stats = []
        for f in g.frames_read:
            fp = geometry.footprint_poly(f, g.geom_col)
            if fp is None or f >= idp.frames:
                continue
            fp_q = real.raster_quarter(fp, w, h, hq, wq)
            hull = geometry.hull(f, g.geom_col)
            hull_q = None if hull is None else real.raster_quarter(hull, w, h, hq, wq)
            st = real.embodiment_frame(idp.mask(f, g.col), fp_q, hull_q, vis.hidden(pid, f))
            if st is not None:
                stats.append(st)
        if not stats:
            out.append(
                gr.entry(
                    "SKIP",
                    None,
                    thr,
                    ">=",
                    **base,
                    note="no measurable frame predicted visible",
                    declared=g.declared,
                )
            )
            continue
        verdict = real.embodiment_verdict(stats, bars)
        detail = {k: v for k, v in verdict.items() if k not in ("status", "value", "threshold")}
        out.append(
            gr.entry(
                verdict["status"],
                verdict["value"],
                thr,
                ">=",
                **base,
                **detail,
                bars=bars,
                declared=g.declared,
            )
        )
    return out


def provenance_layers(
    u: gr.UnitInputs, gated: Sequence[gr.GatedLayer], gate_version: str
) -> list[dict[str, Any]]:
    """Per-layer asset_provenance records of every ``model:`` binding (SPEC §4.1)."""
    out: list[dict[str, Any]] = []
    for g in gated:
        if g.build != "model":
            continue
        base = {"layer": g.id, "pass_index": g.binding.get("pass_index"), "archetype": g.archetype}
        chk = real.provenance_check(g.descriptor, g.model_entry, u.assets_root, gate_version)
        out.append(
            gr.entry(
                "PASS" if chk["ok"] else "FAIL",
                1.0 if chk["ok"] else 0.0,
                1.0,
                ">=",
                **base,
                asset_id=g.build_name,
                checks=chk["checks"],
                licence=chk["licence"],
                sha256=chk["sha256"],
                file_sha256=chk["file_sha256"],
                **({"note": "; ".join(chk["notes"])} if chk["notes"] else {}),
            )
        )
    return out


# --------------------------------------------------------------------------------------------
# annotation and prediction
# --------------------------------------------------------------------------------------------


def _declared_for(gate: str, g: gr.GatedLayer) -> Any:
    if gate == "embodiment":
        return g.declared
    if gate == "colour" and g.build == "model":
        return {"colourable": (g.declared or {}).get("colourable")}
    if gate == "silhouette" and g.build == "proc":
        return (g.expected.get("silhouette") or {}).get("value")
    if gate == "asset_provenance":
        return (g.descriptor or {}).get("provenance")
    return None


def annotate(
    hard: dict[str, dict[str, Any]],
    gated: Sequence[gr.GatedLayer],
    vis: real.Visibility,
    albedo_ok: dict[str, bool | None],
) -> list[str]:
    """Add the v2 per-layer fields to every gated record and flag ``unexpected_pass``.

    Args:
        hard: The gate dict (per-layer records are annotated in place).
        gated: The gated layers.
        vis: Predicted visibility.
        albedo_ok: Per layer, whether the DiffCol read passed (None = unmeasured).

    Returns:
        Sorted names of the gates carrying at least one ``unexpected_pass`` layer.
    """
    by_id = {g.id: g for g in gated}
    flagged: set[str] = set()
    for gate, rec_gate in hard.items():
        for rec in rec_gate.get("per_layer") or []:
            g = by_id.get(str(rec.get("layer")))
            if g is None:
                continue
            pid = int(g.binding.get("pass_index") or 0)
            rec["channel"] = real.channel_for(
                gate, g.build, g.body_test, g.footprint_pass is not None
            )
            rec["expected"] = g.expected.get(gate)
            rec["declared"] = _declared_for(gate, g)
            rec["predicted_visible_frames"] = vis.frames_visible(pid, g.layer.present)
            rec["attribution"] = real.attribution_for(gate, rec, g.build, albedo_ok.get(g.id))
            reason = real.unexpected_reason(gate, rec, rec["expected"])
            if reason:
                rec["unexpected_pass"] = reason
                rec["notes"] = sorted(set(rec.get("notes") or []) | {real.UNEXPECTED_PASS})
                flagged.add(gate)
    return sorted(flagged)


def layer_summary(g: gr.GatedLayer) -> dict[str, Any]:
    """The v2 fields of a ``gated_layers`` entry."""
    return {
        "build": g.build,
        "build_name": g.build_name,
        "object": g.binding.get("object"),
        "kind": g.kind,
        "body_test": g.body_test,
        "footprint_world": gr._round(g.footprint_world),
        "descriptor": (g.descriptor or {}).get("key"),
        "geometry": g.geom_col is not None,
    }


def real_v2_block(u: gr.UnitInputs, vis: real.Visibility) -> dict[str, Any]:
    """The record's ``real_v2`` provenance block."""
    return {
        "geometry": None
        if u.geometry is None
        else {"passes": int(len(u.geometry.pass_index)), "frames": int(u.geometry.frames)},
        "matpass": u.matpass is not None,
        "descriptors": u.descriptors.to_dict() if u.descriptors is not None else None,
        "assets_root": str(u.assets_root) if u.assets_root else None,
        "visibility_source": vis.source,
        "noise": {
            "placement_px": real.NOISE_PLACEMENT_PX,
            "embodiment": real.NOISE_EMBODIMENT,
            "hue_deg": real.NOISE_HUE_DEG,
            "visibility_l": real.NOISE_VISIBILITY_L,
            "stability": real.NOISE_STABILITY,
        },
    }


def predict_unit(u: gr.UnitInputs) -> dict[str, Any]:
    """``gate_render.py --predict``: every layer's expected values with no video and no ID pass.

    Runs on state + plan + descriptors + ``render.json`` geometry (camera, ``geometry.npz``
    when the engine wrote it). The ``expected`` blocks are the ones ``gate_unit`` writes into
    the measured records, so a candidate can be checked against its prediction after the
    render (SPEC §4.1: round-trip discipline).

    Args:
        u: Unit inputs (a v1 plan is refused: the v1 instrument has no prediction).

    Returns:
        A ``bench500-gate/v2`` record with ``mode: predict``.

    Raises:
        GateInputError: On a v1 plan.
    """
    if not u.v2:
        raise gr.GateInputError("--predict needs a v2 plan (the v1 path has no prediction)")
    t0 = time.time()
    native = gr._native(u.state, u.plan)
    width, height, n_frames = native["width"], native["height"], native["frames"]
    hq, wq = math.ceil(height / gr.QUARTER), math.ceil(width / gr.QUARTER)
    raw_layers = {x["id"]: x for x in u.state.get("static_layers", [])}
    raw_layers.update({x["id"]: x for x in u.state.get("tracks", [])})
    layers = gr.build_state_layers(u.state, u.masks)
    gated, gated_rule = gr.resolve_gated_layers(u.plan, u.card, layers, raw_layers, u.idpass)
    view = str(u.plan.get("view", (u.plan.get("camera") or {}).get("mode", "top_down")))
    view = "side" if view == "side" else "top_down"
    render_meta = u.render or {}
    world_side = float((render_meta.get("world_mapping") or {}).get("world_side", gr.WORLD_SIDE))
    tilt_deg = float((u.plan.get("camera") or {}).get("tilt_deg", 0.0) or 0.0)
    prepare_layers(u, gated, raw_layers, width, height, world_side, tilt_deg, render_meta)
    homs: dict[str, np.ndarray | None] = {g.id: None for g in gated}
    camera_error = None
    if u.render is None:
        camera_error = "render.json missing"
    else:
        try:
            projection, _ = gr.projection_matrix(u.render, width, height)
            homs = {
                g.id: gr.plane_homography(projection, view, width, height, 0.0, world_side)
                for g in gated
            }
        except (gr.GateInputError, KeyError, ValueError, np.linalg.LinAlgError) as exc:
            camera_error = f"camera unusable: {exc}"
    cover = None
    if u.geometry is not None and camera_error is None:
        cover = state_cover_fn(u, layers, raw_layers, gated, homs, width, height, hq, wq)
    vis = visibility_for(u, gated, cover, hq, wq, n_frames)
    records = []
    for g in gated:
        pid = int(g.binding.get("pass_index") or 0)
        rec = {
            "layer": g.id,
            "element": g.binding.get("element"),
            "pass_index": pid,
            "archetype": g.archetype,
            "colour_rule": g.colour_rule,
            "answer_bearing": g.answer_bearing,
            **layer_summary(g),
            "declared": g.declared,
            "predicted_visible_frames": vis.frames_visible(pid, g.layer.present),
            "state_frames": int(g.layer.present.sum()),
            "channels": {
                gate: real.channel_for(gate, g.build, g.body_test, g.geom_col is not None)
                for gate in gr.HARD_GATES_V2[2:]
            },
            "expected": g.expected,
        }
        records.append(rec)
    return {
        "schema": gr.SCHEMA,
        "gate_version": gr.GATE_VERSION,
        "mode": PREDICT_MODE,
        "family": u.plan.get("family"),
        "sample": u.plan.get("sample"),
        "domain_index": u.plan.get("domain_index"),
        "domain_key": u.plan.get("domain_key"),
        "render_dir": str(u.render_dir),
        "plan": str(u.plan_path),
        "state": str(u.state_path),
        "native": native,
        "view": view,
        "camera_error": camera_error,
        "gated_rule": gated_rule,
        "layers": records,
        "real_v2": real_v2_block(u, vis),
        "gate_seconds": round(time.time() - t0, 2),
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
