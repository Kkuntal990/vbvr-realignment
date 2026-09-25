"""Refine every plated natural staging with Wan VACE, one item at a time.

This generalises the O-39 corn-maze pilot, which produced the only natural clips anyone has
called realistic. That run conditioned VACE on a *composite* (a hand-edited photoreal plate
animated by the simulator's own path) because ``compose_natural_clip.py`` exists for O-39.
It does not exist for any other family -- it reads ``parameters["grid"]``, runs maze
pathfinding and re-lights route lamps, all O-39 semantics -- so a composite is not available
for G-12, O-15, O-17 or O-18.

It is also not necessary. VACE wants a *structure* signal, and our Cycles render already is
one: exact geometry, exact motion, answer preserved by construction. So:

    control video   = the v9 Cycles clip     (structure and motion)
    reference image = the hand-edited plate  (appearance)

which is the same division of labour as the corn maze, minus the compositing step, and it
works for any family that has a plate.

Each item is generated independently and written straight to the PVC, so a preempted pod
loses one clip rather than the run. Items that already have an output are skipped unless
``--overwrite`` is passed.
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# Wan VACE requires 4k+1 frames. Our clips are 96 or 80 frames, so they map to 97 and 81.
def vace_frames(source_frames: int) -> int:
    """Round a source length up to the nearest 4k+1 VACE accepts."""
    return source_frames + (1 if source_frames % 4 == 0 else (5 - source_frames % 4) % 4)


# What each staging is meant to look like. The prompt names the DOMAIN and the materials and
# says nothing about the task -- describing the task invites the model to re-stage it.
SCENE: dict[str, str] = {
    "allotment_plots": "a real community allotment seen straight down, timber-edged beds of "
    "dark soil, gravel paths, weathered netting",
    "market_stalls": "a real open-air market seen straight down, fabric canopies, worn "
    "paving, crates of produce",
    "solar_farm": "a real solar farm seen straight down, glass photovoltaic panels on steel "
    "frames, mown grass between rows",
    "air_hockey_table": "a real air-hockey table photographed straight down, scuffed white "
    "laminate playfield, aluminium rails",
    "billiards_table": "a real billiards table photographed straight down, napped green "
    "baize, polished hardwood rails, leather pockets",
    "robot_vacuum": "a real living-room floor photographed straight down, oak boards, a wool "
    "rug, painted skirting",
    "petri_dish": "a real petri dish on a laboratory bench photographed straight down, "
    "agar gel, condensation, brushed steel",
    "stained_glass": "real stained glass on a light table photographed straight down, leaded "
    "cames, coloured glass, visible glass texture",
    "watercolour_paper": "real watercolour paper photographed straight down, cold-pressed "
    "cotton rag texture, pigment settling into the tooth",
    "aquarium_tank": "a real glass aquarium photographed straight down, water surface, "
    "silicone seams, a wooden stand",
    "car_windscreen": "a real car windscreen photographed straight down, laminated glass, "
    "wiper arcs, painted bodywork",
    "pool_surface": "a real swimming pool photographed straight down, tiled surround, "
    "chlorinated water, caustics on the floor",
}

# Every failure mode the pilot's negative prompt named, plus the ones our gates have caught.
NEGATIVE = (
    "animation, illustration, CGI, video game, miniature, toy, synthetic texture, "
    "camera movement, zoom, perspective change, deformation, changing layout, "
    "moved objects, extra objects, duplicated objects, changed colours, recoloured markers, "
    "text, watermark, blur, flicker"
)


@dataclass
class Item:
    """One staging to refine."""

    family: str
    variant: str
    control: Path
    reference: Path
    output: Path
    report: Path
    frames: int = 0
    status: str = "pending"
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "control": str(self.control),
            "reference": str(self.reference),
            "output": str(self.output),
            "frames": self.frames,
            "status": self.status,
            "detail": self.detail,
        }


@dataclass
class RunReport:
    """Everything the run produced, written after every item."""

    model_id: str
    height: int
    width: int
    steps: int
    seed: int
    items: list[Item] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "height": self.height,
            "width": self.width,
            "steps": self.steps,
            "seed": self.seed,
            "counts": {
                name: sum(1 for i in self.items if i.status == name)
                for name in ("done", "skipped", "failed", "pending")
            },
            "items": [i.to_dict() for i in self.items],
        }


def probe_frames(video: Path) -> int:
    """Return a clip's frame count, decoding it if the container does not say."""
    for args in (
        ["-show_entries", "stream=nb_frames"],
        ["-count_frames", "-show_entries", "stream=nb_read_frames"],
    ):
        out = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                *args,
                "-of",
                "csv=p=0",
                str(video),
            ],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if out.isdigit() and int(out) > 0:
            return int(out)
    return 0


def discover(plate_root: Path, control_root: Path, out_root: Path) -> list[Item]:
    """Pair every edited plate with the Cycles clip of the same item."""
    items: list[Item] = []
    for plate in sorted(plate_root.glob("*/*/variants/*/edited_plate.png")):
        variant = plate.parent.name
        sample = plate.parent.parent.parent.name
        family = plate.parent.parent.parent.parent.name
        control = control_root / family / sample / "variants" / variant / "ground_truth.mp4"
        if not control.is_file():
            logger.warning("no control clip for %s/%s, skipping", family, variant)
            continue
        base = out_root / family / sample / variant
        items.append(
            Item(
                family=family,
                variant=variant,
                control=control,
                reference=plate,
                output=base / "vace.mp4",
                report=base / "vace_report.json",
            )
        )
    return items


def build_command(item: Item, args: argparse.Namespace) -> list[str]:
    """Assemble the refinement command for one item."""
    scene = SCENE.get(item.variant, f"a real {item.variant.replace('_', ' ')}")
    prompt = (
        f"A genuine photograph of {scene}. Photographic materials, natural light and "
        "coherent contact shadows. Match the reference image's appearance exactly. "
        "Preserve the input video's layout, object positions, colours, motion and timing. "
        "Change surface appearance only. The camera is completely static."
    )
    command = [
        sys.executable,
        str(args.runner),
        "--control-video",
        str(item.control),
        "--reference-image",
        str(item.reference),
        "--output",
        str(item.output),
        "--report",
        str(item.report),
        "--model-id",
        args.model_id,
        "--height",
        str(args.height),
        "--width",
        str(args.width),
        "--num-frames",
        str(item.frames),
        "--fps",
        str(args.fps),
        "--steps",
        str(args.steps),
        "--seed",
        str(args.seed),
        "--prompt",
        prompt,
        "--negative-prompt",
        NEGATIVE,
    ]
    if args.vace_model_path:
        command += [
            "--vace-model-path",
            str(args.vace_model_path),
            "--t5-path",
            str(args.t5_path),
            "--vae-path",
            str(args.vae_path),
            "--tokenizer-path",
            str(args.tokenizer_path),
        ]
    return command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runner", type=Path, required=True, help="Path to run_vace_refinement.py."
    )
    parser.add_argument("--plate-root", type=Path, required=True)
    parser.add_argument("--control-root", type=Path, required=True)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--model-id", default="Wan-AI/Wan2.1-VACE-1.3B")
    parser.add_argument("--vace-model-path", type=Path, default=None)
    parser.add_argument("--t5-path", type=Path, default=None)
    parser.add_argument("--vae-path", type=Path, default=None)
    parser.add_argument("--tokenizer-path", type=Path, default=None)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20260907)
    parser.add_argument("--families", default="", help="Optional comma-separated filter.")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--summary", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    wanted = {f.strip() for f in args.families.split(",") if f.strip()}

    items = discover(args.plate_root, args.control_root, args.out_root)
    if wanted:
        items = [i for i in items if i.family in wanted]
    if args.limit:
        items = items[: args.limit]
    if not items:
        raise SystemExit("no plated items found; check --plate-root and --control-root")

    report = RunReport(args.model_id, args.height, args.width, args.steps, args.seed, items)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    logger.info("%d items to refine", len(items))

    for index, item in enumerate(items, 1):
        tag = f"{item.family}/{item.variant}"
        if item.output.is_file() and not args.overwrite:
            item.status, item.detail = "skipped", "output already present"
            logger.info("[%d/%d] %-28s SKIP (already done)", index, len(items), tag)
            args.summary.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
            continue

        source_frames = probe_frames(item.control)
        if source_frames <= 0:
            item.status, item.detail = "failed", "could not read the control clip's length"
            logger.error("[%d/%d] %-28s FAIL (unreadable control)", index, len(items), tag)
            args.summary.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
            continue
        item.frames = vace_frames(source_frames)

        item.output.parent.mkdir(parents=True, exist_ok=True)
        logger.info(
            "[%d/%d] %-28s %d -> %d frames", index, len(items), tag, source_frames, item.frames
        )
        result = subprocess.run(build_command(item, args), capture_output=True, text=True)
        if result.returncode == 0 and item.output.is_file():
            item.status, item.detail = "done", ""
            logger.info("[%d/%d] %-28s done", index, len(items), tag)
        else:
            item.status = "failed"
            # Keep the tail of stderr: the whole log would swamp the summary, and the
            # cause is always at the end.
            item.detail = (result.stderr or result.stdout or "")[-1200:]
            logger.error("[%d/%d] %-28s FAILED rc=%s", index, len(items), tag, result.returncode)
            logger.error("%s", item.detail[-600:])
        args.summary.write_text(json.dumps(report.to_dict(), indent=2) + "\n")

    counts = report.to_dict()["counts"]
    logger.info("wrote %s -- %s", args.summary, counts)


if __name__ == "__main__":
    main()
