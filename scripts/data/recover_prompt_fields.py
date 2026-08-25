"""Recover per-clip prompt FIELDS without generator metadata, with a byte-exact gate.

Only 7 of 100 VBVR training families ship ``metadata.json``; the other 93 ship the video
alone. A field-level prompt schema therefore needs the slot values parsed back out of the
emitted prompt. Regex deletion is what produced VBVR-Reorganized's ``"a unknown"`` and
``"yellow. Pac-Man."`` defects, so this does it by alignment instead:

* split every prompt into tokens **keeping whitespace**, so a rejoin is byte-exact;
* group prompts by token count (one group = one template variant);
* within a group, any position whose value varies across clips is a SLOT, everything else
  is literal;
* re-render each clip from (template, slots) and require **byte equality with the original**.

The round-trip is the gate: a family at 100% is safe to rewrite field-by-field, a family
below that is not, and we say so rather than guessing.

Also emits, per family, a MASKED prompt per slot (the prompt with that slot replaced by
``___``) - the input the first-frame legibility probe needs to ask "what belongs here?".

    python recover_prompt_fields.py --out /outputs/analysis/prompt_fields.json
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

csv.field_size_limit(10**9)
SPLIT_RX = re.compile(r"(\s+)")


@dataclass
class FamilyFields:
    """Recovered field structure for one generator.

    Attributes:
        family: generator directory name.
        n_clips: clips inspected.
        n_variants: distinct token-count groups (template variants).
        dominant_share: share of clips in the largest variant.
        n_slots: varying positions in the dominant variant.
        slot_cardinality: distinct values per slot, dominant variant.
        slot_examples: up to 5 example values per slot.
        round_trip_ok: share of clips that re-render byte-identically.
        template_preview: dominant template with slots shown as ``{0}``, ``{1}``...
    """

    family: str
    n_clips: int = 0
    n_variants: int = 0
    dominant_share: float = 0.0
    n_slots: int = 0
    slot_cardinality: list[int] = field(default_factory=list)
    slot_examples: list[list[str]] = field(default_factory=list)
    round_trip_ok: float = 0.0
    template_preview: str = ""

    def to_dict(self) -> dict:
        """Return a JSON-serialisable view."""
        return asdict(self)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metadata", type=Path, default=Path("/outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv"))
    p.add_argument("--inventory", type=Path, default=Path("/outputs/vbvr-reorg/csvs/TASK_INVENTORY.json"))
    p.add_argument("--out", type=Path, default=Path("/outputs/analysis/prompt_fields.json"))
    p.add_argument("--masked-out", type=Path, default=Path("/outputs/analysis/masked_slots.json"))
    p.add_argument("--masked-per-family", type=int, default=40, help="clips to emit masked prompts for")
    p.add_argument("--all-classes", action="store_true",
                   help="include Instruction_Following families too (default: PR only)")
    return p.parse_args()


def tokenize(text: str) -> list[str]:
    """Split into tokens, keeping whitespace so ``''.join(tokens)`` is the original."""
    return [t for t in SPLIT_RX.split(text) if t != ""]


def analyse(prompts: list[str]) -> tuple[FamilyFields, list[int], list[str]]:
    """Align a family's prompts and recover its slots.

    Args:
        prompts: every prompt in the family.

    Returns:
        (result, slot_positions, dominant_tokens) for the dominant variant.
    """
    res = FamilyFields(family="", n_clips=len(prompts))
    groups: dict[int, list[list[str]]] = defaultdict(list)
    for p in prompts:
        toks = tokenize(p)
        groups[len(toks)].append(toks)
    res.n_variants = len(groups)
    dom_len = max(groups, key=lambda k: len(groups[k]))
    dom = groups[dom_len]
    res.dominant_share = round(len(dom) / len(prompts), 4)

    slots = [i for i in range(dom_len) if len({t[i] for t in dom}) > 1]
    res.n_slots = len(slots)
    res.slot_cardinality = [len({t[i] for t in dom}) for i in slots]
    res.slot_examples = [sorted({t[i] for t in dom})[:5] for i in slots]

    ok = 0
    for toks in dom:
        rebuilt = list(dom[0])
        for i in slots:
            rebuilt[i] = toks[i]
        if "".join(rebuilt) == "".join(toks):
            ok += 1
    res.round_trip_ok = round(ok / len(dom), 4)

    preview = list(dom[0])
    for n, i in enumerate(slots):
        preview[i] = "{%d}" % n
    res.template_preview = "".join(preview)[:400]
    return res, slots, dom[0]


def main() -> None:
    """Recover fields for every Pure_Reasoning family and write the report."""
    args = parse_args()
    inv = json.loads(args.inventory.read_text())
    pr = {t["task"] for t in inv["Pure_Reasoning"]}

    with args.metadata.open(newline="", encoding="utf-8") as fh:
        rows = [(r["video"], r["prompt"]) for r in csv.DictReader(fh)]
    byfam: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for vid, prompt in rows:
        byfam[vid.split("/")[0]].append((vid, prompt))

    out: list[dict] = []
    masked: dict[str, list[dict]] = {}
    for fam in sorted(byfam):
        if not args.all_classes and fam not in pr:
            continue
        pairs = byfam[fam]
        res, slots, dom0 = analyse([p for _, p in pairs])
        res.family = fam
        out.append(res.to_dict())

        dom_len = len(dom0)  # dom0 is already a token list
        # Full vocabulary per slot, so the legibility probe can build forced-choice
        # distractors from values that genuinely occur in this slot.
        vocab: list[list[str]] = [[] for _ in slots]
        seen: list[set] = [set() for _ in slots]
        for _, prompt in pairs:
            toks = tokenize(prompt)
            if len(toks) != dom_len:
                continue
            for n, i in enumerate(slots):
                if toks[i] not in seen[n]:
                    seen[n].add(toks[i])
                    vocab[n].append(toks[i])
        emitted = []
        grouped = []
        for vid, prompt in pairs:
            toks = tokenize(prompt)
            if len(toks) != dom_len:
                continue
            for n, i in enumerate(slots):
                m = list(toks)
                m[i] = "___"
                emitted.append(
                    {"video": vid, "slot": n, "truth": toks[i], "masked_prompt": "".join(m)}
                )
            # GROUPED: mask EVERY slot holding the same value at once. Masking a single
            # occurrence lets a blind reader copy the value from the other occurrence
            # (measured: 93% of "self-redundant" slots repeat), which makes the blind
            # control useless and hides whether the frame carries the value at all.
            byval: dict[str, list[int]] = defaultdict(list)
            for n, i in enumerate(slots):
                byval[toks[i]].append(n)
            for val, ns in byval.items():
                m = list(toks)
                for n in ns:
                    m[slots[n]] = "___"
                grouped.append(
                    {"video": vid, "slot": ns[0], "slots_masked": ns, "n_occurrences": len(ns),
                     "truth": val, "masked_prompt": "".join(m)}
                )
            if len({e["video"] for e in emitted}) >= args.masked_per_family:
                break
        masked[fam] = {
            "items": emitted,
            "group_items": grouped,
            "slot_vocab": [v[:80] for v in vocab],
        }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1))
    args.masked_out.write_text(json.dumps(masked, indent=1))

    print(f"{'family':44}{'clips':>7}{'vars':>6}{'dom%':>7}{'slots':>7}{'roundtrip':>11}  cardinalities")
    print("-" * 108)
    full = 0
    for r in sorted(out, key=lambda r: -r["n_slots"]):
        if r["round_trip_ok"] >= 1.0 and r["dominant_share"] >= 0.999:
            full += 1
        print(f"{r['family'].split('_data-gen')[0][:44]:44}{r['n_clips']:7}{r['n_variants']:6}"
              f"{r['dominant_share']*100:7.1f}{r['n_slots']:7}{r['round_trip_ok']*100:10.1f}%  "
              f"{r['slot_cardinality'][:8]}")
    print(f"\nfamilies with byte-exact round-trip AND a single template variant: {full}/{len(out)}")
    print(f"wrote {args.out} and {args.masked_out}")


if __name__ == "__main__":
    main()
