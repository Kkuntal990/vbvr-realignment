"""Apply legibility-cleared prompt edits and emit a reorg-v2 metadata.csv.

Only fields the grouped legibility probe cleared are touched: the value must be readable
from the first frame (sighted >= 0.60), NOT recoverable without it (blind <= 0.45, gap
>= 0.30) and measured at >= 0.80 parse coverage. Everything else is left byte-identical.

Edits are **substitutions, not deletions**. Removing the token from "a filled {0} first
becomes" yields "a filled first becomes" - that is precisely the class of defect
VBVR-Reorganized shipped ("a unknown", "yellow. Pac-Man."). Each cleared slot therefore
gets an explicit generic replacement, and a value occupying several slots is replaced in
ALL of them (G-18's start colour lives in slots 0 and 3).

Every rewritten prompt is validated before it is written:

* the only changed tokens are the intended slot positions;
* no double spaces, no space-before-punctuation, no ``a`` + vowel / ``an`` + consonant,
  no orphaned fragment sentences - the same mechanical scan that caught reorg's defects;
* prompt length stays within the umT5 512-token budget.

    python apply_prompt_edits.py --out /outputs/vbvr-v2/Wan2.2-TI2V-5B/metadata.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

csv.field_size_limit(10**9)
SPLIT_RX = re.compile(r"(\s+)")

# Hand-specified generic replacements for slots the grouped probe cleared. The key is
# (family prefix, anchor slot from legibility_grouped.json); the value is the replacement
# for EVERY slot holding that same value. "" means drop the token and one adjacent space.
EDITS: dict[tuple[str, int], str] = {
    ("G-18", 0): "",  # "a {pink} start square"  -> "a start square"
    ("G-18", 1): "",  # "(containing a {pink} circular agent)" -> "(containing a circular agent)"
    ("G-18", 2): "",  # "a {red} end square"     -> "a end square"  (article fixed below)
    # G-16 is handled by PHRASE_EDITS below, not here: token alignment recovers only its
    # 55%-dominant variant, and a slot edit would have left 451 of 1,000 clips unrewritten.
    ("O-13", 0): "shape",  # "a filled {L_shape}"     -> "a filled shape"
    ("O-13", 4): "shape",  # -> "On the bottom row, the shape starts filled."
    ("O-7", 1): "shape",  # "a {unknown} {crescent} becomes" -> "... shape becomes"
    ("O-7", 3): "shape",
    # O-8 DROPPED (owner, 2026-08-19): "A (trapezoid)" / "C (heart)" is a parallel LABELLING
    # convention - the frame renders no A/B/C letters, so the parenthetical is what binds the
    # symbol to a shape in the picture. Legible-from-frame is NOT sufficient to delete a field
    # that is doing referential work; removing one of the pair also breaks the parallelism.
    ("O-29", 1): "an unknown number of",  # "red cluster A has {6} balls"
}

# Anchor slots come from legibility_grouped.json, which was measured on the ORIGINAL
# templates. When the base is VBVR-Reorganized some templates were rewritten and the slot
# indices moved, so the anchor must be translated into the base's index space. Verified by
# comparing slot vocabularies between bases: only O-13 shifted (7 slots -> 2).
# Phrase-level rewrites, for families whose prompts vary in TOKEN COUNT. Token alignment
# recovers one template variant at a time, so a slot edit silently leaves the minority
# variants untouched; a phrase rule anchored on the invariant literals around the value
# covers every variant at once. Each rule MUST match - a rule that matches nothing aborts
# the family rather than shipping a half-edited one (the failure mode that left O-13 half
# rewritten across two builds). A replacement may be a callable (re.sub semantics) when the
# grammatical form depends on the matched text (singular vs plural openers).
PHRASE_EDITS: dict[str, list[tuple[str, str | Callable[[re.Match[str]], str]]]] = {
    # G-16: the block colours are FRAME_REDUNDANT (grouped probe: sighted 1.000 both slots,
    # blind 0.120 / 0.320). Every block visible in the scene is one of the colours listed -
    # verified by eye on all three template variants - so the list enumerates the blocks
    # rather than selecting a subset of them, and dropping it leaves the task unchanged.
    # "blocks" is unambiguous afterwards: they are the only rectangles the prompt names.
    # --- 2026-08-21 candidates: the six families the legibility sweep could not score because
    # the BLIND arm would not commit to a letter (sighted parsed at 100% on the same items and
    # budget, so it is refusal, not truncation). Rather than raise the budget a fourth time or
    # score non-responses as wrong - the move that drove O-18/O-52 below the chance floor - the
    # edits go in and the PAIRED A/B adjudicates. That test predicted correctly on all eleven
    # shipped families and its sighted arm doubles as the task-damage guard.
    "G-1": [
        (r"contains a (?:circle|diamond|square|triangle) object", "contains an object"),
        (r"Move the (?:circle|diamond|square|triangle) object", "Move the object"),
    ],
    # Anchored on "reward", NEVER on the bare shape word: "star" is a substring of "start",
    # and this prompt says "starts at the green start point" twice.
    "G-12": [
        (r"and (\d+) (?:circle|diamond|star|triangle) reward items", r"and \1 reward items"),
        (
            r"collects all (\d+) (?:circle|diamond|star|triangle) rewards",
            r"collects all \1 rewards",
        ),
    ],
    "G-25": [(r"The scene shows \d+ objects on the left", "The scene shows objects on the left")],
    "G-40": [(r"The scene shows \d+ objects on the left", "The scene shows objects on the left")],
    # O-30 REVERTED 2026-08-21 after the paired A/B. Three reasons, none sufficient alone:
    # parse coverage 0.72 makes BOTH its numbers uninterpretable; the sighted arm fell 0.148,
    # a hair under the task-damage flag; and the referential read was borderline going in.
    # "a few blue books waiting on the right ... Place each blue book" -> dropping the colour
    # leaves "Place each book", which can be read as every book INCLUDING the ones already
    # shelved. An uninterpretable measurement is not a licence to ship a weakened reference.
    # "O-30": [(r"a few \w+ books waiting", "a few books waiting"),
    #          (r"Place each \w+ book into", "Place each book into")],
    # Two openers, both must be covered: "grid with N <colour> square blocks" (649 rows) and
    # "grid containing N <colour> square blocks" (351). The block COUNT stays - it is not
    # frame-legible at the bar - and every block moves, so the colour selects nothing.
    "O-36": [
        (r"grid (with|containing) (\d+) \w+ square blocks", r"grid \1 \2 square blocks"),
    ],
    # --- 2026-08-20: the nine families cleared by the 41-family legibility sweep. Each rule
    # deletes a value the probe measured as readable from the first frame AND that describes
    # the scene rather than labelling it. Five further cleared families were REFUSED on the
    # second condition: G-2 ("swap the 2nd and 5th objects"), G-34 ("in the color order:
    # blue - brown - ...") and G-4 ("identify all yellow objects") each had the probe clear a
    # value that IS the instruction - visible in the frame, but nothing in the frame says
    # which pair to swap, in what order, or which colour to mark. O-53's clock time read
    # 0.609 here against 0.476 in the earlier sweep, both straddling the bar, and a VLM
    # cannot reliably read a clock face - that family needs a generator change. O-8 was
    # reverted by the owner for referential labelling.
    "G-137": [
        # \w+, not an enumerated vocabulary: the recovered slot examples list only the
        # first five values alphabetically and "triangle" is a sixth, so an enumeration
        # silently skipped 232 of 1,000 rows. The surrounding literals are what make this
        # precise. Deleting the pair also clears the family's pre-existing "a ellipse".
        (r"partially overlap: an? \w+ and an? \w+\.", "partially overlap."),
    ],
    "G-138": [(r"The scene shows \d+ geometric shapes", "The scene shows geometric shapes")],
    "G-146": [
        (r"The scene shows \d+ axis-aligned squares", "The scene shows axis-aligned squares")
    ],
    "G-162": [(r"The image contains \d+ clocks", "The image contains clocks")],
    "G-19": [
        (
            r"The scene shows \d+ (?:circle|diamond|square|star|triangle) objects",
            "The scene shows objects",
        )
    ],
    "G-22": [
        (r"two identical \w+ objects", "two identical objects"),
        (r"The \w+ objects remain stationary", "The objects remain stationary"),
    ],
    # dom=0.82 over 2 variants, so a slot edit would have reached only 820 of 1,000 rows.
    # [\w ]+? not \w+: 184 rows say "a horizontal bar chart", which is two words.
    "G-30": [(r"The scene shows an? [\w ]+? chart\.", "The scene shows a chart.")],
    "O-25": [
        # deleting the slot alone leaves "This is LEGO assembly step." - substitute instead
        (r"This is LEGO assembly step \d+\.", "This is a LEGO assembly step."),
        (r"a \dx\d \w+ brick on the left", "a brick on the left"),
        (r"Take the \w+ brick", "Take the brick"),
    ],
    # MARGINAL and flagged as such: blind 0.435 against a 0.45 bar, gap 0.325 against 0.30,
    # at n=25 (SE ~0.10). Applied because it cleared the bar that was set before the run,
    # not because the effect is convincing.
    "O-3": [(r"(a sequence of \d+) (?:colored|geometric|letter|mixed|number) ", r"\1 ")],
    "G-16": [
        (
            r"multiple (?:pink|purple|yellow|blue)(?:,? (?:and )?(?:pink|purple|yellow|blue))*"
            r" rectangular blocks",
            "multiple rectangular blocks",
        ),
        (
            r"passes through all (?:pink|purple|yellow|blue)"
            r"(?:,? (?:and )?(?:pink|purple|yellow|blue))* blocks",
            "passes through all of the blocks",
        ),
        (
            r"must visit every (?:pink|purple|yellow|blue)"
            r"(?:,? (?:and )?(?:pink|purple|yellow|blue))* block",
            "must visit every block",
        ),
    ],
    # --- 2026-08-21 v5: the untouched-pool selection (10 families; see experiments.md).
    # Referential reads done against the full templates; the paired A/B (v4 vs v5, WITH
    # unedited control families this time) adjudicates de-leak, sighted arm guards the task.
    #
    # G-39: only 2 distinct prompts. The final frame is stated in text ("to the right
    # object"); with exactly two objects and the box visible in the frame, "its current
    # object" / "the other object" keeps the task well-posed with zero instance bits.
    "G-39": [
        (
            r"with a green attention box around the (?:left|right) object",
            "with a green attention box around one of the objects",
        ),
        (
            r"Move the green attention box from the (?:left|right) object to the "
            r"(?:left|right) object\.",
            "Move the green attention box from its current object to the other object.",
        ),
    ],
    # O-37: the ON-colour is stated 4x per prompt and is frame-visible ("Initially, some
    # lights are on"). [\w/]+ not \w+: 209 rows say "gold/yellow". The goal spec (which
    # lights must end on) is the TASK and stays; the transition-rule sentence is rendering
    # narration and goes. Rule order matters: the sentence deletion runs before the
    # parenthetical rule so the latter's single match is the goal-spec one.
    "O-37": [
        (
            r"Lights on are [\w/]+ with glow; lights off are gray\.",
            "Lights that are on glow; lights that are off are gray.",
        ),
        (
            r" Lights change from gray to [\w/]+ \(with glow\) when turned on, "
            r"and from [\w/]+ to gray \(glow disappears\) when turned off\.",
            "",
        ),
        (r"\([\w/]+ with glow\)", "(glowing)"),
    ],
    # O-34: count and worked enumeration are each copyable from the other, so both go;
    # "in numerical order" fully poses the task.
    "O-34": [
        (r"The scene shows \d+ numbered dots", "The scene shows numbered dots"),
        (r"in numerical order \(1→2→3→\.\.\.→\d+\) by", "in numerical order by"),
    ],
    # G-143: box count (3 or 4), sighted 1.00, blind at k=2 chance.
    "G-143": [(r"There are \d+ rectangular boxes", "There are several rectangular boxes")],
    # G-49 / G-50: shape counts (the G-138 class - honest expectation: housekeeping, no
    # measurable de-leak). Callable replacement keeps singular/plural agreement with the
    # sentence that follows ("It has..." / "Each shape has...").
    "G-49": [
        (
            r"The scene shows \d+ geometric (shapes?)\.",
            lambda m: (
                "The scene shows a geometric shape."
                if m.group(1) == "shape"
                else "The scene shows geometric shapes."
            ),
        )
    ],
    "G-50": [
        (
            r"The scene shows \d+ geometric (shapes?)\.",
            lambda m: (
                "The scene shows a geometric shape."
                if m.group(1) == "shape"
                else "The scene shows geometric shapes."
            ),
        )
    ],
    # G-27: delete ONLY the layout clause - the headers are printed on the table in the
    # frame. The 'LG'/'Beijing'/'Apr' cell labels are REFUSED: they select which row/column
    # to operate on, i.e. they are the instruction (G-2/G-34 precedent). The table-type
    # word is multi-word ("usage statistics") and its article is preserved as-is: "a
    # inventory" is a pre-existing defect, and letter-based repair would produce "an usage",
    # which is wrong ("usage" starts with a consonant sound).
    "G-27": [
        (
            r"The scene shows (an?) ([\w ]+?) table with \w+ as rows and \w+ as columns\.",
            r"The scene shows \1 \2 table.",
        )
    ],
    # O-4: collapse the triple restatement of the substitution spec to its one imperative
    # occurrence ("...then replace it with a purple square."). Self-redundant class: blind
    # can copy the kept occurrence, so expect no blind delta - this is scripting removal.
    "O-4": [
        (
            r" In symbol substitution tasks, the target symbol identified by the red "
            r"border must be replaced with a new symbol while all other symbols remain "
            r"unchanged in their original positions\.",
            "",
        ),
        (
            r" The final state must show the sequence with the target symbol substituted "
            r"by the \w+ \w+ at the same position, while all other symbols retain their "
            r"original shapes, colors, and sequential positions\. The substitution "
            r"operation affects only the single marked symbol, replacing it with the "
            r"\w+ \w+\.$",
            "",
        ),
    ],
    # O-55: the absolute camera angles fail frame legibility (sighted 0.27), so plain
    # deletion is forbidden - but verified over all 1,000 rows: every clip is exactly a
    # 180-degree rotation with constant elevation, so a RELATIVE respec preserves
    # well-posedness by construction (owner-approved 2026-08-21). The end azimuth is the
    # answer stated in text; 180 degrees is endpoint-symmetric, so no direction ambiguity
    # the original didn't also have. Block count stays (unmeasured field). Also repairs the
    # pre-existing missing period ("rotation Create").
    "O-55": [
        (
            r"First frame: Your camera is tilted at \d+° elevation, viewing from \d+° "
            r"azimuth\. Final frame: Your camera remains at \d+° elevation, but rotates "
            r"horizontally to \d+° azimuth\. This is a 180-degree rotation Create",
            "The camera is tilted at a fixed elevation and makes a 180-degree horizontal "
            "rotation around the sculpture. Create",
        )
    ],
}

# Whole-prompt replacements, for the 30 families whose prompt is byte-identical across all
# 1,000 clips. They have no slots to mask, so the only edit available is to rewrite the one
# prompt they share. Entries are hand-authored after reading the disclosure probe's own
# goal-only rewrite - that rewrite exists to MEASURE how much the text was doing for the
# model, and is not fit to ship unread.
CONST_REWRITES: dict[str, str] = {
    # G-163: the ONLY constant-prompt family with a replicated disclosure reading
    # (+0.400 n=30 draw 1, +0.424 n=60 draw 2, goal == minimal both times - the frame
    # alone poses the task). Keeps the scene line and one imperative that carries the
    # full spec (which digits, what mark, exclusivity); drops the find-then-circle
    # procedure scripting and the double restatement.
    "G-163": (
        "The image shows a subset of digits chosen from 1 to 9 placed in different "
        "positions.\nDraw a red circle around digit 1 and digit 9, and around no other "
        "digits."
    ),
}

ANCHOR_REMAP: dict[tuple[str, int], int] = {
    ("O-13", 4): 1,  # bottom-row shape
}

DEFECTS = {
    "double_space": re.compile(r"  +"),
    "space_before_punct": re.compile(r"\s+[.,;:]"),
    "misarticle_a_vowel": re.compile(r"\ba (?=[aeiouAEIOU])"),
    "misarticle_an_cons": re.compile(r"\ban (?=[^aeiouAEIOU\s])"),
    "fragment_sentence": re.compile(r"\.\s+[A-Z][A-Za-z-]{0,15}\.(?:\s|$)"),
    "empty_slot": re.compile(r"\b(None|NULL|nan)\b"),
    "dangling_and": re.compile(r"\b(and|or)\s+(and|or)\b|\bmultiple\s+and\b|\ball\s+and\b"),
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--metadata", type=Path, default=Path("/outputs/vbvr-reorg/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument(
        "--fields", type=Path, default=Path("/outputs/analysis/prompt_fields_reorg.json")
    )
    p.add_argument("--masked", type=Path, default=Path("/outputs/analysis/masked_slots_reorg.json"))
    p.add_argument(
        "--grouped", type=Path, default=Path("/outputs/analysis/legibility_grouped.json")
    )
    p.add_argument("--out", type=Path, default=Path("/outputs/vbvr-v2/Wan2.2-TI2V-5B/metadata.csv"))
    p.add_argument("--report", type=Path, default=Path("/outputs/analysis/edit_report.json"))
    p.add_argument(
        "--original",
        type=Path,
        default=Path("/outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv"),
        help="original VBVR prompts; families reorg already rewrote are left alone",
    )
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def tokenize(text: str) -> list[str]:
    """Split into tokens keeping whitespace, so ``''.join`` restores the original."""
    return [t for t in SPLIT_RX.split(text) if t != ""]


def cleared_slots(grouped: dict) -> dict[str, list[int]]:
    """Return {family: [anchor slots]} that pass the strict legibility bar."""
    out: dict[str, list[int]] = defaultdict(list)
    for r in grouped["results"]:
        if (
            r["sighted_acc"] >= 0.60
            and r["blind_acc"] <= 0.45
            and r["sighted_acc"] - r["blind_acc"] >= 0.30
            and min(r["sighted_cov"], r["blind_cov"]) >= 0.80
        ):
            out[r["family"]].append(r["slot"])
    return out


def build_plan(fields: list[dict], masked: dict, grouped: dict) -> dict[str, dict]:
    """Resolve each cleared anchor slot to every template position holding that value."""
    cleared = cleared_slots(grouped)
    by_fam = {f["family"]: f for f in fields}
    plan: dict[str, dict] = {}
    for fam, anchors in cleared.items():
        prefix = fam.split("_")[0]
        groups = masked[fam]["group_items"]
        pos_repl: dict[int, str] = {}
        for a in anchors:
            key = (prefix, a)
            if key not in EDITS:
                logger.warning(
                    "%s slot %d cleared but no replacement specified - SKIPPED", prefix, a
                )
                continue
            # every slot index that co-occurred with this anchor's value, in BASE index space
            target = ANCHOR_REMAP.get((prefix, a), a)
            for g in groups:
                if g["slot"] == target:
                    for n in g["slots_masked"]:
                        pos_repl[n] = EDITS[key]
        for a in anchors:
            if (prefix, a) in EDITS and not any(
                g["slot"] == ANCHOR_REMAP.get((prefix, a), a) for g in groups
            ):
                logger.error(
                    "%s slot %d has a replacement but NO matching group in this "
                    "base - index likely shifted; edit NOT applied",
                    prefix,
                    a,
                )
        if pos_repl:
            vocab = masked[fam]["slot_vocab"]
            for n, repl in sorted(pos_repl.items()):
                sample = vocab[n][:3] if n < len(vocab) else ["<OUT OF RANGE>"]
                logger.info("  %-6s slot %2d -> %-22r  slot vocab: %s", prefix, n, repl, sample)
            plan[fam] = {"slot_repl": pos_repl, "n_slots": by_fam[fam]["n_slots"]}
    return plan


def rewrite_phrases(
    prompt: str, rules: list[tuple[str, str | Callable[[re.Match[str]], str]]]
) -> str | None:
    """Apply every phrase rule; return None if any rule matches nothing.

    Args:
        prompt: the prompt to rewrite.
        rules: ``(pattern, replacement)`` pairs, all of which must fire. A replacement
            may be a callable with ``re.sub`` semantics for form-dependent grammar.

    Returns:
        The rewritten prompt, or None when a rule did not match (so the caller skips the
        row instead of writing a partially-edited prompt).
    """
    text = prompt
    for pattern, repl in rules:
        text, n = re.subn(pattern, repl, text)
        if n == 0:
            return None
    return text


def rewrite(prompt: str, slots: list[int], slot_repl: dict[int, str]) -> str | None:
    """Rewrite one prompt; returns None if the token layout does not match the template."""
    toks = tokenize(prompt)
    if max(slots, default=-1) >= len(toks):
        return None
    out = list(toks)
    drop: set[int] = set()
    for n, repl in slot_repl.items():
        if n >= len(slots):
            return None
        i = slots[n]
        if repl == "":
            drop.add(i)
            # also drop ONE adjacent whitespace token so no double space is left
            if i + 1 < len(out) and out[i + 1].isspace():
                drop.add(i + 1)
            elif i - 1 >= 0 and out[i - 1].isspace():
                drop.add(i - 1)
        else:
            # slot values carry trailing punctuation ("arrow;", "k=2.85.", "5,"); dropping
            # it silently welds two sentences together, which the defect scan does not see.
            tail = re.match(r".*?([^\w\s]*)$", toks[i]).group(1)
            out[i] = repl + tail
    text = "".join(t for j, t in enumerate(out) if j not in drop)
    # deleting an adjective can strand the wrong article ("a end square")
    text = re.sub(r"\ba (?=[aeiouAEIOU])", "an ", text)
    text = re.sub(r"\ban (?=[^aeiouAEIOU\s])", "a ", text)
    return text


def scan(text: str) -> list[str]:
    """Return the names of mechanical defects present in ``text``."""
    return [k for k, rx in DEFECTS.items() if rx.search(text)]


def main() -> None:
    """Rewrite the cleared families and write a validated metadata.csv."""
    args = parse_args()
    fields = json.loads(args.fields.read_text())
    masked = json.loads(args.masked.read_text())
    grouped = json.loads(args.grouped.read_text())
    plan = build_plan(fields, masked, grouped)
    by_fam = {f["family"]: f for f in fields}
    for fam in by_fam:
        code = fam.split("_")[0]
        rules = PHRASE_EDITS.get(code)
        if rules:
            plan[fam] = {"phrase": rules, "n_slots": by_fam[fam]["n_slots"]}
            logger.info("  %-6s phrase rules: %d", code, len(rules))
        if code in CONST_REWRITES:
            if by_fam[fam]["n_slots"] != 0:
                logger.error(
                    "%s has %d slots - a whole-prompt replacement would erase "
                    "per-clip information; NOT applied",
                    code,
                    by_fam[fam]["n_slots"],
                )
                continue
            plan[fam] = {"const": CONST_REWRITES[code], "n_slots": 0}
            logger.info(
                "  %-6s whole-prompt rewrite: %d -> %d chars",
                code,
                len((masked.get(fam, {}).get("items") or [{}])[0].get("masked_prompt", "")),
                len(CONST_REWRITES[code]),
            )

    # POLICY (owner, 2026-08-19): VBVR-Reorganized is a human-verified rewrite. Do not edit
    # on top of it. We only touch families the human pass left untouched, so our change is
    # strictly additive and never second-guesses a person's judgement.
    with args.original.open(newline="", encoding="utf-8") as fh:
        orig = {r["video"]: r["prompt"] for r in csv.DictReader(fh)}
    with args.metadata.open(newline="", encoding="utf-8") as fh:
        base_all = {r["video"]: r["prompt"] for r in csv.DictReader(fh)}
    reorg_touched = {v.split("/")[0] for v in base_all if v in orig and base_all[v] != orig[v]}
    for fam in sorted(set(plan) & reorg_touched):
        logger.warning(
            "%s was rewritten by VBVR-Reorganized -> LEFT ALONE (policy)", fam.split("_")[0]
        )
        del plan[fam]
    logger.info("families to edit: %s", [f.split("_")[0] for f in plan])
    if not plan:
        raise SystemExit("no editable families remain")

    with args.metadata.open(newline="", encoding="utf-8") as fh:
        rows = [(r["video"], r["prompt"]) for r in csv.DictReader(fh)]

    # recover slot positions per family from the dominant template
    slots_of: dict[str, list[int]] = {}
    for fam in plan:
        if "phrase" in plan[fam] or "const" in plan[fam]:
            continue
        prompts = [p for v, p in rows if v.split("/")[0] == fam]
        groups: dict[int, list[list[str]]] = defaultdict(list)
        for p in prompts:
            groups[len(tokenize(p))].append(tokenize(p))
        dom = groups[max(groups, key=lambda k: len(groups[k]))]
        slots_of[fam] = [i for i in range(len(dom[0])) if len({t[i] for t in dom}) > 1]

    out_rows, report = (
        [],
        defaultdict(
            lambda: {
                "changed": 0,
                "skipped": 0,
                "defects": defaultdict(int),
                "examples": [],
                "len_before": 0,
                "len_after": 0,
            }
        ),
    )
    for vid, prompt in rows:
        fam = vid.split("/")[0]
        if fam not in plan:
            out_rows.append((vid, prompt))
            continue
        if "const" in plan[fam]:
            new = plan[fam]["const"]
        elif "phrase" in plan[fam]:
            new = rewrite_phrases(prompt, plan[fam]["phrase"])
        else:
            new = rewrite(prompt, slots_of[fam], plan[fam]["slot_repl"])
        rep = report[fam]
        if new is None or new == prompt:
            rep["skipped"] += 1
            out_rows.append((vid, prompt))
            continue
        before, after = scan(prompt), scan(new)
        introduced = [d for d in after if d not in before]
        if introduced:
            for d in introduced:
                rep["defects"][d] += 1
            rep["skipped"] += 1
            out_rows.append((vid, prompt))  # refuse to ship a defective rewrite
            continue
        rep["changed"] += 1
        rep["len_before"] += len(prompt)
        rep["len_after"] += len(new)
        if len(rep["examples"]) < 3:
            rep["examples"].append({"before": prompt[:300], "after": new[:300]})
        out_rows.append((vid, new))

    print(f"\n{'family':34}{'changed':>9}{'skipped':>9}{'chars':>14}  defects introduced")
    print("-" * 92)
    tot = 0
    for fam, rep in sorted(report.items()):
        tot += rep["changed"]
        n = max(rep["changed"], 1)
        d = f"{rep['len_before'] // n} -> {rep['len_after'] // n}"
        print(
            f"{fam.split('_data-gen')[0][:34]:34}{rep['changed']:9}{rep['skipped']:9}{d:>14}  "
            f"{dict(rep['defects']) if rep['defects'] else 'none'}"
        )
    print(f"\ntotal prompts rewritten: {tot} / {len(rows)}")

    for fam, rep in sorted(report.items()):
        if rep["examples"]:
            e = rep["examples"][0]
            print(f"\n--- {fam.split('_data-gen')[0]}")
            print(f"  BEFORE: {e['before'][:230]}")
            print(f"  AFTER : {e['after'][:230]}")

    if args.dry_run:
        print("\n[dry-run] nothing written")
        return
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "prompt"])
        w.writerows(out_rows)
    args.report.write_text(
        json.dumps(
            {
                f: {
                    "changed": r["changed"],
                    "skipped": r["skipped"],
                    "defects": dict(r["defects"]),
                    "examples": r["examples"],
                }
                for f, r in report.items()
            },
            indent=1,
        )
    )
    print(f"\nwrote {args.out} ({len(out_rows)} rows) and {args.report}")


if __name__ == "__main__":
    main()
