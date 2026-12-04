#!/usr/bin/env python3
"""Offline rectangular-body reach preflight for an O-23 first-photo repair.

Produces geometry diagnostics only, not photographs or gate approvals. The
camera is an approximate weak-perspective fit to the existing photograph.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def overlap(a, b, tolerance=1e-9):
    """Separating-axis test for two oriented rectangular boxes."""
    ca, aa, ha = a
    cb, ab, hb = b
    delta = cb - ca
    axes = [*aa.T, *ab.T]
    axes += [np.cross(x, y) for x in aa.T for y in ab.T]
    for axis in axes:
        norm = np.linalg.norm(axis)
        if norm < 1e-9:
            continue
        axis = axis / norm
        ra = sum(ha * np.abs(aa.T @ axis))
        rb = sum(hb * np.abs(ab.T @ axis))
        if abs(delta @ axis) > ra + rb + tolerance:
            return False
    return True


def phone_box(node, theta, phone_height, thickness):
    yaw = node["yaw_rad"]
    w = np.array([np.cos(yaw), np.sin(yaw), 0.0])
    forward = np.array([-np.sin(yaw), np.cos(yaw), 0.0])
    up = np.array([0.0, 0.0, 1.0])
    h_axis = np.sin(theta) * forward + np.cos(theta) * up
    normal = np.cos(theta) * forward - np.sin(theta) * up
    base = np.r_[node["xy"], 0.0]
    # A finite-thickness phone pivots about its leading lower edge. Rotating
    # about the bottom center would incorrectly penetrate the tabletop.
    pivot = base + forward * thickness / 2
    center = pivot + h_axis * phone_height / 2 - normal * thickness / 2
    return center, np.stack([w, h_axis, normal], axis=1), np.array([.5, phone_height / 2, thickness / 2])


def first_contact(source, target, phone_height, thickness):
    fixed = phone_box(target, 0, phone_height, thickness)
    for deg in np.arange(0, 90.001, .25):
        if overlap(phone_box(source, np.radians(deg), phone_height, thickness), fixed):
            return round(float(deg), 2)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=Path, required=True)
    args = parser.parse_args()
    item = args.item.resolve()
    out = item / "review/c3-geometry-preflight-c"
    out.mkdir(exist_ok=True)
    source = item / "design/count-repair-candidate-c2/derived-first.png"
    image = cv2.imread(str(source))
    # Native manually inspected broad-bottom edges. T1's partly occluded edge
    # endpoints are inferred from its visible vertical sides; not calibration.
    measurements = {
        "T1": {"base": [[586, 342], [694, 343]], "height_px": 183},
        "A1": {"base": [[528, 449], [598, 485]], "height_px": 181},
        "A2": {"base": [[418, 497], [489, 538]], "height_px": 179},
        "A3": {"base": [[303, 559], [378, 602]], "height_px": 183},
        "B2": {"base": [[793, 536], [869, 494]], "height_px": 184},
        "B3": {"base": [[902, 591], [980, 548]], "height_px": 181},
        "B4": {"base": [[1009, 655], [1088, 610]], "height_px": 185},
    }
    normalized = []
    for measurement in measurements.values():
        a, b = np.asarray(measurement["base"], float)
        normalized.append((b - a) * 183 / measurement["height_px"])
    normalized = np.asarray(normalized)
    A = np.stack([normalized[:, 0] ** 2, 2 * normalized[:, 0] * normalized[:, 1], normalized[:, 1] ** 2], axis=1)
    q = np.linalg.lstsq(A, np.ones(len(A)), rcond=None)[0]
    Q = np.array([[q[0], q[1]], [q[1], q[2]]])
    eigen = np.linalg.eigvalsh(Q)
    sine = np.sqrt(eigen[0] / eigen[1])
    cosine = np.sqrt(1 - sine * sine)
    phone_height = 183 * np.sqrt(eigen[0]) / cosine
    width_axis = normalized[0] / np.sqrt(normalized[0] @ Q @ normalized[0])
    normal = Q @ width_axis
    fall_axis = np.array([-normal[1], normal[0]])
    fall_axis /= np.sqrt(fall_axis @ Q @ fall_axis)
    M = np.stack([width_axis, fall_axis], axis=1)
    Mi = np.linalg.inv(M)
    origin = np.array([640.0, 342.5])
    height_vector = np.array([0.0, -183 / phone_height])
    alpha = np.mean([np.arctan2(*(Mi @ row)[::-1]) for row in normalized[1:4]])
    beta = np.mean([np.arctan2(*(Mi @ row)[::-1]) for row in normalized[4:]])
    nodes = {
        "START": {"xy": np.array([0.0, -1.3]), "yaw_rad": 0.0},
        "T1": {"xy": np.array([0.0, 0.0]), "yaw_rad": 0.0},
        "A1": {"xy": np.array([-.69, 1.12]), "yaw_rad": alpha},
        "B1": {"xy": np.array([.69, 1.12]), "yaw_rad": beta},
    }
    thickness = .075
    # Match the two fork contacts by a small forward-position adjustment of B1.
    target_angle = first_contact(nodes["T1"], nodes["A1"], phone_height, thickness)
    fits = []
    for y in np.arange(.9, 1.351, .005):
        test = {"xy": np.array([.69, y]), "yaw_rad": beta}
        angle = first_contact(nodes["T1"], test, phone_height, thickness)
        if angle is not None:
            fits.append((abs(angle - target_angle), abs(y - 1.12), y))
    nodes["B1"]["xy"][1] = min(fits)[2]
    for prefix, count, yaw in [("A", 3, alpha), ("B", 4, beta)]:
        forward = np.array([-np.sin(yaw), np.cos(yaw)])
        for index in range(2, count + 1):
            nodes[f"{prefix}{index}"] = {
                "xy": nodes[f"{prefix}{index-1}"]["xy"] + (1.28 if prefix == "A" else 1.08) * forward,
                "yaw_rad": yaw,
            }
    edges = [("START", "T1"), ("T1", "A1"), ("T1", "B1"),
             ("A1", "A2"), ("A2", "A3"), ("B1", "B2"),
             ("B2", "B3"), ("B3", "B4")]
    contacts = []
    for source_id, target_id in edges:
        angle = first_contact(nodes[source_id], nodes[target_id], phone_height, thickness)
        contacts.append({"source": source_id, "target": target_id,
                         "first_contact_deg": angle,
                         "angle_margin_before_horizontal_deg": None if angle is None else 90 - angle,
                         "forward_force_direction_dot": float(np.cos(nodes[source_id]["yaw_rad"] - nodes[target_id]["yaw_rad"]))})
    initial_overlaps = []
    ids = list(nodes)
    for index, a in enumerate(ids):
        for b in ids[index+1:]:
            if overlap(phone_box(nodes[a], 0, phone_height, thickness), phone_box(nodes[b], 0, phone_height, thickness)):
                initial_overlaps.append([a, b])
    unintended = []
    for a in ids:
        for b in ids:
            if a == b or (a, b) in edges:
                continue
            angle = first_contact(nodes[a], nodes[b], phone_height, thickness)
            if angle is not None:
                unintended.append({"source": a, "target": b, "angle_deg": angle,
                                   "note": "Stationary-target sweep; later co-moving contacts may differ"})
    # The visible front/right tabletop edge is the limiting support boundary.
    # All actual phone sweeps are far from the extrapolated upper/left image
    # boundaries. Do not infer table support underneath peripheral props.
    table_polygon = np.array([[0, 0], [1280, 0], [1280, 517], [1052, 720], [0, 720]], dtype=np.float32)
    support = []
    for name, node in nodes.items():
        minimum = float("inf")
        for degree in np.arange(0, 90.01, .5):
            center, axes, half = phone_box(node, np.radians(degree), phone_height, thickness)
            for sx in [-1, 1]:
                for sy in [-1, 1]:
                    for sz in [-1, 1]:
                        point = center + axes @ (half * [sx, sy, sz])
                        ground_projection = origin + M @ point[:2]
                        minimum = min(minimum, cv2.pointPolygonTest(table_polygon, tuple(ground_projection.astype(float)), True))
        support.append({"phone": name, "minimum_ground_projection_margin_px": minimum})
    # 3-D wireframes projected over the untouched photo are engineering
    # diagnostics only. They must not be mistaken for actual repaired photos.
    diag = image.copy()
    cv2.line(diag, (1280, 517), (1052, 720), (0, 255, 255), 3)
    for name, node in nodes.items():
        yaw = node["yaw_rad"]
        width = np.array([np.cos(yaw), np.sin(yaw)])
        left = origin + M @ (node["xy"] - width * .5)
        right = origin + M @ (node["xy"] + width * .5)
        top_left = left + height_vector * phone_height
        top_right = right + height_vector * phone_height
        color = (20, 255, 20) if name == "START" else (200, 200, 200) if name == "T1" else (20, 40, 255) if name.startswith("A") else (255, 180, 20)
        poly = np.asarray([left, right, top_right, top_left], np.int32)
        cv2.polylines(diag, [poly], True, color, 2, cv2.LINE_AA)
        cv2.putText(diag, name, tuple(np.round((left + right)/2).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, .6, color, 2)
        node["ground_center_px"] = (origin + M @ node["xy"]).tolist()
        node["base_edge_px"] = [left.tolist(), right.tolist()]
        node["upright_face_quad_px"] = [top_left.tolist(), top_right.tolist(), right.tolist(), left.tolist()]
    cv2.putText(diag, "PROPOSED 3-D CONTACT LAYOUT - NOT A REPAIRED PHOTO", (20, 690), cv2.FONT_HERSHEY_SIMPLEX, .65, (255, 255, 255), 2)
    cv2.imwrite(str(out / "compact-layout-wireframe.jpg"), diag)
    report = {
        "stage": "offline_rigid_geometry_preflight", "actual_photo_created": False,
        "author": "/root/pilot_frame_review_c", "api_calls": 0,
        "source_photo_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_measurements": measurements, "measurement_status": "manual approximate edges, not calibrated camera",
        "normalized_width_squared_fit": (A @ q).tolist(),
        "camera_ground_metric": Q.tolist(), "camera_ground_projection": M.tolist(),
        "camera_origin_px": origin.tolist(), "height_projection": height_vector.tolist(),
        "fitted_elevation_deg": float(np.degrees(np.arcsin(sine))),
        "phone_height_over_width": phone_height, "phone_thickness_over_width": thickness,
        "nodes": {name: {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in node.items()} for name, node in nodes.items()},
        "source_graph_contacts": contacts, "initial_intersections": initial_overlaps,
        "other_stationary_target_sweep_contacts": unintended,
        "table_support_polygon_px": table_polygon.tolist(), "table_support_sweep": support,
        "model_pass": not initial_overlaps and not unintended
                      and all(x["first_contact_deg"] is not None and x["first_contact_deg"] < 65 for x in contacts)
                      and all(x["minimum_ground_projection_margin_px"] > 20 for x in support),
        "limits": [
            "OBB reach/contact is a necessary geometric check, not a dynamic proof of a full gravity-driven cascade.",
            "The weak-perspective camera is inferred from an imperfect generated photograph; physical parameters are approximate.",
            "Actual cutouts must match the proposed 3-D rectangles without stretching phone geometry or flattening perspective.",
            "All altered shadows, revealed desk/T1 pixels and readable IDs require independent native photo review.",
            "A valid upright frame does not approve a fallen endpoint or any full video.",
        ],
    }
    (out / "compact-layout-contact-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"model_pass": report["model_pass"], "contacts": contacts,
                      "initial_intersections": initial_overlaps, "other_contacts": unintended,
                      "report": str(out / "compact-layout-contact-report.json")}, indent=2))


if __name__ == "__main__":
    main()
