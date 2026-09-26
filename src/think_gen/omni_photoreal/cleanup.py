"""Remove static render defects (e.g. answer outlines drawn on a table) from a guide video.

Telling Omni that a flaw "must not appear" did not work: G-3's final-position outlines survived in
every draw. So the flaw is removed from the guide before Omni sees it:

1. an image model removes only the flaw from the guide's FIRST frame (a temporal median was tried
   first and failed: G-3's dishes cross every spot, so the median is smeared and the model returned
   a ghosted composite that left the outlines and added a bowl-shaped blob);
2. the flaw mask is where the cleaned still differs from frame 0, keeping only thin, outline-like
   components (low bounding-box fill) so changes the model made to objects are ignored;
3. on every frame, a mask pixel is replaced only where the frame still looks as it did at frame 0,
   so an object that later arrives on an outline is never touched.
"""

import json
import logging
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import client, prepare

logger = logging.getLogger(__name__)

CLEAN_PROMPT = (
    "Remove only these flaws from this picture: {flaws} Where they were, continue the surface "
    "exactly as it looks around them. Change nothing else: keep every object, machine, surface "
    "texture, light, shadow and colour exactly as it is."
)
FLAW_DE = 6.0  # Lab distance between frame 0 and the cleaned still that marks a flaw pixel
STATIC_DE = 10.0  # Lab distance under which a frame pixel still shows the static background


def lab(image: np.ndarray) -> np.ndarray:
    """Float Lab (OpenCV scale) of a BGR image."""
    return cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)


def delta(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-pixel Lab distance."""
    d = lab(a) - lab(b)
    return np.sqrt((d * d).sum(axis=-1))


def align(moving: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Affine-align ``moving`` to ``reference`` (ECC on grey); unchanged if ECC fails."""
    ref = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    mov = cv2.cvtColor(moving, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(
            ref, mov, warp, cv2.MOTION_AFFINE,
            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), None, 5,
        )  # fmt: skip
    except cv2.error:
        return moving
    size = (reference.shape[1], reference.shape[0])
    return cv2.warpAffine(moving, warp, size, flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)


def flaw_mask(
    still: np.ndarray, cleaned: np.ndarray, max_fill: float = 0.3, min_lift: float = 3.0
) -> np.ndarray:
    """Thin, whitish components the image model removed (outlines drawn on a surface).

    Tuned on G-3/00000 (2026-09-26): a plain colour-difference mask either missed the faint square
    outlines (threshold 14) or also caught the dishes' rims, which the model had shifted by a pixel
    (threshold 7). Outlines differ from rims in two ways: they are brighter than the surface the
    model restored (``min_lift`` in Lab L) and unsaturated, while the dishes are saturated.
    """
    lift = lab(still)[..., 0] - lab(cleaned)[..., 0]
    saturation = cv2.cvtColor(still, cv2.COLOR_BGR2HSV)[..., 1]
    raw = ((delta(still, cleaned) > FLAW_DE) & (lift > min_lift) & (saturation < 60)).astype(
        np.uint8
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(raw, connectivity=8)
    keep = np.zeros(count, bool)
    for index in range(1, count):
        x, y, w, h, area = stats[index]
        keep[index] = max(w, h) >= 12 and area / float(w * h) <= max_fill
    mask = keep[labels].astype(np.uint8)
    return cv2.dilate(mask, np.ones((5, 5), np.uint8)).astype(bool)


def clean_frames(
    frames: list[np.ndarray], median: np.ndarray, cleaned: np.ndarray, mask: np.ndarray
) -> list[np.ndarray]:
    """Replace flaw pixels that still show the static background, frame by frame."""
    out = []
    for frame in frames:
        visible = mask & (delta(frame, median) < STATIC_DE)
        fixed = frame.copy()
        fixed[visible] = cleaned[visible]
        out.append(fixed)
    return out


def clean_guide(guide: Path, flaws: list[str], out_dir: Path, keys: list[client.Key]) -> Path:
    """Write ``out_dir/guide.mp4`` (+ ``guide_first.png``, ``cleanup.json``): the guide minus flaws.

    Args:
        guide: The guide video to clean (its ``guide.json`` is copied alongside).
        flaws: Plain-language descriptions of the flaws (HF render flag details).
        out_dir: Destination folder.
        keys: API key pool.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = prepare.read_frames(guide)
    median = frames[0]  # the static reference is frame 0 (see the module docstring)
    cv2.imwrite(str(out_dir / "first.png"), median)
    cleaned_path = out_dir / "first_clean.png"
    if not cleaned_path.exists():
        # An image edit is cheap and safe to resend, unlike a video POST. Nano Banana Pro hung on
        # three keys in a row (2026-09-26, ~00:00 PDT), so after one Pro hang fall back to
        # Nano Banana 2 on the next keys.
        text = CLEAN_PROMPT.format(flaws=" ".join(flaws))
        tries = [  # Nano Banana 2 first: it cleaned G-3 in 20 s while Pro hung 5 min per key
            (client.FALLBACK_IMAGE_MODEL, keys[0]),
            (client.FALLBACK_IMAGE_MODEL, keys[1 % len(keys)]),
            (client.IMAGE_MODEL, keys[2 % len(keys)]),
        ]
        for attempt, (model, key) in enumerate(tries):
            body = client.image_edit_request(out_dir / "first.png", text, "16:9", model=model)
            try:
                response, log = client.interact(body, key, timeout=300, attempts=3, base_delay=20)
                break
            except client.UnknownOutcomeError as exc:
                logger.warning("clean-still attempt %d (%s) hung: %s", attempt, model, exc)
        else:
            raise RuntimeError("no image model answered")
        raw = np.frombuffer(client.output_bytes(response, "image", key), np.uint8)
        cleaned = cv2.imdecode(raw, cv2.IMREAD_COLOR)
        cleaned = cv2.resize(
            cleaned, (median.shape[1], median.shape[0]), interpolation=cv2.INTER_AREA
        )
        cv2.imwrite(str(cleaned_path), align(cleaned, median))
        (out_dir / "first_clean.json").write_text(
            json.dumps({"request": client.sanitize(body), "call": log}, indent=1)
        )
    cleaned = cv2.imread(str(cleaned_path))
    mask = flaw_mask(median, cleaned)
    cv2.imwrite(str(out_dir / "flaw_mask.png"), mask.astype(np.uint8) * 255)
    fixed = clean_frames(frames, median, cleaned, mask)
    prepare.write_video(fixed, out_dir / "guide.mp4")
    cv2.imwrite(str(out_dir / "guide_first.png"), fixed[0])
    spec = json.loads((guide.parent / "guide.json").read_text())
    spec["cleaned_flaws"] = flaws
    (out_dir / "guide.json").write_text(json.dumps(spec, indent=1))
    report = {"flaws": flaws, "mask_pixels": int(mask.sum()), "mask_share": float(mask.mean())}
    (out_dir / "cleanup.json").write_text(json.dumps(report, indent=1))
    logger.info("cleaned guide %s: %d flaw pixels", out_dir, report["mask_pixels"])
    return out_dir / "guide.mp4"
