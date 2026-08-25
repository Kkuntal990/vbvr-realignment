"""Build a 20-example O-53 prompt-revision smoke-test review.

The review uses ten counterfactual pairs.  The two samples in each pair have
different pixel-derived initial clock times but the same nonvisual elapsed-time
query.  A valid clean renderer must therefore emit exactly the same revised
prompt for both samples.

Example:

    python scripts/data/build_o53_prompt_smoke.py \
        --old-prompts-csv /tmp/vbvr-if-audit/old_prompts_PR.csv \
        --frames-root /tmp/o53/O-53_clock_data-generator/clock_task \
        --out outputs/prompt-revision-smoke/O-53
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path


FAMILY_DIR = "O-53_clock_data-generator"
DEFAULT_PAIR_HOURS = (1, 2, 5, 6, 8, 10, 13, 15, 20, 24)
PROMPT_RE = re.compile(
    r"^The clock shows (?P<initial>\d{1,2}:\d{2})\. "
    r"Show what the clock will look like after (?P<hours>\d+) hours?\.$"
)


@dataclass(frozen=True)
class SourcePrompt:
    sample_id: str
    video: str
    initial_prompt: str
    initial_time: str
    hours_to_add: int


@dataclass(frozen=True)
class ReviewExample:
    pair_id: int
    pair_member: str
    sample_id: str
    video: str
    first_frame: str
    initial_prompt: str
    revised_prompt: str
    visible_state_removed: str
    query_parameter_kept: str
    output_contract_kept: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-prompts-csv", type=Path, required=True)
    parser.add_argument(
        "--frames-root",
        type=Path,
        required=True,
        help="Directory containing clock_<id>/first_frame.png directories.",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--pair-hours",
        type=int,
        nargs="+",
        default=list(DEFAULT_PAIR_HOURS),
        help="Elapsed-hour values used for counterfactual pairs.",
    )
    return parser.parse_args()


def revised_prompt(hours_to_add: int) -> str:
    unit = "hour" if hours_to_add == 1 else "hours"
    return (
        f"Advance the analog clock shown in the first frame by {hours_to_add} {unit} "
        "and show the resulting clock state. Preserve the clock's appearance and "
        "camera view."
    )


def load_source_prompts(path: Path) -> dict[str, SourcePrompt]:
    prompts: dict[str, SourcePrompt] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            video = row["video"]
            parts = Path(video).parts
            if FAMILY_DIR not in parts:
                continue
            match = PROMPT_RE.fullmatch(row["prompt"].strip())
            if not match:
                raise ValueError(f"Unexpected O-53 prompt template: {row['prompt']!r}")
            sample_id = Path(video).parent.name
            prompts[sample_id] = SourcePrompt(
                sample_id=sample_id,
                video=video,
                initial_prompt=row["prompt"].strip(),
                initial_time=match.group("initial"),
                hours_to_add=int(match.group("hours")),
            )
    if not prompts:
        raise ValueError(f"No {FAMILY_DIR} rows found in {path}")
    return prompts


def select_pairs(
    prompts: dict[str, SourcePrompt], frames_root: Path, pair_hours: list[int]
) -> list[tuple[SourcePrompt, SourcePrompt]]:
    candidates: dict[int, list[SourcePrompt]] = defaultdict(list)
    for frame in sorted(frames_root.glob("*/first_frame.png")):
        sample_id = frame.parent.name
        source = prompts.get(sample_id)
        if source is None:
            continue

        # Treat generator metadata—not a rewritten text string—as the canonical
        # source for prompt fields.  The old text is parsed only to prove that
        # the CSV and generator record describe the same sample.
        metadata_path = frame.parent / "metadata.json"
        if not metadata_path.is_file():
            continue
        parameters = json.loads(metadata_path.read_text())["parameters"]
        if parameters["initial_time"] != source.initial_time:
            raise ValueError(
                f"Initial-time mismatch for {sample_id}: prompt={source.initial_time}, "
                f"metadata={parameters['initial_time']}"
            )
        if int(parameters["hours_to_add"]) != source.hours_to_add:
            raise ValueError(
                f"Elapsed-hours mismatch for {sample_id}: prompt={source.hours_to_add}, "
                f"metadata={parameters['hours_to_add']}"
            )
        if not parameters.get("final_time"):
            raise ValueError(f"Missing derived final_time for {sample_id}")
        candidates[int(parameters["hours_to_add"])].append(source)

    pairs: list[tuple[SourcePrompt, SourcePrompt]] = []
    for hours in pair_hours:
        options = sorted(candidates.get(hours, []), key=lambda item: item.sample_id)
        if len(options) < 2:
            raise ValueError(
                f"Need two local first frames for +{hours}h; found {len(options)}"
            )
        left, right = options[:2]
        if left.initial_time == right.initial_time:
            raise ValueError(f"Counterfactual pair +{hours}h repeats {left.initial_time}")
        pairs.append((left, right))
    return pairs


def build_examples(
    pairs: list[tuple[SourcePrompt, SourcePrompt]], frames_root: Path, out: Path
) -> list[ReviewExample]:
    frames_out = out / "frames"
    if frames_out.exists():
        shutil.rmtree(frames_out)
    frames_out.mkdir(parents=True, exist_ok=True)
    examples: list[ReviewExample] = []
    for pair_id, pair in enumerate(pairs, start=1):
        for member, source in zip(("A", "B"), pair, strict=True):
            source_frame = frames_root / source.sample_id / "first_frame.png"
            frame_name = f"{source.sample_id}.png"
            shutil.copy2(source_frame, frames_out / frame_name)
            examples.append(
                ReviewExample(
                    pair_id=pair_id,
                    pair_member=member,
                    sample_id=source.sample_id,
                    video=source.video,
                    first_frame=f"frames/{frame_name}",
                    initial_prompt=source.initial_prompt,
                    revised_prompt=revised_prompt(source.hours_to_add),
                    visible_state_removed=f"initial_time={source.initial_time}",
                    query_parameter_kept=f"hours_to_add={source.hours_to_add}",
                    output_contract_kept="show resulting state; preserve appearance and camera",
                )
            )
    return examples


def validate(examples: list[ReviewExample]) -> dict[str, object]:
    if len(examples) != 20:
        raise ValueError(f"Expected 20 examples, found {len(examples)}")
    if len({example.sample_id for example in examples}) != 20:
        raise ValueError("Smoke set contains duplicate sample IDs")

    groups: dict[int, list[ReviewExample]] = defaultdict(list)
    for example in examples:
        groups[example.pair_id].append(example)
        removed_value = example.visible_state_removed.split("=", 1)[1]
        if removed_value in example.revised_prompt:
            raise ValueError(f"Initial time leaked for {example.sample_id}")

    for pair_id, pair in groups.items():
        if len(pair) != 2:
            raise ValueError(f"Pair {pair_id} does not contain exactly two samples")
        if pair[0].initial_prompt == pair[1].initial_prompt:
            raise ValueError(f"Pair {pair_id} lacks a source-state counterfactual")
        if pair[0].revised_prompt != pair[1].revised_prompt:
            raise ValueError(f"Pair {pair_id} fails prompt invariance")

    return {
        "family": "O-53",
        "examples": len(examples),
        "counterfactual_pairs": len(groups),
        "source_states_removed": len(examples),
        "metadata_cross_checks_passed": len(examples),
        "prompt_invariance_pairs_passed": len(groups),
        "policy": {
            "keep": ["objective", "hours_to_add", "output_contract"],
            "reference_visually": ["initial_time", "clock_appearance"],
            "never_emit": ["final_time", "final_hand_angles"],
        },
    }


def write_manifest(examples: list[ReviewExample], out: Path) -> None:
    fields = list(asdict(examples[0]))
    with (out / "manifest.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(asdict(example) for example in examples)


def prompt_block(label: str, text: str, kind: str) -> str:
    return (
        f'<div class="prompt {kind}"><div class="prompt-label">{html.escape(label)}</div>'
        f'<p>{html.escape(text)}</p></div>'
    )


def example_card(example: ReviewExample) -> str:
    return f"""
      <article class="example">
        <div class="example-head">
          <span class="member">Example {example.pair_member}</span>
          <code>{html.escape(example.sample_id)}</code>
        </div>
        <img src="{html.escape(example.first_frame)}"
             alt="First frame for {html.escape(example.sample_id)}" loading="lazy">
        {prompt_block("Initial prompt", example.initial_prompt, "initial")}
        {prompt_block("Revised prompt", example.revised_prompt, "revised")}
        <div class="field-row">
          <span class="chip remove">Remove · visible initial time</span>
          <span class="chip keep">Keep · elapsed hours</span>
          <span class="chip keep">Keep · output contract</span>
        </div>
      </article>
    """


def write_html(examples: list[ReviewExample], summary: dict[str, object], out: Path) -> None:
    grouped: dict[int, list[ReviewExample]] = defaultdict(list)
    for example in examples:
        grouped[example.pair_id].append(example)

    pair_sections: list[str] = []
    for pair_id, pair in sorted(grouped.items()):
        hours = pair[0].query_parameter_kept.split("=", 1)[1]
        unit = "hour" if hours == "1" else "hours"
        pair_sections.append(
            f"""
    <section class="pair">
      <div class="pair-title">
        <div><span class="pair-number">Pair {pair_id:02d}</span><h2>Same query: advance by {hours} {unit}</h2></div>
        <span class="pass">Invariance passed</span>
      </div>
      <p class="pair-note">Different visible starting times; identical revised prompt.</p>
      <div class="pair-grid">{''.join(example_card(example) for example in pair)}</div>
    </section>
            """
        )

    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>O-53 prompt-revision smoke test</title>
  <style>
    :root {{ color-scheme: light; --ink:#16213c; --muted:#667085; --line:#d9e0eb;
      --paper:#f4f7fb; --card:#fff; --red:#b42318; --red-bg:#fff3f1;
      --green:#087443; --green-bg:#ecfdf3; --blue:#2358d8; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:var(--paper); color:var(--ink); font:15px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
    header {{ padding:56px max(24px,calc((100vw - 1240px)/2)); background:#101a35; color:#fff; }}
    header .eyebrow {{ color:#9eb9ff; font-size:12px; font-weight:800; letter-spacing:.14em; text-transform:uppercase; }}
    h1 {{ margin:8px 0 12px; max-width:900px; font-size:clamp(32px,5vw,58px); line-height:1.02; letter-spacing:-.04em; }}
    header p {{ max-width:860px; margin:0; color:#cbd5e8; font-size:18px; }}
    .summary {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; max-width:1240px; margin:28px auto 0; }}
    .metric {{ padding:15px 18px; border:1px solid #33405f; border-radius:14px; background:#192544; }}
    .metric b {{ display:block; font-size:25px; }} .metric span {{ color:#aebbd5; font-size:12px; }}
    main {{ max-width:1240px; margin:0 auto; padding:34px 24px 80px; }}
    .policy {{ display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-bottom:34px; }}
    .policy-card {{ padding:18px; background:var(--card); border:1px solid var(--line); border-radius:15px; }}
    .policy-card b {{ display:block; margin-bottom:5px; }} .policy-card p {{ margin:0; color:var(--muted); }}
    .pair {{ margin:0 0 34px; }}
    .pair-title {{ display:flex; align-items:end; justify-content:space-between; gap:16px; border-bottom:1px solid var(--line); padding-bottom:10px; }}
    .pair-title h2 {{ display:inline; margin:0 0 0 12px; font-size:22px; letter-spacing:-.02em; }}
    .pair-number {{ color:var(--blue); font-size:12px; font-weight:850; letter-spacing:.08em; text-transform:uppercase; }}
    .pair-note {{ margin:8px 0 14px; color:var(--muted); }}
    .pass {{ flex:none; padding:6px 10px; border-radius:999px; background:var(--green-bg); color:var(--green); font-size:12px; font-weight:800; }}
    .pair-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
    .example {{ min-width:0; overflow:hidden; border:1px solid var(--line); border-radius:18px; background:var(--card); box-shadow:0 8px 26px rgba(19,32,61,.06); }}
    .example-head {{ display:flex; align-items:center; justify-content:space-between; gap:8px; padding:12px 15px; border-bottom:1px solid var(--line); }}
    .member {{ font-weight:800; }} code {{ color:var(--muted); font-size:12px; }}
    .example img {{ display:block; width:100%; aspect-ratio:16/9; object-fit:contain; background:#f6f6f6; border-bottom:1px solid var(--line); }}
    .prompt {{ margin:14px; padding:13px 14px; border-left:4px solid; border-radius:9px; }}
    .prompt.initial {{ color:#5e211c; background:var(--red-bg); border-color:#e05a4f; }}
    .prompt.revised {{ color:#075d39; background:var(--green-bg); border-color:#16a469; }}
    .prompt-label {{ margin-bottom:3px; font-size:11px; font-weight:850; letter-spacing:.08em; text-transform:uppercase; }}
    .prompt p {{ margin:0; }}
    .field-row {{ display:flex; flex-wrap:wrap; gap:7px; padding:0 14px 15px; }}
    .chip {{ padding:5px 8px; border-radius:999px; font-size:11px; font-weight:750; }}
    .chip.remove {{ background:#fee4e2; color:var(--red); }} .chip.keep {{ background:#e8efff; color:#234aaf; }}
    footer {{ color:var(--muted); text-align:center; padding:0 20px 50px; }}
    footer a {{ color:var(--blue); }}
    @media (max-width:800px) {{ .summary,.policy,.pair-grid {{ grid-template-columns:1fr; }} .pair-title {{ align-items:start; }} .pair-title h2 {{ display:block; margin:3px 0 0; }} }}
  </style>
</head>
<body>
  <header>
    <div class="eyebrow">VBVR Pure Reasoning · prompt policy smoke test</div>
    <h1>O-53 · Read the clock from pixels</h1>
    <p>Twenty real first frames arranged as ten counterfactual pairs. The initial time changes inside each pair, while the elapsed-hours query stays fixed. A correct revision removes the visible starting time and emits identical prompts within the pair.</p>
    <div class="summary">
      <div class="metric"><b>{summary['examples']}</b><span>real examples</span></div>
      <div class="metric"><b>{summary['counterfactual_pairs']}</b><span>counterfactual pairs</span></div>
      <div class="metric"><b>{summary['source_states_removed']}/20</b><span>initial times withheld</span></div>
      <div class="metric"><b>{summary['prompt_invariance_pairs_passed']}/10</b><span>pair invariance checks passed</span></div>
    </div>
  </header>
  <main>
    <section class="policy">
      <div class="policy-card"><b>Keep</b><p>Clock-update objective, elapsed hours, and the required resulting-state output.</p></div>
      <div class="policy-card"><b>Read visually</b><p>Initial clock time and the clock's visible appearance in the first frame.</p></div>
      <div class="policy-card"><b>Never emit</b><p>Final time, final hand angles, or any answer-equivalent description.</p></div>
    </section>
    {''.join(pair_sections)}
  </main>
  <footer>Review data: <a href="manifest.csv">manifest.csv</a> · Machine-readable checks: <a href="summary.json">summary.json</a></footer>
</body>
</html>
"""
    (out / "index.html").write_text(document)


def main() -> None:
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    prompts = load_source_prompts(args.old_prompts_csv)
    pairs = select_pairs(prompts, args.frames_root, args.pair_hours)
    examples = build_examples(pairs, args.frames_root, args.out)
    summary = validate(examples)
    write_manifest(examples, args.out)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    write_html(examples, summary, args.out)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
