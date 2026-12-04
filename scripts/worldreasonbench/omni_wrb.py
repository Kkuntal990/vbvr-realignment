"""Generate WorldReasonBench videos with Gemini Omni: raw benchmark prompt vs planner prompt.

For each item the script:

1. prepares the first frame (centre crop to exact 16:9, resize to 1280x720);
2. asks a reasoning model (``gemini-3.1-pro-preview``) to *solve* the item from the image and the
   item's Difficult prompt only (never the benchmark's QA), and to write a timed, single-shot
   Omni prompt (the "plan");
3. calls Omni image-to-video twice: arm ``raw`` with the Difficult prompt verbatim, arm ``plan``
   with the planner's prompt. Both at 720p, 16:9, ``duration`` 8 s, ``thinking_level`` high.

Outputs go to ``outputs/wrb-omni/<item>/``: ``first_frame.png``, ``plan.json``,
``<arm>.mp4`` and a sanitised ``<arm>.request.json`` / ``<arm>.log.json`` (no media, no keys).
Runs are idempotent: an existing mp4 is never regenerated unless ``--force``.

Usage:
    python scripts/worldreasonbench/omni_wrb.py --items wk/046 hc/001 lr/099 lr/064 ib/066
"""

import argparse
import concurrent.futures
import glob
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import omni_client as client  # noqa: E402

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
WRB = ROOT / "outputs/external-benchmarks/worldreasonbench"
OUT = ROOT / "outputs/wrb-omni"
SPLITS = {
    "wk": ("world_knowledge", "hf/other/world_knowledge"),
    "hc": ("human_centric", "hf/other/human_centric"),
    "lr": ("logic_reasoning", "hf/logic"),
    "ib": ("information_based_reasoning", "hf/other/information_based_reasoning"),
}
DURATION_S = 8
PLANNER_KEYS = ["key-02", "key-03", "key-04", "key-05"]
FALLBACK_TEXT_MODEL = "gemini-3-flash-preview"
CALL_TIMEOUT_S = 480.0

PLANNER_PROMPT = """You are the director and problem-solver for one image-to-video generation.

The attached image is the exact first frame of the video. The task prompt for the video is:
<<<{task}>>>

A video model will animate this exact image into ONE continuous {dur}-second shot at 720p.
It renders well but reasons poorly, so you must do the reasoning and then direct it.

Work in this order:
1. inventory: list the key objects, people and their positions, and transcribe every piece of
   visible text exactly as written.
2. task: one line stating what the prompt is really asking for.
3. solution: solve it. Decide what correctly happens next and why. For any calculation, derive
   the exact result step by step and double-check it. For physics, chemistry or everyday
   situations, state the realistic outcome, including intermediate stages in the right order.
4. mechanism: one or two sentences on the physical, causal or logical reason.
5. beats: 3 to 5 timed beats that together cover 0-{dur} s, written like "0-2s". Each beat is
   one visible event led by a process verb (falls, pours, swirls, writes, turns). Show the
   intermediate steps before the result; never jump straight to the answer. The last beat is
   the end state holding still for about 1.5-2 s.
6. final_state: the exact end configuration of the scene.
7. onscreen_text: only if the task needs written work (maths, science, diagrams), at most 4 short
   strings to be written verbatim, in order, ending with the final answer. Otherwise an empty list.
8. invariants: what must stay unchanged (object count, layout, existing text and drawings,
   identity and clothing of people, background).
9. omni_prompt: the final prompt for the video model, 90-170 words (up to 200 if onscreen_text
   is used), present tense, plain prose, no markdown, no bullet points. Structure it exactly as:
   - Start with "In a single continuous shot with a static, locked-off camera:" and one sentence
     naming the scene and key objects as they appear in the image.
   - Then the beats, each prefixed with its timecode in square brackets, e.g. "[0-2s] ...".
   - One sentence with the mechanism (why it happens).
   - If onscreen_text is non-empty: say where it is written, in which handwriting or style
     matching the image, and give each string in double quotes, exactly, in order; the final
     answer is circled or boxed. Existing text and drawings stay unchanged.
   - One sentence with the invariants.
   - End with negatives suited to the task, always including: no scene cuts, no camera movement,
     no captions or subtitles, no music, no voice-over, and no unrelated new objects or people.
   - Final sentence: "Use this image as the starting frame."
   Do not mention benchmarks, questions, grading or this planning process.
"""

PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "inventory": {"type": "string"},
        "task": {"type": "string"},
        "solution": {"type": "string"},
        "mechanism": {"type": "string"},
        "beats": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"t": {"type": "string"}, "event": {"type": "string"}},
                "required": ["t", "event"],
            },
        },
        "final_state": {"type": "string"},
        "onscreen_text": {"type": "array", "items": {"type": "string"}},
        "invariants": {"type": "array", "items": {"type": "string"}},
        "omni_prompt": {"type": "string"},
    },
    "required": [
        "inventory", "task", "solution", "mechanism", "beats",
        "final_state", "onscreen_text", "invariants", "omni_prompt",
    ],
}  # fmt: skip


PLANNER_PROMPT_V2 = """You are the director and problem-solver for one image-to-video generation.

The attached image is the exact first frame of the video. The task prompt for the video is:
<<<{task}>>>

A video model will animate this exact image into ONE continuous {dur}-second shot at 720p.
It renders well but reasons poorly, so you must do the reasoning and then direct it.

Work in this order:
1. inventory: list the key objects, people and their positions, and transcribe every piece of
   visible text exactly as written.
2. task: one line stating what the prompt is really asking for.
3. solution: solve it. Decide what correctly happens next and why. For any calculation, derive
   the exact result step by step and double-check it. For physics, chemistry or everyday
   situations, state the realistic outcome, including intermediate stages in the right order.
4. mechanism: one or two sentences on the physical, causal or logical reason.
5. camera: choose the camera for THIS task. Keep a static, locked-off camera only if every object
   that matters stays inside the frame for the whole clip. If anything that matters leaves the
   frame (falls, rolls, flies, walks away) or the outcome happens elsewhere, use ONE smooth,
   continuous camera move (tilt, pan, pull back or follow) that keeps it in view and ends framed
   on the final outcome. Never cut. Say which camera you chose and why in one sentence.
6. beats: 3 to 5 timed beats that together cover 0-{dur} s, written like "0-2s". Show the COMPLETE
   process, from the first change to the final outcome, inside the clip:
   - The first visible change starts within the first second.
   - Real-time speed; never slow motion. If the real process is longer than {dur} s (a reaction,
     growth, cooking, a walk across a room), compress it as one smooth continuous time-lapse so
     every stage appears.
   - Each beat is a visible event led by a process verb (falls, pours, swirls, writes, turns);
     show intermediate steps before the result, never jump straight to the answer.
   - The final outcome is reached by about {reach} s and held for at most 1 s.
   - Nothing moves by itself unless physics moves it: if a person must act, show the hand or
     person doing it.
7. final_state: the exact end configuration, which must be visible in the final frame.
8. onscreen_text: only if the task needs written work (maths, science, diagrams), at most 4 short
   strings to be written verbatim, in order, ending with the final answer. Otherwise an empty list.
9. invariants: what must stay unchanged (object count, existing text and drawings, identity and
   clothing of people, background).
10. omni_prompt: the final prompt for the video model, 90-170 words (up to 200 if onscreen_text
   is used), present tense, plain prose, no markdown, no bullet points. Structure it exactly as:
   - Start with "In a single continuous shot with no cuts," then the camera from step 5 in plain
     words (for example "the camera smoothly tilts down to follow the falling objects" or "a
     static, locked-off camera"), then one sentence naming the scene and key objects as they
     appear in the image.
   - Then the beats, each prefixed with its timecode in square brackets, e.g. "[0-2s] ...", using
     speed words where they matter ("quickly", "at normal speed", "in a fast time-lapse").
   - One sentence with the mechanism (why it happens).
   - If onscreen_text is non-empty: say where it is written, in which handwriting or style
     matching the image, and give each string in double quotes, exactly, in order; the final
     answer is circled or boxed. Existing text and drawings stay unchanged.
   - One sentence with the invariants and that the final outcome is clearly visible at the end.
   - End with negatives suited to the task, always including: no scene cuts, no slow motion, no
     captions or subtitles, no music, no voice-over, and no unrelated new objects or people.
   - Final sentence: "Use this image as the starting frame."
   Do not mention benchmarks, questions, grading or this planning process.
"""

PLAN_SCHEMA_V2: dict[str, Any] = {
    **PLAN_SCHEMA,
    "properties": {**PLAN_SCHEMA["properties"], "camera": {"type": "string"}},
    "required": [*PLAN_SCHEMA["required"], "camera"],
}
PLANNERS = {
    # name: (template, schema, plan file, video arm)
    "v1": (PLANNER_PROMPT, PLAN_SCHEMA, "plan.json", "plan"),
    "v2": (PLANNER_PROMPT_V2, PLAN_SCHEMA_V2, "plan_v2.json", "plan2"),
}


def load_item(item: str) -> dict[str, Any]:
    """Row of ``item`` (``"lr/099"``) from the full WorldReasonBench rows, plus its image path."""
    dim, idx = item.split("/")
    split, img_dir = SPLITS[dim]
    rows = json.loads((WRB / f"hf/full_{split}.json").read_text())
    row = rows[int(idx)]
    image = Path(glob.glob(str(WRB / img_dir / f"{int(idx):03d}.*"))[0])
    return {"item": item, "row": row, "image": image}


def prepare_first_frame(src: Path, dest: Path) -> Path:
    """Centre-crop ``src`` to exactly 16:9 and resize to 1280x720 (items are chosen near 16:9)."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if w / h > 16 / 9:
        nw = round(h * 16 / 9)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = round(w * 9 / 16)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    im.resize((1280, 720), Image.LANCZOS).save(dest)
    return dest


def plan(
    first: Path,
    task: str,
    keys: list[client.Key],
    dest: Path,
    model: str = client.TEXT_MODEL,
    planner: str = "v1",
) -> dict[str, Any]:
    """Ask the planner to solve the item and write the Omni prompt; cache it in ``dest``.

    A text call is safe to resend, so a timeout or failure moves on to the next key.
    """
    if dest.exists():
        return json.loads(dest.read_text())
    template, schema, _, _ = PLANNERS[planner]
    text = template.format(task=task, dur=DURATION_S, reach=DURATION_S - 1.5)
    body = client.json_request([first], text, schema, model=model)
    errors = []
    for key in keys:
        try:
            response, log = client.interact(body, key, timeout=900.0, attempts=2, base_delay=20.0)
            result = json.loads(client.output_text(response))
        except (client.GoogleApiError, client.UnknownOutcomeError, ValueError) as exc:
            errors.append(str(exc)[:200])
            logger.warning("planner failed on %s: %s", key.name, str(exc)[:200])
            continue
        result["_log"] = {**log, "earlier_errors": errors}
        result["_model"] = model
        result["_planner"] = planner
        result["_planner_image"] = first.name
        dest.write_text(json.dumps(result, indent=2, ensure_ascii=False))
        return result
    raise RuntimeError(f"planner failed on every key: {errors}")


def generate(
    first: Path, prompt: str, keys: list[client.Key], stem: Path, force: bool
) -> dict[str, Any]:
    """One Omni image-to-video draw; writes ``stem.mp4`` and sanitised request/log JSON.

    A call still pending after ``CALL_TIMEOUT_S`` is treated as stalled (successful calls today:
    median ~110 s) and resubmitted on the next key, at most ``len(keys)`` times; each stalled call
    is logged as "no draw". Non-retryable HTTP errors (400/403/...) stop immediately.
    """
    mp4 = stem.with_suffix(".mp4")
    if mp4.exists() and not force:
        return {"arm": stem.name, "status": "cached"}
    body = client.video_generate_request(first, prompt, duration_s=DURATION_S, thinking="high")
    stem.with_suffix(".request.json").write_text(
        json.dumps(client.sanitize(body), indent=2, ensure_ascii=False)
    )
    log_path = stem.with_suffix(".log.json")
    history = json.loads(log_path.read_text()).get("history", []) if log_path.exists() else []
    log: dict[str, Any] = {}
    for key in keys:
        started = time.monotonic()
        try:
            response, log = client.interact(
                body, key, timeout=CALL_TIMEOUT_S, attempts=2, base_delay=60.0
            )
            mp4.write_bytes(client.output_bytes(response, "video", key))
            log.update(status="ok", elapsed_s=round(time.monotonic() - started, 1))
            break
        except (client.GoogleApiError, client.UnknownOutcomeError, RuntimeError) as exc:
            log = {"key": key.name, "status": "failed", "error": str(exc)[:500],
                   "elapsed_s": round(time.monotonic() - started, 1)}  # fmt: skip
            history.append(log)
            logger.warning("%s: %s", stem, log["error"][:160])
            if isinstance(exc, client.GoogleApiError) and exc.status not in client.RETRYABLE:
                break
    log = {**log, "history": [h for h in history if h is not log]}
    log_path.write_text(json.dumps(log, indent=2))
    logger.info("%s: %s in %.0f s", stem, log["status"], log["elapsed_s"])
    return {"arm": stem.name, **log}


def main(argv: list[str] | None = None) -> int:
    """Plan and generate both arms for each requested item."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--items", nargs="+", required=True)
    parser.add_argument("--planner", choices=sorted(PLANNERS), default="v1")
    parser.add_argument("--arms", nargs="+", help="default: raw + the planner's arm")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    _, _, plan_file, plan_arm = PLANNERS[args.planner]
    arms = args.arms or ["raw", plan_arm]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    keys = {k.name: k for k in client.load_keys()}
    pool = [keys[name] for name in PLANNER_KEYS]
    jobs: list[tuple[Path, str, list[client.Key], Path]] = []
    staged: list[tuple[int, str, Path, Path, str]] = []
    for n, item in enumerate(args.items):
        info = load_item(item)
        out = OUT / item.replace("/", "-")
        out.mkdir(parents=True, exist_ok=True)
        first = prepare_first_frame(info["image"], out / "first_frame.png")
        task = info["row"]["video_prompt_difficult"]
        (out / "item.json").write_text(json.dumps(
            {"item": item, "sub_category": info["row"]["sub_category"],
             "difficult": task, "easy": info["row"]["video_prompt_easy"],
             "source_image": str(info["image"].relative_to(ROOT))},
            indent=2, ensure_ascii=False))  # fmt: skip
        staged.append((n, item, out, first, task))

    def plan_item(entry: tuple[int, str, Path, Path, str]) -> dict[str, Any]:
        n, item, out, first, task = entry
        rotated = pool[n % len(pool) :] + pool[: n % len(pool)]
        # v2 plans from a 960x540 JPEG: a 1280x720 PNG stalled the planner 8x on hc/001.
        seen = first
        if args.planner != "v1":
            seen = out / "first_frame_planner.jpg"
            Image.open(first).convert("RGB").resize((960, 540)).save(seen, quality=90)
        try:
            planned = plan(seen, task, rotated[:2], out / plan_file, planner=args.planner)
        except RuntimeError:
            logger.warning(
                "%s: %s failed; falling back to %s", item, client.TEXT_MODEL, FALLBACK_TEXT_MODEL
            )
            planned = plan(seen, task, rotated, out / plan_file, FALLBACK_TEXT_MODEL, args.planner)
        logger.info(
            "%s planned (%s): %s",
            item,
            planned["_model"],
            planned["solution"][:160].replace("\n", " "),
        )
        return planned

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(staged)) as ex:
        plans = list(ex.map(plan_item, staged))
    for (n, item, out, first, task), planned in zip(staged, plans):
        prompts = {"raw": task, plan_arm: planned["omni_prompt"]}
        for j, arm in enumerate(arms):
            start = (2 * n + j) % len(pool)
            jobs.append((first, prompts[arm], (pool[start:] + pool[:start])[:3], out / arm))
    if args.plan_only:
        return 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(lambda j: generate(*j, force=args.force), jobs))
    (OUT / "summary.json").write_text(json.dumps(results, indent=2))
    failed = [r for r in results if r.get("status") == "failed"]
    logger.info("done: %d ok/cached, %d failed", len(results) - len(failed), len(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
