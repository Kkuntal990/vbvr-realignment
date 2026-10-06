"""Constant-prompt disclosure: does a family's fixed prompt do the reasoning for the model?

30 reorg-untouched families emit a **byte-identical prompt for all 1,000 clips**. They carry
0 bits of instance information, so blind solvability sits at chance by construction and the
slot machinery has nothing to bite on - the whole field-recovery / legibility route is
inapplicable to them. That does not make their prompts harmless. A constant prompt can still
hand over the *rule* ("the ball reflects off each wall preserving the angle, then settles at
the lowest point"), in which case the model copies a scripted procedure instead of deriving
one, which is exactly the failure Component 2 exists to remove.

So the measurement changes shape. Decompose what the text contributes into two parts, both as
a k-way forced choice over final frames with the **first frame present in every arm**:

* ``minimal`` - first frame + "predict the final frame"  -> floor
* ``goal``    - first frame + a goal-only rewrite        -> + task specification
* ``full``    - first frame + the shipped prompt         -> + procedure disclosure

  spec_value = goal - minimal    the prompt is needed to pose the task at all (LEGITIMATE)
  disclosure = full - goal       the prompt does the reasoning for the model (REMOVABLE)

A family with a large ``disclosure`` is teaching transcription and is a rewrite target. A
family with large ``spec_value`` and ~0 ``disclosure`` already has a clean prompt: leave it.

Two things keep this honest:

* the goal-only rewrite is produced by the same model in a text-only pass and **written into
  the report**, so every arm is auditable instead of asserted;
* distractors are the three sibling clips whose FIRST frames are nearest the query's, so a
  model cannot win by matching static scene layout instead of reasoning about it. Random
  distractors make all three arms look strong and compress the very delta being measured.

Scoring is exact letter match over PARSED replies with coverage reported - no judge model,
which matters because this project's VLM judge is disproven for grading free text.

    python constant_prompt_disclosure.py --families-file /outputs/analysis/const_families.json
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

csv.field_size_limit(10**9)
LETTERS = ["A", "B", "C", "D"]
ANSWER_RX = re.compile(r"\b([ABCD])\b")
ARMS = ("minimal", "goal", "full")

MINIMAL_TASK = "Predict what this scene looks like after the action it depicts is carried out."

REWRITE_INSTRUCTION = """Below is a task description shipped with a video-generation training clip.

DESCRIPTION:
{prompt}

Rewrite it so it states ONLY THE GOAL - what the finished scene must show - and removes every
part that explains HOW to get there: transition rules, physics, ordering rules, step-by-step
procedures, worked examples, and any statement of the outcome itself.

Keep every noun that names an object, colour or marker actually visible in the scene: without
those the reader cannot tell what the words refer to. Do not add information. Do not invent.
Keep it to one short paragraph.

Then classify the ORIGINAL description as exactly one of:
  GOAL_ONLY          - it already states only the goal
  STATES_RULE        - it states the rule or physics governing the change
  SCRIPTS_PROCEDURE  - it gives an ordered procedure to follow
  STATES_OUTCOME     - it says what the final scene contains

End your reply with exactly these two lines and nothing after them:
CLASS: <one label>
REWRITE: <the rewritten description on a single line>"""


@dataclass
class FamilyResult:
    """Disclosure decomposition for one constant-prompt generator.

    Attributes:
        family: generator directory name.
        n: items probed per arm.
        minimal_acc: accuracy with no task text (floor).
        goal_acc: accuracy with the goal-only rewrite.
        full_acc: accuracy with the shipped prompt.
        spec_value: ``goal_acc - minimal_acc`` - legitimate task specification.
        disclosure: ``full_acc - goal_acc`` - reasoning the text performs for the model.
        coverage: worst per-arm parse coverage.
        distractor_distance: mean pixel distance between the k candidates.
        first_frame_gap: mean pixel distance from the query's first frame to the
            distractors' - low means the candidates really are the same kind of scene.
        prompt_chars: length of the shipped prompt.
        rewrite_chars: length of the goal-only rewrite.
        prompt_class: the model's classification of the shipped prompt.
        verdict: DISCLOSING / CLEAN / ILL_POSED / UNRELIABLE.
    """

    family: str
    n: int = 0
    minimal_acc: float = 0.0
    goal_acc: float = 0.0
    full_acc: float = 0.0
    spec_value: float = 0.0
    disclosure: float = 0.0
    coverage: float = 0.0
    distractor_distance: float = 0.0
    first_frame_gap: float = 0.0
    prompt_chars: int = 0
    rewrite_chars: int = 0
    prompt_class: str = ""
    verdict: str = ""

    def to_dict(self) -> dict:
        """Return a JSON-serialisable view."""
        return asdict(self)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--metadata", type=Path, default=Path("/outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv")
    )
    p.add_argument("--vbvr-base", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument(
        "--families-file", type=Path, default=Path("/outputs/analysis/const_families.json")
    )
    p.add_argument("--out", type=Path, default=Path("/outputs/analysis/const_disclosure.json"))
    p.add_argument("--model", type=str, default="Qwen/Qwen3-VL-8B-Thinking")
    p.add_argument("--n-per-family", type=int, default=30)
    p.add_argument(
        "--pool-per-family", type=int, default=90, help="clips decoded to draw distractors from"
    )
    p.add_argument("--image-px", type=int, default=448)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument(
        "--rewrite-tokens",
        type=int,
        default=8192,
        help="thinking budget for the rewrite pass; 2048 was not "
        "enough and produced PARSE_FAIL on 27 of 30 families",
    )
    p.add_argument(
        "--goal-overrides",
        type=Path,
        default=None,
        help="JSON {family_code: goal_only_prompt} used INSTEAD of the model's rewrite. "
        "For families whose rewrite pass fails, and for auditing: the goal arm is the "
        "thing the disclosure number is measured against, so it has to be readable.",
    )
    p.add_argument("--seed", type=int, default=20260820)
    return p.parse_args()


def frames(video: Path, px: int):
    """Return ``(first, final)`` frames of a clip as PIL images, or None."""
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


def load_families(path: Path) -> list[str]:
    """Read the exact generator directory names to probe."""
    raw = path.read_text().strip()
    if raw.startswith("["):
        return list(json.loads(raw))
    return [ln.strip() for ln in raw.splitlines() if ln.strip()]


def build_items(
    family: str, rels: list[str], args: argparse.Namespace, rng: random.Random
) -> list[dict]:
    """Build forced-choice items whose distractors are the nearest sibling scenes.

    Args:
        family: generator directory name.
        rels: ``video`` column values belonging to this family.
        args: parsed arguments.
        rng: seeded RNG.

    Returns:
        Items ready for :func:`make_request`.
    """
    import numpy as np

    rng.shuffle(rels)
    decoded: dict[str, tuple] = {}
    for rel in rels[: args.pool_per_family]:
        got = frames(args.vbvr_base / rel, args.image_px)
        if got:
            decoded[rel] = got
    keys = list(decoded)
    if len(keys) < 8:
        logger.warning("%s: only %d decodable clips - skipped", family, len(keys))
        return []

    # Thumbprint on the FIRST frame: distractors must come from scenes that start as much
    # like the query as possible, otherwise picking the right final frame is scene matching.
    def thumb(img):
        return np.asarray(img.convert("L").resize((64, 64)), dtype=np.float32)

    firsts = {k: thumb(decoded[k][0]) for k in keys}
    finals = {k: thumb(decoded[k][1]) for k in keys}

    items = []
    for kept, rel in enumerate(keys[: args.n_per_family]):
        others = sorted(
            (k for k in keys if k != rel),
            key=lambda k: float(np.abs(firsts[k] - firsts[rel]).mean()),
        )
        # Nearest-first-frame siblings, but drop any whose FINAL frame is a near-duplicate of
        # the truth: those items are unanswerable for reasons unrelated to the prompt (the
        # blind probe hit exactly this on O-18/O-19).
        distract = [k for k in others if float(np.abs(finals[k] - finals[rel]).mean()) >= 2.0][:3]
        k_way = len(distract) + 1
        if k_way < 2:
            continue
        pos = kept % k_way
        cands = list(distract)
        cands.insert(pos, rel)
        dists = [
            float(np.abs(finals[a] - finals[b]).mean())
            for i, a in enumerate(cands)
            for b in cands[i + 1 :]
        ]
        # How close are the distractor SCENES to the query's? This is the validity number.
        # If the four candidates start from visibly different scenes, the right final frame
        # can be picked by matching static content and the item measures nothing about
        # reasoning - which is what the first run did on 12 of 21 families.
        first_gap = sum(float(np.abs(firsts[k] - firsts[rel]).mean()) for k in distract) / len(
            distract
        )
        items.append(
            {
                "family": family,
                "rel": rel,
                "first": decoded[rel][0],
                "candidates": [decoded[c][1] for c in cands],
                "correct": pos,
                "k": k_way,
                "distance": sum(dists) / len(dists),
                "first_gap": first_gap,
            }
        )
    return items


def make_request(item: dict, task_text: str, processor) -> dict:
    """Build a vLLM request for one arm of one item."""
    content: list[dict] = [
        {
            "type": "text",
            "text": (
                "You are given a visual reasoning task and several candidate FINAL frames.\n\n"
                f"TASK: {task_text}\n"
            ),
        },
        {"type": "text", "text": "\nThe FIRST frame of the scene:"},
        {"type": "image"},
    ]
    images = [item["first"]]
    letters = ", ".join(LETTERS[: item["k"]])
    content.append({"type": "text", "text": f"\nCandidate final frames, in order {letters}:"})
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


def pick_letter(text: str, k: int) -> int | None:
    """Extract the chosen option index, restricted to the k offered letters."""
    tail = text.split("</think>")[-1].strip() or text.strip()
    valid = set(LETTERS[:k])
    m = re.search(r"Answer:\s*([ABCD])", tail)
    if m and m.group(1) in valid:
        return LETTERS.index(m.group(1))
    hits = [h for h in ANSWER_RX.findall(tail) if h in valid]
    return LETTERS.index(hits[-1]) if hits else None


def parse_rewrite(text: str, fallback: str) -> tuple[str, str]:
    """Pull ``CLASS`` and ``REWRITE`` out of a rewrite reply.

    Searches the WHOLE reply, not just the post-``</think>`` tail. A thinking model that
    runs out of budget never closes its think block, so splitting on ``</think>`` and
    taking the last piece hands back the raw reasoning - which is how the first run
    scored 27 of 30 families as PARSE_FAIL and one as a 1,420-character "rewrite" of a
    271-character prompt. Takes the LAST match of each marker, so a plan stated mid-thought
    loses to the final answer, and anchors the rewrite to its own line rather than letting
    ``re.S`` swallow every trailing word.

    Args:
        text: the model's full reply.
        fallback: prompt to return when nothing parseable is present.

    Returns:
        ``(class label, rewritten prompt)``.
    """
    cls = ""
    hits = re.findall(r"CLASS:\s*([A-Z_]+)", text)
    if hits:
        cls = hits[-1]
    hits = re.findall(r"REWRITE:[ \t]*(.+)", text)
    rewrite = " ".join(hits[-1].split()) if hits else ""
    if len(rewrite) < 15 or len(rewrite) > 3 * len(fallback) + 200:
        logger.warning(
            "rewrite unusable (%d chars) - falling back to the shipped prompt", len(rewrite)
        )
        return cls or "PARSE_FAIL", fallback
    return cls or "UNPARSED", rewrite


def main() -> None:
    """Run the three-arm disclosure probe and write a per-family report."""
    args = parse_args()
    rng = random.Random(args.seed)
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")

    wanted = load_families(args.families_file)
    logger.info("probing %d constant-prompt families", len(wanted))

    byfam: dict[str, list[str]] = {f: [] for f in wanted}
    prompts: dict[str, str] = {}
    with args.metadata.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            fam = row["video"].split("/")[0]
            if fam in byfam:
                byfam[fam].append(row["video"])
                prompts.setdefault(fam, row["prompt"])

    # The premise of this probe is that the prompt really is constant. Verify it rather than
    # trusting the upstream slot count.
    with args.metadata.open(newline="", encoding="utf-8") as fh:
        distinct: dict[str, set] = {f: set() for f in wanted}
        for row in csv.DictReader(fh):
            fam = row["video"].split("/")[0]
            if fam in distinct:
                distinct[fam].add(row["prompt"])
    for fam in list(wanted):
        if len(distinct[fam]) != 1:
            logger.error(
                "%s has %d distinct prompts - NOT constant, dropped", fam, len(distinct[fam])
            )
            wanted.remove(fam)

    items: list[dict] = []
    for fam in wanted:
        got = build_items(fam, byfam[fam], args, rng)
        items.extend(got)
        logger.info("%-52s items %3d", fam.split("_data-gen")[0][:52], len(got))
    logger.info("total %d items over %d families", len(items), len(wanted))

    from transformers import AutoProcessor
    from vllm import LLM, SamplingParams

    processor = AutoProcessor.from_pretrained(args.model, trust_remote_code=True)
    llm = LLM(
        model=args.model,
        limit_mm_per_prompt={"image": 5},
        max_model_len=16384,
        gpu_memory_utilization=0.85,
        trust_remote_code=True,
    )

    # Pass 1 (text only): produce and record the goal-only rewrite for every family.
    rw_sp = SamplingParams(temperature=0.0, max_tokens=args.rewrite_tokens)
    rw_reqs = [
        {
            "prompt": processor.apply_chat_template(
                [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": REWRITE_INSTRUCTION.format(prompt=prompts[f])}
                        ],
                    }
                ],
                tokenize=False,
                add_generation_prompt=True,
            )
        }
        for f in wanted
    ]
    overrides: dict[str, str] = {}
    if args.goal_overrides:
        overrides = json.loads(args.goal_overrides.read_text())
        logger.info("goal-arm overrides supplied for %d families", len(overrides))

    rw_out = llm.generate(rw_reqs, rw_sp)
    goal_text: dict[str, str] = {}
    prompt_class: dict[str, str] = {}
    raw_replies: dict[str, str] = {}
    for fam, out in zip(wanted, rw_out):
        raw_replies[fam] = out.outputs[0].text
        cls, rewrite = parse_rewrite(out.outputs[0].text, prompts[fam])
        code = fam.split("_")[0]
        if code in overrides:
            rewrite, cls = overrides[code], f"{cls}/OVERRIDE"
        prompt_class[fam] = cls
        goal_text[fam] = rewrite
        logger.info(
            "%-46s %-18s %4d -> %4d chars",
            fam.split("_data-gen")[0][:46],
            cls,
            len(prompts[fam]),
            len(rewrite),
        )

    # A family that fell back to its shipped prompt has goal == full, so its disclosure is
    # 0.000 by construction and measures nothing. Refuse to report that as a result: the
    # first run silently did exactly this for 27 of 30 families.
    # An override that equals the prompt is DELIBERATE - three of these families are already
    # goal-only, and their ~0.000 disclosure is a null control, not a parse failure. Only an
    # unrequested identity means the rewrite pass fell back.
    failed = [f for f in wanted if goal_text[f] == prompts[f] and f.split("_")[0] not in overrides]
    if failed:
        logger.error(
            "%d/%d families produced no usable goal-only rewrite: %s",
            len(failed),
            len(wanted),
            [f.split("_")[0] for f in failed],
        )
    if len(failed) > len(wanted) // 3:
        raise SystemExit(
            f"{len(failed)}/{len(wanted)} rewrites unusable - the goal arm would be a copy "
            "of the full arm for most families. Fix the rewrite pass before spending the "
            "multimodal budget."
        )
    wanted = [f for f in wanted if f not in failed]
    items = [it for it in items if it["family"] in wanted]
    logger.info("proceeding with %d families, %d items", len(wanted), len(items))

    # Pass 2 (multimodal): the three arms.
    sp = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)
    per_item: list[dict] = []
    for arm in ARMS:

        def task_for(it: dict, arm: str = arm) -> str:
            if arm == "minimal":
                return MINIMAL_TASK
            return goal_text[it["family"]] if arm == "goal" else prompts[it["family"]]

        outs = llm.generate([make_request(it, task_for(it), processor) for it in items], sp)
        for it, out in zip(items, outs):
            got = pick_letter(out.outputs[0].text, it["k"])
            per_item.append(
                {
                    "family": it["family"],
                    "rel": it["rel"],
                    "arm": arm,
                    "k": it["k"],
                    "correct": it["correct"],
                    "chosen": got,
                    "ok": bool(got is not None and got == it["correct"]),
                }
            )
        logger.info("arm %s done", arm)

    results = []
    for fam in wanted:
        rows = [r for r in per_item if r["family"] == fam]
        if not rows:
            continue
        res = FamilyResult(
            family=fam,
            n=len([r for r in rows if r["arm"] == "full"]),
            prompt_chars=len(prompts[fam]),
            rewrite_chars=len(goal_text[fam]),
            prompt_class=prompt_class[fam],
        )
        covs = []
        acc: dict[str, float] = {}
        for arm in ARMS:
            ar = [r for r in rows if r["arm"] == arm]
            parsed = [r for r in ar if r["chosen"] is not None]
            acc[arm] = (
                round(sum(r["ok"] for r in parsed) / len(parsed), 4) if parsed else float("nan")
            )
            covs.append(len(parsed) / len(ar) if ar else 0.0)
        res.minimal_acc, res.goal_acc, res.full_acc = acc["minimal"], acc["goal"], acc["full"]
        res.spec_value = round(res.goal_acc - res.minimal_acc, 4)
        res.disclosure = round(res.full_acc - res.goal_acc, 4)
        res.coverage = round(min(covs), 3)
        fam_items = [it for it in items if it["family"] == fam]
        res.distractor_distance = round(sum(i["distance"] for i in fam_items) / len(fam_items), 2)
        res.first_frame_gap = round(sum(i["first_gap"] for i in fam_items) / len(fam_items), 2)
        # CEILING is checked before anything else and is not a soft caveat: when the minimal
        # arm - first frame, no task text whatsoever - already scores near the top, the item
        # set has no room left for the prompt to add anything, so neither spec_value nor
        # disclosure means what its name says. The first run reported +0.346 "disclosure"
        # for a family whose minimal arm sat at 0.967.
        if res.coverage < 0.8 or res.distractor_distance < 2.0:
            res.verdict = "UNRELIABLE"
        elif res.minimal_acc >= 0.70:
            res.verdict = "CEILING"
        elif res.disclosure >= 0.15:
            res.verdict = "DISCLOSING"  # the text is doing the reasoning -> rewrite target
        elif res.spec_value >= 0.15:
            res.verdict = "CLEAN"  # the text poses the task and stops -> leave alone
        else:
            res.verdict = "ILL_POSED"  # neither arm beats the floor -> prompt is not the lever
        results.append(res.to_dict())

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "arms": list(ARMS),
                "minimal_task": MINIMAL_TASK,
                "prompts": {f: prompts[f] for f in wanted},
                "goal_rewrites": goal_text,
                "rewrite_replies": raw_replies,
                "results": results,
                "per_item": per_item,
            },
            indent=1,
        )
    )

    print(
        f"\n{'family':44}{'n':>4}{'min':>7}{'goal':>7}{'full':>7}{'spec':>8}{'discl':>8}"
        f"{'cov':>6}{'dist':>7}{'fgap':>7}  {'class':18} verdict"
    )
    print("-" * 136)
    for r in sorted(results, key=lambda r: -r["disclosure"]):
        print(
            f"{r['family'].split('_data-gen')[0][:44]:44}{r['n']:4}{r['minimal_acc']:7.3f}"
            f"{r['goal_acc']:7.3f}{r['full_acc']:7.3f}{r['spec_value']:+8.3f}{r['disclosure']:+8.3f}"
            f"{r['coverage']:6.2f}{r['distractor_distance']:7.1f}{r['first_frame_gap']:7.1f}  "
            f"{r['prompt_class'][:18]:18} {r['verdict']}"
        )
    n_ceiling = sum(1 for r in results if r["verdict"] == "CEILING")
    print(
        f"\nCEILING    = the minimal arm (no task text) already scores >= 0.70, so this family "
        f"measures nothing  [{n_ceiling}/{len(results)}]"
    )
    print("DISCLOSING = shipped prompt beats a goal-only rewrite -> the text reasons FOR the model")
    print("CLEAN      = the prompt poses the task and adds nothing more -> leave it alone")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
