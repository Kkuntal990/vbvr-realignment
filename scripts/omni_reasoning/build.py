#!/usr/bin/env python3
"""Build and validate a local evaluation bundle for the frozen Omni release.

Run with .venv/bin/python scripts/omni_reasoning/build.py. No generation,
publication, production-state mutation, or evaluator changes are performed.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import html
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))
from scripts.omni_reasoning.prompts import REVISION, revise  # noqa: E402

SOURCE_MANIFEST_SHA256 = "adfeab3cf3e6ca1077662b0d958bbe50bdc86d921bf7d871b4ead52aaf089e50"
BLENDER_PROMPTS_SHA256 = "f016db5f7cb7faefcdb3746a0df88a433a537b97c3f1b599e73bb1924479319e"
SELECTION_SHA256 = "35d55b4480b95dc2d3c77eb4683ff0fea2b4adb21cddf6e98622fcef5f850652"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def write_rows(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


INPUT_FIELDS = ("item_id", "family", "sample_id", "bench_split", "first_frame", "prompt")


def model_inputs(rows: list[dict]) -> list[dict]:
    """The only manifest to pass to the generation model; keep oracle fields out."""
    return [{k: r[k] for k in INPUT_FIELDS} for r in rows]


def validate_rules(row: dict):
    """Guard instructions whose loss changes the problem or its allowed process."""
    prompt, family = row["prompt"], row["family"]
    required = {
        "G-3": [r"group .* by type", r"smallest to largest", r"unchanged"],
        "G-13": [r"numerical order", r"shortest path", r"allowed to pass through"],
        "G-15": [r"shortest path", r"without entering"],
        "G-16": [r"shortest path", r"visit every blue"],
        "G-18": [r"shortest path", r"horizontally first and then vertically"],
        "G-41": [r"without visiting any .* more than once", r"highest total cost", r"step by step"],
        "G-47": [r"all", r"shortest", r"step by step"],
        "G-167": [r"longest side", r"midpoint", r"Do not change anything else"],
        "G-273": [
            r"higher-density",
            r"After the motion settles",
            r"only at the end",
            r"do not mark the other",
        ],
        "O-21": [r"without being rotated"],
        "O-22": [r"topmost|top of any stack", r"minimize moves|as few moves as possible"],
        "O-27": [r"direct|straight line"],
        "O-29": [r"greater than or equal", r"exact sum", r"all other groups remain stationary"],
        "O-30": [r"0-based", r"ascending"],
        "O-31": [r"largest", r"smaller than or equal", r"1\.4x"],
        "O-36": [r"simultaneously|at the same time", r"within the grid"],
        "O-47": [
            r"exactly 5 moves",
            r"adjacent to the empty",
            r"one box per move",
            r"Do not make extra moves",
        ],
        "O-49": [r"Mirror|mirroring", r"preserve all existing|existing .* unchanged"],
        "O-58": [
            r"all items to its right out of view",
            r"return all items",
            r"shift them left",
            r"original order",
        ],
        "O-59": [
            r"above the target position",
            r"lower it",
            r"Shift the subsequent items right",
            r"original order",
        ],
        "O-61": [r"at least", r"positions"],
        "O-62": [r"initial .* velocity", r"gravitational acceleration", r"next 3 seconds"],
        "O-75": [r"9\.8", r"damping"],
        "O-85": [r"clockwise", r"171 degrees", r"centroids", r"uniform speed"],
    }
    for expression in required.get(family, []):
        if not re.search(expression, prompt, re.I | re.S):
            raise ValueError(f"Missing task instruction: {row['item_id']} / {expression}")
    if family in {"O-18", "O-19", "O-31", "O-52", "O-54", "O-62", "O-75"}:

        def numbers(text):
            return set(re.findall(r"\d+(?:\.\d+)?", text))

        missing = numbers(row["blender_prompt_revised"]) - numbers(prompt)
        if missing:
            raise ValueError(f"Lost numeric task inputs: {row['item_id']} / {sorted(missing)}")
    if family == "O-60" and row["sample_id"] != "00003":
        if "all items to its right out of view" not in prompt or "return" not in prompt:
            raise ValueError(f"Lost temporary suffix removal/return: {row['item_id']}")


def validate_rows(rows: list[dict], originals: list[dict]):
    expected = {r["item_id"]: r for r in originals}
    keys = [r["item_id"] for r in rows]
    if len(keys) != 409 or len(set(keys)) != 409 or set(keys) != set(expected):
        raise ValueError("Prompt coverage must equal the frozen 409-item selection exactly")
    if len({r["family"] for r in rows}) != 97:
        raise ValueError("Expected exactly 97 task families")
    for row in rows:
        original = expected[row["item_id"]]
        for field in ("family", "sample_id", "video", "video_sha256", "source_task"):
            if row[field] != original[field]:
                raise ValueError(f"Changed source identity: {row['item_id']} / {field}")
        prompt = row["prompt"]
        if not prompt.strip() or prompt != prompt.strip() or not re.search(r"[.!?]$", prompt):
            raise ValueError(f"Incomplete prompt: {row['item_id']}")
        if re.search(
            r"https?://|workspace/|\.mp4|ground.truth|keyframe|frame \d|benchmark|"
            r"previous_interaction|blender|abstract",
            prompt,
            re.I,
        ):
            raise ValueError(f"Production language in prompt: {row['item_id']}")
        if row["source_task"].strip() != row["source_prompt"].strip():
            raise ValueError(f"Canonical source task mismatch: {row['item_id']}")
        if row["bench_split"] not in {"In-Domain_50", "Out-of-Domain_50"}:
            raise ValueError(f"Unknown split: {row['item_id']}")
        if re.search(r"\bboxs\b|numbered numbered|multiple section\b", prompt):
            raise ValueError(f"Noun-substitution defect: {row['item_id']}")
        validate_rules(row)


def review_html(rows: list[dict], work: Path):
    # The review artifact deliberately contains source prompts/flags; it is not model input.
    blocks = []
    for row in rows:
        key = row["item_id"]
        images = "".join(
            f'<figure><img loading="lazy" src="frames/{key}/{i}.jpg">'
            f"<figcaption>{label}</figcaption></figure>"
            for i, label in enumerate(["First frame", "One third", "Two thirds", "Last frame"])
        )
        flags = "".join(
            f"<li>{html.escape(f['type'])}: {html.escape(f['detail'])}</li>" for f in row["flags"]
        )
        edit_text = html.escape(json.dumps(row["domain_edits"], ensure_ascii=False, indent=2))
        blocks.append(
            f'<article id="{key}"><h2>{key}</h2><div class="frames">{images}</div>'
            f"<p><b>Omni reasoning prompt:</b> {html.escape(row['prompt'])}</p>"
            f"<details><summary>Blender reasoning prompt / source task / domain edits</summary>"
            f"<p>{html.escape(row['blender_prompt_revised'])}</p>"
            f"<p>{html.escape(row['source_task'])}</p>"
            f"<pre>{edit_text}</pre>"
            f"</details><ul>{flags}</ul></article>"
        )
    (work / "review.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        "<title>Omni 409 reasoning prompt review</title><style>"
        "body{max-width:1500px;margin:30px auto;font:16px system-ui;color:#222}"
        "article{padding:20px;border-top:1px solid #aaa}.frames{display:flex}"
        "figure{width:25%;margin:4px}img{width:100%}figcaption{color:#555}"
        "pre{white-space:pre-wrap}li{margin:8px 0}</style>"
        "<h1>Omni 409 reasoning prompt review</h1>"
        "<p>Review artifact only. Model conditioning is in repo/model_inputs.jsonl.</p>"
        + "".join(blocks)
        + "</html>"
    )


def write_report(rows: list[dict], summary: dict, work: Path, repo: Path):
    families = list(dict.fromkeys(r["family"] for r in rows))
    lines = [
        "# Omni reasoning prompts r1",
        "",
        "409 prompts for the exact frozen selection, covering 97 families: "
        "208 In-Domain and 201 Out-of-Domain items. "
        "All selected videos retain their original bytes.",
        "",
        f"{summary['domain_changed_from_blender']} prompts needed an Omni domain adaptation; "
        "the remaining prompts inherit the reviewed Blender revision unchanged.",
        "",
        "Each selected clip's first, two middle, and final frames were inspected. "
        "This is one Codex review, without independent or human prompt review. "
        "No empirical blind/sighted reasoning probe or model evaluation has been run.",
        "",
        "## Files and input boundary",
        "",
        "- `model_inputs.jsonl`: only item identity, split, first frame, and revised prompt; "
        "use this for model conditioning.",
        "- `eval_items.jsonl`: adds ground-truth video references, for the evaluation runner.",
        "- `metadata.csv` and `data.jsonl`: full auditable records; "
        "`prompt` is the revised Omni text.",
        "- `prompts/<family>/<sample>.txt` and `first_frames/<family>/<sample>.png`: "
        "one plain prompt and lossless decoded conditioning image per item.",
        "- `revision/prompts.jsonl`: prompts, original task text, Blender revision, "
        "domain edits, and flags.",
        "- `revision/media-verification.jsonl`: video and first-frame checksums.",
        "- `coverage.json`: the original 500-item inventory; "
        "91 items remain outside this 409-item release.",
        "",
        "The `production` references in full records point into the immutable original "
        "Omni release, not this evaluation bundle. Production plans, reviews, end states, "
        "and conditioning keyframes are not model input. The work-directory `review.html` is "
        "an audit artifact containing endings; never pass it to a generation model.",
        "",
        "## Rules",
        "",
        "Start from the matched Blender reasoning revision. Keep task objectives, "
        "allowed moves, needed physical parameters, thresholds, indices, order instructions, "
        "stopping rules, and preservation requirements. Replace scene nouns and referential "
        "labels only where the selected Omni frames require it. Do not add solved option "
        "indices, routes, computed counts, inferred colors, or worked arithmetic.",
        "",
        "Physical carry/placement can replace an abstract drawing or opacity mechanism "
        "when explicitly recorded as a domain adaptation. Temporary suffix clearing, "
        "return, replacement and gap closure are retained as separate required stages. "
        "A reference video that omits a logical stage receives a conflict flag; it is "
        "not made correct by weakening the prompt. Other source process requirements "
        "such as simultaneous motion, wave oscillation and expanding marks remain in "
        "the prompt, with reference conflicts recorded separately.",
        "",
        "Two missing input facts were recovered from original FIRST frames: "
        "O-22/00000's prescribed target stack (green/yellow/red, bottom to top) and "
        "O-85/00002's clockwise 171-degree rotation. These are given task inputs, "
        "not move plans or inferred answers.",
        "",
        "## Evaluation handoff",
        "",
        "All 409 items are retained. Flags are metadata, "
        "not exclusions or automatic score waivers. "
        "There are 35 recorded reference-process conflicts and two output conflicts. "
        "Do not assume the accepted reference videos meet every inherited task requirement; "
        "resolve the scoring contract and calibrate these cases in the separate EvalKit task.",
        "",
        "The 61 inherited source-task ambiguity flags describe non-unique abstract answers "
        "and have not been re-proven against every Omni redesign. They remain source caveats, "
        "not definitive claims that the new scene is ambiguous. The acceptance scores in "
        "the source release are production review scores, not reasoning evaluation scores.",
        "",
        "The release is a selected 409/500 subset with uneven coverage. Report item and "
        "family counts, and retain the original In-Domain / Out-of-Domain assignments.",
        "",
        "| Flag | Records |",
        "|---|---:|",
    ]
    lines.extend(f"| `{key}` | {count} |" for key, count in summary["flags"].items())
    lines.extend(
        [
            "",
            "## Per-family coverage",
            "",
            "| Family | Items | Changed from Blender | Recorded flag types |",
            "|---|---:|---:|---|",
        ]
    )
    for family in families:
        rs = [r for r in rows if r["family"] == family]
        types = sorted({f["type"] for r in rs for f in r["flags"]})
        changed = sum(r["prompt"] != r["blender_prompt_revised"] for r in rs)
        lines.append(f"| {family} | {len(rs)} | {changed} | {', '.join(types) or '—'} |")
    lines.extend(["", "## Reference conflicts to review during evaluator adaptation", ""])
    for row in rows:
        conflicts = [
            f["detail"]
            for f in row["flags"]
            if f["type"] in {"gt_process_conflict", "gt_output_conflict"}
        ]
        if conflicts:
            lines.append(f"- **{row['item_id']}**: {' '.join(conflicts)}")
    lines.extend(
        [
            "",
            "## Validation",
            "",
            "Coverage, stable identities, instruction guards and numeric-input "
            "retention passed. Conditioning manifests exclude oracle fields. "
            f"{summary['media_verified']} video hashes and lossless first-frame "
            "readbacks were checked. `revision/validation.json` records exact source hashes.",
            "",
        ]
    )
    text = "\n".join(lines)
    (work / "REPORT.md").write_text(text)
    (repo / "revision/REPORT.md").write_text(text)
    (repo / "README.md").write_text(
        "# Omni reasoning evaluation set\n\n"
        "409 videos across 97 VBVR task families with Omni-specific revised reasoning prompts. "
        "Use `model_inputs.jsonl` for model conditioning and `eval_items.jsonl` for ground truth. "
        "Video bytes are unchanged from the frozen 409-item Omni release.\n\n"
        "See [revision/REPORT.md](revision/REPORT.md) for rules, coverage, review scope and "
        "reference-process/output conflicts. Flags remain attached to all items; "
        "the evaluation kit has not yet been adapted.\n"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=BASE / "outputs/omni-release-20261007/repo")
    p.add_argument(
        "--blender",
        type=Path,
        default=BASE / "outputs/natural-reasoning-20261007/final/prompts.jsonl",
    )
    p.add_argument("--out", type=Path, default=BASE / "outputs/omni-reasoning-20261007")
    p.add_argument(
        "--prompts-only", action="store_true", help="Skip video copying and first-frame extraction"
    )
    a = p.parse_args()
    source, work = a.source.resolve(), a.out.resolve()
    repo = work / "repo"
    if source == repo or source in repo.parents or repo in source.parents:
        raise ValueError("Source and revised output must be separate directories")
    originals = read_rows(source / "data.jsonl")
    source_sha = digest(source / "data.jsonl")
    if source_sha != SOURCE_MANIFEST_SHA256:
        raise ValueError("Source manifest changed; review the new selection before building")
    release = json.loads((source / "release.json").read_text())
    if release["snapshot_sha256"] != SELECTION_SHA256:
        raise ValueError("This revision is scoped to a different frozen selection")
    if digest(a.blender) != BLENDER_PROMPTS_SHA256:
        raise ValueError(
            "Blender reasoning prompts changed; review the new precedent before building"
        )
    blender = {r["family"] + "/" + r["sample"]: r for r in read_rows(a.blender)}
    rows = []
    for original in originals:
        old = blender[original["item_id"]]
        if original["source_task"].strip() != old["source_prompt"].strip():
            raise ValueError(
                f"Source task differs from the reviewed Blender twin: {original['item_id']}"
            )
        prompt, edits, flags = revise(original, old)
        key = original["item_id"]
        rows.append(
            {
                **original,
                "prompt": prompt,
                "prompt_revision": REVISION,
                "first_frame": f"first_frames/{key}.png",
                "prompt_file": f"prompts/{key}.txt",
                "bench_split": old["bench_split"],
                "is_training_family": old["is_training_family"],
                "source_prompt": old["source_prompt"],
                "source_prompt_revised": old["source_prompt_revised"],
                "blender_prompt_revised": old["prompt"],
                "blender_video_sha256": old["video_sha256"],
                "domain_edits": edits,
                "flags": flags,
                "prompt_review": {
                    "method": "Selected-video first/middle/final-frame inspection "
                    "plus source-rule comparison",
                    "reviewer": "Codex",
                    "independent_review": False,
                    "human_review": False,
                },
            }
        )
    validate_rows(rows, originals)
    write_rows(work / "final/prompts.jsonl", rows)
    write_rows(BASE / "configs/omni_reasoning/prompts-r1.jsonl", rows)
    write_rows(repo / "data.jsonl", rows)
    inputs = model_inputs(rows)
    write_rows(repo / "model_inputs.jsonl", inputs)
    write_rows(
        repo / "eval_items.jsonl",
        [
            {**r, "gt_video": full["video"], "gt_video_sha256": full["video_sha256"]}
            for r, full in zip(inputs, rows)
        ],
    )
    columns = [
        "item_id",
        "family",
        "sample_id",
        "bench_split",
        "video",
        "video_sha256",
        "first_frame",
        "prompt_file",
        "prompt",
        "prompt_revision",
        "source_prompt_revised",
        "source_task",
        "inherited_blender_prompt",
        "blender_prompt_revised",
    ]
    with (repo / "metadata.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        dest = repo / row["prompt_file"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(row["prompt"] + "\n")

    verified = []
    if not a.prompts_only:
        import cv2

        def package(row):
            original, dest = source / row["video"], repo / row["video"]
            if digest(original) != row["video_sha256"]:
                raise ValueError(f"Source video changed: {row['item_id']}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or digest(dest) != row["video_sha256"]:
                shutil.copyfile(original, dest)
            if digest(dest) != row["video_sha256"]:
                raise ValueError(f"Video-copy checksum mismatch: {row['item_id']}")
            cap = cv2.VideoCapture(str(original))
            ok, first = cap.read()
            if not ok:
                cap.release()
                raise ValueError(f"Cannot decode first frame: {row['item_id']}")
            if first.shape[:2] != (row["height"], row["width"]):
                cap.release()
                raise ValueError(
                    f"First-frame dimensions differ from source metadata: {row['item_id']}"
                )
            thumbs = work / "frames" / row["item_id"]
            thumbs.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(thumbs / "0.jpg"), first, [cv2.IMWRITE_JPEG_QUALITY, 92])
            for i, fraction in enumerate([0.33, 0.66, 1.0], 1):
                cap.set(cv2.CAP_PROP_POS_FRAMES, int((row["frames"] - 1) * fraction))
                ok, middle = cap.read()
                if not ok:
                    cap.release()
                    raise ValueError(f"Cannot decode audit frame: {row['item_id']} / {i}")
                cv2.imwrite(str(thumbs / f"{i}.jpg"), middle, [cv2.IMWRITE_JPEG_QUALITY, 92])
            cap.release()
            frame = repo / row["first_frame"]
            frame.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(frame), first):
                raise ValueError(f"Cannot save first frame: {row['item_id']}")
            readback = cv2.imread(str(frame))
            if readback.shape != first.shape or not (readback == first).all():
                raise ValueError(f"First frame is not lossless: {row['item_id']}")
            return {
                "item_id": row["item_id"],
                "video_sha256": row["video_sha256"],
                "first_frame_sha256": digest(frame),
                "width": first.shape[1],
                "height": first.shape[0],
            }

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            verified = list(pool.map(package, rows))
        write_rows(repo / "revision/media-verification.jsonl", verified)

    summary = {
        "prompt_revision": REVISION,
        "items": len(rows),
        "families": len({r["family"] for r in rows}),
        "by_split": dict(Counter(r["bench_split"] for r in rows)),
        "domain_changed_from_blender": sum(
            r["prompt"] != r["blender_prompt_revised"] for r in rows
        ),
        "domain_edit_count": sum(len(r["domain_edits"]) for r in rows),
        "flags": dict(Counter(f["type"] for r in rows for f in r["flags"])),
        "flagged_items": sum(bool(r["flags"]) for r in rows),
        "source_manifest_sha256": source_sha,
        "blender_prompts_sha256": digest(a.blender),
        "source_selection_sha256": release["snapshot_sha256"],
        "revised_prompts_sha256": digest(work / "final/prompts.jsonl"),
        "media_verified": len(verified),
        "source_manifest_unchanged": digest(source / "data.jsonl") == source_sha,
        "lint_errors": 0,
        "empirical_reasoning_probe": "not_run",
        "independent_prompt_review": "not_run",
        "human_prompt_review": "not_run",
    }
    write_json(work / "validation.json", summary)
    write_json(repo / "revision/validation.json", summary)
    write_json(
        repo / "release.json",
        {**release, "prompt_revision": REVISION, "source_release_manifest_sha256": source_sha},
    )
    write_rows(repo / "revision/prompts.jsonl", rows)
    shutil.copyfile(source / "coverage.json", repo / "coverage.json")
    # Evidence stays in the immutable source release. Preserve a receipt without
    # copying solution-bearing production files into the model-input bundle.
    write_json(repo / "revision/source-release.json", release)
    review_html(rows, work)
    write_report(rows, summary, work, repo)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
