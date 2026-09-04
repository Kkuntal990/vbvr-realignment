#!/usr/bin/env python3
"""The edit-prompt grammar for the Google-only natural pipeline (plan C3).

Every failed restyle in this project shares one prompt defect: it was a *generation* prompt.
The VACE prompts narrate the task ("collects the three markers in scheduled order, stops on
the red pad"); the first Omni captions describe a scene from nothing ("close product shot of
a billiard table ... shallow depth of field") -- and O-15 came back as exactly the close-up
it was told to make.  An editor given a description makes the description.  An editor given
a *difference* makes the difference.

So every prompt here is four clauses, always in this order, and nothing else:

1. **change** -- the materials and light that may change, named per family.
2. **keep**   -- camera, framing, layout, and every object's count, position, size, shape
   and colour, "exactly as they are".
3. **protect** -- the answer-bearing marks, named explicitly.  A refraction ray is something
   a real scene would not contain; unless it is named, a realistic editor deletes it (Omni
   did, 2026-09-04).
4. **add nothing** -- no new objects, people, text, or effects.

Two vocabularies are banned outright and enforced by ``tests/test_edit_prompts.py``:
framing words (they instruct a reframe) and task words (they leak the answer into the
conditioning and invite the model to *perform* the task rather than repaint it).

The plate prompt (stage 1, Nano Banana Pro on the render's first frame) and the video prompt
(stage 2, Omni Flash on the render clip with the plate as ``<IMAGE_REF_0>``) are built from
the same per-family spec, so the two stages cannot disagree about what the scene is.
"""

from __future__ import annotations

from dataclasses import dataclass

# Framing vocabulary: any of these in a prompt is an instruction to change the camera.
BANNED_FRAMING: tuple[str, ...] = (
    "close-up",
    "close up",
    "product shot",
    "macro",
    "wide shot",
    "depth of field",
    "bokeh",
    "lens",
    "zoom",
    "pan ",
    "tilt",
    "aerial shot",
    "overhead shot",
    "shot of",
    "photograph of",
    "cinematic",
)

# Task vocabulary: any of these states or hints the outcome the guide already fixes.
BANNED_TASK: tuple[str, ...] = (
    "bounce",
    "collect",
    "navigate",
    "shortest",
    "solve",
    "answer",
    "reach",
    "stops at",
    "topple",
    "predict",
    "refract",
    "snell",
    "mix",
    "merge",
)


@dataclass(frozen=True)
class EditSpec:
    """What may change and what must not, for one family's natural variant.

    Attributes:
        family: VBVR family id.
        variant: Natural variant id the spec describes.
        scene: One clause naming the scene as it already is (so the editor edits, not invents).
        change: Materials and light that may change -- the only thing the editor is asked for.
        keep: Family-specific structure that must hold, beyond the universal keep clause.
        protect: The answer-bearing marks, named so a realistic editor does not remove them.
    """

    family: str
    variant: str
    scene: str
    change: str
    keep: str
    protect: str


EDIT_SPECS: dict[str, EditSpec] = {
    "G-12": EditSpec(
        family="G-12",
        variant="allotment_plots",
        scene=(
            "a straight-down view of a 10 by 10 grid of square garden plots with sandy soil, "
            "separated by narrow dark dividers, with a metal rail along the left and right "
            "edges, a green square pad in one cell with a small white cart beside it, a pink "
            "square in one cell, and three small white markers in three cells"
        ),
        change=(
            "make every material read as real: the soil becomes real tilled garden earth "
            "with fine texture and small stones, the dividers become weathered timber board "
            "edging, the rails become scuffed galvanised steel, the light becomes soft "
            "natural daylight with subtle contact shadows"
        ),
        keep=(
            "keep all 100 cells, every divider line, and the two rails exactly where they "
            "are, the same size"
        ),
        protect=(
            "keep the green square pad, the white cart, the pink square and the three white "
            "markers in their exact cells, the same size, shape and colour -- do not move, "
            "combine, recolour, add or remove any of them"
        ),
    ),
    "O-15": EditSpec(
        family="O-15",
        variant="air_hockey_table",
        scene=(
            "a straight-down view of a square air-hockey playfield with a grey perforated "
            "surface, a white centre line and centre circle, a wooden rail on all four sides, "
            "a green puck near the top-left and a small pink disc just below it"
        ),
        change=(
            "make every material read as real: the playfield becomes a real matte "
            "laminate with fine air holes and light wear, the rail becomes real varnished "
            "hardwood with grain, the puck becomes real hard plastic with a soft specular "
            "highlight, the light becomes soft even overhead illumination with a subtle "
            "contact shadow under the puck"
        ),
        keep=(
            "keep the centre line, the centre circle and all four rails exactly where they "
            "are, the same size"
        ),
        protect=(
            "keep the green puck and the small pink disc the same size, shape, colour and "
            "position -- exactly one green puck, exactly one pink disc, nothing else on the "
            "playfield"
        ),
    ),
    "O-17": EditSpec(
        family="O-17",
        variant="candy_wrappers",
        scene=(
            "a straight-down view of a white board with a metal rail on its left and right "
            "edges, on a grey marble surface, with two pink wrapped candies on the board, "
            "one upper-left and one lower-left"
        ),
        change=(
            "make every material read as real: the board becomes real matte white acrylic, "
            "the rails become brushed aluminium, the marble becomes real polished stone with "
            "veining, the candies become real hard candies in translucent twisted wrappers, "
            "the light becomes soft even daylight"
        ),
        keep="keep the board and both rails exactly where they are, the same size",
        protect=(
            "keep both candies the same size, shape, position and exact colour, and keep "
            "any colour that appears where they overlap exactly as it is in the source -- "
            "do not correct it to a physically expected colour"
        ),
    ),
    "O-18": EditSpec(
        family="O-18",
        variant="aquarium_tank",
        scene=(
            "a straight-down view of a wooden desk with a rectangular grey open-top tank in "
            "the lower half, and a thin bright orange-red laser beam coming from the top of "
            "the frame down to the tank's near edge at the centre"
        ),
        change=(
            "make every material read as real: the desk becomes real oak with visible grain, "
            "the tank becomes a real glass-walled tank with a dark stone bottom and clear "
            "water, the laser becomes a real laser beam with a soft glow, the light becomes "
            "soft window daylight"
        ),
        keep="keep the tank the same size and position, its walls exactly where they are",
        protect=(
            "the thin bright orange-red laser beam is the most important thing in the image "
            "and must remain exactly as it is: the same entry point on the tank edge, the "
            "same angle above the tank, the same bend at the surface, and inside the tank the "
            "same straight line, the same length, and the same colour, visible and sharp in "
            "every frame -- do not remove it, fade it, shorten it, redraw it, or hide it "
            "behind reflections"
        ),
    ),
    "O-39": EditSpec(
        family="O-39",
        variant="cattle_pens",
        scene=(
            "a straight-down view of a 15 by 15 maze made of pale timber fence rails on "
            "green grass, with a small red marker on the left side and a small pink circular "
            "marker on the right side"
        ),
        change=(
            "make every material read as real: the fences become real weathered timber "
            "rails and posts with grain and grey patina, the grass becomes real trampled "
            "pasture with mud in the lanes, the light becomes soft overcast daylight with "
            "subtle shadows from the rails"
        ),
        keep=(
            "keep every fence rail and every gap between rails exactly where it is, so the "
            "maze layout is identical -- the same corridors open, the same corridors closed"
        ),
        protect=(
            "keep the red marker and the pink circular marker in their exact positions, the "
            "same size and colour -- do not move, recolour, add or remove any marker"
        ),
    ),
}

UNIVERSAL_KEEP = (
    "Keep the camera exactly where it is, straight down, with the same framing and the "
    "same crop -- do not move or rotate the camera and do not change the distance to the "
    "scene. Keep the layout identical and keep every object at the same position, size, "
    "shape and colour."
)

ADD_NOTHING = (
    "Do not add any object, person, animal, text, logo, optical effect, or anything that is "
    "not already in the source."
)


def plate_prompt(family: str) -> str:
    """Build the stage-1 (image edit) prompt for a family.

    Args:
        family: VBVR family id.

    Returns:
        The four-clause prompt.

    Raises:
        KeyError: If the family has no spec.
    """
    spec = EDIT_SPECS[family]
    return (
        f"This image is {spec.scene}. Edit it so this same scene looks genuinely photographed: "
        f"{spec.change}. {UNIVERSAL_KEEP} {spec.keep}. {spec.protect}. "
        f"{ADD_NOTHING}"
    )


def video_prompt(family: str) -> str:
    """Build the stage-2 (video edit) prompt for a family.

    ``<IMAGE_REF_0>`` is the accepted plate, which is the first frame of this exact scene
    after the stage-1 edit; the instruction is to carry that look through the clip while
    changing nothing else.

    Args:
        family: VBVR family id.

    Returns:
        The four-clause prompt.

    Raises:
        KeyError: If the family has no spec.
    """
    spec = EDIT_SPECS[family]
    return (
        f"This video is {spec.scene}. <IMAGE_REF_0> is the first frame of this exact video "
        f"after it was made to look like a real photograph. Edit the whole video so every "
        f"frame has the look of <IMAGE_REF_0>: {spec.change}. Keep the motion exactly as it "
        f"is in the source video -- the same path, the same speed, the same timing, the same "
        f"start and end. {UNIVERSAL_KEEP} {spec.keep}. {spec.protect}. {ADD_NOTHING}"
    )


def banned_words_in(text: str) -> list[str]:
    """Return every banned framing or task word found in ``text``.

    Args:
        text: A prompt.

    Returns:
        The banned words present, in vocabulary order; empty when the prompt is clean.
    """
    lowered = text.lower()
    return [w for w in BANNED_FRAMING + BANNED_TASK if w in lowered]


if __name__ == "__main__":
    for fam in EDIT_SPECS:
        print(f"=== {fam} plate ===\n{plate_prompt(fam)}\n")
        print(f"=== {fam} video ===\n{video_prompt(fam)}\n")
