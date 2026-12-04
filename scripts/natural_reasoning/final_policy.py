"""The per-family policy as it stands after review: the drafter's entries, amended where the reviewer changed the outcome."""

import json

ROOT = "outputs/natural-reasoning-20261007"
# (family, index of the draft policy entry) -> replacement entry, or None to drop it
AMEND = {
    ("O-11", 2): None,  # reviewer restored the source sentence of 00004: nothing in it is covered by a rule
    ("O-12", 2): None,
    ("O-61", 4): None,  # reviewer restored "positions 4 and 7"
    ("O-13", 0): {"action": "REMOVE_RULE", "text": "becoming outline-only (00000-00002)",
                  "why": "It names the end style; replaced by 'changing style'. The rest of the sentence is kept (reviewer's lighter edit).", "precedent": "O-13 training v8"},
    ("O-13", 1): {"action": "REMOVE_RULE", "text": "fill-to-outline conversion (00003, 00004)",
                  "why": "It names the transformation, and the example row does not show it; replaced by 'style change'. The rest of the sentence is kept.", "precedent": "O-13 training v8"},
}
EXTRA = {
    "O-30": [{"action": "FIX_FALSE", "text": "the cluster / nearest-average / end-of-cluster rule sentences (all five clips)",
              "why": "The stated rule gives positions the ground truth does not show in any clip. Replaced by the rule the ground truth follows in all five: the books go into the empty places of the row, left to right in order of increasing height.",
              "precedent": "none (reviewer's fix)"}],
    "G-202": [{"action": "FIX_FALSE", "text": "The wave should flow smoothly from left to right, and (00002, 00003)",
               "why": "The wave does not move in either video; only the markers appear. Removed by the reviewer.", "precedent": "none"}],
    "O-54": [{"action": "FIX_FALSE", "text": "the level slider (00000, 00003, 00004) -> the Value slider / the Speed slider",
              "why": "The abstract frame captions the slider 'Value' or 'Speed'.", "precedent": "none (reviewer's fix)"}],
}


def final_policy(family: str) -> list[dict]:
    """Return the policy entries for a family as they stand after review."""
    draft = json.load(open(f"{ROOT}/work/{family}/draft.json"))["policy"]
    out = []
    for i, entry in enumerate(draft):
        if (family, i) in AMEND:
            if AMEND[(family, i)] is not None:
                out.append(AMEND[(family, i)])
            continue
        out.append(entry)
    return out + EXTRA.get(family, [])
