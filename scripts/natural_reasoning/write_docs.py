"""Write the dataset card and the revision report from the final table."""

import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_policy import final_policy  # noqa: E402

ROOT = "outputs/natural-reasoning-20261007"
REPO = os.environ.get("NEW_REPO", "xvreason/vbvr-natural-thinkgen")
REMOVE = ("REMOVE_RULE", "REMOVE_OUTCOME", "REMOVE_DERIVATION", "REMOVE_ECHO")
FLAG_MEANING = {
    "render_issue": "the natural video itself has a defect the prompt cannot repair",
    "ambiguous_unfixed": "a second outcome fits the prompt and the first frame equally well, and no verifiable rule separates them",
    "kept_when_unsure": "a span was kept although the first frame may already show it",
    "source_false": "the original bench prompt says something its own video contradicts",
    "twin_differs": "the natural and the abstract prompt state a different value or mark, because the two videos differ",
    "gt_extra_marks": "the ground-truth video draws marks the prompt never asks for",
    "packet_flag_doubt": "an older defect note on this clip looks wrong",
}


def words(text: str) -> int:
    """Word count."""
    return len(text.split())


def main() -> None:
    """Write repo-docs/README.md and repo-docs/revision/REPORT.md."""
    rows = [json.loads(line) for line in open(f"{ROOT}/final/prompts.jsonl")]
    n = len(rows)
    fam = collections.defaultdict(list)
    for r in rows:
        fam[r["family"]].append(r)
    order = sorted(fam, key=lambda x: (x[0], int(x[2:])))
    abs_changed = sum(r["source_prompt_revised"] != r["source_prompt"] for r in rows)
    fam_any = sum(any(r["source_prompt_revised"] != r["source_prompt"] for r in rs) for rs in fam.values())
    mean = lambda key: sum(words(r[key]) for r in rows) / n  # noqa: E731
    flags = collections.Counter(f["type"] for r in rows for f in r["flags"])
    flagged_clips = {k: len({(r["family"], r["sample"]) for r in rows for f in r["flags"] if f["type"] == k}) for k in flags}
    verdict = collections.Counter(r["review"]["verdict"] for r in rows)
    policies = {f: final_policy(f) for f in order}
    actions = collections.Counter(a["action"] for p in policies.values() for a in p)
    def fams_with(acts: tuple) -> int:
        """Families with such an entry on the bench prompt itself (natural-only entries excluded)."""
        return sum(
            any(a["action"] in acts and "(natural only)" not in a["text"].lower()[:20] for a in p)
            for p in policies.values()
        )

    blind = ""
    bpath = f"{ROOT}/blind_ab_summary.md"
    if os.path.exists(bpath):
        blind = open(bpath).read().strip()

    ex = {(r["family"], r["sample"]): r for r in rows}

    def pair(f: str, s: str) -> str:
        r = ex[(f, s)]
        return (f"**{f} / {s}**\n\n- original bench prompt: {r['source_prompt']}\n- revised bench prompt: {r['source_prompt_revised']}\n"
                f"- previous natural prompt: {r['prompt_original']}\n- revised natural prompt (`prompt`): {r['prompt']}\n")

    card = f"""---
license: other
license_name: mixed-see-licence-section
task_categories:
- image-to-video
language:
- en
tags:
- video-reasoning
- visual-domain-shift
- blender
- benchmark
pretty_name: VBVR Natural ThinkGen
size_categories:
- n<1K
configs:
- config_name: default
  data_dir: first_frames
---

# VBVR Natural ThinkGen

The VBVR-Bench visual-shift set (500 clips: 100 task families x 5 samples, each re-staged as a
natural Blender scene) with **revised prompts**. The videos, first frames and recovered inputs are
byte-identical to [`xvreason/XVReason-VisualShift`](https://huggingface.co/datasets/xvreason/XVReason-VisualShift),
folder `vbvr_bench_visual_shift/`, revision `4853eea1`. Only the prompt text differs, so this
repo can be used in place of that folder.

**Status: draft for review.** Every prompt was written by one agent and checked by a second,
independent one against the frames; no human has reviewed the set yet.

## Why the prompts were revised

A model is given the first frame and the prompt and must generate the video. Many bench prompts
hand over part of the answer: they state the outcome ("both branches will complete"), the rule
the model is supposed to infer ("arranged from smallest to largest"), or a step worked for this
clip ("the sequence currently has 1; insert 2 more"), or they describe what the first frame
already shows. A model can then follow the text instead of reading the frame. Some prompts also
leave the answer open or say things their own video contradicts.

The revision applies to these 500 prompts the rules already used for the training prompts in
[`xvreason/vbvr-thinkgen`](https://huggingface.co/datasets/xvreason/vbvr-thinkgen):

1. remove what the first frame already shows or what gives away the answer;
2. never remove an instruction about the process or about how the output should look;
3. state a rule the ground truth obeys when the task needs it for a unique answer, and only
   when it was checked in the frames of all five clips of the family;
4. correct statements the video contradicts.

The full rule set is in [`revision/RULES.md`](revision/RULES.md); what was done in each family,
and why, is in [`revision/REPORT.md`](revision/REPORT.md) and `revision/policies.jsonl`.

## What changed

- All {n} natural prompts changed: the setting clause ("On a bakery work table, ...") is gone
  from every one, since the frame shows it. Mean length {mean('prompt_original'):.0f} -> {mean('prompt'):.0f} words.
- The abstract bench prompt changed for {abs_changed} of {n} clips, in {fam_any} of 100 families
  (mean length {mean('source_prompt'):.0f} -> {mean('source_prompt_revised'):.0f} words). In the other {100 - fam_any}
  families the bench prompt already posed the task cleanly and was left as it is.
- Counting edits to the bench prompt itself, by family: {fams_with(('REMOVE_OUTCOME',))} lost a stated outcome,
  {fams_with(('REMOVE_RULE',))} the rule to infer, {fams_with(('REMOVE_DERIVATION',))} a worked step and
  {fams_with(('REMOVE_ECHO',))} description of what the frame shows.
- {fams_with(('ADD_RULE',))} families gained a verified rule, {fams_with(('ADD_MARK',))} the colour of the mark
  the video draws, and {fams_with(('FIX_FALSE',))} had a false statement corrected.

{pair('G-161', '00000')}
{pair('O-23', '00000')}
{pair('G-18', '00000')}
## Files

Same layout as `vbvr_bench_visual_shift/`:

| file | |
|---|---|
| `bench_index.csv` | one row per VBVR-Bench item: `bench_id`, the clip, its first frame and the prompts |
| `metadata.csv`, `meta/<family>.jsonl` | per-clip size, frame count, frame rate, hashes and provenance, with the same prompt columns |
| `first_frames/<split>/<task>/<sample>.png` | frame 0 of each clip, the image the model is conditioned on |
| `first_frames/original/...` | the original VBVR-Bench first frame of the same item |
| `first_frames/metadata.jsonl` | what the dataset viewer shows |
| `videos/<family>/<sample>/<variant>/video.mp4` | the rendered clips (ground truth) |
| `inputs/<family>/<sample>/input.json` | the recovered task state of each clip |
| `revision/` | the rules, the per-family record and the per-clip table of this revision |

Prompt columns:

| column | |
|---|---|
| `prompt` | **the revised natural prompt**; use this to prompt a model on the natural clip |
| `source_prompt_revised` | the revised prompt for the abstract twin, carrying the same information as `prompt` |
| `prompt_original` | the natural prompt before this revision (as in `XVReason-VisualShift`) |
| `source_prompt` | the original VBVR-Bench prompt, unchanged |

To compare a model on the abstract and the natural version of an item with matched prompts, use
`source_prompt_revised` for the abstract clip and `prompt` for the natural one.

## Known limits

Each clip in `revision/prompts.jsonl` and `meta/<family>.jsonl` carries flags. They record
facts a prompt cannot change:

| flag | clips | meaning |
|---|---:|---|
""" + "".join(f"| `{k}` | {flagged_clips[k]} | {FLAG_MEANING.get(k, '')} |\n" for k, _ in flags.most_common()) + f"""
The review passed {verdict['PASS']} clips as drafted and changed {verdict['REVISE']}.
{("## Blind test" + chr(10) + chr(10) + blind + chr(10)) if blind else ""}
## Licence

As for `XVReason-VisualShift`: the Blender scenes, renders and first frames are released under
**CC BY 4.0**; VBVR-Bench, from which the items derive, is Apache-2.0. The render bundles use
HDRIs and PBR textures from Poly Haven and ambientCG, both CC0.
"""
    open(f"{ROOT}/repo-docs/README.md", "w").write(card)

    lines = ["# Revision report", "",
             f"500 clips, 100 families. Abstract bench prompt changed for {abs_changed} clips in {fam_any} families; "
             f"all {n} natural prompts changed. Review: {verdict['PASS']} clips passed as drafted, {verdict['REVISE']} were changed by the reviewer.", "",
             "Policy entries across the 100 families: " + ", ".join(f"{k} {v}" for k, v in actions.most_common()) + ".", "",
             "## Per family", "",
             "| family | split | training family | clips changed (abstract) | removed | added or corrected | flags |", "|---|---|---|---:|---|---|---|"]

    def cell(items: list[str]) -> str:
        return "<br>".join(i.replace("|", "/").replace("\n", " ")[:150] for i in items[:4]) or "-"

    for f in order:
        rs = fam[f]
        pol = policies[f]
        rem = [f"{a['action'][7:].lower()}: {a['text']}" for a in pol if a["action"] in REMOVE]
        add = [f"{a['action'].lower()}: {a['text']}" for a in pol if a["action"] in ("ADD_RULE", "ADD_MARK", "FIX_FALSE")]
        fl = collections.Counter(x["type"] for r in rs for x in r["flags"])
        lines.append(f"| {f} | {rs[0]['bench_split'].split('_')[0]} | {'yes' if rs[0]['is_training_family'] else 'no'} | "
                     f"{sum(r['source_prompt_revised'] != r['source_prompt'] for r in rs)} / 5 | {cell(rem)} | {cell(add)} | "
                     f"{', '.join(f'{k} {v}' for k, v in fl.most_common()) or '-'} |")
    if blind:
        lines += ["", "## Blind test", "", blind]
    lines += ["", "## Clips the reviewer changed", ""]
    for r in rows:
        if r["review"]["verdict"] == "REVISE":
            issue = r["review"]["issues"][0] if r["review"]["issues"] else {}
            lines.append(f"- **{r['family']} / {r['sample']}** ({issue.get('type', '')}): {issue.get('detail', '')[:400]}")
    open(f"{ROOT}/repo-docs/revision/REPORT.md", "w").write("\n".join(lines) + "\n")
    print("card", len(card), "chars | report", len(lines), "lines")


if __name__ == "__main__":
    main()
