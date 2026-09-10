#!/usr/bin/env python3
"""Natural stagings for VBVR families, as data for ``family_pipeline``.

Every family here is **Out-of-Domain** in VBVR-Bench, so it can move the programme's headline
endpoint, and every one is a different *kind* of task from the three already built
(colour merge, rebound, path trail):

* **O-46 shape sorter** — matching and insertion, three movers in sequence.
  Staged as a wooden puzzle tray: the pieces are the cards, the recesses are the outlines.
* **O-62 gravity** — vertical free fall with an object leaving the frame, portrait, and a
  height scale that must stay readable.  Staged as a sports-hall wall with painted height
  markings and a thrown ball.
* **O-27 two targets** — two movers at once, each to its own marked place.  Staged as a warehouse
  floor with two painted bays and two parcels.

Staging rules carried over from the built families: every appearing thing needs a physical
cause; annotations that are not part of the task are deleted; nothing may be added that the
mover could collide with; and the mixed/derived state must follow the staging's own physics.
"""

from __future__ import annotations

from family_pipeline import Element, FamilySpec

SPECS: dict[str, FamilySpec] = {
    # ---------------------------------------------------------------- O-46 shape sorter
    "O-46": FamilySpec(
        family="O-46",
        scene=(
            "a child's flat wooden shape-puzzle tray lying on a table, with three loose wooden "
            "pieces on its left half and three matching cut-out recesses in its right half"
        ),
        ground=(
            "the pale birch plywood of the tray, filling the whole frame, with a visible wood "
            "grain and a shallow raised rim"
        ),
        structure=(
            "Keep the two thin vertical divider lines as shallow grooves routed into the wood, in "
            "exactly the same places. Replace each thin outlined shape on the right with a "
            "recess of that exact shape cut into the wood, in exactly the same place and size, "
            "showing a darker felt-lined bottom."
        ),
        elements=[
            Element(
                key="triangle",
                hue=(18, 32),
                min_area=900,
                abstract="the solid yellow triangle",
                real=(
                    "a flat yellow-painted wooden triangular puzzle piece with a smooth "
                    "bevelled edge"
                ),
            ),
            Element(
                key="star",
                hue=(95, 120),
                min_area=700,
                abstract="the solid blue star",
                real="a flat blue-painted wooden star puzzle piece with a smooth bevelled edge",
            ),
            Element(
                key="diamond",
                hue=(0, 10),
                min_area=900,
                abstract="the solid red diamond",
                real="a flat red-painted wooden diamond puzzle piece with a smooth bevelled edge",
            ),
        ],
        motion=(
            "three flat wooden puzzle pieces slide one after another across the tray and drop "
            "into their matching recesses."
        ),
        bans="people, hands, other puzzle pieces, toys, text or watermarks",
        ground_instruction=(
            "Using the provided image, remove only the three loose coloured wooden puzzle pieces "
            "from the left half, leaving the bare plywood there. Keep the empty recesses on the "
            "right, the divider grooves, the rim, the camera, framing and lighting exactly the "
            "same. Do not add anything."
        ),
    ),
    # ---------------------------------------------------------------- O-62 gravity
    "O-62": FamilySpec(
        family="O-62",
        scene=(
            "the wall of an indoor sports hall photographed square-on, with painted height "
            "markings running up it and a red ball in the air in front of it"
        ),
        ground=(
            "a pale painted breeze-block sports-hall wall, filling the whole frame, with a "
            "wooden floor strip at the very bottom"
        ),
        structure=(
            "Replace the small tick marks and their labels on the left and right with painted "
            "black height markings stencilled on the wall at exactly the same heights, each with "
            "its metre number, as a real height scale."
        ),
        elements=[
            Element(
                key="ball",
                hue=(0, 10),
                min_area=900,
                abstract="the red ellipse",
                real="a red rubber gym ball in mid-air, slightly motion-blurred",
            )
        ],
        motion=(
            "a red gym ball thrown upwards rises, slows, falls back past the height markings and "
            "leaves the bottom of the frame."
        ),
        bans="people, hands, nets, hoops, other balls, text or watermarks",
        view="square-on from the side",
        ground_instruction=(
            "Using the provided image, remove only the red ball, leaving the wall and its painted "
            "height markings exactly as they are. Keep the camera, framing and lighting exactly "
            "the same. Do not add anything."
        ),
    ),
    # ---------------------------------------------------------------- O-27 two targets
    "O-27": FamilySpec(
        family="O-27",
        scene=(
            "a warehouse floor seen from directly above, with two round parcels and two painted "
            "circular drop bays marked on the concrete"
        ),
        ground="a smooth grey polished-concrete warehouse floor filling the whole frame",
        structure=(
            "Replace each dashed circle with a circular drop bay painted on the concrete in the "
            "same colour, in exactly the same place and size, as a dashed painted outline with "
            "worn edges."
        ),
        elements=[
            Element(
                key="pink",
                hue=(160, 179),
                min_area=1500,
                abstract="the solid pink circle",
                real="a round pink shrink-wrapped parcel standing on the floor",
            ),
            Element(
                key="blue",
                hue=(95, 125),
                min_area=1500,
                abstract="the solid blue circle",
                real="a round blue shrink-wrapped parcel standing on the floor",
            ),
        ],
        motion=(
            "two round parcels slide across the floor at the same time, each coming to rest "
            "inside the painted bay of its own colour."
        ),
        bans="people, hands, forklifts, pallets, other parcels, text or watermarks",
        ground_instruction=(
            "Using the provided image, remove only the two round parcels, leaving the two painted "
            "circular bays and the bare concrete exactly as they are. Keep the camera, framing "
            "and lighting exactly the same. Do not add anything."
        ),
    ),
}
