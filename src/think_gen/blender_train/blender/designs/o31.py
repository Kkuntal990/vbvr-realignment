"""O-31 training design: the eval putty capture (card ``O-31-S1``, ``putty_capture``).

Transferred: the eval builder ``review_continued.putty_capture`` run through :mod:`.review`
(maple "clay modeling workbench", black modeling-putty ball keyed per frame in position and
size, art-studio HDRI, top-down orthographic camera), with its putty pieces, their eval
"drawn into the approaching putty" pull-in over the last frames before capture, the clay
roller and the sculpting scraper.

Generalised and changed, each for a stated reason:

* **Every prey colour.** The eval builder keeps only red pieces (``rgb[0] > 150 and
  rgb[1] < 100``): its bench samples come from a red-prey generator configuration. Training
  prey take seven colours, so the pieces are built here (same mesh, same ``surface`` putty
  paint, one material per colour) for every prey; the builder gets the black ball only.
* **Framing.** The eval camera (ortho scale 14.05 for a 12-unit canvas) shows a 40 px source
  ball at ~17 px at 512^2, under the verifier's 24 px floor (defect class 3), and 10 % of all
  clips have a 40 px ball. The camera keeps the eval position and projection and frames the
  canvas (``ORTHO`` units).
* **Ball diameters + ``DELTA`` canvas px.** Even framed tight, a 40 px ball spans 20 px. A
  constant added to every diameter (predator and prey, every frame) keeps every
  smaller-than comparison and every eating step exactly as recorded (``a < b`` iff
  ``a + DELTA < b + DELTA``) while the smallest ball spans ~26 px. A scale factor would keep
  ratios but overlap ~23 % of clips' starting layouts (the generator's minimum gap is 5 px).
* **Starting-layout clearance.** Where the enlarged balls would touch (a source gap under
  ``DELTA + MIN_GAP``), the balls are pushed apart symmetrically until they clear
  (``relax``); the predator's straight moves keep their recorded timing between the moved
  waypoints. Over all 10,000 clips (``scripts/blender_train/o31_register.py``): 1,107 clips
  move, by at most 9.6 canvas px (``audit["relaxed_px"]`` per clip).
* **Props placed by a free-space test.** The eval roller and scraper sat inside the play
  area (canvas (921, 94) and (102, 94)), where training balls can be and where the predator
  grows to 1,000 px. Each prop is put at the first candidate spot (the eval spot, then
  mirrored ones) whose footprint stays clear of every ball's swept disc over the whole clip,
  and left out when none is clear.
* **Colour handling.** Colour carries identity, so the beauty pass uses the Standard view at
  ``EXPOSURE_EV`` and the softbox is centred overhead and enlarged (O-12 lesson: a softbox
  near one edge shades equal paints differently).
* **Black ball subdivided** (two Catmull-Clark levels): the eval sphere's 24 segments show
  as facets on the outline of a ball that grows to the frame size.
* **Lights raised.** The black ball reaches 1,016 px (11.9 units) across; the eval window,
  fill and softbox (z 6-10) would sit inside it. Each is moved out along its direction from
  the table centre to ``LIGHT_Z`` with energy scaled by distance squared.

Identity is checked on frame 0, where every ball is visible (the last frame has only the
black ball).
"""

from __future__ import annotations

import numpy as np

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-31"
VERSION = "o31-v2"
CARD = "O-31-S1"
S = 12 / 1024
DELTA = 14.0  # canvas px added to every ball diameter
MIN_GAP = 3.0  # canvas px kept between enlarged balls in the starting layout
ORTHO = 12.4  # world units across the frame (canvas = 12)
EXPOSURE_EV = -1.0
LIFT = 0.02
LIGHT_Z = 14.0  # every area light at least this high (largest ball top: 11.9)
PULL_FRAMES = 6
PROMPT_RULES = [
    ("In the scene, there is a black ball and several colored balls",
     "On a clay modeling workbench, there is a black putty ball and several colored putty "
     "balls"),
    ("The black ball can eat", "The black putty ball can eat"),
    ("the black ball grows larger", "the black putty ball grows larger"),
]  # fmt: skip
# Prop footprints (half extents, world units) and candidate centres, eval spot first.
ROLLER = (0.17, 0.80)
SCRAPER = (0.28, 0.60)
ROLLER_SPOTS = [(4.8, 4.9), (-4.8, -4.9), (4.8, -4.9), (-4.8, 4.9), (0.0, 5.3), (0.0, -5.3)]
SCRAPER_SPOTS = [(-4.8, 4.9), (4.8, -4.9), (-4.8, -4.9), (4.8, 4.9), (-5.3, 0.0), (5.3, 0.0)]


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def relax(centres: list[list[float]], diam: list[float]) -> tuple[list[list[float]], float]:
    """Push enlarged balls apart until every pair clears by ``MIN_GAP`` canvas px.

    Returns the new centres and the largest displacement (canvas px).
    """
    pts = np.array(centres, float)
    r = (np.asarray(diam, float) + DELTA) / 2
    for _ in range(400):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = pts[j] - pts[i]
                dist = float(np.hypot(*d))
                need = r[i] + r[j] + MIN_GAP
                if dist < need - 1e-6:
                    u = d / dist if dist > 1e-9 else np.array([1.0, 0.0])
                    push = (need - dist) / 2 + 1e-3
                    pts[i] -= u * push
                    pts[j] += u * push
                    moved = True
        pts = np.clip(pts, r[:, None], 1024 - r[:, None])
        if not moved:
            break
    else:
        raise ValueError("starting layout did not clear")
    shift = float(np.max(np.hypot(*(pts - np.asarray(centres, float)).T)))
    return pts.tolist(), shift


def layout(rec: TaskRecord) -> dict:
    """Design-side positions and diameters per frame (canvas px), from the record."""
    sched = rec.scene["schedule"]
    prey = [e for e in rec.entities if e.kind == "prey_ball"]  # eating order
    black = rec.entity("black_ball")
    d0 = black.attrs["initial_size"]
    start = [black.track[0]["x"], black.track[0]["y"]]
    centres, shift = relax(
        [start] + [[e.track[0]["x"], e.track[0]["y"]] for e in prey],
        [d0] + [e.attrs["size"] for e in prey],
    )
    path, diam = [], []
    for f in range(rec.frames):
        pos = centres[0]
        for j, ev in enumerate(sched):
            if f < ev["start"]:
                break
            a, b = centres[j], centres[j + 1]
            u = min(1.0, (f - ev["start"]) / (ev["arrive"] - ev["start"]))
            pos = [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]
        path.append(pos)
        diam.append(d0 * black.track[f]["scale"] + DELTA)
    pieces = []
    for j, e in enumerate(prey):
        arrive = sched[j]["arrive"]
        death = arrive - 1
        rest = centres[j + 1]
        track = []
        for f in range(rec.frames):
            # Eval: drawn into the approaching putty over the last frames, hidden after death.
            t = max(0.0, min(1.0, (f - (death - (PULL_FRAMES - 1))) / PULL_FRAMES))
            c = path[f]
            track.append([rest[0] * (1 - t) + c[0] * t, rest[1] * (1 - t) + c[1] * t])
        pieces.append(
            {"id": e.id, "rgb": list(e.color), "diam": e.attrs["size"] + DELTA, "rest": rest,
             "track": track, "death": death}
        )  # fmt: skip
    return {"path": path, "diam": diam, "pieces": pieces, "relaxed_px": round(shift, 2)}


def swept(lay: dict, step: int = 8) -> np.ndarray:
    """Occupancy (canvas grid of ``step`` px) of every ball over the whole clip."""
    n = 1024 // step
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) * step
    occ = np.zeros((n, n), bool)
    for (x, y), d in zip(lay["path"], lay["diam"]):
        occ |= np.hypot(xx - x, yy - y) <= d / 2 + 6
    for p in lay["pieces"]:
        x, y = p["rest"]
        occ |= np.hypot(xx - x, yy - y) <= p["diam"] / 2 + 6
    return occ


def free_spot(
    occ: np.ndarray, spots: list, half: tuple[float, float], step: int = 8
) -> tuple | None:
    """First candidate centre (world) whose footprint misses ``occ`` (None if none).

    The chosen footprint is marked occupied in ``occ``, so a later prop cannot land on it
    (o31-probe1 put the roller and the scraper on the same spot).
    """
    n = occ.shape[0]
    for wx, wy in spots:
        cx, cy = wx / S + 512, 512 - wy / S
        hx, hy = half[0] / S + 4, half[1] / S + 4
        x0, x1 = int((cx - hx) // step), int((cx + hx) // step) + 1
        y0, y1 = int((cy - hy) // step), int((cy + hy) // step) + 1
        window = (slice(max(0, y0), min(n, y1)), slice(max(0, x0), min(n, x1)))
        if not occ[window].any():
            occ[window] = True
            return (wx, wy)
    return None


def build(rec: TaskRecord, ctx):  # noqa: ANN001, ANN201, PLR0915 - DesignContext -> Built
    """Build the scene for one record (inside Blender)."""
    import bpy
    import render_designs as b
    from review_objects import surface

    from think_gen.blender_train.blender.common import Built, jitter, phrase_map
    from think_gen.blender_train.blender.designs import review

    lay = layout(rec)
    frames = rec.frames
    black = rec.entity("black_ball")
    P = {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "objects": [
            {
                "rgb": [0, 0, 0],
                "birth": 0,
                "death": frames - 1,
                "center": lay["path"][0],
                "size": [lay["diam"][0]] * 2,
                "path": lay["path"],
                "sizes": [[d, d] for d in lay["diam"]],
            }
        ],
        "view_transform": "Standard",
    }
    cam, audit = review.build(P, review.card(CARD))
    scene = bpy.context.scene
    scene.view_settings.exposure = EXPOSURE_EV
    cam.data.ortho_scale = ORTHO
    # Lights above the largest black ball (top up to 11.9 units; the eval lights sit at
    # z 6-10 and would end up inside it): same directions from the table centre, pushed out
    # to z >= LIGHT_Z with energy x distance^2 so the table irradiance is unchanged.
    for ob in scene.objects:
        if ob.type != "LIGHT" or ob.data.type != "AREA":
            continue
        if ob.name.startswith("Close-up softbox"):
            # Centred and enlarged overhead (O-12 lesson), at the eval softbox's distance.
            old = ob.location.length
            ob.location = (0.0, 0.0, LIGHT_Z)
            ob.rotation_euler = (0.0, 0.0, 0.0)
            ob.data.size = 14.0
            ob.data.energy *= (LIGHT_Z / old) ** 2
        elif ob.location.z < LIGHT_Z:
            k = LIGHT_Z / ob.location.z
            ob.location = ob.location * k
            ob.data.energy *= k * k
            ob.data.size *= k
    # Props: move the eval roller and scraper to free spots, or drop them.
    occ = swept(lay)
    props = {}
    for name, half, spots in (
        ("Clay roller", ROLLER, ROLLER_SPOTS),
        ("Clay sculpting scraper", SCRAPER, SCRAPER_SPOTS),
    ):
        ob = bpy.data.objects.get(name)
        spot = free_spot(occ, spots, half)
        if ob is None:
            continue
        if spot is None:
            bpy.data.objects.remove(ob, do_unlink=True)
            props[name] = None
        else:
            ob.location.x, ob.location.y = spot
            props[name] = list(spot)
    # Putty pieces, every colour (the eval mesh and paint).
    entity_objects: dict = {}
    identity_objects: dict = {}
    anchors: dict = {}
    for k, pc in enumerate(lay["pieces"]):
        radius = pc["diam"] * S / 2
        mat = surface("Modeling putty", tuple(pc["rgb"]), 0.73, 95, 0.02)
        ball = b.sphere(f"Putty piece {k + 1}", (*xy(*pc["rest"]), radius + LIFT), radius, mat)
        for f in range(frames):
            ball.location = (*xy(*pc["track"][f]), radius + LIFT)
            ball.keyframe_insert("location", frame=f + 1)
            vis = f <= pc["death"]
            ball.hide_render = ball.hide_viewport = not vis
            ball.keyframe_insert("hide_render", frame=f + 1)
            ball.keyframe_insert("hide_viewport", frame=f + 1)
        entity_objects[pc["id"]] = [ball]
        identity_objects[pc["id"]] = [ball]
        anchors[pc["id"]] = lambda f, pc=pc, r=radius: (*xy(*pc["track"][f]), r + LIFT)
    root = bpy.data.objects["Black modeling putty ball"]
    main = next(o for o in root.children if o.name.startswith("Main putty ball"))
    # The eval's 24-segment sphere shows facets on its outline once the ball grows past a
    # third of the frame (o31-probe2); subdivide it (shape and size unchanged).
    sub = main.modifiers.new("Smooth large putty", "SUBSURF")
    sub.levels = sub.render_levels = 2
    entity_objects["black_ball"] = [root]
    identity_objects["black_ball"] = [main]
    anchors["black_ball"] = lambda f: (*xy(*lay["path"][f]), lay["diam"][f] * S / 2 + LIFT)
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"
    rng = ctx.rng("o31")
    for ob in scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.08)
    bpy.context.view_layer.update()

    def state_key(f: int) -> str:
        x, y = lay["path"][f]
        parts = [f"{x:.2f},{y:.2f},{lay['diam'][f]:.3f}"]
        for pc in lay["pieces"]:
            if f <= pc["death"]:
                parts.append("{:.2f},{:.2f}".format(*pc["track"][f]))
            else:
                parts.append("-")
        return "|".join(parts)

    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        state_key=state_key,
        audit={
            "card": CARD,
            "identity_entities": list(entity_objects),
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "ortho_scale": ORTHO,
            "diameter_delta_px": DELTA,
            "relaxed_px": lay["relaxed_px"],
            "props": props,
            "black_ball": black.id,
            "hdri": audit.get("hdri"),
        },
    )
