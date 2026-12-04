"""Collect the per-family drafts (and reviews, when present), lint them, and write the tables.

    uv run python outputs/natural-reasoning-20261007/scripts/compile.py            # status + lint
    uv run python outputs/natural-reasoning-20261007/scripts/compile.py --final    # also write final/
"""

import argparse
import collections
import csv
import json
import os
import re

csv.field_size_limit(10**9)
ROOT = "outputs/natural-reasoning-20261007"
DEFECTS = {
    "double_space": re.compile(r"[^\S\n]{2,}"),
    "space_before_punct": re.compile(r"\s+[.,;!?]"),
    "misarticle_a_vowel": re.compile(r"\ba (?!uni|use|usu|eu|one\b|u-)(?=[aeiouAEIOU])"),
    "misarticle_an_cons": re.compile(r"\ban (?!hour|honest|heir|[A-Z]{2,}\b)(?=[^aeiouAEIOU\s])"),
    "double_punct": re.compile(r"[.,;]{2,}|\(\s*\)"),
    "no_final_punct": re.compile(r"[^.!?)\"']\s*$"),
    "lowercase_start": re.compile(r"^[a-z]"),
}
PRODUCTION = re.compile(
    r"\b(source prompt|abstract|render(ed|ing)?|blender|benchmark|bench prompt|natural video|"
    r"ground[- ]truth|GT|frame \d+)\b",
    re.I,
)
SETTING = re.compile(r"^(On|In|At|Beside|Against|Under|Inside) (a|an|the) [^,.]{3,60}, ")


def lint(text: str) -> list[str]:
    """Return the names of mechanical problems in a prompt."""
    out = [k for k, rx in DEFECTS.items() if rx.search(text)]
    if PRODUCTION.search(text):
        out.append("production_language")
    return out


def main() -> None:
    """Print status and lint; optionally write the final tables."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    index = json.load(open(f"{ROOT}/index.json"))
    rows, missing, problems = [], [], collections.Counter()
    actions = collections.Counter()
    flags = collections.Counter()
    for fam, split, is_train, _ in sorted(index, key=lambda x: (x[0][0], int(x[0][2:]))):
        packet = json.load(open(f"{ROOT}/packets/{fam}.json"))
        path = f"{ROOT}/work/{fam}/draft.json"
        if not os.path.exists(path):
            missing.append(fam)
            continue
        draft = json.load(open(path))
        fixes = {}
        fix_path = f"{ROOT}/work/{fam}/final.json"
        if os.path.exists(fix_path):
            fixes = {s["sample"]: s for s in json.load(open(fix_path))["samples"]}
        for a in draft.get("policy", []):
            actions[a.get("action", "?")] += 1
        by = {s["sample"]: s for s in draft["samples"]}
        for s in packet["samples"]:
            d = fixes.get(s["sample"]) or by.get(s["sample"])
            if d is None:
                problems[f"{fam}: sample {s['sample']} missing"] += 1
                continue
            for key in ("abstract_revised", "natural_revised"):
                for p in lint(d[key]):
                    if key == "abstract_revised" and p in lint(s["source_prompt"]):
                        continue  # inherited from the bench prompt
                    problems[f"{p}"] += 1
                    print(f"  LINT {fam}/{s['sample']} {key}: {p} | {d[key][:110]}")
            if SETTING.search(d["natural_revised"]):
                print(f"  SETTING? {fam}/{s['sample']}: {d['natural_revised'][:90]}")
            for f in d.get("flags", []):
                flags[f.get("type", "?")] += 1
            rows.append(
                {
                    "family": fam,
                    "sample": s["sample"],
                    "bench_split": split,
                    "is_training_family": is_train,
                    "video": s["video"],
                    "video_sha256": s["video_sha256"],
                    "prompt": d["natural_revised"].strip(),
                    "source_prompt_revised": d["abstract_revised"].strip(),
                    "prompt_original": s["natural_prompt_current"],
                    "source_prompt": s["source_prompt"],
                    "abstract_changed": d["abstract_revised"].strip() != s["source_prompt"],
                    "flags": d.get("flags", []),
                    "review": d.get("review"),
                }
            )
    words = lambda t: len(t.split())  # noqa: E731
    print(f"\nfamilies with a draft: {100 - len(missing)}/100 | samples: {len(rows)}")
    if missing:
        print("missing:", " ".join(missing))
    if rows:
        ch = sum(r["abstract_changed"] for r in rows)
        print(f"abstract prompt changed: {ch}/{len(rows)}")
        for key, base in (("prompt", "prompt_original"), ("source_prompt_revised", "source_prompt")):
            a = sum(words(r[key]) for r in rows) / len(rows)
            b = sum(words(r[base]) for r in rows) / len(rows)
            print(f"mean words {base}: {b:.1f} -> {key}: {a:.1f}")
    print("policy actions:", dict(actions.most_common()))
    print("flags:", dict(flags.most_common()))
    print("lint problems:", dict(problems.most_common()))
    if args.final and not missing:
        os.makedirs(f"{ROOT}/final", exist_ok=True)
        with open(f"{ROOT}/final/prompts.jsonl", "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"wrote {ROOT}/final/prompts.jsonl ({len(rows)} rows)")


if __name__ == "__main__":
    main()
