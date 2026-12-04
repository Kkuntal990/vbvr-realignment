"""Merge drafts, reviewer fixes and the adjudicator's overrides into work/<FAMILY>/final.json.

Order of precedence per clip: overrides.json (adjudicator) > the reviewer's *_fixed text on a
REVISE verdict > the draft. Every clip records where its text came from.

    uv run python outputs/natural-reasoning-20261007/scripts/apply_reviews.py
"""

import collections
import json
import os

ROOT = "outputs/natural-reasoning-20261007"
STALE_TWIN_FLAGS = {"G-134", "G-218"}  # drafted before ruling 10; handle-only flags


def fix_flags(fam: str, sample: str, flags: list[dict]) -> list[dict]:
    """Bring a clip's flags in line with the reviewer's fix (the fix changed what is true)."""
    if fam == "G-206":  # both twins now say "red"
        return [f for f in flags if f.get("type") != "twin_differs"]
    if fam == "O-61" and sample == "00000":  # the source's "4 and 7" was restored
        kept = [f for f in flags if f.get("type") != "source_false"]
        kept.append({"type": "kept_when_unsure", "detail": "Positions 4 and 7 are true of where each symbol is inserted (insertions applied one after the other, counted in the row as it then stands); the last frame closes the row to six places, where the second new symbol sits 6th."})
        return kept
    if fam == "G-217" and sample == "00000":  # a render defect, not an ambiguity of wording
        return [dict(f, type="render_issue") if f.get("type") == "ambiguous_unfixed" else f for f in flags]
    return flags


def main() -> None:
    """Write final.json for every family and print a tally."""
    index = json.load(open(f"{ROOT}/index.json"))
    over_path = f"{ROOT}/overrides.json"
    overrides = json.load(open(over_path)) if os.path.exists(over_path) else {}
    tally = collections.Counter()
    missing_review = []
    for fam, *_ in index:
        draft = json.load(open(f"{ROOT}/work/{fam}/draft.json"))
        rpath = f"{ROOT}/work/{fam}/review.json"
        review = json.load(open(rpath)) if os.path.exists(rpath) else None
        if review is None:
            missing_review.append(fam)
        rby = {s["sample"]: s for s in (review or {}).get("samples", [])}
        out = []
        for s in draft["samples"]:
            r = rby.get(s["sample"], {})
            item = {
                "sample": s["sample"],
                "abstract_revised": s["abstract_revised"].strip(),
                "natural_revised": s["natural_revised"].strip(),
                "flags": [f for f in s.get("flags", []) if not (fam in STALE_TWIN_FLAGS and f.get("type") == "twin_differs")],
                "review": {"verdict": r.get("verdict", "NOT_REVIEWED"), "issues": r.get("issues", []), "text_from": "draft"},
            }
            if r.get("verdict") == "REVISE":
                changed = False
                for key, fixed in (("abstract_revised", "abstract_fixed"), ("natural_revised", "natural_fixed")):
                    if r.get(fixed) and r[fixed].strip() != item[key]:
                        item[key] = r[fixed].strip()
                        changed = True
                item["review"]["text_from"] = "reviewer" if changed else "draft"
                tally["reviewer_fix_applied" if changed else "revise_without_text"] += 1
            ov = overrides.get(fam, {}).get(s["sample"])
            if ov:
                for key in ("abstract_revised", "natural_revised"):
                    if key in ov:
                        item[key] = ov[key].strip()
                item["review"]["text_from"] = "adjudicator"
                item["review"]["adjudication"] = ov.get("note", "")
                tally["override_applied"] += 1
            item["flags"] = fix_flags(fam, s["sample"], item["flags"])
            tally[item["review"]["verdict"]] += 1
            out.append(item)
        json.dump({"family": fam, "family_note": (review or {}).get("family_note"), "samples": out},
                  open(f"{ROOT}/work/{fam}/final.json", "w"), indent=1, ensure_ascii=False)
    print(dict(tally))
    if missing_review:
        print("no review yet:", " ".join(sorted(missing_review)))


if __name__ == "__main__":
    main()
