"""Validate the G-168 re-render against the abstract and the published clips.

    uv run python scripts/pilot_real/g168_fix/validate.py --renders <dir with G-168/<s>/> \
        --out outputs/g168-rerender-20260925

Measures, per sample (nothing is estimated):
- video: frame count, fps, codec, pix_fmt, moov-before-mdat (+faststart) vs the ground truth;
- source hash: render.json source_sha256 == sha256(ground_truth.mp4);
- candidates: count, colour, aspect, centre vs the abstract first frame; every candidate built
  from the same parts with the same relative dimensions; nothing else in the scene is red;
- pre-marking: no stroke segment visible at frame 0; red-paint pixels in frame 0 of the video;
- enclosure: the projected ring band (from the scene camera) contains the answer's projected
  hull and intersects no other candidate's; red pixels of the last frame inside other hulls;
- timing: first frame with red paint and the frame it reaches 98% of its final area, vs the
  abstract's onset/settle;
- camera: PSNR of frame 0 vs the published clip's frame 0 outside every candidate and the ring.
Writes validation.json, contact sheets and before/after images.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
BENCH = ROOT / (
    "outputs/bench500/vbvr-bench/Out-of-Domain_50/"
    "G-168_identify_nearest_to_square_rectangle_data-generator"
)
PUBLISHED = ROOT / "outputs/natural-prompts-20260923/hf-snapshot/videos/G-168"
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]


def decode(video: Path) -> np.ndarray:
    info = probe(video)
    w, h = int(info["width"]), int(info["height"])
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def probe(video: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,pix_fmt,r_frame_rate,nb_read_frames,width,height",
            "-of",
            "json",
            str(video),
        ],
        text=True,
    )
    return json.loads(out)["streams"][0]


def faststart(video: Path) -> bool:
    """True when the moov atom precedes mdat at the top level."""
    data = video.read_bytes()
    i, order = 0, []
    while i + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[i : i + 8])
        if size == 1:
            size = struct.unpack(">Q", data[i + 8 : i + 16])[0]
        order.append(kind.decode("latin1"))
        if size < 8:
            break
        i += size
    return "moov" in order and "mdat" in order and order.index("moov") < order.index("mdat")


def paint_mask(fr: np.ndarray) -> np.ndarray:
    """Red paint: hue within ~12 deg of red, saturated. Excludes the pink and orange frames."""
    hsv = cv2.cvtColor(fr, cv2.COLOR_RGB2HSV)  # H in [0, 180)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    return ((h <= 6) | (h >= 174)) & (s >= 150) & (v >= 60)


def poly_mask(shape, pts) -> np.ndarray:
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(np.asarray(pts)).astype(np.int32)], 1)
    return m.astype(bool)


def hull_mask(shape, pts) -> np.ndarray:
    hull = cv2.convexHull(np.round(np.asarray(pts, np.float32)).astype(np.int32))
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillConvexPoly(m, hull, 1)
    return m.astype(bool)


def psnr(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    d = (a.astype(float) - b.astype(float))[mask]
    mse = float((d**2).mean())
    return float("inf") if mse == 0 else round(10 * np.log10(255**2 / mse), 2)


def label(im: Image.Image, text: str) -> Image.Image:
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, 22], fill=(20, 20, 20))
    d.text((6, 5), text, fill=(255, 235, 150))
    return im


def validate(sid: str, rdir: Path, plan: dict, assets: Path) -> dict:
    rep = json.loads((rdir / "render.json").read_text())
    fx = rep["g168_fix"]
    gt = BENCH / sid / "ground_truth.mp4"
    gprobe, nprobe = probe(gt), probe(rdir / "video.mp4")
    new = decode(rdir / "video.mp4")
    old = decode(PUBLISHED / sid / "selected/video.mp4")
    absv = decode(gt)
    shape = new.shape[1:]
    res: dict = {"sample": sid}
    res["video"] = dict(
        frames=int(nprobe["nb_read_frames"]),
        gt_frames=int(gprobe["nb_read_frames"]),
        fps=nprobe["r_frame_rate"],
        gt_fps=gprobe["r_frame_rate"],
        codec=nprobe["codec_name"],
        pix_fmt=nprobe["pix_fmt"],
        size=[int(nprobe["width"]), int(nprobe["height"])],
        faststart=faststart(rdir / "video.mp4"),
        sha256=hashlib.sha256((rdir / "video.mp4").read_bytes()).hexdigest(),
    )
    res["video"]["ok"] = (
        res["video"]["frames"] == res["video"]["gt_frames"]
        and res["video"]["fps"] == res["video"]["gt_fps"]
        and res["video"]["codec"] == "h264"
        and res["video"]["pix_fmt"] == "yuv420p"
        and res["video"]["faststart"]
    )
    gt_sha = hashlib.sha256(gt.read_bytes()).hexdigest()
    res["source"] = dict(
        render_source_sha256=rep["source_sha256"],
        gt_sha256=gt_sha,
        ok=rep["source_sha256"] == gt_sha,
    )
    # Candidates: same construction, abstract count/colour/aspect/centre.
    cands = fx["candidates"]
    sig = {json.dumps([c["parts"], c["part_heights_rel"]]) for c in cands}
    pc = {c["id"]: c for c in plan["candidates"]}
    geo_err = max(
        max(
            abs(a - b)
            for a, b in zip(
                c["center_canvas"] + c["size_canvas"], pc[c["id"]]["center"] + pc[c["id"]]["size"]
            )
        )
        for c in cands
    )
    res["candidates"] = dict(
        count=len(cands),
        abstract_count=len(plan["candidates"]),
        parts=cands[0]["parts"],
        identical_construction=len(sig) == 1,
        max_centre_size_error_canvas_px=geo_err,
        colours=[c["rgb"] for c in cands],
        aspects=[c["aspect"] for c in cands],
        other_red_meshes=fx["other_red_meshes"],
    )
    res["candidates"]["ok"] = (
        len(cands) == len(plan["candidates"])
        and len(sig) == 1
        and geo_err <= 1e-6
        and not fx["other_red_meshes"]
    )
    # Projected geometry.
    ring_outer = poly_mask(shape, fx["ring"]["outer_px"])
    ring_inner = poly_mask(shape, fx["ring"]["inner_px"])
    band = ring_outer & ~ring_inner
    hulls = {c["id"]: hull_mask(shape, c["footprint_px"] + c["top_px"]) for c in cands}
    ans = plan["answer"]
    everything = np.zeros(shape[:2], bool)
    for m in hulls.values():
        everything |= m
    # Pre-marking.
    red0 = paint_mask(new[0])
    red0_old = paint_mask(old[0])
    res["premark"] = dict(
        segments_visible_frame0=fx["segments_visible_by_frame"][0],
        red_px_frame0=int(red0.sum()),
        red_px_frame0_published=int(red0_old.sum()),
        red_px_frame0_in_task=int(
            (red0 & cv2.dilate(ring_outer.astype(np.uint8), np.ones((41, 41))).astype(bool)).sum()
        ),
    )
    res["premark"]["ok"] = (
        res["premark"]["segments_visible_frame0"] == 0 and res["premark"]["red_px_frame0"] == 0
    )
    # Enclosure (scene geometry through the render camera) and the last frame's actual paint.
    redL = paint_mask(new[-1])
    others = [k for k in hulls if k != ans]
    res["enclosure"] = dict(
        answer=ans,
        answer_hull_px=int(hulls[ans].sum()),
        answer_hull_inside_ring_px=int((hulls[ans] & ring_inner).sum()),
        answer_hull_touching_band_px=int((hulls[ans] & band).sum()),
        others_touching_band_px={k: int((hulls[k] & band).sum()) for k in others},
        others_inside_ring_px={k: int((hulls[k] & ring_inner).sum()) for k in others},
        red_px_last=int(redL.sum()),
        red_px_last_on_other_hulls={k: int((redL & hulls[k]).sum()) for k in others},
        red_px_last_outside_band=int(
            (redL & ~cv2.dilate(band.astype(np.uint8), np.ones((5, 5))).astype(bool)).sum()
        ),
        min_gap_px_to_other=None,
        min_gap_px_to_answer=None,
    )
    # Pixel gaps between the band and each hull (distance transform of the band).
    dist = cv2.distanceTransform((~band).astype(np.uint8), cv2.DIST_L2, 3)
    res["enclosure"]["min_gap_px_to_other"] = round(
        float(min(dist[hulls[k]].min() for k in others)), 1
    )
    res["enclosure"]["min_gap_px_to_answer"] = round(float(dist[hulls[ans]].min()), 1)
    e = res["enclosure"]
    e["ok"] = (
        e["answer_hull_inside_ring_px"] == e["answer_hull_px"]
        and e["answer_hull_touching_band_px"] == 0
        and all(v == 0 for v in e["others_touching_band_px"].values())
        and all(v == 0 for v in e["others_inside_ring_px"].values())
        and all(v == 0 for v in e["red_px_last_on_other_hulls"].values())
    )
    # Timing: from the rendered pixels, against the abstract's.
    counts = [int(paint_mask(f).sum()) for f in new]
    final = counts[-1]
    onset_px = next((i for i, c in enumerate(counts) if c >= 3), None)
    settle_px = next((i for i, c in enumerate(counts) if c >= 0.98 * final), None)
    res["timing"] = dict(
        abstract_onset=plan["onset_frame"],
        abstract_settle=plan["settle_frame"],
        scene_first_segment=fx["first_visible_frame"],
        scene_complete=fx["complete_frame"],
        video_first_red=onset_px,
        video_98pct_red=settle_px,
        red_px_by_frame=counts,
    )
    t = res["timing"]
    t["ok"] = (
        t["scene_first_segment"] == t["abstract_onset"]
        and t["scene_complete"] == t["abstract_settle"]
        and onset_px is not None
        and abs(onset_px - t["abstract_onset"]) <= 2
        and abs(settle_px - t["abstract_settle"]) <= 3
    )
    # Camera: frame 0 against the published frame 0, away from everything this fix touched.
    bg = ~cv2.dilate((everything | ring_outer).astype(np.uint8), np.ones((61, 61))).astype(bool)
    res["camera"] = dict(
        psnr_frame0_vs_published_background=psnr(new[0], old[0], bg),
        background_fraction=round(float(bg.mean()), 3),
        mean_abs_diff_background=round(
            float(np.abs(new[0].astype(float) - old[0].astype(float))[bg].mean()), 3
        ),
    )
    res["camera"]["ok"] = bool(res["camera"]["psnr_frame0_vs_published_background"] >= 30)
    # Images: contact sheet (abstract row over natural row at the same frame indices).
    idx = [
        0,
        plan["onset_frame"],
        (plan["onset_frame"] + plan["settle_frame"]) // 2,
        plan["settle_frame"],
        len(new) - 1,
    ]
    tiles_a = [label(Image.fromarray(absv[i]).resize((256, 256)), f"abstract f{i}") for i in idx]
    tiles_n = [label(Image.fromarray(new[i]).resize((256, 256)), f"natural f{i}") for i in idx]
    sheet = Image.new("RGB", (256 * len(idx), 512), "white")
    for k, (a, n) in enumerate(zip(tiles_a, tiles_n)):
        sheet.paste(a, (256 * k, 0))
        sheet.paste(n, (256 * k, 256))
    sheet.save(rdir / "contact.jpg", quality=90)
    Image.fromarray(new[0]).save(rdir / "first.png")
    Image.fromarray(new[-1]).save(rdir / "last.png")
    ba = Image.new("RGB", (4 * 384, 2 * 384), "white")
    row = [
        (Image.open(BENCH / sid / "first_frame.png").convert("RGB"), "abstract first"),
        (Image.fromarray(old[0]), "published first"),
        (Image.fromarray(new[0]), "fixed first"),
        (Image.fromarray(new[plan["onset_frame"] + 12]), f"fixed f{plan['onset_frame'] + 12}"),
        (Image.open(BENCH / sid / "final_frame.png").convert("RGB"), "abstract final"),
        (Image.fromarray(old[-1]), "published last"),
        (Image.fromarray(new[-1]), "fixed last"),
        (Image.fromarray(new[plan["settle_frame"]]), f"fixed f{plan['settle_frame']} (settle)"),
    ]
    for k, (im, text) in enumerate(row):
        ba.paste(label(im.resize((384, 384)), text), (384 * (k % 4), 384 * (k // 4)))
    ba.save(assets / f"{sid}_before_after.jpg", quality=88)
    res["ok"] = all(
        res[k]["ok"]
        for k in ("video", "source", "candidates", "premark", "enclosure", "timing", "camera")
    )
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", type=Path, required=True)
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    plan = json.loads(args.plan.read_text())
    assets = args.out / "report_assets"
    assets.mkdir(parents=True, exist_ok=True)
    results = {}
    for sid in SAMPLES:
        rdir = args.renders / "G-168" / sid
        if not (rdir / "video.mp4").exists():
            continue
        results[sid] = validate(sid, rdir, plan[sid], assets)
        r = results[sid]
        print(
            sid,
            "OK" if r["ok"] else "FAIL",
            {
                k: r[k]["ok"]
                for k in (
                    "video",
                    "source",
                    "candidates",
                    "premark",
                    "enclosure",
                    "timing",
                    "camera",
                )
            },
        )
    (args.out / "validation.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
