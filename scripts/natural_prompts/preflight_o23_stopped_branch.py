#!/usr/bin/env python3
"""Offline full graph and prop-clearance preflight for O23/00002; no photo edits."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import cv2
import numpy as np

from preflight_o23_fork_layout import first_contact, overlap, phone_box


def clearance(points, obstacle):
    hull = cv2.convexHull(np.asarray(points, np.float32)).reshape(-1, 2)
    obstacle = np.asarray(obstacle, np.float32)
    area, _ = cv2.intersectConvexConvex(hull, obstacle)
    if area > .001:
        return -float(np.sqrt(area))
    distances = [-cv2.pointPolygonTest(obstacle, tuple(p.astype(float)), True) for p in hull]
    distances += [-cv2.pointPolygonTest(hull, tuple(p.astype(float)), True) for p in obstacle]
    return float(min(distances))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--b3-gap", type=float, default=.75)
    ap.add_argument("--output-tag", default="a2-closer-full-preflight-c")
    args = ap.parse_args()
    item = args.item.resolve()
    out = item / "review" / args.output_tag
    out.mkdir(exist_ok=False)
    shutil.copy2(__file__, out / "build.py")
    prior_path = item / "review/a2-closer-preflight-b/geometry-critique.json"
    prior = json.loads(prior_path.read_text())
    M = np.asarray(prior["ground_projection"])
    Mi = np.linalg.inv(M)
    origin = np.asarray([640., 416.])
    height = prior["phone_height_over_width"]
    thick = prior["ground_thickness_over_width"]
    alpha = prior["red_yaw_rad"]
    beta = float(np.mean([np.arctan2(*(Mi @ (np.asarray(prior["manual_measurements"][n]["base"][1])-
                        prior["manual_measurements"][n]["base"][0]))[::-1]) for n in ["B1", "B2", "B3"]]))
    bases = {"START": [642, 236], "T1": [642, 321], "T2": [643, 416],
             "A1": [565, 482.5], "A2": [525, 522], "A3": [286, 641.5],
             "B1": [718, 483], "B2": [842, 545.5], "B3": [968, 615.5]}
    nodes = {name: {"xy": Mi @ (np.asarray(point)-origin),
                    "yaw_rad": alpha if name.startswith("A") else beta if name.startswith("B") else 0.}
             for name, point in bases.items()}
    original_b3 = dict(nodes["B3"])
    nodes["B3"]["xy"] = nodes["B2"]["xy"] + args.b3_gap * np.array([-np.sin(beta), np.cos(beta)])
    graph = [("START", "T1"), ("T1", "T2"), ("T2", "A1"), ("T2", "B1"),
             ("A1", "A2"), ("B1", "B2"), ("B2", "B3")]
    contacts = [{"source": a, "target": b, "first_contact_deg": first_contact(nodes[a], nodes[b], height, thick)}
                for a, b in graph]
    initial = [[a, b] for i, a in enumerate(nodes) for b in list(nodes)[i+1:]
               if overlap(phone_box(nodes[a], 0, height, thick), phone_box(nodes[b], 0, height, thick))]
    others = []
    for a in nodes:
        if a == "A3":
            continue
        for b in nodes:
            if a == b or (a, b) in graph:
                continue
            angle = first_contact(nodes[a], nodes[b], height, thick)
            if angle is not None:
                others.append({"source": a, "target": b, "first_contact_deg": angle})
    # The wooden worktop fills the entire image; image limits are a conservative
    # visibility boundary, not invented physical table edges. Visible prop
    # silhouettes are conservatively forbidden ground regions.
    table = np.float32([[0, 0], [1280, 0], [1280, 720], [0, 720]])
    obstacles = {
        "lower_right_saucer_cup": [[1280, 548], [1244, 569], [1200, 602], [1160, 640], [1144, 677], [1148, 720], [1280, 720]],
        "lower_right_shavings": [[1153, 528], [1198, 491], [1239, 495], [1262, 529], [1237, 570], [1185, 574]],
        "right_ruler": [[1177, 265], [1220, 256], [1280, 464], [1280, 528]],
        "upper_right_mug": [[1151, 0], [1280, 0], [1280, 143], [1150, 143]],
    }
    obstacles = {name: cv2.convexHull(np.asarray(poly, np.float32)).reshape(-1, 2) for name, poly in obstacles.items()}
    def footprint(node, deg):
        center, axes, half = phone_box(node, np.radians(deg), height, thick)
        return np.asarray([origin + M @ (center + axes @ (half * [x, y, z]))[:2]
                           for x in [-1, 1] for y in [-1, 1] for z in [-1, 1]])
    support = []
    for name, node in nodes.items():
        margin = float("inf")
        prop = {key: float("inf") for key in obstacles}
        for degree in ([0.] if name == "A3" else np.arange(0, 90.01, .5)):
            points = footprint(node, degree)
            margin = min(margin, *[cv2.pointPolygonTest(table, tuple(p.astype(float)), True) for p in points])
            for key, polygon in obstacles.items():
                prop[key] = min(prop[key], clearance(points, polygon))
        support.append({"phone": name, "minimum_image_ground_margin_px": margin, "minimum_prop_clearance_px": prop})
    source = item / "design/first-02.png"
    image = cv2.imread(str(source))
    for key, polygon in obstacles.items():
        cv2.polylines(image, [np.int32(polygon)], True, (0, 160, 255), 2)
    for name, node in nodes.items():
        p = origin+M@node["xy"]
        yaw = node["yaw_rad"]
        w = M @ np.array([np.cos(yaw), np.sin(yaw)])
        quad = np.asarray([p-w/2-[0, 200], p+w/2-[0, 200], p+w/2, p-w/2])
        color = (40, 220, 40) if name == "START" else (200, 200, 200) if name.startswith("T") else (30, 30, 255) if name.startswith("A") else (255, 120, 0)
        cv2.polylines(image, [np.int32(quad)], True, color, 2)
        if name != "A3":
            cv2.polylines(image, [cv2.convexHull(np.float32(footprint(node, 90))).astype(np.int32)], True, color, 1)
        cv2.putText(image, name, tuple(np.int32(p)), cv2.FONT_HERSHEY_SIMPLEX, .55, color, 2)
        node["ground_center_px"] = p.tolist()
        node["upright_face_quad_px"] = quad.tolist()
    cv2.putText(image, "GEOMETRY ONLY: MOVE A2 AND COMPACT B3; NOT A PHOTO", (18, 700), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
    cv2.imwrite(str(out / "full-layout-wireframe.jpg"), image)
    original_b3_flat = footprint(original_b3, 90)
    report = {
        "stage": "offline full-graph geometric proposal; not photographic approval", "api_calls": 0,
        "author": "/root/pilot_frame_review_c", "source_photo_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "independent_metric_sha256": hashlib.sha256(prior_path.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "camera_ground_projection": M.tolist(), "camera_origin_px": origin.tolist(),
        "height_projection": [0., -200/height], "phone_height_over_width": height,
        "phone_thickness_over_width": thick, "fork_parent": "T2", "expected_standing": ["A3"],
        "nodes": {n: {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in row.items()} for n, row in nodes.items()},
        "source_graph_contacts": contacts, "initial_intersections": initial,
        "other_stationary_target_sweep_contacts": others,
        "stopping_gap_contact_deg": first_contact(nodes["A2"], nodes["A3"], height, thick),
        "table_support_polygon_px": table.tolist(),
        "conservative_prop_polygons_px": {k: v.tolist() for k, v in obstacles.items()},
        "static_sweep_support_and_clearance": support,
        "original_b3_flat_footprint_px": original_b3_flat.tolist(),
        "original_b3_cup_clearance_px": clearance(original_b3_flat, obstacles["lower_right_saucer_cup"]),
        "proposal_changes": {"A2_base_center_px": [525, 522], "B3_spacing_after_B2_widths": args.b3_gap},
        "model_pass": not initial and not others and all(r["first_contact_deg"] is not None for r in contacts)
                      and all(r["minimum_image_ground_margin_px"] > 15 and min(r["minimum_prop_clearance_px"].values()) > 15 for r in support),
        "limits": ["Occluded START/T1 bases are inferred from upright heights, with approximately 5–10px uncertainty.",
                   "Weak-perspective projection and equal-body geometry are estimates; final photos must retain actual donor aspect ratios and plausible perspective scaling.",
                   "Static reach does not establish collision-driven dynamics; next stage uses one START force and checks the sole standing A3.",
                   "Prop silhouettes conservatively bound forbidden ground regions; no real tabletop edge is visible in this photograph."]}
    (out / "full-layout-contact-report.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({"model_pass": report["model_pass"], "contacts": contacts, "other_contacts": others,
                      "original_b3_cup_clearance_px": report["original_b3_cup_clearance_px"],
                      "minimum_candidate_prop_clearance_px": min(min(r["minimum_prop_clearance_px"].values()) for r in support),
                      "report": str(out / "full-layout-contact-report.json")}, indent=2))


if __name__ == "__main__":
    main()
