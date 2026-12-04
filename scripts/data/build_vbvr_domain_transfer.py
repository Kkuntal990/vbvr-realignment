"""Assemble the VBVR-domain-transfer release: one folder, three visual domains, PR/IF split.

Every VBVR-Bench item (100 families x 5 samples) appears in three domains, each an
item-matched twin of the others:

- ``abstract/``  -- the original VBVR-Bench clip (upstream ``Video-Reason/VBVR-Bench-Data``)
- ``blender/``   -- the Blender re-staging (``xvreason/vbvr-natural-thinkgen``, prompts-r1)
- ``photoreal/`` -- the accepted Omni photoreal video (prompts-r15, not published before)

Layout is ``<domain>/<class>/<task>/<sample>/`` with ``class`` in
{Pure_Reasoning, Instruction_Following}, taken from ``May-apple/VBVR-Test-Bench`` (the same
authors' ``TASK_INVENTORY.json`` agrees on all 50 In-Domain families and has no Out-of-Domain
ones). Files are hard-linked from the working copies, so staging costs no disk.

    uv run python scripts/data/build_vbvr_domain_transfer.py --out outputs/vbvr-domain-transfer
    uv run python scripts/data/build_vbvr_domain_transfer.py --out outputs/vbvr-domain-transfer \\
        --push xvreason/VBVR-domain-transfer --token-file ~/.cache/huggingface/xvreason_token
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import cv2
from huggingface_hub import HfApi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
ABSTRACT_DIR = ROOT / "outputs/bench500/vbvr-bench"
BLENDER_DIR = ROOT / "outputs/natural-reasoning-20261007/repo"
PHOTOREAL_PROMPTS = ROOT / "outputs/omni-photoreal/prompts-r15"
OUTPUTS = ROOT / "outputs"
CLASS_REPO = "May-apple/VBVR-Test-Bench"
UPSTREAM_REPO = "Video-Reason/VBVR-Bench-Data"
CLASSES = ("Pure_Reasoning", "Instruction_Following")
DOMAINS = ("abstract", "blender", "photoreal")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="staging dir (replaced)")
    p.add_argument(
        "--hf-token-file", type=Path, default=Path.home() / ".cache/huggingface/kkuntal990_token"
    )
    p.add_argument("--push", default="", help="dataset repo id to create (private) and upload to")
    p.add_argument(
        "--token-file", type=Path, default=Path.home() / ".cache/huggingface/xvreason_token"
    )
    return p.parse_args()


def sha256_of(path: Path) -> str:
    """SHA-256 of a file, streamed."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def place(src: Path, dst: Path) -> None:
    """Hard-link ``src`` to ``dst`` (copy across filesystems)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 text, creating parents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def video_props(path: Path) -> dict:
    """Width, height, fps and frame count of a video."""
    cap = cv2.VideoCapture(str(path))
    props = {
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "fps": round(cap.get(cv2.CAP_PROP_FPS), 3),
        "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
    }
    cap.release()
    return props


def write_first_frame(video: Path, dst: Path) -> None:
    """Decode frame 0 of ``video`` to a lossless PNG."""
    cap = cv2.VideoCapture(str(video))
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"cannot decode frame 0 of {video}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), frame)


def load_classes(api: HfApi) -> dict[str, dict]:
    """Map task dir name -> {class, reorg_bucket} from the class-organised bench listing."""
    out = {}
    for f in api.list_repo_files(CLASS_REPO, repo_type="dataset"):
        parts = f.split("/")
        if len(parts) < 4:
            continue
        cls = parts[1]
        if cls == "Pure_Reasoning":
            out[parts[3]] = {"class": cls, "reorg_bucket": parts[2]}
        else:
            out[parts[2]] = {"class": cls, "reorg_bucket": ""}
    return out


def upstream_sha(api: HfApi) -> dict[str, str]:
    """LFS SHA-256 of every upstream bench file, keyed by repo path."""
    out = {}
    for item in api.list_repo_tree(UPSTREAM_REPO, repo_type="dataset", recursive=True, expand=True):
        lfs = getattr(item, "lfs", None)
        if lfs is not None:
            out[item.path] = lfs.sha256
    return out


def main() -> None:
    """Build the staging folder, verify it, optionally push it."""
    args = parse_args()
    api = HfApi(token=args.hf_token_file.read_text().strip())
    classes = load_classes(api)
    up_sha = upstream_sha(api)
    if len(classes) != 100:
        raise SystemExit(f"expected 100 classified tasks, got {len(classes)}")

    out = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    blender_idx = {
        r["bench_id"]: r for r in csv.DictReader((BLENDER_DIR / "bench_index.csv").open())
    }
    blender_meta = {}
    for path in (BLENDER_DIR / "meta").glob("*.jsonl"):
        for line in path.open():
            row = json.loads(line)
            blender_meta[row["video"]] = row
    photo = {}
    for line in (PHOTOREAL_PROMPTS / "prompts.jsonl").open():
        row = json.loads(line)
        photo[row["key"]] = row
    notes = {n["family"]: n["text"] for n in json.load((PHOTOREAL_PROMPTS / "notes.json").open())}

    index, families = [], {}
    prompts = defaultdict(list)
    problems = []
    for split_dir in sorted(ABSTRACT_DIR.iterdir()):
        for task_dir in sorted(p for p in split_dir.iterdir() if p.is_dir()):
            task = task_dir.name
            family = task.split("_")[0]
            cls = classes[task]["class"]
            families[family] = {
                "family": family,
                "task": task,
                "split": split_dir.name,
                "class": cls,
                "reorg_bucket": classes[task]["reorg_bucket"],
                "photoreal_open_issue": notes.get(family, ""),
            }
            for sample_dir in sorted(p for p in task_dir.iterdir() if p.is_dir()):
                sample = sample_dir.name
                bench_id = f"{split_dir.name}/{task}/{sample}"
                key = f"{family}/{sample}"
                rel = f"{cls}/{task}/{sample}"
                row = {
                    "bench_id": bench_id,
                    "split": split_dir.name,
                    "class": cls,
                    "family": family,
                    "task": task,
                    "sample": sample,
                }

                # abstract
                a = out / "abstract" / rel
                for name in ("ground_truth.mp4", "first_frame.png", "final_frame.png"):
                    place(sample_dir / name, a / name)
                    want = up_sha.get(f"{bench_id}/{name}")
                    if want and want != sha256_of(sample_dir / name):
                        problems.append(f"abstract {bench_id}/{name} differs from upstream")
                    elif not want:
                        problems.append(f"abstract {bench_id}/{name} not found upstream")
                b_row = blender_idx[bench_id]
                a_orig = (sample_dir / "prompt.txt").read_text(encoding="utf-8").strip()
                if a_orig != b_row["source_prompt"].strip():
                    problems.append(f"abstract {bench_id} prompt.txt != blender source_prompt")
                write_text(a / "prompt.txt", b_row["source_prompt_revised"] + "\n")
                write_text(a / "prompt_original.txt", a_orig + "\n")
                prompts["abstract"].append(
                    {
                        **row,
                        "prompt": b_row["source_prompt_revised"],
                        "prompt_revision": "prompts-r1",
                        "prompt_original": a_orig,
                        "prompt_original_source": "VBVR-Bench",
                    }
                )

                # blender
                b = out / "blender" / rel
                place(BLENDER_DIR / b_row["video"], b / "video.mp4")
                place(BLENDER_DIR / b_row["first_frame"], b / "first_frame.png")
                place(BLENDER_DIR / "inputs" / family / sample / "input.json", b / "input.json")
                b_sha = sha256_of(BLENDER_DIR / b_row["video"])
                if b_sha != b_row["video_sha256"]:
                    problems.append(f"blender {key} sha mismatch")
                meta = dict(blender_meta.get(b_row["video"], {}))
                for k in (
                    "prompt",
                    "source_prompt",
                    "prompt_original",
                    "source_prompt_revised",
                    "video",
                ):
                    meta.pop(k, None)
                meta.update(
                    bench_id=bench_id,
                    class_=cls,
                    video_sha256=b_sha,
                    source_repo="xvreason/vbvr-natural-thinkgen@prompts-r1",
                    source_path=b_row["video"],
                )
                meta["class"] = meta.pop("class_")
                write_text(b / "meta.json", json.dumps(meta, indent=1) + "\n")
                write_text(b / "prompt.txt", b_row["prompt"] + "\n")
                write_text(b / "prompt_original.txt", b_row["prompt_original"] + "\n")
                prompts["blender"].append(
                    {
                        **row,
                        "prompt": b_row["prompt"],
                        "prompt_revision": "prompts-r1",
                        "prompt_original": b_row["prompt_original"],
                        "prompt_original_source": "XVReason-VisualShift",
                    }
                )

                # photoreal
                p_row = photo[key]
                p = out / "photoreal" / rel
                src = OUTPUTS / p_row["video"]
                place(src, p / "video.mp4")
                write_first_frame(src, p / "first_frame.png")
                p_sha = sha256_of(src)
                vparts = Path(p_row["video"]).parts
                note = notes.get(family, "")
                named = re.findall(r"\b\d{5}\b", note)
                if named and sample not in named:
                    note = ""
                p_meta = {
                    "bench_id": bench_id,
                    "class": cls,
                    "family": family,
                    "sample": sample,
                    "collector_source": p_row["source"],
                    "run": vparts[2] if len(vparts) > 2 else "",
                    "attempt": Path(p_row["video"]).stem,
                    "video_sha256": p_sha,
                    **video_props(src),
                    "prompt_revision": "prompts-r15",
                    "prompt_origin": p_row["origin"],
                    "open_issue": note,
                }
                write_text(p / "meta.json", json.dumps(p_meta, indent=1) + "\n")
                write_text(p / "prompt.txt", p_row["prompt"] + "\n")
                prompts["photoreal"].append(
                    {
                        **row,
                        "prompt": p_row["prompt"],
                        "prompt_revision": "prompts-r15",
                        "prompt_changed_vs_blender_r1": p_row["changed"],
                        "prompt_blender_r1": p_row["natural_r1"],
                        "open_issue": note,
                    }
                )

                row.update(
                    {
                        "abstract_video": f"abstract/{rel}/ground_truth.mp4",
                        "abstract_first_frame": f"abstract/{rel}/first_frame.png",
                        "abstract_final_frame": f"abstract/{rel}/final_frame.png",
                        "abstract_prompt": b_row["source_prompt_revised"],
                        "abstract_prompt_original": a_orig,
                        "blender_video": f"blender/{rel}/video.mp4",
                        "blender_first_frame": f"blender/{rel}/first_frame.png",
                        "blender_prompt": b_row["prompt"],
                        "blender_prompt_original": b_row["prompt_original"],
                        "blender_video_sha256": b_sha,
                        "photoreal_video": f"photoreal/{rel}/video.mp4",
                        "photoreal_first_frame": f"photoreal/{rel}/first_frame.png",
                        "photoreal_prompt": p_row["prompt"],
                        "photoreal_video_sha256": p_sha,
                        "photoreal_open_issue": note,
                    }
                )
                index.append(row)

    if len(index) != 500 or problems:
        for line in problems:
            logger.error(line)
        raise SystemExit(f"{len(index)} items, {len(problems)} problems -- refusing to continue")

    with (out / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(index[0]))
        w.writeheader()
        w.writerows(index)
    fam_rows = sorted(families.values(), key=lambda r: (r["split"], r["class"], r["family"]))
    with (out / "families.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fam_rows[0]))
        w.writeheader()
        w.writerows(fam_rows)
    (out / "prompts").mkdir(exist_ok=True)
    for domain in DOMAINS:
        with (out / "prompts" / f"{domain}.jsonl").open("w", encoding="utf-8") as f:
            for r in prompts[domain]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for name in ("RULES.md", "REPORT.md", "policies.jsonl", "blind_ab_summary.json"):
        place(BLENDER_DIR / "revision" / name, out / "prompts/revision-r1" / name)
    place(PHOTOREAL_PROMPTS / "notes.json", out / "prompts/revision-r15/open_issues.json")

    counts = Counter((r["split"], r["class"]) for r in index)
    stats = {
        "items": len(index),
        "families": len(families),
        "by_split_class": {f"{s}/{c}": n for (s, c), n in sorted(counts.items())},
        "families_by_class": dict(Counter(r["class"] for r in families.values())),
        "photoreal_collector_source": dict(Counter(photo[k]["source"] for k in photo)),
        "photoreal_prompts_changed_vs_r1": sum(photo[k]["changed"] for k in photo),
    }
    write_text(out / "release.json", json.dumps(stats, indent=1) + "\n")
    logger.info("staged %s", json.dumps(stats))

    readme = ROOT / "scripts/data/vbvr_domain_transfer_README.md"
    place(readme, out / "README.md")
    sums = [f"{sha256_of(f)}  {f.relative_to(out)}" for f in sorted(out.rglob("*")) if f.is_file()]
    write_text(out / "SHA256SUMS", "\n".join(sums) + "\n")
    logger.info("%d files", len(sums) + 1)

    if args.push:
        tok = args.token_file.expanduser().read_text().strip()
        push_api = HfApi(token=tok)
        push_api.create_repo(args.push, repo_type="dataset", private=True, exist_ok=False)
        info = push_api.upload_folder(
            repo_id=args.push,
            folder_path=str(out),
            repo_type="dataset",
            commit_message=(
                "VBVR-domain-transfer r1: 500 bench items x abstract / blender / photoreal, "
                "PR/IF split"
            ),
        )
        push_api.create_tag(args.push, tag="r1", repo_type="dataset", revision=info.oid)
        logger.info("pushed to %s at %s (tag r1)", args.push, info.oid)


if __name__ == "__main__":
    main()
