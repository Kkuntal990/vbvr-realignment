#!/usr/bin/env python3
"""Prepare the two accepted photographic anchors for a Cosmos3 plate-only smoke."""

from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass(frozen=True)
class Item:
    family: str
    prompt: str


ITEMS = (
    Item(
        "O-18",
        "Locked overhead laboratory camera. The blue laser beam enters the transparent optical "
        "gel at the marked interface point and continues inside the gel as one straight "
        "refracted beam bent toward the surface normal. The tank, interface, annotation, and "
        "camera stay fixed. The laser behaves like real light in transparent matter.",
    ),
    Item(
        "O-32",
        "Locked overhead tabletop camera. The single rigid red ball rolls naturally along the "
        "J-shaped sequence of eleven blue raceway guides, following the curve with plausible "
        "contact, inertia, rolling rotation, and gradual slowing. Every guide remains fixed and "
        "the camera does not move.",
    ),
)

NEGATIVE = (
    "animation, illustration, CGI, morphing, teleportation, sliding without rotation, floating, "
    "impossible collision, object penetration, duplicated object, missing object, changed count, "
    "changed color, camera movement, pan, zoom, crop, flicker, watermark"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--o18-anchor", type=Path, required=True)
    parser.add_argument("--o32-anchor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def prepare(anchor: Path, item: Item, output: Path) -> None:
    if not anchor.is_file():
        raise FileNotFoundError(anchor)
    item_dir = output / item.family
    images = item_dir / "images"
    images.mkdir(parents=True, exist_ok=True)
    with Image.open(anchor) as source:
        source.convert("RGB").resize((512, 512), Image.Resampling.LANCZOS).save(
            images / "plate.png"
        )
    shutil.copy2(anchor, item_dir / "anchor_full_resolution.png")
    (item_dir / "caption.txt").write_text(item.prompt + "\n")
    (item_dir / "negative_prompt.txt").write_text(NEGATIVE + "\n")


def main() -> None:
    args = parse_args()
    anchors = {"O-18": args.o18_anchor, "O-32": args.o32_anchor}
    for item in ITEMS:
        prepare(anchors[item.family], item, args.output)
        print(f"{item.family}: {args.output / item.family / 'images' / 'plate.png'}")


if __name__ == "__main__":
    main()
