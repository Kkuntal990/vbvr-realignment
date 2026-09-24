#!/usr/bin/env python3
"""Compile the designed VBVR-Natural prompts into one reviewed, linted prompt set.

Reads the per-family work files written by the design/review workflow
(``draft1``/``review1``/``draft2``/``review2`` JSON) next to the packet index, picks
the latest draft for every clip, merges designer and reviewer flags, derives a
review status, and lints each prompt against its source. Writes ``prompts.jsonl``
(full records), ``metadata.csv`` (VBVR's ``video,prompt`` layout) and ``lint.json``.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

# Production words must not appear unless the source prompt itself uses them.
BANNED = re.compile(
    r"\b(source|original(?:ly)?|abstract|benchmark|render(?:ed|ing|s)?|blender|native|"
    r"reference layout|recovered|frames?|camera|task marks?)\b",
    re.IGNORECASE,
)
SHORT_SOURCE_WORDS = 15
SHORT_SOURCE_CAP = 45
RATIO_LOW, RATIO_HIGH = 0.8, 1.6


@dataclass
class ClipRecord:
    """One clip's final prompt with its provenance and review trail."""

    video: str
    video_sha256: str
    family: str
    sample: str
    variant: str
    source_prompt: str
    prompt: str
    source_words: int
    prompt_words: int
    draft_round: int
    review_status: str
    flags: list[dict] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)
    disputed: list[str] = field(default_factory=list)
    open_issues: list[dict] = field(default_factory=list)
    resolved_issues: list[dict] = field(default_factory=list)
    notes: str = ""
    audit_status: str = "not_audited"
    audit_issues: list[dict] = field(default_factory=list)
    lint: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dict."""
        return asdict(self)


def load(path: Path) -> dict | None:
    """Load a JSON work file, or None when it does not exist."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def by_sample(doc: dict | None) -> dict[str, dict]:
    """Index a draft or review document's samples by sample id."""
    if not doc:
        return {}
    return {str(s["sample"]).zfill(5): s for s in doc.get("samples", [])}


def merge_flags(*groups: list[dict]) -> list[dict]:
    """Union flag lists, dropping exact duplicates."""
    seen, out = set(), []
    for group in groups:
        for flag in group or []:
            key = (flag.get("type"), flag.get("detail", "").strip())
            if key not in seen:
                seen.add(key)
                out.append({"type": flag.get("type"), "detail": flag.get("detail", "").strip()})
    return out


def lint(source: str, prompt: str) -> list[str]:
    """Return mechanical lint findings for one prompt."""
    problems = []
    if not prompt.strip():
        return ["empty prompt"]
    src_words, words = len(source.split()), len(prompt.split())
    source_lower = source.lower()
    for match in {m.group(0).lower() for m in BANNED.finditer(prompt)}:
        if match not in source_lower:
            problems.append(f"production word '{match}' not in source")
    if src_words < SHORT_SOURCE_WORDS:
        if words > SHORT_SOURCE_CAP:
            problems.append(f"{words} words for a {src_words}-word source (cap {SHORT_SOURCE_CAP})")
    else:
        ratio = words / src_words
        if not RATIO_LOW <= ratio <= RATIO_HIGH:
            problems.append(f"length ratio {ratio:.2f} outside {RATIO_LOW}-{RATIO_HIGH}")
    for number in set(re.findall(r"\d+(?:\.\d+)?", source)):
        if not re.search(rf"(?<![\d.]){re.escape(number)}(?![\d])", prompt):
            problems.append(f"number {number} from source missing")
    return problems


def compile_family(
    family: str, clips: list[dict], work: Path, allow_missing: bool = False
) -> list[ClipRecord]:
    """Build final records for one family's clips (``pending`` if undrafted and allowed)."""
    fdir = work / family
    d1, r1 = by_sample(load(fdir / "draft1.json")), by_sample(load(fdir / "review1.json"))
    d2, r2 = by_sample(load(fdir / "draft2.json")), by_sample(load(fdir / "review2.json"))
    au, ac = by_sample(load(fdir / "audit.json")), by_sample(load(fdir / "audit_check.json"))
    records = []
    for clip in clips:
        sid = clip["sample"]
        draft = d2.get(sid) or d1.get(sid)
        if draft is None:
            if not allow_missing:
                raise ValueError(f"no draft for {family}/{sid}")
            draft = {"prompt": "", "flags": []}
        rev1, rev2 = r1.get(sid, {}), r2.get(sid)
        changed = sid in d2 and d2[sid]["prompt"] != d1.get(sid, {}).get("prompt")
        v1 = rev1.get("verdict")
        if rev2 is not None:
            status = "fixed" if rev2.get("verdict") == "PASS" else "open"
            open_issues = rev2.get("issues", []) if status == "open" else []
        elif v1 == "PASS" and not changed:
            status = "pass"
            open_issues = []
        elif not draft["prompt"]:
            status = "pending"
            open_issues = []
        elif v1 is None:
            status = "unreviewed"
            open_issues = []
        else:
            status = "open"
            open_issues = rev1.get("issues", [])
        resolved = rev1.get("issues", []) if status in {"fixed", "pass"} else []
        prompt = draft["prompt"].strip()
        # The accuracy audit overrides the drafts; its verifier has the final say.
        audit, check = au.get(sid), ac.get(sid)
        audit_status, audit_issues, audit_flags = "not_audited", [], []
        if audit is not None:
            final = check if check is not None else audit
            prompt = (final.get("prompt") or prompt).strip()
            audit_issues = audit.get("issues", []) + (check or {}).get("issues", [])
            audit_flags = audit.get("new_flags", []) + (check or {}).get("new_flags", [])
            if audit.get("verdict") == "CORRECTED":
                audit_status = "corrected_verified" if check is not None else "corrected_unverified"
            else:
                audit_status = "accurate"
        records.append(
            ClipRecord(
                video=clip["video"],
                video_sha256=clip["video_sha256"],
                family=family,
                sample=sid,
                variant=clip["variant"],
                source_prompt=clip["source_prompt"],
                prompt=prompt,
                source_words=len(clip["source_prompt"].split()),
                prompt_words=len(prompt.split()),
                draft_round=2 if sid in d2 else 1,
                review_status=status,
                flags=merge_flags(
                    draft.get("flags", []),
                    rev1.get("extra_flags", []),
                    (rev2 or {}).get("extra_flags", []),
                    audit_flags,
                ),
                changes=draft.get("changes", []),
                disputed=draft.get("disputed", []),
                open_issues=open_issues,
                resolved_issues=resolved,
                notes=draft.get("notes", ""),
                audit_status=audit_status,
                audit_issues=audit_issues,
                lint=lint(clip["source_prompt"], prompt) if prompt else [],
            )
        )
    sources = {r.source_prompt for r in records}
    prompts = {r.prompt for r in records}
    if all(r.prompt for r in records) and len(prompts) < len(sources):
        for r in records:
            r.lint.append("family has fewer distinct prompts than distinct source prompts")
    return records


def main() -> None:
    """Compile every family and write the prompt set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="natural-prompts work root")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--allow-missing", action="store_true", help="emit pending records for undrafted clips"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    index = json.loads((args.root / "packets" / "index.json").read_text(encoding="utf-8"))
    families: dict[str, list[dict]] = {}
    for clip in index:
        families.setdefault(clip["family"], []).append(clip)
    records = []
    for family in sorted(families):
        records.extend(
            compile_family(family, families[family], args.root / "work", args.allow_missing)
        )
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "prompts.jsonl").open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    with (args.out / "metadata.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["video", "prompt"])
        for r in records:
            writer.writerow([r.video, r.prompt])
    statuses: dict[str, int] = {}
    for r in records:
        statuses[r.review_status] = statuses.get(r.review_status, 0) + 1
    flag_counts: dict[str, int] = {}
    for r in records:
        for t in {fl["type"] for fl in r.flags}:
            flag_counts[t] = flag_counts.get(t, 0) + 1
    summary = {
        "clips": len(records),
        "families": len(families),
        "review_status": statuses,
        "audit_status": dict(Counter(r.audit_status for r in records)),
        "clips_with_flag_type": flag_counts,
        "clips_with_lint": sum(1 for r in records if r.lint),
        "lint": {f"{r.family}/{r.sample}": r.lint for r in records if r.lint},
    }
    (args.out / "lint.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    logger.info(json.dumps({k: v for k, v in summary.items() if k != "lint"}, indent=2))


if __name__ == "__main__":
    main()
