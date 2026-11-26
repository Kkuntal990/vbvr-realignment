"""O-21 training design: the eval LEGO puzzle on a play table (card ``O-21-S1``,
``lego_puzzle``).

Transferred from ``review_motion.puzzle``: wooden play table, recessed walnut puzzle board
holding the structure as rigid LEGO cells (tinted ABS box + four moulded studs), a green
outline around each empty socket of the gap, four rigid candidate pieces in a row below the
board with a printed number under each, the "BUILD & FIT" instruction booklet, the eval's
top orthographic inspection camera over the 12.5-unit table square (fill 0.9), the
``art_studio_2k`` studio light plus the close-up softbox; the match is lifted, carried over
the board and lowered into the socket.

Generalised (the eval builder assumed its five bench samples):

* **Layout from the record.** The eval fixed the board centre (y + 1.6), the candidate slots
  ((k - 1.5) 2.8, -3.7) and the 0.82 pitch; the 10,000 training clips have structures up to
  10 x 10 cells and candidates up to 5 cells across, which overlapped the board or each
  other there. :func:`layout` stacks board, candidate row and label row inside the table
  square and shrinks the pitch only when they do not fit (0.82 on most clips, see
  ``tests/blender_train/test_o21.py`` for the floor); slots stay evenly 2.8 apart when the
  pieces fit, otherwise they are packed by width. The booklet takes the first free corner.
* **Grid from the parameters**, not from centre clustering (``grid()``), and no
  single-match assert: 2,012 clips have two identical one-cell candidates (the eval assert
  would refuse them); the match is the record's (first exact fit, D6).
* **Check marks (new, required by the v8 prompt).** v8 asks for every candidate to be marked
  with a check or a cross from left to right; the eval prompt never did, so its scene had no
  marks. Each candidate gets a blank paper tag beside its number from frame 0 (present on
  every candidate, answer-blind first frame); at the source's verdict frame a red painted
  cross or a green painted check appears on it. While a candidate is being checked an
  orange outline surrounds it (the source's orange card frame). The source's translucent
  "ghost" preview in the gap and its card tints are diagram devices and are not staged.
* **Timing from the record.** The eval lifted the piece on fixed fractions of the clip; here
  the lift starts on the record's move frame ``M`` (after the last verdict), the piece
  rises for 6 frames, travels for 19 (smoothstep), lowers for 6 and is seated on ``M + 31``
  exactly as the source's piece arrives; the green socket outline goes when the lift starts
  (as the source's dashed outline does).
* **Matte plastic, centred softbox, Standard view at -1 EV** (o21-probe1): the eval softbox
  stood over the candidate row and washed those glossy pieces to near white while the board
  pieces stayed saturated, so one paint read as two.
* The piece that moves is the candidate itself (the source leaves a copy in its card); the
  record's ``cand_<match>_*`` cells therefore have no object, ``move_*`` maps to the moving
  cells.
"""

from __future__ import annotations

import json

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-21"
VERSION = "o21-v2"
CARD = "O-21-S1"
FRAME_HALF = 6.25  # the eval camera frames the table square [-6.25, 6.25]^2
MARGIN = 0.3
EVAL_PITCH = 0.82
SLOT = 2.8  # eval candidate spacing
BOARD_PAD = 0.35
BOARD_GAP = 0.9  # board edge to candidate tops
LABEL_DROP = 0.65  # candidate bottom to label row centre
LABEL_H = 0.9
TAG = 0.95  # paper tag side
TAG_DX = 0.72  # number centre to tag centre
SLOT_MIN = 2.0  # number + tag group width plus clearance
SLOT_PAD = 0.3  # clearance between neighbouring pieces (eval: 0.34 for 3-cell pieces)
LIFT_FRAMES, CARRY_FRAMES, LOWER_FRAMES = 6, 19, 6
LIFT_Z = 0.65
SEAT_Z = 0.055  # a seated cell sits in the board recess like the structure cells
BOOKLET = (2.1, 0.8)
PLASTIC_ROUGHNESS = 0.6  # eval 0.31 (see the softbox note in build)
PLASTIC_SPECULAR = 0.2
EXPOSURE_EV = -1.0
PROMPT_RULES = [
    (
        "the upper structure has a missing piece outlined with a dashed line",
        "the LEGO structure on the wooden puzzle board has a missing piece whose sockets are "
        "outlined in green",
    ),
    (
        "There are 4 candidate pieces below.",
        "There are 4 candidate LEGO pieces below it on the play table, each with a numbered "
        "paper tag.",
    ),
    ("marking each with ✓", "marking each candidate's paper tag with ✓"),
]


def _extent(cells: list) -> tuple[int, int, int, int]:
    xs = [a for a, _ in cells]
    ys = [b for _, b in cells]
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def layout(scene: dict) -> dict:
    """World layout (units, table top z = 0) for one record's ``scene``; pure Python."""
    allcells = scene["structure"] + scene["gap"]
    gx0, gy0, W, H = _extent(allcells)
    cands = scene["candidates"]
    ext = [_extent(c) for c in cands]
    cw = [e[2] for e in ext]
    ch = [e[3] for e in ext]
    span = 2 * (FRAME_HALF - MARGIN)
    p = EVAL_PITCH
    while True:
        height = (H * p + BOARD_PAD) + BOARD_GAP + max(ch) * p + LABEL_DROP + LABEL_H / 2
        widths = [max(w * p + SLOT_PAD, SLOT_MIN) for w in cw]
        even = all(w <= SLOT for w in widths)
        row = (3 * SLOT + (widths[0] + widths[3]) / 2) if even else sum(widths)
        if (height <= span and row <= span and W * p + BOARD_PAD <= span) or p <= 0.3:
            break
        p = round(p - 0.01, 3)
    top = height / 2
    board_h = H * p + BOARD_PAD
    board_w = W * p + BOARD_PAD
    board_c = (0.0, top - board_h / 2)
    row_y = top - board_h - BOARD_GAP - max(ch) * p / 2
    label_y = row_y - max(ch) * p / 2 - LABEL_DROP
    if even:
        xs = [(k - 1.5) * SLOT for k in range(len(cands))]
    else:
        x, xs = -sum(widths) / 2, []
        for w in widths:
            xs.append(x + w / 2)
            x += w

    def cell(gx: float, gy: float) -> tuple[float, float]:
        return (
            board_c[0] + (gx - gx0 - (W - 1) / 2) * p,
            board_c[1] - (gy - gy0 - (H - 1) / 2) * p,
        )

    pieces = []
    for k, c in enumerate(cands):
        mx, my, w, h = ext[k]
        pieces.append(
            [(xs[k] + (a - mx - (w - 1) / 2) * p, row_y - (b - my - (h - 1) / 2) * p) for a, b in c]
        )
    occupied = [
        (board_c[0] - board_w / 2, board_c[1] - board_h / 2,
         board_c[0] + board_w / 2, board_c[1] + board_h / 2),
        (min(xs) - max(widths) / 2, label_y - LABEL_H / 2,
         max(xs) + max(widths) / 2, row_y + max(ch) * p / 2),
    ]  # fmt: skip
    booklet = None
    for bx, by in ((-4.8, 5.2), (4.8, 5.2), (-4.8, -5.45), (4.8, -5.45)):
        r = (bx - BOOKLET[0] / 2 - 0.2, by - BOOKLET[1] / 2 - 0.2,
             bx + BOOKLET[0] / 2 + 0.2, by + BOOKLET[1] / 2 + 0.2)  # fmt: skip
        if all(r[2] < o[0] or r[0] > o[2] or r[3] < o[1] or r[1] > o[3] for o in occupied):
            booklet = (bx, by)
            break
    return {
        "pitch": p,
        "board_center": board_c,
        "board_size": (board_w, board_h),
        "cell": cell,
        "slots": xs,
        "row_y": row_y,
        "label_y": label_y,
        "pieces": pieces,
        "piece_size": [(cw[k] * p, ch[k] * p) for k in range(len(cands))],
        "booklet": booklet,
        "fits": height <= span + 1e-9 and row <= span + 1e-9,
    }


def motion(rec: TaskRecord, lay: dict, f: int) -> tuple[float, float, float]:
    """Offset of the match piece from its slot at frame ``f`` (x, y, z world units)."""
    sc = rec.scene
    k = rec.answer["match"]
    m0 = sc["move_start"]
    gmx = min(a for a, _ in sc["gap"])
    gmy = min(b for _, b in sc["gap"])
    q = sc["candidates"][k]
    qmx = min(a for a, _ in q)
    qmy = min(b for _, b in q)
    a, b = q[0]
    tx, ty = lay["cell"](gmx + a - qmx, gmy + b - qmy)
    sx, sy = lay["pieces"][k][0]
    dx, dy = tx - sx, ty - sy
    t = f - m0
    if t <= 0:
        return (0.0, 0.0, 0.0)
    if t <= LIFT_FRAMES:
        return (0.0, 0.0, LIFT_Z * t / LIFT_FRAMES)
    t -= LIFT_FRAMES
    if t <= CARRY_FRAMES:
        u = t / CARRY_FRAMES
        u = u * u * (3 - 2 * u)
        return (dx * u, dy * u, LIFT_Z)
    t -= CARRY_FRAMES
    if t <= LOWER_FRAMES:
        return (dx, dy, LIFT_Z + (SEAT_Z - LIFT_Z) * t / LOWER_FRAMES)
    return (dx, dy, SEAT_Z)


def visible_states(rec: TaskRecord, f: int) -> dict[str, bool]:
    """Record visibility of the staged markers at frame ``f``."""
    out = {}
    for e in rec.entities:
        if e.kind in ("gap_outline", "checking_highlight", "check_mark", "cross_mark"):
            out[e.id] = bool(e.state(f).get("visible", True))
    return out


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - Blender types
    """Build the scene for one record."""
    import bpy
    import render_any as ra
    import render_designs as b
    import stage as st
    from review_geometry import inspection_camera
    from review_objects import rectangle, table

    from think_gen.blender_train.blender.common import Built, phrase_map

    sc = rec.scene
    lay = layout(sc)
    p = lay["pitch"]
    s = p / EVAL_PITCH
    frames = rec.frames
    m = st.mats()
    table(m, "Wooden puzzle play table")
    mat = st.tint("Puzzle LEGO plastic", sc["color"], PLASTIC_ROUGHNESS)
    mat.node_tree.nodes["Principled BSDF"].inputs[
        "Specular IOR Level"
    ].default_value = PLASTIC_SPECULAR
    bw, bh = lay["board_size"]
    bc = lay["board_center"]
    b.box("Recessed wooden puzzle board", (*bc, 0.055), (bw, bh, 0.11), m["walnut"], bevel=0.08)

    def brick(name: str, parent, x: float, y: float, z0: float):  # noqa: ANN001, ANN202
        cell_root = b.root(name, (x, y, z0), parent)
        b.box("Rigid LEGO puzzle cell", (0, 0, 0.165), (p - 0.028, p - 0.028, 0.29), mat,
              cell_root, bevel=0.02)  # fmt: skip
        for dx in (-0.20 * s, 0.20 * s):
            for dy in (-0.20 * s, 0.20 * s):
                b.cyl("Molded LEGO stud", (dx, dy, 0.343), 0.095 * s, 0.065, mat, cell_root)
        return cell_root

    ents = {e.id: e for e in rec.entities}
    entity_objects: dict = {}
    anchors: dict = {}
    for e in rec.entities:
        if e.kind == "structure_block":
            x, y = lay["cell"](*e.attrs["grid"])
            entity_objects[e.id] = [brick(f"Structure cell {e.id}", None, x, y, 0.055)]
            anchors[e.id] = lambda f, x=x, y=y: (x, y, 0.41)
    m0 = sc["move_start"]
    sockets = {}
    for e in rec.entities:
        if e.kind == "gap_outline":
            x, y = lay["cell"](*e.attrs["grid"])
            ob = b.tube(f"Highlighted empty puzzle socket {e.id}",
                        rectangle(x, y, p - 0.01, p - 0.01, 0.12), 0.022, m["green"])  # fmt: skip
            sockets[e.id] = ob
            entity_objects[e.id] = [ob]
            anchors[e.id] = lambda f, x=x, y=y: (x - (p - 0.01) / 2, y + (p - 0.01) / 2, 0.12)
    k_match = rec.answer["match"]
    roots = []
    for k, cells in enumerate(lay["pieces"]):
        root = b.root(f"Rigid candidate piece {k + 1}")
        roots.append(root)
        for i, (x, y) in enumerate(cells):
            cr = brick(f"Candidate {k + 1} cell {i}", root, x, y, 0.0)
            eid = f"move_{i}" if k == k_match else f"cand_{k}_{i}"
            entity_objects[eid] = [cr]
        x = lay["slots"][k]
        b.text("Candidate number", str(k + 1), (x - TAG_DX / 2 - 0.1, lay["label_y"], 0.03),
               0.32, m["black"])  # fmt: skip
        b.box("Blank paper check tag", (x + TAG_DX / 2, lay["label_y"], 0.012),
              (TAG, TAG, 0.024), m["paperwhite"], bevel=0.01)  # fmt: skip
    # Per-frame motion of the match (keyed every frame, constant interpolation).
    mroot = roots[k_match]
    for f in range(frames):
        mroot.location = motion(rec, lay, f)
        mroot.keyframe_insert("location", frame=f + 1)

    def slot_anchor(k: int, i: int):  # noqa: ANN202
        x, y = lay["pieces"][k][i]
        return lambda f: (x, y, 0.41)

    for e in rec.entities:
        if e.kind == "candidate_cell" and e.attrs["candidate"] != k_match:
            anchors[e.id] = slot_anchor(e.attrs["candidate"], e.attrs["cell"])
        if e.kind == "moving_cell":
            i = e.attrs["cell"]
            x0, y0 = lay["pieces"][k_match][i]
            x1, y1 = lay["cell"](*e.attrs["grid"])
            mv0, mv1 = m0, m0 + sc["move_frames"]

            def anc(f, x0=x0, y0=y0, x1=x1, y1=y1, mv0=mv0, mv1=mv1):  # noqa: ANN001, ANN202
                # From the record's endpoints (slot before the lift, socket once seated).
                if f <= mv0:
                    return (x0, y0, 0.41)
                if f >= mv1:
                    return (x1, y1, 0.41)
                u = (f - mv0) / (mv1 - mv0)
                return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 0.41 + LIFT_Z)

            anchors[e.id] = anc
    # Checking outline, painted marks.
    orange = b.mat("Orange checking outline", (240, 140, 30), 0.5)
    red = b.mat("Red paint cross", (200, 30, 30), 0.7)
    green_paint = b.mat("Green paint check", (40, 150, 60), 0.7)
    marks = {}
    for e in rec.entities:
        k = e.attrs.get("candidate")
        if e.kind == "checking_highlight":
            w, h = lay["piece_size"][k]
            cx = lay["slots"][k]
            ob = b.tube(f"Checking outline {k + 1}",
                        rectangle(cx, lay["row_y"], w + 0.5, h + 0.5, 0.03), 0.04,
                        orange)  # fmt: skip
            marks[e.id] = ob
            entity_objects[e.id] = [ob]
            anchors[e.id] = lambda f, cx=cx, w=w, h=h: (
                cx - (w + 0.5) / 2,
                lay["row_y"] + (h + 0.5) / 2,
                0.03,
            )  # noqa: E501
        elif e.kind in ("cross_mark", "check_mark"):
            tx, ty = lay["slots"][k] + TAG_DX / 2, lay["label_y"]
            r = TAG * 0.4  # mark arm: ~0.76 units, about 28 px at 512^2 (verifier: 24)
            z = 0.03
            if e.kind == "cross_mark":
                root = b.root(f"Painted cross {k + 1}")
                b.tube("Cross stroke", [(tx - r, ty - r, z), (tx + r, ty + r, z)], 0.05, red, root)
                b.tube("Cross stroke", [(tx - r, ty + r, z), (tx + r, ty - r, z)], 0.05, red, root)
                anchors[e.id] = lambda f, tx=tx, ty=ty: (tx, ty, 0.03)
            else:
                root = b.root(f"Painted check {k + 1}")
                pts = [(tx - r, ty + 0.05, z), (tx - 0.25 * r, ty - 0.7 * r, z),
                       (tx + r, ty + r, z)]  # fmt: skip
                b.tube("Check stroke", pts, 0.05, green_paint, root)
                anchors[e.id] = lambda f, tx=tx, ty=ty, r=r: (tx - 0.25 * r, ty - 0.7 * r, 0.03)
            marks[e.id] = root
            entity_objects[e.id] = [root]
    for eid, ob in {**sockets, **marks}.items():
        e = ents[eid]
        obs = [ob, *ob.children_recursive]
        prev = None
        for f in range(frames):
            v = bool(e.state(f).get("visible", True))
            if v != prev:
                for o in obs:
                    ra.set_visible(o, v, f + 1)
                prev = v
    if lay["booklet"] is not None:
        bx, by = lay["booklet"]
        b.box("Open puzzle instruction booklet", (bx, by, 0.05), (*BOOKLET, 0.09),
              m["paperwhite"], bevel=0.03)  # fmt: skip
        b.text("Puzzle booklet title", "BUILD & FIT", (bx, by, 0.10), 0.16, m["black"])
    cam = inspection_camera((-6.25, -6.25, 6.25, 6.25, 0.8), "top", 0.9)
    rng = ctx.rng("light")
    b.studio("art_studio_2k.hdr", 0.65 * (1 + rng.uniform(-0.08, 0.08)))
    b.area("Close-up softbox", (0, -3, 10), 1500 * (1 + rng.uniform(-0.08, 0.08)), 8,
           (0, 0, 0), (1, 0.97, 0.92))  # fmt: skip
    # o21-probe1: the eval softbox (0, -3, 10) sat right over the candidate row and its
    # reflection washed the glossy pieces there to near white (the board row stayed dark).
    # Centred, enlarged and pointing straight down, with matte plastic and the Standard
    # view (G-194 / O-12 precedent), all pieces render as the same paint.
    box = bpy.data.objects["Close-up softbox"]
    box.location, box.rotation_euler = (0.0, 0.0, 12.0), (0.0, 0.0, 0.0)
    box.data.size = 14.0
    scene = bpy.context.scene
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()

    def state_key(f: int) -> str:
        return json.dumps([motion(rec, lay, f), visible_states(rec, f)], sort_keys=True)

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        audit={
            "card": CARD,
            "identity_entities": [
                e.id for e in rec.entities if e.kind in ("cross_mark", "check_mark")
            ],
            "pitch": p,
            "slots": lay["slots"],
            "booklet": lay["booklet"],
            "match": k_match,
            "move_start": m0,
            "unstaged": ["ghost previews", "card tints", "tray rule"],
            "hdri": "art_studio_2k.hdr",
        },
        state_key=state_key,
    )
