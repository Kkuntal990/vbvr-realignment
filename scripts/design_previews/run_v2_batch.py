"""Render or probe a frozen version of the sixteen second-round design assets."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import shutil
import subprocess
import time
from pathlib import Path

IDS = [f"{p}{i}" for p in "DCPR" for i in range(1, 5)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--ids", nargs="+", default=IDS)
    ap.add_argument("--mode", choices=["probe", "full", "physics"], default="full")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--size", type=int, default=1280)
    ap.add_argument("--samples", type=int, default=40)
    ap.add_argument("--freeze", action="store_true")
    args = ap.parse_args()
    root = args.root.resolve()
    source = Path(__file__).resolve().parent
    root.mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    if args.freeze:
        frozen = root / "source"
        frozen.mkdir(exist_ok=True)
        for file in ["render_designs.py", "render_v2.py", "v2_assets.py", "pack_clip.py"]:
            shutil.copy2(source / file, frozen / file)
        source = frozen
    elif args.mode == "full" and (root / "source/render_v2.py").exists():
        source = root / "source"
    motion = Path("outputs/design-previews-20260916/motion.json").resolve()
    if not (root / "motion.json").exists():
        shutil.copy2(motion, root / "motion.json")
    assets = Path("outputs/bench500-blender/assets-local/theme-real-v3").resolve()
    python = Path(".venv/bin/python").resolve()

    def run(design):
        out = root / ("local" if args.mode == "full" else "probes") / design
        video = root / "videos" / design
        if args.mode == "full" and (video / "complete.json").exists():
            return {"id": design, "status": "already_complete"}
        command = [
            "/Applications/Blender.app/Contents/MacOS/Blender",
            "-b",
            "-t",
            "4",
            "--python-exit-code",
            "1",
            "--python",
            str(source / "render_v2.py"),
            "--",
            "--id",
            design,
            "--motion",
            str(motion),
            "--out",
            str(out),
            "--assets",
            str(assets),
            "--size",
            str(args.size),
            "--samples",
            str(args.samples),
        ]
        if args.mode == "probe":
            command.append("--probe")
        if args.mode == "physics":
            command.append("--physics-only")
        log = root / "logs" / f"{args.mode}-{design}.log"
        started = time.time()
        print(f"START {design} {args.mode}", flush=True)
        with log.open("w") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            print(f"FAILED {design}: {log}", flush=True)
            return {"id": design, "status": "failed", "log": str(log)}
        if args.mode == "full":
            subprocess.run(
                [str(python), str(source / "pack_clip.py"), str(out), str(video)], check=True
            )
            shutil.copy2(out / "detail.png", video / "detail.png")
        print(f"DONE {design} {time.time() - started:.1f}s", flush=True)
        return {"id": design, "status": "complete", "elapsed_s": time.time() - started}

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, design) for design in args.ids]
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
            (root / f"batch-{args.mode}.json").write_text(json.dumps(results, indent=2))
    if any(item["status"] == "failed" for item in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
