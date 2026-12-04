"""Validate G-160 re-renders against the published clips, the ground truth and the neighbours.

Per sample (published clip vs re-render):
  * container: frames, fps, codec, pix_fmt, 1024 square, +faststart (moov before mdat);
    frames/fps must equal the bench ground truth, and render.json source_sha256 must equal
    the ground-truth video's sha256;
  * scene unchanged: mean |diff| of every pre-onset frame against the published clip;
  * ring timing: first frame whose red-rim pixel count jumps (published vs new);
  * ring vs neighbours on the LAST frame, measured on pixels: rim pixels (saturated red
    that were not red before onset) inside / nearest to each other scale's image-space
    silhouette hull (geometry.py model, validated against the render), plus the modelled
    floor and image clearance of the ring geometry itself.

    .venv/bin/python scripts/g160_rerender/validate.py \
        --new-root outputs/g160-rerender-20260925/G-160
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as G  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PUB = REPO / "outputs/natural-prompts-20260923/hf-snapshot-7de47ca/videos/G-160"
BENCH = next((REPO / "outputs/bench500/vbvr-bench/Out-of-Domain_50").glob("G-160_*"))
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]
RIM = 50  # R-G and R-B above this = ring rim (the floor glow around it stays below)


def frames(path: Path) -> np.ndarray:
    """Decode every frame to uint8 RGB (N, H, W, 3)."""
    info = probe(path)
    w, h = info["width"], info["height"]
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def probe(path: Path) -> dict:
    """ffprobe stream facts + faststart."""
    s = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-count_frames",
                "-show_entries",
                "stream=codec_name,pix_fmt,r_frame_rate,nb_read_frames,width,height",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
    )["streams"][0]
    head = path.read_bytes()[: 1 << 20]
    moov, mdat = head.find(b"moov"), head.find(b"mdat")
    num, den = map(int, s["r_frame_rate"].split("/"))
    return {
        "codec": s["codec_name"],
        "pix_fmt": s["pix_fmt"],
        "fps": num / den,
        "frames": int(s["nb_read_frames"]),
        "width": s["width"],
        "height": s["height"],
        "faststart": moov != -1 and (mdat == -1 or moov < mdat),
    }


def rim_mask(fr: np.ndarray, pre: np.ndarray) -> np.ndarray:
    """Saturated red pixels that were not already red before the ring appeared."""
    f = fr.astype(int)
    p = pre.astype(int)
    red = (f[..., 0] - f[..., 1] > RIM) & (f[..., 0] - f[..., 2] > RIM)
    was = (p[..., 0] - p[..., 1] > RIM) & (p[..., 0] - p[..., 2] > RIM)
    return red & ~was


def inside_poly(pts: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Convex polygon containment."""
    return G.signed_dist_to_poly(pts, poly) < 0


def tube_mask(L: G.Layout, centreline: np.ndarray, z: float, grow_px: int = 3) -> np.ndarray:
    """Image mask of the ring tube's projected silhouette (occlusion ignored), dilated."""
    surf = G.tube_surface(centreline, G.TUBE_R, z, n_cs=16, step=0.002)
    uv = np.round(G.project(L, surf)).astype(int)
    ok = (uv[:, 0] >= 0) & (uv[:, 0] < G.RES) & (uv[:, 1] >= 0) & (uv[:, 1] < G.RES)
    m = np.zeros((G.RES, G.RES), bool)
    m[uv[ok, 1], uv[ok, 0]] = True
    out = m.copy()
    for dy in range(-grow_px, grow_px + 1):
        for dx in range(-grow_px, grow_px + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def ring_vs_neighbours(
    L: G.Layout, fr: np.ndarray, pre: np.ndarray, centreline: np.ndarray, z: float
) -> dict:
    """Rendered rim pixels inside / nearest to every other scale's silhouette hull.

    Rim = new saturated-red pixels within the ring's own projected silhouette. New red
    pixels outside it are red light bounced onto nearby surfaces (a white scale face next
    to the ring turns pink); those are counted separately as `tint_px`.
    """
    red = rim_mask(fr, pre)
    tm = tube_mask(L, centreline, z)
    m = red & tm
    ys, xs = np.nonzero(m)
    pts = np.stack([xs, ys], 1).astype(float) + 0.5
    ty, tx = np.nonzero(red & ~tm)
    tpts = np.stack([tx, ty], 1).astype(float) + 0.5
    rows = []
    for i, s in enumerate(L.scales):
        if i == L.answer:
            continue
        hull = G.scale_hull(L, s)
        sd = G.signed_dist_to_poly(pts, hull) if len(pts) else np.array([np.inf])
        tint = int((G.signed_dist_to_poly(tpts, hull) < 0).sum()) if len(tpts) else 0
        rows.append(
            {
                "scale": s["text"],
                "rim_px_inside": int((sd < 0).sum()),
                "min_clearance_px": round(float(sd.min()), 1),
                "tint_px": tint,
            }
        )
    c = G.project(L, np.array([[L.scales[L.answer]["x"], L.scales[L.answer]["y"], 0.0]]))[0]
    rad = np.linalg.norm(pts - c, axis=1) if len(pts) else np.array([0.0])
    return {
        "rim_px": int(m.sum()),
        "red_px_outside_tube": int((red & ~tm).sum()),
        "rim_extent_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        if len(pts)
        else None,
        "rim_radius_px_about_answer": [
            round(float(np.percentile(rad, 2)), 1),
            round(float(np.percentile(rad, 98)), 1),
        ],
        "neighbours": rows,
        "min_clearance_px": min(r["min_clearance_px"] for r in rows),
        "rim_px_inside_others": sum(r["rim_px_inside"] for r in rows),
        "tint_px_on_others": sum(r["tint_px"] for r in rows),
    }


def onset(v: np.ndarray, pre_idx: int = 0) -> int:
    """First frame index whose rim count exceeds 200 px (relative to frame 0)."""
    for i in range(len(v)):
        if rim_mask(v[i], v[pre_idx]).sum() > 200:
            return i
    return -1


def sha(p: Path) -> str:
    """sha256 of a file."""
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--new-root", type=Path, default=None)
    ap.add_argument(
        "--out", type=Path, default=REPO / "outputs/g160-rerender-20260925/validation.json"
    )
    a = ap.parse_args()
    res = {}
    for s in SAMPLES:
        L = G.load(s)
        gt = BENCH / s / "ground_truth.mp4"
        gti = probe(gt)
        pub_path = PUB / s / "revised/video.mp4"
        pv = frames(pub_path)
        po = onset(pv)
        row = {
            "gt": {"frames": gti["frames"], "fps": gti["fps"], "sha256": sha(gt)},
            "published": {
                "sha256": sha(pub_path),
                **probe(pub_path),
                "ring_onset_index": po,
                "last": ring_vs_neighbours(L, pv[-1], pv[po - 1], L.ring_pts, G.TUBE_Z),
                "model": G.measure(L, L.ring_pts),
            },
        }
        new = a.new_root / s / "video.mp4" if a.new_root else None
        if new and new.exists():
            nv = frames(new)
            no = onset(nv)
            rep = json.loads((new.parent / "render.json").read_text())
            pre = [
                float(np.abs(nv[i].astype(int) - pv[i].astype(int)).mean())
                for i in range(min(po, no))
            ]
            after_pre = [
                float(np.abs(nv[i].astype(int) - pv[i].astype(int)).mean())
                for i in range(no, len(nv))
            ]
            fit = (
                json.loads((new.parent / "ring_spec.json").read_text())
                if (new.parent / "ring_spec.json").exists()
                else None
            )
            pts_world = None
            if fit:
                pts_world = np.array(
                    [[(x - L.centre[0]) * L.S, -(y - L.centre[1]) * L.S] for x, y in fit["pts_src"]]
                )
            row["new"] = {
                "sha256": sha(new),
                **probe(new),
                "ring_onset_index": no,
                "render_json": {
                    k: rep.get(k)
                    for k in (
                        "bundle_sha256",
                        "source_sha256",
                        "frames",
                        "fps",
                        "devices",
                        "answer_ring",
                        "source_code_sha256",
                        "video_sha256",
                    )
                },
                "pre_onset_mean_abs_diff_vs_published": {
                    "max": round(max(pre), 3),
                    "mean": round(float(np.mean(pre)), 3),
                },
                "post_onset_mean_abs_diff_vs_published": round(float(np.mean(after_pre)), 3),
                "last": ring_vs_neighbours(
                    L, nv[-1], nv[no - 1], np.vstack([pts_world, pts_world[:1]]), fit["z"]
                ),
                "model": G.measure(L, np.vstack([pts_world, pts_world[:1]]), z=fit["z"])
                if fit
                else None,
            }
            n = row["new"]
            n["checks"] = {
                "frames_eq_gt": n["frames"] == gti["frames"],
                "fps_eq_gt": abs(n["fps"] - gti["fps"]) < 1e-6,
                "h264_yuv420p_faststart_1024": n["codec"] == "h264"
                and n["pix_fmt"] == "yuv420p"
                and n["faststart"]
                and n["width"] == n["height"] == 1024,
                "source_hash_eq_gt": rep.get("source_sha256") == row["gt"]["sha256"],
                "video_hash_eq_report": rep.get("video_sha256") == n["sha256"],
                "onset_eq_published": no == po,
                "no_rim_px_inside_other_scales": n["last"]["rim_px_inside_others"] == 0,
                "pixel_clearance_gt_0": n["last"]["min_clearance_px"] > 0,
            }
        res[s] = row
        pub = row["published"]["last"]
        line = (
            f"{s} published: onset {po}, rim px inside others {pub['rim_px_inside_others']}, "
            f"min clearance {pub['min_clearance_px']} px"
        )
        if "new" in row:
            line += (
                f" | new: onset {row['new']['ring_onset_index']}, inside "
                f"{row['new']['last']['rim_px_inside_others']}, clearance "
                f"{row['new']['last']['min_clearance_px']} px, checks "
                f"{all(row['new']['checks'].values())}"
            )
        print(line, flush=True)
    a.out.write_text(json.dumps(res, indent=1))
    print(a.out)


if __name__ == "__main__":
    main()
