#!/usr/bin/env python3
"""O-15 (ball rebounding off walls) on the Omni recipe validated on O-17 (2026-09-07).

Same four steps as ``o17_themes.py`` -- first plate from Nano Banana Pro (gated: exactly one
ball, near the abstract centre, no arrow left), ground plate by Nano Banana removal, a final
plate built deterministically (the plate's own ball moved to the abstract's final centre),
the abstract clip with a one-second hold as guide, and an Omni edit with both plates
referenced.  Nothing is mixed here; the test is whether Omni follows six rebounds.

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/o15_theme.py --theme dek_hockey
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402
import score_clip  # noqa: E402
from o17_themes import (  # noqa: E402
    HOLD_FRAMES,
    SIZE,
    ThemeResult,
    end_state,
    make_ground_plate,
    make_guide,
    shift,
)

logger = logging.getLogger(__name__)

POSITION_TOL_PX = 60
HOLD_S = 1.0
SHADOW_STRENGTH = 0.45


@dataclass
class Theme:
    """One natural staging of O-15."""

    key: str
    scene: str
    ground: str
    walls: str
    ball: str
    ball_word: str
    motion_word: str  # "rolls" / "slides"


THEMES: dict[str, Theme] = {
    "dek_hockey": Theme(
        key="dek_hockey",
        scene="an empty outdoor dek-hockey rink seen from directly above",
        ground=(
            "the rink's flat grey interlocking plastic sport tiles, covering the whole interior"
        ),
        walls=(
            "the rink's white boards with a yellow kick-plate, as the four walls of exactly the "
            "same size and position, the only boundary"
        ),
        ball="a bright green street-hockey ball, of exactly the same size and position",
        ball_word="green ball",
        motion_word="rolls",
    ),
    "squash_court": Theme(
        key="squash_court",
        scene="an empty squash court seen from directly above",
        ground=(
            "the court's pale sprung wooden floor with its red court lines, covering the whole "
            "interior"
        ),
        walls=(
            "the court's plain white plaster walls, as the four walls of exactly the same size "
            "and position, the only boundary"
        ),
        ball="a bright green rubber ball, of exactly the same size and position",
        ball_word="green ball",
        motion_word="rolls",
    ),
}


def read_state(abstract_dir: Path) -> tuple[tuple[int, int], tuple[int, int], int]:
    """Ball start centre, end centre and radius from the VBVR metadata."""
    meta = json.loads((abstract_dir / "metadata.json").read_text())
    ball = meta["parameters"]["objects"][0]
    start = tuple(int(round(v)) for v in ball["initial_center"])
    end = tuple(int(round(v)) for v in ball["final_center"])
    return start, end, int(ball["radius"])


def prompt_first(theme: Theme) -> str:
    """VIPE-style element-by-element instruction for the first plate."""
    return (
        "Transform this diagram into a realistic photograph taken from directly above, without "
        f"changing the camera perspective. The scene is {theme.scene}. "
        f"Replace the white field inside the border with {theme.ground}. "
        f"Replace the thin dark square border with {theme.walls}. "
        f"Replace the green circle with {theme.ball}. "
        "Remove the small orange arrow touching the circle entirely, leaving the surface plain "
        "there. No people, sticks, nets, goals, markings, shadows of objects that are not there, "
        "or text. Keep every object at exactly the same position, size and count as in the "
        "source. Do not add anything else."
    )


def prompt_video(theme: Theme) -> str:
    """Omni instruction with both plates referenced."""
    return (
        "Edit this video. The input video is a flat diagram: a green disc inside a square border "
        "travels in straight lines and rebounds off the border six times, then stops touching "
        "the top wall and holds still. The small orange arrow at the very start is a diagram "
        "annotation showing the launch direction; it is not an object and must never appear. "
        f"<IMAGE_REF_0> is a photograph of exactly the same scene at the video's first frame: "
        f"{theme.scene}. <IMAGE_REF_1> is the photograph of the same scene at the video's last "
        "frame, the ball resting against the top boards. Make the whole video look like these "
        "photographs: start exactly on <IMAGE_REF_0>, end exactly on <IMAGE_REF_1>, and in "
        f"between the {theme.ball_word} {theme.motion_word} exactly along the disc's path, "
        "rebounding off the boards at the same points and the same moments, same speed, same "
        "size. The ball spins as it rolls. The boards and the floor never move. The camera does "
        "not move. Do not add anything: no players, sticks, nets, goals, markings or text. Keep "
        "everything else the same."
    )


def hue_blobs(
    img: np.ndarray, lo: int, hi: int, min_area: int
) -> list[tuple[tuple[int, int], int]]:
    """Saturated regions whose OpenCV hue lies in [lo, hi]."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = (
        (hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] > 70) & (hsv[..., 2] > 60)
    ).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = [
        ((int(cen[i][0]), int(cen[i][1])), int(st[i, 4]))
        for i in range(1, n)
        if st[i, 4] >= min_area
    ]
    return sorted(out, key=lambda b: -b[1])


def gate_first(img: np.ndarray, start: tuple[int, int]) -> tuple[bool, dict]:
    """Exactly one green object near the abstract ball, and no orange arrow left.

    The rink's yellow kick-plate is a large saturated region, so the count is taken per hue,
    not over all colour (2026-09-08: a correct plate failed the all-colour count).
    """
    green = hue_blobs(img, 35, 90, min_area=800)
    # the arrow touches the ball, so only orange NEAR the start counts (the boards' yellow
    # kick-plate is an adjacent hue and sits far away)
    orange = [
        b
        for b in hue_blobs(img, 8, 25, min_area=300)
        if np.hypot(b[0][0] - start[0], b[0][1] - start[1]) < 150
    ]
    if not green:
        return False, {"green_blobs": 0, "orange_blobs": len(orange)}
    (cx, cy), area = green[0]
    err = float(np.hypot(cx - start[0], cy - start[1]))
    ok = len(green) == 1 and err <= POSITION_TOL_PX and not orange
    return ok, {
        "green_blobs": len(green),
        "orange_blobs": len(orange),
        "centre_error_px": err,
        "area": area,
    }


def make_final_plate(
    plate_first: Path, ground: np.ndarray, start: tuple[int, int], end: tuple[int, int],
    radius: int, out: Path,
) -> Path:  # fmt: skip
    """The plate's own ball (and its shadow halo) moved to the abstract's final centre."""
    plate_u8 = cv2.imread(str(plate_first))
    plate = plate_u8.astype(np.float32)
    # the ball's own pixels (green), not a padded circle: the ball starts against a wall and a
    # circle would carry a piece of the boards with it (measured 2026-09-08)
    hsv = cv2.cvtColor(plate_u8, cv2.COLOR_BGR2HSV)
    # hue floor 45, not 35: the kick-plate reflects in the ball's rim as yellow-green
    green = ((hsv[..., 0] >= 45) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 70)).astype(np.uint8)
    near = np.zeros_like(green)
    cv2.circle(near, start, radius + 12, 1, -1)
    m = cv2.morphologyEx(green & near, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m = cv2.erode(m, np.ones((5, 5), np.uint8)).astype(np.float32)
    m = cv2.GaussianBlur(m, (5, 5), 0)
    # the photographic boards are thicker than the abstract's thin border, so "touching the
    # top wall" means resting against the plate's own kick-plate edge, not the abstract y
    yellow = ((hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 90)).astype(np.uint8)
    column = yellow[:, max(end[0] - 5, 0) : end[0] + 5].max(axis=1)
    top_rows = np.nonzero(column[: plate.shape[0] // 4])[0]
    if len(top_rows):
        end = (end[0], int(top_rows.max()) + radius + 2)
    sprite = shift(plate, start, end)
    mask = shift(m, start, end)[..., None]
    final = ground * (1 - mask) + sprite * mask
    dest = out / "plate_final.png"
    cv2.imwrite(str(dest), np.clip(final, 0, 255).astype(np.uint8))
    return dest


def run(
    client, theme: Theme, abstract_dir: Path, out_root: Path, n: int, skip_video: bool
) -> ThemeResult:
    """Run the recipe for one theme."""
    out = out_root / theme.key
    out.mkdir(parents=True, exist_ok=True)
    res = ThemeResult(theme=theme.key)
    start, end, radius = read_state(abstract_dir)
    res.prompt_first = prompt_first(theme)
    (out / "prompt_first.txt").write_text(res.prompt_first)
    plate_first = out / "plate_first.png"
    if not plate_first.exists():
        best = None
        for i in range(n):
            dest = out / f"first_cand_{i}.png"
            if not dest.exists():
                t = time.time()
                try:
                    G.edit_image(
                        client, abstract_dir / "first_frame.png", res.prompt_first, dest,
                        image_size="1K", aspect_ratio="1:1",
                    )  # fmt: skip
                except Exception as exc:  # noqa: BLE001
                    res.errors.append(f"first_cand_{i}: {type(exc).__name__}: {str(exc)[:160]}")
                    continue
                logger.info("candidate %d in %.0fs", i, time.time() - t)
            img = cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE))
            cv2.imwrite(str(dest), img)
            ok, rep = gate_first(img, start)
            rep.update({"path": str(dest), "ok": ok})
            res.first_candidates.append(rep)
            logger.info("candidate %d: %s", i, rep)
            if ok and (best is None or rep["centre_error_px"] < best[0]):
                best = (rep["centre_error_px"], dest)
        if best is None:
            res.errors.append("no first-plate candidate passed the gate")
            (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
            return res
        cv2.imwrite(str(plate_first), cv2.imread(str(best[1])))
    res.plate_first = str(plate_first)

    @dataclass
    class _Disc:
        centre: tuple[int, int]
        radius: int

    ground = make_ground_plate(client, plate_first, [_Disc(start, radius)], out)
    res.plate_final = str(make_final_plate(plate_first, ground, start, end, radius, out))
    res.guide = str(make_guide(abstract_dir, out))
    res.prompt_video = prompt_video(theme)
    (out / "prompt_video.txt").write_text(res.prompt_video)
    video = out / "omni.mp4"
    if not skip_video and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work",
                reference=[plate_first, Path(res.plate_final)],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        res.video = str(video)
        res.end_blobs = end_state(video)
        rep = score_clip.score(video, abstract_dir, out, hold_frames=HOLD_FRAMES)
        res.verdict = rep["verdict"]
        res.verdict_reasons = rep["reasons"]
        logger.info(score_clip.summary_line(rep))
    (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", default="dek_hockey", choices=list(THEMES))
    parser.add_argument("--abstract", default="/tmp/abstract/O-15/00/abstract")
    parser.add_argument("--out", default="/tmp/omni_steps/O-15")
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keyframes", action="store_true", help="one plate per wall contact")
    parser.add_argument("--composite", action="store_true", help="photographic composite guide")
    parser.add_argument("--realism", action="store_true", help="rink markings + board details")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    theme = THEMES[args.theme]
    if args.dry_run:
        print(prompt_first(theme), "\n--\n", prompt_video(theme))
        return 0
    client = G.make_client(timeout_ms=1_500_000)
    if args.composite:
        res = run_composite(client, theme, Path(args.abstract), Path(args.out), args.realism)
        logger.info(
            "%s: video=%s end=%s errors=%s", res.theme, res.video, res.end_blobs, res.errors
        )
        return 0
    if args.keyframes:
        res = run_keyframes(client, theme, Path(args.abstract), Path(args.out))
        logger.info(
            "%s: video=%s end=%s errors=%s", res.theme, res.video, res.end_blobs, res.errors
        )
        return 0
    res = run(client, theme, Path(args.abstract), Path(args.out), args.candidates, args.skip_video)
    logger.info("%s: video=%s end=%s errors=%s", theme.key, res.video, res.end_blobs, res.errors)
    return 0


# --- keyframe mode (2026-09-08): one plate per wall contact, all referenced with timed clauses


def ball_track(abstract_dir: Path) -> np.ndarray:
    """Per-frame ball centre from the abstract clip (green pixels only)."""
    cap = cv2.VideoCapture(str(abstract_dir / "ground_truth.mp4"))
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        m = (hsv[..., 0] >= 40) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 70)
        ys, xs = np.nonzero(m)
        out.append((float(xs.mean()), float(ys.mean())))
    return np.array(out)


def rebound_frames(track: np.ndarray) -> list[int]:
    """Frames where the ball's velocity flips sign on either axis, plus first and last."""
    v = np.diff(track, axis=0)
    keys = [0]
    for i in range(1, len(v)):
        flip_x = np.sign(v[i, 0]) != np.sign(v[i - 1, 0]) and abs(v[i, 0]) > 0.5
        flip_y = np.sign(v[i, 1]) != np.sign(v[i - 1, 1]) and abs(v[i, 1]) > 0.5
        if (flip_x or flip_y) and i - keys[-1] > 2:
            keys.append(i)
    if keys[-1] != len(track) - 1:
        keys.append(len(track) - 1)
    return keys


def wall_edges(ground: np.ndarray) -> dict[str, int]:
    """Inner edges of the boards' yellow kick-plate in the ground plate."""
    hsv = cv2.cvtColor(np.clip(ground, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV)
    yellow = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 90)
    h, w = yellow.shape
    rows = np.nonzero(yellow[:, w // 2 - 20 : w // 2 + 20].any(axis=1))[0]
    cols = np.nonzero(yellow[h // 2 - 20 : h // 2 + 20, :].any(axis=0))[0]
    return {
        "top": int(rows[rows < h // 2].max()),
        "bottom": int(rows[rows > h // 2].min()),
        "left": int(cols[cols < w // 2].max()),
        "right": int(cols[cols > w // 2].min()),
    }


def snap_to_walls(
    centre: tuple[float, float], radius: int, edges: dict[str, int], border: tuple[int, int]
) -> tuple[int, int]:
    """Move a wall-contact centre so the ball rests on the plate's own boards."""
    x, y = centre
    lo, hi = border
    if abs(x - (lo + radius)) < 20:
        x = edges["left"] + radius + 2
    if abs(x - (hi - radius)) < 20:
        x = edges["right"] - radius - 2
    if abs(y - (lo + radius)) < 20:
        y = edges["top"] + radius + 2
    if abs(y - (hi - radius)) < 20:
        y = edges["bottom"] - radius - 2
    return int(round(x)), int(round(y))


def ball_sprite(
    plate_first: Path, start: tuple[int, int], radius: int
) -> tuple[np.ndarray, np.ndarray]:
    """The plate's ball pixels and their soft mask, at the start position."""
    plate_u8 = cv2.imread(str(plate_first))
    hsv = cv2.cvtColor(plate_u8, cv2.COLOR_BGR2HSV)
    green = ((hsv[..., 0] >= 45) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 70)).astype(np.uint8)
    near = np.zeros_like(green)
    cv2.circle(near, start, radius + 12, 1, -1)
    m = cv2.morphologyEx(green & near, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m = cv2.erode(m, np.ones((5, 5), np.uint8)).astype(np.float32)
    m = cv2.GaussianBlur(m, (5, 5), 0)
    return plate_u8.astype(np.float32), m


def make_keyframe_plates(
    plate_first: Path, ground: np.ndarray, start: tuple[int, int], radius: int,
    track: np.ndarray, keys: list[int], out: Path,
) -> list[Path]:  # fmt: skip
    """One plate per keyframe: the ball sprite at that frame's (wall-snapped) centre."""
    plate, m = ball_sprite(plate_first, start, radius)
    edges = wall_edges(ground)
    lo = int(track[:, 0].min() - radius)  # abstract inner border, from the track's extremes
    hi = int(max(track[:, 0].max(), track[:, 1].max()) + radius)
    lo = min(lo, int(track[:, 1].min() - radius))
    paths = []
    for n, k in enumerate(keys):
        c = tuple(track[k])
        dest_c = snap_to_walls(c, radius, edges, (lo, hi)) if n > 0 else start
        sprite = shift(plate, start, dest_c)
        mask = shift(m, start, dest_c)[..., None]
        img = ground * (1 - mask) + sprite * mask
        dest = out / f"plate_key_{n}.png"
        cv2.imwrite(str(dest), np.clip(img, 0, 255).astype(np.uint8))
        paths.append(dest)
    return paths


def prompt_keyframes(theme: Theme, keys: list[int], fps: float, hold_s: float) -> str:
    """Omni instruction referencing every keyframe plate with a timed clause."""
    n = len(keys)
    refs = ", ".join(f"<IMAGE_REF_{i}>" for i in range(n))
    clauses = []
    for i in range(n - 1):
        t0, t1 = keys[i] / fps, keys[i + 1] / fps
        what = "rolls in a straight line" if i < n - 2 else "rolls in a straight line and stops"
        clauses.append(
            f"[{t0:.1f}-{t1:.1f}s] the ball {what} from its position in <IMAGE_REF_{i}> to its "
            f"position in <IMAGE_REF_{i + 1}>"
            + (", rebounding off the boards there" if i < n - 2 else ", resting against the boards")
        )
    end_t = keys[-1] / fps
    return (
        "Edit this video. The input video is a flat diagram: a green disc inside a square border "
        "travels in straight lines, rebounds off the border several times, then stops touching "
        "the top wall and holds still. The small orange arrow at the very start is a diagram "
        "annotation, not an object, and must never appear. "
        f"{refs} are photographs of exactly the same scene, {theme.scene}, at successive moments "
        "of the video: the same rink, the same camera, only the green ball in a different place. "
        "Make the whole video look like these photographs, with the ball passing through exactly "
        "these positions at these times: "
        + "; ".join(clauses)
        + f"; [{end_t:.1f}-{end_t + hold_s:.1f}s] the ball stays still exactly as in "
        f"<IMAGE_REF_{n - 1}>. The ball spins as it rolls. The boards, the floor and the framing "
        "never change; the camera does not move or zoom. Do not add anything: no players, "
        "sticks, nets, goals, markings or text. Keep everything else the same."
    )


def run_keyframes(client, theme: Theme, abstract_dir: Path, out_root: Path) -> ThemeResult:
    """Keyframe mode on an existing first plate and ground plate."""
    out = out_root / theme.key
    res = ThemeResult(theme=theme.key + "_keyframes")
    start, _end, radius = read_state(abstract_dir)
    plate_first = out / "plate_first.png"
    ground = cv2.imread(str(out / "plate_ground.png")).astype(np.float32)
    track = ball_track(abstract_dir)
    keys = rebound_frames(track)
    plates = make_keyframe_plates(plate_first, ground, start, radius, track, keys, out)
    fps = 16.0
    res.prompt_video = prompt_keyframes(theme, keys, fps, HOLD_S)
    (out / "prompt_keyframes.txt").write_text(res.prompt_video)
    res.guide = str(make_guide(abstract_dir, out))
    logger.info("keyframes %s -> %d plates", keys, len(plates))
    video = out / "omni_keyframes.mp4"
    if not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work_kf", reference=plates,
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        res.video = str(video)
        res.end_blobs = end_state(video)
        rep = score_clip.score(video, abstract_dir, out, hold_frames=HOLD_FRAMES)
        res.verdict = rep["verdict"]
        res.verdict_reasons = rep["reasons"]
        logger.info(score_clip.summary_line(rep))
    (out / "result_keyframes.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


# --- composite-guide mode (2026-09-08): the guide is already photographic and exact


def make_composite_guide(
    plate_first: Path, ground: np.ndarray, start: tuple[int, int], radius: int,
    track: np.ndarray, out: Path, fps: float = 16.0,
) -> Path:  # fmt: skip
    """Ground plate + the plate's ball sprite at every abstract frame's centre (wall-snapped)."""
    dest = out / (
        "guide_composite_real.mp4" if "real" in plate_first.stem else "guide_composite.mp4"
    )
    plate, m = ball_sprite(plate_first, start, radius)
    edges = wall_edges(ground)
    lo = int(min(track[:, 0].min(), track[:, 1].min()) - radius)
    hi = int(max(track[:, 0].max(), track[:, 1].max()) + radius)
    h, w = ground.shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    frames = list(track) + [track[-1]] * int(HOLD_S * fps)
    for i, c in enumerate(frames):
        dest_c = start if i == 0 else snap_to_walls(tuple(c), radius, edges, (lo, hi))
        sprite = shift(plate, start, dest_c)
        mask = shift(m, start, dest_c)[..., None]
        shadow = contact_shadow(ground.shape[:2], dest_c, radius)[..., None]
        floor = ground * (1 - SHADOW_STRENGTH * shadow)
        img = floor * (1 - mask) + sprite * mask
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the composite guide")
    return dest


def prompt_polish(theme: Theme) -> str:
    """Omni instruction for a light polish of an already-correct clip.

    The composite already carries the ball's contact shadow; asking Omni for a shadow produced
    a detached one under the resting ball (2026-09-08), so the shadow is declared final.
    """
    return (
        "Edit this video. It is a photograph-quality clip of "
        f"{theme.scene}, in which a green ball rolls across the rink, rebounds off the boards "
        "several times and comes to rest against the top boards. <IMAGE_REF_0> is its first "
        "frame. Keep the video exactly as it is: the same rink, markings and boards, the same "
        "camera and framing, the ball at exactly the same position in every frame with exactly "
        "the same small contact shadow directly beneath it, the same timing. Change only this: "
        "the ball visibly spins as it rolls and has slight motion blur when it moves fast, while "
        "keeping its exact colour, size and smooth surface as in <IMAGE_REF_0>. Do not add or "
        "move any shadow. Do not add anything: no players, sticks, nets, goals, or text. Keep "
        "everything else the same."
    )


REALISM_INSTRUCTION = (
    "Using the provided image, add the real details of a dek-hockey rink while keeping the "
    "green ball exactly where it is, the same size and colour. On the floor, paint the rink "
    "markings: a red centre line across the middle, a blue centre face-off circle, two blue "
    "lines, and four red face-off circles with dots, all flat paint on the tiles, worn and "
    "scuffed. On the boards, add sponsor banners and a closed player gate in one side board. "
    "Outside the boards, a strip of concrete with a wooden bench. Do not place any object on "
    "the floor: no goals, nets, sticks, pucks, players, cones or other balls. Keep the camera, "
    "framing, boards and the ball exactly the same."
)


def make_real_plate(client, plate_first: Path, start: tuple[int, int], out: Path) -> Path:
    """Add rink markings and board details to the first plate; the ball must stay put."""
    dest = out / "plate_first_real.png"
    if not dest.exists():
        G.edit_image(
            client, plate_first, REALISM_INSTRUCTION, dest, image_size="1K", aspect_ratio="1:1"
        )
        img = cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE))
        cv2.imwrite(str(dest), img)
    img = cv2.imread(str(dest))
    ok, rep = gate_first(img, start)
    logger.info("realism plate gate: %s", rep)
    if not ok:
        raise RuntimeError(f"realism plate failed the gate: {rep}")
    return dest


def contact_shadow(shape: tuple[int, int], centre: tuple[int, int], radius: int) -> np.ndarray:
    """A soft elliptical darkening just below-right of the ball, on the floor plane."""
    m = np.zeros(shape, np.float32)
    cv2.ellipse(
        m,
        (centre[0] + 4, centre[1] + 6),
        (int(radius * 1.05), int(radius * 0.8)),
        0,
        0,
        360,
        1.0,
        -1,
    )
    return cv2.GaussianBlur(m, (0, 0), radius * 0.35)


@dataclass
class _Disc:
    centre: tuple[int, int]
    radius: int


def run_composite(
    client, theme: Theme, abstract_dir: Path, out_root: Path, realism: bool = False
) -> ThemeResult:
    """Composite-guide mode on an existing first plate and ground plate."""
    out = out_root / theme.key
    res = ThemeResult(theme=theme.key + ("_composite_real" if realism else "_composite"))
    start, _end, radius = read_state(abstract_dir)
    plate_first = out / "plate_first.png"
    if realism:
        plate_first = make_real_plate(client, plate_first, start, out)
        ground_path = out / "plate_ground_real.png"
        if not ground_path.exists():
            ground = make_ground_plate(
                client,
                plate_first,
                [_Disc(start, radius)],
                out / "_real",
                leftover=lambda img: hue_blobs(img, 45, 90, min_area=300),
            )
            cv2.imwrite(str(ground_path), np.clip(ground, 0, 255).astype(np.uint8))
        ground = cv2.imread(str(ground_path)).astype(np.float32)
    else:
        ground = cv2.imread(str(out / "plate_ground.png")).astype(np.float32)
    track = ball_track(abstract_dir)
    res.guide = str(make_composite_guide(plate_first, ground, start, radius, track, out))
    res.prompt_video = prompt_polish(theme)
    (out / "prompt_polish.txt").write_text(res.prompt_video)
    video = out / ("omni_polish_real.mp4" if realism else "omni_polish.mp4")
    if client is not None and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work_polish", reference=[plate_first],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        res.video = str(video)
        res.end_blobs = end_state(video)
        rep = score_clip.score(video, abstract_dir, out, hold_frames=HOLD_FRAMES)
        res.verdict = rep["verdict"]
        res.verdict_reasons = rep["reasons"]
        logger.info(score_clip.summary_line(rep))
    (out / "result_composite.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


if __name__ == "__main__":
    raise SystemExit(main())
