"""Prepare the user's continuous-sheet, conserved-domino and detailed-environment revision."""

from __future__ import annotations

import argparse
import copy
import json
import shutil
from pathlib import Path

import cv2

from .client import sha256, write_json
from .new_families import ACTION, DEFAULT_ROOT, OPENING, REPO

DEFAULT_REVISION = REPO / "outputs/natural-omni-new-families-v2"

SCENES = {
    "G-21": {
        "desk_screen": "a lived-in home study: oak desk, books on shelves, a task lamp, "
        "a framed photo and a leafy plant by a daylight window; "
        "one continuous charcoal linen sheet",
        "theatre_curtain": "a small theatre rehearsal room: wooden demonstration table, "
        "visible rows of upholstered seats, a side lighting stand and a music stand; "
        "one continuous burgundy blackout-fabric sheet",
        "shop_shutter": "a real stationery shop: a display table, stocked shelving, "
        "a cash register, paper bags and a storefront window; one continuous navy canvas sheet",
        "lab_scanner": "a working materials laboratory: a steel demonstration table, "
        "equipment cabinets, an oscilloscope on a side bench, cable trays and a stool; "
        "one continuous matte dark-blue polymer sheet",
        "warehouse_door": "a warehouse packing area: a packing table, distant shelving "
        "with taped cartons, a pallet jack and overhead work lights; "
        "one continuous olive fabric tarpaulin sheet",
    },
    "O-24": {
        "wood_dominoes": "matte blue painted wooden dominoes on a dining table in a lived-in "
        "house, with a chair, bookcase, plant and daylight window visible behind the row",
        "ceramic_dominoes": "blue glazed ceramic dominoes on a kitchen island, with cabinets, "
        "a kettle, utensil crock, tiled backsplash and side window behind the row",
        "patio_dominoes": "blue painted dominoes on an outdoor patio table, with terracotta "
        "plant pots, a garden chair, a brick wall and climbing greenery behind the row",
        "metal_tiles": "blue enamel metal dominoes on a workshop bench, with a pegboard of "
        "tools, a bench vise, storage drawers and a task lamp behind the row",
        "classroom_blocks": "blue wooden dominoes on a classroom table, with a chalkboard, "
        "book-filled shelves, chairs and pencil containers behind the row",
    },
    "O-45": {
        "puzzle_card": "a puzzle card on a real home study desk, surrounded outside the "
        "token row by a notebook, reading glasses, a ceramic mug and a desk lamp",
        "magnetic_board": "a magnetic puzzle board on a classroom desk, with a chalkboard, "
        "book shelves, a pencil cup, stacked exercise books and a visible chair",
        "wooden_tokens": "painted wooden puzzle disks on a family craft table, with a wicker "
        "basket, an open picture book, a fabric pencil pouch and a chair at the edges",
        "museum_exhibit": "an illuminated sequence-puzzle panel in a real science museum, "
        "with glass exhibit cases, a bench, a doorway and ceiling lights visible around it",
        "ceramic_tiles": "glazed ceramic puzzle disks on a pottery workbench, with a rolling "
        "pin, brushes in a jar, a folded apron and shelves of pottery at the margins",
    },
    "O-55": {
        "stone_sculpture": "a limestone eight-cube sculpture on a rectangular oak plinth "
        "in a furnished art gallery, with framed paintings, a leather bench, a plant and "
        "tall windows visible behind it",
        "wooden_blocks": "an eight-cube wooden sculpture on a square marked work mat in "
        "a real carpentry workshop, with a vise, a pegboard of tools, timber shelves and "
        "a stool visible behind it",
        "colorful_lego": "a colorful LEGO sculpture made of exactly eight equal cube-sized "
        "modules locked together in the abstract sculpture's precise arrangement, with "
        "visible small studs and plastic seams; use red, yellow, blue, green, orange, "
        "white, turquoise and purple modules. It sits on a square green baseplate on a "
        "wooden playroom table, with a bookcase, woven toy baskets, a child-sized chair, "
        "a patterned rug and a daylight window visibly furnishing the room",
        "metal_sculpture": "a brushed-steel eight-cube sculpture on a rectangular felt mat "
        "on a real industrial design desk, with a caliper, a desk lamp, rolled drawings, "
        "tool cabinets and a glazed workshop partition behind it",
        "concrete_maquette": "a concrete eight-cube architectural maquette on a square "
        "cutting mat in an architect's office, with rolled plans, a scale ruler, "
        "material sample shelves, an office chair and a tall window behind it",
    },
    "O-62": {
        "lab_drop_tower": "a freely moving red test sphere in a tall laboratory drop shaft; "
        "show real steel framing, a side control cabinet with small indicator lights, "
        "glass-front equipment storage, conduits and a distant furnished control room",
        "sports_facility": "a freely moving red training ball in a tall indoor sports "
        "testing bay; show a gym climbing wall, side bleachers, folded mats, a storage "
        "rack and high windows behind the clear vertical measurement lane",
        "weather_balloon": "a small round red weather-test balloon outdoors beside a "
        "calibrated mast; show a real weather station, a distant control hut, an anemometer, "
        "trees and a fence at the outer margins, with natural overcast sky behind the path",
        "construction_lift": "a freely moving round red test weight in front of a tall "
        "concrete construction shaft; show scaffolding, side window openings, conduit, "
        "a distant tool storage area and steel beams outside the object's clear path",
        "science_museum": "a red sphere in a tall science-museum gravity exhibit; show "
        "real glass side framing, nearby exhibit cabinets, a bench, an entry corridor "
        "and ceiling lighting around the unobstructed vertical test lane",
    },
}

SHEET_OPENING = (
    "The single occluder is one unbroken opaque rectangular SHEET, stretched flat: "
    "no slats, stripes with gaps, split curtains, separate panels, window, central opening "
    "or second sheet. Its opening bounds in the square image are x=0.10..0.90 and "
    "y=0.03..0.275. Three solid desk objects stay centered at (0.29,0.50), (0.50,0.50), "
    "(0.71,0.50): yellow sphere, mint-green pyramid, yellow cube; widths about0.10. "
    "Physically place the sheet BETWEEN the camera and the entire table, about30cm "
    "in front of its near edge. Show the table's real front edge at roughly y=0.72, "
    "with open air in front of it and visible side-edge clearance. The sheet's plane "
    "does not intersect the tabletop. Thin lift cables may run at the extreme side edges. "
    "The sheet hangs entirely above the objects initially. Furniture and floor are "
    "behind the moving plane; the sheet can descend in front of the table and out "
    "of the camera window without touching or entering any surface."
)

SHEET_ACTION = (
    "Hold until0.5s, then lower the ONE continuous finite opaque sheet as a single "
    "rectangle, matching Video1. Both its top and bottom edges move down together; "
    "its width and height never change. At1.4–1.7s it completely covers the three "
    "objects from the camera. Around2.1s its moving top edge reveals the same three "
    "objects. Continue downward IN FRONT OF the table's near edge: the sheet covers "
    "the tabletop/front fascia from the camera as it passes. The table never clips "
    "the sheet, and the sheet never sinks into, melts into or passes through it. "
    "No rolling up, opening sideways, retracting upward, stretching from a fixed "
    "top edge or new sheet entering. By3.4s the entire sheet is below the image. "
    "Final frame: three unchanged objects and the intact table, no sheet visible."
)

DOMINO_ACTION = (
    "This scene contains exactly EIGHT permanent physical dominoes, IDs1–8, at every "
    "instant. Track those same eight bodies through the entire shot. IDs1 and2 alone "
    "rotate and fall right from their original bases, starting around1.0s and1.4s; "
    "they settle flat by2.0s. The wide empty gap before ID3 blocks all contact. "
    "IDs3–8 stay completely upright and stationary in their original places. "
    "IMPORTANT interpretation: abstract red is a fallen-state highlight of the SAME "
    "piece, not a new object or a different material. Keep each natural domino's blue "
    "material and number constant during the fall. Do not spawn a red replacement, "
    "leave an upright copy behind, split a body, create a third fallen piece, or "
    "make any piece emerge from inside/under a fallen one. A moving domino has one "
    "continuous solid silhouette, not multiple trajectory copies. End state held "
    "from2.0s to6.6s: exactly TWO fallen blue pieces1,2 and exactly SIX standing blue "
    "pieces3–8. All eight stay visible. Nothing enters or leaves; no hand touches them. "
    "The right group and the gap never shift or fill. Omit every floating caption, "
    "arrow, distance annotation, question badge and progress highlight in Video1."
)


def prepare(root: Path, previous: Path = DEFAULT_ROOT):
    if (root / "manifest.json").exists():
        raise ValueError("Revision exists; use saved attempts rather than overwriting it")
    old = json.loads((previous / "manifest.json").read_text())
    manifest = copy.deepcopy(old)
    manifest.update(
        scope="Revision of all25 settings: continuous sheets, conserved dominoes, "
        "one colorful LEGO variant and recognizable real background details in every setting.",
        previous_run=str(previous),
        image_model="gemini-3.1-flash-image",
        reservation_ceiling_usd=125,
        run_title="Revised scenes · 25 natural settings",
        results_document="natural-omni-new-families-v2-results.md",
        review_summary="Revised references and full source-guided videos; "
        "inspect the recorded reviews.",
        steps=[
            "Review v1 errors against complete original abstract videos.",
            "Specify one continuous foreground sheet with clearance past the table; "
            "permanent domino identities; colorful LEGO; furnished backgrounds in all settings.",
            "Generate revised Google natural first frames. Sculpture edits also receive "
            "the opposite abstract view as geometry evidence, not a second output frame.",
            "Inspect object count, sheet continuity/depth, LEGO construction "
            "and visible background details.",
            "Send each reviewed natural frame plus the unchanged complete abstract video "
            "to Google Omni edit mode, with revised event and identity constraints.",
            "Decode complete outputs and inspect intermediate events and actual last frames; "
            "retain every prompt, request, failed attempt and quality finding.",
        ],
        representation_changes={
            "G-21": "Every variant uses one continuous opaque sheet, including shop and warehouse.",
            "O-24": "Natural blue body/material stays constant; abstract red is treated as "
            "a state highlight and is not rendered as another body or material replacement.",
            "O-55": "Replace ceramic setting with colorful LEGO "
            "while preserving eight-module topology.",
        },
    )
    # Do not inherit conclusions or request accounting from the prior experiment.
    for key in ["result", "results", "completion", "status"]:
        manifest.pop(key, None)
    for item in manifest["families"]:
        family = item["family"]
        folder = root / "inputs" / family
        folder.mkdir(parents=True, exist_ok=True)
        for name in ["source.mp4", "padded.mp4", "first.png", "first-padded.png"]:
            shutil.copy2(previous / "inputs" / family / name, folder / name)
        assert sha256(folder / "source.mp4") == item["source"]["sha256"]
        if family == "O-55":
            cap = cv2.VideoCapture(str(folder / "source.mp4"))
            cap.set(cv2.CAP_PROP_POS_FRAMES, item["source"]["stream"]["frames"] - 1)
            ok, frame = cap.read()
            cap.release()
            assert ok
            cv2.imwrite(str(folder / "opposite.png"), frame)
        variants = []
        for variant, scene in SCENES[family].items():
            prior_name = "ceramic_model" if variant == "colorful_lego" else variant
            selected = json.loads(
                (previous / "reference-review" / family / f"{prior_name}.json").read_text()
            )
            prior_image = previous / selected["path"]
            prior_image = prior_image.with_name("image.png")
            prior_copy = folder / f"{variant}-v1-natural.png"
            shutil.copy2(prior_image, prior_copy)
            setting = {
                "variant": variant,
                "display_name": variant.replace("_", " "),
                "scene": scene,
                "style": str(prior_copy.relative_to(root)),
                "style_sha256": sha256(prior_copy),
                "previous_variant": prior_name,
            }
            if family == "G-21":
                setting["display_name"] = {
                    "desk_screen": "Home linen sheet",
                    "theatre_curtain": "Theatre fabric sheet",
                    "shop_shutter": "Shop canvas sheet",
                    "lab_scanner": "Laboratory polymer sheet",
                    "warehouse_door": "Warehouse tarpaulin sheet",
                }[variant]
            variants.append(setting)
            prompts = root / "prompts" / family / variant
            prompts.mkdir(parents=True, exist_ok=True)
            target = root / item["image_target"]
            extra = []
            if family == "O-24":
                # Share the reviewed eight-piece geometry; edit materials/background only.
                ceramic = json.loads(
                    (previous / "reference-review/O-24/ceramic_dominoes.json").read_text()
                )
                target = folder / "eight-piece-natural.png"
                shutil.copy2((previous / ceramic["path"]).with_name("image.png"), target)
            elif family == "O-45":
                target = prior_copy
            elif family == "O-55":
                extra = [
                    {
                        "path": str((folder / "opposite.png").relative_to(root)),
                        "sha256": sha256(folder / "opposite.png"),
                        "role": "opposite view of the same rigid eight-cube geometry",
                    }
                ]
            policy = {
                "target_path": str(target.relative_to(root)),
                "target_sha256": sha256(target),
                "style": False,
                "additional_images": extra,
                "reason": "Revised scene with explicit geometry evidence; "
                "no historical style image.",
            }
            write_json(prompts / "image-attempt-01-inputs.json", policy)
            image_prompt = (
                "Use case: photorealistic-natural. Edit Image1 into a detailed photograph of "
                + scene
                + ".\n\n"
                "The task objects must stay at the same projected centers, sizes and count. "
                "Include the named real background furnishings as clearly recognizable objects "
                "with real texture, contact shadows and consistent perspective. Use moderate "
                "depth of field: the background should not become empty blur or a blank studio. "
                "Keep background props outside the task objects and their motion corridor. "
                "No people, duplicate task objects, arrows, extra labels or watermark.\n\n"
            )
            if family == "G-21":
                image_prompt += SHEET_OPENING
            elif family == "O-24":
                image_prompt += (
                    "Image1 already contains the correct eight standing pieces and gap. "
                    "Keep every numbered piece at its existing pixel position and size; "
                    "change only its surface material and the environment. Keep all eight blue. "
                    "Remove the floating arrow/caption at left. Preserve the empty gap before3 "
                    "and the row occupying the LEFT54% of the image; do not spread it across "
                    "the frame. Show only these eight dominoes, no spare pieces in the background. "
                    "Keep the black top/bottom margins unchanged."
                )
            elif family == "O-55":
                image_prompt += (
                    "Image1 controls the output viewpoint and silhouette. Image2 is the "
                    "OPPOSITE view of the SAME rigid eight-block sculpture, supplied only "
                    "to resolve its connectivity. Render ONLY Image1's opening viewpoint, "
                    "not a collage or the opposite view. Preserve all eight cube modules "
                    "and their adjacency; do not insert a loose foreground cube. "
                    "The sculpture's square-image bounding box is approximately "
                    "x=0.3325..0.75,y=0.295..0.67; keep that footprint. "
                    "Make the surrounding room visible. "
                    "No turntable or circular rotating platform. "
                    "Use a fixed rectangular mat or plinth with a clearly identifiable front edge. "
                    "For LEGO, the small studs are surface details on the eight modules, "
                    "not extra cube-sized blocks. No loose LEGO pieces around the sculpture."
                )
            else:
                image_prompt += OPENING[family]
                if family == "O-62":
                    image_prompt += (
                        " Keep the single red body unattached; no hanging wire or second "
                        "payload. Preserve the diagram's exact red center and diameter. "
                        "Add physical background detail around the clear vertical lane. "
                        "The shaft continues below the camera; no landing surface in view."
                    )
            action = (
                SHEET_ACTION
                if family == "G-21"
                else DOMINO_ACTION
                if family == "O-24"
                else ACTION[family]
            )
            item["action_constraints"] = action
            video_prompt = (
                "[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]\n"
                "Make the complete abstract Video1 into a continuous photographed video "
                "using Image1's natural opening, materials and detailed real environment: "
                + scene
                + ". Video1 controls object positions, dimensions, event times "
                "and final state. Every task object in Image1 replaces its matching source "
                "object exactly once. Keep all physical object identities stable.\n\n"
                + action
                + "\n\n"
                "Retain the recognizable furniture, equipment and background details "
                "from Image1 throughout. They are stationary scenery, not additional "
                "task objects. Preserve all black margins and complete source duration. "
                "No cuts, new objects, substitutions, narration or music. "
                + (
                    "The camera physically travels around the stationary sculpture and its "
                    "fixed support. The room and rectangular mat show the corresponding "
                    "viewpoint/parallax change. Neither sculpture nor support turns. All "
                    "LEGO module colors and studs remain attached to the same modules."
                    if family == "O-55"
                    else "Camera and background remain fixed."
                )
            )
            (prompts / "image.txt").write_text(image_prompt)
            (prompts / "video.txt").write_text(video_prompt)
        item["variants"] = variants
    write_json(root / "manifest.json", manifest)
    print("Prepared25 revised settings at", root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_REVISION)
    parser.add_argument("--previous", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    prepare(args.root, args.previous)
