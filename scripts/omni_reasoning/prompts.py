"""Frame-reviewed domain adaptations of the Blender reasoning prompts.

Only task input facts may be added. Never read a production solution, beat list,
end-state description, or reviewer correction into an evaluation prompt.
These decisions were checked against decoded frames of the selected videos.
"""

from __future__ import annotations

import re

REVISION = "omni-reasoning-r1"


def revise(row: dict, blender: dict) -> tuple[str, list[dict], list[dict]]:
    """Return the prompt, domain edit explanations, and evaluation caveats."""
    family, sample = row["family"], int(row["sample_id"])
    prompt = blender["prompt"]
    edits: list[dict] = []
    flags: list[dict] = []

    def replace(old: str, new: str, why: str = "Match the selected Omni video's objects."):
        nonlocal prompt
        if old != new and old in prompt:
            prompt = prompt.replace(old, new)
            edits.append({"before": old, "after": new, "reason": why})

    def rewrite(new: str, why: str):
        nonlocal prompt
        edits.append({"before": prompt, "after": new, "reason": why})
        prompt = new

    def flag(kind: str, detail: str):
        flags.append({"type": kind, "detail": detail})

    def physical(detail: str):
        flag("domain_process_adaptation", detail)

    # Sorting and correspondence. No sorted identities or destination coordinates.
    if family == "G-3":
        replace(
            "using the overhead gantry gripper",
            "using handheld tongs",
            "The selected clips use tongs; the visible gantry remains parked.",
        )
    elif family == "G-5":
        replace("star decals", "colored destination markers")
        replace("star decal", "destination marker")
    elif family == "G-8":
        replace(
            "red star",
            "star",
            "The star is red in some clips and yellow in others; its role is unchanged.",
        )
    elif family == "G-9":
        if sample == 3:
            replace("round soap bars", "round bath bombs")
            replace("Only outline soap bars", "Only outline bath bombs")
    elif family == "G-13":
        replace("orange robot", "orange toy vehicle")
        replace("The robot", "The toy vehicle")
        replace("the robot", "the toy vehicle")
        replace("yellow tiles", "yellow markers")
        replace("numbered tiles", "numbered markers")
        replace("start pad", "start marker")
        replace("end pad", "end marker")
    elif family == "G-15":
        noun = {0: "toy car", 1: "toy robot", 2: "toy bulldozer"}[sample]
        replace("yellow robot", "yellow " + noun)
        replace("the robot", "the " + noun)
        replace("grey blocks", "blocks")
        replace("grey block obstacles", "block obstacles")
    elif family == "G-16":
        noun = {1: "toy truck", 2: "toy truck", 3: "toy truck", 4: "toy robot"}[sample]
        replace("orange robot", "orange " + noun)
        replace("the robot", "the " + noun)
        replace("green start square", "green start marker")
        replace("red end square", "red end marker")
        replace("blue squares", "blue markers")
        replace("blue square", "blue marker")
    elif family == "G-18":
        start, goal, vehicle = {
            0: ("green", "pink", "toy car"),
            1: ("purple", "red", "toy wagon"),
            2: ("purple", "blue", "toy wagon"),
            3: ("red", "blue", "toy wagon"),
            4: ("yellow", "blue", "toy wagon"),
        }[sample]
        rewrite(
            f"The scene shows a 10x10 grid with a {start} start marker containing a "
            f"{vehicle} and a {goal} destination marker. Starting from the start marker, "
            f"the {vehicle} can move to adjacent cells (up, down, left, right) each step. "
            f"Move the {vehicle} to the destination marker along the shortest path, "
            "moving horizontally first and then vertically.",
            "Use the actual marker colors because START/DESTINATION labels are absent "
            "in four Omni clips; preserve the reviewed horizontal-first tie-break.",
        )
    elif family == "G-21":
        if sample == 1:
            replace("curtain", "towel")
        elif sample == 4:
            replace("curtain", "board")
    elif family in {"G-24", "G-25"}:
        replace("dashed target outlines", "target silhouettes")
        replace("dashed target outline", "target silhouette")
        if family == "G-25" and sample == 3:
            replace("tools", "toys")
            replace("tool", "toy")
    elif family == "G-29":
        if sample == 2:
            rewrite(
                "Find the item with the lowest sales value on its label and highlight "
                "it with a red rectangular border.",
                "The Omni representation has labeled items rather than month-labeled bars.",
            )
            flag(
                "representation_difference",
                "Month labels and bar-chart encoding are absent; "
                "the original minimum-sales comparison is retained using numeric labels.",
            )
        else:
            replace("brick column", "bar")
            replace("cake slice", "pie slice")
            replace("corresponding pin", "corresponding point")
    elif family == "G-31":
        replace("discs", "nodes")
        replace("disc", "node")
        replace("rods", "links")
        noun = "toy cart" if sample == 3 else "marker" if sample == 4 else "toy car"
        replace("toy cart", noun)
        replace("The cart", "The " + noun)
    elif family == "G-39":
        replace("green attention box", "green frame")
        if sample == 2:
            flag(
                "gt_process_conflict",
                "The green backing is transferred by lifting the soaps; "
                "the retained task instruction requires stationary soaps.",
            )
    elif family == "G-41":
        noun = {0: "thimble", 1: "toy duck", 2: "toy lion", 3: "toy duck", 4: "toy top"}[sample]
        replace("pawn", noun)
        if sample in {1, 2, 3, 4}:
            replace("tile", "cell")
        # Cost objective and prohibition on revisiting cells are essential task rules.
    elif family == "G-43":
        replace(
            "draw a green rectangular box",
            "place a green rectangular frame",
            "Highlighting is performed by a carried physical frame.",
        )
        physical(
            "A physical green frame replaces the drawn rectangle; the room-selection task stays."
        )
    elif family == "G-45":
        replace("green round robot", "green toy car")
        replace("colored diamond-shaped key tags", "colored keys")
        replace("colored hollow square door frames", "colored destination markers")
        replace("key tag", "key")
        replace("door frame", "destination marker")
    elif family == "G-47":
        noun = {0: "crates", 2: "LEGO bricks", 3: "crates", 4: "baskets"}[sample]
        replace("crates", noun)
        replace("red gate", "red destination marker")
    elif family == "G-51":
        pass
    elif family == "G-54":
        if sample == 4:
            replace("buttons", "items")
            replace("thread", "yarn")

    # Selection marks. A ring's color/form may change; its selected identity must not
    # enter the prompt. Broad task nouns avoid narrating the instance inventory.
    elif family in {"G-131", "G-134"}:
        replace("baking tins", "items")
        replace("baking dishes", "items")
        replace("next tin", "next item")
        replace("next dish", "next item")
        color = (
            "pink"
            if (family == "G-131" and sample in {0, 3})
            or (family == "G-134" and sample in {2, 3, 4})
            else "red"
        )
        replace("using a red circle", f"using a {color} ring")
    elif family == "G-135":
        replace("taped boxes", "items")
        replace("plastic crates", "items")
    elif family == "G-136":
        noun = "hoops" if sample == 2 else "frames"
        replace("taped loops", noun)
    elif family == "G-138":
        noun = {0: "balls", 1: "balls", 2: "beanbags", 3: "balls", 4: "pebbles"}[sample]
        replace("climbing holds", noun)
        replace("hold", {"balls": "ball", "beanbags": "beanbag", "pebbles": "pebble"}[noun])
    elif family == "G-140":
        replace("painted shape", "shape")
        replace("painted triangle", "triangular shape")
    elif family == "G-147":
        # The selection is shape-based, not necessarily a container's function.
        replace("blue kitchen containers", "blue kitchen items")
    elif family == "G-158":
        pass
    elif family == "G-160":
        if sample == 3:
            replace("on the scale displays", "on the displayed items")
        if sample in {1, 3}:
            replace("using a red circle", "using a pink ring")
    elif family == "G-161":
        replace("cake tins", "baking dishes")
        replace("cake tin", "baking dish")
    elif family == "G-167":
        if sample != 3:
            replace("red ring", "pink ring")
    elif family == "G-168":
        if sample == 0:
            replace("frame", "rectangular item")
    elif family == "G-169":
        replace("ropes", "poles")
        # The poles already cross; retain the request to show and mark the intersection.
    elif family == "G-174":
        replace("marked horizontal row", "horizontal row")
        replace("marked row", "horizontal row")
    elif family == "G-189":
        # Preserve perpendicularity and center-out construction instead of prescribing
        # the observed drawn ray's coordinates or reversing the expected process.
        pass
    elif family == "G-193":
        replace("ramekins", "bowls")
        replace("ramekin", "bowl")
        replace(
            "A group of bowls are arranged in a pattern, place",
            "Bowls are arranged in a pattern. Place",
            "Repair inherited sentence agreement and punctuation.",
        )
    elif family == "G-194":
        pass
    elif family == "G-202":
        flag(
            "gt_process_conflict",
            "The rope remains static while peak markers are placed; "
            "the prompt retains the source request for wave motion.",
        )
    elif family == "G-206":
        # Do not silently drop the source's inside-out marker growth requirement.
        flag(
            "gt_process_conflict",
            "The selected Omni clip places a fixed-size hoop; "
            "the source prompt requires an expanding circular mark.",
        )
    elif family == "G-212":
        if sample == 0:
            replace("arrow signs", "toy cars")
            replace("arrow sign", "toy car")
            replace("points", "faces")
    elif family == "G-217":
        noun = "coasters" if sample in {1, 2} else "buttons"
        replace("Discs", noun.capitalize())
        replace("discs", noun)
        replace("disc", noun[:-1])
        flag(
            "gt_process_conflict",
            "A carried or dropped physical ring replaces the source's fade-in; "
            "the fade instruction is retained for an explicit evaluator decision.",
        )
    elif family == "G-218":
        pass
    elif family == "G-219":
        if sample in {0, 1}:
            replace("mugs", "coasters")
    elif family == "G-221":
        flag(
            "gt_process_conflict",
            "The blue frame is physically placed; "
            "the source prompt requests a smooth fade or transition from no marker.",
        )
    elif family == "G-222":
        replace("red circle", "pink ring")
    elif family == "G-223":
        noun = {
            0: "books",
            1: "dominoes",
            2: "rectangular items",
            3: "rectangular items",
            4: "books",
        }[sample]
        replace("boards", noun)
        if sample in {1, 2}:
            replace("red circles", "pink rings")
    elif family == "G-240":
        replace("leather pieces", "pieces")
        if sample == 3:
            flag(
                "no_visible_answer_change",
                "All pieces already have black edges; "
                "a correct video makes no visible task change.",
            )
    elif family == "G-247":
        pass
    elif family == "G-248":
        if sample in {1, 2, 3}:
            replace("biscuits", "toys")
            replace("biscuit", "toy")
    elif family == "G-250":
        pass
    elif family == "G-273":
        noun = {
            0: "gift boxes",
            1: "LEGO bricks",
            2: "gift boxes",
            3: "rubber ducks",
            4: "plastic boxes",
        }[sample]
        replace("square blocks", noun)
        replace(
            "the block",
            "the "
            + {0: "gift box", 1: "LEGO brick", 2: "gift box", 3: "rubber duck", 4: "plastic box"}[
                sample
            ],
        )
        replace(
            "other block",
            "other "
            + {0: "gift box", 1: "LEGO brick", 2: "gift box", 3: "rubber duck", 4: "plastic box"}[
                sample
            ],
        )

    # Operators, analogies, and state simulation. Named inputs are instructions;
    # inferred colors, counts, routes, and transformed option identities are not.
    elif family == "O-5":
        replace("shape-sorter pieces", "toys")
        replace("piece", "toy")
        if sample == 3:
            replace("red rectangular frame drawn around it", "red coaster underneath it")
            replace("enclosed by the red frame", "on the red coaster")
            replace("red frame", "red coaster")
        flag(
            "gt_process_conflict",
            "The remaining toys close the deletion gap in the Omni video; "
            "the inherited instruction preserves original spacing and sequential positions.",
        )
    elif family == "O-6":
        noun = {0: "book", 1: "metal bracket", 2: "parcel", 3: "cork piece", 4: "set square"}[
            sample
        ]
        replace("plate", noun)
        replace("red-capped pivot pin", "pivot marker")
        if sample in {0, 2}:
            replace(
                "clockwise",
                "counterclockwise",
                "The original clockwise wording contradicts the visible rotation.",
            )
    elif family == "O-9":
        if sample == 1:
            replace("cookie", "dish")
        elif sample == 3:
            replace("cookie", "dish")
    elif family == "O-10":
        pass
    elif family == "O-11":
        replace("painted shape", "shape")
    elif family == "O-12":
        replace("tile", "item")
    elif family == "O-13":
        replace("cutting die", "cutter")
    elif family == "O-14":
        if sample == 4:
            replace("template", "item")
    elif family == "O-16":
        if sample == 3:
            replace(
                "Two spotlights cast colored round pools of light at different positions.",
                "Two translucent colored coasters are at different positions.",
            )
            replace("pools", "coasters")
            replace("pool", "coaster")
            flag(
                "representation_difference",
                "The Omni clip uses overlapping translucent coasters "
                "rather than emitted light; the additive-mixture instruction is retained.",
            )
    elif family in {"O-18", "O-19"}:
        # Numeric refractive indices and reflectivities are needed facts, not solutions.
        pass
    elif family == "O-21":
        pass
    elif family == "O-22":
        replace("Using the gantry crane, rearrange", "Rearrange")
        replace("Using the gantry crane, move", "Move")
        replace("containers", "blocks")
        replace("container", "block")
        if sample == 0:
            rewrite(
                "Rearrange the blocks to form a single stack with green at the bottom, "
                "yellow in the middle, and red at the top. Only the topmost block can be "
                "moved at any time. Use the available stack positions to minimize moves. "
                "Plan your moves carefully before starting.",
                "Restore the prescribed target from the original abstract FIRST frame; "
                "the Omni first frame omits the target diagram. No move sequence is supplied.",
            )
            flag(
                "restored_input_fact",
                "Target stack transcribed from the original first frame's "
                "TARGET panel, not from the ground-truth ending.",
            )
    elif family == "O-23":
        if sample == 3:
            replace("Cellphones", "Books")
            replace("phones", "books")
            replace("phone", "book")
        if sample in {0, 1, 2}:
            replace("the phone at START", "the first phone")
            replace("from START", "by pushing the first phone")
        else:
            replace("from START", "by pushing the first book")
    elif family == "O-24":
        pass
    elif family == "O-25":
        # Keep the given brick color and attachment goal. These are commands.
        replace(
            "Follow the arrow to see where it connects to the existing structure.",
            "Place it in the indicated target outline on the existing structure.",
            "The photographed input indicates the attachment by an outline, not an arrow.",
        )
        replace(
            "Follow the arrow to see where it connects - this could be part of "
            "the body, wheels, or cabin.",
            "Place it in the indicated target outline on the existing structure.",
            "The photographed input indicates the attachment by an outline, not an arrow.",
        )
        replace("to the vehicle", "to the structure")
        replace("building the car", "building the structure")
        replace("on the chassis or body", "on the structure")
    elif family == "O-27":
        replace("pucks", "toy cars" if sample == 3 else "pucks" if sample == 1 else "coasters")
        replace("puck", "toy car" if sample == 3 else "puck" if sample == 1 else "coaster")
        replace("dashed circle", "matching destination marker")
        replace("target rings", "destination markers")
        replace("target ring", "destination marker")
        replace(
            "corresponding matching", "corresponding", "Remove a duplicated reference modifier."
        )
    elif family == "O-29":
        pass
    elif family == "O-30":
        replace(
            "A shelf contains navy-blue archive boxes arranged left to right.",
            "Navy-blue books are arranged left to right.",
        )
        replace("Yellow-green boxes", "Yellow-green books")
        replace("yellow-green box", "yellow-green book")
        flag(
            "gt_output_conflict",
            "The Omni video inserts books but does not output the requested "
            "0-based insertion positions; the output instruction is retained.",
        )
    elif family == "O-31":
        if sample in {2, 4}:
            replace("putty ball", "ball")
    elif family == "O-32":
        replace("boards", "sections of the track")
        replace("board", "section of the track")
        replace(
            "from section of the track to section of the track",
            "between successive track sections",
            "Keep the path instruction grammatical after substituting the track noun.",
        )
    elif family == "O-33":
        pass
    elif family == "O-34":
        replace("sprinklers", "numbered markers")
        replace("sprinkler", "numbered marker")
        replace(
            "numbered numbered markers",
            "numbered markers",
            "Avoid a duplicated modifier after noun substitution.",
        )
    elif family == "O-36":
        replace("crates", "boxes")
        replace("crate", "box")
        if sample in {0, 3}:
            flag(
                "gt_process_conflict",
                "Boxes are transferred in separate hand moves; "
                "the prompt retains the required simultaneous uniform translation.",
            )
    elif family == "O-37":
        replace("footlights", "lamps")
    elif family == "O-38":
        replace("sweets", "candies")
        flag(
            "gt_process_conflict",
            "Minority-color candies are physically removed, "
            "rather than fading as requested by the inherited process instruction.",
        )
    elif family == "O-43":
        replace("gift boxes, balls and pencil pouches", "displayed items")
        if sample == 2:
            replace("red pencil pouch", "red toy sailboat")
            replace(
                "red toy sailboat, the red ball, and the red ball",
                "the red toy sailboat and both red balls",
                "Two listed red-ball references designate both balls; "
                "repair the duplicate list wording.",
            )
        elif sample == 3:
            replace("orange pencil pouch", "orange folded napkin")
    elif family == "O-44":
        replace(
            "Each tile can be rotated 90 degrees clockwise or counterclockwise.",
            "Each pipe-bearing piece can be rotated clockwise or counterclockwise.",
            "Several start angles require non-quarter-turn rotations; retain the closed-loop goal.",
        )
        replace("tiles", "pipe-bearing pieces")
        replace("tile positions", "piece positions")
    elif family == "O-45":
        if sample == 2:
            replace("watercolor cakes", "items")
            replace("watercolor cake", "item")
    elif family == "O-46":
        groups = {
            0: "the yellow triangular biscuit, blue star biscuit, "
            "and finally the red diamond biscuit",
            1: "the purple hippo, red fire engine, blue whale, yellow school bus, "
            "and finally the orange cat",
            2: "the purple plum biscuit, orange pumpkin biscuit, red strawberry biscuit, "
            "green leaf biscuit, and finally the blue fish biscuit",
            3: "the purple book, orange duck, green car, and finally the blue ball",
            4: "the yellow star biscuit, orange square biscuit, "
            "and finally the blue hexagonal biscuit",
        }
        noun = "toys" if sample in {1, 3} else "biscuits"
        rewrite(
            f"Move each of the {noun} into its matching outline, one item at a time. "
            f"Match {groups[sample]}, in that order. Keep the tabletop orientation and "
            "camera view fixed. Move the items smoothly without teleportation and stop "
            "when every outline is filled exactly.",
            "Translate the explicitly GIVEN source placement order into the photographed "
            "object identities; hand-carried motion replaces flat dragging.",
        )
        physical(
            "Items are lifted and carried into matching outlines; the prescribed order is retained."
        )
    elif family == "O-47":
        replace("pallets", "boxes")
        replace("pallet", "box")
        replace("empty bay", "empty cell")
    elif family == "O-49":
        replace("black discs", "black coasters")
        replace("existing discs", "existing coasters")
    elif family == "O-52":
        flag(
            "timing_difference",
            "The video compresses the countdown into its generation duration; "
            "retain each countdown value and state rule rather than "
            "substituting the clip duration.",
        )
    elif family == "O-53":
        pass
    elif family == "O-54":
        replace("water level", "liquid level")
        replace("ACTIVATE button", "indicator button")
        if sample == 4:
            flag(
                "gt_output_conflict",
                "The indicator appears pale/white at the end; "
                "the retained instruction calls for green at the threshold.",
            )
    elif family == "O-55":
        pass
    elif family == "O-56":
        pass
    elif family == "O-58":
        target = {
            0: "heart-shaped biscuit",
            1: "square biscuit",
            2: "pink rubber duck",
            3: "pink doughnut",
            4: "orange toy block",
        }[sample]
        position = {0: 4, 1: 6, 2: 2, 3: 6, 4: 5}[sample]
        rewrite(
            f"Delete the {target} at position {position} from the sequence. "
            f"First, take the item at position {position} and all items to its right out "
            f"of view. Remove the item at position {position}. Finally, return all items "
            f"originally to its right and smoothly shift them left to close the gap. "
            "Keep their original order and leave the items to the left unchanged.",
            "Translate fades into physical removal and return while preserving the clear-suffix "
            "stage, index, deletion, survivor order, and gap closure.",
        )
        physical(
            "Physical take-away/return replaces opacity animation; "
            "logical intermediate stages stay."
        )
        if sample in {2, 3, 4}:
            flag(
                "gt_process_conflict",
                "The selected video deletes the target and shifts the suffix "
                "without first clearing and returning the entire suffix; "
                "that stage remains required.",
            )
    elif family == "O-59":
        target = {
            0: "ring-shaped biscuit",
            1: "ring-shaped biscuit",
            2: "red toy boat",
            3: "solid round biscuit",
            4: "left-pointing triangular biscuit",
        }[sample]
        position = {0: 4, 1: 6, 2: 2, 3: 6, 4: 5}[sample]
        rewrite(
            f"Insert a {target} at position {position} in the sequence. Bring the new "
            "item into view above the target position and lower it into place. Shift "
            "the subsequent items right to make room, preserving their original order.",
            "A carried item replaces materialization; preserve given identity, index, "
            "descending insertion, and the required suffix shift.",
        )
        physical("A physically carried insertion replaces a fade-in.")
    elif family == "O-60":
        old, new, position = {
            0: ("heart-shaped biscuit", "downward-pointing triangular biscuit", 4),
            1: ("star-shaped biscuit", "ring-shaped biscuit", 4),
            2: ("pink teacup", "green mug", 2),
            3: ("pink tree-shaped biscuit", "hollow square biscuit", 5),
            4: ("upward-pointing triangular biscuit", "star-shaped biscuit", 5),
        }[sample]
        if sample == 3:
            rewrite(
                f"Replace the {old} at position {position} with a {new}. "
                "Take the original item out of view, then bring the replacement into "
                "view and place it at the same location. Keep the other items unchanged.",
                "Physical removal and insertion replace cross-fading; keep identity and index.",
            )
        else:
            rewrite(
                f"Replace the {old} at position {position} with a {new}. "
                f"First, take the item at position {position} and all items to its right "
                f"out of view. Replace the item at position {position}. Finally, return "
                "the replacement and all original items to its right to their positions. "
                "Leave the items to the left unchanged.",
                "Physical removal/return replace fades, without deleting "
                "the source's clear-suffix stage.",
            )
            if sample in {1, 2, 4}:
                flag(
                    "gt_process_conflict",
                    "Only the target is physically exchanged; "
                    "the required temporary suffix removal/return is absent from this video.",
                )
        physical(
            "Physical exchange replaces opacity animation; index and replacement identity stay."
        )
    elif family == "O-61":
        if sample == 1:
            replace("climbing holds", "items")
            replace("diamond holds", "red toy cars")
        else:
            replace("climbing holds", "items")
            replace("right-pointing triangle holds", "purple toy ducks")
    elif family == "O-62":
        pass
    elif family == "O-64":
        pass
    elif family == "O-65":
        if sample == 4:
            replace("in the row of outlines at the bottom", "in a row at the bottom")
    elif family == "O-75":
        pass
    elif family == "O-85":
        rewrite(
            "Rotate the plates clockwise by 171 degrees around their respective "
            "centroids at a uniform speed.",
            "Restore direction and angle from the original abstract FIRST frame's "
            "'Clockwise Rotation 171°' label; the Omni first frame omits these given instructions.",
        )
        flag(
            "restored_input_fact",
            "Clockwise and 171 degrees were printed on the original input diagram.",
        )
        flag(
            "gt_process_conflict",
            "The plates are turned sequentially by a hand; "
            "their motion does not maintain a common uniform angular speed.",
        )
    else:
        raise ValueError(f"No reviewed domain policy for {family}")

    # Dataset ambiguity is inherited; Blender-specific render defects are not.
    for inherited in blender.get("flags", []):
        if inherited["type"] == "ambiguous_unfixed":
            flag("source_task_ambiguity", inherited["detail"].split("In the natural")[0].strip())
    prompt = re.sub(r"[ \t]+", " ", prompt).strip()
    return prompt, edits, flags
