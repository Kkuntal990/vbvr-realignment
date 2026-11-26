"""G-7 training design (new, no eval card): a plastics-recycling colour-sorting cell.

Task: move each item into the bin of its colour, one at a time in list order. The natural
scene: a bench-top sorting station in a plastics-recycling workshop. The bins are open
colour-coded collection totes along the back of a steel sorting table; the items are lidded
plastic food pots (round, square or triangular footprint, the record's shape) moulded in the
record's colour; an overhead Cartesian gantry robot (black aluminium extrusion rails, a
moving bridge with an orange cable chain, a carriage with a vertical axis and a black rubber
bellows suction cup) picks each pot and sets it into its tote. No hands, no people.

Concept choice (three candidates, plan 6.3):

1. *Kerbside recycling bins (wheelie bins) with items thrown in* (the Appendix B seed taken
   literally). Rejected: nothing credible carries an item along a straight line into a bin
   without a hand, and a tall bin hides what lies in it, so the answer would be invisible.
2. *Toy blocks tidied into coloured storage boxes on a playroom floor.* Rejected: same
   missing mover; blocks cannot slide into boxes by themselves.
3. *Recycling colour-sorting cell with a pick-and-place gantry* (chosen, the seed's
   recycling bins kept as shallow collection totes). A gantry moves its tool in straight
   lines in plan, exactly the source's routes; a suction cup lifts a pot over the other pots
   and the tote wall and sets it down, so support, motion and stop are all mechanical. Plastic
   is genuinely sorted by colour before shredding, so colour-matched totes are the workflow.

Timing (re-timed, G-3 precedent): one gantry cannot carry item ``k`` over the source's exact
frames (6..12 + 8k) and also travel empty to the next item in the single frame the source
leaves. Each item's cycle keeps the source's 8 frames: the pot is set down one frame before
the source's landing frame ``12 + 8k`` (the cup has risen clear by that frame), the empty
approach and the carry share the rest in proportion to their lengths, and the gantry starts
and ends at a fixed home behind the totes. Order, starts, bins and straight plan routes are
the source's; on every key frame (first, every landing, last) the scene equals the record.
Scale: 1 world unit ~ 7 cm; the source's 0.5 s per item makes the gantry fast: ~2 m/s
while moving, eased peaks of 6-7.5 m/s on the longest moves (probe clips).

Deviations from the source, each for a stated reason:

* **Tote slots** (adapter): the source overlaps the two items of a bin; the shipped record
  puts them side by side (``adapters.g7.slots``).
* **Pots 1.2x the source footprint** (72 px), 0.6 units tall: with the gantry and the props
  behind the table in frame, a 60 px pot spans ~22 px at 512^2 at the back of the table,
  under the verifier's 24 px floor (1.2x: >= 31 px on the probe clips). Starts are >= 72 px
  apart in all 10,000 clips, so the larger pots at most touch.
* **Near-black paints are lifted** to a brightest channel of ``MIN_CHANNEL`` (G-131 rule):
  true black plastic renders 19-27 levels, where shading noise alone moves chromaticity past
  the identity tolerance. Hue is kept; the same paint is used for a tote and its pots.
* **Standard view, -0.7 EV, one softbox centred over the table**, matte paints without a
  specular layer (g7-probe2: a 0.12 layer mirrored the softbox into front-row lids only, a
  grey offset that put a pot 0.04-0.08 in chromaticity from its own tote); colour identity
  is sampled on frame 0 (pots on the table, totes empty, gantry parked at the back), on the
  horizontal tote flanges and pot lids.
* **Context** (behind the table, in frame): a pallet with two strapped bales of crushed
  bottles, a woven sack of coloured plastic flakes, a bench-top shredder, the gantry's
  e-stop box on its back post.
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import bpy
import numpy as np
import render_designs as b
import stage as st

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs.g4 import (
    fit_camera,
    offset_round,
    prism_ring,
    slab,
    solid,
)
from think_gen.blender_train.blender.designs.g4 import task as g4_task
from think_gen.blender_train.record import TaskRecord


def _task_module():
    """``adapters/g7.py`` loaded by path (the adapters package needs pyarrow)."""
    path = Path(__file__).parents[2] / "adapters" / "g7.py"
    spec = importlib.util.spec_from_file_location("blender_train_g7_task", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


task = _task_module()

FAMILY = "G-7"
VERSION = "g7-v2"
S = 12 / 1024  # world units per canvas px (1 unit ~ 7 cm)
POT_SCALE = 1.2
POT_H = 0.6
POT_CORNER = 0.07
TOTE_W, TOTE_D, TOTE_H = 2.3, 1.9, 0.8
TOTE_WALL, TOTE_FLOOR, TOTE_FLANGE = 0.06, 0.06, 0.22
TABLE = (-7.3, -6.9, 7.3, 5.9)  # x0, y0, x1, y1 of the steel table top (z = 0)
RAIL_X, RAIL_Z = 6.6, 3.4
RAIL_Y = (-6.8, 6.0)
POST_Y = (-6.6, 5.8)
HOME = (0.0, 5.25, 2.5)  # cup bottom (x, y, z) when parked
TRAVEL_Z = 1.6  # cup bottom while carrying (pot bottom 0.99: clears pots and tote walls)
RISE_Z = 2.3  # cup bottom one frame after release (clear of the pot it set down)
ROD_LEN = 4.6
CUP_AHEAD = 0.45  # cup axis in front of the bridge axis
GRIP_GAP = 0.03  # cup bottom above the pot rim (the lid stacking ring is 0.025 proud)
EXPOSURE_EV = -0.7  # rendered horizontal paint ~ 0.98 x paint (g7-probe1 at -1.0: ~0.8 x)
ELEVATION = 56.0
LENS = 55.0
MARGIN = 0.03
MIN_CHANNEL = 45
PROMPT_RULES = [
    ("Move each item into the bin that matches its color.",
     "Using the overhead gantry's suction cup, move each plastic pot into the recycling "
     "bin that matches its color."),
    ("Only move items,", "Only move the pots,"),
]  # fmt: skip


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> world xy."""
    return (x - 512) * S, (512 - y) * S


def paint(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Record colour as a plastic paint; near-black lifted to ``MIN_CHANNEL``, hue kept."""
    top = max(rgb)
    if top >= MIN_CHANNEL:
        return tuple(int(v) for v in rgb)
    if top == 0:
        return (MIN_CHANNEL,) * 3
    k = MIN_CHANNEL / top
    return tuple(min(255, round(v * k)) for v in rgb)


def footprint(shape: str) -> np.ndarray:
    """Pot outline in world units about its centre (convex, y up)."""
    h = task.ITEM / 2 * POT_SCALE * S
    if shape == "circle":
        return np.array([[h * math.cos(a), h * math.sin(a)]
                         for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)])  # fmt: skip
    if shape == "square":
        return np.array([[-h, -h], [h, -h], [h, h], [-h, h]])
    return np.array([[-h, -h], [h, -h], [0.0, h]])  # apex up on the canvas = +y in the world


def shrink(P: np.ndarray, d: float) -> np.ndarray:
    """Convex polygon moved ``d`` inwards along every edge (exact inset)."""
    return np.array(g4_task._inset([list(map(float, q)) for q in P], d))


def plastic_material(rgb) -> object:  # noqa: ANN001
    """One matte moulded-plastic paint per colour, shared by a tote and its pots."""
    mat = b.mat(f"Moulded plastic {rgb}", rgb, 0.58)
    # No specular layer (G-131 precedent): in g7-probe2 a 0.12 layer mirrored the overhead
    # softbox into the lids of front-row pots only, adding a grey offset of 8-11 levels, so a
    # pot and its own tote read 0.04-0.08 apart in chromaticity.
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
    return mat


# ----------------------------------------------------------------------------- objects
def pot(name: str, shape: str, rgb, m: dict, parent):  # noqa: ANN001, ANN201
    """A lidded plastic food pot; returns (root, lid)."""
    root = b.root(name)
    root.parent = parent
    plastic = plastic_material(rgb)
    P = footprint(shape)
    core = shrink(P, POT_CORNER) if shape != "circle" else P * 0.93
    rc = POT_CORNER if shape != "circle" else 0.0
    top = offset_round(core, rc) if rc else P
    base = offset_round(core, max(rc - 0.06, 0.005)) if rc else P * 0.86
    # Tapered body: closed prism from the narrower base to the rim.
    n = len(top)
    verts = [(*p, 0.0) for p in base] + [(*p, POT_H - 0.05) for p in top]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    solid(f"{name} tapered body", verts, faces, plastic, root)
    lip_out = offset_round(core, rc + 0.035) if rc else P * 1.05
    prism_ring(f"{name} rolled rim lip", lip_out, top, POT_H - 0.075, POT_H - 0.035, plastic, root)
    lid_loop = offset_round(core, rc + 0.025) if rc else P * 1.035
    lid = slab(f"{name} snap lid", lid_loop, POT_H - 0.034, POT_H, plastic, root)
    ring_in = offset_round(core, rc - 0.03) if rc else P * 0.9
    ring_out = offset_round(core, rc + 0.0) if rc else P * 0.97
    prism_ring(f"{name} lid stacking ring", ring_out, ring_in, POT_H - 0.004, POT_H + 0.025,
               plastic, root)  # fmt: skip
    # Moulded stacking ribs down the body, at the middle of each side (or four on a round pot).
    sides = ([(base[k] + base[(k + 1) % n]) / 2 for k in range(0, n, max(1, n // 4))]
             if not rc else [(P[k] + P[(k + 1) % len(P)]) / 2 for k in range(len(P))])  # fmt: skip
    for q in sides:
        u = q / max(np.linalg.norm(q), 1e-6)
        b.box(f"{name} stacking rib", (q[0] + u[0] * 0.015, q[1] + u[1] * 0.015, POT_H * 0.45),
              (0.06, 0.06, POT_H * 0.6), plastic, root, bevel=0.01)  # fmt: skip
    return root, lid


def tote(name: str, rgb, at: tuple[float, float], m: dict):  # noqa: ANN001, ANN201
    """An open colour-coded collection tote; returns (root, flange)."""
    root = b.root(name, (at[0], at[1], 0.0))
    plastic = plastic_material(rgb)
    hw, hd = TOTE_W / 2, TOTE_D / 2
    rect = np.array([[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]])
    outer_top = offset_round(shrink(rect, 0.15), 0.15)
    outer_bot = offset_round(shrink(rect, 0.21), 0.15)
    inner_top = offset_round(shrink(rect, 0.15 + TOTE_WALL), 0.15)
    inner_bot = offset_round(shrink(rect, 0.21 + TOTE_WALL), 0.15)
    n = len(outer_top)
    verts = [(*p, 0.0) for p in outer_bot] + [(*p, TOTE_H) for p in outer_top]
    verts += [(*p, TOTE_FLOOR) for p in inner_bot] + [(*p, TOTE_H) for p in inner_top]
    o0, o1, i0, i1 = 0, n, 2 * n, 3 * n
    faces = [tuple(range(o0, o0 + n))[::-1], tuple(range(i0, i0 + n))]
    for k in range(n):
        k2 = (k + 1) % n
        faces.append((o0 + k, o0 + k2, o1 + k2, o1 + k))
        faces.append((i0 + k2, i0 + k, i1 + k, i1 + k2))
        faces.append((o1 + k, o1 + k2, i1 + k2, i1 + k))
    solid(f"{name} moulded shell", verts, faces, plastic, root)
    flange = prism_ring(f"{name} flat flange", offset_round(shrink(rect, 0.15), 0.15 + TOTE_FLANGE),
                        outer_top, TOTE_H - 0.06, TOTE_H + 0.012, plastic, root)  # fmt: skip
    slot = b.mat("Tote handle slot shadow", (30, 30, 32), 0.8)
    for sx in (-1, 1):
        b.box(f"{name} hand-hold slot", (sx * (hw - 0.02), 0, TOTE_H - 0.22), (0.05, 0.7, 0.16),
              slot, root, bevel=0.02)  # fmt: skip
        for ry in (-0.55, 0.55):
            b.box(f"{name} wall rib", (sx * (hw - 0.03), ry, TOTE_H / 2 - 0.05),
                  (0.05, 0.06, TOTE_H - 0.3), plastic, root, bevel=0.01)  # fmt: skip
    for ry in (-1, 1):
        b.box(f"{name} end rib", (0, ry * (hd - 0.03), TOTE_H / 2 - 0.05),
              (TOTE_W - 0.6, 0.05, 0.08), plastic, root, bevel=0.01)  # fmt: skip
    return root, flange


def gantry(m: dict) -> dict:
    """Static frame and the three moving parts (bridge, carriage, vertical axis)."""
    alu = b.mat("Black anodised extrusion", (34, 35, 38), 0.4, 0.6)
    slot_mat = b.mat("Extrusion T-slot", (14, 14, 15), 0.6)
    chain = b.mat("Orange cable chain", (226, 110, 24), 0.5)
    y0, y1 = RAIL_Y
    for sx in (-1, 1):
        x = sx * RAIL_X
        b.box("Gantry rail extrusion", (x, (y0 + y1) / 2, RAIL_Z), (0.36, y1 - y0, 0.36), alu,
              bevel=0.02)  # fmt: skip
        b.box("Gantry rail T-slot", (x - sx * 0.181, (y0 + y1) / 2, RAIL_Z), (0.01, y1 - y0, 0.08),
              slot_mat, bevel=0)  # fmt: skip
        b.box("Linear guide rail", (x, (y0 + y1) / 2, RAIL_Z + 0.2), (0.14, y1 - y0, 0.06),
              m["steel"], bevel=0.01)  # fmt: skip
        for y in POST_Y:  # posts bolted to the table corners
            b.box("Gantry post", (x, y, RAIL_Z / 2), (0.36, 0.36, RAIL_Z), alu, bevel=0.02)
            b.box("Gantry post foot plate", (x, y, 0.02), (0.7, 0.7, 0.04), m["steel"], bevel=0.01)
            for bx, by in ((0.25, 0.25), (-0.25, 0.25), (0.25, -0.25), (-0.25, -0.25)):
                b.cyl("Foot plate bolt", (x + bx, y + by, 0.05), 0.04, 0.03, m["steel"])
        b.box("Cable chain tray", (x + sx * 0.32, (y0 + y1) / 2, RAIL_Z - 0.1),
              (0.22, y1 - y0, 0.06), m["steel"], bevel=0.005)  # fmt: skip
    # Emergency stop box on the back right post.
    eb = b.root("Emergency stop box", (RAIL_X, POST_Y[1], 2.0))
    b.box("E-stop housing", (-0.32, 0, 0), (0.3, 0.5, 0.6), b.mat("Signal yellow", (230, 190, 30),
          0.5), eb, bevel=0.03)  # fmt: skip
    b.cyl("E-stop mushroom button", (-0.5, 0, 0.05), 0.15, 0.1, b.mat("E-stop red", (200, 25, 25),
          0.4), eb, axis="X")  # fmt: skip
    bridge = b.root("Gantry bridge")
    b.box("Bridge extrusion", (0, 0, RAIL_Z + 0.45), (2 * RAIL_X + 0.5, 0.4, 0.4), alu, bridge,
          bevel=0.02)  # fmt: skip
    for sx in (-1, 1):
        b.box("Bridge end carriage", (sx * RAIL_X, 0, RAIL_Z + 0.3), (0.5, 0.7, 0.2), m["steel"],
              bridge, bevel=0.03)  # fmt: skip
    b.box("Bridge cable chain", (0, 0.32, RAIL_Z + 0.55), (2 * RAIL_X - 1.0, 0.2, 0.18), chain,
          bridge, bevel=0.03)  # fmt: skip
    carriage = b.root("Gantry carriage")
    b.box("Carriage plate", (0, -0.28, RAIL_Z + 0.45), (0.7, 0.1, 0.7), m["alu"], carriage,
          bevel=0.02)  # fmt: skip
    b.box("Z-axis motor", (0, -0.45, RAIL_Z + 1.0), (0.35, 0.35, 0.5), alu, carriage, bevel=0.03)
    zaxis = b.root("Gantry vertical axis")
    b.box("Vertical axis tube", (0, -0.45, ROD_LEN / 2 + 0.2), (0.16, 0.16, ROD_LEN), m["alu"],
          zaxis, bevel=0.015)  # fmt: skip
    b.lathe("Suction cup bellows",
            [(0.0, 0.03), (0.02, 0.17), (0.06, 0.12), (0.1, 0.16), (0.14, 0.1), (0.2, 0.06),
             (0.22, 0.05)], b.mat("Black rubber suction cup", (24, 24, 25), 0.8), zaxis,
            center=(0, -0.45, 0.0), n=32)  # fmt: skip
    b.tube("Vacuum hose", [(0.1, -0.45, 0.25), (0.25, -0.45, 0.8), (0.18, -0.45, ROD_LEN)],
           0.04, b.mat("Clear vacuum hose", (180, 200, 205), 0.2, transmission=0.4), zaxis)
    return {"bridge": bridge, "carriage": carriage, "zaxis": zaxis}


def setting(m: dict, rng) -> None:  # noqa: ANN001
    """Workshop floor and wall, steel sorting table, recycling-workshop props off the table."""
    x0, y0, x1, y1 = TABLE
    b.box("Steel sorting table top", ((x0 + x1) / 2, (y0 + y1) / 2, -0.08),
          (x1 - x0, y1 - y0, 0.16), st.a.surface("Brushed steel table", (150, 154, 156), 0.42,
                                                 140, 0.04, metal=0.6), bevel=0.03)  # fmt: skip
    for x in (x0 + 0.3, x1 - 0.3):
        for y in (y0 + 0.3, y1 - 0.3):
            b.box("Table leg", (x, y, -6.6), (0.3, 0.3, 13.0), m["steel"], bevel=0.02)
    b.box("Workshop floor", (0, 0, -13.1), (80, 80, 0.2), m["concrete"], bevel=0)
    wall = st.a.surface("Painted block wall", (196, 198, 192), 0.9, 30, 0.08)
    b.box("Workshop back wall", (0, 15.0, 0), (80, 0.3, 40), wall, bevel=0)
    # Pallet with two strapped bales of crushed bottles on the floor behind the table, left.
    bale = b.root("Bales of crushed bottles", (-5.4 + rng.uniform(-0.3, 0.3), 8.8, -13.0))
    b.box("Wooden pallet", (0, 0, 0.3), (4.0, 3.2, 0.6), m["ply"], bale, bevel=0.03)
    crushed = st.a.surface("Crushed bottle bale", (120, 150, 168), 0.6, 45, 0.6)
    strap = b.mat("Black bale strap", (20, 20, 22), 0.6)
    for k in range(2):
        z = 0.6 + 2.55 + k * 5.1
        b.box("Crushed bottle bale", (0, 0, z), (3.6, 2.8, 5.0), crushed, bale, bevel=0.15)
        for sx in (-1.0, 0.0, 1.0):
            b.box("Bale strap", (sx, 0, z), (0.08, 2.86, 5.06), strap, bale, bevel=0)
    # Woven sack of shredded coloured flakes on the floor behind the table.
    sack = b.root("Woven sack of plastic flakes", (2.6 + rng.uniform(-0.3, 0.3), 8.6, -13.0))
    b.cyl("Woven polypropylene sack", (0, 0, 6.0), 2.2, 12.0, st.a.surface(
        "Woven sack", (214, 210, 196), 0.85, 160, 0.2), sack, vertices=24)  # fmt: skip
    flake_rng = np.random.default_rng(int(rng.random() * 1e6))
    cols = [(200, 60, 50), (40, 110, 190), (60, 160, 70), (230, 200, 60), (240, 240, 235)]
    for k in range(40):
        a, r = flake_rng.uniform(0, 2 * math.pi), flake_rng.uniform(0, 1.9)
        c = cols[k % len(cols)]
        f = b.box("Plastic flake", (r * math.cos(a), r * math.sin(a), 12.02), (0.22, 0.14, 0.03),
                  b.mat(f"Flake {c}", c, 0.5), sack, bevel=0)  # fmt: skip
        f.rotation_euler.z = flake_rng.uniform(0, math.pi)
    # Bench-top shredder (hopper, motor housing) at the back right.
    sh = b.root("Plastic shredder", (5.6, 7.4, 0.0))
    b.box("Shredder stand", (0, 0, -6.5), (2.6, 2.6, 13.0), m["steel"], sh, bevel=0.03)
    b.box("Shredder motor housing", (0, 0, 1.0), (2.4, 2.4, 2.0), b.mat("Machine green",
          (40, 96, 74), 0.5), sh, bevel=0.08)  # fmt: skip
    b.box("Shredder hopper", (0, 0, 2.7), (2.2, 2.2, 1.4), m["steel"], sh, bevel=0.04)
    b.box("Shredder hopper mouth", (0, 0, 3.41), (1.9, 1.9, 0.02), m["black"], sh, bevel=0)


def lights(rng) -> None:  # noqa: ANN001
    """HDRI room light plus one softbox centred over the table, pointing down."""
    b.studio("art_studio_2k.hdr", jitter(rng, 0.5, 0.1))
    for name in ("Large window", "Soft fill"):
        ob = bpy.data.objects.get(name)
        if ob is not None:
            bpy.data.objects.remove(ob, do_unlink=True)
    b.area("Close-up softbox", (0.0, -1.5, 13.0), jitter(rng, 2600, 0.08), 15, (0, -1.5, 0),
           (1, 0.98, 0.95))  # fmt: skip


# ----------------------------------------------------------------------------- motion
def _ease(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def plan(rec: TaskRecord) -> tuple[list[tuple], dict[str, list[tuple]]]:
    """Per-frame cup position (x, y, z_bottom) and per-item pot position (x, y, z_bottom)."""
    items = [e for e in rec.entities if e.role == "task"]
    n = len(items)
    F = rec.frames
    start = [np.array(xy(e.track[0]["x"], e.track[0]["y"])) for e in items]
    end = [np.array(xy(e.track[-1]["x"], e.track[-1]["y"])) for e in items]
    grip_table, release_tote = POT_H + GRIP_GAP, TOTE_FLOOR + POT_H + GRIP_GAP
    keys: list[tuple[int, np.ndarray, float]] = [(0, np.array(HOME[:2]), HOME[2])]
    carry: list[tuple[int, int]] = []
    for k in range(n):
        land = task.land_frame(k) - 1  # one frame before the source's landing frame
        if k == 0:
            t0, frm = 0, np.array(HOME[:2])
            budget = land - 1  # approach + carry frames (one frame to grip)
        else:
            t0, frm = land - 7, end[k - 1]  # the cup risen over the previous tote
            keys.append((t0, frm, RISE_Z))
            budget = 6
        da = float(np.linalg.norm(start[k] - frm))
        dc = float(np.linalg.norm(end[k] - start[k]))
        lo_c = 3 if k else 4
        c = int(min(budget - 2, max(lo_c, round(budget * dc / max(da + dc, 1e-6)))))
        a = budget - c
        grip = t0 + a + 1
        keys.append((t0 + a, start[k], TRAVEL_Z))
        keys.append((grip, start[k], grip_table))
        carry.append((grip, land))
        keys.append((land, end[k], release_tote))
    keys.append((task.land_frame(n - 1), end[-1], RISE_Z))
    keys.append((min(F - 1, task.land_frame(n - 1) + 3), np.array(HOME[:2]), HOME[2]))
    keys.append((F - 1, np.array(HOME[:2]), HOME[2]))
    cup: list[tuple] = []
    for f in range(F):
        prev = max((kk for kk in keys if kk[0] <= f), key=lambda kk: kk[0])
        nxt = min((kk for kk in keys if kk[0] >= f), key=lambda kk: kk[0])
        if nxt[0] == prev[0]:
            p, z = prev[1], prev[2]
        else:
            u = _ease((f - prev[0]) / (nxt[0] - prev[0]))
            p = prev[1] + (nxt[1] - prev[1]) * u
            z = prev[2] + (nxt[2] - prev[2]) * u
        cup.append((float(p[0]), float(p[1]), float(z)))
    # Carry: lift, straight plan move, lower (the pot hangs from the cup).
    for k, (g, land) in enumerate(carry):
        span = land - g
        for f in range(g + 1, land):
            u = (f - g) / span
            p = start[k] + (end[k] - start[k]) * _ease((u - 0.12) / 0.76)
            z = TRAVEL_Z if 0.2 <= u <= 0.8 else (
                grip_table + (TRAVEL_Z - grip_table) * min(1.0, u / 0.2) if u < 0.2
                else release_tote + (TRAVEL_Z - release_tote) * min(1.0, (1 - u) / 0.2))
            cup[f] = (float(p[0]), float(p[1]), float(z))
    pots: dict[str, list[tuple]] = {}
    for k, e in enumerate(items):
        g, land = carry[k]
        track = []
        for f in range(F):
            if f <= g:
                track.append((float(start[k][0]), float(start[k][1]), 0.0))
            elif f >= land:
                track.append((float(end[k][0]), float(end[k][1]), TOTE_FLOOR))
            else:
                cx, cy, cz = cup[f]
                track.append((cx, cy, cz - POT_H - GRIP_GAP))
        pots[e.id] = track
    return cup, pots


# ----------------------------------------------------------------------------- build
def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the sorting cell for one record."""
    rng = ctx.rng("g7")
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    m = st.mats()
    setting(m, rng)
    parts = gantry(m)
    cup, pots = plan(rec)
    entity_objects, identity_objects, anchors = {}, {}, {}
    pts = []
    for e in rec.entities:
        if e.role != "marker":
            continue
        bx, by = xy(e.track[0]["x"], e.track[0]["y"])
        root, flange = tote(f"Collection tote {e.id}", paint(e.color), (bx, by), m)
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [flange]
        anchors[e.id] = lambda f, p=(bx, by - TOTE_D / 2 + 0.05, TOTE_H): p
        pts += [(bx + sx * (TOTE_W / 2 + TOTE_FLANGE), by + sy * (TOTE_D / 2 + TOTE_FLANGE), z)
                for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, TOTE_H)]  # fmt: skip
    for e in rec.entities:
        if e.role != "task":
            continue
        root, lid = pot(f"Plastic pot {e.id}", e.attrs["shape"], paint(e.color), m, None)
        for f, (x, y, z) in enumerate(pots[e.id]):
            root.location = (x, y, z)
            root.keyframe_insert("location", frame=f + 1)
        entity_objects[e.id] = [root]
        identity_objects[e.id] = [lid]
        track = e.track

        def anchor(f: int, track=track) -> tuple[float, float, float]:
            x, y = xy(track[f]["x"], track[f]["y"])
            done = (track[f]["x"], track[f]["y"]) == (track[-1]["x"], track[-1]["y"])
            return (x, y, (TOTE_FLOOR if done else 0.0) + POT_H / 2)

        anchors[e.id] = anchor
        P = footprint(e.attrs["shape"])
        for s in (e.track[0], e.track[-1]):
            x, y = xy(s["x"], s["y"])
            pts += [(x + q[0], y + q[1], z) for q in P for z in (0.0, POT_H)]
    for f, (x, y, z) in enumerate(cup):
        # The cup hangs CUP_AHEAD in front of the bridge axis (on the carriage's front face).
        yb = y + CUP_AHEAD
        parts["bridge"].location = (0.0, yb, 0.0)
        parts["bridge"].keyframe_insert("location", frame=f + 1)
        parts["carriage"].location = (x, yb, 0.0)
        parts["carriage"].keyframe_insert("location", frame=f + 1)
        parts["zaxis"].location = (x, yb, z)
        parts["zaxis"].keyframe_insert("location", frame=f + 1)
    for ob in scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
    lights(rng)
    # The parked cup and bridge and the back ends of both rails are in frame, so the gantry
    # reads as a machine on frame 0 (g7-probe1 parked it out of frame).
    pts += [(HOME[0], HOME[1], HOME[2]), (HOME[0], HOME[1] + CUP_AHEAD, RAIL_Z + 0.65)]
    pts += [(sx * RAIL_X, POST_Y[1], RAIL_Z) for sx in (-1, 1)]
    cam = fit_camera(np.array(pts), ELEVATION + rng.uniform(-1.5, 1.5), LENS, MARGIN)

    def key(f: int) -> str:
        return json.dumps([[round(v, 4) for v in cup[f]]]
                          + [[round(v, 4) for v in pots[k][f]] for k in sorted(pots)])  # fmt: skip

    ids = sorted(entity_objects)
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, PROMPT_RULES),
        identity_objects=identity_objects,
        audit={
            "identity_entities": ids,
            "identity_frame": 0,
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "paint": {e.id: list(paint(e.color)) for e in rec.entities},
            "retimed": True,
            "cup_track": [[round(v, 3) for v in c] for c in cup],
        },
        state_key=key,
    )
