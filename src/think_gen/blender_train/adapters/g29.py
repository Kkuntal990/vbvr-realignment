"""G-29 chart extreme with data: mark the bar / point / pie segment holding the max or min.

Parameters (all 10,000 clips): ``chart_type`` (bar 2,577 / scatter 2,533 / pie 2,491 /
line 2,399), ``values`` (3-5), ``x_values`` (scatter only), ``extreme_type`` (max/min),
``target_index``, ``target_value``; ``metadata`` is an empty ``ChartMetadata`` stub. The
title, axis names, category names and colours are not parameters: each chart type has one
or two fixed themes, named by the raw prompt's title (6 titles) and recoverable from the v8
prompt's wording ("day"/"month", "average temperature"/"closing price").

Facts measured 2026-11-21 on the staged clips (``outputs/omni-train/train-r1/source``),
canvas px at 1024^2:

* 48 frames at 16 fps (200/200); background (249, 254, 248) as decoded; nothing moves;
  the red mark appears at once on frame 24 and stays to the end (200/200, red-pixel count
  constant from frame 24);
* the source is PIL-drawn; all text is DejaVu Sans (title 48 px, everything else 32 px,
  pie percentages 48 px), matched glyph-for-glyph (IoU 0.95-0.99 on fitted origins);
* axis charts (bar, line, scatter): 2 px black axes, y at x = 171-172 from the arrow tip
  (172, 172) to y = 773, x at y = 772-773 to the tip (852, 772); arrowheads 20 x 20;
  six y ticks (x 162-172, 2 px) at rows ``233 + 96 k``, labelled ``hi - k (hi - lo) / 5``
  where lo/hi are the data min/max: a value v sits at ``y = 713 - 480 (v - lo)/(hi - lo)``;
* bar: slot ``s = int(618 / n)``, bar ``k`` spans x ``204 + k s`` .. ``+ s // 2`` from its
  top to y = 772, palette fill with a 4 px black outline; the minimum bar is drawn 24 px
  taller than its value (top at 689 instead of 713: the generator's zero-height guard);
  value labels (dark grey) centred above each bar;
* y tick labels start at x = {1: 134, 2: 115, 3: 96, 4: 76, 5: 56}[len] (+1 for 4 chars
  with a point): the generator spaces by character count (fitted on all 155 axis clips);
  decimals per :func:`tick_labels` / :func:`value_labels`; captions (title, x-axis
  name) start at ``512 - 0.3 * size * len`` (a 0.6 em/char width estimate);
* line: points at x ``205 + k * 585 / (n - 1)``, steelblue line 5 px, dots r 12.5 (fill r 8,
  4 px black rim), value labels 40 px above; the record's line runs rim to rim (the dots
  are drawn over it); scatter: x ``205 + 585 (x - xlo)/(xhi - xlo)``, dots r 16.5 (fill
  r 12), six x ticks (2 x 9 px below the axis) with ``.1f`` labels instead of categories;
* a dot's / bar's black rim is a separate static entity with ``attrs["part_of"]`` so the
  G1 drop control removes the whole element (the rim alone would still draw the dot);
* pie: centre (512, 552), radius 390, wedges clockwise from 12 o'clock in palette order,
  black 2 px edges, percentage labels at 0.7 R on the wedge bisector;
* answer mark (red): bar - 14 px rectangle 7 px outside the bar; line - 60 px square,
  scatter - 80 px square around the point; pie - a thick red outline traced along the
  answer wedge (radial edges + arc), NOT the rectangle the prompt names (eval flag on
  G-29 00001; the prompt rule drops "rectangular" for pies, see the design).

Flags: ``min_bar_guard_misleads`` - 260 of 2,577 bar clips (142 asking for the minimum)
have a non-minimum bar drawn shorter than the guarded minimum bar. No ties and no target
mismatches over the 10,000 clips; every record builds.
"""

from __future__ import annotations

import math
import re

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import text_font
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-29"
FRAMES, FPS = 48, 16.0
REVEAL = 24
BACKGROUND = (249, 254, 248)
INK = (0, 0, 0)
GREY = (51, 51, 51)
RED = (255, 0, 0)
PALETTE = [(70, 130, 180), (135, 206, 235), (255, 140, 0), (32, 178, 170), (255, 20, 147)]
STEEL = PALETTE[0]

# Axis geometry (canvas px).
X0, Y0 = 171.5, 772.5  # axis centre lines
Y_TIP, X_TIP = 172, 852
ARROW = 20
TICK_TOP, TICK_STEP = 233.5, 96.0
V_TOP, V_SPAN = 713.0, 480.0  # value -> y = V_TOP - V_SPAN * t
TICK_X0, TICK_X1 = 162, 172
# Left x of a y tick label by its length (fitted on all 155 axis clips, IoU >= 0.92); the
# generator spaces by character count, not by glyph advance.
TICK_LABEL_X = {1: 134, 2: 115, 3: 96, 4: 76, 5: 56, 6: 37}
CAT_Y = 802
XT_LEFT, XT_SPAN = 205.0, 585.0
PIE_C, PIE_R = (512.5, 552.0), 390.0
TITLE_Y = 68
TITLE_SIZE, TEXT_SIZE, PIE_TEXT_SIZE = 48, 32, 48

THEMES = {
    "Monthly Product Sales Statistics 2024": dict(
        chart="bar",
        x="Month",
        y="Sales (units)",
        cats=["Jan", "Feb", "Mar", "Apr", "May"],
        noun="month",
        measure="sales",
    ),
    "Weekly Website Visit Statistics": dict(
        chart="bar",
        x="Day of Week",
        y="Visits (visits)",
        cats=["Mon", "Tue", "Wed", "Thu", "Fri"],
        noun="day",
        measure="visits",
    ),
    "Monthly Average Temperature in Beijing 2024": dict(
        chart="line",
        x="Month",
        y="Average Temperature (°C)",
        cats=["Jan", "Feb", "Mar", "Apr", "May"],
        noun="point",
        measure="average temperature",
    ),
    "Stock Closing Price Trend (30 Days)": dict(
        chart="line",
        x="Day",
        y="Closing Price (USD)",
        cats=["1", "2", "3", "4", "5"],
        noun="point",
        measure="closing price",
    ),
    "Product Category Sales Share 2024": dict(
        chart="pie",
        x="",
        y="",
        cats=[],
        noun="category",
        measure="sales",
    ),
    "Correlation Analysis: Math vs Physics Scores": dict(
        chart="scatter",
        x="Math Score (points)",
        y="Physics Score (points)",
        cats=[],
        noun="point",
        measure="physics score",
    ),
}


def theme_of(clip: SourceClip) -> str:
    """The chart's title, from the raw prompt (the v8 prompt removed it)."""
    m = re.search(r"titled '([^']+)'", clip.raw_prompt or "")
    if m and m.group(1) in THEMES:
        return m.group(1)
    # Fallback: the v8 wording names the theme uniquely.
    p, ct = clip.prompt.lower(), clip.parameters["chart_type"]
    for title, th in THEMES.items():
        if th["chart"] == ct and (ct in ("pie", "scatter") or th["measure"] in p):
            return title
    raise ValueError(f"{clip.clip_id}: no G-29 theme for {ct!r}")


def centred_x(body: str, size: float, centre: float = 512) -> float:
    """Left x of a centred caption: the generator estimates a width of 0.6 em per character
    (so long titles start left of the canvas and short ones sit right of centre). Value
    labels are centred on their bar / point the same way (a "-1.7" sits 4 px left of its
    glyph centre)."""
    return centre - 0.3 * size * len(body)


def tick_label_x(body: str) -> int:
    """Left x of a y tick label."""
    return TICK_LABEL_X[len(body)] + (1 if len(body) == 4 and "." in body else 0)


def tick_labels(lo: float, hi: float, chart: str) -> list[str]:
    """The six y tick labels, top to bottom, as the generator formats them.

    Measured on the 108 staged line/scatter clips (IoU fit of 0/1/2 decimals): line and bar
    use the fewest decimals that keep the six labels distinct (``.0f`` at step 0.96, ``.1f``
    at 0.94 where ``.0f`` repeats a label, ``.2f`` at step 0.08); scatter prints ``.0f`` only
    when the step is under 2 (2/52 clips) and ``.1f`` otherwise (50/52), even where ``.0f``
    would be distinct.
    """
    step = (hi - lo) / 5
    # Built upward from the minimum: a maximum of -0.0 prints "0.0" (-2.1 + 2.1 == 0.0).
    vals = [lo + (5 - k) * step for k in range(6)]
    if chart == "scatter":
        d = 0 if step < 2 else 1
        return [f"{v:.{d}f}" for v in vals]
    for d in range(4):
        labs = [f"{v:.{d}f}" for v in vals]
        if len(set(labs)) == 6:
            return labs
    return labs


def value_labels(vals: list[float], chart: str) -> list[str]:
    """Data labels printed beside the bars / points / wedges.

    Line labels are ``.1f`` unless two values print alike, then ``.2f`` (3/56 clips, e.g.
    52.00 twice); bars ``.0f``; pie ``.1f%``.
    """
    if chart == "bar":
        return [f"{v:.0f}" for v in vals]
    if chart == "pie":
        return [f"{v:.1f}%" for v in vals]
    d = 1 if len({f"{v:.1f}" for v in vals}) == len(vals) else 2
    return [f"{v:.{d}f}" for v in vals]


def text_entity(eid: str, body: str, x: float, y: float, size: float, color: tuple,
                anchor: str = "la", role: str = "static") -> Entity:  # fmt: skip
    """A printed label; ``bbox`` (canvas px, from DejaVu metrics) lets a design fit its type."""
    bb = text_font(size).getbbox(body, anchor=anchor)
    box = [round(x + bb[0], 1), round(y + bb[1], 1), round(x + bb[2], 1), round(y + bb[3], 1)]
    return Entity(
        eid, "label", role,
        Geom("text", {"text": body, "size": size, "anchor": anchor, "bbox": box}),
        color, constant_track(FRAMES, x=x, y=y), attrs={"text": body},
    )  # fmt: skip


def seg(eid: str, a: tuple, b: tuple, width: float, color: tuple = INK, role: str = "static",
        kind: str = "axis") -> Entity:  # fmt: skip
    """A straight stroke from ``a`` to ``b``."""
    ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
    return Entity(
        eid, kind, role,
        Geom("segment", {"length": math.dist(a, b), "width": width}),
        color, constant_track(FRAMES, x=a[0], y=a[1], angle=ang),
    )  # fmt: skip


def poly(eid: str, pts: list, color: tuple, role: str = "static", kind: str = "arrowhead",
         **attrs) -> Entity:  # fmt: skip
    """A filled polygon given in absolute canvas px (stored relative to its first vertex)."""
    x, y = pts[0]
    local = [[round(px - x, 2), round(py - y, 2)] for px, py in pts]
    return Entity(eid, kind, role, Geom("poly", {"points": local}), color,
                  constant_track(FRAMES, x=x, y=y), attrs=attrs)  # fmt: skip


def outline(eid: str, pts: list, width: float, color: tuple, role: str = "static",
            kind: str = "outline", visible_from: int = 0, **attrs) -> Entity:  # fmt: skip
    """A closed stroked contour (absolute canvas px)."""
    x, y = pts[0]
    local = [[round(px - x, 2), round(py - y, 2)] for px, py in pts]
    track = [state(x, y, visible=f >= visible_from) for f in range(FRAMES)]
    return Entity(eid, kind, role, Geom("outline", {"points": local, "width": width}), color,
                  track, answer_dependent=visible_from > 0, attrs=attrs)  # fmt: skip


def rect_pts(x0: float, y0: float, x1: float, y1: float) -> list:
    """Corners of an axis-aligned rectangle."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def value_y(v: float, lo: float, hi: float) -> float:
    """Canvas y of value ``v`` on the y axis."""
    return V_TOP - V_SPAN * ((v - lo) / (hi - lo) if hi > lo else 0.5)


def axes(ents: list, lo: float, hi: float, chart: str, th: dict) -> None:
    """Axes, arrowheads, y ticks, tick labels and axis names (bar / line / scatter)."""
    ents.append(seg("axis_y", (X0, Y0 + 1), (X0, Y_TIP + ARROW), 2))
    ents.append(seg("axis_x", (X0 - 0.5, Y0), (X_TIP - ARROW, Y0), 2))
    ents.append(poly("arrow_y", [(X0 + 0.5, Y_TIP), (X0 - 9.5, Y_TIP + ARROW),
                                  (X0 + 10.5, Y_TIP + ARROW)], INK))  # fmt: skip
    ents.append(poly("arrow_x", [(X_TIP, Y0 - 0.5), (X_TIP - ARROW, Y0 - 10.5),
                                  (X_TIP - ARROW, Y0 + 9.5)], INK))  # fmt: skip
    for k, body in enumerate(tick_labels(lo, hi, chart)):
        y = TICK_TOP + TICK_STEP * k
        ents.append(seg(f"ytick_{k}", (TICK_X0, y), (TICK_X1 + 0.5, y), 2))
        ents.append(text_entity(f"ytick_label_{k}", body, tick_label_x(body), round(y - 0.5),
                                TEXT_SIZE, INK))  # fmt: skip
    ents.append(text_entity("y_title", th["y"], 182, 132, TEXT_SIZE, INK))
    ents.append(text_entity("x_title", th["x"], centred_x(th["x"], TEXT_SIZE), 841, TEXT_SIZE,
                            INK, "lm"))  # fmt: skip


def build(clip: SourceClip) -> TaskRecord:  # noqa: C901
    """Build the G-29 record."""
    p = clip.parameters
    chart = p["chart_type"]
    vals = [float(v) for v in p["values"]]
    n = len(vals)
    ans = int(p["target_index"])
    title = theme_of(clip)
    th = THEMES[title]
    lo, hi = min(vals), max(vals)
    ents: list[Entity] = []
    flags: list[str] = []
    data: list[dict] = []
    mark_pts: list = []
    mark_w = 4.0
    vlabels = value_labels(vals, chart)
    if chart != "pie":
        axes(ents, lo, hi, chart, th)
    if chart == "bar":
        s = int(618 / n)
        for k, v in enumerate(vals):
            x0, x1 = 204 + k * s, 204 + k * s + s // 2
            top = round(value_y(v, lo, hi)) if v > lo else round(V_TOP) - 24
            col = PALETTE[k % len(PALETTE)]
            ents.append(poly(f"bar_{k}", rect_pts(x0, top, x1 + 1, Y0 + 0.5), col,
                             role="task", kind="bar", index=k))  # fmt: skip
            ents.append(outline(f"bar_rim_{k}", rect_pts(x0 + 2, top + 2, x1 - 1, Y0 - 2.5),
                                4, INK, kind="bar_rim", part_of=f"bar_{k}"))  # fmt: skip
            ents.append(text_entity(f"value_{k}", vlabels[k],
                                    centred_x(vlabels[k], TEXT_SIZE, (x0 + x1) / 2), top - 30,
                                    TEXT_SIZE, GREY))  # fmt: skip
            ents.append(text_entity(f"cat_{k}", th["cats"][k], (x0 + x1) / 2, CAT_Y,
                                    TEXT_SIZE, INK))  # fmt: skip
            data.append({"index": k, "value": v, "color": list(col), "label": th["cats"][k],
                         "bbox": [x0, top, x1 + 1, Y0 + 0.5],
                         "true_top": round(value_y(v, lo, hi))})  # fmt: skip
        if any(0 < V_SPAN * (v - lo) / (hi - lo) < 24 for v in vals):
            # The minimum bar's 24 px guard makes another bar look shorter than it.
            flags.append("min_bar_guard_misleads")
        b = data[ans]["bbox"]
        mark_pts = rect_pts(b[0] - 0.5, b[1] - 0.5, b[2] - 0.5, b[3] + 0.5)
        mark_w = 14.0
    elif chart in ("line", "scatter"):
        xs = p.get("x_values")
        if chart == "scatter":
            xlo, xhi = min(xs), max(xs)
            px = [XT_LEFT + XT_SPAN * ((x - xlo) / (xhi - xlo) if xhi > xlo else 0.5) for x in xs]
            xstep = (xhi - xlo) / 5
            for k in range(6):
                tx = round(XT_LEFT + XT_SPAN * k / 5)
                ents.append(seg(f"xtick_{k}", (tx + 0.5, Y0 + 1.5), (tx + 0.5, Y0 + 10), 2))
                ents.append(text_entity(f"xtick_label_{k}", f"{xlo + k * xstep:.1f}",
                                        XT_LEFT + XT_SPAN * k / 5 - 2, CAT_Y, TEXT_SIZE, INK,
                                        anchor="ma"))  # fmt: skip
        else:
            px = [XT_LEFT + XT_SPAN * k / (n - 1) for k in range(n)]
        py = [value_y(v, lo, hi) for v in vals]
        r_dot = 12.5 if chart == "line" else 16.5
        if chart == "line":
            for k in range(n - 1):
                # Only the visible part: the dots are drawn over the line, so a segment runs
                # rim to rim (a dot missing from a record is then not explained by its line).
                d = math.dist((px[k], py[k]), (px[k + 1], py[k + 1]))
                ux, uy = (px[k + 1] - px[k]) / d, (py[k + 1] - py[k]) / d
                a = (px[k] + r_dot * ux, py[k] + r_dot * uy)
                b = (px[k + 1] - r_dot * ux, py[k + 1] - r_dot * uy)
                ents.append(seg(f"line_{k}", a, b, 5, STEEL, kind="line"))
        for k in range(n):
            ents.append(Entity(
                f"point_{k}", "point", "task", Geom("circle", {"r": r_dot}), STEEL,
                constant_track(FRAMES, x=px[k], y=py[k]), attrs={"index": k},
            ))  # fmt: skip
            ents.append(Entity(
                f"point_rim_{k}", "point_rim", "static", Geom("ring", {"r": r_dot, "width": 4}),
                INK, constant_track(FRAMES, x=px[k], y=py[k]), attrs={"part_of": f"point_{k}"},
            ))  # fmt: skip
            if chart == "line":
                ents.append(text_entity(f"value_{k}", vlabels[k],
                                        centred_x(vlabels[k], TEXT_SIZE, px[k]), py[k] - 40,
                                        TEXT_SIZE, GREY))  # fmt: skip
                ents.append(text_entity(f"cat_{k}", th["cats"][k], px[k], CAT_Y, TEXT_SIZE,
                                        INK))  # fmt: skip
            data.append({
                "index": k, "value": vals[k], "x_value": xs[k] if xs else None,
                "label": th["cats"][k] if chart == "line" else None,
                "center": [round(px[k], 2), round(py[k], 2)], "color": list(STEEL),
            })  # fmt: skip
        h = 30.0 if chart == "line" else 40.0
        cx, cy = data[ans]["center"]
        mark_pts = rect_pts(cx - h, cy - h, cx + h, cy + h)
        mark_w = 5.0
    else:  # pie
        tot = sum(vals)
        a0 = 0.0
        cx, cy = PIE_C
        for k, v in enumerate(vals):
            a1 = a0 + 360.0 * v / tot
            pts = [(cx, cy)] + [
                (cx + PIE_R * math.sin(math.radians(a)), cy - PIE_R * math.cos(math.radians(a)))
                for a in _arc(a0, a1)
            ]
            col = PALETTE[k % len(PALETTE)]
            ents.append(poly(f"wedge_{k}", pts, col, role="task", kind="wedge", index=k))
            mid = math.radians((a0 + a1) / 2)
            lx, ly = cx + 0.7 * PIE_R * math.sin(mid) + 3, cy - 0.7 * PIE_R * math.cos(mid) + 4
            data.append({"index": k, "value": v, "color": list(col), "angles": [a0, a1],
                         "label_xy": [round(lx, 2), round(ly, 2)]})  # fmt: skip
            a0 = a1
        for k, d in enumerate(data):
            a = math.radians(d["angles"][0])
            ents.append(seg(f"wedge_edge_{k}", PIE_C, (cx + PIE_R * math.sin(a),
                                                        cy - PIE_R * math.cos(a)), 2))  # fmt: skip
        ents.append(Entity("pie_rim", "pie_rim", "static", Geom("ring", {"r": PIE_R + 1,
                           "width": 2}), INK, constant_track(FRAMES, x=cx, y=cy)))  # fmt: skip
        for k, d in enumerate(data):
            ents.append(text_entity(f"value_{k}", vlabels[k], *d["label_xy"],
                                    PIE_TEXT_SIZE, INK, anchor="mm"))  # fmt: skip
        a0, a1 = data[ans]["angles"]
        mark_pts = [(cx, cy)] + [
            (cx + PIE_R * math.sin(math.radians(a)), cy - PIE_R * math.cos(math.radians(a)))
            for a in _arc(a0, a1)
        ]
        mark_w = 10.0
    ents.insert(0, text_entity("title", title, centred_x(title, TITLE_SIZE), TITLE_Y, TITLE_SIZE,
                               INK, "lm"))  # fmt: skip
    target = next(e for e in ents if e.role == "task" and e.attrs.get("index") == ans)
    ents.append(outline("mark", mark_pts, mark_w, RED, role="task", kind="answer_mark",
                        visible_from=REVEAL, target=target.id))  # fmt: skip
    ext = max if p["extreme_type"] == "max" else min
    if ext(vals) != vals[ans] or abs(vals[ans] - float(p["target_value"])) > 1e-6:
        flags.append("target_not_extreme")
    if sum(v == ext(vals) for v in vals) > 1:
        flags.append("tied_extreme")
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
            "title": title,
            "x_title": th["x"],
            "y_title": th["y"],
            "data": data,
            "extreme_type": p["extreme_type"],
            "noun": th["noun"],
            "pie_center": list(PIE_C),
            "pie_radius": PIE_R,
        },  # fmt: skip
        events=[
            {"frame": REVEAL - 1, "type": "before_reveal"},
            {"frame": REVEAL, "type": "reveal"},
        ],
        flags=flags,
    )


def _arc(a0: float, a1: float, step: float = 2.0) -> list[float]:
    """Angles (deg, clockwise from 12 o'clock) from ``a0`` to ``a1`` inclusive."""
    k = max(2, int(math.ceil((a1 - a0) / step)) + 1)
    return [a0 + (a1 - a0) * i / (k - 1) for i in range(k)]
