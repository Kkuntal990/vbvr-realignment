#!/usr/bin/env python3
"""Two-alternative forced-choice realism probe for the natural-domain renders.

Realism has been asserted on this project and never measured, which is how a week went
into a restyle route that looked worse in motion than the renders it replaced. This is the
instrument that makes it a number. It runs in two modes, and they answer different
questions:

``arm-vs-arm``
    Show the judge the SAME scene, same camera, same frame, rendered by two arms, and ask
    which looks more like a real photograph. Chance is 0.500. This is a *preference* rate,
    perfectly item-matched by construction -- the only thing that differs between the two
    images is the render flag under test. It says which arm wins; it says nothing about
    whether either one is close to real.

``vs-reference``
    Show our render beside an actual photograph of the same scene and ask which is the
    photograph. 1.000 means ours is trivially detectable; 0.500 means the judge is at
    chance and the render has arrived. This is the absolute anchor, and we only have one
    scene for it -- the hand-edited corn maze verified at 98% cell agreement.

Both modes present every pair TWICE, once in each left/right order, and report the two
orders separately as well as balanced. This is not optional bookkeeping: the blind probe on
this project measured a real position bias in this model family, and an unbalanced
forced-choice number would mostly be reading that bias back.

Accuracy is computed over PARSED replies only, with coverage reported alongside. Scoring an
unparsable reply as a loss is what drove earlier probes below their own chance floor.

Example::

    python scripts/probe/realism_2afc.py \\
        --mode arm-vs-arm \\
        --arm-a /outputs/theme-smoke/realism-v2/base \\
        --arm-b /outputs/theme-smoke/realism-v2/wear \\
        --frames-per-clip 3 \\
        --out /outputs/analysis/realism_2afc_base_vs_wear.json
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ANSWER_RX = re.compile(r"\b([AB])\b")
LETTERS = ("A", "B")


@dataclass
class PairResult:
    """Aggregated 2AFC outcome for one comparison unit (a clip, or a whole arm)."""

    label: str
    n: int = 0
    parsed: int = 0
    # Wins for the *candidate* -- arm B in arm-vs-arm, the reference in vs-reference.
    wins_ab: int = 0
    n_ab: int = 0
    wins_ba: int = 0
    n_ba: int = 0

    @property
    def coverage(self) -> float:
        return self.parsed / self.n if self.n else 0.0

    @property
    def rate_ab(self) -> float | None:
        return self.wins_ab / self.n_ab if self.n_ab else None

    @property
    def rate_ba(self) -> float | None:
        return self.wins_ba / self.n_ba if self.n_ba else None

    @property
    def rate(self) -> float | None:
        """Order-balanced rate: the mean of the two presentation orders.

        Averaging the two ORDERS rather than pooling every judgement keeps a pair that
        failed to parse in one order from silently tilting the result toward whichever
        order survived.
        """
        parts = [r for r in (self.rate_ab, self.rate_ba) if r is not None]
        return sum(parts) / len(parts) if parts else None

    @property
    def position_bias(self) -> float | None:
        """How much the answer moved when only the presentation order changed."""
        if self.rate_ab is None or self.rate_ba is None:
            return None
        return self.rate_ab - self.rate_ba

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "n": self.n,
            "parsed": self.parsed,
            "coverage": round(self.coverage, 3),
            "rate": None if self.rate is None else round(self.rate, 3),
            "rate_ab": None if self.rate_ab is None else round(self.rate_ab, 3),
            "rate_ba": None if self.rate_ba is None else round(self.rate_ba, 3),
            "position_bias": (None if self.position_bias is None else round(self.position_bias, 3)),
        }


@dataclass
class ProbeReport:
    """Everything one probe run produced."""

    mode: str
    model: str
    overall: PairResult
    per_clip: list[PairResult] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "model": self.model,
            "overall": self.overall.to_dict(),
            "per_clip": [p.to_dict() for p in self.per_clip],
            "items": self.items,
            "notes": self.notes,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("arm-vs-arm", "vs-reference"), required=True)
    parser.add_argument("--arm-a", type=Path, help="render root for arm A")
    parser.add_argument("--arm-b", type=Path, help="render root for arm B (the candidate)")
    parser.add_argument(
        "--reference",
        type=Path,
        help="vs-reference mode: a photograph, or a directory of them, of the same scene",
    )
    parser.add_argument("--candidate", type=Path, help="vs-reference mode: render root to test")
    parser.add_argument(
        "--families", type=str, default="", help="comma-separated filter, default all"
    )
    parser.add_argument("--frames-per-clip", type=int, default=3)
    parser.add_argument("--image-px", type=int, default=512)
    parser.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    # 640 and 2048 have both silently truncated a thinking chain on this project. A
    # forced choice needs almost no reasoning, but the Thinking variant emits it anyway.
    parser.add_argument("--max-tokens", type=int, default=3072)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def clip_frames(video: Path, count: int, px: int) -> list:
    """Sample ``count`` frames evenly across a clip, as PIL images.

    Args:
        video: path to an mp4.
        count: how many frames to sample, including first and last.
        px: longest side of each returned image.

    Returns:
        A list of PIL images; empty when the clip cannot be decoded.
    """
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        cap.release()
        return []
    if count <= 1:
        wanted = [0]
    else:
        step = (total - 1) / (count - 1)
        wanted = [int(round(i * step)) for i in range(count)]

    out = []
    for idx in wanted:
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(idx, total - 1))
        ok, frame = cap.read()
        if not ok:
            continue
        img = Image.fromarray(frame[:, :, ::-1])
        img.thumbnail((px, px))
        out.append(img)
    cap.release()
    return out


def load_image(path: Path, px: int):
    """Load a still image, downscaled to ``px`` on its longest side."""
    from PIL import Image

    img = Image.open(path).convert("RGB")
    img.thumbnail((px, px))
    return img


def find_clips(root: Path, families: set[str]) -> dict[str, Path]:
    """Map ``family/sample/variant`` to its clip under a render root."""
    found: dict[str, Path] = {}
    for clip in sorted(root.glob("*/*/variants/*/ground_truth.mp4")):
        family = clip.parts[-5]
        sample = clip.parts[-4]
        variant = clip.parts[-2]
        if families and family not in families:
            continue
        found[f"{family}/{sample}/{variant}"] = clip
    return found


PROMPTS = {
    # Deliberately does NOT mention rendering, CG, or synthesis for the reference mode:
    # naming the hypothesis invites the model to hunt for it. It is asked to identify a
    # photograph, which is the same question a discriminator asks.
    "vs-reference": (
        "One of these two images is a photograph taken with a real camera. The other is "
        "not.\n\nWhich one is the photograph? Consider surface detail, how light behaves, "
        "imperfection, and whether the geometry could physically exist.\n\n"
        "Reason briefly, then end your reply with exactly: Answer: <A or B>"
    ),
    # Preference framing, because neither image is a photograph and asking "which IS a
    # photograph" of two renders forces a judgement the question does not support.
    "arm-vs-arm": (
        "These two images show the same scene, rendered two different ways.\n\n"
        "Which one looks more like a real photograph? Consider surface detail, how light "
        "behaves, imperfection and wear, and material believability.\n\n"
        "Reason briefly, then end your reply with exactly: Answer: <A or B>"
    ),
}


def make_request(left, right, mode: str, processor) -> dict:
    """Build one vLLM forced-choice request from an ordered image pair."""
    content: list[dict] = [
        {"type": "text", "text": "Image A:"},
        {"type": "image"},
        {"type": "text", "text": "\nImage B:"},
        {"type": "image"},
        {"type": "text", "text": "\n" + PROMPTS[mode]},
    ]
    prompt = processor.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True
    )
    return {"prompt": prompt, "multi_modal_data": {"image": [left, right]}}


def pick_letter(text: str) -> int | None:
    """Extract A/B from a reply, preferring the explicit marker, then the LAST mention.

    Taking the last match matters: a truncated thinking block never closes ``</think>``,
    so an early letter is usually the model considering an option, not choosing it.
    """
    match = re.search(r"Answer:\s*([AB])", text)
    if match:
        return LETTERS.index(match.group(1))
    hits = ANSWER_RX.findall(text)
    return LETTERS.index(hits[-1]) if hits else None


def build_items(args: argparse.Namespace, families: set[str]) -> list[dict[str, Any]]:
    """Assemble every (candidate, other) image pair the run will judge."""
    items: list[dict[str, Any]] = []

    if args.mode == "arm-vs-arm":
        if not args.arm_a or not args.arm_b:
            raise SystemExit("arm-vs-arm needs --arm-a and --arm-b")
        left_clips = find_clips(args.arm_a, families)
        right_clips = find_clips(args.arm_b, families)
        shared = sorted(set(left_clips) & set(right_clips))
        missing = sorted(set(left_clips) ^ set(right_clips))
        if missing:
            logger.warning("skipping %d clip(s) present in only one arm", len(missing))
        for key in shared:
            a_frames = clip_frames(left_clips[key], args.frames_per_clip, args.image_px)
            b_frames = clip_frames(right_clips[key], args.frames_per_clip, args.image_px)
            # Frame i of one arm must be compared with frame i of the other or the pair
            # is no longer item-matched and the whole design collapses.
            for idx, (fa, fb) in enumerate(zip(a_frames, b_frames)):
                items.append({"clip": key, "frame": idx, "baseline": fa, "candidate": fb})
        return items

    if not args.reference or not args.candidate:
        raise SystemExit("vs-reference needs --reference and --candidate")
    refs = (
        sorted(p for p in args.reference.iterdir() if p.suffix.lower() in {".png", ".jpg"})
        if args.reference.is_dir()
        else [args.reference]
    )
    if not refs:
        raise SystemExit(f"no reference images under {args.reference}")
    cand_clips = find_clips(args.candidate, families)
    for key, clip in sorted(cand_clips.items()):
        frames = clip_frames(clip, args.frames_per_clip, args.image_px)
        for idx, frame in enumerate(frames):
            for ref in refs:
                items.append(
                    {
                        "clip": key,
                        "frame": idx,
                        "reference": ref.name,
                        # In this mode the REFERENCE is the thing a correct judge picks.
                        "baseline": frame,
                        "candidate": load_image(ref, args.image_px),
                    }
                )
    return items


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    families = {f.strip() for f in args.families.split(",") if f.strip()}

    items = build_items(args, families)
    if not items:
        raise SystemExit("no items built -- check the render roots")
    logger.info("built %d image pairs", len(items))

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams

    processor = AutoProcessor.from_pretrained(args.model, trust_remote_code=True)
    llm = LLM(
        model=args.model,
        limit_mm_per_prompt={"image": 2},
        max_model_len=8192,
        gpu_memory_utilization=0.85,
        trust_remote_code=True,
    )
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

    # Both orders in one batch. Building them together keeps the two orders on identical
    # items; running them as separate passes would let a decode difference ride along.
    requests, meta = [], []
    for item in items:
        requests.append(make_request(item["baseline"], item["candidate"], args.mode, processor))
        meta.append((item, "ab", 1))  # candidate is B
        requests.append(make_request(item["candidate"], item["baseline"], args.mode, processor))
        meta.append((item, "ba", 0))  # candidate is A

    outs = llm.generate(requests, sp)

    overall = PairResult(label="overall")
    per_clip: dict[str, PairResult] = {}
    rows: list[dict[str, Any]] = []
    for (item, order, candidate_index), out in zip(meta, outs):
        chosen = pick_letter(out.outputs[0].text)
        clip = per_clip.setdefault(item["clip"], PairResult(label=item["clip"]))
        for bucket in (overall, clip):
            bucket.n += 1
            if chosen is None:
                continue
            bucket.parsed += 1
            won = int(chosen == candidate_index)
            if order == "ab":
                bucket.n_ab += 1
                bucket.wins_ab += won
            else:
                bucket.n_ba += 1
                bucket.wins_ba += won
        rows.append(
            {
                "clip": item["clip"],
                "frame": item["frame"],
                "order": order,
                "chosen": None if chosen is None else LETTERS[chosen],
                "candidate_won": None if chosen is None else bool(chosen == candidate_index),
                **({"reference": item["reference"]} if "reference" in item else {}),
            }
        )

    notes = []
    if overall.coverage < 0.8:
        notes.append(
            f"LOW COVERAGE {overall.coverage:.2f} -- treat every number here as unreliable "
            "and re-run with a larger --max-tokens."
        )
    if overall.position_bias is not None and abs(overall.position_bias) > 0.15:
        notes.append(
            f"POSITION BIAS {overall.position_bias:+.3f} between presentation orders; the "
            "balanced rate is the only one worth quoting."
        )
    if args.mode == "arm-vs-arm":
        notes.append("Rate is the share of judgements preferring ARM B. 0.500 is no difference.")
    else:
        notes.append(
            "Rate is the judge's accuracy at finding the real photograph. 1.000 means our "
            "render is trivially detectable; 0.500 means it is indistinguishable."
        )

    report = ProbeReport(
        mode=args.mode,
        model=args.model,
        overall=overall,
        per_clip=[per_clip[k] for k in sorted(per_clip)],
        items=rows,
        notes=notes,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report.to_dict(), indent=2))

    logger.info("mode=%s  n=%d  coverage=%.3f", args.mode, overall.n, overall.coverage)
    logger.info(
        "rate=%s (ab=%s ba=%s)",
        f"{overall.rate:.3f}" if overall.rate is not None else "n/a",
        f"{overall.rate_ab:.3f}" if overall.rate_ab is not None else "n/a",
        f"{overall.rate_ba:.3f}" if overall.rate_ba is not None else "n/a",
    )
    for note in notes:
        logger.info("NOTE %s", note)
    logger.info("wrote %s", args.out)


if __name__ == "__main__":
    main()
