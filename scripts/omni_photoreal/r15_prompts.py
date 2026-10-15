"""Task prompts for the 500 accepted photoreal videos: keep a fitting prompt, revise the rest.

The natural prompts (``natural-reasoning-20261007``, tag ``prompts-r1``) were written for the
Blender twins. The accepted photoreal videos were made later, often in a different place with
different objects (137 samples in 43 families were re-staged from scratch), so a prompt can name
things the video does not show. Per family, Gemini 3.1 Pro reads the frames of each accepted video
with the revised abstract prompt (the agreed task information) and the current natural prompt,
keeps the natural prompt when it fits, and otherwise edits it; a second, independent Gemini pass
reviews every changed prompt. The same call groups the family's videos by staging design, for the
family page.

Subcommands (run from the worktree root, ``PYTHONPATH=src``):

    packets  frames + packet.json per sample under ``<out>/packets/<F>/``
    draft    one Gemini call per family -> ``<out>/draft/<F>.json``
    review   one Gemini call per family with changed prompts -> ``<out>/review/<F>.json``
    compile  ``<out>/prompts.jsonl`` and ``<out>/designs.json``; ``<out>/overrides.json`` wins

API keys stay in ``x-goog-api-key`` headers (``client``); nothing here prints or stores them.
"""

import argparse
import concurrent.futures
import json
import logging
import sys
from pathlib import Path
from typing import Any

import cv2

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from think_gen.omni_photoreal import judge  # noqa: E402

logger = logging.getLogger(__name__)

OUTPUTS = REPO / "outputs"
RUNS = OUTPUTS / "omni-photoreal/runs"
BENCH = OUTPUTS / "bench500/vbvr-bench"
PROMPTS_R1 = OUTPUTS / "natural-reasoning-20261007/final/prompts.jsonl"
VIDEO_FRAMES = 6
VIDEO_PX = 640
ABSTRACT_PX = 448

DRAFT_RULES = """\
You are revising the task prompts of a video-reasoning benchmark. A video model is given a clip's
FIRST FRAME and a text PROMPT and must generate the rest of the clip; the result is scored against
the true clip. Every sample has an abstract original (simple shapes on white) and a photoreal twin
that poses the SAME problem with the SAME answer in a real scene. The photoreal twins were re-made
after their natural prompts were written, so a twin may show other objects or another place than
its current natural prompt names.

For each sample of family {family} you get:
- REVISED ABSTRACT PROMPT: the agreed task wording for the abstract clip, with answer leaks already
  removed. A photoreal prompt must carry exactly this information: the same instruction and the same
  stated values, nothing more and nothing less.
- ORIGINAL BENCH PROMPT: context only. It may leak the answer; never copy a leak from it.
- CURRENT NATURAL PROMPT: written for an older natural version of the clip.
- STAGING NOTES: how the photoreal twin was made, often naming which real object stands for which
  abstract element. They can be incomplete; the frames are the authority.
- Frames: the abstract first and last frame, then frames of the photoreal twin from first to last.

Decide, per sample, whether the CURRENT NATURAL PROMPT fits the twin. It fits when every object,
mark, place word, colour, count, direction and label it uses matches what the twin shows (the first
frame, and later frames for marks drawn during the clip), and it poses the same task as the revised
abstract prompt. If it fits, return it unchanged, character for character, with fits_current=true.

Otherwise write a revised prompt with these rules:
1. Edit, do not rewrite. Start from the current natural prompt and change only the words the twin
   contradicts; keep its sentence order and wording otherwise. Only when the staging is wholly
   different, translate the revised abstract prompt into the twin's objects instead.
2. Name objects as they look in the twin's first frame. Use the staging notes for roles (for
   example, abstract shape type = kind of vehicle, abstract size = vehicle length).
3. No setting clause ("In a sunny car park, ..."); a place word is fine where the task needs it
   ("the bays across the aisle").
4. Never state the outcome, the answer, which object is chosen, the number of steps, or a rule the
   revised abstract prompt leaves for the model to infer. Do not narrate motion the model must work
   out.
5. Keep process and output instructions ("one at a time", "using a red circle",
   "keep ... unchanged").
6. When the task asks to draw or mark something, state the mark's colour and form as the twin shows
   it (it can differ from the abstract clip).
7. A value that IS the instruction (a colour to select, a label, a number, a direction) stays,
   expressed the way the twin shows it.
8. Do not use the words abstract, video, frame, pixel; say camera only when the task is about the
   camera; say shape or grid only when the twin shows shapes or a grid.
9. Plain English, one paragraph, about as long as the current natural prompt.
10. If the twin cannot pose the task as the revised abstract prompt does, still write your best
    prompt and say why in `problem`. Otherwise `problem` is "".

List each mismatch you found as a short phrase ("prompt says taped boxes; twin shows cars").

Also group the family's samples into staging DESIGNS, for a page that shows one video per
genuinely different staging. Two samples share a design when their twins use the same kind of
place (a car park, a table top, a workbench, a garden) and the same broad kind of main objects in
the same roles (vehicles; toys; fruit; tools). Differences in the mark, colours, counts, layout,
camera angle, or which particular items of one kind (a lion or a giraffe, a block or a ring) do
NOT make a new design. Give each design a label of 3 to 8 words naming the place and the objects,
its samples, and the sample whose twin shows the design best.
"""

DRAFT_SCHEMA = {
    "type": "object",
    "properties": {
        "samples": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sample": {"type": "string"},
                    "fits_current": {"type": "boolean"},
                    "mismatches": {"type": "array", "items": {"type": "string"}},
                    "prompt": {"type": "string"},
                    "problem": {"type": "string"},
                },
                "required": ["sample", "fits_current", "mismatches", "prompt", "problem"],
            },
        },
        "designs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "samples": {"type": "array", "items": {"type": "string"}},
                    "representative": {"type": "string"},
                },
                "required": ["label", "samples", "representative"],
            },
        },
    },
    "required": ["samples", "designs"],
}

REVIEW_RULES = """\
You are reviewing revised task prompts of a video-reasoning benchmark. A video model is given a
clip's FIRST FRAME and a text PROMPT and must generate the rest; the result is scored against the
true clip. Each sample below is a photoreal clip that poses the same problem, with the same answer,
as an abstract clip (simple shapes on white). Its REVISED ABSTRACT PROMPT is the agreed task
information. A drafter wrote the CANDIDATE PROMPT for the photoreal clip.

Check each candidate against the frames and the revised abstract prompt:
- Every object, mark, place word, colour, count, direction and label in it matches what the
  photoreal clip shows (marks drawn during the clip: their colour and form as shown).
- It carries the same information as the revised abstract prompt: no lost instruction or stated
  value, and no added outcome, answer, chosen object, step count, inferred rule or narrated motion.
- It reads as plain English and needs no knowledge of the abstract clip.
Return pass=true when it is right. Otherwise list the issues and give a corrected prompt that
changes as few words as possible. Do not fail a prompt over style alone.
"""

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "samples": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sample": {"type": "string"},
                    "pass": {"type": "boolean"},
                    "issues": {"type": "array", "items": {"type": "string"}},
                    "corrected": {"type": "string"},
                },
                "required": ["sample", "pass", "issues", "corrected"],
            },
        }
    },
    "required": ["samples"],
}


def bench_folder(family: str, sample: str) -> Path:
    """The abstract bench folder of a sample."""
    hits = sorted(BENCH.glob(f"*/{family}_*/{sample}"))
    if len(hits) != 1:
        raise FileNotFoundError(f"{family}/{sample}: {len(hits)} bench folders")
    return hits[0]


def staging_notes(row: dict[str, Any]) -> str:
    """What is known about how the picked video was staged."""
    sample_dir = OUTPUTS / Path(row["video"]).parent.parent
    if row["source"] == "restaged":
        for name in (f"a{row['attempt']}.confirm.json", f"a{row['attempt']}.verdict.json"):
            path = sample_dir / "review" / name
            if path.exists():
                return "Re-staged from scratch. " + json.loads(path.read_text()).get("summary", "")
        return "Re-staged from scratch."
    path = sample_dir / "design/design.json"
    if not path.exists():
        return "Photoreal edit of the older natural version (no staging notes)."
    design = json.loads(path.read_text())
    lines = [f"Setting: {design.get('setting', '')}"]
    for obj in design.get("objects", []):
        lines.append(
            f"- {obj.get('count_in_words', '')} {obj.get('rendered_as', '')} -> real "
            f"{obj.get('real_object', '')} ({obj.get('real_look', '')}); role {obj.get('role', '')}"
        )
    return "Photoreal edit of the older natural version. " + "\n".join(lines)


def write_frames(video: Path, folder: Path) -> list[dict[str, Any]]:
    """Save evenly spaced frames of ``video`` as JPEGs; returns their names and times."""
    frames = judge.sample(video, VIDEO_FRAMES)
    out = []
    for i, (t, frame) in enumerate(frames):
        name = f"twin_{i}.jpg"
        cv2.imwrite(str(folder / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out.append({"name": name, "t": round(t, 2)})
    return out


def packet(row: dict[str, Any], r1: dict[str, Any], out: Path) -> dict[str, Any]:
    """Frames and text for one sample."""
    folder = out / "packets" / row["family"] / row["sample"]
    folder.mkdir(parents=True, exist_ok=True)
    bench = bench_folder(row["family"], row["sample"])
    data = {
        "key": row["key"],
        "family": row["family"],
        "sample": row["sample"],
        "source": row["source"],
        "video": row["video"],
        "media": row["media"],
        "bench": str(bench.relative_to(OUTPUTS)),
        "source_prompt": (bench / "prompt.txt").read_text().strip(),
        "abstract_revised": r1["source_prompt_revised"],
        "natural_current": r1["prompt"],
        "staging": staging_notes(row),
        "frames": write_frames(OUTPUTS / row["video"], folder),
    }
    (folder / "packet.json").write_text(json.dumps(data, indent=1))
    return data


def cmd_packets(args: argparse.Namespace) -> None:
    """Write every sample's packet."""
    rows = json.loads(Path(args.manifest).read_text())["samples"]
    r1 = {}
    for line in PROMPTS_R1.read_text().splitlines():
        rec = json.loads(line)
        r1[f"{rec['family']}/{rec['sample']}"] = rec
    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        done = list(pool.map(lambda r: packet(r, r1[r["key"]], args.out), rows))
    logger.info("wrote %d packets", len(done))


def family_packets(out: Path, family: str) -> list[dict[str, Any]]:
    """The packets of a family, sample order."""
    return [
        json.loads(p.read_text()) for p in sorted((out / "packets" / family).glob("*/packet.json"))
    ]


def sample_parts(
    p: dict[str, Any], out: Path, candidate: str | None = None
) -> list[dict[str, Any]]:
    """The text and images of one sample for a Gemini call."""
    folder = out / "packets" / p["family"] / p["sample"]
    bench = OUTPUTS / p["bench"]
    head = (
        f"=== SAMPLE {p['sample']} ===\n"
        f"REVISED ABSTRACT PROMPT: {p['abstract_revised']}\n"
        f"ORIGINAL BENCH PROMPT: {p['source_prompt']}\n"
    )
    if candidate is None:
        head += f"CURRENT NATURAL PROMPT: {p['natural_current']}\nSTAGING NOTES: {p['staging']}\n"
    else:
        head += f"CANDIDATE PROMPT: {candidate}\n"
    parts = [judge.text(head)]
    parts += [judge.text(f"Sample {p['sample']}, abstract first frame:"),
              judge.photo(bench / "first_frame.png", ABSTRACT_PX),
              judge.text(f"Sample {p['sample']}, abstract last frame:"),
              judge.photo(bench / "final_frame.png", ABSTRACT_PX)]  # fmt: skip
    for f in p["frames"]:
        parts += [judge.text(f"Sample {p['sample']}, photoreal twin, t={f['t']:.2f} s:"),
                  judge.photo(folder / f["name"], VIDEO_PX)]  # fmt: skip
    return parts


def draft_family(family: str, out: Path, pool: judge.Pool) -> str:
    """One Gemini draft for a family."""
    target = out / "draft" / f"{family}.json"
    if target.exists():
        return f"{family} cached"
    packets = family_packets(out, family)
    parts = [judge.text(DRAFT_RULES.format(family=family))]
    for p in packets:
        parts += sample_parts(p, out)
    parts.append(judge.text(f"Answer for samples {', '.join(p['sample'] for p in packets)}."))
    answer = pool.ask(parts, DRAFT_SCHEMA)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(answer, indent=1))
    changed = sum(not s["fits_current"] for s in answer["samples"])
    return f"{family} drafted: {changed} changed, {len(answer['designs'])} design(s)"


def review_family(family: str, out: Path, pool: judge.Pool) -> str:
    """One Gemini review of a family's changed prompts."""
    target = out / "review" / f"{family}.json"
    if target.exists():
        return f"{family} cached"
    draft = {
        s["sample"]: s
        for s in json.loads((out / "draft" / f"{family}.json").read_text())["samples"]
    }
    packets = [p for p in family_packets(out, family) if not draft[p["sample"]]["fits_current"]]
    if not packets:
        return f"{family} nothing to review"
    parts = [judge.text(REVIEW_RULES)]
    for p in packets:
        parts += sample_parts(p, out, candidate=draft[p["sample"]]["prompt"])
    parts.append(judge.text(f"Answer for samples {', '.join(p['sample'] for p in packets)}."))
    answer = pool.ask(parts, REVIEW_SCHEMA)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(answer, indent=1))
    fails = [s["sample"] for s in answer["samples"] if not s["pass"]]
    return f"{family} reviewed {len(packets)}: fails {fails}"


def families(out: Path, only: list[str] | None) -> list[str]:
    """Families with packets, optionally restricted."""
    names = sorted(p.name for p in (out / "packets").iterdir() if p.is_dir())
    return [f for f in names if not only or f in only]


def fan_out(fn: Any, args: argparse.Namespace) -> None:
    """Run ``fn(family, out, pool)`` over the families in parallel; failures are logged only."""
    pool = judge.Pool()
    names = families(args.out, args.only)
    with concurrent.futures.ThreadPoolExecutor(args.workers) as workers:
        jobs = {workers.submit(fn, f, args.out, pool): f for f in names}
        for job in concurrent.futures.as_completed(jobs):
            try:
                logger.info(job.result())
            except Exception as exc:  # noqa: BLE001
                logger.warning("%s failed: %s", jobs[job], str(exc)[:300])
    logger.info("calls %d, failed attempts %d", pool.calls, pool.failures)


def cmd_compile(args: argparse.Namespace) -> None:
    """Final prompts (draft, then review correction, then my overrides) and the design groups."""
    path = args.out / "overrides.json"
    overrides = json.loads(path.read_text()) if path.exists() else {}
    rows, designs = [], {}
    for family in families(args.out, None):
        draft = json.loads((args.out / "draft" / f"{family}.json").read_text())
        review_path = args.out / "review" / f"{family}.json"
        review = {}
        if review_path.exists():
            review = {s["sample"]: s for s in json.loads(review_path.read_text())["samples"]}
        by_sample = {s["sample"]: s for s in draft["samples"]}
        for p in family_packets(args.out, family):
            d = by_sample[p["sample"]]
            r = review.get(p["sample"])
            prompt, origin = p["natural_current"], "kept"
            if not d["fits_current"]:
                prompt, origin = d["prompt"], "draft"
                if r and not r["pass"] and r["corrected"].strip():
                    prompt, origin = r["corrected"].strip(), "review"
            if p["key"] in overrides:
                prompt, origin = overrides[p["key"]]["prompt"], "claude"
            rows.append({
                "key": p["key"], "family": family, "sample": p["sample"], "source": p["source"],
                "video": p["video"], "prompt": prompt, "origin": origin,
                "changed": prompt != p["natural_current"], "natural_r1": p["natural_current"],
                "abstract_revised": p["abstract_revised"], "source_prompt": p["source_prompt"],
                "mismatches": d["mismatches"], "problem": d["problem"],
                "review_issues": r["issues"] if r else [],
                "override_note": overrides.get(p["key"], {}).get("note", ""),
            })  # fmt: skip
        designs[family] = draft["designs"]
    with (args.out / "prompts.jsonl").open("w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    (args.out / "designs.json").write_text(json.dumps(designs, indent=1))
    changed = sum(r["changed"] for r in rows)
    origins = {
        o: sum(r["origin"] == o for r in rows) for o in ("kept", "draft", "review", "claude")
    }
    logger.info("%d prompts, %d changed; origins %s", len(rows), changed, origins)


def main() -> None:
    """Command-line entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["packets", "draft", "review", "compile"])
    parser.add_argument("--out", type=Path, default=OUTPUTS / "omni-photoreal/prompts-r15")
    parser.add_argument("--manifest", default="")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    if args.command == "packets":
        cmd_packets(args)
    elif args.command == "draft":
        fan_out(draft_family, args)
    elif args.command == "review":
        fan_out(review_family, args)
    else:
        cmd_compile(args)


if __name__ == "__main__":
    main()
