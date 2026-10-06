"""Apply the 2026-09-08 owner-review prompt edits to the v5 snapshot and emit v6.

The review (``outputs/v6/review.md``) asks for 30 family-level edits: 14 fixes to
families already revised (Part A) and 16 new trims of families nobody had touched
(Part B). Each edit is expressed as ordered regex phrase rules in one JSON file per
family under ``--rules-dir``; this script applies them to the v5 ``metadata.csv`` and
refuses to ship a family whose rules do not behave.

Rule file schema (``<family>.json``)::

    {
      "family": "G-131_select_next_figure_increasing_size_sequence_data-generator",
      "item": "A1",
      "rules": [
        {"pattern": "Circle the correct option\\\\.$",
         "replacement": "Circle the correct option with a red circle and show the full
                         process step by step.",
         "note": "restore red + process clause",
         "applies_to_all_rows": true}
      ],
      "must_be_absent_after": ["regex", ...],
      "must_be_present_after": ["regex", ...],
      "ordinal_fix": false,
      "allow_unchanged_rows": false,  # true: untouched rows are not a refusal (hygiene)
      "accept_defects": []            # defect names the scan may newly report for this family
    }                                 # (O-10: its own "A:B :: C:?" notation trips the scan)

A rule may carry ``"orig_pattern"``: a regex run against the ORIGINAL VBVR prompt of the
same row; its group 1 is substituted for the literal ``{orig1}`` in ``replacement``
(how O-3 recovers "letter"/"digit" that v5 had deleted). A rule may carry
``"only_videos_file"``: a JSON list of video paths next to the rule file; the rule is then
applied to those rows only (how G-19 corrects the 503 clips whose ground truth is a row,
not a column - a fact held in the generator parameters, not in the prompt text). A rule with
``applies_to_all_rows: true`` must fire on every row of the family or the family is
refused; one with ``false`` may skip rows, but every row must still be changed by the
rule set as a whole.

Per-family refusal conditions (nothing is written for a refused family; the report says
why): a must-match rule missed a row; a row came out byte-identical; a
``must_be_absent_after`` regex still matches; a ``must_be_present_after`` regex does not;
a mechanical defect (double space, space before punctuation, ``a``/``an`` misuse,
fragment sentence, dangling conjunction) appeared that was not already in the input.

    uv run python scripts/data/apply_review_edits_v6.py --check G-131   # one family, no write
    uv run python scripts/data/apply_review_edits_v6.py \\
        --out outputs/v6/metadata.csv --report outputs/v6/edit_report_v6.json
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
csv.field_size_limit(10**9)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_BASE = REPO / "outputs/vbvr-v5/metadata.csv"
DEFAULT_ORIG = REPO / "outputs/vbvr-orig/prompts.csv"
DEFAULT_RULES = REPO / "scripts/data/review_edits_v6"

# Words that legitimately take "a" despite a leading vowel letter / "an" despite a consonant.
_A_VOWEL_OK = r"(?!uni|use|usu|eu|one\b|u-)"
_AN_CONS_OK = r"(?!hour|honest|heir)"
DEFECTS = {
    "double_space": re.compile(r"[^\S\n]{2,}"),
    "space_before_punct": re.compile(r"\s+[.,;:!?]"),
    "misarticle_a_vowel": re.compile(r"\ba " + _A_VOWEL_OK + r"(?=[aeiouAEIOU])"),
    "misarticle_an_cons": re.compile(r"\ban " + _AN_CONS_OK + r"(?=[^aeiouAEIOU\s])"),
    "fragment_sentence": re.compile(r"(?:^|\.\s+)[A-Z][A-Za-z-]{0,15}\.(?:\s|$)"),
    "dangling_conj": re.compile(r"\b(and|or)\s+(and|or)\b|\b(and|or|with|by),"),
    "double_punct": re.compile(r"[.,;:]{2,}|\(\s*\)"),
    "lowercase_sentence_start": re.compile(r"(?:^|[.!?]\s+)[a-z]"),
}
ORDINAL_RX = re.compile(r"\b(\d+)(st|nd|rd|th)\b")


def ordinal(n: int) -> str:
    """Return the correct English ordinal suffix for ``n``."""
    if 10 <= n % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def fix_ordinals(text: str) -> str:
    """Rewrite ``3th``-style ordinals to ``3rd``."""
    return ORDINAL_RX.sub(lambda m: m.group(1) + ordinal(int(m.group(1))), text)


def scan(text: str) -> set[str]:
    """Return the names of mechanical defects present in ``text``."""
    return {k for k, rx in DEFECTS.items() if rx.search(text)}


def templ(text: str) -> str:
    """Digit-masked template key for grouping prompt variants."""
    return re.sub(r"\d+(\.\d+)?", "#", text)


@dataclass
class FamilyResult:
    """Outcome of applying one family's rules."""

    family: str
    item: str
    rows: int
    changed: int = 0
    refused: bool = False
    reasons: list[str] = field(default_factory=list)
    rule_hits: list[int] = field(default_factory=list)
    templates_before: int = 0
    templates_after: int = 0
    max_chars_after: int = 0
    new_defects: dict[str, int] = field(default_factory=dict)
    examples: list[dict[str, str]] = field(default_factory=list)


def apply_rules(
    prompt: str, orig: str | None, spec: dict, vid: str | None = None
) -> tuple[str, list[bool], str | None]:
    """Apply one family's rules to a prompt.

    Args:
        prompt: the v5 prompt.
        orig: the original VBVR prompt for the same row (may be None).
        spec: the family rule file.
        vid: the row's video path, for rules scoped by ``only_videos_file``.

    Returns:
        ``(new_text, fired_flags, error)`` where ``error`` names the first hard failure.
    """
    text = prompt
    fired: list[bool] = []
    for rule in spec["rules"]:
        if "only_videos" in rule and vid not in rule["only_videos"]:
            fired.append(False)
            continue
        repl = rule["replacement"]
        if "orig_pattern" in rule:
            if orig is None:
                return text, fired, "orig prompt missing"
            m = re.search(rule["orig_pattern"], orig, flags=re.S)
            if m is None:
                return text, fired, f"orig_pattern missed: {rule['orig_pattern']!r}"
            repl = repl.replace("{orig1}", m.group(1).replace("\\", r"\\"))
        text, n = re.subn(rule["pattern"], repl, text, flags=re.S | re.M)
        fired.append(n > 0)
        if n == 0 and rule.get("applies_to_all_rows", True):
            return text, fired, f"must-match rule missed: {rule['pattern']!r}"
    if spec.get("ordinal_fix"):
        text = fix_ordinals(text)
    return text, fired, None


def process_family(
    spec: dict, rows: list[tuple[str, str]], orig: dict[str, str], n_examples: int = 3
) -> tuple[FamilyResult, dict[str, str]]:
    """Apply a family's rules to all of its rows and validate the result."""
    res = FamilyResult(family=spec["family"], item=spec.get("item", "?"), rows=len(rows))
    res.rule_hits = [0] * len(spec["rules"])
    out: dict[str, str] = {}
    before_t: collections.Counter[str] = collections.Counter()
    after_t: collections.Counter[str] = collections.Counter()
    seen_templates: set[str] = set()
    absent = [re.compile(p, re.S) for p in spec.get("must_be_absent_after", [])]
    present = [re.compile(p, re.S) for p in spec.get("must_be_present_after", [])]
    reasons: collections.Counter[str] = collections.Counter()
    for vid, prompt in rows:
        before_t[templ(prompt)] += 1
        new, fired, err = apply_rules(prompt, orig.get(vid), spec, vid)
        for i, f in enumerate(fired):
            res.rule_hits[i] += int(f)
        if err:
            reasons[err] += 1
            continue
        if new == prompt:
            if spec.get("allow_unchanged_rows"):
                continue  # hygiene rule sets may legitimately leave clean rows alone
            reasons["row unchanged"] += 1
            continue
        for rx in absent:
            if rx.search(new):
                reasons[f"must_be_absent still matches: {rx.pattern!r}"] += 1
        for rx in present:
            if not rx.search(new):
                reasons[f"must_be_present missing: {rx.pattern!r}"] += 1
        new_def = scan(new) - scan(prompt) - set(spec.get("accept_defects", []))
        for d in new_def:
            res.new_defects[d] = res.new_defects.get(d, 0) + 1
            reasons[f"new defect {d}"] += 1
        out[vid] = new
        after_t[templ(new)] += 1
        res.max_chars_after = max(res.max_chars_after, len(new))
        key = templ(prompt)
        if key not in seen_templates and len(res.examples) < n_examples * 4:
            seen_templates.add(key)
            res.examples.append({"video": vid, "before": prompt, "after": new})
    res.changed = len(out)
    res.templates_before = len(before_t)
    res.templates_after = len(after_t)
    res.reasons = [f"{k} (x{v})" for k, v in reasons.most_common()]
    if reasons:
        res.refused = True
        out = {}
    return res, out


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=DEFAULT_BASE, help="v5 metadata.csv")
    p.add_argument(
        "--orig",
        type=Path,
        default=DEFAULT_ORIG,
        help="CSV video,prompt of ORIGINAL VBVR prompts (for orig_pattern rules)",
    )
    p.add_argument("--rules-dir", type=Path, default=DEFAULT_RULES)
    p.add_argument(
        "--check",
        default="",
        help="Family prefix (e.g. G-131) or rule-file path: apply only that family, no write.",
    )
    p.add_argument("--out", type=Path, default=None, help="v6 metadata.csv to write")
    p.add_argument("--report", type=Path, default=None, help="JSON report path")
    return p.parse_args()


def load_orig(path: Path) -> dict[str, str]:
    """Load original prompts keyed by video path (empty if the file is absent)."""
    if not path.exists():
        logger.warning("original prompts not found at %s; orig_pattern rules will fail", path)
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["video"]: r["prompt"] for r in csv.DictReader(fh)}


def main() -> None:
    """Apply every family rule file to the base and write v6 + report."""
    args = parse_args()
    with args.base.open(newline="", encoding="utf-8") as fh:
        base = [(r["video"], r["prompt"]) for r in csv.DictReader(fh)]
    orig = load_orig(args.orig)
    by_fam: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for vid, prompt in base:
        by_fam[vid.split("/")[0]].append((vid, prompt))

    if args.check:
        cp = Path(args.check)
        files = [cp] if cp.exists() else sorted(args.rules_dir.glob(f"{args.check}_*.json"))
    else:
        files = sorted(args.rules_dir.glob("*.json"))
    if not files:
        raise SystemExit(f"no rule files matched under {args.rules_dir}")

    results: list[FamilyResult] = []
    new_prompts: dict[str, str] = {}
    for f in files:
        spec = json.loads(f.read_text(encoding="utf-8"))
        for rule in spec["rules"]:
            if "only_videos_file" in rule:
                listed = json.loads((f.parent / rule["only_videos_file"]).read_text())
                rule["only_videos"] = set(listed)
        fam = spec["family"]
        if fam not in by_fam:
            raise SystemExit(f"{f.name}: family {fam} not in base")
        res, out = process_family(spec, by_fam[fam], orig)
        results.append(res)
        new_prompts.update(out)
        status = "REFUSED" if res.refused else "ok"
        logger.info(
            "%-4s %-70s %s changed=%d/%d templates %d->%d rule_hits=%s max_chars=%d",
            res.item,
            fam,
            status,
            res.changed,
            res.rows,
            res.templates_before,
            res.templates_after,
            res.rule_hits,
            res.max_chars_after,
        )
        for r in res.reasons[:8]:
            logger.warning("    %s", r)

    if args.check:
        for res in results:
            print(json.dumps(asdict(res), indent=1, ensure_ascii=False))
        return

    refused = [r.family for r in results if r.refused]
    out_rows = [(vid, new_prompts.get(vid, prompt)) for vid, prompt in base]
    assert [v for v, _ in out_rows] == [v for v, _ in base], "keys changed"
    touched = {v.split("/")[0] for v, p in base if new_prompts.get(v, p) != p}
    intended = {r.family for r in results if not r.refused}
    assert touched <= intended, f"changes outside intended families: {touched - intended}"

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["video", "prompt"])
            w.writerows(out_rows)
        logger.info("wrote %s (%d rows, %d changed)", args.out, len(out_rows), len(new_prompts))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {
                    "base": str(args.base),
                    "out": str(args.out),
                    "rows": len(out_rows),
                    "rows_changed": len(new_prompts),
                    "families_ok": sorted(intended),
                    "families_refused": refused,
                    "families": [asdict(r) for r in results],
                },
                indent=1,
                ensure_ascii=False,
            )
        )
        logger.info("wrote %s", args.report)
    if refused:
        raise SystemExit(f"{len(refused)} family(ies) refused: {refused}")


if __name__ == "__main__":
    main()
