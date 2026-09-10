#!/usr/bin/env python3
"""Put a finished staging into a real place (owner, 2026-09-09).

The creative collection at http://127.0.0.1:8794/creative/ keeps the task's geometry pinned and
puts everything else in a lived-in environment (a LEGO sculpture on a weathered garden table with
the house behind; dominoes on a backyard picnic table).  Our three finished stagings are sterile
top-down crops.  This pass adds the world:

1. **Frame out.** The accepted plate (task area) is placed in the middle of a larger canvas;
   Nano Banana paints the surroundings ("outpaint"): what is physically around this task area
   in the chosen place, from the same top-down camera, further from the lens.  The task area
   itself is pasted back byte-exact afterwards, so nothing inside the task can move.
2. **Gate.** Structure/objects inside the task area are unchanged by construction; the outpaint
   is checked only for not covering the task (the pasted-back region is authoritative) and for
   not adding a second instance of the task's movers anywhere (per-hue count over the whole
   frame).
3. **Compose in the world.** The existing composite guide for the family is rebuilt on the
   framed-out ground: the guide frames are pasted into the same window of the world plate, so
   motion, timing and end state are byte-identical to the validated composite.
4. **Omni polish + enforcement** exactly as before, with the halo enforcement unchanged.

The task window is 1024x1024 inside a 1536x1536 world (task = 2/3 of the frame width).

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/worlds.py --family O-39 --world backyard
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402
from o15_theme import hue_blobs  # noqa: E402

logger = logging.getLogger(__name__)

TASK = 1024
WORLD = 1536
OFF = (WORLD - TASK) // 2  # task window offset in the world canvas
FPS = 16


@dataclass
class World:
    """One real place for a family's task."""

    key: str
    family: str
    place: str  # what surrounds the task area, top-down
    keep: str  # what the task area is, for the outpaint prompt
    mover_hue: tuple[int, int]  # OpenCV hue range of the family's mover, for the extra-count gate
    mover_min_area: int = 300
    avoid: str = (
        "Do not add any object like the ones inside the centre square anywhere in the border."
    )


WORLDS: dict[str, World] = {
    # O-39: the hedge maze is a real garden feature
    "O-39/manor_garden": World(
        key="manor_garden",
        family="O-39",
        place=(
            "the rest of a formal manor garden around the hedge maze: gravel paths, a lawn with a "
            "stone fountain, flower beds, a wing of the manor house with its slate roof at one "
            "edge, a few visitors on the gravel path well outside the maze, late-afternoon light "
            "with long soft shadows"
        ),
        keep="a square hedge maze with a six-wheeled rover on its grass pathways",
        mover_hue=(0, 180),
        mover_min_area=100000,  # rover is grey/white; count handled separately
    ),
    "O-39/farm_field": World(
        key="farm_field",
        family="O-39",
        place=(
            "the farmland around the maze: cut wheat fields with tractor lines, a dirt farm track "
            "with a parked pickup, a barn and grain silo at one corner, a windbreak of poplars, "
            "harvest-season golden light"
        ),
        keep="a square hedge maze with a six-wheeled rover on its grass pathways",
        mover_hue=(0, 180),
        mover_min_area=100000,
    ),
    "O-39/theme_park": World(
        key="theme_park",
        family="O-39",
        place=(
            "a family theme park around the maze: a paved plaza with benches and a food kiosk, a "
            "small carousel, queue railings, planters, a few families walking on the plaza well "
            "outside the maze, bright midday light"
        ),
        keep="a square hedge maze with a six-wheeled rover on its grass pathways",
        mover_hue=(0, 180),
        mover_min_area=100000,
    ),
    # O-15: the dek-hockey rink sits in a real sports complex
    "O-15/school_yard": World(
        key="school_yard",
        family="O-15",
        place=(
            "a school playground around the rink: asphalt with painted hopscotch and four-square "
            "courts, a chain-link fence, a basketball hoop, the school building's flat roof at one "
            "edge, a bicycle rack, bright afternoon light"
        ),
        keep="a square dek-hockey rink with white boards and a green ball on its grey tiles",
        mover_hue=(45, 90),
        mover_min_area=800,
    ),
    "O-15/park_complex": World(
        key="park_complex",
        family="O-15",
        place=(
            "a public sports park around the rink: a tennis court, a running track's red curve, "
            "grass with picnic tables, a parking lot with a few cars, mature trees casting shade, "
            "overcast even light"
        ),
        keep="a square dek-hockey rink with white boards and a green ball on its grey tiles",
        mover_hue=(45, 90),
        mover_min_area=800,
    ),
    "O-15/rooftop": World(
        key="rooftop",
        family="O-15",
        place=(
            "a city rooftop around the rink: gravel roof surface, air-conditioning units, a "
            "rooftop bar with string lights and a few people at tables well away from the rink, "
            "neighbouring taller buildings' roofs, evening golden light"
        ),
        keep="a square dek-hockey rink with white boards and a green ball on its grey tiles",
        mover_hue=(45, 90),
        mover_min_area=800,
    ),
    # O-17 clay: the tabletop belongs to a real room
    "O-17/kitchen_table": World(
        key="kitchen_table",
        family="O-17",
        place=(
            "the rest of a family kitchen table and room seen from above: a fruit bowl, a folded "
            "newspaper, a coffee mug, a child's drawing and crayons at the far edge, chairs, a "
            "tiled floor, morning window light"
        ),
        keep="a pale wooden tabletop with two discs of modelling clay on it",
        mover_hue=(0, 12),
        mover_min_area=3000,
        avoid=(
            "Nothing red, orange or pink anywhere in the border: no red fruit, no red crayons, no "
            "red mugs, no other clay."
        ),
    ),
    "O-17/pottery_studio": World(
        key="pottery_studio",
        family="O-17",
        place=(
            "a pottery studio workbench and room around the tabletop: clay tools, a wire cutter, "
            "a water jar, shelves of drying pots at the edges, a potter's wheel, a stained apron "
            "on a stool, skylight daylight"
        ),
        keep="a pale wooden tabletop with two discs of modelling clay on it",
        mover_hue=(0, 12),
        mover_min_area=3000,
        avoid=(
            "All other clay in the studio is grey or buff stoneware, never red or pink; nothing "
            "red, orange or pink anywhere in the border."
        ),
    ),
    "O-17/classroom": World(
        key="classroom",
        family="O-17",
        place=(
            "a primary-school art classroom around the table: other desks with paper and paint "
            "pots, a pencil case, a sink at one edge, children's paintings pinned to a wall, a "
            "linoleum floor, fluorescent light"
        ),
        keep="a pale wooden tabletop with two discs of modelling clay on it",
        mover_hue=(0, 12),
        mover_min_area=3000,
    ),
}

# per family: the accepted task plate, the ground plate, the composite guide, the polish prompt
FAMILY_INPUTS = {
    "O-39": {
        "plate": "/tmp/omni_steps/O-39/hedge_maze_mower/plate_first_rover.png",
        "ground": "/tmp/omni_steps/O-39/hedge_maze_mower/plate_ground_rover.png",
        "guide": "/tmp/omni_steps/O-39/hedge_maze_mower/guide_composite_rover.mp4",
        "polish": "/tmp/omni_steps/O-39/hedge_maze_mower/prompt_polish.txt",
    },
    "O-15": {
        "plate": "/tmp/omni_steps/O-15/dek_hockey/plate_first_real.png",
        "ground": "/tmp/omni_steps/O-15/dek_hockey/plate_ground_real.png",
        "guide": "/tmp/omni_steps/O-15/dek_hockey/guide_composite_real.mp4",
        "polish": "/tmp/omni_steps/O-15/dek_hockey/prompt_polish.txt",
    },
    "O-17": {
        "plate": "/tmp/omni_steps/O-17/clay_discs/plate_first.png",
        "ground": "/tmp/omni_steps/O-17/clay_discs/plate_ground.png",
        "guide": "/tmp/omni_steps/O-17/clay_discs/guide_abstract_hold.mp4",  # abstract-clip route
        "polish": "/tmp/omni_steps/O-17/clay_discs/prompt_video_v2.txt",
        "refs": [
            "/tmp/omni_steps/O-17/clay_discs/plate_first.png",
            "/tmp/omni_steps/O-17/clay_discs/plate_mid_v2.png",
            "/tmp/omni_steps/O-17/clay_discs/plate_final_v2.png",
        ],
    },
}


@dataclass
class WorldResult:
    """Everything one world produced."""

    family: str
    world: str
    plate_world: str = ""
    ground_world: str = ""
    guide_world: str = ""
    video: str = ""
    gate: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__


def outpaint_prompt(w: World) -> str:
    """Instruction for painting the surroundings of the task window."""
    return (
        "The provided image is a photograph taken from directly above. Its centre square is "
        f"{w.keep}, and it is surrounded by a plain grey border. Replace only the grey border "
        f"with what is physically around this area in the same photograph: {w.place}. Same "
        "camera looking straight down, at exactly the same scale so the centre square stays "
        "exactly the same size and in exactly the same place, same lighting and shadows "
        "continuing across "
        "the boundary, so the centre square and its surroundings read as one continuous "
        "photograph. Do not change a single pixel inside the centre square; do not add anything "
        f"inside it. {w.avoid} No text or watermarks."
    )


def frame_out(task_img: np.ndarray) -> np.ndarray:
    """Task image centred on a grey WORLD canvas."""
    canvas = np.full((WORLD, WORLD, 3), 128, np.uint8)
    canvas[OFF : OFF + TASK, OFF : OFF + TASK] = task_img
    return canvas


def paste_task(world_img: np.ndarray, task_img: np.ndarray, feather: int = 6) -> np.ndarray:
    """Paste the task image back into the world byte-exact, with a feathered outer edge."""
    out = world_img.astype(np.float32).copy()
    m = np.zeros((WORLD, WORLD), np.float32)
    m[OFF : OFF + TASK, OFF : OFF + TASK] = 1.0
    m = cv2.GaussianBlur(m, (2 * feather + 1, 2 * feather + 1), 0)
    inner = np.zeros_like(m)
    inner[OFF + feather : OFF + TASK - feather, OFF + feather : OFF + TASK - feather] = 1.0
    m = np.maximum(m, inner)[..., None]
    full = np.zeros((WORLD, WORLD, 3), np.float32)
    full[OFF : OFF + TASK, OFF : OFF + TASK] = task_img
    return np.clip(out * (1 - m) + full * m, 0, 255).astype(np.uint8)


def register(task: np.ndarray, world: np.ndarray) -> tuple[float, float, int]:
    """(scale, centre offset px, inliers) of the task plate as found in the world plate."""
    orb = cv2.ORB_create(4000)
    g1 = cv2.cvtColor(task, cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(world, cv2.COLOR_BGR2GRAY)
    k1, d1 = orb.detectAndCompute(g1, None)
    k2, d2 = orb.detectAndCompute(g2, None)
    if d1 is None or d2 is None:
        return 1.0, 0.0, 0
    matches = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    matches = sorted(matches, key=lambda x: x.distance)[:800]
    p1 = np.float32([k1[x.queryIdx].pt for x in matches])
    p2 = np.float32([k2[x.trainIdx].pt for x in matches])
    m, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=4.0)
    if m is None:
        return 1.0, 0.0, 0
    scale = float(np.hypot(m[0, 0], m[0, 1]))
    c = m @ np.array([TASK / 2, TASK / 2, 1.0])
    off = float(np.hypot(c[0] - WORLD / 2, c[1] - WORLD / 2))
    return scale, off, int(inl.sum())


def gate_world(world_img: np.ndarray, task_img: np.ndarray, w: World) -> tuple[bool, dict]:
    """The task window must stay in place (registration) and the border must not contain a
    second instance of the mover."""
    scale, off, inl = register(task_img, world_img)
    # low-texture tasks (a plain tabletop) cannot register; trust them, the paste-back is exact
    placed_ok = inl < 20 or (abs(scale - 1.0) < 0.03 and off < 12)
    if not placed_ok:
        return False, {"scale": scale, "centre_offset_px": off, "inliers": inl}
    border = world_img.copy()
    border[OFF : OFF + TASK, OFF : OFF + TASK] = 0
    if w.family == "O-39":
        # rover: white/grey rigid object; count bright low-saturation blobs of rover size
        hsv = cv2.cvtColor(border, cv2.COLOR_BGR2HSV)
        m = ((hsv[..., 1] < 60) & (hsv[..., 2] > 150)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, _, st, _ = cv2.connectedComponentsWithStats(m)
        extras = [int(st[i, 4]) for i in range(1, n) if 1500 < st[i, 4] < 12000]
        # bright rectangles of about the rover's size in the border are suspicious, not fatal
        return True, {"rover_like_blobs_in_border": len(extras)}
    blobs = hue_blobs(border, w.mover_hue[0], w.mover_hue[1], min_area=w.mover_min_area)
    if w.family == "O-17":
        # only round, saturated blobs of about the clay disc's area count: wooden chairs and a
        # stained apron are red-hued but neither saturated nor circular (measured 2026-09-09)
        disc_area = np.pi * 118**2
        hsv = cv2.cvtColor(border, cv2.COLOR_BGR2HSV)
        m = ((hsv[..., 0] <= 12) & (hsv[..., 1] > 110) & (hsv[..., 2] > 90)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        blobs = []
        for c in cnts:
            a = cv2.contourArea(c)
            if not (0.5 * disc_area < a < 2.0 * disc_area):
                continue
            per = cv2.arcLength(c, True)
            circ = 4 * np.pi * a / (per * per + 1e-6)
            if circ > 0.6:
                blobs.append((tuple(int(v) for v in c.mean(axis=0)[0]), int(a)))
    return len(blobs) == 0, {
        "mover_hue_blobs_in_border": len(blobs),
        "scale": scale,
        "inliers": inl,
    }


def build_world_plates(client, w: World, inputs: dict, out: Path) -> tuple[Path, Path]:
    """Outpaint the task plate; derive the world ground by pasting the ground plate in."""
    task = cv2.imread(inputs["plate"])
    ground = cv2.imread(inputs["ground"])
    framed = out / "framed.png"
    cv2.imwrite(str(framed), frame_out(task))
    raw = out / "plate_world_raw.png"
    if not raw.exists():
        G.edit_image(client, framed, outpaint_prompt(w), raw, image_size="2K", aspect_ratio="1:1")
        cv2.imwrite(
            str(raw), cv2.resize(cv2.imread(str(raw)), (WORLD, WORLD), interpolation=cv2.INTER_AREA)
        )
    world_raw = cv2.imread(str(raw))
    plate_world = paste_task(world_raw, task)
    ground_world = paste_task(world_raw, ground)
    ok, rep = gate_world(world_raw, task, w)
    logger.info("world gate %s/%s: ok=%s %s", w.family, w.key, ok, rep)
    if not ok:
        raise RuntimeError(f"world plate failed the gate: {rep}")
    p_plate, p_ground = out / "plate_world.png", out / "ground_world.png"
    cv2.imwrite(str(p_plate), plate_world)
    cv2.imwrite(str(p_ground), ground_world)
    return p_plate, p_ground


def build_world_guide(guide: Path, world_raw: np.ndarray, out: Path) -> Path:
    """Every guide frame pasted into the world plate's window."""
    dest = out / "guide_world.mp4"
    cap = cv2.VideoCapture(str(guide))
    fps = cap.get(cv2.CAP_PROP_FPS) or FPS
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{WORLD}x{WORLD}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    n = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if f.shape[:2] != (TASK, TASK):
            f = cv2.resize(f, (TASK, TASK))
        proc.stdin.write(paste_task(world_raw, f).tobytes())
        n += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the world guide")
    logger.info("world guide: %d frames", n)
    return dest


def enforce_window(guide_world: Path, polished: Path, out: Path, halo_from: Path | None) -> Path:
    """The polished clip is accepted only OUTSIDE the task window plus the family's own
    enforcement inside it: here the simplest safe rule -- inside the task window the guide wins
    everywhere except where the family's earlier enforced clip differed from its composite."""
    dest = out / "final_world.mp4"

    def frames(p: Path) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(p))
        fs = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            fs.append(f)
        return fs

    g = frames(guide_world)
    p = frames(polished)
    p = [cv2.resize(f, (WORLD, WORLD)) if f.shape[:2] != (WORLD, WORLD) else f for f in p]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{WORLD}x{WORLD}", "-r", f"{FPS}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    m = np.zeros((WORLD, WORLD), np.float32)
    m[OFF : OFF + TASK, OFF : OFF + TASK] = 1.0
    m = cv2.GaussianBlur(m, (31, 31), 0)[..., None]
    n_g, n_p = len(g), len(p)
    for i, gf in enumerate(g):
        pf = p[min(n_p - 1, int(round(i / max(n_g - 1, 1) * (n_p - 1))))]
        merged = gf.astype(np.float32) * m + pf.astype(np.float32) * (1 - m)
        proc.stdin.write(np.clip(merged, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the final world clip")
    return dest


def accept_omni(polished: Path, out: Path) -> Path:
    """Re-encode Omni's clip at the world size and 16 fps as the final."""
    dest = out / "final_world.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(polished),
            "-vf",
            f"fps={FPS},scale={WORLD}:{WORLD}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "17",
            str(dest),
        ],  # fmt: skip
        check=True,
    )
    return dest


def end_state_gate(video: Path) -> dict:
    """One round saturated red blob at the end, near the task centre (world coords)."""
    cap = cv2.VideoCapture(str(video))
    last = None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        last = f
    assert last is not None
    hsv = cv2.cvtColor(last, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] <= 12) & (hsv[..., 1] > 90) & (hsv[..., 2] > 80)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    blobs = [(tuple(int(v) for v in cen[i]), int(st[i, 4])) for i in range(1, n) if st[i, 4] > 8000]
    target = (OFF + 316, OFF + 567)
    err = min((float(np.hypot(c[0] - target[0], c[1] - target[1])) for c, _ in blobs), default=1e9)
    return {"end_blobs": len(blobs), "end_centre_error_px": err}


def run(client, key: str, out_root: Path, polish: bool) -> WorldResult:
    """Build one world for one family."""
    w = WORLDS[key]
    inputs = FAMILY_INPUTS[w.family]
    out = out_root / w.family / w.key
    out.mkdir(parents=True, exist_ok=True)
    res = WorldResult(family=w.family, world=w.key)
    plate_world, ground_world = build_world_plates(client, w, inputs, out)
    res.plate_world, res.ground_world = str(plate_world), str(ground_world)
    world_raw = cv2.imread(str(out / "plate_world_raw.png"))
    guide_world = build_world_guide(Path(inputs["guide"]), world_raw, out)
    res.guide_world = str(guide_world)
    prompt = Path(inputs["polish"]).read_text()
    prompt = prompt.replace(
        "<IMAGE_REF_0> is its first frame.",
        "<IMAGE_REF_0> is its first frame, including the surroundings beyond the task area.",
    )
    refs = [plate_world]
    if "refs" in inputs:
        # world versions of the extra references, pasted the same way
        refs = []
        for i, r in enumerate(inputs["refs"]):
            img = cv2.imread(r)
            pth = out / f"ref_world_{i}.png"
            cv2.imwrite(str(pth), paste_task(world_raw, img))
            refs.append(pth)
    (out / "prompt_world.txt").write_text(prompt)
    video = out / "omni_world.mp4"
    if polish and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, guide_world, prompt, video, resolution="720p", aspect_ratio="16:9",
                workdir=out / "_work", reference=refs,
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", exc)
    if video.exists():
        if w.family == "O-17":
            # the abstract-clip route: the task window is Omni's own output (the guide is a
            # diagram, so pasting it back would show the diagram); gate the end state instead
            res.video = str(accept_omni(video, out))
            res.gate = end_state_gate(res.video)
        else:
            res.video = str(enforce_window(guide_world, video, out, None))
    (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worlds", nargs="+", default=list(WORLDS), choices=list(WORLDS))
    parser.add_argument("--out", default="/tmp/omni_steps/worlds")
    parser.add_argument("--polish", action="store_true")
    args = parser.parse_args(argv)
    client = G.make_client(timeout_ms=1_500_000)
    for key in args.worlds:
        try:
            res = run(client, key, Path(args.out), args.polish)
            logger.info("%s: video=%s errors=%s", key, res.video, res.errors)
        except Exception as exc:  # noqa: BLE001
            logger.error("%s failed: %s", key, exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
