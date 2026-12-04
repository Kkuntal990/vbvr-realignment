"""Paired blind A/B over a small benchmark: did a prompt rewrite change what the text gives away?

``blind_ab.py`` needs at least eight clips per family and reads them from the training
layout. A benchmark has five clips per family and its frames are already extracted, so this
variant takes a manifest instead:

    {"id": "natural/G-131/00000", "domain": "natural", "family": "G-131", "sample": "00000",
     "first": "natural/G-131/00000/first.jpg", "final": "natural/G-131/00000/final.jpg",
     "prompt_a": "...", "prompt_b": "..."}

Each item becomes a 4-way forced choice over final frames: its own final frame plus three of
the four other clips of the same family and domain. ``--draws`` leaves out a different one of
the four each time and rotates the correct position, so a single item is asked up to four
ways. Items, candidates, positions and the model load are identical across arms; only the
prompt text differs.

Six arms, because the rewrite touches nearly every prompt and leaves no byte-identical rows
to use as a control:

    blind_a / blind_b       prompt only, before and after
    sighted_a / sighted_b   prompt + first frame, before and after
    blind_a2 / sighted_a2   the BEFORE prompt asked a second time

``a2 - a`` is the instrument's run-to-run noise on these exact items (vLLM batching is not
deterministic); a rewrite delta smaller than that is not a result. Families have five clips,
so read the pooled numbers and the family-clustered intervals, never one family alone.

    python blind_ab_bench.py --manifest items.jsonl --frames-root /outputs/natural-reasoning/frames
"""

from __future__ import annotations

import argparse
import collections
import json
import logging
import os
import random
from pathlib import Path

from blind_solvability import make_request, pick_letter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

ARMS = ("blind_a", "blind_a2", "blind_b", "sighted_a", "sighted_a2", "sighted_b")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True, help="JSON-lines item manifest")
    p.add_argument("--frames-root", type=Path, required=True)
    p.add_argument("--domain", default="", help="restrict to one domain (natural / abstract)")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    p.add_argument("--draws", type=int, default=3, help="candidate sets per item, 1-4")
    p.add_argument("--image-px", type=int, default=336)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument("--max-model-len", type=int, default=8192)
    p.add_argument("--gpu-mem-util", type=float, default=0.85)
    p.add_argument("--seed", type=int, default=20260817)
    return p.parse_args()


def load_image(path: Path, px: int):
    """Open a frame and downscale its longest side to ``px``."""
    from PIL import Image

    img = Image.open(path).convert("RGB")
    img.thumbnail((px, px))
    return img


def build_items(rows: list[dict], root: Path, draws: int, px: int, seed: int) -> list[dict]:
    """Turn manifest rows into forced-choice items.

    Args:
        rows: manifest rows.
        root: directory the manifest's frame paths are relative to.
        draws: candidate sets per item.
        px: image size.
        seed: seed for the order of the distractors.

    Returns:
        One dict per (item, draw) with the images loaded.
    """
    rng = random.Random(seed)
    groups: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for row in rows:
        groups[(row["domain"], row["family"])].append(row)
    items: list[dict] = []
    for (domain, family), group in sorted(groups.items()):
        group = sorted(group, key=lambda r: r["sample"])
        if len(group) < 4:
            logger.warning("%s/%s has %d clips; skipped", domain, family, len(group))
            continue
        first = {r["id"]: load_image(root / r["first"], px) for r in group}
        final = {r["id"]: load_image(root / r["final"], px) for r in group}
        asked = 0
        for i, row in enumerate(group):
            others = [r["id"] for r in group if r["id"] != row["id"]]
            for d in range(min(draws, len(others))):
                distract = list(others)
                if len(distract) > 3:
                    distract.pop((i + d) % len(distract))
                rng.shuffle(distract)
                correct = asked % 4  # balance the correct option exactly across positions
                asked += 1
                cands = distract[:3]
                cands.insert(correct, row["id"])
                items.append(
                    {
                        "id": row["id"],
                        "domain": domain,
                        "family": family,
                        "sample": row["sample"],
                        "draw": d,
                        "prompt_a": row["prompt_a"],
                        "prompt_b": row["prompt_b"],
                        "changed": row["prompt_a"] != row["prompt_b"],
                        "first": first[row["id"]],
                        "candidates": [final[c] for c in cands],
                        "candidate_ids": cands,
                        "correct": correct,
                    }
                )
    return items


def accuracy(rows: list[dict]) -> tuple[float, float]:
    """Return (accuracy over parsed replies, parse coverage)."""
    parsed = [r for r in rows if r["chosen"] is not None]
    if not parsed:
        return float("nan"), 0.0
    return sum(r["ok"] for r in parsed) / len(parsed), len(parsed) / len(rows)


def main() -> None:
    """Run all arms over the manifest and write per-item rows plus pooled summaries."""
    args = parse_args()
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")
    rows = [json.loads(line) for line in args.manifest.read_text().splitlines() if line.strip()]
    if args.domain:
        rows = [r for r in rows if r["domain"] == args.domain]
    items = build_items(rows, args.frames_root, args.draws, args.image_px, args.seed)
    logger.info("%d manifest rows -> %d forced-choice items", len(rows), len(items))

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams

    processor = AutoProcessor.from_pretrained(args.model, trust_remote_code=True)
    llm = LLM(
        model=args.model,
        limit_mm_per_prompt={"image": 5},
        max_model_len=args.max_model_len,
        gpu_memory_utilization=args.gpu_mem_util,
        trust_remote_code=True,
    )
    sampling = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    per_item: list[dict] = []
    for arm in ARMS:
        sighted = arm.startswith("sighted")
        key = "prompt_b" if arm.endswith("_b") else "prompt_a"
        requests = [make_request(dict(it, prompt=it[key]), sighted, processor) for it in items]
        outputs = llm.generate(requests, sampling)
        for it, out in zip(items, outputs):
            chosen = pick_letter(out.outputs[0].text)
            per_item.append(
                {
                    "id": it["id"],
                    "domain": it["domain"],
                    "family": it["family"],
                    "sample": it["sample"],
                    "draw": it["draw"],
                    "arm": arm,
                    "changed": it["changed"],
                    "correct": it["correct"],
                    "chosen": chosen,
                    "ok": bool(chosen is not None and chosen == it["correct"]),
                }
            )
        logger.info("arm %s done", arm)

    summary = {}
    for domain in sorted({r["domain"] for r in per_item}):
        summary[domain] = {}
        for arm in ARMS:
            acc, cov = accuracy([r for r in per_item if r["domain"] == domain and r["arm"] == arm])
            summary[domain][arm] = {"accuracy": round(acc, 4), "coverage": round(cov, 3)}
        logger.info("%s %s", domain, json.dumps(summary[domain]))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "chance": 0.25,
                "model": args.model,
                "manifest": str(args.manifest),
                "draws": args.draws,
                "seed": args.seed,
                "summary": summary,
                "per_item": per_item,
            },
            indent=1,
        )
    )
    logger.info("wrote %s", args.out)


if __name__ == "__main__":
    main()
