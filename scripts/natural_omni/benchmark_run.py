"""Resume ready sample stages with bounded concurrency and explicit review selections."""

from __future__ import annotations

import argparse
import fcntl
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .benchmark_batch import DEFAULT_ROOT
from .benchmark_pipeline import latest, read
from .bounded import run as bounded_run
from .client import sha256, write_json


def image_selection(root: Path, family: str, number: str) -> dict | None:
    """Select the best reviewed image; preserve a rejection as a diagnostic limitation."""
    candidates = []
    for path in sorted((root / "image-reviews" / family / number).glob("attempt-*/raw.txt")):
        directory = path.parent
        if (directory / "validation-error.json").exists() or (
            directory / "postprocess-failure.json"
        ).exists():
            continue
        response = read(directory / "response.json")
        if response.get("status") != "completed":
            continue
        if sha256(path) != response["output_sha256"]:
            raise ValueError("Changed image review")
        evidence = read(directory / "evidence.json")
        reference = root / evidence["image_attempt"] / "reference.png"
        if sha256(reference) != evidence["reference_sha256"]:
            raise ValueError("Review does not match image")
        from .reference_assessment import assessment

        review = assessment(root, directory)
        candidates.append(
            {
                **evidence,
                "review": str(path.relative_to(root)),
                "derived_assessment": str(
                    (directory / "assessment-with-geometry.json").relative_to(root)
                ) if (directory / "assessment-with-geometry.json").exists() else None,
                "advisory_review": review,
                "decision": "candidate_for_diagnostic_video",
                "quality_certified": False,
            }
        )
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda c: (
            c["advisory_review"]["usable"],
            c["advisory_review"]["fidelity"],
            c["advisory_review"]["realism"],
            c["image_attempt"],
        ),
    )


def next_job(root: Path, item: dict) -> tuple[str, int] | None:
    family, number = item["family"], item["sample"]
    if not latest(root, "plans", family, number):
        return None
    selection_file = root / "selections" / family / f"{number}.json"
    if not selection_file.exists():
        image = latest(root, "images", family, number)
        if image is None:
            return "images", 1
        image_attempt = int(image.name.split("-")[-1])
        # A failed review can be retried without regenerating its image. Match
        # evidence, not attempt numbers, and keep ambiguous failures blocked.
        review_root = root / "image-reviews" / family / number
        attempts = sorted(review_root.glob("attempt-*"), reverse=True)
        matching = []
        for directory in attempts:
            evidence_file = directory / "evidence.json"
            if not evidence_file.exists():
                continue
            evidence = read(evidence_file)
            if evidence.get("image_attempt") == str(image.relative_to(root)):
                if evidence["reference_sha256"] != sha256(image / "reference.png"):
                    raise ValueError("Review does not match current reference hash")
                matching.append(directory)
        review = next(
            (
                directory for directory in matching
                if (directory / "response.json").exists()
                and read(directory / "response.json").get("status") == "completed"
                and (directory / "raw.txt").exists()
            ),
            None,
        )
        if review is None:
            review_attempt = (
                int(matching[0].name.split("-")[-1]) if matching
                else max([int(p.name.split("-")[-1]) for p in attempts], default=0) + 1
            )
            return "image-reviews", review_attempt
        if sha256(review / "raw.txt") != read(review / "response.json")["output_sha256"]:
            raise ValueError("Changed image review")
        result = read(review / "raw.txt")
        if not result["usable"] and image_attempt < 2:
            correction = root / "images" / family / number / "attempt-02/correction.txt"
            correction.parent.mkdir(parents=True, exist_ok=True)
            correction.write_text(result["correction"])
            return "images", 2
        selected = image_selection(root, family, number)
        if selected is None:
            return None
        write_json(selection_file, selected)
    if not latest(root, "videos", family, number):
        if not item["video_edit_eligible"]:
            return None
        return "videos", 1
    if not latest(root, "video-reviews", family, number):
        video = latest(root, "videos", family, number)
        return "video-reviews", int(video.name.split("-")[-1])
    return None


def execute(root: Path, family: str, number: str, stage: str, attempt: int):
    directory = root / stage / family / number / f"attempt-{attempt:02d}"
    response = directory / "response.json"
    command = [
        sys.executable,
        "-m",
        "scripts.natural_omni.benchmark_pipeline",
        "worker",
        "--root",
        str(root),
        "--stage",
        stage,
        "--family",
        family,
        "--sample",
        number,
        "--attempt",
        str(attempt),
    ]
    directory.mkdir(parents=True, exist_ok=True)
    code = bounded_run(command, 420 if stage == "videos" else 300, response)
    return {
        "family": family,
        "sample": number,
        "stage": stage,
        "attempt": attempt,
        "exit_code": code,
        "response": str(response.relative_to(root)),
    }


def run(root: Path, workers: int, idle_seconds: int):
    from .benchmark_report import report

    manifest = read(root / "manifest.json")
    lock_path = root / "controller.lock"
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            active = {}
            last_activity = time.monotonic()
            last_report = 0
            seen_failures = set()
            while True:
                for future in list(active):
                    if future.done():
                        job = active.pop(future)
                        try:
                            result = future.result()
                        except Exception as exc:
                            result = {"job": job, "error": str(exc)}
                        with (root / "controller-events.jsonl").open("a") as output:
                            output.write(json.dumps(result) + "\n")
                        if result.get("exit_code") != 0:
                            seen_failures.add(job)
                        print(json.dumps(result), flush=True)
                        last_activity = time.monotonic()
                occupied = {(f, n) for f, n, _, _ in active.values()}
                stage_counts = Counter(s for _, _, s, _ in active.values())
                ready = []
                for item in manifest["samples"]:
                    family, number = item["family"], item["sample"]
                    if (family, number) in occupied:
                        continue
                    next_stage = next_job(root, item)
                    if next_stage is None:
                        continue
                    stage, attempt = next_stage
                    job = (family, number, stage, attempt)
                    if job in seen_failures:
                        continue
                    response = (
                        root / stage / family / number / f"attempt-{attempt:02d}/response.json"
                    )
                    if response.exists():
                        # Even ambiguous failures remain visible; never blindly repeat a POST.
                        continue
                    ready.append(job)
                priority = {"videos": 0, "video-reviews": 1, "image-reviews": 2, "images": 3}
                for job in sorted(ready, key=lambda j: priority[j[2]]):
                    if len(active) >= workers:
                        break
                    limit = 3 if job[2] in {"images", "videos"} else 2
                    if stage_counts[job[2]] >= limit:
                        continue
                    active[pool.submit(execute, root, *job)] = job
                    stage_counts[job[2]] += 1
                    last_activity = time.monotonic()
                if time.monotonic() - last_report >= 30:
                    report(root)
                    last_report = time.monotonic()
                if not active and time.monotonic() - last_activity >= idle_seconds:
                    report(root)
                    print(
                        "No ready jobs; preserved pending plans, unsupported lengths and failures.",
                        flush=True,
                    )
                    return
                time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--workers", type=int, choices=list(range(1, 9)), default=8)
    parser.add_argument("--idle-seconds", type=int, default=600)
    args = parser.parse_args()
    run(args.root, args.workers, args.idle_seconds)


if __name__ == "__main__":
    main()
