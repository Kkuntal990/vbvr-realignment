"""O-14 shape analogy, scale then style: A -> B -> C :: D -> ? -> ?.

Facts measured 2026-11-21 on the 200 staged clips (parameter facts on all 10,000):

* 90 frames at 16 fps (200/200); background (251, 253, 250). The parameters carry no
  centres: the layout is fixed, columns x ``COL_X``, rows y ``ROW_Y`` (fitted on source
  bounding boxes and confirmed by G1), arrows centred midway between the columns.
* Row 1 (example): A at ``scale_from`` in ``style_from``, B at ``scale_to`` in
  ``style_from``, C at ``scale_to`` in ``style_to``. Row 2: D at ``scale_from`` in
  ``style_from``; E and F appear later. One symbol per row, one colour (``color``) for the
  whole clip (10,000/10,000).
* Symbols are the O-7..O-14 generator library (``o13.primitives``) at half-size
  ``51.2 x FACTOR[scale]`` (the box of a ``medium`` shape is 102.4 px; tiny 0.6, small 0.8,
  large 1.3, extra_large 1.6, huge 1.9), measured on square/circle/minus/plus boxes.
  Outline strokes keep a fixed pixel width at every scale (2 / 4 / 6 px), drawn inside the
  shape edge, so a resizing outline is described per frame (state ``loops``).
* Timing (40 clips by pixel activity, confirmed by G1 on 200):
  - frames 0-19: a small grey "?" in each empty slot;
  - frame 20: E appears at ``scale_from`` in ``style_from``, and its size moves linearly to
    ``scale_to`` by frame 44 (``s = s_from + (s_to - s_from) * (f - 20) / 24``);
  - frame 45: F appears **filled** at ``scale_to``;
  - frame 57: F takes ``style_to``; when ``style_to`` is ``filled`` F is drawn as a **thin
    outline** from 57 and filled again from 70.
"""

from __future__ import annotations

from think_gen.blender_train.adapters import o13
from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-14"
FRAMES, FPS = 90, 16.0
SHOW_E, SCALE_END, SHOW_F, STYLE_F, FINAL = 20, 44, 45, 57, 70
BACKGROUND = o13.BACKGROUND
ARROW = o13.ARROW
ARROW_POLY = o13.ARROW_POLY
COL_X = (172.5, 480.5, 788.5)
ROW_Y = (340.5, 682.5)
ARROW_X = (326.5, 634.5)
QMARK = o13.QMARK
QMARK_OFFSET = o13.QMARK_OFFSET
BASE_HALF = 51.2
FACTOR = {"tiny": 0.6, "small": 0.8, "medium": 1.0, "large": 1.3, "extra_large": 1.6,
          "huge": 1.9}  # fmt: skip
WIDTH = o13.WIDTH
BLINK = o13.BLINK
# Projected template geometry for the natural design (designs/o14.py): rings inset 1.5 x the
# source stroke (3 / 6 / 9 px) so the three weights stay apart at 512^2, where one source
# px is under half a rendered px.
PROJ_INSETS = (("thin_outline", 3.0), ("outline", 6.0), ("thick_outline", 9.0))


def template(symbol: str, s: float, style: str) -> dict:
    """Projected-light geometry of one cell (canvas px, centre-relative, y down).

    ``{"fill": [contour, ...]}`` for ``filled``; otherwise ``{"loops": [{"outer", "holes"}]}``
    with each drawn outline (union; the crescent's two circles) and its inset contours.
    """
    prof = o13.profile(symbol, round(s, 2), PROJ_INSETS)
    if style == "filled":
        return {"fill": prof["fill"]}
    return {"loops": [{"outer": lp["outer"], "holes": lp["holes"][style]} for lp in prof["loops"]]}


def reads_filled(t: dict) -> bool:
    """Whether an outline template has no opening left (thin arms eaten by the inset)."""
    return "loops" in t and not any(lp["holes"] for lp in t["loops"])


def half(scale: str) -> float:
    """Half-size (px) of a symbol box at ``scale``."""
    return round(BASE_HALF * FACTOR[scale], 4)


def scaled_state(symbol: str, style: str, s: float, x: float, y: float, visible: bool) -> dict:
    """A state carrying the cell's own outline at half-size ``s`` (scale 1)."""
    g = o13.geom(symbol, style, round(s, 2))
    extra = {"points": g.params["points"]}
    if g.type == "outline":
        extra = {"loops": g.params["loops"]}
    return state(x, y, visible=visible, **extra)


def cell(
    eid: str,
    symbol: str,
    style: str,
    scale: str,
    color: list[int],
    row: int,
    col: int,
    shown: range,
    answer: bool,
    final_style: str | None = None,
) -> Entity:
    """One analogy cell in one style at one scale over the frames ``shown``."""
    x, y = COL_X[col], ROW_Y[row]
    return Entity(
        eid,
        "analogy_shape",
        "task",
        o13.geom(symbol, style, half(scale)),
        tuple(color),
        [state(x, y, visible=f in shown) for f in range(FRAMES)],
        answer_dependent=answer,
        attrs={
            "symbol": symbol,
            "style": style,
            "final_style": final_style or style,
            "scale": scale,
            "half": half(scale),
            "width": WIDTH.get(style),
            "row": row,
            "col": col,
            "outlined": style != "filled",
            "g1_explain_only": WIDTH.get(style) == 2,
        },
    )


def e_half(s_from: str, s_to: str, f: int) -> float:
    """Half-size of E on frame ``f`` (linear from ``SHOW_E`` to ``SCALE_END``)."""
    u = min(max((f - SHOW_E) / (SCALE_END - SHOW_E), 0.0), 1.0)
    return half(s_from) + (half(s_to) - half(s_from)) * u


def answer_cells(
    sym: str, st_from: str, st_to: str, sc_from: str, sc_to: str, color: list[int]
) -> list[Entity]:
    """E (resizing from 20 to 44) and F (filled from 45, ``st_to`` from 57).

    A ``filled`` target is drawn as a thin outline from 57 to 69. Also used by
    ``scripts/blender_train/o13_answer_control.py`` to build wrong-answer records.
    """
    e = cell("cell_E", sym, st_from, sc_to, color, 1, 1, range(SHOW_E, FRAMES), True)
    e.track = [
        scaled_state(sym, st_from, e_half(sc_from, sc_to, f), COL_X[1], ROW_Y[1], f >= SHOW_E)
        for f in range(FRAMES)
    ]
    e.attrs["scale_from"] = sc_from
    out = [e, cell("cell_F_fill", sym, "filled", sc_to, color, 1, 2, range(SHOW_F, STYLE_F), True)]
    if st_to == "filled":
        return [
            *out,
            cell(
                "cell_F_blink", sym, BLINK, sc_to, color, 1, 2, range(STYLE_F, FINAL), True, st_to
            ),
            cell("cell_F", sym, st_to, sc_to, color, 1, 2, range(FINAL, FRAMES), True),
        ]
    return [*out, cell("cell_F", sym, st_to, sc_to, color, 1, 2, range(STYLE_F, FRAMES), True)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-14 record."""
    p = clip.parameters
    sym_top, sym = p["shape_a"], p["shape_d"]
    if not (p["shape_a"] == p["shape_b"] == p["shape_c"] and sym == p["shape_e"] == p["shape_f"]):
        raise ValueError(f"{clip.clip_id}: a row changes shape")
    sc_from, sc_to = p["scale_from"], p["scale_to"]
    st_from, st_to = p["style_from"], p["style_to"]
    color = [int(v) for v in p["color"]]
    allf = range(FRAMES)
    ents = [
        cell("cell_A", sym_top, st_from, sc_from, color, 0, 0, allf, False),
        cell("cell_B", sym_top, st_from, sc_to, color, 0, 1, allf, False),
        cell("cell_C", sym_top, st_to, sc_to, color, 0, 2, allf, False),
        cell("cell_D", sym, st_from, sc_from, color, 1, 0, allf, False),
    ]
    if WIDTH.get(st_from) == 2:
        # G1's drop and recolour controls act on the first task entity; a thin (explain-only)
        # one would make the recolour control vacuous. C is never in style_from.
        ents[0], ents[2] = ents[2], ents[0]
    ents += answer_cells(sym, st_from, st_to, sc_from, sc_to, color)
    # The resizing E of a filled crescent keeps its 2 px rim inside G1's edge band; it is
    # not drawn (it would need per-frame loops).
    ents = o13.with_rims(ents, WIDTH.get(st_from, 2), skip=("cell_E",))
    for eid, col, until in (("question_E", 1, SHOW_E), ("question_F", 2, SHOW_F)):
        qx, qy = COL_X[col] + QMARK_OFFSET[0], ROW_Y[1] + QMARK_OFFSET[1]
        ents.append(
            Entity(
                eid,
                "question_mark",
                "marker",
                Geom("text", {"text": "?", "size": 11, "anchor": "mm"}),
                QMARK,
                [state(qx, qy, visible=k < until) for k in range(FRAMES)],
                attrs={"g1_explain_only": True},
            )
        )
    for y in ROW_Y:
        for x in ARROW_X:
            ents.append(
                Entity(
                    f"arrow_{y}_{x}",
                    "analogy_arrow",
                    "static",
                    Geom("poly", {"points": ARROW_POLY}),
                    ARROW,
                    constant_track(FRAMES, x=x, y=y),
                )
            )
    templates = {
        e.id: template(e.attrs["symbol"], e.attrs["half"], e.attrs["style"])
        for e in ents
        if e.kind == "analogy_shape" and e.id != "cell_E"
    }
    e_frames = [
        template(sym, e_half(sc_from, sc_to, f), st_from) for f in range(SHOW_E, SCALE_END + 1)
    ]
    flags = []
    if any(reads_filled(t) for t in [*templates.values(), *e_frames]):
        flags.append("projected_outline_reads_filled")
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={"symbol": sym, "scale": sc_to, "style": st_to, "width": WIDTH.get(st_to)},
        background=BACKGROUND,
        scene={
            "transformation": p["transformation_type"],
            "scale_from": sc_from,
            "scale_to": sc_to,
            "style_from": st_from,
            "style_to": st_to,
            "g1_open_px": 2,
            "templates": templates,
            "e_frames": e_frames,
        },
        events=[
            {"frame": SHOW_E, "type": "show_e"},
            {"frame": SCALE_END, "type": "scale_done"},
            {"frame": SHOW_F, "type": "show_f_filled"},
            {"frame": STYLE_F, "type": "style_f"},
            {"frame": FINAL, "type": "final_hold"},
        ],
        flags=flags,
    )
