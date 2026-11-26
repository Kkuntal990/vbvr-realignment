"""O-16 training design: the eval theatre spotlights (card ``O-16-S1``, ``stage_spotlights``).

Transferred: the eval builder ``review_new_scenes.stage_spots`` run through :mod:`.review`
(plank stage with floorboard seams, pleated burgundy velvet backdrop, black edge trim, two
black spotlight fixtures with steel yokes, lens rings and cooling fins hanging 6 m above
their pools, stage lighting that dims the studio lights to 12 % and the world to 0.14,
the 60 deg ortho "cake" camera). ``P["spots"]`` is synthesised from the task record
(colour, centre, 240 px diameter = the generator's radius 120 on all 30,000 entries).

Deviations from the eval card, each for a stated reason:

* **Mixed colour copied, not derived (task rule).** The eval lit the overlap with the two
  gelled lights' physical sum, i.e. the LINEAR sum of the two colours. The generator's
  rule is the sRGB channel sum scaled to a 255 maximum; the two differ in hue whenever the
  two colours have unequal channel mixes (e.g. (200,100,0)+(0,100,200): rule grey, physics
  magenta). Each spotlight is therefore a projector: its light shader colours the part
  of its own pool that the other pool covers with half of the recorded mixed colour
  (``objects[2].color``), and the rest of its pool with its own colour. The two halves
  add to exactly the recorded colour in the overlap and after the merge. The light is
  still real light on the stage (shading, wood grain, seams), only its colour per
  direction is set from the record.
* **Timing.** The builder moved the fixtures over ``(f - 5) / (frames - 6)``; the source
  holds to frame 8 and merges on frame 71 of 80 (adapter ``o16``). Fixtures and lights
  are re-keyed from the record track, one key per frame.
* **Neutral colour pipeline.** Standard view transform (the eval rendered AgX, which
  desaturates), light energy chosen so a pool displays close to its source colour.
* **Mask proxies.** A pool of light is not an object. Each pool gets a flat disc (and the
  overlap a lens-shaped polygon per key frame) lying on the stage, transparent to every
  Cycles ray, so the flat mask pass can locate the lit regions; these are also the
  colour-identity parts, so the identity check samples the lit stage, never a fixture.
"""

from __future__ import annotations

import json
import math

from think_gen.blender_train.blender.common import Built, DesignContext, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-16"
VERSION = "o16-v2"
CARD = "O-16-S1"
S = 12.0 / 1024  # builder world units per canvas px (review_objects.S)
LIGHT_Z, FIXTURE_Z = 6.0, 6.18
PROXY_Z = 0.03  # above the floorboard seams (top at 0.016)
EDGE = 0.02  # world units of smooth step at the overlap boundary
# Spotlight power (eval 8500 under AgX). Measured on o16-probe4 (Standard view): a pool
# displays enc(g * lin(source colour)) with per-channel g 0.87-1.25 (mostly ~0.9), so the
# brightest mixed colours stay just under clipping.
ENERGY = 11000.0
EXPOSURE_EV = 0.0
PROMPT_RULES = [("balls", "spotlight pools")]
PROMPT_RULES_MERGED = [("merged ball", "merged pool")]


def xy(q: tuple[float, float]) -> tuple[float, float]:
    """Canvas px -> stage xy (``review_objects.xy``)."""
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


def builder_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P``: two spots at their frame-0 centres."""
    r = rec.scene["radius"]
    spots = []
    for eid in ("pool_a", "pool_b"):
        e = rec.entity(eid)
        s = e.state(0)
        spots.append({"rgb": list(e.color), "center": [s["x"], s["y"]], "size": [2 * r, 2 * r]})
    return {
        "family": rec.family,
        "sample": "0",
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "spots": spots,
        "view_transform": "Standard",
    }


def _value(nodes, name: str, values: list[float]):
    """A Value node keyed to ``values[f]`` on every frame (constant interpolation)."""
    n = nodes.new("ShaderNodeValue")
    n.label = name
    for f, v in enumerate(values):
        n.outputs[0].default_value = v
        n.outputs[0].keyframe_insert("default_value", frame=f + 1)
    return n


def _math(nodes, links, op: str, a, b):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    for i, src in enumerate((a, b)):
        if isinstance(src, (int, float)):
            n.inputs[i].default_value = float(src)
        else:
            links.new(src, n.inputs[i])
    return n.outputs[0]


def projector(light, own: list[int], mix: list[int], other_dx: list[float],
              other_dy: list[float], radius: float) -> None:  # fmt: skip
    """Spot light whose colour is ``own`` except where the other pool lies (``mix / 2``).

    A straight-down spot light (no rotation) reports the emission direction as its
    texture-coordinate normal; the stage point it lands on, relative to the light's foot,
    is ``N.xy * LIGHT_Z / -N.z`` (the sign cancels if the normal points the other way).
    """
    data = light.data
    data.use_nodes = True
    data.color = (1.0, 1.0, 1.0)
    data.energy = ENERGY
    data.shadow_soft_size = 0.0  # a point source: the direction is exact
    nt = data.node_tree
    nodes, links = nt.nodes, nt.links
    emit = next(n for n in nodes if n.type == "EMISSION")
    emit.inputs["Strength"].default_value = 1.0
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Normal"], sep.inputs[0])
    scale = _math(nodes, links, "DIVIDE", -LIGHT_Z, sep.outputs["Z"])
    px = _math(nodes, links, "MULTIPLY", sep.outputs["X"], scale)
    py = _math(nodes, links, "MULTIPLY", sep.outputs["Y"], scale)
    ox = _value(nodes, "other dx", other_dx).outputs[0]
    oy = _value(nodes, "other dy", other_dy).outputs[0]
    dx = _math(nodes, links, "SUBTRACT", px, ox)
    dy = _math(nodes, links, "SUBTRACT", py, oy)
    comb = nodes.new("ShaderNodeCombineXYZ")
    links.new(dx, comb.inputs["X"])
    links.new(dy, comb.inputs["Y"])
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    links.new(comb.outputs[0], length.inputs[0])
    inside = nodes.new("ShaderNodeMapRange")
    inside.interpolation_type = "SMOOTHSTEP"
    inside.clamp = True
    inside.inputs["From Min"].default_value = radius - EDGE
    inside.inputs["From Max"].default_value = radius + EDGE
    inside.inputs["To Min"].default_value = 1.0
    inside.inputs["To Max"].default_value = 0.0
    links.new(length.outputs["Value"], inside.inputs["Value"])
    own_l = lin(own)
    half = [v / 2 for v in lin(mix)]
    col = nodes.new("ShaderNodeVectorMath")
    col.operation = "MULTIPLY_ADD"
    links.new(inside.outputs["Result"], col.inputs[0])
    col.inputs[1].default_value = tuple(h - o for h, o in zip(half, own_l))
    col.inputs[2].default_value = own_l
    links.new(col.outputs[0], emit.inputs["Color"])
    if nt.animation_data and nt.animation_data.action:
        for fc in nt.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def _proxy_material():
    import bpy

    mat = bpy.data.materials.get("O-16 mask proxy (invisible)")
    if mat is None:
        mat = bpy.data.materials.new("O-16 mask proxy (invisible)")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        for n in list(nodes):
            if n.type != "OUTPUT_MATERIAL":  # bpy wrappers are not identical objects
                nodes.remove(n)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        links.new(clear.outputs[0], out.inputs["Surface"])
    return mat


def _proxy(name: str, outline: list[tuple[float, float]]):
    """A flat polygon on the stage that only the mask pass sees."""
    import render_designs as b

    verts = [(x, y, PROXY_Z) for x, y in outline]
    ob = b.mesh(name, verts, [list(range(len(verts)))], _proxy_material())
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy",
                 "visible_transmission", "visible_volume_scatter"):  # fmt: skip
        setattr(ob, attr, False)
    return ob


def _disc(r: float, n: int = 64) -> list[tuple[float, float]]:
    return [
        (r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)
    ]


def _key_visible(ob, on_frames: set[int], frames: int) -> None:
    """``hide_render`` keyed per frame (0-based ``on_frames`` visible)."""
    for f in range(frames):
        ob.hide_render = f not in on_frames
        ob.keyframe_insert("hide_render", frame=f + 1)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    import bpy

    c = review.card(CARD)
    P = builder_input(rec)
    cam, audit = review.build(P, c)
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    radius = rec.scene["radius"] * S
    a, b_, mix = rec.entity("pool_a"), rec.entity("pool_b"), rec.entity("pool_mix")
    pa = [xy((s["x"], s["y"])) for s in a.track]
    pb = [xy((s["x"], s["y"])) for s in b_.track]

    # Re-key fixtures and lights from the record (the builder used its own timing).
    roots = sorted(
        (o for o in bpy.data.objects if o.name.startswith("Moving stage spotlight fixture")),
        key=lambda o: o.name,
    )
    lights = sorted(
        (o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("Gelled stage")),
        key=lambda o: (len(o.name), o.name),
    )
    if len(roots) != 2 or len(lights) != 2:
        raise RuntimeError(f"builder made {len(roots)} fixtures / {len(lights)} lights")
    for ob, path, z in ((roots[0], pa, FIXTURE_Z), (roots[1], pb, FIXTURE_Z),
                        (lights[0], pa, LIGHT_Z), (lights[1], pb, LIGHT_Z)):  # fmt: skip
        ob.animation_data_clear()
        ob.rotation_euler = (0.0, 0.0, 0.0)
        for f, (x, y) in enumerate(path):
            ob.location = (x, y, z)
            ob.keyframe_insert("location", frame=f + 1)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    projector(lights[0], list(a.color), list(mix.color),
              [q[0] - p[0] for p, q in zip(pa, pb)], [q[1] - p[1] for p, q in zip(pa, pb)],
              radius)  # fmt: skip
    projector(lights[1], list(b_.color), list(mix.color),
              [p[0] - q[0] for p, q in zip(pa, pb)], [p[1] - q[1] for p, q in zip(pa, pb)],
              radius)  # fmt: skip

    # Mask proxies: discs that follow the pools, a lens per key frame for the overlap.
    kf = key_frames(rec)
    disc = _disc(radius)
    proxies = {}
    for e, path in ((a, pa), (b_, pb)):
        ob = _proxy(f"Mask proxy {e.id}", disc)
        for f, (x, y) in enumerate(path):
            ob.location = (x, y, 0.0)
            ob.keyframe_insert("location", frame=f + 1)
        on = {f for f in range(rec.frames) if e.state(f).get("visible", True)}
        _key_visible(ob, on, rec.frames)
        proxies[e.id] = [ob]
    lenses = []
    for f in kf:
        s = mix.state(f)
        if not s.get("visible", True) or not s.get("points"):
            continue
        ax, ay = s["x"], s["y"]
        outline = [xy((ax + px, ay + py)) for px, py in s["points"]]
        ob = _proxy(f"Mask proxy pool_mix frame {f}", outline)
        ob.location.z = 0.004  # over the single-pool discs
        _key_visible(ob, {f}, rec.frames)
        lenses.append(ob)
    proxies["pool_mix"] = lenses

    def pool_anchor(path_self, path_other):
        def fn(f: int) -> tuple[float, float, float]:
            (x, y), (ox, oy) = path_self[f], path_other[f]
            d = math.hypot(ox - x, oy - y)
            if d < 1e-6:
                return (x, y, PROXY_Z)
            # Half a radius away from the other pool: inside this pool's own colour.
            k = radius / 2 / d
            return (x - (ox - x) * k, y - (oy - y) * k, PROXY_Z)

        return fn

    def mix_anchor(f: int) -> tuple[float, float, float]:
        return ((pa[f][0] + pb[f][0]) / 2, (pa[f][1] + pb[f][1]) / 2, PROXY_Z)

    prompt_rules = PROMPT_RULES + (PROMPT_RULES_MERGED if "merged ball" in rec.prompt else [])
    overlap = next(int(e["frame"]) for e in rec.events if e["type"] == "overlap")
    return Built(
        camera=cam,
        entity_objects=proxies,
        anchors={
            "pool_a": pool_anchor(pa, pb),
            "pool_b": pool_anchor(pb, pa),
            "pool_mix": mix_anchor,
        },
        prompt=phrase_map(rec.prompt, prompt_rules),
        # No separate identity parts: the entity objects ARE the lit regions. Declaring the
        # same objects as identity parts recolours the whole mask with identity codes and
        # blinded the anchor shift control (probe o16-probe3, 8/8 wrongly passed).
        # Everything that changes is the two pool positions (the adapter cannot be imported
        # inside Blender: no pyarrow there).
        state_key=lambda f: json.dumps([pa[f], pb[f]]),
        audit={
            "card": CARD,
            "identity_entities": ["pool_a", "pool_b", "pool_mix"],
            # bulk1 pilot: the relabel control picked a near-duplicate pair the check cannot
            # resolve (blind control); relabel the pair farthest apart instead (G-51 opt-in).
            "identity_control_farthest": True,
            "identity_frame": overlap,
            "view_transform": "Standard",
            "mixed_rgb_copied": list(mix.color),
            "camera_plane": audit.get("camera_plane"),
        },
    )
