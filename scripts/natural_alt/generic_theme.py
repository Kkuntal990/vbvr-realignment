#!/usr/bin/env python3
"""One natural staging per family on the validated Omni recipe, driven by a spec, not code.

The O-15 and O-17 runners were written by hand for one family each.  This runner takes a
:class:`Staging` (scene, ground, one substitution per abstract element, the motion in one
sentence) and does the same four steps for any family whose objects are colour-trackable:

1. **First plate** -- Nano Banana Pro, VIPE-style element-wise substitution of the abstract
   first frame, ``m`` candidates.  Hard gate: every tracked abstract object must have a blob
   of *its own hue* within tolerance of its abstract centroid (the staging keeps each
   object's hue on purpose -- the gates track by colour), and no disc-sized extra blob.
   Listwise VIPE filter (``judge.pick_plate``) among the passers.
2. **Ground plate** -- Nano Banana removal of the movers, validated (no mover-hue blob left
   near its position); OpenCV inpaint as the fallback.
3. **Final plate** -- built deterministically: each mover's sprite is cut from the first
   plate and pasted on the ground plate displaced by exactly the abstract displacement.
4. **Omni** -- arm C: minimal prompt, ``<FIRST_FRAME>``/``<LAST_FRAME>`` roles, ``task=edit``,
   ``n`` draws, each scored by ``score_clip``; passers ranked for realism.

Five stagings ship with the module (2026-09-09): G-8, G-5, O-27, G-24, O-62.

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/generic_theme.py \\
        --families G-8 O-27 --draws 4 --candidates 5 --out /tmp/omni_gen
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402
import gate_track  # noqa: E402
import google_client as G  # noqa: E402
import judge  # noqa: E402
import score_clip  # noqa: E402

logger = logging.getLogger(__name__)

HOLD_S = 1.0
POSITION_TOL_PX = 60  # at 1024 side
HUE_TOL = 24  # OpenCV hue units (0-180) of half-width 12: a pastel gift box and a purple-ish
# magenta block both missed at 7 on 2026-09-09 while being exactly the right objects
SAT_MIN = 35  # a pastel real object is far less saturated than its abstract disc
MAX_AREA_FACTOR = 6.0  # a blob larger than this x the abstract object is the ground, not the object
MIN_TRACK_AREA = 60
ATTEMPTS = 4
LAYOUT_IOU_MIN = 0.90  # wall mask of a rebuilt/polished plate vs the abstract
BEAM_ANGLE_TOL = 2.0  # degrees; O-18 bends a 6.9 deg beam to 3.8 deg -- 4 deg would pass an
# unbent beam
BEAM_END_TOL_PX = 80  # at 1024
MARK_COVER_MIN = 0.5  # fraction of the abstract mark's pixels under the natural stroke
MARK_SPILL_MAX = 3.0  # natural stroke area outside the (dilated) abstract mark, x its area
MARK_STROKE_PX = 14  # at 1024: drawn stroke width (a 6 px ring is severed by h264 chroma)
RETRY_SLEEP_S = 90


@dataclass
class Element:
    """One abstract element and what it becomes."""

    abstract: str  # how the diagram shows it (exact: shape, colour, place)
    real: str  # what it becomes; keeps the hue
    track: int | None = None  # abstract track id (None for annotations / untracked statics)
    kind: str = "static"  # mover | static | annotation | exiter | vanisher | trail | beam
    # exiter: an untracked mover that leaves the frame (G-21's grey panel) -- removed in the
    # ground plate, absent from the final plate.  vanisher: a tracked object that disappears
    # (O-43's odd one out) -- removed in the ground plate, absent from the final plate.
    # trail: markers of one hue that appear one by one (O-39's path dots); ``track`` names one
    # of them and every late-born track of that hue is a marker.  Absent from the first plate;
    # stamped on the final plate with a Nano Banana sprite of ``real`` (``sprite`` prompt).
    # beam: a thin ray of one hue (O-18) -- never asked of Nano Banana (which cannot place a
    # line to the pixel): removed from the first plate and DRAWN as a glow along the abstract
    # mask on both plates; ``track`` names one track of that hue.
    sprite: str | None = None  # trail only: what to photograph alone on white for the stamp
    hue: int | None = None  # mark only: OpenCV hue (0-179) of the natural stroke
    detail: str | None = None  # VIPE detail: construction features, material response, use marks.
    # ``real`` stays a short identity phrase (it is also the noun the ground-removal prompt uses);
    # ``detail`` carries everything that gives the object character and is appended to the
    # replacement clause only when the prompt is built at detail level "rich".


@dataclass
class Staging:
    """One natural staging of one family."""

    family: str
    key: str
    scene: str
    camera: str  # "from directly above" | "from the side at eye level"
    ground_abstract: str
    ground: str
    elements: list[Element]
    motion: str  # one sentence, positive, what moves and where it ends
    bans: str = "hands, people, labels or text"
    setting: str = ""  # VIPE: the room or outdoor surround beyond the working surface
    lighting: str = ""  # VIPE: named source, direction, quality, what it reveals
    props: tuple[str, ...] = ()  # VIPE: 3-6 context objects, each with where it sits.  Static
    # scenery is free at the gates -- ``gate_objects`` counts an extra only where the clip
    # CHANGES against its own frame 0 outside the motion tube -- but a prop must never share a
    # tracked object's hue (``score_clip`` counts objects of a tracked colour at the end) and
    # must sit outside the task envelope.
    style: str = ""  # VIPE: one clause on the photographic character of the image
    motion_detail: str = ""  # optional second sentence for the video prompt (how it moves)
    variant: str = ""  # "A" | "B" | "C": which of the family's three stagings this is
    aspect_image: str = "1:1"  # Nano Banana aspect for the plate
    aspect_video: str = "16:9"  # Omni output aspect (the guide is padded to it)
    ignore_tracks: tuple[
        int, ...
    ] = ()  # abstract tracks the gates must not judge (outline fragments, answer marks)
    layout: str | None = None  # "dark_walls": the static structure is the abstract's dark mask
    # and Nano Banana cannot reproduce it (it simplified O-39's 15x15 maze): the first plate is
    # REBUILT on the abstract mask from the chosen plate's own textures, polished once, and
    # gated by wall-mask IoU against the abstract.


STAGINGS: dict[str, Staging] = {
    "G-8": Staging(
        family="G-8",
        key="parcel_counter",
        scene="a wooden parcel-sorting counter seen from directly above",
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a light oak wooden counter top, filling the whole frame",
        elements=[
            Element(
                "the pink square near the top left",
                "a small pink cardboard gift box, the same pink",
                3,
                "static",
            ),
            Element(
                "the light green rectangle with a red star at the top centre",
                "a light green rubber mat of the same green with a red star sticker printed at "
                "its centre",
                0,
                "static",
            ),
            Element(
                "the purple square with a thin green border below it",
                "a purple cardboard parcel of the same purple, its edges sealed with thin green "
                "tape",
                2,
                "mover",
            ),
            Element(
                "the red circle near the bottom",
                "a round red biscuit tin lid, the same red",
                1,
                "static",
            ),
        ],
        motion=(
            "The purple parcel slides straight to the right and stops directly below the green "
            "mat, "
            "exactly where <LAST_FRAME> shows it; everything else stays where it is."
        ),
    ),
    "G-5": Staging(
        family="G-5",
        key="playroom_floor",
        scene="a pale grey linoleum playroom floor seen from directly above",
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a pale grey linoleum floor, filling the whole frame",
        elements=[
            Element(
                "the red circle on the left", "a round red plastic plate, the same red", 1, "mover"
            ),
            Element(
                "the magenta rectangle lower left of centre",
                "a magenta rectangular foam block, the same magenta",
                0,
                "mover",
            ),
            Element(
                "the yellow triangle on the right",
                "a yellow triangular foam block, the same yellow",
                2,
                "mover",
            ),
            Element(
                "the small red four-pointed star",
                "a small red star sticker on the floor, the same red",
                5,
                "static",
            ),
            Element(
                "the small magenta four-pointed star",
                "a small magenta star sticker on the floor, the same magenta",
                4,
                "static",
            ),
            Element(
                "the small yellow four-pointed star",
                "a small yellow star sticker on the floor, the same yellow",
                3,
                "static",
            ),
        ],
        motion=(
            "The red plate, the magenta block and the yellow block each slide in a straight line "
            "onto "
            "the star sticker of their own colour and stop centred on it, as <LAST_FRAME> shows; "
            "the "
            "stickers never move."
        ),
    ),
    "O-27": Staging(
        family="O-27",
        key="marbles_chalk",
        scene=(
            "two glass marbles on a smooth grey concrete floor with two chalk circles, seen "
            "from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain light grey background",
        ground="smooth grey concrete floor, filling the whole frame",
        elements=[
            Element(
                "the blue ball near the bottom", "a blue glass marble of the same blue", 0, "mover"
            ),
            Element("the pink ball above it", "a pink glass marble of the same pink", 1, "mover"),
            Element(
                "the blue dashed circle on the left",
                "a circle drawn on the floor in blue chalk, the same size",
                None,
                "static",
            ),
            Element(
                "the red dashed circle at the top",
                "a circle drawn on the floor in red chalk, the same size",
                None,
                "static",
            ),
        ],
        motion=(
            "The blue marble rolls in a straight line into the blue chalk circle and the pink "
            "marble "
            "rolls in a straight line into the red chalk circle, both stopping inside their "
            "circles "
            "as <LAST_FRAME> shows; the chalk circles never move."
        ),
    ),
    "G-24": Staging(
        family="G-24",
        key="puzzle_board",
        scene=(
            "a pale wooden puzzle board with two loose tiles and two pencil outlines, seen "
            "from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a pale birch plywood board, filling the whole frame",
        elements=[
            Element(
                "the red hexagon on the left",
                "a flat red wooden hexagon tile, the same red",
                0,
                "mover",
            ),
            Element(
                "the salmon-pink triangle below it",
                "a flat salmon-pink wooden triangle tile, the same colour",
                1,
                "mover",
            ),
            Element(
                "the dashed hexagon outline on the right",
                "a hexagon outline drawn on the board in pencil, the same size",
                None,
                "static",
            ),
            Element(
                "the dashed triangle outline below it",
                "a triangle outline drawn on the board in pencil, the same size",
                None,
                "static",
            ),
        ],
        motion=(
            "The red hexagon tile and the salmon triangle tile each slide straight to the right "
            "and stop "
            "exactly inside their pencil outlines, as <LAST_FRAME> shows; the outlines never move."
        ),
    ),
    "O-62": Staging(
        family="O-62",
        key="ball_toss_wall",
        scene=(
            "a red rubber ball in front of a plain white wall with a tape measure fixed "
            "vertically to it, seen from the side at eye level"
        ),
        camera="from the side at eye level",
        ground_abstract="the plain white background",
        ground=(
            "a plain white painted wall above a dark grey floor, the floor along the bottom edge"
        ),
        elements=[
            Element("the red ball", "a red rubber ball of the same red and size", 0, "mover"),
            Element(
                "the dark grey strip along the bottom edge",
                "a dark grey floor strip along the bottom edge",
                None,
                "static",
            ),
            Element(
                "the three short tick marks with '5m', '10m', '15m' labels on the left",
                "a yellow tape measure fixed vertically to the wall at the left edge with "
                "printed marks",
                None,
                "static",
            ),
            Element(
                "the blue arrow and 'g=8.3' label at the top",
                "nothing: remove it entirely, leaving the wall plain",
                1,
                "annotation",
            ),
        ],
        motion=(
            "The red ball rises straight up, slows, then falls straight down and comes to rest "
            "on the "
            "floor exactly where <LAST_FRAME> shows it; the wall, the tape measure and the floor "
            "never move."
        ),
        aspect_image="3:4",
        aspect_video="9:16",
    ),
    "G-21": Staging(
        family="G-21",
        key="tray_over_table",
        scene=(
            "three small objects on a light wooden table with a grey plastic tray sliding over "
            "them, seen from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a light birch wooden table top, filling the whole frame",
        elements=[
            Element(
                "the yellow circle on the left",
                "a round yellow cork coaster, the same yellow",
                1,
                "static",
            ),
            Element(
                "the teal triangle in the middle",
                "a teal felt triangle, the same teal",
                2,
                "static",
            ),
            Element(
                "the yellow square on the right",
                "a square yellow cork coaster, the same yellow",
                0,
                "static",
            ),
            Element(
                "the wide light grey rectangle above them",
                "a wide flat light grey plastic tray, the same size and place, lying on the table",
                None,
                "exiter",
            ),
        ],
        motion=(
            "The grey tray slides straight down the table, passing over the three objects and "
            "hiding "
            "them as it passes, and leaves the frame at the bottom, so at the end only the three "
            "objects remain on the table exactly as <LAST_FRAME> shows; the objects never move."
        ),
    ),
    "G-273": Staging(
        family="G-273",
        key="two_jars",
        scene=(
            "two tall glass jars of tinted water on a table, one blue and one teal, with two small "
            "yellow wooden cubes dropping in, seen from the side"
        ),
        camera="from the side at eye level",
        ground_abstract="the plain white background",
        ground="a plain pale wall behind a table edge along the bottom",
        elements=[
            Element(
                "the left tall grey-outlined container",
                "a tall clear glass jar of the same size and place",
                None,
                "static",
            ),
            Element(
                "the right tall grey-outlined container",
                "a tall clear glass jar of the same size and place",
                None,
                "static",
            ),
            Element(
                "the blue liquid filling the lower part of the left container",
                "blue-tinted water filling the left jar to the same level, the same blue",
                0,
                "static",
            ),
            Element(
                "the teal liquid filling the lower part of the right container",
                "teal-tinted salty water filling the right jar to the same level, the same teal",
                1,
                "static",
            ),
            Element(
                "the small yellow square above the left container",
                "a small yellow wooden cube, the same yellow, held just above the left jar",
                3,
                "mover",
            ),
            Element(
                "the small yellow square above the right container",
                "a small yellow wooden cube, the same yellow, held just above the right jar",
                2,
                "mover",
            ),
        ],
        motion=(
            "Both yellow cubes drop straight down into their jars, sink into the water, then "
            "rise and "
            "settle floating: the left cube deeper in the blue water, the right cube higher in "
            "the teal "
            "water, exactly as <LAST_FRAME> shows; the jars and water levels never move."
        ),
        ignore_tracks=(4, 5),
    ),
    "O-43": Staging(
        family="O-43",
        key="floating_shapes",
        scene=(
            "nine flat foam shapes floating on still water in a white shallow tray, seen from "
            "directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="the surface of clear still water in a white shallow tray, filling the whole frame",
        elements=[
            Element(
                "the large yellow square upper right",
                "a large yellow foam square, the same yellow",
                0,
                "static",
            ),
            Element(
                "the yellow square lower right",
                "a yellow foam square, the same yellow",
                1,
                "static",
            ),
            Element("the red square on the left", "a red foam square, the same red", 2, "static"),
            Element("the blue square lower left", "a blue foam square, the same blue", 3, "static"),
            Element(
                "the orange triangle right of centre",
                "an orange foam triangle, the same orange",
                5,
                "static",
            ),
            Element(
                "the red inverted triangle at the top",
                "a red foam triangle pointing down, the same red",
                6,
                "static",
            ),
            Element(
                "the green triangle upper left",
                "a green foam triangle, the same green",
                7,
                "static",
            ),
            Element(
                "the green circle at the bottom",
                "a green rubber disc, the same green, floating low in the water",
                4,
                "vanisher",
            ),
        ],
        motion=(
            "The green disc slowly sinks below the surface and disappears from view while every "
            "other "
            "shape stays exactly where it is, as <LAST_FRAME> shows."
        ),
    ),
    "O-46": Staging(
        family="O-46",
        key="shape_sorter",
        scene=(
            "a wooden shape-sorter board with three painted wooden pieces on the left and three "
            "matching cut-out slots on the right, seen from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain pale background and the two thin grey vertical divider lines",
        ground=(
            "a pale maple wooden board with two thin grooves where the divider lines are, filling "
            "the whole frame"
        ),
        elements=[
            Element(
                "the yellow triangle on the left",
                "a yellow painted wooden triangle piece, the same yellow",
                0,
                "mover",
            ),
            Element(
                "the blue star on the left",
                "a blue painted wooden star piece, the same blue",
                1,
                "mover",
            ),
            Element(
                "the red diamond on the left",
                "a red painted wooden diamond piece, the same red",
                2,
                "mover",
            ),
            Element(
                "the three thin grey shape outlines on the right (triangle, star, diamond)",
                "three shallow cut-out slots in the board of exactly those shapes, sizes and "
                "places",
                None,
                "static",
            ),
        ],
        motion=(
            "The yellow triangle, the blue star and the red diamond each slide straight to the "
            "right and "
            "settle into the slot of their own shape, as <LAST_FRAME> shows; the board never moves."
        ),
        aspect_image="3:2",
        ignore_tracks=(3, 4, 5, 6, 7, 8, 12, 14, 17, 25, 29, 30, 31, 32),
    ),
    "O-32": Staging(
        family="O-32",
        key="marble_rail",
        scene=(
            "a small red steel ball on a curved blue metal marble-run rail lying on a white table, "
            "seen from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain white background",
        ground="a plain white laminate table top, filling the whole frame",
        elements=[
            Element(
                "the red ball at the lower left end of the path",
                "a small red steel ball, the same red and size",
                0,
                "mover",
            ),
            Element(
                "the curved dashed blue path",
                "a continuous curved blue metal rail of exactly the same curve and place, on "
                "which the ball rolls",
                None,
                "static",
            ),
        ],
        motion=(
            "The red ball rolls along the blue rail from its lower-left end around the curve to "
            "the "
            "upper-right end and comes to rest there, exactly where <LAST_FRAME> shows it; the "
            "rail never moves."
        ),
        ignore_tracks=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 16, 17, 18),
    ),
    "O-15": Staging(
        family="O-15",
        key="dek_rink",
        scene=(
            "a green street-hockey ball on the white floor of a dek-hockey rink enclosed by "
            "grey boards, seen from directly above"
        ),
        camera="from directly above",
        ground_abstract="the plain white background inside the grey frame",
        ground="a plain white rink floor",
        elements=[
            Element(
                "the green disc", "a green street-hockey ball, the same green and size", 0, "mover"
            ),
            Element(
                "the grey square frame around the edge",
                "low grey rink boards of exactly the same thickness and place",
                None,
                "static",
            ),
            Element(
                "the orange arrow above the disc", "nothing: remove it entirely", 1, "annotation"
            ),
        ],
        motion=(
            "The green ball travels in straight lines and rebounds off the grey boards six "
            "times, at exactly the places and moments the video shows, and comes to rest "
            "against the top board exactly where <LAST_FRAME> shows it; the boards never move."
        ),
        ignore_tracks=(2,),
    ),
    "O-39": Staging(
        family="O-39",
        key="light_maze",
        scene=(
            "a tabletop maze of dark charcoal walls on a white floor, with round yellow floor "
            "lights set flush into the corridors that are invisible until lit, seen from "
            "directly above"
        ),
        camera="from directly above",
        ground_abstract="the white corridors",
        ground="a matte white floor",
        elements=[
            Element(
                "the dark walls",
                "dark charcoal painted wooden walls of exactly the same layout and thickness",
                None,
                "static",
            ),
            Element(
                "the green disc",
                "a round green plastic token, the same green and size",
                1,
                "static",
            ),
            Element(
                "the red flag", "a small red flag on a pin, the same red and size", 0, "static"
            ),
            Element(
                "the yellow dots",
                "round yellow floor lights",
                3,
                "trail",
                sprite=(
                    "one round yellow floor light, lit and glowing warm yellow, seen from "
                    "directly above, centred, filling a third of the frame"
                ),
            ),
        ],
        motion=(
            "Round yellow floor lights light up one after another along the white corridors, "
            "from the green token to the red flag, exactly where and when the video shows a "
            "yellow dot appearing, until the whole route is lit as <LAST_FRAME> shows; the "
            "walls, the token and the flag never move."
        ),
        layout="dark_walls",
    ),
    "O-18": Staging(
        family="O-18",
        key="laser_block",
        scene=(
            "a thin blue laser beam in a dim room coming down through faint haze onto the flat "
            "top surface of a block of red-fluorescent acrylic that fills the lower part of the "
            "frame, seen from the side at eye level"
        ),
        camera="from the side at eye level",
        ground_abstract="the plain white background",
        ground="a plain dark grey wall in a dim room",
        elements=[
            Element(
                "the horizontal black line with hatching below it",
                "the flat top surface of a block of clear red-fluorescent acrylic that fills "
                "the whole frame below that line, seen edge-on",
                None,
                "static",
            ),
            Element("the blue arrow coming down from the top", "a thin blue laser beam", 0, "beam"),
            Element(
                "the red arrow below the surface",
                "the beam continuing inside the block as a glowing red line",
                4,
                "beam",
            ),
            Element("the small text label near the line", "nothing: remove it", None, "annotation"),
        ],
        motion=(
            "The blue beam stays fixed. From the point where it meets the surface, a glowing "
            "red beam grows steadily downward inside the block along exactly the line the "
            "video shows, until it reaches the bottom edge as <LAST_FRAME> shows; nothing "
            "else moves."
        ),
        ignore_tracks=(0, 2, 3, 4),
    ),
}

ABSTRACT_ROOT = Path("/tmp/abstract")


# ---------------------------------------------------------------- abstract state


MIN_SIDE = 1024


def upscaled_abstract(abstract_dir: Path, cache_dir: Path | None = None) -> Path:
    """A copy of the abstract item with its short side at least :data:`MIN_SIDE` px.

    Omni pads the guide to 16:9 and returns 720p; a 256-px diagram (O-43) would be shown to
    it as a thumbnail.  The upscale is an integer factor, cubic, applied once and cached as
    ``<item>_up`` beside the item (or under ``cache_dir`` when the bench is read-only);
    track ids are read from the upscaled clip, so specs quote those.
    """
    f0 = cv2.imread(str(abstract_dir / "first_frame.png"))
    h, w = f0.shape[:2]
    if min(h, w) >= MIN_SIDE:
        return abstract_dir
    k = int(np.ceil(MIN_SIDE / min(h, w)))
    dest = (cache_dir or abstract_dir.parent) / f"{abstract_dir.name}_up"
    if (dest / "ground_truth.mp4").exists():
        return dest
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("first_frame.png", "final_frame.png"):
        im = cv2.imread(str(abstract_dir / name))
        cv2.imwrite(str(dest / name), cv2.resize(im, (w * k, h * k), interpolation=cv2.INTER_CUBIC))
    frames, fps = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w * k}x{h * k}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12", str(dest / "ground_truth.mp4"),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in frames:
        proc.stdin.write(cv2.resize(f, (w * k, h * k), interpolation=cv2.INTER_CUBIC).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the upscaled abstract")
    if (abstract_dir / "prompt.txt").exists():
        shutil.copyfile(abstract_dir / "prompt.txt", dest / "prompt.txt")
    return dest


def tracks_for(abstract_dir: Path) -> tuple[list[Any], list[np.ndarray], float]:
    """Abstract tracks (objects, not slivers) plus the frames and fps."""
    frames, fps = abstract_state.read_frames(abstract_dir / "ground_truth.mp4")
    tracks = [t for t in abstract_state.track_objects(frames) if max(t.areas) >= MIN_TRACK_AREA]
    return tracks, frames, fps


def hue_of(bgr: tuple[float, float, float]) -> int:
    """OpenCV hue (0-180) of a BGR colour."""
    px = np.array([[list(bgr)]], dtype=np.uint8)
    return int(cv2.cvtColor(px, cv2.COLOR_BGR2HSV)[0, 0, 0])


def hue_blobs(
    img: np.ndarray, hue: int, min_area: int, sat_min: int = SAT_MIN
) -> list[tuple[tuple[float, float], int, np.ndarray]]:
    """Saturated blobs within HUE_TOL of ``hue``: (centre, area, mask)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    dh = np.abs(hsv[..., 0].astype(int) - hue)
    dh = np.minimum(dh, 180 - dh)
    m = ((dh <= HUE_TOL // 2) & (hsv[..., 1] > sat_min) & (hsv[..., 2] > 50)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, labels, st, cen = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for i in range(1, n):
        if st[i, 4] >= min_area:
            out.append(((float(cen[i][0]), float(cen[i][1])), int(st[i, 4]), labels == i))
    return sorted(out, key=lambda b: -b[1])


SAT_LADDER: tuple[int, ...] = (SAT_MIN, 70, 110)


def object_blobs(
    img: np.ndarray, hue: int, min_area: int, max_area: int
) -> list[tuple[tuple[float, float], int, np.ndarray]]:
    """Blobs of the object's hue between ``min_area`` and ``max_area``.

    Tried at rising saturation floors: a pastel object separates from a white ground at
    S > 35, but a yellow cork coaster on a yellowish birch table is one connected region
    there (2026-09-09), and only comes apart from the table at S > 70.
    """
    for sat in SAT_LADDER:
        bl = [b for b in hue_blobs(img, hue, min_area, sat_min=sat) if b[1] <= max_area]
        if bl:
            return bl
    return []


def hue_family(tracks: list[Any], rep: int, late_only: bool) -> list[Any]:
    """Every track of the same hue as track ``rep`` (optionally only those born after frame 0)."""
    by_id = {t.track_id: t for t in tracks}
    if rep not in by_id:
        return []
    h0 = hue_of(by_id[rep].bgr)
    out = []
    for t in tracks:
        dh = abs(hue_of(t.bgr) - h0)
        if min(dh, 180 - dh) <= HUE_TOL // 2 and (not late_only or t.first_frame > 0):
            out.append(t)
    return out


def abstract_hue_mask(
    frame: np.ndarray, bgr: tuple[float, float, float], v_min: int = 100, s_min: int = 100
) -> np.ndarray:
    """Pixels of the given hue above ``s_min`` saturation and ``v_min`` brightness."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h0 = hue_of(bgr)
    dh = np.abs(hsv[..., 0].astype(int) - h0)
    dh = np.minimum(dh, 180 - dh)
    return (dh <= HUE_TOL // 2) & (hsv[..., 1] > s_min) & (hsv[..., 2] > v_min)


BEAM_VIDEO_V_MIN = 220  # a laser core is near-white; the fluorescent block around it is not


def draw_beam(img: np.ndarray, frame: np.ndarray, bgr: tuple[float, float, float]) -> np.ndarray:
    """Paint a laser-like glow along the abstract mask of ``bgr``'s hue onto ``img``."""
    m = abstract_hue_mask(frame, bgr).astype(np.float32)
    if not m.any():
        return img
    core = cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (7, 7), 0)
    halo = cv2.GaussianBlur(cv2.dilate(m, np.ones((9, 9), np.uint8)), (41, 41), 0) * 0.7
    colour = np.array(bgr, np.float32)
    bright = 0.45 * colour + 0.55 * 255.0
    out = img.astype(np.float32)
    out = out * (1 - halo[..., None]) + colour * halo[..., None]
    out = out * (1 - core[..., None]) + bright * core[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def hue_to_bgr(hue: int) -> tuple[float, float, float]:
    """A saturated, bright BGR colour of the given OpenCV hue."""
    px = np.array([[[hue % 180, 230, 235]]], np.uint8)
    b, g, r = cv2.cvtColor(px, cv2.COLOR_HSV2BGR)[0, 0]
    return float(b), float(g), float(r)


def mark_mask(first: np.ndarray, final: np.ndarray, tracks: list[Any]) -> np.ndarray:
    """The abstract's own answer mark: pixels that changed between its first and final frame,
    outside every tracked object's start and end footprint, thinned to a stroke skeleton and
    re-dilated to MARK_STROKE_PX (at 1024)."""
    h, w = first.shape[:2]
    scale = min(h, w) / 1024
    d = np.abs(final.astype(np.int16) - first.astype(np.int16)).sum(axis=2)
    m = (d > 45).astype(np.uint8)
    # only objects that MOVED changed the frame for a reason other than the mark: blank their
    # start and end footprints.  Still objects are left alone (an outline hugging a still
    # shape IS the mark, G-140), and late-born coloured pieces are the mark itself.
    for t in tracks:
        if t.first_frame != 0:
            continue
        c0, c1 = t.centroids[t.first_frame], t.centroids[t.last_frame]
        if c0 is None or c1 is None or np.hypot(c1[0] - c0[0], c1[1] - c0[1]) < 20 * scale:
            continue
        r = int(np.sqrt(max(t.areas) / np.pi) * 1.3) + 6
        for c in (c0, c1):
            cv2.circle(m, (int(c[0]), int(c[1])), r, 0, -1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    k = max(3, int(round(MARK_STROKE_PX * scale)))
    return cv2.dilate(m, np.ones((k, k), np.uint8)).astype(bool)


def draw_mark(img: np.ndarray, mask: np.ndarray, hue: int) -> np.ndarray:
    """Paint a solid stroke of ``hue`` with a soft edge along ``mask`` onto ``img``."""
    if not mask.any():
        return img
    colour = np.array(hue_to_bgr(hue), np.float32)
    core = cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 0)[..., None]
    out = img.astype(np.float32) * (1 - core) + colour * core
    return np.clip(out, 0, 255).astype(np.uint8)


def mark_check(
    video: Path, abstract_dir: Path, tracks: list[Any], elements: list[Element]
) -> dict[str, Any]:
    """End-state check for mark families: the last natural frame must carry a stroke of each
    mark's hue covering the abstract mark (MARK_COVER_MIN) without spilling (MARK_SPILL_MAX)."""
    cap = cv2.VideoCapture(str(video))
    last = None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        last = f
    first = cv2.imread(str(abstract_dir / "first_frame.png"))
    final = cv2.imread(str(abstract_dir / "final_frame.png"))
    if last is None or first is None or final is None:
        return {"ok": False, "reasons": ["no frame"], "marks": []}
    if last.shape[:2] != final.shape[:2]:
        last = cv2.resize(last, (final.shape[1], final.shape[0]), interpolation=cv2.INTER_AREA)
    ref = mark_mask(first, final, tracks)
    rep: dict[str, Any] = {
        "ok": True,
        "reasons": [],
        "marks": [],
        "abstract_mark_px": int(ref.sum()),
    }
    if not ref.any():
        rep["reasons"].append("the abstract has no mark to compare against")
        rep["ok"] = False
        return rep
    hsv = cv2.cvtColor(last, cv2.COLOR_BGR2HSV)
    dil = cv2.dilate(ref.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool)
    for e in elements:
        if e.kind != "mark" or e.hue is None:
            continue
        dh = np.abs(hsv[..., 0].astype(int) - e.hue)
        dh = np.minimum(dh, 180 - dh)
        nat = (dh <= HUE_TOL // 2) & (hsv[..., 1] > 60) & (hsv[..., 2] > 60)
        nat_d = cv2.dilate(nat.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        cover = float((nat_d & ref).sum() / ref.sum())
        spill = float((nat & ~dil).sum() / max(1, ref.sum()))
        row = {
            "hue": e.hue,
            "cover": round(cover, 3),
            "spill": round(spill, 2),
            "natural_px": int(nat.sum()),
        }
        if cover < MARK_COVER_MIN:
            rep["reasons"].append(
                f"mark (hue {e.hue}) covers only {cover:.0%} of the abstract mark"
            )
            rep["ok"] = False
        if spill > MARK_SPILL_MAX:
            rep["reasons"].append(
                f"mark (hue {e.hue}) spills {spill:.1f}x its area beyond the abstract mark"
            )
            rep["ok"] = False
        rep["marks"].append(row)
    return rep


def beam_measure(
    frame: np.ndarray, bgr: tuple[float, float, float], v_min: int = 100, s_min: int = 100
) -> dict[str, Any] | None:
    """Angle (degrees from vertical) and far end of the largest blob of ``bgr``'s hue.

    In a natural frame the beam is measured at ``BEAM_VIDEO_V_MIN`` brightness with no
    saturation floor: the whole red-fluorescent block is red at S > 100 (the first pass
    measured the block, 66 deg off), only the beam core is bright.
    """
    m = abstract_hue_mask(frame, bgr, v_min, s_min).astype(np.uint8)
    n, labels, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(st[1:, 4]))
    ys, xs = np.nonzero(labels == i)
    pts = np.stack([xs, ys], axis=1).astype(np.float32)
    mean = pts.mean(axis=0)
    _, _, vt = np.linalg.svd(pts - mean, full_matrices=False)
    d = vt[0]
    if d[1] < 0:
        d = -d
    proj = (pts - mean) @ d
    far = mean + d * proj.max()
    return {
        "angle_deg": round(float(np.degrees(np.arctan2(d[0], d[1]))), 2),
        "far_end": [round(float(far[0]), 1), round(float(far[1]), 1)],
        "pixels": int(st[i, 4]),
    }


def beam_check(
    video: Path, abstract_dir: Path, tracks: list[Any], elements: list[Element]
) -> dict[str, Any]:
    """End-state check for beam families: each beam's angle and far end in the clip's last
    frame against the abstract's last frame.  ANGLE_TOL degrees, END_TOL px at 1024."""
    cap = cv2.VideoCapture(str(video))
    last = None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        last = f
    ref = cv2.imread(str(abstract_dir / "final_frame.png"))
    if last is None or ref is None:
        return {"ok": False, "reasons": ["no frame"]}
    if last.shape[:2] != ref.shape[:2]:
        last = cv2.resize(last, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_AREA)
    scale = min(ref.shape[:2]) / 1024
    by_id = {t.track_id: t for t in tracks}
    rep: dict[str, Any] = {"ok": True, "reasons": [], "beams": []}
    for e in elements:
        if e.kind != "beam" or e.track not in by_id:
            continue
        a = beam_measure(ref, by_id[e.track].bgr)
        v = beam_measure(last, by_id[e.track].bgr, v_min=BEAM_VIDEO_V_MIN, s_min=0)
        row = {"track": e.track, "abstract": a, "video": v}
        if a is None:
            continue
        if v is None:
            rep["reasons"].append(f"beam {e.track} absent at the end")
            rep["ok"] = False
        else:
            dang = abs(a["angle_deg"] - v["angle_deg"])
            dend = float(np.hypot(*(np.array(a["far_end"]) - np.array(v["far_end"])))) / scale
            row.update(angle_error_deg=round(dang, 2), end_error_px=round(dend, 1))
            if dang > BEAM_ANGLE_TOL:
                rep["reasons"].append(f"beam {e.track} is {dang:.1f} deg off")
                rep["ok"] = False
            if dend > BEAM_END_TOL_PX:
                rep["reasons"].append(f"beam {e.track} ends {dend:.0f} px from the abstract end")
                rep["ok"] = False
        rep["beams"].append(row)
    return rep


def dark_mask(img: np.ndarray, v_max: int = 80) -> np.ndarray:
    """Dark pixels (walls) -- V below ``v_max``, opened."""
    v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2]
    m = (v < v_max).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)


def layout_iou(plate: np.ndarray, abstract: np.ndarray) -> float:
    """IoU of the plate's dark mask with the abstract's."""
    a = dark_mask(abstract)
    b = dark_mask(plate)
    inter = float((a & b).sum())
    union = float((a | b).sum())
    return inter / union if union else 0.0


def rebuild_dark_layout(
    plate: np.ndarray, abstract: np.ndarray, tracks: list[Any], sp: Staging
) -> np.ndarray:
    """Re-lay the chosen plate's textures on the abstract's exact wall mask.

    Floor: the plate with its walls and any stray coloured blobs inpainted away.  Walls: the
    plate's own dark pixels where both masks agree, its median wall colour (with a little
    grain) elsewhere, under a soft drop shadow.  Tracked statics (token, flag) are cut from
    the plate by hue and pasted at their abstract centroids.
    """
    h, w = plate.shape[:2]
    a_wall = dark_mask(abstract)
    p_wall = dark_mask(plate)
    # floor: inpaint walls and every saturated blob (unlit lights the model invented)
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
    sat = (hsv[..., 1] > 60) & (hsv[..., 2] > 60)
    rm = (p_wall | sat).astype(np.uint8)
    rm = cv2.dilate(rm, np.ones((9, 9), np.uint8)) * 255
    floor = cv2.inpaint(plate, rm, 7, cv2.INPAINT_TELEA)
    floor = cv2.GaussianBlur(floor, (0, 0), 1.0)
    # walls
    both = a_wall & p_wall
    wall_col = np.median(plate[p_wall], axis=0) if p_wall.any() else np.array([40, 40, 40])
    rng = np.random.default_rng(0)
    grain = rng.normal(0, 4, (h, w, 1)).astype(np.float32)
    wall_fill = np.clip(wall_col[None, None, :] + grain, 0, 255).astype(np.uint8)
    walls = np.where(both[..., None], plate, wall_fill)
    # drop shadow: the wall mask shifted, blurred, darkening the floor
    shadow = np.roll(a_wall.astype(np.float32), (7, 7), axis=(0, 1))
    shadow = cv2.GaussianBlur(shadow, (0, 0), 6) * 0.35
    out = floor.astype(np.float32) * (1 - shadow[..., None])
    a_soft = cv2.GaussianBlur(a_wall.astype(np.float32), (0, 0), 0.8)[..., None]
    out = out * (1 - a_soft) + walls.astype(np.float32) * a_soft
    out = np.clip(out, 0, 255).astype(np.uint8)
    # statics tracked in the abstract: paste from the plate at the abstract position
    scale = min(h, w) / 1024
    by_id = {t.track_id: t for t in tracks}
    for e in sp.elements:
        if e.kind != "static" or e.track not in by_id:
            continue
        t = by_id[e.track]
        got = mover_sprite(plate, t, scale)
        if got is None:
            continue
        mask, centre = got
        c = t.centroids[t.first_frame]
        dx, dy = c[0] - centre[0], c[1] - centre[1]
        mtx = np.float32([[1, 0, dx], [0, 1, dy]])
        spr = cv2.warpAffine(plate, mtx, (w, h))
        m = cv2.GaussianBlur(cv2.warpAffine(mask.astype(np.float32), mtx, (w, h)), (5, 5), 0)
        out = (out * (1 - m[..., None]) + spr * m[..., None]).astype(np.uint8)
    return out


def make_layout_plate(
    client: Any, sp: Staging, abstract_dir: Path, out: Path, tracks: list[Any]
) -> dict[str, Any]:
    """Rebuild the chosen first plate on the abstract layout; polish once; keep whichever
    of rebuilt / polished has the better wall IoU, provided it clears LAYOUT_IOU_MIN."""
    nb = out / "plate_first_nb.png"
    if not nb.exists():
        shutil.copyfile(out / "plate_first.png", nb)
    plate = cv2.imread(str(nb))
    abstract = cv2.imread(str(abstract_dir / "first_frame.png"))
    if plate.shape[:2] != abstract.shape[:2]:
        plate = cv2.resize(
            plate, (abstract.shape[1], abstract.shape[0]), interpolation=cv2.INTER_AREA
        )
    rebuilt = rebuild_dark_layout(plate, abstract, tracks, sp)
    cv2.imwrite(str(out / "plate_first_rebuilt.png"), rebuilt)
    cands = [("rebuilt", rebuilt, layout_iou(rebuilt, abstract))]
    if client is not None:
        try:
            G.edit_image(
                client,
                out / "plate_first_rebuilt.png",
                "Make this photograph look fully real -- natural light, real materials, "
                "subtle shadows -- while keeping every wall, the floor, the token and the flag "
                "at exactly the same place, size and shape. Do not add, move, or remove "
                "anything. No text.",
                out / "plate_first_polished.png",
                image_size="1K",
                aspect_ratio=sp.aspect_image,
            )
            pol = cv2.imread(str(out / "plate_first_polished.png"))
            if pol.shape[:2] != abstract.shape[:2]:
                pol = cv2.resize(
                    pol, (abstract.shape[1], abstract.shape[0]), interpolation=cv2.INTER_AREA
                )
            cands.append(("polished", pol, layout_iou(pol, abstract)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("layout polish failed: %s", exc)
    ok = [c for c in cands if c[2] >= LAYOUT_IOU_MIN]
    report = {
        "layout_iou": {n: round(v, 3) for n, _i, v in cands},
        "nb_iou": round(layout_iou(plate, abstract), 3),
    }
    if not ok:
        report["status"] = "LAYOUT_FAIL"
        return report
    # prefer the polished plate when it holds the layout
    name, img, iou = sorted(ok, key=lambda c: (c[0] != "polished", -c[2]))[0]
    cv2.imwrite(str(out / "plate_first.png"), img)
    report.update(status="OK", chosen_layout=name, chosen_iou=round(iou, 3))
    return report


def make_trail_sprite(
    client: Any, sp: Staging, e: Element, out: Path, tracks: list[Any]
) -> tuple[np.ndarray, np.ndarray] | None:
    """Nano Banana photograph of one trail marker on white, cut by its hue -> (bgr, mask)."""
    dest = out / "trail_sprite.png"
    if not dest.exists():
        white = out / "_white.png"
        cv2.imwrite(str(white), np.full((1024, 1024, 3), 255, np.uint8))
        prompt = (
            f"On this plain white background, add {e.sprite}. Nothing else, no text, no shadow "
            "beyond a soft contact shadow."
        )
        G.edit_image(client, white, prompt, dest, image_size="1K", aspect_ratio="1:1")
    img = cv2.imread(str(dest))
    bgr = {t.track_id: t for t in tracks}[e.track].bgr
    bl = hue_blobs(img, hue_of(bgr), 500)
    if not bl:
        return None
    _c, _a, mask = bl[0]
    m8 = cv2.dilate(mask.astype(np.uint8), np.ones((7, 7), np.uint8))
    # fill the bright core a hue cut leaves out (a lit lamp is white in the middle)
    contours, _ = cv2.findContours(m8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(m8)
    cv2.drawContours(filled, contours, -1, 1, thickness=-1)
    return img, filled.astype(bool)


def stamp_trail(
    final: np.ndarray, sprite: tuple[np.ndarray, np.ndarray], markers: list[Any]
) -> np.ndarray:
    """Paste the sprite, scaled to each marker's size, at each marker's final centroid."""
    img, mask = sprite
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cut = img[y0:y1, x0:x1].astype(np.float32)
    cut_m = mask[y0:y1, x0:x1].astype(np.float32)
    side = max(x1 - x0, y1 - y0)
    out = final.astype(np.float32).copy()
    h, w = out.shape[:2]
    for t in markers:
        c = t.centroids[t.last_frame]
        if c is None:
            continue
        diam = 2.0 * np.sqrt(max(t.areas) / np.pi) * 1.1
        f = diam / side
        sw, sh = max(2, int(round((x1 - x0) * f))), max(2, int(round((y1 - y0) * f)))
        sc = cv2.resize(cut, (sw, sh), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(cv2.resize(cut_m, (sw, sh), interpolation=cv2.INTER_AREA), (3, 3), 0)
        px, py = int(round(c[0] - sw / 2)), int(round(c[1] - sh / 2))
        xa, ya = max(0, px), max(0, py)
        xb, yb = min(w, px + sw), min(h, py + sh)
        if xb <= xa or yb <= ya:
            continue
        sub = sc[ya - py : yb - py, xa - px : xb - px]
        subm = sm[ya - py : yb - py, xa - px : xb - px][..., None]
        out[ya:yb, xa:xb] = out[ya:yb, xa:xb] * (1 - subm) + sub * subm
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- prompts


DETAIL_LEVEL = "rich"  # "rich" (VIPE-grade) | "thin" (the 2026-09-14 recipe, kept as the A/B arm)

# Structural clauses: true of EVERY staging, so they are the template's job rather than the
# author's.  Both were written against a measured failure on the first live v3 plate
# (G-8/00000, 2026-09-17).  They are module constants so the linter can subtract them and hold
# authors to a budget for the words they actually wrote.
LOCK_CLAUSE = (
    "Every object in the source keeps its exact position, size, shape, outline and "
    "colour, and the picture keeps the same number of objects; only their materials "
    "and their surroundings change. Each replacement fills the whole of the shape it "
    "replaces as one solid area of that colour, seen from above: never a hollow "
    "outline, ring, frame or rim of the colour around a background-coloured middle. "
)
EDGE_CLAUSE = (
    "That surface runs past all four edges of the picture: no table edge, rim, border, "
    "tray or floor is visible around it. "
)


def prompt_first(sp: Staging, level: str | None = None) -> str:
    """Element-wise instruction for the first plate.

    Two levels, so the cost of detail is measurable rather than assumed:

    * ``"thin"`` -- the recipe as it ran to 2026-09-14: camera, scene, ground, one phrase per
      element, a preserve clause.  Roughly 60 words.
    * ``"rich"`` -- the VIPE order from the design brief: recognizable subtype and proportions,
      construction features, material response, limited use marks, the reason for the
      arrangement, surface and a few context props, lighting and task visibility.  The
      preserve clause stays LAST, because that is the instruction the edit must not lose.

    Args:
        sp: The staging.
        level: ``"rich"``/``"thin"``; defaults to :data:`DETAIL_LEVEL`.

    Returns:
        The prompt.
    """
    level = level or DETAIL_LEVEL
    rich = level == "rich"
    where = f"The scene is {sp.scene}"
    if rich and sp.setting:
        where += f", {sp.setting}"
    parts = [
        f"Transform this diagram into a realistic photograph taken {sp.camera}, without changing "
        f"the camera perspective or moving anything. ",
    ]
    if rich:
        # The lock is BRACKETED -- once here, once at the end.  Google's own edit formula puts
        # preservation last, fal's practitioner framework puts it first, and "Scale Your
        # Instructions" (arXiv 2507.16240) measures attention thinning out over later clauses,
        # so the 25 words it costs to say it twice buy agreement with all three.
        parts.append(LOCK_CLAUSE)
    parts += [f"{where}. ", f"Replace {sp.ground_abstract} with {sp.ground}. "]
    if rich:
        # the abstract background is plain white edge to edge, so the natural surface must be
        # too.  Asked only to "fill the whole frame", Nano Banana built a raised seed bed with
        # a timber frame and a concrete floor around it (G-8 smoke, 2026-09-17).
        parts.append(EDGE_CLAUSE)
    # One spec element with match "each"/"still"/"moving"/"vanishing" binds to several tracks, so
    # sp.elements holds several Elements with identical text.  Say it ONCE: four identical
    # replacement clauses are four independent edit operations to the model, cost 260 words on
    # G-8 alone, and read worse than the plural.
    seen: set[tuple[str, str, str, str]] = set()
    for e in sp.elements:
        sig = (e.kind, e.abstract, e.real, e.detail or "")
        if sig in seen:
            continue
        seen.add(sig)
        if e.kind in ("annotation", "beam"):
            parts.append(f"Remove {e.abstract} entirely, leaving the surface plain there. ")
        elif e.kind in ("trail", "mark"):
            continue  # not in the first frame
        else:
            parts.append(
                f"Replace {e.abstract} with {e.real}, of exactly the same size, position and "
                "shape. "
            )
            if rich and e.detail:
                parts.append(e.detail.rstrip() + " ")
    if rich and sp.props:
        parts.append(
            "Add only these background details, all of them well clear of the objects above, "
            "touching none of them and overlapping none of them: "
            + "; ".join(x.rstrip(" .") for x in sp.props)
            + ". "
        )
    if rich and sp.lighting:
        parts.append(sp.lighting.rstrip() + " ")
    if rich and sp.style:
        parts.append(sp.style.rstrip() + " ")
    parts.append(
        f"No {sp.bans}. Keep every object listed above at exactly the same position, size, shape "
        "and colour as in the source, and keep the same number of them. Add nothing else."
    )
    return "".join(parts)


def prompt_ground(sp: Staging) -> str:
    """Nano Banana removal of the movers."""
    movers = [short_name(e) for e in sp.elements if e.kind in ("mover", "exiter", "vanisher")]
    if len(movers) > 1 and len(set(movers)) == 1:
        noun = re.sub(r"^(a|an|the) ", "", movers[0])
        movers = [f"both {noun}s" if len(movers) == 2 else f"all {len(movers)} {noun}s"]
    what = " and ".join(movers)
    where = (
        "where it was"
        if len(movers) == 1 and not what.startswith(("both", "all"))
        else "where they were"
    )
    return (
        f"Using the provided image, remove {what} entirely, leaving only the bare surface "
        f"continuing seamlessly {where}. Keep everything else exactly the same: same "
        "camera, same framing, same surface, same lighting, all other objects untouched."
    )


def short_name(e: Element) -> str:
    """'a purple cardboard parcel of the same purple, its edges ...' -> 'a purple cardboard "
    "parcel'."""
    return re.split(r",| of the same| of exactly", e.real)[0].strip()


def prompt_video(sp: Staging, level: str | None = None) -> str:
    """Arm C: minimal, positive, roles named, Google's closing line.

    The video prompt stays SHORT on purpose.  The plates already carry the appearance -- they
    are supplied as ``<FIRST_FRAME>`` and ``<LAST_FRAME>`` -- and the abstract clip carries the
    motion, so describing the scene again here only competes with them.  ``motion_detail`` adds
    at most one sentence about HOW the motion happens (a wheel turning, a tile tipping onto its
    neighbour), which is the one thing neither plate can show.

    Args:
        sp: The staging.
        level: ``"rich"``/``"thin"``; defaults to :data:`DETAIL_LEVEL`.

    Returns:
        The prompt.
    """
    level = level or DETAIL_LEVEL
    extra = f" {sp.motion_detail.strip()}" if level == "rich" and sp.motion_detail else ""
    return (
        f"Edit this video so it looks like the photographs: <FIRST_FRAME> is the scene, "
        f"{sp.scene}, "
        f"at the first frame and <LAST_FRAME> is the same scene at the last frame. {sp.motion}"
        f"{extra} "
        "Keep everything else the same."
    )


# ---------------------------------------------------------------- plates


def gate_first(img: np.ndarray, sp: Staging, tracks: list[Any]) -> tuple[bool, dict[str, Any]]:
    """Every tracked element has a blob of its hue near its abstract centroid; no extra object.

    Objects are FOUND at low saturation (a pastel gift box), but EXTRAS are counted only at
    high saturation and at half an object's size: wood grain and linoleum flecks at S > 35
    rejected correct G-8 and G-5 plates on 2026-09-09.  One extra is tolerated (a shadow
    or a highlight that split off); two or more is an added object.
    """
    h, w = img.shape[:2]
    scale = min(h, w) / 1024
    tol = POSITION_TOL_PX * scale
    by_id = {t.track_id: t for t in tracks}
    report: dict[str, Any] = {"elements": [], "ok": True}
    smallest = min(max(t.areas) for t in tracks)
    floor = max(300, int(0.5 * smallest))
    n_sat = 0
    seen_hues: set[int] = set()
    # only objects alive at frame 0 can be checked in the first plate (a vanisher that the
    # tracker re-ids when it starts sinking is born mid-clip, O-43)
    tracked = [
        e
        for e in sp.elements
        if e.track in by_id
        and by_id[e.track].first_frame == 0
        and e.kind not in ("beam", "trail", "annotation")
    ]
    for e in tracked:
        t = by_id[e.track]
        c = t.centroids[t.first_frame]
        hue = hue_of(t.bgr)
        min_area = max(100, int(0.25 * max(t.areas)))
        # a blob many times the object's size is the ground (a yellowish birch table swallowed
        # G-21's cork coasters into one table-sized blob on 2026-09-09), not the object
        max_area = int(MAX_AREA_FACTOR * max(t.areas))
        bl = object_blobs(img, hue, min_area, max_area)
        d = min((float(np.hypot(b[0][0] - c[0], b[0][1] - c[1])) for b in bl), default=float("inf"))
        ok = d <= tol
        report["elements"].append(
            {"track": e.track, "real": e.real, "error_px": round(d / scale, 1), "ok": ok}
        )
        report["ok"] &= ok
        if hue not in seen_hues:
            seen_hues.add(hue)
            n_sat += sum(1 for b in hue_blobs(img, hue, floor, sat_min=90))
    report["saturated_blobs"] = n_sat
    report["expected_max"] = len(tracked)
    # advisory only (2026-09-09): this count rejected correct plates on three families
    # (wood grain, linoleum flecks, a plate's own rim) and caught one real extra in its life;
    # the listwise judge scores element count on every candidate that passes here
    report["extra"] = max(0, n_sat - len(tracked))
    return bool(report["ok"]), report


def make_first_plate(
    client: Any, sp: Staging, abstract_dir: Path, out: Path, tracks: list[Any], m: int
) -> dict[str, Any]:
    """m candidates, hard gate, listwise judge among passers."""
    p = prompt_first(sp)
    (out / "prompt_first.txt").write_text(p)
    src = abstract_dir / "first_frame.png"
    cands: list[dict[str, Any]] = []
    for i in range(m):
        dest = out / f"first_cand_{i}.png"
        if not dest.exists():
            t0 = time.time()
            try:
                G.edit_image(client, src, p, dest, image_size="1K", aspect_ratio=sp.aspect_image)
                logger.info("candidate %d in %.0fs", i, time.time() - t0)
            except Exception as exc:  # noqa: BLE001
                cands.append(
                    {
                        "path": str(dest),
                        "error": f"{type(exc).__name__}: {str(exc)[:160]}",
                        "ok": False,
                    }
                )
                logger.warning("candidate %d failed: %s", i, exc)
                continue
        img = cv2.imread(str(dest))
        ref = cv2.imread(str(src))
        if img.shape[:2] != ref.shape[:2]:
            img = cv2.resize(img, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(dest), img)
        ok, rep = gate_first(img, sp, tracks)
        rep.update(path=str(dest))
        cands.append(rep)
        logger.info(
            "candidate %d: %s %s",
            i,
            "ok" if ok else "REJECT",
            [(x["track"], x["error_px"]) for x in rep["elements"]],
        )
    passers = [Path(c["path"]) for c in cands if c.get("ok")]
    result = {"prompt_first": p, "candidates": cands, "passers": [str(x) for x in passers]}
    if not passers:
        errs = [c for c in cands if "error" in c]
        result["status"] = "PLATE_ERROR" if errs and len(errs) == len(cands) else "PLATE_FAIL"
        return result
    pick = judge.pick_plate(client, src, passers, p)
    idx = pick["index"] if pick["index"] >= 0 else 0
    shutil.copyfile(passers[idx], out / "plate_first.png")
    result.update(status="OK", pick=pick, chosen=str(passers[idx]))
    return result


def mover_sprite(
    plate: np.ndarray, t: Any, scale: float, ground: np.ndarray | None = None
) -> tuple[np.ndarray, tuple[float, float]] | None:
    """Mask of the mover in the plate and its centre.

    With a ground plate: the plate-vs-ground change blob nearest the abstract start -- the
    whole object with its highlights and shadow (a glass marble is not one hue; the hue
    sprite of O-27's pink marble was a smear on 2026-09-09).  Without one: its hue blob.
    """
    c = t.centroids[t.first_frame]
    reach = POSITION_TOL_PX * scale * 1.5
    if ground is not None:
        d = np.abs(plate.astype(np.int16) - ground.astype(np.int16)).sum(axis=2)
        m = (d > 45).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        n, labels, st, cen = cv2.connectedComponentsWithStats(m, 8)
        best = None
        for i in range(1, n):
            if st[i, 4] < max(100, int(0.15 * max(t.areas))):
                continue
            dist = float(np.hypot(cen[i][0] - c[0], cen[i][1] - c[1]))
            if dist <= reach and (best is None or dist < best[0]):
                best = (dist, labels == i, (float(cen[i][0]), float(cen[i][1])))
        if best is not None:
            mask = cv2.dilate(best[1].astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
            return mask, best[2]
    bl = object_blobs(
        plate,
        hue_of(t.bgr),
        max(100, int(0.25 * max(t.areas))),
        int(MAX_AREA_FACTOR * max(t.areas)),
    )
    best = None
    for centre, _area, mask in bl:
        dist = float(np.hypot(centre[0] - c[0], centre[1] - c[1]))
        if dist <= reach and (best is None or dist < best[0]):
            best = (dist, mask, centre)
    if best is None:
        return None
    mask = cv2.dilate(best[1].astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    return mask, best[2]


def make_ground_plate(
    client: Any, sp: Staging, out: Path, tracks: list[Any], movers: list[Any]
) -> np.ndarray:
    """Nano Banana removal of the movers, validated; OpenCV inpaint as the fallback."""
    dest = out / "plate_ground.png"
    plate = cv2.imread(str(out / "plate_first.png"))
    h, w = plate.shape[:2]
    scale = min(h, w) / 1024
    if dest.exists():
        return cv2.imread(str(dest))
    if not movers:
        # nothing leaves its place (O-39's lights, O-18's beams are drawn later): the first
        # plate is the ground
        cv2.imwrite(str(dest), plate)
        return plate
    ground = None
    if client is not None:
        try:
            G.edit_image(
                client,
                out / "plate_first.png",
                prompt_ground(sp),
                out / "ground_cand.png",
                image_size="1K",
                aspect_ratio=sp.aspect_image,
            )
            g = cv2.imread(str(out / "ground_cand.png"))
            if g.shape[:2] != (h, w):
                g = cv2.resize(g, (w, h), interpolation=cv2.INTER_AREA)
            # validated: no mover-hue blob left near where the mover stood
            clean = True
            for t in movers:
                c = t.centroids[t.first_frame]
                for centre, _a, _m in hue_blobs(
                    g, hue_of(t.bgr), max(100, int(0.25 * max(t.areas)))
                ):
                    if (
                        np.hypot(centre[0] - c[0], centre[1] - c[1])
                        <= POSITION_TOL_PX * scale * 1.5
                    ):
                        clean = False
            if clean:
                ground = g
            else:
                logger.warning("ground removal left a mover; falling back to inpaint")
        except Exception as exc:  # noqa: BLE001
            logger.warning("ground removal failed (%s); falling back to inpaint", exc)
    if ground is None:
        mask = np.zeros((h, w), np.uint8)
        for t in movers:
            sp_ = mover_sprite(plate, t, scale)
            if sp_ is not None:
                mask[cv2.dilate(sp_[0].astype(np.uint8), np.ones((15, 15), np.uint8)) > 0] = 255
        ground = cv2.inpaint(plate, mask, 9, cv2.INPAINT_TELEA)
    cv2.imwrite(str(dest), ground)
    return ground


def make_final_plate(out: Path, ground: np.ndarray, tracks: list[Any], movers: list[Any]) -> Path:
    """Ground plate + each mover's sprite displaced by exactly its abstract displacement."""
    dest = out / "plate_final.png"
    plate = cv2.imread(str(out / "plate_first.png")).astype(np.float32)
    h, w = plate.shape[:2]
    scale = min(h, w) / 1024
    final = ground.astype(np.float32).copy()
    for t in movers:
        got = mover_sprite(plate.astype(np.uint8), t, scale, ground)
        if got is None:
            logger.warning("mover %d not found in the plate; final plate lacks it", t.track_id)
            continue
        mask, centre = got
        if t.last_frame < len(t.centroids) - 1 and t.centroids[-1] is None:
            continue  # left the frame or vanished: absent from the final plate (O-62's ball)
        c0 = np.array(t.centroids[t.first_frame])
        c1 = np.array(t.centroids[t.last_frame])
        dx, dy = (c1 - c0).tolist()
        mtx = np.float32([[1, 0, dx], [0, 1, dy]])
        sprite = cv2.warpAffine(plate, mtx, (w, h))
        m = cv2.warpAffine(mask.astype(np.float32), mtx, (w, h))
        m = cv2.GaussianBlur(m, (5, 5), 0)[..., None]
        final = final * (1 - m) + sprite * m
    cv2.imwrite(str(dest), np.clip(final, 0, 255).astype(np.uint8))
    return dest


def plate_colour_check(
    out: Path, frames: list[np.ndarray], tracks: list[Any], ignore: set[int]
) -> dict[str, Any]:
    """Run the track gate's end-of-clip colour count against the FINAL PLATE, before any video.

    MEASURED 2026-09-17 on ``G-8/00000/smoke_allotment_soap_curing``. That clip was correct in
    every measured respect -- each object 0.4-2.0 px from its target, found in 100% of frames,
    zero settle drift, the right final state -- and was rejected for one reason:
    ``gate_track.end_colour_counts`` counted a stack of KRAFT PAPER as a second pale-green soap
    bar. 60,353 px against a floor of half the bar's own area, at 28.3 in OpenCV Lab against
    ``COLOUR_TOL_LAB = 32``, the per-pixel tolerance ``colour_mask`` applies.

    The collision was **already in ``plate_first.png``**. The plate gates simply never ran this
    check, so a staging fault was paid for with video calls and then blamed on the video -- and
    one bad staging burns every draw of every one of its family's five samples. So the same
    measurement runs here, on the deterministic final plate, and it is a HARD fail: a clip whose
    plate already fails cannot pass the real gate.

    The primitives are ``gate_track``'s own -- ``seed_colour``, ``colour_mask``, ``blobs``, and
    the ``COLOUR_TOL_LAB`` / ``MAX_GROWTH`` / ``SAME_COLOUR_LAB`` / ``PLATE_SEARCH_PX``
    constants -- so this measures what the real gate measures rather than an approximation of
    it. The one thing that cannot be mirrored is where each object sits at the end: the clip has
    a tracked position, the plate has the abstract displacement the sprite was pasted at, which
    is where ``make_final_plate`` put it by construction.

    Args:
        out: The staging directory holding ``plate_first.png``, ``plate_ground.png`` and
            ``plate_final.png``.
        frames: The abstract clip's frames, in the plates' own coordinate system.
        tracks: The abstract tracks (``tracks_for``).
        ignore: Track ids the staging removes on purpose (annotations, beam families).

    Returns:
        ``{"ok": bool, "groups": [...], "reasons": [...]}``; ``groups`` mirrors
        ``end_colour_counts`` and adds an ``extra`` list naming every uninvited blob by
        centroid, area and Lab distance to the seed, so a planner can act on it.
    """
    first = cv2.imread(str(out / "plate_first.png"))
    final = cv2.imread(str(out / "plate_final.png"))
    if first is None or final is None:
        return {"ok": True, "groups": [], "reasons": [], "skipped": "no plates"}
    h, w = frames[0].shape[:2]
    ground = (
        cv2.imread(str(out / "plate_ground.png")) if (out / "plate_ground.png").exists() else None
    )

    def fit(img: np.ndarray | None) -> np.ndarray | None:
        if img is None or img.shape[:2] == (h, w):
            return img
        return cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)

    first, final, ground = fit(first), fit(final), fit(ground)
    scale = min(h, w) / gate_track.REF_SIDE
    close_px = max(2, int(round(gate_track.CLOSE_PX * scale)))
    reach = gate_track.PLATE_SEARCH_PX * scale
    n_a = len(frames)
    first_lab = cv2.cvtColor(first, cv2.COLOR_BGR2LAB).astype(np.float32)
    final_lab = cv2.cvtColor(final, cv2.COLOR_BGR2LAB).astype(np.float32)

    # Seeding mirrors gate()'s frame-0 branch exactly: the same skips (thin, fragment, not
    # separable from the ground) and the same seed_colour call, so a track this check measures
    # is a track the real gate measures.
    kept: list[Any] = []
    seeds: list[np.ndarray] = []
    refs: list[int] = []
    ends: list[tuple[float, float]] = []
    for t in tracks:
        if t.track_id in ignore or max(t.areas) < MIN_TRACK_AREA:
            continue
        if t.last_frame - t.first_frame < gate_track.MIN_TRACK_FRAMES:
            continue
        if t.first_frame != 0 or t.centroids[0] is None:
            continue
        if gate_track.is_thin(frames, t) or gate_track.fragment_of(t, tracks, scale) is not None:
            continue
        m = abstract_state.mask_near(frames[0], t.centroids[0])
        if not m.any():
            continue
        seed, separable = gate_track.seed_colour(first, m, ground)
        if not separable:
            continue
        # the object's own area in the plate: its colour blob nearest the abstract centroid,
        # the search plate_position does, read for area as end_colour_counts reads ref
        bl = gate_track.blobs(gate_track.colour_mask(first_lab, seed, close_px=close_px), first, 16)
        near = sorted(
            (
                b
                for b in bl
                if np.hypot(b["centre"][0] - t.centroids[0][0], b["centre"][1] - t.centroids[0][1])
                <= reach
            ),
            key=lambda b: np.hypot(
                b["centre"][0] - t.centroids[0][0], b["centre"][1] - t.centroids[0][1]
            ),
        )
        if not near:
            # no blob of this object's colour in the plate: the first-plate gate's business
            continue
        c0 = near[0]["centre"]
        kept.append(t)
        seeds.append(seed)
        refs.append(int(near[0]["area"]))
        # where make_final_plate put it: the plate blob, displaced by the abstract displacement
        last = t.centroids[t.last_frame]
        start = t.centroids[t.first_frame]
        ends.append((c0[0] + (last[0] - start[0]), c0[1] + (last[1] - start[1])))

    groups: list[list[int]] = []
    for i in range(len(kept)):
        for g in groups:
            if float(np.linalg.norm(seeds[i] - seeds[g[0]])) < gate_track.SAME_COLOUR_LAB:
                g.append(i)
                break
        else:
            groups.append([i])

    occupied = [ends[i] for i in range(len(kept)) if kept[i].last_frame == n_a - 1]
    report: list[dict[str, Any]] = []
    reasons: list[str] = []
    for g in groups:
        seed = np.mean([seeds[i] for i in g], axis=0)
        ref = max(refs[i] for i in g)
        floor = max(int(0.5 * ref), 30)
        ceiling = int(gate_track.MAX_GROWTH * ref) if ref else None
        bl = gate_track.blobs(
            gate_track.colour_mask(final_lab, seed, close_px=close_px), final, floor
        )
        if ceiling:
            bl = [b for b in bl if b["area"] <= ceiling]
        alive = [i for i in g if kept[i].last_frame == n_a - 1]

        def mine(b: dict[str, Any], alive: list[int] = alive) -> bool:
            return any(
                np.hypot(b["centre"][0] - ends[i][0], b["centre"][1] - ends[i][1]) < reach
                for i in alive
            )

        bl = [
            b
            for b in bl
            if not any(
                np.hypot(b["centre"][0] - o[0], b["centre"][1] - o[1]) < reach for o in occupied
            )
            or mine(b)
        ]
        exiters = [
            i for i in g if kept[i].last_frame < n_a - 1 and gate_track.exits_at_edge(kept[i], h, w)
        ]
        allowed = len(alive) + len(exiters)
        extra = [
            {
                "centre": [round(b["centre"][0], 1), round(b["centre"][1], 1)],
                "area": int(b["area"]),
                "lab_distance": round(float(np.linalg.norm(b["lab"] - seed)), 1),
            }
            for b in bl
            if not mine(b)
        ]
        ids = [int(kept[i].track_id) for i in g]
        report.append(
            {
                "track_ids": ids,
                "expected": len(alive),
                "allowed": allowed,
                "found": len(bl),
                "ref_area": ref,
                "seed_lab": [round(float(v), 1) for v in seed],
                "extra": extra,
            }
        )
        if len(bl) > allowed:
            worst = max(extra, key=lambda e: e["area"]) if extra else None
            where = (
                f"; the largest uninvited blob is at ({worst['centre'][0]:.0f}, "
                f"{worst['centre'][1]:.0f}), {worst['area']} px, {worst['lab_distance']:.1f} Lab "
                f"from the seed (tolerance {gate_track.COLOUR_TOL_LAB:.0f}) -- a prop or the "
                f"ground, not a tracked object"
                if worst
                else ""
            )
            reasons.append(
                f"plate_final has {len(bl)} objects of the colour of {ids} but the abstract has "
                f"{allowed}{where}"
            )
    return {"ok": not reasons, "groups": report, "reasons": reasons}


def make_guide(abstract_dir: Path, out: Path, fps: float, frames: list[np.ndarray]) -> Path:
    """Abstract clip plus a one-second hold on its last frame."""
    dest = out / "guide_abstract_hold.mp4"
    if dest.exists():
        return dest
    hold = int(round(HOLD_S * fps))
    all_frames = frames + [frames[-1]] * hold
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert p.stdin is not None
    for f in all_frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the guide")
    return dest


# ---------------------------------------------------------------- run


@dataclass
class StagingResult:
    """Everything one staging produced."""

    family: str
    key: str
    plates: dict[str, Any] = field(default_factory=dict)
    draws: list[dict[str, Any]] = field(default_factory=list)
    best: str = ""
    verdict: str = ""
    realism: dict[str, Any] = field(default_factory=dict)
    prompt_video: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def run_staging(
    client: Any,
    sp: Staging,
    out_root: Path,
    m: int,
    n: int,
    skip_video: bool,
    abstract_dir: Path | None = None,
    out: Path | None = None,
) -> StagingResult:
    """The whole recipe for one staging (of sample 00 by default; ``abstract_dir`` and
    ``out`` let a bench-scale caller run any sample into any directory)."""
    if abstract_dir is None:
        abstract_dir = upscaled_abstract(ABSTRACT_ROOT / sp.family / "00" / "abstract")
    if out is None:
        out = out_root / sp.family / sp.key
    out.mkdir(parents=True, exist_ok=True)
    res = StagingResult(family=sp.family, key=sp.key)
    tracks, frames, fps = tracks_for(abstract_dir)
    movers = [
        t for t in tracks if any(e.track == t.track_id and e.kind == "mover" for e in sp.elements)
    ]
    removed = [
        t
        for t in tracks
        if any(e.track == t.track_id and e.kind in ("mover", "vanisher") for e in sp.elements)
    ]
    ignore = {e.track for e in sp.elements if e.kind == "annotation" and e.track is not None}
    ignore |= set(sp.ignore_tracks)
    beams = [e for e in sp.elements if e.kind == "beam" and e.track is not None]
    trails = [e for e in sp.elements if e.kind == "trail" and e.track is not None]
    marks = [e for e in sp.elements if e.kind == "mark" and e.hue is not None]
    beam_tracks = [t for e in beams for t in hue_family(tracks, e.track, late_only=False)]
    ignore |= {t.track_id for t in beam_tracks}
    hold = int(round(HOLD_S * fps))
    if not (out / "plate_first.png").exists():
        res.plates = make_first_plate(client, sp, abstract_dir, out, tracks, m)
        (out / "plates.json").write_text(json.dumps(res.plates, indent=1))
        if res.plates.get("status") != "OK":
            res.verdict = res.plates.get("status", "PLATE_FAIL")
            (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
            return res
    elif (out / "plates.json").exists():
        res.plates = json.loads((out / "plates.json").read_text())
    if sp.layout == "dark_walls" and not (out / "plate_first_nb.png").exists():
        lay = make_layout_plate(client, sp, abstract_dir, out, tracks)
        res.plates["layout"] = lay
        (out / "plates.json").write_text(json.dumps(res.plates, indent=1))
        if lay.get("status") != "OK":
            res.verdict = "LAYOUT_FAIL"
            (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
            return res
    ground = make_ground_plate(client, sp, out, tracks, removed)
    make_final_plate(out, ground, tracks, movers)
    # the colour collision that rejected the G-8 smoke was already in plate_first; measure it
    # here, on the deterministic plates, rather than paying for n draws x 5 samples to find it
    colour = plate_colour_check(out, frames, tracks, ignore)
    res.plates["colour"] = colour
    (out / "plates.json").write_text(json.dumps(res.plates, indent=1))
    if not colour["ok"]:
        for why in colour["reasons"]:
            logger.error("%s: %s", sp.key, why)
        res.verdict = "PLATE_COLOUR_FAIL"
        (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
        return res
    # deterministic overlays: beams drawn from the abstract masks, trail markers stamped
    first_ref, final_ref = out / "plate_first.png", out / "plate_final.png"
    if beams or trails or marks:
        first_img = cv2.imread(str(first_ref))
        final_img = cv2.imread(str(final_ref))
        by_id = {t.track_id: t for t in tracks}
        for e in beams:
            first_img = draw_beam(first_img, frames[0], by_id[e.track].bgr)
            final_img = draw_beam(final_img, frames[-1], by_id[e.track].bgr)
        if marks:
            mm = mark_mask(frames[0], frames[-1], tracks)
            if mm.shape != final_img.shape[:2]:
                mm = cv2.resize(mm.astype(np.uint8), (final_img.shape[1], final_img.shape[0])) > 0
            for e in marks:
                final_img = draw_mark(final_img, mm, int(e.hue))
        for e in trails:
            sprite = make_trail_sprite(client, sp, e, out, tracks)
            if sprite is None:
                logger.warning("trail sprite for %s has no blob of its hue", e.real)
                continue
            final_img = stamp_trail(final_img, sprite, hue_family(tracks, e.track, late_only=True))
        first_ref, final_ref = out / "plate_first_overlay.png", out / "plate_final_overlay.png"
        cv2.imwrite(str(first_ref), first_img)
        cv2.imwrite(str(final_ref), final_img)
    guide = make_guide(abstract_dir, out, fps, frames)
    res.prompt_video = prompt_video(sp)
    (out / "prompt_video.txt").write_text(res.prompt_video)
    if skip_video:
        res.verdict = "PLATES_ONLY"
        (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
        return res
    for i in range(n):
        d = out / f"draw_{i}"
        d.mkdir(exist_ok=True)
        video = d / "omni.mp4"
        rec: dict[str, Any] = {"draw": i, "video": str(video)}
        if not video.exists():
            last = ""
            for attempt in range(ATTEMPTS):
                try:
                    r = G.restyle_video(
                        client, guide, res.prompt_video, video, resolution="720p",
                        aspect_ratio=sp.aspect_video, workdir=d / "_work",
                        reference=[first_ref, final_ref],
                        roles=["FIRST_FRAME", "LAST_FRAME"], task="edit", typed_inputs=True,
                    )  # fmt: skip
                    (d / "omni_result.json").write_text(json.dumps(r.to_dict(), indent=1))
                    break
                except Exception as exc:  # noqa: BLE001
                    last = f"{type(exc).__name__}: {str(exc)[:200]}"
                    logger.warning("draw %d attempt %d failed: %s", i, attempt, last)
                    if "ValueError" in last or "400" in last:
                        break
                    time.sleep(RETRY_SLEEP_S)
            if not video.exists():
                rec["error"] = last
                res.draws.append(rec)
                continue
        sc = score_clip.score(video, abstract_dir, out, hold_frames=hold, ignore_tracks=ignore)
        rec.update(verdict=sc["verdict"], reasons=sc["reasons"])
        if beams or marks:
            # the track gate cannot measure a ray or a drawn mark (thin objects are skipped,
            # UNMEASURABLE never passes); the end-state checks carry their verdicts
            extra_ok = True
            extra_reasons: list[str] = []
            if beams:
                bc = beam_check(video, abstract_dir, tracks, sp.elements)
                (d / "beam_check.json").write_text(json.dumps(bc, indent=1))
                rec["beam_check"] = bc
                extra_ok &= bool(bc["ok"])
                extra_reasons += bc["reasons"]
            if marks:
                mc = mark_check(video, abstract_dir, tracks, sp.elements)
                (d / "mark_check.json").write_text(json.dumps(mc, indent=1))
                rec["mark_check"] = mc
                extra_ok &= bool(mc["ok"])
                extra_reasons += mc["reasons"]
            own = [r for r in sc["reasons"] if "unmeasurable" not in r.lower()]
            gate_ok = sc["verdict"] in ("ACCEPT", "UNMEASURABLE") and not own
            rec.update(
                verdict="ACCEPT" if gate_ok and extra_ok else "REJECT", reasons=own + extra_reasons
            )
        logger.info("%s draw %d: %s", sp.key, i, score_clip.summary_line(sc))
        res.draws.append(rec)
    passers = [r for r in res.draws if r.get("verdict") == "ACCEPT"]
    if passers:
        rank = judge.rank_realism(
            client, [Path(p["video"]) for p in passers], sp.scene, out / "_judge"
        )
        res.realism = rank
        res.best = passers[rank["order"][0]]["video"]
        shutil.copyfile(res.best, out / "best.mp4")
        res.verdict = "ACCEPT"
    else:
        res.verdict = "REJECT"
    (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", nargs="+", default=list(STAGINGS), choices=list(STAGINGS))
    parser.add_argument("--out", type=Path, default=Path("/tmp/omni_gen"))
    parser.add_argument("--candidates", type=int, default=5)
    parser.add_argument("--draws", type=int, default=4)
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print prompts only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    if args.dry_run:
        for fam in args.families:
            sp = STAGINGS[fam]
            print(
                f"== {fam} "
                f"{sp.key}\n{prompt_first(sp)}\n--\n{prompt_ground(sp)}\n--\n{prompt_video(sp)}\n"
            )
        return 0
    client = G.make_client(timeout_ms=1_500_000)
    rows = []
    for fam in args.families:
        res = run_staging(
            client, STAGINGS[fam], args.out, args.candidates, args.draws, args.skip_video
        )
        passed = sum(1 for d in res.draws if d.get("verdict") == "ACCEPT")
        rows.append(
            f"{fam:6s} {res.key:18s} plates={res.plates.get('status', '?'):11s} "
            f"pass={passed}/{len(res.draws)}  {res.verdict}"
        )
        logger.info(rows[-1])
    (args.out / "summary.txt").write_text("\n".join(rows))
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
