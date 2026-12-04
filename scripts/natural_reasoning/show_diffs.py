"""Print, per family, the word-level edits from the bench prompt to the revised abstract prompt, plus one natural prompt."""
import difflib
import json
import sys

ROOT = "outputs/natural-reasoning-20261007"


def wdiff(a: str, b: str) -> str:
    """Compact word diff: [-removed-] {+added+}; unchanged runs longer than 8 words are elided."""
    aw, bw = a.split(), b.split()
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, aw, bw, autojunk=False).get_opcodes():
        if tag == "equal":
            seg = aw[i1:i2]
            out.append(" ".join(seg) if len(seg) <= 8 else " ".join(seg[:3]) + " ... " + " ".join(seg[-3:]))
        else:
            if i2 > i1:
                out.append("[-" + " ".join(aw[i1:i2]) + "-]")
            if j2 > j1:
                out.append("{+" + " ".join(bw[j1:j2]) + "+}")
    return " ".join(out)


for fam in sys.argv[1:]:
    pk = {s["sample"]: s for s in json.load(open(f"{ROOT}/packets/{fam}.json"))["samples"]}
    d = json.load(open(f"{ROOT}/work/{fam}/draft.json"))
    print(f"\n=== {fam}")
    seen = set()
    for s in d["samples"]:
        src = pk[s["sample"]]["source_prompt"]
        diff = wdiff(src, s["abstract_revised"]) if src != s["abstract_revised"] else "(unchanged) " + (src if len(src) < 160 else src[:150] + " ...")
        key = diff
        if key in seen:
            continue
        seen.add(key)
        print(f" [{s['sample']}] {diff}")
    s0 = d["samples"][0]
    print(f" NAT[{s0['sample']}]: {s0['natural_revised']}")
