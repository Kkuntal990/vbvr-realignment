"""Freeze owner-review scenes and render only the requested families on Nautilus."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tarfile
from pathlib import Path

import cluster

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--families", nargs="+", required=True)
    parser.add_argument("--mode", choices=["probe", "videos"], default="probe")
    parser.add_argument("--parallel", type=int, default=5)
    parser.add_argument("--reuse", action="store_true")
    parser.add_argument("--job-name", help="Distinct job name when rendering another subset of a frozen batch")
    parser.add_argument("--size", type=int, default=1024, help="Frame size; use smaller CPU previews when appropriate")
    parser.add_argument("--render-samples", type=int, help="Cycles sample count override for diagnostic previews")
    parser.add_argument("--cpu", action="store_true", help="Use CPU workers for short or mostly static full clips")
    parser.add_argument("--cpus", type=int, default=4, help="CPU cores per worker; avoid starving the GPU during scene updates and denoising")
    parser.add_argument("--samples", nargs="+", help="Explicit sample subset for additional QA")
    parser.add_argument("--units-json", help="Explicit [design, family, sample] units for mixed-family batches")
    args = parser.parse_args()
    run = ROOT / "outputs/owner-review-20260922" / args.batch
    run.mkdir(parents=True, exist_ok=True)
    remote = f"/outputs/owner-review-20260922/{args.batch}"
    if not args.reuse:
        archive = run / "source.tar.gz"
        with tarfile.open(archive, "w:gz") as bundle:
            for path in sorted((ROOT / "scripts/pilot_real").glob("*.py")):
                bundle.add(path, arcname=path.name)
            for name in ("render_designs.py", "v2_assets.py"):
                bundle.add(ROOT / "scripts/design_previews" / name, arcname=name)
            bundle.add(ROOT / "configs/pilot_real/cards.json", arcname="cards.json")
            bundle.add(
                ROOT / "scripts/selected_renders/harness_tracks_a.py", arcname="harness_tracks_a.py"
            )
            for family in args.families:
                inputs = ROOT / "outputs/selected-renders-20260921/input" / family
                for path in sorted(inputs.glob("*/input.json")):
                    bundle.add(path, arcname=f"input/{family}/{path.parent.name}/input.json")
            # Alpine context is not present in the original shared asset archive.
            # Add only the local assets required by this family to its frozen bundle.
            if "G-202" in args.families:
                assets = ROOT / "assets/theme-real-v3"
                for relative in ("hdri/alps_field_2k.hdr", "pbr/Snow011", "pbr/Ground037"):
                    bundle.add(assets / relative, arcname="assets/" + relative)
        sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        destination = f"{remote}/source/{sha}"
        subprocess.run(
            cluster.K + ["exec", cluster.POD, "--", "mkdir", "-p", destination], check=True
        )
        subprocess.run(
            cluster.K + ["cp", str(archive), f"{cluster.POD}:{destination}/bundle.tar.gz"],
            check=True,
        )
        (run / "bundle.json").write_text(
            json.dumps(
                dict(sha256=sha, path=f"{destination}/bundle.tar.gz", families=args.families),
                indent=2,
            )
        )
    else:
        info = json.loads((run / "bundle.json").read_text())
        assert set(args.families) <= set(info["families"])
    cluster.RUN = run
    cluster.RUNTIME = cluster.RUNTIME.replace("/outputs/pilot-real-20260921", remote)
    # The review gallery serves the verified full-resolution video. Producing an
    # unused second 768px copy kept GPUs idle during a slow CPU transcode.
    cluster.RUNTIME = '\n'.join(
        line for line in cluster.RUNTIME.splitlines()
        if "str(out/'web.mp4')" not in line
    )
    cluster.RUNTIME = cluster.RUNTIME.replace(
        "'-crf','17','-pix_fmt'", "'-preset','fast','-crf','17','-pix_fmt'"
    )
    # Include setup time in worker-level utilization estimates. Per-clip samples
    # alone omit apt/unpack/startup and overstate utilization for very short jobs.
    cluster.RUNTIME = cluster.RUNTIME.replace(
        "set -euo pipefail\n", 'set -euo pipefail\nexport REVIEW_WORKER_STARTED_AT="$(date +%s)"\n'
    )
    cluster.RUNTIME = cluster.RUNTIME.replace(
        "MODE=os.environ['MODE']\n", "MODE=os.environ['MODE']\n"
        "worker_started=float(os.environ['REVIEW_WORKER_STARTED_AT']); worker_busy_seconds=0.0\n"
    )
    cluster.RUNTIME = cluster.RUNTIME.replace(
        "def do_unit(unit):\n", "def do_unit(unit):\n global worker_busy_seconds\n"
    )
    cluster.RUNTIME = cluster.RUNTIME.replace(
        " (out/'render.json').write_text(json.dumps(meta,indent=2))",
        " meta['end_to_end_seconds']=round(time.time()-start,1)\n"
        " meta['gpu_utilization_including_postprocessing_estimate']="
        "round(meta['gpu_utilization_mean']*meta['elapsed_seconds']/meta['end_to_end_seconds'],1) "
        "if meta.get('gpu_utilization_mean') is not None else None\n"
        " worker_busy_seconds+=(meta.get('gpu_utilization_mean') or 0)*meta['elapsed_seconds']/100\n"
        " meta['worker_wall_seconds_including_setup']=round(time.time()-worker_started,1)\n"
        " meta['worker_gpu_utilization_including_setup_estimate']=round(100*worker_busy_seconds/"
        "meta['worker_wall_seconds_including_setup'],1) if meta.get('gpu_utilization_mean') is not None else None\n"
        " (out/'render.json').write_text(json.dumps(meta,indent=2))"
    )
    if args.mode == 'probe' or args.cpu:
        # Three-frame previews spend too little time rendering to keep a GPU busy.
        # Use four CPU cores for these; full video jobs retain dedicated GPUs.
        start = cluster.RUNTIME.index('nvidia-smi --query-gpu=name,memory.total')
        end = cluster.RUNTIME.index('mkdir -p /tmp/pilot/')
        cluster.RUNTIME = cluster.RUNTIME[:start] + cluster.RUNTIME[end:]
        cluster.RUNTIME = cluster.RUNTIME.replace('OMP_NUM_THREADS=1', 'OMP_NUM_THREADS=4')
        cluster.RUNTIME = cluster.RUNTIME.replace("'-t','1'", "'-t','4'")
        cluster.RUNTIME = cluster.RUNTIME.replace("'--device','gpu'", "'--device','cpu'")
        cluster.RUNTIME = cluster.RUNTIME.replace("python -u - <<'WORK'", "python -m pip install --disable-pip-version-check --quiet pillow\npython -u - <<'WORK'")
        cluster.RUNTIME = '\n'.join(
            '   try:pass' if line.lstrip().startswith('try:gpu.append(') else line
            for line in cluster.RUNTIME.splitlines()
        )
    original_run = cluster.run

    def apply_with_exclusion(command, **kwargs):
        if "apply" in command and "-f" in command:
            path = Path(command[command.index("-f") + 1])
            spec = json.loads(path.read_text())
            for level in ('requests','limits'):
                spec['spec']['template']['spec']['containers'][0]['resources'][level]['cpu']=str(args.cpus)
            if args.mode == 'probe' or args.cpu:
                container = spec['spec']['template']['spec']['containers'][0]
                container['image'] = 'python:3.12-slim'
                for level in ('requests', 'limits'):
                    container['resources'][level].pop('nvidia.com/gpu', None)
                    container['resources'][level]['cpu'] = str(args.cpus)
            terms = spec["spec"]["template"]["spec"]["affinity"]["nodeAffinity"][
                "requiredDuringSchedulingIgnoredDuringExecution"
            ]["nodeSelectorTerms"]
            for term in terms:
                if args.mode == 'probe' or args.cpu:
                    term['matchExpressions'] = [e for e in term['matchExpressions'] if not e['key'].startswith('nvidia.com/')]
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
            path.write_text(json.dumps(spec, indent=2))
        return original_run(command, **kwargs)

    cluster.run = apply_with_exclusion
    samples = args.samples or (
        ["00000"] if args.mode == "probe" else [f"{i:05d}" for i in range(5)]
    )
    units = [[family + "-S1", family, sample] for family in args.families for sample in samples]
    if args.units_json:
        units=json.loads(args.units_json)
        assert units and all(len(u)==3 and u[0]==u[1]+'-S1' and u[1] in args.families and u[2] in {f'{i:05d}' for i in range(5)} for u in units)
    cluster.submit(
        args.job_name or f"review-{args.batch}-{args.mode}",
        units,
        args.mode,
        args.parallel,
        args.size,
        args.render_samples or (64 if args.mode == "probe" else 96),
    )


if __name__ == "__main__":
    main()
