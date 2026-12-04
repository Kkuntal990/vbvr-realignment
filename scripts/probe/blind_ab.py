"""Acceptance test: did the rewrite actually reduce blind solvability?

The edit is only justified if a reader who cannot see the scene loses the ability to pick
the right final frame. Measuring that by re-running the standard probe against the new
metadata does NOT work: the probe seeds its sampling from the family list, so a different
family set draws different clips with different distractors, and the two numbers are not
comparable. The reorg comparison was wrecked by exactly this class of mistake - an
unchanged-prompt control that should have read 0.000 read +0.060 because the two arms
differed in something other than the intervention.

So this runs both prompt sets over the SAME items: same clips, same candidate frames, same
positions, one model load, one seed. Four arms:

    blind_a / blind_b       prompt only, before and after the rewrite
    sighted_a / sighted_b   prompt + first frame, before and after

``blind_a - blind_b`` is the effect the edit was designed to produce. ``sighted_b`` is the
guard: if it falls with the blind arm, the rewrite did not remove a leak, it removed the
task. Rows whose prompt is byte-identical across the two files are carried as an
unchanged-prompt control and MUST read 0.000.

    python blind_ab.py --metadata-a <reorg>.csv --metadata-b <v3>.csv --families-file ...
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from blind_solvability import build_items, load_prompts, make_request, pick_letter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

ARMS = ("blind_a", "blind_b", "sighted_a", "sighted_b")


@dataclass
class ABResult:
    """Paired before/after blind solvability for one generator.

    Attributes:
        family: generator directory name.
        n: items probed (identical across all four arms).
        n_changed: items whose prompt actually differs between the two files.
        blind_a: blind accuracy on the shipped prompt.
        blind_b: blind accuracy on the rewritten prompt.
        blind_delta: ``blind_b - blind_a``; negative means the leak shrank.
        sighted_a: sighted accuracy on the shipped prompt.
        sighted_b: sighted accuracy on the rewritten prompt.
        sighted_delta: ``sighted_b - sighted_a``; a large negative value means the
            rewrite damaged the task rather than de-leaking it.
        control_delta: blind delta over rows whose prompt did NOT change; must be 0.000.
        coverage: worst per-arm parse coverage.
        verdict: DE_LEAKED / NO_CHANGE / TASK_DAMAGED / UNRELIABLE.
    """

    family: str
    n: int = 0
    n_changed: int = 0
    blind_a: float = 0.0
    blind_b: float = 0.0
    blind_delta: float = 0.0
    sighted_a: float = 0.0
    sighted_b: float = 0.0
    sighted_delta: float = 0.0
    control_delta: float = 0.0
    coverage: float = 0.0
    verdict: str = ""

    def to_dict(self) -> dict:
        """Return a JSON-serialisable view."""
        return asdict(self)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vbvr-base", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument(
        "--metadata-a", type=Path, default=Path("/outputs/vbvr-reorg/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument(
        "--metadata-b", type=Path, default=Path("/outputs/vbvr-v3/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument("--families-file", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("/outputs/analysis/blind_ab.json"))
    p.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    p.add_argument("--n-per-family", type=int, default=60)
    p.add_argument("--image-px", type=int, default=336)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument("--max-model-len", type=int, default=8192,
                   help="lower it to fit 24 GB cards; 5 images at 336px plus the prompt is "
                        "well under 4096 tokens, so 4096 costs nothing here")
    p.add_argument("--gpu-mem-util", type=float, default=0.85)
    p.add_argument("--seed", type=int, default=20260817)
    return p.parse_args()


def main() -> None:
    """Run the paired before/after probe and write a report."""
    args = parse_args()
    rng = random.Random(args.seed)
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")

    raw = args.families_file.read_text().strip()
    families = (
        json.loads(raw)
        if raw.startswith("[")
        else [x.strip() for x in raw.splitlines() if x.strip()]
    )
    prompts_a = load_prompts(args.metadata_a)
    prompts_b = load_prompts(args.metadata_b)
    missing = [f for f in families if not (args.vbvr_base / f).is_dir()]
    if missing:
        logger.error("no clips on disk for: %s", missing)
        families = [f for f in families if f not in missing]

    all_items: list[dict] = []
    for fam in families:
        fdir = args.vbvr_base / fam
        samples = [
            p
            for task in sorted(fdir.iterdir())
            if task.is_dir()
            for p in sorted(task.iterdir())
            if p.is_dir()
        ]
        items = build_items(fam, samples, prompts_a, args, rng)
        for it in items:
            it["prompt_a"] = prompts_a[it["rel"]]
            it["prompt_b"] = prompts_b.get(it["rel"], prompts_a[it["rel"]])
            it["changed"] = it["prompt_a"] != it["prompt_b"]
        n_ch = sum(it["changed"] for it in items)
        logger.info("%-52s %3d items, %3d with a changed prompt", fam[:52], len(items), n_ch)
        all_items.extend(items)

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
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    per_item: list[dict] = []
    for arm in ARMS:
        sighted = arm.startswith("sighted")
        key = "prompt_a" if arm.endswith("_a") else "prompt_b"
        reqs = []
        for it in all_items:
            swapped = dict(it, prompt=it[key])
            reqs.append(make_request(swapped, sighted, processor))
        outs = llm.generate(reqs, sp)
        for it, out in zip(all_items, outs):
            got = pick_letter(out.outputs[0].text)
            per_item.append(
                {
                    "family": it["family"],
                    "rel": it["rel"],
                    "arm": arm,
                    "changed": it["changed"],
                    "correct": it["correct"],
                    "chosen": got,
                    "ok": bool(got is not None and got == it["correct"]),
                }
            )
        logger.info("arm %s done", arm)

    def acc(rows: list[dict]) -> tuple[float, float]:
        """Return (accuracy over parsed rows, parse coverage)."""
        parsed = [r for r in rows if r["chosen"] is not None]
        if not rows:
            return float("nan"), 0.0
        if not parsed:
            return float("nan"), 0.0
        return sum(r["ok"] for r in parsed) / len(parsed), len(parsed) / len(rows)

    results = []
    for fam in families:
        rows = [r for r in per_item if r["family"] == fam]
        if not rows:
            continue
        res = ABResult(family=fam)
        arm_rows = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
        res.n = len(arm_rows["blind_a"])
        res.n_changed = sum(r["changed"] for r in arm_rows["blind_a"])
        covs = []
        vals = {}
        for a in ARMS:
            v, c = acc(arm_rows[a])
            vals[a] = v
            covs.append(c)
        res.blind_a, res.blind_b = round(vals["blind_a"], 4), round(vals["blind_b"], 4)
        res.sighted_a, res.sighted_b = round(vals["sighted_a"], 4), round(vals["sighted_b"], 4)
        res.blind_delta = round(res.blind_b - res.blind_a, 4)
        res.sighted_delta = round(res.sighted_b - res.sighted_a, 4)
        res.coverage = round(min(covs), 3)
        ctrl_a, _ = acc([r for r in arm_rows["blind_a"] if not r["changed"]])
        ctrl_b, _ = acc([r for r in arm_rows["blind_b"] if not r["changed"]])
        res.control_delta = (
            0.0 if res.n_changed == res.n else round((ctrl_b or 0.0) - (ctrl_a or 0.0), 4)
        )
        if res.coverage < 0.8:
            res.verdict = "UNRELIABLE"
        elif res.sighted_delta <= -0.15:
            res.verdict = "TASK_DAMAGED"
        elif res.blind_delta <= -0.10:
            res.verdict = "DE_LEAKED"
        else:
            res.verdict = "NO_CHANGE"
        results.append(res.to_dict())

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "chance": 0.25,
                "metadata_a": str(args.metadata_a),
                "metadata_b": str(args.metadata_b),
                "model": args.model,
                "results": results,
                "per_item": per_item,
            },
            indent=1,
        )
    )

    print(
        f"\n{'family':40}{'n':>4}{'chg':>5}{'blindA':>8}{'blindB':>8}{'delta':>8}"
        f"{'sightA':>8}{'sightB':>8}{'delta':>8}{'ctrl':>7}{'cov':>6}  verdict"
    )
    print("-" * 122)
    for r in sorted(results, key=lambda r: r["blind_delta"]):
        print(
            f"{r['family'].split('_data-gen')[0][:40]:40}{r['n']:4}{r['n_changed']:5}"
            f"{r['blind_a']:8.3f}{r['blind_b']:8.3f}{r['blind_delta']:+8.3f}"
            f"{r['sighted_a']:8.3f}{r['sighted_b']:8.3f}{r['sighted_delta']:+8.3f}"
            f"{r['control_delta']:+7.3f}{r['coverage']:6.2f}  {r['verdict']}"
        )
    print("\nDE_LEAKED    = blind accuracy fell and the sighted arm held")
    print("TASK_DAMAGED = the sighted arm fell too; the rewrite removed the task, not the leak")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
