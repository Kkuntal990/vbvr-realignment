"""Write natural prompts for the 16 round-3 families this track uploaded (80 rows).

Their rows went up with an empty prompt (50) or one describing the staging before round 3
(30). Each prompt is the scene the video shows, then the source task verbatim, so every
task value (positions, heights, refractive index, countdown) stays exactly the source's
and nothing is added that the source does not state. Only these families' rows and their
meta/<family>.jsonl change; ownership is checked from each video's last commit title.

    uv run python scripts/pilot_real/fix_round3_prompts.py [--upload]
"""

import csv
import io
import json
import sys
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

REPO = "xvreason/vbvr-natural-2500"
TOKEN = (Path.home() / ".cache/huggingface/xvreason_token").read_text().strip()
SCENE = {
    "O-12": "An analogy is laid out with shaped spice grinders on a workbench: the reference row "
            "shows a grinder changing colour and then size, and the query row starts the same "
            "pattern with another grinder.",
    "O-13": "On a leatherworker's bench, steel cutting dies with coloured lips sit on cork-lined "
            "boards in an analogy layout: the reference row shows a die's cut changing from solid "
            "to outline and then moving.",
    "O-14": "In a tailoring studio, coloured cutting templates are projected onto linen on a "
            "cutting table in an analogy layout, with arrows between the steps and a taped frame "
            "where the answer appears.",
    "O-18": "A worked optics sheet lies on a desk: the incident ray is inked in blue up to the "
            "glass boundary and its angle of incidence is marked, and a red pen draws the "
            "refracted ray.",
    "O-46": "Flat iced biscuits cut to the source shapes lie on a decorating counter, and routed "
            "trays on the right, each with a matching outline and label, are their destinations. "
            "Each coloured card is an iced biscuit and each outline is a routed tray.",
    "O-52": "A daylight street intersection with two traffic signals, each with a countdown "
            "screen directly below it.",
    "O-56": "On a kitchen counter, glazed stoneware canisters with wooden lids stand in a 3x3 "
            "grid of compartments, one of which is empty.",
    "O-58": "A row of iced shortbread biscuits lies on parchment on a bakery counter; each "
            "biscuit is shaped like one symbol of the sequence.",
    "O-59": "A row of iced shortbread biscuits lies on parchment on a bakery counter; each "
            "biscuit is shaped like one symbol of the sequence.",
    "O-60": "A row of iced shortbread biscuits lies on parchment on a bakery counter; each "
            "biscuit is shaped like one symbol of the sequence.",
    "O-61": "A row of climbing holds is bolted along a bouldering-gym wall; each hold is shaped "
            "like one symbol of the sequence.",
    "O-62": "On a survey ground, a ball moves beside a vertical graduated post that marks height.",
    "O-64": "Iced biscuits cut as animal faces lie on a bakery bench, and each has a labelled "
            "dark outline tray as its destination. Each animal face is an iced biscuit.",
    "O-65": "Iced biscuits cut as animal faces of different sizes lie on a bakery bench. Each "
            "animal face is an iced biscuit.",
    "O-75": "Glass tubes joined at their base stand on a laboratory bench, holding coloured "
            "liquid at different levels.",
    "O-85": "Rigid painted plates lie on a workbench, each free to turn about its own centre.",
}


def main() -> None:
    raise SystemExit(
        "superseded: the dataset's prompt column is owned by scripts/natural_prompts "
        "(owner decision 2026-09-24, tag natural-prompts-v2); this script would overwrite it"
    )
    api = HfApi(token=TOKEN)
    head = api.dataset_info(REPO).sha
    for f in SCENE:
        files = [x for x in api.list_repo_tree(REPO, path_in_repo=f"videos/{f}", repo_type="dataset",
                                               recursive=True, expand=True) if x.path.endswith(".mp4")]
        titles = {x.last_commit.title for x in files}
        if len(files) != 5 or not all(t.startswith(f"Add revised {f} clips") for t in titles):
            raise SystemExit(f"{f}: last commits {sorted(titles)} are not this track's uploads; refusing")
    text = Path(hf_hub_download(REPO, "metadata.csv", repo_type="dataset", revision=head,
                                token=TOKEN)).read_text()
    reader = csv.DictReader(io.StringIO(text))
    cols, rows = reader.fieldnames, list(reader)
    changed = 0
    for r in rows:
        if r["family"] in SCENE:
            r["prompt"] = SCENE[r["family"]] + " " + r["source_prompt"].strip()
            changed += 1
    assert changed == 80, changed
    ops = []
    for f in SCENE:
        lines = Path(hf_hub_download(REPO, f"meta/{f}.jsonl", repo_type="dataset", revision=head,
                                     token=TOKEN)).read_text().splitlines()
        new = {r["sample"]: r["prompt"] for r in rows if r["family"] == f}
        recs = []
        for ln in lines:
            rec = json.loads(ln)
            rec["prompt"] = new[rec["sample"]]
            recs.append(json.dumps(rec, ensure_ascii=False))
        ops.append(CommitOperationAdd(f"meta/{f}.jsonl", ("\n".join(recs) + "\n").encode()))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    assert sum(1 for _ in csv.DictReader(io.StringIO(buf.getvalue()))) == 500
    ops.append(CommitOperationAdd("metadata.csv", buf.getvalue().encode()))
    sample = next(r for r in rows if r["family"] == "O-18")
    print(f"head {head[:12]} | 16 families pass the ownership check | {changed} prompts written")
    print("example O-18:", sample["prompt"])
    if "--upload" not in sys.argv:
        print("dry run")
        return
    c = api.create_commit(REPO, ops, repo_type="dataset", parent_commit=head,
                          commit_message="Natural prompts for the 16 round-3 families (80 rows)")
    print("committed", c.oid[:12])


if __name__ == "__main__":
    main()
