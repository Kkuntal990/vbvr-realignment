#!/usr/bin/env python3
"""Recover G273 fixed tanks/liquid levels, two rigid cube tracks and timed answer ring.

Measured image kinematics, not a newly simulated density/force model. Native
30fps and the selected side are checked against the actual per-sample prompt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from recover_alignment import read_frames

VERSION = "g273-measured-buoyancy-v1"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def iou(a, b):
    union = np.count_nonzero(a | b)
    return float(np.count_nonzero(a & b) / union) if union else 1.0


def components(mask, minimum=100):
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    return [
        {
            "mask": labels == i,
            "bbox": [
                int(stats[i, 0]),
                int(stats[i, 1]),
                int(stats[i, 0] + stats[i, 2] - 1),
                int(stats[i, 1] + stats[i, 3] - 1),
            ],
            "area": int(stats[i, 4]),
            "centre": centres[i],
        }
        for i in range(1, count)
        if stats[i, 4] > minimum
    ]


def box_mask(shape, box):
    yy, xx = np.indices(shape)
    return (xx >= box[0]) & (xx <= box[2]) & (yy >= box[1]) & (yy <= box[3])


def polygon(box):
    x0, y0, x1, y1 = box
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def yellow(frame):
    r, g, b = np.moveaxis(frame.astype(np.int16), -1, 0)
    return (r > 190) & (g > 140) & (b < 90)


def liquid(frame):
    r, g, b = np.moveaxis(frame.astype(np.int16), -1, 0)
    return (r < 100) & (g > 110) & (b > 120) & (g < 220)


def marker(frame):
    r, g, b = np.moveaxis(frame.astype(np.int16), -1, 0)
    red = (r > 150) & (g < 150) & (r > g + 60) & (r > b + 60)
    found = [
        c
        for c in components(red, 700)
        if c["bbox"][2] - c["bbox"][0] > 110 and c["bbox"][3] - c["bbox"][1] > 110
    ]
    if not found:
        return None
    if len(found) != 1:
        raise ValueError("Ambiguous answer ring")
    found = found[0]
    x0, y0, x1, y1 = found["bbox"]
    local = ~found["mask"][y0 : y1 + 1, x0 : x1 + 1]
    holes = [
        c
        for c in components(local, 5000)
        if min(c["bbox"][:2]) > 0 and c["bbox"][2] < x1 - x0 and c["bbox"][3] < y1 - y0
    ]
    if len(holes) != 1:
        raise ValueError("Answer outline no longer has one large hollow interior")
    hb = holes[0]["bbox"]
    inner = [hb[0] + x0, hb[1] + y0, hb[2] + x0, hb[3] + y0]
    fitted = box_mask(frame.shape[:2], found["bbox"]) & ~box_mask(frame.shape[:2], inner)
    fit = iou(fitted, found["mask"])
    a = cv2.distanceTransform((~fitted).astype(np.uint8), cv2.DIST_L2, 5)
    b = cv2.distanceTransform((~found["mask"]).astype(np.uint8), cv2.DIST_L2, 5)
    boundary_error = max(float(a[found["mask"]].max()), float(b[fitted].max()))
    if fit < 0.90 or boundary_error > 1.5:
        raise ValueError(f"Answer rectangle mismatch: {fit}, boundary={boundary_error}")
    return {
        **found,
        "inner_bbox": inner,
        "fitted_mask": fitted,
        "iou": fit,
        "boundary_error_px": boundary_error,
        "rgb": np.median(frame[found["mask"]], axis=0).round().astype(int).tolist(),
    }


def recover(directory, provenance, out):
    video = directory / "ground_truth.mp4"
    if sha(video) != provenance["source_sha256"]:
        raise ValueError("Actual source SHA differs from audited original")
    frames, fps = read_frames(video)
    n = len(frames)
    shape = frames[0].shape[:2]
    h, w = shape
    if (n, fps, w, h) != (210, 30, 1024, 1024):
        raise ValueError("Native G273 timing/dimensions changed")
    first = frames[0]
    bg = np.median(first[:30, :30].reshape(-1, 3), axis=0).round().astype(int)
    liquids = sorted(components(liquid(first), 10000), key=lambda c: c["bbox"][0])
    if len(liquids) != 2:
        raise ValueError("Expected two independent liquid bodies")
    tanks = []
    # Border colour and thickness vary across samples. Codec colour bleed can
    # disconnect walls at the liquid surface; fit the four long straight edges
    # independently, anchored by the two observed liquid bodies.
    luminance = first.mean(axis=2)
    for body in liquids:
        lx0, ly0, lx1, ly1 = body["bbox"]
        head = luminance[40 : ly0 // 2, lx0 + 15 : lx1 - 15].mean(axis=1)
        top_rows = np.flatnonzero(head < min(float(np.median(head)) - 30, 200)) + 40
        if not 1 <= len(top_rows) <= 6 or np.ptp(top_rows) != len(top_rows) - 1:
            raise ValueError("No unique horizontal top edge")
        ty = int(top_rows[0])
        edges = []
        for lx in (lx0, lx1):
            xs = np.arange(lx - 8, lx + 9)
            values = np.median(luminance[ty + 15 : ly0 - 15, xs], axis=0)
            chosen = xs[values < min(float(np.median(head)) - 30, 200)]
            if not 1 <= len(chosen) <= 6 or np.ptp(chosen) != len(chosen) - 1:
                raise ValueError("No unique vertical tank edge")
            edges.append(chosen)
        ys = np.arange(ly1 - 6, ly1 + 9)
        strip = first[ys, lx0 + 15 : lx1 - 15].astype(float)
        neutral = np.median(strip.max(axis=2) - strip.min(axis=2), axis=1) < 18
        dark = strip.mean(axis=(1, 2)) < 205
        bottom = ys[neutral & dark]
        if not len(bottom):
            # A one-pixel lower rim can be chroma-contaminated by blue fluid.
            # Both independently observed vertical walls must end together.
            endpoints = []
            for edge in edges:
                visible = ys[np.median(luminance[np.ix_(ys, edge)], axis=1) < 205]
                if not len(visible):
                    raise ValueError("Tank wall has no observable lower endpoint")
                endpoints.append(int(visible[-1]))
            if abs(endpoints[0] - endpoints[1]) > 1 or min(endpoints) < ly1 - 1:
                raise ValueError("Tank wall endpoints disagree with liquid boundary")
            bottom = np.array([max(endpoints)])
        elif len(bottom) > 6 or np.ptp(bottom) != len(bottom) - 1:
            raise ValueError("Ambiguous horizontal bottom edge")
        box = [int(edges[0][0]), ty, int(edges[1][-1]), int(bottom[-1])]
        tanks.append(
            {"bbox": box, "edge_widths": [len(edges[0]), len(top_rows), len(edges[1]), len(bottom)]}
        )
    for t, fluid_body in zip(tanks, liquids, strict=True):
        fluid_body["rgb"] = (
            np.median(first[fluid_body["mask"]], axis=0).round().astype(int).tolist()
        )
        if not (
            t["bbox"][0] <= fluid_body["bbox"][0] < fluid_body["bbox"][2] <= t["bbox"][2]
            and t["bbox"][1] < fluid_body["bbox"][1] < fluid_body["bbox"][3] <= t["bbox"][3]
        ):
            raise ValueError("Liquid escaped recovered tank")
    liquid_boxes = [fluid_body["bbox"] for fluid_body in liquids]
    liquid_masks = [box_mask(shape, b) for b in liquid_boxes]
    measured = []
    cube_scores = []
    cube_boundary_errors = []
    fluid_scores = []
    ring_scores = []
    ring_boundary_errors = []
    markers = []
    cube_side = 106.0
    for f, frame in enumerate(frames):
        cubes = sorted(components(yellow(frame), 1000), key=lambda c: c["bbox"][0])
        if len(cubes) != 2:
            raise ValueError(f"Cube count changed at frame{f}")
        row = []
        scores = []
        boundary_errors = []
        cube_union = np.zeros(shape, bool)
        for side, c in enumerate(cubes):
            x0, y0, x1, y1 = c["bbox"]
            cx = (x0 + x1) / 2
            cy = (y0 + y1) / 2 if y0 else y1 - cube_side / 2
            if abs(cx - [282.5, 742.5][side]) > 0.01 or abs((x1 - x0 + 1) - 106) > 1:
                raise ValueError("Cube horizontal identity/size drift")
            box = [cx - cube_side / 2, cy - cube_side / 2, cx + cube_side / 2, cy + cube_side / 2]
            predicted = box_mask(shape, box)
            score = iou(predicted, c["mask"])
            scores.append(score)
            # H.264 4:2:0 moves the yellow threshold by up to two pixels at
            # horizontal edges. Keep raw IoU and also bound every discrepancy
            # spatially; a wrong trajectory or size cannot pass as codec noise.
            extra = cv2.distanceTransform((~predicted).astype(np.uint8), cv2.DIST_L2, 5)
            missing = cv2.distanceTransform((~c["mask"]).astype(np.uint8), cv2.DIST_L2, 5)
            boundary_error = max(float(extra[c["mask"]].max()), float(missing[predicted].max()))
            boundary_errors.append(boundary_error)
            if score < 0.96 or boundary_error > 2:
                raise ValueError(f"Rigid cube silhouette mismatch f{f} side{side}: {score}")
            cube_union |= predicted
            row.append(
                {
                    "cx": cx,
                    "cy": cy,
                    "box": box,
                    "observed_bbox": c["bbox"],
                    "rgb": np.median(frame[c["mask"]], axis=0).round().astype(int).tolist(),
                    "clipped_by_source_top": y0 == 0,
                }
            )
        mark = marker(frame)
        markers.append(
            None
            if mark is None
            else {"outer_bbox": mark["bbox"], "inner_bbox": mark["inner_bbox"], "rgb": mark["rgb"]}
        )
        mark_mask = np.zeros(shape, bool) if mark is None else mark["fitted_mask"]
        if mark:
            ring_scores.append(mark["iou"])
            ring_boundary_errors.append(mark["boundary_error_px"])
        observed_liquid = liquid(frame)
        fluid = []
        for idx, base in enumerate(liquid_masks):
            observed = observed_liquid.copy()
            observed[:, :512] &= idx == 0
            observed[:, 512:] &= idx == 1
            predicted = base & ~cube_union & ~mark_mask
            score = iou(observed, predicted)
            fluid.append(score)
            if score < 0.985:
                raise ValueError(f"Liquid surface/visibility mismatch f{f} side{idx}: {score}")
        measured.append(row)
        cube_scores.append(scores)
        cube_boundary_errors.append(boundary_errors)
        fluid_scores.append(fluid)
    visible = [i for i, m in enumerate(markers) if m is not None]
    if visible != list(range(150, 210)):
        raise ValueError(f"Native answer timing changed:{visible[:4]}")
    selected = 0 if (markers[-1]["outer_bbox"][0] + markers[-1]["outer_bbox"][2]) / 2 < 512 else 1
    prompt = (directory / "prompt.txt").read_text()
    selected_name = "left" if selected == 0 else "right"
    if f"The {selected_name} container has higher density liquid" not in prompt:
        raise ValueError("Measured final height conflicts with the actual sample prompt")
    if measured[-1][selected]["cy"] >= measured[-1][1 - selected]["cy"]:
        raise ValueError("Selected cube is not the higher settled cube")
    if not all(
        markers[f]["outer_bbox"] == markers[150]["outer_bbox"]
        and markers[f]["inner_bbox"] == markers[150]["inner_bbox"]
        for f in visible
    ):
        raise ValueError("Answer ring changes during final hold")
    verification = {
        "status": "verified",
        "source_video_sha256": sha(video),
        "all_frame_cube_count": 2,
        "tank_count": 2,
        "cube_side_px": cube_side,
        "cube_minimum_iou": float(np.min(cube_scores)),
        "liquid_visible_minimum_iou": float(np.min(fluid_scores)),
        "answer_ring_minimum_iou": min(ring_scores),
        "answer_ring_maximum_boundary_error_px": max(ring_boundary_errors),
        "per_frame_cube_iou": cube_scores,
        "per_frame_cube_boundary_error_px": cube_boundary_errors,
        "maximum_cube_boundary_error_px": float(np.max(cube_boundary_errors)),
        "per_frame_visible_liquid_iou": fluid_scores,
        "answer_first_frame": 150,
        "answer_last_frame": 209,
        "selected_side": selected,
        "source_prompt_side_matches": True,
        "strict_thresholds": {
            "cube_iou": 0.96,
            "cube_boundary_error_px": 2,
            "liquid_visible_iou": 0.985,
            "answer_ring_iou": 0.90,
            "answer_ring_boundary_error_px": 1.5,
        },
    }
    contract = {
        "schema": "natural-g273-buoyancy/v1",
        "version": VERSION,
        "family": "G-273",
        "sample": directory.name,
        "source": provenance["source"],
        "decoded_source_path": str(video.resolve()),
        "source_provenance": provenance,
        "width": w,
        "height": h,
        "frame_count": n,
        "fps": fps,
        "tank_boxes_px": [t["bbox"] for t in tanks],
        "tank_edge_widths_px": [t["edge_widths"] for t in tanks],
        "liquid_boxes_px": liquid_boxes,
        "liquid_rgb": [fluid_body["rgb"] for fluid_body in liquids],
        "headspace_rgb": [
            np.median(first[200:300, int(t["bbox"][0]) + 20 : int(t["bbox"][2]) - 20], axis=(0, 1))
            .round()
            .astype(int)
            .tolist()
            for t in tanks
        ],
        "cube_side_px": cube_side,
        "cube_frames": measured,
        "marker_frames": markers,
        "selected_side": selected,
        "verification": verification,
        "limitations": [
            "Measured source cube motion; no new force or fluid simulation.",
            (
                "Constant source liquid levels are preserved; this is a regulated-level "
                "comparison apparatus."
            ),
            (
                "Initial cube upper portions are inferred from later full square views "
                "and lie above native source crop."
            ),
            (
                "Expanded natural camera framing reveals complete initial cubes; all "
                "measured positions and30fps timing remain unchanged."
            ),
            (
                "Actual selected side matches the original per-sample prompt; "
                "liquid colours are measured from each source video."
            ),
        ],
    }
    # Additive state is sufficient for identity compiler; the dedicated renderer uses the
    # verified contract.
    tracks = []
    packed = {}
    palette = []

    def add_track(element, frames_out, masks, rgb, shape_class, role="solid"):
        tid = f"t{len(tracks)}"
        packed[tid] = np.stack([np.packbits(m, axis=-1) for m in masks])
        palette.append({"id": len(tracks) + 1, "rgb": rgb})
        tracks.append(
            {
                "id": tid,
                "rgb": rgb,
                "palette_id": len(tracks) + 1,
                "shape_class": shape_class,
                "rigid": True,
                "birth": frames_out[0]["f"],
                "death": frames_out[-1]["f"],
                "size_px": [
                    frames_out[0]["bbox"][2] - frames_out[0]["bbox"][0] + 1,
                    frames_out[0]["bbox"][3] - frames_out[0]["bbox"][1] + 1,
                ],
                "thickness_px": 2,
                "frames": frames_out,
                "mask_key": tid,
                "natural_element": element,
                "natural_role": role,
                "plugin": {"name": VERSION},
            }
        )

    def record(f, box, rgb, mask, holes=None):
        return {
            "f": f,
            "cx": (box[0] + box[2]) / 2,
            "cy": (box[1] + box[3]) / 2,
            "angle": 0,
            "area": int(mask.sum()),
            "bbox": box,
            "rgb": rgb,
            "polygon": polygon(box),
            "polygons": [polygon(box)],
            "holes": holes or [],
        }

    for t in tanks:
        b = t["bbox"]
        inside = [b[0] + 3, b[1] + 3, b[2] - 3, b[3] - 3]
        mask = box_mask(shape, b) & ~box_mask(shape, inside)
        rgb = [110, 116, 118]
        add_track(
            "e_tank",
            [record(f, b, rgb, mask, [polygon(inside)]) for f in range(n)],
            [mask] * n,
            rgb,
            "rect",
        )
    for fluid_body, mask in zip(liquids, liquid_masks, strict=True):
        add_track(
            "e_liquid",
            [record(f, fluid_body["bbox"], fluid_body["rgb"], mask) for f in range(n)],
            [mask] * n,
            fluid_body["rgb"],
            "rect",
        )
    for side in range(2):
        masks = [box_mask(shape, row[side]["box"]) for row in measured]
        records = [
            record(f, row[side]["box"], row[side]["rgb"], masks[f])
            for f, row in enumerate(measured)
        ]
        add_track("e_cube", records, masks, measured[20][side]["rgb"], "square")
    mb = markers[150]
    mm = box_mask(shape, mb["outer_bbox"]) & ~box_mask(shape, mb["inner_bbox"])
    add_track(
        "e_mark",
        [record(f, mb["outer_bbox"], mb["rgb"], mm, [polygon(mb["inner_bbox"])]) for f in visible],
        [mm] * len(visible),
        mb["rgb"],
        "rect",
        "mark",
    )
    state = {
        "schema": "bench500-state/v1",
        "family": "G-273",
        "sample": directory.name,
        "split": "Out-of-Domain_50",
        "source": provenance["source"],
        "source_sha256": sha(video),
        "width": w,
        "height": h,
        "frames": n,
        "fps": fps,
        "background": {"kind": "uniform", "rgb": bg.tolist()},
        "palette": palette,
        "static_layers": [],
        "tracks": tracks,
        "events": [{"frame": 150, "type": "answer_mark_appears", "selected_side": selected}],
        "roundtrip": {
            "pass": True,
            "mean_iou": float(np.mean(cube_scores)),
            "min_iou": float(np.min(cube_scores)),
            "metric": "Independent rigid cube, visible liquid, and hollow-answer mask audits",
            "thresholds": verification["strict_thresholds"],
        },
        "plugin": {"name": VERSION},
        "geometry_contract": "buoyancy.json",
        "diagnostics": verification,
    }
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "masks.npz", **packed)
    cv2.imwrite(str(out / "first_frame.png"), cv2.cvtColor(first, cv2.COLOR_RGB2BGR))
    for name, data in [
        ("state.json", state),
        ("buoyancy.json", contract),
        ("buoyancy-recovery.json", verification),
    ]:
        (out / name).write_text(json.dumps(data, indent=2) + "\n")
    return {
        "sample": directory.name,
        "source_sha256": sha(video),
        "frames": n,
        "fps": fps,
        "cube_min_iou": verification["cube_minimum_iou"],
        "liquid_min_iou": verification["liquid_visible_minimum_iou"],
        "marker_min_iou": verification["answer_ring_minimum_iou"],
        "selected_side": selected,
        "liquid_rgb": contract["liquid_rgb"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--expected-sources", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    cv2.setNumThreads(1)
    if "G-273_" not in str(a.source_dir) or not any(
        p.startswith("blender-natural-2500-") for p in a.out_dir.resolve().parts
    ):
        raise ValueError("Only additive G273 campaign recovery supported")
    provenance = json.loads(a.expected_sources.read_text())
    rows = [recover(a.source_dir / r["sample"], r, a.out_dir / r["sample"]) for r in provenance]
    a.report.write_text(json.dumps({"version": VERSION, "samples": rows}, indent=2) + "\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
