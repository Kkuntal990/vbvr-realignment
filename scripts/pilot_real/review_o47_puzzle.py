"""O-47 sliding puzzle: numbered pallets sliding between taped floor bays (owner review 2026-09-24).

Review flags on every published clip: no numbers on any pallet, all nine bays filled (no
empty bay), first and last frames identical (no slide visible). Cause: the generic binding
built one object per recorded ``objects`` entry, and for O-47 those are per-CELL colour
blobs, not tiles (every tile is the same blue, and the abstract clip moves a tile by
cross-fading it between two cells, so the fading halves were tracked as cells that are
born and die).

The staging is replayed from the numbered ``tiles`` record instead, whose per-frame paths
``recover_o47_slides.py`` rebuilt from the abstract clip (same tiles, order, start/end
frames and pace as the cross-fades; final layout 1-8 with the bottom-right bay empty):

* ``prepare`` swaps ``objects`` for the eight tiles, so the card's kit builds exactly eight
  pallets and ``render_any.bind_objects`` keyframes their recovered tracks;
* ``bind`` paints each tile's number on its pallet lid and tapes out the nine floor bays,
  so the empty bay is visible as an empty taped square from the first frame.

Nothing here decides where a pallet is or when it moves; both come from ``input.json``.
"""

from __future__ import annotations

import bpy
import kits as K
import render_designs as b

BAY_TAPE = (226, 182, 38)  # floor-marking yellow, as the warehouse's own lane line
NUMERAL = (244, 244, 238)  # white stencil paint


def prepare(P: dict) -> dict:
    """Replace the per-cell blobs with the eight numbered tiles (recovered tracks)."""
    if not P.get("o47_moves"):
        raise ValueError("O-47 input lacks o47_moves: run recover_o47_slides.py first")
    tiles = sorted(P["tiles"], key=lambda t: t["number"])
    objs = []
    for t in tiles:
        w, h = t["size"]
        cx, cy = t["path"][0]
        objs.append(
            dict(
                id=f"tile{t['number']}",
                number=t["number"],
                rgb=t["rgb"],
                shape="square",
                size=[w, h],
                center=[cx, cy],
                polygon=[
                    [cx - w / 2, cy - h / 2],
                    [cx + w / 2, cy - h / 2],
                    [cx + w / 2, cy + h / 2],
                    [cx - w / 2, cy + h / 2],
                ],
                path=t["path"],
            )
        )
    P = dict(P)
    P["objects_cells_v1"] = P.get("objects")
    P["objects"] = objs
    return P


def bind(P: dict, card: dict, m: dict, RA) -> list:
    """Numbers on the pallet lids and the nine taped bays. Returns the objects made."""
    made = []
    board = P["o47_board"]
    xs, ys = board["cell_centres_x"], board["cell_centres_y"]
    pitch = ((xs[2] - xs[0]) / 2 + (ys[2] - ys[0]) / 2) / 2 * RA.S
    for cy in ys:
        for cx in xs:
            x, y = RA.px([cx, cy])
            made += K.tape_square(x, y, pitch * 0.95, pitch * 0.045, BAY_TAPE, name="Bay tape")
    paint = b.mat("Pallet number paint", NUMERAL, 0.42)
    for i, o in enumerate(P["objects"]):
        root = bpy.data.objects.get(f"Element {i}")
        if root is None:
            raise RuntimeError(f"O-47: pallet root Element {i} was not built")
        w, h = RA.footprint(o, 0)
        d = max(w, h)
        # The robot-kit pallet's lid is its shell top at 0.47 d; the knob handle stands
        # behind the lid centre (+y), so the number sits on the camera-side half.
        num = b.text(
            f"Pallet number {o['number']}",
            str(o["number"]),
            (0.0, -h * 0.15, d * 0.47 + 0.004),
            d * 0.44,
            paint,
            parent=root,
        )
        num.data.offset = d * 0.012  # thicker stroke, as stencilled paint
        made.append(num)
    return made
