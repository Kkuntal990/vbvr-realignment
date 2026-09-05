#!/usr/bin/env python3
"""The edit-prompt grammar for the Google-only natural pipeline, v2 (2026-09-04).

v1 held the answer on 3 of 5 families but the clips still carried plenty of imperfection,
and its prompts were built for a generation model's habits: a wall of "keep" clauses and
no account of what *happens* in the clip.  v2 is built from three sources instead:

1. **The abstract VBVR originals, watched frame by frame** (`/tmp/abstract/<fam>/00/abstract`).
   Every motion clause below describes what the source clip actually does -- the puck's six
   rebounds ending at the top board, the yellow markers laid one by one along the maze,
   the refracted beam growing from the entry point -- and every final-state clause describes
   its last frame.  The guide already fixes the outcome; naming it lets the editor keep it.
2. **Google's own prompting guidance for these two models.**  Nano Banana Pro:
   "Using the provided image, change only the X to Y. Keep everything else ... exactly the
   same."  Omni Flash: state each input's *role* (structure reference vs appearance
   reference), address them as ``<IMAGE_REF_0>``, put motion and end state in **timed
   clauses** (``[0-3s] ...``), and -- their words -- "simple prompts work best for video
   editing; overly descriptive prompts can lead to unintended changes", always ending with
   "Keep everything else the same."  So v2 is *structured and complete*, not long: one
   sentence per clause, five clauses, done.
3. **The staging rules from the owner's "Ten families, hundred stagings" spec**: would this
   place exist anyway; the boundary must be intrinsic; no tabletop trap; the answer colour
   must not collide.  Air hockey is a named tabletop trap, so O-15 moves to the ice rink
   (boards are an intrinsic boundary).  A laser into a glass block on an optical bench IS
   the experiment the O-18 abstract depicts, so O-18 moves there.  Two chocolate wrappers
   "merging" is not a thing, so O-17 moves to two colour filters sliding together on a
   light table -- the one real-world process where an overlap region takes a new colour.
   O-17 stays the negative control regardless: its recorded mix is not a physical blend.

Two vocabularies stay banned and tested.  **Framing words** ("product shot", "depth of
field", "macro"): one of them reframed O-15 to a close-up on 2026-09-04.  **Instruction
words** ("solve", "predict", "simulate", "shortest", "refractive index"): they ask the model
to *compute* the outcome rather than *reproduce* the source's.  Describing the motion and
the final state is not banned -- it is required, and tested for.
"""

from __future__ import annotations

from dataclasses import dataclass, field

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

# Instruction vocabulary: words that ask the model to work the task out rather than to
# reproduce what the source clip already shows.
BANNED_INSTRUCTION: tuple[str, ...] = (
    "solve",
    "predict",
    "calculate",
    "simulate",
    "determine",
    "find the",
    "shortest",
    "the answer",
    "snell",
    "refractive index",
    "angle of incidence",
    "using the rule",
    "physics of",
)


@dataclass(frozen=True)
class EditSpec:
    """Everything the two prompts need to know about one family's natural staging.

    Attributes:
        family: VBVR family id.
        variant: The natural-v9 variant this spec describes.
        duration_s: Length of the guide clip, so timed clauses carry real seconds.
        scene: What is in the frame, as it already is -- accurate, so the editor edits.
        materials: The only thing the editor is asked to change: what becomes what.
        preserve: The family-specific structure that must not move, for the plate prompt.
        motion: ``(start_frac, end_frac, text)`` clauses describing what the source clip does.
        final_state: What the last frame shows.
        protect: The answer-bearing marks, named so a realistic editor keeps them.
    """

    family: str
    variant: str
    duration_s: float
    scene: str
    materials: str
    preserve: str
    motion: tuple[tuple[float, float, str], ...] = field(default_factory=tuple)
    final_state: str = ""
    protect: str = ""


EDIT_SPECS: dict[str, EditSpec] = {
    "G-12": EditSpec(
        family="G-12",
        variant="allotment_plots",
        duration_s=6.0,
        scene=(
            "a straight-down view of ten by ten square garden plots of sandy soil separated by "
            "narrow dark dividers, with a steel rail along the left and right edges; a green "
            "square pad in the upper-left area with a small white cart on it, a pink square "
            "plot near the middle, and three small white markers standing in three other plots"
        ),
        materials=(
            "the soil to real tilled garden earth with fine clods and small stones, the "
            "dividers to weathered timber board edging, the rails to scuffed galvanised steel, "
            "and the light to soft natural daylight with gentle contact shadows"
        ),
        preserve=(
            "all one hundred plots, every divider, both rails, the green pad, the white cart, "
            "the pink plot and the three white markers in their exact positions, sizes and "
            "colours"
        ),
        motion=(
            (
                0.0,
                0.85,
                (
                    "the white cart drives from the green pad along the dividers, one plot at a "
                    "time and only up, down, left or right, at a steady pace with smooth turns, "
                    "and each white marker vanishes the moment the cart reaches its plot"
                ),
            ),
            (0.85, 1.0, "the cart drives onto the pink plot and stops"),
        ),
        final_state=(
            "the white cart is at rest on the pink plot, no white markers remain, and the green "
            "pad is exactly where it was"
        ),
        protect=(
            "the green pad, the white cart, the pink plot and the three white markers keep "
            "their exact plots, sizes, shapes and colours until the moment the source shows "
            "them change"
        ),
    ),
    "O-15": EditSpec(
        family="O-15",
        variant="ice_rink",
        duration_s=5.0,
        scene=(
            "a straight-down view of a scuffed ice-rink surface with two blue lines, a red "
            "centre line and a red centre circle, enclosed by pale boards on all four sides; a "
            "green puck near the upper-left with a wooden hockey stick lying on the ice just "
            "below it, its blade touching the puck"
        ),
        materials=(
            "the ice to real rink ice with skate scratches, frost and faint reflections, the "
            "boards to real white dasher boards with a kick plate, the puck to real green "
            "vulcanised rubber with a soft highlight, the stick to real taped ash, and the "
            "light to cold even arena light with a soft contact shadow under the puck"
        ),
        preserve=(
            "the boards, both blue lines, the red centre line and circle, the puck and the "
            "stick in their exact positions, sizes and colours"
        ),
        motion=(
            (0.0, 0.05, "the stick's blade pushes the puck and the puck begins to glide"),
            (
                0.05,
                0.95,
                (
                    "the puck glides in straight lines at constant speed and rebounds cleanly off "
                    "the boards six times, leaving each board at the same angle it arrived, "
                    "tracking gradually to the right across the rink"
                ),
            ),
            (0.95, 1.0, "after the sixth rebound the puck comes to rest against the top board"),
        ),
        final_state=(
            "the green puck is at rest against the top board right of centre, exactly where "
            "the source's last frame has it, and the stick still lies where it started"
        ),
        protect=(
            "there is exactly one green puck; it never changes size, shape or colour, never "
            "leaves the ice, and stops exactly where the source stops it"
        ),
    ),
    "O-17": EditSpec(
        family="O-17",
        variant="filter_lightbox",
        duration_s=5.0,
        scene=(
            "a straight-down view of a white light table with a dark metal frame and three "
            "round dials on its left edge; two round translucent colour-filter discs rest on "
            "the glowing panel, one in the upper-right area and one in the lower-left area"
        ),
        materials=(
            "the panel to real backlit opal acrylic, the frame to real brushed steel, and the "
            "discs to real gelatin colour filters with a faint glossy surface and a thin rim"
        ),
        preserve=(
            "the light table, its frame and dials, and both discs in their exact positions, "
            "sizes and colours"
        ),
        motion=(
            (
                0.0,
                0.75,
                (
                    "the two discs slide toward each other along a straight line at the same "
                    "steady speed, and wherever they overlap the panel light passing through both "
                    "shows the overlap colour exactly as the source shows it"
                ),
            ),
            (0.75, 1.0, "they finish sliding and stop fully overlapped at the midpoint"),
        ),
        final_state=(
            "a single round disc rests at the midpoint in exactly the colour of the source's "
            "last frame, and the light table is unchanged"
        ),
        protect=(
            "the two discs keep their sizes and shapes, and every colour -- each disc's own "
            "colour and the overlap colour -- stays exactly as in the source, even where a real "
            "filter would give a different colour"
        ),
    ),
    "O-18": EditSpec(
        family="O-18",
        variant="optical_bench",
        duration_s=4.4,
        scene=(
            "a straight-down view of a dark optical bench; a rectangular glass block with four "
            "corner posts sits in the lower half, and a small laser barrel at the top sends a "
            "thin bright red beam down to the block's top edge at the centre"
        ),
        materials=(
            "the bench to real black anodised aluminium with a faint brushed grain, the block "
            "to real polished optical glass with crisp edges and faint internal reflections, "
            "and the beam to a real laser line with a soft glow and a bright core"
        ),
        preserve=(
            "the bench, the block, the laser barrel and the beam above the block in their exact "
            "positions, sizes and colours"
        ),
        motion=(
            (0.0, 0.1, "the beam reaches the block's top edge at the centre"),
            (
                0.1,
                1.0,
                (
                    "from that entry point a second segment of the same red beam extends inside "
                    "the glass in a straight line at a slightly steeper angle, growing smoothly "
                    "and steadily downward until it reaches the block's far edge"
                ),
            ),
        ),
        final_state=(
            "the full beam is visible: the incident segment above the block and the refracted "
            "segment inside it, ending at the block's far edge exactly where the source's last "
            "frame ends it"
        ),
        protect=(
            "the beam is the most important thing in the frame: its entry point, its angle "
            "above the block, its bend at the surface, its straight path inside, its length and "
            "its colour stay exactly as in the source and it is sharp and visible in every frame"
        ),
    ),
    "O-39": EditSpec(
        family="O-39",
        variant="cattle_pens",
        duration_s=6.0,
        scene=(
            "a straight-down view of a fifteen by fifteen maze of pale timber fence rails on "
            "green pasture; a small green marker stands at the left edge and a small pink "
            "circular marker at the right edge"
        ),
        materials=(
            "the fences to real weathered timber rails and posts with grain and grey patina, "
            "the ground to real trampled pasture with mud in the lanes and worn grass, and the "
            "light to soft overcast daylight with faint shadows from the rails"
        ),
        preserve=(
            "every fence rail and every gap between rails exactly where it is, and the green "
            "and pink markers in their exact positions, sizes and colours"
        ),
        motion=(
            (
                0.0,
                0.95,
                (
                    "small yellow markers appear one after another along the lanes, tracing a "
                    "single route from the green marker to the pink marker at a steady pace, and "
                    "each marker stays put once it appears"
                ),
            ),
            (0.95, 1.0, "the last marker appears beside the pink marker"),
        ),
        final_state=(
            "an unbroken line of yellow markers runs from the green marker to the pink marker "
            "along exactly the lanes the source's last frame shows, and no fence has moved"
        ),
        protect=(
            "the fences, the green marker, the pink marker and every yellow marker keep their "
            "exact positions, sizes and colours; markers appear only where and when the source "
            "shows them"
        ),
    ),
}

CAMERA_KEEP = (
    "The camera stays fixed straight down with the same framing and crop; nothing is "
    "added, and nothing that is not in the source appears."
)


def _timed(spec: EditSpec) -> str:
    """Render the motion clauses with real seconds, in Omni's ``[a-bs]`` syntax.

    Args:
        spec: The family spec.

    Returns:
        One string of timed clauses.
    """
    parts = []
    for start, end, text in spec.motion:
        a, b = start * spec.duration_s, end * spec.duration_s
        parts.append(f"[{a:.1f}-{b:.1f}s] {text}.")
    return " ".join(parts)


def plate_prompt(family: str) -> str:
    """Build the stage-1 (Nano Banana Pro) prompt, on Google's own edit template.

    Args:
        family: VBVR family id.

    Returns:
        The prompt.

    Raises:
        KeyError: If the family has no spec.
    """
    s = EDIT_SPECS[family]
    return (
        f"Using the provided image of {s.scene}, change only the materials and light so the "
        f"same scene looks genuinely photographed: change {s.materials}. "
        f"Keep everything else exactly the same: {s.preserve}. "
        f"Keep the same viewpoint, framing, composition and lighting direction, and add nothing."
    )


def video_prompt(family: str) -> str:
    """Build the stage-2 (Omni Flash) prompt: goal, input roles, scene, timed motion, end.

    Args:
        family: VBVR family id.

    Returns:
        The prompt.

    Raises:
        KeyError: If the family has no spec.
    """
    s = EDIT_SPECS[family]
    return (
        f"Edit this video so it looks like real footage of the same scene. "
        f"The uploaded video is the structure and motion reference: every object stays exactly "
        f"where it is and moves exactly as it does there. <IMAGE_REF_0> is the first frame of "
        f"this video after the edit: match its materials, colours and lighting in every frame. "
        f"The scene is {s.scene}. "
        f"{_timed(s)} "
        f"The motion is smooth and continuous with no jumps, no flicker and no change of speed "
        f"the source does not have. "
        f"In the final frame, {s.final_state}. "
        f"{s.protect[0].upper()}{s.protect[1:]}. {CAMERA_KEEP} Keep everything else the same."
    )


def banned_words_in(text: str) -> list[str]:
    """Return every banned framing or instruction word found in ``text``.

    Args:
        text: A prompt.

    Returns:
        The banned words present, in vocabulary order; empty when the prompt is clean.
    """
    lowered = text.lower()
    return [w for w in BANNED_FRAMING + BANNED_INSTRUCTION if w in lowered]


if __name__ == "__main__":
    for fam in EDIT_SPECS:
        print(f"=== {fam} plate ({len(plate_prompt(fam))} chars) ===\n{plate_prompt(fam)}\n")
        print(f"=== {fam} video ({len(video_prompt(fam))} chars) ===\n{video_prompt(fam)}\n")
