"""G-9 training design: the eval bathroom soap inspection (card ``G-9-S1``, ``soap_regions``).

Transferred unchanged: the eval builder ``review_new_scenes.soap_regions`` (limestone
vanity, stamped glycerin soap bars on a square walnut tray and a round walnut tray with
maple rims, pump bottles, rolled towels and a comb, green perimeter cue, "cake" camera)
run through :mod:`.review`.

Generalised: the eval fed the builder tray and soap outlines recovered from the five bench
videos (2-3 bars each) and a boolean highlight schedule. Here tray outlines are the
family-constant region geometry and soap outlines come from the parameters (3-10 bars,
four shapes, 58-103 px), both via the task record. The highlight is the builder's own
fade line, driven by an opacity ramp derived from the record's measured stroke colour
(frames 3-12) instead of a step: the training source grows the green outline over nine
frames, the bench source switches it on.

Deviations from the eval card, and why (probe g9-probe2):

* **Standard view transform at ``EXPOSURE_EV`` instead of AgX.** Under the eval AgX look
  the soap colours rendered as pastels; two bars 40 RGB apart in the source rendered
  19-24 apart (identity check, 2 of 8 clips), defect class 9. Same remedy as O-12/G-39.
* **Green perimeter radius 0.05 instead of 0.025 units.** The source's final stroke is
  ~6 canvas px; the eval tube (0.05 units across, ~2 px at 512^2) was barely visible on
  the training clips' smaller bars (58-103 px against the bench's 126-196 px).
* **Camera fill 1.05 instead of 0.9** (ortho scale 12.0 instead of 14.0): the training
  bars are about half the bench size and the smallest triangles spanned 24-25 px, the
  verifier's floor. The trays and all props stay in frame.
* Light energies get a +-10 % nuisance jitter per clip (D4).

Colour identity: the source palette has 100 colours with distinct pairs as close as 19 RGB,
and 1,221 of the 10,000 clips hold a distinct pair under the verifier's 25 RGB separation
(probe g9-probe3: a 24.7-apart pair rendered 22.6 apart, faithfully). The design opts in
to ``identity_record_sep`` so such pairs are logged, not failed.
"""

from __future__ import annotations

import math

import bpy

from think_gen.blender_train.blender.common import Built, DesignContext, jitter, phrase_map
from think_gen.blender_train.blender.designs import review
from think_gen.blender_train.record import TaskRecord

FAMILY = "G-9"
VERSION = "g9-v3"
EXPOSURE_EV = -1.1
PERIMETER_RADIUS = 0.05
FILL = 1.05
CARD = "G-9-S1"
S = 12 / 1024  # builder units per canvas px (review_objects.S)
SOAP_TOP, PERIMETER_Z = 0.37, 0.395
NATURAL_SHAPE = {
    "circles": "round soap bars",
    "squares": "square soap bars",
    "triangles": "triangular soap bars",
    "trapezoids": "trapezoid-shaped soap bars",
}
REGION_WORD = {"rectangle": ("square", "square"), "circle": ("circular", "round")}


def xy(x: float, y: float) -> tuple[float, float]:
    """Canvas px -> builder world XY (``review_objects.xy``)."""
    return ((x - 512) * S, (512 - y) * S)


def prompt_rules(rec: TaskRecord) -> list[tuple[str, str]]:
    """Phrase rules for this record's v8 prompt (one sentence form per target/region)."""
    plural = rec.answer["target_shape_type"] + "s"
    region_type = rec.scene["regions"][rec.scene["target_region"]]
    v8_word, tray_word = REGION_WORD[region_type]
    return [
        (
            f"Outline all {plural} in the {v8_word} region",
            f"Outline all {NATURAL_SHAPE[plural]} on the {tray_word} tray",
        ),
        ("Only outline objects within that region.", "Only outline soap bars on that tray."),
    ]


def _circle(cx: float, cy: float, r: float, n: int = 96) -> list[list[float]]:
    return [
        [cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)]
        for k in range(n)
    ]


def _outline(e) -> list[list[float]]:
    """Canvas polygon of a shape entity (its record geometry at its position)."""
    s = e.state(0)
    if e.geom.type == "circle":
        return _circle(s["x"], s["y"], e.geom.params["r"], 72)
    return [[s["x"] + x, s["y"] + y] for x, y in e.geom.params["points"]]


def alpha_ramp(rec: TaskRecord, highlight) -> list[float]:
    """Opacity per frame from the record's stroke colour (red channel, background -> final)."""
    bg = rec.background[0]
    final = highlight.color[0]
    out = []
    for s in highlight.track:
        if not s.get("visible", True):
            out.append(0.0)
            continue
        c = s.get("color", highlight.color)[0]
        out.append(round(min(max((bg - c) / (bg - final), 0.0), 1.0), 4))
    return out


def eval_input(rec: TaskRecord) -> dict:
    """The eval builder's ``P`` for this record."""
    regions = []
    for e in rec.entities:
        if e.role != "static":
            continue
        s = e.state(0)
        if e.attrs["type"] == "circle":
            poly = _circle(s["x"], s["y"], e.geom.params["r"])
        else:
            w, h = e.attrs["w"] / 2, e.attrs["h"] / 2
            x, y = s["x"], s["y"]
            poly = [[x - w, y - h], [x - w, y + h], [x + w, y + h], [x + w, y - h]]
        regions.append({"polygon": poly, "id": e.attrs["id"]})
    highlights = {e.attrs["shape"]: e for e in rec.entities if e.kind == "green_outline"}
    objects = []
    for e in rec.entities:
        if e.role != "task" or e.kind == "green_outline":
            continue
        poly = _outline(e)
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        h = highlights.get(e.id)
        objects.append(
            {
                "id": e.id,
                "polygon": poly,
                "rgb": list(e.color),
                "center": [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2],
                "bbox": [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)],
                "highlight": alpha_ramp(rec, h) if h else [0.0] * rec.frames,
            }
        )
    return {
        "family": rec.family,
        "sample": rec.clip_id,
        "frames": rec.frames,
        "fps": rec.fps,
        "source_prompt": rec.prompt,
        "source_sha256": "",
        "regions": regions,
        "objects": objects,
        "view_transform": "Standard",
    }


def _ordered(prefix: str) -> list[bpy.types.Object]:
    """Objects created under one base name, in creation order (``name``, ``name.001``...)."""
    obs = [o for o in bpy.data.objects if o.name == prefix or o.name.startswith(prefix + ".")]
    return sorted(obs, key=lambda o: (len(o.name), o.name))


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the scene for one record."""
    P = eval_input(rec)
    cam, audit = review.build(P, dict(review.card(CARD), fill=FILL))
    bpy.context.scene.view_settings.exposure = EXPOSURE_EV
    rng = ctx.rng("g9")
    for ob in bpy.context.scene.objects:
        if ob.type == "LIGHT":
            ob.data.energy = jitter(rng, ob.data.energy, 0.10)
    bars = _ordered("Solid handmade soap bar")
    stamps = _ordered("Embossed SOAP stamp")
    seams = _ordered("Soap mold seam")
    objs = P["objects"]
    if not (len(bars) == len(stamps) == len(seams) == len(objs)):
        raise RuntimeError(f"builder made {len(bars)} bars for {len(objs)} shapes")
    entity_objects: dict[str, list] = {}
    identity_objects: dict[str, list] = {}
    anchors = {}
    for j, o in enumerate(objs):
        entity_objects[o["id"]] = [bars[j], stamps[j], seams[j]]
        identity_objects[o["id"]] = [bars[j]]
        cx, cy = xy(*o["center"])
        anchors[o["id"]] = lambda f, p=(cx, cy, SOAP_TOP): p
    for e in rec.entities:
        if e.kind != "green_outline":
            continue
        j = next(i for i, o in enumerate(objs) if o["id"] == e.attrs["shape"])
        line = bpy.data.objects[f"Selected soap perimeter {j}"]
        line.data.bevel_depth = PERIMETER_RADIUS
        entity_objects[e.id] = [line]
        vx, vy = xy(*objs[j]["polygon"][0])  # a point on the perimeter, from the record
        anchors[e.id] = lambda f, p=(vx, vy, PERIMETER_Z): p
    ramp = {e.id: alpha_ramp(rec, e) for e in rec.entities if e.kind == "green_outline"}
    return Built(
        camera=cam,
        entity_objects=entity_objects,
        anchors=anchors,
        prompt=phrase_map(rec.prompt, prompt_rules(rec)),
        identity_objects=identity_objects,
        state_key=lambda f: repr(sorted((k, v[f]) for k, v in ramp.items())),
        audit={
            "card": CARD,
            "identity_entities": [o["id"] for o in objs],
            "identity_record_sep": True,  # random palettes: see verify.check_identity
            # bulk1 pilot: the relabel control picked a near-duplicate pair the check cannot
            # resolve (blind control); relabel the pair farthest apart instead (G-51 opt-in).
            "identity_control_farthest": True,
            "camera_plane": audit.get("camera_plane"),
            "highlight_alpha": ramp,
        },
    )
