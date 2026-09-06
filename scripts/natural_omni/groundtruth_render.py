"""Compose photographic Google assets using native abstract task masks and timing.

These are explicitly labeled composites, with simple contact shadows and projected
light. They are not outputs of a video generation model or full 3D simulations.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .client import generate, sha256, video_request, write_json
from .detailed import FAMILIES
from .groundtruth_state import PALETTES, clean
from .smoke import probe

POLISH = {
    "G-12": "Improve photographic material detail only. Preserve the one round yellow robot, "
    "the exact tiled grid, the three token collection events, and its final red docking tile. "
    "Keep every object trajectory, footprint and disappearance exactly as in Video1.",
    "O-15": "Improve photographic surface detail only. Preserve the single green ball's exact "
    "path and each cushion contact, including its final stop. Keep the square pocketless "
    "table, ball size and all timing exactly as in Video1.",
    "O-17": "Improve the photographic stage-floor texture only. Preserve the exact two "
    "projected light footprints at every instant. Their partial intersection is immediately "
    "teal, uncovered areas retain their original colors, and full overlap ends as one "
    "same-size teal disk. Keep the programmed projection effect and all timing from Video1.",
    "O-18": "Improve the glass and laboratory material detail only. Keep the single blue "
    "incident trace, horizontal interface and growing red transmitted trace exactly as in "
    "Video1, including all ray angles, endpoints, growth timing and final hold. These are "
    "projected traces in a teaching apparatus. Preserve the existing small angle annotation.",
    "O-39": "Improve photographic garden materials only. Preserve every hedge boundary and "
    "corridor. The amber circular ground lights accumulate at exactly the same cells and "
    "times as Video1. Preserve the green start and red goal. Keep the complete illuminated "
    "route at the end. There are no moving vehicles or people.",
}


def selected_asset(root: Path, name: str) -> tuple[np.ndarray, dict]:
    review = json.loads((root / "asset_review.json").read_text())[name]
    if review["decision"] != "accepted_material":
        raise ValueError(f"Unreviewed material: {name}")
    path = root / review["path"]
    if sha256(path) != review["sha256"]:
        raise ValueError(f"Changed material: {name}")
    image = np.asarray(
        Image.open(path).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
    )
    return image.astype(np.float32), review


def blend(frame, appearance, alpha):
    alpha = np.asarray(alpha, dtype=np.float32)[..., None]
    return frame * (1 - alpha) + appearance * alpha


def translate(mask, x, y):
    return cv2.warpAffine(mask.astype(np.float32), np.float32([[1, 0, x], [0, 1, y]]), (1024, 1024))


def shadow(frame, mask, strength=0.23, offset=(3, 4), sigma=2.5):
    alpha = cv2.GaussianBlur(translate(mask, *offset), (0, 0), sigma) * strength
    return frame * (1 - alpha[..., None])


def sprite(image):
    saturation = image.max(axis=2) - image.min(axis=2)
    mask = clean((saturation > 60) & (image.min(axis=2) < 160), 500)
    contours, _ = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if not contours:
        raise ValueError("No isolated colored object found in the asset")
    contour = max(contours, key=cv2.contourArea)
    x, y, width, height = cv2.boundingRect(contour)
    if not 0.8 < width / height < 1.2:
        raise ValueError("Object asset must have a circular projected footprint")
    return image[y : y + height, x : x + width]


def place_sprite(frame, image, mask):
    y, x = np.where(mask)
    if not len(x):
        return frame
    x0, y0, x1, y1 = x.min(), y.min(), x.max() + 1, y.max() + 1
    frame = shadow(frame, mask)
    patch = cv2.resize(image, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    frame[y0:y1, x0:x1] = blend(frame[y0:y1, x0:x1], patch, mask[y0:y1, x0:x1])
    return frame


def material_color(frame, mask, color, light=False, faceted=False):
    if not np.any(mask):
        return frame
    gray = cv2.cvtColor(frame.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    texture = np.clip(gray / max(float(np.median(gray[mask])), 1), 0.75, 1.25)
    factor = 0.95 + 0.12 * (texture - 1)
    if faceted:
        y, x = np.where(mask)
        yy, xx = np.indices(mask.shape)
        factor = factor + np.where(xx - x.mean() < yy - y.mean(), 0.09, -0.11)
        frame = shadow(frame, mask, 0.18, (2, 3), 1.2)
    if light:
        # The penumbra stays INSIDE the source footprint. It never changes overlap area.
        distance = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
        alpha = np.minimum(distance / 1.1, 1)
    else:
        alpha = mask.astype(np.float32)
    appearance = np.asarray(color, dtype=np.float32)[None, None, :] * factor[..., None]
    return blend(frame, appearance, alpha)


def glass_register(image):
    # The selected photograph still has narrow side edges. Crop the material
    # before adding any task traces; task coordinates themselves never move.
    image = cv2.resize(image[:, 64:960], (1024, 1024), interpolation=cv2.INTER_LINEAR)
    gray = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(float)
    profile = np.mean(np.abs(np.diff(gray, axis=0)), axis=1)
    interface = int(np.argmax(profile[440:584]) + 440)
    yy, xx = np.indices((1024, 1024), dtype=np.float32)
    sample_y = np.where(
        yy <= 512, yy * interface / 512, interface + (yy - 512) * (1023 - interface) / 511
    ).astype(np.float32)
    output = cv2.remap(image, xx, sample_y, cv2.INTER_LINEAR)
    return output, {
        "material_crop_x": [64, 960],
        "detected_interface_y": interface,
        "registered_interface_y": 512,
    }


def prepare_scene(root, family, static):
    provenance = {}

    def asset(name):
        image, record = selected_asset(root, name)
        provenance[name] = record
        return image

    extras = {}
    if family == "G-12":
        background = asset("courtyard")
        # Grout and marker planes follow the original 102-pixel grid, not a generated grid.
        yy, xx = np.indices((1024, 1024))
        edge = np.minimum(
            np.minimum(xx % 102, 101 - xx % 102), np.minimum(yy % 102, 101 - yy % 102)
        )
        background *= (0.83 + 0.17 * np.minimum(edge / 2.5, 1))[..., None]
        for label, color in [(1, (88, 146, 89)), (2, (207, 46, 44))]:
            background = material_color(background, static == label, color)
        extras["agent"] = sprite(asset("puck"))
    elif family == "O-15":
        table = asset("table")
        background = table.copy()
        felt = cv2.resize(table[256:768, 256:768], (904, 904))
        background[60:964, 60:964] = felt
        for a, b in [(48, 60), (964, 976)]:
            background[a:b, 48:976] = 0.24 * background[a:b, 48:976] + np.array([7, 39, 23]) * 0.76
            background[48:976, a:b] = 0.24 * background[48:976, a:b] + np.array([7, 39, 23]) * 0.76
        extras["agent"] = sprite(asset("ball"))
    elif family == "O-17":
        background = asset("stage")
    elif family == "O-18":
        background, extras["registration"] = glass_register(asset("glass"))
        source = np.asarray(Image.open(root / "controls/O-18/first.png").convert("RGB"))
        annotation = np.zeros((1024, 1024), bool)
        annotation[470:508, 550:625] = source[470:508, 550:625].max(axis=2) < 140
        background = blend(background, np.full_like(background, 225), annotation)
    else:
        soil, leaves = asset("soil"), asset("foliage")
        walls = static == 1
        background = shadow(soil, walls, 0.32, (5, 7), 3)
        distance = cv2.distanceTransform(walls.astype(np.uint8), cv2.DIST_L2, 3)
        leaves *= (0.65 + 0.35 * np.minimum(distance / 7, 1))[..., None]
        background = blend(background, leaves, walls)
    return background, extras, provenance


def render_frame(background, extras, labels, family):
    frame = background.copy()
    if family in {"G-12", "O-15"}:
        if family == "G-12":
            for label, color in enumerate(PALETTES[family][1:], 2):
                frame = material_color(frame, labels == label, color, faceted=True)
        else:
            frame = material_color(frame, labels == 2, (255, 171, 24))
        frame = place_sprite(frame, extras["agent"], labels == 1)
    elif family == "O-18":
        for label, color in [(1, (18, 55, 255)), (2, (255, 40, 28))]:
            mask = (labels == label).astype(np.float32)
            glow = cv2.GaussianBlur(mask, (0, 0), 1.1) * 0.30
            frame = np.minimum(frame + np.array(color)[None, None, :] * glow[..., None], 255)
            frame = blend(frame, np.broadcast_to(np.array(color), frame.shape), mask)
    else:
        colors = (
            PALETTES[family] if family == "O-17" else [(255, 200, 9), (55, 235, 68), (230, 45, 43)]
        )
        for label, color in enumerate(colors, 1):
            frame = material_color(frame, labels == label, color, light=True)
    return np.clip(frame, 0, 255).astype(np.uint8)


def render(root: Path, family: str):
    controls = root / "controls" / family
    states = json.loads((controls / "states.json").read_text())
    if sha256(controls / "masks.npz") != states["mask_sha256"]:
        raise ValueError("Control masks changed")
    with np.load(controls / "masks.npz") as data:
        labels, static = data["labels"], data["static"]
    directory = root / "drafts" / family
    directory.mkdir(parents=True, exist_ok=True)
    background, extras, provenance = prepare_scene(root, family, static)
    Image.fromarray(np.clip(background, 0, 255).astype(np.uint8)).save(directory / "background.png")
    command = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        "1024x1024",
        "-framerate",
        "16",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(directory / "draft-native.mp4"),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for index, masks in enumerate(labels):
                frame = render_frame(background, extras, masks, family)
                encoder.stdin.write(frame.tobytes())
                if index in {0, len(labels) // 2, len(labels) - 1}:
                    name = (
                        "first" if index == 0 else "final" if index == len(labels) - 1 else "middle"
                    )
                    Image.fromarray(frame).save(directory / f"{name}.png")
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("Draft encoding failed")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(directory / "draft-native.mp4"),
            "-vf",
            "scale=720:720:flags=lanczos,pad=1280:720:280:0:black",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(directory / "draft.mp4"),
        ],
        check=True,
    )
    first = Image.open(directory / "first.png").resize((720, 720), Image.Resampling.LANCZOS)
    anchor = Image.new("RGB", (1280, 720), "black")
    anchor.paste(first, (280, 0))
    anchor.save(directory / "reference.png")
    write_json(
        directory / "manifest.json",
        {
            "family": family,
            "kind": "Google appearance assets + deterministic source-mask composite",
            "source_sha256": states["source_sha256"],
            "control_sha256": states["mask_sha256"],
            "assets": provenance,
            "registration": extras.get("registration"),
            "stream": probe(directory / "draft.mp4"),
            "native_sha256": sha256(directory / "draft-native.mp4"),
            "video_sha256": sha256(directory / "draft.mp4"),
            "reference_sha256": sha256(directory / "reference.png"),
            "limitation": "2D photographic compositing with approximate contact shadows; "
            "not full 3D simulation",
        },
    )
    print("DRAFT", family, flush=True)


def polish(root: Path, family: str, attempt: int = 1, budget: float = 35):
    directory = root / "drafts" / family
    gate = json.loads((directory / "validation.json").read_text())
    if not gate["construction_passed"]:
        raise ValueError(f"Draft failed construction checks: {family}")
    manifest = json.loads((directory / "manifest.json").read_text())
    for name, field in [("draft.mp4", "video_sha256"), ("reference.png", "reference_sha256")]:
        if sha256(directory / name) != manifest[field]:
            raise ValueError("Changed validated draft or anchor")
    prompt = POLISH[family] + " Image1 gives the opening appearance. One locked continuous "
    prompt += "shot, with the same framing and side bars. No extra objects, labels, camera "
    prompt += "motion or scene cuts. Keep the source ending and duration. Silent scene."
    request = video_request(
        directory / "draft.mp4", directory / "reference.png", prompt, manifest["stream"]["duration"]
    )
    generate(
        request,
        root / "polished" / family / f"attempt-{attempt:02d}",
        "video",
        root / "ledger.json",
        budget=budget,
    )
    print("POLISHED", family, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("render", "polish"))
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=FAMILIES)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--budget", type=float, default=35)
    args = parser.parse_args()
    failures = []
    for family in args.families:
        try:
            if args.stage == "render":
                render(args.root.resolve(), family)
            else:
                polish(args.root.resolve(), family, args.attempt, args.budget)
        except Exception as exc:
            failures.append({"family": family, "error": str(exc)})
            print("FAILED", failures[-1], flush=True)
    if failures:
        raise SystemExit(1)
