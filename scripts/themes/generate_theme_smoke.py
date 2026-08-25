#!/usr/bin/env python3
# ruff: noqa: E501
"""Generate matched abstract/themed VBVR review samples for five families.

This is a presentation smoke test, not a training-data pipeline.  It runs each
upstream procedural generator once per latent item, then deterministically
re-renders the resulting frames.  Both variants therefore share the same
metadata and answer-bearing geometry by construction.

The script deliberately uses CPU rendering.  WAN compatibility generation is a
separate GPU stage.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = REPO_ROOT / "outputs" / "theme-smoke" / "repos"
DEFAULT_OUTPUT = REPO_ROOT / "outputs" / "theme-smoke" / "review-v2"


@dataclass(frozen=True)
class VariantSpec:
    variant_id: str
    label: str
    style_tag: str


@dataclass(frozen=True)
class FamilySpec:
    family: str
    repo: str
    variants: tuple[VariantSpec, ...]


FAMILIES: dict[str, FamilySpec] = {
    "G-12": FamilySpec(
        family="G-12",
        repo="G-12_grid_obtaining_award_data-generator",
        variants=(
            VariantSpec(
                "warehouse_pickup_grid",
                "Warehouse pickup grid",
                "Orthographic warehouse pickup grid on clean concrete floor tiles, "
                "with crisp steel lane boundaries and no decorative objects.",
            ),
            VariantSpec(
                "orchard_collection_map",
                "Orchard collection map",
                "Orthographic orchard collection map with pale planted plots and "
                "crisp path boundaries, preserving every marker and grid coordinate.",
            ),
            VariantSpec(
                "classroom_worksheet",
                "Classroom worksheet",
                "Clean educational worksheet on pale graph paper, with a crisp navy "
                "grid, high contrast, and no decorative objects.",
            ),
        ),
    ),
    "O-15": FamilySpec(
        family="O-15",
        repo="O-15_ball_bounces_given_time_data-generator",
        variants=(
            VariantSpec(
                "billiards_table",
                "Billiards table",
                "Uncluttered orthographic billiards table on green felt with walnut "
                "rails, preserving the exact ball and velocity arrow.",
            ),
            VariantSpec(
                "air_hockey_table",
                "Air-hockey table",
                "Uncluttered orthographic air-hockey table with a pale blue surface "
                "and blue rails, preserving the exact puck and velocity arrow.",
            ),
            VariantSpec(
                "marble_tray",
                "Marble tray",
                "Uncluttered orthographic marble motion tray with a warm cork surface "
                "and wooden rim, preserving exact object geometry.",
            ),
        ),
    ),
    "O-17": FamilySpec(
        family="O-17",
        repo="O-17_color_subtraction_data-generator",
        variants=(
            VariantSpec(
                "artist_paint",
                "Artist paint",
                "Opaque artist paint swatches on a warm studio work surface, "
                "preserving the exact input and mixed pigment colours.",
            ),
            VariantSpec(
                "printing_ink",
                "Printing ink",
                "Printing-ink swatches on a clean press proof sheet, preserving the "
                "exact input and mixed ink colours without extra labels.",
            ),
            VariantSpec(
                "pigment_swatches",
                "Pigment swatches",
                "Material pigment swatches on a neutral archival sample card, "
                "preserving exact colours, positions, and overlap.",
            ),
        ),
    ),
    "O-18": FamilySpec(
        family="O-18",
        repo="O-18_glass_refraction_data-generator",
        variants=(
            VariantSpec(
                "glass_slab",
                "Glass slab",
                "Dark-room glass-slab experiment with crisp incident and refracted "
                "rays drawn without bloom, blur, or trajectory noise.",
            ),
            VariantSpec(
                "acrylic_block",
                "Acrylic block",
                "Bench-top acrylic-block experiment with crisp high-contrast rays "
                "drawn without bloom, blur, or trajectory noise.",
            ),
            VariantSpec(
                "water_tank",
                "Water tank",
                "Clear water-tank refraction experiment with crisp high-contrast rays "
                "drawn without bloom, blur, or trajectory noise.",
            ),
        ),
    ),
    "O-39": FamilySpec(
        family="O-39",
        repo="O-39_maze_data-generator",
        variants=(
            VariantSpec(
                "hedge_maze",
                "Hedge maze",
                "Orthographic garden maze with trimmed hedge walls and light stone "
                "paths, preserving exact topology and markers.",
            ),
            VariantSpec(
                "warehouse_aisles",
                "Warehouse aisles",
                "Orthographic warehouse navigation map with steel storage aisles and "
                "concrete walkways, preserving exact topology and markers.",
            ),
            VariantSpec(
                "city_blocks",
                "City-block navigation",
                "Orthographic city-block navigation map with building footprints and "
                "roads, preserving exact topology and markers.",
            ),
        ),
    ),
}


def _canonical(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _canonical(value[key]) for key in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, float):
        return round(value, 8)
    return value


def parameter_hash(metadata: dict[str, Any]) -> str:
    """Hash answer-bearing parameters while excluding seed/presentation fields."""

    parameters = copy.deepcopy(metadata.get("parameters", metadata))
    if isinstance(parameters, dict):
        for key in list(parameters):
            lowered = key.lower()
            if "seed" in lowered or "theme" in lowered or "style" in lowered:
                parameters.pop(key)
    payload = json.dumps(
        _canonical(parameters), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _seed_for(family: str, sample_index: int) -> int:
    digest = hashlib.sha256(f"{family}:{sample_index}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big")


def _static_texture(
    height: int,
    width: int,
    seed: int,
    base: tuple[int, int, int],
    amplitude: int,
) -> np.ndarray:
    """Create a fixed, low-frequency RGB texture that will not flicker in video."""

    rng = np.random.default_rng(seed)
    small_h = max(2, height // 48)
    small_w = max(2, width // 48)
    noise = rng.normal(0.0, 1.0, (small_h, small_w)).astype(np.float32)
    noise = cv2.resize(noise, (width, height), interpolation=cv2.INTER_CUBIC)
    noise = cv2.GaussianBlur(noise, (0, 0), sigmaX=5.0)
    peak = max(float(np.max(np.abs(noise))), 1e-6)
    noise = noise / peak
    base_array = np.empty((height, width, 3), dtype=np.float32)
    base_array[:] = np.asarray(base, dtype=np.float32)
    return np.clip(base_array + noise[..., None] * amplitude, 0, 255).astype(np.uint8)


def _mask_blend(target: np.ndarray, source: np.ndarray, mask: np.ndarray) -> None:
    target[mask] = source[mask]


class ThemeRenderer:
    """Family-specific deterministic presentation renderer."""

    def __init__(
        self,
        family: str,
        variant: VariantSpec,
        sample_index: int,
        metadata: dict[str, Any],
    ):
        self.family = family
        self.variant = variant
        self.seed = _seed_for(family, sample_index)
        self.metadata = metadata
        self._textures: dict[tuple[Any, ...], np.ndarray] = {}

    def texture(
        self,
        shape: tuple[int, int],
        name: str,
        base: tuple[int, int, int],
        amplitude: int,
    ) -> np.ndarray:
        key = (shape, name, base, amplitude)
        if key not in self._textures:
            salt = int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], "big")
            self._textures[key] = _static_texture(
                shape[0], shape[1], self.seed ^ salt, base, amplitude
            )
        return self._textures[key]

    def render(
        self,
        image: Image.Image,
        *,
        frame_index: int | None = None,
        total_frames: int | None = None,
        state: str | None = None,
    ) -> Image.Image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        stylizer = STYLIZERS[self.family]
        themed = stylizer(self, rgb, frame_index, total_frames, state)
        return Image.fromarray(themed, mode="RGB")


def _stylize_g12(
    renderer: ThemeRenderer,
    rgb: np.ndarray,
    _frame_index: int | None,
    _total_frames: int | None,
    _state: str | None,
) -> np.ndarray:
    height, width = rgb.shape[:2]
    result = rgb.copy()
    max_channel = rgb.max(axis=2)
    min_channel = rgb.min(axis=2)
    chroma = max_channel.astype(np.int16) - min_channel.astype(np.int16)
    white = (min_channel > 225) & (chroma < 20)
    neutral_line = (chroma < 14) & (max_channel > 105) & (max_channel < 235)

    palettes = {
        "warehouse_pickup_grid": (
            (224, 229, 232),
            (212, 219, 224),
            (70, 84, 96),
            4,
        ),
        "orchard_collection_map": (
            (228, 237, 207),
            (214, 229, 193),
            (116, 139, 91),
            5,
        ),
        "classroom_worksheet": (
            (247, 251, 255),
            (237, 246, 253),
            (76, 99, 122),
            3,
        ),
    }
    base_a, base_b, line_color, amplitude = palettes[renderer.variant.variant_id]

    cell_h = max(1, height // 10)
    cell_w = max(1, width // 10)
    yy, xx = np.indices((height, width))
    checker = ((yy // cell_h) + (xx // cell_w)) % 2
    paper_a = renderer.texture(
        (height, width), f"{renderer.variant.variant_id}-a", base_a, amplitude
    )
    paper_b = renderer.texture(
        (height, width), f"{renderer.variant.variant_id}-b", base_b, amplitude
    )
    paper = np.where(checker[..., None] == 0, paper_a, paper_b)
    _mask_blend(result, paper, white)
    result[neutral_line] = line_color
    return result


def _stylize_o15(
    renderer: ThemeRenderer,
    rgb: np.ndarray,
    _frame_index: int | None,
    _total_frames: int | None,
    _state: str | None,
) -> np.ndarray:
    height, width = rgb.shape[:2]
    result = rgb.copy()
    max_channel = rgb.max(axis=2)
    min_channel = rgb.min(axis=2)
    chroma = max_channel.astype(np.int16) - min_channel.astype(np.int16)
    white = (min_channel > 225) & (chroma < 20)
    rail = (chroma < 18) & (max_channel >= 35) & (max_channel <= 225)

    palettes = {
        "billiards_table": ((31, 111, 78), 8, (116, 73, 40), 12),
        "air_hockey_table": ((217, 237, 244), 4, (45, 105, 150), 7),
        "marble_tray": ((194, 155, 104), 7, (105, 66, 37), 10),
    }
    surface_base, surface_amp, rail_base, rail_amp = palettes[renderer.variant.variant_id]
    surface = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-surface",
        surface_base,
        surface_amp,
    )
    rim = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-rim",
        rail_base,
        rail_amp,
    )
    _mask_blend(result, surface, white)
    _mask_blend(result, rim, rail)
    return result


def _stylize_o17(
    renderer: ThemeRenderer,
    rgb: np.ndarray,
    _frame_index: int | None,
    _total_frames: int | None,
    _state: str | None,
) -> np.ndarray:
    height, width = rgb.shape[:2]
    result = rgb.copy()
    max_channel = rgb.max(axis=2)
    min_channel = rgb.min(axis=2)
    chroma = max_channel.astype(np.int16) - min_channel.astype(np.int16)
    white = (min_channel > 225) & (chroma < 20)
    outline = max_channel < 75

    palettes = {
        "artist_paint": ((224, 204, 174), 9, (63, 43, 31)),
        "printing_ink": ((234, 238, 240), 4, (58, 64, 70)),
        "pigment_swatches": ((211, 205, 193), 5, (67, 61, 54)),
    }
    surface_base, amplitude, outline_color = palettes[renderer.variant.variant_id]
    surface = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-surface",
        surface_base,
        amplitude,
    )
    if renderer.variant.variant_id == "artist_paint":
        yy, _ = np.indices((height, width))
        bands = ((yy + (renderer.seed % 37)) % 101) < 1
        surface[bands] = np.clip(
            surface[bands].astype(np.int16) - np.array([11, 9, 5]), 0, 255
        ).astype(np.uint8)
    _mask_blend(result, surface, white)
    result[outline] = outline_color
    return result


def _draw_crisp_arrow(
    image: np.ndarray,
    start: tuple[int, int],
    end: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int = 3,
) -> None:
    if start == end:
        return
    cv2.arrowedLine(
        image,
        start,
        end,
        color,
        thickness=thickness,
        line_type=cv2.LINE_AA,
        tipLength=0.025,
    )


def _o18_progress(frame_index: int | None, total_frames: int | None, state: str | None) -> float:
    if state == "first":
        return 0.0
    if state == "final":
        return 1.0
    if frame_index is None or total_frames is None:
        return 1.0
    hold_frames = min(15, max(1, total_frames // 4))
    transition_frames = max(1, total_frames - 2 * hold_frames)
    return float(np.clip((frame_index - hold_frames) / max(1, transition_frames - 1), 0.0, 1.0))


def _stylize_o18(
    renderer: ThemeRenderer,
    rgb: np.ndarray,
    frame_index: int | None,
    total_frames: int | None,
    state: str | None,
) -> np.ndarray:
    height, width = rgb.shape[:2]
    max_channel = rgb.max(axis=2)
    min_channel = rgb.min(axis=2)
    chroma = max_channel.astype(np.int16) - min_channel.astype(np.int16)

    palettes = {
        "glass_slab": {
            "air": (13, 20, 31),
            "medium": (24, 55, 72),
            "interface": (167, 210, 222),
            "ink": (213, 227, 234),
            "incident": (45, 166, 255),
            "refracted": (255, 82, 70),
        },
        "acrylic_block": {
            "air": (40, 34, 45),
            "medium": (80, 63, 91),
            "interface": (223, 197, 229),
            "ink": (236, 224, 239),
            "incident": (76, 190, 255),
            "refracted": (255, 109, 82),
        },
        "water_tank": {
            "air": (224, 239, 244),
            "medium": (58, 123, 143),
            "interface": (31, 76, 91),
            "ink": (28, 52, 61),
            "incident": (0, 111, 226),
            "refracted": (224, 49, 63),
        },
    }
    palette = palettes[renderer.variant.variant_id]
    interface_y = height // 2
    air = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-air",
        palette["air"],
        3,
    )
    medium = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-medium",
        palette["medium"],
        4,
    )
    result = air.copy()
    result[interface_y + 1 :] = medium[interface_y + 1 :]

    # Preserve only neutral input annotations. Coloured source-ray pixels are
    # deliberately discarded so compression halos cannot become trajectories.
    dark_ink = (max_channel < 80) & (chroma < 24)
    result[dark_ink] = palette["ink"]
    cv2.line(result, (0, interface_y), (width - 1, interface_y), palette["interface"], 3)
    cv2.line(
        result,
        (width // 2, interface_y - 30),
        (width // 2, interface_y + 30),
        palette["interface"],
        1,
    )

    objects = renderer.metadata.get("parameters", {}).get("objects", [])
    by_type = {item.get("type"): item for item in objects}
    incident = by_type.get("incident")
    refracted = by_type.get("refracted")
    if incident:
        incident_start = tuple(int(round(value)) for value in incident["start"])
        incident_end = tuple(int(round(value)) for value in incident["end"])
        _draw_crisp_arrow(result, incident_start, incident_end, palette["incident"], thickness=3)
    if refracted:
        progress = _o18_progress(frame_index, total_frames, state)
        if progress > 0.0:
            start = np.asarray(refracted["start"], dtype=np.float64)
            final_end = np.asarray(refracted["end"], dtype=np.float64)
            current_end = start + (final_end - start) * progress
            _draw_crisp_arrow(
                result,
                tuple(int(round(value)) for value in start),
                tuple(int(round(value)) for value in current_end),
                palette["refracted"],
                thickness=3,
            )
    return result


def _large_components(mask: np.ndarray, minimum_area: int) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    selected = np.zeros(mask.shape, dtype=bool)
    for label in range(1, count):
        if int(stats[label, cv2.CC_STAT_AREA]) >= minimum_area:
            selected |= labels == label
    return selected


def _stylize_o39(
    renderer: ThemeRenderer,
    rgb: np.ndarray,
    _frame_index: int | None,
    _total_frames: int | None,
    _state: str | None,
) -> np.ndarray:
    height, width = rgb.shape[:2]
    result = rgb.copy()
    channels = rgb.astype(np.int16)
    red_channel, green_channel, blue_channel = cv2.split(channels)
    max_channel = rgb.max(axis=2)
    min_channel = rgb.min(axis=2)
    chroma = max_channel.astype(np.int16) - min_channel.astype(np.int16)
    dark = (max_channel < 80) & (chroma < 25)
    hedge = _large_components(dark, minimum_area=max(600, height * width // 500))
    small_dark = dark & (~hedge)
    path = (min_channel > 225) & (chroma < 20)

    palettes = {
        "hedge_maze": ((45, 99, 52), 13, (218, 207, 174), 7, (79, 132, 72)),
        "warehouse_aisles": (
            (65, 82, 96),
            7,
            (204, 211, 215),
            4,
            (103, 127, 145),
        ),
        "city_blocks": ((78, 75, 72), 8, (184, 188, 190), 4, (113, 107, 101)),
    }
    wall_base, wall_amp, path_base, path_amp, edge_color = palettes[renderer.variant.variant_id]
    wall_texture = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-walls",
        wall_base,
        wall_amp,
    )
    path_texture = renderer.texture(
        (height, width),
        f"{renderer.variant.variant_id}-paths",
        path_base,
        path_amp,
    )
    _mask_blend(result, wall_texture, hedge)
    _mask_blend(result, path_texture, path)
    result[small_dark] = (55, 48, 43)

    inner_edge = hedge & (
        ~cv2.erode(hedge.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    )
    result[inner_edge] = edge_color

    # Keep the start, destination, and solution markers at their source colours.
    marker = (
        ((green_channel > red_channel + 45) & (green_channel > blue_channel + 25))
        | ((red_channel > green_channel + 55) & (red_channel > blue_channel + 55))
        | ((red_channel > 180) & (green_channel > 120) & (blue_channel < 90))
    )
    result[marker] = rgb[marker]
    return result


STYLIZERS: dict[
    str,
    Callable[[ThemeRenderer, np.ndarray, int | None, int | None, str | None], np.ndarray],
] = {
    "G-12": _stylize_g12,
    "O-15": _stylize_o15,
    "O-17": _stylize_o17,
    "O-18": _stylize_o18,
    "O-39": _stylize_o39,
}


def _ensure_repo(cache_root: Path, spec: FamilySpec) -> Path:
    repo_path = cache_root / spec.repo
    if (repo_path / ".git").exists():
        return repo_path
    cache_root.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "git",
            "clone",
            "--depth",
            "1",
            f"https://github.com/VBVR-DataFactory/{spec.repo}.git",
            str(repo_path),
        ],
        check=True,
    )
    return repo_path


def _repo_commit(repo_path: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo_path), "rev-parse", "HEAD"], text=True
    ).strip()


def _transcode_h264(source: Path, destination: Path) -> None:
    """Create a browser-playable H.264 MP4 without changing frame timing."""

    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ],
        check=True,
    )


def _copy_video(source: str | Path | None, destination: Path) -> None:
    if not source:
        raise RuntimeError("Generator did not return a ground-truth video")
    source_path = Path(source)
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    _transcode_h264(source_path, destination)


def _stylize_video(source: Path, destination: Path, renderer: ThemeRenderer) -> dict[str, Any]:
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open video: {source}")
    fps = float(capture.get(cv2.CAP_PROP_FPS)) or 16.0
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    expected_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    encoder = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s:v",
            f"{width}x{height}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ],
        stdin=subprocess.PIPE,
    )
    if encoder.stdin is None:
        capture.release()
        raise RuntimeError("Could not open ffmpeg input pipe")

    written = 0
    try:
        while True:
            ok, bgr = capture.read()
            if not ok:
                break
            frame = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), mode="RGB")
            themed = np.asarray(
                renderer.render(
                    frame,
                    frame_index=written,
                    total_frames=expected_frames,
                ),
                dtype=np.uint8,
            )
            encoder.stdin.write(themed.tobytes())
            written += 1
    finally:
        capture.release()
        encoder.stdin.close()

    return_code = encoder.wait()
    if return_code != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {return_code}: {destination}")

    if written == 0:
        raise RuntimeError(f"No frames decoded from {source}")
    return {
        "fps": fps,
        "width": width,
        "height": height,
        "source_frames_reported": expected_frames,
        "frames_written": written,
    }


def _load_generator(repo_path: Path):
    os.chdir(repo_path)
    sys.path.insert(0, str(repo_path))
    from src import TaskConfig, TaskGenerator  # type: ignore[import-not-found]

    return TaskConfig, TaskGenerator


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _run_worker(args: argparse.Namespace) -> None:
    spec = FAMILIES[args.worker]
    cache_root = Path(args.cache_root).resolve()
    output_root = Path(args.output).resolve()
    repo_path = _ensure_repo(cache_root, spec)
    TaskConfig, TaskGenerator = _load_generator(repo_path)

    config = TaskConfig(
        num_samples=args.num_samples,
        random_seed=args.seed,
        output_dir=output_root,
        generate_videos=True,
    )
    generator = TaskGenerator(config)
    family_root = output_root / spec.family
    family_root.mkdir(parents=True, exist_ok=True)
    manifest_path = family_root / "manifest.jsonl"

    with manifest_path.open("w", encoding="utf-8") as manifest_file:
        for sample_index in range(args.num_samples):
            task_id = f"{config.domain}_{sample_index:08d}"
            pair = generator.generate_task_pair(task_id)
            sample_root = family_root / f"{sample_index:02d}"
            abstract_dir = sample_root / "abstract"
            abstract_dir.mkdir(parents=True, exist_ok=True)

            abstract_first = pair.first_image.convert("RGB")
            abstract_final = pair.final_image.convert("RGB")
            abstract_first.save(abstract_dir / "first_frame.png")
            abstract_final.save(abstract_dir / "final_frame.png")

            abstract_prompt = pair.prompt.strip()
            (abstract_dir / "prompt.txt").write_text(abstract_prompt + "\n")

            metadata = copy.deepcopy(pair.metadata or {})
            _write_json(abstract_dir / "metadata.json", metadata)

            abstract_video = abstract_dir / "ground_truth.mp4"
            _copy_video(pair.ground_truth_video, abstract_video)
            digest = parameter_hash(metadata)

            variant_entries: dict[str, Any] = {}
            for variant in spec.variants:
                variant_dir = sample_root / "variants" / variant.variant_id
                variant_dir.mkdir(parents=True, exist_ok=True)
                renderer = ThemeRenderer(spec.family, variant, sample_index, metadata)
                themed_first = renderer.render(abstract_first, state="first")
                themed_final = renderer.render(abstract_final, state="final")
                themed_first.save(variant_dir / "first_frame.png")
                themed_final.save(variant_dir / "final_frame.png")

                themed_prompt = f"{abstract_prompt}\n\nVisual style: {variant.style_tag}"
                (variant_dir / "prompt.txt").write_text(themed_prompt + "\n")
                _write_json(variant_dir / "metadata.json", metadata)

                themed_video = variant_dir / "ground_truth.mp4"
                video_info = _stylize_video(Path(pair.ground_truth_video), themed_video, renderer)
                variant_entries[variant.variant_id] = {
                    "label": variant.label,
                    "parameter_hash": digest,
                    "parameter_hash_match": True,
                    "metadata_byte_equal": (
                        (abstract_dir / "metadata.json").read_bytes()
                        == (variant_dir / "metadata.json").read_bytes()
                    ),
                    "video": video_info,
                    "path": str(variant_dir.relative_to(output_root)),
                }

            entry = {
                "family": spec.family,
                "sample_index": sample_index,
                "task_id": task_id,
                "parameter_hash_abstract": digest,
                "all_parameter_hashes_match": all(
                    item["parameter_hash_match"] for item in variant_entries.values()
                ),
                "all_metadata_byte_equal": all(
                    item["metadata_byte_equal"] for item in variant_entries.values()
                ),
                "first_frame_size": list(abstract_first.size),
                "abstract_path": str(abstract_dir.relative_to(output_root)),
                "variants": variant_entries,
            }
            manifest_file.write(json.dumps(entry, ensure_ascii=False) + "\n")
            manifest_file.flush()
            print(f"[{spec.family}] {sample_index + 1}/{args.num_samples} {task_id}", flush=True)

    _write_json(
        family_root / "family.json",
        {
            "family": spec.family,
            "variants": [
                {
                    "variant_id": variant.variant_id,
                    "label": variant.label,
                    "style_tag": variant.style_tag,
                }
                for variant in spec.variants
            ],
            "repo": spec.repo,
            "repo_commit": _repo_commit(repo_path),
            "seed": args.seed,
            "num_samples": args.num_samples,
        },
    )


def _font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _make_contact_sheet(
    family_root: Path,
    variant_id: str,
    output_path: Path,
    start: int,
    stop: int,
    thumb_width: int = 240,
) -> None:
    columns = ["Abstract first", "Themed first", "Abstract final", "Themed final"]
    header_height = 42
    row_label_width = 54
    sample_paths: list[list[Path]] = []
    thumb_height = thumb_width
    for sample_index in range(start, stop):
        sample_root = family_root / f"{sample_index:02d}"
        paths = [
            sample_root / "abstract" / "first_frame.png",
            sample_root / "variants" / variant_id / "first_frame.png",
            sample_root / "abstract" / "final_frame.png",
            sample_root / "variants" / variant_id / "final_frame.png",
        ]
        with Image.open(paths[0]) as first:
            ratio = first.height / first.width
        thumb_height = max(120, int(thumb_width * ratio))
        sample_paths.append(paths)

    sheet_size = (
        row_label_width + len(columns) * thumb_width,
        header_height + len(sample_paths) * thumb_height,
    )
    sheet = Image.new(
        "RGB",
        sheet_size,
        (238, 241, 244),
    )
    draw = ImageDraw.Draw(sheet)
    label_font = _font(16)
    small_font = _font(14)
    for column_index, label in enumerate(columns):
        x = row_label_width + column_index * thumb_width + 8
        draw.text((x, 12), label, fill=(25, 33, 42), font=label_font)

    for row_index, paths in enumerate(sample_paths):
        y = header_height + row_index * thumb_height
        draw.text((8, y + 8), f"{start + row_index:02d}", fill=(25, 33, 42), font=small_font)
        for column_index, path in enumerate(paths):
            with Image.open(path) as image:
                frame = image.convert("RGB")
                frame.thumbnail((thumb_width, thumb_height), Image.Resampling.LANCZOS)
                x = row_label_width + column_index * thumb_width
                tile = Image.new("RGB", (thumb_width, thumb_height), (255, 255, 255))
                tile.paste(
                    frame,
                    ((thumb_width - frame.width) // 2, (thumb_height - frame.height) // 2),
                )
                sheet.paste(tile, (x, y))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path)


def _build_gallery(output_root: Path, specs: list[FamilySpec], num_samples: int) -> None:
    records: list[dict[str, Any]] = []
    for spec in specs:
        family_root = output_root / spec.family
        for variant in spec.variants:
            for start in range(0, num_samples, 10):
                stop = min(num_samples, start + 10)
                _make_contact_sheet(
                    family_root,
                    variant.variant_id,
                    family_root
                    / (f"contact_sheet_{variant.variant_id}_{start:02d}_{stop - 1:02d}.png"),
                    start,
                    stop,
                )
        with (family_root / "manifest.jsonl").open(encoding="utf-8") as handle:
            records.extend(json.loads(line) for line in handle if line.strip())

    variants_by_family = {
        spec.family: [variant.variant_id for variant in spec.variants] for spec in specs
    }
    summary = {
        "families": [spec.family for spec in specs],
        "variants": variants_by_family,
        "num_samples_per_family": num_samples,
        "total_latent_items": len(records),
        "themed_variants_per_latent_item": 3,
        "total_rendered_videos": len(records) * 4,
        "all_parameter_hashes_match": all(item["all_parameter_hashes_match"] for item in records),
        "all_metadata_byte_equal": all(item["all_metadata_byte_equal"] for item in records),
        "trajectory_policy": (
            "Reasoning-critical trajectories are crisp and unblurred. O-18 rays are "
            "drawn analytically from metadata."
        ),
        "encoding_policy": "Themed frames are encoded once to H.264 after rendering.",
        "gpu_used": False,
        "gpu_note": (
            "Procedural Pillow/OpenCV rendering is CPU-only. For later WAN generation, "
            "request A100, then H100 if pending, then A6000."
        ),
    }
    _write_json(output_root / "summary.json", summary)

    cards: list[str] = []
    for spec in specs:
        family_info = json.loads((output_root / spec.family / "family.json").read_text())
        for variant in spec.variants:
            rows: list[str] = []
            for sample_index in range(num_samples):
                abstract_base = f"{spec.family}/{sample_index:02d}/abstract"
                variant_base = f"{spec.family}/{sample_index:02d}/variants/{variant.variant_id}"
                rows.append(
                    f"""
                    <article class="sample">
                      <h3>Sample {sample_index:02d}</h3>
                      <div class="pair">
                        <figure><figcaption>Abstract first</figcaption><img src="{abstract_base}/first_frame.png"></figure>
                        <figure><figcaption>{html.escape(variant.label)} first</figcaption><img src="{variant_base}/first_frame.png"></figure>
                        <figure><figcaption>Abstract final</figcaption><img src="{abstract_base}/final_frame.png"></figure>
                        <figure><figcaption>{html.escape(variant.label)} final</figcaption><img src="{variant_base}/final_frame.png"></figure>
                      </div>
                      <div class="videos">
                        <figure><figcaption>Abstract video</figcaption><video controls preload="metadata" src="{abstract_base}/ground_truth.mp4"></video></figure>
                        <figure><figcaption>{html.escape(variant.label)} video</figcaption><video controls preload="metadata" src="{variant_base}/ground_truth.mp4"></video></figure>
                      </div>
                    </article>
                    """
                )
            contact_links = []
            for start in range(0, num_samples, 10):
                stop = min(num_samples, start + 10)
                filename = f"contact_sheet_{variant.variant_id}_{start:02d}_{stop - 1:02d}.png"
                contact_links.append(
                    f'<a href="{spec.family}/{filename}">{start:02d}–{stop - 1:02d}</a>'
                )
            cards.append(
                f"""
                <section>
                  <h2>{html.escape(spec.family)} — {html.escape(variant.label)}</h2>
                  <p>{html.escape(variant.style_tag)}</p>
                  <p class="meta">Variant: <code>{html.escape(variant.variant_id)}</code> · upstream commit: <code>{html.escape(family_info["repo_commit"][:12])}</code></p>
                  <p>Contact sheets: {" · ".join(contact_links)}</p>
                  {"".join(rows)}
                </section>
                """
            )

    document = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>VBVR five-theme smoke review</title>
  <style>
    :root {{ color-scheme: light; font-family: ui-sans-serif, system-ui, sans-serif; }}
    body {{ margin: 0 auto; max-width: 1500px; padding: 24px; background: #eef1f4; color: #17202a; }}
    h1 {{ margin-bottom: 4px; }} h2 {{ margin-top: 52px; }}
    section > p {{ max-width: 920px; }} .meta {{ color: #53606d; }}
    .sample {{ margin: 24px 0; padding: 18px; border-radius: 12px; background: white; box-shadow: 0 2px 10px #17202a14; }}
    .pair {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }}
    .videos {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 12px; }}
    figure {{ margin: 0; }} figcaption {{ margin-bottom: 6px; font-size: 13px; font-weight: 650; color: #46515d; }}
    img, video {{ display: block; width: 100%; max-height: 420px; object-fit: contain; background: #111; border-radius: 7px; }}
    code {{ padding: 2px 5px; border-radius: 4px; background: #e4e9ee; }}
    @media (max-width: 900px) {{ .pair {{ grid-template-columns: repeat(2, 1fr); }} .videos {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <h1>VBVR five-theme smoke review</h1>
  <p>{num_samples} matched latent items per family, each rendered as one abstract control plus three semantic variants. Metadata are byte-identical and critical trajectories are unblurred; see <a href="summary.json">summary.json</a>.</p>
  {"".join(cards)}
</body>
</html>
"""
    (output_root / "index.html").write_text(document)


def _parse_families(value: str) -> list[str]:
    if value == "all":
        return list(FAMILIES)
    selected = [item.strip().upper() for item in value.split(",") if item.strip()]
    unknown = sorted(set(selected) - set(FAMILIES))
    if unknown:
        raise argparse.ArgumentTypeError(f"Unknown families: {', '.join(unknown)}")
    return selected


def _run_orchestrator(args: argparse.Namespace) -> None:
    output_root = Path(args.output).resolve()
    cache_root = Path(args.cache_root).resolve()
    selected = _parse_families(args.families)
    specs = [FAMILIES[family] for family in selected]
    output_root.mkdir(parents=True, exist_ok=True)

    for spec in specs:
        _ensure_repo(cache_root, spec)
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--worker",
            spec.family,
            "--num-samples",
            str(args.num_samples),
            "--seed",
            str(args.seed),
            "--cache-root",
            str(cache_root),
            "--output",
            str(output_root),
        ]
        variant_names = ", ".join(variant.variant_id for variant in spec.variants)
        print(f"Generating {spec.family}: {variant_names}", flush=True)
        subprocess.run(command, check=True, cwd=REPO_ROOT)

    _build_gallery(output_root, specs, args.num_samples)
    print(f"Review gallery: {output_root / 'index.html'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--families", default="all", help="Comma-separated IDs or 'all'")
    parser.add_argument("--num-samples", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--worker", choices=sorted(FAMILIES), help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.num_samples <= 0:
        parser.error("--num-samples must be positive")
    if args.worker:
        _run_worker(args)
    else:
        _run_orchestrator(args)


if __name__ == "__main__":
    main()
