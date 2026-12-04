"""G-160 answer-ring geometry: replicate the frozen round-4 layout and measure the ring.

The published G-160 clips were rendered from the frozen pilot-real bundle 87f65964
(render_any.py `bind_extras` weighing layout + `bind_annotation` with `mark_grow` 1.15).
This module rebuilds, in plain numpy, exactly what that code places in the world — the
calibration, every scale's footprint (base, platform, weights, tilted display) and the
camera `aim()` sets — so the ring can be measured against its neighbours on the floor
and in the image without Blender. The camera `matrix_world` in render.json is stale
(written before a depsgraph update), so the camera is recomputed here from `aim()`.

    .venv/bin/python scripts/g160_rerender/geometry.py [--src DIR]
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "outputs/g160-rerender-20260925/cluster/frozen/src"
CANVAS, PLAY = 1024.0, 10.0
RES = 1024
TUBE_R = 0.055  # render_any.bind_annotation tube radius (world units)
TUBE_Z = 0.035  # tube centreline height
DISPLAY_TILT = math.radians(-38)


@dataclass
class Layout:
    """World placement of one G-160 sample, as the frozen renderer builds it."""

    sample: str
    S: float
    centre: tuple[float, float]
    d: float  # scale size (world)
    scales: list[dict]  # {text, x, y}
    answer: int
    ring_pts: np.ndarray  # published ring centreline, world XY (N,2)
    cam_loc: np.ndarray
    cam_rot: np.ndarray  # 3x3, columns = camera X, Y, Z in world
    first_ann_frame: int
    frames: int
    fps: float
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """JSON-safe summary."""
        return {"sample": self.sample, "S": self.S, "d": self.d, "answer": self.answer}


def play_extent(P: dict, S: float, centre: list[float]) -> tuple[float, float, float, float]:
    """render_any.play_extent restricted to what G-160 carries (annotation + numbers)."""

    def px(p):
        return ((p[0] - centre[0]) * S, -(p[1] - centre[1]) * S)

    xs, ys = [], []
    for frame in P.get("annotation") or []:
        for item in frame or []:
            pl = item.get("polygon") if isinstance(item, dict) else item
            for q in pl or []:
                x, y = px(q)
                xs.append(x)
                ys.append(y)
    for num in P.get("numbers", []) or []:
        bx = num["bbox"]
        x, y = px([bx[0] + bx[2] / 2, bx[1] + bx[3] / 2])
        xs += [x - bx[2] * S, x + bx[2] * S]
        ys += [y - bx[3] * S, y + bx[3] * S]
    return min(xs), min(ys), max(xs), max(ys)


def strokes(P: dict) -> dict[int, list]:
    """render_any.bind_annotation stroke selection: first frame + longest polygon."""
    out: dict[int, list] = {}
    for f, polys in enumerate(P["annotation"]):
        for j, item in enumerate(polys or []):
            pl = item.get("polygon") if isinstance(item, dict) else item
            if not pl or len(pl) < 2:
                continue
            out.setdefault(j, [f, pl])
            if len(pl) > len(out[j][1]):
                out[j] = [out[j][0], pl]
    return out


def build(P: dict, card: dict, sample: str) -> Layout:
    """Replicate calibrate() + weighing layout + bind_annotation + aim() for one sample."""
    S0 = PLAY / CANVAS
    centre = [CANVAS / 2, CANVAS / 2]
    x0, y0, x1, y1 = play_extent(P, S0, centre)
    span = max(x1 - x0, y1 - y0, 1e-6)
    med = span  # G-160 has no objects/cells/points: sizes is empty
    factor = min(1.05 / max(med, 1e-6), 42.0 / span)  # warehouse floor = open ground
    factor = min(max(factor, 0.35), 6.0)
    S = S0 * factor
    centre = [(x0 + x1) / 2 / S0 + CANVAS / 2, CANVAS / 2 - (y0 + y1) / 2 / S0]

    def px(p):
        return ((p[0] - centre[0]) * S, -(p[1] - centre[1]) * S)

    nums = P["numbers"]
    cents = [px([n["bbox"][0] + n["bbox"][2] / 2, n["bbox"][1] + n["bbox"][3] / 2]) for n in nums]
    gap = min(math.dist(a, c) for i, a in enumerate(cents) for c in cents[i + 1 :])
    ds = []
    for n in nums:
        w, h = n["bbox"][2] * S, n["bbox"][3] * S
        d = max(w, h) * float(card.get("scale_size", 1.25))
        ds.append(min(d, gap / 1.45))
    scales = [{"text": n["text"], "x": c[0], "y": c[1], "d": d} for n, c, d in zip(nums, cents, ds)]
    st = strokes(P)
    assert len(st) == 1, st
    f0, pl = st[0]
    grow = float(card.get("mark_grow", 1.0))
    gx = sum(q[0] for q in pl) / len(pl)
    gy = sum(q[1] for q in pl) / len(pl)
    pl = [(gx + (q[0] - gx) * grow, gy + (q[1] - gy) * grow) for q in pl]
    ring = np.array([px(p) for p in pl] + [px(pl[0])])
    rc = ring[:-1].mean(0)
    answer = int(np.argmin([math.dist(rc, (s["x"], s["y"])) for s in scales]))
    vals = [float(n["text"]) for n in nums]
    assert vals[answer] == max(vals), (sample, vals, answer)

    # aim(): target the play-extent centre on the floor at the card's elevation and fill.
    ex0, ey0, ex1, ey1 = play_extent(P, S, centre)
    cx, cy = (ex0 + ex1) / 2, (ey0 + ey1) / 2
    span = max(ex1 - ex0, ey1 - ey0, 1.5)
    loc0 = np.array([2.4, -16.0])  # stage.ENVIRONMENTS["warehouse_floor"]["cam"]
    plan = loc0 / np.linalg.norm(loc0)
    half_fov = math.atan(36.0 / (2 * 40.0))
    radius = (span / 2) / (math.tan(half_fov) * float(card.get("fill", 0.72)))
    elev = math.radians(card.get("elevation", 58))
    loc = np.array(
        [
            cx + plan[0] * radius * math.cos(elev),
            cy + plan[1] * radius * math.cos(elev),
            radius * math.sin(elev),
        ]
    )
    fwd = np.array([cx, cy, 0.0]) - loc
    fwd /= np.linalg.norm(fwd)
    xa = np.cross(fwd, [0, 0, 1.0])
    xa /= np.linalg.norm(xa)
    ya = np.cross(-fwd, xa)
    rot = np.stack([xa, ya, -fwd], axis=1)
    return Layout(
        sample,
        S,
        (centre[0], centre[1]),
        scales[answer]["d"],
        scales,
        answer,
        ring,
        loc,
        rot,
        f0,
        P["frames"],
        P["fps"],
        {"radius": radius, "span": span, "play_extent": [ex0, ey0, ex1, ey1]},
    )


def project(L: Layout, pts: np.ndarray) -> np.ndarray:
    """World (N,3) -> image pixels (N,2), Blender perspective camera, sensor fit AUTO."""
    pc = (pts - L.cam_loc) @ L.cam_rot
    f = 40.0 / 36.0 * RES
    u = RES / 2 + f * pc[:, 0] / -pc[:, 2]
    v = RES / 2 - f * pc[:, 1] / -pc[:, 2]
    return np.stack([u, v], 1)


def scale_parts(s: dict) -> list[np.ndarray]:
    """World-space corner/outline points of every solid part of one kits.scale()."""
    x, y, d = s["x"], s["y"], s["d"]

    def boxpts(cx, cy, cz, sx, sy, sz):
        return np.array(
            [
                [cx + a * sx / 2, cy + b * sy / 2, cz + c * sz / 2]
                for a in (-1, 1)
                for b in (-1, 1)
                for c in (-1, 1)
            ]
        )

    parts = [
        boxpts(x, y, d * 0.09, d * 1.30, d * 1.15, d * 0.18),
        boxpts(x, y + d * 0.14, d * 0.20, d * 1.10, d * 0.70, d * 0.04),
    ]
    try:
        n = max(1, min(3, int(round(float(str(s["text"])) / 34.0)) + 1))
    except ValueError:
        n = 1
    th = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    w = []
    for k in range(n):
        z0 = d * 0.22 + k * d * 0.13
        for z, r in (
            (0, d * 0.20),
            (d * 0.03, d * 0.22),
            (d * 0.10, d * 0.21),
            (d * 0.12, d * 0.06),
        ):
            w += [[x + r * math.cos(t), y + d * 0.16 + r * math.sin(t), z0 + z] for t in th]
    parts.append(np.array(w))
    # Display pod: housing box in pod-local space, pod at (x, y-0.5d, 0.12d), rotated -38 deg on X.
    loc_pts = boxpts(0, 0, d * 0.20, d * 1.20, d * 0.07, d * 0.42)
    c, sn = math.cos(DISPLAY_TILT), math.sin(DISPLAY_TILT)
    R = np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]])
    parts.append(loc_pts @ R.T + np.array([x, y - d * 0.50, d * 0.12]))
    return parts


def scale_hull(L: Layout, s: dict) -> np.ndarray:
    """Image-space convex hull (closed polygon) of one scale."""
    pts = project(L, np.vstack(scale_parts(s)))
    return convex_hull(pts)


def convex_hull(pts: np.ndarray) -> np.ndarray:
    """Andrew's monotone chain; returns CCW hull vertices."""
    P = sorted(map(tuple, pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return np.array(lo[:-1] + hi[:-1])


def signed_dist_to_poly(pts: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Signed distance from points to a convex polygon boundary (negative = inside)."""
    a = poly
    b = np.roll(poly, -1, 0)
    ab = b - a
    ap = pts[:, None, :] - a[None]
    t = np.clip((ap * ab[None]).sum(-1) / (ab * ab).sum(-1)[None], 0, 1)
    proj = a[None] + t[..., None] * ab[None]
    dist = np.linalg.norm(pts[:, None, :] - proj, axis=-1).min(1)
    # Inside test for a CCW (in y-down image, orientation may flip) convex polygon.
    cr = ab[None, :, 0] * ap[..., 1] - ab[None, :, 1] * ap[..., 0]
    inside = (cr >= 0).all(1) | (cr <= 0).all(1)
    return np.where(inside, -dist, dist)


def tube_surface(
    centreline: np.ndarray,
    radius: float = TUBE_R,
    z: float = TUBE_Z,
    n_cs: int = 12,
    step: float = 0.004,
) -> np.ndarray:
    """Sample points on a closed tube's surface around an XY centreline."""
    cl = np.asarray(centreline, float)
    if not np.allclose(cl[0], cl[-1]):
        cl = np.vstack([cl, cl[:1]])
    pts = []
    for a, b in zip(cl[:-1], cl[1:]):
        seg = b - a
        L = np.linalg.norm(seg)
        if L < 1e-9:
            continue
        nrm = np.array([-seg[1], seg[0]]) / L
        for t in np.linspace(0, 1, max(2, int(L / step) + 1), endpoint=False):
            c = a + t * seg
            for ang in np.linspace(0, 2 * math.pi, n_cs, endpoint=False):
                off = nrm * math.cos(ang) * radius
                pts.append([c[0] + off[0], c[1] + off[1], z + math.sin(ang) * radius])
    return np.array(pts)


def floor_rect(s: dict) -> tuple[float, float, float, float]:
    """Base footprint on the floor (x0, y0, x1, y1) in world units."""
    return (
        s["x"] - 0.65 * s["d"],
        s["y"] - 0.575 * s["d"],
        s["x"] + 0.65 * s["d"],
        s["y"] + 0.575 * s["d"],
    )


def rect_dist(p: np.ndarray, r: tuple) -> np.ndarray:
    """Signed distance from XY points to an axis-aligned rectangle (negative inside)."""
    cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    hx, hy = (r[2] - r[0]) / 2, (r[3] - r[1]) / 2
    q = np.abs(p - [cx, cy]) - [hx, hy]
    out = np.linalg.norm(np.maximum(q, 0), axis=1)
    ins = np.minimum(np.maximum(q[:, 0], q[:, 1]), 0)
    return out + ins


def measure(L: Layout, centreline: np.ndarray, tube_r: float = TUBE_R, z: float = TUBE_Z) -> dict:
    """Ring clearances to every other scale: on the floor (world) and in the image (px)."""
    cl = np.asarray(centreline)[:, :2]
    ans = L.scales[L.answer]
    surf = tube_surface(cl, tube_r, z)
    img = project(L, surf)
    rows = []
    for i, s in enumerate(L.scales):
        if i == L.answer:
            continue
        fl = rect_dist(cl, floor_rect(s)).min() - tube_r
        im = signed_dist_to_poly(img, scale_hull(L, s)).min()
        rows.append(
            {
                "scale": s["text"],
                "floor_clear_world": round(float(fl), 4),
                "floor_clear_srcpx": round(float(fl / L.S), 1),
                "image_clear_px": round(float(im), 1),
            }
        )
    # How far the ring's inner edge stands off the answer's own base on the floor.
    inner = rect_dist(cl, floor_rect(ans)).min() - tube_r
    c_img = project(L, np.array([[ans["x"], ans["y"], 0.0]]))[0]
    ring_img = project(L, np.c_[cl, np.full(len(cl), z)])
    rad = np.linalg.norm(cl - [ans["x"], ans["y"]], axis=1)
    return {
        "answer": ans["text"],
        "ring_radius_world": [round(float(rad.min()), 4), round(float(rad.max()), 4)],
        "ring_radius_img_px_x": round(float((ring_img[:, 0].max() - ring_img[:, 0].min()) / 2), 1),
        "ring_radius_img_px_y": round(float((ring_img[:, 1].max() - ring_img[:, 1].min()) / 2), 1),
        "ring_centre_offset_world": round(
            float(math.dist(cl[:-1].mean(0), (ans["x"], ans["y"]))), 4
        ),
        "answer_centre_img": [round(float(v), 1) for v in c_img],
        "inner_clear_to_own_base_world": round(float(inner), 4),
        "neighbours": rows,
        "min_floor_clear_world": min(r["floor_clear_world"] for r in rows),
        "min_image_clear_px": min(r["image_clear_px"] for r in rows),
    }


def load(sample: str, src: Path = FROZEN) -> Layout:
    """Layout for one sample from the frozen bundle's card + input."""
    card = json.loads((src / "cards.json").read_text())["cards"]["G-160-S1"]
    P = json.loads((src / "input/G-160" / sample / "input.json").read_text())
    return build(P, card, sample)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=FROZEN)
    args = ap.parse_args()
    for s in ("00000", "00001", "00002", "00003", "00004"):
        L = load(s, args.src)
        m = measure(L, L.ring_pts)
        print(s, json.dumps(m))


if __name__ == "__main__":
    main()


# --------------------------------------------------------------------------- the fix
FLOOR_TOP = -0.12  # stage.room(floor_z=-0.12) for "floor" environments; scales stand at z>=0
BEVEL_SAFETY = 0.012  # keep a tucked tube this far under the base's bevelled top face


def ring_z(d: float, tucked: bool, tube_r: float = TUBE_R) -> float:
    """Tube centre height: the published 0.035 unless the ring runs under the answer's base,
    in which case it is lowered just enough to stay inside the base (top face at 0.18 d)."""
    return min(TUBE_Z, 0.18 * d - tube_r - BEVEL_SAFETY) if tucked else TUBE_Z


def cross_section(L: Layout, p: np.ndarray, z: float, tube_r: float) -> np.ndarray:
    """Projected outline points of the tube cross-section around centreline points p (M,2)."""
    ang = np.linspace(0, 2 * math.pi, 10, endpoint=False)
    offs = [(math.cos(a) * tube_r, math.sin(a) * tube_r) for a in ang]
    pts = []
    for dx, dz in offs:  # a disc of radius tube_r, isotropic in XY, lifted in Z
        for ux, uy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            pts.append(np.c_[p[:, 0] + ux * dx, p[:, 1] + uy * dx, np.full(len(p), z + dz)])
    return project(L, np.vstack(pts)).reshape(len(offs) * 4, len(p), 2)


def design_ring(
    L: Layout,
    margin_frac: float = 0.10,
    clear_floor: float = 0.025,
    clear_img: float = 8.0,
    tube_r: float = TUBE_R,
    n: int = 720,
    smooth: int = 31,
) -> dict:
    """Answer-footprint ring: the answer's base offset by a small margin, kept off neighbours.

    Centreline = the answer's base rectangle grown by (margin + tube radius), so the tube's
    inner edge stands `margin_frac * d` off the base on every side where there is room.
    Where that would bring the tube within `clear_floor` (world) of another scale's base on
    the floor, or within `clear_img` pixels of another scale's silhouette in the image, the
    centreline is pulled toward the answer's centre; if that takes it under the answer's own
    base it runs through the base at a height the base hides (`ring_z`).
    """
    a = L.scales[L.answer]
    c = np.array([a["x"], a["y"]])
    own = floor_rect(a)
    grow = margin_frac * a["d"] + tube_r
    others = [(floor_rect(s), scale_hull(L, s)) for i, s in enumerate(L.scales) if i != L.answer]
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    u = np.stack([np.cos(th), np.sin(th)], 1)
    want = np.empty(n)
    for k in range(n):
        lo, hi = 0.0, 3.0 * a["d"]
        for _ in range(50):  # offset boundary: rect_dist == grow along the ray
            mid = (lo + hi) / 2
            if rect_dist((c + mid * u[k])[None], own)[0] < grow:
                lo = mid
            else:
                hi = mid
        want[k] = lo

    def clamp(z: float) -> np.ndarray:
        rho = np.empty(n)
        for k in range(n):
            rs = np.linspace(0.0, want[k], 240)
            pts = c + rs[:, None] * u[k]
            ok = np.ones(len(rs), bool)
            cs = cross_section(L, pts, z, tube_r)  # (K, len(rs), 2)
            for rect, hull in others:
                ok &= rect_dist(pts, rect) >= tube_r + clear_floor
                sd = signed_dist_to_poly(cs.reshape(-1, 2), hull).reshape(cs.shape[:2])
                ok &= sd.min(0) >= clear_img
            bad = np.where(~ok)[0]
            rho[k] = want[k] if len(bad) == 0 else rs[max(bad[0] - 1, 0)]
        # Erode then average over the same window: smooth, and never outside the clamp.
        h = smooth // 2
        ext = np.concatenate([rho[-h:], rho, rho[:h]])
        ero = np.array([ext[i : i + smooth].min() for i in range(n)])
        ext = np.concatenate([ero[-h:], ero, ero[:h]])
        return np.convolve(ext, np.ones(smooth) / smooth, mode="valid")

    z = TUBE_Z
    rho = clamp(z)
    tucked = bool((rect_dist(c + rho[:, None] * u, own) < tube_r).any())
    if tucked:
        z = ring_z(a["d"], True, tube_r)
        rho = clamp(z)
    cl = c + rho[:, None] * u
    return {
        "centreline": cl,
        "z": z,
        "tucked": tucked,
        "grow": grow,
        "margin": grow - tube_r,
        "rho": rho,
        "want": want,
    }
