"""O-17 training design (new): two birefringent film filters on a polarised-light box.

Scene. An optics bench in a teaching lab: a slim LED light pad with a grey polarising sheet
laid over its glowing area; two round filters (coloured retarder film clamped in black
anodised rings with a knurled grip band and a bright machined lip) slide over the sheet,
each held at the end of a flat black arm from its own motorised linear stage (extruded
rail, lead screw, carriage with a riser bracket, stepper motor) standing on the bench
beyond the pad. Ring B rides one ring-height above ring A, so it passes over A and the two
films stack where they overlap. Around the pad: the stage controller with its cables, a
spare circular polariser, a tape dispenser with a roll of clear cellophane tape (the
classic birefringent material), a box of film sheets and a lab notebook with a pencil, and
an equipment shelf behind. The camera carries the analyser (a polarising filter on the
lens, not visible). Oblique perspective camera framing the whole pad; Standard view.

Three concepts considered (physical plausibility first):

1. **Plain colour gels on a light table** (seed, setting S26). Two gels can slide over each
   other on a light table, but stacked absorbing filters transmit the PRODUCT of their
   transmissions, always darker than either. The record's "subtractive" colour is the
   generator's ``255 - norm(c1 + c2)``: it has a channel above the darker source's on
   6,099 / 10,000 clips and above BOTH sources' on 2,757 (the plan's register row). Showing
   it on plain gels would be a silently non-physical render; showing the product would
   change the answer. Rejected.
2. **Overprinted transparent inks on proofing film** (printmaking bench). Overprints are
   also multiplicative, and printed inks cannot move toward each other. Rejected.
3. **Birefringent (retarder) film between polarisers - chosen.** On a polarised light box
   viewed through an analyser, each film shows an interference colour set by its
   retardation, and where two films overlap the colour is set by their COMBINED
   retardation: a new colour that is not the product of the two and can be brighter than
   either in any channel. That is exactly the relation the record has (a fixed third colour
   per pair, sometimes brighter than both), so the copied colour has a credible physical
   carrier. Motion: each filter is pushed along the line joining the two centres by a
   motorised linear stage through a rigid arm that trails behind it (never over the other
   filter's path); ring A slides on the sheet, ring B is cantilevered just above A.

**How the copied colour is shown (task rule, stated, not physics):** the light passes
through both films in the overlap. Each film's transmission is its own colour, except where
the shading point lies over the other film's bore, where it is ``sqrt(lin(M))``; the stack
then transmits exactly ``lin(M)``, M = ``objects[2].color`` copied from the record (never
derived). The "inside the other" test reads the shading point in the other film's object
space, so it follows the animation. The pad displays ~0.97 linear white, so each single
film shows its own source colour and the overlap shows M (checked by
``scripts/blender_train/o17_mix_check.py``: rendered overlap against the rule and against
the physical product).

Sibling distinction: O-16 (In-Domain, same generator, additive) is coloured spotlight pools
on a theatre stage seen top-down; here the objects are hand-size filter holders on a lab
light box. Separation rule (Out-of-Domain cards compared): O-2 paint dollops on a palette
paper, G-136 taped loops with LEGO bricks, G-250 acrylic quilting templates on a bench,
G-222 rubber balls, O-27 air hockey, G-273 glass density tanks, O-54 water-level interlock;
none uses a light box, filters, rings on stage arms or an optics-bench kit.

Mask proxies (O-16 pattern): a filter's coloured region is a lit film, so each disc and the
overlap get a flat polygon just above its film (the overlap above film B) that only the mask
pass sees (transparent to every Cycles ray); they follow the record and are the colour-identity
regions. Probes: o17-probe1 (v1), o17-probe2 (v2: film gloss 0.02, opaque film sleeves).
"""

from __future__ import annotations

import json
import math

import bpy
import render_designs as b
import stage as st
from kits import annulus
from mathutils import Vector

from think_gen.blender_train.blender.common import Built, DesignContext, constant_keys, jitter
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-17"
VERSION = "o17-v2"
S = 0.5 / 120.0  # world units (dm) per canvas px: the 120 px source disc is a 10 cm filter
R_BORE = 117 * S  # visible film radius (ring bore)
R_FILM = 120 * S  # film disc, its edge clamped under the ring
R_RING = 128 * S  # ring outer radius
PAD_HALF = 560 * S  # glowing area: the canvas plus 48 px
PAD_FRAME = 0.16  # aluminium bezel width
PAD_T = 0.08  # pad thickness; the diffuser top is the world plane z = 0, the bench z = -PAD_T
BEZEL_H = 0.006
SHEET_Z = 0.008  # polariser sheet, lying over the diffuser and the bezel
RING_H = 0.026
RING_GAP = 0.009  # ring B's underside clears ring A's top (and A's clamp block)
Z_A = SHEET_Z + 0.0015  # ring A underside (slides on the sheet)
Z_B = Z_A + RING_H + RING_GAP
FILM_Z = {"disc_a": Z_A + RING_H * 0.5, "disc_b": Z_B + RING_H * 0.5}
PROXY_DZ = 0.003  # mask proxies just above their film (the lens above film B)
ARM_W, ARM_T = 0.09, 0.02
CARR_L, CARR_W, CARR_H = 0.46, 0.40, 0.12
RAIL_W, RAIL_H = 0.30, 0.25
CLEAR = 0.12  # the arm's drop bracket stops this far outside the pad frame at the merge
EDGE = 0.003  # smooth step at the "over the other film" boundary
GLOSS = 0.02  # share of a film's surface that reflects (o17-probe1: 0.03 at roughness 0.12
# left a faint mottle on the films)
SHEET_T = 0.42  # polariser sheet transmission (neutral grey)
SHEET_GLOSS = 0.05
PAD_DISPLAY = 0.97  # linear value the bare pad displays through the sheet
ELEVATION = 52.0
LENS = 50.0
PROMPT_RULES = [("balls", "filter discs")]
PROMPT_RULES_SINGULAR = [(" ball ", " filter disc ")]


def xy(q: tuple[float, float]) -> tuple[float, float]:
    """Canvas px -> pad xy (world units, pad centred at the origin)."""
    return ((q[0] - 512) * S, (512 - q[1]) * S)


def lin(c: list[int]) -> tuple[float, float, float]:
    """sRGB 0-255 -> linear 0-1."""
    out = []
    for v in c[:3]:
        v = v / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def key_frames(rec: TaskRecord) -> list[int]:
    """The runtime's mask frames (first, last, events)."""
    fs = {0, rec.frames - 1}
    fs.update(int(e["frame"]) for e in rec.events if 0 <= int(e["frame"]) < rec.frames)
    return sorted(fs)


def prompt_rules(text: str) -> list[tuple[str, str]]:
    """The phrase rules for one v8 prompt (all four O-17 templates say "balls"; two of them
    also name the merged "ball")."""
    rules = list(PROMPT_RULES)
    if " ball " in text.replace("balls", "filter discs"):
        rules += PROMPT_RULES_SINGULAR
    return rules


def natural_prompt(text: str) -> str:
    """v8 prompt with the design's vocabulary (every rule must match)."""
    for old, new in prompt_rules(text):
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


def edge_distance(p: tuple[float, float], d: tuple[float, float], half: float) -> float:
    """Distance from ``p`` (inside the square |x|,|y| <= half) to its boundary along ``d``."""
    ts = []
    for k in (0, 1):
        if abs(d[k]) > 1e-9:
            ts.append(((half if d[k] > 0 else -half) - p[k]) / d[k])
    return min(t for t in ts if t >= 0)


# ----------------------------------------------------------------------------- materials


def _clear(mat) -> tuple:
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    for n in list(nodes):
        if n.type != "OUTPUT_MATERIAL":
            nodes.remove(n)
    return mat.node_tree.nodes, mat.node_tree.links, out


def film_material(name: str, own: list[int], mix: list[int], other, r: float):
    """Transparent film: ``own`` colour, ``sqrt(mix)`` where it lies over ``other``'s bore."""
    mat = bpy.data.materials.new(name)
    nodes, links, out = _clear(mat)
    tc = nodes.new("ShaderNodeTexCoord")
    tc.object = other
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs[0])
    comb = nodes.new("ShaderNodeCombineXYZ")
    links.new(sep.outputs["X"], comb.inputs["X"])
    links.new(sep.outputs["Y"], comb.inputs["Y"])
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    links.new(comb.outputs[0], length.inputs[0])
    inside = nodes.new("ShaderNodeMapRange")
    inside.interpolation_type = "SMOOTHSTEP"
    inside.clamp = True
    inside.inputs["From Min"].default_value = r - EDGE
    inside.inputs["From Max"].default_value = r + EDGE
    inside.inputs["To Min"].default_value = 1.0
    inside.inputs["To Max"].default_value = 0.0
    links.new(length.outputs["Value"], inside.inputs["Value"])
    own_l = lin(own)
    root_mix = [math.sqrt(v) for v in lin(mix)]
    col = nodes.new("ShaderNodeVectorMath")
    col.operation = "MULTIPLY_ADD"
    links.new(inside.outputs["Result"], col.inputs[0])
    col.inputs[1].default_value = tuple(h - o for h, o in zip(root_mix, own_l))
    col.inputs[2].default_value = own_l
    clear = nodes.new("ShaderNodeBsdfTransparent")
    links.new(col.outputs[0], clear.inputs["Color"])
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.04
    shader = nodes.new("ShaderNodeMixShader")
    shader.inputs[0].default_value = GLOSS
    links.new(clear.outputs[0], shader.inputs[1])
    links.new(gloss.outputs[0], shader.inputs[2])
    links.new(shader.outputs[0], out.inputs["Surface"])
    return mat


def sheet_material():
    """Neutral grey polariser sheet: mostly transmission, a little sheen."""
    mat = bpy.data.materials.new("O-17 polarising sheet")
    nodes, links, out = _clear(mat)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (SHEET_T, SHEET_T, SHEET_T, 1.0)
    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = 0.22
    shader = nodes.new("ShaderNodeMixShader")
    shader.inputs[0].default_value = SHEET_GLOSS
    links.new(clear.outputs[0], shader.inputs[1])
    links.new(gloss.outputs[0], shader.inputs[2])
    links.new(shader.outputs[0], out.inputs["Surface"])
    return mat


def panel_material():
    """The pad's diffuser: white emission, bright enough that pad + sheet shows ~0.97."""
    mat = bpy.data.materials.new("O-17 LED panel diffuser")
    nodes, links, out = _clear(mat)
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    emit.inputs["Strength"].default_value = PAD_DISPLAY / (SHEET_T * (1 - SHEET_GLOSS))
    links.new(emit.outputs[0], out.inputs["Surface"])
    return mat


def proxy_material():
    """Invisible to Cycles; the flat mask pass paints it."""
    mat = bpy.data.materials.get("O-17 mask proxy (invisible)")
    if mat is None:
        mat = bpy.data.materials.new("O-17 mask proxy (invisible)")
        nodes, links, out = _clear(mat)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        links.new(clear.outputs[0], out.inputs["Surface"])
    return mat


def grip_material():
    """Dark anodised steel with a fine bump (the knurled grip band)."""
    return b.mat("O-17 knurled grip", (34, 35, 38), 0.5, 0.5, noise=0.6)


# ----------------------------------------------------------------------------- geometry


def disc_mesh(name: str, r: float, z: float, material, parent=None, n: int = 96):
    """A flat disc (one n-gon) centred on its object origin, ``z`` above its parent."""
    verts = [
        (r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n), 0.0) for i in range(n)
    ]
    ob = b.mesh(name, verts, [list(range(n))], material, parent)
    ob.location = (0.0, 0.0, z)
    return ob


def proxy(name: str, outline: list[tuple[float, float]]):
    """A flat polygon (local xy) that only the mask pass sees."""
    verts = [(x, y, 0.0) for x, y in outline]
    ob = b.mesh(name, verts, [list(range(len(verts)))], proxy_material())
    for attr in (
        "visible_shadow",
        "visible_diffuse",
        "visible_glossy",
        "visible_transmission",
        "visible_volume_scatter",
    ):
        setattr(ob, attr, False)
    return ob


def circle(r: float, n: int = 72) -> list[tuple[float, float]]:
    """Outline of a circle of radius ``r`` about the origin."""
    return [(r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n)) for i in range(n)]


def key_visible(ob, on: set[int], frames: int) -> None:
    """``hide_render`` keyed per frame (0-based ``on`` frames visible)."""
    for f in range(frames):
        ob.hide_render = f not in on
        ob.keyframe_insert("hide_render", frame=f + 1)


def oriented_box(name, centre, size, yaw, material, parent=None, bevel=0.01):
    """``b.box`` turned by ``yaw`` about z (size is along / across / up)."""
    ob = b.box(name, centre, size, material, parent, bevel=bevel)
    ob.rotation_euler.z = yaw
    return ob


def holder(name: str, z0: float, yaw: float, bracket_x: float, m: dict):
    """One filter holder on its stage arm; returns (root, film).

    The root (an empty at the filter centre, z = 0 the diffuser plane) is turned so its +x
    points away from the other filter, towards this holder's stage. Ring, film, clamp, arm,
    drop bracket and carriage are children, so the assembly moves rigidly with the root.
    ``bracket_x`` is the local x of the drop bracket (just outside the pad at the merge).
    """
    root = b.root(f"{name} filter holder")
    root.rotation_euler.z = yaw
    ring_mat = b.mat("O-17 black anodised aluminium", (24, 25, 28), 0.36, 0.55)
    lip_mat = b.mat("O-17 machined aluminium lip", (176, 180, 184), 0.25, 0.9)
    annulus(f"{name} filter ring", R_BORE, R_RING, z0, z0 + RING_H, ring_mat, root, n=96)
    annulus(
        f"{name} knurled grip band",
        R_RING - 0.002,
        R_RING + 0.006,
        z0 + 0.006,
        z0 + RING_H - 0.006,
        grip_material(),
        root,
        n=96,
    )
    annulus(
        f"{name} machined lip",
        R_BORE - 0.003,
        R_BORE + 0.012,
        z0 + RING_H,
        z0 + RING_H + 0.002,
        lip_mat,
        root,
        n=96,
    )
    film = disc_mesh(f"{name} retarder film", R_FILM, z0 + RING_H * 0.5, None, root)
    # Clamp block where the arm meets the ring, with two cap screws (outside the other
    # ring's footprint at the merge: its inner end is at R_RING - 0.01).
    cx = R_RING + 0.07
    b.box(
        f"{name} arm clamp block",
        (cx, 0.0, z0 + RING_H / 2),
        (0.16, 0.15, RING_H),
        ring_mat,
        root,
        bevel=0.006,
    )
    for dy in (-0.04, 0.04):
        b.cyl(
            f"{name} clamp cap screw",
            (cx + 0.02, dy, z0 + RING_H + 0.004),
            0.018,
            0.008,
            m["steel"],
            root,
            vertices=16,
        )
    # Flat arm along the ring's upper half, from the clamp to the drop bracket.
    arm_z = z0 + RING_H - ARM_T / 2
    x0 = cx + 0.04
    b.box(
        f"{name} stage arm",
        ((x0 + bracket_x) / 2, 0.0, arm_z),
        (bracket_x - x0, ARM_W, ARM_T),
        ring_mat,
        root,
        bevel=0.004,
    )
    # Carriage riding on the rail, and the bracket dropping from its inner face to the arm.
    carr_z = -PAD_T + RAIL_H + CARR_H / 2
    b.box(
        f"{name} stage carriage",
        (bracket_x + CARR_L / 2, 0.0, carr_z),
        (CARR_L, CARR_W, CARR_H),
        m["black_ptd"],
        root,
        bevel=0.012,
    )
    top = carr_z + CARR_H / 2
    b.box(
        f"{name} drop bracket",
        (bracket_x - 0.02, 0.0, (top + arm_z - ARM_T / 2) / 2),
        (0.05, 0.18, top - arm_z + ARM_T / 2),
        m["alu"],
        root,
        bevel=0.006,
    )
    for dx in (0.12, CARR_L - 0.1):
        for dy in (-0.13, 0.13):
            b.cyl(
                f"{name} carriage screw",
                (bracket_x + dx, dy, top + 0.004),
                0.016,
                0.008,
                m["steel"],
                root,
                vertices=12,
            )
    return root, film


def stage_rail(
    name: str, start: tuple[float, float], d: tuple[float, float], length: float, m: dict
) -> None:
    """Static linear stage on the bench: rail from ``start`` along ``d``, motor at the end."""
    yaw = math.atan2(d[1], d[0])
    z = -PAD_T  # bench top

    def at(k: float) -> tuple[float, float]:
        return (start[0] + d[0] * k, start[1] + d[1] * k)

    oriented_box(
        f"{name} extruded rail",
        (*at(length / 2), z + RAIL_H / 2),
        (length, RAIL_W, RAIL_H),
        yaw,
        m["alu"],
        bevel=0.012,
    )
    oriented_box(
        f"{name} rail slot",
        (*at(length / 2), z + RAIL_H + 0.001),
        (length - 0.12, 0.07, 0.004),
        yaw,
        m["black_ptd"],
        bevel=0,
    )
    screw = b.cyl(
        f"{name} lead screw",
        (*at(length / 2), z + RAIL_H + 0.016),
        0.014,
        length - 0.14,
        m["steel"],
        axis="X",
        vertices=12,
    )
    screw.rotation_euler.z = yaw
    oriented_box(
        f"{name} stepper motor",
        (*at(length + 0.24), z + 0.21),
        (0.42, 0.42, 0.42),
        yaw,
        m["black_ptd"],
        bevel=0.02,
    )
    oriented_box(
        f"{name} motor end cap",
        (*at(length + 0.47), z + 0.21),
        (0.05, 0.43, 0.43),
        yaw,
        m["alu"],
        bevel=0.01,
    )
    for k in (0.0, length + 0.015):
        oriented_box(
            f"{name} rail end plate",
            (*at(k), z + RAIL_H / 2 + 0.02),
            (0.03, RAIL_W + 0.06, RAIL_H + 0.04),
            yaw,
            m["black_ptd"],
            bevel=0.006,
        )


def light_pad(m: dict) -> None:
    """Slim LED light pad: aluminium body and bezel, diffuser, a polariser sheet on top."""
    half = PAD_HALF + PAD_FRAME
    b.box(
        "LED light pad body", (0, 0, -PAD_T / 2), (2 * half, 2 * half, PAD_T), m["alu"], bevel=0.03
    )
    for sx, sy, w, d in (
        (0, 1, 2 * half, PAD_FRAME),
        (0, -1, 2 * half, PAD_FRAME),
        (1, 0, PAD_FRAME, 2 * PAD_HALF),
        (-1, 0, PAD_FRAME, 2 * PAD_HALF),
    ):
        cx = sx * (PAD_HALF + PAD_FRAME / 2)
        cy = sy * (PAD_HALF + PAD_FRAME / 2)
        b.box("LED light pad bezel", (cx, cy, BEZEL_H / 2), (w, d, BEZEL_H), m["alu"], bevel=0.003)
    q = PAD_HALF
    b.mesh(
        "LED light pad diffuser",
        [(-q, -q, 0.001), (q, -q, 0.001), (q, q, 0.001), (-q, q, 0.001)],
        [[0, 1, 2, 3]],
        panel_material(),
    )
    s = PAD_HALF + 0.07
    b.mesh(
        "Polarising sheet",
        [(-s, -s, SHEET_Z), (s, -s, SHEET_Z), (s, s, SHEET_Z), (-s, s, SHEET_Z)],
        [[0, 1, 2, 3]],
        sheet_material(),
    )
    b.box(
        "Light pad touch dimmer",
        (half - 0.3, -half + 0.08, BEZEL_H + 0.002),
        (0.24, 0.05, 0.004),
        m["black_ptd"],
        bevel=0,
    )
    b.tube(
        "Light pad power cable",
        [
            (-half, half - 0.4, -0.04),
            (-half - 0.5, half - 0.3, -0.06),
            (-half - 1.2, half + 0.5, -0.065),
        ],
        0.022,
        m["black"],
    )
    for x in (-half + 0.2, half - 0.2):
        for y in (-half + 0.2, half - 0.2):
            b.cyl(
                "Light pad rubber foot",
                (x, y, -PAD_T - 0.002),
                0.08,
                0.006,
                m["black"],
                vertices=16,
            )


# ----------------------------------------------------------------------------- props


def prop_controller(at, yaw, m):
    root = b.root("Stage controller", (*at, -PAD_T))
    root.rotation_euler.z = yaw
    b.box("Controller case", (0, 0, 0.22), (1.3, 0.85, 0.44), m["black_ptd"], root, bevel=0.03)
    b.box(
        "Controller front panel", (0, -0.43, 0.22), (1.22, 0.02, 0.38), m["alu"], root, bevel=0.005
    )
    for x in (-0.35, 0.05):
        b.cyl("Controller knob", (x, -0.48, 0.24), 0.08, 0.07, m["black"], root, axis="Y")
        b.cyl("Controller knob skirt", (x, -0.445, 0.24), 0.1, 0.012, m["alu"], root, axis="Y")
    b.box("Controller toggle switch", (0.42, -0.46, 0.27), (0.03, 0.05, 0.03), m["steel"], root)
    led = b.mat("O-17 controller power lamp", (40, 230, 90), 0.3, emission=4)
    b.sphere("Controller power lamp", (0.42, -0.445, 0.14), 0.022, led, root)
    b.box("Controller heat-sink fins", (0, 0.3, 0.45), (1.0, 0.2, 0.02), m["alu"], root, bevel=0)
    return root


def prop_polariser(at, m):
    root = b.root("Spare circular polariser", (*at, -PAD_T))
    mount = b.mat("O-17 polariser mount", (30, 31, 34), 0.4, 0.5)
    annulus("Polariser mount ring", 0.3, 0.36, 0.0, 0.05, mount, root, n=64)
    annulus("Polariser grip band", 0.358, 0.372, 0.01, 0.04, grip_material(), root, n=64)
    glass = b.mat("O-17 polariser glass", (52, 54, 58), 0.08, transmission=0.4)
    disc_mesh("Polariser glass", 0.305, 0.03, glass, root, n=64)
    b.box(
        "Polariser index mark",
        (0.33, 0.0, 0.051),
        (0.05, 0.012, 0.002),
        m["paperwhite"],
        root,
        bevel=0,
    )
    return root


def prop_tape(at, yaw, m):
    root = b.root("Tape dispenser", (*at, -PAD_T))
    root.rotation_euler.z = yaw
    body = b.mat("O-17 dispenser body", (46, 52, 60), 0.35)
    b.box("Dispenser weighted base", (0, 0, 0.09), (0.95, 0.38, 0.18), body, root, bevel=0.06)
    b.box("Dispenser cradle", (-0.1, 0, 0.26), (0.5, 0.3, 0.2), body, root, bevel=0.05)
    tape = b.mat("O-17 cellophane tape roll", (226, 214, 180), 0.2, transmission=0.55)
    roll = annulus("Cellophane tape roll", 0.11, 0.21, -0.09, 0.09, tape, root, n=48)
    roll.rotation_euler.x = math.pi / 2
    roll.location = (-0.1, 0.0, 0.4)
    b.box("Serrated cutting blade", (0.45, 0, 0.3), (0.03, 0.3, 0.05), m["steel"], root, bevel=0)
    return root


def prop_film_box(at, yaw, m):
    root = b.root("Box of retarder film sheets", (*at, -PAD_T))
    root.rotation_euler.z = yaw
    b.box("Film box base", (0, 0, 0.04), (1.6, 1.15, 0.08), m["kraft"], root, bevel=0.01)
    b.box("Film box lid", (0.35, 0.25, 0.105), (1.62, 1.17, 0.05), m["kraft"], root, bevel=0.01)
    # Opaque pale plastic sleeves: a transmissive thin sheet rendered as grey speckle
    # ("gravel") at 32 spp in o17-probe1.
    clear = b.mat("O-17 film sheet sleeve", (196, 204, 206), 0.18)
    for i in range(3):
        b.box(
            "Loose film sheet",
            (-0.7 + 0.08 * i, -0.55 - 0.06 * i, 0.002 + 0.002 * i),
            (1.1, 0.8, 0.002),
            clear,
            root,
            bevel=0,
        )
    return root


def prop_notebook(at, yaw, m):
    root = b.root("Lab notebook and pencil", (*at, -PAD_T))
    root.rotation_euler.z = yaw
    cover = b.mat("O-17 notebook cover", (38, 62, 96), 0.6)
    b.box("Notebook cover", (0, 0, 0.035), (1.5, 2.05, 0.07), cover, root, bevel=0.012)
    b.box("Notebook page block", (0.02, 0, 0.04), (1.44, 2.0, 0.06), m["paperwhite"], root, bevel=0)
    b.box("Notebook elastic band", (0.45, 0, 0.072), (0.04, 2.07, 0.006), m["black"], root, bevel=0)
    pencil = b.mat("O-17 pencil lacquer", (214, 168, 36), 0.4)
    p = b.cyl("Pencil body", (-0.15, -0.2, 0.11), 0.03, 1.4, pencil, root, axis="X", vertices=6)
    p.rotation_euler.z = 0.5
    return root


def prop_shelf(y: float, m):
    """Equipment shelf on the far side of the bench: cases, a lens tube, a coiled cable."""
    root = b.root("Optics equipment shelf", (0.0, y, -PAD_T))
    for x in (-3.2, 3.2):
        b.box("Shelf upright", (x, 0, 1.4), (0.12, 0.9, 2.8), m["black_ptd"], root, bevel=0.01)
    for z in (0.9, 2.0):
        b.box("Shelf board", (0, 0, z), (6.5, 0.9, 0.08), m["maple"], root, bevel=0.01)
    b.box("Equipment case", (-2.0, 0.0, 1.25), (1.6, 0.7, 0.62), m["black_ptd"], root, bevel=0.04)
    b.box("Equipment case", (1.3, 0.0, 1.2), (1.2, 0.7, 0.52), m["card"], root, bevel=0.03)
    b.cyl("Spare lens tube", (2.5, 0.0, 2.25), 0.2, 0.9, m["black"], root, axis="X")
    b.torus("Coiled patch cable", (-0.5, 0.0, 2.1), 0.32, 0.03, m["black"], root)
    return root


def corridor_clear(p: tuple[float, float], radius: float, rails: list) -> bool:
    """Whether a prop of ``radius`` at ``p`` stays off the pad and every rail corridor."""
    half = PAD_HALF + PAD_FRAME + 0.15
    if abs(p[0]) < half + radius and abs(p[1]) < half + radius:
        return False
    for (sx, sy), (dx, dy), length in rails:
        t = max(0.0, min(length + 0.7, (p[0] - sx) * dx + (p[1] - sy) * dy))
        q = (sx + dx * t, sy + dy * t)
        if math.dist(p, q) < radius + 0.45:
            return False
    return True


# ----------------------------------------------------------------------------- build


def fit_camera(cam, target: Vector, direction: Vector, pts: list, margin: float) -> None:
    """Move the camera along ``direction`` until every point projects inside the margin."""
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene

    def inside(dist: float) -> bool:
        cam.location = target + direction * dist
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        for p in pts:
            v = world_to_camera_view(scene, cam, p)
            if v.z <= 0 or not (margin <= v.x <= 1 - margin and margin <= v.y <= 1 - margin):
                return False
        return True

    lo, hi = 2.0, 80.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if inside(mid):
            hi = mid
        else:
            lo = mid
    inside(hi)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    rng = ctx.rng("o17")
    scene = bpy.context.scene
    m = st.mats()
    a, b_, mix = rec.entity("disc_a"), rec.entity("disc_b"), rec.entity("overlap")
    path = {
        "disc_a": [xy((s["x"], s["y"])) for s in a.track],
        "disc_b": [xy((s["x"], s["y"])) for s in b_.track],
    }
    pa, pb = path["disc_a"], path["disc_b"]
    mid = pa[-1]
    span = math.dist(pa[0], pb[0])
    u = ((pb[0][0] - pa[0][0]) / span, (pb[0][1] - pa[0][1]) / span)
    travel = span / 2
    half = PAD_HALF + PAD_FRAME

    # Room, bench (its top at z = -PAD_T) and the pad, whose diffuser is the plane z = 0.
    st.room(m, "tile", (206, 204, 198), 7.2, None, 20.0, True, -st.TABLE_H - PAD_T)
    st.bench(m, size=(15.0, 13.0), top="maple", frame="walnut")
    for ob in [o for o in scene.objects if o.name.startswith("Bench")]:
        ob.location.z -= PAD_T
    light_pad(m)

    rails, roots, films = [], {}, {}
    for eid, sign, z0 in (("disc_a", -1.0, Z_A), ("disc_b", 1.0, Z_B)):
        d = (sign * u[0], sign * u[1])  # from this filter away from the other one
        t_edge = edge_distance(mid, d, half)
        root, film = holder(eid, z0, math.atan2(d[1], d[0]), t_edge + CLEAR, m)
        roots[eid], films[eid] = root, film
        for f, (x, y) in enumerate(path[eid]):
            root.location = (x, y, 0.0)
            root.keyframe_insert("location", frame=f + 1)
        # The rail starts under the carriage's inner end at the merge (the drop bracket hangs
        # in front of it) and runs past the carriage's start position.
        start = (mid[0] + d[0] * (t_edge + CLEAR + 0.1), mid[1] + d[1] * (t_edge + CLEAR + 0.1))
        length = CARR_L + travel + 0.1
        stage_rail(f"{eid} linear stage", start, d, length, m)
        rails.append((start, d, length))
    own = {"disc_a": list(a.color), "disc_b": list(b_.color)}
    other = {"disc_a": "disc_b", "disc_b": "disc_a"}
    for eid, film in films.items():
        film.data.materials.append(
            film_material(f"O-17 film {eid}", own[eid], list(mix.color), films[other[eid]], R_BORE)
        )

    # Props on the bench, off the pad and both rail corridors (first clear candidate each).
    prop_shelf(6.0, m)
    makers = [
        ("controller", 0.85, lambda p: prop_controller(p, rng.uniform(-0.25, 0.25), m)),
        ("polariser", 0.42, lambda p: prop_polariser(p, m)),
        ("tape", 0.55, lambda p: prop_tape(p, rng.uniform(-0.4, 0.4), m)),
        ("film box", 0.95, lambda p: prop_film_box(p, rng.uniform(-0.3, 0.3), m)),
        ("notebook", 1.05, lambda p: prop_notebook(p, rng.uniform(-0.3, 0.3), m)),
    ]
    slots = [
        (-3.3, 3.7),
        (3.5, 3.2),
        (1.1, 4.0),
        (3.9, -0.8),
        (-3.9, -1.0),
        (-1.3, 4.1),
        (-4.0, 1.6),
        (4.1, 1.4),
        (-2.4, 4.6),
        (2.6, 4.6),
        (4.2, -3.0),
        (-4.2, -3.2),
    ]
    placed, used = [], []
    for kind, r, make in makers:
        for q in slots:
            q = (q[0] + rng.uniform(-0.12, 0.12), q[1] + rng.uniform(-0.12, 0.12))
            if corridor_clear(q, r, rails) and all(math.dist(q, o) > r + 1.0 for o in used):
                make(q)
                used.append(q)
                placed.append(kind)
                break

    # Lighting: a dim studio and one softbox over the bench; the pad is the brightest thing.
    b.studio("art_studio_2k.hdr", jitter(rng, 0.32, 0.1))
    b.area("Close-up softbox", (0.0, -1.0, 9.0), jitter(rng, 650.0, 0.1), 6.0)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.cycles.transparent_max_bounces = 16

    # Camera: oblique perspective; the whole pad plus a strip of bench behind it in frame.
    az = math.radians(-90.0 + rng.uniform(-6.0, 6.0))
    el = math.radians(ELEVATION + rng.uniform(-2.0, 2.0))
    target = Vector((0.0, 0.45, 0.0))
    direction = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    cam = b.camera(tuple(target + direction * 10.0), tuple(target), LENS)
    cam.data.sensor_width = 36.0
    frame_pts = [Vector((sx * half, sy * half, 0.0)) for sx in (-1, 1) for sy in (-1, 1)]
    frame_pts += [Vector((sx * half, half + 1.4, 0.5)) for sx in (-1, 1)]
    fit_camera(cam, target, direction, frame_pts, 0.03)

    # Mask proxies (O-16 pattern): each disc just above its own film, the overlap lens just
    # above film B (it is seen through B). They follow the record, not the animation code.
    proxies = {}
    for eid in ("disc_a", "disc_b"):
        z = FILM_Z[eid] + PROXY_DZ
        ob = proxy(f"Mask proxy {eid}", circle(R_BORE))
        for f, (x, y) in enumerate(path[eid]):
            ob.location = (x, y, z)
            ob.keyframe_insert("location", frame=f + 1)
        e = rec.entity(eid)
        key_visible(
            ob, {f for f in range(rec.frames) if e.state(f).get("visible", True)}, rec.frames
        )
        proxies[eid] = [ob]
    lens_z = FILM_Z["disc_b"] + 2 * PROXY_DZ
    lenses = []
    for f in key_frames(rec):
        s = mix.state(f)
        if not s.get("visible", True) or not s.get("points"):
            continue
        ob = proxy(
            f"Mask proxy overlap frame {f}",
            [xy((s["x"] + px, s["y"] + py)) for px, py in s["points"]],
        )
        ob.location = (0.0, 0.0, lens_z)
        key_visible(ob, {f}, rec.frames)
        lenses.append(ob)
    proxies["overlap"] = lenses
    constant_keys()

    def disc_anchor(eid: str, oid: str):
        z = FILM_Z[eid] + PROXY_DZ

        def fn(f: int) -> tuple[float, float, float]:
            (x, y), (ox, oy) = path[eid][f], path[oid][f]
            dd = math.hypot(ox - x, oy - y)
            if dd < 1e-6:
                return (x, y, z)
            k = R_BORE / 2 / dd  # half a radius away from the other filter: own colour only
            return (x - (ox - x) * k, y - (oy - y) * k, z)

        return fn

    def mix_anchor(f: int) -> tuple[float, float, float]:
        return ((pa[f][0] + pb[f][0]) / 2, (pa[f][1] + pb[f][1]) / 2, lens_z)

    overlap = next(int(e["frame"]) for e in rec.events if e["type"] == "overlap")
    return Built(
        camera=cam,
        entity_objects=proxies,
        anchors={
            "disc_a": disc_anchor("disc_a", "disc_b"),
            "disc_b": disc_anchor("disc_b", "disc_a"),
            "overlap": mix_anchor,
        },
        prompt=natural_prompt(rec.prompt),
        # Everything that changes between frames is the two filter positions.
        state_key=lambda f: json.dumps([pa[f], pb[f]]),
        audit={
            "identity_entities": ["disc_a", "disc_b", "overlap"],
            # 57 / 10,000 clips have two filter colours under 25 RGB apart (and one has the
            # overlap colour that close to a filter); such pairs are exempt (G-9 precedent).
            "identity_record_sep": True,
            "identity_frame": overlap,
            "view_transform": "Standard",
            "mixed_rgb_copied": list(mix.color),
            "film_transmission": "own colour; sqrt(lin(mixed)) over the other film's bore",
            "pad_display_linear": PAD_DISPLAY,
            "props": placed,
            "rails": [
                [[round(v, 3) for v in s_], [round(v, 4) for v in d_], round(L, 3)]
                for s_, d_, L in rails
            ],
        },
    )
