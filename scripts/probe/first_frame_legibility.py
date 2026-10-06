"""First-frame legibility: which prompt fields are ALSO readable from the image?

A prompt field is safe to delete only if it is redundant with the first frame. O-53's
"The clock shows 3:49" is redundant (the clock is right there); O-18's "refractive index
is 1.92" is not (no frame shows it) and deleting it would make the task unsolvable.

For each recovered slot we mask its value out of the prompt and ask which of four
candidate values belongs in the blank, with candidates drawn from that slot's real
vocabulary. Two arms:

* ``sighted`` - masked prompt + the first frame.
* ``blind``   - masked prompt only.

``sighted`` alone is not enough: a slot with a skewed vocabulary can be guessed from
context. The actionable quantity is **sighted high AND sighted >> blind**, which means the
value was genuinely read off the image. Chance is 0.25 and scoring is exact letter match.

    python first_frame_legibility.py --out /outputs/analysis/legibility.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

LETTERS = ["A", "B", "C", "D"]
ANSWER_RX = re.compile(r"\b([ABCD])\b")


@dataclass
class SlotResult:
    """Legibility of one (family, slot).

    Attributes:
        family: generator directory name.
        slot: slot index within the family's template.
        vocab: distinct values this slot takes.
        truth_example: an example value.
        k: options offered (``min(4, vocab)``).
        chance: ``1 / k`` - the floor both arms are read against.
        n: items probed.
        sighted_acc: accuracy with the first frame (over parsed replies).
        blind_acc: accuracy without it (context-guessing control).
        sighted_cov: parse coverage, sighted arm.
        blind_cov: parse coverage, blind arm.
        verdict: REDUNDANT / NEEDED / GUESSABLE / UNRELIABLE.
    """

    family: str
    slot: int
    vocab: int
    truth_example: str
    k: int = 4
    chance: float = 0.25
    n: int = 0
    sighted_acc: float = 0.0
    blind_acc: float = 0.0
    sighted_cov: float = 0.0
    blind_cov: float = 0.0
    verdict: str = ""

    def to_dict(self) -> dict:
        """Return a JSON-serialisable view."""
        return asdict(self)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--masked", type=Path, default=Path("/outputs/analysis/masked_slots.json"))
    p.add_argument("--vbvr-base", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument("--out", type=Path, default=Path("/outputs/analysis/legibility.json"))
    p.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    p.add_argument(
        "--families",
        type=str,
        default="",
        help="comma-separated FAMILY CODES (G-16, O-7); empty = all with slots. "
        "Matched on the code before the first underscore - a substring match "
        "here silently pulled in G-160/G-162/G-165 when asked for G-16.",
    )
    p.add_argument(
        "--families-file",
        type=Path,
        default=None,
        help="newline- or JSON-list file of exact family directory names",
    )
    p.add_argument("--max-slots", type=int, default=4, help="highest-cardinality slots per family")
    p.add_argument("--n-per-slot", type=int, default=25)
    p.add_argument("--image-px", type=int, default=448)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument("--seed", type=int, default=20260817)
    p.add_argument(
        "--use-groups",
        action="store_true",
        help="mask EVERY occurrence of a value at once (needed when a value repeats)",
    )
    return p.parse_args()


def first_frame(video: Path, px: int):
    """Return the first frame of a clip as a PIL image, or None."""
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return None
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    img = Image.fromarray(frame[:, :, ::-1])
    img.thumbnail((px, px))
    return img


def make_request(item: dict, sighted: bool, processor) -> dict:
    """Build a vLLM request for one arm of one masked-slot item."""
    content: list[dict] = []
    images = []
    content.append(
        {
            "type": "text",
            "text": (
                "A value has been removed from a task description and replaced with ___.\n\n"
                f"DESCRIPTION: {item['masked_prompt']}\n"
            ),
        }
    )
    if sighted:
        content.append({"type": "text", "text": "\nThe first frame of the scene:"})
        content.append({"type": "image"})
        images.append(item["image"])
    opts = "\n".join(f"{LETTERS[i]}. {v}" for i, v in enumerate(item["candidates"]))
    content.append(
        {
            "type": "text",
            "text": (
                f"\nWhich value belongs in the blank?\n{opts}\n\n"
                "Reason briefly, then end your reply with exactly: Answer: <letter>"
            ),
        }
    )
    prompt = processor.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True
    )
    out = {"prompt": prompt}
    if images:
        out["multi_modal_data"] = {"image": images}
    return out


def pick_letter(text: str) -> int | None:
    """Extract the chosen option index from a model reply."""
    m = re.search(r"Answer:\s*([ABCD])", text.strip())
    if m:
        return LETTERS.index(m.group(1))
    hits = ANSWER_RX.findall(text.strip())
    return LETTERS.index(hits[-1]) if hits else None


def main() -> None:
    """Probe slot legibility and write a per-slot report."""
    args = parse_args()
    rng = random.Random(args.seed)
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")

    masked = json.loads(args.masked.read_text())
    wanted = {f.strip() for f in args.families.split(",") if f.strip()}
    exact: set[str] = set()
    if args.families_file:
        raw = args.families_file.read_text().strip()
        exact = (
            set(json.loads(raw))
            if raw.startswith("[")
            else {ln.strip() for ln in raw.splitlines() if ln.strip()}
        )
        logger.info("families-file: %d exact names", len(exact))

    items: list[dict] = []
    meta: dict[tuple[str, int], dict] = {}
    for fam, blob in sorted(masked.items()):
        if not blob["items"]:
            continue
        if exact and fam not in exact:
            continue
        if wanted and fam.split("_")[0] not in wanted:
            continue
        vocab = blob["slot_vocab"]
        source = blob["group_items"] if args.use_groups else blob["items"]
        # highest-cardinality slots carry the most instance information
        order = sorted(range(len(vocab)), key=lambda s: -len(vocab[s]))[: args.max_slots]
        for s in order:
            # k-way, not always 4-way: 12 of the eligible IF families have slots whose whole
            # vocabulary is 2 or 3 values, and skipping them left those families unmeasured.
            # Chance rises to 1/k, which the verdict thresholds account for.
            k = min(4, len(vocab[s]))
            if k < 2:
                continue
            pool = [it for it in source if it["slot"] == s]
            rng.shuffle(pool)
            kept = 0
            for it in pool:
                if kept >= args.n_per_slot:
                    break
                img = first_frame(args.vbvr_base / it["video"], args.image_px)
                if img is None:
                    continue
                others = [v for v in vocab[s] if v != it["truth"]]
                if len(others) < k - 1:
                    continue
                cands = rng.sample(others, k - 1)
                pos = kept % k  # balance the correct option across positions
                cands.insert(pos, it["truth"])
                items.append(
                    {
                        "family": fam,
                        "slot": s,
                        "video": it["video"],
                        "masked_prompt": it["masked_prompt"],
                        "image": img,
                        "candidates": cands,
                        "correct": pos,
                        "k": k,
                    }
                )
                kept += 1
            if kept:
                meta[(fam, s)] = {"vocab": len(vocab[s]), "truth_example": pool[0]["truth"], "k": k}
                logger.info(
                    "%-46s slot %2d  vocab %4d  k %d  items %3d",
                    fam[:46],
                    s,
                    len(vocab[s]),
                    k,
                    kept,
                )

    logger.info("total items %d across %d (family, slot) pairs", len(items), len(meta))

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams

    processor = AutoProcessor.from_pretrained(args.model, trust_remote_code=True)
    llm = LLM(
        model=args.model,
        limit_mm_per_prompt={"image": 1},
        max_model_len=8192,
        gpu_memory_utilization=0.85,
        trust_remote_code=True,
    )
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    per_item = []
    for sighted in (True, False):
        arm = "sighted" if sighted else "blind"
        outs = llm.generate([make_request(it, sighted, processor) for it in items], sp)
        for it, out in zip(items, outs):
            got = pick_letter(out.outputs[0].text)
            per_item.append(
                {
                    "family": it["family"],
                    "slot": it["slot"],
                    "arm": arm,
                    "correct": it["correct"],
                    "chosen": got,
                    "ok": bool(got is not None and got == it["correct"]),
                }
            )
        logger.info("arm %s done", arm)

    results = []
    for (fam, s), m in sorted(meta.items()):
        rows = [r for r in per_item if r["family"] == fam and r["slot"] == s]
        sr = [r for r in rows if r["arm"] == "sighted"]
        br = [r for r in rows if r["arm"] == "blind"]
        sp_ = [r for r in sr if r["chosen"] is not None]
        bp_ = [r for r in br if r["chosen"] is not None]
        k = m["k"]
        res = SlotResult(
            family=fam,
            slot=s,
            vocab=m["vocab"],
            truth_example=m["truth_example"],
            k=k,
            chance=round(1 / k, 4),
            n=len(sr),
        )
        res.sighted_acc = round(sum(r["ok"] for r in sp_) / len(sp_), 4) if sp_ else float("nan")
        res.blind_acc = round(sum(r["ok"] for r in bp_) / len(bp_), 4) if bp_ else float("nan")
        res.sighted_cov = round(len(sp_) / len(sr), 3) if sr else 0.0
        res.blind_cov = round(len(bp_) / len(br), 3) if br else 0.0
        # Thresholds are stated relative to chance, not as absolutes: a 2-value slot has a
        # 0.50 floor, so the old flat 0.60 bar would have called coin-flipping "REDUNDANT".
        hi = res.chance + 0.5 * (1 - res.chance)
        if res.sighted_cov < 0.8 or res.blind_cov < 0.8:
            res.verdict = "UNRELIABLE"
        elif res.sighted_acc >= hi and res.sighted_acc - res.blind_acc >= 0.15:
            res.verdict = "REDUNDANT"  # read off the frame -> safe to delete
        elif res.blind_acc >= hi:
            res.verdict = "GUESSABLE"  # predictable from context, not from the image
        else:
            res.verdict = "NEEDED"  # not recoverable from the frame -> must stay
        results.append(res.to_dict())

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"chance": "1/k, per slot", "results": results, "per_item": per_item}, indent=1)
    )

    print(
        f"\n{'family':40}{'slot':>5}{'vocab':>7}{'k':>3}{'n':>5}{'sighted':>9}{'blind':>7}{'gap':>7}"
        f"{'cov':>6}  verdict     example"
    )
    print("-" * 120)
    for r in results:
        print(
            f"{r['family'].split('_data-gen')[0][:40]:40}{r['slot']:5}{r['vocab']:7}{r['k']:3}{r['n']:5}"
            f"{r['sighted_acc']:9.3f}{r['blind_acc']:7.3f}{r['sighted_acc'] - r['blind_acc']:+7.3f}"
            f"{min(r['sighted_cov'], r['blind_cov']):6.2f}  {r['verdict']:11} "
            f"{r['truth_example'][:18]}"
        )
    vc = defaultdict(int)
    for r in results:
        vc[r["verdict"]] += 1
    print(f"\nverdicts: {dict(vc)}")
    print("REDUNDANT = value is readable from the first frame -> DELETE it from the prompt")
    print("NEEDED    = not recoverable from the frame -> KEEP (deleting breaks the task)")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
