"""G-21 training design: the eval theatre drop curtain (card ``G-21-S1``, ``theatre_curtain``).

Transferred from ``review_theatre_curtain.theatre_scene``: the small-theatre stage (plank
deck, walnut lip nosing, black curtain slot, upholstered orchestra rail with brass hand
rail and gilded panels, plaster proscenium pilasters with gilded fillets, steel U-channel
guide tracks, black masking legs and border, painted sky cloth), glazed ceramic props
standing in a row, a cloth-simulated crimson velvet drop pinned to a black steel batten
that runs in the guide tracks, the eval camera (perspective, 10 m in front of the prop row,
3.2 m up, framed so one source pixel is ``S`` metres at the props), the front-of-house /
upstage light split with light linking (props lit only from upstage, so the curtain never
changes how they look), ``theater_01_2k`` HDRI at stage strength.

Generalised for training parameters (eval took per-sample inputs recovered from pixels by
``recover_g21_occluders.py``): props come from the record (type, colour, x position);
the curtain's travel comes from the record's mask track, not from a measured per-sample
mask; the cloth seed and light strengths come from the clip seed.

Timing contract (the brief's rule: the sim must never hide or reveal a prop on another
frame than the record). Every vertical quantity is mapped from source rows to image rows
through the prop plane (``canvas_row``: source row r -> image row of the point
(0, 0, (base_row - r) S)), so a prop covers exactly the image rows of its abstract shape:
each prop is calibrated in Blender (front at y = 0, height and depth offset solved
numerically on its evaluated vertices) so its silhouette spans the mapped rows of its
shape (461..561; the star 461..551, standing on a wooden stand that is not part of the
entity). The occluder's top edge (the batten's top) follows the record's mask top; the
cloth length is set so the hem follows the mask bottom. After simulating, the per-frame
cloth and batten are projected and every prop's state (clear / partial / hidden) is
compared with ``adapters.g21.occlusion_table`` on every unambiguous frame; any mismatch
raises (O-23 refusal pattern). One length correction and re-simulation is allowed when
the measured hem offset is off centre; it is deterministic (same seed, same inputs).

Deviations from the eval card (each forced by the timing contract or by the parameters):

* eval speed was set so the drop vanished on the mask's first empty frame, with a 7-frame
  ease that delayed it; here the curtain is where the mask is on every frame from frame
  11 (a 6-frame cubic ease from the record's release frame 5 joins the record's track
  with matching position and speed), so props hide on frames 19-25 exactly as in the
  record. Consequence: the drop sinks behind the orchestra rail about frame 41, where the
  abstract mask is still crossing the bottom quarter of the canvas (the rail stands there).
* the curtain is the mask's height (250 source px mapped), not the eval's frame-filling
  drop, and its see-through gold fringe (0.10 m) is removed: hanging below the opaque hem
  it covered props two frames before the record says they start to be covered. The gold
  braid band at the hem stays.
* pleat depth tapers to ``HEM_PLEAT`` at the hem: deep pleats seen from 16 deg above make
  the hem's image row swing by +-11 px, which does not fit the record's 21 px window
  between "not yet hidden" (frame 18) and "hidden" (frame 19); house-air turbulence is
  ``AIR`` (eval 0.6) for the same reason.
* the batten hangs in front of the cloth heading (heading pinned at the batten's centre),
  and the brass tie rings are dropped: they stood 26 source px above the cloth, so the
  occluder's top edge would not be the mask's top edge.
* two prop shapes the eval never had: hexagon -> spindle jar (lathe, hexagonal
  silhouette), star -> glazed star ornament standing in a walnut stand. Props in a
  six-object row are narrowed to ``SPACING_FILL`` of the pitch: the source shapes overlap
  by 14 px, 3-D vessels cannot.
* camera fixed (no jitter): the timing contract is solved against it. Nuisance variation
  is the cloth seed (pleat phases, air seed) and the light strengths (+-10 %).
* **Prop lighting, matte paint, identity on camera-facing faces, Standard view** (g21-v2;
  bulk pilot ``bulk1``: 21 of 200 clips failed identity and 5 had the relabel control
  wrongly passed). The props were lit by the first-electric key and fill, the prop top
  light and the dimmed close-up softbox, about 4x the paint's albedo in scene-linear, with
  a 0.24-roughness glaze, under AgX. AgX turned that into pastels whose hue and value
  depended on the shape: 7 clips rendered one paint as two (chromaticity 0.04-0.10, always
  across different vessel shapes or across the row, where the warm key from stage right
  falls off); 14 clips rendered different paints 11-23 RGB apart although the record puts
  them 32-100 apart (washed out, NOT near-threshold); and 5 relabel controls passed
  because the compression pulled a 1.5x value ratio under the same-paint bound. Fixes:

  - *Light.* The props no longer receive the stage electrics or the close-up softbox (the
    deck, sky cloth, masking and stands still do; the props still cast their shadows).
    One rectangular softbox (``PROP_SOFTBOX``) lights them, aimed at the prop row from just
    upstage of the curtain line, where the curtain can never come between it and the
    props (bottom edge at y = -2.38; the pleat crests reach -2.51). It is not straight
    down as in G-138 / G-134: their identity faces are horizontal, G-21's face the camera
    16 deg above horizontal. A Lambertian model of the six vessels (scratch, not shipped)
    put the shape-to-shape spread of the identity medians at 2-7x under a straight-down
    box and 1.09x under this one; 6 m wide keeps the row within 3 % from end to end.
  - *Matte paint.* The prop glaze has no specular (``GLAZE_SPECULAR``, the G-138 resin /
    G-131 enamel precedent): the glossy glaze mirrored the sky cloth, the deck and the
    spots, with a different mix on every shape.
  - *Identity face.* Identity is read on one orientation: a same-paint skin
    (``SKIN_OFFSET`` in front) over every face whose normal is within
    ``IDENTITY_CONE_DEG`` of ``IDENTITY_ELEV_DEG`` above the camera axis, i.e. the
    camera-facing front of each vessel (star and canister fronts, the cone's front strip,
    the diamond's upper front, the spindle's flat front, the round vase's front cap). It
    does not show as a separate part; it only gives the mask pass a part to sample.
  - *View.* Standard view at ``EXPOSURE_EV`` instead of AgX (G-138 precedent): channel
    ratios survive brightness, and the softbox keeps the brightest paint's front under
    clipping. The rest of the stage was already lit well inside the Standard range.
  - The identity relabel control relabels the farthest record pair
    (``identity_control_farthest``, the G-51 precedent): the 40-colour palette has pairs of
    one hue at different values, which only the value bound separates.

Assets: the shared design-assets archive has neither ``theater_01_2k.hdr`` nor
``Planks012`` (the eval shipped both in its bundle); they are copied from
``EXTRA_ASSETS`` on the PVC into the job's asset folder, sha256-checked.
"""

from __future__ import annotations

import hashlib
import importlib.util
import math
import shutil
import sys
from pathlib import Path
from types import ModuleType

from think_gen.blender_train.record import TaskRecord


def _load_adapter() -> ModuleType:
    """``adapters/g21.py`` by path: the ``adapters`` package imports ``params`` (pyarrow),
    which Blender's Python does not have."""
    name = "think_gen.blender_train.adapters.g21"
    if name in sys.modules:
        return sys.modules[name]
    path = Path(__file__).resolve().parents[2] / "adapters" / "g21.py"
    spec = importlib.util.spec_from_file_location("think_gen_blender_train_g21_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rec_g21 = _load_adapter()
FAMILY = "G-21"
VERSION = "g21-v2"
CARD = "G-21-S1"

RES = 1024
SENSOR = 36.0
S = 0.0042  # metres per source px at the props (eval)
CAM_D, CAM_H = 10.0, 3.2
CURTAIN_Y = -2.62
BATTEN_DY = -0.09  # batten in front of the pleat crests at the heading
BATTEN_R = 0.034
RAIL_Y0, RAIL_Y1, RAIL_TOP = -2.86, -3.20, 0.0
CAP_TOP = 0.07  # padded rail cap: radius 0.07 about RAIL_TOP
CURTAIN_W = 2.52
PLEAT = 0.22
PREROLL = 24
EASE = 6  # frames after the release over which the batten reaches the record's speed
HEM_PLEAT = 0.45  # pleat depth at the hem relative to the eval's
AIR = 0.25
STRETCH = 0.0  # cloth stretch under its own weight (fraction); updated from the probe
HEM_TARGET = -1.6  # source px: centre of the hem window (see module docstring)
HEM_TOL = 3.0  # source px off centre before one length correction is made
SPACING_FILL = 0.88
STAR_DEPTH = 0.07
# The props' only light: a rectangle 6 x 1.4 m centred 2.2 m in front of the prop row and
# 0.8 m up, facing the row's centre (bottom edge y -2.38, z 0.12; top edge y -2.02, z 1.48).
# Energy: 0.75 x albedo on a camera-facing face (Lambertian model, P = 0.75 pi A / m).
PROP_SOFTBOX = {"location": (0.0, -2.2, 0.8), "aim": (0.0, 0.0, 0.21), "size": (6.0, 1.4),
                "energy": 75.0}  # fmt: skip
GLAZE_SPECULAR = 0.0  # Principled "Specular IOR Level" of the prop paint (0.5 = default)
GLAZE_ROUGH = 0.6
IDENTITY_ELEV_DEG = 16.0  # identity faces turn toward the camera (16.7 deg above the row)
IDENTITY_CONE_DEG = 24.0
SKIN_OFFSET = 0.002  # m, identity skin in front of the body (0.5 source px)
EXPOSURE_EV = 0.0
EXTRA_ASSETS = Path("/outputs/blender-train-1m/assets-extra/g21")
ASSET_SHA = {
    "hdri/theater_01_2k.hdr": "886362068d945edb49fe5bc4b4a1adb31b2b9bc23f5d1daf2255b8b98bb81da3",
    "pbr/Planks012/Planks012_1K-JPG_Color.jpg": (
        "4f2e08b9c5748a90bdb590cfc10d55c9355ea659cc0fd87453a3af180c6facb6"
    ),
    "pbr/Planks012/Planks012_1K-JPG_Roughness.jpg": (
        "8976279ff400ab8a15688bc6fb52236cfe738b2266f095978aebc634e824b00f"
    ),
    "pbr/Planks012/Planks012_1K-JPG_NormalGL.jpg": (
        "1d60eed92caa0efeb3a2bf383602b6e914d7ad062c55a25bfe574b7182224c27"
    ),
}
PROMPT_RULES = [
    (
        "stationary objects arranged in a horizontal line in the center of the frame",
        "stationary ceramic props arranged in a row across the centre of a small theatre stage",
    ),
    (
        "with a dark rectangular mask initially positioned above them",
        "with a red velvet drop curtain on a steel batten initially raised above them",
    ),
    (
        "The mask is released and falls vertically until it leaves the frame, passing in "
        "front of the objects.",
        "The curtain is released and lowers vertically until it sinks out of sight behind "
        "the orchestra rail, passing in front of the props.",
    ),
]

# Lathe profiles (height fraction, radius fraction of the prop width), bottom to top.
HEXAGON_PROFILE = [
    (0.0, 0.12), (0.03, 0.16), (0.25, 0.433), (0.75, 0.433), (0.95, 0.07),
    (0.985, 0.075), (1.0, 0.09), (1.0, 0.06), (0.92, 0.05),
]  # fmt: skip


# ----------------------------------------------------------------------------- geometry
def camera(size_px: float) -> tuple[tuple, tuple, float]:
    """Eval camera: location, target and lens for props ``size_px`` source px tall."""
    h = size_px * S
    loc = (0.0, -CAM_D, CAM_H)
    target = (0.0, 0.0, h / 2)
    dist = math.dist(loc, target)
    return loc, target, SENSOR * dist / (RES * S)


def project(p: tuple, loc: tuple, target: tuple, lens: float) -> tuple[float, float]:
    """World point -> image pixel at ``RES`` (Blender track quat -Z / up Y, as the eval)."""
    f = [t - c for t, c in zip(target, loc)]
    n = math.sqrt(sum(v * v for v in f))
    z = [-v / n for v in f]  # camera local +Z points away from the target
    up = (0.0, 0.0, 1.0)
    # local Y: world up made orthogonal to local Z; local X = Y x Z
    d = sum(a * b for a, b in zip(up, z))
    y = [u - d * zz for u, zz in zip(up, z)]
    ny = math.sqrt(sum(v * v for v in y))
    y = [v / ny for v in y]
    x = [y[1] * z[2] - y[2] * z[1], y[2] * z[0] - y[0] * z[2], y[0] * z[1] - y[1] * z[0]]
    v = [a - b for a, b in zip(p, loc)]
    qx, qy, qz = (sum(a * b for a, b in zip(v, ax)) for ax in (x, y, z))
    k = lens / SENSOR * RES
    return RES / 2 + k * qx / -qz, RES / 2 - k * qy / -qz


def plane_z(row: float, y: float, cam: tuple) -> float:
    """Height on the vertical plane at depth ``y`` (x = 0) that projects to image ``row``."""
    lo, hi = -12.0, 12.0
    for _ in range(64):
        mid = (lo + hi) / 2
        if project((0.0, y, mid), *cam)[1] > row:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def canvas_row(r: float, base_row: float, cam: tuple) -> float:
    """Image row of source row ``r`` on the prop plane (props stand on z = 0 at y = 0)."""
    return project((0.0, 0.0, (base_row - r) * S), *cam)[1]


def batten_canvas_top(f: int) -> float:
    """Source row followed by the batten's top: the record's mask top, eased at the start.

    The record holds the mask until ``HOLD`` and then jumps to full speed. The batten
    starts at rest and follows p(u) = 2u^2 - u^3 over ``EASE`` frames, which ends on the
    record's position with the record's speed, so from frame HOLD + EASE on it is exactly
    the record's track.
    """
    hold, v, y0 = rec_g21.HOLD, rec_g21.SPEED, rec_g21.MASK_Y0
    if f <= hold:
        return y0
    if f >= hold + EASE:
        return rec_g21.mask_top(f)
    u = (f - hold) / EASE
    return y0 + v * EASE * (2 * u * u - u**3)


def prop_layout(rec: TaskRecord) -> list[dict]:
    """Props in record order: shape, colour, world x, width factor and target source rows."""
    objs = [e for e in rec.entities if e.kind == "object"]
    xs = sorted(e.track[0]["x"] for e in objs)
    size = max(e.attrs["size"] for e in objs)
    pitch = min((b - a for a, b in zip(xs, xs[1:])), default=size)
    fill = min(1.0, SPACING_FILL * pitch / size)
    out = []
    for e in objs:
        t, b = rec_g21.shape_rows(e.attrs["shape"], e.attrs["size"])
        cy = e.track[0]["y"]
        out.append(
            {
                "id": e.id,
                "shape": e.attrs["shape"],
                "rgb": list(e.color),
                "x": (e.track[0]["x"] - RES / 2) * S,
                "width_factor": fill,
                "rows": (cy + t, cy + b),
            }
        )
    return out


def required_states(rec: TaskRecord) -> dict[str, list[str]]:
    """The record's clear / partial / hidden / ambiguous table (adapter)."""
    return rec_g21.occlusion_table(rec)


def natural_state(
    cols: tuple[float, float], rows: tuple[float, float], top_row: float, hem: list
) -> str:
    """State of one prop (image bbox) behind the occluder on one frame.

    ``top_row``: image row of the batten's top; ``hem``: projected (col, row) of the cloth's
    bottom-edge vertices. Hidden needs the top edge above the prop and the hem below it in
    EVERY column (the hem's highest point counts); clear needs the hem above the prop or the
    top edge below it in every column (the hem's lowest point counts).
    """
    c0, c1 = cols
    p_top, p_bot = rows
    under = [r for c, r in hem if c0 <= c <= c1]
    if not under:
        raise RuntimeError(f"no cloth columns over prop columns {cols}")
    if top_row > p_bot or max(under) < p_top:
        return "clear"
    if top_row <= p_top and min(under) >= p_bot:
        return "hidden"
    return "partial"


# ------------------------------------------------------------------------------- Blender
def _ensure_assets(assets: Path) -> None:
    """Copy the theatre HDRI and plank textures into the job's asset folder (sha-checked)."""
    for rel, sha in ASSET_SHA.items():
        dest = assets / rel
        if dest.exists():
            continue
        src = EXTRA_ASSETS / rel
        if hashlib.sha256(src.read_bytes()).hexdigest() != sha:
            raise RuntimeError(f"extra asset {src} does not match its sha256")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def _stage_set(m: dict) -> None:
    """The eval stage architecture (``theatre_scene``), unchanged."""
    import render_designs as b
    import review_theatre_curtain as tc
    import stage as st

    planks = b.pbr("Planks012", (112, 84, 58), 0.55)
    lip = tc.LIP_Y
    b.box("Stage deck", (0, (lip + 8.0) / 2, -0.6), (12.0, 8.0 - lip, 1.2), planks, bevel=0)
    black = b.mat("Stage black paint", (18, 17, 17), 0.8)
    b.cyl("Stage lip nosing", (0, lip + 0.02, -0.03), 0.045, 12.0, m["walnut"], axis="X")
    b.box("Curtain slot upstage wall", (0, lip - 0.01, -1.8), (6, 0.04, 3.4), black, bevel=0)
    rail_mid = (RAIL_Y0 + RAIL_Y1) / 2
    plaster = st.a.surface("Proscenium painted plaster", (74, 22, 24), 0.62, 50, 0.04)
    upholstery = st.a.surface("Orchestra rail upholstery", (60, 13, 18), 0.95, 160, 0.05)
    b.box(
        "Orchestra rail", (0, rail_mid, RAIL_TOP - 1.5), (6.0, RAIL_Y0 - RAIL_Y1, 3.0),
        upholstery, bevel=0.01,
    )  # fmt: skip
    b.box("Curtain slot floor", (0, (lip + RAIL_Y0) / 2, -3.4), (6, 0.6, 0.1), black, bevel=0)
    cap = b.cyl("Padded rail cap", (0, rail_mid, RAIL_TOP), CAP_TOP, 6.0, upholstery, axis="X")
    cap.scale = (1, 2.2, 1)
    b.cyl("Brass hand rail", (0, RAIL_Y1 + 0.02, RAIL_TOP - 0.10), 0.018, 6.0, m["brass"],
          axis="X")  # fmt: skip
    trim = tc.gold_material("Rail gilded moulding")
    for side in (-1, 1):
        for k in range(3):
            x = side * (0.35 + k * 0.62)
            for dx, dz, sx, sz in (
                (0, 0.27, 0.5, 0.02), (0, -0.27, 0.5, 0.02),
                (-0.24, 0, 0.02, 0.56), (0.24, 0, 0.02, 0.56),
            ):  # fmt: skip
                b.box("Rail panel gilded moulding", (x + dx, RAIL_Y1 - 0.006, -0.52 + dz),
                      (sx, 0.012, sz), trim, bevel=0.004)  # fmt: skip
    gold = tc.gold_material("Proscenium gilding")
    steel = m["steel"]
    track_y = CURTAIN_Y + BATTEN_DY
    for side in (-1, 1):
        cx = side * (tc.PROS_X + 0.35)
        b.box("Proscenium pilaster", (cx, -2.85, 0.5), (0.7, 0.9, 8.0), plaster, bevel=0.02)
        b.box("Pilaster gilded fillet", (side * (tc.PROS_X + 0.012), -3.29, 0.5),
              (0.03, 0.03, 8.0), gold, bevel=0.005)  # fmt: skip
        for dy in (-0.06, 0.06):
            b.box("Curtain guide track flange", (side * (tc.PROS_X - 0.03), track_y + dy, 0.5),
                  (0.06, 0.012, 8.0), steel, bevel=0.003)  # fmt: skip
        b.box("Curtain guide track web", (side * (tc.PROS_X - 0.004), track_y, 0.5),
              (0.008, 0.13, 8.0), steel, bevel=0)  # fmt: skip
    b.box("Proscenium header", (0, -2.85, 3.3), (4.2, 0.9, 1.0), plaster, bevel=0.02)
    velvet_black = b.mat("Black masking velvet", (14, 13, 14), 0.95)
    for side in (-1, 1):
        for depth in (0.9, 2.6):
            b.box("Masking leg", (side * 2.2, depth, 2.0), (1.1, 0.05, 4.0), velvet_black, bevel=0)
    b.box("Masking border", (0, 1.5, 3.1), (6.0, 0.05, 0.8), velvet_black, bevel=0)
    sky = st.a.surface("Painted sky cloth", (52, 70, 104), 0.9, 6, 0.02)
    b.box("Sky cloth", (0, 4.2, 2.0), (8.0, 0.05, 4.4), sky, bevel=0)


def _star_mesh(name: str, r: float, depth: float, material, parent):
    """A five-point star slab in the XZ plane (apex up, centre at the origin)."""
    import bmesh
    import render_designs as b

    pts = rec_g21.shape_points("star", 2 * r)
    n = len(pts)
    verts = [(x, -depth / 2, -y) for x, y in pts] + [(x, depth / 2, -y) for x, y in pts]
    verts += [(0.0, -depth / 2, 0.0), (0.0, depth / 2, 0.0)]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [(2 * n, (i + 1) % n, i) for i in range(n)]
    faces += [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    ob = b.mesh(name, verts, faces, material, parent)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    bev = ob.modifiers.new("Glazed edges", "BEVEL")
    bev.width, bev.segments = 0.008, 2
    return ob


def _prop(kind: str, i: int, w: float, h: float, wf: float, glaze, m: dict):
    """One prop at the origin. Returns (root, body parts, glazed parts).

    The star is built full width; its narrowing is part of its root scale (calibration).
    """
    import bpy
    import render_designs as b
    import review_theatre_curtain as tc

    root = b.root(f"Stationary stage prop {i}")
    before = set(bpy.data.objects)
    if kind == "hexagon":
        b.lathe("Glazed ceramic spindle jar", [(z * h, r * w * wf) for z, r in HEXAGON_PROFILE],
                glaze, root, n=72)  # fmt: skip
    elif kind == "star":
        _star_mesh("Glazed ceramic star ornament", h / 2, STAR_DEPTH, glaze, root)
    else:
        tc.stage_vessel(root, kind, w * wf, h, glaze, m)
        if kind == "square":
            # The eval canister is 0.80 w deep: seen from 16 deg its lid adds ~24 source px
            # above the abstract square, all of which calibration must take off the height.
            for ob in root.children:
                ob.scale.y *= 0.65
    parts = [ob for ob in bpy.data.objects if ob not in before]
    glazed = [ob for ob in parts if ob.data is not None and glaze.name in ob.data.materials]
    return root, parts, glazed


def _rows_of(objs: list, cam: tuple) -> tuple[float, float, float, float]:
    """Image (col0, col1, row_top, row_bottom) of the evaluated vertices of ``objs``."""
    import bpy

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    cs, rs = [], []
    for ob in objs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            c, r = project(tuple(mw @ v.co), *cam)
            cs.append(c)
            rs.append(r)
        ev.to_mesh_clear()
    return min(cs), max(cs), min(rs), max(rs)


def identity_direction() -> tuple[float, float, float]:
    """World direction the identity faces turn toward: the camera axis, ``IDENTITY_ELEV_DEG`` up."""
    e = math.radians(IDENTITY_ELEV_DEG)
    return (0.0, -math.cos(e), math.sin(e))


def _matte(material) -> None:
    """No specular on the prop paint (shared by every prop of that colour)."""
    bsdf = material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Specular IOR Level"].default_value = GLAZE_SPECULAR
    bsdf.inputs["Roughness"].default_value = GLAZE_ROUGH


def _identity_skin(name: str, parts: list, material):
    """Same-paint skin over the faces of ``parts`` that face the identity direction.

    Built in world space from the evaluated meshes (modifiers applied), every vertex pushed
    ``SKIN_OFFSET`` out along its normal so the skin sits just in front of the body.
    """
    import bpy
    from mathutils import Vector

    d = Vector(identity_direction())
    cos_min = math.cos(math.radians(IDENTITY_CONE_DEG))
    dg = bpy.context.evaluated_depsgraph_get()
    verts, faces, smooth, index = [], [], [], {}
    for k, ob in enumerate(parts):
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world.copy()
        nm = mw.to_3x3().inverted().transposed()
        for poly in me.polygons:
            if (nm @ poly.normal).normalized().dot(d) < cos_min:
                continue
            face = []
            for vi in poly.vertices:
                if (k, vi) not in index:
                    v = me.vertices[vi]
                    n = (nm @ v.normal).normalized()
                    index[(k, vi)] = len(verts)
                    verts.append(tuple(mw @ v.co + n * SKIN_OFFSET))
                face.append(index[(k, vi)])
            faces.append(face)
            smooth.append(poly.use_smooth)
        ev.to_mesh_clear()
    if not faces:
        raise RuntimeError(f"{name}: no face within {IDENTITY_CONE_DEG} deg of the camera axis")
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for poly, s in zip(me.polygons, smooth):
        poly.use_smooth = s
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def _place(root, kind: str, x: float, u: float, sz: float, wf: float) -> None:
    """Vessels: depth offset ``u`` on the deck; star: lift ``u``. ``sz`` scales height."""
    if kind == "star":
        root.scale = (sz * wf, 1.0, sz)
        root.location = (x, 0.0, u)
    else:
        root.scale = (1.0, 1.0, sz)
        root.location = (x, u, 0.0)


def _solve_prop(root, body: list, kind: str, want: tuple, wf: float, cam) -> tuple[float, float]:
    """(u, sz) so the prop's silhouette spans image rows ``want`` = (top, bottom).

    Rows do not depend on x (the camera sits at x = 0 with no roll), so one solve per
    (shape, width) serves every prop of that shape. Vessels stay on the deck: the depth
    offset sets the bottom row (front of the foot or belly), the height scale the top row.
    The star stands on a stand: its lift sets the bottom row.
    """
    top_w, bot_w = want
    u, sz = 0.0, 1.0
    for _ in range(14):
        lo, hi = (-1.0, 1.0) if kind != "star" else (0.0, 0.5)
        for _ in range(28):
            u = (lo + hi) / 2
            _place(root, kind, 0.0, u, sz, wf)
            bot = _rows_of(body, cam)[3]
            # further away (y) or higher (z) both raise the bottom row (smaller row)
            if bot > bot_w:
                lo = u
            else:
                hi = u
        _place(root, kind, 0.0, u, sz, wf)
        _, _, top, bot = _rows_of(body, cam)
        if abs(top - top_w) < 0.2 and abs(bot - bot_w) < 0.5:
            break
        sz *= (bot_w - top_w) / (bot - top)
    _, _, top, bot = _rows_of(body, cam)
    if abs(top - top_w) > 1.0 or abs(bot - bot_w) > 1.0:
        raise RuntimeError(f"{kind} calibration rows {top:.1f}/{bot:.1f} != {want}")
    return u, sz


def _curtain_mesh(width: float, height: float, seed: int):
    """Eval pleated drop (z = 0 down to -height) without fringe, pleats tapering at the hem."""
    import random

    rng = random.Random(seed)
    nx = int(round(width / PLEAT * 12))
    ny = int(round(height / 0.024))
    ph = [rng.uniform(0, math.tau) for _ in range(3)]

    def amplitude(x: float, t: float) -> float:
        wobble = (
            1
            + 0.25 * math.sin(math.tau * x / 0.61 + ph[0])
            + 0.15 * math.sin(math.tau * x / 0.37 + ph[1])
        )
        gather = 0.55 + 0.45 * min(1.0, t * 5)
        return 0.066 * wobble * gather * (1 + (HEM_PLEAT - 1) * t)

    def phase(x: float, t: float) -> float:
        warp = 0.045 * math.sin(math.tau * x / 0.71 + ph[1]) + 0.02 * math.sin(
            math.tau * x / 0.23 + ph[0]
        )
        drift = 0.03 * t * math.sin(math.tau * x / 0.83 + ph[2])
        return math.tau * (x + warp + drift) / PLEAT

    verts, uvs = [], []
    for j in range(ny + 1):
        t = j / ny
        for i in range(nx + 1):
            x = -width / 2 + width * i / nx
            p = phase(x, t)
            verts.append((x, amplitude(x, t) * (math.sin(p) + 0.18 * math.cos(2 * p)), -height * t))
            uvs.append((i / nx * width * 1.55, 1 - t * height))
    braid = max(1, int(round(0.03 / (height / ny))))
    faces, mat_index = [], []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
            mat_index.append(1 if ny - 1 - j < braid else 0)
    return nx, ny, verts, faces, uvs, mat_index


def _simulate(frames: int, pin_z: dict, height: float, seed: int, air_seed: int):
    """Cloth sim of the pinned drop; returns (object, mesh grid, world coords per frame)."""
    import bpy
    import review_theatre_curtain as tc

    nx, ny, verts, faces, uvs, mat_index = _curtain_mesh(CURTAIN_W, height, seed)
    me = bpy.data.meshes.new("Velvet stage curtain")
    me.from_pydata(verts, [], faces)
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        poly.use_smooth = True
        poly.material_index = mat_index[poly.index]
        for li in poly.loop_indices:
            uv.data[li].uv = uvs[me.loops[li].vertex_index]
    ob = bpy.data.objects.new("Velvet stage curtain", me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(tc.velvet_material())
    me.materials.append(tc.gold_material("Gold curtain braid"))
    pin = ob.vertex_groups.new(name="Heading pinned to batten")
    pin.add(list(range(nx + 1)), 1.0, "REPLACE")
    for f in range(1 - PREROLL, frames + 3):
        ob.location = (0, CURTAIN_Y, pin_z[max(1, min(frames, f))])
        ob.keyframe_insert("location", frame=f)
    for fc in ob.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "LINEAR"
    cloth = ob.modifiers.new("Heavy velvet cloth", "CLOTH")
    cs = cloth.settings
    cs.quality = 16
    cs.mass = 0.8
    cs.air_damping = 2.0
    cs.bending_model = "ANGULAR"
    cs.tension_stiffness = cs.compression_stiffness = 40
    cs.shear_stiffness = 30
    cs.bending_stiffness = 25.0
    cs.tension_damping = cs.compression_damping = cs.shear_damping = 5
    cs.bending_damping = 0.8
    cs.vertex_group_mass = pin.name
    cs.pin_stiffness = 1.0
    cloth.collision_settings.use_collision = False
    cloth.collision_settings.use_self_collision = False
    cloth.point_cache.frame_start = 1 - PREROLL
    cloth.point_cache.frame_end = frames
    bpy.ops.object.effector_add(type="TURBULENCE", location=(0.3, CURTAIN_Y - 0.6, 1.0))
    air = bpy.context.object
    air.name = "Stage air draught"
    air.field.strength = AIR
    air.field.size = 0.9
    air.field.flow = 0.0
    air.field.seed = air_seed
    scene = bpy.context.scene
    coords: dict[int, list] = {}
    for f in range(1 - PREROLL, frames + 1):
        scene.frame_set(f)
        if f >= 1:
            dg = bpy.context.evaluated_depsgraph_get()
            ev = ob.evaluated_get(dg)
            mw = ev.matrix_world.copy()
            tmp = ev.to_mesh()
            coords[f] = [tuple(mw @ v.co) for v in tmp.vertices]
            ev.to_mesh_clear()
    scene.frame_set(1)
    ob.modifiers.remove(cloth)
    ob.animation_data_clear()
    bpy.data.objects.remove(air, do_unlink=True)
    return ob, (nx, ny), coords


def _bake_shape_keys(ob, coords: dict, frames: int) -> None:
    """Replay simulated coordinates as per-frame shape keys (eval ``build_curtain``)."""
    ob.location = (0, 0, 0)
    me = ob.data
    for v, c in zip(me.vertices, coords[1]):
        v.co = c
    ob.shape_key_add(name="Frame 1", from_mix=False)
    for f in range(2, frames + 1):
        key = ob.shape_key_add(name=f"Frame {f}", from_mix=False)
        for v, c in zip(key.data, coords[f]):
            v.co = c
        for frame, value in ((1, 0.0), (f - 1, 0.0), (f, 1.0), (f + 1, 0.0)):
            if frame >= 1:
                key.value = value
                key.keyframe_insert("value", frame=frame)
    for fc in me.shape_keys.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"
    solid = ob.modifiers.new("Velvet thickness", "SOLIDIFY")
    solid.thickness = 0.009
    solid.offset = 0
    sub = ob.modifiers.new("Soft folds", "SUBSURF")
    sub.levels = sub.render_levels = 1


def _hem(coords: list, grid: tuple, cam: tuple) -> list[tuple[float, float]]:
    nx, ny = grid
    return [project(c, *cam) for c in coords[ny * (nx + 1) :]]


def build(rec: TaskRecord, ctx):  # noqa: C901 - one scene, built in order
    """Build the scene for one record."""
    import bpy
    import render_designs as b
    import review_theatre_curtain as tc
    import stage as st
    from mathutils import Vector

    from think_gen.blender_train.blender.common import Built, jitter, phrase_map

    _ensure_assets(Path(ctx.assets))
    rng = ctx.rng("g21")
    m = st.mats()
    frames = rec.frames
    objs = [e for e in rec.entities if e.kind == "object"]
    size = max(e.attrs["size"] for e in objs)
    base_row = objs[0].track[0]["y"] + size / 2
    size_px = size + 1  # the eval's recovered bbox (inclusive pixel rows)
    loc, target, lens = camera(size_px)
    cam = (loc, target, lens)
    w = h = size_px * S

    _stage_set(m)

    # ---- props: calibrated so each silhouette spans its shape's mapped source rows ------
    props = {}
    solved: dict[tuple, tuple[float, float]] = {}
    for i, p in enumerate(prop_layout(rec)):
        kind, wf = p["shape"], p["width_factor"]
        glaze = st.tint("Stage prop glaze", p["rgb"], 0.24)
        _matte(glaze)
        root, body, glazed = _prop(kind, i, w, h, wf, glaze, m)
        want = tuple(canvas_row(r, base_row, cam) for r in p["rows"])
        if (kind, wf) not in solved:
            solved[(kind, wf)] = _solve_prop(root, body, kind, want, wf, cam)
        u, sz = solved[(kind, wf)]
        _place(root, kind, p["x"], u, sz, wf)
        c0, c1, r0, r1 = _rows_of(body, cam)
        if abs(r0 - want[0]) > 1.0 or abs(r1 - want[1]) > 1.0:
            raise RuntimeError(f"{p['id']} rows {r0:.1f}/{r1:.1f} != {want}")
        if kind == "star":
            # Walnut stand under the two lower points (not part of the entity: the abstract
            # star ends at its points, 10 source px above the other shapes' base line).
            low = min((ob.matrix_world @ v.co).z for ob in body for v in ob.data.vertices)
            if low < 0.02:
                raise RuntimeError(f"star stand has no room: lowest point {low:.3f} m")
            stand = b.root(f"Stationary stage prop {i} stand")
            span = 2 * 0.588 * (h / 2) * sz * wf + 0.05
            b.box("Walnut ornament stand", (p["x"], 0.0, low / 2), (span, 0.16, low),
                  m["walnut"], stand, bevel=0.006)  # fmt: skip
        skin = _identity_skin(f"Stage prop {i} camera-facing paint", glazed, glaze)
        props[p["id"]] = dict(
            p, root=root, body=body, glazed=glazed, skin=skin, cols=(c0, c1), img_rows=(r0, r1),
            solve=(u, sz),
        )  # fmt: skip

    # ---- occluder track from the record's mask --------------------------------------------
    batten_y = CURTAIN_Y + BATTEN_DY
    mask_h = rec_g21.MASK_H

    def top_z(f: int) -> float:
        """Batten top height (world) on 0-based frame ``f``."""
        return plane_z(canvas_row(batten_canvas_top(f), base_row, cam), batten_y, cam)

    pin = {f + 1: top_z(f) - BATTEN_R for f in range(frames)}  # cloth heading = batten centre

    def hem_target_z(f: int, offset: float) -> float:
        r = canvas_row(rec_g21.mask_top(f) + mask_h + offset, base_row, cam)
        return plane_z(r, CURTAIN_Y, cam)

    crit = range(12, 21)  # frames around the hem crossing the props (record frames 13-19)
    want_len = sum(pin[f + 1] - hem_target_z(f, HEM_TARGET) for f in crit) / len(crit)
    length = want_len / (1 + STRETCH)
    table = required_states(rec)
    union_cols = (
        min(p["cols"][0] for p in props.values()),
        max(p["cols"][1] for p in props.values()),
    )
    attempts = []
    for attempt in range(2):
        curtain, grid, coords = _simulate(frames, pin, length, ctx.seed, 7 + ctx.seed % 1000)
        # Hold frames: the batten is still and the cloth settled in the pre-roll.
        settle = max(
            math.dist(a, c)
            for f in range(2, rec_g21.HOLD + 2)
            for a, c in zip(coords[1], coords[f])
        )
        for f in range(2, rec_g21.HOLD + 2):
            coords[f] = coords[1]
        offs = []
        for f in crit:
            hem = [
                r for c, r in _hem(coords[f + 1], grid, cam) if union_cols[0] <= c <= union_cols[1]
            ]
            mean = sum(hem) / len(hem)
            offs.append(mean - canvas_row(rec_g21.mask_top(f) + mask_h, base_row, cam))
        offset = sum(offs) / len(offs)
        attempts.append({"length_m": round(length, 4), "hem_offset_px": round(offset, 2)})
        if abs(offset - HEM_TARGET) <= HEM_TOL or attempt == 1:
            break
        # Too low (positive offset): shorten. Rows per metre on the curtain plane at the hem.
        z0 = hem_target_z(16, 0.0)
        drow_dz = (canvas_row(rec_g21.mask_top(16) + mask_h, base_row, cam)
                   - project((0.0, CURTAIN_Y, z0 + 0.01), *cam)[1]) / 0.01  # fmt: skip
        length -= (offset - HEM_TARGET) / drow_dz
        bpy.data.objects.remove(curtain, do_unlink=True)

    # ---- refusal: every unambiguous record state must be reproduced ------------------------
    mismatches = []
    natural: dict[str, str] = {}
    for f in range(frames):
        top_row = project((0.0, batten_y, top_z(f)), *cam)[1]
        hem = _hem(coords[f + 1], grid, cam)
        for pid, p in props.items():
            want = table[pid][f]
            got = natural_state(p["cols"], p["img_rows"], top_row, hem)
            natural[pid] = natural.get(pid, "") + got[0]
            if want != "ambiguous" and got != want:
                mismatches.append(f"{pid} frame {f}: sim {got}, record {want}")
    if mismatches:
        raise RuntimeError(f"cloth occlusion differs from the record: {mismatches[:6]} "
                           f"({len(mismatches)} in all; attempts {attempts})")  # fmt: skip
    _bake_shape_keys(curtain, coords, frames)

    # ---- batten assembly (eval, without tie rings, in front of the heading) ----------------
    black = bpy.data.materials["Stage black paint"]
    batten = b.root("Descending batten")
    b.cyl("Black steel batten", (0, 0, 0), BATTEN_R, 2 * tc.PROS_X - 0.02, black, batten, axis="X")
    for side in (-1, 1):
        b.box("Batten track carriage", (side * (tc.PROS_X - 0.05), 0, 0), (0.07, 0.09, 0.14),
              m["steel"], batten, bevel=0.01)  # fmt: skip
        b.cyl("Carriage roller", (side * (tc.PROS_X - 0.05), 0, 0.04), 0.03, 0.1, black, batten,
              axis="Y")  # fmt: skip
    for f in range(frames):
        batten.location = (0, batten_y, top_z(f) - BATTEN_R)
        batten.keyframe_insert("location", frame=f + 1)
    for fc in batten.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = "CONSTANT"

    # ---- lighting (eval), strengths jittered ------------------------------------------------
    def spot(name, at, aim, energy, size_deg, blend, color):
        data = bpy.data.lights.new(name, "SPOT")
        data.energy = jitter(rng, energy, 0.10)
        data.spot_size, data.spot_blend = math.radians(size_deg), blend
        data.color, data.shadow_soft_size = color, 0.15
        ob = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(ob)
        ob.location = at
        ob.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        return ob

    warm = (1.0, 0.9, 0.78)
    house = [
        spot("Front-of-house key", (1.6, -9.5, 7.5), (0, 0, 0.3), 9000, 32, 0.45, warm),
        spot("Front-of-house fill", (-2.4, -9.0, 6.0), (0, -1.2, 0.8), 5000, 38, 0.6,
             (1.0, 0.93, 0.85)),
        spot("Curtain rake from stage right", (4.2, -3.6, 3.2), (-0.4, CURTAIN_Y, 0.8), 2600, 55,
             0.5, warm),
        spot("Curtain rake from stage left", (-4.2, -3.4, 2.4), (0.4, CURTAIN_Y, 0.2), 1400, 55,
             0.5, warm),
    ]  # fmt: skip
    stage_lights = [
        spot("First electric key", (1.4, -2.25, 5.0), (0, 0.3, 0.2), 1900, 60, 0.5, warm),
        spot("First electric fill", (-1.8, -2.25, 4.4), (0, 0.3, 0.3), 1300, 65, 0.6,
             (1.0, 0.93, 0.85)),
        spot("Sky cloth wash", (0, 1.2, 4.5), (0, 4.2, 1.0), 2600, 80, 0.8, (0.62, 0.75, 1.0)),
        spot("Prop top light", (0, -0.6, 4.2), (0, 0, 0), 1200, 45, 0.7, (1.0, 0.95, 0.88)),
    ]  # fmt: skip

    def top(ob):
        while ob.parent:
            ob = ob.parent
        return ob

    stage_names = ("Stage deck", "Masking leg", "Masking border", "Sky cloth",
                   "Stationary stage prop")  # fmt: skip
    stage_set = bpy.data.collections.new("Stage set light receivers")
    house_set = bpy.data.collections.new("Front-of-house light receivers")
    prop_set = bpy.data.collections.new("Prop softbox receivers")
    set_set = bpy.data.collections.new("Close-up softbox receivers")  # everything but props
    prop_parts = {ob for p in props.values() for ob in [*p["body"], p["skin"]]}
    for ob in bpy.data.objects:
        if ob.type in ("MESH", "CURVE"):
            if ob in prop_parts:
                prop_set.objects.link(ob)
                continue
            (stage_set if top(ob).name.startswith(stage_names) else house_set).objects.link(ob)
            set_set.objects.link(ob)
    for light in house:
        light.light_linking.receiver_collection = house_set
    for light in stage_lights:
        light.light_linking.receiver_collection = stage_set

    # ---- camera and world: review.build's setup for this card -------------------------------
    scene = bpy.context.scene
    cam_ob = b.camera(loc, target, 50)
    cam_ob.data.type = "PERSP"
    cam_ob.data.lens = lens
    cam_ob.data.sensor_width = SENSOR
    b.studio("theater_01_2k.hdr", 0.6)
    b.area("Close-up softbox", (0, -3, 10), 1500, 8, (0, 0, 0), (1, 0.97, 0.92))
    for ob in scene.objects:  # stage_lighting: dim everything but the spots
        if ob.type == "LIGHT" and ob.data.type != "SPOT":
            ob.data.energy *= 0.12
            ob.light_linking.receiver_collection = set_set  # the props have their own light
    for node in scene.world.node_tree.nodes:
        if node.type == "BACKGROUND":
            node.inputs["Strength"].default_value = 0.14

    # ---- the props' one light (see module docstring) ----------------------------------------
    box = bpy.data.lights.new("Prop softbox", "AREA")
    box.shape = "RECTANGLE"
    box.size, box.size_y = PROP_SOFTBOX["size"]
    box.energy = jitter(rng, PROP_SOFTBOX["energy"], 0.10)
    box_ob = bpy.data.objects.new("Prop softbox", box)
    scene.collection.objects.link(box_ob)
    box_ob.location = PROP_SOFTBOX["location"]
    aim = Vector(PROP_SOFTBOX["aim"]) - Vector(PROP_SOFTBOX["location"])
    box_ob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    box_ob.visible_camera = False
    box_ob.light_linking.receiver_collection = prop_set
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "Standard", "None", EXPOSURE_EV
    bpy.context.view_layer.update()
    edge_y = [(box_ob.matrix_world @ Vector((0, s * box.size_y / 2, 0))).y for s in (-1, 1)]
    if min(edge_y) < tc.LIP_Y:
        raise RuntimeError(f"prop softbox reaches y {min(edge_y):.2f}, downstage of the lip")

    # ---- what the runtime and the verifier need --------------------------------------------
    cap_row = project((0.0, (RAIL_Y0 + RAIL_Y1) / 2, RAIL_TOP + CAP_TOP), *cam)[1]
    gone = [
        f for f in range(frames)
        if project((0.0, batten_y, top_z(f) + 0.036), *cam)[1] > cap_row + 2
    ]  # fmt: skip
    gone_from = gone[0] if gone else frames

    def state_key(f: int) -> str:
        if f <= rec_g21.HOLD:
            return "hold"
        if f >= gone_from:
            return "gone"
        return f"f{f}"

    entity_objects = {pid: p["body"] for pid, p in props.items()}
    entity_objects["mask"] = [curtain, batten]
    identity_objects = {pid: [p["skin"]] for pid, p in props.items()}
    anchors = {}
    for pid, p in props.items():
        r0, r1 = p["img_rows"]
        zc = plane_z((r0 + r1) / 2, 0.0, cam)  # on the prop plane, inside the silhouette
        anchors[pid] = (lambda q: lambda f: q)((p["x"], 0.04, zc))
    mask = rec.entity("mask")

    def mask_anchor(f: int) -> tuple[float, float, float]:
        s = mask.state(f)
        t = canvas_row(s["y"] - mask_h / 2, base_row, cam)
        bt = min(canvas_row(s["y"] + mask_h / 2, base_row, cam), cap_row - 4, RES - 4)
        return (0.0, CURTAIN_Y, plane_z((t + bt) / 2, CURTAIN_Y, cam))

    anchors["mask"] = mask_anchor
    return Built(
        camera=cam_ob,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "card": CARD,
            "hdri": "theater_01_2k.hdr",
            "identity_entities": sorted(props),
            "identity_record_sep": True,
            # 40-colour palette: one hue at two values (139: (101,30,153) / (175,45,229)) is
            # held apart only by the value bound, so relabel the farthest pair (G-51).
            "identity_control_farthest": True,
            "identity_part": (
                f"camera-facing skin, normals within {IDENTITY_CONE_DEG} deg of "
                f"{IDENTITY_ELEV_DEG} deg above the camera axis"
            ),
            "prop_softbox": {**PROP_SOFTBOX, "energy": round(box.energy, 1)},
            "glaze_specular": GLAZE_SPECULAR,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "camera_spec": {"location": list(loc), "target": list(target), "lens": lens},
            "prop_rows_image": {
                pid: [round(v, 1) for v in p["img_rows"]] for pid, p in props.items()
            },
            "prop_width_factor": round(next(iter(props.values()))["width_factor"], 3),
            "curtain_attempts": attempts,
            "cloth_hold_settle_m": round(settle, 5),
            "natural_states": natural,
            "curtain_gone_frame": gone_from,
            "rail_cap_row": round(cap_row, 1),
        },
        state_key=state_key,
    )
