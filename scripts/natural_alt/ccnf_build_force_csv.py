#!/usr/bin/env python3
"""Build the CAUSE / WRONG-CAUSE / NO-CAUSE rows in Goal Force's verified CSV schema.

Reads ``layout.json`` (written by ``ccnf_plate_layout.py``; all coordinates in fitted
832x480 pixels with y measured from the TOP) and emits three CSVs per item next to it:

* ``cause.csv``   -- the true impulse (object, direction, magnitude) from the twin's state;
* ``wrong.csv``   -- the counterfactual impulse (other object / opposite or rotated direction)
  under the SAME caption as CAUSE, so a CAUSE-vs-WRONG gap is attributable to the
  control-signal channel alone (``--wrong-caption`` opts into the item's alternative
  caption, which report_ccnf then flags as a caption confound);
* ``nocause.csv`` -- same plate, every force field ``-1``; the runner MUST call the pipeline
  with ``controlnet=False`` for this row (see ``ccnf_items`` docstring for why).

Also writes ``caption.txt`` and ``negative_prompt.txt``.  The conversion helpers here are
the single source of truth for the Goal Force coordinate conventions:

* :func:`coordy_from_top` -- ``coordy = height - y`` (the dataset places the blob at
  ``(1 - coordy/H) * H``);
* :func:`angle_yup_from_vector` -- screen-space vector (x right, y DOWN) -> CCW degrees
  with y UP, which is what ``projectile_force_angle`` means;
* :func:`blob_travel_px` -- magnitude -> blob travel in pixels, for overlays only.

Example:
    python scripts/natural_alt/ccnf_build_force_csv.py --family O-24
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_items import (  # noqa: E402
    CSV_COLUMNS,
    FORCE_MAX,
    FORCE_MIN,
    INPUT_ROOT,
    TARGET_HEIGHT,
    TARGET_WIDTH,
    CcnfItem,
    selected_items,
)

logger = logging.getLogger(__name__)

NO_FORCE = -1.0


def blob_end_xy(
    x: float, y_from_top: float, angle_deg: float, magnitude: float
) -> tuple[float, float]:
    """Where the control blob ends on screen (fitted px, y from top) for a direct force."""
    dx, dy = vector_from_angle_yup(angle_deg)
    travel = blob_travel_px(magnitude)
    return (float(x) + dx * travel, float(y_from_top) + dy * travel)


def blob_end_in_frame(
    x: float, y_from_top: float, angle_deg: float, magnitude: float
) -> tuple[bool, tuple[float, float]]:
    """Whether the blob's END lies inside 832x480 (the model is shown a truncated impulse
    otherwise -- O-15 at magnitude 350 leaves the top edge at ~30 % of its travel)."""
    end = blob_end_xy(x, y_from_top, angle_deg, magnitude)
    inside = 0.0 <= end[0] < TARGET_WIDTH and 0.0 <= end[1] < TARGET_HEIGHT
    return inside, end


def coordy_from_top(y_from_top: float, height: int = TARGET_HEIGHT) -> float:
    """Convert a y measured from the top row to Goal Force's bottom-origin ``coordy``."""
    return float(height) - float(y_from_top)


def y_from_top_from_coordy(coordy: float, height: int = TARGET_HEIGHT) -> float:
    """Inverse of :func:`coordy_from_top`."""
    return float(height) - float(coordy)


def angle_yup_from_vector(dx: float, dy_down: float) -> float:
    """Angle in degrees, CCW from +x with y UP, of a screen-space vector (y DOWN).

    ``(1, 0)`` -> 0 (right); ``(0, -1)`` (up on screen) -> 90; ``(-1, 0)`` -> 180;
    ``(0, 1)`` (down on screen) -> 270.
    """
    return math.degrees(math.atan2(-dy_down, dx)) % 360.0


def vector_from_angle_yup(angle_deg: float) -> tuple[float, float]:
    """Unit screen-space vector (x right, y DOWN) for a y-up CCW angle in degrees."""
    rad = math.radians(angle_deg)
    return (math.cos(rad), -math.sin(rad))


def angle_yup_from_ydown_radians(direction: float) -> float:
    """VBVR's ``direction`` (radians, y DOWN image convention) -> y-up CCW degrees."""
    return angle_yup_from_vector(math.cos(direction), math.sin(direction))


def blob_travel_px(magnitude: float, width: int = TARGET_WIDTH) -> float:
    """Blob travel in pixels for a magnitude, per ``ControlSignalDataset_Balls``."""
    fraction = (float(magnitude) - FORCE_MIN) / (FORCE_MAX - FORCE_MIN)
    return width / 8.0 + (width / 2.0 - width / 8.0) * fraction


@dataclass(frozen=True)
class ForceRow:
    """One Goal Force CSV row (direct force on the projectile, or none)."""

    image: str
    projectile_force_angle: float
    projectile_force_magnitude: float
    projectile_coordx: int
    projectile_coordy: int
    projectile_mass: float
    caption: str
    width: int = TARGET_WIDTH
    height: int = TARGET_HEIGHT

    @property
    def has_force(self) -> bool:
        return self.projectile_force_magnitude != NO_FORCE

    def to_dict(self) -> dict[str, Any]:
        return {
            "image": self.image,
            "projectile_force_angle": self.projectile_force_angle,
            "projectile_force_magnitude": self.projectile_force_magnitude,
            "projectile_coordx": self.projectile_coordx,
            "projectile_coordy": self.projectile_coordy,
            "projectile_mass": self.projectile_mass,
            "target_indirect_force_angle": NO_FORCE,
            "target_indirect_force_magnitude": NO_FORCE,
            "target_coordx": -1,
            "target_coordy": -1,
            "target_mass": -1,
            "width": self.width,
            "height": self.height,
            "caption": self.caption,
        }


def force_row(spec: dict[str, Any], caption: str, image: str = "plate.png") -> ForceRow:
    """Build a direct-force row from a ``layout.json`` cause block (fitted px, y from top)."""
    x, y = spec["projectile_xy"]
    if not (0 <= x < TARGET_WIDTH and 0 <= y < TARGET_HEIGHT):
        raise ValueError(f"projectile_xy {spec['projectile_xy']} outside the 832x480 frame")
    magnitude = float(spec["magnitude"])
    if not FORCE_MIN <= magnitude <= FORCE_MAX:
        raise ValueError(f"magnitude {magnitude} outside [{FORCE_MIN}, {FORCE_MAX}]")
    inside, end = blob_end_in_frame(x, y, float(spec["angle_deg"]), magnitude)
    if not inside:
        logger.warning(
            "blob end (%.0f, %.0f) lies OUTSIDE 832x480 for angle %.1f mag %.0f from (%.0f, %.0f): "
            "the model is shown a truncated impulse (recorded in gen_report.json)",
            end[0],
            end[1],
            float(spec["angle_deg"]),
            magnitude,
            x,
            y,
        )
    return ForceRow(
        image=image,
        projectile_force_angle=round(float(spec["angle_deg"]) % 360.0, 3),
        projectile_force_magnitude=magnitude,
        projectile_coordx=int(round(x)),
        projectile_coordy=int(round(coordy_from_top(y))),
        projectile_mass=float(spec.get("mass", -1)),
        caption=caption,
    )


def no_force_row(caption: str, image: str = "plate.png") -> ForceRow:
    """The NO-CAUSE row: every force field ``-1`` (run with ``controlnet=False``)."""
    return ForceRow(
        image=image,
        projectile_force_angle=NO_FORCE,
        projectile_force_magnitude=NO_FORCE,
        projectile_coordx=-1,
        projectile_coordy=-1,
        projectile_mass=NO_FORCE,
        caption=caption,
    )


def write_rows(path: Path, rows: list[ForceRow]) -> None:
    """Write rows with the exact Goal Force column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CSV_COLUMNS))
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_dict())


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read a Goal Force CSV back (all values as strings, as the dataset would see them)."""
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def build_item(
    item: CcnfItem, input_root: Path, wrong_caption_variant: bool = False
) -> dict[str, Any]:
    """Write the three CSVs plus caption/negative-prompt files for one item.

    The WRONG-CAUSE row carries the CAUSE caption by default: the spec lists WRONG as
    'same plate' and licenses no caption change, and only an identical caption makes a
    CAUSE-vs-WRONG gap attributable to the control signal.  ``wrong_caption_variant``
    swaps in the item's alternative caption instead (a deliberate, reported confound).
    """
    input_dir = input_root / item.key
    layout = json.loads((input_dir / "layout.json").read_text())
    caption = str(layout.get("caption") or item.caption)
    wrong_caption = caption
    if wrong_caption_variant:
        wrong_caption = str(layout.get("wrong_caption") or item.wrong_caption)
    negative = str(layout.get("negative_prompt") or item.negative_prompt)
    rows = {
        "cause": force_row(layout["cause"], caption),
        "wrong": force_row(layout["wrong_cause"], wrong_caption),
        "nocause": no_force_row(caption),
    }
    for arm, row in rows.items():
        write_rows(input_dir / f"{arm}.csv", [row])
    (input_dir / "caption.txt").write_text(caption + "\n")
    (input_dir / "negative_prompt.txt").write_text(negative + "\n")
    for arm, row in rows.items():
        logger.info(
            "%s %-7s angle=%7.2f mag=%6.1f xy_top=(%d,%d) coordy=%d",
            item.key,
            arm,
            row.projectile_force_angle,
            row.projectile_force_magnitude,
            row.projectile_coordx,
            int(y_from_top_from_coordy(row.projectile_coordy)) if row.has_force else -1,
            row.projectile_coordy,
        )
    return {arm: row.to_dict() for arm, row in rows.items()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--family", nargs="*", help="registry keys to build (default: every staging)"
    )
    parser.add_argument("--input-root", type=Path, default=INPUT_ROOT)
    parser.add_argument(
        "--wrong-caption",
        action="store_true",
        help="give the WRONG-CAUSE row the item's alternative caption instead of the CAUSE "
        "caption (a caption confound; report_ccnf flags it)",
    )
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    for item in selected_items(args.family):
        build_item(item, args.input_root, wrong_caption_variant=args.wrong_caption)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
