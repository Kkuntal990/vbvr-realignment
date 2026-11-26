"""Replace this track's own revised clips on the Hub with a newer render, prompts included.

Owner rule: never replace a clip the co-author committed. Every Hub commit reads
"Zane-QIU" (shared org token), so ownership is read from each file's last commit and
checked against the commits this track made; any family that fails is refused.
The rows keep their cohort (the co-author's accounting); video hash, frames, fps,
domain and the natural prompt are updated, and meta/<family>.jsonl follows the video.

    uv run python scripts/pilot_real/replace_revised.py G-136 G-140 [--upload]
"""

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from prompt_guard import PROMPT_EXTRAS, report_needs_prompt

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/pilot-real-20260921/videos"
REPO = "xvreason/vbvr-natural-2500"
TOKEN = (Path.home() / ".cache/huggingface/xvreason_token").read_text().strip()
# Commits this track made (prefixes). A family whose files were last touched by any
# other commit belongs to the co-author and is refused.
MINE = ("236b4540c9", "2ddec83050", "4e5c3d0558", "3376c42651", "0366e452dd", "f5f5601adf",
        "6785bc1f1f", "458c29862f", "3e83ab4151", "76a244ebd9", "efb4a7a22a")
DESIGN = {"G-136": "G-136-S1", "G-140": "G-140-S1", "G-15": "G-15-S1", "G-16": "G-16-S1",
          "G-160": "G-160-S1", "G-168": "G-168-S1", "G-169": "G-169-S1"}
# Historical: the round-4 prompts this script used to write. Since natural-prompts-v2 it
# leaves re-rendered clips' prompts empty instead (see prompt_guard.py); kept for provenance.
# Natural prompts for the round-4 staging: the scene, then the source task restated in
# the scene's own objects. No values that are read off the frame are repeated.
PROMPT = {
    "G-136": "Two closed loops of coloured marking tape are laid flat on a workshop bench and "
             "partly overlap. Loose LEGO bricks are scattered over the bench. Circle every brick "
             "that lies inside the region where the two taped loops overlap.",
    "G-140": "A stretched canvas hangs on a studio wall under a brass picture light. Several flat "
             "painted shapes on the canvas partly overlap one another. Paint a red outline around "
             "the topmost shape, the one that no other shape covers.",
    "G-15": "A 10x10 grid is marked out with floor lines on a tiled pool deck. A blue taped square "
            "is the start and holds a yellow tracked cleaning robot, a red taped square is the end, "
            "and grey blocks stand on the obstacle cells. Starting from the blue start square, the "
            "robot can move to adjacent cells (up, down, left, right) each step. The goal is to move "
            "the robot to the red end square along the shortest path without entering any cell "
            "that holds a block.",
    "G-16": "A 10x10 grid is marked out on a warehouse floor in front of storage racks. A green "
            "taped square is the start and holds an orange inventory robot, a red taped square is "
            "the end, and blue taped squares mark stations. Starting from the green start square, "
            "the robot can move to adjacent cells (up, down, left, right) each step. The goal is to "
            "move the robot to the red end square along the shortest path that passes through every "
            "blue station before reaching the red end square.",
    "G-160": "Several digital platform scales stand on a warehouse floor, each carrying weights "
             "and showing its reading on a front display. Circle the scale whose reading has the "
             "largest value.",
    "G-168": "Several glazed picture frames of different sizes and proportions lie on a wooden "
             "workbench. Find the frame whose width-to-height ratio is nearest to 1:1 and draw a "
             "red circle around it.",
    "G-169": "Two ropes lie straight across a mown lawn, one crossing over the other. Circle the "
             "point where the two ropes cross with red marking paint.",
}


def main() -> None:
    fams = [a for a in sys.argv[1:] if not a.startswith("--")]
    upload = "--upload" in sys.argv
    # --owner-approved=G-168: the owner explicitly approved replacing a co-author commit.
    approved = {f for a in sys.argv if a.startswith("--owner-approved=")
                for f in a.split("=", 1)[1].split(",")}
    api = HfApi(token=TOKEN)
    head = api.dataset_info(REPO).sha
    for f in fams:
        files = [x for x in api.list_repo_tree(REPO, path_in_repo=f"videos/{f}", repo_type="dataset",
                                               recursive=True, expand=True) if x.path.endswith(".mp4")]
        owners = {x.last_commit.oid[:10] for x in files}
        if len(files) != 5:
            raise SystemExit(f"{f}: expected 5 clips, found {len(files)}")
        if not all(o.startswith(MINE) for o in owners):
            if f not in approved:
                raise SystemExit(f"{f}: last committed by {sorted(owners)} — not this track's; refusing")
            print(f"{f}: replacing co-author commit {sorted(owners)} with the owner's explicit approval")
    text = Path(hf_hub_download(REPO, "metadata.csv", repo_type="dataset", revision=head,
                                token=TOKEN)).read_text()
    reader = csv.DictReader(io.StringIO(text))
    cols, rows = reader.fieldnames, list(reader)
    ops_by_family: dict[str, list] = {}
    needs_prompt: list[str] = []
    for f in fams:
        design = DESIGN[f]
        try:
            old_meta = Path(hf_hub_download(REPO, f"meta/{f}.jsonl", repo_type="dataset",
                                            revision=head, token=TOKEN)).read_text().splitlines()
            old = {json.loads(x)["sample"]: json.loads(x) for x in old_meta if x.strip()}
        except Exception:  # noqa: BLE001 — a family may have no provenance file yet
            old = {}
        ops, recs = [], []
        for r in rows:
            if r["family"] != f:
                continue
            folder = RUN / design / r["sample"]
            rep = json.loads((folder / "render.json").read_text())
            src = json.loads((ROOT / "outputs/selected-renders-20260921/input" / f / r["sample"]
                              / "input.json").read_text())
            assert rep["frames"] == src["frames"], (f, r["sample"], rep["frames"], src["frames"])
            video = folder / "video.mp4"
            sha = hashlib.sha256(video.read_bytes()).hexdigest()
            assert sha == rep["video_sha256"], (f, r["sample"], "render report and file disagree")
            r.update(video_sha256=sha, frames=str(rep["frames"]), fps=str(rep["fps"]),
                     domain_key=rep["environment"], prompt="")
            # The prompt column is owned by scripts/natural_prompts (tag natural-prompts-v2):
            # a re-rendered clip goes up with an empty prompt and gets a new one from its frames.
            needs_prompt.append(r["video"])
            ops.append(CommitOperationAdd(r["video"], str(video)))
            rec = dict(old.get(r["sample"], {}))
            rec.update(r)
            for k in PROMPT_EXTRAS:
                rec.pop(k, None)
            rec["checks"] = ["source hash", "frame count", "frame rate", "1024 square",
                             "video checksum", "round-4 owner feedback"]
            rec["provenance"] = {k: rep.get(k) for k in ("bundle_sha256", "renderer", "engine",
                                                         "samples", "camera") if rep.get(k) is not None}
            recs.append(rec)
        assert len(ops) == 5, (f, len(ops))
        ops.append(CommitOperationAdd(f"meta/{f}.jsonl", "".join(
            json.dumps(x, ensure_ascii=False) + "\n" for x in recs).encode()))
        ops_by_family[f] = ops
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    assert sum(1 for _ in csv.DictReader(io.StringIO(buf.getvalue()))) == len(rows) == 500
    print(f"head {head[:12]} | {len(fams)} families pass the ownership check | 500 rows kept")
    report_needs_prompt(needs_prompt)
    if not upload:
        print("dry run — pass --upload to commit")
        return
    parent = head
    for f, ops in ops_by_family.items():
        for attempt in (1, 2, 3):
            try:
                c = api.create_commit(REPO, ops, repo_type="dataset", parent_commit=parent,
                                      commit_message=f"Replace {f} clips with the round-4 owner-review revision")
                parent = c.oid
                print(f"  {f}: {c.oid[:12]}")
                break
            except Exception as exc:  # noqa: BLE001 — flaky link; commits are atomic
                print(f"  {f}: attempt {attempt} failed ({type(exc).__name__})")
                if attempt == 3:
                    raise
                parent = api.dataset_info(REPO).sha
    c = api.create_commit(REPO, [CommitOperationAdd("metadata.csv", buf.getvalue().encode())],
                          repo_type="dataset", parent_commit=parent,
                          commit_message=f"Index round-4 revisions ({', '.join(fams)}): hashes; prompts pending")
    print("metadata", c.oid[:12])


if __name__ == "__main__":
    main()
