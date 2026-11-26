"""O-3 training design (new, no eval design): printed game tiles on a games-café table.

Concept selection (plan 6.3; the source moves every symbol at once, on straight lines and at
constant speed, to the slot its label names, so in almost every clip two symbols cross):

1. **Word-game tiles lying flat on a felt play mat (chosen).** Two-layer resin tiles (ivory
   face over a green back) with the symbol inlaid in enamel and its position number printed
   below it, the way a word-game tile carries a letter and a small number. A tile is
   supported by the mat, slides on it (an arranged demonstration: no hand is shown), stops
   flat at its slot, and a thin tile that meets another rides up over it - something real
   tiles do when pushed together. The label travels with its tile, as in the source.
2. **The same tiles standing in a two-tier wooden tile rack (the seed concept).** Rejected:
   a rack groove holds tiles in single file, so tiles cannot pass each other in it, and the
   six- to eight-tile clips move tiles diagonally between the tiers, which needs a tile
   lifted out, carried through the air and dropped into the other groove with nothing
   holding it.
3. **Lettered pucks on an air-hockey table / floating bath letters in a tray.** Rejected:
   pucks collide and rebound instead of passing, and floating letters drift; neither stops
   exactly on a slot, and neither carries a printed label under its symbol.

Separation rule: the Out-of-Domain symbol-edit designs are wooden shape-sorter pieces with
knobs on a workshop bench, top-down (O-5), iced shortbread on a bakery counter (O-58/59/60)
and climbing holds on a gym wall (O-61). This design shares neither environment (games
table, green baize mat) nor object kit (flat printed resin tiles). Its sibling O-4 is a
split-flap display standing on a lobby sideboard, seen from the front.

Construction (world units, 1 canvas px = ``S``; canvas x right, y down -> world X, -Y):

* tile ``TILE_W`` x ``TILE_D`` x ``TILE_T``: ivory face layer over a green back layer,
  rounded corners and bevelled edges; the symbol is an enamel inlay at ``SYM`` world units
  per source px (the source's 120 px symbol is 0.74 units), letters and digits in white on
  it, the position number in navy ink ``LABEL_DY`` below the symbol centre (source: 89 px);
* tile width 0.94 leaves 12 canvas px between the two closest slots of the clips (5 in a
  row, slots 106 px apart, where the source's own symbols overlap by 14 px);
* walnut table, green baize mat, and outside the task envelope a wooden tile rack holding
  face-down tiles, a drawstring tile bag, a sand timer, a score pad with pencil and an
  espresso cup;
* Standard view at ``EXPOSURE_EV`` with matte enamel (G-5 / G-131 lessons), HDRI kept low
  and one large softbox centred over the mat; fixed perspective camera (70 mm, 60 deg
  elevation, 4 deg azimuth) framing every slot of both layouts.

Motion: the record's straight paths replayed frame by frame (positions are never changed).
Where two tile footprints overlap, the tile the source draws later rides over the other:
a smoothstep lift to ``TILE_T + LIFT_CLEAR`` above the lower tile's own lift, ramped over
``LIFT_RAMP`` frames either side of the overlap but only while the tiles move (no tile
rises before it starts or hangs after it stops), the eval G-24 / G-25 remedy. In
``paths_cross`` clips (9,864 of 10,000) this is the only deviation from the source. Over all
10,000 clips the tallest momentary pile is two tiles (one riding on another) on 6,071 clips,
three on 3,028, four on 673 and five to seven on 92; 136 clips have no crossing. No clip has
tiles overlapping at rest, so none is refused (the design raises if one did).

Probe fixes: o3-probe2 had the score pad touching a near-row tile and paints at ~0.78 of
albedo (pad and cup moved to the frame corners, softbox ``SOFTBOX_W``); o3-probe3 lost the
sand timer off the right edge and showed only a sliver of the cup (top-band props respaced,
cup moved in).

Prompt: the v8 text with the moving noun mapped to tiles and the setting named in the first
sentence (``prompt_rules``); counts, rule, labels and layout words are unchanged.
"""

from __future__ import annotations

import math

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-3"
VERSION = "o3-v2"
S = 0.01  # world units per canvas px
TILE_W, TILE_D, TILE_T = 0.94, 1.36, 0.16
FACE_T = 0.10  # ivory face layer; the rest of the thickness is the green back
TILE_OFF = -0.24  # tile centre relative to the symbol centre (towards its label, -Y)
TILE_R = 0.12  # corner radius
SYM = 0.0062  # world units per source px of the printed symbol (120 px -> 0.744)
GLYPH_SIZE = 0.50  # Blender text size of the white letter / digit
LABEL_SIZE = 0.58  # Blender text size of the position number (digit ~0.42 tall)
LABEL_DY = -0.64  # label centre relative to the symbol centre
INLAY_H = 0.006
MAT_Z = 0.03  # top of the baize mat; tiles rest on it
LIFT_CLEAR = 0.012
LIFT_RAMP = 3
EXPOSURE_EV = -1.0
SOFTBOX_W = 3400.0  # o3-probe2 at 2600: paints at ~0.78 of albedo, ivory 170
PAINT_ROUGHNESS = 0.7
CAMERA = {"lens": 70.0, "elevation": 60.0, "azimuth": 4.0, "distance": 21.0}
TARGET = (0.0, -0.2, 0.0)
IVORY = (236, 228, 206)
BACK = (36, 92, 70)
WHITE = (246, 246, 240)
NAVY = (22, 30, 128)
TYPE_NOUN = {
    "letters": ("letter symbols", "letter tiles"),
    "numbers": ("number symbols", "number tiles"),
    "shapes": ("geometric shapes", "shape tiles"),
    "colors": ("colored squares", "colored-square tiles"),
    "mixed": ("mixed symbols", "mixed symbol tiles"),
}


def prompt_rules(rec: TaskRecord) -> list[tuple[str, str]]:
    """Vocabulary rules for this record's v8 template (all must match)."""
    old, new = TYPE_NOUN[rec.scene["symbol_type"]]
    two_rows = rec.scene["rows"] == 2
    rules = [
        (f" {old} arranged", f" {new} lying on a games table, arranged"),
        ("identify each symbol's current position", "identify each tile's current position"),
        (
            "then move the symbol to that target position" if two_rows
            else "then move the symbol horizontally to that target position",
            "then move the tile to that target position" if two_rows
            else "then move the tile horizontally to that target position",
        ),
        ("Animate each symbol moving smoothly", "Animate each tile moving smoothly"),
        ("ensuring all symbols reach", "ensuring all tiles reach"),
    ]  # fmt: skip
    return rules


def world_xy(x: float, y: float) -> tuple[float, float]:
    """Canvas point -> world XY."""
    return ((x - 512.0) * S, (512.0 - y) * S)


def symbols(rec: TaskRecord) -> list:
    """The task entities (one per tile), in source draw order."""
    return [e for e in rec.entities if e.kind == "symbol"]


def overlap_frames(rec: TaskRecord) -> dict[tuple[int, int], list[int]]:
    """Frames on which the footprints of tiles i < j overlap (axis-aligned, same offset)."""
    obs = symbols(rec)
    out: dict[tuple[int, int], list[int]] = {}
    for i, a in enumerate(obs):
        for j in range(i + 1, len(obs)):
            b = obs[j]
            fs = [
                f
                for f in range(rec.frames)
                if abs(a.track[f]["x"] - b.track[f]["x"]) * S < TILE_W
                and abs(a.track[f]["y"] - b.track[f]["y"]) * S < TILE_D
            ]
            if fs:
                out[(i, j)] = fs
    return out


def moving_window(rec: TaskRecord) -> tuple[int, int]:
    """First and last frame on which a tile is away from its rest position."""
    ev = {e["type"]: int(e["frame"]) for e in rec.events}
    return ev["move_start"] + 1, ev["move_end"] - 1


def lift_plan(rec: TaskRecord) -> list[list[float]]:
    """Per tile, per frame lift (world units); raises if tiles overlap at rest.

    The ramp runs only while the tiles move: a tile never rises before it starts or hangs in
    the air after it stops. Where an overlap begins on the first moving frame (or ends on the
    last) the tile steps up onto (or drops off) the other within one frame.
    """
    obs = symbols(rec)
    lift = [[0.0] * rec.frames for _ in obs]
    lo, hi = moving_window(rec)
    for (i, j), fs in sorted(overlap_frames(rec).items(), key=lambda kv: kv[0][1]):
        if min(fs) < lo or max(fs) > hi:
            raise ValueError(f"tiles {i} and {j} overlap at rest")
        for f in range(lo, hi + 1):
            d = min(abs(f - g) for g in fs)
            s = max(0.0, 1.0 - d / LIFT_RAMP)
            h = (lift[i][f] + TILE_T + LIFT_CLEAR) * s * s * (3 - 2 * s)
            lift[j][f] = round(max(lift[j][f], h), 4)
    return lift


def rounded_rect(w: float, d: float, r: float, cy: float, n: int = 6) -> list[tuple]:
    """Counter-clockwise rounded rectangle centred at (0, cy)."""
    pts = []
    for cx0, cy0, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90),
                         (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):  # fmt: skip
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx0 + r * math.cos(a), cy + cy0 + r * math.sin(a)))
    return pts


def symbol_outline(e) -> list[tuple[float, float]]:  # noqa: ANN001
    """The entity's source outline in tile-local world units (counter-clockwise)."""
    g, p = e.geom.type, e.geom.params
    if g == "circle":
        r = p["r"] * SYM
        pts = [(r * math.cos(2 * math.pi * k / 48), r * math.sin(2 * math.pi * k / 48))
               for k in range(48)]  # fmt: skip
    elif g == "rect":
        w, h = p["w"] * SYM / 2, p["h"] * SYM / 2
        pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
    else:
        pts = [(x * SYM, -y * SYM) for x, y in p["points"]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def paint(name: str, rgb, rough: float = PAINT_ROUGHNESS):  # noqa: ANN001, ANN201
    """A matte enamel (no specular layer), one material per colour."""
    import render_designs as b

    m = b.mat(f"{name} {tuple(int(v) for v in rgb)}", tuple(int(v) for v in rgb), rough)
    m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
    return m


def bevelled(ob, width: float = 0.02):  # noqa: ANN001, ANN201
    """Rounded manufactured edges."""
    mod = ob.modifiers.new("Moulded edge", "BEVEL")
    mod.width, mod.segments = width, 3
    ob.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return ob


def text_flat(name: str, body: str, loc, size: float, material, parent):  # noqa: ANN001, ANN201
    """Flat printed text (default font, no stencil offset: O-47 lesson)."""
    import render_designs as b

    ob = b.text(name, body, loc, size, material, parent)
    ob.data.offset = 0.0
    return ob


def tile(e, m: dict):  # noqa: ANN001, ANN201
    """One game tile for symbol entity ``e``; returns (root, inlay)."""
    import kits as K
    import render_designs as b

    root = b.root(f"Game tile {e.id}")
    body = rounded_rect(TILE_W, TILE_D, TILE_R, TILE_OFF)
    bevelled(K.prism("Tile green back", body, 0.0, TILE_T - FACE_T, m["back"], root), 0.015)
    bevelled(K.prism("Tile ivory face", body, TILE_T - FACE_T, TILE_T, m["ivory"], root), 0.02)
    inlay = K.prism(
        "Enamel symbol inlay", symbol_outline(e), TILE_T, TILE_T + INLAY_H,
        paint("Symbol enamel", e.color), root,
    )  # fmt: skip
    char = e.attrs.get("char")
    if char:
        text_flat("Printed tile letter", char, (0.0, -0.02, TILE_T + INLAY_H + 0.001),
                  GLYPH_SIZE, m["white"], root)  # fmt: skip
    text_flat("Printed position number", str(e.attrs["label"]),
              (0.0, LABEL_DY, TILE_T + 0.001), LABEL_SIZE, m["navy"], root)  # fmt: skip
    return root, inlay


def tile_rack(m: dict, loc, yaw: float, n: int = 7) -> None:  # noqa: ANN001
    """A wooden word-game rack holding face-down tiles (backs towards the camera)."""
    import render_designs as b

    root = b.root("Wooden tile rack", loc)
    root.rotation_euler.z = yaw
    length = n * (TILE_W + 0.08) + 0.4
    b.box("Rack base", (0, 0, 0.12), (length, 1.25, 0.24), m["rack"], root, bevel=0.04)
    back = b.box("Rack sloped back", (0, 0.36, 0.55), (length, 0.24, 0.85), m["rack"], root,
                 bevel=0.04)  # fmt: skip
    back.rotation_euler.x = math.radians(-14)
    b.box("Rack front lip", (0, -0.52, 0.3), (length, 0.16, 0.14), m["rack"], root, bevel=0.03)
    for k in range(n):
        x = (k - (n - 1) / 2) * (TILE_W + 0.08)
        t = b.root("Face-down tile", (x, 0.02, 0.24), root)
        t.rotation_euler.x = math.radians(-14)  # leaning back against the rest
        b.box("Standing tile back", (0, 0, 0.62), (TILE_W, TILE_T - FACE_T, 1.2), m["back"], t,
              bevel=0.015)  # fmt: skip
        b.box("Standing tile face", (0, (TILE_T) / 2, 0.62), (TILE_W, FACE_T, 1.2), m["ivory"], t,
              bevel=0.015)  # fmt: skip


def tile_bag(m: dict, loc) -> None:  # noqa: ANN001
    """A drawstring cloth bag for the tiles, slumped on the table."""
    import render_designs as b

    root = b.root("Drawstring tile bag", loc)
    b.sphere("Bag body", (0, 0, 0.9), 1.5, m["cloth"], root, (1.0, 0.85, 0.62))
    b.sphere("Gathered neck", (0.1, 0.25, 1.75), 0.55, m["cloth"], root, (1.0, 1.0, 0.7))
    b.torus("Neck tie", (0.1, 0.25, 1.62), 0.42, 0.05, m["cord"], root)
    b.tube("Drawstring cord", [(0.5, 0.0, 1.62), (1.3, -0.6, 0.9), (1.7, -1.2, 0.08),
                               (2.4, -1.5, 0.06)], 0.045, m["cord"], root)  # fmt: skip
    b.sphere("Cord toggle", (2.45, -1.5, 0.1), 0.12, m["rack"], root, (1.0, 1.0, 1.4))


def sand_timer(m: dict, loc) -> None:  # noqa: ANN001
    """A one-minute sand timer: turned wooden caps, three posts, glass bulbs, sand."""
    import render_designs as b

    root = b.root("Sand timer", loc)
    for z in (0.08, 2.92):
        b.cyl("Turned cap", (0, 0, z), 0.75, 0.16, m["rack"], root)
    for k in range(3):
        a = 2 * math.pi * k / 3
        b.cyl("Timer post", (0.6 * math.cos(a), 0.6 * math.sin(a), 1.5), 0.06, 2.7, m["rack"],
              root)  # fmt: skip
    glass = [(0.16, 0.0), (0.5, 0.1), (0.62, 0.4), (0.5, 0.9), (0.18, 1.25), (0.08, 1.42),
             (0.18, 1.59), (0.5, 1.94), (0.62, 2.44), (0.5, 2.74), (0.16, 2.84)]
    b.lathe("Timer glass", [(z, r) for r, z in glass], m["glass"], root, (0, 0, 0.16))
    b.lathe("Timer sand", [(0.0, 0.42), (0.0, 0.5), (0.25, 0.48), (0.45, 0.14), (0.55, 0.02)],
            m["sand"], root, (0, 0, 0.18))  # fmt: skip


def score_pad(m: dict, loc, yaw: float) -> None:  # noqa: ANN001
    """A ruled score pad with a pencil (lines only, no numbers)."""
    import render_designs as b

    root = b.root("Score pad", loc)
    root.rotation_euler.z = yaw
    b.box("Pad backing", (0, 0, 0.04), (3.6, 4.8, 0.08), m["card"], root, bevel=0.01)
    b.box("Pad paper", (0, -0.05, 0.11), (3.5, 4.6, 0.06), m["paperwhite"], root, bevel=0.005)
    for k in range(9):
        b.box("Ruled line", (0, 1.6 - k * 0.42, 0.142), (3.1, 0.025, 0.002), m["rule"], root,
              bevel=0)  # fmt: skip
    b.box("Pad binding", (0, 2.35, 0.13), (3.6, 0.22, 0.12), m["binding"], root, bevel=0.02)
    p = b.root("Pencil", (2.4, -0.4, 0.14), root)
    p.rotation_euler.z = math.radians(80)
    b.cyl("Pencil body", (0, 0, 0), 0.09, 3.2, m["pencil"], p, axis="X", vertices=6)
    b.cyl("Pencil ferrule", (1.65, 0, 0), 0.095, 0.18, m["steel"], p, axis="X")
    b.cyl("Pencil eraser", (1.84, 0, 0), 0.09, 0.2, m["eraser"], p, axis="X")


def materials() -> dict:
    """Scene materials (the stage palette plus the tile set's own)."""
    import render_designs as b
    import stage as st
    import v2_assets as a

    m = st.mats()
    m.update(
        ivory=a.surface("Ivory tile resin", IVORY, 0.32, 160, 0.02),
        back=paint("Green tile back", BACK, 0.45),
        white=paint("White tile print", WHITE, 0.6),
        navy=paint("Navy position print", NAVY, 0.6),
        baize=a.surface("Green baize", (40, 88, 58), 0.96, 260, 0.06),
        rack=a.wood("Beech rack", (176, 128, 80)),
        cloth=a.surface("Navy velvet bag", (52, 40, 86), 0.92, 120, 0.08),
        cord=b.mat("Gold cord", (196, 160, 82), 0.5),
        glass=b.mat("Timer glass", (230, 236, 238), 0.06, transmission=0.9),
        sand=b.mat("Timer sand", (214, 186, 132), 0.9),
        card=b.mat("Pad backing card", (120, 100, 78), 0.85),
        rule=b.mat("Pad ruled line", (130, 160, 190), 0.8),
        binding=b.mat("Pad binding", (60, 60, 66), 0.6),
        pencil=b.mat("Pencil lacquer", (214, 168, 40), 0.4),
        eraser=b.mat("Pencil eraser", (214, 120, 120), 0.8),
    )
    return m


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import v2_assets as a

    rng = ctx.rng("o3")
    m = materials()
    lift = lift_plan(rec)
    obs = symbols(rec)
    # Table, baize and props (fixed; the task envelope is |X| <= 4.45, -3.2 <= Y <= 2.8).
    b.box("Walnut games table", (0, 1.0, -0.3), (26, 22, 0.6), m["walnut"], bevel=0.05)
    b.box("Baize play mat", (0, -0.2, MAT_Z / 2), (11.2, 7.6, MAT_Z), m["baize"], bevel=0.01)
    # o3-probe2: pad and cup were touching near-row tiles; o3-probe3: the sand timer was out
    # of frame and only a sliver of the cup showed.
    tile_rack(m, (-3.0, 4.8, 0.0), math.radians(3))
    tile_bag(m, (2.6, 5.5, 0.0))  # cord ends at (5.0, 4.0), clear of the timer
    sand_timer(m, (5.6, 5.4, 0.0))
    score_pad(m, (-4.6, -6.3, 0.0), math.radians(-9))
    a.cup((5.1, -5.1, 0.0), scale=4.2)
    # Tiles.
    roots, inlays, anchors = {}, {}, {}
    for i, e in enumerate(obs):
        root, inlay = tile(e, m)
        for f, s in enumerate(e.track):
            x, y = world_xy(s["x"], s["y"])
            root.location = (x, y, MAT_Z + lift[i][f])
            root.keyframe_insert("location", frame=f + 1)
        for fc in root.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
        roots[e.id], inlays[e.id] = [root], [inlay]

        def anchor(f: int, e=e, i=i) -> tuple[float, float, float]:
            x, y = world_xy(e.track[f]["x"], e.track[f]["y"])
            return (x, y, MAT_Z + TILE_T + INLAY_H + lift[i][f])

        anchors[e.id] = anchor
    # Light and camera.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.45, 0.1))
    for name in ("Large window", "Soft fill"):
        light = bpy.data.objects.get(name)
        if light is not None:
            bpy.data.objects.remove(light, do_unlink=True)
    dat = bpy.data.lights.new("Table softbox", "AREA")
    dat.shape, dat.size, dat.size_y = "RECTANGLE", 16.0, 13.0
    dat.energy = jitter(rng, SOFTBOX_W, 0.08)
    dat.color = (1.0, 0.97, 0.92)
    box = bpy.data.objects.new("Table softbox", dat)
    bpy.context.collection.objects.link(box)
    box.location = (0.0, -0.2, 13.0)
    c = CAMERA
    el, az = math.radians(c["elevation"]), math.radians(c["azimuth"])
    loc = (
        TARGET[0] + c["distance"] * math.sin(az) * math.cos(el),
        TARGET[1] - c["distance"] * math.cos(az) * math.cos(el),
        TARGET[2] + c["distance"] * math.sin(el),
    )
    cam = b.camera(loc, TARGET, c["lens"])
    cam.data.clip_end = 200
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV

    def key(f: int) -> str:
        return repr([(e.track[f]["x"], e.track[f]["y"], lift[i][f]) for i, e in enumerate(obs)])

    return Built(
        camera=cam,
        entity_objects=roots,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, prompt_rules(rec)),
        audit={
            "identity_entities": [e.id for e in obs],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "lifted": {obs[i].id: round(max(v), 3) for i, v in enumerate(lift) if any(v)},
            "symbol_type": rec.scene["symbol_type"],
        },
        state_key=key,
        identity_objects=inlays,
    )
