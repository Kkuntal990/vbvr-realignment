"""Render the G-21 theatre-curtain redesign on Nautilus and package the clips locally.

Equivalent to `review_batch.py --families G-21 --mode videos`, with three differences
that keep this run isolated from the concurrent owner-review sessions:

* the frozen bundle carries the re-derived G-21 inputs from
  `recover_g21_occluders.py` (`outputs/g21-rerender-20260924/input`), not the shared
  `selected-renders-20260921/input`, whose shape classes are wrong for 00001/00004;
* staging and fetching go through the long-lived `think-gen-mon` helper pod, never
  `cluster.ensure_pod()`, which deletes and recreates the shared `pilot-real-stage` pod;
* outputs land under `/outputs/g21-rerender-20260924/<mode>/G-21-S1/<sample>/`.

The worker runtime (Blender 4.3.2 GPU, <=48 GiB non-A100 check, libx264 crf 17 yuv420p
+faststart at native fps, full decode check) is `cluster.RUNTIME` unchanged apart from
the output root and the dropped 768 px web copy. Job affinity is the permitted-GPU list
of `k8s/selected-renders/selected-correction-r1.json` plus review_batch's host
exclusions; no tolerations, no priorityClassName.

    .venv/bin/python scripts/pilot_real/submit_g21_theatre.py submit --mode videos
    .venv/bin/python scripts/pilot_real/submit_g21_theatre.py fetch --mode videos
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cluster  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/g21-rerender-20260924"
REMOTE = "/outputs/g21-rerender-20260924"
HELPER = "think-gen-mon"
SAMPLES = ["00000", "00001", "00002", "00003", "00004"]
K = cluster.K


def stage() -> dict:
    build = RUN / "cluster/bundle"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    here = ROOT / "scripts/pilot_real"
    for name in ("render_pilot.py", "render_any.py", "kits.py", "stage.py"):
        shutil.copy2(here / name, build / name)
    for path in sorted(here.glob("review_*.py")):
        shutil.copy2(path, build / path.name)
    for name in ("render_designs.py", "v2_assets.py"):
        shutil.copy2(ROOT / "scripts/design_previews" / name, build / name)
    shutil.copy2(
        ROOT / "scripts/selected_renders/harness_tracks_a.py", build / "harness_tracks_a.py"
    )
    shutil.copy2(ROOT / "configs/pilot_real/cards.json", build / "cards.json")
    for sample in SAMPLES:
        dst = build / "input/G-21" / sample
        dst.mkdir(parents=True)
        shutil.copy2(RUN / "input/G-21" / sample / "input.json", dst / "input.json")
    # The shared design-assets archive has neither the theatre HDRI nor the plank PBR;
    # ship them in the bundle, as review_batch does for G-202's alpine assets.
    assets = ROOT / "assets/theme-real-v3"
    for relative in ("hdri/theater_01_2k.hdr", "pbr/Planks012"):
        src = assets / relative
        if src.is_dir():
            shutil.copytree(src, build / "assets" / relative)
        else:
            (build / "assets" / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, build / "assets" / relative)
    # Other sessions edit these modules concurrently; never freeze a half-written file.
    for path in build.glob("*.py"):
        ast.parse(path.read_text(), filename=str(path))
    tar = RUN / "cluster/bundle.tar.gz"
    with tarfile.open(tar, "w:gz") as t:
        for p in sorted(build.rglob("*")):
            if p.is_file():
                t.add(p, arcname=str(p.relative_to(build)), recursive=False)
    sha = hashlib.sha256(tar.read_bytes()).hexdigest()
    dest = f"{REMOTE}/source/{sha}"
    cluster.run(K + ["exec", HELPER, "--", "mkdir", "-p", dest])
    cluster.run(K + ["cp", str(tar), f"{HELPER}:{dest}/bundle.tar.gz"])
    remote_sha = subprocess.check_output(
        [*K, "exec", HELPER, "--", "sha256sum", f"{dest}/bundle.tar.gz"], text=True
    ).split()[0]
    assert remote_sha == sha, (remote_sha, sha)
    info = dict(sha256=sha, path=f"{dest}/bundle.tar.gz", bytes=tar.stat().st_size)
    (RUN / "cluster/bundle.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def runtime() -> str:
    text = cluster.RUNTIME.replace("/outputs/pilot-real-20260921", REMOTE)
    return "\n".join(line for line in text.splitlines() if "str(out/'web.mp4')" not in line)


def submit(mode: str, samples: list[str], spp: int, tag: str) -> None:
    info = stage()
    units = [["G-21-S1", "G-21", s] for s in samples]
    base = json.loads((ROOT / "k8s/selected-renders/selected-correction-r1.json").read_text())
    affinity = json.loads(json.dumps(base["spec"]["template"]["spec"]["affinity"]))
    for term in affinity["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"][
        "nodeSelectorTerms"
    ]:
        term["matchExpressions"].append(
            dict(
                key="kubernetes.io/hostname",
                operator="NotIn",
                values=[
                    "k8s-haosu-22.sdsc.optiputer.net",
                    "gpn-fiona-mizzou-8.rnet.missouri.edu",
                    "hcc-nrp-shor-c6017.unl.edu",
                ],
            )
        )
    name = f"g21-theatre-20260924-{mode}-{tag}"
    env = dict(
        BUNDLE=info["path"],
        BUNDLE_SHA=info["sha256"],
        ASSET_SHA=cluster.ASSET_SHA,
        UNITS=json.dumps(units),
        MODE=mode,
        SIZE="1024",
        SPP=str(spp),
        WORKER_SHARDS=str(len(units)),
        NVIDIA_DRIVER_CAPABILITIES="compute,utility,graphics",
    )
    pod = {
        "restartPolicy": "Never",
        "affinity": affinity,
        "containers": [
            {
                "name": "render",
                "image": "pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel",
                "command": ["bash", "-lc", runtime()],
                "env": [{"name": k, "value": v} for k, v in env.items()],
                "resources": {
                    "requests": {
                        "cpu": "4",
                        "memory": "3Gi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "6Gi",
                    },
                    # NRP policy: every limit within 20% of its request.
                    "limits": {
                        "cpu": "4",
                        "memory": "3600Mi",
                        "nvidia.com/gpu": "1",
                        "ephemeral-storage": "7Gi",
                    },
                },
                "volumeMounts": [{"name": "outputs", "mountPath": "/outputs"}],
            }
        ],
        "volumes": [
            {"name": "outputs", "persistentVolumeClaim": {"claimName": "think-gen-outputs-pvc"}}
        ],
    }
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": name,
            "namespace": "svcl-self-improve",
            "labels": {"app": "pilot-real", "mode": mode, "family": "G-21"},
        },
        "spec": {
            "completionMode": "Indexed",
            "completions": len(units),
            "parallelism": len(units),
            "backoffLimitPerIndex": 0,
            "maxFailedIndexes": len(units),
            "activeDeadlineSeconds": 7200,
            "ttlSecondsAfterFinished": 86400,
            "template": {
                "metadata": {"labels": {"app": "pilot-real", "mode": mode, "family": "G-21"}},
                "spec": pod,
            },
        },
    }
    assert "toleration" not in json.dumps(job) and "priorityClassName" not in json.dumps(job)
    path = ROOT / "k8s/pilot-real" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, indent=2) + "\n")
    cluster.run(K + ["apply", "-f", str(path)])
    print(name, info["sha256"], path)


def extract(video: Path, frame: int, dest: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{frame - 1})",
            "-frames:v",
            "1",
            str(dest),
        ],
        check=True,
    )


def fetch(mode: str) -> None:
    what = (
        "video.mp4",
        "render.json",
        "complete.json",
        "first.png",
        "middle.png",
        "last.png",
        "render.log",
    )
    patterns = " -o ".join(f"-name '{w}'" for w in what)
    cmd = (
        f"cd {REMOTE}/{mode} && find . -type f \\( {patterns} \\) -print0 | tar -czf - --null -T -"
    )
    raw = RUN / "cluster" / mode
    raw.mkdir(parents=True, exist_ok=True)
    tar = raw / "_fetch.tar.gz"
    with tar.open("wb") as fh:
        subprocess.run([*K, "exec", HELPER, "--", "sh", "-c", cmd], stdout=fh, check=True)
    subprocess.run(["tar", "-xzf", str(tar), "-C", str(raw)], check=True)
    tar.unlink()
    for folder in sorted((raw / "G-21-S1").glob("*")):
        if not (folder / "complete.json").exists():
            print("incomplete", folder.name)
            continue
        meta = json.loads((folder / "render.json").read_text())
        video = folder / "video.mp4"
        assert hashlib.sha256(video.read_bytes()).hexdigest() == meta["video_sha256"]
        out = RUN / "G-21" / folder.name
        out.mkdir(parents=True, exist_ok=True)
        for name in ("video.mp4", "render.json", "first.png", "last.png", "render.log"):
            shutil.copy2(folder / name, out / name)
        track, hide = meta["curtain_track"], meta["curtain"]["hide_frame"]
        covered = [t["frame"] for t in track if t["objects_hidden"]]
        marks = [
            ("first", 1),
            ("props hidden", covered[len(covered) // 2]),
            ("last visible", hide - 1),
            ("gone", hide),
            ("last", meta["frames"]),
        ]
        sheet = Image.new("RGB", (5 * 320, 348), "#eeece7")
        draw = ImageDraw.Draw(sheet)
        for col, (label, f) in enumerate(marks):
            png = out / f"frame_{f:04d}.png"
            extract(video, f, png)
            im = Image.open(png).convert("RGB")
            im.thumbnail((320, 320))
            sheet.paste(im, (col * 320, 28))
            draw.text((col * 320 + 8, 9), f"G-21 {folder.name} f{f} {label}", fill="black")
            if label == "props hidden":
                shutil.move(png, out / "mid.png")
            else:
                png.unlink()
        sheet.save(out / "contact.jpg", quality=92)
        print("packaged", folder.name, meta["video_sha256"][:12])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["submit", "fetch"])
    ap.add_argument("--mode", choices=["probe", "videos"], default="videos")
    ap.add_argument("--samples", nargs="*", default=SAMPLES)
    ap.add_argument("--spp", type=int, default=96)
    ap.add_argument("--tag", default="r3", help="job-name suffix; one per submission")
    args = ap.parse_args()
    if args.action == "submit":
        submit(args.mode, args.samples, args.spp, args.tag)
    else:
        fetch(args.mode)


if __name__ == "__main__":
    main()
