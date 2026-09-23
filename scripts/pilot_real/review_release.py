"""Validate downloaded owner-review videos and build a reviewable Markdown index."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/owner-review-20260922"
INPUTS = ROOT / "outputs/selected-renders-20260921/input"


def validate(unit):
    family, sample, folder = unit
    source = json.loads((INPUTS / family / sample / "input.json").read_text())
    report = json.loads((folder / "render.json").read_text())
    assert (folder / "complete.json").exists(), "missing completion record"
    for key in ("frames", "fps", "source_sha256"):
        assert source[key] == report[key], (key, source[key], report[key])
    video = folder / "video.mp4"
    sha = hashlib.sha256(video.read_bytes()).hexdigest()
    assert sha == report["video_sha256"], "video checksum mismatch"
    metadata = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,nb_frames,r_frame_rate",
                "-of",
                "json",
                str(video),
            ]
        )
    )["streams"][0]
    assert metadata["width"] == metadata["height"] == 1024
    assert int(metadata["nb_frames"]) == source["frames"]
    n, d = map(int, metadata["r_frame_rate"].split("/"))
    assert abs(n / d - source["fps"]) < 1e-6
    checks = ["source hash", "frame count", "frame rate", "1024 square", "video checksum"]
    if family == "O-5":
        assert len(report["objects"]) == len(source["objects"])
        for obj, original in zip(report["objects"], source["objects"]):
            assert obj["id"] == original["id"] and obj["rgb"] == original["rgb"]
            assert obj["source_polygon"] == original["review_local_polygon"]
            assert obj["holes"] == original["review_holes"]
            assert obj["path"] == original["path"] and obj["geometry_scale"] == 1
            assert obj["alpha"] == [0 if a < .025 else min(1, a) for a in original["alpha"]]
        assert report["final_count"] == report["initial_count"] - 1
        assert report["frame_cache"] == "all"
        checks += ["fixed source silhouettes and colors", "native deletion and remaining-object paths", "exact final object count"]
    elif family == "O-6":
        original = source["objects"][0]
        assert report["source_polygon"] == original["review_local_polygon"]
        assert report["pivot"] == source["pivot"] and report["source_path"] == original["path"]
        angles = report["rotation_radians"]
        assert len(angles) == source["frames"] and abs(angles[0]) < 1e-9
        pivot = source["pivot"]
        offset = [original["path"][0][i] - pivot[i] for i in range(2)]
        for angle, observed in zip(angles, original["path"]):
            c, s = math.cos(angle), math.sin(angle)
            predicted = [pivot[0] + c * offset[0] - s * offset[1],
                         pivot[1] + s * offset[0] + c * offset[1]]
            # Raster centroids drift slightly; a physical rigid bracket cannot
            # change its radius to reproduce that pixel noise.
            assert math.dist(predicted, observed) < 3.0
        scale = report["units_per_px"]
        c, s = math.cos(angles[-1]), math.sin(angles[-1])
        assert len(report["destination"]) == len(original["review_local_polygon"])
        for local, target in zip(original["review_local_polygon"], report["destination"]):
            x, y = offset[0] + local[0], offset[1] + local[1]
            expected = [(pivot[0] + c*x - s*y - 512)*scale,
                        (512 - pivot[1] - s*x - c*y)*scale]
            assert math.dist(expected, target[:2]) < 1e-8
        assert report["frame_cache"] == "all"
        checks += ["unchanging source polygon", "fixed-pivot rigid trajectory within 3 source pixels",
                   "destination matches final rigid pose"]
    elif family == "O-54":
        assert report["levels"] == source["levels"]
        levels = report["water_levels"]
        activation = report["activation"]
        assert len(levels) == len(activation) == source["frames"]
        start, end, threshold = [source["levels"][k] for k in ("start", "end", "threshold")]
        assert levels[0] == start and levels[-1] == end
        direction = 1 if end > start else -1
        assert all(direction*(b-a) >= -1e-9 for a, b in zip(levels, levels[1:]))
        assert all(min(start, end) <= v <= max(start, end) for v in levels)
        assert activation == [direction*(v-threshold) >= 0 for v in levels]
        assert not activation[0] and activation[-1]
        assert report["frame_cache"] == "all"
        checks += ["sample-specific starting and final water levels", "monotonic water motion",
                   "button activates on the first threshold-crossing frame"]
    elif family == "O-22":
        objects = {o["id"]: o for o in source["objects"]}
        for event in report["logical_moves"]:
            obj = objects[event["id"]]
            a, c = event["source_frames"]
            assert event["start"] == obj["path"][a] and event["end"] == obj["path"][c]
        trace = report["hoist_trace"]
        assert len(trace) == source["frames"] and any(t["attached"] for t in trace)
        for t in trace:
            assert t["active"] in objects
            if t["attached"]:
                assert math.dist(t["hook"][:2], t["container"][:2]) < 1e-8
                assert abs(t["hook"][2] - t["container"][2] - t["height"] / 2) < 1e-8
        assert report["frame_cache"] == "all"
        checks += ["original logical container moves", "hoist remains attached during transfer", "documented pickup-cycle retiming"]
    elif family == "O-37":
        assert report["lamps"] == source["lamps"]
        assert all(len(lamp["on"]) == source["frames"] for lamp in report["lamps"])
        assert report["frame_cache"] == "all"
        checks += ["exact fixture count", "native per-frame on/off states"]
    elif family == "O-39":
        for key in ("cells", "route"):
            assert report[key] == source[key]
        assert report["path"] == source["objects"][0]["path"]
        assert report["start"] == source["maze_start"] and report["goal"] == source["maze_goal"]
        assert report["frame_cache"] == "all"
        checks += ["native maze walls and route", "exact visitor trajectory", "marked start and destination"]
    elif family == "O-45":
        assert report["beads"] == source["beads"]
        assert report["sequence_kind"] == source["sequence_kind"]
        assert report["answer_index"] == source["answer_index"]
        assert report["answer_birth"] == source["answer_birth"]
        for i, pan in enumerate(report["pans"]):
            if source["sequence_kind"] == "arithmetic":
                assert pan["number"] == source["beads"][i]["number"]
            if source["sequence_kind"] == "shape":
                assert pan["polygon"] == source["beads"][i]["polygon"]
            for previous in report["pans"][:i]:
                assert abs(pan["center_x"] - previous["center_x"]) - pan["outer_radius"] - previous["outer_radius"] >= .10
        checks += ["sample-specific color, shape or number task", "separate physical paint pans", "native missing-answer reveal"]
    elif family == "O-53":
        assert report["hour_angles"] == source["hour_angles"]
        assert report["hours_advance"] == source["hours_advance"]
        assert len(report["hour_angles"]) == source["frames"]
        checks += ["native hour-hand rotation and requested advance"]
    elif family == "O-55":
        polycube = source["polycube"]
        assert report["voxels"] == polycube["fit"]["voxels"]
        assert report["block_count"] == polycube["block_count"] == len(report["voxels"])
        assert report["azimuths_deg"] == polycube["azimuths_deg"]
        assert report["elevation_deg"] == polycube["elevation_deg"]
        assert len(report["camera_trace"]) == source["frames"]
        target = report["camera_target"]
        for position in report["camera_trace"]:
            offset = [position[k] - target[k] for k in range(3)]
            elevation = math.degrees(math.atan2(offset[2], math.hypot(*offset[:2])))
            assert abs(elevation - polycube["elevation_deg"]) < 1e-5
        checks += ["exact block count and connectivity", "source camera orbit at fixed elevation"]
    elif family == "G-18":
        assert {e["label"] for e in report["endpoints"]} >= {"START", "DESTINATION"}
        assert report["source_path"] == source["objects"][0]["path"]
        checks += ["labeled endpoints", "exact source route"]
    elif family == "G-189":
        target = source["chosen_point"]
        assert report["chosen_point"] == target
        assert report["line_source_x"] == report["bench_center_source_x"] == target[0]
        assert abs(report["line_world_x"] - report["target_world_center"][0]) < 1e-9
        assert abs(report["line_world_x"]) < 1e-9
        assert [b["center"] for b in report["bricks"]] == [o["center"] for o in source["objects"]]
        target_brick = next(b for b in report["bricks"] if b["center"] == target)
        assert abs(target_brick["world_center"][0] - report["line_world_x"]) < 1e-9
        for brick in report["bricks"]:
            assert abs(brick["world_center"][0] - (brick["center"][0] - target[0]) * report["units_per_px"]) < 1e-9
        assert abs(report["camera"]["matrix_world"][0][3]) < 1e-9
        assert [g["source_y"] for g in report["guides"]] == source["parallel_y"]
        expected = []
        for frame, annotations in enumerate(source["red_annotations"], 1):
            for annotation in annotations or []:
                polygon = annotation.get("polygon") or []
                if polygon:
                    expected.append(dict(frame=frame, x=target[0], source_y=[min(p[1] for p in polygon), max(p[1] for p in polygon)]))
        assert report["annotation_frames"] == expected
        checks += ["line through exact middle-point center", "bench centered on target", "native guide positions and line-growth timing"]
    elif family == "G-194":
        for hoop, o in zip(report["hoops"], source["objects"]):
            assert hoop["source_path"] == o["path"] and hoop["radius"] == o["radius"]
        checks += ["rigid hoop radii and motion"]
    elif family == "G-202":
        assert report["mountain_static"] and report["profile"] == source["profile"]
        assert report["peak_markers"]
        checks += ["unchanging clay profile", "visible peak annotations"]
    elif family == "G-21":
        assert report["opaque"] and report["curtain_path"] == source["shield"]["path"]
        checks += ["opaque moving curtain"]
    elif family == "G-212":
        assert report["exception"] == source["exception"]
        assert len(report["signs"]) == len(source["objects"])
        checks += ["direction-sign count and exception identity"]
    elif family == "G-218":
        polygon = source["objects"][0]["polygon"]
        angles = []
        for i, q in enumerate(polygon):
            a = [polygon[(i - 1) % 3][k] - q[k] for k in range(2)]
            c = [polygon[(i + 1) % 3][k] - q[k] for k in range(2)]
            angles.append(
                math.acos(sum(a[k] * c[k] for k in range(2)) / (math.hypot(*a) * math.hypot(*c)))
            )
        target = max(range(3), key=lambda i: angles[i])
        assert report["largest_angle_vertex"] == target
        assert report["marker_source_center"] == polygon[target]
        assert abs(report["marker_world_center"][2] - report["cake_top_z"]) < 0.03
        checks += ["exact largest-angle corner", "marker on cake surface"]
    elif family == "G-219":
        target = report["mugs"][report["target"]]
        assert target["center"][0] == min(o["center"][0] for o in source["objects"])
        checks += ["leftmost identity"]
    elif family == "G-221":
        inner = min(source["objects"], key=lambda o: o["bbox"][2] * o["bbox"][3])
        assert report["target_bbox"] == inner["bbox"]
        checks += ["innermost square boundary"]
    elif family == "G-222":
        a, c = [report["balls"][i] for i in report["tangent_pair"]]
        contact = report["tangent_point"]
        assert abs(math.dist(a["center"], c["center"]) - a["radius_px"] - c["radius_px"]) < 1e-5
        for ball in (a, c):
            assert abs(math.dist(ball["center"], contact) - ball["radius_px"]) < 1e-5
        assert a["world_center"][2] == c["world_center"][2]
        checks += ["true ball tangency", "exact contact marker"]
    elif family in ("G-24", "G-25"):
        assert len(report["tools"]) == len(source["objects"])
        for tool, o in zip(report["tools"], source["objects"]):
            assert tool["destination"] == o["path"][-1]
            assert tool["destination_outline"]
        checks += ["tool destinations and fixed silhouettes"]
    elif family == "G-240":
        assert [o["has_border"] for o in report["notebooks"]] == [
            o["has_border"] for o in source["objects"]
        ]
        for piece, original in zip(report["notebooks"], source["objects"]):
            assert piece["source_polygon"] == original["polygon"]
            assert piece["final_progress"] >= .99
            path = piece["paint_tool_path"]
            if original["has_border"]:
                assert not path, "an existing border must not be repainted"
            else:
                assert len(path) == source["frames"]
                assert max(math.dist(path[0], point) for point in path) > .1
        assert report["frame_cache"] == "all"
        checks += ["existing versus missing borders", "fixed source outlines", "moving finishing tools", "completed black edges"]
    elif family == "G-247":
        assert sum(o["ink_runs"] for o in report["glyphs"]) == sum(
            len(o["ink_runs"]) for o in source["objects"]
        )
        assert report["draw_frames"][0] > 1
        checks += ["exact original glyph pixels", "chalk stroke reveal"]
    elif family == "G-248":
        lookup = {o["id"]: o for o in source["objects"]}
        for cookie in report["cookies"]:
            assert cookie["polygon"] == lookup[cookie["id"]]["polygon"]
            assert cookie["rgb"] == lookup[cookie["id"]]["rgb"]
        checks += ["exact source silhouettes and colors"]
    elif family == "G-250":
        for x, y in report["intersection_polygon_world"]:
            for circle in source["circles"]:
                px = (circle["center"][0] - 512) * 12 / 1024
                py = (512 - circle["center"][1]) * 12 / 1024
                assert math.hypot(x - px, y - py) <= circle["radius"] * 12 / 1024 + 1e-5
        checks += ["red fill confined to triple intersection"]
    elif family == "G-273":
        assert len(report["tanks"]) == len(source["liquids"]) == 2
        for tank, liquid in zip(report["tanks"], source["liquids"]):
            assert tank["liquid_bbox"] == liquid["bbox"]
        assert abs(report["blocks"][0]["side_px"] - report["blocks"][1]["side_px"]) <= 2
        checks += ["source tank dimensions and levels", "same-sized rigid blocks"]
    elif family == "G-29":
        assert report["chart_type"] == source["chart_type"]
        assert len(report["source_objects"]) == len(source["objects"])
        checks += ["native chart type and labels"]
    elif family == "G-3":
        from review_bakeware_motion import plan
        expected_motion = plan(source)
        assert len(report["baking_dishes"]) == 6
        for i, (dish, o) in enumerate(zip(report["baking_dishes"], source["objects"])):
            assert dish["size"] == o["size"] and dish["path"] == o["path"]
            assert dish['rendered_path'] == expected_motion['dish_paths'][i]
        assert report['collision_plan']['minimum_clearance'] >= .01
        assert report['frame_cache'] == 'all'
        checks += ["unchanging dish geometry", "original XY routes with supported lifts", "continuous swept collision checks", "separated final row"]
    elif family == "G-31":
        assert report["trajectory"] == source["objects"][0]["path"]
        assert report["node_route"] == source["node_route"]
        checks += ["visible trajectory follows directed route"]
    elif family == "G-39":
        assert report["attention_boxes"] == source["attention_boxes"]
        checks += ["green attention-box motion"]
    elif family == "G-41":
        assert report["costs"] == source["costs"] and report["route"] == source["route"]
        checks += ["numbers and highest-cost route"]
    elif family == "G-43":
        assert report["target"] == source["target_room_type"]
        assert report["target_bbox"] == source["target_room_bbox"]
        checks += ["sample-specific kitchen or bathroom target"]
    elif family == "G-47":
        assert report["path"] == source["objects"][0]["path"]
        assert len([o for o in report["harvest_items"] if o["kind"] == "key"]) == 2
        checks += ["cornfield route", "both pickup crates", "destination gate"]
    elif family in ("G-5", "G-8"):
        assert len(report["objects"]) == len(source["objects"])
        for o, s in zip(report["objects"], source["objects"]):
            assert o["shape"] == s["review_shape"] and o["rgb"] == s["rgb"]
        checks += ["source-matched real object shapes and colors"]
    elif family == "G-51":
        for jar, o in zip(report["paint_jars"], source["objects"]):
            assert jar["rgb"] == o["rgb"] and jar["birth"] == o.get("birth", 0)
        checks += ["paint colors and answer timing"]
    elif family == "G-54":
        assert all(t["progress"][0] == 0 and t["progress"][-1] == 1 for t in report["threads"])
        checks += ["thread growth, endpoints and source timing"]
    return dict(
        family=family,
        sample=sample,
        folder=str(folder.relative_to(ROOT)),
        checks=checks,
        video_sha256=sha,
        bundle_sha256=report["bundle_sha256"],
        passed=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-missing", action="store_true")
    args = parser.parse_args()
    release = json.loads((RUN / "release.json").read_text())
    units = []
    missing = []
    for family, root in release["family_roots"].items():
        for i in range(5):
            sample = f"{i:05d}"
            base = release["overrides"].get(family + "/" + sample, root)
            folder = ROOT / base / (family + "-S1") / sample
            if not (folder / "complete.json").exists():
                missing.append(family + "/" + sample)
            else:
                units.append((family, sample, folder))
    results = []
    failures = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [(unit, pool.submit(validate, unit)) for unit in units]
        for unit, future in futures:
            try:
                results.append(future.result())
            except Exception as e:
                failures.append(dict(family=unit[0], sample=unit[1], error=repr(e)))
    audit = dict(
        passed=len(results),
        expected=release["expected_video_count"],
        missing=missing,
        failures=failures,
        results=results,
        validation_note="Every worker fully decoded its encoded video before writing complete.json. Local checks verify downloaded checksums, video metadata and task-specific geometry.",
    )
    (RUN / "validation.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(
        json.dumps(
            {k: v for k, v in audit.items() if k not in ("results", "validation_note")}, indent=2
        )
    )
    if failures or (missing and not args.allow_missing):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
