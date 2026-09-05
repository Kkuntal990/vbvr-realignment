"""Two references, one abstract motion source, with explicit event/end-state prompts."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from PIL import Image

from .client import generate, image_request, sha256, video_request, write_json
from .smoke import pad_image, probe

FAMILIES = ["G-12", "O-15", "O-17", "O-18", "O-39"]
ARMS = ["abstract_reference", "natural_reference"]

SCENES = {
    "G-12": "a straight-down photograph of a solar-farm maintenance courtyard with an exact "
    "10-by-10 grid of flat traversable square paving tiles, one compact yellow maintenance "
    "robot, a green start tile, a red docking tile, and three small diamond-shaped parts "
    "colored orange, purple and coral-red. Subtle outdoor materials and contact shadows "
    "make the entire scene coherent; the courtyard fills the square image",
    "O-15": "a fixed straight-down photograph of a square pocketless billiards practice "
    "table, green wool felt, four straight wooden cushion rails, and exactly one small "
    "solid green billiard ball. The source square boundary is the inner cushion edge. "
    "The small initial orange direction arrow is a removable training overlay",
    "O-17": "a fixed straight-down view of two circular pools of colored stage light "
    "on a matte charcoal theatrical stage floor, created by off-camera programmable "
    "projection equipment. Fine floor texture remains visible through the light; "
    "circular edges are clearly defined with a very narrow optical penumbra. "
    "The stage fills the square image; there are no visible lamps or performers",
    "O-18": "a locked straight-on macro photograph of a laboratory optical demonstration: "
    "air in the upper half and a clear optical-glass block occupying the lower half, "
    "with a flat horizontal air-to-glass boundary at the exact image midpoint. "
    "A thin laser path is visible against a neutral dark laboratory background. "
    "This is a side view of glass, not a perspective view of an aquarium",
    "O-39": "a fixed vertical aerial photograph of the exact source maze made of dense "
    "corn walls and bare dirt corridors. Black source wall cells become corn; white "
    "source corridor cells become dirt. One tiny quad bike begins at the green start "
    "marker. A red flag marks the goal. The maze fills the square image edge to edge",
}

INITIAL = {
    "G-12": "The grid has ten equal rows and ten equal columns, filling the full square. "
    "Normalized centers (x,y): robot (0.05,0.15), orange part (0.15,0.25), purple part "
    "(0.15,0.85), coral-red part (0.65,0.95), red docking tile (0.35,0.45). "
    "The robot occupies less than half a tile. Every tile is traversable; grout lines "
    "are flat boundaries. The green tile under the robot is an empty painted tile, "
    "not a second robot. All three parts are present in this initial frame.",
    "O-15": "In the conceptual 1024-by-1024 square, cushion boundaries lie at x=60, "
    "x=964, y=60, y=964. Ball center is (111.109,322.125), radius 30 pixels: normalized "
    "center (0.1085,0.3146), radius 0.0293. Preserve that location and size precisely. "
    "The orange direction overlay points nearly upward and slightly left, parallel "
    "to the source arrow. The playable surface contains exactly one ball; all four "
    "rails are uninterrupted and pocketless. The scene has no cue stick.",
    "O-17": "There are exactly two separate circular light footprints with radius "
    "0.1171875 of image width. Upper pool center is (0.36914,0.28516), lower pool "
    "center is (0.24805,0.82227). Retain the two original source colors, upper "
    "burnt red RGB(213,78,56), lower coral-pink RGB(239,120,112). They do not touch. "
    "This frame shows only the initial separated pools, with no third pool or future result.",
    "O-18": "Use normalized image coordinates. The sole incident beam runs from "
    "(0.44560,0.04883) to (0.50000,0.50000). Its angle is 6.875807 degrees from the "
    "downward vertical normal, not from the horizontal boundary. Keep a tiny readable "
    "measurement annotation theta = 7 degrees beside the contact point. This is the "
    "initial moment: the lower glass half is completely clear, with no transmitted "
    "beam yet. Keep the glass boundary perfectly horizontal at y=0.5. Avoid "
    "reflections that resemble an additional beam.",
    "O-39": "Preserve every wall and corridor of the 15-by-15 source grid at the same "
    "projected coordinates. Cells are equally sized; do not inset or rotate the maze. "
    "Coordinates here are zero-based (row,column): one quad centered at start (5,0), "
    "the red goal flag at (10,12). The quad footprint must fit inside one corridor "
    "cell. All corridors are initially bare: no tire route or solution marks yet. "
    "Exactly one vehicle is present.",
}

EVENTS = {
    "G-12": "Use zero-based (row,column) cells. The only moving agent is the yellow "
    "robot; colored parts remain stationary until collected. [0-0.875s] Robot waits "
    "at green start (1,0). [0.9375-1.25s] It moves right to (1,1), then down to (2,1), "
    "collecting the orange part at about 1.25s. That part disappears from the floor "
    "and stays collected. [1.25-2.375s] Continue straight down column 1 to (8,1), "
    "collecting purple at about 2.375s. [2.375-3.50s] Move right along row 8 to "
    "(8,6), then down to (9,6), collecting the coral-red part at about 3.50s. "
    "[3.50-5.00s] Move left along row 9 to (9,3), then straight up column 3 to "
    "the red docking tile (4,3). Follow every intermediate adjacent-cell move in "
    "Video1. [5-6s] Hold the completed state motionless.",
    "O-15": "The same single ball moves continuously along Video1's full trajectory. "
    "Its six rail contacts, in order, are TOP, LEFT, BOTTOM, TOP, BOTTOM, TOP. "
    "The first two contacts occur close together near the upper-left corner, "
    "roughly 0.28s and 0.31s; keep them distinct. Later contacts occur roughly "
    "1.32s, 2.36s, 3.39s and 4.44s. Use Video1's frame timing as the authority "
    "between these rounded checkpoints. The ball first travels upward-left, "
    "reflects off the top rail, then off the left rail; thereafter it zigzags "
    "between bottom and top rails while progressing slowly to the right. "
    "At each contact only the velocity component normal to the rail reverses. "
    "Keep speed between collisions and conserve the ball's size and identity. "
    "The initial orange arrow is visible only when it appears in Video1 and "
    "then disappears. At the sixth contact around 4.44s, stop immediately; "
    "hold the final ball position through the end at 5s.",
    "O-17": "[0-0.5s] Hold the two separated circular light pools at their initial "
    "positions. [0.5-2.75s] Translate both smoothly toward their shared midpoint "
    "along the exact straight source paths at equal speeds. Their radii stay "
    "constant: this is translation, not expansion or shrinking. [About 2.81-4.4375s] "
    "As soon as the circles overlap, the lens-shaped intersection ALREADY has "
    "the final teal color RGB(0,144,161), hex #0090A1. The upper-only crescent "
    "retains burnt red, and the lower-only crescent retains coral-pink. Only "
    "the intersection is teal. Its area grows continuously with increasing overlap; "
    "its hue is the final teal from its first appearance. Programmed stage "
    "projection mapping creates this exact color rule: it is not ordinary additive "
    "red-light mixing. Keep the non-overlapping crescents in their source colors "
    "until those regions are covered. The teal lens is small around 3s, broad "
    "around 3.6s, and almost circular around 4.1s. [4.4375-5s] The two footprints "
    "coincide exactly and remain stationary as a single uniformly teal circular "
    "pool, with the floor texture visible through it. Nothing sloshes, becomes "
    "paint, forms a solid ball, or leaves a colored trail.",
    "O-18": "[0-0.875s] Show only the complete incident beam above the boundary. "
    "[Approximately 0.94-3.375s] The transmitted segment begins at the same "
    "contact point (0.5,0.5), and its leading tip grows steadily downward and "
    "slightly right along one fixed straight line. Its direction is 3.928071 "
    "degrees from downward vertical: it bends TOWARD the normal on entering "
    "glass. The line rotates neither during growth nor at the end. It reaches "
    "approximately (0.509,0.65) at 1.75s, (0.518,0.79) at 2.5s, and "
    "(0.527,0.93) at 3.25s; follow the exact growth timing in Video1. "
    "[3.375-4.375s] The complete transmitted segment is visible and stationary. "
    "Keep the incident segment and the interface unchanged throughout. Preserve "
    "the source's incident/transmitted distinction as blue/red visible paths in "
    "this laboratory visualization; do not add extra paths or invent angles.",
    "O-39": "The yellow dots appearing cumulatively in Video1 mark the already "
    "visited route; they are NOT separate agents. Animate exactly one quad at "
    "the advancing end of that route. As it moves, leave a narrow continuous "
    "tire track only on the already traversed dirt. Previous track remains; "
    "future corridors stay unmarked until reached. Follow every adjacent grid "
    "cell and every turn of the source, keeping all corn walls fixed. The quad "
    "fits within the corridor and never crosses a corn wall. At 1.375s it is "
    "around cell (2,6), at 2.375s around (2,8), at 3.375s around (7,11), at "
    "4.375s around (10,2), and at 5.375s around (13,11). These are zero-based "
    "(row,column) checkpoints, not new goals. At about 5.6s it reaches the red "
    "flag at (10,12), stops, and the fully completed route remains visible "
    "through 6s. The video source remains authoritative at every intermediate frame.",
}

ENDINGS = {
    "G-12": "Exactly one robot is parked on the red docking tile centered at "
    "(x=0.35,y=0.45). The green start tile is empty. All three colored parts "
    "have been collected and are absent from their original floor locations. "
    "The complete 10-by-10 grid and camera framing are unchanged. The robot "
    "does not move again during the final one-second hold.",
    "O-15": "Exactly one green ball, radius 30/1024 of the square width, is "
    "stationary at normalized center (0.367516,0.087891), tangent to the TOP "
    "cushion. The table is otherwise empty; no arrow remains. There is no "
    "seventh bounce, second ball, fade, or additional movement in the last half second.",
    "O-17": "Exactly ONE circular teal light footprint, RGB(0,144,161), "
    "centered at (0.308594,0.553711), radius 0.1171875 of square width. "
    "It is the full overlap of the two original footprints, not a third new "
    "spot. No red/pink crescent, ring, trail, split region or separate spot "
    "remains. Hold this complete uniform teal disk unchanged through the last frame.",
    "O-18": "A complete two-segment path: incident from (0.44560,0.04883) to "
    "(0.50000,0.50000), then transmitted from (0.50000,0.50000) to "
    "(0.53098,0.95117). The lower ray is nearly vertical, only 3.928071 degrees "
    "to its right; it is not a diagonal across the tank. The interface remains "
    "at y=0.5 and the theta=7-degree incident annotation is unchanged. Keep the "
    "entire ray and glass visible and still at the end.",
    "O-39": "The same single quad is parked at the red goal flag in cell (10,12). "
    "The green start is empty. One completed continuous tire track follows "
    "the entire source solution from start to goal through all its turns. "
    "Every corn wall and unused corridor is unchanged. No extra vehicles, "
    "unfinished route, teleportation, or post-arrival movement.",
}


def still_prompt(family: str) -> str:
    """Naturalize only the original abstract opening, with explicit geometry."""
    return (
        f"Edit Image1 into {SCENES[family]}. Image1 is the geometric authority. "
        "Keep the square composition and all projected coordinates; treat coordinates "
        "as fractions of the square, with x rightward and y downward. "
        f"{INITIAL[family]} Preserve initial-state information only. "
        "Use coherent photographic materials, lighting and scale across the entire image. "
        "Output one image showing this initial arrangement."
    )


def edit_prompt(family: str, arm: str) -> str:
    """Keep common task instructions identical, changing only the reference's role."""
    reference = (
        "Image1 is the ORIGINAL ABSTRACT first frame. Use it only to identify the initial "
        "objects and layout. Convert its flat drawing into the requested real scene immediately "
        "in output frame zero; do not retain the abstract appearance or crossfade into realism. "
        if arm == "abstract_reference"
        else "Image1 is the NATURALIZED ABSTRACT first frame. Use its coherent natural materials "
        "and opening appearance. Video1 still governs exact task geometry and motion. "
    )
    if family == "O-17":
        return spotlight_prompt(reference)
    return (
        f"Edit Video1 into {SCENES[family]}. {reference}\n\n"
        "One continuous shot, locked camera, unchanged framing and playback duration. "
        "Both inputs show the same task. The central square inside the black side bars "
        "is the coordinate space: x increases rightward, y downward, normalized 0 to 1. "
        "Keep the black side bars fixed. Prioritize correct task states over decorative "
        "motion. Do not add scene cuts, dialogue or music.\n\n"
        f"INITIAL STATE AND OBJECT MAPPING\n{INITIAL[family]}\n\n"
        f"ACTION AND INTERMEDIATE STATES\n{EVENTS[family]}\n\n"
        f"REQUIRED FINAL PICTURE\n{ENDINGS[family]}\n\n"
        "Keep all other task content and event ordering the same as Video1. The ending "
        "is a target to reach through the source actions, never something to show early."
    )


def spotlight_prompt(reference: str) -> str:
    """Describe precise visual behavior without numbers that became unwanted labels."""
    return (
        f"Edit Video1 into {SCENES['O-17']}. {reference}\n\n"
        "A single continuous locked overhead shot. The stage and camera remain stationary. "
        "Keep the central square and black side bars fixed. The image contains light and "
        "floor texture only: all instructions here are off-screen directions, with no "
        "visible text, numbers, labels, diagrams, lamps or performers.\n\n"
        "INITIAL PICTURE: two separated equally sized round light footprints, upper burnt-red "
        "and lower coral-pink, exactly matching the positions and circle boundaries in the "
        "abstract source. These are projected light, not solid balls or liquid paint.\n\n"
        "ACTION: Hold their initial positions for the first half-second. Then move both "
        "toward the midpoint between their starting centers, at equal speeds along the "
        "same straight trajectories as Video1. Each footprint keeps its original diameter "
        "and circular boundary for the entire sequence.\n\n"
        "PARTIAL OVERLAP: beginning around 2.81 seconds, the first tiny lens where the "
        "footprints intersect is ALREADY the final teal-blue color shown in the source "
        "ending. Wherever both circles cover the floor, show that teal color immediately. "
        "Upper-only areas stay burnt-red; lower-only areas stay coral-pink. The teal lens "
        "grows gradually as the circles slide together, while the two outside crescents "
        "shrink continuously. The overlapping region stays teal throughout; it does not "
        "wait until the ending to change color. Programmable stage projection mapping "
        "implements this exact red/coral-to-teal effect. Keep the source color assignments.\n\n"
        "EXACT END PICTURE: at about 4.44 seconds, the two equal footprints align perfectly "
        "at the original midpoint and stop. Their overlap is ONE uniformly teal circle "
        "with exactly the SAME DIAMETER as either initial circle. Its outside edge is the "
        "coincident boundary of those original circles: it never expands into a larger "
        "spot. No red or pink crescent remains, and there is no separate third light. "
        "Hold that same-size teal disk completely still for the remaining half-second, "
        "until the five-second clip ends. Fine stage-floor texture remains visible through "
        "the light. No trails, rings, splashes, solid objects or post-merge enlargement. "
        "Preserve all intermediate source positions and timings. Silent scene."
    )


def prepare(root: Path, previous: Path) -> None:
    """Pin the same abstract source and save prompts before any generation request."""
    prior = json.loads((previous / "manifest.json").read_text())
    manifest = {
        "scope": "Two outputs per family, same abstract video in both arms",
        "arms": ARMS,
        "families": [],
    }
    for item in prior["families"]:
        family = item["family"]
        dest = root / "inputs" / family
        dest.mkdir(parents=True, exist_ok=True)
        for name in ["source.mp4", "padded.mp4", "first.png"]:
            shutil.copy2(previous / "inputs" / family / "A" / name, dest / name)
        for name in ["metadata.json", "original_prompt.txt"]:
            shutil.copy2(previous / "inputs" / family / name, dest / name)
        pad_image(dest / "first.png", dest / "abstract_reference.png", item["sources"]["A"]["box"])
        prompt_dir = root / "prompts" / family
        prompt_dir.mkdir(parents=True, exist_ok=True)
        (prompt_dir / "image.txt").write_text(still_prompt(family) + "\n")
        for arm in ARMS:
            (prompt_dir / f"{arm}.txt").write_text(edit_prompt(family, arm) + "\n")
        manifest["families"].append(
            {
                "family": family,
                "source": item["sources"]["A"],
                "parameter_hash": item["parameter_hash"],
                "scene": SCENES[family],
            }
        )
    write_json(root / "manifest.json", manifest)


def main() -> None:
    """Run explicitly selected stages; all output requests remain resumable."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "images", "videos"])
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-detailed"))
    parser.add_argument("--previous", type=Path, default=Path("outputs/natural-omni-smoke"))
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=FAMILIES)
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.stage == "prepare":
        prepare(root, args.previous.resolve())
        return
    manifest = json.loads((root / "manifest.json").read_text())
    for item in manifest["families"]:
        family = item["family"]
        if family not in args.families:
            continue
        if args.stage == "images":
            directory = root / "images" / family / f"attempt-{args.attempt:02d}"
            prompt = (root / "prompts" / family / "image.txt").read_text().strip()
            request = image_request(root / "inputs" / family / "first.png", None, prompt)
            print(f"IMAGE {family}", flush=True)
            generate(request, directory, "image", root / "ledger.json", budget=30)
            Image.open(directory / "raw.jpg").convert("RGB").save(directory / "image.png")
            print(f"IMAGE DONE {family}", flush=True)
            continue
        for arm in args.arms:
            directory = root / "videos" / family / arm / f"attempt-{args.attempt:02d}"
            directory.mkdir(parents=True, exist_ok=True)
            reference = root / "inputs" / family / "abstract_reference.png"
            if arm == "natural_reference":
                reviews = json.loads((root / "reference_review.json").read_text())
                review = reviews[family]
                if review["decision"] not in {"accepted_for_smoke", "diagnostic_only"}:
                    raise ValueError(f"Reference not ready: {family}")
                image = root / review["path"]
                if sha256(image) != review["sha256"]:
                    raise ValueError(f"Reference checksum changed: {family}")
                reference = directory / "reference.png"
                pad_image(image, reference, item["source"]["box"])
            prompt = (root / "prompts" / family / f"{arm}.txt").read_text().strip()
            source = root / "inputs" / family / "padded.mp4"
            request = video_request(source, reference, prompt, item["source"]["stream"]["duration"])
            print(f"VIDEO {family}/{arm}", flush=True)
            generate(request, directory, "video", root / "ledger.json", budget=30)
            write_json(directory / "stream.json", probe(directory / "raw.mp4"))
            print(f"VIDEO DONE {family}/{arm}", flush=True)


if __name__ == "__main__":
    main()
