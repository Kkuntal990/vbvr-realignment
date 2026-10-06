"""Blind-solvability probe: how much of a VBVR task's answer is in the prompt alone.

For each sampled clip we build a 4-way forced choice over *final frames*: the true
final frame plus three distractors drawn from sibling clips of the SAME generator
(so family identity carries no information). The same item is asked twice:

* ``blind``   - task prompt + the four candidates, NO first frame.
* ``sighted`` - task prompt + first frame + the four candidates.

Blind accuracy above the 25% chance floor means the prompt text alone identifies the
outcome, i.e. the prompt leaks. ``sighted - blind`` is the headroom that actually
requires looking at the scene.

Scoring is exact match on the chosen letter - no judge model is involved, which
matters because this project's VLM judge is disproven for grading free text.

    python blind_solvability.py --out /outputs/analysis/blind_probe.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

LETTERS = ["A", "B", "C", "D"]
ANSWER_RX = re.compile(r"\b([ABCD])\b")


@dataclass
class FamilyResult:
    """Per-generator outcome of the probe.

    Attributes:
        family: generator directory name.
        bits: prompt instance-information, from the leak-capacity pass.
        revised: whether VBVR-Reorganized rewrote this family's prompts.
        n: number of items probed.
        blind_acc: accuracy with the first frame withheld.
        sighted_acc: accuracy with the first frame supplied.
        blind_parse_fail: items where no letter could be parsed (blind arm).
        sighted_parse_fail: items where no letter could be parsed (sighted arm).
        distractor_distance: mean pixel distance between candidates (sanity check
            that the four options are visually distinguishable at all).
    """

    family: str
    bits: float
    revised: bool
    n: int = 0
    blind_acc: float = 0.0
    sighted_acc: float = 0.0
    blind_parse_fail: int = 0
    sighted_parse_fail: int = 0
    blind_coverage: float = 0.0
    sighted_coverage: float = 0.0
    distractor_distance: float = 0.0

    def to_dict(self) -> dict:
        """Return a JSON-serialisable view."""
        return asdict(self)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vbvr-base", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument(
        "--metadata", type=Path, default=Path("/outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument("--capacity", type=Path, default=Path("/outputs/analysis/pr_leak_capacity.json"))
    p.add_argument("--out", type=Path, default=Path("/outputs/analysis/blind_probe.json"))
    p.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    p.add_argument("--n-per-family", type=int, default=60)
    p.add_argument("--min-bits", type=float, default=7.0, help="probe families above this")
    p.add_argument(
        "--families-file",
        type=Path,
        default=None,
        help="exact generator names to probe; overrides --min-bits/--controls",
    )
    p.add_argument(
        "--controls", type=int, default=3, help="how many 0-bit families to add as controls"
    )
    p.add_argument("--image-px", type=int, default=336, help="longest side of each frame")
    p.add_argument("--max-tokens", type=int, default=640)
    p.add_argument("--seed", type=int, default=20260817)
    return p.parse_args()


def load_prompts(path: Path) -> dict[str, str]:
    """Read ``video,prompt`` rows into a mapping keyed by the video path."""
    import csv

    csv.field_size_limit(10**9)
    with path.open(newline="", encoding="utf-8") as handle:
        return {r["video"]: r["prompt"] for r in csv.DictReader(handle)}


def frames(video: Path, px: int):
    """Return (first_frame, final_frame) as PIL images downscaled to ``px``.

    Args:
        video: path to a ground-truth clip.
        px: longest side of the returned images.

    Returns:
        The pair, or None when the clip cannot be decoded.
    """
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return None
    ok, first = cap.read()
    if not ok:
        cap.release()
        return None
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    last = first
    if total > 1:
        cap.set(cv2.CAP_PROP_POS_FRAMES, total - 1)
        ok2, frame = cap.read()
        if ok2:
            last = frame
    cap.release()

    def conv(arr):
        img = Image.fromarray(arr[:, :, ::-1])
        img.thumbnail((px, px))
        return img

    return conv(first), conv(last)


def build_items(
    family: str,
    samples: list[Path],
    prompts: dict[str, str],
    args: argparse.Namespace,
    rng: random.Random,
) -> list[dict]:
    """Construct 4-way forced-choice items for one generator."""
    import numpy as np

    pool = []
    for sdir in samples:
        gt = sdir / "ground_truth.mp4"
        rel = str(gt.relative_to(args.vbvr_base))
        if rel not in prompts or not gt.is_file():
            continue
        pool.append((sdir, rel))
    if len(pool) < 8:
        return []
    rng.shuffle(pool)
    chosen = pool[: args.n_per_family]

    decoded: dict[str, tuple] = {}
    for sdir, rel in pool[: args.n_per_family * 2]:
        got = frames(sdir / "ground_truth.mp4", args.image_px)
        if got:
            decoded[rel] = got

    items = []
    keys = [r for _, r in pool if r in decoded]
    kept = 0
    for sdir, rel in chosen:
        if rel not in decoded:
            continue
        others = [k for k in keys if k != rel]
        if len(others) < 3:
            continue
        distract = rng.sample(others, 3)
        # Balance the correct option EXACTLY across positions (round-robin), so a model
        # with a position bias cannot show up as signal. The first run had the model
        # choosing "A" 499 times vs "C" 212 while correct answers were near-uniform.
        correct = kept % 4
        kept += 1
        cands = list(distract)
        cands.insert(correct, rel)
        # sanity: are the four candidates visually distinguishable at all?
        arrs = [np.asarray(decoded[c][1].convert("L").resize((64, 64)), dtype=float) for c in cands]
        dists = [float(np.abs(arrs[i] - arrs[j]).mean()) for i in range(4) for j in range(i + 1, 4)]
        items.append(
            {
                "family": family,
                "rel": rel,
                "prompt": prompts[rel],
                "first": decoded[rel][0],
                "candidates": [decoded[c][1] for c in cands],
                "correct": correct,
                "distance": sum(dists) / len(dists),
            }
        )
    return items


def make_request(item: dict, sighted: bool, processor) -> dict:
    """Build a vLLM request (prompt string + ordered images) for one arm of one item.

    Uses image PLACEHOLDERS in the chat template and passes the actual PIL images via
    ``multi_modal_data``; that is the stable vLLM path for VLMs across versions.

    Args:
        item: an item from :func:`build_items`.
        sighted: whether to include the first frame.
        processor: a ``transformers`` processor providing ``apply_chat_template``.

    Returns:
        A dict accepted by ``LLM.generate``.
    """
    content: list[dict] = []
    images = []
    text = (
        "You are given a visual reasoning task and four candidate FINAL frames.\n\n"
        f"TASK: {item['prompt']}\n"
    )
    content.append({"type": "text", "text": text})
    if sighted:
        content.append({"type": "text", "text": "\nThe FIRST frame of the scene:"})
        content.append({"type": "image"})
        images.append(item["first"])
    content.append({"type": "text", "text": "\nCandidate final frames, in order A, B, C, D:"})
    for img in item["candidates"]:
        content.append({"type": "image"})
        images.append(img)
    content.append(
        {
            "type": "text",
            "text": (
                "\nWhich candidate is the correct final frame for this task? "
                "Reason briefly, then end your reply with exactly: Answer: <letter>"
            ),
        }
    )
    prompt = processor.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True
    )
    return {"prompt": prompt, "multi_modal_data": {"image": images}}


def pick_letter(text: str) -> int | None:
    """Extract the chosen option index from a model reply."""
    tail = text.strip()
    m = re.search(r"Answer:\s*([ABCD])", tail)
    if m:
        return LETTERS.index(m.group(1))
    hits = ANSWER_RX.findall(tail)
    return LETTERS.index(hits[-1]) if hits else None


def main() -> None:
    """Run the probe over the selected generators and write a JSON report."""
    args = parse_args()
    rng = random.Random(args.seed)
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")

    cap = {c["family"]: c for c in json.loads(args.capacity.read_text())}
    if args.families_file:
        raw = args.families_file.read_text().strip()
        names = (
            json.loads(raw)
            if raw.startswith("[")
            else [x.strip() for x in raw.splitlines() if x.strip()]
        )
        families = [f for f in names if f in cap]
        missing = [f for f in names if f not in cap]
        if missing:
            logger.error("not in the capacity table, skipped: %s", missing)
        logger.info("probing %d named families", len(families))
    else:
        high = [f for f, c in cap.items() if c["bits_reorg"] >= args.min_bits]
        zero = sorted([f for f, c in cap.items() if c["bits_reorg"] < 0.5])[: args.controls]
        families = sorted(high) + zero
        logger.info(
            "probing %d families (%d high-bit + %d zero-bit controls)",
            len(families),
            len(high),
            len(zero),
        )

    prompts = load_prompts(args.metadata)

    all_items: list[dict] = []
    for fam in families:
        fdir = args.vbvr_base / fam
        if not fdir.is_dir():
            logger.warning("missing %s", fdir)
            continue
        samples = [
            p
            for task in sorted(fdir.iterdir())
            if task.is_dir()
            for p in sorted(task.iterdir())
            if p.is_dir()
        ]
        items = build_items(fam, samples, prompts, args, rng)
        logger.info("%-52s %3d items", fam, len(items))
        all_items.extend(items)

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams

    processor = AutoProcessor.from_pretrained(args.model, trust_remote_code=True)
    llm = LLM(
        model=args.model,
        limit_mm_per_prompt={"image": 5},
        max_model_len=8192,
        gpu_memory_utilization=0.85,
        trust_remote_code=True,
    )
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    results: dict[str, FamilyResult] = {
        f: FamilyResult(family=f, bits=cap[f]["bits_reorg"], revised=cap[f]["revised"])
        for f in families
    }
    per_item = []
    for sighted in (False, True):
        arm = "sighted" if sighted else "blind"
        reqs = [make_request(it, sighted, processor) for it in all_items]
        outs = llm.generate(reqs, sp)
        for it, out in zip(all_items, outs):
            got = pick_letter(out.outputs[0].text)
            fr = results[it["family"]]
            ok = got is not None and got == it["correct"]
            if got is None:
                setattr(fr, f"{arm}_parse_fail", getattr(fr, f"{arm}_parse_fail") + 1)
            per_item.append(
                {
                    "family": it["family"],
                    "rel": it["rel"],
                    "arm": arm,
                    "correct": it["correct"],
                    "chosen": got,
                    "ok": bool(ok),
                    "distance": it["distance"],
                }
            )
        logger.info("arm %s done", arm)

    for fam in families:
        rows = [r for r in per_item if r["family"] == fam]
        b = [r for r in rows if r["arm"] == "blind"]
        s = [r for r in rows if r["arm"] == "sighted"]
        fr = results[fam]
        fr.n = len(b)
        # Accuracy is computed over PARSED items only. Scoring an unparsable reply as
        # wrong is what drove O-18/O-52 far below the 0.25 chance floor in the first run;
        # coverage is reported separately so a low-coverage family is visibly unreliable.
        bp = [r for r in b if r["chosen"] is not None]
        sp = [r for r in s if r["chosen"] is not None]
        fr.blind_acc = round(sum(r["ok"] for r in bp) / len(bp), 4) if bp else float("nan")
        fr.sighted_acc = round(sum(r["ok"] for r in sp) / len(sp), 4) if sp else float("nan")
        fr.blind_coverage = round(len(bp) / len(b), 3) if b else 0.0
        fr.sighted_coverage = round(len(sp) / len(s), 3) if s else 0.0
        fr.distractor_distance = round(sum(r["distance"] for r in b) / len(b), 2) if b else 0.0

    report = {
        "chance": 0.25,
        "n_per_family": args.n_per_family,
        "model": args.model,
        "families": [results[f].to_dict() for f in families],
        "per_item": per_item,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1))

    print(
        f"\n{'family':46}{'rev':5}{'bits':>6}{'n':>4}{'blind':>7}{'cov':>6}"
        f"{'sighted':>8}{'cov':>6}{'gap':>7}{'dist':>6}"
    )
    print("-" * 102)
    for f in families:
        r = results[f]
        gap = r.sighted_acc - r.blind_acc
        print(
            f"{f[:46]:46}{'Y' if r.revised else '-':5}{r.bits:6.2f}{r.n:4}"
            f"{r.blind_acc:7.3f}{r.blind_coverage:6.2f}{r.sighted_acc:8.3f}"
            f"{r.sighted_coverage:6.2f}{gap:+7.3f}{r.distractor_distance:6.1f}"
        )
    # Position audit: with the correct option balanced round-robin, per-position accuracy
    # should be flat. A spike means residual position bias, not leak.
    import collections

    pos_ok = collections.defaultdict(list)
    for r in per_item:
        if r["chosen"] is not None:
            pos_ok[r["correct"]].append(r["ok"])
    print("\nper-position accuracy (should be flat; correct option was balanced):")
    for p in sorted(pos_ok):
        v = pos_ok[p]
        print(f"   correct={LETTERS[p]}  n={len(v):4}  acc={sum(v) / len(v):.3f}")
    chosen = collections.Counter(r["chosen"] for r in per_item if r["chosen"] is not None)
    print("chosen-option counts:", {LETTERS[k]: v for k, v in sorted(chosen.items())})
    cov = sum(1 for r in per_item if r["chosen"] is not None) / max(len(per_item), 1)
    print(f"\noverall parse coverage: {cov:.3f}  (accuracy is over PARSED items only)")
    print("chance = 0.250; blind >> 0.25 means the PROMPT ALONE identifies the outcome")
    print("families with coverage < 0.80 are NOT interpretable")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
