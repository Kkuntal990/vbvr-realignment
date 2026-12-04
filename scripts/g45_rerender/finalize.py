"""Encode, validate and package the G-45 re-renders.

For each sample: encode work/<S>/frames -> G-45/<S>/video.mp4 (H.264, yuv420p,
+faststart, native fps), write first.png / last.png / contact.jpg, validate the ENCODED
video against the abstract ground truth, and write render.json. Then build the
before/after first-frame composites (published pilot-real vs new).

    .venv/bin/python scripts/g45_rerender/finalize.py [--samples 00000,00001]
"""

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import validate as V  # noqa: E402

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "outputs/g45-rerender-20260924"
PUBLISHED = REPO / "outputs/pilot-real-20260921/videos/G-45-S1"
SELECTED = REPO / "outputs/selected-renders-20260921/downloads/G-45-S1"


def sha(p: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(p.read_bytes()).hexdigest()


def probe(video: Path) -> dict:
    """Frame count, fps, size, codec and pixel format of an encoded video."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames",
            "-of",
            "json",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    s = json.loads(out.stdout)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {
        "codec": s["codec_name"],
        "pix_fmt": s["pix_fmt"],
        "width": s["width"],
        "height": s["height"],
        "fps": float(num) / float(den),
        "frames": int(s["nb_read_frames"]),
    }


def finalize(sample: str) -> dict:
    """Package one sample and return its validation record."""
    work = ROOT / "work" / sample
    S = json.loads((work / "scene.json").read_text())
    # Cluster renders (work/<S>/cluster, fetched by cluster.py) take precedence over local ones.
    cluster = (work / "cluster/video.mp4").exists()
    fdir = work / ("cluster/frames" if cluster else "frames")
    rep = json.loads(
        (work / ("cluster" if cluster else "frames") / "render_report.json").read_text()
    )
    frames = sorted(fdir.glob("frame_*.png"))
    assert len(frames) == S["frames"], (
        f"{sample}: {len(frames)} frames rendered, need {S['frames']}"
    )
    out = ROOT / "G-45" / sample
    out.mkdir(parents=True, exist_ok=True)
    fps = S["fps"]
    fps_arg = str(int(fps)) if float(fps).is_integer() else str(fps)
    video = out / "video.mp4"
    if cluster:
        # Encoded in-pod with the same ffmpeg settings (libx264 slow CRF16 yuv420p +faststart).
        shutil.copy(work / "cluster/video.mp4", video)
    else:
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-framerate",
                fps_arg,
                "-start_number",
                "0",
                "-i",
                str(work / "frames/frame_%04d.png"),
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-r",
                fps_arg,
                "-movflags",
                "+faststart",
                str(video),
            ],
            check=True,
        )
    shutil.copy(frames[0], out / "first.png")
    shutil.copy(frames[-1], out / "last.png")
    vid_frames = V.load_frames(None, video)
    val = V.validate(sample, vid_frames, rep)
    V.contact(sample, vid_frames, out / "contact.jpg")
    info = probe(video)
    record = {
        "schema": "g45-rerender/v1",
        "family": "G-45",
        "sample": sample,
        "design": "G-45 archive-access key-door maze, zoomed near-overhead (rerender 2026-09-24)",
        "base": "outputs/selected-renders-20260921/downloads/G-45-S1 (scripts/selected_renders/scene_a.py maze_scene) - layout/theme kept, scene rebuilt",
        "source": S["source"],
        "source_sha256": S["source_sha256"],
        "source_prompt": S["prompt"],
        "prompt_colour": S["prompt_colour"],
        "abstract_target_door_colour": S["target_door_colour"],
        "frames": info["frames"],
        "fps": info["fps"],
        "width": info["width"],
        "height": info["height"],
        "codec": info["codec"],
        "pix_fmt": info["pix_fmt"],
        "source_frames": S["frames"],
        "source_fps": S["fps"],
        "renderer": f"Blender {rep['blender']} Cycles {rep.get('device', 'METAL')}",
        "rendered_on": (
            "cluster: job g45-rerender-20260924-videos (ns svcl-self-improve), node "
            + str(json.loads((work / "cluster/complete.json").read_text()).get("node"))
            + ", GPU "
            + ", ".join(sorted(set(rep.get("gpus", []))))
            if cluster
            else "local Mac (Apple M2 Pro, Metal); rendered before the owner's cluster-only instruction"
        ),
        "samples": rep["samples"],
        "render_seconds": rep["seconds"],
        "camera": rep["camera"],
        "state_recovery": "work/<S>/scene.json from scripts/g45_rerender/extract.py: 13x13 wall grid, keys/doors by colour and cell, agent centroid per frame and key pickup frame measured from the abstract ground_truth.mp4",
        "motion": "robot placed at the abstract agent centroid in every frame (constant keys, no interpolation); key leaves the floor and rides on the robot from the abstract pickup frame",
        "video_sha256": sha(video),
        "scripts": {p.name: sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        "validation": val,
    }
    (out / "render.json").write_text(json.dumps(record, indent=1))
    return record


def before_after(sample: str) -> None:
    """Published (pilot-real) vs earlier selected-render vs new first frame."""
    tile = 480
    ims = []
    for path, lab in (
        (PUBLISHED / sample / "first.png", "published (pilot-real-20260921)"),
        (SELECTED / sample / "first.jpg", "earlier selected-render (base)"),
        (ROOT / "G-45" / sample / "first.png", "new (g45-rerender-20260924)"),
    ):
        im = cv2.imread(str(path))
        h, w = im.shape[:2]
        sc = tile / max(h, w)
        im = cv2.resize(im, (int(w * sc), int(h * sc)), interpolation=cv2.INTER_AREA)
        canvas = np.full((tile, tile, 3), 30, np.uint8)
        y0, x0 = (tile - im.shape[0]) // 2, (tile - im.shape[1]) // 2
        canvas[y0 : y0 + im.shape[0], x0 : x0 + im.shape[1]] = im
        cv2.rectangle(canvas, (0, 0), (tile, 24), (20, 20, 20), -1)
        cv2.putText(
            canvas, lab, (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA
        )
        ims.append(canvas)
    sheet = np.hstack([np.hstack([i, np.full((tile, 4, 3), 255, np.uint8)]) for i in ims])
    d = ROOT / "before_after"
    d.mkdir(exist_ok=True)
    cv2.imwrite(str(d / f"{sample}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])


def write_report(rows: list[dict]) -> None:
    """report.md: base, changes, before/after, validation tables."""
    L = []
    L.append("# G-45 key-door maze re-render (2026-09-24)\n")
    L.append(
        "Five VBVR-Natural G-45 clips re-rendered so the task reads: the whole maze fills the frame from a "
        "near-overhead camera, every key, door and the robot are large and in their abstract colours, and the "
        "robot follows the abstract agent frame by frame. Nothing was uploaded to Hugging Face; no other "
        "family's output was touched.\n"
    )
    L.append("## Base used\n")
    L.append(
        "- Started from the earlier **selected-render** `outputs/selected-renders-20260921/downloads/G-45-S1/<S>/` "
        '(top-down "ARCHIVE ACCESS" maze by `scripts/selected_renders/scene_a.py::maze_scene`), not the published '
        "`outputs/pilot-real-20260921/videos/G-45-S1/` clips (one walled bay, no maze in view, ~10 px robot; all 5 flagged "
        "render_unusable)."
    )
    L.append(
        "- The theme (archive access maze, cabinet walls, green courier robot) is kept; the scene is rebuilt in a "
        "standalone script so no shared `scripts/pilot_real/` or `scripts/selected_renders/` file was edited.\n"
    )
    L.append("## What changed vs the selected-render base\n")
    L.append("| issue in the base | fix |")
    L.append("|---|---|")
    L.append(
        "| maze filled ~60% of a 1280 px frame; storage cabinets and a wide floor border around it | camera auto-framed on the 11x11 playable area plus a sliver of the outer wall: maze fills ~97% of the frame, 1024x1024 = native bench resolution |"
    )
    L.append(
        "| walls light plaster on a light floor: corridors low-contrast | dark powder-coated archive-cabinet walls on a light polished-concrete floor (abstract black/white polarity), faint cell-grid floor seams |"
    )
    L.append(
        "| doors were filled coloured slabs (abstract doors are hollow squares) | colour-coded hollow square access portals (4 posts + top rim + matching floor tape, card reader), outer 0.80 cell |"
    )
    L.append(
        "| keys were small cards/fobs | hotel-style key: diamond-shaped coloured plastic fob (0.70-cell diagonal, room number) + split ring + brass key lying along the open corridor |"
    )
    L.append(
        "| a NON-target key was picked up whenever the robot drove over it (00000 yellow at f34, from a presence heuristic), though it stays on the floor in the abstract | pickup measured as the frame after which the key's pixels never return in the abstract video; only the target key is picked up (00000 yellow and 00004 yellow are only driven over) |"
    )
    L.append(
        "| item list came from a heuristic that also produced a full-frame 'key' and split doors | state re-extracted from each ground_truth.mp4 by `extract.py` (walls per cell, items per cell by hue and fill, agent centroid per frame) |"
    )
    L.append(
        "| glossy paints washed out under the overhead light | matte paints, Standard view transform, calibrated so element hues sit within 12 deg of the abstract |"
    )
    L.append("")
    L.append(
        "Pipeline: `scripts/g45_rerender/extract.py` -> `scene.py` (Blender 4.3.2 Cycles, 32 spp + OIDN) -> "
        "`cluster.py` (stage + Indexed GPU Job) -> `finalize.py` (H.264 yuv420p +faststart at native fps, then "
        "`validate.py` on the ENCODED video).\n"
    )
    L.append("## Where each clip was rendered\n")
    L.append("| sample | rendered on | render seconds |")
    L.append("|---|---|---|")
    for r in rows:
        L.append(f"| {r['sample']} | {r['rendered_on']} | {r['render_seconds']} |")
    L.append("")
    L.append(
        "- The design-iteration probe stills (24 spp, samples 00000/00001/00003/00004) were also rendered locally, "
        "before that instruction. 00000 was rendered on the local Mac before the owner's cluster-only instruction arrived; it passed every "
        "check and was kept, as allowed. The local render of 00001 was stopped after 3 frames and discarded; "
        "00001-00004 were rendered on the cluster (job `g45-rerender-20260924-videos`, manifest "
        "`k8s/g45-rerender/g45-rerender-20260924-videos.json`, bundle sha256 in `work/bundle.json`; generic <=48 GB "
        "GPUs via the node affinity copied from `k8s/blender-natural-2500/final-pilot-r27.json`, no tolerations, "
        "no priorityClassName)."
    )
    L.append(
        "- Cluster incident: the image's conda `ffmpeg` has no libx264, so the first 00002 pod failed at encode after "
        "rendering (Job retry re-rendered it). The four live pods were patched in place (`/opt/conda/bin/ffmpeg` -> "
        "`/usr/bin/ffmpeg`) before they reached the encode step; `cluster.py` now calls `/usr/bin/ffmpeg`."
    )
    L.append(
        "- `think-gen-mon` terminated (exit 137) during the run; results were copied through a separate pod "
        "`g45-rerender-fetch` (`k8s/g45-rerender/pod-fetch.yaml`, 1 CPU / 2Gi, no GPU), deleted afterwards.\n"
    )
    L.append("## Before / after (first frame)\n")
    L.append("Left to right: published pilot-real, earlier selected-render (base), new.\n")
    for r in rows:
        L.append(
            f"**{r['sample']}**\n\n![before/after {r['sample']}](before_after/{r['sample']}.jpg)\n"
        )
    L.append("## Validation (measured on the encoded video.mp4)\n")
    L.append(
        "Robot error = distance between the rendered green-robot centroid and the projected abstract agent centroid, "
        "in maze cells (1 cell = %.0f px), over every frame. Keys/doors: colour pixels at each item's projected "
        "location in every frame (a key counts as present if its pixels are >= 35%% of frame 0, or the robot is on "
        "its cell).\n" % rows[0]["validation"]["cell_px"]
    )
    L.append(
        "| sample | frames render/GT | fps render/GT | source sha256 | prompt key | abstract target door | robot err max / mean (cells) | key pickup (abstract = render) | final robot->door centre (cells) | inside target door | robot visible f0 (diam, cells) | keys+doors visible all frames | max hue err (deg) |"
    )
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        v = r["validation"]
        keys = [i for i in v["items"] if i["kind"] == "key"]
        picked = [i for i in keys if i.get("pickup_frame_abstract") is not None]
        pk = "; ".join(
            f"{i['colour']} f{i['pickup_frame_abstract']} ({'ok' if i['present_before_pickup'] and i['absent_after_pickup'] else 'FAIL'})"
            for i in picked
        )
        vis_ok = all(not i.get("missing_frames") for i in v["items"]) and all(
            i.get("present_before_pickup", True) and i.get("absent_after_pickup", True)
            for i in v["items"]
        )
        occl = [
            f"{i['colour']} key f{','.join(map(str, i['occluded_by_robot_frames']))}"
            for i in keys
            if i.get("occluded_by_robot_frames")
        ]
        vis_txt = ("yes" if vis_ok else "NO") + (
            f" (robot drives over {'; '.join(occl)}, as in the abstract)" if occl else ""
        )
        hmax = max([i["hue_err"] for i in v["items"]] + [v["robot"]["hue_err"]])
        L.append(
            f"| {r['sample']} | {r['frames']}/{r['source_frames']} | {r['fps']:g}/{r['source_fps']:g} | `{r['source_sha256'][:12]}` | {r['prompt_colour']} | {r['abstract_target_door_colour']} | "
            f"{v['robot']['max_err_cells']} / {v['robot']['mean_err_cells']} | {pk} | {v.get('final_robot_to_door_centre_cells')} | {'yes' if v.get('final_inside_target_door') else 'NO'} | "
            f"yes ({v['robot']['visible_frame0_diameter_cells']}) | {vis_txt} | {hmax} |"
        )
    L.append("")
    L.append("### Element colours, frame 0 (rendered hue / median saturation vs abstract hue)\n")
    L.append("| sample | element | cell | render hue | render sat | abstract hue | hue err |")
    L.append("|---|---|---|---|---|---|---|")
    for r in rows:
        v = r["validation"]
        L.append(
            f"| {r['sample']} | robot (green) | start | {v['robot']['hue']} | {v['robot']['sat']} | 120.0 | {v['robot']['hue_err']} |"
        )
        for i in v["items"]:
            L.append(
                f"| {r['sample']} | {i['colour']} {i['kind']} | {tuple(i['cell'])} | {i['hue']} | {i['sat']} | {i['abstract_hue']} | {i['hue_err']} |"
            )
    L.append("")
    L.append("## Notes and bench defects reproduced, not fixed\n")
    L.append(
        "- **00001**: the bench prompt asks for the **Red** key, but its own abstract frames pick up the **yellow** key (f31) and end in the **yellow** door. The render reproduces the abstract frames."
    )
    L.append(
        "- **00001 and 00002 have byte-identical ground-truth videos** (sha256 `79410fecbf2c...`; 00002's prompt says Yellow, which matches). Their renders are therefore identical apart from the sample id."
    )
    L.append(
        "- The abstract agent jumps one cell per frame (00003 moves half-diagonal steps at corners); the robot is keyed to the measured centroid of every frame with no interpolation, so the motion is the same stop-step motion as the ground truth."
    )
    L.append(
        "- When the abstract agent passes over a non-target key it occludes it for a frame or two (00000 yellow f34, 00004 yellow f41-42); the robot drives over the flat key fob in the same frames and the fob stays on the floor."
    )
    L.append(
        "- The key fob colour is the answer-bearing mark; the brass key and the room-number print are dressing. The carried key rides on the robot deck from the pickup frame."
    )
    L.append("")
    L.append("## Outputs\n")
    L.append(
        "- `G-45/<S>/{video.mp4, render.json, first.png, last.png, contact.jpg}` (contact: abstract top row vs render bottom row at start, pickup-1, pickup, mid, last)"
    )
    L.append("- `before_after/<S>.jpg`, `validation.json`, `work/<S>/scene.json` (recovered state)")
    L.append("- Code: `scripts/g45_rerender/{extract,scene,validate,finalize}.py`")
    (ROOT / "report.md").write_text("\n".join(L) + "\n")


def main() -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--samples", default="00000,00001,00002,00003,00004")
    a = p.parse_args()
    rows = []
    for s in a.samples.split(","):
        r = finalize(s)
        before_after(s)
        rows.append(r)
        v = r["validation"]
        logger.info(
            "%s frames=%d/%d fps=%s robot_err_max=%s final_in_door=%s",
            s,
            r["frames"],
            r["source_frames"],
            r["fps"],
            v["robot"]["max_err_cells"],
            v.get("final_inside_target_door"),
        )
    (ROOT / "validation.json").write_text(
        json.dumps([r["validation"] | {"sample": r["sample"]} for r in rows], indent=1)
    )
    if len(rows) == 5:
        write_report(rows)


if __name__ == "__main__":
    main()
