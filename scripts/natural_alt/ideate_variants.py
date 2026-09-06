#!/usr/bin/env python3
"""VIPE's ideator step: propose diverse natural stagings for a family, element by element.

VIPE (docs/vipe-quality-survey.md) gets its variety from a *sequence* of proposals by
Gemini, each conditioned on the ones before it so the set is forced apart, and its
correctness from prompts that substitute each abstract element for a real one with explicit
invariants ("of exactly the same length, orientation, and placement ... Do not add anything
else").  This module reproduces that step for our families with three additions of our own:

* the owner's four staging rules from "Ten families, hundred stagings" are the constitution
  -- would this place exist anyway; the boundary must be intrinsic; no tabletop trap; the
  answer colour must not collide with the ground;
* the element list is read from the abstract clip by ``abstract_state`` rather than typed,
  so nothing is forgotten and every proposal must map every element;
* the natural-v9 variants already rendered are passed as things to be *unlike*, so the new
  set is genuinely different from what the project already has.

The output is a JSON file of proposals per family.  A human (or a second pass) curates it
to ten; the curated ten live in ``variants50.py``.

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/ideate_variants.py \\
        --abstract-root /tmp/abstract --out outputs/analysis/variant_ideas.json --n 12
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402
import google_client  # noqa: E402

logger = logging.getLogger(__name__)

IDEATOR_MODELS: tuple[str, ...] = (
    "gemini-3.1-pro-preview",  # what VIPE used; 504s under load, tried once
    "gemini-3.6-flash",  # answered in 1.2 s when 3.7/3.8 were 503 (2026-09-05)
    "gemini-3.5-flash-lite",
)

RULES = """
Four rules every staging must pass (from the project's staging spec):
1. WOULD THIS PLACE EXIST ANYWAY? A corn maze passes -- people build them. "Refinery pipes
   arranged as a maze" fails; nobody has built that. Pick places that exist for their own
   reasons and happen to have this structure.
2. THE BOUNDARY MUST BE INTRINSIC. Whatever stops or contains the motion must be something
   that would be there regardless -- a kerb, a machine guard, a rink board, a bunker lip --
   never a rim added because the task needs one.
3. NO TABLETOP TRAP. Air hockey, foosball, billiards, pinball and any "bounded rectangle
   viewed from above on a table" map onto the abstract diagram too perfectly and never
   escape it. At most ONE tabletop staging in the whole set, and it must be a real one.
4. THE ANSWER COLOUR MUST NOT COLLIDE. The moving or marked objects must stay readable
   against the ground: no green ball on green grass, no tan marker on soil.
"""

EXISTING_VARIANTS: dict[str, list[str]] = {
    "G-12": [
        "allotment_plots",
        "car_park",
        "chocolate_box",
        "construction_yard",
        "container_slots",
        "data_centre_floor",
        "market_stalls",
        "seed_tray",
        "solar_farm",
        "vending_machine",
    ],  # fmt: skip
    "O-15": [
        "air_hockey_table",
        "billiards_table",
        "bowling_lane",
        "bumper_car_arena",
        "foosball_pitch",
        "ice_rink",
        "parcel_sorter",
        "pinball_playfield",
        "robot_vacuum",
        "squash_court",
    ],  # fmt: skip
    "O-17": [
        "candy_wrappers",
        "filter_lightbox",
        "ink_rollers",
        "lighting_gels",
        "microscope_slide",
        "overhead_projector",
        "petri_dish",
        "stained_glass",
        "tie_dye_fabric",
        "watercolour_paper",
    ],  # fmt: skip
    "O-18": [
        "aquarium_tank",
        "car_windscreen",
        "fog_tank",
        "gelatin_block",
        "gemstone_table",
        "oil_layer",
        "optical_bench",
        "pool_surface",
        "projector_block",
        "window_pane",
    ],  # fmt: skip
    "O-39": [
        "cattle_pens",
        "circuit_board",
        "container_yard",
        "corn_maze",
        "hay_bale_maze",
        "hedge_maze",
        "library_stacks",
        "refinery_pipes",
        "snow_paths",
        "warehouse_aisles",
    ],  # fmt: skip
}

# What the abstract clip depicts, in words the ideator can reason about. Read from the
# abstract prompt and from watching the clips (2026-09-05).
FAMILY_FACTS: dict[str, str] = {
    "G-12": (
        "A 10x10 grid. A circular agent starts on a green square, visits three diamond-shaped "
        "reward items (each vanishes when reached), moving only up/down/left/right one cell at a "
        "time, and ends on a red square. The grid lines and the two coloured squares never move."
    ),
    "O-15": (
        "A single ball inside a square boundary starts near one corner with a direction arrow, "
        "glides in straight lines and rebounds off the four walls SIX times with angle in equal "
        "to angle out, then comes to rest against the wall of the sixth rebound. Nothing else "
        "moves. The walls are the only structure."
    ),
    "O-17": (
        "Two flat coloured discs on a plain field slide toward each other at equal speed along "
        "a straight line; where they overlap the overlap takes a THIRD colour (as if two colour "
        "filters overlapped); they stop fully overlapped at the midpoint as one disc of the "
        "third colour."
    ),
    "O-18": (
        "A thin light ray comes from above and hits a horizontal interface between two media "
        "at one point; from that point a refracted ray grows steadily into the second medium in "
        "a straight line at a steeper angle, until it reaches the far edge. The incident ray "
        "and the interface never move."
    ),
    "O-39": (
        "A 15x15 maze of walls with corridors. A green marker at the start and a red marker at "
        "the goal. Small yellow dots appear one after another along the corridors, tracing the "
        "single route from start to goal; each dot stays once placed. Walls never move."
    ),
}


def element_summary(state: abstract_state.AbstractState, frame0: Any) -> str:
    """Describe the abstract elements the ideator must map, from the recovered state.

    Args:
        state: Recovered abstract state.
        frame0: BGR first frame (for static-structure colour).

    Returns:
        A short bullet list.
    """
    import cv2  # noqa: PLC0415

    lines = []
    starters = [t for t in state.tracks if t.present_at_start]
    for t in starters:
        b, g, r = (int(v) for v in t.bgr)
        area = t.areas[0]
        origin = t.centroids[0]
        moved = origin is not None and any(
            c is not None and abs(c[0] - origin[0]) + abs(c[1] - origin[1]) > 5 for c in t.centroids
        )
        fate = "vanishes" if t.last_frame < state.n_frames - 1 else "present to the end"
        lines.append(
            f"- object: colour rgb({r},{g},{b}), area {area} px at start, "
            f"{'moves' if moved else 'static'}, {fate}"
        )
    appearing = [t for t in state.tracks if not t.present_at_start]
    if appearing:
        b, g, r = (int(v) for v in appearing[0].bgr)
        lines.append(f"- {len(appearing)} objects APPEAR during the clip, colour rgb({r},{g},{b})")
    hsv = cv2.cvtColor(frame0, cv2.COLOR_BGR2HSV)
    dark = (hsv[..., 2] < 80).mean()
    grey = ((hsv[..., 1] < 40) & (hsv[..., 2] > 80) & (hsv[..., 2] < 235)).mean()
    lines.append(
        f"- static structure: {'black walls/lines' if dark > 0.05 else 'thin grey lines'} "
        f"covering {max(dark, grey) * 100:.0f}% of the frame"
    )
    lines.append("- ground: plain white/near-white field")
    lines.append(
        f"- camera: straight down, locked; clip {state.n_frames} frames at {state.fps:.0f} fps"
    )
    return "\n".join(lines)


def ideate(
    client: Any, family: str, frame0_png: Path, elements: str, n: int
) -> list[dict[str, Any]]:
    """Ask the ideator for ``n`` sequential, mutually different stagings.

    Args:
        client: A ``google.genai`` client.
        family: VBVR family id.
        frame0_png: The abstract first frame.
        elements: The element summary.
        n: Number of proposals.

    Returns:
        Parsed proposals.

    Raises:
        google_client.GoogleApiError: If the model fails or returns unparsable JSON.
    """
    from google.genai import types  # noqa: PLC0415

    prompt = f"""You are the ideator in a pipeline that re-stages abstract visual-reasoning
videos as natural real-world footage. The image is the FIRST FRAME of an abstract clip.
Its dynamics:

{FAMILY_FACTS[family]}

The elements you must map, read from the clip itself:
{elements}

{RULES}

Already built and to be AVOIDED (propose nothing similar): {", ".join(EXISTING_VARIANTS[family])}.

Propose exactly {n} stagings, IN SEQUENCE, each one deliberately different from ALL previous ones
in place category, scale (micro / tabletop / room / yard / aerial), materials and lighting.
Think like a location scout and a physics teacher at once: where in the real world does this
exact motion happen, photographed from directly above with a locked camera? Prefer places
people actually film or photograph this way (drone shots of yards and farms, security cameras,
lab benches, sports broadcasts, factory floors, kitchens, workshops). Reference real practice:
e.g. a refraction tank made visible with milk powder, a curling house, a container yard, a
patch panel, a cattle race, a rink, a fountain jet, a shadow board.

For EACH staging, map EVERY element listed above to a real object of exactly the same size,
position and count, in VIPE style: "Replace the green square with a painted green loading pad
of the same size and position." Name the real thing that stops or contains the motion and why
it would be there anyway. State what the moving object physically is and why it would move
that way. Check the object colour against the ground colour.

Return ONLY a JSON array of {n} objects with these keys:
- "id": snake_case, <= 3 words
- "place": <= 12 words
- "scale": one of micro|tabletop|room|yard|aerial
- "exists_anyway": one sentence
- "boundary": one sentence, what contains/stops the motion and why it is intrinsic
- "element_map": array of {{"abstract": ..., "real": ..., "invariant": ...}} covering the
  ground, the static structure, every object, and any objects that appear
- "motion_reading": one sentence, what the moving thing physically is doing
- "answer_colour_check": one sentence, object hue vs ground hue
- "lighting": one sentence
- "hazards": array of short strings
"""
    image_bytes = frame0_png.read_bytes()
    text = ""
    last_error = ""
    for model in IDEATOR_MODELS:
        for attempt in range(1 if model == IDEATOR_MODELS[0] else 2):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=[
                        types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json", temperature=1.0
                    ),
                )
                text = response.text or ""
                logger.info("%s: ideated with %s", family, model)
                break
            except Exception as exc:  # noqa: BLE001 - the SDK raises many concrete types
                last_error = f"{model}: {type(exc).__name__}: {str(exc)[:160]}"
                logger.warning("%s attempt %d failed: %s", family, attempt + 1, last_error)
                time.sleep(4 * (attempt + 1))
        if text:
            break
    if not text:
        raise google_client.GoogleApiError(f"ideator failed for {family}: {last_error}")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise google_client.GoogleApiError(
            f"ideator returned non-JSON for {family}: {text[:300]!r}"
        ) from exc
    if not isinstance(data, list):
        raise google_client.GoogleApiError(
            f"ideator returned {type(data).__name__}, not a list, for {family}"
        )
    return data


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abstract-root", default="/tmp/abstract")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=sorted(FAMILY_FACTS))
    parser.add_argument("--n", type=int, default=12)
    parser.add_argument("--api-key", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the ideator for each family and write one JSON file.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parse_args(argv)
    client = google_client.make_client(args.api_key, timeout_ms=150_000)
    out: dict[str, Any] = {}
    for family in args.families:
        clip = Path(args.abstract_root) / family / "00" / "abstract" / "ground_truth.mp4"
        frame0 = Path(args.abstract_root) / family / "00" / "abstract" / "first_frame.png"
        state = abstract_state.analyse(clip)
        import cv2  # noqa: PLC0415

        elements = element_summary(state, cv2.imread(str(frame0)))
        logger.info("%s elements:\n%s", family, elements)
        ideas = ideate(client, family, frame0, elements, args.n)
        logger.info(
            "%s: %d proposals -> %s", family, len(ideas), ", ".join(i.get("id", "?") for i in ideas)
        )
        out[family] = {"elements": elements, "proposals": ideas}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
