"""O-25 LEGO construction assembly: move the brick shown in a callout onto the partial model,
at the place a red arrow points to.

Parameters (all 10,000 clips): ``objects`` (2..10 bricks; ``position`` = min corner in studs
x, y and plates z, ``size`` = studs x, studs y, plates (always 3), ``center_3d``,
``center_2d``, ``color`` in white / yellow / red / green / blue / orange / black,
``brick_type`` 1x1 / 1x2 / 2x2 / 2x4, ``rotation`` 0 / 90 already folded into ``size``),
exactly one ``is_new`` brick (always the last object), ``model_type`` (base_add in 9,964),
``step``. One constant v8 prompt.

Drawing, measured 2026-11-22 on the staged clips (1024^2, 16 fps, 46 frames on 200/200,
background (243, 244, 236)):

* fixed isometric projection (least squares over 3,000 clips, max error 0.6 px):
  ``u = 681.6 + 43.3 (x - y)``, ``v = 681.9 + 25 (x + y) - 20 z`` (z in plates);
* a brick is three flat faces: top = the colour's base, +y face (screen left) x0.70, +x face
  (screen right) x0.85 (white (250, 251, 250), orange (250, 137, 20), yellow (242, 202, 40),
  green (0, 145, 66), red (196, 22, 6), blue (0, 82, 188); black has 4 bricks in 10,000 and
  no staged sample: (34, 34, 34) assumed); 1 px dark edges and stud ellipses are thin
  (below the G1 opening). Bricks are drawn back to front by centre depth ``x + y + z``;
* the new brick starts in a callout (170 px box at x 70..241, y 331..501, label text below
  it) with its 3-D centre at (160, 406), whatever its size (big bricks overflow the box);
  a yellow glow ring (ellipse around its top face, rx = 10 + 25 (w + d), ry = 5 + 12.5 (w + d))
  rides with it;
* a red arrow, a quadratic Bezier from (160, 420) to 40 px above the destination top-face
  centre with control point (mid x, 392), ends in an arrowhead; the destination is drawn as a
  red dashed wire box. Arrow and wire box show on frames 0..17;
* the brick's centre moves from the callout to ``center_2d`` with cosine easing
  ``(1 - cos(pi t)) / 2`` over frames 8..27 (staged clip 00000008, orange-pixel centroid:
  fractions .110 / .297 / .457 / .621 / .837 / .940 / .990 on frames 12 / 15 / 17 / 19 / 22 /
  24 / 26 against cosine .105 / .299 / .459 / .623 / .838 / .940 / .993; smoothstep lagged
  4-6 px late in the path and failed 2 clips where the brick overlaps a model brick)
  frames 8..27, drawn over everything; it is then in place; the glow goes off at 35, blinks
  on at 36 and is off from 37;
* diagram furniture with no natural counterpart: a 2 px grey frame (static), the step badge
  at the top-left and the callout labels (``g1_ignore``).

Not in the parameters: none of the above constants are per clip; all are fitted here.

Painter order: the source sorts bricks by min-corner ``x + y``, then ``z`` (``depth``), and
draws the new brick in that slot on every frame (it passes under nearer model bricks while it
travels); centre-sum orders failed staged clips 00000067 / 00000168. That order is not
physical where a brick rests across a nearer one (168: a white top is drawn over the blue
brick seated on it); the natural render occludes physically, which is not a task fact.

Source-defect register (all 10,000, D6): 2 clips seat the new brick with no brick under it
(``floating_new_brick``: stairs 00000014, 00000326 - each step only touches the one below at
an edge; 326's model already holds such a floating brick, ``floating_model_brick``) and 3
seat it through a model brick (``new_brick_interpenetrates``: bridges 00000217, 00000423,
00001072). The clips contradict physics and no other seat is stated, so they are excluded
(flag ``excluded_d6``; the design refuses them). 322 clips draw a brick centre off the
1024 canvas (``source_brick_centre_off_canvas``); the natural camera frames every brick.
"""

from __future__ import annotations

import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-25"
FPS = 16.0
FRAMES = 46
BACKGROUND = (243, 244, 236)
ORIGIN = (681.6, 681.9)
KX, KY, KZ = 43.3, 25.0, 20.0
CALLOUT_CENTRE = (160.0, 406.0)
MOVE_START, MOVE_END = 8, 27
CUE_END = 18  # arrow and wire box visible on frames < CUE_END
GLOW_OFF = (35, 37)  # glow off at 35, on at 36, off from 37
COLORS = {
    "white": (250, 251, 250),
    "orange": (250, 137, 20),
    "yellow": (242, 202, 40),
    "green": (0, 145, 66),
    "red": (196, 22, 6),
    "blue": (0, 82, 188),
    "black": (34, 34, 34),
}
LEFT_SHADE, RIGHT_SHADE = 0.70, 0.85
FRAME_GREY = (197, 198, 190)
CALLOUT_BORDER = (176, 178, 173)
ARROW_RED = (225, 0, 0)
WIRE_RED = (230, 30, 30)
GLOW = (255, 255, 110)
EXCLUDED = "excluded_d6"
TOP_LIFT, STUD_LIFT = 1.18, 1.30  # selected brick: top face and stud brightening
STUD_R = 0.3  # stud radius in studs (ellipse rx 18.4, ry 10.6 px)
ARROW_START = (160.0, 420.0)
ARROW_CTRL_Y = 392.0
ARROW_LIFT = 40.0
# Step badge; callout labels; the diagram frame band (the source draws its frame over
# bricks that reach the canvas edge, blended with them: 4 px rows of mixed colour).
G1_IGNORE = [
    [0, 0, 62, 52], [80, 468, 262, 516],
    [0, 0, 1024, 9], [0, 1014, 1024, 1024], [0, 0, 9, 1024], [1014, 0, 1024, 1024],
]  # fmt: skip


def project(x: float, y: float, z: float) -> tuple[float, float]:
    """Canvas position of grid point (studs x, studs y, plates z)."""
    return ORIGIN[0] + KX * (x - y), ORIGIN[1] + KY * (x + y) - KZ * z


def _off(dx: float, dy: float, dz: float) -> list[float]:
    return [round(KX * (dx - dy), 2), round(KY * (dx + dy) - KZ * dz, 2)]


def faces(w: float, d: float, h: float) -> dict[str, list[list[float]]]:
    """Screen polygons of the three visible faces, relative to the projected box centre."""
    a, b, c = w / 2, d / 2, h / 2
    return {
        "top": [_off(-a, -b, c), _off(a, -b, c), _off(a, b, c), _off(-a, b, c)],
        "left": [_off(-a, b, c), _off(a, b, c), _off(a, b, -c), _off(-a, b, -c)],
        "right": [_off(a, -b, c), _off(a, b, c), _off(a, b, -c), _off(a, -b, -c)],
    }


def shade(rgb: tuple[int, int, int], face: str) -> tuple[int, int, int]:
    """Displayed colour of one face."""
    k = {"top": 1.0, "left": LEFT_SHADE, "right": RIGHT_SHADE}[face]
    return tuple(int(round(v * k)) for v in rgb)  # type: ignore[return-value]


def ease(u: float) -> float:
    """Cosine ease-in-out on [0, 1] (the source's travel easing)."""
    u = min(max(u, 0.0), 1.0)
    return (1 - math.cos(math.pi * u)) / 2


def _ellipse(rx: float, ry: float, n: int = 72) -> list[list[float]]:
    return [
        [round(rx * math.cos(2 * math.pi * i / n), 2), round(ry * math.sin(2 * math.pi * i / n), 2)]
        for i in range(n)
    ]


def arrow_points(end: tuple[float, float], n: int = 40) -> list[tuple[float, float]]:
    """The arrow's Bezier polyline from the callout to ``end``."""
    s = ARROW_START
    c = ((s[0] + end[0]) / 2, ARROW_CTRL_Y)
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(
            (
                (1 - t) ** 2 * s[0] + 2 * (1 - t) * t * c[0] + t * t * end[0],
                (1 - t) ** 2 * s[1] + 2 * (1 - t) * t * c[1] + t * t * end[1],
            )
        )
    return out


def highlighted(f: int) -> bool:
    """Whether the new brick is drawn selected (glow on, top face and studs brightened)."""
    return f < GLOW_OFF[0] or f == GLOW_OFF[0] + 1


def _lift(rgb: tuple[int, int, int], k: float) -> list[int]:
    return [min(255, int(round(v * k))) for v in rgb]


def _brick_entities(
    prefix: str,
    o: dict,
    role: str,
    track: list[dict],
    answer: bool,
    attrs: dict,
    selectable: bool = False,
) -> list[Entity]:
    w, d, h = o["size"]
    base = COLORS[o["color"]]
    out = []
    for face, pts in faces(w, d, h).items():
        tr = [dict(s) for s in track]
        if selectable and face == "top":
            for f, s in enumerate(tr):
                s["color"] = _lift(base, TOP_LIFT) if highlighted(f) else list(base)
        out.append(
            Entity(
                f"{prefix}_{face}",
                "brick_face",
                role,
                Geom("poly", {"points": pts}),
                shade(base, face),
                tr,
                answer_dependent=answer,
                attrs={
                    **attrs,
                    "face": face,
                    "colour_name": o["color"],
                    "size": list(o["size"]),
                    # faces covered by a later brick leave slivers in their edge band
                    "g1_skip_outline_sliver": True,
                    # the side faces go with the top in the G1 "drop" control (a white top
                    # alone is within the background tolerance: 4 blind drops of 20)
                    **({"part_of": f"{prefix}_top"} if face != "top" else {}),
                },
            )
        )
    if selectable:
        # Studs show only while the brick is selected (drawn brighter than its top face).
        stud = _ellipse(STUD_R * KX * math.sqrt(2), STUD_R * KY * math.sqrt(2), 36)
        for i in range(int(w)):
            for j in range(int(d)):
                ox, oy = _off(i + 0.5 - w / 2, j + 0.5 - d / 2, h / 2)
                tr = []
                for f, s in enumerate(track):
                    c = _lift(base, STUD_LIFT) if highlighted(f) else list(base)
                    tr.append(state(s["x"] + ox, s["y"] + oy, visible=s.get("visible", True),
                                    color=c))  # fmt: skip
                out.append(
                    Entity(f"{prefix}_stud_{i}_{j}", "brick_stud", "static",
                           Geom("poly", {"points": stud}), base, tr, answer_dependent=answer,
                           attrs={**attrs, "stud": [i, j], "part_of": f"{prefix}_top"})
                )  # fmt: skip
    return out


def overlaps(a: dict, b: dict) -> bool:
    """Whether two bricks' boxes share volume."""
    return all(
        a["position"][k] < b["position"][k] + b["size"][k]
        and b["position"][k] < a["position"][k] + a["size"][k]
        for k in range(3)
    )


def supported_by(a: dict, b: dict) -> bool:
    """Whether ``b``'s top carries part of ``a``'s underside (studs engage)."""
    return b["position"][2] + b["size"][2] == a["position"][2] and all(
        b["position"][k] < a["position"][k] + a["size"][k]
        and a["position"][k] < b["position"][k] + b["size"][k]
        for k in range(2)
    )


def supported(a: dict, objs: list[dict]) -> bool:
    """On the table/baseplate, or on at least one brick below."""
    return a["position"][2] == 0 or any(o is not a and supported_by(a, o) for o in objs)


def depth(o: dict) -> tuple[float, float]:
    """The source's painter key: min-corner ``x + y``, then ``z`` (see the module docstring)."""
    x, y, z = o["position"]
    return (x + y, z)


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-25 record."""
    p = clip.parameters
    objs = p["objects"]
    new = next(o for o in objs if o["is_new"])
    nx, ny, nz = new["position"]
    w, d, h = new["size"]
    dest = project(*new["center_3d"])
    top_c = project(nx + w / 2, ny + d / 2, nz + h)
    frames = FRAMES
    ents: list[Entity] = []
    ents.append(
        Entity("frame", "diagram_frame", "static",
               Geom("outline", {"points": [[-506, -506], [506, -506], [506, 506], [-506, 506]],
                                "width": 2.0}),
               FRAME_GREY, constant_track(frames, x=512.0, y=512.0))
    )  # fmt: skip
    ents.append(
        Entity("callout", "callout_box", "static",
               Geom("outline", {"points": [[-85, -85], [85, -85], [85, 85], [-85, 85]],
                                "width": 2.0}),
               CALLOUT_BORDER, constant_track(frames, x=155.5, y=416.0))
    )  # fmt: skip
    # The incoming brick: the source draws it in the painter order of its final place for the
    # whole clip (it passes under nearer model bricks while it travels).
    move = []
    for f in range(frames):
        u = ease((f - MOVE_START) / (MOVE_END - MOVE_START))
        move.append(
            state(CALLOUT_CENTRE[0] + (dest[0] - CALLOUT_CENTRE[0]) * u,
                  CALLOUT_CENTRE[1] + (dest[1] - CALLOUT_CENTRE[1]) * u)
        )  # fmt: skip
    # Model bricks and the new brick, back to front.
    order = sorted(objs, key=depth)
    for o in order:
        i = objs.index(o)
        cx, cy = project(*o["center_3d"])
        if o["is_new"]:
            ents += _brick_entities("incoming", o, "task", move, True, {"object": i}, True)
        else:
            ents += _brick_entities(
                f"brick_{i}", o, "static", constant_track(frames, x=cx, y=cy), False,
                {"object": i, "position": list(o["position"])},
            )  # fmt: skip
    wire_loops = []
    a, b, c = w / 2, d / 2, h / 2
    corners = {
        (sx, sy, sz): _off(sx * a, sy * b, sz * c)
        for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)
    }  # fmt: skip
    for sz in (-1, 1):
        wire_loops.append([corners[(-1, -1, sz)], corners[(1, -1, sz)],
                           corners[(1, 1, sz)], corners[(-1, 1, sz)]])  # fmt: skip
    for sx in (-1, 1):
        for sy in (-1, 1):
            wire_loops.append([corners[(sx, sy, -1)], corners[(sx, sy, 1)]])
    ents.append(
        Entity("dest_wire", "destination_wire", "marker",
               Geom("outline", {"points": wire_loops[0], "loops": wire_loops, "width": 3.0}),
               WIRE_RED, [state(dest[0], dest[1], visible=f < CUE_END) for f in range(frames)],
               answer_dependent=True, attrs={"g1_explain_only": True, "dashed": True})
    )  # fmt: skip
    # Glow ring around the travelling brick's top face.
    glow_rx, glow_ry = 10 + 25 * (w + d), 5 + 12.5 * (w + d)
    glow = []
    for f, s in enumerate(move):
        on = f < GLOW_OFF[0] or f == GLOW_OFF[0] + 1
        glow.append(state(s["x"], s["y"] - KZ * h / 2, visible=on))
    ents.append(
        Entity("glow", "selection_glow", "marker",
               Geom("outline", {"points": _ellipse(glow_rx, glow_ry), "width": 10.0}), GLOW,
               glow, attrs={"g1_explain_only": True})
    )  # fmt: skip
    # Arrow: polyline segments plus an arrowhead at the end.
    end = (top_c[0], top_c[1] - ARROW_LIFT)
    pts = arrow_points(end)
    sx0, sy0 = pts[0]
    segs = [[[round(x - sx0, 2), round(y - sy0, 2)] for x, y in pts[i : i + 2]]
            for i in range(len(pts) - 1)]  # fmt: skip
    cue = [f < CUE_END for f in range(frames)]
    ents.append(
        Entity("arrow", "destination_arrow", "marker",
               Geom("outline", {"points": segs[0], "loops": segs, "width": 5.0}), ARROW_RED,
               [state(sx0, sy0, visible=v) for v in cue], answer_dependent=True,
               attrs={"g1_explain_only": True})
    )  # fmt: skip
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    ang = math.atan2(y2 - y1, x2 - x1)
    ux, uy = math.cos(ang), math.sin(ang)
    head = [
        [0.0, 0.0],
        [-ux * 20 - uy * 8, -uy * 20 + ux * 8],
        [-ux * 20 + uy * 8, -uy * 20 - ux * 8],
    ]
    ents.append(
        Entity("arrow_head", "destination_arrow", "marker",
               Geom("poly", {"points": [[round(a_, 2), round(b_, 2)] for a_, b_ in head]}),
               ARROW_RED, [state(end[0], end[1], visible=v) for v in cue],
               answer_dependent=True, attrs={"g1_explain_only": True})
    )  # fmt: skip
    supports = [i for i, o in enumerate(objs) if not o["is_new"] and supported_by(new, o)]
    flags = []
    if not supports and nz > 0:
        flags.append("floating_new_brick")
    if any(not supported(o, objs) for o in objs if not o["is_new"]):
        flags.append("floating_model_brick")
    if any(overlaps(new, o) for o in objs if not o["is_new"]):
        flags.append("new_brick_interpenetrates")
    if "floating_new_brick" in flags or "new_brick_interpenetrates" in flags:
        # D6: the clip contradicts physics and no other seat is stated; excluded (the design
        # refuses it). See the module docstring for the register.
        flags.append(EXCLUDED)
    xs = [u for o in objs for u in (project(*o["center_3d"]),)]
    if any(not (0 <= u <= 1024 and 0 <= v <= 1024) for u, v in xs):
        flags.append("source_brick_centre_off_canvas")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"position": list(new["position"]), "size": list(new["size"]),
                "supports": supports},
        background=BACKGROUND,
        scene={
            "g1_ignore": G1_IGNORE,
            "bricks": [
                {"position": list(o["position"]), "size": list(o["size"]), "color": o["color"],
                 "brick_type": o["brick_type"], "rotation": o["rotation"], "is_new": o["is_new"]}
                for o in objs
            ],
            "model_type": p["model_type"],
            "move": [MOVE_START, MOVE_END],
            "cue_end": CUE_END,
        },
        events=[
            {"frame": MOVE_START, "type": "lift"},
            {"frame": CUE_END, "type": "cue_off"},
            {"frame": MOVE_END, "type": "placed"},
        ],
        flags=flags,
    )  # fmt: skip
