"""Prepare unmarked G-15 Blender inputs and score generated routes using camera calibration."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import route_poc_blender as blender
from PIL import Image
from route_poc_score import goal_distances, grid_neighbors

SIZE = 384
FRAMES = 49
DEFAULT_ROOT = Path("outputs/thinkgen-poc-20261127/blender-video")
DEFAULT_SOURCE = Path("outputs/blender-train-1m/runs/pf-probe2")
PROMPT = (
    "On this tiled pool deck, move the yellow pool-cleaning robot from the blue start square "
    "to the red goal square on the 10 by 10 grid. Move one cell at a time up, down, left, or "
    "right. Follow a shortest route, avoid every grey block, and stop at the goal. Keep the "
    "camera and the grid still."
)


def prepare(root, source):
    records = {}
    for file in sorted((source / "jobs").glob("*.jsonl")):
        for line in file.read_text().splitlines():
            job = json.loads(line)
            if job["design"] == "G-15":
                records[job["record"]["clip_id"]] = job["record"]
    # Fix the ordering and length criterion before looking at any generated video.
    cases = []
    for clip_id, record in sorted(records.items()):
        if not 4 <= len(record["answer"]["route"]) - 1 <= 8:
            continue
        directory = source / "clips" / f"G-15_{clip_id}"
        first_frame = directory / "frames/frame_0001.png"
        if not first_frame.is_file() or not (directory / "video.mp4").is_file():
            continue
        name = directory.name
        (root / name).mkdir(parents=True, exist_ok=True)
        with Image.open(first_frame) as image:
            image.convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(
                root / name / "plain.png"
            )
        cases.append(
            dict(
                name=name,
                source=str(directory),
                start=record["scene"]["start"],
                end=record["scene"]["end"],
                obstacles=[
                    e["attrs"]["cell"] for e in record["entities"] if e["kind"] == "obstacle"
                ],
                reference_route=record["answer"]["route"],
            )
        )
        if len(cases) == 2:
            break
    if len(cases) != 2:
        raise ValueError("Need two complete G-15 reference clips satisfying length 4–8")
    (root / "cases.json").write_text(
        json.dumps(dict(prompt=PROMPT, cases=[dict(name=c["name"]) for c in cases]), indent=2)
        + "\n"
    )
    (root / "evaluation.json").write_text(json.dumps(cases, indent=2) + "\n")
    print("Prepared", [c["name"] for c in cases])


def read_frames(path):
    cap = cv2.VideoCapture(str(path))
    frames = []
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        cap.release()
    return frames


def measure(frames, case, manifest, center_tolerance=0.34):
    result = dict(strict=False, frames=len(frames), trackable_frames=0)
    if len(frames) != FRAMES or any(f.shape[:2] != (SIZE, SIZE) for f in frames):
        return dict(result, failure="missing frames or unexpected size")
    # The homography is expressed in pixels at the generation resolution.
    _, image_to_grid = blender.camera_geometry(dict(manifest, size=SIZE))
    small = [
        cv2.resize(f, (blender.TRACKING_SIZE, blender.TRACKING_SIZE), interpolation=cv2.INTER_AREA)
        for f in frames
    ]
    centers, route = blender.track_blender(small, SIZE, image_to_grid, center_tolerance)
    points = [
        None if p is None else cv2.perspectiveTransform(np.float32([[p]]), image_to_grid)[0, 0]
        for p in centers
    ]

    def at(point, cell):
        return point is not None and np.max(np.abs(point - cell)) < center_tolerance

    cells = list(map(tuple, route))
    obstacles = set(map(tuple, case["obstacles"]))
    start, goal = tuple(case["start"]), tuple(case["end"])
    distances = goal_distances(case)
    all_seen = all(p is not None for p in points)
    begins, ends = bool(at(points[0], start)), bool(at(points[-1], goal))
    jump = any(
        a is not None and b is not None and np.linalg.norm(a - b) > 0.75
        for a, b in zip(points, points[1:])
    )
    illegal = any(tuple(np.rint(p).astype(int)) in obstacles for p in points if p is not None)
    off_grid = any(
        np.any(np.rint(p) < 0) or np.any(np.rint(p) > 9) for p in points if p is not None
    )
    neighboring = all(b in grid_neighbors(a) for a, b in zip(cells, cells[1:]))
    optimum_length = distances[start]
    prefix = 0
    if cells[:1] == [start]:
        for a, b in zip(cells, cells[1:]):
            if b not in grid_neighbors(a) or distances.get(b) != distances[a] - 1:
                break
            prefix += 1
    strict = (
        all_seen
        and begins
        and ends
        and not jump
        and not illegal
        and not off_grid
        and neighboring
        and len(cells) - 1 == optimum_length
    )
    return dict(
        strict=bool(strict),
        frames=len(frames),
        trackable_frames=sum(x is not None for x in points),
        starts_at_source=begins,
        ends_at_goal=ends,
        jump=jump,
        hit_obstacle=illegal,
        off_grid=off_grid,
        adjacent_cells=neighboring,
        observed_cells=route,
        optimal_moves=optimum_length,
        valid_prefix_moves=prefix,
    )


def measure_with_sensitivity(frames, case, manifest):
    result = measure(frames, case, manifest)
    result["strict_by_center_tolerance"] = {
        str(t): measure(frames, case, manifest, t)["strict"] for t in (0.28, 0.40)
    }
    result["strict_by_center_tolerance"]["0.34"] = result["strict"]
    return result


def verify(root):
    results = []
    for case in json.loads((root / "evaluation.json").read_text()):
        directory = Path(case["source"])
        manifest = json.loads((directory / "manifest.json").read_text())
        original = read_frames(directory / "video.mp4")
        if len(original) != manifest["frames"]:
            raise ValueError(f"Invalid frame count for {directory}")
        indices = np.rint(np.linspace(0, len(original) - 1, FRAMES)).astype(int)
        frames = [
            cv2.resize(original[i], (SIZE, SIZE), interpolation=cv2.INTER_AREA) for i in indices
        ]
        controls = dict(
            reference=frames,
            frozen=[frames[0]] * FRAMES,
            teleport=[frames[0]] * (FRAMES // 2) + [frames[-1]] * (FRAMES - FRAMES // 2),
        )
        for control, video in controls.items():
            row = measure_with_sensitivity(video, case, manifest)
            results.append(dict(name=case["name"], control=control, **row))
            if row["strict"] != (control == "reference"):
                raise ValueError(f"{case['name']} {control}: {row}")
    (root / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
    print([(r["name"], r["control"], r["strict"], r["trackable_frames"]) for r in results])


def score(root, arm):
    results = []
    for case in json.loads((root / "evaluation.json").read_text()):
        manifest = json.loads((Path(case["source"]) / "manifest.json").read_text())
        video = root / case["name"] / (arm + ".mp4")
        frames = read_frames(video) if video.is_file() else []
        results.append(
            dict(
                name=case["name"],
                video=str(video),
                **measure_with_sensitivity(frames, case, manifest),
            )
        )
    report = dict(
        arm=arm, clips=len(results), strict=sum(r["strict"] for r in results), cases=results
    )
    (root / (arm + "-scores.json")).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify", "score"))
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--arm", default="plain", help="Per-case generated video filename stem")
    options = parser.parse_args()
    cv2.setNumThreads(1)
    if options.action == "prepare":
        prepare(options.root, options.source)
    elif options.action == "verify":
        verify(options.root)
    else:
        score(options.root, options.arm)
