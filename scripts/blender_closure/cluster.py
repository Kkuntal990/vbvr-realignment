"""Stage immutable closure source and run finite GPU preview/render jobs."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/blender-closure-20261026"
REMOTE = "/outputs/blender-closure-20261026"
POD = "blender-closure-stage-20261026"
K = ["kubectl", "-n", "svcl-self-improve"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["stage", "submit", "fetch"])
    parser.add_argument("--mode", choices=["probe", "videos"], default="probe")
    parser.add_argument("--name", default="blender-closure-probe-r1")
    parser.add_argument("--units", type=Path)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--contacts-only", action="store_true")
    parser.add_argument("--media-only", action="store_true")
    args = parser.parse_args()
    archive = RUN / "bundle.tar.gz"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    remote = f"{REMOTE}/source/{digest}"
    if args.action == "stage":
        subprocess.run(K + ["exec", POD, "--", "mkdir", "-p", remote], check=True)
        subprocess.run(K + ["cp", str(archive), f"{POD}:{remote}/bundle.tar.gz"], check=True)
        subprocess.run(
            K
            + [
                "exec",
                POD,
                "--",
                "python",
                "-c",
                f"import pathlib,hashlib; p=pathlib.Path('{remote}/bundle.tar.gz'); "
                f"assert hashlib.sha256(p.read_bytes()).hexdigest()=='{digest}'; "
                "print('STAGED',p.stat().st_size)",
            ],
            check=True,
        )
        (RUN / "bundle.json").write_text(
            json.dumps({"sha256": digest, "path": remote + "/bundle.tar.gz"}, indent=2)
        )
        return
    if args.action == "fetch":
        dest = RUN / args.name
        dest.mkdir(exist_ok=True)
        if args.media_only:
            known = []
            for receipt in dest.glob("videos/*/*/complete.json"):
                video = receipt.with_name("video.mp4")
                if video.exists() and hashlib.sha256(video.read_bytes()).hexdigest() == json.loads(
                    receipt.read_text()
                ).get("video_sha256"):
                    known.append(str(receipt.parent.relative_to(dest)))
            script = (
                "import pathlib,tarfile,sys,json; "
                f"r=pathlib.Path('{REMOTE}/{args.name}'); known={known!r}; "
                "t=tarfile.open(fileobj=sys.stdout.buffer,mode='w|'); "
                "[t.add(p.parent/name,arcname=str((p.parent/name).relative_to(r))) "
                "for p in r.glob('videos/*/*/complete.json') "
                "if str(p.parent.relative_to(r)) not in known "
                "for name in ('video.mp4','render.json','complete.json','contact.jpg')]; t.close()"
            )
            process = subprocess.Popen(
                K + ["exec", POD, "--", "python", "-c", script], stdout=subprocess.PIPE
            )
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                archive.extractall(dest, filter="data")
            if process.wait():
                raise RuntimeError("Media fetch failed")
        elif args.contacts_only:
            script = (
                "import pathlib,tarfile,sys; "
                f"r=pathlib.Path('{REMOTE}/{args.name}'); "
                "t=tarfile.open(fileobj=sys.stdout.buffer,mode='w|'); "
                "[t.add(p,arcname=str(p.relative_to(r))) for p in r.rglob('*') "
                "if p.is_file() and p.name in ('contact.jpg','render.json','complete.json')]; "
                "t.close()"
            )
            process = subprocess.Popen(
                K + ["exec", POD, "--", "python", "-c", script], stdout=subprocess.PIPE
            )
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                archive.extractall(dest, filter="data")
            if process.wait():
                raise RuntimeError("Preview fetch failed")
        else:
            subprocess.run(K + ["cp", f"{POD}:{REMOTE}/{args.name}", str(dest)], check=True)
        return
    info = json.loads((RUN / "bundle.json").read_text())
    assert info["sha256"] == digest
    template = json.loads(
        (ROOT / "k8s/pilot-real/review-sequence-bakery-r1-videos.json").read_text()
    )
    template["metadata"] = {
        "name": args.name,
        "namespace": "svcl-self-improve",
        "labels": {"app": "blender-closure-20261026"},
    }
    spec = template["spec"]
    spec.update(
        completions=args.parallel,
        parallelism=args.parallel,
        activeDeadlineSeconds=7200,
        maxFailedIndexes=0,
    )
    spec["template"]["metadata"] = {"labels": {"app": "blender-closure-20261026"}}
    pod = spec["template"]["spec"]
    container = pod["containers"][0]
    container["resources"] = {
        "requests": {
            "cpu": "1",
            "memory": "3Gi",
            "nvidia.com/gpu": "1",
            "ephemeral-storage": "6Gi",
        },
        "limits": {"cpu": "1", "memory": "3Gi", "nvidia.com/gpu": "1", "ephemeral-storage": "7Gi"},
    }
    units = json.loads((args.units or RUN / "units.json").read_text())
    if args.mode == "probe" and not args.units:
        seen = set()
        units = [u for u in units if not (u[1] in seen or seen.add(u[1]))]
    values = {
        "BUNDLE": info["path"],
        "BUNDLE_SHA": digest,
        "UNITS": json.dumps(units),
        "MODE": args.mode,
        "SIZE": "1024",
        "SPP": "32" if args.mode == "probe" else "96",
        "WORKER_SHARDS": str(args.parallel),
    }
    for entry in container["env"]:
        if entry["name"] in values:
            entry["value"] = values[entry["name"]]
    runtime = container["command"][2]
    runtime = runtime.replace(
        "/outputs/owner-review-20260922/sequence-bakery-r1", REMOTE + "/" + args.name
    )
    # Stop on the first failed preview instead of occupying a GPU for doomed candidates.
    runtime = runtime.replace(
        "except Exception as e:print('UNIT_FAILED',unit,repr(e),flush=True);failed.append(unit)",
        "except Exception as e:print('UNIT_FAILED',unit,repr(e),flush=True);raise",
    )
    if args.mode == "videos":
        # Overlap two independent render processes on one small GPU. Each has its
        # own scratch directory; shared assets and the source bundle are read-only.
        for kind in ("requests", "limits"):
            container["resources"][kind]["cpu"] = "2"
            container["resources"][kind]["memory"] = "4Gi"
        runtime = runtime.replace(
            "work=pathlib.Path('/tmp/pilot/work');",
            "work=pathlib.Path('/tmp/pilot/work')/design/sid;",
        )
        runtime = runtime.replace("work.mkdir()", "work.mkdir(parents=True)")
        runtime = runtime.replace("time.sleep(3)", "time.sleep(0.5)")
        start = runtime.index("failed=[]\nfor unit in units[idx::shards]:")
        runtime = (
            runtime[:start]
            + """from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=2) as executor:
 futures=[executor.submit(do_unit,unit) for unit in units[idx::shards]]
 for future in futures:future.result()
WORK
"""
        )
        # Concurrent samples observe aggregate GPU load, not per-process load.
        runtime = runtime.replace(
            "(out/'render.json').write_text(json.dumps(meta,indent=2))",
            "meta.pop('worker_gpu_utilization_including_setup_estimate',None); "
            "meta['gpu_utilization_scope']='aggregate GPU with two concurrent Blender processes'; "
            "(out/'render.json').write_text(json.dumps(meta,indent=2))",
        )
    # Check the embedded worker syntax before asking the cluster to run it.
    worker = runtime.split("python -u - <<'WORK'\n", 1)[1].rsplit("\nWORK", 1)[0]
    compile(worker, "<blender-closure-worker>", "exec")
    container["command"][2] = runtime
    manifest = RUN / (args.name + ".json")
    manifest.write_text(json.dumps(template, indent=2) + "\n")
    assert "tolerations" not in pod and "priorityClassName" not in pod
    subprocess.run(K + ["apply", "-f", str(manifest)], check=True)


if __name__ == "__main__":
    main()
