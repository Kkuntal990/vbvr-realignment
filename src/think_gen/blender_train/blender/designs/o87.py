"""O-87 training design: a drop of dye from a burette spreads through a vessel of water.

Scene: a titration / dye-testing wet bench. A glass vessel of water (the clip's shape:
tall beaker, wide-based conical flask, conical measure, round-bellied jar, waisted vessel or
rectangular tank, from the source's outline) stands on a white glazed titration tile on a
black epoxy-resin bench, with a white backdrop card behind it, as dye tests are watched. A
burette filled with the clip's dye is clamped to a retort stand above it; one drop hangs
from its tip, falls into the water and spreads. Context: the retort stand (cast base, rod,
boss head and clamp), a wash bottle, an amber reagent bottle, a box of lab wipes and a
test-tube rack on the bench, a grey lab wall with a pegboard drying rack.

Concept choice (three candidates, by physical plausibility):

1. **Burette over a vessel on a titration bench (chosen).** A drop that detaches from a
   clamped burette tip needs no hand; the white tile and backdrop are what chemists put
   behind a vessel to watch a colour spread, so the dye reads against a light ground; the six
   source outlines are all made as laboratory glass (beaker, conical flask, conical measure,
   round jar, waisted vessel, rectangular staining tank).
2. **Florist's bench: food colouring dripped into vases of the six shapes.** The vases fit
   the outlines, but nothing credible releases one drop without a hand (a dropper bottle
   must be squeezed): rejected.
3. **Bar counter: bitters dashed into glasses.** Same release problem, and a dash is a
   stream of several drops, not one: rejected.

Separation rule: no Out-of-Domain card stages a dye drop. Compared against G-273 (frosted
glass tanks on a wall shelf, workshop bench + glass_tanks kit), O-54 (glass tank and push
button on a white bench under white tiles) and O-2 (pigment mixing on paper); the In-Domain
O-75 (glass manifold on the lab_bench environment) is a different apparatus and bench.

Physics (never a scripted blob):

* **The fall is real.** The source drop falls 139-451 px in 21-38 frames, about 1/850 of
  gravity at this scale (0.075 mm per canvas px). The drop instead hangs from the burette tip
  at the source's start point (a 5.6 mm pendant drop, held still), detaches and falls under
  gravity so that it reaches the surface on the source's entry frame (adapter
  ``staged_drop``): 1-2 frames of fall at 16 fps.
* **The spread is simulated per clip.** 120,000 dye particles released at the entry point
  are carried by a kinematic-simulation turbulence field (32 divergence-free random Fourier
  modes with a Kolmogorov k^-5/3 spectrum, Fung et al. 1992: the coherent lobes) plus a
  random-flight (Ornstein-Uhlenbeck) velocity per particle (Thomson 1987: the dispersion),
  a weak initial plunge and molecular diffusion, and reflect off the vessel's walls, floor
  and surface. The eddy intensity grows over the clip (``SIGMA_W`` + ``SIGMA_W_RATE`` t:
  the dense dye overturning the column), because the source front advances at a constant
  4.8 px/frame while a cloud of constant intensity decelerates as it dilutes. The four
  constants were fitted once for the family on 40 clips x 12 settings (calibration run
  o87-calib2: mean |dyed-fraction gap| 0.041 to the source's front, 0/40 refused); nothing
  is fitted per clip. The concentration (particle density on an 8 px voxel grid,
  Gaussian-smoothed, normalised so mixed water reads 1) is written as an OpenVDB fog volume
  per frame and rendered with Beer-Lambert absorption calibrated so the fully mixed water
  shows the source's final tint through the vessel.
* **Refusal.** A clip whose simulated visible dye region (column tint >= ``THETA`` of the
  mixed tint) differs from the record's dyed region by more than ``MAX_FRACTION_GAP`` of the
  water (at 16, 48 frames after entry and on the last frame) raises: its outcome would not
  be the record's.
"""

from __future__ import annotations

import math
import os
import tempfile

import numpy as np

from think_gen.blender_train.record import TaskRecord

FAMILY = "O-87"
VERSION = "o87-v1"
CM_PER_PX = 0.0075  # world units are centimetres; 0.075 mm per canvas px (adapter MM_PER_PX)
CELL = 8.0  # voxel size, canvas px
N_PART = 120000
N_MODES = 32
U_RMS = 1.5  # px/frame, rms turbulence velocity (family fit, see module docstring)
LAMBDA = 0.5  # unsteadiness of the modes
K_MIN_FRAC, K_MAX_PX = 1.2, 24.0  # largest eddy 1.2 x vessel width, smallest 24 px
IMPACT_W, IMPACT_TAU = 3.0, 6.0  # initial plunge (px/frame) and its decay (frames)
D_MOL = 0.4  # px^2/frame molecular diffusion
SIGMA_W, T_L = 1.6, 400.0  # random-flight velocity (px/frame), Lagrangian time (frames)
SIGMA_W_RATE = 0.02  # growth of the eddy intensity, px/frame per frame
SUBSTEPS = 1
BLUR_CELLS = 1.3
THETA = 0.3  # visible where the column tint >= 0.3 of the mixed tint
CHECK_AFTER = (16, 48)
MAX_FRACTION_GAP = 0.15
RECT_DEPTH = 0.7  # rectangular tank depth / width


# --------------------------------------------------------------------------- geometry
class Domain:
    """The water body of one clip in canvas px: x right, y down, z towards the camera."""

    def __init__(self, scene: dict) -> None:
        self.shape = scene["shape"]
        self.left, self.top, self.right, self.bottom = (float(v) for v in scene["bounds"])
        self.ws = float(scene["water_surface_y"])
        self.cx = (self.left + self.right) / 2
        self.hw = (self.right - self.left) / 2
        self.h = self.bottom - self.top
        self.prof = np.asarray(scene["profile"], float)
        self.wall = float(scene["wall_line"])
        self.rect = self.shape == "rectangle"
        self.half_depth = RECT_DEPTH * self.hw

    def outer(self, y):
        v = np.clip((np.asarray(y, float) - self.top) / self.h, 0.0, 1.0)
        return np.interp(v, np.linspace(0, 1, len(self.prof)), self.prof) * self.hw

    def inner(self, y):
        return self.outer(y) - self.wall * self.hw

    def inside(self, p: np.ndarray) -> np.ndarray:
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        ok = (y >= self.ws) & (y <= self.bottom)
        r = self.inner(y)
        if self.rect:
            return ok & (np.abs(x - self.cx) <= r) & (np.abs(z) <= self.half_depth)
        return ok & (np.hypot(x - self.cx, z) <= r)

    def reflect(self, p: np.ndarray) -> np.ndarray:
        """Specular reflection of escaped particles back into the water (in place)."""
        y = p[:, 1]
        lo = y < self.ws
        y[lo] = 2 * self.ws - y[lo]
        hi = y > self.bottom
        y[hi] = 2 * self.bottom - y[hi]
        np.clip(y, self.ws, self.bottom, out=y)
        r = self.inner(y)
        if self.rect:
            for k, lim in ((0, r), (2, np.full_like(r, self.half_depth))):
                c = self.cx if k == 0 else 0.0
                d = p[:, k] - c
                out = np.abs(d) > lim
                d[out] = np.sign(d[out]) * (2 * lim[out] - np.abs(d[out]))
                p[:, k] = c + np.clip(d, -lim, lim)
        else:
            dx, dz = p[:, 0] - self.cx, p[:, 2]
            rr = np.hypot(dx, dz)
            out = rr > r
            if out.any():
                scale = np.where(out, np.maximum(2 * r - rr, 0.0) / np.maximum(rr, 1e-6), 1.0)
                p[:, 0] = self.cx + dx * scale
                p[:, 2] = dz * scale
        return p

    def grid(self) -> tuple[np.ndarray, tuple[int, int, int]]:
        """Voxel-grid origin (canvas x, y, z of voxel 0 centre) and shape (nx, ny, nz)."""
        xmax = float(self.outer(np.linspace(self.ws, self.bottom, 64)).max())
        zmax = self.half_depth if self.rect else xmax
        x0, y0, z0 = self.cx - xmax - CELL, self.ws - CELL / 2, -zmax - CELL
        nx = int(math.ceil((2 * xmax + 2 * CELL) / CELL)) + 1
        ny = int(math.ceil((self.bottom - self.ws + CELL) / CELL)) + 1
        nz = int(math.ceil((2 * zmax + 2 * CELL) / CELL)) + 1
        return np.array([x0, y0, z0]), (nx, ny, nz)


def _modes(rng: np.random.Generator, width: float) -> dict:
    """Random divergence-free Fourier modes with a k^-5/3 energy spectrum."""
    kmin, kmax = 2 * math.pi / (K_MIN_FRAC * 2 * width), 2 * math.pi / K_MAX_PX
    km = np.geomspace(kmin, kmax, N_MODES)
    dk = np.gradient(km)
    e = km ** (-5.0 / 3.0) * dk
    amp = np.sqrt(e / e.sum()) * U_RMS * math.sqrt(2.0 / 3.0)
    kd = rng.normal(size=(N_MODES, 3))
    kd /= np.linalg.norm(kd, axis=1, keepdims=True)
    k = kd * km[:, None]
    a = np.cross(kd, rng.normal(size=(N_MODES, 3)))
    b = np.cross(kd, rng.normal(size=(N_MODES, 3)))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    # eddy turnover rate u(k) k with u(k) ~ k^-1/3
    w = LAMBDA * U_RMS * km * (km / kmin) ** (-1.0 / 3.0)
    return {"k": k, "a": a * amp[:, None], "b": b * amp[:, None], "w": w,
            "phi": rng.uniform(0, 2 * math.pi, N_MODES)}  # fmt: skip


def _velocity(p: np.ndarray, t: float, m: dict) -> np.ndarray:
    ph = p @ m["k"].T + m["w"] * t + m["phi"]
    return np.cos(ph) @ m["a"] + np.sin(ph) @ m["b"]


def _blur(c: np.ndarray, sigma: float) -> np.ndarray:
    r = max(1, int(math.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out = c
    for ax in range(3):
        pad = [(0, 0)] * 3
        pad[ax] = (r, r)
        q = np.pad(out, pad, mode="constant")
        acc = np.zeros_like(out)
        n = out.shape[ax]
        for i, w in enumerate(k):
            sl = [slice(None)] * 3
            sl[ax] = slice(i, i + n)
            acc += w * q[tuple(sl)]
        out = acc
    return out


def simulate(rec: TaskRecord, seed: int) -> dict:
    """Simulate the dye; returns grid geometry, per-frame density and visible 2-D maps."""
    sc = rec.scene
    dom = Domain(sc)
    entry = int(sc["entry_frame"])
    x0 = float(sc["drop_start"][0])
    rng = np.random.default_rng(seed)
    modes = _modes(rng, dom.hw)
    origin, shape = dom.grid()
    nx, ny, nz = shape
    axes = [origin[k] + CELL * np.arange(n) for k, n in enumerate(shape)]
    centres = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    inside = dom.inside(centres)
    n_in = int(inside.sum())
    col_len = inside.sum(axis=2)  # voxels per (x, y) column
    r_drop = float(sc.get("drop_mm", 6.0)) / 2 / float(sc.get("mm_per_px", 0.13))
    p = rng.normal(size=(N_PART, 3)) * (r_drop / 2.0)
    p[:, 0] += x0
    p[:, 1] = dom.ws + np.abs(p[:, 1]) + 1.0
    p = dom.reflect(p)
    dens: dict[int, np.ndarray] = {}
    vis: dict[int, np.ndarray] = {}
    dt = 1.0 / SUBSTEPS
    # Random-flight (Ornstein-Uhlenbeck) velocity per particle: the sub-resolved eddies that
    # disperse the cloud; the Fourier modes carry its coherent lobes and filaments. The eddy
    # intensity grows as the dense dye overturns the water column (sigma_w = SIGMA_W +
    # SIGMA_W_RATE t, fitted once for the family): the source front advances at a constant
    # 4.8 px/frame while a cloud of constant eddy intensity decelerates as it dilutes.
    un = rng.normal(size=p.shape)
    decay = math.exp(-dt / T_L)
    kick = math.sqrt(1.0 - decay * decay)
    for f in range(entry, rec.frames):
        if f > entry:
            for s in range(SUBSTEPS):
                t = (f - entry - 1) + s * dt
                sw = SIGMA_W + SIGMA_W_RATE * t
                v1 = _velocity(p, t, modes) + sw * un
                v1[:, 1] += IMPACT_W * math.exp(-t / IMPACT_TAU)
                mid = dom.reflect(p + 0.5 * dt * v1)
                v2 = _velocity(mid, t + 0.5 * dt, modes) + sw * un
                v2[:, 1] += IMPACT_W * math.exp(-(t + 0.5 * dt) / IMPACT_TAU)
                new = p + dt * v2 + rng.normal(size=p.shape) * math.sqrt(2 * D_MOL * dt)
                q = dom.reflect(new.copy())
                # a particle reflected off a wall reverses its random-flight velocity there
                un = np.where(np.abs(q - new) > 1e-9, -un, un)
                p = q
                un = un * decay + rng.normal(size=p.shape) * kick
        idx = np.floor((p - origin) / CELL + 0.5).astype(int)
        for ax, n in enumerate(shape):
            np.clip(idx[:, ax], 0, n - 1, out=idx[:, ax])
        flat = (idx[:, 0] * ny + idx[:, 1]) * nz + idx[:, 2]
        c = np.bincount(flat, minlength=nx * ny * nz).astype(np.float32).reshape(shape)
        c = _blur(c, BLUR_CELLS) * inside
        tot = float(c.sum()) or 1.0
        c *= n_in / tot  # fully mixed water reads 1.0 everywhere
        dens[f] = c.astype(np.float32)
        tint = c.sum(axis=2) / np.maximum(col_len, 1)
        vis[f] = (tint >= THETA) & (col_len > 0)
    return {"origin": origin, "shape": shape, "inside": inside, "density": dens, "visible": vis,
            "entry": entry, "domain": dom}  # fmt: skip


def record_map(rec: TaskRecord, sim: dict, f: int) -> np.ndarray:
    """The record's dyed region (water ∩ disc(r(f))) on the simulation's (x, y) cells."""
    dom, origin, (nx, ny, _) = sim["domain"], sim["origin"], sim["shape"]
    sc = rec.scene
    entry = int(sc["entry_frame"])
    r = sc["front"]["r0"] + sc["front"]["v"] * (f - entry) if f >= entry else 0.0
    xs = origin[0] + CELL * np.arange(nx)
    ys = origin[1] + CELL * np.arange(ny)
    xx, yy = np.meshgrid(xs, ys, indexing="ij")
    water = sim["inside"].any(axis=2)
    return water & (np.hypot(xx - float(sc["drop_start"][0]), yy - dom.ws) <= r)


def outcome_check(rec: TaskRecord, sim: dict) -> dict:
    """Simulated vs record dyed fraction of the water (front view) at the check frames."""
    water = sim["inside"].any(axis=2)
    nw = max(int(water.sum()), 1)
    out = {}
    frames = [sim["entry"] + a for a in CHECK_AFTER if sim["entry"] + a < rec.frames]
    frames.append(rec.frames - 1)
    for f in frames:
        s = sim["visible"][f] & water
        r = record_map(rec, sim, f)
        inter = int((s & r).sum())
        union = int((s | r).sum()) or 1
        out[f] = {"sim": round(s.sum() / nw, 3), "record": round(r.sum() / nw, 3),
                  "iou": round(inter / union, 3)}  # fmt: skip
    return out


def refuse_if_wrong(rec: TaskRecord, sim: dict) -> dict:
    """Raise when the simulated spread is not the record's (O-23 pattern)."""
    chk = outcome_check(rec, sim)
    for f, c in chk.items():
        if abs(c["sim"] - c["record"]) > MAX_FRACTION_GAP:
            raise RuntimeError(f"simulated dyed fraction {c['sim']} vs record {c['record']} "
                               f"on frame {f}")  # fmt: skip
    return chk


# --------------------------------------------------------------------------- blender side
BENCH_GAP_PX = 19.0  # glass base: the vessel floor stands 2.5 mm above the bench
GLASS_MM = 2.0
DROP_STRETCH = 1.15  # pendant drop, height / width, while it hangs
LENS_MM = 70.0
CAM_YAW, CAM_PITCH = math.radians(24.0), math.radians(-9.0)
FRAME_FILL = 0.94
DROP_PX = 30.0  # projected drop diameter the camera distance is set for
EXPOSURE_EV = -0.3
# Units are cm, so a softbox ~76 cm away needs P = E pi d^2 with E ~ 2.5 for a white tile
# to read near white under the Standard view (Lambertian radiance E rho / pi).
SOFTBOX_W = 40000.0
WORLD_STRENGTH = 0.15
DYE_CONC = 30.0  # burette and drop concentration relative to the mixed water


def srgb_lin(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


class World:
    """Canvas px -> world cm. X along the canvas x through the vessel axis, -Y towards the
    camera (canvas depth z), Z up from the bench top."""

    def __init__(self, dom: Domain) -> None:
        self.cx = dom.cx
        self.bench_y = dom.bottom + BENCH_GAP_PX

    def p(self, x: float, y: float, z: float = 0.0) -> tuple[float, float, float]:
        return ((x - self.cx) * CM_PER_PX, -z * CM_PER_PX, (self.bench_y - y) * CM_PER_PX)

    def s(self, px: float) -> float:
        return px * CM_PER_PX


def _revolve(name: str, prof: list[tuple[float, float]], mat, n: int = 72):
    """Closed surface of revolution about Z from a (r, z) polyline, r >= 0 at both ends."""
    import render_designs as b

    verts, faces = [], []
    rings = []
    for r, z in prof:
        if r <= 1e-6:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
            continue
        rings.append(list(range(len(verts), len(verts) + n)))
        verts += [(r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), z)
                  for j in range(n)]  # fmt: skip
    for a, c in zip(rings, rings[1:]):
        if len(a) == 1 and len(c) == 1:
            continue
        if len(a) == 1:
            faces += [(a[0], c[j], c[(j + 1) % n]) for j in range(n)]
        elif len(c) == 1:
            faces += [(a[j], c[0], a[(j + 1) % n]) for j in range(n)]
        else:
            faces += [(a[j], c[j], c[(j + 1) % n], a[(j + 1) % n]) for j in range(n)]
    ob = b.mesh(name, verts, faces, mat)
    _outward(ob)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def _outward(ob) -> None:
    """Make a closed mesh's normals consistent and outward (refraction needs them)."""
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def _box_shell(name: str, hx: float, hy: float, z0: float, z1: float, wall: float, floor: float,
               mat):  # fmt: skip
    """Open-topped rectangular glass tank (outer half sizes hx, hy), walls and floor."""
    import render_designs as b

    o = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    i = [(-hx + wall, -hy + wall), (hx - wall, -hy + wall), (hx - wall, hy - wall),
         (-hx + wall, hy - wall)]  # fmt: skip
    verts = (
        [(x, y, z0) for x, y in o]
        + [(x, y, z1) for x, y in o]
        + [(x, y, z1) for x, y in i]
        + [(x, y, z0 + floor) for x, y in i]
    )
    faces = [(3, 2, 1, 0)]
    for k in range(4):
        k1 = (k + 1) % 4
        faces.append((k, k1, 4 + k1, 4 + k))  # outer wall
        faces.append((4 + k, 4 + k1, 8 + k1, 8 + k))  # rim
        faces.append((8 + k, 8 + k1, 12 + k1, 12 + k))  # inner wall
    faces.append((12, 13, 14, 15))  # inner floor
    ob = b.mesh(name, verts, faces, mat)
    _outward(ob)
    return ob


def _liquid_material(name: str, transmit_rgb: tuple[float, float, float] | None, density: float):
    """Refractive water (IOR 1.333), optionally dyed by Beer-Lambert absorption."""
    import bpy

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, ln = nt.nodes, nt.links
    for node in list(n):
        if node.type != "OUTPUT_MATERIAL":
            n.remove(node)
    out = n.get("Material Output")
    glassb = n.new("ShaderNodeBsdfGlass")
    glassb.inputs["IOR"].default_value = 1.333
    glassb.inputs["Roughness"].default_value = 0.0
    clear = n.new("ShaderNodeBsdfTransparent")
    path = n.new("ShaderNodeLightPath")
    mix = n.new("ShaderNodeMixShader")
    ln.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
    ln.new(glassb.outputs[0], mix.inputs[1])
    ln.new(clear.outputs[0], mix.inputs[2])
    ln.new(mix.outputs[0], out.inputs["Surface"])
    if transmit_rgb is not None:
        ab = n.new("ShaderNodeVolumeAbsorption")
        ab.inputs["Color"].default_value = (*transmit_rgb, 1.0)
        ab.inputs["Density"].default_value = density
        ln.new(ab.outputs[0], out.inputs["Volume"])
    return m


def absorption(rgb_target: tuple[float, float, float], length_cm: float) -> tuple[tuple, float]:
    """(Volume Absorption colour, density) giving linear transmittance ``rgb_target`` over
    ``length_cm`` (Cycles: sigma = density x (1 - colour))."""
    t = [min(max(v, 0.02), 0.985) for v in rgb_target]
    sig = [-math.log(v) / length_cm for v in t]
    smax = max(sig)
    return tuple(1.0 - s / smax for s in sig), smax


def _vdb_sequence(sim: dict, frames: int, tmp: str) -> str:
    """Write one OpenVDB fog volume per frame (empty before entry); returns frame 1's path."""
    import pyopenvdb as vdb

    nx, ny, nz = sim["shape"]
    for f in range(frames):
        g = vdb.FloatGrid()
        if f in sim["density"]:
            c = sim["density"][f]
            arr = np.ascontiguousarray(np.transpose(c, (0, 2, 1))[:, ::-1, ::-1], np.float32)
            g.copyFromArray(arr, tolerance=1e-3)
        g.transform = vdb.createLinearTransform(voxelSize=CELL * CM_PER_PX)
        g.gridClass = vdb.GridClass.FOG_VOLUME
        g.name = "density"
        vdb.write(os.path.join(tmp, f"dye_{f + 1:04d}.vdb"), grids=[g])
    return os.path.join(tmp, "dye_0001.vdb")


def _hide_outside(ob, frames: int, shown) -> None:
    for f in range(1, frames + 1):
        ob.hide_render = not shown(f - 1)
        ob.keyframe_insert("hide_render", frame=f)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def _invisible(ob) -> None:
    for attr in ("visible_camera", "visible_shadow", "visible_diffuse", "visible_glossy",
                 "visible_transmission", "visible_volume_scatter"):  # fmt: skip
        setattr(ob, attr, False)


def _fit_camera(points: list, target, drop_at=None, drop_d: float = 0.0) -> tuple:
    """Camera location on the (yaw, pitch) ray through ``target`` that frames ``points``.

    The camera stands as far back as the drop allows (it must span DROP_PX at 512^2, the
    verifier's 24 px floor with a margin), so the bench around the vessel is in view; never
    so close that a point leaves FRAME_FILL of the frame."""
    t = np.asarray(target, float)
    cy, cp = math.cos(CAM_YAW), math.cos(CAM_PITCH)
    back = np.array([math.sin(CAM_YAW) * cp, -cy * cp,
                     -math.sin(CAM_PITCH)])  # fmt: skip
    fwd = -back
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    half = 0.5 * FRAME_FILL * 36.0 / LENS_MM

    def worst(d: float) -> float:
        c = t + back * d
        m = 0.0
        for p in points:
            v = np.asarray(p, float) - c
            z = v @ fwd
            m = max(m, abs(v @ right) / z, abs(v @ up) / z)
        return m

    lo, hi = 1.0, 400.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if worst(mid) > half:
            lo = mid
        else:
            hi = mid
    d = hi
    if drop_at is not None:
        # distance from the drop at which it spans DROP_PX: px = 512 (lens/36) d_drop / dist
        k = 512 * LENS_MM / 36.0
        dist_drop = k * drop_d / DROP_PX
        c0 = t + back * d
        along = float((np.asarray(drop_at, float) - c0) @ fwd)
        d = max(d, d + dist_drop - along)
    return tuple(t + back * d), tuple(t)


BENCH_Z, BASE_TOP, TILE_T = -1.9, -0.7, 0.7  # bench, retort base and tile tops (cm)


class CamModel:
    """Pinhole model of the fitted Blender camera (square frame, 36 mm sensor)."""

    def __init__(self, loc, look) -> None:
        self.c = np.asarray(loc, float)
        f = np.asarray(look, float) - self.c
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0, 0, 1.0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.k = 512 * LENS_MM / 36.0

    def image(self, p) -> tuple[float, float]:
        v = np.asarray(p, float) - self.c
        z = v @ self.f
        return 256 + self.k * (v @ self.r) / z, 256 - self.k * (v @ self.u) / z

    def on_plane_z(self, px: float, py: float, z0: float) -> np.ndarray:
        """World point on the horizontal plane z = z0 seen at image (px, py)."""
        d = self.f + (px - 256) / self.k * self.r - (py - 256) / self.k * self.u
        t = (z0 - self.c[2]) / d[2]
        return self.c + d * t


def _props(m: dict, rmax: float, rim_z: float, x_tip: float, top_z: float) -> None:
    """Retort stand and clamp, amber dropper bottle, graduated cylinder, stirring rod and a
    test-tube rack, sized for the close bench view and placed beside / behind the vessel
    where the fitted camera sees them (checked on the probe framings: left column x 100-220,
    right column x 380-510 of 512; nothing in front of the vessel or under the drop)."""
    import render_designs as b

    sx, sy = -4.6, 5.0  # retort rod: left of and behind the vessel
    base_h = BASE_TOP - BENCH_Z
    b.box("Retort stand base", (-2.5, 2.5, (BENCH_Z + BASE_TOP) / 2), (20.0, 13.0, base_h),
          m["iron"], bevel=0.25)  # fmt: skip
    b.cyl("Retort stand rod", (sx, sy, BASE_TOP + 30.0), 0.6, 60.0, m["steel"])
    bz = top_z + 3.2
    b.box("Boss head", (sx, sy, bz), (1.6, 1.6, 2.0), m["iron"], bevel=0.15)
    b.cyl("Boss head screw", (sx - 1.3, sy, bz), 0.3, 1.4, m["steel"], axis="X")
    b.cyl("Boss screw knob", (sx - 2.1, sy, bz), 0.55, 0.45, m["black"], axis="X")
    b.tube("Burette clamp arm", [(sx, sy, bz), (x_tip, 0.0, bz)], 0.35, m["steel"])
    for side in (-1, 1):
        b.box("Clamp jaw rubber", (x_tip, side * 0.8, bz), (1.4, 0.45, 1.8), m["rubber"],
              bevel=0.12)  # fmt: skip
    b.cyl("Clamp wing nut", (x_tip + 1.1, 0.0, bz), 0.4, 0.5, m["steel"], axis="X")
    # amber dropper bottle (30 ml) with a rubber-bulb dropper cap, left
    ax, ay = -rmax - 2.6, 2.0
    b.lathe("Amber dropper bottle", [(0, 1.45), (4.6, 1.45), (5.2, 1.0), (5.6, 0.75), (6.0, 0.75)],
            m["amber"], center=(ax, ay, 0.0))  # fmt: skip
    b.cyl("Dropper cap collar", (ax, ay, 6.35), 0.85, 0.7, m["black"])
    b.lathe("Dropper rubber bulb", [(0, 0.55), (0.9, 0.6), (1.5, 0.45), (1.9, 0.0)], m["rubber"],
            center=(ax, ay, 6.7))  # fmt: skip
    b.box("Dropper bottle label", (ax + 0.2, ay - 1.42, 2.4), (1.9, 0.05, 2.0), m["paper"], bevel=0)
    # 10 ml graduated cylinder with a hexagonal foot, right
    gx, gy = rmax + 2.2, 3.0
    b.cyl("Cylinder hex foot", (gx, gy, 0.15), 1.3, 0.3, m["glass_props"], vertices=6)
    b.cyl("Graduated cylinder", (gx, gy, 4.6), 0.65, 8.6, m["glass_props"])
    for k in range(8):
        b.torus("Cylinder graduation", (gx, gy, 1.5 + k * 0.9), 0.655, 0.008, m["mark"])
    # glass stirring rod resting on the tile, front right
    b.tube("Glass stirring rod", [(rmax + 0.9, -3.3, 0.18), (rmax + 4.2, -1.6, 0.18)], 0.18,
           m["glass_props"])  # fmt: skip
    # small polypropylene test-tube rack with four tubes, behind left
    tx, ty = -rmax - 3.4, 8.5
    for zz in (0.6, 3.2):
        b.box("Test tube rack shelf", (tx, ty, BASE_TOP + zz), (7.0, 2.4, 0.25), m["rack"],
              bevel=0.05)  # fmt: skip
    for k in range(4):
        x = tx - 2.4 + 1.6 * k
        b.cyl("Test tube", (x, ty, BASE_TOP + 4.5), 0.55, 7.5, m["glass_props"])
    for xx in (tx - 3.3, tx + 3.3):
        b.box("Test tube rack end", (xx, ty, BASE_TOP + 2.0), (0.25, 2.4, 4.0), m["rack"],
              bevel=0.03)  # fmt: skip


def build(rec: TaskRecord, ctx) -> object:  # noqa: C901 - one scene
    """Build, simulate and keyframe the scene for one O-87 record."""
    import bpy
    import render_designs as b
    from mathutils import Vector
    from review_o75_vessels import glass, shell

    from think_gen.blender_train.blender.common import Built, phrase_map

    sc = rec.scene
    dom = Domain(sc)
    w = World(dom)
    frames = rec.frames
    sim = simulate(rec, int(rec.clip_id) if rec.clip_id.isdigit() else ctx.seed)
    check = refuse_if_wrong(rec, sim)
    tmp = tempfile.mkdtemp(prefix=f"o87_{rec.clip_id}_")
    first_vdb = _vdb_sequence(sim, frames, tmp)

    ink = tuple(int(v) for v in sc["ink"])
    dye_rgb = tuple(rec.answer["dyed_color"])
    water_lin = [srgb_lin(v) for v in (217, 233, 242)]
    target = [srgb_lin(c) / wl for c, wl in zip(dye_rgb, water_lin)]
    mid_y = (dom.ws + dom.bottom) / 2
    l_ref = 2 * w.s(float(dom.inner(mid_y)))
    dye_col, dye_density = absorption(tuple(target), l_ref)
    conc_col, conc_density = absorption(tuple(srgb_lin(c) for c in ink), 0.6)

    m = {
        "iron": b.mat("Cast iron stand", (46, 48, 52), 0.6, 0.4),
        "steel": b.mat("Zinc-plated steel", (170, 174, 178), 0.3, 0.85),
        "black": b.mat("Black bakelite", (24, 24, 26), 0.5),
        "rubber": b.mat("Clamp jaw rubber", (150, 40, 30), 0.8),
        "ldpe": b.mat("LDPE wash bottle", (236, 236, 228), 0.45),
        "amber": b.mat("Amber glass", (120, 62, 18), 0.08, 0.0, 0.6),
        "paper": b.mat("Label paper", (242, 242, 236), 0.8),
        "wipes": b.mat("Wipes box carton", (232, 232, 226), 0.7),
        "rack": b.mat("Polypropylene rack", (210, 214, 220), 0.5),
        "glass_props": glass(),
        "epoxy": b.mat("Black epoxy resin worktop", (30, 31, 33), 0.35),
        "tile": b.mat("White glazed titration tile", (240, 240, 236), 0.18),
        "card": b.mat("White backdrop card", (238, 238, 234), 0.85),
        "wall": b.mat("Lab wall paint", (182, 186, 186), 0.9),
        "peg": b.mat("Pegboard laminate", (226, 228, 228), 0.6),
        "mark": b.mat("Printed graduation enamel", (245, 245, 245), 0.5),
    }
    gl = glass()
    water = _liquid_material("Clear water", None, 0.0)
    conc = _liquid_material(f"Concentrated dye {ink}", conc_col, conc_density)

    # --- vessel and water (from the clip's own outline)
    rim_z = w.p(0, dom.top)[2]
    floor_z = w.p(0, dom.bottom)[2]
    ws_z = w.p(0, dom.ws)[2]
    gw = GLASS_MM / 10.0
    ys = np.linspace(dom.top, dom.bottom, 40)
    # The water body is the source's (and the simulation's) interior; the glass wall is
    # built outward from it, so dye, water and glass never overlap.
    if dom.rect:
        wx_ = w.s(float(dom.inner(dom.ws)))
        wy_ = w.s(dom.half_depth)
        _box_shell("Rectangular glass tank", wx_ + gw, wy_ + gw, 0.0, rim_z, gw, floor_z, gl)
        b.box("Water", (0, 0, (floor_z + ws_z) / 2 + 0.0025),
              (2 * wx_ - 0.01, 2 * wy_ - 0.01, ws_z - floor_z - 0.005), water, bevel=0)  # fmt: skip
        r_front = wy_ + gw
    else:
        rin = [w.s(float(dom.inner(y))) + 0.005 for y in ys]  # rim -> bottom
        zs = [w.p(0, y)[2] for y in ys]
        outer = [(r + gw, z) for r, z in zip(rin[::-1], zs[::-1])]
        outer[0] = (outer[0][0], 0.0)
        inner = list(zip(rin, zs))
        prof = [(0.0, 0.0)] + outer + [(rin[0] + gw / 2, rim_z + gw / 3)] + inner + \
            [(0.0, floor_z)]  # fmt: skip
        _revolve("Glass vessel", prof, gl)
        wys = np.linspace(dom.ws, dom.bottom, 30)
        wprof = [(0.0, ws_z)] + [(w.s(float(dom.inner(y))), w.p(0, y)[2]) for y in wys] + \
            [(0.0, floor_z + 0.005)]  # fmt: skip
        _revolve("Water", wprof, water)
        r_front = max(rin) + gw
        # printed graduation ticks on the camera side (no numerals)
        for k in range(1, 6):
            yk = dom.bottom - k * (dom.bottom - dom.top) / 7
            rk = w.s(float(dom.inner(yk))) + gw + 0.02
            ang = -math.pi / 2 + math.radians(18)
            b.box("Graduation tick", (rk * math.cos(ang), rk * math.sin(ang), w.p(0, yk)[2]),
                  (0.9 if k % 2 else 0.5, 0.02, 0.06), m["mark"], bevel=0.0)  # fmt: skip
    # --- dye volume (simulated), the bench, tile and backdrop
    vol = bpy.data.volumes.new(f"Dye {rec.clip_id}")
    vol.filepath = first_vdb
    vol.is_sequence = True
    vol.frame_duration = frames
    vol.frame_start = 1
    vol.frame_offset = 0
    vol.sequence_mode = "CLIP"
    dye_ob = bpy.data.objects.new("Simulated dye", vol)
    bpy.context.collection.objects.link(dye_ob)
    o, (nx, ny, nz) = sim["origin"], sim["shape"]
    dye_ob.location = w.p(o[0], o[1] + (ny - 1) * CELL, o[2] + (nz - 1) * CELL)
    dm = bpy.data.materials.new("Dye absorption")
    dm.use_nodes = True
    dn = dm.node_tree.nodes
    for node in list(dn):
        if node.type != "OUTPUT_MATERIAL":
            dn.remove(node)
    attr = dn.new("ShaderNodeAttribute")
    attr.attribute_name = "density"
    mul = dn.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = dye_density
    dm.node_tree.links.new(attr.outputs["Fac"], mul.inputs[0])
    ab = dn.new("ShaderNodeVolumeAbsorption")
    ab.inputs["Color"].default_value = (*dye_col, 1.0)
    dm.node_tree.links.new(mul.outputs[0], ab.inputs["Density"])
    dm.node_tree.links.new(ab.outputs[0], dn.get("Material Output").inputs["Volume"])
    dye_ob.data.materials.append(dm)

    b.box("Epoxy resin bench top", (0, 5.0, BENCH_Z - 1.25), (140.0, 70.0, 2.5), m["epoxy"],
          bevel=0.4)  # fmt: skip
    b.box("White titration tile", (0, 0, -TILE_T / 2), (10.0, 10.0, TILE_T), m["tile"], bevel=0.12)
    card_w = 2 * w.s(float(dom.outer(ys).max())) + 1.5
    card_h = rim_z + 2.5 - BASE_TOP
    b.box("White backdrop card", (0, 6.0, BASE_TOP + card_h / 2), (card_w, 0.12, card_h),
          m["card"], bevel=0.0)  # fmt: skip
    for side in (-1, 1):
        b.box("Backdrop card stand", (side * card_w * 0.3, 6.6, BASE_TOP + 0.4),
              (1.4, 2.4, 0.8), m["card"], bevel=0.1)  # fmt: skip
    b.box("Lab wall", (0, 38.0, 40.0), (200.0, 2.0, 100.0), m["wall"], bevel=0)
    b.box("Pegboard drying rack", (34.0, 36.6, 34.0), (40.0, 1.0, 36.0), m["peg"], bevel=0.2)
    for i in range(4):
        for j in range(3):
            px, pz = 20.0 + 9.0 * i, 22.0 + 11.0 * j
            b.cyl("Drying peg", (px, 35.0, pz), 0.35, 4.0, m["rack"], axis="Y")
            if (i + j) % 2 == 0:
                b.cyl("Inverted test tube", (px, 33.0, pz - 3.5), 0.9, 9.0, m["glass_props"])

    # --- burette with dye, drop
    x0, y0 = (float(v) for v in sc["drop_start"])
    r_drop = w.s(float(rec.entity("drop").geom.params["r"]))
    tip_z = w.p(0, y0)[2] + r_drop * DROP_STRETCH
    xt = w.p(x0, 0)[0]
    tip = shell("Burette tip", 0.12, 0.22, 2.4, gl, closed=False)
    tip.location = (xt, 0, tip_z)
    b.lathe("Burette taper", [(0, 0.22), (2.5, 0.62)], gl, center=(xt, 0, tip_z + 2.4))
    tube = shell("Burette tube", 0.5, 0.62, 50.0, gl, closed=False)
    tube.location = (xt, 0, tip_z + 4.9)
    b.cyl("Burette dye column", (xt, 0, tip_z + 4.9 + 25.0), 0.49, 49.8, conc)
    b.cyl("Burette tip dye", (xt, 0, tip_z + 1.2), 0.115, 2.38, conc)
    for k in range(12):
        b.torus("Burette graduation", (xt, 0, tip_z + 6.0 + k * 1.0), 0.625, 0.012, m["black"])
    drop = b.sphere("Dye drop", (0, 0, 0), r_drop, conc)
    detach = int(sc.get("detach_frame", 0))
    track = rec.entity("drop").track
    for f in range(frames):
        s = track[f]
        hanging = f <= detach
        drop.scale = (1.0, 1.0, DROP_STRETCH if hanging else 1.0)
        drop.location = w.p(s["x"], s["y"])
        drop.hide_render = not s.get("visible", True)
        for path in ("location", "scale", "hide_render"):
            drop.keyframe_insert(path, frame=f + 1)
    for fc in drop.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"

    # --- camera: oblique, fitted to the drop, the burette tip and the vessel
    rmax = w.s(float(dom.outer(ys).max()))
    pts = [(xt, 0, tip_z + 0.8), (xt, 0, w.p(0, y0)[2] - r_drop)]
    for z in (0.0, rim_z):
        for a in range(8):
            ang = 2 * math.pi * a / 8
            pts.append((rmax * math.cos(ang), (r_front if dom.rect else rmax) * math.sin(ang), z))
    tgt = (0.0, 0.0, (tip_z + 0.0) / 2)
    loc, look = _fit_camera(pts, tgt, drop_at=w.p(x0, y0), drop_d=2 * r_drop)
    _props(m, rmax, rim_z, xt, tip_z)
    cam = b.camera(loc, look, LENS_MM)
    cam.data.sensor_width = 36
    cam.data.clip_start, cam.data.clip_end = 1.0, 2000.0
    camv = np.asarray(loc)

    # --- mask proxies on a plane in front of the vessel, along camera rays
    plane_y = -(r_front + 0.4)

    def to_plane(p) -> tuple[np.ndarray, float]:
        p = np.asarray(p, float)
        t = (plane_y - camv[1]) / (p[1] - camv[1])
        return camv + (p - camv) * t, t

    proxy_mat = None
    drop_proxy = b.sphere("Drop mask proxy", (0, 0, 0), 1.0, proxy_mat)
    _invisible(drop_proxy)
    for f in range(frames):
        s = track[f]
        q, t = to_plane(w.p(s["x"], s["y"]))
        hanging = f <= detach
        drop_proxy.location = tuple(q)
        drop_proxy.rotation_euler = Vector(tuple(camv - q)).to_track_quat("-Y", "Z").to_euler()
        drop_proxy.scale = (r_drop * t, 0.01, r_drop * t * (DROP_STRETCH if hanging else 1.0))
        drop_proxy.hide_render = not s.get("visible", True)
        for path in ("location", "rotation_euler", "scale", "hide_render"):
            drop_proxy.keyframe_insert(path, frame=f + 1)
    for fc in drop_proxy.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    kf = sorted({0, frames - 1, *(int(e["frame"]) for e in rec.events)})
    dye_proxies = []
    xs = o[0] + CELL * np.arange(nx)
    ysg = o[1] + CELL * np.arange(ny)
    for f in kf:
        if f not in sim["visible"]:
            continue
        vm = sim["visible"][f]
        verts, faces = [], []
        for i, j in zip(*np.nonzero(vm)):
            k = len(verts)
            for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
                q, _ = to_plane(w.p(xs[i] + dx * CELL, ysg[j] + dy * CELL))
                verts.append(tuple(q))
            faces.append((k, k + 1, k + 2, k + 3))
        if not faces:
            continue
        ob = b.mesh(f"Dye mask proxy {f}", verts, faces, None)
        _invisible(ob)
        _hide_outside(ob, frames, lambda g, f=f: g == f)
        dye_proxies.append(ob)

    # --- world and lights: one softbox over the bench, the backdrop lit evenly
    world = bpy.data.worlds.new("Lab ambience")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    hdri = ctx.assets / "hdri" / "art_studio_2k.hdr"
    if hdri.exists():
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri), check_existing=True)
        world.node_tree.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = WORLD_STRENGTH
    dat = bpy.data.lights.new("Bench softbox", "AREA")
    dat.shape, dat.size, dat.size_y, dat.energy = "RECTANGLE", 60.0, 40.0, SOFTBOX_W
    soft = bpy.data.objects.new("Bench softbox", dat)
    bpy.context.collection.objects.link(soft)
    soft.location = (10.0, -30.0, 75.0)
    soft.rotation_euler = (
        (Vector((0.0, 4.0, 8.0)) - soft.location).to_track_quat("-Z", "Y").to_euler()
    )
    scene = bpy.context.scene
    # The dye is a VDB sequence; persistent data could keep frame 1's grid in Cycles.
    scene.render.use_persistent_data = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE_EV
    # glass wall + water + glass wall + back: 6 bounces left the water black (o87-probe1)
    scene.cycles.max_bounces = 24
    scene.cycles.transmission_bounces = 24
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.volume_bounces = 1
    scene.cycles.volume_step_rate = 1.0
    scene.cycles.volume_max_steps = 256
    bpy.context.view_layer.update()

    dye = rec.entity("dye")

    def dye_anchor(f: int):
        s = dye.track[f]
        q, _ = to_plane(w.p(s["x"], s["y"]))
        return tuple(q)

    def drop_anchor(f: int):
        s = track[f]
        q, _ = to_plane(w.p(s["x"], s["y"]))
        return tuple(q)

    def key(f: int) -> str:
        return "hold" if f <= detach else str(f)

    rules = [("An ink droplet falls from above", "An ink droplet falls from a burette tip above"),
             ("a glass beaker filled with water", "a glass vessel filled with water")]  # fmt: skip
    return Built(
        camera=cam,
        entity_objects={"drop": [drop_proxy], "dye": dye_proxies},
        anchors={"drop": drop_anchor, "dye": dye_anchor},
        prompt=phrase_map(rec.prompt, rules),
        identity_objects={},
        audit={
            "identity_entities": ["dye"],
            "view_transform": "Standard",
            "exposure_ev": EXPOSURE_EV,
            "shape": dom.shape,
            "outcome_check": {str(k): v for k, v in check.items()},
            "dye_absorption": {
                "color": [round(v, 4) for v in dye_col],
                "density_per_cm": round(dye_density, 4),
            },
            "camera_fit": [round(v, 3) for v in loc],
            "detach_frame": detach,
            "flags": list(rec.flags),
            "sim": {
                "particles": N_PART,
                "modes": N_MODES,
                "u_rms": U_RMS,
                "sigma_w": SIGMA_W,
                "sigma_w_rate": SIGMA_W_RATE,
                "impact_w": IMPACT_W,
                "t_l": T_L,
                "cell_px": CELL,
            },
        },
        state_key=key,
    )
