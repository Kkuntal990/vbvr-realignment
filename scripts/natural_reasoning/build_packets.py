"""Build per-family packets and training-family precedents for the natural-bench prompt revision."""
import collections
import csv
import json
import os
import re

csv.field_size_limit(10**9)
ROOT = "outputs/natural-reasoning-20261007"
SNAP = "outputs/natural-eval/hf-44dc965"
OLD = "outputs/natural-prompts-20260923/packets"
BENCH = "outputs/bench500/vbvr-bench"
ABS = os.path.abspath(".")

SIBLINGS = {  # bench families that are not training families -> closest training families
    "G-24": ["G-25"], "G-47": ["G-45", "G-46"], "G-54": [], "G-135": ["G-134", "G-131"], "G-136": ["G-137"],
    "G-140": ["G-137"], "G-147": ["G-138"], "G-160": ["G-200"], "G-161": ["G-131"], "G-167": ["G-141"],
    "G-168": ["G-146"], "G-169": ["G-199"], "G-174": ["G-19", "G-3"], "G-189": ["G-49"], "G-193": ["G-131", "G-134"],
    "G-202": ["G-158"], "G-206": ["G-141"], "G-212": ["G-138"], "G-217": ["G-158"], "G-218": ["G-198"],
    "G-219": ["G-138"], "G-221": ["G-194"], "G-222": ["G-165"], "G-223": ["G-166"], "G-240": ["G-158"],
    "G-247": ["G-163"], "G-248": ["G-138"], "G-250": ["G-137"], "G-273": ["O-18"], "O-2": ["O-1", "O-16"],
    "O-5": ["O-4"], "O-6": ["O-8", "O-55"], "O-9": ["O-10", "O-14"], "O-11": ["O-12", "O-13"], "O-22": ["O-25"],
    "O-27": ["G-5"], "O-39": ["G-45", "G-18"], "O-43": ["G-4"], "O-46": ["G-34"], "O-49": ["O-21"],
    "O-54": ["O-52"], "O-56": ["O-45", "O-8"], "O-58": ["O-4", "O-3"], "O-59": ["O-4", "O-3"], "O-60": ["O-4"],
    "O-61": ["O-4", "O-3"], "O-62": ["O-18", "O-75"], "O-64": ["O-66"], "O-65": ["G-19", "O-66"], "O-85": ["O-55"],
}


def load(path):
    with open(path, newline="") as fh:
        return {r["video"]: r["prompt"] for r in csv.DictReader(fh)}


def mask(text):
    return re.sub(r"\d+(\.\d+)?", "#", text)


def main():
    orig, v8 = load("outputs/vbvr-orig/prompts.csv"), load("outputs/v8/metadata.csv")
    train = collections.defaultdict(list)
    for k in orig:
        train[k.split("/")[0].split("_")[0]].append(k)
    # reviewer text per family
    review = {}
    text = open("outputs/v6/review.md").read()
    for m in re.finditer(r"^### ([AB]\d+)\. ([GO]-\d+)_\S*.*?\n(.*?)(?=^### |^## |\Z)", text, flags=re.S | re.M):
        review[m.group(2)] = {"item": m.group(1), "text": m.group(3).strip()[:2600]}
    notes = collections.defaultdict(list)
    for ver in ("v6", "v7", "v8"):
        d = f"scripts/data/review_edits_{ver}"
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                spec = json.load(open(f"{d}/{f}"))
                short = spec["family"].split("_")[0]
                parts = [spec.get("note", "")] + [r.get("note", "") for r in spec["rules"]]
                notes[short].append({"stage": ver, "notes": [p for p in parts if p]})
    referee = {o["short"]: o for o in json.load(open("outputs/analysis/referee_v8/referee_findings.json"))}
    for short, keys in train.items():
        groups = collections.defaultdict(list)
        for k in sorted(keys):
            groups[mask(v8[k])].append(k)
        ex = []
        for _, ks in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:3]:
            ex.append({"training_original": orig[ks[0]], "training_revised_v8": v8[ks[0]], "rows_with_this_form": len(ks)})
        ref = referee.get(short, {})
        pre = {
            "training_family": short,
            "name": keys[0].split("/")[0],
            "prompt_changed_by_revision": any(orig[k] != v8[k] for k in keys),
            "examples": ex,
            "reviewer_comment_on_v5": review.get(short),
            "edit_notes": notes.get(short, []),
            "referee_decision": ref.get("decision"),
            "referee_findings": [
                {"type": x["type"], "rows_affected": x["rows_affected"], "claim": x["claim"][:420]}
                for x in ref.get("findings", [])
            ][:4],
        }
        json.dump(pre, open(f"{ROOT}/precedents/{short}.json", "w"), indent=1, ensure_ascii=False)

    names = {}
    for split in ("In-Domain_50", "Out-of-Domain_50"):
        for d in sorted(os.listdir(f"{BENCH}/{split}")):
            names[d.split("_")[0]] = (split, d)
    rows = collections.defaultdict(list)
    with open(f"{SNAP}/metadata.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            rows[r["family"]].append(r)
    index = []
    for fam, rs in rows.items():
        meta = {}
        for line in open(f"{SNAP}/meta/{fam}.jsonl"):
            m = json.loads(line)
            meta[m["sample"]] = m
        split, dname = names[fam]
        samples = []
        for r in sorted(rs, key=lambda r: r["sample"]):
            s = r["sample"]
            pk = f"{ABS}/{OLD}/{fam}/{s}"
            samples.append(
                {
                    "sample": s,
                    "video": r["video"],
                    "video_sha256": r["video_sha256"],
                    "source_prompt": r["source_prompt"].strip(),
                    "natural_prompt_current": r["prompt"].strip(),
                    "render_flags": meta[s].get("render_flags", []),
                    "sheet": f"{pk}/sheet.jpg",
                    "natural_first_full": f"{pk}/natural_first_full.jpg",
                    "natural_last_full": f"{pk}/natural_last_full.jpg",
                    "abstract_first": f"{pk}/abstract_first.png",
                    "abstract_final": f"{pk}/abstract_final.png",
                    "recovered_state": f"{ABS}/outputs/selected-renders-20260921/input/{fam}/{s}/input.json",
                }
            )
            assert os.path.exists(samples[-1]["sheet"]), samples[-1]["sheet"]
        pre = [fam] if fam in train else SIBLINGS[fam]
        packet = {
            "family": fam,
            "task_name": dname.replace("_data-generator", "").split("_", 1)[1],
            "bench_split": split,
            "is_training_family": fam in train,
            "precedent_files": [f"{ABS}/{ROOT}/precedents/{p}.json" for p in pre],
            "samples": samples,
        }
        json.dump(packet, open(f"{ROOT}/packets/{fam}.json", "w"), indent=1, ensure_ascii=False)
        index.append((fam, split, fam in train, pre))
    json.dump(index, open(f"{ROOT}/index.json", "w"))
    print("packets", len(index), "| precedents", len(train), "| reviewer comments", len(review))


if __name__ == "__main__":
    main()
