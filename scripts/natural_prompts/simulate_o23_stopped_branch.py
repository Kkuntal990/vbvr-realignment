#!/usr/bin/env python3
"""One-push rigid-body audit for O23/00002, including sole-standing A3 and props."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np

from simulate_o23_fork_layout import run_simulation
from preflight_o23_stopped_branch import clearance


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item", type=Path, required=True)
    ap.add_argument("--pybullet-path", type=Path, required=True)
    ap.add_argument("--output-tag", default="a2-closer-full-preflight-c")
    args = ap.parse_args()
    sys.path.insert(0, str(args.pybullet_path))
    import pybullet as pb
    folder = args.item.resolve() / "review" / args.output_tag
    layout_path = folder / "full-layout-contact-report.json"
    layout = json.loads(layout_path.read_text())
    cases = [("f05", .5, .10, 0, 1.), ("f07", .7, .10, 0, 1.),
             ("f09", .9, .10, 0, 1.), ("weak", .7, .06, 0, 1.),
             ("strong", .7, .15, 0, 1.), ("trunk-near", .7, .10, -7, 1.),
             ("trunk-far", .7, .10, 7, 1.), ("height-minus5", .7, .10, 0, .95),
             ("height-plus5", .7, .10, 0, 1.05)]
    results = []
    for name, friction, force, trunk_shift, height_scale in cases:
        candidate = copy.deepcopy(layout)
        Mi = np.linalg.inv(np.asarray(candidate["camera_ground_projection"]))
        for trunk in ["START", "T1"]:
            candidate["nodes"][trunk]["xy"] = (np.asarray(candidate["nodes"][trunk]["xy"]) + Mi @ [0, trunk_shift]).tolist()
        candidate["phone_height_over_width"] *= height_scale
        result, trajectory = run_simulation(pb, candidate, friction, force)
        result["inherited_all_fall_T1_fork_pass_not_applicable"] = result.pop("pass")
        contacts = result["first_contacts"]
        ca, cb = contacts.get("A1|T2"), contacts.get("B1|T2")
        fork_delta = None if ca is None or cb is None else abs(ca-cb)
        result["fork_contact_delta_seconds"] = fork_delta
        standing = [n for n, row in result["final"].items() if row["tilt_deg"] < 5]
        fallen = [n for n, row in result["final"].items() if 70 < row["tilt_deg"] < 115]
        a3_contacts = [key for key in contacts if "A3" in key.split("|")]
        M = np.asarray(candidate["camera_ground_projection"])
        origin = np.asarray(candidate["camera_origin_px"])
        props = candidate["conservative_prop_polygons_px"]
        margins = {n: {prop: float("inf") for prop in props} for n in candidate["nodes"]}
        unit = result["phone_width_m"]
        thick = result["phone_thickness_m"]
        height = result["phone_height_m"]
        corners = np.asarray([[x*unit/2, y*thick/2, z*height/2] for x in [-1, 1] for y in [-1, 1] for z in [-1, 1]])
        for frame in trajectory:
            for phone, row in frame["phones"].items():
                R = np.asarray(pb.getMatrixFromQuaternion(row["quaternion_xyzw"])).reshape(3, 3)
                points = corners @ R.T + np.asarray(row["position_m"])
                image_points = origin + (points[:, :2]/unit) @ M.T
                for prop, polygon in props.items():
                    margins[phone][prop] = min(margins[phone][prop], clearance(image_points, polygon))
        result.update({"case": name, "trunk_base_shift_y_px": trunk_shift, "height_scale": height_scale,
                       "standing": standing, "fallen": fallen, "A3_contacts": a3_contacts,
                       "minimum_prop_clearances_px": margins,
                       "prop_check_sample_interval_seconds": .025,
                       "trajectory": f"dynamics-{name}.json"})
        result["pass"] = (standing == ["A3"] and len(fallen) == 8 and not a3_contacts
                          and all(row["contact_precedes_tilt"] for row in result["graph"])
                          and fork_delta is not None and fork_delta < .10
                          and min(result["minimum_table_support_margin_px"].values()) > 15
                          and min(min(row.values()) for row in margins.values()) > 15
                          and all(row["speed_m_s"] < .01 for row in result["final"].values()))
        (folder / result["trajectory"]).write_text(json.dumps(trajectory, indent=2)+"\n")
        results.append(result)
        print(json.dumps({"case": name, "pass": result["pass"], "fallen": fallen, "standing": standing,
                          "fork_delta": fork_delta, "prop_margin": min(min(row.values()) for row in margins.values())}), flush=True)
    shutil.copy2(__file__, folder / "simulate.py")
    core_path = Path(__file__).with_name("simulate_o23_fork_layout.py")
    shutil.copy2(core_path, folder / "core-simulation-snapshot.py")
    report = {"status": "offline approximate rigid-body validation; no actual photo or video approval",
              "author": "/root/pilot_frame_review_c", "api_calls": 0,
              "layout_sha256": hashlib.sha256(layout_path.read_bytes()).hexdigest(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "core_simulation_sha256": hashlib.sha256(core_path.read_bytes()).hexdigest(),
              "pybullet_api_version": pb.getAPIVersion(), "cases": results,
              "passing_cases": sum(row["pass"] for row in results),
              "limits": ["Same-size uniform box geometry, camera projection, masses and friction are approximations.",
                         "Only START receives an external force for0.06s; no downstream impulses or fixed-axis motors.",
                         "Physics runs at480Hz; conservative prop silhouette clearance is checked on40Hz recorded poses, with15px minimum margin required.",
                         "An oversized solver floor is bounded by actual image visibility and explicit conservative photographic prop exclusion polygons.",
                         "Actual first and last photographic states still require independent native review and contact-consistent endpoint construction."]}
    (folder / "rigid-dynamics-report.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    main()
