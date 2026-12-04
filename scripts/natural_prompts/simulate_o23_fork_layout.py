#!/usr/bin/env python3
"""Validate the proposed nine-phone fork with an offline rigid-body simulator.

Requires pybullet, installed separately from the production environment. This
does not render photographic anchors, approve images, or call any model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import cv2


def run_simulation(pb, layout, friction, force, duration=6.0):
    connection = pb.connect(pb.DIRECT)
    try:
        dt = 1 / 480
        pb.setTimeStep(dt)
        pb.setGravity(0, 0, -9.81)
        pb.setPhysicsEngineParameter(numSolverIterations=100, deterministicOverlappingPairs=1)
        plane_shape = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=[1, 1, .02])
        plane = pb.createMultiBody(baseMass=0, baseCollisionShapeIndex=plane_shape, basePosition=[0, 0, -.02])
        pb.changeDynamics(plane, -1, lateralFriction=friction, restitution=0)
        unit = .075
        height = layout["phone_height_over_width"] * unit
        thick = layout["phone_thickness_over_width"] * unit
        shape = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=[unit / 2, thick / 2, height / 2])
        ids = {}
        for name, node in layout["nodes"].items():
            ids[name] = pb.createMultiBody(
                baseMass=.190, baseCollisionShapeIndex=shape,
                basePosition=[node["xy"][0] * unit, node["xy"][1] * unit, height / 2 + .00001],
                baseOrientation=pb.getQuaternionFromEuler([0, 0, node["yaw_rad"]]),
            )
            pb.changeDynamics(ids[name], -1, lateralFriction=friction,
                              rollingFriction=.0001, spinningFriction=.0001,
                              restitution=.02, linearDamping=.015, angularDamping=.015)
        reverse = {body: name for name, body in ids.items()}
        first_contacts, first_tilts, trajectories = {}, {}, []
        projection = np.asarray(layout["camera_ground_projection"])
        origin = np.asarray(layout["camera_origin_px"])
        table = np.asarray(layout["table_support_polygon_px"], dtype=np.float32)
        support_margins = {name: float("inf") for name in ids}
        local_corners = np.asarray([[x * unit / 2, y * thick / 2, z * height / 2]
                                    for x in [-1, 1] for y in [-1, 1] for z in [-1, 1]])
        for frame in range(round(duration / dt)):
            time = frame * dt
            # One bounded touch to START only: forward force at 85% height.
            if time < .06:
                position, _ = pb.getBasePositionAndOrientation(ids["START"])
                pb.applyExternalForce(ids["START"], -1, [0, force, 0],
                                      [position[0], position[1], .85 * height], pb.WORLD_FRAME)
            pb.stepSimulation()
            for contact in pb.getContactPoints():
                a, b = reverse.get(contact[1]), reverse.get(contact[2])
                if a is not None and b is not None:
                    key = "|".join(sorted([a, b]))
                    first_contacts.setdefault(key, round(time, 6))
            positions = {}
            for name, body in ids.items():
                position, orientation = pb.getBasePositionAndOrientation(body)
                matrix = np.asarray(pb.getMatrixFromQuaternion(orientation)).reshape(3, 3)
                tilt = float(np.degrees(np.arccos(np.clip(matrix[2, 2], -1, 1))))
                if tilt > 5:
                    first_tilts.setdefault(name, round(time, 6))
                if frame % 12 == 0:
                    positions[name] = {"position_m": list(position), "quaternion_xyzw": list(orientation), "tilt_deg": tilt}
                    corners = local_corners @ matrix.T + np.asarray(position)
                    for corner in corners:
                        pixel = origin + projection @ (corner[:2] / unit)
                        support_margins[name] = min(support_margins[name], cv2.pointPolygonTest(table, tuple(pixel.astype(float)), True))
            if positions:
                trajectories.append({"time": round(time, 6), "phones": positions})
        final = {}
        for name, body in ids.items():
            position, orientation = pb.getBasePositionAndOrientation(body)
            velocity, angular_velocity = pb.getBaseVelocity(body)
            matrix = np.asarray(pb.getMatrixFromQuaternion(orientation)).reshape(3, 3)
            final[name] = {"position_m": list(position), "quaternion_xyzw": list(orientation),
                           "tilt_deg": float(np.degrees(np.arccos(np.clip(matrix[2, 2], -1, 1)))),
                           "speed_m_s": float(np.linalg.norm(velocity)),
                           "angular_speed_rad_s": float(np.linalg.norm(angular_velocity))}
        graph = []
        for edge in layout["source_graph_contacts"]:
            a, b = edge["source"], edge["target"]
            contact = first_contacts.get("|".join(sorted([a, b])))
            tilt = first_tilts.get(b)
            graph.append({"source": a, "target": b, "contact_time": contact,
                          "target_5deg_time": tilt,
                          "contact_precedes_tilt": contact is not None and tilt is not None and contact <= tilt + dt})
        fork_a = first_contacts.get("A1|T1")
        fork_b = first_contacts.get("B1|T1")
        fork_delta = None if fork_a is None or fork_b is None else abs(fork_a - fork_b)
        return {
            "friction": friction, "push_force_N": force, "push_seconds": .06,
            "phone_width_m": unit, "phone_height_m": height, "phone_thickness_m": thick,
            "phone_mass_kg": .190, "dt_seconds": dt,
            "first_contacts": first_contacts, "first_tilts": first_tilts,
            "graph": graph, "fork_contact_delta_seconds": fork_delta,
            "final": final,
            "minimum_table_support_margin_px": support_margins,
            "pass": all(70 < row["tilt_deg"] < 115 and row["speed_m_s"] < .01 for row in final.values())
                    and all(row["contact_precedes_tilt"] for row in graph)
                    and fork_delta is not None and fork_delta < .10
                    and min(support_margins.values()) > 15,
        }, trajectories
    finally:
        pb.disconnect(connection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", type=Path, required=True)
    parser.add_argument("--pybullet-path", type=Path)
    args = parser.parse_args()
    if args.pybullet_path:
        sys.path.insert(0, str(args.pybullet_path))
    import pybullet as pb
    item = args.item.resolve()
    folder = item / "review/c3-geometry-preflight-c"
    layout_path = folder / "compact-layout-contact-report.json"
    layout = json.loads(layout_path.read_text())
    results = []
    for friction, force in [(.5, .10), (.7, .10), (.9, .10), (.7, .06), (.7, .15)]:
        result, trajectory = run_simulation(pb, layout, friction, force)
        result["trajectory"] = f"rigid-trajectory-f{friction:.1f}-p{force:.2f}.json"
        (folder / result["trajectory"]).write_text(json.dumps(trajectory, indent=2) + "\n")
        results.append(result)
    report = {
        "status": "offline approximate rigid-body validation only; no photographic or video approval",
        "author": "/root/pilot_frame_review_c", "api_calls": 0,
        "layout_sha256": hashlib.sha256(layout_path.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "pybullet_api_version": pb.getAPIVersion(), "cases": results,
        "passing_cases": sum(row["pass"] for row in results),
        "limits": ["Rectangular uniform rigid bodies approximate real case geometry and mass distribution.",
                   "This checks dynamics of the proposed metric geometry, not physical correctness of future photographic composites.",
                   "Friction, restitution, touch strength and camera scale are estimates; all are recorded.",
                   "The solver table is oversized, but every sampled body corner must stay at least 15 pixels inside the actual visible support boundary; any potential edge crossing rejects the case."]
    }
    (folder / "rigid-dynamics-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passing_cases": report["passing_cases"],
                      "cases": [{"friction": r["friction"], "force": r["push_force_N"], "pass": r["pass"],
                                 "fork_delta": r["fork_contact_delta_seconds"],
                                 "fallen": [name for name, v in r["final"].items() if v["tilt_deg"] > 70]} for r in results]}, indent=2))


if __name__ == "__main__":
    main()
