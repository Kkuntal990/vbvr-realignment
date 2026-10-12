"""O-55 fixed: the camera orbit is an Omni edit of the Blender orbit, with both photographs pinned.

The owner kept this family's staging (a block sculpture on a workbench, the camera travelling
half a circle round it) and asked for the error to go (2026-10-12). The error was Omni's own
orbit between a first and a last photograph: a cross-dissolve half way, the sculpture changing
shape, once the wrong way round. Here Omni does not invent the orbit. The Blender guide of the
sample, which is a true orbit, is the edit source (its 25 views interpolated to a steady 24 fps
over four seconds, then held), and the natural first and last photographs go in the frame roles,
so the far view is fixed and the bench has to turn with the sculpture. Without the last
photograph Omni kept the bench still and turned only the sculpture; from the unsmoothed guide the
orbit came out in ten steps a second.

``build`` writes ``design/guide_smooth5.mp4`` and the request; ``draw`` makes ``draws/draw<k>.mp4``;
``check`` measures a draw (no cut: no step far above the usual one; the camera does travel; the
ends near the photographs).

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o55_orbit.py build|draw|check ...
"""

from __future__ import annotations

import datetime
import hashlib
import json
import subprocess
import sys
import time

import cv2
import numpy as np

from think_gen.omni_photoreal import client, prepare, restage

OLD = restage.RUN.parent / "edit-r13" / "O-55"  # the samples' guide and natural photographs
SAMPLES = ("00002", "00003")
MOVE_FPS = 6  # the guide's views are spread at this rate: 25 views take a little over 4 s
FRAMES = 120
PROMPT = (
    "Make Video1 look like real camera footage of the workbench in Image1. Video1 is a camera "
    "orbit: the camera travels half a circle around the block sculpture at a steady height and "
    "tilt, exactly as in Video1, and ends on the view of Image2 from the opposite side. The "
    "sculpture, the tools, the shavings and the bench are fixed to one another and never move: "
    "only the camera moves, so the whole bench turns in the picture together with the sculpture. "
    "Keep the camera's path, speed and timing of Video1. Every frame is a real in-between view: "
    "no fade, no blend, no jump, no cut, and the sculpture never changes shape. No people or "
    "hands. No dialogue. No music."
)


def step_sizes(frames: list[np.ndarray]) -> np.ndarray:
    """Mean absolute change between consecutive frames."""
    f = [x.astype(np.float32) for x in frames]
    return np.array([float(np.abs(b - a).mean()) for a, b in zip(f, f[1:])])


def build(sample: str) -> dict:
    """The smooth five-second guide and the request of one sample."""
    out = restage.item_dir(f"O-55/{sample}") / "design"
    out.mkdir(parents=True, exist_ok=True)
    guide = restage.read_frames(OLD / sample / "guide" / "guide.mp4")
    views = [guide[0]] + [b for a, b, s in zip(guide, guide[1:], step_sizes(guide)) if s > 1.0]
    prepare.write_video(views, out / "guide_views.mp4", MOVE_FPS)
    smooth = "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(out / "guide_views.mp4"),
        "-vf",
        smooth,
    ]
    command += [
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-pix_fmt",
        "yuv420p",
        str(out / "guide_moving.mp4"),
    ]
    subprocess.run(command, check=True)
    moving = restage.read_frames(out / "guide_moving.mp4")
    frames = (moving + [moving[-1]] * FRAMES)[:FRAMES]
    prepare.write_video(frames, out / "guide_smooth5.mp4", restage.FPS)
    for name in ("natural_first.png", "natural_last.png"):
        cv2.imwrite(str(out / name), cv2.imread(str(OLD / sample / "design" / name)))
    report = {
        "item": f"O-55/{sample}",
        "views": len(views),
        "frames": len(frames),
        "prompt": PROMPT,
        "moving_frames": min(len(moving), FRAMES),
    }
    (out / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def draw(sample: str, number: int) -> dict:
    """One Omni edit of the smooth guide with the two photographs in the frame roles."""
    folder = restage.item_dir(f"O-55/{sample}")
    out = folder / "draws"
    out.mkdir(exist_ok=True)
    if (out / f"draw{number}.json").exists():
        return json.loads((out / f"draw{number}.json").read_text())
    design = folder / "design"
    body = client.video_edit_request(
        design / "guide_smooth5.mp4",
        PROMPT,
        task="edit",
        frame_roles=True,
        reference=[design / "natural_first.png", design / "natural_last.png"],
    )
    pool = restage.keys()
    first = int(hashlib.sha256(f"O-55/{sample}|orbit|{number}".encode()).hexdigest(), 16) % len(
        pool
    )
    record = {
        "item": f"O-55/{sample}",
        "draw": number,
        "kind": "restage:guide-edit+first+last",
        "text": PROMPT,
        "status": "error",
        "errors": [],
        "key": None,
        "interaction_id": None,
        "elapsed_s": None,
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    for key in (pool[first], pool[(first + 1) % len(pool)]):
        record["key"] = key.name
        started = time.time()
        try:
            response, _ = client.interact(body, key, attempts=3)
        except client.UnknownOutcomeError as exc:
            record["errors"].append(str(exc))
            continue  # unknown outcome: one more key, never the same request on the same key
        except client.GoogleApiError as exc:
            record["errors"].append(str(exc)[:300])
            break
        (out / f"draw{number}.mp4").write_bytes(client.output_bytes(response, "video", key))
        record.update(
            status="ok",
            interaction_id=response.get("id"),
            elapsed_s=round(time.time() - started, 1),
        )
        break
    (out / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    return record


def check(sample: str, number: int) -> dict:
    """Measure ``draws/draw<k>.mp4``: travel, steadiness, the two ends."""
    folder = restage.item_dir(f"O-55/{sample}")
    frames = restage.read_frames(folder / "draws" / f"draw{number}.mp4")
    first = cv2.imread(str(folder / "design" / "natural_first.png")).astype(np.float32)
    last = cv2.imread(str(folder / "design" / "natural_last.png")).astype(np.float32)
    steps = step_sizes(frames)
    moving = steps[steps > 0.8]
    opposite = float(np.abs(frames[-1].astype(np.float32) - frames[0].astype(np.float32)).mean())
    result = {
        "item": f"O-55/{sample}",
        "draw": number,
        "frames": len(frames),
        "start_diff": round(float(np.abs(frames[0] - first).mean()), 1),
        "end_diff": round(float(np.abs(frames[-1] - last).mean()), 1),
        "moving_steps": int(len(moving)),
        "step_median": round(float(np.median(moving)), 1),
        "step_max": round(float(steps.max()), 1),
        "first_to_last_diff": round(opposite, 1),
    }
    result["orbit_kept"] = bool(
        len(moving) >= 80
        and result["step_max"] <= 1.8 * result["step_median"]
        and opposite > 25
        and len(frames) >= FRAMES - 2
    )
    (folder / "draws" / f"draw{number}.check.json").write_text(json.dumps(result, indent=1))
    return result


def main() -> None:
    """``build`` | ``draw <numbers...>`` | ``check <numbers...>``, for both samples."""
    command, numbers = sys.argv[1], [int(v) for v in sys.argv[2:]]
    for sample in SAMPLES:
        if command == "build":
            print(build(sample))
        for number in numbers:
            result = draw(sample, number) if command == "draw" else check(sample, number)
            print({k: v for k, v in result.items() if k not in ("text",)})


if __name__ == "__main__":
    main()
