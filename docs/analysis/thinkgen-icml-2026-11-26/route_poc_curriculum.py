"""Build matched fixed-start and mixed-start training manifests for a native Wan G-15 pilot.

Run `select` in the planner environment and `render` in the dataset environment. Both
commands take the existing POC output directory. Video paths are relative to curriculum/.
"""

import argparse
import csv
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import route_poc_inputs as inputs


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def layout(board):
    def point(channel):
        y, x = np.argwhere(board[channel])[0]
        return int(x), int(y)

    blocked = {(int(x), int(y)) for y, x in np.argwhere(board[0])}
    return point(1), point(2), blocked


def select(root, out):
    from route_pair_learning import samples

    pilot = json.loads((root / "cases.json").read_text())["cases"]
    exclude = {case["name"].split("-")[0] for case in pilot} | {"00000015"}
    split = samples(exclude)
    key = inputs.audit["grid_key"]
    seen = {key(*layout(board)) for _, boards, _, _ in split["test"] for board in boards}
    seen.update(
        key(tuple(c["start"]), tuple(c["end"]), set(map(tuple, c["obstacles"]))) for c in pilot
    )
    parents = []
    for media, boards, _, length in sorted(
        split["train"], key=lambda row: digest("curriculum|" + row[0])
    ):
        if not 4 <= length <= 8:
            continue
        original, goal, first = layout(boards[0])
        sibling_start, sibling_goal, second = layout(boards[1])
        assert (original, goal) == (sibling_start, sibling_goal)
        branches = {"original": first, "edited": second}
        available = []
        for blocked in branches.values():
            distance, count = inputs.audit["distances"](goal, blocked)
            assert distance[original] == length and count[original] == 1
            available.append(
                {cell for cell in distance if distance[cell] == length and count[cell] == 1}
            )
        alternatives = sorted(
            (available[0] & available[1]) - {original},
            key=lambda pt: digest(f"{media}|{pt[0]}|{pt[1]}"),
        )
        for alt in alternatives:
            keys = {
                key(start, goal, blocked)
                for start in (original, alt)
                for blocked in branches.values()
            }
            if len(keys) == 4 and not seen.intersection(keys):
                break
        else:
            continue
        seen.update(keys)
        parent = dict(
            id=media, length=length, start=original, alternate_start=alt, end=goal, branches={}
        )
        for branch, blocked in branches.items():
            entries = {}
            for state, start in [("reference", original), ("alternate", alt)]:
                route = inputs.grid.bfs_path(start, goal, blocked, "LUDR")
                assert (
                    len(route) == length + 1
                    and inputs.grid.count_shortest(start, goal, blocked) == 1
                )
                entries[state] = dict(video=f"videos/{media}-{branch}-{state}.mp4", route=route)
            parent["branches"][branch] = dict(obstacles=sorted(blocked), **entries)
        parents.append(parent)
        if len(parents) == 32:
            break
    if len(parents) != 32:
        raise ValueError(f"Only {len(parents)} qualifying parents")
    (out / "selection.json").write_text(
        json.dumps(dict(train_split=len(split["train"]), parents=parents), indent=2) + "\n"
    )
    print(
        f"Selected {len(parents)} training parents, all with a shared alternate start.", flush=True
    )


def render_one(job):
    import route_poc_score as verification
    from PIL import Image

    out, media, branch, state, start, goal, obstacles, route, sibling_route, relative = job
    path = out / relative
    case = dict(start=start, end=goal, obstacles=obstacles, route=route, sibling=sibling_route)
    rec = inputs.g15.build(inputs.SourceClip("G-15", media, "", inputs.PROMPT, case))
    assert rec.answer["route"] == route and rec.answer["shortest_paths"] == 1
    # Match the complete reference duration within a layout. Sampling includes both endpoint holds.
    time_indices = np.rint(np.linspace(0, rec.frames - 1, 49)).astype(int)
    if not path.exists():
        partial = path.with_suffix(".partial.mp4")
        cmd = [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "384x384",
            "-r",
            "16",
            "-i",
            "pipe:0",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(partial),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            previous, pixels = -1, None
            for i in time_indices:
                if i != previous:
                    pixels = inputs.raster.render(rec, int(i), 384).tobytes()
                    previous = i
                encoder.stdin.write(pixels)
            encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError(f"ffmpeg failed for {relative}")
        partial.replace(path)
    frames = verification.read_video(path)
    assert inputs.public_layout(Image.fromarray(frames[0])) == (
        tuple(start),
        tuple(goal),
        set(map(tuple, obstacles)),
    )
    result = verification.score(frames, case, verification.goal_distances(case))
    assert result["strict"] and result["visits"] == list(map(tuple, route)), (relative, result)
    return dict(
        parent=media,
        branch=branch,
        start_type=state,
        video=relative,
        frames=49,
        strict=True,
        reference_frames=rec.frames,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def render(out):
    import cv2

    cv2.setNumThreads(1)
    (out / "videos").mkdir(exist_ok=True)
    selected = json.loads((out / "selection.json").read_text())
    jobs, fixed, mixed = [], [], []
    for p in selected["parents"]:
        branches = p["branches"]
        for label, other in [("original", "edited"), ("edited", "original")]:
            b = branches[label]
            fixed.extend([b["reference"]["video"], b["reference"]["video"]])
            mixed.extend([b["reference"]["video"], b["alternate"]["video"]])
            for state, start in [("reference", p["start"]), ("alternate", p["alternate_start"])]:
                jobs.append(
                    (
                        out,
                        p["id"],
                        label,
                        state,
                        start,
                        p["end"],
                        b["obstacles"],
                        b[state]["route"],
                        branches[other][state]["route"],
                        b[state]["video"],
                    )
                )
    with ThreadPoolExecutor(max_workers=2) as workers:
        validation = list(workers.map(render_one, jobs))
    for name, paths in [("fixed-start.csv", fixed), ("mixed-start.csv", mixed)]:
        with (out / name).open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["video", "prompt"])
            writer.writerows((v, inputs.PROMPT) for v in paths)
    manifest = dict(
        family="G-15",
        renderer="abstract G-15 raster",
        train_split=selected["train_split"],
        parents=len(selected["parents"]),
        matched_length_range=[4, 8],
        shortest_paths_per_clip=1,
        fixed_start_rows=len(fixed),
        mixed_start_rows=len(mixed),
        distinct_videos=len(validation),
        fps=16,
        size=[384, 384],
        frames=49,
        selection="selection.json",
        decoding="Every decoded board and complete tracked route matched its reference.",
        clips=validation,
    )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print({k: v for k, v in manifest.items() if k != "clips"}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["select", "render"])
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    directory = args.root / "curriculum"
    directory.mkdir(exist_ok=True)
    if args.stage == "select":
        select(args.root, directory)
    else:
        render(directory)
