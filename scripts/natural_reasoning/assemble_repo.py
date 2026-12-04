"""Assemble the new dataset repo: the VBVR visual-shift bench with revised prompts.

Mirrors the layout of ``xvreason/XVReason-VisualShift``'s ``vbvr_bench_visual_shift/`` folder
(revision 4853eea1) so the evaluation code can point at it unchanged: the videos, first
frames and recovered inputs are copied byte for byte, and only the prompt text in the four
tables changes. Refuses to run if a video differs from the one a prompt was written for.

    uv run python outputs/natural-reasoning-20261007/scripts/assemble_repo.py
"""

import csv
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_policy import final_policy  # noqa: E402

csv.field_size_limit(10**9)
ROOT = "outputs/natural-reasoning-20261007"
SRC = f"{ROOT}/visualshift-src/vbvr_bench_visual_shift"
OUT = f"{ROOT}/repo"
EXTRA = ["prompt_original", "source_prompt_revised"]


def sha256(path: str) -> str:
    """SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    """Build ``repo/`` from the source layout and ``final/prompts.jsonl``."""
    final = {}
    for line in open(f"{ROOT}/final/prompts.jsonl"):
        r = json.loads(line)
        final[(r["family"], r["sample"])] = r
    assert len(final) == 500, len(final)

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for sub in ("videos", "first_frames", "inputs", "rendering"):
        shutil.copytree(f"{SRC}/{sub}", f"{OUT}/{sub}")

    def revise(row: dict) -> dict:
        f = final[(row["family"], row["sample"])]
        assert row["prompt"].strip() == f["prompt_original"].strip(), (row["family"], row["sample"])
        assert row["source_prompt"].strip() == f["source_prompt"].strip(), (row["family"], row["sample"])
        out = dict(row)
        out["prompt"] = f["prompt"]
        out["prompt_original"] = row["prompt"]
        out["source_prompt_revised"] = f["source_prompt_revised"]
        return out

    # bench_index.csv and metadata.csv: same columns, prompt replaced, two columns added
    for name in ("bench_index.csv", "metadata.csv"):
        with open(f"{SRC}/{name}", newline="") as fh:
            reader = csv.DictReader(fh)
            cols = list(reader.fieldnames)
            rows = [revise(r) for r in reader]
        assert len(rows) == 500
        if name == "bench_index.csv":
            for r in rows:
                assert sha256(f"{OUT}/{r['video']}") == r["video_sha256"], r["video"]
                assert final[(r["family"], r["sample"])]["video_sha256"] == r["video_sha256"], r["video"]
                assert os.path.exists(f"{OUT}/{r['first_frame']}"), r["first_frame"]
        i = cols.index("source_prompt") + 1
        cols = cols[:i] + EXTRA + cols[i:]
        with open(f"{OUT}/{name}", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)

    # first_frames/metadata.jsonl (what the dataset viewer shows)
    lines = []
    for line in open(f"{SRC}/first_frames/metadata.jsonl"):
        lines.append(json.dumps(revise(json.loads(line)), ensure_ascii=False))
    with open(f"{OUT}/first_frames/metadata.jsonl", "w") as fh:
        fh.write("\n".join(lines) + "\n")

    # meta/<family>.jsonl: per-sample provenance, prompt replaced, the revision recorded
    os.makedirs(f"{OUT}/meta", exist_ok=True)
    for name in sorted(os.listdir(f"{SRC}/meta")):
        out_lines = []
        for line in open(f"{SRC}/meta/{name}"):
            m = revise(json.loads(line))
            f = final[(m["family"], m["sample"])]
            m["prompt_revision"] = {"flags": f.get("flags", []), "review": f.get("review")}
            out_lines.append(json.dumps(m, ensure_ascii=False))
        with open(f"{OUT}/meta/{name}", "w") as fh:
            fh.write("\n".join(out_lines) + "\n")

    # revision/: the rules and the per-family record of what changed and why
    os.makedirs(f"{OUT}/revision", exist_ok=True)
    with open(f"{OUT}/revision/policies.jsonl", "w") as fh:
        for fam in sorted({k[0] for k in final}, key=lambda x: (x[0], int(x[2:]))):
            note = json.load(open(f"{ROOT}/work/{fam}/final.json")).get("family_note")
            fh.write(json.dumps({"family": fam, "policy": final_policy(fam), "reviewer_note": note}, ensure_ascii=False) + "\n")
    with open(f"{OUT}/revision/prompts.jsonl", "w") as fh:
        for key in sorted(final, key=lambda k: (k[0][0], int(k[0][2:]), k[1])):
            f = final[key]
            keep = ("family", "sample", "bench_split", "is_training_family", "video", "video_sha256", "prompt",
                    "prompt_original", "source_prompt_revised", "source_prompt", "flags", "review")
            fh.write(json.dumps({k: f.get(k) for k in keep}, ensure_ascii=False) + "\n")
    for extra in ("README.md", "revision/REPORT.md", "revision/RULES.md"):
        src = f"{ROOT}/repo-docs/{extra}"
        if os.path.exists(src):
            shutil.copy(src, f"{OUT}/{extra}")
    n = sum(len(fs) for _, _, fs in os.walk(OUT))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    print(f"assembled {OUT}: {n} files, {size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
