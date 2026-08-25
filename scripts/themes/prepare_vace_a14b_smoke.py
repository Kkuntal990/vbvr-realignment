#!/usr/bin/env python3
"""Prepare four item-matched controls for the Wan2.2 VACE A14B smoke."""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "outputs" / "natural-realism-gallery"
OUTPUT_ROOT = ROOT / "outputs" / "natural-vace-a14b-smoke"
FPS = 16

SPECS = (
    {
        "family": "G-12",
        "variant": "solar_farm",
        "prompt": (
            "Locked straight-down aerial documentary footage of a real solar-array maintenance "
            "grid. A compact steel inspection cart starts on the green service pad, follows the "
            "exact grid route shown by the control video, collects the three small maintenance "
            "markers in their scheduled order, and stops precisely on the red service pad. The "
            "solar panels, camera, grid geometry, start pad, and goal pad remain completely "
            "static. "
            "Natural daylight, physically consistent contact shadow, realistic metal and soil."
        ),
    },
    {
        "family": "O-15",
        "variant": "billiards_table",
        "prompt": (
            "Locked straight-down professional photograph of a real tournament billiards table. "
            "A single glossy green billiard ball begins at the exact location in the reference, "
            "is struck once, and follows the complete multi-cushion trajectory in the control "
            "video, including every collision and the exact final resting point. The table, "
            "pockets, rails, camera, and lighting remain fixed. Real felt, polished ball, natural "
            "contact shadow and "
            "subtle physically plausible motion blur."
        ),
    },
    {
        "family": "O-17",
        "variant": "watercolour_paper",
        "prompt": (
            "Locked straight-down macro photograph of real cold-press watercolour paper taped to a "
            "wooden workbench. Two wet coral pigment pools begin at the exact positions and sizes "
            "in the reference, move and overlap exactly as in the control video, then become one "
            "circular blue-green pigment region with RGB approximately 0,144,161 at the exact "
            "final location. Preserve all timing and geometry. Real paper fibres, wet edges and "
            "pigment granulation; "
            "the camera and paper never move."
        ),
    },
    {
        "family": "O-18",
        "variant": "aquarium_tank",
        "prompt": (
            "Locked straight-down scientific footage of a real aquarium optics experiment. A "
            "narrow white laboratory laser enters the water interface at the exact center and "
            "incident angle shown in the control video. The refracted laser grows through the "
            "water along precisely the controlled ray direction and stops at the exact endpoint. "
            "Preserve the interface, entry point, ray angles, timing, camera, tank and optical "
            "apparatus. Real glass, water, "
            "subtle bloom and physically plausible light scattering."
        ),
    },
)

NEGATIVE_PROMPT = (
    "animation, illustration, CGI, videogame, miniature, toy, synthetic plastic, diagram, "
    "camera movement, zoom, crop, perspective change, geometry drift, background motion, "
    "extra object, duplicated object, missing object, changed count, changed color, wrong path, "
    "wrong collision, wrong endpoint, changed timing, text, watermark, heavy blur, flicker"
)


def sha256(path: Path) -> str:
    """Return the SHA-256 digest for one prepared input."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def frame_count(path: Path) -> int:
    """Read the decoded frame count using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=nb_read_frames",
            "-of",
            "csv=p=0",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.strip())


def pad_control(source: Path, destination: Path, native: int, padded: int) -> None:
    """Duplicate only the last frame until the VACE 4k+1 contract is satisfied."""
    extra = padded - native
    filters = [f"fps={FPS}"]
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
    """Prepare controls, references, prompts, and provenance sidecars."""
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    prepared: list[dict[str, object]] = []
    for spec in SPECS:
        family = str(spec["family"])
        variant = str(spec["variant"])
        source = SOURCE_ROOT / family / "00" / "variants" / variant
        destination = OUTPUT_ROOT / family / "00" / "variants" / variant
        destination.mkdir(parents=True, exist_ok=True)

        arm_c = source / "arm_c.mp4"
        reference = source / "arm_c_first.png"
        native = frame_count(arm_c)
        padded = int(math.ceil((native - 1) / 4) * 4 + 1)
        control = destination / "control_padded.mp4"
        pad_control(arm_c, control, native, padded)
        if frame_count(control) != padded:
            raise RuntimeError(f"{control} did not encode {padded} frames")

        shutil.copy2(reference, destination / "reference.png")
        shutil.copy2(arm_c, destination / "arm_c.mp4")
        shutil.copy2(source / "ground_truth.mp4", destination / "source_blender.mp4")
        shutil.copy2(source / "render_manifest.json", destination / "render_manifest.json")
        shutil.copy2(source / "metadata.json", destination / "metadata.json")
        (destination / "prompt.txt").write_text(str(spec["prompt"]) + "\n")
        (destination / "negative_prompt.txt").write_text(NEGATIVE_PROMPT + "\n")

        record = {
            "family": family,
            "sample_index": 0,
            "variant_id": variant,
            "native_frames": native,
            "vace_frames": padded,
            "fps": FPS,
            "reference_sha256": sha256(destination / "reference.png"),
            "control_sha256": sha256(control),
            "source_arm_c_sha256": sha256(arm_c),
            "prompt": spec["prompt"],
            "negative_prompt": NEGATIVE_PROMPT,
        }
        (destination / "smoke_spec.json").write_text(json.dumps(record, indent=2) + "\n")
        prepared.append(record)

    (OUTPUT_ROOT / "smoke_manifest.json").write_text(
        json.dumps({"model_id": "PAI/Wan2.2-VACE-Fun-A14B", "items": prepared}, indent=2)
        + "\n"
    )
    print(json.dumps(prepared, indent=2))


if __name__ == "__main__":
    main()
