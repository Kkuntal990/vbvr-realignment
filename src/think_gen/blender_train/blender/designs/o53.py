"""O-53 training design: the eval wall clock (``review_latest.wall_clock``), generalised.

Kept from the accepted eval design: plaster classroom wall, round wooden case, cream dial
with minute graduations, brass spindle, wall shelf with books below, head-on orthographic
camera, art-studio HDRI and close-up softbox.

Generalised for training parameters:
* both hands (the eval bench clips moved the hour hand only); lengths follow the source
  proportions (hour 0.50, minute 0.70 of the dial radius);
* hand paint, dial colour and case finish follow the generator parameters, so the 30
  hand-colour and 30 face/border combinations of the source stay distinct;
* numerals follow ``number_style`` (roman, arabic or none);
* the eval-only "HOUR-HAND SETTING" label is dropped: it described the bench task, and a
  printed instruction is not part of a real classroom clock.

Nuisance variation (seeded): wall plaster tint, book colours, light power, camera framing.
"""

from __future__ import annotations

import math

import render_designs as b
import stage as st
from review_objects import surface

from think_gen.blender_train.blender.common import (
    Built,
    DesignContext,
    constant_keys,
    jitter,
    lighting,
    ortho_camera,
    rotate_y_point,
)
from think_gen.blender_train.record import TaskRecord

FAMILY = "O-53"
VERSION = "o53-v1"
DIAL_R = 3.08
ROMAN = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
CASE_FINISH = {
    # border colour -> (case material key or rgb, roughness, metallic)
    (139, 69, 19): ("walnut", None),
    (205, 133, 63): ("maple", None),
    (0, 0, 0): ("lacquer", (28, 26, 24)),
    (105, 105, 105): ("pewter", (112, 112, 110)),
    (47, 79, 79): ("slate", (52, 74, 74)),
}


def _case_material(m: dict, border: tuple[int, int, int]):
    key, col = CASE_FINISH.get(tuple(border), ("walnut", None))
    if col is None:
        return m[key]
    metal = 0.6 if key == "pewter" else 0.0
    return b.mat(f"Clock case {key}", col, 0.38, metal)


def build(rec: TaskRecord, ctx: DesignContext) -> Built:
    """Build the clock scene for one record."""
    rng = ctx.rng("o53")
    m = st.mats()
    px = DIAL_R / rec.scene["radius"]  # world units per source pixel
    dial = rec.entity("dial")
    rim = rec.entity("rim")
    tint = [int(jitter(rng, c, 0.04)) for c in (202, 198, 184)]
    plaster = surface("Warm classroom plaster", tuple(min(255, c) for c in tint), 0.95, 100, 0.022)
    b.box("Clock room wall", (0, 0.5, 0), (14, 0.25, 14), plaster, bevel=0)
    b.cyl(
        "Wall clock case", (0, 0, 0), 3.3, 0.35, _case_material(m, rim.color), axis="Y", vertices=96
    )
    dial_mat = b.mat(f"Clock dial {dial.color}", dial.color, 0.85)
    b.cyl("Clock dial", (0, -0.20, 0), DIAL_R, 0.065, dial_mat, axis="Y", vertices=96)
    style = dial.attrs.get("number_style", "arabic")
    if style != "none":
        for h in range(1, 13):
            a = math.radians(h * 30)
            label = ROMAN[h % 12] if style == "roman" else str(h)
            b.text(
                "Clock number",
                label,
                (2.62 * math.sin(a), -0.25, 2.62 * math.cos(a)),
                0.30 if style == "roman" else 0.35,
                m["black"],
                plane="XZ",
            )
    for i in range(60):
        a = math.radians(i * 6)
        r0 = 2.95
        r1 = r0 - (0.22 if i % 5 == 0 else 0.12)
        b.tube(
            "Clock minute tick",
            [
                (r0 * math.sin(a), -0.255, r0 * math.cos(a)),
                (r1 * math.sin(a), -0.255, r1 * math.cos(a)),
            ],
            0.024 if i % 5 == 0 else 0.017,
            m["black"],
        )
    hh, mh = rec.entity("hour_hand"), rec.entity("minute_hand")
    hour_len = hh.geom.params["length"] * px
    min_len = mh.geom.params["length"] * px
    hour = b.root("Rigid clock hour hand")
    b.box(
        "Hour hand blade",
        (hour_len / 2 - 0.12, -0.32, 0),
        (hour_len + 0.24, 0.07, 0.15),
        b.mat(f"Hour hand paint {hh.color}", hh.color, 0.5),
        hour,
        bevel=0.04,
    )
    minute = b.root("Rigid clock minute hand")
    b.box(
        "Minute hand blade",
        (min_len / 2 - 0.16, -0.40, 0),
        (min_len + 0.32, 0.05, 0.09),
        b.mat(f"Minute hand paint {mh.color}", mh.color, 0.5),
        minute,
        bevel=0.025,
    )
    for f in range(rec.frames):
        # Record angles are CCW from +x with y up; on the wall +x is world X, up is world Z,
        # and looking from -Y a rotation about +Y by -angle turns +X towards +Z.
        hour.rotation_euler.y = -math.radians(hh.state(f)["angle"])
        hour.keyframe_insert("rotation_euler", frame=f + 1)
        minute.rotation_euler.y = -math.radians(mh.state(f)["angle"])
        minute.keyframe_insert("rotation_euler", frame=f + 1)
    b.cyl("Clock centre spindle", (0, -0.40, 0), 0.11, 0.16, m["brass"], axis="Y")
    b.box("Classroom wall shelf", (0, 0.1, -4.25), (9, 1.3, 0.18), m["maple"], bevel=0.04)
    for i in range(5):
        b.box(
            "Books on wall shelf",
            (-3 + i * 0.3, -0.12, -3.7),
            (0.22, 0.65, rng.uniform(0.85, 1.0)),
            st.tint(
                "Book jacket", [rng.randint(60, 160), rng.randint(70, 130), rng.randint(70, 140)]
            ),
            bevel=0.015,
        )
    constant_keys()
    cam = ortho_camera(
        (rng.uniform(-0.12, 0.12), -20, 0.3 + rng.uniform(-0.1, 0.1)),
        (0, 0, -0.3),
        jitter(rng, 10.4, 0.03),
    )
    lighting("art_studio_2k.hdr", jitter(rng, 0.65, 0.12), (0, -3, 10), jitter(rng, 1500, 0.12))
    # Anchors are hand tips; the spindle sits at the origin on the dial plane.
    anchors = {
        "hour_hand": lambda f: rotate_y_point(hour_len, hh.state(f)["angle"], -0.32),
        "minute_hand": lambda f: rotate_y_point(min_len, mh.state(f)["angle"], -0.40),
    }
    # The task sentence is the v8 prompt verbatim; only the scene sentence is added.
    prompt = "A wooden wall clock hangs on a classroom wall above a shelf of books. " + rec.prompt
    return Built(
        camera=cam,
        entity_objects={"hour_hand": [hour], "minute_hand": [minute]},
        anchors=anchors,
        prompt=prompt,
        audit={
            "number_style": style,
            "px_to_world": px,
            "identity_entities": ["hour_hand", "minute_hand"],
        },
        state_key=lambda f: f"{hh.state(f)['angle']:.3f}/{mh.state(f)['angle']:.3f}",
    )
