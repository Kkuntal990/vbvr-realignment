"""Package the 25 reviewed natural variants and exact run provenance, without API calls."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

from .client import sha256, write_json
from .history import content_parts
from .new_families import DEFAULT_ROOT, load
from .new_family_report import report


def package(root: Path):
    report(root)
    manifest = load(root)
    results = json.loads((root / "results.json").read_text())
    assert results["video_count"] == 25 and results["reference_count"] == 25
    selected = []
    for row in results["items"]:
        family, variant = row["family"], row["variant"]
        check = row["verification"]
        assert row["review"]["decision"] != "pending"
        item = next(i for i in manifest["families"] if i["family"] == family)
        directory = root / "videos" / family / variant / f"attempt-{check['attempt']:02d}"
        assert (
            "inspected"
            in json.loads((directory / "qa/final-frame-verification.json").read_text())[
                "manual_review"
            ]
        )
        request = json.loads((directory / "request.json").read_text())
        parts = list(content_parts(request["input"]))
        videos = [p for p in parts if p["type"] == "video"]
        images = [p for p in parts if p["type"] == "image"]
        assert len(videos) == len(images) == 1
        assert videos[0]["sha256"] == item["padded_sha256"]
        assert images[0]["sha256"] == row["reference_review"]["sha256"]
        assert request["generation_config"]["video_config"]["task"] == "edit"
        assert request["generation_config"]["seed"] == 202
        assert sha256(root / check["delivery"]) == check["sha256"]
        prompt = "\n".join(p["text"] for p in parts if p["type"] == "text")
        assert "<VIDEO_0>" in prompt and "<IMAGE_REF_0>" in prompt
        selected.append(
            {
                "family": family,
                "variant": variant,
                "archive_video": f"natural/{family}/{variant}.mp4",
                "verification": check,
                "review": row["review"],
                "request": request,
                "prompt": prompt,
                "reference": row["reference_review"],
            }
        )
    assert Counter(s["family"] for s in selected) == {i["family"]: 5 for i in manifest["families"]}
    selection = {
        "policy": "Latest decoded completion per setting; selection does not mean correctness.",
        "natural_video_count": 25,
        "source_video_count": 5,
        "items": selected,
    }
    write_json(root / "delivery/selection.json", selection)
    archive = root / "delivery/natural-25-variants.zip"
    temporary = archive.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "README.md",
            "# 25 Google natural variants\n\n"
            "Five settings per family: G-21 occlusion, O-24 domino interruption, "
            "O-45 sequence completion, O-55 rigid-sculpture camera orbit, O-62 gravity.\n\n"
            "natural/ contains 25 uncut provider MP4s, their natural first-frame references, "
            "exact video prompts and reviews. abstract/ contains all five complete motion "
            "sources. prompts/ and attempts/ preserve image/video prompts, inputs and "
            "responses, including failed attempts. Input media are represented by hashes "
            "in saved request JSON, never inline secrets or base64.\n\n"
            "Every selected video uses VIDEO_0 + IMAGE_REF_0, Google Omni edit mode, seed202. "
            "Natural stills were generated with Google Pro/Flash image models as recorded. "
            "No local model inference, trimming, stitching or output retiming was used.\n\n"
            "These are diagnostic outputs, not validated benchmark ground truth. "
            + manifest.get("review_summary", "Read each review before using the video.")
            + "\nDuration differences, if any, are recorded per video in selection.json.\n"
            + "\nRepresentation changes:\n"
            + json.dumps(manifest.get("representation_changes", {}), indent=2)
            + "\n",
        )
        z.writestr("selection.json", json.dumps(selection, indent=2))
        z.write(root / "manifest.json", "manifest.json")
        for item in manifest["families"]:
            family = item["family"]
            z.write(root / "inputs" / family / "source.mp4", f"abstract/{family}.mp4")
        for s in selected:
            prefix = f"natural/{s['family']}/{s['variant']}"
            z.write(root / s["verification"]["delivery"], s["archive_video"])
            z.write(root / s["reference"]["path"], prefix + "-first.png")
            z.writestr(prefix + "-prompt.txt", s["prompt"])
            z.writestr(prefix + "-review.json", json.dumps(s["review"], indent=2))
        for path in sorted((root / "prompts").rglob("*")):
            if path.is_file():
                z.write(path, str(path.relative_to(root)))
        for stage in ["images", "videos"]:
            for path in sorted((root / stage).rglob("*.json")):
                z.write(path, "attempts/" + str(path.relative_to(root)))
    with zipfile.ZipFile(temporary) as z:
        assert z.testzip() is None
        for s in selected:
            assert (
                hashlib.sha256(z.read(s["archive_video"])).hexdigest()
                == s["verification"]["sha256"]
            )
    temporary.replace(archive)
    record = {"archive": str(archive), "sha256": sha256(archive), "bytes": archive.stat().st_size}
    write_json(root / "delivery/bundle.json", record)
    print(json.dumps(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    package(parser.parse_args().root)
