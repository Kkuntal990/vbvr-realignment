#!/usr/bin/env python3
"""O-17 clay, v2 (owner 2026-09-09): the clays must MIX like real clay, not stack.

v1 slid two clay discs together and ended on a recoloured disc; Omni showed them stacking.
Real clay presses in, deforms, marbles at the seam, then kneads into one blended lump.  That is
deformation, which the deterministic composite cannot supply, so the merge phase is generated --
but anchored: three reference plates (start / pressed-and-marbled / fully blended), each built
from a flat placement at the abstract's own positions and retextured by Nano Banana, and a
three-phase timed prompt on the abstract-clip guide (which holds positions for discs this large).

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/o17_clay_v2.py
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402
from o17_themes import SIZE, coloured_blobs, end_state, make_guide, read_discs  # noqa: E402

logger = logging.getLogger(__name__)

FPS = 16.0
HOLD_S = 1.0
MID_FRAC = 0.78  # where along the approach the "pressed" reference is taken (frame 62 of 79)

MID_INSTRUCTION = (
    "Using the provided image, turn the two flat coloured shapes on the table into two discs of "
    "modelling clay that have just been pushed together: where they touch, their sides squash "
    "and bulge against each other, and the two clays smear and marble into one another along the "
    "seam in streaks of both colours. Keep the positions, sizes and colours of the two shapes "
    "exactly as they are; the clay is matte with fingerprints and small folds. Keep everything "
    "else exactly the same: the same wooden table, camera, framing and lighting. Do not add "
    "anything else."
)
FINAL_INSTRUCTION = (
    "Using the provided image, turn the flat coloured disc on the table into a single flat round "
    "disc of modelling clay in which two clays have been fully kneaded together into one evenly "
    "blended colour, with only faint marbled streaks left, matte with fingerprints. Keep its "
    "position, size and colour exactly as they are. Keep everything else exactly the same: the "
    "same wooden table, camera, framing and lighting. Do not add anything else."
)


def flat_pressed(
    ground: np.ndarray, discs, frac: float
) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Ground plus two flat discs part-way through the approach, overlap in the mean colour."""
    a, b = discs
    end = np.array([316, 567], float)  # both end at the same centre (from the metadata)
    ca = np.array(a.centre, float) + (end - np.array(a.centre, float)) * frac
    cb = np.array(b.centre, float) + (end - np.array(b.centre, float)) * frac
    img = ground.copy()
    col_a = tuple(int(v) for v in a.colour_rgb[::-1])
    col_b = tuple(int(v) for v in b.colour_rgb[::-1])
    mean = tuple(int((x + y) / 2) for x, y in zip(col_a, col_b))
    ma = np.zeros(img.shape[:2], np.uint8)
    mb = np.zeros_like(ma)
    cv2.circle(ma, tuple(int(round(v)) for v in ca), a.radius, 1, -1)
    cv2.circle(mb, tuple(int(round(v)) for v in cb), b.radius, 1, -1)
    img[ma.astype(bool)] = col_a
    img[mb.astype(bool)] = col_b
    img[(ma & mb).astype(bool)] = mean
    return img, [tuple(int(round(v)) for v in ca), tuple(int(round(v)) for v in cb)]


def flat_final(ground: np.ndarray, discs, end: tuple[int, int]) -> np.ndarray:
    """Ground plus one flat disc in the mean colour at the end centre."""
    a, b = discs
    mean = tuple(int((x + y) / 2) for x, y in zip(a.colour_rgb[::-1], b.colour_rgb[::-1]))
    img = ground.copy()
    cv2.circle(img, end, a.radius, mean, -1)
    return img


FINAL_SMOOTH_INSTRUCTION = (
    "Using the provided image, keep the round disc of modelling clay exactly where it is, "
    "exactly the same size and colour, and only make its surface look like clay that has just "
    "been kneaded together: matte, with a few faint marbled streaks and fingerprints, and a "
    "smooth rounded edge. Keep everything else exactly the same: the same wooden table, camera, "
    "framing and lighting. Do not add anything else."
)


def clay_final_from_mid(
    ground: np.ndarray, plate_mid: Path, discs, end: tuple[int, int]
) -> np.ndarray:
    """One disc at ``end`` of the abstract radius, textured with the mid plate's own clay."""
    mid = cv2.imread(str(plate_mid))
    hsv = cv2.cvtColor(mid, cv2.COLOR_BGR2HSV)
    clay = ((hsv[..., 1] > 50) & (hsv[..., 2] > 60)).astype(np.uint8)
    clay = cv2.morphologyEx(clay, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    k, lab, st, cen = cv2.connectedComponentsWithStats(clay)
    keep = 1 + int(np.argmax(st[1:, 4]))
    ys, xs = np.nonzero(lab == keep)
    src = mid[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    r = discs[0].radius
    tex = cv2.resize(src, (2 * r, 2 * r), interpolation=cv2.INTER_AREA)
    a, b = discs
    mean = np.array(
        [(x + y) / 2 for x, y in zip(a.colour_rgb[::-1], b.colour_rgb[::-1])], np.float32
    )
    # keep the texture's shading, pull its colour to the blended mean
    lab_t = cv2.cvtColor(tex, cv2.COLOR_BGR2LAB).astype(np.float32)
    tgt = cv2.cvtColor(np.uint8([[mean.astype(np.uint8)]]), cv2.COLOR_BGR2LAB)[0, 0].astype(
        np.float32
    )
    lab_t[..., 1] = tgt[1] + (lab_t[..., 1] - lab_t[..., 1].mean()) * 0.4
    lab_t[..., 2] = tgt[2] + (lab_t[..., 2] - lab_t[..., 2].mean()) * 0.4
    tex = cv2.cvtColor(np.clip(lab_t, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    m = np.zeros((2 * r, 2 * r), np.float32)
    cv2.circle(m, (r, r), r - 2, 1.0, -1)
    m = cv2.GaussianBlur(m, (5, 5), 0)[..., None]
    img = ground.astype(np.float32).copy()
    x0, y0 = end[0] - r, end[1] - r
    roi = img[y0 : y0 + 2 * r, x0 : x0 + 2 * r]
    roi[:] = roi * (1 - m) + tex.astype(np.float32) * m
    return np.clip(img, 0, 255).astype(np.uint8)


def retexture(
    client,
    flat: Path,
    instruction: str,
    dest: Path,
    expect_centres: list[tuple[int, int]],
    tol: int = 70,
    max_area_ratio: float | None = None,
    ref_area: float | None = None,
) -> Path:
    """Nano Banana retextures a flat placement; the coloured region must stay where it was."""
    if not dest.exists():
        G.edit_image(client, flat, instruction, dest, image_size="1K", aspect_ratio="1:1")
        cv2.imwrite(str(dest), cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE)))
    img = cv2.imread(str(dest))
    blobs = coloured_blobs(img, min_area=3000)
    centre = np.mean([c for c, _ in blobs], axis=0) if blobs else None
    target = np.mean(expect_centres, axis=0)
    err = float(np.hypot(*(centre - target))) if centre is not None else float("inf")
    area = sum(a for _, a in blobs)
    ratio = area / ref_area if ref_area else 1.0
    logger.info(
        "%s: %d coloured blobs, centroid error %.0f px, area ratio %.2f",
        dest.name,
        len(blobs),
        err,
        ratio,
    )
    too_big = max_area_ratio is not None and ratio > max_area_ratio
    if not blobs or err > tol or len(blobs) > 2 or too_big:
        raise RuntimeError(
            f"{dest.name} failed the placement gate: "
            f"blobs={len(blobs)} err={err:.0f} area={ratio:.2f}"
        )
    return dest


def prompt_video(t_touch: float, t_merge: float, t_end: float) -> str:
    """Three-phase instruction: slide, press and marble, one blended lump."""
    return (
        "Edit this video. The input video is a flat diagram on white: a red disc and a salmon-pink "
        "disc glide towards each other at equal speed, overlap, and end as one disc, then hold "
        "still; the diagram colours the merged disc teal, which is wrong. <IMAGE_REF_0>, "
        "<IMAGE_REF_1> and <IMAGE_REF_2> are photographs of exactly the same scene, a plain pale "
        "wooden tabletop seen from directly above, at three moments: the start, the moment the two "
        "clay discs are pressed together and marbling at the seam, and the end. Make the whole "
        "video look like these photographs, following the discs' positions in the input video: "
        f"[0.0-{t_touch:.1f}s] the two discs of modelling clay slide towards each other exactly as "
        f"in <IMAGE_REF_0>; [{t_touch:.1f}-{t_merge:.1f}s] they meet and are pressed into each "
        "other, their sides squash and bulge, and the two clays smear and marble together along "
        "the seam as in <IMAGE_REF_1>, never sliding over one another; "
        f"[{t_merge:.1f}-{t_end:.1f}s] they are kneaded into one single flat round disc of evenly "
        "blended clay exactly as in "
        "<IMAGE_REF_2>, which then stays still. The blended colour is a mid salmon-red, never teal "
        "or green. The camera does not move. Do not add anything: no hands, tools, other objects "
        "or text. Keep everything else the same."
    )


def main(argv: list[str] | None = None) -> int:
    """Build the three plates and run Omni."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abstract", default="/tmp/abstract/O-17/00/abstract")
    parser.add_argument("--out", default="/tmp/omni_steps/O-17/clay_discs")
    parser.add_argument("--skip-video", action="store_true")
    args = parser.parse_args(argv)
    out = Path(args.out)
    abstract_dir = Path(args.abstract)
    client = G.make_client(timeout_ms=1_500_000)
    discs, end = read_discs(abstract_dir)
    ground = cv2.imread(str(out / "plate_ground.png"))
    plate_first = out / "plate_first.png"

    flat_mid, mid_centres = flat_pressed(ground, discs, MID_FRAC)
    cv2.imwrite(str(out / "flat_mid.png"), flat_mid)
    plate_mid = retexture(
        client, out / "flat_mid.png", MID_INSTRUCTION, out / "plate_mid_v2.png", mid_centres
    )
    # Nano Banana drew the final lump 1.9x too big from a flat disc; build it from the mid
    # plate's own clay pixels instead (exact size and place), and only ask for seam smoothing
    cv2.imwrite(str(out / "flat_final.png"), clay_final_from_mid(ground, plate_mid, discs, end))
    plate_final = retexture(
        client, out / "flat_final.png", FINAL_SMOOTH_INSTRUCTION, out / "plate_final_v2.png", [end],
        max_area_ratio=1.35, ref_area=np.pi * discs[0].radius**2,
    )  # fmt: skip

    guide = make_guide(abstract_dir, out)
    # discs touch when their centres are 2R apart; they coincide at the last abstract frame
    d0 = float(np.hypot(*(np.array(discs[0].centre) - np.array(discs[1].centre))))
    n_abs = 80
    t_end = (n_abs - 1) / FPS
    t_touch = t_end * (1 - 2 * discs[0].radius / d0)
    prompt = prompt_video(t_touch, t_end, t_end + HOLD_S)
    (out / "prompt_video_v2.txt").write_text(prompt)
    video = out / "omni_v2.mp4"
    report = {
        "t_touch": t_touch,
        "t_end": t_end,
        "plates": [str(plate_first), str(plate_mid), str(plate_final)],
    }
    if not args.skip_video and not video.exists():
        t = time.time()
        G.restyle_video(
            client, guide, prompt, video, resolution="720p", aspect_ratio="16:9",
            workdir=out / "_work_v2", reference=[plate_first, plate_mid, plate_final],
        )  # fmt: skip
        logger.info("omni in %.0fs", time.time() - t)
    if video.exists():
        report["end_blobs"] = end_state(video)
    (out / "result_v2.json").write_text(json.dumps(report, indent=1))
    logger.info("done: %s", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
