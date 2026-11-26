"""G-27 read the chart (table): mark the cell holding the max / min of one row or column.

Parameters (all 10,000 clips): ``row_category`` (21 names), ``row_items`` (3-4 items plus a
final "Total"; 4 or 5 rows), ``col_category`` (18 names), ``col_items`` (3 or 4),
``data`` (``row -> col -> int``, 3..35,306; the Total row is the column sum in 10,000 of
10,000), ``search_direction`` (row 5,003 / column 4,997), ``search_type`` (max / min),
``search_item`` (the row or column named by the prompt), ``target_row``, ``target_col``,
``target_value``, ``data_type`` (7 names; worded in the prompt). Table sizes: 4x3 1,676,
4x4 1,703, 5x3 3,326, 5x4 3,295 (rows incl. Total x columns). The title ("2026 Outlet
Sales Report by Brand", ...) is not a parameter and its wording is not recoverable.

Facts measured 2026-11-23 on the staged clips (``outputs/blender-train-1m/source``), canvas
px at 1024^2:

* 48 frames at 16 fps; background (249, 254, 248) as decoded; nothing moves; the red mark
  appears at once on frame 24 and stays to the end (same timing as G-29);
* table: x 80..944, header column 80..320 (240 px), data columns ``624 / ncol`` px wide
  (156 or 208), rows 100 px; ``nrow + 1`` rows (header + data rows incl. Total) centred on
  y = 507, so the table top is ``507 - 50 (nrow + 1)`` (257 for 4 data rows, 207 for 5);
* 1 px grid lines (192, 197, 191) on every cell border (one ``grid`` entity, a loop per
  rule); header row (incl. the corner cell) and header column filled (234, 239, 233), the
  Total label cell (216, 221, 215) - all in ``scene["fills"]``; only the Total cell is also
  an entity (the light shade lies within G1's colour tolerance of the background); a 1 px
  grey diagonal (150, 155, 149) across the corner cell, top-left to bottom-right;
* text is DejaVu Sans Bold, black: values 42 px, column headers 38 px, row labels 32 px,
  each placed as the generator does (fitted by IoU on every cell of 22 clips, mean IoU
  0.83-0.94): ``(x, y) = (cx - w/2, cy - h/2)`` with ``w, h`` the 'la' ink box and
  ``(cx, cy)`` the cell centre. Long column headers overflow their cell into the next one
  (e.g. "Samsung", 197 px in a 156 px cell), as the source draws them;
* column category (grey (99, 103, 98), Bold 42) centred over the data columns at
  ``(632, top - 34)``; row category the same, rotated 90 deg, centred at (47, 506);
* title: black Bold text on a band ``top - 123 .. top - 83``, words not in the parameters;
* answer mark: red (236, 6, 6) rectangle on the cell's own border box (x0..x1-1,
  y0..y1-1), 7 px stroke drawn inward.

G1 coverage: the title band and the rotated row-category label are ``g1_ignore`` (the
title's words are not parameters; the raster cannot rotate text). Both are flagged.

Defect register (10,000 clips): ``tied_extreme`` 38 - two cells of the searched row /
column hold the extreme; the source marks the first in reading order (38 of 38), kept and
flagged. No target mismatches, no Total-row targets, Totals equal the column sums.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.raster import text_font
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "G-27"
FRAMES, FPS = 48, 16.0
REVEAL = 24
BACKGROUND = (249, 254, 248)
INK = (0, 0, 0)
GREY_TEXT = (99, 103, 98)
GRID = (192, 197, 191)
DIAGONAL = (150, 155, 149)
HEADER_FILL = (234, 239, 233)
TOTAL_FILL = (216, 221, 215)
RED = (236, 6, 6)
BOLD = "DejaVuSans-Bold.ttf"

TABLE_X0, HEAD_X1, TABLE_X1 = 80, 320, 944
ROW_H = 100
CENTRE_Y = 507
VALUE_SIZE, COL_SIZE, ROW_SIZE, CAT_SIZE = 42, 38, 32, 42
CAT_DY = -34  # column category centre above the table top
ROW_CAT_XY = (47, 506)
TITLE_BAND = (-130, -76)  # relative to the table top (ink measured -123..-83)
MARK_W = 7.0


def _ink_wh(body: str, size: float) -> list[float]:
    """Ink width and height of Bold text (designs cannot measure fonts inside Blender)."""
    bb = text_font(size, BOLD).getbbox(body)
    return [bb[2] - bb[0], bb[3] - bb[1]]


def table_top(nrow: int) -> int:
    """Canvas y of the table's top border for ``nrow`` data rows (incl. Total)."""
    return CENTRE_Y - ROW_H * (nrow + 1) // 2


def col_x(ncol: int) -> list[float]:
    """Canvas x of every vertical border (header column, then each data column)."""
    cw = (TABLE_X1 - HEAD_X1) / ncol
    return [TABLE_X0, HEAD_X1] + [HEAD_X1 + cw * (j + 1) for j in range(ncol)]


def text_entity(eid: str, body: str, cx: float, cy: float, size: float, color: tuple,
                role: str = "static", **attrs) -> Entity:  # fmt: skip
    """Bold text centred on ``(cx, cy)`` the way the generator does it (ink box halves)."""
    bb = text_font(size, BOLD).getbbox(body)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    x, y = cx - w / 2 - 0.5, cy - h / 2
    box = [round(x + bb[0], 1), round(y + bb[1], 1), round(x + bb[2], 1), round(y + bb[3], 1)]
    return Entity(
        eid, "label" if role == "static" else "value", role,
        Geom("text", {"text": body, "size": size, "anchor": "la", "font": BOLD, "bbox": box}),
        color, constant_track(FRAMES, x=x, y=y), attrs={"text": body, **attrs},
    )  # fmt: skip


def line(eid: str, a: tuple, b: tuple, color: tuple, width: float = 1.0) -> Entity:
    """A straight 1 px stroke (stored as a closed two-point outline)."""
    pts = [[0, 0], [b[0] - a[0], b[1] - a[1]]]
    return Entity(eid, "grid", "static", Geom("outline", {"points": pts, "width": width}),
                  color, constant_track(FRAMES, x=a[0], y=a[1]))  # fmt: skip


def build(clip: SourceClip) -> TaskRecord:
    """Build the G-27 record."""
    p = clip.parameters
    rows, cols = list(p["row_items"]), list(p["col_items"])
    nrow, ncol = len(rows), len(cols)
    top = table_top(nrow)
    bottom = top + ROW_H * (nrow + 1)
    xs = col_x(ncol)
    ents: list[Entity] = []
    # Fills (header row incl. the corner, header column, the darker Total label cell) for
    # the design. The light header shade lies within G1's colour tolerance of the background
    # (G1 cannot test it) and stays scene data; the Total cell is 57-61 RGB from the
    # background, so it is also an entity (00000013 left it unexplained).
    fills = [
        {"color": list(HEADER_FILL), "points": [[TABLE_X0, top], [TABLE_X1, top],
         [TABLE_X1, top + ROW_H], [HEAD_X1, top + ROW_H], [HEAD_X1, top + ROW_H * nrow],
         [TABLE_X0, top + ROW_H * nrow]]},
        {"color": list(TOTAL_FILL), "points": [[TABLE_X0, top + ROW_H * nrow],
         [HEAD_X1, top + ROW_H * nrow], [HEAD_X1, bottom], [TABLE_X0, bottom]]},
    ]  # fmt: skip
    ents.append(Entity(
        "fill_total", "fill", "static", Geom("poly", {"points": [[0, 0], [HEAD_X1 - TABLE_X0, 0],
        [HEAD_X1 - TABLE_X0, ROW_H], [0, ROW_H]]}), TOTAL_FILL,
        constant_track(FRAMES, x=TABLE_X0, y=top + ROW_H * nrow),
    ))  # fmt: skip
    # Grid: every cell border as one entity (one loop per 1 px rule); the corner diagonal.
    loops = [[[TABLE_X0, top + ROW_H * k], [TABLE_X1, top + ROW_H * k]] for k in range(nrow + 2)]
    loops += [[[round(x), top], [round(x), bottom]] for x in xs]
    ents.append(Entity(
        "grid", "grid", "static",
        Geom("outline", {"points": loops[0], "loops": loops, "width": 1.0}), GRID,
        constant_track(FRAMES, x=0, y=0),
    ))  # fmt: skip
    ents.append(line("diagonal", (TABLE_X0, top), (HEAD_X1, top + ROW_H), DIAGONAL))
    # Labels.
    ents.append(text_entity("col_category", p["col_category"], (HEAD_X1 + TABLE_X1) / 2,
                            top + CAT_DY, CAT_SIZE, GREY_TEXT))  # fmt: skip
    cells: dict[tuple[int, int], list[float]] = {}
    for j, c in enumerate(cols):
        ents.append(text_entity(f"col_head_{j}", c, (xs[j + 1] + xs[j + 2]) / 2, top + ROW_H / 2,
                                COL_SIZE, INK, col=j))  # fmt: skip
    for i, r in enumerate(rows):
        cy = top + ROW_H * (i + 1) + ROW_H / 2
        ents.append(text_entity(f"row_head_{i}", r, (TABLE_X0 + HEAD_X1) / 2, cy, ROW_SIZE, INK,
                                row=i))  # fmt: skip
    # Task: every value cell.
    for i, r in enumerate(rows):
        y0 = top + ROW_H * (i + 1)
        for j, c in enumerate(cols):
            x0, x1 = xs[j + 1], xs[j + 2]
            cells[(i, j)] = [round(x0, 2), y0, round(x1, 2), y0 + ROW_H]
            ents.append(text_entity(
                f"value_{i}_{j}", str(p["data"][r][c]), (x0 + x1) / 2, y0 + ROW_H / 2,
                VALUE_SIZE, INK, role="task", row=i, col=j, index=i * ncol + j,
                value=int(p["data"][r][c]),
            ))  # fmt: skip
    ti, tj = rows.index(p["target_row"]), cols.index(p["target_col"])
    x0, y0, x1, y1 = cells[(ti, tj)]
    x0, x1 = round(x0), round(x1)
    inset = (MARK_W - 1) / 2
    pts = [[0, 0], [x1 - 1 - 2 * inset - x0, 0], [x1 - 1 - 2 * inset - x0, y1 - 1 - 2 * inset - y0],
           [0, y1 - 1 - 2 * inset - y0]]  # fmt: skip
    track = [state(x0 + inset, y0 + inset, visible=f >= REVEAL) for f in range(FRAMES)]
    ents.append(Entity(
        "mark", "answer_mark", "task", Geom("outline", {"points": pts, "width": MARK_W}), RED,
        track, answer_dependent=True, attrs={"target": f"value_{ti}_{tj}"},
    ))  # fmt: skip
    # Answer check under the stated rule (Total row excluded from a column search).
    flags = ["title_not_in_parameters", "row_category_label_not_rasterised"]
    if p["search_direction"] == "row":
        span = [(rows.index(p["search_item"]), j) for j in range(ncol)]
    else:
        span = [(i, cols.index(p["search_item"])) for i in range(nrow) if rows[i] != "Total"]
    vals = [p["data"][rows[i]][cols[j]] for i, j in span]
    ext = max(vals) if p["search_type"] == "max" else min(vals)
    hits = [s for s, v in zip(span, vals) if v == ext]
    if (ti, tj) not in hits or p["data"][rows[ti]][cols[tj]] != p["target_value"]:
        flags.append("target_not_extreme")
    if len(hits) > 1:
        flags.append("tied_extreme")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"target_row": ti, "target_col": tj, "target": f"value_{ti}_{tj}",
                "search_direction": p["search_direction"], "search_type": p["search_type"]},
        background=BACKGROUND,
        scene={
            "rows": rows, "cols": cols, "nrow": nrow, "ncol": ncol,
            "row_category": p["row_category"], "col_category": p["col_category"],
            "data_type": p["data_type"], "search_item": p["search_item"],
            "search_direction": p["search_direction"], "search_type": p["search_type"],
            "table_top": top, "table_bottom": bottom, "col_x": [round(x, 2) for x in xs],
            "cells": {f"{i},{j}": v for (i, j), v in cells.items()},
            "total_row": nrow - 1,
            "fills": fills,
            "row_category_xy": list(ROW_CAT_XY),
            "row_category_ink": _ink_wh(p["row_category"], CAT_SIZE),
            "g1_ignore": [
                [0, top + TITLE_BAND[0], 1024, top + TITLE_BAND[1]],
                [0, top + ROW_H // 2, TABLE_X0 - 2, bottom],
            ],
        },  # fmt: skip
        events=[
            {"frame": REVEAL - 1, "type": "before_reveal"},
            {"frame": REVEAL, "type": "reveal"},
        ],
        flags=flags,
    )
