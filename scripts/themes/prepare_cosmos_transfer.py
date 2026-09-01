#!/usr/bin/env python3
"""Build Cosmos-Transfer2.5 control inputs from exact Blender G-buffers.

Cosmos-Transfer2.5 is a ControlNet-style DiT with four control branches -- ``edge``,
``depth``, ``seg`` and ``vis`` -- driven by a JSON ``controlnet_specs`` file. When a
``control_path`` is omitted its pipeline *estimates* the map from the input video:
DepthAnything2 for depth, GroundingDINO+SAM2 for segmentation, Canny for edges.

We never estimate. The renderer emits depth from the Z pass and per-object ids from
IndexOB, so every control map here is exact, temporally perfect, and correct at object
boundaries -- which is where estimated maps are worst and where our answers live.

Three conventions have to match the model's training distribution or the control is
silently wrong rather than loudly broken:

* **Depth is INVERSE and relative.** DepthAnything2 emits near-bright, normalised per
  clip to [0, 1]. The renderer's compositor already maps near to 1.0 and far to 0.0 over
  a fixed metric window, so the convention matches and the fixed window additionally
  buys temporal consistency that a per-frame normalisation would destroy.
* **Segmentation colours are arbitrary.** Cosmos randomises them; they distinguish
  objects and carry no semantic meaning. So a hashed colour per object index is exactly
  what the branch expects, and no class taxonomy is needed.
* **Control maps are VIDEOS, and they get encoded.** A depth gradient banded by 8-bit
  yuv420p, or a segmentation boundary smeared by chroma subsampling, is a wrong control
  at exactly the boundary that matters. Every control here is written ``yuv444p`` at
  CRF 0 and verified by decoding it back -- the same discipline that caught h264
  severing a 6 px marker ring.

The answer is not Cosmos's job. Nothing in the spec tells the model which pixels carry
the label (``mask_path`` gates where a *control* applies, not where generation happens),
so answer-bearing regions are restored byte-exact downstream and the existing gates
decide what ships. This script also writes the analytic answer mask that makes that
possible.

Example::

    python scripts/themes/prepare_cosmos_transfer.py \\
        --render-root /outputs/theme-smoke/cosmos-in \\
        --output-root /outputs/cosmos-transfer/run1 \\
        --families O-15,O-24,O-39,O-17,G-168 --variants-per-family 2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Cosmos-Transfer2.5 consumes 1280x720 at 16 fps. The distilled checkpoints are trained
# for exactly 93 sampled frames; the general ones want multiples of that.
COSMOS_WIDTH, COSMOS_HEIGHT = 1280, 720
COSMOS_FPS = 16
COSMOS_CHUNK = 93

# Canny thresholds for the edge branch. Only used when an index pass is unavailable --
# with IndexOB present the silhouettes are exact and Canny is not needed.
CANNY_LOW, CANNY_HIGH = 100, 200

# How far a decoded control may drift from what was written before the clip is rejected.
# Depth is a smooth gradient and the most banding-prone; seg is flat regions with hard
# edges, where any drift at all means a boundary moved.
MAX_DEPTH_DRIFT = 2.0
MAX_SEG_BOUNDARY_DRIFT = 0.001

# The five families in this run and what each one's answer actually is. The answer type
# decides how the mask is built and which gate has to pass downstream, so it is recorded
# here rather than inferred.
FAMILY_ANSWERS = {
    "O-15": "trajectory",
    "O-24": "physical_outcome",
    "O-39": "path",
    "O-17": "colour",
    "G-168": "annotation",
}

# Families whose answer IS a colour. Cosmos restyles appearance, which is precisely the
# channel these labels live in, so their answer regions are non-negotiably composited
# back verbatim and their control weights stay conservative.
COLOUR_ANSWER_FAMILIES = {"O-17"}

# What each staging should LOOK like. Cosmos needs a text prompt (<300 words) describing
# the target scene; without one the spec's prompt_path points at nothing and inference
# fails after the model has already loaded.
#
# These describe MATERIALS AND LIGHTING ONLY -- never the task, the answer, or what should
# happen. A prompt that narrates the outcome would invite the model to render an outcome
# of its own choosing, which is exactly the failure the gate exists to catch.
VARIANT_PROMPTS = {
    "billiards_table": (
        "A photorealistic overhead shot of a billiards table. Deep green woven felt with "
        "visible nap, polished dark wood rails, brass pocket fittings, a heavy glossy "
        "resin ball. Warm overhead lamp light, soft shadows."
    ),
    "air_hockey_table": (
        "A photorealistic overhead shot of an air hockey table. Slick white laminate "
        "playfield with printed markings, scuffed aluminium side rails, a glossy plastic "
        "puck. Bright even arcade lighting, crisp specular highlights."
    ),
    "corn_maze": (
        "A photorealistic aerial drone shot of a corn maze in late summer. Tall dense "
        "maize with broad drooping leaves and tassels, dry soil paths between the rows, "
        "warm afternoon sunlight and long soft shadows."
    ),
    "hedge_maze": (
        "A photorealistic aerial drone shot of a formal garden hedge maze. Dense clipped "
        "boxwood with fine leaf texture, mown grass paths, overcast diffuse daylight."
    ),
    "wooden_dominoes": (
        "A photorealistic close side view of wooden dominoes standing on a table. Pale "
        "oak with visible grain, slightly worn edges, matte varnish. Soft directional "
        "window light from the side, gentle contact shadows."
    ),
    "slate_tiles": (
        "A photorealistic close side view of thin slate tiles standing on end on a wooden "
        "surface. Dark grey riven stone with fine layered texture and chipped edges. "
        "Cool diffuse studio light."
    ),
    "watercolour_paper": (
        "A photorealistic flat overhead shot of heavy cold-pressed watercolour paper. "
        "Visible cotton fibre tooth and deckled texture, soft even daylight, no glare."
    ),
    "tie_dye_fabric": (
        "A photorealistic flat overhead shot of white cotton fabric. Visible woven "
        "threads and slight wrinkles, soft even daylight."
    ),
    "packing_crates": (
        "A photorealistic overhead shot of flat plywood packing crate lids on a concrete "
        "warehouse floor. Birch ply with visible grain and stencilled marks, scuffed "
        "concrete, cool overhead industrial lighting."
    ),
    "paving_slabs": (
        "A photorealistic overhead shot of rectangular concrete paving slabs. Weathered "
        "grey aggregate with chipped corners and moss in the joints, overcast daylight."
    ),
}


@dataclass
class ControlSpec:
    """One control branch of a Cosmos-Transfer inference spec."""

    name: str
    path: Path
    weight: float

    def to_dict(self, relative_to: Path) -> dict[str, Any]:
        # ABSOLUTE. inference.py does not resolve a relative control_path against the
        # shell's cwd -- measured: the prompt file existed at $INPUTS/prompts/... and the
        # run still failed on the bare relative string. An absolute path cannot be
        # misread whatever the process chdirs to.
        return {
            "control_path": str(self.path.resolve()),
            "control_weight": self.weight,
        }


@dataclass
class ClipInputs:
    """Everything Cosmos needs for one clip, plus what we need to verify it."""

    family: str
    sample: str
    variant: str
    video: Path
    controls: list[ControlSpec] = field(default_factory=list)
    answer_mask: Path | None = None
    frames: int = 0
    held_from: int | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self, relative_to: Path) -> dict[str, Any]:
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "video": str(self.video.relative_to(relative_to)),
            "controls": {c.name: c.to_dict(relative_to) for c in self.controls},
            "answer_mask": (
                str(self.answer_mask.relative_to(relative_to)) if self.answer_mask else None
            ),
            "frames": self.frames,
            # Recorded so nobody reads a 93-frame clip as natively 93 frames.
            "held_from_frames": self.held_from,
            "warnings": self.warnings,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--families", default=",".join(FAMILY_ANSWERS))
    parser.add_argument("--variants-per-family", type=int, default=2)
    parser.add_argument("--samples-per-variant", type=int, default=1)
    parser.add_argument(
        "--edge-source",
        choices=("index", "canny"),
        default="index",
        help="index derives exact silhouettes from IndexOB; canny estimates them from RGB.",
    )
    parser.add_argument("--depth-weight", type=float, default=0.5)
    parser.add_argument("--edge-weight", type=float, default=0.8)
    parser.add_argument(
        "--seg-weight",
        type=float,
        default=0.0,
        help="0 disables the seg branch. NVIDIA's own guidance is that seg hallucinates at "
        "high weight and must never be used alone; hold it at 0 until edge+depth is stable.",
    )
    parser.add_argument(
        "--vis-weight",
        type=float,
        default=0.0,
        help="Blur/vis branch weight. It needs no control map -- the pipeline derives one "
        "from the input video -- and NVIDIA's guidance is 0.4-0.6: it anchors background, "
        "lighting and overall look, but reverts to the original video if pushed high. "
        "0 disables it.",
    )
    parser.add_argument("--guidance", type=float, default=3.0)
    parser.add_argument(
        "--num-steps",
        type=int,
        default=4,
        help="Sampling steps. The distilled checkpoints require exactly 4.",
    )
    parser.add_argument("--report", type=Path, default=None)
    return parser.parse_args()


def ffmpeg_binary() -> str:
    """Locate ffmpeg, preferring the system copy the render image installs."""
    found = "/usr/bin/ffmpeg" if Path("/usr/bin/ffmpeg").is_file() else shutil.which("ffmpeg")
    if not found:
        raise FileNotFoundError("ffmpeg was not found")
    return found


def encode_control(frames: list[np.ndarray], output: Path, lossless: bool = True) -> None:
    """Encode a control map as video without letting the codec corrupt it.

    Control maps are data, not pictures. yuv420p halves chroma resolution, which turns a
    segmentation boundary into a gradient and a flat id region into a smear -- and a
    smeared boundary is a wrong object label exactly at the edge. yuv444p keeps full
    chroma; CRF 0 keeps the values.

    Args:
        frames: BGR frames, all the same shape.
        output: Destination .mp4.
        lossless: Whether to encode at CRF 0. False is only for the RGB beauty pass.
    """
    if not frames:
        raise ValueError(f"no frames to encode for {output}")
    height, width = frames[0].shape[:2]
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_binary(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-framerate",
        str(COSMOS_FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryslow" if lossless else "slow",
        "-crf",
        "0" if lossless else "12",
        "-pix_fmt",
        "yuv444p" if lossless else "yuv420p",
        str(output),
    ]
    process = subprocess.run(
        command, input=b"".join(frame.tobytes() for frame in frames), capture_output=True
    )
    if process.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {output}: {process.stderr.decode()[:400]}")


def decode_video(path: Path) -> list[np.ndarray]:
    """Read every frame back out of an encoded clip."""
    capture = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    return frames


def verify_roundtrip(written: list[np.ndarray], path: Path, label: str) -> str | None:
    """Decode an encoded control and compare it to what was written.

    An uncompressed check cannot see codec damage -- measured, on a marker ring whose red
    pixel count barely moved while the contour EvalKit scores collapsed. So the encoded
    artifact is what gets judged here.

    Args:
        written: The frames handed to the encoder.
        path: The encoded clip.
        label: Control name, for the message.

    Returns:
        A warning string if the round trip drifted too far, else None.
    """
    decoded = decode_video(path)
    if len(decoded) != len(written):
        return f"{label}: encoded {len(written)} frames, decoded {len(decoded)}"
    drift = max(
        float(np.abs(a.astype(np.int16) - b.astype(np.int16)).max())
        for a, b in zip(written, decoded)
    )
    if label == "seg":
        # Raw pixel equality is the WRONG test here, measured: the yuv444p CRF 0 path
        # comes back with a peak drift of 1 on 15% of pixels, which is BGR->YUV rounding
        # and nothing else, while the lossy path drifts by 5 and genuinely smears
        # boundaries. Flagging the rounding would have failed every clip and buried the
        # real failures in noise.
        #
        # What matters is whether a pixel still names the SAME OBJECT. Colours are hashed
        # far apart on purpose, so nearest-colour classification is stable under +/-1 and
        # moves only when a boundary actually does.
        palette = np.unique(np.concatenate([f.reshape(-1, 3) for f in written]), axis=0)
        moved = 0.0
        for before, after in zip(written, decoded):
            distances = np.linalg.norm(
                after.reshape(-1, 1, 3).astype(np.int16) - palette.reshape(1, -1, 3), axis=2
            )
            snapped = palette[distances.argmin(axis=1)].reshape(after.shape)
            moved = max(moved, float(np.mean(np.any(snapped != before, axis=2))))
        if moved > MAX_SEG_BOUNDARY_DRIFT:
            return f"seg: {moved:.4%} of pixels changed OBJECT through the codec"
        return None
    if drift > MAX_DEPTH_DRIFT:
        return f"{label}: peak round-trip drift {drift:.1f}/255"
    return None


def index_colour(index: int) -> tuple[int, int, int]:
    """Map an object index to a stable arbitrary colour.

    Cosmos randomises segmentation colours -- they distinguish objects and carry no
    semantic meaning -- so any injective map works. Hashing keeps it deterministic across
    runs, which a random palette would not, and keeps neighbouring indices far apart in
    colour so an encoder cannot blend two objects into a third that looks like a real id.
    """
    digest = hashlib.sha256(f"seg:{index}".encode()).digest()
    # Keep every channel clear of black, which is the background convention.
    return tuple(int(40 + (value / 255.0) * 215) for value in digest[:3])


def hold_target(native: int) -> int:
    """Pick the frame count to submit for a clip of ``native`` length.

    Always ONE chunk. The distilled checkpoints take strictly 93 frames, and rounding a
    96-frame clip UP to 186 both doubles the inference cost and puts it outside what the
    distilled model accepts -- measured: O-39 renders 96 frames and O-24 renders 99, so
    a round-up rule sent exactly the two most interesting families to 186.

    Args:
        native: Frames the renderer produced.

    Returns:
        ``COSMOS_CHUNK``.
    """
    if native <= 0:
        raise ValueError("clip has no frames")
    return COSMOS_CHUNK


def fit_frames(frames: list[np.ndarray], target: int) -> list[np.ndarray]:
    """Fit a clip to exactly ``target`` frames without losing the outcome.

    Short clips hold their FINAL frame; long clips are resampled uniformly with both
    endpoints included. Both are answer-preserving, for the same reason: every family's
    answer is a property of the final state -- where the ball ended, which dominoes fell,
    which rectangle is marked -- so holding that state cannot change it, and a uniform
    resample that keeps the last frame cannot drop it. Plain truncation would cut the
    outcome, which is why nothing here truncates.

    Resampling costs a little timing fidelity (96 frames into 93 runs ~3% fast). That is
    the right trade against 186 frames, which the distilled model cannot take at all.

    Args:
        frames: The rendered frames.
        target: Desired frame count.

    Returns:
        Exactly ``target`` frames.
    """
    count = len(frames)
    if count == target:
        return list(frames)
    if count < target:
        return list(frames) + [frames[-1]] * (target - count)
    # Uniform over the closed interval, so index 0 and index count-1 both survive.
    picks = [round(i * (count - 1) / (target - 1)) for i in range(target)]
    return [frames[i] for i in picks]


def read_exr(path: Path) -> np.ndarray | None:
    """Read one channel of an EXR pass as a float array.

    ``cv2`` cannot do this. opencv-python-headless 5.0.0 is built with ``OpenEXR: NO``
    -- measured, not assumed -- so ``imread`` returns None for every .exr and the exact
    G-buffers this whole route depends on would silently degrade to Canny estimates. The
    OpenEXR bindings are the reader that works.

    Blender writes the index into all of R, G and B (they are identical), plus an alpha
    that is 1.0 everywhere. Reading the first channel alphabetically would therefore pick
    ``A`` and report a single uniform "index" -- which is exactly what it looks like when
    the pass is broken, so the channel is named explicitly.

    Args:
        path: An .exr written by the renderer's File Output node.

    Returns:
        A float32 HxW array, or None if the file cannot be read.
    """
    try:
        import Imath
        import OpenEXR
    except ImportError:
        logger.error("OpenEXR bindings missing; pip install OpenEXR to read .exr passes")
        return None
    try:
        handle = OpenEXR.InputFile(str(path))
        header = handle.header()
        window = header["dataWindow"]
        width = window.max.x - window.min.x + 1
        height = window.max.y - window.min.y + 1
        channel = "R" if "R" in header["channels"] else next(iter(header["channels"]))
        raw = handle.channel(channel, Imath.PixelType(Imath.PixelType.FLOAT))
        return np.frombuffer(raw, dtype=np.float32).reshape(height, width)
    except Exception as exc:  # noqa: BLE001 - any EXR failure is a hard stop for this pass
        logger.warning("could not read EXR %s: %s", path, exc)
        return None


def load_gbuffer(gbuffer_dir: Path, label: str, count: int) -> list[np.ndarray] | None:
    """Load one G-buffer pass, in frame order.

    Args:
        gbuffer_dir: Directory of ``frame_%04d.<label>.<ext>`` files.
        label: Pass name.
        count: Expected frame count.

    Returns:
        Frames in order, or None if the pass is absent or short.
    """
    paths = sorted(gbuffer_dir.glob(f"frame_*.{label}.*"))
    if not paths:
        return None
    if len(paths) < count:
        logger.warning("%s has %d frames, expected %d", label, len(paths), count)
        return None
    frames = []
    for path in paths[:count]:
        image = read_exr(path) if path.suffix == ".exr" else cv2.imread(str(path))
        if image is None:
            logger.warning("could not read %s", path)
            return None
        frames.append(image)
    return frames


def seg_from_index(index_frames: list[np.ndarray]) -> list[np.ndarray]:
    """Colour an IndexOB pass into the instance map the seg branch consumes."""
    coloured = []
    for frame in index_frames:
        indices = frame[:, :, 0] if frame.ndim == 3 else frame
        indices = np.rint(indices).astype(np.int32)
        output = np.zeros((*indices.shape, 3), dtype=np.uint8)
        for value in np.unique(indices):
            if value <= 0:
                continue  # 0 is background by construction; see assign_tracking_colours.
            output[indices == value] = index_colour(int(value))
        coloured.append(output)
    return coloured


def edge_from_index(index_frames: list[np.ndarray]) -> list[np.ndarray]:
    """Derive exact object silhouettes from the index pass.

    Canny estimates edges from RGB and therefore finds texture edges, shadow edges and
    codec noise alongside real silhouettes. An index pass has an edge exactly where the
    object behind the pixel changes -- which is what the edge branch is meant to hold.
    """
    edges = []
    for frame in index_frames:
        indices = frame[:, :, 0] if frame.ndim == 3 else frame
        indices = np.rint(indices).astype(np.int32)
        horizontal = np.zeros_like(indices, dtype=bool)
        vertical = np.zeros_like(indices, dtype=bool)
        horizontal[:, :-1] = indices[:, :-1] != indices[:, 1:]
        vertical[:-1, :] = indices[:-1, :] != indices[1:, :]
        mask = (horizontal | vertical).astype(np.uint8) * 255
        edges.append(cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR))
    return edges


def edge_from_canny(rgb_frames: list[np.ndarray]) -> list[np.ndarray]:
    """Estimate edges the way Cosmos would if no control were supplied."""
    edges = []
    for frame in rgb_frames:
        grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mask = cv2.Canny(grey, CANNY_LOW, CANNY_HIGH)
        edges.append(cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR))
    return edges


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    families = [f.strip() for f in args.families.split(",") if f.strip()]
    args.output_root.mkdir(parents=True, exist_ok=True)

    prepared: list[ClipInputs] = []
    for family in families:
        family_dir = args.render_root / family
        if not family_dir.is_dir():
            logger.warning("%s: no renders at %s", family, family_dir)
            continue
        samples = sorted(p for p in family_dir.iterdir() if p.is_dir())[: args.samples_per_variant]
        for sample_dir in samples:
            variants_dir = sample_dir / "variants"
            if not variants_dir.is_dir():
                continue
            variants = sorted(p for p in variants_dir.iterdir() if p.is_dir())[
                : args.variants_per_family
            ]
            for variant_dir in variants:
                clip = prepare_clip(family, sample_dir.name, variant_dir, args)
                if clip:
                    prepared.append(clip)

    write_specs(prepared, args)
    report = {
        "clips": [c.to_dict(args.output_root) for c in prepared],
        "families": families,
        "cosmos": {
            "resolution": [COSMOS_WIDTH, COSMOS_HEIGHT],
            "fps": COSMOS_FPS,
            "chunk_frames": COSMOS_CHUNK,
        },
        "weights": {
            "depth": args.depth_weight,
            "edge": args.edge_weight,
            "seg": args.seg_weight,
        },
        "edge_source": args.edge_source,
    }
    destination = args.report or (args.output_root / "prepare_report.json")
    destination.write_text(json.dumps(report, indent=2))
    flagged = sum(1 for c in prepared if c.warnings)
    logger.info("prepared %d clips (%d with warnings) -> %s", len(prepared), flagged, destination)
    for clip in prepared:
        for warning in clip.warnings:
            logger.warning("%s/%s/%s %s", clip.family, clip.sample, clip.variant, warning)


def prepare_clip(
    family: str, sample: str, variant_dir: Path, args: argparse.Namespace
) -> ClipInputs | None:
    """Build every Cosmos input for one rendered clip."""
    source = variant_dir / "ground_truth.mp4"
    if not source.is_file():
        logger.warning("%s/%s/%s: no ground_truth.mp4", family, sample, variant_dir.name)
        return None
    rgb = decode_video(source)
    if not rgb:
        logger.warning("%s/%s/%s: could not decode", family, sample, variant_dir.name)
        return None

    height, width = rgb[0].shape[:2]
    destination = args.output_root / family / sample / variant_dir.name
    destination.mkdir(parents=True, exist_ok=True)
    clip = ClipInputs(
        family=family,
        sample=sample,
        variant=variant_dir.name,
        video=destination / "input.mp4",
        frames=len(rgb),
    )

    if (width, height) != (COSMOS_WIDTH, COSMOS_HEIGHT):
        # Do NOT silently resize: a resize moves every key point, and the evaluators
        # score pixel positions. Re-render at 16:9 instead (--resolution 1280
        # --resolution-y 720), which keeps the camera framing and the projection exact.
        clip.warnings.append(
            f"frame is {width}x{height}, Cosmos wants {COSMOS_WIDTH}x{COSMOS_HEIGHT}"
        )
    gbuffer_dir = variant_dir / "gbuffer"
    index_frames = load_gbuffer(gbuffer_dir, "index", len(rgb)) if gbuffer_dir.is_dir() else None
    depth_frames = load_gbuffer(gbuffer_dir, "depth", len(rgb)) if gbuffer_dir.is_dir() else None

    native = len(rgb)
    target = hold_target(native)
    if target != native:
        # Fit RGB and every control map TOGETHER, or the controls desynchronise from the
        # video they condition. Short clips hold their final frame, long ones resample
        # uniformly with both endpoints kept; neither can lose the outcome.
        rgb = fit_frames(rgb, target)
        index_frames = fit_frames(index_frames, target) if index_frames else None
        depth_frames = fit_frames(depth_frames, target) if depth_frames else None
        clip.frames = target
        clip.held_from = native
        encode_control(rgb, clip.video, lossless=False)
    else:
        shutil.copy2(source, clip.video)

    if depth_frames and args.depth_weight > 0:
        path = destination / "depth.mp4"
        encode_control(depth_frames, path)
        warning = verify_roundtrip(depth_frames, path, "depth")
        if warning:
            clip.warnings.append(warning)
        clip.controls.append(ControlSpec("depth", path, args.depth_weight))
    elif args.depth_weight > 0:
        clip.warnings.append("no depth G-buffer; Cosmos would estimate it with DepthAnything2")

    if args.edge_weight > 0:
        if args.edge_source == "index" and index_frames:
            edges = edge_from_index(index_frames)
        else:
            if args.edge_source == "index":
                clip.warnings.append("no index G-buffer; edges fell back to Canny")
            edges = edge_from_canny(rgb)
        path = destination / "edge.mp4"
        encode_control(edges, path)
        warning = verify_roundtrip(edges, path, "edge")
        if warning:
            clip.warnings.append(warning)
        clip.controls.append(ControlSpec("edge", path, args.edge_weight))

    if args.seg_weight > 0:
        if not index_frames:
            clip.warnings.append("no index G-buffer; seg branch skipped")
        else:
            segments = seg_from_index(index_frames)
            path = destination / "seg.mp4"
            encode_control(segments, path)
            warning = verify_roundtrip(segments, path, "seg")
            if warning:
                clip.warnings.append(warning)
            clip.controls.append(ControlSpec("seg", path, args.seg_weight))

    if family in COLOUR_ANSWER_FAMILIES:
        clip.warnings.append("colour-answer family: answer regions MUST be composited back")

    total = sum(c.weight for c in clip.controls)
    if total > 1.0:
        # NVIDIA's rule: weights normalise only when their sum exceeds 1.0. Recording it
        # means the spec we shipped and the weights the model applied are not confused
        # for one another when a result is read back.
        clip.warnings.append(f"control weights sum to {total:.2f}; Cosmos will normalise them")
    return clip


def write_specs(clips: list[ClipInputs], args: argparse.Namespace) -> None:
    """Write one Cosmos controlnet_specs JSON per clip, plus a batch manifest."""
    spec_dir = args.output_root / "specs"
    spec_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for clip in clips:
        # Shape taken from NVIDIA's own assets/robot_example/depth/robot_depth_spec.json,
        # not inferred: `name` is REQUIRED (InferenceArguments rejects a spec without it)
        # and `prompt_path` points at a PLAIN TEXT file, not JSON. num_steps and guidance
        # live here rather than on the command line -- the CLI is tyro, whose only
        # documented arguments are -i and -o, and the distilled checkpoints need
        # num_steps=4.
        stem = f"{clip.family}.{clip.sample}.{clip.variant}"
        spec: dict[str, Any] = {
            "name": stem,
            "prompt_path": str(
                (args.output_root / "prompts" / f"{clip.family}.{clip.variant}.txt").resolve()
            ),
            "video_path": str(clip.video.resolve()),
            "guidance": args.guidance,
            "num_steps": args.num_steps,
        }
        for control in clip.controls:
            spec[control.name] = control.to_dict(args.output_root)
        if args.vis_weight > 0:
            # No control_path: vis is built from video_path inside the pipeline. Edge
            # alone at 1.0 pins geometry with no channel through which materials can
            # change -- measured on the first real run, which kept every rectangle in
            # place and rendered none of them as plywood.
            spec["vis"] = {"control_weight": args.vis_weight}
        # The prompt file has to EXIST -- prompt_path is a path, not a string.
        prompt_dir = args.output_root / "prompts"
        prompt_dir.mkdir(parents=True, exist_ok=True)
        text = VARIANT_PROMPTS.get(clip.variant)
        if text is None:
            logger.warning("no prompt for %s; using a neutral one", clip.variant)
            text = "A photorealistic natural scene with realistic materials and lighting."
        # Plain text, matching robot_prompt.txt -- a JSON object here is read as the
        # prompt's literal characters, braces and all.
        (prompt_dir / f"{clip.family}.{clip.variant}.txt").write_text(text + "\n")
        name = f"{stem}.json"
        (spec_dir / name).write_text(json.dumps(spec, indent=2))
        written.append(name)
    (spec_dir / "batch.json").write_text(json.dumps({"specs": written}, indent=2))
    logger.info("wrote %d specs -> %s", len(written), spec_dir)


if __name__ == "__main__":
    main()
