"""Render a generic (`render_any`) clip, then audit what the camera actually sees of each task element.

    Blender -b --python scripts/pilot_real/audit_sequence_visibility.py -- <render_any args>

Written for the G-131/G-134 re-render (owner review 2026-09-24): a sequence tin was
hidden behind a carton, one stood in a cooling rack, and the far row was too small to
read. After `render_any.main()` builds and renders the scene this writes `audit.json`
next to `render.json` with, per element and per audited frame:

* `occluded_fraction` — share of the element's vertices whose camera ray first hits some
  other visible object (self-occlusion by the element's own walls does not count);
* `in_frame` — every vertex projects inside the image;
* `bbox_px` — projected width/height in pixels of the element's rim;
* `nearest_prop` — the closest non-task object standing on the bench (plan distance).

Frame 1 is audited with nothing excluded; the last frame excludes only the answer mark.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_any  # noqa: E402

TABLE_PARTS = ("Bench", "Table", "Room", "Skirting", "Leg")


def _tree(ob) -> list:
    out = [ob]
    for ch in ob.children:
        out += _tree(ch)
    return out


def _world_verts(obs) -> list:
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in obs:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        pts += [mw @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    return pts


def _visible(ob) -> bool:
    return not ob.hide_render and not ob.hide_viewport


def audit_frame(scene, cam, frame: int, exclude_prefix: tuple = ()) -> dict:
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    res = scene.render.resolution_x
    roots = sorted(
        (o for o in scene.objects if o.name.startswith("Element ") and o.parent is None),
        key=lambda o: int(o.name.split()[1].split(".")[0]),
    )
    task_names = {x.name for r in roots for x in _tree(r)}
    props = [
        o
        for o in scene.objects
        if o.type == "MESH"
        and _visible(o)
        and o.name not in task_names
        and not o.name.startswith(TABLE_PARTS)
        and not o.name.startswith("Marker")
    ]
    prop_boxes = []
    for o in props:
        corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
        z0 = min(c.z for c in corners)
        if z0 > 1.5 or max(c.z for c in corners) < -0.05:
            continue  # wall-mounted or below the bench top
        prop_boxes.append(
            (o.name, min(c.x for c in corners), max(c.x for c in corners),
             min(c.y for c in corners), max(c.y for c in corners))
        )
    origin = cam.matrix_world.translation
    out = []
    for r in roots:
        tree = [x for x in _tree(r) if x.type == "MESH"]
        own = {x.name for x in _tree(r)}
        verts = _world_verts(tree)
        if not verts or not _visible(r):
            out.append({"element": r.name, "present": False})
            continue
        occluded, blockers = 0, {}
        for v in verts:
            d = v - origin
            dist = d.length
            hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, origin, d.normalized(), distance=dist - 0.01)
            if hit and ob.name not in own and not ob.name.startswith(exclude_prefix or ("\0",)):
                occluded += 1
                blockers[ob.name] = blockers.get(ob.name, 0) + 1
        proj = [world_to_camera_view(scene, cam, v) for v in verts]
        xs = [p.x * res for p in proj]
        ys = [(1 - p.y) * res for p in proj]
        in_frame = all(0 <= p.x <= 1 and 0 <= p.y <= 1 and p.z > 0 for p in proj)
        ex = [v.x for v in verts]
        ey = [v.y for v in verts]
        near = None
        for name, x0, x1, y0, y1 in prop_boxes:
            dx = max(x0 - max(ex), min(ex) - x1, 0.0)
            dy = max(y0 - max(ey), min(ey) - y1, 0.0)
            dd = (dx * dx + dy * dy) ** 0.5
            if near is None or dd < near[1]:
                near = (name, dd)
        out.append(
            {
                "element": r.name,
                "present": True,
                "world_centre": [round((min(ex) + max(ex)) / 2, 3), round((min(ey) + max(ey)) / 2, 3)],
                "world_size": [round(max(ex) - min(ex), 3), round(max(ey) - min(ey), 3)],
                "vertices": len(verts),
                "occluded_fraction": round(occluded / len(verts), 4),
                "blockers": blockers,
                "in_frame": in_frame,
                "bbox_px": [
                    round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)
                ],
                "size_px": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)],
                "nearest_prop": [near[0], round(near[1], 3)] if near else None,
            }
        )
    return {"frame": frame, "excluded": list(exclude_prefix), "elements": out}


def main() -> None:
    render_any.main()
    argv = sys.argv[sys.argv.index("--") + 1 :]
    out = Path(argv[argv.index("--out") + 1])
    scene = bpy.context.scene
    cam = scene.camera
    last = scene.frame_end
    report = {
        "frames": [audit_frame(scene, cam, 1), audit_frame(scene, cam, last, ("Marker",))],
    }
    (out / "audit.json").write_text(json.dumps(report, indent=2))
    print(f"AUDIT_COMPLETE {out}", flush=True)


if __name__ == "__main__":
    main()
