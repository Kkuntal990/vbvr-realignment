"""Apply a reviewed prompt-edit layer to a VBVR-domain-transfer staging folder.

The staging folder is built by ``build_vbvr_domain_transfer.py`` from three prompt sources
(abstract r1, blender r1, photoreal r15). A review round produces an *edit layer*: a JSON file
with one entry per (domain, family, sample) that replaces that item's prompt, with the reason
and the provenance of the decision. This script applies the layer in place and keeps every
derived file consistent: ``<domain>/<class>/<task>/<sample>/prompt.txt``, ``index.csv``,
``prompts/<domain>.jsonl``, ``release.json`` and ``SHA256SUMS``. The previous prompt is kept
in the jsonl row as ``prompt_before_<revision>`` so the change is reversible.

Edit-layer schema (``prompts/revision-<rev>/edits.json``)::

    {"revision": "r16", "edits": [
        {"domain": "photoreal", "family": "G-13", "sample": "00000",
         "prompt": "...", "reason": "...", "provenance": "review+skeptic 2026-10-22"}, ...]}

Usage::

    uv run python scripts/data/apply_domain_transfer_prompt_edits.py \\
        --staging outputs/vbvr-domain-transfer \\
        --edits outputs/vbvr-domain-transfer/prompts/revision-r16/edits.json [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
from collections import Counter
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DOMAINS = ("abstract", "blender", "photoreal")


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_edits(path: Path) -> tuple[str, dict[tuple[str, str, str], dict]]:
    """Load and validate the edit layer; keys are (domain, family, sample)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    revision = data["revision"]
    edits: dict[tuple[str, str, str], dict] = {}
    for e in data["edits"]:
        key = (e["domain"], e["family"], e["sample"])
        if e["domain"] not in DOMAINS:
            raise ValueError(f"unknown domain in edit {key}")
        if key in edits:
            raise ValueError(f"duplicate edit {key}")
        prompt = e["prompt"].strip()
        if not prompt or "\n\n" in prompt:
            raise ValueError(f"bad prompt text in edit {key}")
        edits[key] = {**e, "prompt": prompt}
    return revision, edits


def apply(staging: Path, edits_path: Path, dry_run: bool) -> dict:
    """Apply the edit layer and rewrite the derived files. Returns a summary."""
    revision, edits = load_edits(edits_path)
    index_path = staging / "index.csv"
    rows = list(csv.DictReader(index_path.open(encoding="utf-8")))
    by_key = {(r["family"], r["sample"]): r for r in rows}
    applied: list[dict] = []
    unchanged: list[tuple[str, str, str]] = []
    for (domain, family, sample), e in sorted(edits.items()):
        row = by_key.get((family, sample))
        if row is None:
            raise ValueError(f"edit for unknown item {family}/{sample}")
        col = f"{domain}_prompt"
        before = row[col]
        if before == e["prompt"]:
            unchanged.append((domain, family, sample))
            continue
        rel = Path(domain) / row["class"] / row["task"] / sample
        applied.append({**e, "before": before, "rel": str(rel)})
        if not dry_run:
            (staging / rel / "prompt.txt").write_text(e["prompt"] + "\n", encoding="utf-8")
            row[col] = e["prompt"]
    logger.info("%d edits: %d applied, %d already identical", len(edits), len(applied), len(unchanged))
    if dry_run:
        return {"revision": revision, "applied": applied, "unchanged": unchanged}

    with index_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    applied_keys = {(a["domain"], a["family"], a["sample"]): a for a in applied}
    for domain in DOMAINS:
        jpath = staging / "prompts" / f"{domain}.jsonl"
        if not jpath.exists():
            continue
        out_lines = []
        for line in jpath.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            a = applied_keys.get((domain, r["family"], r["sample"]))
            if a is not None:
                r[f"prompt_before_{revision}"] = r["prompt"]
                r["prompt"] = a["prompt"]
                r["prompt_revision"] = f"{r.get('prompt_revision', '')}+{revision}".strip("+")
                r[f"edit_reason_{revision}"] = a["reason"]
            out_lines.append(json.dumps(r, ensure_ascii=False))
        jpath.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    rel_path = staging / "release.json"
    release = json.loads(rel_path.read_text(encoding="utf-8")) if rel_path.exists() else {}
    release.setdefault("prompt_edit_layers", []).append(
        {
            "revision": revision,
            "edits_file": str(edits_path.relative_to(staging)) if edits_path.is_relative_to(staging) else str(edits_path),
            "applied": len(applied),
            "by_domain": dict(Counter(a["domain"] for a in applied)),
        }
    )
    rel_path.write_text(json.dumps(release, indent=1) + "\n", encoding="utf-8")

    sums = [
        f"{sha256_of(f)}  {f.relative_to(staging)}"
        for f in sorted(staging.rglob("*"))
        if f.is_file() and f.name != "SHA256SUMS"
    ]
    (staging / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    logger.info("rewrote index.csv, prompts/*.jsonl, release.json and SHA256SUMS (%d files)", len(sums))
    return {"revision": revision, "applied": applied, "unchanged": unchanged}


def main() -> None:
    """CLI entry point."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--edits", type=Path, required=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    summary = apply(args.staging.resolve(), args.edits.resolve(), args.dry_run)
    by_domain = Counter(a["domain"] for a in summary["applied"])
    logger.info("revision %s: applied by domain %s", summary["revision"], dict(by_domain))


if __name__ == "__main__":
    main()
