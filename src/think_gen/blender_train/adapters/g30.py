"""G-30 chart extreme without data: mark the bar / point / pie segment holding the max or min.

Parameters (all 10,000 clips): ``chart_type`` (bar 1,724 / scatter 1,695 / line 1,680 /
horizontal_bar 1,676 / area 1,621 / pie 1,604), ``values`` (3-8 integers, 10..100, all
distinct within a clip), ``data_points`` (index, value and colour per item; colours are the
fixed 8-colour palette in index order), ``extreme_type`` (max / min), ``target_index``,
``target_value``. The charts carry no text at all (no title, ticks, labels or legend).

Facts measured 2026-11-23 on the staged clips (``outputs/blender-train-1m/source``; layout
fits over all 72 bar, 89 scatter/line/area and the pie clips of the 200), canvas px at
1024^2:

* 48 frames at 16 fps; background (251, 253, 250) as decoded; nothing moves; the red mark
  appears at once on frame 24 and stays to the end (200/200);
* axes (all but pie): 4 px black y axis x 151..154 from y 173 to 873, arrow tip (153.5,
  153), base 143..164 at y 174; x axis y 870..873 from x 151 to 851, arrow tip (871.5,
  871.5), base y 861..881 at x 851;
* bar: ``slot = 688 // n``; bar ``k`` outline box x ``153 + slot (k + 1/2)`` .. ``+ slot/2``
  (+-1 px rounding), top ``801.3 - 574.9 t`` (``t = (v - lo) / (hi - lo)``, max residual
  1.3 px), bottom 871; 2 px black outline; the minimum bar (t = 0) is drawn with top 772
  instead of 801 (a 29 px guard);
* horizontal bar (n = 3-5): ``slot = 573 // n``; bar ``k`` (top to bottom) y
  ``224.5 + slot (k + 1/4)`` .. ``+ slot/2 - 1``; x 154 .. ``151.8 + 689 t`` (residual
  1.5 px); the minimum is drawn 187 long (guard);
* scatter: x ``237.6 + 518.9 k / (n - 1)``, y ``783.8 - 541.1 t``, dot r 20 incl. a 2 px
  black rim; line and area: x ``221.6 + 551.1 k / (n - 1)``, y ``800.3 - 573.9 t``, dot r 16
  incl. rim; the line chart joins the points with a 5 px steelblue line, the area chart
  fills the polygon down to the x axis (y 871) in steelblue and strokes the top edge with
  a 2 px black line (no black on the vertical sides);
* pie: centre (512, 512), radius 409, wedges clockwise from 12 o'clock in index order,
  4 px black radial edges, 3 px black rim;
* answer mark (red): bar / horizontal bar - 16 px lines along the bar's outline box (the
  generator draws four lines, so the corners are notched); scatter - square of half side
  50, line / area - half side 40, both 16 px; pie - 14 px line tracing the answer wedge.

Flags / defect register (10,000 clips):

* ``target_not_extreme`` 7 (00001852, 00002805, 00004385, 00004602, 00004962, 00008749,
  00009955; the vbvr-1m ``flagged_clips.csv`` rows): the marked item is not the asked-for
  extreme. D6: the record re-solves the mark onto the true extreme (``g1_record`` keeps the
  source's mark so G1 still tests the drawing on these clips).
* ``min_bar_guard_misleads`` 500 (bar 348, horizontal bar 152): another bar lies within the
  guard of the minimum and is drawn shorter than the guarded minimum bar. The record keeps
  the source geometry (G1); designs build bars at their values.
* No ties (values are distinct in all 10,000), no ``target_value`` mismatches.
"""

from __future__ import annotations

import copy
import math

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-30"
FRAMES, FPS = 48, 16.0
REVEAL = 24
BACKGROUND = (251, 253, 250)
INK = (0, 0, 0)
RED = (255, 0, 0)
STEEL = (70, 130, 180)

# Axes.
AXIS_X0, AXIS_X1 = 151, 155  # y axis columns (exclusive end)
AXIS_Y0, AXIS_Y1 = 870, 874  # x axis rows
Y_TIP, X_TIP = 153, 871.5
BASE_Y = 871  # bars stand on / area fills down to this row
# Vertical bars.
VBAR_X0, VBAR_SPAN = 153.0, 688
VBAR_TOP0, VBAR_DT = 801.3, 574.9
VBAR_GUARD_TOP = 772
# Horizontal bars.
HBAR_Y0, HBAR_SPAN = 224.5, 573
HBAR_X0, HBAR_RIGHT0, HBAR_DT = 154, 151.8, 689.0
HBAR_GUARD_RIGHT = 187
# Points.
SCATTER = dict(x0=237.6, dx=518.9, y0=783.8, dy=541.1, r=20, mark_half=50)
LINE = dict(x0=221.6, dx=551.1, y0=800.3, dy=573.9, r=16, mark_half=40)
LINE_W, AREA_EDGE_W = 5.0, 2.0
# Pie.
PIE_C, PIE_R = (512.0, 512.0), 409.0
PIE_EDGE_W, PIE_RIM_W = 4.0, 3.0
MARK_W, PIE_MARK_W = 16.0, 14.0
NOUN = {"bar": "bar", "horizontal_bar": "bar", "scatter": "point", "line": "point",
        "area": "point", "pie": "segment"}  # fmt: skip


def poly(eid: str, pts: list, color: tuple, role: str = "static", kind: str = "axis",
         **attrs) -> Entity:  # fmt: skip
    """A filled polygon given in absolute canvas px (stored relative to its first vertex)."""
    x, y = pts[0]
    local = [[round(px - x, 2), round(py - y, 2)] for px, py in pts]
    return Entity(eid, kind, role, Geom("poly", {"points": local}), color,
                  constant_track(FRAMES, x=x, y=y), attrs=attrs)  # fmt: skip


def outline(eid: str, pts: list, width: float, color: tuple, role: str = "static",
            kind: str = "outline", visible_from: int = 0, closed: bool = True,
            **attrs) -> Entity:  # fmt: skip
    """A stroked contour (absolute canvas px); ``closed=False`` strokes an open polyline as
    a list of two-point loops."""
    x, y = pts[0]
    local = [[round(px - x, 2), round(py - y, 2)] for px, py in pts]
    params: dict = {"points": local, "width": width}
    if not closed:
        params["loops"] = [[local[i], local[i + 1]] for i in range(len(local) - 1)]
    track = [state(x, y, visible=f >= visible_from) for f in range(FRAMES)]
    return Entity(eid, kind, role, Geom("outline", params), color, track,
                  answer_dependent=visible_from > 0, attrs=attrs)  # fmt: skip


def rect(x0: float, y0: float, x1: float, y1: float) -> list:
    """Corners of an axis-aligned rectangle."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def axes(ents: list) -> None:
    """The two black axes with their arrowheads."""
    ents.append(poly("axis_y", rect(AXIS_X0, Y_TIP + 20, AXIS_X1, AXIS_Y1), INK))
    ents.append(poly("axis_x", rect(AXIS_X0, AXIS_Y0, X_TIP - 20, AXIS_Y1), INK))
    ents.append(poly("arrow_y", [(153.5, Y_TIP), (164, Y_TIP + 21), (143, Y_TIP + 21)], INK,
                     kind="arrowhead"))  # fmt: skip
    ents.append(poly("arrow_x", [(X_TIP, 871.5), (X_TIP - 21, 861), (X_TIP - 21, 882)], INK,
                     kind="arrowhead"))  # fmt: skip


def norm(vals: list[float]) -> list[float]:
    """``t = (v - lo) / (hi - lo)`` per value."""
    lo, hi = min(vals), max(vals)
    return [(v - lo) / (hi - lo) if hi > lo else 0.5 for v in vals]


def _arc(a0: float, a1: float, step: float = 2.0) -> list[float]:
    """Angles (deg, clockwise from 12 o'clock) from ``a0`` to ``a1`` inclusive."""
    k = max(2, int(math.ceil((a1 - a0) / step)) + 1)
    return [a0 + (a1 - a0) * i / (k - 1) for i in range(k)]


def _pie_pt(a: float, r: float = PIE_R) -> tuple[float, float]:
    return (PIE_C[0] + r * math.sin(math.radians(a)), PIE_C[1] - r * math.cos(math.radians(a)))


def _build(clip: SourceClip, ans: int, flags: list[str]) -> TaskRecord:  # noqa: C901
    p = clip.parameters
    chart = p["chart_type"]
    vals = [float(v) for v in p["values"]]
    cols = [tuple(d["color"]) for d in sorted(p["data_points"], key=lambda d: d["index"])]
    n = len(vals)
    ts = norm(vals)
    ents: list[Entity] = []
    data: list[dict] = []
    mark_pts: list = []
    mark_w = MARK_W
    if chart != "pie":
        axes(ents)
    if chart == "bar":
        slot = VBAR_SPAN // n
        for k, t in enumerate(ts):
            x0 = VBAR_X0 + slot * (k + 0.5)
            x1 = x0 + slot / 2
            top = VBAR_GUARD_TOP if t == 0 else VBAR_TOP0 - VBAR_DT * t
            ents.append(poly(f"bar_{k}", rect(x0, top, x1, BASE_Y + 1), cols[k], role="task",
                             kind="bar", index=k))  # fmt: skip
            ents.append(outline(f"bar_rim_{k}", rect(x0 + 0.5, top + 0.5, x1 - 0.5, BASE_Y + 0.5),
                                2, INK, kind="bar_rim", part_of=f"bar_{k}"))  # fmt: skip
            data.append({"index": k, "value": vals[k], "t": t, "color": list(cols[k]),
                         "bbox": [x0, top, x1, BASE_Y + 1],
                         "true_top": VBAR_TOP0 - VBAR_DT * t})  # fmt: skip
        if any(0 < t and VBAR_TOP0 - VBAR_DT * t > VBAR_GUARD_TOP for t in ts):
            flags.append("min_bar_guard_misleads")
        b = data[ans]["bbox"]
        mark_pts = rect(b[0], b[1] + 0.5, b[2] + 0.5, b[3] - 0.5)
    elif chart == "horizontal_bar":
        slot = HBAR_SPAN // n
        for k, t in enumerate(ts):
            y0 = HBAR_Y0 + slot * (k + 0.25)
            y1 = y0 + slot / 2
            right = HBAR_GUARD_RIGHT if t == 0 else HBAR_RIGHT0 + HBAR_DT * t
            ents.append(poly(f"bar_{k}", rect(HBAR_X0, y0, right + 1, y1), cols[k], role="task",
                             kind="bar", index=k))  # fmt: skip
            ents.append(outline(f"bar_rim_{k}", rect(HBAR_X0 + 0.5, y0 + 0.5, right + 0.5,
                                                     y1 - 0.5), 2, INK, kind="bar_rim",
                                part_of=f"bar_{k}"))  # fmt: skip
            data.append({"index": k, "value": vals[k], "t": t, "color": list(cols[k]),
                         "bbox": [HBAR_X0, y0, right + 1, y1],
                         "true_right": HBAR_RIGHT0 + HBAR_DT * t})  # fmt: skip
        if any(0 < t and HBAR_RIGHT0 + HBAR_DT * t < HBAR_GUARD_RIGHT for t in ts):
            flags.append("min_bar_guard_misleads")
        b = data[ans]["bbox"]
        mark_pts = rect(b[0], b[1] + 0.5, b[2] - 0.5, b[3] - 0.5)
    elif chart in ("scatter", "line", "area"):
        g = SCATTER if chart == "scatter" else LINE
        px = [g["x0"] + g["dx"] * k / (n - 1) for k in range(n)]
        py = [g["y0"] - g["dy"] * t for t in ts]
        r = g["r"]
        if chart == "area":
            pts = [(px[0], BASE_Y)] + list(zip(px, py)) + [(px[-1], BASE_Y)]
            ents.append(poly("area_fill", pts, STEEL, kind="area"))
            ents.append(outline("area_edge", list(zip(px, py)), AREA_EDGE_W, INK, kind="area_edge",
                                closed=False))  # fmt: skip
        if chart == "line":
            for k in range(n - 1):
                # Rim to rim: the dots are drawn over the line, so a dot missing from a record
                # is not explained by its line (G-29 pattern).
                d = math.dist((px[k], py[k]), (px[k + 1], py[k + 1]))
                ux, uy = (px[k + 1] - px[k]) / d, (py[k + 1] - py[k]) / d
                a = (px[k] + r * ux, py[k] + r * uy)
                bb = (px[k + 1] - r * ux, py[k + 1] - r * uy)
                ents.append(outline(f"line_{k}", [a, bb], LINE_W, STEEL, kind="line",
                                    closed=False))  # fmt: skip
        for k in range(n):
            ents.append(Entity(
                f"point_{k}", "point", "task", Geom("circle", {"r": r - 1}), cols[k],
                constant_track(FRAMES, x=px[k], y=py[k]), attrs={"index": k},
            ))  # fmt: skip
            ents.append(Entity(
                f"point_rim_{k}", "point_rim", "static", Geom("ring", {"r": r, "width": 2}), INK,
                constant_track(FRAMES, x=px[k], y=py[k]), attrs={"part_of": f"point_{k}"},
            ))  # fmt: skip
            data.append({"index": k, "value": vals[k], "t": ts[k], "color": list(cols[k]),
                         "center": [round(px[k], 2), round(py[k], 2)], "r": r})  # fmt: skip
        h = g["mark_half"]
        cx, cy = data[ans]["center"]
        mark_pts = rect(cx - h, cy - h, cx + h, cy + h)
    elif chart == "pie":
        tot = sum(vals)
        a0 = 0.0
        for k, v in enumerate(vals):
            a1 = a0 + 360.0 * v / tot
            pts = [PIE_C] + [_pie_pt(a) for a in _arc(a0, a1)]
            ents.append(poly(f"wedge_{k}", pts, cols[k], role="task", kind="wedge", index=k))
            data.append({"index": k, "value": v, "color": list(cols[k]), "angles": [a0, a1]})
            a0 = a1
        for k, d in enumerate(data):
            ents.append(outline(f"wedge_edge_{k}", [PIE_C, _pie_pt(d["angles"][0])], PIE_EDGE_W,
                                INK, kind="wedge_edge", closed=False))  # fmt: skip
        ents.append(Entity("pie_rim", "pie_rim", "static", Geom("ring", {"r": PIE_R + 1,
                           "width": PIE_RIM_W}), INK, constant_track(FRAMES, x=PIE_C[0],
                           y=PIE_C[1])))  # fmt: skip
        a0, a1 = data[ans]["angles"]
        mark_pts = [PIE_C] + [_pie_pt(a) for a in _arc(a0, a1)]
        mark_w = PIE_MARK_W
    else:
        raise ValueError(f"{clip.clip_id}: unknown chart type {chart!r}")
    target = next(e for e in ents if e.role == "task" and e.attrs.get("index") == ans)
    ents.append(outline("mark", mark_pts, mark_w, RED, role="task", kind="answer_mark",
                        visible_from=REVEAL, target=target.id))  # fmt: skip
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"target_index": ans, "extreme_type": p["extreme_type"], "target": target.id},
        background=BACKGROUND,
        scene={
            "chart_type": chart,
            "noun": NOUN[chart],
            "data": data,
            "extreme_type": p["extreme_type"],
            "pie_center": list(PIE_C),
            "pie_radius": PIE_R,
            "source_target_index": int(p["target_index"]),
        },  # fmt: skip
        events=[
            {"frame": REVEAL - 1, "type": "before_reveal"},
            {"frame": REVEAL, "type": "reveal"},
        ],
        flags=flags,
    )


def solved_index(clip: SourceClip) -> int:
    """Index of the asked-for extreme (values are distinct in all 10,000 clips)."""
    v = clip.parameters["values"]
    return v.index(max(v) if clip.parameters["extreme_type"] == "max" else min(v))


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-30 record; a mark the source puts on a non-extreme is re-solved (D6)."""
    src = int(clip.parameters["target_index"])
    ans = solved_index(clip)
    flags = [] if ans == src else ["target_not_extreme", "resolved_to_stated_rule"]
    return _build(clip, ans, flags)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (its own mark), for gate G1."""
    c = copy.deepcopy(clip)
    return _build(c, int(clip.parameters["target_index"]), [])
