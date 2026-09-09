#!/usr/bin/env python3
"""O-17 (colour mixing) natural stagings on the validated Omni recipe (2026-09-07, V3).

Per theme:

1. **First plate** -- Nano Banana Pro turns the abstract first frame into a photograph,
   element by element (VIPE template).  Candidates are measured: the two coloured discs must
   land near the abstract centroids; the closest candidate wins.
2. **Final plate** -- built deterministically from the first plate: both discs are cut out and
   moved to the abstract's end position, and the merged colour follows the theme's physics
   (``subtractive``: ground x T1 x T2 from the measured transmissions; ``pigment``: the mean
   of the two colours on one disc's texture).  Never the abstract's own colour.
3. **Guide** -- the abstract clip with the final frame held for one second, so the model has
   a settled end state to match.
4. **Omni** -- edits the guide with both plates referenced (``<IMAGE_REF_0>`` start,
   ``<IMAGE_REF_1>`` end).  The lit/coloured region of the output is measured at the end.

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/o17_themes.py --themes glass_filters \\
        --abstract /tmp/abstract/O-17/00/abstract --out /tmp/omni_steps/O-17
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402
import score_clip  # noqa: E402

logger = logging.getLogger(__name__)

SIZE = 1024
HOLD_FRAMES = 16
POSITION_TOL_PX = 60


@dataclass
class Theme:
    """One natural staging of O-17."""

    key: str
    regime: str  # "subtractive" | "pigment" | "additive"
    scene: str
    ground: str
    disc: str  # "{colour}" and "{hex}" are filled per disc
    overlap_rule: str  # what the model is told happens where they overlap
    end_rule: str
    extra_bans: str = "hands, labels, cables or text"


THEMES: dict[str, Theme] = {
    "glass_filters": Theme(
        key="glass_filters",
        regime="subtractive",
        scene="a white LED light panel lying flat on an optics bench, the panel filling the frame",
        ground="the evenly glowing white surface of the light panel, filling the whole frame",
        disc=(
            "a round {colour} coloured glass filter: a thin transparent tinted glass disc with a "
            "narrow dark metal rim, lying flat on the panel so the panel's light shows through it "
            "as {colour} (#{hex})"
        ),
        overlap_rule=(
            "Where one filter lies over the other, the light passes through both tints and the "
            "overlap is darker, a deep red, never teal or green."
        ),
        end_rule=(
            "At the end the two filters lie exactly on top of each other, so only one circular "
            "filter is visible, deep red through both tints."
        ),
    ),
    "sunglass_lenses": Theme(
        key="sunglass_lenses",
        regime="subtractive",
        scene="a white ceramic tiled floor in soft daylight",
        ground="glossy white ceramic floor tiles with thin grout lines, filling the whole frame",
        disc=(
            "a round tinted sunglass lens with no frame: a thin transparent {colour} (#{hex}) "
            "tinted lens lying flat on the tile, the tile showing through it tinted {colour}"
        ),
        overlap_rule=(
            "Where one lens lies over the other, the tile shows through both tints and the "
            "overlap is darker, a deep red, never teal or green."
        ),
        end_rule=(
            "At the end the two lenses lie exactly on top of each other, so only one circular "
            "lens is visible, deep red through both tints."
        ),
    ),
    "clay_discs": Theme(
        key="clay_discs",
        regime="pigment",
        scene="a plain pale wooden tabletop",
        ground="a plain pale wooden tabletop, filling the whole frame",
        disc=(
            "a flat round disc of {colour} (#{hex}) modelling clay, pressed flat like a thick "
            "coin, matte, lying on the table"
        ),
        overlap_rule=(
            "Where the two clay discs press into each other they blend, and the blended clay is "
            "a single in-between colour, a mid salmon-red, never teal or green."
        ),
        end_rule=(
            "At the end the two discs have been pushed fully together and kneaded into one single "
            "flat round disc of evenly blended mid salmon-red clay, the same size as each disc."
        ),
    ),
}


@dataclass
class Disc:
    """One abstract disc."""

    centre: tuple[int, int]
    colour_rgb: tuple[int, int, int]
    radius: int
    name: str

    @property
    def hex(self) -> str:
        r, g, b = self.colour_rgb
        return f"{r:02x}{g:02x}{b:02x}"


@dataclass
class ThemeResult:
    """Everything one theme produced."""

    theme: str
    plate_first: str = ""
    first_candidates: list[dict] = field(default_factory=list)
    plate_final: str = ""
    guide: str = ""
    video: str = ""
    end_blobs: list[dict] = field(default_factory=list)
    verdict: str = ""  # score_clip verdict: ACCEPT / REJECT / UNMEASURABLE
    verdict_reasons: list[str] = field(default_factory=list)
    prompt_first: str = ""
    prompt_video: str = ""
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def read_discs(abstract_dir: Path) -> tuple[list[Disc], tuple[int, int]]:
    """Read the two discs and the merged end centre from the VBVR metadata."""
    meta = json.loads((abstract_dir / "metadata.json").read_text())
    objs = meta["parameters"]["objects"]
    discs = []
    for o in objs:
        if "initial_center" in o:
            discs.append(
                Disc(
                    centre=tuple(int(v) for v in o["initial_center"]),
                    colour_rgb=tuple(int(v) for v in o["color"]),
                    radius=int(o["radius"]),
                    name="",
                )
            )
    end = next(o for o in objs if "final_center" in o)
    end_centre = tuple(int(round(v)) for v in end["final_center"])
    discs.sort(key=lambda d: d.centre[1])
    discs[0].name, discs[1].name = "upper", "lower"
    return discs, end_centre


def colour_word(rgb: tuple[int, int, int]) -> str:
    """Rough colour name used in prompts."""
    r, g, b = rgb
    h, s, v = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2HSV)[0, 0]
    if s < 60:
        return "grey"
    h = int(h) * 2
    if h < 12 or h >= 345:
        return "salmon-pink" if v > 200 and s < 150 else "red"
    if h < 22:
        return "red-orange"
    if h < 40:
        return "orange"
    if h < 70:
        return "yellow"
    if h < 160:
        return "green"
    if h < 200:
        return "cyan"
    if h < 260:
        return "blue"
    if h < 300:
        return "purple"
    return "magenta"


def prompt_first(theme: Theme, discs: list[Disc]) -> str:
    """VIPE-style element-by-element instruction for the first plate."""
    parts = [
        "Transform this diagram into a realistic photograph taken from directly above, without "
        "changing the camera perspective. ",
        f"The scene is {theme.scene}. ",
        f"Replace the white background with {theme.ground}. ",
    ]
    for d in discs:
        word = colour_word(d.colour_rgb)
        parts.append(
            f"Replace the {word} disc (#{d.hex}) with "
            f"{theme.disc.format(colour=word, hex=d.hex)}, of exactly the same size, position "
            "and circular shape. "
        )
    parts.append(
        "Remove the thin dark outlines of the discs. The two are far apart and do not touch. "
        f"No other objects, {theme.extra_bans}. Keep every object at exactly the same position, "
        "size and count as in the source. Do not add anything else."
    )
    return "".join(parts)


def prompt_video(theme: Theme, discs: list[Disc]) -> str:
    """Omni instruction with both plates referenced."""
    w0, w1 = (colour_word(d.colour_rgb) for d in discs)
    return (
        f"Edit this video. The input video is a flat diagram on white: a {w0} disc and a {w1} "
        "disc glide towards each other at equal speed until they lie exactly on top of each other "
        "as one disc, then hold still; the diagram colours the merged disc teal, which is wrong. "
        f"<IMAGE_REF_0> is a photograph of exactly the same scene at the video's first frame: "
        f"{theme.scene}, camera looking straight down. <IMAGE_REF_1> is the photograph of the same "
        "scene at the video's last frame. Make the whole video look like these photographs: start "
        "exactly on <IMAGE_REF_0>, end exactly on <IMAGE_REF_1>, and in between each object moves "
        "exactly as its disc moves in the input video, same path, same size, same timing. "
        f"{theme.overlap_rule} {theme.end_rule} The camera does not move. Do not add anything: no "
        f"other objects, {theme.extra_bans}. Keep everything else the same."
    )


def coloured_blobs(img: np.ndarray, min_area: int = 3000) -> list[tuple[tuple[int, int], int]]:
    """Centres and areas of saturated regions (the discs, whatever material they became)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 1] > 50) & (hsv[..., 2] > 60)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        if st[i, 4] >= min_area:
            out.append(((int(cen[i][0]), int(cen[i][1])), int(st[i, 4])))
    return sorted(out, key=lambda b: -b[1])


def candidate_error(img: np.ndarray, discs: list[Disc]) -> tuple[float, list[dict]]:
    """Worst centre error over the two discs; inf when a disc has no blob near it."""
    # an "extra disc" is disc-sized: the blob floor is a quarter of the smallest expected
    # disc, not a fixed 3000 px (2026-09-08: warm wood grain and knots on a clay-disc board
    # counted as 1-4 extra coloured blobs and rejected all five otherwise-correct plates)
    min_area = max(3000, int(0.25 * np.pi * min(d.radius for d in discs) ** 2))
    blobs = coloured_blobs(img, min_area=min_area)
    errs = []
    report = []
    for d in discs:
        best = min(
            (float(np.hypot(c[0] - d.centre[0], c[1] - d.centre[1])) for c, _ in blobs),
            default=float("inf"),
        )
        errs.append(best)
        report.append({"disc": d.name, "centre_error_px": best})
    # exactly the expected objects: an added lens/filter/disc anywhere is a rejection
    # (2026-09-07: Nano Banana drew a third sunglass lens and the position check passed it)
    extra = len(blobs) - len(discs)
    report.append({"coloured_blobs": len(blobs), "extra": max(extra, 0)})
    if extra > 0:
        return float("inf"), report
    return max(errs), report


def make_first_plate(
    client, theme: Theme, discs: list[Disc], abstract_dir: Path, out: Path, n: int, res: ThemeResult
) -> Path | None:
    """Generate n candidates, keep the one whose discs sit closest to the abstract centroids."""
    p = prompt_first(theme, discs)
    res.prompt_first = p
    (out / "prompt_first.txt").write_text(p)
    best: tuple[float, Path] | None = None
    for i in range(n):
        dest = out / f"first_cand_{i}.png"
        if not dest.exists():
            t = time.time()
            try:
                G.edit_image(
                    client,
                    abstract_dir / "first_frame.png",
                    p,
                    dest,
                    image_size="1K",
                    aspect_ratio="1:1",
                )
            except Exception as exc:  # noqa: BLE001
                res.errors.append(f"first_cand_{i}: {type(exc).__name__}: {str(exc)[:160]}")
                logger.warning("candidate %d failed: %s", i, exc)
                continue
            logger.info("candidate %d in %.0fs", i, time.time() - t)
        img = cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE))
        cv2.imwrite(str(dest), img)
        err, rep = candidate_error(img, discs)
        ok = err <= POSITION_TOL_PX
        res.first_candidates.append(
            {"path": str(dest), "worst_centre_error_px": err, "ok": ok, "discs": rep}
        )
        logger.info(
            "candidate %d: worst centre error %.0f px -> %s", i, err, "ok" if ok else "REJECT"
        )
        if ok and (best is None or err < best[0]):
            best = (err, dest)
    if best is None:
        return None
    plate = out / "plate_first.png"
    cv2.imwrite(str(plate), cv2.imread(str(best[1])))
    res.plate_first = str(plate)
    return plate


def ground_estimate(plate: np.ndarray, discs: list[Disc]) -> np.ndarray:
    """The plate with both discs replaced by floor copied from the 180-degree-rotated plate."""
    mask = np.zeros(plate.shape[:2], np.uint8)
    for d in discs:
        cv2.circle(mask, d.centre, d.radius + 40, 255, -1)
    soft = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (61, 61), 0)[..., None]
    rotated = plate[::-1, ::-1].astype(np.float32)
    blur = cv2.GaussianBlur(plate.astype(np.float32), (0, 0), 40)
    lp_target = cv2.inpaint(
        blur.astype(np.uint8), cv2.dilate(mask, np.ones((61, 61), np.uint8)), 25, cv2.INPAINT_TELEA
    ).astype(np.float32)
    lp_target = cv2.GaussianBlur(lp_target, (0, 0), 30)
    lp_src = cv2.GaussianBlur(rotated, (0, 0), 40)
    fill = np.clip(rotated * (lp_target + 1) / (lp_src + 1), 0, 255)
    return plate.astype(np.float32) * (1 - soft) + fill * soft


def disc_sprite(plate: np.ndarray, d: Disc, pad: int = 14) -> tuple[np.ndarray, np.ndarray]:
    """The disc's pixels and a soft circular mask, at its original position."""
    m = np.zeros(plate.shape[:2], np.float32)
    cv2.circle(m, d.centre, d.radius + pad, 1.0, -1)
    m = cv2.GaussianBlur(m, (9, 9), 0)
    return plate.astype(np.float32), m


def shift(img: np.ndarray, src: tuple[int, int], dst: tuple[int, int]) -> np.ndarray:
    """Translate an image so ``src`` lands on ``dst``."""
    m = np.float32([[1, 0, dst[0] - src[0]], [0, 1, dst[1] - src[1]]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]))


GROUND_INSTRUCTION = (
    "Using the provided image, remove the two round coloured objects entirely, leaving only the "
    "bare surface continuing seamlessly where they were. Keep everything else exactly the same: "
    "same camera, same framing, same surface, same lighting."
)


def make_ground_plate(
    client,
    plate_first: Path,
    discs: list[Disc],
    out: Path,
    leftover=None,
    instruction: str = GROUND_INSTRUCTION,
) -> np.ndarray:
    """The first plate with both objects removed.

    Nano Banana does the removal (it keeps structured grounds such as tile grids intact,
    which a geometric fill does not); the result is accepted only if no coloured blob is
    left, otherwise the 180-degree fill is used.
    """
    dest = out / "plate_ground.png"
    plate = cv2.imread(str(plate_first))
    if not dest.exists() and client is not None:
        try:
            G.edit_image(
                client, plate_first, instruction, dest, image_size="1K", aspect_ratio="1:1"
            )
            img = cv2.resize(cv2.imread(str(dest)), (SIZE, SIZE))
            cv2.imwrite(str(dest), img)
        except Exception as exc:  # noqa: BLE001
            logger.warning("ground plate failed: %s", exc)
    if dest.exists():
        img = cv2.imread(str(dest))
        # ``leftover`` lets a caller count only the removed object's own hue -- a rink's painted
        # markings are coloured blobs that must survive (2026-09-08)
        remaining = leftover(img) if leftover is not None else coloured_blobs(img)
        if not remaining:
            return img.astype(np.float32)
        logger.warning(
            "ground plate still has %d coloured blobs; using geometric fill", len(remaining)
        )
    return ground_estimate(plate, discs)


def make_final_plate(
    theme: Theme,
    plate_first: Path,
    discs: list[Disc],
    end: tuple[int, int],
    out: Path,
    client=None,
) -> Path:
    """Move both discs to ``end`` and mix their colour by the theme's physics."""
    plate = cv2.imread(str(plate_first))
    ground = make_ground_plate(client, plate_first, discs, out)
    a, b = discs
    pa, ma = disc_sprite(plate, a)
    pb, mb = disc_sprite(plate, b)
    pa_s, ma_s = shift(pa, a.centre, end), shift(ma, a.centre, end)
    pb_s, mb_s = shift(pb, b.centre, end), shift(mb, b.centre, end)
    ga_s = shift(ground, a.centre, end)
    gb_s = shift(ground, b.centre, end)
    if theme.regime == "subtractive":
        # transmission of each disc relative to the ground it lay on; overlap = ground x Ta x Tb
        ta = np.clip(pa_s / (ga_s + 1), 0, 1)
        tb = np.clip(pb_s / (gb_s + 1), 0, 1)
        merged = ground * ta * tb
        mask = np.maximum(ma_s, mb_s)[..., None]
        final = ground * (1 - mask) + merged * mask
    elif theme.regime == "additive":
        la = np.clip(pa_s - ga_s, 0, None) * ma_s[..., None]
        lb = np.clip(pb_s - gb_s, 0, None) * mb_s[..., None]
        final = ground + la + lb
    else:  # pigment: disc A's texture, recoloured to the mean of the two disc colours
        ca = np.array(a.colour_rgb[::-1], np.float32)
        cb = np.array(b.colour_rgb[::-1], np.float32)
        target = (ca + cb) / 2
        lab_a = cv2.cvtColor(np.clip(pa_s, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(
            np.float32
        )
        tgt_lab = cv2.cvtColor(np.uint8([[target.astype(np.uint8)]]), cv2.COLOR_BGR2LAB)[
            0, 0
        ].astype(np.float32)
        src_lab = cv2.cvtColor(np.uint8([[ca.astype(np.uint8)]]), cv2.COLOR_BGR2LAB)[0, 0].astype(
            np.float32
        )
        lab_a[..., 0] = np.clip(lab_a[..., 0] + (tgt_lab[0] - src_lab[0]), 0, 255)
        lab_a[..., 1] = np.clip(lab_a[..., 1] + (tgt_lab[1] - src_lab[1]), 0, 255)
        lab_a[..., 2] = np.clip(lab_a[..., 2] + (tgt_lab[2] - src_lab[2]), 0, 255)
        recol = cv2.cvtColor(lab_a.astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)
        # recolour only the clay's own pixels (saturated), not the ground inside the pad circle
        hsv = cv2.cvtColor(np.clip(pa_s, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV)
        clay = ((hsv[..., 1] > 50) & (hsv[..., 2] > 60)).astype(np.uint8)
        clay = cv2.morphologyEx(clay, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        clay_m = cv2.GaussianBlur(clay.astype(np.float32), (5, 5), 0) * ma_s
        mask = clay_m[..., None]
        final = ground * (1 - mask) + recol * mask
    dest = out / "plate_final.png"
    cv2.imwrite(str(dest), np.clip(final, 0, 255).astype(np.uint8))
    return dest


def make_guide(abstract_dir: Path, out: Path) -> Path:
    """Abstract clip plus a one-second hold on its last frame."""
    dest = out / "guide_abstract_hold.mp4"
    if dest.exists():
        return dest
    cap = cv2.VideoCapture(str(abstract_dir / "ground_truth.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS) or 16
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    frames += [frames[-1]] * HOLD_FRAMES
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert p.stdin is not None
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the guide")
    return dest


def end_state(video: Path) -> list[dict]:
    """Coloured blobs in the last frame."""
    cap = cv2.VideoCapture(str(video))
    last = None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        last = f
    if last is None:
        return []
    last = cv2.resize(last, (SIZE, SIZE))
    return [{"centre": c, "area": a} for c, a in coloured_blobs(last)]


def run_theme(
    client, theme: Theme, abstract_dir: Path, out_root: Path, n_candidates: int, skip_video: bool
) -> ThemeResult:
    """Run the full recipe for one theme."""
    out = out_root / theme.key
    out.mkdir(parents=True, exist_ok=True)
    res = ThemeResult(theme=theme.key)
    discs, end = read_discs(abstract_dir)
    plate_first = out / "plate_first.png"
    if not plate_first.exists():
        got = make_first_plate(client, theme, discs, abstract_dir, out, n_candidates, res)
        if got is None:
            res.errors.append("no first-plate candidate placed both discs within tolerance")
            (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
            return res
    res.plate_first = str(plate_first)
    res.plate_final = str(make_final_plate(theme, plate_first, discs, end, out, client))
    res.guide = str(make_guide(abstract_dir, out))
    pv = prompt_video(theme, discs)
    res.prompt_video = pv
    (out / "prompt_video.txt").write_text(pv)
    video = out / "omni.mp4"
    if not skip_video and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client,
                Path(res.guide),
                pv,
                video,
                resolution="720p",
                aspect_ratio="16:9",
                workdir=out / "_work",
                reference=[plate_first, Path(res.plate_final)],
            )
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
    parser.add_argument("--themes", nargs="+", default=list(THEMES), choices=list(THEMES))
    parser.add_argument("--abstract", default="/tmp/abstract/O-17/00/abstract")
    parser.add_argument("--out", default="/tmp/omni_steps/O-17")
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print prompts only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the recipe for each requested theme."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    abstract_dir = Path(args.abstract)
    discs, end = read_discs(abstract_dir)
    if args.dry_run:
        for key in args.themes:
            print(f"== {key}\n{prompt_first(THEMES[key], discs)}")
            print(f"--\n{prompt_video(THEMES[key], discs)}\n")
        return 0
    client = G.make_client(timeout_ms=1_500_000)
    for key in args.themes:
        res = run_theme(
            client, THEMES[key], abstract_dir, Path(args.out), args.candidates, args.skip_video
        )
        logger.info("%s: video=%s end=%s errors=%s", key, res.video, res.end_blobs, res.errors)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
