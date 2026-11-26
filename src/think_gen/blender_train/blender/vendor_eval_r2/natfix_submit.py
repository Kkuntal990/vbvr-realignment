"""Freeze the current scene code for some families and submit full renders, without touching shared staging.

    uv run python scripts/pilot_real/natfix_submit.py --batch natfix-o12-r1 --families O-12 \
        [--samples 00000 00003] [--mode videos] [--parallel 5]

Why not `review_batch.py` directly: `cluster.submit()` calls `stage()`, which repackages the whole
live tree into outputs/pilot-real-20260921 and can delete/recreate the shared `pilot-real-stage`
pod that other sessions use. Here the package is built for the named families only (same members
as `cluster.stage()`: render_any/render_pilot/kits/stage, every review_*.py, the design helpers,
cards.json and the families' recovered inputs), uploaded through a `task=natfix-render` pod, and
`review_batch.py --reuse` submits against it with `stage`/`ensure_pod` disabled. Outputs land in
/outputs/owner-review-20260922/<batch>/<mode>/<design>/<sample>/ as usual.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NS = ["kubectl", "-n", "svcl-self-improve"]


def build(batch_dir: Path, families: list[str]) -> Path:
    tar = batch_dir / "source.tar.gz"
    pilot = ROOT / "scripts/pilot_real"
    with tarfile.open(tar, "w:gz") as t:
        for name in ("render_pilot.py", "render_any.py", "kits.py", "stage.py"):
            t.add(pilot / name, arcname=name)
        for p in sorted(pilot.glob("review_*.py")):
            t.add(p, arcname=p.name)
        for name in ("render_designs.py", "v2_assets.py"):
            t.add(ROOT / "scripts/design_previews" / name, arcname=name)
        t.add(ROOT / "scripts/selected_renders/harness_tracks_a.py", arcname="harness_tracks_a.py")
        t.add(ROOT / "configs/pilot_real/cards.json", arcname="cards.json")
        for fam in families:
            for p in sorted((ROOT / "outputs/selected-renders-20260921/input" / fam).glob("*/input.json")):
                t.add(p, arcname=f"input/{fam}/{p.parent.name}/input.json")
    return tar


def upload(tar: Path, remote_dir: str) -> None:
    pods = subprocess.run(NS + ["get", "pods", "-l", "task=natfix-render", "--field-selector=status.phase=Running",
                                "-o", "jsonpath={.items[0].metadata.name}"], capture_output=True, text=True, check=True).stdout
    assert pods, "no natfix-render pod running (k8s/natural-fix/render-dev.py)"
    subprocess.run(NS + ["exec", "-i", pods, "--", "sh", "-c", f"mkdir -p {remote_dir} && cat > {remote_dir}/bundle.tar.gz"],
                   input=tar.read_bytes(), check=True)
    got = subprocess.run(NS + ["exec", pods, "--", "sha256sum", f"{remote_dir}/bundle.tar.gz"],
                         capture_output=True, text=True, check=True).stdout.split()[0]
    assert got == hashlib.sha256(tar.read_bytes()).hexdigest(), "upload checksum mismatch"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--families", nargs="+", required=True)
    ap.add_argument("--samples", nargs="+")
    ap.add_argument("--mode", default="videos", choices=["videos", "probe"])
    ap.add_argument("--parallel", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    batch_dir = ROOT / "outputs/owner-review-20260922" / args.batch
    batch_dir.mkdir(parents=True, exist_ok=True)
    tar = build(batch_dir, args.families)
    sha = hashlib.sha256(tar.read_bytes()).hexdigest()
    remote = f"/outputs/owner-review-20260922/{args.batch}/source/{sha}"
    if not args.dry_run:
        upload(tar, remote)
    (batch_dir / "bundle.json").write_text(json.dumps(
        dict(sha256=sha, path=f"{remote}/bundle.tar.gz", families=args.families), indent=2))
    print(f"bundle {sha} ({tar.stat().st_size} bytes) -> {remote}", flush=True)
    if args.dry_run:
        return
    sys.path.insert(0, str(ROOT / "scripts/pilot_real"))
    import cluster  # noqa: E402

    cluster.stage = lambda: None
    cluster.ensure_pod = lambda: None
    argv = [str(ROOT / "scripts/pilot_real/review_batch.py"), "--batch", args.batch, "--families", *args.families,
            "--mode", args.mode, "--parallel", str(args.parallel), "--reuse", "--job-name", f"{args.batch}-{args.mode}"[:63]]
    if args.samples:
        argv += ["--samples", *args.samples]
    sys.argv = argv
    runpy.run_path(argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
