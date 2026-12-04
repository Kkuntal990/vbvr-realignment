#!/usr/bin/env python3
"""CPU measurements for stored natural-campaign probes and encoded sequences.

This reports source-component presence, calibrated placement and silhouette evidence.
It does not certify physical identity, naturalness, or the task answer. Sparse probe
row indices are explicitly mapped to source frame indices. Props have no source
binding and are excluded. Native ID-pass coordinates and displayed PNG coordinates
are distinct: intentional 1280px presentation is recorded, never rejected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "scripts/bench500"
if not BASE.exists():
    BASE = ROOT.parent / "vbvr-bench500-blender/scripts/bench500"
sys.path.insert(0, str(BASE))

import gate_render as gates  # noqa: E402

SCHEMA = "blender-natural-2500-geometry-measurements/v1"
THIN_CLASSES = {"ring", "line", "polyline", "curve", "arrow"}


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite(value):
    return None if not np.isfinite(value) else round(float(value), 5)


def box(mask):
    y, x = np.nonzero(mask)
    return [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if len(x) else None


def centre(mask):
    y, x = np.nonzero(mask)
    return np.array([x.mean(), y.mean()]) if len(x) else None


def iou(a, b):
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else None


def resolve_state(plan, render, explicit, state_roots):
    """Choose a source state matching this exact render, not a later recovery revision."""
    candidates = [Path(explicit)] if explicit else []
    candidates.extend(Path(value) for value in [plan.get("state"), render.get("state")] if value)
    candidates.extend(
        Path(root) / plan["family"] / plan["sample"] / "state.json" for root in state_roots
    )
    expected = render.get("state_sha256") or plan.get("natural_audit", {}).get("state_sha256")
    existing = []
    for path in candidates:
        if not path.is_file():
            continue
        existing.append(str(path))
        if not expected or digest(path) == expected:
            return path
    raise ValueError(
        f"No readable state matches render source hash {expected}; candidates={existing}"
    )


def video_measurements(path, state):
    """Decode the entire encoded stream and retain actual dimensions, count and rate."""
    cap = cv2.VideoCapture(str(path))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    frames, shape, shape_changes, black = 0, None, [], []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        current = (image.shape[1], image.shape[0])
        if shape is None:
            shape = current
        elif current != shape:
            shape_changes.append(frames)
        if float(np.percentile(gates.display_luma(image), 99)) < 0.04:
            black.append(frames)
        frames += 1
    cap.release()
    errors = []
    if frames != int(state["frames"]):
        errors.append("decoded_frame_count_differs_from_source")
    if not math.isfinite(fps) or abs(fps - float(state["fps"])) > 0.01:
        errors.append("encoded_fps_differs_from_source")
    if shape_changes:
        errors.append("frame_dimensions_change_inside_video")
    return {
        "path": str(path),
        "decoded_frames": frames,
        "source_frames": state["frames"],
        "fps": finite(fps),
        "source_fps": state["fps"],
        "resolution": shape,
        "native_resolution": [state["width"], state["height"]],
        "resolution_changed": shape != (state["width"], state["height"]),
        "black_frames": black,
        "errors": errors,
        "format_verified": not errors,
        "sha256": digest(path),
    }


def _verify(render_dir, plan_path, state_path, state_roots, check_video):
    render_dir = Path(render_dir)
    plan_path = Path(plan_path) if plan_path else render_dir / "plan.json"
    plan, render = read(plan_path), read(render_dir / "render.json")
    state_path = resolve_state(plan, render, state_path, state_roots)
    state = read(state_path)
    complete = read(render_dir / "complete.json") if (render_dir / "complete.json").exists() else {}
    plan_sha = digest(plan_path)
    if render.get("plan_sha256") and render["plan_sha256"] != plan_sha:
        raise ValueError("Plan content does not match the rendered plan hash")
    mask_path = state_path.with_name("masks.npz")
    mask_sha = digest(mask_path) if mask_path.exists() else None
    expected_mask = complete.get("source_fingerprint", {}).get("masks.npz")
    if expected_mask and expected_mask != mask_sha:
        raise ValueError("Source masks do not match the completed render fingerprint")
    report = {
        "schema": SCHEMA,
        "status": "measured",
        "family": plan.get("family", state["family"]),
        "sample": plan.get("sample", state["sample"]),
        "variant": plan.get("domain_index"),
        "bundle_id": complete.get("bundle_id"),
        "plan_sha256": plan_sha,
        "render_sha256": digest(render_dir / "render.json"),
        "state_sha256": digest(state_path),
        "masks_sha256": mask_sha,
        "state_path": str(state_path),
        "scope": "sampled projected component geometry",
        "semantic_certification": False,
        "visual_quality_certification": False,
        "thresholds_are_diagnostic": True,
        "exceptions": [],
        "findings": [],
        "layers": [],
        "excluded_bindings": [],
        "props_included": False,
    }
    if not (render_dir / "idpass.npz").exists():
        report.update(
            status="no_inherited_idpass",
            scope="bespoke physical renderer; source-plane comparison is inapplicable",
        )
        report["exceptions"].append(
            "No source-bound ID pass. Review bespoke physics/geometry contract."
        )
        if check_video and (render_dir / "video.mp4").exists():
            report["video"] = video_measurements(render_dir / "video.mp4", state)
        return report
    idp = gates.load_idpass(render_dir / "idpass.npz")
    with np.load(render_dir / "idpass.npz") as arrays:
        frame_ids = (
            arrays["frames"].astype(int).tolist() if "frames" in arrays else list(range(idp.frames))
        )
    # load_idpass expands sparse rows onto the source-frame axis. The NPZ
    # frame list remains the authoritative list of frames actually captured.
    if not frame_ids or len(set(frame_ids)) != len(frame_ids):
        raise ValueError("ID-pass row/source-frame mapping is invalid")
    if any(f < 0 or f >= state["frames"] or f >= idp.frames for f in frame_ids):
        raise ValueError("ID pass refers to a frame outside the source sequence")
    images = {}
    for name, f in (render.get("probe_frames") or {}).items():
        path = render_dir / f"probe_{name}.png"
        if not path.exists():
            raise ValueError(f"Declared probe PNG is absent: {path}")
        im = cv2.imread(str(path))
        if im is None:
            raise ValueError(f"Unreadable probe PNG: {path}")
        images[int(f)] = im
    dimensions = sorted({(im.shape[1], im.shape[0]) for im in images.values()})
    if len(dimensions) > 1:
        raise ValueError("Probe frames have inconsistent display dimensions")
    display = dimensions[0] if dimensions else (idp.width, idp.height)
    scale = np.array([display[0] / idp.width, display[1] / idp.height])
    report["coordinates"] = {
        "source_resolution": [state["width"], state["height"]],
        "idpass_resolution": [idp.width, idp.height],
        "display_resolution": display,
        "display_per_id_pixel": scale.tolist(),
        "quarter_mask_shape": [idp.hq, idp.wq],
        "intentional_display_resize_allowed": True,
    }
    report["source_frames_measured"] = frame_ids
    report["full_source_timeline_measured"] = len(frame_ids) == state["frames"]
    projection, position = gates.projection_matrix(render, idp.width, idp.height)
    view = "side" if plan.get("view") == "side" else "top_down"
    side = float(render.get("world_mapping", {}).get("world_side", 10))
    compensated = gates.ray_compensation(render)
    if (state["width"], state["height"]) != (idp.width, idp.height):
        raise ValueError(
            "Stored ID geometry differs from source canvas; explicit camera remap required"
        )
    place_threshold = max(6.0, 0.015 * math.hypot(idp.width, idp.height))
    report["diagnostic_bounds"] = {
        "centroid_error_id_pixels_max": place_threshold,
        "solid_aligned_silhouette_iou_min": 0.5,
        "mark_aligned_silhouette_iou_min": 0.75,
        "quarter_mask_min_measurable_cells": 8,
        "presence_visible_id_pixels_min": 1,
    }
    masks = gates.StateMasks(
        state_path.with_name("masks.npz"), state["width"], state["height"], state["frames"]
    )
    try:
        layers = gates.build_state_layers(state, masks)
        planned = {binding["layer"]: binding for binding in plan.get("bindings", [])}
        runtimes = {binding["layer"]: binding for binding in render.get("bindings", [])}
        source_cols = {
            col
            for lid, binding in planned.items()
            if binding.get("build") is not False and not binding.get("absorbed_by")
            for col in [
                idp.column(
                    runtimes.get(lid, {}).get("pass_index") or binding.get("pass_index") or -1
                )
            ]
            if col is not None
        }
        visible_union = {f: idp.union(f, sorted(source_cols)) for f in frame_ids}
        element_counts = defaultdict(Counter)
        for lid, layer in layers.items():
            binding = planned.get(lid)
            if binding is None:
                report["excluded_bindings"].append({"layer": lid, "reason": "source_layer_unbound"})
                continue
            if binding.get("build") is False or binding.get("absorbed_by"):
                report["excluded_bindings"].append(
                    {
                        "layer": lid,
                        "element": binding.get("element"),
                        "reason": "disabled_or_absorbed",
                        "absorbed_by": binding.get("absorbed_by"),
                    }
                )
                continue
            runtime = runtimes.get(lid, {})
            pass_index = runtime.get("pass_index", binding.get("pass_index"))
            col = idp.column(pass_index) if pass_index is not None else None
            element = binding.get("element") or "unbound_source_mark"
            group = {
                "layer": lid,
                "element": element,
                "source_component_kind": layer.kind,
                "shape_class": layer.shape_class,
                "natural_role": binding.get("natural_role"),
                "archetype": runtime.get("archetype", binding.get("archetype")),
                "answer_bearing": binding.get("answer_bearing", False),
                "pass_index": pass_index,
                "frames": [],
                "exceptions": [],
            }
            if col is None:
                group["exceptions"].append("Built source component has no captured ID-pass column")
                report["findings"].append(
                    {"layer": lid, "element": element, "kind": "missing_id_column"}
                )
            offset = 0.0
            if not compensated:
                offset = float(binding.get("height_world") or runtime.get("depth_world") or 0) / 2
                if view == "side":
                    offset *= 1 if position is None or position[1] <= 0 else -1
                else:
                    offset *= 1 if position is None or position[2] >= 0 else -1
            hom = gates.plane_homography(projection, view, idp.width, idp.height, offset, side)
            for row, f in enumerate(frame_ids):
                expected = bool(layer.present[f])
                count = int(idp.count[f, col]) if col is not None else 0
                seen = count >= 1
                result = {
                    "stored_idpass_row": row,
                    "expanded_idpass_index": f,
                    "source_frame": f,
                    "source_present": expected,
                    "render_present": seen,
                    "visible_id_pixels": count,
                    "exceptions": [],
                }
                source_mask = masks.frame(layer, f) if expected else None
                if source_mask is None and expected:
                    result["exceptions"].append("No exact source mask; silhouette not measured")
                if source_mask is not None:
                    full = cv2.warpPerspective(
                        source_mask.astype(np.uint8),
                        hom,
                        (idp.width, idp.height),
                        flags=cv2.INTER_NEAREST,
                    ).astype(bool)
                    target = gates.warp_state_quarter(
                        source_mask, hom, idp.width, idp.height, idp.wq, idp.hq
                    )
                    predicted = centre(full)
                    actual = (
                        idp.mask(f, col)
                        if col is not None
                        else np.zeros((idp.hq, idp.wq), dtype=bool)
                    )
                    others = visible_union[f] & ~actual
                    overlap = (
                        float((target & others).sum() / target.sum()) if target.any() else None
                    )
                    result.update(
                        projected_source_pixels=int(full.sum()),
                        projected_source_bbox=box(full),
                        source_quarter_cells=int(target.sum()),
                        projected_area_overlapped_by_other_source_ids_fraction=overlap,
                    )
                    if overlap is not None and overlap > 0.1:
                        result["exceptions"].append(
                            "Other source-bound IDs overlap the projected component; "
                            "visible silhouettes do not measure its complete geometry"
                        )
                    contours, _ = cv2.findContours(
                        full.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE
                    )
                    perimeter = sum(cv2.arcLength(c, True) for c in contours)
                    estimated_width = 2 * full.sum() / max(1, perimeter)
                    thin = layer.shape_class in THIN_CLASSES or estimated_width < 4
                    result["estimated_mask_width_id_px"] = finite(estimated_width)
                    if thin:
                        result["exceptions"].append(
                            "Thin source mark: quarter-mask sampling, edge dilation and "
                            "antialiasing make IoU/centroid alignment unreliable; "
                            "retain full-pixel presence, bbox and thickness ratio"
                        )
                    if not full.any():
                        result["exceptions"].append("Source component projects to no whole pixel")
                    if seen and predicted is not None and col is not None:
                        observed = idp.centroid[f, col]
                        delta = observed - predicted
                        result.update(
                            expected_centroid_id_px=predicted.tolist(),
                            observed_centroid_id_px=observed.astype(float).tolist(),
                            centroid_error_id_px=finite(np.linalg.norm(delta)),
                            centroid_error_display_px=finite(np.linalg.norm(delta * scale)),
                            observed_bbox_id_px=idp.bbox[f, col].astype(int).tolist(),
                            bbox_error_max_id_px=finite(
                                np.max(np.abs(idp.bbox[f, col] - box(full)))
                            ),
                            area_ratio_observed_to_projected=finite(count / full.sum()),
                        )
                        result["projected_silhouette_iou"] = iou(target, actual)
                        ta, ob = centre(target), centre(actual)
                        if (
                            min(int(target.sum()), int(actual.sum())) < 8
                            or ta is None
                            or ob is None
                        ):
                            result["exceptions"].append(
                                "Quarter mask undersamples thin/small component; "
                                "use full-pixel presence and bbox evidence"
                            )
                        else:
                            # Use the full-resolution centroid difference. Quarter
                            # downsampling can leave only one side of a thin outline.
                            shift = np.array(
                                [
                                    [1, 0, -delta[0] * idp.wq / idp.width],
                                    [0, 1, -delta[1] * idp.hq / idp.height],
                                ],
                                np.float32,
                            )
                            aligned = cv2.warpAffine(
                                actual.astype(np.uint8),
                                shift,
                                (idp.wq, idp.hq),
                                flags=cv2.INTER_NEAREST,
                            ).astype(bool)
                            result["centroid_aligned_silhouette_iou"] = iou(target, aligned)
                            threshold = 0.75 if layer.shape_class in THIN_CLASSES else 0.5
                            if (
                                not thin
                                and not (overlap is not None and overlap > 0.1)
                                and result["centroid_aligned_silhouette_iou"] < threshold
                            ):
                                report["findings"].append(
                                    {
                                        "layer": lid,
                                        "element": element,
                                        "frame": f,
                                        "kind": "silhouette_below_diagnostic_bound",
                                    }
                                )
                        if result["centroid_error_id_px"] > place_threshold and not thin:
                            report["findings"].append(
                                {
                                    "layer": lid,
                                    "element": element,
                                    "frame": f,
                                    "kind": "centroid_outside_diagnostic_bound",
                                }
                            )
                if expected != seen:
                    kind = (
                        "source_component_has_no_visible_id_pixels"
                        if expected
                        else "unexpected_source_component"
                    )
                    report["findings"].append(
                        {"layer": lid, "element": element, "frame": f, "kind": kind}
                    )
                element_counts[element]["source_component_observations"] += int(expected)
                element_counts[element]["render_component_observations"] += int(seen)
                group["frames"].append(result)
            report["layers"].append(group)
        report["element_summary"] = {key: dict(value) for key, value in element_counts.items()}
        report["note"] = (
            "Component counts are not physical actor counts; "
            "material/semantic review remains separate."
        )
    finally:
        masks.close()
    if check_video and (render_dir / "video.mp4").exists():
        report["video"] = video_measurements(render_dir / "video.mp4", state)
    report["finding_counts"] = dict(Counter(item["kind"] for item in report["findings"]))
    return report


def verify_render(
    render_dir: Path | str,
    plan_path: Path | str | None = None,
    state_path: Path | str | None = None,
    *,
    state_roots=(),
    check_video=True,
) -> dict[str, Any]:
    """Return diagnostic evidence or an explicit input error; never alter accepted markers."""
    try:
        return _verify(render_dir, plan_path, state_path, state_roots, check_video)
    except Exception as exc:
        return {
            "schema": SCHEMA,
            "status": "error",
            "render_dir": str(render_dir),
            "error": f"{type(exc).__name__}: {exc}",
            "semantic_certification": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--state-root", type=Path, action="append", default=[])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--no-video", action="store_true")
    args = parser.parse_args()
    record = verify_render(
        args.render,
        args.plan,
        args.state,
        state_roots=args.state_root,
        check_video=not args.no_video,
    )
    out = args.out or args.render / "geometry-measurements.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                k: record.get(k)
                for k in ["status", "family", "sample", "variant", "finding_counts", "error"]
            }
        )
    )
    return int(record["status"] == "error")


if __name__ == "__main__":
    raise SystemExit(main())
