#!/usr/bin/env python3
"""Prepare 10 VBVR families x 5 natural reference variants for VACE A14B.

Each family uses one real VBVR-Bench item.  Its original ground-truth video is resampled
to 16 fps and aspect-fit into a square without cropping, then reused byte-for-byte by all
five appearance variants.  Only the edited first-frame reference and natural-domain text
change within a family.
"""

# The natural-setting catalog is kept one variant per line for reviewability.
# ruff: noqa: E501

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
WORK_ROOT = ROOT / "outputs" / "natural-vace-50"
SOURCE_ROOT = WORK_ROOT / "source"
REFERENCE_ROOT = WORK_ROOT / "references"
OUTPUT_ROOT = WORK_ROOT / "batch"
FPS = 16
SIZE = 512

NEGATIVE_PROMPT = (
    "animation, illustration, CGI, videogame, miniature, toy, synthetic plastic, diagram, "
    "white studio void, camera jitter, zoom, crop, geometry drift, background motion, extra "
    "object, duplicated object, missing object, changed count, changed color, wrong path, "
    "wrong collision, wrong endpoint, changed timing, text corruption, watermark, heavy blur, "
    "flicker"
)

FAMILIES: dict[str, dict[str, Any]] = {
    "O-15": {
        "task": "multi-bounce trajectory",
        "action": (
            "One moving object begins at the exact reference position and follows every segment, "
            "boundary collision, and final stopping point in the control video. Keep exactly one "
            "moving object and preserve the complete five-bounce timing."
        ),
        "variants": {
            "billiards_table": "a tournament billiards table with green wool felt and walnut rails",
            "carom_table": "a pocketless blue-cloth carom table with polished hardwood cushions",
            "air_hockey": "a real white air-hockey table with a single dark puck and aluminum rails",
            "marble_tray": "a cork-lined laboratory collision tray with one polished steel marble",
            "shuffleboard_table": "a waxed maple tabletop shuffleboard court with one dark puck",
        },
    },
    "O-18": {
        "task": "light refraction",
        "action": (
            "The incident laboratory ray enters at the exact interface point and angle in the "
            "control, then the refracted ray grows to the exact controlled endpoint. Preserve the "
            "interface, incident ray, refracted angle, direction, and timing."
        ),
        "variants": {
            "aquarium_tank": "a real glass aquarium filled with clear water on a wooden optical bench",
            "acrylic_block": "a transparent acrylic optics block on a black laboratory mat",
            "glass_slab": "a thick crown-glass slab mounted in a university optics apparatus",
            "pool_surface": "a controlled water-channel experiment photographed from directly above",
            "optical_gel": "a clear rectangular cuvette filled with optical gel on a steel lab table",
        },
    },
    "O-39": {
        "task": "maze navigation",
        "action": (
            "A single route marker starts at the exact green start point, traverses the identical "
            "solution cells in the control video without crossing any wall, leaves the complete "
            "visited-route trace, and reaches the exact red goal. Preserve every wall and corridor."
        ),
        "variants": {
            "hedge_maze": "an aerial photograph of a dense real hedge maze with gravel paths",
            "corn_maze": "a drone photograph of a mature corn maze with compacted soil paths",
            "warehouse_aisles": "a ceiling-mounted view of warehouse shelving and concrete aisles",
            "museum_partitions": "an overhead security-camera view of museum partitions and walkways",
            "city_blocks": "a straight-down aerial view of compact city blocks and pale pedestrian streets",
        },
    },
    "O-45": {
        "task": "sequence completion",
        "action": (
            "Keep the five given colored tokens fixed. The final question-mark position changes "
            "into the exact next colored token shown by the control video, with the same onset and "
            "timing. Preserve token order, colors, count, spacing, and the missing position."
        ),
        "variants": {
            "puzzle_card": "a photographed premium logic-puzzle card on a walnut desk",
            "magnetic_board": "a classroom magnetic board with six physical round magnets",
            "wooden_tokens": "six painted wooden learning tokens arranged on a linen activity mat",
            "museum_exhibit": "an interactive museum pattern exhibit with illuminated colored buttons",
            "ceramic_tiles": "six glazed circular ceramic tiles laid on a stone workbench",
        },
    },
    "O-55": {
        "task": "camera orbit",
        "action": (
            "The eight-part subject remains perfectly rigid while the camera makes the exact smooth "
            "180-degree horizontal orbit encoded by the control video, preserving the 23-degree "
            "elevation, subject geometry, framing, and final viewpoint."
        ),
        "variants": {
            "stone_sculpture": "an eight-block limestone sculpture on a museum plinth",
            "wooden_blocks": "a sculpture assembled from exactly eight solid oak blocks on a worktable",
            "ceramic_model": "an eight-piece matte ceramic architectural maquette on a turntable",
            "metal_sculpture": "an eight-part brushed aluminum sculpture in a product studio",
            "concrete_maquette": "an eight-block cast-concrete architectural model on a drafting table",
        },
    },
    "O-24": {
        "task": "domino chain gap",
        "action": (
            "The first domino is pushed and the chain falls with the exact timing in the control "
            "video. The propagation must stop at the same gap and the same numbered domino; all "
            "domino positions, spacings, order, and count remain unchanged."
        ),
        "variants": {
            "wood_dominoes": "eight real blue wooden dominoes arranged on a walnut tabletop",
            "ceramic_dominoes": "eight glazed blue ceramic dominoes on a pale stone counter",
            "patio_dominoes": "eight weathered outdoor domino blocks on a concrete patio",
            "metal_tiles": "eight numbered blue metal reaction tiles on an industrial workbench",
            "classroom_blocks": "eight blue classroom construction blocks on a cork activity table",
        },
    },
    "G-21": {
        "task": "vertical occlusion",
        "action": (
            "Exactly three stationary objects remain fixed while one opaque rectangular occluder "
            "moves vertically downward along the exact control trajectory, passes in front of all "
            "three objects, and exits the frame. Preserve identities, positions, and visibility order."
        ),
        "variants": {
            "desk_screen": "three real desk objects beneath a descending dark privacy screen",
            "theatre_curtain": "three stage props beneath a descending black theatre curtain",
            "shop_shutter": "three products behind a descending dark shop security shutter",
            "lab_scanner": "three laboratory samples beneath a moving opaque scanner shield",
            "warehouse_door": "three colored parcels behind a descending warehouse door panel",
        },
    },
    "O-16": {
        "task": "additive color mixing",
        "action": (
            "Two colored light regions begin at the exact controlled positions, move together at "
            "equal speed, overlap progressively, and become one region with the exact additive "
            "mixture color at the midpoint. Preserve input colors, sizes, positions, and timing."
        ),
        "variants": {
            "stage_spotlights": "two real theatrical spotlights projected onto a dark stage floor",
            "studio_gels": "two colored photographic gel lights overlapping on a neutral studio wall",
            "led_lab": "two calibrated LED beams on a matte optical laboratory screen",
            "planetarium": "two colored planetarium light projections on a dark dome panel",
            "gallery_lights": "two colored gallery light pools projected on textured plaster",
        },
    },
    "O-32": {
        "task": "rolling ball on a curved path",
        "action": (
            "A single red ball rolls along the identical continuous curved trajectory and platform "
            "sequence encoded by the control, with the same speed profile, transitions, and final "
            "resting point. Keep exactly one ball and preserve the full path geometry."
        ),
        "variants": {
            "wooden_marble_run": "a real wooden marble-run track with a glossy red ball",
            "physics_ramp": "a university mechanics ramp with blue markers and a red test ball",
            "playground_track": "a molded outdoor play track carrying a small red ball",
            "steel_ball_track": "a brushed-steel industrial ball track with blue support pads",
            "tabletop_raceway": "a premium tabletop curved raceway with blue gates and one red ball",
        },
    },
    "O-62": {
        "task": "vertical gravity trajectory",
        "action": (
            "The single red object follows the exact vertical rise and fall in the control video for "
            "three seconds and reaches the identical final height. Preserve the 5 m, 10 m, and 15 m "
            "scale, the downward gravity indicator, object size, timing, and endpoint."
        ),
        "variants": {
            "lab_drop_tower": "a red test sphere beside a real laboratory drop-tower height scale",
            "sports_facility": "a red training ball beside height marks on an indoor sports wall",
            "weather_balloon": "a small red weather balloon beside a calibrated outdoor mast",
            "construction_lift": "a red lifting weight beside a construction test tower",
            "science_museum": "a red demonstration ball in a full-height science museum gravity exhibit",
        },
    },
}


def sha256(path: Path) -> str:
    """Return a file's SHA-256 digest."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def video_info(path: Path) -> dict[str, Any]:
    """Return decoded stream facts from ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=width,height,avg_frame_rate,nb_read_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def prepare_control(source: Path, destination: Path, native_frames: int) -> None:
    """Resample, aspect-fit, and end-pad a control to the VACE 4k+1 contract."""
    padded = int(math.ceil((native_frames - 1) / 4) * 4 + 1)
    extra = padded - native_frames
    filters = [
        f"fps={FPS}",
        f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=decrease",
        f"pad={SIZE}:{SIZE}:(ow-iw)/2:(oh-ih)/2:color=white",
        "setsar=1",
    ]
    if extra:
        filters.append(f"tpad=stop_mode=clone:stop_duration={extra / FPS:.8f}")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-vf",
            ",".join(filters),
            "-frames:v",
            str(padded),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "12",
            "-pix_fmt",
            "yuv420p",
            str(destination),
        ],
        check=True,
    )


def main() -> None:
    """Build the 50-item manifest and every deterministic control."""
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []
    for family, spec in FAMILIES.items():
        source_dir = SOURCE_ROOT / family
        source_video = source_dir / "ground_truth.mp4"
        info = video_info(source_video)
        duration = float(info["format"]["duration"])
        native_frames = int(round(duration * FPS))
        padded_frames = int(math.ceil((native_frames - 1) / 4) * 4 + 1)
        family_control = OUTPUT_ROOT / family / "control_padded.mp4"
        family_control.parent.mkdir(parents=True, exist_ok=True)
        prepare_control(source_video, family_control, native_frames)

        for variant, scene in spec["variants"].items():
            reference = REFERENCE_ROOT / family / f"{variant}.png"
            if not reference.is_file():
                raise FileNotFoundError(
                    f"missing edited reference {reference}; generate all references first"
                )
            directory = OUTPUT_ROOT / family / "00" / "variants" / variant
            directory.mkdir(parents=True, exist_ok=True)
            shutil.copy2(family_control, directory / "control_padded.mp4")
            shutil.copy2(reference, directory / "reference.png")
            shutil.copy2(source_video, directory / "abstract_ground_truth.mp4")
            shutil.copy2(source_dir / "first_frame.png", directory / "abstract_first.png")
            shutil.copy2(source_dir / "final_frame.png", directory / "abstract_final.png")
            shutil.copy2(source_dir / "prompt.txt", directory / "abstract_prompt.txt")
            prompt = (
                f"Photorealistic documentary video of {scene}. {spec['action']} The camera and "
                "environment remain stable except for the controlled action. Real materials, "
                "physically plausible contact shadows, natural texture, coherent object identity."
            )
            (directory / "prompt.txt").write_text(prompt + "\n")
            (directory / "negative_prompt.txt").write_text(NEGATIVE_PROMPT + "\n")
            record = {
                "family": family,
                "sample_index": 0,
                "variant_id": variant,
                "task": spec["task"],
                "scene": scene,
                "native_frames": native_frames,
                "vace_frames": padded_frames,
                "fps": FPS,
                "source_duration_seconds": duration,
                "source_sha256": sha256(source_video),
                "control_sha256": sha256(family_control),
                "reference_sha256": sha256(reference),
                "prompt": prompt,
                "negative_prompt": NEGATIVE_PROMPT,
            }
            (directory / "smoke_spec.json").write_text(json.dumps(record, indent=2) + "\n")
            items.append(record)

    manifest = {
        "model_id": "alibaba-pai/Wan2.2-VACE-Fun-A14B",
        "design": "10 families x one matched benchmark item x 5 natural variants",
        "resolution": [SIZE, SIZE],
        "fps": FPS,
        "items": items,
    }
    (OUTPUT_ROOT / "smoke_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"prepared {len(items)} items under {OUTPUT_ROOT}")


if __name__ == "__main__":
    main()
