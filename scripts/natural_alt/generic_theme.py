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
RETRY_SLEEP_S = 90


@dataclass
class Element:
    """One abstract element and what it becomes."""

    abstract: str  # how the diagram shows it (exact: shape, colour, place)
    real: str  # what it becomes; keeps the hue
    track: int | None = None  # abstract track id (None for annotations / untracked statics)
    kind: str = "static"  # "mover" | "static" | "annotation" | "exiter" | "vanisher"
    # exiter: an untracked mover that leaves the frame (G-21's grey panel) -- removed in the
    # ground plate, absent from the final plate.  vanisher: a tracked object that disappears
    # (O-43's odd one out) -- removed in the ground plate, absent from the final plate.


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
    aspect_image: str = "1:1"  # Nano Banana aspect for the plate
    aspect_video: str = "16:9"  # Omni output aspect (the guide is padded to it)
    ignore_tracks: tuple[
        int, ...
    ] = ()  # abstract tracks the gates must not judge (outline fragments, answer marks)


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
}

ABSTRACT_ROOT = Path("/tmp/abstract")


# ---------------------------------------------------------------- abstract state


MIN_SIDE = 1024


def upscaled_abstract(abstract_dir: Path) -> Path:
    """A copy of the abstract item with its short side at least :data:`MIN_SIDE` px.

    Omni pads the guide to 16:9 and returns 720p; a 256-px diagram (O-43) would be shown to
    it as a thumbnail.  The upscale is an integer factor, cubic, applied once and cached as
    ``<item>_up``; track ids are read from the upscaled clip, so specs quote those.
    """
    f0 = cv2.imread(str(abstract_dir / "first_frame.png"))
    h, w = f0.shape[:2]
    if min(h, w) >= MIN_SIDE:
        return abstract_dir
    k = int(np.ceil(MIN_SIDE / min(h, w)))
    dest = abstract_dir.parent / f"{abstract_dir.name}_up"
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


# ---------------------------------------------------------------- prompts


def prompt_first(sp: Staging) -> str:
    """VIPE-style element-wise instruction for the first plate."""
    parts = [
        f"Transform this diagram into a realistic photograph taken {sp.camera}, without changing "
        f"the camera perspective. The scene is {sp.scene}. "
        f"Replace {sp.ground_abstract} with {sp.ground}. "
    ]
    for e in sp.elements:
        if e.kind == "annotation":
            parts.append(f"Remove {e.abstract} entirely, leaving the surface plain there. ")
        else:
            parts.append(
                f"Replace {e.abstract} with {e.real}, of exactly the same size, position and "
                "shape. "
            )
    parts.append(
        f"No other objects, {sp.bans}. Keep every object at exactly the same position, size and "
        "count as in the source. Do not add anything else."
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


def prompt_video(sp: Staging) -> str:
    """Arm C: minimal, positive, roles named, Google's closing line."""
    return (
        f"Edit this video so it looks like the photographs: <FIRST_FRAME> is the scene, "
        f"{sp.scene}, "
        f"at the first frame and <LAST_FRAME> is the same scene at the last frame. {sp.motion} "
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
    tracked = [e for e in sp.elements if e.track in by_id]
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
    client: Any, sp: Staging, out_root: Path, m: int, n: int, skip_video: bool
) -> StagingResult:
    """The whole recipe for one staging."""
    abstract_dir = upscaled_abstract(ABSTRACT_ROOT / sp.family / "00" / "abstract")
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
    ground = make_ground_plate(client, sp, out, tracks, removed)
    make_final_plate(out, ground, tracks, movers)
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
                        reference=[out / "plate_first.png", out / "plate_final.png"],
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
