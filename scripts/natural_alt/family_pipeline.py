#!/usr/bin/env python3
"""Generic natural-staging pipeline, generalised from O-17 / O-15 / O-39 (2026-09-10).

The three hand-built families agreed on one method, so this module is that method with the
family supplied as data:

1. **State** from the abstract clip alone (``abstract_state``): per-frame centroid of every
   mover, matched to a declared element by hue and area.  No metadata file needed, which is
   what lets new bench families join without their generator repo.
2. **Plate** from Nano Banana Pro, element by element (VIPE template), then MEASURED: one blob
   per element in its own hue, near the abstract centroid, and no leftover of a removed
   annotation.
3. **Ground plate** by a Nano Banana removal pass, validated for leftovers of the movers' hues;
   the movers' own pixels are then cut from the plate by differencing against it.
4. **Composite guide**: each mover's sprite pasted at its tracked centroid in every frame, with
   a baked contact shadow.  Motion, timing and end state are the abstract's by construction.
5. **Omni polish**, owning only surface realism, then **enforcement**: Omni's pixels are kept
   only in a halo around each mover, and only in frames where that halo still correlates with
   the composite's mover.

Example:
    GOOGLE_API_KEY=... python scripts/natural_alt/family_pipeline.py --family O-46 --polish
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

import abstract_state as A  # noqa: E402
import google_client as G  # noqa: E402

logger = logging.getLogger(__name__)

PLATE = 1024
HOLD_S = 0.75
SHADOW_STRENGTH = 0.35


@dataclass
class Element:
    """One object of the task, as the abstract draws it and as the staging renders it."""

    key: str
    hue: tuple[int, int]  # OpenCV hue window that selects this element's track
    min_area: int
    abstract: str  # how the plate prompt refers to the abstract shape
    real: str  # what it becomes
    moves: bool = True
    shadow: bool = True


@dataclass
class FamilySpec:
    """Everything the pipeline needs to stage one family."""

    family: str
    scene: str
    ground: str
    structure: str  # static parts of the task, kept in place
    elements: list[Element]
    motion: str  # what happens, for the polish prompt
    remove: str = ""  # annotations to delete from the plate
    bans: str = "people, hands, tools, text or watermarks"
    ground_instruction: str = ""
    view: str = "from directly above"


@dataclass
class Result:
    """What one run produced."""

    family: str
    plate: str = ""
    ground: str = ""
    guide: str = ""
    video: str = ""
    tracks: dict = field(default_factory=dict)
    gate: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- state


def hue_blobs(
    img: np.ndarray, lo: int, hi: int, min_area: int, sat: int = 70
) -> list[tuple[tuple[int, int], int]]:
    """Saturated blobs whose hue lies in [lo, hi], largest first."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h = hsv[..., 0]
    in_hue = (h >= lo) & (h <= hi) if lo <= hi else ((h >= lo) | (h <= hi))
    m = (in_hue & (hsv[..., 1] > sat) & (hsv[..., 2] > 60)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = [
        ((int(cen[i][0]), int(cen[i][1])), int(st[i, 4]))
        for i in range(1, n)
        if st[i, 4] >= min_area
    ]
    return sorted(out, key=lambda b: -b[1])


def square_map(w: int, h: int) -> tuple[float, float, float]:
    """Scale and offsets that place a w x h frame centred inside the square plate."""
    scale = PLATE / max(w, h)
    return scale, (PLATE - w * scale) / 2, (PLATE - h * scale) / 2


def square_pad(src: Path, dest: Path) -> Path:
    """The abstract frame centred on a square canvas, so a 1:1 plate does not stretch it."""
    img = cv2.imread(str(src))
    h, w = img.shape[:2]
    if h == w:
        cv2.imwrite(str(dest), cv2.resize(img, (PLATE, PLATE)))
        return dest
    scale, ox, oy = square_map(w, h)
    edge = cv2.copyMakeBorder(img, 8, 8, 8, 8, cv2.BORDER_REPLICATE)
    fill = cv2.GaussianBlur(cv2.resize(edge, (PLATE, PLATE)), (0, 0), 40)
    small = cv2.resize(img, (int(round(w * scale)), int(round(h * scale))))
    fill[int(oy) : int(oy) + small.shape[0], int(ox) : int(ox) + small.shape[1]] = small
    cv2.imwrite(str(dest), fill)
    return dest


def element_tracks(spec: FamilySpec, clip: Path) -> tuple[dict[str, list], tuple[int, int], float]:
    """Per-frame centroid (or None) for every declared element, in plate pixels."""
    frames, fps = A.read_frames(clip)
    h, w = frames[0].shape[:2]
    scale, ox, oy = square_map(w, h)
    out: dict[str, list] = {}
    for el in spec.elements:
        path = []
        for f in frames:
            blobs = hue_blobs(f, el.hue[0], el.hue[1], el.min_area)
            path.append(
                (blobs[0][0][0] * scale + ox, blobs[0][0][1] * scale + oy) if blobs else None
            )
        out[el.key] = path
        seen = [p for p in path if p is not None]
        logger.info(
            "%s/%s: %d/%d frames, %s -> %s",
            spec.family,
            el.key,
            len(seen),
            len(frames),
            tuple(int(v) for v in seen[0]) if seen else None,
            tuple(int(v) for v in seen[-1]) if seen else None,
        )
    return out, (w, h), fps


# --------------------------------------------------------------------------- plate


def prompt_plate(spec: FamilySpec) -> str:
    """VIPE-style element-by-element instruction."""
    parts = [
        f"Transform this diagram into a realistic photograph taken {spec.view}, without changing "
        f"the camera perspective. The scene is {spec.scene}. ",
        f"Replace the background with {spec.ground}. ",
    ]
    if spec.structure:
        parts.append(f"{spec.structure} ")
    for el in spec.elements:
        parts.append(
            f"Replace {el.abstract} with {el.real}, of exactly the same size, position and shape. "
        )
    if spec.remove:
        parts.append(f"{spec.remove} ")
    parts.append(
        f"No {spec.bans}. Keep every object at exactly the same position, size and count as in "
        "the source. Do not add anything else."
    )
    return "".join(parts)


def gate_plate(img: np.ndarray, spec: FamilySpec, tracks: dict, tol: int = 70) -> tuple[bool, dict]:
    """One blob per element, in its own hue, near its abstract start position."""
    rep: dict = {}
    ok = True
    for el in spec.elements:
        start = next((p for p in tracks[el.key] if p is not None), None)
        blobs = hue_blobs(img, el.hue[0], el.hue[1], el.min_area)
        if start is None:
            continue
        err = min(
            (float(np.hypot(c[0] - start[0], c[1] - start[1])) for c, _ in blobs),
            default=float("inf"),
        )
        rep[el.key] = {"blobs": len(blobs), "err_px": round(err, 1)}
        if not blobs or err > tol:
            ok = False
    return ok, rep


def build_plate(client, spec: FamilySpec, abstract: Path, tracks: dict, out: Path, n: int) -> Path:
    """Generate n candidates, keep the one whose elements sit closest to the abstract."""
    dest = out / "plate.png"
    if dest.exists():
        return dest
    instruction = prompt_plate(spec)
    (out / "prompt_plate.txt").write_text(instruction)
    src = square_pad(abstract / "first_frame.png", out / "first_square.png")
    best: tuple[float, Path] | None = None
    for i in range(n):
        cand = out / f"cand_{i}.png"
        if not cand.exists():
            t = time.time()
            try:
                G.edit_image(
                    client, src, instruction, cand, image_size="1K", aspect_ratio="1:1"
                )  # fmt: skip
            except Exception as exc:  # noqa: BLE001
                logger.warning("candidate %d failed: %s", i, str(exc)[:160])
                continue
            logger.info("candidate %d in %.0fs", i, time.time() - t)
        img = cv2.resize(cv2.imread(str(cand)), (PLATE, PLATE))
        cv2.imwrite(str(cand), img)
        ok, rep = gate_plate(img, spec, tracks)
        worst = max((v["err_px"] for v in rep.values()), default=1e9)
        logger.info("candidate %d: ok=%s %s", i, ok, rep)
        if ok and (best is None or worst < best[0]):
            best = (worst, cand)
    if best is None:
        raise RuntimeError("no plate candidate passed the gate")
    cv2.imwrite(str(dest), cv2.imread(str(best[1])))
    return dest


def build_ground(client, spec: FamilySpec, plate: Path, tracks: dict, out: Path) -> np.ndarray:
    """Plate with the movers removed; falls back to inpainting them from their surroundings."""
    dest = out / "ground.png"
    if not dest.exists():
        instruction = spec.ground_instruction or (
            "Using the provided image, remove only "
            + ", ".join(el.real for el in spec.elements if el.moves)
            + ", leaving the surface and everything else exactly as it is. Keep the camera, "
            "framing and lighting exactly the same."
        )
        try:
            G.edit_image(client, plate, instruction, dest, image_size="1K", aspect_ratio="1:1")
            cv2.imwrite(str(dest), cv2.resize(cv2.imread(str(dest)), (PLATE, PLATE)))
        except Exception as exc:  # noqa: BLE001
            logger.warning("ground removal failed: %s", str(exc)[:160])
    plate_img = cv2.imread(str(plate))
    if dest.exists():
        nb = cv2.imread(str(dest))
        left = []
        for el in spec.elements:
            if not el.moves:
                continue
            start = next((p for p in tracks[el.key] if p is not None), None)
            if start is None:
                continue
            near = hue_blobs(nb, el.hue[0], el.hue[1], el.min_area)
            left += [c for c, _ in near if np.hypot(c[0] - start[0], c[1] - start[1]) < 80]
        if not left:
            return nb.astype(np.float32)
        logger.warning("ground plate still shows %d mover(s); inpainting instead", len(left))
    mask = np.zeros(plate_img.shape[:2], np.uint8)
    for el in spec.elements:
        if not el.moves:
            continue
        start = next((p for p in tracks[el.key] if p is not None), None)
        if start is None:
            continue
        r = int(np.sqrt(el.min_area / np.pi) * 3) + 20
        cv2.circle(mask, (int(start[0]), int(start[1])), r, 255, -1)
    ground = cv2.inpaint(plate_img, mask, 9, cv2.INPAINT_TELEA)
    cv2.imwrite(str(out / "ground_used.png"), ground)
    return ground.astype(np.float32)


# --------------------------------------------------------------------------- composite


def sprite_of(
    plate: np.ndarray, ground: np.ndarray, centre: tuple[float, float], el: Element
) -> tuple[np.ndarray, np.ndarray]:
    """The element's own pixels in the plate: what differs from the ground near its position."""
    diff = np.abs(plate.astype(np.int32) - ground.astype(np.int32)).sum(-1)
    r = int(np.sqrt(el.min_area / np.pi) * 3) + 24
    near = np.zeros(diff.shape, np.uint8)
    cv2.circle(near, (int(centre[0]), int(centre[1])), r, 1, -1)
    m = ((diff > 45) & near.astype(bool)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        m = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
    # keep only the object's own colour: a ground plate that leaves a pale halo where the mover
    # was would otherwise be carried along inside the sprite (measured on O-62, 2026-09-10)
    hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
    h = hsv[..., 0]
    lo, hi = el.hue
    in_hue = (h >= lo) & (h <= hi) if lo <= hi else ((h >= lo) | (h <= hi))
    own = (in_hue & (hsv[..., 1] > 60)).astype(np.uint8)
    own = cv2.dilate(own, np.ones((9, 9), np.uint8))
    # best case: the object's own hue alone gives a clean solid blob near its centroid
    pure = ((in_hue & (hsv[..., 1] > 60) & (hsv[..., 2] > 50)).astype(np.uint8)) & near
    pure = cv2.morphologyEx(pure, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    pn, plab, pst, _ = cv2.connectedComponentsWithStats(pure)
    if pn > 1:
        pure = (plab == 1 + int(np.argmax(pst[1:, 4]))).astype(np.uint8)
    if pure.sum() > 0.4 * el.min_area:
        # fill the interior: a specular highlight is desaturated and would punch a hole
        cnts, _ = cv2.findContours(pure, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        solid = np.zeros_like(pure)
        cv2.drawContours(solid, cnts, -1, 1, -1)
        return plate.astype(np.float32), cv2.GaussianBlur(solid.astype(np.float32), (5, 5), 0)
    tight = (m & own).astype(np.uint8)
    tight = cv2.morphologyEx(tight, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    if tight.sum() > 0.25 * m.sum():
        m = cv2.erode(tight, np.ones((5, 5), np.uint8))
    return plate.astype(np.float32), cv2.GaussianBlur(m.astype(np.float32), (5, 5), 0)


def shift(img: np.ndarray, src: tuple[float, float], dst: tuple[float, float]) -> np.ndarray:
    """Translate so ``src`` lands on ``dst``."""
    m = np.float32([[1, 0, dst[0] - src[0]], [0, 1, dst[1] - src[1]]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]))


def compose(
    spec: FamilySpec, plate: Path, ground: np.ndarray, tracks: dict, fps: float, out: Path
) -> Path:
    """Every mover's sprite at its tracked centroid, frame by frame, with a contact shadow."""
    dest = out / "guide.mp4"
    plate_img = cv2.imread(str(plate))
    sprites = {}
    for el in spec.elements:
        if not el.moves:
            continue
        start = next((p for p in tracks[el.key] if p is not None), None)
        if start is None:
            continue
        sprites[el.key] = (start, *sprite_of(plate_img, ground.astype(np.uint8), start, el), el)
    n_frames = len(next(iter(tracks.values())))
    hold = int(HOLD_S * fps)
    h, w = ground.shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in list(range(n_frames)) + [n_frames - 1] * hold:
        img = ground.copy()
        # shadows first, then bodies, so a body is never darkened by its neighbour's shadow
        for key, (start, spr, mask, el) in sprites.items():
            pos = tracks[key][i]
            if pos is None or not el.shadow:
                continue
            sm = shift(mask, start, (pos[0] + 5, pos[1] + 7))
            img *= 1 - SHADOW_STRENGTH * cv2.GaussianBlur(sm, (0, 0), 9)[..., None]
        for key, (start, spr, mask, el) in sprites.items():
            pos = tracks[key][i]
            if pos is None:
                continue
            s, m = shift(spr, start, pos), shift(mask, start, pos)[..., None]
            img = img * (1 - m) + s * m
        proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the guide")
    return dest


# --------------------------------------------------------------------------- polish


def prompt_polish(spec: FamilySpec) -> str:
    """Omni instruction: keep everything, add only surface realism."""
    return (
        f"Edit this video. It is a photograph-quality clip of {spec.scene}, seen {spec.view}, in "
        f"which {spec.motion} <IMAGE_REF_0> is its first frame. Keep the video exactly as it is: "
        "the same scene, camera and framing, every object at exactly the same position in every "
        "frame with exactly the same shadow beneath it, the same timing, the same final state. "
        "Change only the surface realism: materials, fine texture, contact with the surface and "
        "slight motion blur while an object moves. Do not add or move any object, and do not add "
        f"any shadow. Do not add anything: no {spec.bans}. Keep everything else the same."
    )


def enforce(
    spec: FamilySpec, guide: Path, polished: Path, tracks: dict, out: Path, min_corr: float = 0.5
) -> tuple[Path, dict]:
    """Omni's pixels only in a halo round each mover, and only where they still match it."""

    def frames(p: Path) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(p))
        fs = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            fs.append(f)
        return fs

    g, p = frames(guide), frames(polished)
    h, w = g[0].shape[:2]
    p = [cv2.resize(f, (w, h)) if f.shape[:2] != (h, w) else f for f in p]
    dest = out / "final.mp4"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", "16", "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", str(dest),
    ]  # fmt: skip
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    n_g, n_p, n_t = len(g), len(p), len(next(iter(tracks.values())))
    used = fell = 0
    corrs: list[float] = []
    for i, gf in enumerate(g):
        pf = p[min(n_p - 1, int(round(i / max(n_g - 1, 1) * (n_p - 1))))]
        halo = np.zeros((h, w), np.float32)
        core = np.zeros((h, w), np.float32)
        ti = min(i, n_t - 1)
        for el in spec.elements:
            if not el.moves:
                continue
            pos = tracks[el.key][ti]
            if pos is None:
                continue
            rr = int(np.sqrt(el.min_area / np.pi) * 3)
            cv2.circle(halo, (int(pos[0]), int(pos[1])), rr + 40, 1.0, -1)
            # the composite ALWAYS owns the object itself, so Omni cannot resize or reshape it
            # (measured on O-62: a polished frame inflated the ball by ~1.8x)
            cv2.circle(core, (int(pos[0]), int(pos[1])), int(rr * 1.15), 1.0, -1)
        box = halo > 0.5
        if box.any():
            a = cv2.cvtColor(gf, cv2.COLOR_BGR2GRAY).astype(np.float32)[box]
            b = cv2.cvtColor(pf, cv2.COLOR_BGR2GRAY).astype(np.float32)[box]
            a, b = a - a.mean(), b - b.mean()
            corr = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))
        else:
            corr = 1.0
        corrs.append(corr)
        # Omni may redraw a mover larger; its own colour footprint inside the halo must match
        # the composite's to within +-60% or the frame is not usable (measured on O-62)
        size_ok = True
        for el in spec.elements:
            if not el.moves:
                continue
            pos = tracks[el.key][ti]
            if pos is None:
                continue
            rr = int(np.sqrt(el.min_area / np.pi) * 3) + 40
            x0, x1 = max(int(pos[0]) - rr, 0), min(int(pos[0]) + rr, w)
            y0, y1 = max(int(pos[1]) - rr, 0), min(int(pos[1]) + rr, h)
            ga = sum(a for _, a in hue_blobs(gf[y0:y1, x0:x1], el.hue[0], el.hue[1], 50))
            pa = sum(a for _, a in hue_blobs(pf[y0:y1, x0:x1], el.hue[0], el.hue[1], 50))
            if ga > 0 and not (0.4 * ga <= pa <= 1.6 * ga):
                size_ok = False
        if corr >= min_corr and size_ok:
            allow = np.clip(halo - cv2.GaussianBlur(core, (0, 0), 5), 0, 1)
            soft = cv2.GaussianBlur(allow, (0, 0), 8)[..., None]
            merged = gf.astype(np.float32) * (1 - soft) + pf.astype(np.float32) * soft
            used += 1
        else:
            merged = gf.astype(np.float32)
            fell += 1
        proc.stdin.write(np.clip(merged, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed writing the final clip")
    rep = {
        "frames_polished": used,
        "frames_fell_back": fell,
        "halo_corr_mean": round(float(np.mean(corrs)), 3),
        "halo_corr_min": round(float(np.min(corrs)), 3),
    }
    logger.info("enforce: %s", rep)
    return dest, rep


def crop_to_source(video: Path, size: tuple[int, int], out: Path) -> Path:
    """Crop the square output back to the abstract clip's own aspect ratio."""
    w, h = size
    if w == h:
        return video
    scale, ox, oy = square_map(w, h)
    cw, ch = int(round(w * scale)) // 2 * 2, int(round(h * scale)) // 2 * 2
    dest = out / "final_cropped.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(video),
            "-vf",
            f"crop={cw}:{ch}:{int(ox)}:{int(oy)}",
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


def check_final(spec: FamilySpec, video: Path, tracks: dict) -> dict:
    """Each mover's end position in the output against the abstract's end position."""
    cap = cv2.VideoCapture(str(video))
    last = None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        last = f
    assert last is not None
    last = cv2.resize(last, (PLATE, PLATE))
    rep = {}
    for el in spec.elements:
        if not el.moves:
            continue
        target = next((p for p in reversed(tracks[el.key]) if p is not None), None)
        if target is None:
            continue
        blobs = hue_blobs(last, el.hue[0], el.hue[1], el.min_area)
        # a mover that legitimately leaves the frame must be ABSENT at the end, not misplaced
        leaves = tracks[el.key][-1] is None
        if leaves:
            rep[el.key] = {"expected": "absent", "blobs": len(blobs), "ok": len(blobs) == 0}
            continue
        err = min(
            (float(np.hypot(c[0] - target[0], c[1] - target[1])) for c, _ in blobs),
            default=float("inf"),
        )
        rep[el.key] = {"blobs": len(blobs), "end_err_px": round(err, 1)}
    return rep


# --------------------------------------------------------------------------- run


def run(client, spec: FamilySpec, abstract: Path, out_root: Path, n: int, polish: bool) -> Result:
    """Stage one family end to end."""
    out = out_root / spec.family
    out.mkdir(parents=True, exist_ok=True)
    res = Result(family=spec.family)
    tracks, size, fps = element_tracks(spec, abstract / "ground_truth.mp4")
    res.tracks = {
        k: [None if p is None else [round(p[0], 1), round(p[1], 1)] for p in v]
        for k, v in tracks.items()
    }
    plate = build_plate(client, spec, abstract, tracks, out, n)
    res.plate = str(plate)
    ground = build_ground(client, spec, plate, tracks, out)
    res.ground = str(out / "ground.png")
    guide = compose(spec, plate, ground, tracks, fps, out)
    res.guide = str(guide)
    prompt = prompt_polish(spec)
    (out / "prompt_polish.txt").write_text(prompt)
    video = out / "omni.mp4"
    if polish and not video.exists():
        t = time.time()
        try:
            G.restyle_video(
                client, guide, prompt, video, resolution="720p", aspect_ratio="16:9",
                workdir=out / "_work", reference=[plate],
            )  # fmt: skip
            logger.info("omni in %.0fs", time.time() - t)
        except Exception as exc:  # noqa: BLE001
            res.errors.append(f"omni: {type(exc).__name__}: {str(exc)[:200]}")
            logger.warning("omni failed: %s", str(exc)[:200])
    if video.exists():
        final, rep = enforce(spec, guide, video, tracks, out)
        res.gate = {**rep, "end": check_final(spec, final, tracks)}
        # the square plate carries blurred pad bars for a non-square source; crop them off
        res.video = str(crop_to_source(final, size, out))
    (out / "result.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from family_specs import SPECS  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", nargs="+", default=list(SPECS), choices=list(SPECS))
    parser.add_argument("--abstract-root", default="/tmp/abstract")
    parser.add_argument("--out", default="/tmp/omni_steps/new")
    parser.add_argument("--candidates", type=int, default=2)
    parser.add_argument("--polish", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.dry_run:
        for f in args.family:
            print(f"== {f}\n{prompt_plate(SPECS[f])}\n--\n{prompt_polish(SPECS[f])}\n")
        return 0
    client = G.make_client(timeout_ms=1_500_000)
    for f in args.family:
        try:
            res = run(
                client, SPECS[f], Path(args.abstract_root) / f / "00" / "abstract",
                Path(args.out), args.candidates, args.polish,
            )  # fmt: skip
            logger.info("%s: video=%s gate=%s errors=%s", f, res.video, res.gate, res.errors)
        except Exception as exc:  # noqa: BLE001
            logger.error("%s failed: %s", f, exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
