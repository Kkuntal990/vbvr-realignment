"""Gate a natural staging on whether a VLM reads it as a PLACE rather than a diagram.

The v9 renders were judged by eye, and eyes are exactly what this project has been burned
by. This asks a VLM two things about each staged frame:

1. **What is this?** -- free form, at most six words. The sharpest diagnostic there is: if
   the answer is "a diagram" or names no domain, the staging failed regardless of how good
   the lighting is.
2. **What kind of image is this?** -- a three-way forced choice between a photograph of a
   real place, a computer-generated image of a real place, and an abstract diagram. The
   headline metric is ``place_rate`` = P(photograph or CGI-of-a-place), i.e. does it read
   as somewhere at all.

**The abstract twin of every item is measured as a LIVE CONTROL.** It must land on
"abstract diagram"; if it does not, the instrument is broken and no staged number from the
same run means anything. A control that cannot fail is not a control -- the reorg GPU
artifact and the vacuous ``control_delta`` in blind_ab were both caught, or missed, on
exactly this point.

A paired 2AFC against the abstract twin was considered and rejected: any render beats a
white-on-grey diagram, so it would be a ceiling test with no discriminating power.

Design constraints, all learned the hard way here:

* ``max_tokens`` >= 2048 and parse the WHOLE reply taking the LAST match -- a truncated
  thinking block never closes ``</think>``, and a 512/640-token cap has silently broken
  three probes in this project already.
* Randomise the option order per item; the model favours the first and last options.
* Report accuracy over PARSED replies with coverage alongside, never score an unparsable
  reply as a failure.

Usage::

    python scripts/themes/gate_scene_reality.py \
        --render-root /outputs/theme-smoke/natural-v9 \
        --abstract-root /outputs/theme-real-v3-workspace/outputs/theme-smoke/review-v2 \
        --out outputs/analysis/gate_scene_reality.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from PIL import Image

logger = logging.getLogger(__name__)

LETTERS = ("A", "B", "C")
ANSWER_RX = re.compile(r"\b([ABC])\b")

KIND_PHOTOGRAPH = "photograph of a real place or object"
KIND_RENDER = "computer-generated image of a real place or object"
KIND_DIAGRAM = "abstract diagram, schematic or puzzle graphic"
KINDS = (KIND_PHOTOGRAPH, KIND_RENDER, KIND_DIAGRAM)

# Words that mean the staging was read as a graphic no matter what else the reply says.
DIAGRAM_WORDS = {
    "diagram",
    "schematic",
    "illustration",
    "graphic",
    "render",
    "rendering",
    "3d",
    "cgi",
    "abstract",
    "puzzle",
    "grid",
    "chart",
    "plot",
    "figure",
    "mockup",
    "blueprint",
}
# Variant ids are already descriptive; only add what the id itself does not say.
DOMAIN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "corn_maze": ("maize", "crop", "field", "farm"),
    "hay_bale_maze": ("straw", "farm", "field"),
    "container_yard": ("shipping", "port", "freight", "dock"),
    "container_slots": ("shipping", "port", "freight", "dock"),
    "warehouse_aisles": ("racking", "storage", "depot"),
    "refinery_pipes": ("pipeline", "plant", "industrial", "petrochemical"),
    "circuit_board": ("pcb", "electronics", "motherboard"),
    "library_stacks": ("bookshelf", "bookshelves", "books", "shelving"),
    "cattle_pens": ("livestock", "farm", "stockyard", "corral"),
    "snow_paths": ("snow", "winter", "drift"),
    "hedge_maze": ("garden", "topiary", "labyrinth"),
    "car_park": ("parking", "lot", "carpark", "vehicles"),
    "solar_farm": ("photovoltaic", "panels", "array"),
    "seed_tray": ("seedling", "propagation", "nursery"),
    "allotment_plots": ("garden", "vegetable", "beds"),
    "data_centre_floor": ("server", "datacenter", "datacentre", "racks"),
    "market_stalls": ("bazaar", "marketplace", "vendors"),
    "vending_machine": ("dispenser", "snacks"),
    "chocolate_box": ("confectionery", "candy", "sweets", "praline"),
    "construction_yard": ("building", "site", "scaffold"),
    "factory_floor": ("industrial", "warehouse", "plant", "workshop", "concrete"),
    "billiards_table": ("pool", "snooker", "baize", "cue"),
    "air_hockey_table": ("arcade", "puck"),
    "bowling_lane": ("bowling", "alley", "pins"),
    "foosball_pitch": ("foosball", "table football", "soccer"),
    "ice_rink": ("hockey", "skating", "ice"),
    "squash_court": ("squash", "racquet", "court"),
    "pinball_playfield": ("pinball", "arcade"),
    "robot_vacuum": ("roomba", "vacuum", "floor"),
    "parcel_sorter": ("conveyor", "logistics", "package"),
    "bumper_car_arena": ("dodgem", "fairground", "arena"),
    "filter_lightbox": ("lightbox", "filter", "transparency"),
    "stained_glass": ("window", "leadlight", "church"),
    "lighting_gels": ("gel", "stage", "lighting"),
    "ink_rollers": ("printing", "press", "ink"),
    "petri_dish": ("culture", "laboratory", "agar"),
    "microscope_slide": ("microscope", "specimen", "laboratory"),
    "candy_wrappers": ("sweet", "confectionery", "cellophane"),
    "watercolour_paper": ("watercolor", "painting", "paper"),
    "tie_dye_fabric": ("dye", "fabric", "textile"),
    "overhead_projector": ("projector", "transparency", "ohp"),
    "fog_tank": ("fog", "smoke", "tank"),
    "pool_surface": ("swimming", "pool", "water"),
    "projector_block": ("projector", "beam", "optics"),
    "optical_bench": ("laser", "optics", "laboratory"),
    "aquarium_tank": ("aquarium", "fish", "water", "tank"),
    "gelatin_block": ("gelatin", "jelly", "gel"),
    "oil_layer": ("oil", "liquid", "layer"),
    "gemstone_table": ("gem", "jewel", "crystal", "facet"),
    "window_pane": ("window", "glass", "pane"),
    "car_windscreen": ("windshield", "windscreen", "car", "glass"),
}


@dataclass
class SceneReading:
    """One VLM judgement of one frame."""

    family: str
    variant: str
    frame: int
    name: str
    kind: str | None
    domain_hit: bool
    diagram_word: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "frame": self.frame,
            "name": self.name,
            "kind": self.kind,
            "domain_hit": self.domain_hit,
            "diagram_word": self.diagram_word,
        }


@dataclass
class SceneVerdict:
    """The gate's decision for one staged variant."""

    family: str
    variant: str
    n: int
    coverage: float
    place_rate: float
    photo_rate: float
    domain_hit_rate: float
    verdict: str
    names: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "n": self.n,
            "coverage": round(self.coverage, 3),
            "place_rate": round(self.place_rate, 3),
            "photo_rate": round(self.photo_rate, 3),
            "domain_hit_rate": round(self.domain_hit_rate, 3),
            "verdict": self.verdict,
            "names": self.names,
        }


def domain_keywords(variant: str) -> set[str]:
    """Words that count as naming the intended domain.

    Args:
        variant: Variant id.

    Returns:
        Lowercase keywords, from the id's own tokens plus hand-added synonyms.
    """
    words = {token for token in variant.split("_") if len(token) > 2}
    words |= set(DOMAIN_SYNONYMS.get(variant, ()))
    return {w.lower() for w in words}


def pick_letter(text: str) -> int | None:
    """Extract the chosen option index, tolerating an unterminated thinking block.

    The whole reply is scanned and the LAST match wins, because a truncated chain leaves
    the real answer at the end with reasoning noise before it.

    Args:
        text: Raw model reply.

    Returns:
        Index into LETTERS, or None when nothing parses.
    """
    explicit = re.findall(r"Answer:\s*([ABC])", text)
    if explicit:
        return LETTERS.index(explicit[-1])
    hits = ANSWER_RX.findall(text)
    return LETTERS.index(hits[-1]) if hits else None


def clean_name(text: str) -> str:
    """Reduce a free-form reply to the short noun phrase it was asked for."""
    tail = re.split(r"</think>", text)[-1]
    line = next((ln.strip() for ln in tail.splitlines() if ln.strip()), "")
    # Strip repeatedly: replies stack the prefixes ("Answer: A corn maze"), and a single
    # alternation match would leave the article behind.
    while True:
        stripped = re.sub(r"^\s*(Answer|Name|It is|This is|An|A)\b[:\s]*", "", line, flags=re.I)
        if stripped == line:
            break
        line = stripped
    return re.sub(r"[\"'`*.]+", "", line)[:80].strip()


def extract_frames(video: Path, indices: Sequence[int], destination: Path) -> dict[int, Path]:
    """Pull specific frames out of a clip as PNGs."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg was not found")
    written: dict[int, Path] = {}
    for index in indices:
        out = destination / f"{abs(hash((str(video), index))):x}.png"
        subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-y",
                "-i",
                str(video),
                "-vf",
                f"select=eq(n\\,{index})",
                "-vsync",
                "0",
                str(out),
            ],
            check=True,
        )
        if out.is_file():
            written[index] = out
    return written


def build_requests(
    image: Image.Image, processor: Any, rng: random.Random
) -> tuple[dict, dict, list[str]]:
    """Build the naming and kind-classification requests for one frame.

    Args:
        image: The frame.
        processor: A transformers processor supplying ``apply_chat_template``.
        rng: Source of the per-item option shuffle.

    Returns:
        (naming request, kind request, the shuffled option order).
    """

    def wrap(content: list[dict]) -> dict:
        prompt = processor.apply_chat_template(
            [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True
        )
        return {"prompt": prompt, "multi_modal_data": {"image": [image]}}

    naming = wrap(
        [
            {"type": "image"},
            {
                "type": "text",
                "text": (
                    "Name what this image shows, in at most six words. Do not "
                    "describe the style or the rendering; name the place, object "
                    "or scene itself.\nAnswer with the name only."
                ),
            },
        ]
    )

    order = list(KINDS)
    rng.shuffle(order)
    options = "\n".join(f"{LETTERS[i]}. {k}" for i, k in enumerate(order))
    kind = wrap(
        [
            {"type": "image"},
            {
                "type": "text",
                "text": f"What kind of image is this?\n{options}\n\n"
                "Reply with the single letter, formatted exactly as 'Answer: X'.",
            },
        ]
    )
    return naming, kind, order


def summarise(readings: Sequence[SceneReading], variant: str, is_control: bool) -> SceneVerdict:
    """Turn per-frame readings into a verdict.

    Args:
        readings: Frames measured for this variant.
        variant: Variant id, or "abstract" for the control.
        is_control: Whether these are the abstract twins.

    Returns:
        The verdict.
    """
    n = len(readings)
    parsed = [r for r in readings if r.kind is not None]
    coverage = len(parsed) / n if n else 0.0
    place = [r for r in parsed if r.kind in (KIND_PHOTOGRAPH, KIND_RENDER)]
    photo = [r for r in parsed if r.kind == KIND_PHOTOGRAPH]
    place_rate = len(place) / len(parsed) if parsed else 0.0
    photo_rate = len(photo) / len(parsed) if parsed else 0.0
    hits = sum(r.domain_hit for r in readings) / n if n else 0.0

    if coverage < 0.8:
        verdict = "UNRELIABLE"
    elif is_control:
        # The control must read as a diagram. If the abstract twin reads as a place, the
        # question is not discriminating and every staged number beside it is void.
        verdict = "CONTROL_OK" if place_rate <= 0.35 else "INSTRUMENT_BROKEN"
    elif place_rate < 0.5:
        verdict = "READS_AS_DIAGRAM"
    elif hits < 0.5:
        verdict = "WRONG_DOMAIN"
    else:
        verdict = "OK"
    return SceneVerdict(
        readings[0].family if readings else "?",
        variant,
        n,
        coverage,
        place_rate,
        photo_rate,
        hits,
        verdict,
        [r.name for r in readings],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-root", type=Path, required=True)
    parser.add_argument("--abstract-root", type=Path, required=True)
    parser.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    parser.add_argument("--families", default="")
    parser.add_argument("--variants", default="")
    parser.add_argument("--sample-index", type=int, default=0)
    parser.add_argument("--frames-per-clip", type=int, default=3)
    # 2048, not 640. A truncated thinking block never closes and the answer is lost.
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--seed", type=int, default=20260823)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.environ.setdefault("HF_HOME", "/outputs/cache/hf")
    rng = random.Random(args.seed)

    families = [f.strip() for f in args.families.split(",") if f.strip()]
    wanted = {v.strip() for v in args.variants.split(",") if v.strip()}

    jobs: list[tuple[str, str, int, Path]] = []
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)

        def enqueue(family: str, variant: str, clip: Path) -> None:
            if not clip.is_file():
                return
            picks = list(range(args.frames_per_clip))
            step = max(1, 64 // max(args.frames_per_clip, 1))
            picks = [i * step for i in picks]
            for index, path in extract_frames(clip, picks, scratch).items():
                jobs.append((family, variant, index, path))

        for family_dir in sorted(args.render_root.iterdir()):
            if not family_dir.is_dir():
                continue
            family = family_dir.name
            if families and family not in families:
                continue
            enqueue(
                family,
                "abstract",
                args.abstract_root
                / family
                / f"{args.sample_index:02d}"
                / "abstract"
                / "ground_truth.mp4",
            )
            variants_dir = family_dir / f"{args.sample_index:02d}" / "variants"
            if not variants_dir.is_dir():
                continue
            for variant_dir in sorted(variants_dir.iterdir()):
                if wanted and variant_dir.name not in wanted:
                    continue
                enqueue(family, variant_dir.name, variant_dir / "ground_truth.mp4")

        if not jobs:
            raise SystemExit("no frames found; check --render-root and --sample-index")
        logger.info("%d frames to judge", len(jobs))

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
        sampling = SamplingParams(temperature=0.0, max_tokens=args.max_tokens)

        naming_reqs, kind_reqs, orders = [], [], []
        for _, _, _, path in jobs:
            image = Image.open(path).convert("RGB")
            image.thumbnail((896, 896), Image.LANCZOS)
            naming, kind, order = build_requests(image, processor, rng)
            naming_reqs.append(naming)
            kind_reqs.append(kind)
            orders.append(order)

        name_outs = llm.generate(naming_reqs, sampling)
        logger.info("naming pass done")
        kind_outs = llm.generate(kind_reqs, sampling)
        logger.info("kind pass done")

    readings: list[SceneReading] = []
    for (family, variant, frame, _), name_out, kind_out, order in zip(
        jobs, name_outs, kind_outs, orders
    ):
        name = clean_name(name_out.outputs[0].text)
        letter = pick_letter(kind_out.outputs[0].text)
        kind = order[letter] if letter is not None else None
        lowered = name.lower()
        readings.append(
            SceneReading(
                family=family,
                variant=variant,
                frame=frame,
                name=name,
                kind=kind,
                domain_hit=any(k in lowered for k in domain_keywords(variant))
                if variant != "abstract"
                else False,
                diagram_word=any(w in lowered.split() for w in DIAGRAM_WORDS),
            )
        )

    verdicts: list[SceneVerdict] = []
    for family in sorted({r.family for r in readings}):
        for variant in sorted({r.variant for r in readings if r.family == family}):
            rows = [r for r in readings if r.family == family and r.variant == variant]
            verdict = summarise(rows, variant, is_control=(variant == "abstract"))
            verdicts.append(verdict)
            logger.info(
                "%-6s %-22s %-18s place %.2f  domain %.2f  cov %.2f",
                family,
                variant,
                verdict.verdict,
                verdict.place_rate,
                verdict.domain_hit_rate,
                verdict.coverage,
            )

    broken = [v for v in verdicts if v.verdict == "INSTRUMENT_BROKEN"]
    summary = {
        "model": args.model,
        "seed": args.seed,
        "instrument_valid": not broken,
        "broken_controls": [v.family for v in broken],
        "counts": {
            name: sum(1 for v in verdicts if v.verdict == name)
            for name in (
                "OK",
                "WRONG_DOMAIN",
                "READS_AS_DIAGRAM",
                "UNRELIABLE",
                "CONTROL_OK",
                "INSTRUMENT_BROKEN",
            )
        },
        "variants": [v.to_dict() for v in verdicts],
        "readings": [r.to_dict() for r in readings],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n")
    if broken:
        logger.error(
            "ABSTRACT CONTROL FAILED for %s -- no staged number in this run is interpretable",
            ", ".join(v.family for v in broken),
        )
    logger.info("wrote %s -- %s", args.out, summary["counts"])


if __name__ == "__main__":
    main()
