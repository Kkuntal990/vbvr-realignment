#!/usr/bin/env python3
"""Build five plain-I2V inputs from full-frame photographic visual prompts."""

from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

from ccnf_items import CSV_COLUMNS, WAN_NEGATIVE_PROMPT

PROBES: dict[str, tuple[str, str]] = {
    "G-12": (
        "G-12__vipe_unconstrained",
        "Locked overhead camera. A small wheeled garden rover leaves the green charging mat, "
        "drives through the wooden garden corridors, visits and collects all three produce "
        "baskets, then stops on the red delivery mat. Its wheels rotate against the soil; it "
        "turns only where the corridors permit, never crosses a divider, teleports, slides "
        "sideways, or duplicates. Natural daylight and physically realistic motion.",
    ),
    "O-15": (
        "O-15__vipe_unconstrained",
        "Locked overhead camera. The cue strikes the green billiard ball once and then stops. "
        "The ball rolls across the felt, rebounds naturally from the rubber cushions several "
        "times with equal incidence and reflection angles, gradually loses speed, and remains "
        "a rigid sphere. No camera movement, morphing, streak attached to the ball, extra ball, "
        "or impossible penetration of the rails.",
    ),
    "O-17": (
        "O-17__vipe_unconstrained",
        "Locked overhead macro photograph. The blue and yellow wet watercolor drops slowly "
        "spread through the paper fibers by capillary action until their edges meet. Pigments "
        "diffuse and intermingle at the contact region to form a natural green mixture, with "
        "soft wet boundaries and no rigid-disc sliding, teleportation, extra drops, hands, or "
        "camera movement.",
    ),
    "O-18": (
        "O-18__vipe_unconstrained",
        "Locked overhead laboratory camera. The mounted red laser switches on. A straight red "
        "ray travels from the emitter to the water surface, bends toward the surface normal as "
        "it enters the denser water, then continues as one straight refracted ray inside the "
        "tank. The apparatus and water remain fixed. No sweeping beam, curved ray, duplicated "
        "laser, moving tank, diagram annotations, hands, or camera movement.",
    ),
    "O-39": (
        "O-39__vipe_unconstrained",
        "Locked overhead drone camera. The small four-wheeled field rover drives into the corn "
        "maze and follows the open dirt corridors toward the red survey flag. Its wheels turn, "
        "the chassis follows corners with inertia, and it stays on the ground without crossing "
        "corn walls, teleporting, sliding sideways, duplicating, leaving a glowing path, or "
        "moving the camera. Natural wind may move the corn leaves subtly.",
    ),
}

NEGATIVE_SUFFIX = (
    "camera motion, pan, zoom, morphing, teleportation, duplicated objects, extra objects, "
    "object disappearance, rigid cutout motion, sliding without rotation, illustration, CGI"
)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--anchors", type=Path, default=Path("outputs/vipe-unconstrained-smoke/anchors")
    )
    parser.add_argument("--output", type=Path, default=Path("outputs/natural-alt/input"))
    return parser.parse_args()


def row(caption: str) -> dict[str, str | int | float]:
    """Return the no-force CSV row consumed by the plain-I2V arm."""
    values: dict[str, str | int | float] = {column: -1 for column in CSV_COLUMNS}
    values.update({"image": "plate.png", "width": 832, "height": 480, "caption": caption})
    return values


def main() -> None:
    """Copy anchors and write one no-force item per family."""
    args = parse_args()
    for family, (key, caption) in PROBES.items():
        source = args.anchors / family / "plate.png"
        if not source.is_file():
            raise FileNotFoundError(source)
        item = args.output / key
        images = item / "images"
        images.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, images / "plate.png")
        (item / "caption.txt").write_text(caption + "\n")
        (item / "negative_prompt.txt").write_text(f"{WAN_NEGATIVE_PROMPT}, {NEGATIVE_SUFFIX}\n")
        with (item / "nocause.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerow(row(caption))
        print(f"{key}: {images / 'plate.png'}")


if __name__ == "__main__":
    main()
