"""O-64 (animal matching): iced animal-face cookies moved onto a chocolate-piped template sheet.

The abstract clip (800x500, 120 frames at 30 fps) shows four cartoon animal faces (bear,
rabbit, dog, cat) lying loose on the left half and four dark line outlines of the same
silhouettes in a 2x2 grid on the right half, behind a thin vertical divider. From about
frame 31 to frame 88 all four faces glide together, each in a straight line, into the
outline of the same animal, and they hold there to the end.

Round 3 (`render_any.bind_sorter`) was rejected by the owner ("this is very bad"): it
offset each biscuit by its own final position, so the biscuits started in the answer
layout and slid off the right edge; the destinations were built with the same offset
(mostly out of frame), carried the animal's colour and a printed BEAR/RABBIT/DOG/CAT label,
and the layered dough/icing/rim read as stacks of plates. The recovered tracks also jump
between faces where they overlap, and 00002's rabbit track sits on its target for the
first 33 frames.

This module replaces that staging for O-64 only:
- the silhouettes are the source's own primitives (ellipses; triangles for the cat's
  ears), fitted to the first-frame outlines and constant across all five samples;
- each cookie is a baked dough base cut to that silhouette, flooded with icing in the
  recorded colour, with piped contours and the source's facial features (eyes, nose,
  muzzle, inner ears, teeth, tongue, whiskers) at their measured positions;
- the destinations are the same primitive outlines piped in dark chocolate on a sheet of
  baking parchment (no labels, no colour), exactly as the abstract draws them; the cookies
  start on a charcoal silicone mat, and the strip of bench between mat and parchment is
  the abstract's divider;
- the motion is measured, not taken from the jumping tracks: straight lines from the
  measured start to the recorded target, on the measured common progress curve;
- where faces overlap, the cookie the abstract draws on top rests on the one below it,
  only while they overlap.
"""

from __future__ import annotations

import math

import numpy as np

# World units per source pixel: the 800-px source frame spans 8.4 units of bench, which puts
# a face at ~1.0 unit (the render_any MIN_ELEMENT legibility target).
U = 0.0105
SRC_W, SRC_H = 800.0, 500.0

# Silhouette primitives in source pixels relative to the input.json target (mapped to the
# source frame). Fitted to the first-frame outline drawing of 00000 (cv2.fitEllipse on the
# outline pixels; cat ears by minimum enclosing triangle), and checked against the outlines
# and final faces of all five samples: the templates do not vary between samples.
PARTS = {
    "bear": [
        ("ear", "ell", (-33.7, -32.2, 15.0, 15.0)),
        ("ear", "ell", (33.7, -32.2, 15.0, 15.0)),
        ("head", "ell", (0.0, 8.2, 44.1, 37.15)),
    ],
    "rabbit": [
        ("ear", "ell", (-16.0, -28.0, 10.5, 32.25)),
        ("ear", "ell", (15.5, -28.0, 10.5, 32.25)),
        ("head", "ell", (-0.5, 28.0, 39.5, 30.65)),
    ],
    "dog": [
        ("ear", "ell", (-41.0, -7.2, 17.2, 23.65)),
        ("ear", "ell", (40.0, -7.2, 17.2, 23.65)),
        ("head", "ell", (-0.5, -0.7, 44.1, 35.1)),
    ],
    "cat": [
        ("ear", "tri", ((-18.4, -50.6), (-35.3, -16.0), (-11.4, -28.2))),
        ("ear", "tri", ((16.9, -50.6), (33.8, -16.0), (9.9, -28.2))),
        ("head", "ell", (-0.78, 10.55, 44.2, 37.15)),
    ],
}

DARK = (40, 33, 30)  # eyes, noses, piped features
# Facial features, source px relative to the target, measured on the final frame of 00000.
# kind: flood (flat icing), dome (glossy bead), pipe (piped line), rect (flood rectangle).
FEATURES = {
    "bear": [
        ("flood", "ell", (0.0, 25.25, 23.0, 14.0), (204, 164, 122)),
        ("dome", "ell", (-15.75, 0.5, 6.9, 7.5), DARK),
        ("dome", "ell", (16.25, 0.5, 6.9, 7.5), DARK),
        ("dome", "ell", (0.6, 19.4, 9.4, 6.9), DARK),
        ("pipe", "arc", ((-11.25, 27.0), (0.0, 31.25), (11.25, 27.0)), DARK),
    ],
    "rabbit": [
        ("flood_ear", "ell", (-15.9, -28.1, 7.9, 25.6), (250, 170, 174)),
        ("flood_ear", "ell", (16.0, -28.1, 7.75, 25.6), (250, 170, 174)),
        ("dome", "ell", (-15.75, 22.0, 7.0, 7.5), DARK),
        ("dome", "ell", (16.25, 22.0, 7.0, 7.5), DARK),
        ("rect", "rect", (-5.0, 40.0, 5.0, 51.75), (250, 248, 240)),
        ("pipe", "line", ((0.0, 40.0), (0.0, 51.75)), DARK),
        ("dome", "ell", (0.5, 35.0, 6.0, 4.5), (246, 146, 158)),
    ],
    "dog": [
        ("flood", "ell", (0.25, 24.1, 7.25, 8.4), (242, 126, 138)),
        ("dome", "ell", (-15.75, -10.5, 7.25, 7.25), DARK),
        ("dome", "ell", (16.25, -10.5, 7.25, 7.25), DARK),
        ("dome", "ell", (-0.1, 8.4, 11.9, 7.9), DARK),
    ],
    "cat": [
        ("dome", "ell", (-15.75, 6.75, 7.25, 7.25), DARK),
        ("dome", "ell", (16.25, 6.75, 7.25, 7.25), DARK),
        ("flood", "tri", ((0.0, 13.75), (-6.25, 23.75), (6.5, 23.75)), (246, 146, 158)),
        ("pipe", "line", ((-40.75, 13.25), (-8.0, 20.75)), DARK),
        ("pipe", "line", ((-39.25, 27.0), (-8.0, 27.0)), DARK),
        ("pipe", "line", ((40.75, 13.25), (8.25, 20.75)), DARK),
        ("pipe", "line", ((8.25, 27.0), (40.75, 27.0)), DARK),
    ],
}

# Measured start of each face (source px, face template anchor): median of the recovered
# track over frames 0-28 (00002's rabbit: from its moving frames, since its recovered track
# sits on its target while hidden under the cat), refined by template matching on frames
# 0/10/20/28 of the abstract (all offsets <= 1 px and identical across those frames).
STARTS = {
    "00000": {
        "bear": (154.7, 307.8),
        "rabbit": (307.2, 195.1),
        "dog": (239.6, 336.9),
        "cat": (127.3, 316.4),
    },
    "00001": {
        "cat": (228.3, 330.5),
        "dog": (131.2, 337.5),
        "bear": (267.8, 260.9),
        "rabbit": (139.6, 161.7),
    },
    "00002": {
        "cat": (214.8, 210.2),
        "dog": (231.2, 378.1),
        "rabbit": (217.4, 236.7),
        "bear": (290.6, 211.5),
    },
    "00003": {
        "bear": (282.8, 156.2),
        "rabbit": (206.2, 382.6),
        "cat": (128.9, 175.8),
        "dog": (245.3, 307.8),
    },
    "00004": {
        "bear": (215.6, 246.9),
        "cat": (103.3, 321.7),
        "dog": (218.8, 325.0),
        "rabbit": (282.2, 396.1),
    },
}

# Draw order, top first, measured on the abstract where faces overlap.
ORDER = {
    "00000": ["bear", "cat", "dog", "rabbit"],
    "00001": ["dog", "cat", "bear", "rabbit"],
    "00002": ["bear", "cat", "dog", "rabbit"],
    "00003": ["dog", "rabbit", "bear", "cat"],
    "00004": ["cat", "dog", "bear", "rabbit"],
}

# Common progress along start->target per frame (0 = start, 1 = target), measured on the
# abstract: per-face best progress along its line (inlier template matching), median over the
# 20 faces of all five samples; every face stays within 0.01 of it (one occluded frame 0.07).
PROGRESS = (
    [0.0] * 33
    + [
        0.005,
        0.01,
        0.015,
        0.02,
        0.03,
        0.035,
        0.045,
        0.055,
        0.07,
        0.085,
        0.098,
        0.11,
        0.13,
        0.145,
        0.165,
        0.185,
        0.208,
        0.23,
        0.255,
        0.275,
        0.305,
        0.33,
        0.36,
        0.385,
        0.415,
        0.45,
        0.48,
        0.515,
        0.55,
        0.58,
        0.61,
        0.64,
        0.67,
        0.695,
        0.72,
        0.745,
        0.77,
        0.79,
        0.812,
        0.835,
        0.855,
        0.87,
        0.885,
        0.9,
        0.915,
        0.93,
        0.94,
        0.95,
        0.965,
        0.97,
        0.98,
        0.985,
        0.99,
        0.995,
        0.995,
    ]
    + [1.0] * 32
)

MAT_BOX = (10.0, 14.0, 394.0, 486.0)  # charcoal silicone mat, source px (x0, y0, x1, y1)
SHEET_BOX = (406.0, 14.0, 790.0, 486.0)  # baking parchment with the piped outlines
MAT_TOP, SHEET_TOP = 0.012, 0.004
DOUGH_H, ICING_H = 0.085, 0.022
STACK_H = 0.125  # a cookie resting on another sits this much higher
OUTLINE_R = 0.022  # chocolate line radius (world); the source line is ~2.5 px, thickened to read


def src(q, P: dict):
    """Canvas (1024, y-down) -> source frame px."""
    k = float((P.get("coordinate_mapping") or {}).get("isotropic_scale", 1.28))
    top = (1024.0 - float(P["height"]) * k) / 2
    return (q[0] / k, (q[1] - top) / k)


def canvas(q, P: dict):
    k = float((P.get("coordinate_mapping") or {}).get("isotropic_scale", 1.28))
    top = (1024.0 - float(P["height"]) * k) / 2
    return [q[0] * k, q[1] * k + top]


def world(q):
    """Source px -> world (x, y), source frame centred on the origin."""
    return ((q[0] - SRC_W / 2) * U, -(q[1] - SRC_H / 2) * U)


def prepare(P: dict, card: dict) -> tuple[dict, dict]:
    """Replace the jumping recovered tracks by the measured straight tracks; stage overrides."""
    s = str(P["sample"])
    frames = int(P["frames"])
    prog = (PROGRESS + [1.0] * frames)[:frames]
    meta = {"sample": s, "order_top_first": ORDER[s], "progress": prog, "objects": []}
    for o in P.get("objects") or []:
        an = o["animal"]
        a = np.array(STARTS[s][an], float)
        e = np.array(src(o["target"], P), float)
        track = [(a + t * (e - a)).tolist() for t in prog]
        o["path_recovered"] = o.get("path")
        o["path"] = [canvas(q, P) for q in track]
        o["o64_track_src"] = track
        meta["objects"].append(
            {"animal": an, "start_src": a.round(2).tolist(), "target_src": e.round(2).tolist()}
        )
    P["o64"] = meta
    # The loose white dough rounds of `bakery_bench` read as extra task objects (G-131
    # lesson); the sequence variant is the same bakery without them.
    card = dict(card, environment="bakery_bench_sequence", elevation=70, fill=0.96, lens=50)
    return P, card


# ------------------------------------------------------------------ geometry helpers
def _ell(cx, cy, a, b, n=72):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[cx + a * np.cos(t), cy + b * np.sin(t)]


def _shape(kind, g, inset=0.0, n=72):
    """Polygon (source px) of a primitive, shrunk by `inset` px."""
    if kind == "ell":
        cx, cy, a, b = g
        return _ell(cx, cy, max(a - inset, 0.6), max(b - inset, 0.6), n)
    if kind == "rect":
        x0, y0, x1, y1 = g
        return np.array(
            [
                (x0 + inset, y0 + inset),
                (x1 - inset, y0 + inset),
                (x1 - inset, y1 - inset),
                (x0 + inset, y1 - inset),
            ],
            float,
        )
    p = np.array(g, float)  # triangle: shrink toward the incentre
    la = [np.linalg.norm(p[(i + 1) % 3] - p[(i + 2) % 3]) for i in range(3)]
    inc = (la[0] * p[0] + la[1] * p[1] + la[2] * p[2]) / sum(la)
    area = abs(np.cross(p[1] - p[0], p[2] - p[0])) / 2
    r = 2 * area / sum(la)
    return inc + (p - inc) * max(r - inset, 0.3) / r


def _inside(kind, g, pts, grow=0.0):
    pts = np.asarray(pts, float)
    if kind == "ell":
        cx, cy, a, b = g
        return ((pts[:, 0] - cx) / (a + grow)) ** 2 + ((pts[:, 1] - cy) / (b + grow)) ** 2 <= 1.0
    poly = _shape(kind, g, -grow)
    ok = np.ones(len(pts), bool)
    sgn = np.sign(np.cross(poly[1] - poly[0], poly[2] - poly[0]))
    for i in range(len(poly)):
        p0, p1 = poly[i], poly[(i + 1) % len(poly)]
        ok &= (
            sgn * ((p1[0] - p0[0]) * (pts[:, 1] - p0[1]) - (p1[1] - p0[1]) * (pts[:, 0] - p0[0]))
            >= 0
        )
    return ok


def _local(poly_src):
    """Source-px polygon relative to the cookie anchor -> world offsets, counter-clockwise."""
    w = [(x * U, -y * U) for x, y in poly_src]
    area = sum(
        w[i][0] * w[(i + 1) % len(w)][1] - w[(i + 1) % len(w)][0] * w[i][1] for i in range(len(w))
    )
    return w if area > 0 else w[::-1]


def _extrude(b, name, poly_w, z0, z1, mat, parent, bevel):
    n = len(poly_w)
    verts = [(x, y, z0) for x, y in poly_w] + [(x, y, z1) for x, y in poly_w]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = b.mesh(name, verts, faces, mat, parent)
    for p in ob.data.polygons:
        p.use_smooth = True
    if bevel:
        mod = ob.modifiers.new("Rounded edge", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40)
        ob.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return ob


def _runs(pts, keep):
    """Split a closed polyline into the contiguous runs where `keep` is true."""
    n = len(pts)
    if keep.all():
        return [np.vstack([pts, pts[:1]])]
    start = int(np.argmin(keep))  # begin at a dropped point so runs do not wrap
    runs, cur = [], []
    for k in range(1, n + 1):
        i = (start + k) % n
        if keep[i]:
            cur.append(pts[i])
        elif cur:
            runs.append(np.array(cur))
            cur = []
    if cur:
        runs.append(np.array(cur))
    return [r for r in runs if len(r) >= 2]


def _silhouette_points(animal, step=3.0):
    xs = np.arange(-70, 71, step)
    g = np.array([(x, y) for x in xs for y in xs])
    keep = np.zeros(len(g), bool)
    for _, kind, geo in PARTS[animal]:
        keep |= _inside(kind, geo, g)
    return g[keep]


def _inside_animal(animal, pts, grow=2.0):
    ok = np.zeros(len(pts), bool)
    for _, kind, geo in PARTS[animal]:
        ok |= _inside(kind, geo, pts, grow)
    return ok


def stacking(P: dict) -> dict:
    """Per-frame height of each cookie: it rests on a lower one only while they overlap."""
    s = str(P["sample"])
    order = ORDER[s]
    tracks = {o["animal"]: np.array(o["o64_track_src"]) for o in P["objects"]}
    pts = {an: _silhouette_points(an) for an in tracks}
    n = len(next(iter(tracks.values())))
    z = {}
    for k in range(len(order) - 1, -1, -1):  # bottom first
        c = order[k]
        need = np.zeros(n)
        for low in order[k + 1 :]:
            for f in range(n):
                rel = pts[c] + tracks[c][f] - tracks[low][f]
                if _inside_animal(low, rel).any():
                    need[f] = max(need[f], z[low][f] + STACK_H)
        # widen then average: never below the requirement, no pops when a cookie lands
        wide = np.array([need[max(0, f - 4) : f + 5].max() for f in range(n)])
        z[c] = np.array([wide[max(0, f - 4) : f + 5].mean() for f in range(n)])
    return {an: v.round(4).tolist() for an, v in z.items()}


# ------------------------------------------------------------------ scene
def _cookie(R, root, animal, rgb, idx):
    b, st = R.b, R.st
    dough = st.tint(f"O-64 baked dough {idx}", [214, 170, 112], 0.82, noise=0.45)
    icing = b.mat(f"O-64 icing {animal} {tuple(rgb)}", tuple(int(v) for v in rgb), 0.42, noise=0.04)
    piping = b.mat("O-64 piped dark icing", DARK, 0.34)
    edge_rgb = tuple(int(v * 0.55) for v in rgb)
    edge = b.mat(f"O-64 piped contour {animal}", edge_rgb, 0.38)
    top = DOUGH_H + ICING_H
    parts = PARTS[animal]
    head = next(g for role, kind, g in parts if role == "head")
    for j, (role, kind, g) in enumerate(parts):
        _extrude(
            b,
            f"{animal} cookie dough {j}",
            _local(_shape(kind, g)),
            0.0,
            DOUGH_H + 0.0004 * j,
            dough,
            root,
            0.028,
        )
        lift = 0.0 if role == "ear" else 0.004  # the head icing is flooded over the ears
        _extrude(
            b,
            f"{animal} icing {j}",
            _local(_shape(kind, g, inset=2.6)),
            DOUGH_H - 0.004,
            top + lift,
            icing,
            root,
            0.010,
        )
        ring = _shape(kind, g, inset=2.6, n=120 if kind == "ell" else 3)
        if kind == "tri":
            ring = np.vstack(
                [np.linspace(ring[i], ring[(i + 1) % 3], 24, endpoint=False) for i in range(3)]
            )
        keep = np.ones(len(ring), bool)
        if role == "ear":
            keep = ~_inside("ell", head, ring, grow=-2.0)
        for r_, run in enumerate(_runs(ring, keep)):
            coords = [(x * U, -y * U, top + lift + 0.002) for x, y in run]
            b.tube(f"{animal} piped contour {j}.{r_}", coords, 0.0085, edge, root)
    zf = top + 0.004
    for j, (kind, geo_kind, g, col) in enumerate(FEATURES[animal]):
        mat = b.mat(
            f"O-64 feature {tuple(col)}", tuple(int(v) for v in col), 0.22 if col == DARK else 0.4
        )
        if kind in ("flood", "flood_ear", "rect"):
            z0 = top - 0.002 if kind == "flood_ear" else zf - 0.002
            _extrude(
                b,
                f"{animal} feature {j}",
                _local(_shape(geo_kind, g)),
                z0,
                z0 + 0.010,
                mat,
                root,
                0.004,
            )
            if kind == "rect":
                ring = _shape("rect", g)
                coords = [(x * U, -y * U, z0 + 0.011) for x, y in np.vstack([ring, ring[:1]])]
                b.tube(f"{animal} feature outline {j}", coords, 0.005, piping, root)
        elif kind == "dome":
            cx, cy, a, bb = g
            b.sphere(
                f"{animal} feature {j}",
                (cx * U, -cy * U, zf + 0.004),
                1.0,
                mat,
                root,
                scale=(a * U, bb * U, 0.016),
            )
        elif kind == "pipe":
            if geo_kind == "arc":
                (x0, y0), (xm, ym), (x1, y1) = g
                t = np.linspace(0, 1, 16)
                xs = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (2 * xm - (x0 + x1) / 2) + t**2 * x1
                ys = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (2 * ym - (y0 + y1) / 2) + t**2 * y1
                line = np.c_[xs, ys]
            else:
                line = np.array(g, float)
            z0 = zf + 0.014 if animal == "rabbit" else zf + 0.002
            coords = [(x * U, -y * U, z0) for x, y in line]
            b.tube(
                f"{animal} piped feature {j}", coords, 0.0065, mat if col != DARK else piping, root
            )


def bind(P: dict, card: dict, m: dict, R) -> list:
    """Mat, parchment with piped outlines, and the four cookies replaying the measured tracks."""
    import bpy

    b = R.b
    # AgX took the icing from the recorded colours to near-grey (probe 1: cat (251,180,97)
    # rendered (235,203,187)); Khronos PBR Neutral keeps an albedo close to itself (O-2). At
    # exposure -0.6 the bench light still doubled mid-tones (dog 176,139,97 -> 243,199,153);
    # -1.4 brings the icing back to its recorded colour with the parchment still white.
    vs = bpy.context.scene.view_settings
    vs.view_transform, vs.look, vs.exposure = "Khronos PBR Neutral", "None", -1.4
    R.S = U / 1.28  # canvas px -> world, so `px` agrees with this module's mapping
    R.CENTRE[0], R.CENTRE[1] = 512.0, 512.0
    built = []
    # Charcoal silicone mat (left) and white baking parchment (right).
    (mx0, my0), (mx1, my1) = world(MAT_BOX[:2]), world(MAT_BOX[2:])
    built.append(
        b.box(
            "O-64 silicone mat",
            ((mx0 + mx1) / 2, (my0 + my1) / 2, MAT_TOP / 2),
            (abs(mx1 - mx0), abs(my1 - my0), MAT_TOP),
            b.mat("O-64 charcoal silicone", (58, 60, 63), 0.62, noise=0.05),
            bevel=0.006,
        )
    )
    (sx0, sy0), (sx1, sy1) = world(SHEET_BOX[:2]), world(SHEET_BOX[2:])
    built.append(
        b.box(
            "O-64 baking parchment",
            ((sx0 + sx1) / 2, (sy0 + sy1) / 2, SHEET_TOP / 2),
            (abs(sx1 - sx0), abs(sy1 - sy0), SHEET_TOP),
            b.mat("O-64 parchment", (238, 233, 220), 0.78, noise=0.08),
            bevel=0.0,
        )
    )
    choc = b.mat("O-64 piped chocolate", (46, 31, 24), 0.35)
    # Destinations: every primitive outline of every face, as the abstract draws them.
    for o in P["objects"]:
        an = o["animal"]
        tx, ty = src(o["target"], P)
        for j, (_, kind, g) in enumerate(PARTS[an]):
            ring = _shape(kind, g, n=120 if kind == "ell" else 3)
            if kind == "tri":
                ring = np.vstack(
                    [np.linspace(ring[i], ring[(i + 1) % 3], 24, endpoint=False) for i in range(3)]
                )
            ring = np.vstack([ring, ring[:1]])
            coords = [(*world((tx + x, ty + y)), 0.0) for x, y in ring]
            ob = b.tube(f"O-64 outline {an} {j}", coords, OUTLINE_R, choc)
            ob.location.z = SHEET_TOP + OUTLINE_R * 0.2
            ob.scale.z = 0.45
            built.append(ob)
    # Cookies.
    heights = stacking(P)
    P["o64"]["stack_z"] = heights
    prog = P["o64"]["progress"]
    for i, o in enumerate(P["objects"]):
        an = o["animal"]
        root = b.root(f"O-64 cookie {an}")
        _cookie(R, root, an, o.get("rgb") or [200, 160, 110], i)
        for f, q in enumerate(o["o64_track_src"]):
            base = MAT_TOP + (SHEET_TOP - MAT_TOP) * prog[f]
            root.location = (*world(q), base + heights[an][f])
            root.keyframe_insert("location", frame=f + 1)
        built.append(root)
    return built


def frame(cam, P: dict, card: dict, R) -> dict:
    """Frame the mat and the parchment (the whole source frame) from the front, steeply."""
    (x0, y0), (x1, y1) = world((0.0, SRC_H)), world((SRC_W, 0.0))
    out = R.frame_rect(
        cam, x0, y0, x1, y1, float(card.get("elevation", 66)), float(card.get("fill", 0.9))
    )
    out.update(o64_units_per_src_px=U, o64_src_extent_world=[round(v, 3) for v in (x0, y0, x1, y1)])
    return out
