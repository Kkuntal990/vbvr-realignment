"""Audit RGB route tracking on G-15-v2 Blender references with manifest camera calibration."""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))
import think_gen  # noqa: E402

# The natural evaluator and the training renderer live in separate sibling checkouts.
think_gen.__path__.append(str(REPO.parent / "vbvr-blender-train/src/think_gen"))
from route_poc_inputs import public_layout  # noqa: E402
from route_poc_score import track  # noqa: E402

from think_gen.natural_evalkit.change import change_field  # noqa: E402

TRACKING_SIZE = 256


def camera_geometry(manifest):
    if manifest["design_version"] != "g15-v2" or manifest["camera"]["projection"] != "PERSP":
        raise ValueError("This calibration is for G-15-v2 perspective renders")
    camera = manifest["camera"]
    world_to_camera = np.linalg.inv(camera["matrix_world"])
    width = manifest["size"]
    scale = manifest["audit"]["framing"]["units_per_px"]
    focal = width * camera["lens_mm"] / camera["sensor_width_mm"]

    def project(x, y):
        # Match generic.world_xy and the G-15 design's anchor height in Blender.
        cx, cy, cz, _ = world_to_camera @ [(x - 512) * scale, (512 - y) * scale, 0.15, 1]
        return np.array([width / 2 - focal * cx / cz, width / 2 + focal * cy / cz])

    corners = np.float32([[0, 0], [9, 0], [9, 9], [0, 9]])
    pixels = np.float32([project((x + 0.5) * 102, (y + 0.5) * 102) for x, y in corners])
    return project, cv2.getPerspectiveTransform(pixels, corners)


def read_video(path, width, expected_frames):
    video = cv2.VideoCapture(str(path))
    frames = []
    first = None
    abstract_hits = 0
    try:
        while True:
            ok, bgr = video.read()
            if not ok:
                break
            if bgr.shape[:2] != (width, width):
                raise ValueError(f"Unexpected frame dimensions in {path}")
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            if first is None:
                first = Image.fromarray(rgb)
            abstract_hits += int(track(rgb) is not None)
            frames.append(
                cv2.resize(bgr, (TRACKING_SIZE, TRACKING_SIZE), interpolation=cv2.INTER_AREA)
            )
    finally:
        video.release()
    if not frames or len(frames) != expected_frames:
        raise ValueError(f"{path} has {len(frames)} frames, expected {expected_frames}")
    return frames, first, abstract_hits


def track_blender(frames, width, image_to_grid, center_tolerance=0.34):
    background = np.median(np.stack(frames), axis=0).astype(np.uint8)
    background_lab = cv2.cvtColor(background, cv2.COLOR_BGR2LAB)
    centers, route = [], []
    for frame in frames:
        changes = change_field(cv2.cvtColor(frame, cv2.COLOR_BGR2LAB), background_lab)
        if not changes.components:
            centers.append(None)
            continue
        pixel = np.array(changes.components[0].centroid) * width / TRACKING_SIZE
        centers.append(pixel)
        loc = cv2.perspectiveTransform(np.float32([[pixel]]), image_to_grid)[0, 0]
        cell = np.rint(loc).astype(int)
        if np.max(np.abs(loc - cell)) < center_tolerance and (
            not route or route[-1] != cell.tolist()
        ):
            route.append(cell.tolist())
    return centers, route


def audit(directory, record):
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    project, image_to_grid = camera_geometry(manifest)
    video = directory / "video.mp4"
    frames, first, abstract_hits = read_video(video, manifest["size"], manifest["frames"])
    expected = (
        tuple(record["scene"]["start"]),
        tuple(record["scene"]["end"]),
        {tuple(e["attrs"]["cell"]) for e in record["entities"] if e["kind"] == "obstacle"},
    )
    try:
        layout = public_layout(first)
        error = None
    except ValueError as exc:
        layout, error = None, str(exc)

    centers, route = track_blender(frames, manifest["size"], image_to_grid)
    anchors = manifest["anchors"]["agent"]
    agent = next(e for e in record["entities"] if e["id"] == "agent")
    centroid_errors, projection_errors = [], []
    for index, anchor in anchors.items():
        i = int(index)
        if centers[i] is not None:
            centroid_errors.append(np.linalg.norm(centers[i] - anchor[:2]))
        state = agent["track"][i]
        projection_errors.append(np.linalg.norm(project(state["x"], state["y"]) - anchor[:2]))
    return dict(
        clip=directory.name,
        source_video=str(video),
        manifest=str(manifest_path),
        frames=len(frames),
        abstract_layout_returned=layout is not None,
        abstract_layout_exact=layout == expected,
        abstract_layout_error=error,
        abstract_blob_frames=abstract_hits,
        calibrated_tracker_frames=sum(p is not None for p in centers),
        tracked_cells=route,
        reference_cells=record["answer"]["route"],
        route_exact=route == record["answer"]["route"],
        rgb_to_blender_anchor_median_px=round(float(np.median(centroid_errors)), 3)
        if centroid_errors
        else None,
        camera_projection_max_error_px=round(max(projection_errors), 3),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, default=Path("outputs/blender-train-1m/runs/pf-probe2")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/thinkgen-poc-20261127/blender-compatibility.json"),
    )
    args = parser.parse_args()
    cv2.setNumThreads(1)
    records = {}
    for job in sorted((args.source / "jobs").glob("*.jsonl")):
        with job.open() as lines:
            for line in lines:
                row = json.loads(line)
                if row["design"] == "G-15":
                    record = row["record"]
                    records[record["clip_id"]] = record
    rows = [
        audit(directory, records[directory.name.removeprefix("G-15_")])
        for directory in sorted((args.source / "clips").glob("G-15_*"))
        if directory.is_dir()
    ]
    if not rows:
        raise ValueError(f"No G-15 clips in {args.source / 'clips'}")
    counts = dict(
        clips=len(rows),
        frames=sum(r["frames"] for r in rows),
        abstract_reader_returned=sum(r["abstract_layout_returned"] for r in rows),
        abstract_layout_exact=sum(r["abstract_layout_exact"] for r in rows),
        abstract_blob_frames=sum(r["abstract_blob_frames"] for r in rows),
        calibrated_track_frames=sum(r["calibrated_tracker_frames"] for r in rows),
        calibrated_reference_routes_exact=sum(r["route_exact"] for r in rows),
    )
    result = dict(
        source=str(args.source),
        scope="G-15-v2 fixed-camera Blender reference videos.",
        reference_routes="records in jobs/*.jsonl, record.answer.route",
        method=(
            "Apply the existing change_field detector to 256px OpenCV Lab frames against a "
            "per-pixel temporal median background. Use the largest changed component, manifest "
            "camera geometry and the 0.15 world-unit robot anchor height to recover a grid "
            "position. Count consecutive distinct cell visits within 0.34 cells per axis of "
            "a cell center. The job records and per-frame anchors supply evaluation targets."
        ),
        implementation_sources=[
            "docs/analysis/thinkgen-icml-2026-11-26/route_poc_blender.py",
            "src/think_gen/natural_evalkit/change.py",
            "../vbvr-blender-train/src/think_gen/blender_train/blender/vendor_eval_r2/render_any.py",
            "../vbvr-blender-train/src/think_gen/blender_train/blender/designs/g15.py",
            "../vbvr-blender-train/src/think_gen/blender_train/adapters/grid.py",
            "docs/analysis/thinkgen-icml-2026-11-26/route_poc_inputs.py",
        ],
        counts=counts,
        rows=rows,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
