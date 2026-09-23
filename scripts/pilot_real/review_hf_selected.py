"""Prepare the selected five samples for families outside the feedback revision list."""

from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.utils import disable_progress_bars
from review_hf_upload import ROOT, STATE, REPO, COLUMNS
from review_release import validate


def main():
    disable_progress_bars()
    token = Path("~/.cache/huggingface/xvreason_token").expanduser().read_text().strip()
    api = HfApi(token=token)
    info = api.dataset_info(REPO, files_metadata=True)
    assert info.private
    remote = {f.rfilename: f for f in info.siblings}
    csv_path = hf_hub_download(REPO, "metadata.csv", repo_type="dataset", revision=info.sha, token=token)
    existing = {}
    for row in csv.DictReader(open(csv_path)):
        key = (row["family"], row["sample"])
        assert key not in existing, ("Duplicate current sample", key)
        existing[key] = row
    catalog = json.loads((ROOT / "apps/family-review/data/renders.json").read_text())
    revisions = json.loads((ROOT / "apps/family-review/data/revisions.json").read_text())
    revised_families = {d["family"] for d in revisions["designs"]}
    designs = [d for d in catalog["designs"] if d["selection"] == "first_choice"
               and d["family"] not in revised_families]
    assert len(designs) == 24

    def unit(args):
        design, sample = args
        family, sid = design["family"], sample["id"]
        folder = ROOT / "outputs/pilot-real-20260921/videos" / design["id"] / sid
        report = json.loads((folder / "render.json").read_text())
        source = json.loads((ROOT / "outputs/selected-renders-20260921/input" / family / sid / "input.json").read_text())
        assert report["source_sha256"] == source["source_sha256"]
        prior = existing.get((family, sid))
        if prior:
            item = remote[prior["video"]]
            assert item.lfs and item.lfs.sha256 == prior["video_sha256"] == report["video_sha256"]
            assert prior["source_sha256"] == source["source_sha256"]
            row = {key: prior.get(key, "") for key in COLUMNS}
            checks = ["remote video SHA-256 matches existing metadata and local render report",
                      "source hash", "preserved existing upload"]
            size = item.size
        else:
            checked = validate((family, sid, folder))
            prompt = sample.get("naturalPrompt") or source.get("natural_prompt") or source["source_prompt"]
            row = dict(video=f"videos/{family}/{sid}/selected/video.mp4", prompt=prompt,
                source_prompt=source["source_prompt"], family=family, sample=sid, variant="selected",
                domain_key=report.get("environment", ""), domain_index="", width=report["width"],
                height=report["height"], fps=report["fps"], frames=report["frames"], seed=report.get("seed", ""),
                video_sha256=checked["video_sha256"], source_sha256=source["source_sha256"],
                review_status="awaiting_owner_review")
            checks = checked["checks"]
            size = (folder / "video.mp4").stat().st_size
        row["cohort"] = "selected_other_family"
        provenance = {key: report[key] for key in ("bundle_sha256", "renderer", "engine", "samples",
            "camera", "frame_cache", "fidelity_note") if key in report}
        return dict(row=row, local_video=str(folder / "video.mp4"), size=size, checks=checks,
                    provenance=provenance, preserve_existing=bool(prior))

    with ThreadPoolExecutor(max_workers=5) as pool:
        units = list(pool.map(unit, [(d, s) for d in designs for s in d["samples"]]))
    assert len(units) == 120
    preserved = sum(u["preserve_existing"] for u in units)
    result = dict(repo=REPO, inspected_revision=info.sha, units=units,
                  preserved_existing=preserved, upload_remaining=120 - preserved)
    (STATE / "selected-other-plan.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Prepared 120 selected clips: preserve {preserved} existing; upload {120-preserved} missing")


if __name__ == "__main__":
    main()
