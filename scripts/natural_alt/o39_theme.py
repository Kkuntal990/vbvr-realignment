#!/usr/bin/env python3
"""O-39 (maze path) on the composite-guide Omni recipe (validated on O-15, 2026-09-08).

The abstract clip lays one yellow marker per frame along the solution path.  A marker
appearing by itself has no physical cause, so the natural twin gives the trail one: a robotic
lawnmower drives the route from its charging pad (the green start) to the red flag (the goal),
and the trail is the freshly mown, lighter stripe it leaves.  Same cells, same timing.

Steps: Nano Banana first plate (gated: red flag at the goal cell, no yellow anywhere) ->
Nano Banana ground plate (mower removed) -> deterministic composite guide (mown cells lighten
in the abstract's own order and timing; the plate's mower sprite drives cell to cell, rotated
to its heading) -> Omni polish that owns only the mower's motion detail.

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/o39_theme.py --polish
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
from o15_theme import hue_blobs  # noqa: E402
from o17_themes import SIZE, ThemeResult, end_state, make_ground_plate  # noqa: E402

logger = logging.getLogger(__name__)

HOLD_S = 1.0
POSITION_TOL_PX = 60
MOWN_LIGHTEN = 1.65  # brightness gain of a mown cell (grass here is dark, V ~48)
MOWN_INSET = 0.12  # fraction of the cell left unmown at each side


@dataclass
class Theme:
    """One natural staging of O-39."""

    key: str
    scene: str
    paths: str
    walls: str
    start: str
    goal: str
    mover_word: str


THEMES: dict[str, Theme] = {
    "hedge_maze_mower": Theme(
        key="hedge_maze_mower",
        scene="a formal garden hedge maze seen from directly above",
        paths="neatly kept lawn grass, slightly long and uncut, covering every pathway",
        walls="dense, dark green, squarely clipped hedges of exactly the same layout",
        start=(
            "a compact white robotic lawnmower parked on a small green charging pad, the mower "
            "and pad together exactly the same size and position as the circle"
        ),
        goal="a small red flag on a short pole standing on the grass, at exactly the same position",
        mover_word="white robotic lawnmower",
    ),
}


@dataclass
class MazeState:
    """The maze's latent state in pixel units."""

    cell_px: float
    start: tuple[int, int]
    goal: tuple[int, int]
    path_cells: list[tuple[int, int]]  # (row, col)
    reveal: list[int]  # number of path cells revealed at each abstract frame
    wall_cells: list[tuple[int, int]]

    def centre(self, cell: tuple[int, int]) -> tuple[int, int]:
        r, c = cell
        return int(round(c * self.cell_px + self.cell_px / 2)), int(
            round(r * self.cell_px + self.cell_px / 2)
        )


def read_state(abstract_dir: Path) -> MazeState:
    """Cells from the metadata; the reveal schedule from the abstract clip's marker count."""
    meta = json.loads((abstract_dir / "metadata.json").read_text())
    p = meta["parameters"]
    n = int(p["grid_size"])
    cell_px = SIZE / n
    objs = {o["symbol"]: o for o in p["objects"]}
    path = [tuple(int(v) for v in rc) for rc in objs["path"]["positions"]]
    cap = cv2.VideoCapture(str(abstract_dir / "ground_truth.mp4"))
    reveal = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        y = ((hsv[..., 0] >= 20) & (hsv[..., 0] <= 35) & (hsv[..., 1] > 120)).astype(np.uint8)
        k, _, st, _ = cv2.connectedComponentsWithStats(y)
        reveal.append(min(len(path), sum(1 for i in range(1, k) if st[i, 4] > 80)))
    grid = np.array(p["grid"])
    walls = [(r, c) for r in range(n) for c in range(n) if grid[r, c] == 0]
    st_ = MazeState(cell_px, (0, 0), (0, 0), path, reveal, walls)
    st_.start = st_.centre(tuple(objs["start"]["position"]))
    st_.goal = st_.centre(tuple(objs["end"]["position"]))
    return st_


def prompt_first(theme: Theme) -> str:
    """VIPE-style element-by-element instruction for the first plate."""
    return (
        "Transform this diagram into a realistic photograph taken from directly above, without "
        f"changing the camera perspective. The scene is {theme.scene}. "
        f"Replace the white pathways with {theme.paths}. "
        f"Replace the dark walls with {theme.walls}, every wall segment in exactly the same "
        "place, the same thickness, the only structure. "
        f"Replace the green circle with {theme.start}. "
        f"Replace the red flag symbol with {theme.goal}. "
        "No people, tools, benches, other mowers, stripes, markers or text. Keep every object at "
        "exactly the same position, size and count as in the source. Do not add anything else."
    )


def gate_first(img: np.ndarray, state: MazeState) -> tuple[bool, dict]:
    """Red object at the goal, nothing yellow (no trail drawn), a non-grass object at the start."""
    red = hue_blobs(img, 0, 8, min_area=150) + hue_blobs(img, 170, 180, min_area=150)
    yellow = hue_blobs(img, 20, 35, min_area=300)
    err = min(
        (float(np.hypot(c[0] - state.goal[0], c[1] - state.goal[1])) for c, _ in red),
        default=float("inf"),
    )
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    r = int(state.cell_px * 0.45)
    x, y = state.start
    patch_s = hsv[max(y - r, 0) : y + r, max(x - r, 0) : x + r, 1]
    start_has_object = float((patch_s < 60).mean()) > 0.15  # white mower = low saturation
    blocked, opened = structure_errors(img, state)
    ok = (
        err <= POSITION_TOL_PX
        and not yellow
        and start_has_object
        and opened == 0
        and blocked <= MAX_BLOCKED_CELLS
    )
    return ok, {
        "goal_error_px": err,
        "yellow_blobs": len(yellow),
        "start_low_sat_frac": float((patch_s < 60).mean()),
        "wall_cells_open": opened,
        "path_cells_blocked": blocked,
    }


TEXTURE_THRESHOLD = 85.0  # Laplacian std: hedge ~111, grass ~55 (measured 2026-09-08)
MAX_BLOCKED_CELLS = 3


def cell_texture(gray: np.ndarray, state: MazeState, cell: tuple[int, int]) -> float:
    """Laplacian std of the inner 40% of a cell -- hedge foliage is far busier than lawn."""
    r, c = cell
    cp = state.cell_px
    x0, y0 = int(c * cp + cp * 0.3), int(r * cp + cp * 0.3)
    x1, y1 = int(c * cp + cp * 0.7), int(r * cp + cp * 0.7)
    return float(cv2.Laplacian(gray[y0:y1, x0:x1], cv2.CV_64F).std())


def structure_errors(img: np.ndarray, state: MazeState) -> tuple[int, int]:
    """(solution-path cells that read as hedge, wall cells that read as grass).

    Brightness cannot tell hedge from grass here (V 82 vs 78); texture can.  The start cell
    is excluded because the mower sits on it.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(float)
    blocked = sum(
        1 for rc in state.path_cells[1:] if cell_texture(gray, state, rc) > TEXTURE_THRESHOLD
    )
    opened = sum(1 for rc in state.wall_cells if cell_texture(gray, state, rc) < TEXTURE_THRESHOLD)
    return blocked, opened


def mower_sprite(
    plate: np.ndarray, ground: np.ndarray, start: tuple[int, int], cell_px: float
) -> tuple[np.ndarray, np.ndarray]:
    """The mower's pixels: what differs from the ground plate near the start, minus the pad."""
    diff = np.abs(plate.astype(np.int32) - ground.astype(np.int32)).sum(-1)
    near = np.zeros(diff.shape, np.uint8)
    cv2.circle(near, start, int(cell_px * 0.6), 1, -1)
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
    not_green = ~((hsv[..., 0] >= 35) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 60))
    m = ((diff > 60) & near.astype(bool) & not_green).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if k > 1:
        keep = 1 + int(np.argmax(st[1:, 4]))
        m = (lab == keep).astype(np.uint8)
    m = cv2.GaussianBlur(m.astype(np.float32), (5, 5), 0)
    return plate.astype(np.float32), m


def place_sprite(
    sprite: np.ndarray,
    mask: np.ndarray,
    src: tuple[int, int],
    dst: tuple[int, int],
    angle_deg: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Rotate the sprite about ``src`` by ``angle_deg`` and move it to ``dst``."""
    rot = cv2.getRotationMatrix2D(src, angle_deg, 1.0)
    rot[0, 2] += dst[0] - src[0]
    rot[1, 2] += dst[1] - src[1]
    h, w = mask.shape
    return (
        cv2.warpAffine(sprite, rot, (w, h)),
        cv2.warpAffine(mask, rot, (w, h)),
    )


def ground_from_first_plate(
    plate_first: Path, nb_ground: np.ndarray, state: MazeState, out: Path
) -> np.ndarray:
    """First plate with the mower inpainted away; the pad and everything else untouched."""
    plate = cv2.imread(str(plate_first))
    _, m = mower_sprite(plate, nb_ground.astype(np.uint8), state.start, state.cell_px)
    hole = cv2.dilate((m > 0.3).astype(np.uint8), np.ones((5, 5), np.uint8)) * 255
    ground = cv2.inpaint(plate, hole, 7, cv2.INPAINT_TELEA)
    cv2.imwrite(str(out / "plate_ground_used.png"), ground)
    return ground.astype(np.float32)


def mown_texture(ground: np.ndarray) -> np.ndarray:
    """What the lawn looks like freshly mown: lighter, slightly less saturated, smoother."""
    hsv = cv2.cvtColor(np.clip(ground, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(
        np.float32
    )
    hsv[..., 1] *= 0.7
    hsv[..., 2] = np.clip(hsv[..., 2] * MOWN_LIGHTEN, 0, 255)
    lit = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    smooth = cv2.GaussianBlur(lit, (0, 0), 1.5)
    return 0.5 * lit + 0.5 * smooth


def mown_mask(state: MazeState, n_cells: int) -> np.ndarray:
    """Soft mask of the first ``n_cells`` path cells, inset so the hedges stay untouched."""
    m = np.zeros((SIZE, SIZE), np.float32)
    inset = int(state.cell_px * MOWN_INSET)
    for r, c in state.path_cells[:n_cells]:
        x0, y0 = int(c * state.cell_px) + inset, int(r * state.cell_px) + inset
        x1, y1 = int((c + 1) * state.cell_px) - inset, int((r + 1) * state.cell_px) - inset
        cv2.rectangle(m, (x0, y0), (x1, y1), 1.0, -1)
    return cv2.GaussianBlur(m, (0, 0), state.cell_px * 0.08)


def make_composite_guide(
    plate_first: Path, ground: np.ndarray, state: MazeState, out: Path, fps: float = 16.0
) -> Path:
    """Mown stripe grows cell by cell on the abstract's schedule; the mower drives its head."""
    dest = out / "guide_composite.mp4"
    plate_u8 = cv2.imread(str(plate_first))
    sprite, m = mower_sprite(plate_u8, ground.astype(np.uint8), state.start, state.cell_px)
    # the sprite as drawn faces "up"; heading 0 deg = +x, so rotate by (heading - 90)
    h, w = ground.shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    mown_look = mown_texture(ground)
    schedule = list(state.reveal) + [state.reveal[-1]] * int(HOLD_S * fps)
    prev_heading = 90.0
    for n in schedule:
        head_cell = state.path_cells[max(n - 1, 0)]
        pos = state.centre(head_cell)
        if n >= 2:
            a, b = state.centre(state.path_cells[n - 2]), pos
            prev_heading = float(np.degrees(np.arctan2(-(b[1] - a[1]), b[0] - a[0])))
        # the ground already lightened where mown
        mm = mown_mask(state, n)[..., None]
        floor = ground * (1 - mm) + mown_look * mm
        spr, msk = place_sprite(sprite, m, state.start, pos, prev_heading - 90.0)
        img = floor * (1 - msk[..., None]) + spr * msk[..., None]
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the composite guide")
    return dest


def prompt_polish(theme: Theme) -> str:
    """Omni instruction for a light polish of the already-correct composite."""
    return (
        f"Edit this video. It is a photograph-quality clip of {theme.scene}, in which a "
        f"{theme.mover_word} drives along the grass pathways from its charging pad to a red flag, "
        "leaving a freshly mown, lighter stripe of grass behind it. <IMAGE_REF_0> is its first "
        "frame. Keep the video exactly as it is: the same maze, hedges, camera and framing, the "
        "mower at exactly the same position and heading in every frame, the mown stripe covering "
        "exactly the same cells at the same moments, the same timing. Change only this: the "
        "mower's wheels turn and it sits naturally on the grass with a small soft shadow directly "
        "beneath it, and the mown stripe shows fine mowing lines. Do not add or move anything "
        "else: no people, tools, other mowers, markers, flags or text. Keep everything else the "
        "same."
    )


@dataclass
class _Disc:
    centre: tuple[int, int]
    radius: int


def run(
    client, theme: Theme, abstract_dir: Path, out_root: Path, n: int, polish: bool
) -> ThemeResult:
    """Run the recipe for one theme."""
    out = out_root / theme.key
    out.mkdir(parents=True, exist_ok=True)
    res = ThemeResult(theme=theme.key)
    state = read_state(abstract_dir)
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
            ok, rep = gate_first(img, state)
            rep.update({"path": str(dest), "ok": ok})
            res.first_candidates.append(rep)
            logger.info("candidate %d: %s", i, rep)
            if ok and (best is None or rep["goal_error_px"] < best[0]):
                best = (rep["goal_error_px"], dest)
        if best is None:
            res.errors.append("no first-plate candidate passed the gate")
            (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
            return res
        cv2.imwrite(str(plate_first), cv2.imread(str(best[1])))
    res.plate_first = str(plate_first)
    ground = make_ground_plate(
        client,
        plate_first,
        [_Disc(state.start, int(state.cell_px * 0.5))],
        out,
        leftover=lambda img: [],  # the mower is white; validated visually, nothing to count
        instruction=(
            "Using the provided image, remove only the small white robotic lawnmower, leaving its "
            "green charging pad and the lawn exactly as they are. Keep everything else exactly "
            "the same: the hedges, the red flag, the camera, the framing and the lighting."
        ),
    )
    # the first plate IS the ground everywhere except under the mower: inpaint the mower's
    # footprint from its own pad, and use Nano Banana's removal only to locate that footprint
    # (2026-09-08: Nano Banana relocated the charging pad to a corner while removing the mower)
    ground = ground_from_first_plate(plate_first, ground, state, out)
    res.guide = str(make_composite_guide(plate_first, ground, state, out))
    res.prompt_video = prompt_polish(theme)
    (out / "prompt_polish.txt").write_text(res.prompt_video)
    video = out / "omni_polish.mp4"
    if polish and client is not None and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work", reference=[plate_first],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        enforced = enforce_polish(Path(res.guide), video, state, out)
        res.video = str(enforced)
        res.end_blobs = end_state(enforced)
    (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", default="hedge_maze_mower", choices=list(THEMES))
    parser.add_argument("--abstract", default="/tmp/abstract/O-39/00/abstract")
    parser.add_argument("--out", default="/tmp/omni_steps/O-39")
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--polish", action="store_true", help="run the Omni polish")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--v2", action="store_true", help="long grass, continuous cut line, one mower"
    )
    parser.add_argument(
        "--rover", action="store_true", help="six-wheeled rover instead of the mower"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    theme = THEMES[args.theme]
    if args.dry_run:
        print(prompt_first(theme), "\n--\n", prompt_polish(theme))
        return 0
    client = G.make_client(timeout_ms=1_500_000)
    if args.rover:
        res = run_rover(client, theme, Path(args.abstract), Path(args.out), args.polish)
        logger.info(
            "%s: video=%s report=%s errors=%s", res.theme, res.video, res.end_blobs, res.errors
        )
        return 0
    if args.v2:
        res = run_v2(client, theme, Path(args.abstract), Path(args.out), args.polish)
        logger.info(
            "%s: video=%s report=%s errors=%s", res.theme, res.video, res.end_blobs, res.errors
        )
        return 0
    res = run(client, theme, Path(args.abstract), Path(args.out), args.candidates, args.polish)
    logger.info("%s: video=%s errors=%s", theme.key, res.video, res.errors)
    return 0


# --- enforcement (2026-09-08): Omni added a second mower; generative pixels are allowed only
# where the composite itself changes (the mower's neighbourhood and the mown cells)


def enforce_polish(
    composite: Path, polished: Path, state: MazeState, out: Path, halo_px: int = 70
) -> Path:
    """Composite everywhere except around the mower and on the mown cells."""

    def frames(p: Path) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(p))
        fs = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            fs.append(f)
        return fs

    c_frames, p_frames = frames(composite), frames(polished)
    h, w = c_frames[0].shape[:2]
    p_frames = [cv2.resize(f, (w, h)) if f.shape[:2] != (h, w) else f for f in p_frames]
    dest = out / "omni_polish_enforced.mp4"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", "16", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    n_c, n_p = len(c_frames), len(p_frames)
    schedule = list(state.reveal) + [state.reveal[-1]] * (n_c - len(state.reveal))
    for i, cf in enumerate(c_frames):
        pf = p_frames[min(n_p - 1, int(round(i / max(n_c - 1, 1) * (n_p - 1))))].astype(np.float32)
        n = schedule[i]
        head = state.centre(state.path_cells[max(n - 1, 0)])
        # halo only: allowing the mown cells let Omni park a second mower on the trail
        allowed = np.zeros((h, w), np.float32)
        cv2.circle(allowed, head, halo_px, 1.0, -1)
        allowed = cv2.GaussianBlur(np.clip(allowed, 0, 1), (0, 0), 6)[..., None]
        merged = cf.astype(np.float32) * (1 - allowed) + pf * allowed
        proc.stdin.write(np.clip(merged, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the enforced clip")
    return dest


# --- v2 (2026-09-08, owner review): long uncut grass, a continuous swept cut line, one mower

LONG_GRASS_INSTRUCTION = (
    "Using the provided image, make the lawn grass on every pathway long, lush, uncut and deep "
    "green, clearly in need of mowing, with a soft uneven surface. Keep everything else exactly "
    "the same: the hedges in exactly the same places, the white robotic lawnmower on its green "
    "charging pad, the red flag, the camera, the framing and the lighting. Do not add anything."
)
MOWER_WIDTH_FRAC = 0.55  # cut width as a fraction of a cell


def make_long_grass_plate(client, plate_first: Path, state: MazeState, out: Path) -> Path:
    """The accepted plate with tall uncut grass; gated for structure and the mower's position."""
    dest = out / "plate_first_long.png"
    if not dest.exists():
        G.edit_image(
            client, plate_first, LONG_GRASS_INSTRUCTION, dest, image_size="1K", aspect_ratio="1:1"
        )
        cv2.imwrite(str(dest), cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE)))
    img = cv2.imread(str(dest))
    ok, rep = gate_first(img, state)
    logger.info("long-grass plate gate: %s", rep)
    if not ok:
        raise RuntimeError(f"long-grass plate failed the gate: {rep}")
    return dest


def progress_curve(state: MazeState, n_frames: int) -> np.ndarray:
    """Continuous path progress (in cells) per frame, following the abstract's reveal count."""
    reveal = np.array(state.reveal, dtype=float)
    # linear fit through the reveal count so the sweep is smooth, clipped to the path length
    idx = np.arange(len(reveal))
    moving = reveal > 0
    slope, intercept = np.polyfit(idx[moving], reveal[moving], 1)
    prog = np.clip(slope * np.arange(n_frames) + intercept, 0, len(state.path_cells) - 1)
    return prog


def point_on_path(state: MazeState, s: float) -> tuple[tuple[float, float], float]:
    """Position and heading (deg, +x = 0, CCW) at path progress ``s`` (cells)."""
    i = int(np.floor(s))
    i = min(i, len(state.path_cells) - 2)
    a = np.array(state.centre(state.path_cells[i]), float)
    b = np.array(state.centre(state.path_cells[i + 1]), float)
    t = float(np.clip(s - i, 0, 1))
    p = a + (b - a) * t
    heading = float(np.degrees(np.arctan2(-(b[1] - a[1]), b[0] - a[0])))
    return (float(p[0]), float(p[1])), heading


def swept_mask(state: MazeState, s: float) -> np.ndarray:
    """The stripe the mower has cut so far: the path polyline up to ``s``, mower-wide."""
    m = np.zeros((SIZE, SIZE), np.float32)
    if s <= 0:
        return m
    pts = [state.centre(c) for c in state.path_cells[: int(np.floor(s)) + 1]]
    head, _ = point_on_path(state, s)
    pts.append((int(round(head[0])), int(round(head[1]))))
    width = int(state.cell_px * MOWER_WIDTH_FRAC)
    cv2.polylines(m, [np.array(pts, np.int32)], False, 1.0, width, lineType=cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), 2)


def make_composite_guide_v2(
    plate_first: Path, ground: np.ndarray, state: MazeState, out: Path, fps: float = 16.0
) -> Path:
    """Continuous sweep: the cut line grows behind a mower that moves smoothly along the path."""
    dest = out / "guide_composite_v2.mp4"
    plate_u8 = cv2.imread(str(plate_first))
    sprite, m = mower_sprite(plate_u8, ground.astype(np.uint8), state.start, state.cell_px)
    mown_look = mown_texture(ground)
    h, w = ground.shape[:2]
    n_frames = len(state.reveal) + int(HOLD_S * fps)
    prog = progress_curve(state, len(state.reveal))
    prog = np.concatenate([prog, np.full(n_frames - len(prog), prog[-1])])
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    heading = 90.0
    for s in prog:
        pos, hd = point_on_path(state, float(s))
        if s > 0.05:
            heading = hd
        mm = swept_mask(state, float(s))[..., None]
        floor = ground * (1 - mm) + mown_look * mm
        spr, msk = place_sprite(
            sprite, m, state.start, (int(round(pos[0])), int(round(pos[1]))), heading - 90.0
        )
        img = floor * (1 - msk[..., None]) + spr * msk[..., None]
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the composite guide")
    (out / "progress_v2.json").write_text(json.dumps([float(x) for x in prog]))
    return dest


def white_objects(img: np.ndarray, region: np.ndarray | None = None) -> int:
    """Count of white (mower-like) blobs, optionally inside a region mask."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 1] < 70) & (hsv[..., 2] > 140)).astype(np.uint8)
    if region is not None:
        m &= region.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    return sum(1 for i in range(1, n) if st[i, 4] > 60)


def enforce_polish_v2(
    composite: Path, polished: Path, state: MazeState, out: Path, margin_px: int = 24
) -> tuple[Path, dict]:
    """Composite everywhere except a tight halo round the real mower, and only in frames where
    Omni's halo holds exactly one mower; otherwise the composite frame is used as is."""

    def frames(p: Path) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(p))
        fs = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            fs.append(f)
        return fs

    c_frames, p_frames = frames(composite), frames(polished)
    h, w = c_frames[0].shape[:2]
    p_frames = [cv2.resize(f, (w, h)) if f.shape[:2] != (h, w) else f for f in p_frames]
    prog = json.loads((out / "progress_v2.json").read_text())
    dest = out / "omni_polish_v2_enforced.mp4"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", "16", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    n_c, n_p = len(c_frames), len(p_frames)
    radius = int(state.cell_px * 0.5) + margin_px
    used, fell_back, extras_after = 0, 0, 0
    for i, cf in enumerate(c_frames):
        pf = p_frames[min(n_p - 1, int(round(i / max(n_c - 1, 1) * (n_p - 1))))]
        pos, _ = point_on_path(state, float(prog[min(i, len(prog) - 1)]))
        halo = np.zeros((h, w), np.float32)
        cv2.circle(halo, (int(round(pos[0])), int(round(pos[1]))), radius, 1.0, -1)
        ok_frame = white_objects(pf, halo > 0.5) == 1
        if ok_frame:
            soft = cv2.GaussianBlur(halo, (0, 0), 5)[..., None]
            merged = cf.astype(np.float32) * (1 - soft) + pf.astype(np.float32) * soft
            used += 1
        else:
            merged = cf.astype(np.float32)
            fell_back += 1
        out_frame = np.clip(merged, 0, 255).astype(np.uint8)
        extras_after += max(0, white_objects(out_frame) - 1)
        proc.stdin.write(out_frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the enforced clip")
    report = {
        "frames_polished": used,
        "frames_fell_back": fell_back,
        "extra_objects_after": extras_after,
    }
    logger.info("enforce v2: %s", report)
    return dest, report


def run_v2(client, theme: Theme, abstract_dir: Path, out_root: Path, polish: bool) -> ThemeResult:
    """Owner-reviewed v2 on an existing accepted first plate."""
    out = out_root / theme.key
    res = ThemeResult(theme=theme.key + "_v2")
    state = read_state(abstract_dir)
    plate_long = make_long_grass_plate(client, out / "plate_first.png", state, out)
    res.plate_first = str(plate_long)
    nb_ground = make_ground_plate(
        client,
        plate_long,
        [_Disc(state.start, int(state.cell_px * 0.5))],
        out / "_v2",
        leftover=lambda img: [],
        instruction=(
            "Using the provided image, remove only the small white robotic lawnmower, leaving its "
            "green charging pad and the lawn exactly as they are. Keep everything else exactly "
            "the same: the hedges, the red flag, the camera, the framing and the lighting."
        ),
    )
    ground = ground_from_first_plate(plate_long, nb_ground, state, out / "_v2")
    res.guide = str(make_composite_guide_v2(plate_long, ground, state, out))
    res.prompt_video = prompt_polish(theme)
    video = out / "omni_polish_v2.mp4"
    if polish and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work_v2", reference=[plate_long],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        enforced, report = enforce_polish_v2(Path(res.guide), video, state, out)
        res.video = str(enforced)
        res.end_blobs = [report]
    (out / "result_v2.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


# --- rover (owner, 2026-09-09): "regenerate the mower video with an actual rover"

ROVER_INSTRUCTION = (
    "Using the provided image, turn the flat grey rectangle on the grass into a six-wheeled "
    "exploration rover seen from directly above, of exactly the rectangle's size, position and "
    "orientation: a boxy grey-and-white body with a solar-panel deck, six dark wheels on rocker "
    "arms along its two long sides, facing up the image, casting a soft shadow on the grass. It "
    "must fit entirely inside the grass pathway and not touch the hedges. Keep everything else "
    "exactly the same: the hedges, the long grass, the red flag, the camera, the framing and the "
    "lighting. Do not add anything else."
)
ROVER_SIZE_FRAC = (0.92, 1.2)  # rover width, length as fractions of a cell (fills the path)
ROVER_ALONE_INSTRUCTION = (
    "A six-wheeled exploration rover photographed from directly above, centred, filling most of "
    "the frame: a boxy grey-and-white body with a solar-panel deck, six dark wheels on rocker "
    "arms along its two long sides, its long axis vertical, front at the top, on a flat lawn of "
    "long green grass that fills the whole frame, soft daylight, casting a soft shadow to its "
    "lower right. Nothing else in the frame."
)


def rover_cutout(client, out: Path) -> tuple[np.ndarray, np.ndarray]:
    """The rover (with shadow) cut from a plain-grass render: pixels that are not grass."""
    src = out / "rover_alone.png"
    if not src.exists():
        # a blank green canvas is the "image to edit" so the instruction is a generation
        blank = out / "_blank_grass.png"
        cv2.imwrite(str(blank), np.full((SIZE, SIZE, 3), (60, 140, 70), np.uint8))
        G.edit_image(
            client, blank, ROVER_ALONE_INSTRUCTION, src, image_size="1K", aspect_ratio="1:1"
        )
        cv2.imwrite(str(src), cv2.resize(cv2.imread(str(src)), (SIZE, SIZE)))
    img = cv2.imread(str(src))
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    grass = (hsv[..., 0] >= 30) & (hsv[..., 0] <= 95) & (hsv[..., 1] > 50) & (hsv[..., 2] > 40)
    m = (~grass).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    m = cv2.dilate(m, np.ones((7, 7), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = 1 + int(np.argmax(st[1:, 4]))
    m = (lab == keep).astype(np.uint8)
    ys, xs = np.nonzero(m)
    crop = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    return img[crop], m[crop].astype(np.float32)


def place_rover_sprite(client, ground: np.ndarray, state: MazeState, out: Path) -> np.ndarray:
    """Ground + the rover cut-out scaled to ROVER_SIZE_FRAC of a cell, at the start, facing up."""
    sprite, mask = rover_cutout(client, out)
    target_w = state.cell_px * ROVER_SIZE_FRAC[0]
    scale = target_w / sprite.shape[1]
    sprite = cv2.resize(sprite, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, (sprite.shape[1], sprite.shape[0]), interpolation=cv2.INTER_AREA)
    mask = cv2.GaussianBlur(mask, (3, 3), 0)
    h, w = sprite.shape[:2]
    x0, y0 = state.start[0] - w // 2, state.start[1] - h // 2
    plate = ground.astype(np.float32).copy()
    roi = plate[y0 : y0 + h, x0 : x0 + w]
    roi[:] = roi * (1 - mask[..., None]) + sprite.astype(np.float32) * mask[..., None]
    full_mask = np.zeros(ground.shape[:2], np.float32)
    full_mask[y0 : y0 + h, x0 : x0 + w] = mask
    np.save(str(out / "rover_mask.npy"), full_mask)
    return np.clip(plate, 0, 255).astype(np.uint8)


def flat_rover_placeholder(
    plate_long: Path, ground_long: np.ndarray, state: MazeState, out: Path
) -> Path:
    """The long-grass plate with the mower gone and a flat grey rover-sized box at the start."""
    img = ground_long.astype(np.uint8).copy()
    w = int(state.cell_px * ROVER_SIZE_FRAC[0] / 2)
    h = int(state.cell_px * ROVER_SIZE_FRAC[1] / 2)
    x, y = state.start
    cv2.rectangle(img, (x - w, y - h), (x + w, y + h), (120, 118, 112), -1)
    dest = out / "flat_rover.png"
    cv2.imwrite(str(dest), img)
    return dest


ROVER_KEY = "hedge_maze_rover"


def rover_sprite(
    plate: np.ndarray, ground: np.ndarray, start: tuple[int, int], cell_px: float
) -> tuple[np.ndarray, np.ndarray]:
    """The rover AND its shadow: everything that differs from the ground near the start."""
    diff = np.abs(plate.astype(np.int32) - ground.astype(np.int32)).sum(-1)
    near = np.zeros(diff.shape, np.uint8)
    cv2.circle(near, start, int(cell_px * 0.8), 1, -1)
    m = ((diff > 45) & near.astype(bool)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if k > 1:
        keep = 1 + int(np.argmax(st[1:, 4]))
        m = (lab == keep).astype(np.uint8)
    m = cv2.GaussianBlur(m.astype(np.float32), (7, 7), 0)
    return plate.astype(np.float32), m


def prompt_polish_rover(theme: Theme) -> str:
    """Polish prompt for the rover clip."""
    return (
        f"Edit this video. It is a photograph-quality clip of {theme.scene}, in which a "
        "six-wheeled exploration rover drives along the grass pathways from its pad to a red "
        "flag, pressing the long grass flat behind it into a lighter track. <IMAGE_REF_0> is "
        "its first frame. Keep the video exactly as it is: the same maze, hedges, camera and "
        "framing, the rover at exactly the same position and heading in every frame, the "
        "flattened track covering exactly the same ground at the same moments, the same timing. "
        "Change only this: the rover's six wheels turn as it moves and its rocker arms flex "
        "slightly over the grass, its shadow stays attached beneath it, and the flattened track "
        "shows pressed grass texture. Do not add or move anything else: no people, other "
        "vehicles, markers, flags or text. Keep everything else the same."
    )


def make_composite_guide_rover(
    plate: Path, ground: np.ndarray, state: MazeState, out: Path, fps: float = 16.0
) -> Path:
    """Continuous sweep with the rover+shadow sprite; the track is flattened grass."""
    dest = out / "guide_composite_rover.mp4"
    plate_u8 = cv2.imread(str(plate))
    sprite = plate_u8.astype(np.float32)
    m = np.load(str(out / "rover_mask.npy"))
    look = mown_texture(ground)
    h, w = ground.shape[:2]
    n_frames = len(state.reveal) + int(HOLD_S * fps)
    prog = progress_curve(state, len(state.reveal))
    prog = np.concatenate([prog, np.full(n_frames - len(prog), prog[-1])])
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    heading = 90.0
    for s in prog:
        pos, hd = point_on_path(state, float(s))
        if s > 0.05:
            heading = hd
        mm = swept_mask(state, float(s))[..., None]
        floor = ground * (1 - mm) + look * mm
        spr, msk = place_sprite(
            sprite, m, state.start, (int(round(pos[0])), int(round(pos[1]))), heading - 90.0
        )
        img = floor * (1 - msk[..., None]) + spr * msk[..., None]
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the composite guide")
    (out / "progress_rover.json").write_text(json.dumps([float(x) for x in prog]))
    return dest


def enforce_rover(
    composite: Path,
    polished: Path,
    state: MazeState,
    out: Path,
    margin_px: int = 30,
    min_corr: float = 0.5,
) -> tuple[Path, dict]:
    """Composite everywhere but a halo round the rover; Omni's halo is accepted per frame only
    when it still resembles the composite's rover (normalised correlation), so an invented
    object or a vanished rover falls back to the composite."""

    def frames(p: Path) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(p))
        fs = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            fs.append(f)
        return fs

    c_frames, p_frames = frames(composite), frames(polished)
    h, w = c_frames[0].shape[:2]
    p_frames = [cv2.resize(f, (w, h)) if f.shape[:2] != (h, w) else f for f in p_frames]
    prog = json.loads((out / "progress_rover.json").read_text())
    dest = out / "omni_rover_enforced.mp4"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", "16", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    n_c, n_p = len(c_frames), len(p_frames)
    radius = int(state.cell_px * 0.6) + margin_px
    used, fell_back, corrs = 0, 0, []
    for i, cf in enumerate(c_frames):
        pf = p_frames[min(n_p - 1, int(round(i / max(n_c - 1, 1) * (n_p - 1))))]
        pos, _ = point_on_path(state, float(prog[min(i, len(prog) - 1)]))
        cx, cy = int(round(pos[0])), int(round(pos[1]))
        x0, x1 = max(cx - radius, 0), min(cx + radius, w)
        y0, y1 = max(cy - radius, 0), min(cy + radius, h)
        a = cv2.cvtColor(cf[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        b = cv2.cvtColor(pf[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        a -= a.mean()
        b -= b.mean()
        corr = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))
        corrs.append(corr)
        halo = np.zeros((h, w), np.float32)
        cv2.circle(halo, (cx, cy), radius, 1.0, -1)
        if corr >= min_corr:
            soft = cv2.GaussianBlur(halo, (0, 0), 6)[..., None]
            merged = cf.astype(np.float32) * (1 - soft) + pf.astype(np.float32) * soft
            used += 1
        else:
            merged = cf.astype(np.float32)
            fell_back += 1
        proc.stdin.write(np.clip(merged, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the enforced clip")
    report = {
        "frames_polished": used,
        "frames_fell_back": fell_back,
        "halo_corr_mean": float(np.mean(corrs)),
        "halo_corr_min": float(np.min(corrs)),
    }
    logger.info("enforce rover: %s", report)
    return dest, report


def run_rover(
    client, theme: Theme, abstract_dir: Path, out_root: Path, polish: bool
) -> ThemeResult:
    """Rover staging on the accepted long-grass plate."""
    out = out_root / theme.key
    res = ThemeResult(theme=ROVER_KEY)
    state = read_state(abstract_dir)
    plate = out / "plate_first_rover.png"
    if not plate.exists():
        # Nano Banana will not respect a placement box (10 draws: 2-cell-wide rovers over the
        # hedge, or a mis-scaled one), so the rover is rendered ALONE on plain grass, cut out,
        # scaled to the pathway and placed by code -- and the ground plate is v2's, untouched
        ground_long = cv2.imread(str(out / "_v2" / "plate_ground_used.png"))
        plate_img = place_rover_sprite(client, ground_long, state, out)
        cv2.imwrite(str(plate), plate_img)
    img = cv2.imread(str(plate))
    blocked, opened = structure_errors(img, state)
    red = hue_blobs(img, 0, 8, min_area=150) + hue_blobs(img, 170, 180, min_area=150)
    goal_err = min(
        (float(np.hypot(c[0] - state.goal[0], c[1] - state.goal[1])) for c, _ in red),
        default=float("inf"),
    )
    logger.info("rover plate: blocked=%d opened=%d goal_err=%.0f", blocked, opened, goal_err)
    if opened or blocked > MAX_BLOCKED_CELLS or goal_err > POSITION_TOL_PX:
        raise RuntimeError("rover plate failed the structure/goal gate")
    res.plate_first = str(plate)
    # the ground is v2's mower-free long-grass plate: the rover was placed on it by code, so
    # no removal pass is needed and nothing else in the frame changed
    ground = cv2.imread(str(out / "_v2" / "plate_ground_used.png")).astype(np.float32)
    cv2.imwrite(str(out / "plate_ground_rover.png"), ground.astype(np.uint8))
    res.guide = str(make_composite_guide_rover(plate, ground, state, out))
    res.prompt_video = prompt_polish_rover(theme)
    video = out / "omni_rover.mp4"
    if polish and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, Path(res.guide), res.prompt_video, video, resolution="720p",
                aspect_ratio="16:9", workdir=out / "_work_rover", reference=[plate],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        enforced, report = enforce_rover(Path(res.guide), video, state, out)
        res.video = str(enforced)
        res.end_blobs = [report]
    (out / "result_rover.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


if __name__ == "__main__":
    raise SystemExit(main())
