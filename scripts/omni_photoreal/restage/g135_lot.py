"""G-135 re-staged: a car park, a row of three vehicles, and the one that continues it ringed.

The abstract task ("circle the next shape of a small-big-small-big row in the candidate area"):
the top row holds three shapes of one kind, small, big, small; the bottom row holds three
candidates; a red ring in the final frame marks the candidate of the row's kind AND the row's big
size (the decoys are another kind, or the same kind at another size, smaller or bigger). Owner's
direction (2026-10-15): "Instead of toy, have a parking lot of different sizes of vehicle and then
highlight the appropriate one". Here:

* each abstract KIND is a kind of vehicle and each SIZE a real size of it (one mapping in all five
  samples): square = car (city car 2.7 m, saloon 4.7 m, big SUV 5.8 m), circle = van (small van
  3.9 m, long-wheelbase van 5.9 m, box truck 7.7 m), triangle = motorbike (scooter 1.6 m, naked
  roadster 2.1 m, large tourer 2.6 m). The abstract sizes are 31 : 62 : 82 px (1 : 2 : 2.65); the
  real ones follow them as closely as is believable;
* a real car park filmed by a drone straight down, locked off (a different one per sample: the
  five G-193 photographs, bare). The top zone is a bank of three painted bays (white lines)
  holding the row's vehicles, left to right in the abstract order; the zone across the driving
  aisle is a bank of three bays with YELLOW lines (the candidate area) holding the candidates in
  the abstract's left-to-right order. Bays are parallel to the aisle, each as long as its vehicle
  plus a metre; every vehicle is parked, nose to the right; nothing drives. One scale, 58 px/m;
* the vehicles are photographed straight down on a flat ground by the image model and cut out;
  they are pasted at one scale with contact and cast shadows, then ONE image-model edit settles
  the scene (accepted by ``g135_check.py scene`` only if every vehicle and line kept its place);
* the clip is 5 s at 24 fps and still. ``build`` writes the ring-less clip (the source of the
  optional Omni polish); ``ring`` draws the digital highlight on a video: one red ring with a thin
  white edge round the answer vehicle, drawn once over 0.7 s from 1.2 s, then held.

The answer is read from the abstract (first frame: kinds, sizes, positions) and checked against
the ring of ``final_frame.png`` and against the rule (row's kind and row's big size); the build
stops on a mismatch.

Run from the worktree root:

    export PYTHONPATH=src
    B=scripts/omni_photoreal/restage/g135_lot.py
    .venv/bin/python $B jobs J.json                  # the vehicle photographs not made yet
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs J.json
    .venv/bin/python $B scene                        # plates, abstract, lot + vehicles (scene_own)
    .venv/bin/python $B edits E.json 1               # the image-model edit of each scene (1-3)
    .venv/bin/python -m think_gen.omni_photoreal.restage photos --jobs E.json
    .venv/bin/python scripts/omni_photoreal/restage/g135_check.py scene
    .venv/bin/python $B build                        # composite, report, polish request
    .venv/bin/python $B ring still                   # draws/still.ring.mp4 (or: ring draw1)
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g193_parking as lot93  # noqa: E402

from think_gen.omni_photoreal import restage  # noqa: E402

BENCH = (
    Path(__file__).resolve().parents[3]
    / "outputs/bench500/vbvr-bench/Out-of-Domain_50"
    / "G-135_select_next_figure_small_large_alternating_sequence_data-generator"
)
FAMILY = "G-135"
SAMPLES = ("00000", "00001", "00002", "00003", "00004")
ASSETS = restage.RUN / "assets"
W, H = restage.SIZE
FPS = restage.FPS
SECONDS = 5

# ---- the mapping: abstract kind -> vehicle kind, abstract size -> size word, real lengths (m)
VEHICLE_OF = {"square": "car", "circle": "van", "triangle": "bike"}
SIZE_OF_WIDTH = {31: "small", 62: "big", 82: "bigger"}  # abstract bounding-box widths (1024 px)
ABSTRACT_WIDTH = {"small": 31.0, "big": 62.0, "bigger": 82.0}
LENGTH_M = {
    ("car", "small"): 2.7,  # a city car (Smart ForTwo class)
    ("car", "big"): 4.7,  # a saloon (BMW 3 Series class)
    ("car", "bigger"): 5.8,  # a big SUV or limousine (Escalade ESV class); no sample needs it
    ("van", "small"): 3.9,  # a compact panel van (Fiat Fiorino class)
    ("van", "big"): 5.9,  # a long-wheelbase van (Transit L3 class)
    ("van", "bigger"): 7.7,  # a Luton box truck (Iveco Daily class)
    ("bike", "small"): 1.6,  # a scooter (Vespa class)
    ("bike", "big"): 2.1,  # a naked roadster
    ("bike", "bigger"): 2.6,  # a large tourer (Gold Wing class)
}
KIND_WORD = {"car": "car", "van": "van", "bike": "motorbike"}
SIZE_NAMES = {
    ("car", "small"): "city car", ("car", "big"): "saloon", ("car", "bigger"): "big SUV",
    ("van", "small"): "small van", ("van", "big"): "long-wheelbase van",
    ("van", "bigger"): "box truck",
    ("bike", "small"): "scooter", ("bike", "big"): "roadster", ("bike", "bigger"): "tourer",
}  # fmt: skip
REACH = {  # px a vehicle's cast shadow reaches (higher bodies cast longer shadows)
    ("car", "small"): 18.0, ("car", "big"): 23.0, ("car", "bigger"): 27.0,
    ("van", "small"): 25.0, ("van", "big"): 31.0, ("van", "bigger"): 40.0,
    ("bike", "small"): 14.0, ("bike", "big"): 15.0, ("bike", "bigger"): 16.0,
}  # fmt: skip

# ---- geometry (px of the 1280x720 frame)
PX_M = 58.0
BAY_WIDTH_M, BAY_SLACK_M = 3.4, 1.0  # a bay is the vehicle's length + 1 m long, 3.4 m wide
BAY_PX = BAY_WIDTH_M * PX_M
LINE_PX = 6
BANK_Y0 = {"row": 70.0, "cand": 456.0}  # the top of each bank of bays
BANK_COLOUR = {"row": "white", "cand": "yellow"}
MAX_WIDTH_PX = 150.0  # a vehicle is at most this wide (the bay is 197 px)
MAX_WIDTH_M = {  # real widths (mirrors in): a photographed body wider than this is narrowed to it
    ("car", "small"): 1.75, ("car", "big"): 2.05, ("car", "bigger"): 2.2,
    ("van", "small"): 2.1, ("van", "big"): 2.5, ("van", "bigger"): 2.5,
    ("bike", "small"): 0.75, ("bike", "big"): 0.9, ("bike", "bigger"): 1.1,
}  # fmt: skip

# ---- the ring: red with a thin white edge, drawn clockwise from the top
RING_THICK, RING_EDGE = 5.0, 1.8
RING_RED = (38, 38, 226)  # BGR
RING_START_S, RING_DRAW_S = 1.2, 0.7
RING_SS = 3
RING_CLEAR = 20  # px: at the least between the ring's centre line and the vehicle's outline

# ---- the vehicles: name -> (vehicle kind, size, colour, what, ground the photograph is on)
CATALOGUE: dict[str, tuple] = {
    "city_a": ("car", "small", "blue", "a light blue Smart ForTwo-style two-seat microcar: an "
               "extremely short, stubby city car only about 2.7 metres long with a short rounded "
               "body", "green"),
    "city_b": ("car", "small", "blue", "a royal blue Smart ForTwo-style two-seat microcar: an "
               "extremely short, stubby city car only about 2.7 metres long with a short rounded "
               "body", "green"),
    "city_c": ("car", "small", "blue", "a dark navy blue Smart ForTwo-style two-seat microcar: an "
               "extremely short, stubby city car only about 2.7 metres long with a short rounded "
               "body", "green"),
    "saloon_a": ("car", "big", "blue", "a dark blue four-door saloon car (a BMW 3 Series-style "
                 "sedan) with a separate rear boot", "green"),
    "saloon_b": ("car", "big", "blue", "a mid blue four-door saloon car (a Mercedes C-Class-style "
                 "sedan) with a separate rear boot", "green"),
    "van_s_a": ("van", "small", "blue", "a royal blue compact panel van (a Fiat Fiorino-style "
                "small delivery van) with a short bonnet and a plain boxy flat roof", "green"),
    "van_s_b": ("van", "small", "blue", "a dark blue compact panel van (a Citroen Nemo-style "
                "small delivery van) with a short bonnet and a plain boxy flat roof", "green"),
    "van_s_c": ("van", "small", "blue", "a light blue compact panel van (a Peugeot Bipper-style "
                "small delivery van) with a short bonnet and a plain boxy flat roof", "green"),
    "van_s_red": ("van", "small", "red", "a red compact panel van (a Fiat Fiorino-style small "
                  "delivery van) with a short bonnet and a plain boxy flat roof", "green"),
    "van_l_a": ("van", "big", "blue", "a royal blue long-wheelbase panel van (a Ford Transit "
                "L3-style van, very long) with a plain flat roof", "green"),
    "van_l_b": ("van", "big", "blue", "a dark blue long-wheelbase panel van (a Mercedes Sprinter "
                "L3-style van, very long) with a plain flat roof", "green"),
    "van_l_green": ("van", "big", "green", "a bright green long-wheelbase panel van (a Ford "
                    "Transit L3-style van, very long) with a plain flat roof", "blue"),
    "van_l_red": ("van", "big", "red", "a red long-wheelbase panel van (a Ford Transit L3-style "
                  "van, very long) with a plain flat roof", "green"),
    "truck_b": ("van", "bigger", "blue", "a dark blue Luton box truck (an Iveco Daily-style "
                "lorry): a small cab at the front and a very long, tall, plain box body behind "
                "it with a flat roof, cab and box both blue", "green"),
    "truck_red": ("van", "bigger", "red", "a red Luton box truck (an Iveco Daily-style lorry): a "
                  "small cab at the front and a very long, tall, plain box body behind it with a "
                  "flat roof, cab and box both red", "green"),
    "scooter_a": ("bike", "small", "blue", "a royal blue Vespa-style step-through scooter, "
                  "parked, nobody on it", "green"),
    "scooter_b": ("bike", "small", "blue", "a light blue Vespa-style step-through scooter, "
                  "parked, nobody on it", "green"),
    "scooter_c": ("bike", "small", "blue", "a dark blue Vespa-style step-through scooter, "
                  "parked, nobody on it", "green"),
    "scooter_red": ("bike", "small", "red", None, "green"),  # G-193's red scooter
    "naked_a": ("bike", "big", "blue", "a blue naked roadster motorbike with a round headlight, "
                "parked, nobody on it", "green"),
    "naked_b": ("bike", "big", "blue", "a dark blue naked roadster motorbike with a round "
                "headlight, parked, nobody on it", "green"),
    "tourer": ("bike", "bigger", "blue", "a blue large touring motorbike (a Honda Gold Wing-style "
               "tourer with a big fairing and panniers), parked, nobody on it", "green"),
}  # fmt: skip
EXISTING = {"scooter_red": ASSETS / "g193_v_bike_scooter.png"}
# Photographed facing left though asked for right: mirrored (a top view mirrored is a top view).
FLIP: tuple[str, ...] = ()
REDDEN = {"van_s_red": 0.45, "van_l_red": 0.45, "truck_red": 0.45}  # cap on green, share of red

# (row, candidates) of each sample: vehicles in the abstract's left-to-right order
CAST = {
    "00000": (("city_a", "saloon_a", "city_b"), ("saloon_b", "city_c", "truck_b")),
    "00001": (("van_s_red", "van_l_green", "van_s_a"), ("scooter_red", "van_l_red", "truck_red")),
    "00002": (("city_b", "saloon_a", "city_c"), ("scooter_c", "saloon_b", "tourer")),
    "00003": (("scooter_a", "naked_a", "scooter_b"), ("van_s_b", "naked_b", "truck_b")),
    "00004": (("van_s_a", "van_l_a", "van_s_c"), ("scooter_a", "truck_b", "van_l_b")),
}
PHOTO_PROMPT = (
    "A product photograph looking straight down from directly above (the camera points exactly at "
    "the ground, a perfect orthographic top view with no perspective and no side of the vehicle "
    "visible) at one real vehicle: {what}. It is seen entirely from above, so only its roof or "
    "top, bonnet and rear show, with the tops of the tyres just visible at its edges. The "
    "vehicle points to the right, its front at the right. It is entirely inside the picture, "
    "whole and uncropped, alone in the centre with a wide margin round it, on a perfectly flat, "
    "uniform, bright pure {ground} ({hex}) background with flat even light and no shadows. "
    "Exactly ONE vehicle in the picture, never two. Nothing else in the picture, no text."
)
GROUND_HEX = {"green": "#00FF00", "blue": "#0000FF"}


def design_dir(sample: str) -> Path:
    """The design folder of a sample."""
    return restage.item_dir(f"{FAMILY}/{sample}") / "design"


def asset(name: str) -> Path:
    """A vehicle photograph of the run."""
    return EXISTING.get(name, ASSETS / f"g135_v_{name}.png")


def jobs(path: Path) -> None:
    """The jobs file of every vehicle photograph not made yet."""
    todo = []
    for name, (_, _, _, what, ground) in CATALOGUE.items():
        if what is None or asset(name).exists():
            continue
        prompt = PHOTO_PROMPT.format(what=what, ground=ground, hex=GROUND_HEX[ground])
        if ground == "blue":
            prompt += " The vehicle itself has no blue on it."
        todo.append({"out": str(asset(name)), "aspect": "16:9", "prompt": prompt})
    path.write_text(json.dumps(todo, indent=1))
    print(len(todo), "photographs to make")


# ---- reading the abstract task
def read_abstract(sample: str) -> dict:
    """Kinds, sizes, colours and places of the abstract's six shapes, its answer and ring timing.

    The answer is the candidate that has the row's kind and the row's big size (the rule); it must
    be the one the red ring of ``final_frame.png`` surrounds, else this raises.
    """
    folder = BENCH / sample
    first = cv2.imread(str(folder / "first_frame.png"))
    final = cv2.imread(str(folder / "final_frame.png"))
    ground = first[5, 5].astype(int)
    mask = (np.abs(first.astype(int) - ground).sum(axis=2) > 60).astype(np.uint8)
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    shapes = []
    for k in range(1, count):
        x, y, w, h, area = stats[k]
        if area < 30:
            continue
        fill = area / (w * h)
        kind = "square" if fill > 0.9 else ("circle" if fill > 0.7 else "triangle")
        red, green, blue = first[labels == k].mean(axis=0).round().astype(int)[::-1]
        colour = "red" if red > 150 else ("green" if green > 150 else "blue")
        shapes.append({
            "kind": kind, "size": SIZE_OF_WIDTH[int(w)], "width_px": int(w), "colour": colour,
            "x": float(centres[k][0]), "y": float(centres[k][1]), "area_px": int(area),
        })  # fmt: skip
    shapes.sort(key=lambda s: (round(s["y"] / 100), s["x"]))
    row, cands = shapes[:3], shapes[3:]
    assert len(shapes) == 6 and all(s["y"] < 400 for s in row), (sample, len(shapes))
    assert all(s["y"] > 400 for s in cands) and len({s["kind"] for s in row}) == 1, sample
    assert [s["size"] for s in row] == ["small", "big", "small"], (sample, row)
    wanted = [k for k, s in enumerate(cands) if s["kind"] == row[0]["kind"] and s["size"] == "big"]
    diff = np.abs(first.astype(int) - final.astype(int)).sum(axis=2) > 60
    ys, xs = np.nonzero(diff)
    ring = np.array([xs.mean(), ys.mean()])
    ringed = int(np.argmin([np.hypot(c["x"] - ring[0], c["y"] - ring[1]) for c in cands]))
    assert wanted == [ringed], (sample, "rule says", wanted, "ring on", ringed)
    capture = cv2.VideoCapture(str(folder / "ground_truth.mp4"))
    changed = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if not changed:
            start = frame.astype(int)
        changed.append(int((np.abs(frame.astype(int) - start).sum(axis=2) > 60).sum()))
    seen = next(k for k, v in enumerate(changed) if v > 20)
    full = next(k for k, v in enumerate(changed) if v >= 0.97 * changed[-1])
    return {
        "row": row, "candidates": cands, "answer": wanted[0],
        "ring_xy_abstract": [round(float(v), 1) for v in ring],
        "gt": {"frames": len(changed), "fps": 30.0, "ring_first_frame": seen,
               "ring_full_frame": full, "ring_first_s": round(seen / 30, 3),
               "ring_full_s": round(full / 30, 3)},
    }  # fmt: skip


def vehicle_plan(sample: str, ab: dict) -> list[dict]:
    """The six vehicles of a sample in order (row left to right, then candidates), checked
    against the mapping: each catalogue entry has the kind, size and colour the abstract shape
    has."""
    out = []
    for bank, names, shapes in (("row", CAST[sample][0], ab["row"]),
                                ("cand", CAST[sample][1], ab["candidates"])):  # fmt: skip
        for slot, (name, shape) in enumerate(zip(names, shapes)):
            kind, size, colour, _, _ = CATALOGUE[name]
            assert (kind, size) == (VEHICLE_OF[shape["kind"]], shape["size"]), (sample, name, shape)
            assert colour == shape["colour"] or (shape["colour"] == "blue" and colour == "blue"), (
                sample, name, shape["colour"])  # fmt: skip
            out.append({
                "bank": bank, "slot": slot, "model": name, "kind": kind, "size": size,
                "colour": colour, "length_m": LENGTH_M[(kind, size)],
                "length_px": round(LENGTH_M[(kind, size)] * PX_M, 1),
                "name": SIZE_NAMES[(kind, size)], "abstract": shape,
                "is_answer": bank == "cand" and slot == ab["answer"],
            })  # fmt: skip
    return out


# ---- the lot: the photograph with its bays painted on it
def bank_edges(vehicles: list[dict]) -> list[float]:
    """x of the bay boundaries (centre lines) of a bank: bays of length + 1 m, centred."""
    widths = [(v["length_m"] + BAY_SLACK_M) * PX_M for v in vehicles]
    x0 = (W - sum(widths)) / 2
    return [x0 + sum(widths[:k]) for k in range(len(widths) + 1)]


def plate_of(sample: str) -> np.ndarray:
    """The car-park photograph (G-193's, cut and scaled as there) at 1280x720."""
    plate = cv2.imread(str(design_dir(sample) / "plate.png"))
    if plate.shape[:2] != (H, W):
        plate = cv2.resize(plate, (W, H), interpolation=cv2.INTER_AREA)
    crop = lot93.CROP_TOP[sample]
    if crop:
        plate = cv2.resize(plate[crop:], (W, H), interpolation=cv2.INTER_CUBIC)
    return plate


def line_rects(bank: str, edges: list[float]) -> list[tuple]:
    """Painted line rectangles (x0, x1, y0, y1) of a bank: two long lines and the dividers."""
    half = LINE_PX / 2
    y0 = BANK_Y0[bank]
    y1 = y0 + BAY_PX
    rects = [(edges[0] - half, edges[-1] + half, y - half, y + half) for y in (y0, y1)]
    rects += [(x - half, x + half, y0 - half, y1 + half) for x in edges]
    return rects


def paint_lines(plate: np.ndarray, edges: dict, rng: np.random.Generator
                ) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The photograph with both banks' lines painted on it (worn road paint) and a label of
    where (1 white, 2 yellow). Thinner towards the aisle, where wheels run over the paint."""
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY).astype(np.float32)
    sheen = np.clip(cv2.GaussianBlur(gray, (0, 0), 14) / max(float(np.median(gray)), 1.0), 0.6, 1.4)
    grain = np.clip(gray / (cv2.GaussianBlur(gray, (0, 0), 3) + 1e-3), 0.8, 1.2)
    light = (sheen**0.85 * grain)[..., None]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    fields = {}
    for bank in ("row", "cand"):
        sd = np.full((H, W), 1e4, np.float32)
        for x0, x1, y0, y1 in line_rects(bank, edges[bank]):
            sd = np.minimum(sd, lot93.rect_distance(xs, ys, x0, x1, y0, y1))
        fields[bank] = sd
    wobble, fine, low, chip = (lot93.noise((H, W), s, rng) for s in (1.3, 0.8, 5.0, 7.0))
    aisle_y = {"row": BANK_Y0["row"] + BAY_PX, "cand": BANK_Y0["cand"]}
    canvas = plate.astype(np.float32)
    label = np.zeros((H, W), np.uint8)
    for number, bank in ((1, "row"), (2, "cand")):
        colour = lot93.WHITE if BANK_COLOUR[bank] == "white" else lot93.YELLOW
        near = np.clip(1 - np.abs(ys - aisle_y[bank]) / 90.0, 0, 1) ** 1.5
        wear = (0.94 - 0.09 * np.clip(low, 0, 3) - 0.10 * np.clip(fine - 1.2, 0, 2)
                - 0.30 * near * np.clip(0.45 + 0.6 * chip, 0, 1.4))  # fmt: skip
        wear = np.clip(wear, 0.4, 0.95)
        edge = np.clip(0.5 - (fields[bank] + 0.35 * wobble), 0.0, 1.0)
        label[edge > 0.5] = number
        alpha = (edge * wear)[..., None]
        canvas = canvas * (1 - alpha) + np.array(colour, np.float32) * light * alpha
    return np.clip(canvas, 0, 255).astype(np.uint8), label


# ---- the vehicles
def sprite_of(name: str, length_px: float, max_width_px: float | None = None) -> dict:
    """A vehicle cut out of its photograph (its biggest piece, holes filled), ``length_px`` long.

    The photographs show every vehicle pointing right. A vehicle is scaled by its length only, so
    its width is the photographed vehicle's own, narrowed only if it is wider than
    ``max_width_px`` (a body the image model drew too broad for its length).
    """
    sheet = cv2.imread(str(asset(name)))
    ground = CATALOGUE[name][4]
    if name in REDDEN:  # the ground's green lights the flanks of a red body: pull it back
        b, g, r = (sheet[..., k].astype(np.float32) for k in range(3))
        red = ((r - b) > 40) & ((g - np.maximum(r, b)) <= 40)
        sheet[..., 1] = np.where(red, np.minimum(g, REDDEN[name] * r), g).astype(np.uint8)
    if name in FLIP:
        sheet = cv2.flip(sheet, 1)
    found = max(restage.cutouts(sheet, min_area=20000, ground=ground),
                key=lambda f: float(f["alpha"].sum()))  # fmt: skip
    solid = (found["alpha"] > 0.5).astype(np.uint8)
    outside = np.pad(1 - solid, 1, constant_values=1)
    cv2.floodFill(outside, None, (0, 0), 2)
    holes = outside[1:-1, 1:-1] == 1
    alpha = np.maximum(found["alpha"], holes.astype(np.float32))
    h, w = alpha.shape
    wide = h * length_px / w
    size = (int(round(length_px)), max(int(round(min(wide, max_width_px or wide))), 2))
    return {
        "bgr": cv2.resize(found["bgr"], size, interpolation=cv2.INTER_AREA),
        "alpha": cv2.resize(alpha, size, interpolation=cv2.INTER_AREA),
        "name": name,
    }


def mask_box(alpha: np.ndarray) -> list[int]:
    """x, y, w, h of where an alpha is above one half."""
    return lot93.box_of(alpha)


def scene_of(sample: str, ab: dict) -> dict:
    """The empty painted lot and the lot with its six parked vehicles."""
    plan = vehicle_plan(sample, ab)
    plate = plate_of(sample)
    rng = np.random.default_rng(135000 + int(sample))
    edges = {b: bank_edges([v for v in plan if v["bank"] == b]) for b in ("row", "cand")}
    empty, lines = paint_lines(plate, edges, rng)
    gain = lot93.exposure(plate)
    sun = tuple(np.array(lot93.SUN[sample]) / np.linalg.norm(lot93.SUN[sample]))
    canvas = empty.astype(np.float32)
    label = np.zeros((H, W), np.uint8)
    for index, v in enumerate(plan):
        sprite = sprite_of(v["model"], v["length_px"],
                           MAX_WIDTH_M[(v["kind"], v["size"])] * PX_M)  # fmt: skip
        width = float(sprite["alpha"].shape[0])
        assert width <= MAX_WIDTH_PX, (sample, v["model"], "too wide", width)
        e = edges[v["bank"]]
        cx = (e[v["slot"]] + e[v["slot"] + 1]) / 2 + float(rng.uniform(-3, 3))
        cy = BANK_Y0[v["bank"]] + BAY_PX / 2 + float(rng.uniform(-4, 4))
        heading = float(rng.uniform(-0.8, 0.8))  # nose to the right, near enough straight
        canvas, alpha = lot93.put(canvas, sprite, (cx, cy), heading, sun,
                                  REACH[(v["kind"], v["size"])], gain)  # fmt: skip
        label[alpha > 0.5] = index + 1
        v.update(
            index=index, box=mask_box(alpha), centre=[round(cx, 1), round(cy, 1)],
            heading=round(heading, 2), width_px=round(width, 1),
            sprite_px=[int(sprite["alpha"].shape[1]), int(sprite["alpha"].shape[0])],
            area_px=int((alpha > 0.5).sum()),
        )  # fmt: skip
    return {"empty": empty, "scene": np.clip(canvas, 0, 255).astype(np.uint8), "plan": plan,
            "gain": gain, "sun": sun, "label": label, "lines": lines, "edges": edges}  # fmt: skip


def stage_scene(sample: str) -> dict:
    """Plate, abstract reading, painted lot, pasted scene (``scene_own.png``) and ``scene.json``.

    ``scene.png`` is ``scene_own.png`` until an image-model edit is accepted
    (``g135_check.py scene``).
    """
    folder = design_dir(sample)
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "plate.png").exists():
        shutil.copy(restage.item_dir(f"G-193/{sample}") / "design" / "plate.png",
                    folder / "plate.png")  # fmt: skip
    ab = read_abstract(sample)
    made = scene_of(sample, ab)
    for name, image in (("empty", made["empty"]), ("scene_own", made["scene"]),
                        ("scene", made["scene"]), ("parked_label", made["label"]),
                        ("lines_label", made["lines"])):  # fmt: skip
        cv2.imwrite(str(folder / f"{name}.png"), image)
    saved = {
        "abstract": ab, "vehicles": made["plan"], "edges": made["edges"],
        "gain": made["gain"], "sun": list(made["sun"]), "scene": "own", "edit": None,
    }  # fmt: skip
    (folder / "scene.json").write_text(json.dumps(saved, indent=1))
    return saved


# ---- the image-model edit of a scene
EDIT_PROMPT = (
    "Make this one real aerial drone photograph of a car park: light every vehicle by the same "
    "sun as the ground, with real reflections on glass and paint and natural contact shadows; "
    "keep every vehicle exactly where it is, at its size, colour and model; keep every painted "
    "line (white in the top row of bays, yellow in the bottom row) exactly where it is; add "
    "nothing and remove nothing."
)
TRIES = 3


def edit_jobs(path: Path, number: int) -> None:
    """Photograph jobs of the ``number``-th image-model edit, for scenes not yet accepted."""
    todo = []
    for sample in SAMPLES:
        folder = design_dir(sample)
        saved = json.loads((folder / "scene.json").read_text())
        if saved["scene"] == "edited" or saved.get("edit_done"):
            continue
        todo.append({
            "out": str(folder / f"scene_edit{number}.png"),
            "sources": [str(folder / "scene_own.png")],
            "size": [W, H], "aspect": "16:9", "prompt": EDIT_PROMPT,
        })  # fmt: skip
    path.write_text(json.dumps(todo, indent=1))


# ---- the ring: a rounded rectangle round the answer vehicle
def pill_sd(xs: np.ndarray, ys: np.ndarray, ring: dict) -> np.ndarray:
    """Signed distance (px, negative inside) to the ring's rounded rectangle."""
    qx = np.abs(xs - ring["cx"]) - (ring["hx"] - ring["corner"])
    qy = np.abs(ys - ring["cy"]) - (ring["hy"] - ring["corner"])
    outside = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
    return outside + np.minimum(np.maximum(qx, qy), 0) - ring["corner"]


def ring_for(mask: np.ndarray) -> dict:
    """The smallest rounded-rectangle ring that encloses ``mask`` (a boolean picture of the
    vehicle) with ``RING_CLEAR`` px between its centre line and the vehicle."""
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for pad in np.arange(RING_CLEAR, 70.0, 1.0):
        hx, hy = (x1 - x0) / 2 + pad, (y1 - y0) / 2 + pad
        ring = {"cx": float(cx), "cy": float(cy), "hx": float(hx), "hy": float(hy),
                "corner": float(0.7 * hy), "pad": float(pad)}  # fmt: skip
        if float(pill_sd(xs.astype(np.float32), ys.astype(np.float32), ring).max()) <= -RING_CLEAR:
            return ring
    raise RuntimeError("no ring found")


def ring_path(ring: dict, step: float = 0.5) -> np.ndarray:
    """The ring's centre line from the top middle, clockwise: points every ``step`` px."""
    cx, cy, hx, hy, c = ring["cx"], ring["cy"], ring["hx"], ring["hy"], ring["corner"]

    def line(a: tuple, b: tuple) -> np.ndarray:
        n = max(int(np.hypot(b[0] - a[0], b[1] - a[1]) / step), 1)
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        return np.array(a) * (1 - t) + np.array(b) * t

    def arc(centre: tuple, start: float, stop: float) -> np.ndarray:
        n = max(int(abs(stop - start) / 180 * np.pi * c / step), 1)
        a = np.radians(np.linspace(start, stop, n, endpoint=False))
        return np.stack([centre[0] + c * np.cos(a), centre[1] + c * np.sin(a)], axis=1)

    parts = [
        line((cx, cy - hy), (cx + hx - c, cy - hy)),
        arc((cx + hx - c, cy - hy + c), -90, 0),
        line((cx + hx, cy - hy + c), (cx + hx, cy + hy - c)),
        arc((cx + hx - c, cy + hy - c), 0, 90),
        line((cx + hx - c, cy + hy), (cx - hx + c, cy + hy)),
        arc((cx - hx + c, cy + hy - c), 90, 180),
        line((cx - hx, cy + hy - c), (cx - hx, cy - hy + c)),
        arc((cx - hx + c, cy - hy + c), 180, 270),
        line((cx - hx + c, cy - hy), (cx, cy - hy)),
    ]
    return np.concatenate(parts + [np.array([[cx, cy - hy]])])


def ring_progress(frame: int) -> float:
    """Share of the ring drawn at video frame ``frame`` (eased, from 1.2 s over 0.7 s)."""
    u = (frame / FPS - RING_START_S) / RING_DRAW_S
    return float(restage.ease(u)) if u > 0 else 0.0


def ring_timing() -> dict:
    """The ring's look and timing, as written into ``composite.json``."""
    return {"thickness_px": RING_THICK, "edge_px": RING_EDGE, "colour_bgr": list(RING_RED),
            "start_s": RING_START_S, "draw_s": RING_DRAW_S, "fps": FPS,
            "start_frame": int(round(RING_START_S * FPS)),
            "end_frame": int(round((RING_START_S + RING_DRAW_S) * FPS)),
            "start_at": "top middle", "direction": "clockwise"}  # fmt: skip


_STROKES: dict[tuple, tuple] = {}


def stroke(ring: dict, progress: float) -> tuple[np.ndarray, int, int] | None:
    """The ring after ``progress`` (0-1): premultiplied BGRA patch, and its x, y in the frame.

    Drop shadow, white edge, red body, round caps. None before it starts.
    """
    if progress <= 0:
        return None
    key = tuple(round(ring[k], 1) for k in ("cx", "cy", "hx", "hy", "corner")) + (
        round(progress, 4),
    )
    if key in _STROKES:
        return _STROKES[key]
    path = ring_path(ring)
    count = max(int(progress * len(path)), 2)
    pad = int(RING_THICK + RING_EDGE + 10)
    x0, y0 = int(path[:, 0].min()) - pad, int(path[:, 1].min()) - pad
    w, h = int(path[:, 0].max()) + pad - x0 + 1, int(path[:, 1].max()) + pad - y0 + 1
    s = RING_SS
    points = np.round((path[:count] - [x0, y0]) * s).astype(np.int32)[None]

    def layer(thickness: float) -> np.ndarray:
        plane = np.zeros((h * s, w * s), np.float32)
        width = int(round(thickness * s))
        cv2.polylines(plane, points, False, 1.0, width, cv2.LINE_AA)
        for point in (points[0, 0], points[0, -1]):
            cv2.circle(plane, (int(point[0]), int(point[1])), width // 2, 1.0, -1, cv2.LINE_AA)
        return cv2.resize(plane, (w, h), interpolation=cv2.INTER_AREA)

    white = layer(RING_THICK + 2 * RING_EDGE)
    red = layer(RING_THICK)
    shade = cv2.GaussianBlur(np.roll(white, (2, 2), (0, 1)), (0, 0), 1.6) * 0.30
    out = np.zeros((h, w, 4), np.float32)
    out[..., 3] = shade
    for colour, alpha in (((255, 255, 255), white), (RING_RED, red)):
        out[..., :3] = (
            out[..., :3] * (1 - alpha[..., None])
            + np.array(colour, np.float32) * (alpha[..., None])
        )
        out[..., 3] = out[..., 3] * (1 - alpha) + alpha
    _STROKES[key] = (out, x0, y0)
    return _STROKES[key]


def draw_ring(frame: np.ndarray, ring: dict, progress: float) -> np.ndarray:
    """``frame`` with the ring at ``progress`` drawn on it."""
    made = stroke(ring, progress)
    if made is None:
        return frame
    layer, x0, y0 = made
    out = frame.copy()
    ya, yb = max(y0, 0), min(y0 + layer.shape[0], H)
    xa, xb = max(x0, 0), min(x0 + layer.shape[1], W)
    sub = layer[ya - y0 : yb - y0, xa - x0 : xb - x0]
    base = out[ya:yb, xa:xb].astype(np.float32)
    out[ya:yb, xa:xb] = np.clip(base * (1 - sub[..., 3:4]) + sub[..., :3], 0, 255).astype(np.uint8)
    return out


def ring_video(item: str, name: str) -> Path:
    """``draws/<name>.ring.mp4``: ``draws/<name>.mp4`` (or, for ``still``, the composite) with the
    ring drawn on it."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    source = (folder / "design" / "composite.mp4" if name == "still"
              else folder / "draws" / f"{name}.mp4")  # fmt: skip
    frames = restage.read_frames(source)
    count = SECONDS * FPS
    frames = (frames + [frames[-1]] * count)[:count]
    ring = report["ring"]
    out = [draw_ring(frame, ring, ring_progress(k)) for k, frame in enumerate(frames)]
    target = folder / "draws" / f"{name}.ring.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    restage.prepare.write_video(out, target, FPS)
    return target


# ---- one sample
PROMPT = (
    "Make Video1 look like real drone footage, the camera locked off, looking straight down at "
    "the car park in Image1. Image1 is the first frame. Six vehicles are parked in their painted "
    "bays, three in the top row of bays and three in the bottom row across the aisle, and they "
    "never move or change: the same six vehicles, at exactly their size, shape and colour, in "
    "the places Image1 has them, in every frame. Nothing drives, nothing is added and the "
    "painted lines never change; only the daylight wavers very slightly and a light breeze stirs "
    "any planting or leaves." + restage.LOCK
)


def build(sample: str) -> dict:
    """Composite (still, ring-less), end frames, report and polish request of one sample."""
    item = f"{FAMILY}/{sample}"
    folder = design_dir(sample)
    if not (folder / "scene.json").exists():
        stage_scene(sample)
    saved = json.loads((folder / "scene.json").read_text())
    scene = cv2.imread(str(folder / "scene.png"))
    label = cv2.imread(str(folder / "parked_label.png"), cv2.IMREAD_GRAYSCALE)
    plan = saved["vehicles"]
    answer = next(v for v in plan if v["is_answer"])
    ring = ring_for(label == answer["index"] + 1)
    xs, ys = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    inside = pill_sd(xs, ys, ring) <= 0
    for v in plan:  # how much of each vehicle the ring encloses: the answer's all, others' none
        mine = label == v["index"] + 1
        v["inside_ring_share"] = round(float(inside[mine].mean()), 4)
    frames = [scene] * (SECONDS * FPS)
    spec = {"prompt": PROMPT, "references": ["first.png"], "duration_s": SECONDS}
    restage.write_design(item, frames, spec)
    row = [v for v in plan if v["bank"] == "row"]
    report = {
        "item": item, "scale_px_per_m": PX_M, "mapping": {k: VEHICLE_OF[k] for k in VEHICLE_OF},
        "real_length_m": {f"{k}/{s}": m for (k, s), m in LENGTH_M.items()},
        "abstract": saved["abstract"], "answer": answer["index"],
        "answer_rule": "the candidate of the row's kind and the row's big size",
        "row_big_length_px": row[1]["length_px"],
        "banks": {b: {"y0": BANK_Y0[b], "y1": BANK_Y0[b] + BAY_PX, "line": BANK_COLOUR[b],
                      "edges": [round(x, 1) for x in saved["edges"][b]]}
                  for b in ("row", "cand")},  # fmt: skip
        "bay_width_px": BAY_PX, "line_px": LINE_PX, "light_unit": saved["sun"],
        "gain": saved["gain"], "scene": saved["scene"], "scene_edit": saved["edit"],
        "vehicles": plan, "ring": {**ring, **ring_timing(), "path_length_px": round(float(
            np.hypot(*np.diff(ring_path(ring), axis=0).T).sum()), 1)},
        "fps": FPS, "frames": len(frames), "seconds": SECONDS,
    }  # fmt: skip
    (folder / "composite.json").write_text(json.dumps(report, indent=1))
    return report


def final_video(item: str) -> Path | None:
    """The ringed video to use for a sample: the first Omni draw (``draw<k>.ring``) whose check
    passed, else the ringed still (``still.ring``) if its check passed, else None."""
    folder = restage.item_dir(item) / "draws"
    for name in [
        f"{p.name[: -len('.check.json')]}" for p in sorted(folder.glob("draw*.ring.check.json"))
    ] + ["still.ring"]:
        check = folder / f"{name}.check.json"
        if check.exists() and json.loads(check.read_text()).get("kept"):
            return folder / f"{name}.mp4"
    return None


def contact_sheet(width: int = 640) -> Path:
    """``restage-r14/G-135/contact_sheet.jpg``: the first, middle and last frame of each sample's
    final ringed video, one row per sample."""
    rows = []
    for sample in SAMPLES:
        video = final_video(f"{FAMILY}/{sample}")
        assert video is not None, (sample, "no ringed video passed its check")
        frames = restage.read_frames(video)
        tiles = []
        for name, k in (("first", 0), ("mid", len(frames) // 2), ("last", len(frames) - 1)):
            tile = cv2.resize(frames[k], (width, width * H // W), interpolation=cv2.INTER_AREA)
            label = f"{sample} {name} f{k} {video.stem}"
            cv2.putText(tile, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3)
            cv2.putText(tile, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            tiles.append(tile)
        rows.append(np.hstack(tiles))
    out = restage.RUN / FAMILY / "contact_sheet.jpg"
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return out


def main() -> None:
    """``jobs FILE``, ``edits FILE N``, ``scene [S ...]``, ``ring NAME [ITEM ...]``,
    ``sheet``, ``build [S ...]``."""
    args = sys.argv[1:]
    if args[:1] == ["sheet"]:
        print(contact_sheet())
        for sample in SAMPLES:
            print(sample, final_video(f"{FAMILY}/{sample}"))
    elif args[:1] == ["jobs"]:
        jobs(Path(args[1]))
    elif args[:1] == ["edits"]:
        edit_jobs(Path(args[1]), int(args[2]))
    elif args[:1] == ["scene"]:
        for sample in args[1:] or SAMPLES:
            saved = stage_scene(sample)
            print(sample, "answer", saved["abstract"]["answer"],
                  [(v["model"], v["length_px"]) for v in saved["vehicles"]])  # fmt: skip
    elif args[:1] == ["ring"]:
        for item in args[2:] or [f"{FAMILY}/{s}" for s in SAMPLES]:
            print(item, ring_video(item, args[1]))
    else:
        for sample in [a for a in args if a != "build"] or SAMPLES:
            r = build(sample)
            print(r["item"], "answer", r["answer"], "scene", r["scene"],
                  [(v["model"], v["box"][2:]) for v in r["vehicles"]])  # fmt: skip


if __name__ == "__main__":
    main()
