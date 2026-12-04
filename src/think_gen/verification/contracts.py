"""Source-specific task contracts for the available natural-domain pilots."""

from __future__ import annotations

import json
from pathlib import Path

from .core import digest

RULES = {
    "G-12": (
        "10x10 grid: preserve start, goal, three reward identities/colors and their cells. "
        "One mapped agent visits every reward and ends at the goal; rewards disappear only "
        "on contact and stay absent. Preserve shortest-path semantics from the original prompt. "
        "Different equal-length legal solutions and motion timing are allowed. Quantize in "
        "the scene grid, never demand equality of rendered trajectories. If shortest-path "
        "length cannot be established, transition is REVIEW rather than PASS. Agent's theme "
        "color may change (orange marker to white robot); reward-color correspondence may not."
    ),
    "O-15": (
        "This particular source asks for SIX elastic boundary bounces and then a stop, NOT "
        "a fixed elapsed time. One green ball starts at the source position and direction, "
        "bounces six times, and ends at the specified wall location. Permit approximate speed, "
        "timing and small motion imperfections; preserve bounce count, ball identity/color "
        "and endpoint. Do not fail because the number of seconds differs."
    ),
    "O-17": (
        "Two colored circular entities move together and fully merge at their initial midpoint. "
        "The final scene contains ONE resulting entity, with source target RGB [0,144,161]; "
        "initial RGB values are [213,78,56] and [239,120,112]. Surface shading may differ. "
        "Motion timing and transient overlap can differ, but the original source result/color "
        "arithmetic is authoritative, not a substituted real-paint or additive-light rule. "
        "Final position and result identity must remain equivalent. Numeric final color is "
        "checked separately from an independently observed region."
    ),
    "O-18": (
        "Preserve incident configuration and air/glass interface. A refracted ray starts at "
        "the incident/interface contact, extends on the correct side and remains visible at "
        "the end. Preserve the source final refracted angle. Reveal speed, intensity, ray "
        "color and texture may follow the declared natural representation. Do not demand "
        "source frame timing. Refracted angle tolerance is 3 degrees; do not invent a precise "
        "angle from verbal intuition. Numeric measurement is separate where observable."
    ),
    "O-39": (
        "Preserve the source maze connectivity, start and goal. Demonstrate a continuous legal "
        "four-neighbor route from start to goal without crossing/repainting walls. Different "
        "legal routes and timing are allowed. The abstract source uses accumulating path marks: "
        "a continuously visible moving natural agent may demonstrate the route instead under "
        "this relaxed protocol. If the chosen representation uses marks, they cannot contradict "
        "the demonstrated path. There must be observable completion at the original goal."
    ),
    "G-21": (
        "Preserve three stationary yellow round, green triangular, yellow square objects and "
        "their arrangement. ONE finite opaque panel passes down IN FRONT, hides them, continues "
        "down and reveals the same objects; finally all three are visible and the panel has "
        "exited below. Timing may differ; replacing descent with lift/retraction, splitting "
        "the panel or changing objects is invalid."
    ),
}


def resolve_source(family: str, abstract_root: Path, omni_root: Path) -> dict:
    """Find the reference by explicit family locations, retaining its original prompt."""
    choices = [
        abstract_root / family / "00/abstract",
        omni_root / "natural-omni-detailed/inputs" / family,
        omni_root / "natural-omni-new-families-v1/inputs" / family,
    ]
    for directory in choices:
        video = next(
            (
                directory / n
                for n in ("ground_truth.mp4", "source.mp4")
                if (directory / n).is_file()
            ),
            None,
        )
        if video is None:
            continue
        metadata = directory / "metadata.json"
        prompt = next(
            (
                directory / n
                for n in ("prompt.txt", "original_prompt.txt")
                if (directory / n).is_file()
            ),
            None,
        )
        return {
            "video": str(video.resolve()),
            "sha256": digest(video),
            "metadata": json.loads(metadata.read_text()) if metadata.exists() else {},
            "metadata_path": str(metadata.resolve()) if metadata.exists() else None,
            "metadata_sha256": digest(metadata) if metadata.exists() else None,
            "prompt": prompt.read_text() if prompt else "",
            "prompt_sha256": digest(prompt) if prompt else None,
        }
    return {}


def make_contract(family: str, source: dict) -> dict:
    """Freeze the task semantics, allowed variation, and provisional tolerances."""
    return {
        "family": family,
        "supported": family in RULES,
        "rules": RULES.get(family, "No reviewed family contract: all semantics need REVIEW"),
        "source": source,
        "endpoint_policy": "terminal_state",
        "terminal_window_s": 0.5,
        "position_tolerance_cell_widths": 0.2,
        "delta_e00_tolerance": 5.0,
        "angle_tolerance_degrees": 3.0,
        "quality_floor": 4,
        "calibration": "Provisional; no independent human precision calibration yet",
        "strict_source_trajectory": False,
        "mapping_policy": "Allow declared natural object substitutions; preserve task roles, "
        "answer-bearing attributes and source task logic. Generation prompts "
        "describe mappings but cannot override the frozen family contract.",
    }
