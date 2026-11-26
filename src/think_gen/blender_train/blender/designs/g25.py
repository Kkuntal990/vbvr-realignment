"""G-25 training design: the eval "Tool rotation and shadow-board placement" (card ``G-25-S1``).

Transferred unchanged: the eval builder ``review_dynamics.tools_scene`` (maple workbench,
dark rubber mechanic's mat, real hand tools with a coloured handle in each object's colour,
yellow dashed destination outlines following each tool's own silhouette at its final pose,
top-down orthographic camera fitted to the start and end points at fill 0.9) run through
:mod:`.review`. ``P["objects"]`` is synthesised from the record: per-frame path and angle
from the parameters' timing (rotate frames 8-19, slide 20-39), never tracked.

Deviations from the eval card, each for a stated reason:

* **Tool kind follows the shape class** (``KIND``), not the object index (``i % 3``). The eval
  open flag on bench 00003 (``render_attribute_mismatch``): four different source shapes
  rendered as two hammers that differed only in size, so the outline-to-tool pairing that
  the shapes carry in the source was lost; 1,834 of 10,000 clips have 4-5 objects. Five
  shapes need five kinds, so two tools are added in the eval tool idiom (painted grip,
  satin-steel working end): combination pliers (circle) and a putty knife (diamond). Where
  the source repeats a shape (4,057 clips) the tools repeat too, as the source does.
* **Parameter tracks, not tracker tracks.** The builder's G-25 branch (hold every frame
  before the first > 45 px move at the position one frame before it) existed to remove
  raster bounding-box drift from tracked paths; on exact paths it would teleport each tool
  up to 45 px at frame 0. It is bypassed by passing ``P["family"] = FAMILY_TAG``. The
  eval flags on bench 00001/00002/00003/00004 (tools still turning during the slide) came
  from tracked angles and do not occur: rotation ends on frame 19, the slide starts on 20.
* **No pairing text** (``outline_only_destinations``, the owner's ruling of 2026-09-24 for
  the sibling G-24 on this same builder): the DESTINATION n captions and start numbers
  paired each tool with its outline, a cue the source does not give (it pairs them by
  shape only), and the wrench's forged "12" stamp goes with them.
* **Size floor.** Tool length is the eval's ``0.83 x`` the shape's smallest bounding-box
  side at its start angle; at the eval framing the smallest tools would span 21 px at
  512^2 (verifier floor 24; 5 % of clips under 31 px). Every tool in a clip gets the same
  offset ``eff' = eff + max(0, MIN_EFF - min(eff))`` (the G-131 rule: order and equal sizes
  survive), giving at least ~29 px.
* **Lift over, not through.** In 3,144 clips two tools in one row swap order while sliding
  (the source draws one shape over the other); rigid tools cannot pass through each other.
  The eval's own G-24 remedy (``tools_scene`` ``occlusion`` block, smoothstep lift just
  clear of the lower tool while the footprints overlap, x/y unchanged) is applied to every
  overlapping pair, the tool the source draws on top (later object) going over. A pair
  that still overlaps on the last frame stays stacked (the upper tool rests on the lower);
  a pair overlapping on frame 0 is refused.

* **Standard view, -2.0 EV, matte enamel handles** (as O-12 / G-131). Under the runtime's
  AgX the painted handles washed out to pastels (probe g25-probe1: orange, pink and red
  handles all rendered ~(240, 190, 185), 9-22 RGB apart, 6 of 8 clips failed colour
  identity). Under Standard at -1.0 EV (g25-probe2) display was still ~2x the albedo in
  linear light plus a grey sheen from the handle's specular layer, so bright channels
  clipped ((255, 255, 80) and (255, 200, 80) rendered 11 apart; 3 of 8 failed). -2.0 EV and
  the G-131 enamel (roughness 0.65, no specular) bring display to about the albedo. The
  mat and bench read darker than the eval's AgX frames.

Prompt: the v8 text is constant over all 10,000 clips; :data:`PROMPT_RULES` swaps
"objects" for the tools, as the r2 eval prompt did. No nuisance variation yet.
"""

from __future__ import annotations

import json
import math

from think_gen.blender_train.record import TaskRecord

FAMILY = "G-25"
VERSION = "g25-v1"
CARD = "G-25-S1"
FAMILY_TAG = "G-25/parameter-tracks"  # not "G-25": skips the builder's tracker-drift hold
S = 12 / 1024  # world units per canvas px (review_objects.S)
TOOL_SCALE = 0.83  # builder: size = min(bbox w, h) * S * 0.83
MIN_EFF = 90.0  # canvas px, smallest bbox side after the per-clip offset
LIFT_CLEAR = 0.04  # builder G-24 lift clearance
LIFT_RAMP = 4  # frames either side of the overlap (builder)
ROOT_Z = 0.05
VIEW_TRANSFORM = "Standard"  # overrides the runtime's AgX (see docstring)
EXPOSURE_EV = -2.0
ENAMEL_ROUGHNESS = 0.65  # painted handles: matte, no specular layer (G-131)
ENAMEL_SPECULAR = 0.0
KIND = {"triangle": 0, "square": 1, "hexagon": 2, "circle": 3, "diamond": 4}
KIND_NAME = ["hammer", "screwdriver", "wrench", "pliers", "putty knife"]
# Unscaled (bottom, top) z per kind: the builder's TOOL_Z for 0-2, measured from the
# constructions below for 3-4.
TOOL_Z = {0: (0.01, 0.296), 1: (-0.005, 0.216), 2: (0.03, 0.20), 3: (0.03, 0.17), 4: (0.015, 0.165)}
PAINTED = (
    "Hammer wood handle", "Screwdriver molded grip", "Wrench colored grip",
    "Pliers dipped grip", "Putty knife colored handle",
)  # fmt: skip
PROMPT_RULES = [
    ("The scene shows objects on the left side",
     "The scene shows hand tools on the left side of a workshop mat"),
    ("For each object", "For each tool"),
]  # fmt: skip


def _rect(x0: float, x1: float, y0: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# Convex parts of each tool's footprint in unit tool coordinates (length 1 along +y), from
# the builder's boxes (0-2) and the constructions below (3-4). Used for overlap planning.
PARTS = {
    0: [_rect(-0.10, 0.10, -0.5, 0.3), _rect(-0.37, 0.37, 0.265, 0.475),
        _rect(0.34, 0.42, 0.245, 0.495)],
    1: [_rect(-0.135, 0.135, -0.51, -0.07), _rect(-0.037, 0.037, -0.07, 0.47),
        _rect(-0.06, 0.06, 0.42, 0.52)],
    2: [_rect(-0.10, 0.10, -0.5, 0.37),
        [(-0.25, 0.31), (-0.10, 0.24), (-0.10, 0.49), (-0.25, 0.49)],
        [(0.10, 0.24), (0.25, 0.31), (0.25, 0.49), (0.10, 0.49)]],
    3: [[(-0.17, -0.5), (-0.06, -0.5), (-0.03, 0.02), (-0.09, 0.02)],
        [(0.06, -0.5), (0.17, -0.5), (0.09, 0.02), (0.03, 0.02)],
        [(-0.10, 0.0), (0.10, 0.0), (0.10, 0.18), (0.04, 0.5), (-0.04, 0.5), (-0.10, 0.18)]],
    4: [_rect(-0.10, 0.10, -0.5, -0.04),
        [(-0.15, -0.04), (0.15, -0.04), (0.24, 0.5), (-0.24, 0.5)]],
}  # fmt: skip
SHAPE_POLY = {"triangle": (3, 90.0, 1.0), "square": (4, 45.0, math.sqrt(2.0)),
              "diamond": (4, 45.0, 1.0), "hexagon": (6, 30.0, 1.0)}  # fmt: skip


def _objects(rec: TaskRecord) -> list:
    return [e for e in rec.entities if e.kind == "spinning_object"]


def eff_of(e) -> float:  # noqa: ANN001
    """Smallest side of the shape's axis-aligned box at its start angle (canvas px)."""
    s, shape = e.attrs["size"], e.attrs["shape"]
    if shape == "circle":
        return 2.0 * s
    n, off, k = SHAPE_POLY[shape]
    a = -e.attrs["start_angle"]  # clockwise on screen
    pts = [(k * s * math.cos(math.radians(off + a + 360 * i / n)),
            k * s * math.sin(math.radians(off + a + 360 * i / n))) for i in range(n)]  # fmt: skip
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(max(xs) - min(xs), max(ys) - min(ys))


def tool_sizes(rec: TaskRecord) -> list[float]:
    """Tool length (world units) per object after the per-clip size floor."""
    effs = [eff_of(e) for e in _objects(rec)]
    add = max(0.0, MIN_EFF - min(effs))
    return [(v + add) * S * TOOL_SCALE for v in effs]


def world_xy(x: float, y: float) -> tuple[float, float]:
    """Canvas point -> world xy (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def turn(e, f: int) -> float:  # noqa: ANN001
    """World z rotation (radians) of the tool on frame ``f``: the builder's ``-(a - a0)``."""
    return math.radians(e.track[f]["angle"] - e.track[0]["angle"])


def footprint(e, size: float, f: int) -> list[list[tuple[float, float]]]:  # noqa: ANN001
    """World-space convex parts of the tool of entity ``e`` on frame ``f``."""
    X, Y = world_xy(e.track[f]["x"], e.track[f]["y"])
    r = turn(e, f)
    c, s = math.cos(r), math.sin(r)
    return [
        [(X + size * (px * c - py * s), Y + size * (px * s + py * c)) for px, py in part]
        for part in PARTS[KIND[e.attrs["shape"]]]
    ]


def _separated(p: list, q: list) -> bool:
    for poly in (p, q):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            a = [nx * x + ny * y for x, y in p]
            b = [nx * x + ny * y for x, y in q]
            if max(a) < min(b) or max(b) < min(a):
                return True
    return False


def overlap_frames(rec: TaskRecord, sizes: list[float]) -> dict[tuple[int, int], list[int]]:
    """Frames on which the footprints of tools i < j overlap."""
    obs = _objects(rec)
    out: dict[tuple[int, int], list[int]] = {}
    for i, a in enumerate(obs):
        for j in range(i + 1, len(obs)):
            b = obs[j]
            if abs(a.track[0]["y"] - b.track[0]["y"]) * S > 0.75 * (sizes[i] + sizes[j]):
                continue
            fs = [
                f
                for f in range(rec.frames)
                if any(
                    not _separated(p, q)
                    for p in footprint(a, sizes[i], f)
                    for q in footprint(b, sizes[j], f)
                )
            ]
            if fs:
                out[(i, j)] = fs
    return out


def lift_plan(rec: TaskRecord, sizes: list[float]) -> list[list[float]]:
    """Per tool, per frame z lift (world units). Raises if two tools overlap on frame 0."""
    obs = _objects(rec)
    kinds = [KIND[e.attrs["shape"]] for e in obs]
    lift = [[0.0] * rec.frames for _ in obs]
    for (i, j), fs in sorted(overlap_frames(rec, sizes).items(), key=lambda kv: kv[0][1]):
        if 0 in fs:
            raise ValueError(f"tools {i} and {j} overlap on frame 0")
        height = sizes[i] * TOOL_Z[kinds[i]][1] - sizes[j] * TOOL_Z[kinds[j]][0] + LIFT_CLEAR
        last = rec.frames - 1
        for f in range(rec.frames):
            d = min(abs(f - g) for g in fs)
            s = 1.0 if (last in fs and f >= max(fs)) else max(0.0, 1 - d / LIFT_RAMP)
            # Stacking: j clears i at i's own lift on that frame.
            h = (lift[i][f] + height) * s * s * (3 - 2 * s)
            lift[j][f] = round(max(lift[j][f], h), 4)
    return lift


def eval_input(rec: TaskRecord, sizes: list[float]) -> dict:
    """The eval builder's ``P`` for this record."""
    objects = []
    for e, size in zip(_objects(rec), sizes):
        eff = size / (S * TOOL_SCALE)
        x0, y0 = e.track[0]["x"], e.track[0]["y"]
        objects.append(
            {
                "bbox": [x0 - eff / 2, y0 - eff / 2, eff, eff],
                "center": [x0, y0],
                "rgb": list(e.color),
                "shape": e.attrs["shape"],
                # Builder angle convention: source angle (clockwise), radians.
                "angles": [math.radians(-s["angle"]) for s in e.track],
                "path": [[s["x"], s["y"]] for s in e.track],
            }
        )
    return {
        "family": FAMILY_TAG,
        "sample": rec.clip_id,
        "width": 1024,
        "height": 1024,
        "fps": rec.fps,
        "frames": rec.frames,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": objects,
        "view_transform": VIEW_TRANSFORM,
    }


def _extra_tool(root, kind: int, rgb, m) -> list[tuple[float, float]]:  # noqa: ANN001
    """Pliers (3) and putty knife (4), in the eval tool idiom; returns the unit outline."""
    import kits as K
    import render_designs as b
    import stage as st

    paint = st.tint("Tool handle", rgb, 0.45, noise=0.03)
    if kind == 3:
        left = [(-0.17, -0.5), (-0.06, -0.5), (-0.03, 0.02), (-0.09, 0.02)]
        for name, pts in (("left", left), ("right", [(-x, y) for x, y in reversed(left)])):
            K.prism(f"Pliers dipped grip {name}", pts, 0.03, 0.13, paint, root)
        jaw = [(-0.10, 0.0), (0.10, 0.0), (0.10, 0.18), (0.04, 0.5), (-0.04, 0.5), (-0.10, 0.18)]
        K.prism("Pliers forged steel jaws", jaw, 0.04, 0.15, m["steel"], root)
        b.cyl("Pliers pivot rivet", (0, 0.10, 0.155), 0.05, 0.03, m["black"], root)
        b.box("Pliers jaw serration", (0, 0.36, 0.152), (0.014, 0.24, 0.004), m["black"], root)
        return [(-0.17, -0.5), (-0.06, -0.5), (-0.03, -0.02), (0.03, -0.02), (0.06, -0.5),
                (0.17, -0.5), (0.10, 0.0), (0.10, 0.18), (0.04, 0.5), (-0.04, 0.5),
                (-0.10, 0.18), (-0.10, 0.0)]  # fmt: skip
    b.box("Putty knife colored handle", (0, -0.27, 0.09), (0.20, 0.46, 0.15), paint, root,
          bevel=0.05)  # fmt: skip
    b.box("Putty knife steel ferrule", (0, -0.03, 0.075), (0.17, 0.07, 0.10), m["steel"], root,
          bevel=0.01)  # fmt: skip
    K.prism("Putty knife flexible blade", [(-0.15, 0.0), (0.15, 0.0), (0.24, 0.5), (-0.24, 0.5)],
            0.015, 0.03, m["steel"], root)  # fmt: skip
    for x in (-0.05, 0.05):
        b.cyl("Ferrule rivet", (x, -0.03, 0.128), 0.018, 0.01, m["black"], root)
    return [(-0.10, -0.5), (0.10, -0.5), (0.10, -0.06), (0.15, 0.0), (0.24, 0.5), (-0.24, 0.5),
            (-0.15, 0.0), (-0.10, -0.06)]  # fmt: skip


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201 - DesignContext -> Built (bpy-only)
    """Build the scene for one record."""
    import bpy
    import review_dynamics as rd

    from think_gen.blender_train.blender.common import Built, phrase_map
    from think_gen.blender_train.blender.designs import review

    obs = _objects(rec)
    sizes = tool_sizes(rec)
    lift = lift_plan(rec, sizes)
    kinds = [KIND[e.attrs["shape"]] for e in obs]
    P = eval_input(rec, sizes)
    original_tool, original_options = rd.tool, rd.card_options

    def tool(root, size, rgb, kind, m, stamp=True):  # noqa: ANN001, ANN202
        i = int(root.name.split()[3].split(".")[0])  # "Real hand tool <i>"
        k = kinds[i]
        if k < 3:
            return original_tool(root, size, rgb, k, m, stamp=stamp)
        pts = _extra_tool(root, k, rgb, m)
        root.scale = (size, size, size)
        return [(x * size, y * size) for x, y in pts]

    rd.tool = tool
    rd.card_options = lambda api: {"outline_only_destinations": True}
    try:
        cam, audit = review.build(P, review.card(CARD))
    finally:
        rd.tool, rd.card_options = original_tool, original_options
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    for mat in bpy.data.materials:
        if mat.name.startswith("Tool handle ") and mat.use_nodes:
            bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Roughness"].default_value = ENAMEL_ROUGHNESS
            bsdf.inputs["Specular IOR Level"].default_value = ENAMEL_SPECULAR
    roots = [bpy.data.objects[f"Real hand tool {i}"] for i in range(len(obs))]
    for i, root in enumerate(roots):
        if any(lift[i]):
            for f, q in enumerate(P["objects"][i]["path"]):
                root.location = (*world_xy(*q), ROOT_Z + lift[i][f])
                root.keyframe_insert("location", frame=f + 1)
            for fc in root.animation_data.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.context.view_layer.update()
    for tool_audit, k in zip(audit.get("tools", []), kinds):
        tool_audit["tool"] = KIND_NAME[k]
    ids = [e.id for e in obs]
    identity = {
        eid: [o for o in r.children_recursive if o.name.startswith(PAINTED)]
        for eid, r in zip(ids, roots)
    }
    for eid, parts in identity.items():
        if not parts:
            raise RuntimeError(f"{eid}: tool has no painted part")

    def anchor(e, size: float):  # noqa: ANN001, ANN202
        k = KIND[e.attrs["shape"]]
        z_top = ROOT_Z + size * TOOL_Z[k][1]

        def at(f: int) -> tuple[float, float, float]:
            x, y = world_xy(e.track[f]["x"], e.track[f]["y"])
            return (x, y, z_top + lift[obs.index(e)][f])

        return at

    def state_key(f: int) -> str:
        return json.dumps(
            [[e.track[f]["x"], e.track[f]["angle"], lift[i][f]] for i, e in enumerate(obs)]
        )

    return Built(
        camera=cam,
        entity_objects={eid: [r] for eid, r in zip(ids, roots)},
        anchors={e.id: anchor(e, size) for e, size in zip(obs, sizes)},
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity,
        audit={
            "card": CARD,
            "identity_entities": ids,
            # The 33-colour palette has a pair 22.4 RGB apart ((100, 200, 150) and
            # (120, 200, 160); 106 of 10,000 clips hold a pair under 25): such a pair is not
            # asked to render further apart than the record puts it (verifier opt-in, G-9).
            "identity_record_sep": True,
            # bulk1 pilot: the relabel control picked a near-duplicate pair the check cannot
            # resolve (blind control); relabel the pair farthest apart instead (G-51 opt-in).
            "identity_control_farthest": True,
            "tool_kinds": [KIND_NAME[k] for k in kinds],
            "tool_sizes": [round(s, 4) for s in sizes],
            "size_floor_px": MIN_EFF,
            "lifted": {ids[i]: max(lf) for i, lf in enumerate(lift) if any(lf)},
            "outline_only_destinations": True,
            "view_transform": VIEW_TRANSFORM,
            "exposure_ev": EXPOSURE_EV,
            "enamel": [ENAMEL_ROUGHNESS, ENAMEL_SPECULAR],
            "camera_plane": audit.get("camera_plane"),
            "hdri": audit.get("hdri"),
        },
        state_key=state_key,
    )
