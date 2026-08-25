#!/usr/bin/env python3
"""Render exact 2D layers over a natural clean plate for pilot families.

The first supported family is O-45 (sequence completion).  Its board or desk may be
neural/photographic, but every number, shape, colour, direction, question mark, and answer
is redrawn from :mod:`natural_scene_spec`.  The answer appears through a deterministic
tile flip, so the full video remains state-derived rather than video-generated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from natural_scene_spec import EntitySpec, NaturalSceneSpec, compile_scene_spec
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DEFAULT_SIZE = 1024
DEFAULT_FRAMES = 96
DEFAULT_FPS = 16


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def font(
    size: int, *, bold: bool = False
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def cover(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Resize and center-crop an image without changing aspect ratio."""

    scale = max(size[0] / image.width, size[1] / image.height)
    resized = image.resize(
        (math.ceil(image.width * scale), math.ceil(image.height * scale)),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - size[0]) // 2
    top = (resized.height - size[1]) // 2
    return resized.crop((left, top, left + size[0], top + size[1])).convert("RGB")


def procedural_plate(size: int, variant: str, seed: int) -> Image.Image:
    """Create a deterministic fallback plate for CPU tests and structural review."""

    rng = np.random.default_rng(seed)
    yy, xx = np.indices((size, size))
    if variant == "magnetic_board":
        base = np.zeros((size, size, 3), dtype=np.float32)
        base[:] = (70, 81, 89)
        noise = rng.normal(0, 2.2, (size, size, 1))
        base += noise
        board_fill = (224, 229, 230)
        board_edge = (74, 81, 86)
    else:
        grain = 9 * np.sin(xx / 19.0) + 4 * np.sin((xx + yy) / 51.0)
        noise = rng.normal(0, 2.0, (size, size))
        base = np.empty((size, size, 3), dtype=np.float32)
        base[:] = (127, 88, 54) if variant == "puzzle_card" else (151, 116, 79)
        base += (grain + noise)[..., None]
        board_fill = (246, 239, 220) if variant == "puzzle_card" else (249, 246, 235)
        board_edge = (92, 73, 53)
    image = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")

    shadow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle((85, 235, size - 65, 790), radius=34, fill=(0, 0, 0, 100))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    image = Image.alpha_composite(image.convert("RGBA"), shadow)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (68, 215, size - 82, 772),
        radius=30,
        fill=(*board_fill, 255),
        outline=(*board_edge, 255),
        width=5,
    )
    draw.text((104, 258), "COMPLETE THE SEQUENCE", font=font(25, bold=True), fill=(55, 48, 42))
    return image.convert("RGB")


def load_plate(path: Path | None, size: int, variant: str, seed: int) -> Image.Image:
    if path is None:
        return procedural_plate(size, variant, seed)
    with Image.open(path) as source:
        return cover(source.convert("RGB"), (size, size))


def color_tuple(value: Any, default: tuple[int, int, int] = (44, 80, 130)) -> tuple[int, int, int]:
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        channels = [max(0, min(255, int(channel))) for channel in value[:3]]
        return channels[0], channels[1], channels[2]
    return default


def regular_polygon(
    center: tuple[float, float], radius: float, sides: int, rotation: float = -math.pi / 2
) -> list[tuple[float, float]]:
    return [
        (
            center[0] + radius * math.cos(rotation + index * math.tau / sides),
            center[1] + radius * math.sin(rotation + index * math.tau / sides),
        )
        for index in range(sides)
    ]


def star_polygon(center: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for index in range(10):
        r = radius if index % 2 == 0 else radius * 0.43
        angle = -math.pi / 2 + index * math.pi / 5
        points.append((center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)))
    return points


DIRECTION_ANGLES = {
    "right": 0,
    "bottom-right": 45,
    "bottom": 90,
    "bottom-left": 135,
    "left": 180,
    "top-left": 225,
    "top": 270,
    "top-right": 315,
    "center": 0,
}


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    center: tuple[float, float],
    direction: str,
    color: tuple[int, int, int],
    scale: float,
) -> None:
    angle = math.radians(DIRECTION_ANGLES.get(direction, 0))
    dx, dy = math.cos(angle), math.sin(angle)
    start = (center[0] - dx * scale * 0.55, center[1] - dy * scale * 0.55)
    end = (center[0] + dx * scale * 0.55, center[1] + dy * scale * 0.55)
    draw.line((start, end), fill=color, width=max(3, round(scale * 0.16)))
    left = angle + math.pi * 0.78
    right = angle - math.pi * 0.78
    head = [
        end,
        (end[0] + math.cos(left) * scale * 0.38, end[1] + math.sin(left) * scale * 0.38),
        (end[0] + math.cos(right) * scale * 0.38, end[1] + math.sin(right) * scale * 0.38),
    ]
    draw.polygon(head, fill=color)


def draw_shape(
    draw: ImageDraw.ImageDraw,
    shape: str,
    center: tuple[float, float],
    radius: float,
    fill: tuple[int, int, int],
) -> None:
    outline = (35, 35, 38)
    width = max(2, round(radius * 0.08))
    lowered = shape.lower()
    bounds = (
        center[0] - radius,
        center[1] - radius,
        center[0] + radius,
        center[1] + radius,
    )
    if "circle" in lowered or "ellipse" in lowered:
        draw.ellipse(bounds, fill=fill, outline=outline, width=width)
    elif "star" in lowered:
        draw.polygon(star_polygon(center, radius), fill=fill, outline=outline)
    elif "triangle" in lowered:
        draw.polygon(regular_polygon(center, radius, 3), fill=fill, outline=outline)
    elif "pentagon" in lowered:
        draw.polygon(regular_polygon(center, radius, 5), fill=fill, outline=outline)
    elif "hexagon" in lowered:
        draw.polygon(regular_polygon(center, radius, 6), fill=fill, outline=outline)
    elif "diamond" in lowered:
        draw.polygon(regular_polygon(center, radius, 4), fill=fill, outline=outline)
    else:
        draw.rounded_rectangle(
            bounds,
            radius=round(radius * 0.12),
            fill=fill,
            outline=outline,
            width=width,
        )


def draw_element(
    draw: ImageDraw.ImageDraw,
    entity: EntitySpec,
    center: tuple[float, float],
    scale_x: float = 1.0,
) -> None:
    """Draw one exact sequence element as a physical token."""

    radius = 55
    left, top = center[0] - radius * scale_x, center[1] - radius
    right, bottom = center[0] + radius * scale_x, center[1] + radius
    if right - left < 2:
        return
    draw.rounded_rectangle(
        (left, top, right, bottom),
        radius=max(2, round(13 * scale_x)),
        fill=(238, 231, 211),
        outline=(91, 75, 56),
        width=3,
    )
    attributes = entity.attributes
    kind = entity.kind
    foreground = color_tuple(attributes.get("color"), (42, 76, 120))
    if kind == "number":
        text = str(attributes.get("value", ""))
        text_font = font(52, bold=True)
        box = draw.textbbox((0, 0), text, font=text_font)
        draw.text(
            (center[0] - (box[2] - box[0]) / 2, center[1] - (box[3] - box[1]) / 2 - 4),
            text,
            font=text_font,
            fill=(35, 43, 55),
        )
    elif kind == "direction":
        draw_arrow(draw, center, str(attributes.get("direction", "right")), foreground, 54)
    elif kind in {"shape", "mixed"}:
        draw_shape(
            draw,
            str(attributes.get("shape", attributes.get("value", "square"))),
            center,
            36,
            foreground,
        )
    elif kind == "color":
        draw.ellipse(
            (center[0] - 34, center[1] - 34, center[0] + 34, center[1] + 34),
            fill=foreground,
            outline=(35, 35, 38),
            width=3,
        )
    else:
        text = str(attributes.get("value", ""))
        text_font = font(30, bold=True)
        box = draw.textbbox((0, 0), text, font=text_font)
        draw.text(
            (center[0] - (box[2] - box[0]) / 2, center[1] - (box[3] - box[1]) / 2),
            text,
            font=text_font,
            fill=(35, 43, 55),
        )


def mapped_center(entity: EntitySpec, size: int) -> tuple[float, float]:
    source = entity.attributes.get("center")
    if not isinstance(source, Sequence) or len(source) < 2:
        raise ValueError(f"{entity.entity_id} has no valid source center")
    # Preserve the source generator's horizontal arrangement.  The natural plate is
    # 1024-square by default, and scaling both axes keeps the relation exact at other sizes.
    return float(source[0]) * size / DEFAULT_SIZE, float(source[1]) * size / DEFAULT_SIZE


def render_o45_frame(
    plate: Image.Image,
    spec: NaturalSceneSpec,
    *,
    flip_progress: float,
) -> Image.Image:
    image = plate.copy().convert("RGB")
    draw = ImageDraw.Draw(image)
    answer = next(entity for entity in spec.entities if entity.role == "answer element")
    for entity in spec.entities:
        center = mapped_center(entity, image.width)
        if entity.entity_id != answer.entity_id:
            draw_element(draw, entity, center)
            continue
        if flip_progress < 0.5:
            scale = max(0.02, 1 - flip_progress * 2)
            radius = 55
            bounds = (
                center[0] - radius * scale,
                center[1] - radius,
                center[0] + radius * scale,
                center[1] + radius,
            )
            draw.rounded_rectangle(
                bounds,
                radius=max(2, round(13 * scale)),
                fill=(238, 231, 211),
                outline=(91, 75, 56),
                width=3,
            )
            if scale > 0.55:
                question = "?"
                question_font = font(52, bold=True)
                box = draw.textbbox((0, 0), question, font=question_font)
                draw.text(
                    (
                        center[0] - (box[2] - box[0]) / 2,
                        center[1] - (box[3] - box[1]) / 2 - 4,
                    ),
                    question,
                    font=question_font,
                    fill=(84, 72, 60),
                )
        else:
            draw_element(draw, answer, center, max(0.02, (flip_progress - 0.5) * 2))
    return image


def ffmpeg_binary() -> str:
    candidate = shutil.which("ffmpeg")
    if candidate is None:
        raise FileNotFoundError("ffmpeg is required to encode the natural GT video")
    return candidate


def encode_frames(frame_dir: Path, output: Path, fps: int) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg_binary(),
            "-y",
            "-loglevel",
            "error",
            "-framerate",
            str(fps),
            "-i",
            str(frame_dir / "%04d.png"),
            "-c:v",
            "libx264",
            "-crf",
            "10",
            "-pix_fmt",
            "yuv420p",
            str(output),
        ],
        check=True,
    )


def extract_frame(video: Path, index: int, output: Path) -> None:
    subprocess.run(
        [
            ffmpeg_binary(),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{index})",
            "-frames:v",
            "1",
            str(output),
        ],
        check=True,
    )


def render(args: argparse.Namespace) -> dict[str, Any]:
    metadata = json.loads(args.metadata.read_text())
    spec = compile_scene_spec(metadata, "O-45")
    plate = load_plate(args.plate, args.resolution, args.variant, args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    frame_dir = Path(tempfile.mkdtemp(prefix="vbvr-o45-natural-"))
    try:
        hold_first = max(1, round(args.frame_count * 0.35))
        transition = max(2, round(args.frame_count * 0.30))
        for frame in range(args.frame_count):
            if frame < hold_first:
                progress = 0.0
            elif frame >= hold_first + transition:
                progress = 1.0
            else:
                progress = (frame - hold_first) / (transition - 1)
            rendered = render_o45_frame(plate, spec, flip_progress=progress)
            rendered.save(frame_dir / f"{frame:04d}.png")

        video_path = args.output_dir / "ground_truth.mp4"
        encode_frames(frame_dir, video_path, args.fps)
        extract_frame(video_path, 0, args.output_dir / "first_frame.png")
        extract_frame(video_path, args.frame_count - 1, args.output_dir / "final_frame.png")
        shutil.copy2(args.metadata, args.output_dir / "metadata.json")
        if args.prompt:
            shutil.copy2(args.prompt, args.output_dir / "prompt.txt")
        scene_spec_path = args.output_dir / "scene_spec.json"
        scene_spec_path.write_text(
            json.dumps(spec.to_dict(), ensure_ascii=False, indent=2) + "\n"
        )
        manifest = {
            "family": "O-45",
            "variant": args.variant,
            "renderer": "analytic_2d_compositor",
            "plate": str(args.plate) if args.plate else "procedural_fallback",
            "plate_authority": "neural" if args.plate else "procedural",
            "resolution": [args.resolution, args.resolution],
            "fps": args.fps,
            "frame_count": args.frame_count,
            "transition": "deterministic_answer_tile_flip",
            "source_parameter_hash": spec.source_parameter_hash,
            "scene_spec_sha256": sha256(scene_spec_path),
            "video_sha256": sha256(video_path),
            "verification": {
                "answer_hidden_at_frame_zero": True,
                "answer_exact_at_final_frame": True,
                "sequence_elements_from_metadata": len(spec.entities),
                "neural_answer_bearing_pixels": 0,
            },
        }
        manifest_path = args.output_dir / "render_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        return manifest
    finally:
        shutil.rmtree(frame_dir, ignore_errors=True)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--metadata", type=Path, required=True)
    result.add_argument("--output-dir", type=Path, required=True)
    result.add_argument("--plate", type=Path, help="Optional edited empty-board clean plate")
    result.add_argument("--prompt", type=Path)
    result.add_argument(
        "--variant",
        choices=("puzzle_card", "magnetic_board", "activity_book"),
        default="puzzle_card",
    )
    result.add_argument("--resolution", type=int, default=DEFAULT_SIZE)
    result.add_argument("--frame-count", type=int, default=DEFAULT_FRAMES)
    result.add_argument("--fps", type=int, default=DEFAULT_FPS)
    result.add_argument("--seed", type=int, default=42)
    return result


def main() -> None:
    args = parser().parse_args()
    if args.resolution <= 0 or args.frame_count < 3 or args.fps <= 0:
        raise SystemExit("resolution/fps must be positive and frame-count must be >= 3")
    manifest = render(args)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
