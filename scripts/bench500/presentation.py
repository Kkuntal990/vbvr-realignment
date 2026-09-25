"""Answer-mark presentation, ground look words, domain diversity and world cues (stdlib only).

Shared by ``compile_plans.py`` (which decides) and read back by ``gate_render.py`` /
``blender_engine.py`` (which follow the plan's decisions). Kept free of numpy/cv2/bpy so the
compiler runs in any Python.

Four decisions live here, each measured on G-219/00003 (production 2026-09-15):

* **Answer marks.** A thin answer-bearing mark (the red ring that circles the answer) was painted
  as a 1.4 px decal in its raw colour; on d1's dark pool it vanished at viewing scale while every
  gate passed. A mark is now laid at least MARK_MIN_STROKE_FRAC of the frame wide, lit (emissive
  ink) when the card calls it a light or when it is a chromatic ink no brighter than a dark
  ground, and given a contrasting halo when its lightness still sits within MARK_HALO_DELTA_L of
  the ground's.
* **Ground look.** The card's ground words set a lightness target ("black", "charcoal", "pale")
  and a material class; glass and water have no scan and become flat finishes.
* **Diversity.** Two domains of one sample must not share a ground look (same set or finish
  within LOOK_MIN_DELTA_L lightness and similar hue).
* **World cue.** Every framed domain gets set elements outside the play area that name its world
  (pool coping, tatami borders, a kerb with road markings, a counter edge and a plate).
"""

from __future__ import annotations

import colorsys
import math
from typing import Any

# ----------------------------------------------------------------------------- colour helpers


def _srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, float(c) / 255.0))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb: Any) -> tuple[float, float, float]:
    """CIE L*a*b* (D65) of an sRGB 0-255 colour."""
    r, g, b = (_srgb_to_linear(v) for v in list(rgb)[:3])
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 216.0 / 24389.0 else (24389.0 / 27.0 * t + 16.0) / 116.0

    fx, fy, fz = f(x), f(y), f(z)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def lightness(rgb: Any) -> float:
    """CIE L* (0-100)."""
    return lab(rgb)[0]


def hsv(rgb: Any) -> tuple[float, float, float]:
    """HSV with hue in degrees, S and V in 0..1."""
    r, g, b = (max(0.0, min(255.0, float(v))) / 255.0 for v in list(rgb)[:3])
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360.0, s, v


def hue_distance(a: float, b: float) -> float:
    """Circular hue distance in degrees."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def rgb_distance(a: Any, b: Any) -> float:
    """Euclidean RGB distance."""
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(list(a)[:3], list(b)[:3])))


def neutral_at_lightness(target_l: float, warmth: float = 0.0) -> list[int]:
    """A near-neutral sRGB colour at CIE L* ``target_l`` (``warmth`` > 0 leans warm)."""
    lo, hi = 0.0, 255.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if lightness([mid, mid, mid]) < target_l:
            lo = mid
        else:
            hi = mid
    v = (lo + hi) / 2.0
    return [
        int(round(min(255.0, max(0.0, v * (1.0 + 0.04 * warmth))))),
        int(round(min(255.0, max(0.0, v)))),
        int(round(min(255.0, max(0.0, v * (1.0 - 0.05 * warmth))))),
    ]


# ------------------------------------------------------------------------ binding colour rule

# A saturated abstract colour and a saturated hint of the same hue name the same ink even when
# the generator's RGB differs: G-219's ring is (251, 1, 1) against the card's (220, 40, 40),
# RGB 63.3 apart, so it was left unbound -- painted as an anonymous decal that could neither
# absorb its own fragments nor take the card's "emissive LED ring" presentation. For two
# colours both at S >= SAT_HUE_MIN_S and V >= SAT_HUE_MIN_V the binding distance is
# min(RGB, SAT_HUE_BASE + SAT_HUE_PER_DEG * hue gap + SAT_HUE_PER_VALUE * |dV|): that pair reads
# 24.8, while red against orange (26 deg) still reads > 70.
SAT_HUE_MIN_S = 0.6
SAT_HUE_MIN_V = 0.45
SAT_HUE_BASE = 20.0
SAT_HUE_PER_DEG = 2.0
SAT_HUE_PER_VALUE = 40.0


def colour_bind_distance(a: Any, b: Any) -> float:
    """Layer-to-hint colour distance used for binding (see SAT_HUE_* above)."""
    distance = rgb_distance(a, b)
    ha, sa, va = hsv(a)
    hb, sb, vb = hsv(b)
    if min(sa, sb) >= SAT_HUE_MIN_S and min(va, vb) >= SAT_HUE_MIN_V:
        same_ink = (
            SAT_HUE_BASE + SAT_HUE_PER_DEG * hue_distance(ha, hb) + SAT_HUE_PER_VALUE * abs(va - vb)
        )
        distance = min(distance, same_ink)
    return distance


# ------------------------------------------------------------------------------- answer marks

MARK_SHAPES = frozenset({"ring", "line", "polyline", "curve", "arrow"})
MARK_ARCHETYPES = frozenset({"decal_paint", "decal_print"})
# A mark's stroke on screen: at least 0.5 % of the frame's long side (5.1 px at 1024, 2.6 at 512,
# i.e. >= 1.3 px once a 1024 frame is viewed at 256), never grown by more than MARK_MAX_GROW_PX a
# side so a ring stays a ring.
MARK_MIN_STROKE_FRAC = 0.005
MARK_MIN_STROKE_PX = 3.0
MARK_MAX_GROW_PX = 4
# A layer that fills its box and is thicker than this over its long side is a body, not a mark
# (``filled_body``).
MARK_BODY_MIN_FILL = 0.5
MARK_BODY_MIN_WIDTH_PX = 24.0
MARK_BODY_WIDTH_FRAC = 0.03
# Lightness separation (CIE L*, mark ink vs the ground it lies on) a thin mark needs to read with
# plain ink; a chromatic ink below it on a dark ground is lit, and below MARK_HALO_DELTA_L even a
# lit ink gets a halo. G-219/00003 d1: red (251,1,1) L* 53.5 on Grass001 (69,92,41) L* 36.0,
# delta 17.5 -- invisible in the sheet; d0/d2's Paper001 L* 96, delta 43 -- legible.
MARK_MIN_DELTA_L = 30.0
MARK_HALO_DELTA_L = 20.0
MARK_DARK_GROUND_L = 45.0
MARK_CHROMATIC_S = 0.25
MARK_CHROMATIC_V = 0.2
MARK_EMISSION_STRENGTH = 1.5
MARK_HALO_FRAC = 0.002
MARK_HALO_MIN_PX = 2
HALO_LIGHT_RGB = (236, 232, 220)
HALO_DARK_RGB = (30, 29, 28)
# Words that make a mark a light source whatever the contrast ("red under-glass LED rings").
LIGHT_WORDS = frozenset(
    {
        "led",
        "leds",
        "neon",
        "glow",
        "glows",
        "glowing",
        "lit",
        "lighting",
        "emissive",
        "laser",
        "lasers",
        "lamp",
        "luminous",
        "illuminated",
        "backlit",
        "projected",
        "projection",
        "projector",
        "fluorescent",
        "phosphorescent",
    }
)


def _words(text: str) -> list[str]:
    out: list[str] = []
    word = []
    for ch in str(text).lower():
        if "a" <= ch <= "z":
            word.append(ch)
        else:
            if len(word) > 1:
                out.append("".join(word))
            word = []
    if len(word) > 1:
        out.append("".join(word))
    return out


def filled_body(samples: Any, long_side: float) -> bool:
    """Whether a layer is a filled body rather than a stroke, from its per-frame boxes and areas.

    A stroke's area is its width times a length at least its box's long side, and it covers
    little of its box (a ring of stroke w and diameter D fills pi*w/D; a square outline 4*w/a).
    A body fills its box and its area over the box's long side is its short extent. Both must
    hold, medians over the frames: bbox fill >= MARK_BODY_MIN_FILL and area / long box side >
    max(MARK_BODY_MIN_WIDTH_PX, MARK_BODY_WIDTH_FRAC * the frame's long side). The shape class
    alone cannot say so: a non-rigid track takes its class and stroke thickness from one
    representative frame, and G-3/00001's 124 px green square (fill 0.75, 93 px) came out
    ``polyline`` at 2.82 px, was laid as a thin mark and failed the viewing-scale mark test on
    a legible square. Over the 3,484 production mark layers this flags 67 (17 families: filled
    blobs, 31-40 px bars, squares); every ring, outline and polyline stays a mark.

    Args:
        samples: Iterable of ``(bbox, area)`` pairs, bbox ``[x0, y0, x1, y1]`` inclusive.
        long_side: The frame's long side in native pixels.

    Returns:
        True for a filled body; False for a stroke or when no sample is usable.
    """
    fills: list[float] = []
    widths: list[float] = []
    for bbox, area in samples:
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4 or not area or area <= 0:
            continue
        bw = abs(float(bbox[2]) - float(bbox[0])) + 1.0
        bh = abs(float(bbox[3]) - float(bbox[1])) + 1.0
        fills.append(float(area) / (bw * bh))
        widths.append(float(area) / max(bw, bh))
    if not fills:
        return False
    fills.sort()
    widths.sort()
    fill, width = fills[len(fills) // 2], widths[len(widths) // 2]
    return fill >= MARK_BODY_MIN_FILL and width > max(
        MARK_BODY_MIN_WIDTH_PX, MARK_BODY_WIDTH_FRAC * float(long_side)
    )


def is_answer_mark(
    binding: dict[str, Any],
    element: dict[str, Any] | None,
    thickness_px: float | None,
    body: bool = False,
) -> bool:
    """Whether a binding is a thin answer-bearing mark that must stay legible.

    A built, answer-bearing image-masked decal whose state shape or card element shape is a
    ring/line/polyline/curve/arrow, or an ``annotation_answer`` element drawn as a stroke of at
    most 6 px -- unless its state layer is a filled body (``filled_body``).
    """
    if not binding.get("build") or binding.get("answer_bearing") is not True:
        return False
    if binding.get("archetype") not in MARK_ARCHETYPES:
        return False
    if body:
        return False
    if str(binding.get("shape_class")) in MARK_SHAPES:
        return True
    element = element or {}
    shapes = {s.strip() for s in str(element.get("shape_class") or "").split("|") if s.strip()}
    if shapes and shapes <= MARK_SHAPES:
        return True
    return (
        element.get("role") == "annotation_answer"
        and thickness_px is not None
        and thickness_px <= 6.0
    )


def mark_presentation(
    *,
    rgb: Any,
    thickness_px: float | None,
    ground_rgb: Any,
    width: int,
    height: int,
    hint_text: str = "",
    merge_absorbed: list[str] | None = None,
) -> dict[str, Any]:
    """How a thin answer mark is laid so it reads against its ground.

    Args:
        rgb: The mark's colour (its binding ``base_rgb``).
        thickness_px: Recovered stroke thickness (native px), if known.
        ground_rgb: The ground's expected colour.
        width: Native frame width.
        height: Native frame height.
        hint_text: The element-map material hint + description (light words make it emissive).
        merge_absorbed: Absorbed layers whose masks are the same mark (painted with it).

    Returns:
        The binding's ``presentation`` block.
    """
    stroke = float(thickness_px) if thickness_px else 1.0
    long_side = max(int(width), int(height))
    min_stroke = max(MARK_MIN_STROKE_PX, MARK_MIN_STROKE_FRAC * long_side)
    grow = 0
    if stroke < min_stroke:
        grow = min(MARK_MAX_GROW_PX, int(math.ceil((min_stroke - stroke) / 2.0)))
    mark_l, ground_l = lightness(rgb), lightness(ground_rgb)
    delta_l = abs(mark_l - ground_l)
    _, s, v = hsv(rgb)
    chromatic = s >= MARK_CHROMATIC_S and v >= MARK_CHROMATIC_V
    light_word = bool(LIGHT_WORDS & set(_words(hint_text)))
    reasons: list[str] = []
    ink = "plain"
    if light_word:
        ink = "emissive"
        reasons.append("the card calls it a light")
    elif (
        chromatic
        and delta_l < MARK_MIN_DELTA_L
        and (ground_l < MARK_DARK_GROUND_L or mark_l >= ground_l)
    ):
        ink = "emissive"
        reasons.append(f"chromatic ink {delta_l:.1f} L* off a dark ground")
    halo = None
    halo_needed = delta_l < (MARK_HALO_DELTA_L if ink == "emissive" else MARK_MIN_DELTA_L)
    if halo_needed:
        halo_rgb = HALO_LIGHT_RGB if ground_l < 50.0 else HALO_DARK_RGB
        halo = {
            "rgb": list(halo_rgb),
            "px": max(MARK_HALO_MIN_PX, int(round(MARK_HALO_FRAC * long_side))),
        }
        reasons.append(f"halo: ink {mark_l:.0f} vs ground {ground_l:.0f} L*")
    if grow:
        reasons.append(f"stroke {stroke:.2f} px grown {grow} px a side (min {min_stroke:.2f})")
    return {
        "mark": True,
        "stroke_px": round(stroke, 3),
        "min_stroke_px": round(min_stroke, 3),
        "grow_px": grow,
        "ink": ink,
        "emission_strength": MARK_EMISSION_STRENGTH if ink == "emissive" else 0.0,
        "halo": halo,
        "merge_absorbed": sorted(merge_absorbed or []),
        "ground_rgb": [int(round(c)) for c in list(ground_rgb)[:3]],
        "delta_l": round(delta_l, 3),
        "reason": "; ".join(reasons) or "legible as painted",
    }


# Answer-bearing line solids laid from the stroke width (G-223/00001's 1 px answer rod_rail
# rendered ~1 px and never won an ID-pass pixel: presence 0.0). Grids are excluded: widening a
# maze's walls would close its corridors.
LINE_SOLID_ARCHETYPES = frozenset({"rod_rail", "rope_line", "wall_strip", "groove"})
LINE_SOLID_SHAPES = frozenset({"line", "polyline", "curve", "arrow"})


def stroke_presentation(
    thickness_px: float | None, width: int, height: int
) -> dict[str, Any] | None:
    """Minimum stroke width for a thin answer-bearing line solid (None when already wide)."""
    stroke = float(thickness_px) if thickness_px else 1.0
    min_stroke = max(MARK_MIN_STROKE_PX, MARK_MIN_STROKE_FRAC * max(int(width), int(height)))
    if stroke >= min_stroke:
        return None
    grow = min(MARK_MAX_GROW_PX, int(math.ceil((min_stroke - stroke) / 2.0)))
    return {
        "mark": False,
        "stroke_px": round(stroke, 3),
        "min_stroke_px": round(min_stroke, 3),
        "grow_px": grow,
        "reason": f"stroke {stroke:.2f} px grown {grow} px a side (min {min_stroke:.2f})",
    }


def outline_presentation(rgb: Any, ground_rgb: Any, width: int, height: int) -> dict[str, Any]:
    """Outline for a solid answer object whose colour the ground cannot be kept off."""
    ground_l = lightness(ground_rgb)
    long_side = max(int(width), int(height))
    return {
        "mark": False,
        "outline": {
            "rgb": list(HALO_LIGHT_RGB if ground_l < 50.0 else HALO_DARK_RGB),
            "px": max(MARK_HALO_MIN_PX, int(round(1.5 * MARK_HALO_FRAC * long_side))),
        },
        "ground_rgb": [int(round(c)) for c in list(ground_rgb)[:3]],
        "delta_l": round(abs(lightness(rgb) - ground_l), 3),
        "reason": "ground keeps the card's material class but clashes; outlined",
    }


# -------------------------------------------------------------------------------- ground look

# Lightness words (CIE L*) for grounds: "black glass", "charcoal laminate", "rain-darkened
# tarmac", "pale birch". The first one in the hint (then the description) wins.
GROUND_VALUE_WORDS: dict[str, float] = {
    "black": 12.0,
    "blackened": 14.0,
    "jet": 10.0,
    "ebony": 14.0,
    "obsidian": 10.0,
    "coal": 14.0,
    "soot": 16.0,
    "sooty": 18.0,
    "charcoal": 24.0,
    "anthracite": 22.0,
    "graphite": 28.0,
    "dark": 26.0,
    "darkened": 30.0,
    "deep": 30.0,
    "dim": 32.0,
    "grey": 55.0,
    "gray": 55.0,
    "light": 80.0,
    "pale": 85.0,
    "bleached": 86.0,
    "cream": 88.0,
    "ivory": 90.0,
    "white": 92.0,
    "whitewashed": 90.0,
    "snowy": 92.0,
}
# Ground materials the scan library cannot represent: a flat surface with a finish shader.
GROUND_FINISH_WORDS: dict[str, str] = {
    "glass": "glass",
    "acrylic": "glass",
    "perspex": "glass",
    "plexiglass": "glass",
    "resin": "glass",
    "epoxy": "glass",
    "mirror": "glass",
    "water": "water",
    "puddle": "water",
    "pond": "water",
    "lake": "water",
    "sea": "water",
}
FINISH_ROUGHNESS = {"glass": 0.06, "water": 0.06}
FINISH_DEFAULT_L = {"glass": 14.0, "water": 18.0}
FINISH_DEFAULT_TINT = {"glass": (0.0, 0.0, 0.0), "water": (-0.25, 0.04, 0.12)}


def ground_value_target(words: list[str]) -> float | None:
    """CIE L* a ground's words ask for, or None.

    The most extreme value word wins ("darkened to near black" is black, "pale grey" is pale).
    """
    values = [GROUND_VALUE_WORDS[w] for w in words if w in GROUND_VALUE_WORDS]
    if not values:
        return None
    return max(values, key=lambda v: (abs(v - 50.0), -values.index(v)))


def ground_finish(words: list[str], material_words: set[str]) -> str | None:
    """``glass``/``water`` when a finish word comes before any scanned-material word."""
    for word in words:
        if word in GROUND_FINISH_WORDS:
            return GROUND_FINISH_WORDS[word]
        if word in material_words:
            return None
    return None


def finish_colour(finish: str, target_l: float | None, hue_rgb: Any | None) -> list[int]:
    """Base colour of a flat finish ground."""
    if hue_rgb is not None:
        base = [float(c) for c in list(hue_rgb)[:3]]
        if target_l is None:
            return [int(round(c)) for c in base]
        # scale in linear light to the target lightness, hue kept
        lo, hi = 0.0, 4.0
        for _ in range(40):
            mid = (lo + hi) / 2.0
            trial = [min(255.0, c * mid) for c in base]
            if lightness(trial) < target_l:
                lo = mid
            else:
                hi = mid
        return [int(round(min(255.0, c * (lo + hi) / 2.0))) for c in base]
    level = target_l if target_l is not None else FINISH_DEFAULT_L[finish]
    grey = neutral_at_lightness(level)
    tint = FINISH_DEFAULT_TINT[finish]
    return [int(round(min(255.0, max(0.0, g * (1.0 + t))))) for g, t in zip(grey, tint)]


# ---------------------------------------------------------------------------------- diversity

LOOK_MIN_DELTA_L = 15.0
LOOK_MIN_HUE_DEG = 30.0
LOOK_CHROMATIC_S = 0.15


def look_signature(ground: dict[str, Any]) -> dict[str, Any]:
    """What a viewer sees of a ground: its class (set or finish), lightness and hue."""
    rgb = ground.get("expected_rgb") or ground.get("base_rgb") or [128, 128, 128]
    h, s, _ = hsv(rgb)
    klass = ground.get("pbr") or f"flat:{ground.get('finish') or 'plain'}"
    return {
        "class": klass,
        "l": round(lightness(rgb), 2),
        "hue": round(h, 1) if s >= LOOK_CHROMATIC_S else None,
    }


def same_look(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """True when two ground signatures would read as the same surface."""
    if abs(float(a["l"]) - float(b["l"])) >= LOOK_MIN_DELTA_L:
        return False
    if a["hue"] is not None and b["hue"] is not None:
        if hue_distance(float(a["hue"]), float(b["hue"])) >= LOOK_MIN_HUE_DEG:
            return False
    elif (a["hue"] is None) != (b["hue"] is None):
        return False
    if a["class"] == b["class"]:
        return True
    # Different materials: a glass or water finish reads as itself (speculars, ripples); two
    # scans or plain flats at nearly the same lightness and hue read alike.
    finishes = [str(x["class"]) for x in (a, b) if str(x["class"]) in ("flat:glass", "flat:water")]
    return not finishes and abs(float(a["l"]) - float(b["l"])) < 6.0


# ---------------------------------------------------------------------------------- world cue

# Keyword rules first (the card's own nouns), then the world category. Each cue kind lists the
# set elements the engine builds outside the play area; ``material`` words resolve to a scan.
CUE_KEYWORDS: tuple[tuple[str, frozenset[str]], ...] = (
    ("pool_coping", frozenset({"pool", "lido", "fountain", "canal", "harbour", "harbor", "pond"})),
    ("tatami_border", frozenset({"tatami", "dojo"})),
    (
        "road_kerb",
        frozenset(
            {"road", "street", "tarmac", "asphalt", "kerb", "curb", "crossing", "parking", "runway"}
        ),
    ),
    (
        "counter_plate",
        frozenset({"counter", "kitchen", "plate", "bakery", "restaurant", "chef", "patisserie"}),
    ),
    ("bedside_cup", frozenset({"bedside", "clinic", "ward", "hospital", "nurse", "patient"})),
    ("bench_beaker", frozenset({"laboratory", "lab", "beaker", "microscope", "petri", "fume"})),
    ("desk_pencil", frozenset({"desk", "classroom", "school", "office", "notebook", "exam"})),
    ("garden_edging", frozenset({"garden", "lawn", "allotment", "orchard", "greenhouse"})),
    ("pallet_tape", frozenset({"warehouse", "pallet", "forklift", "depot", "loading"})),
    ("workshop_rail", frozenset({"workshop", "factory", "workbench", "foundry", "machine"})),
    ("court_lines", frozenset({"court", "gym", "arena", "pitch", "rink", "stadium"})),
)
CUE_BY_CATEGORY: dict[str, str] = {
    "water_marine_ice": "pool_coping",
    "sports_recreation": "court_lines",
    "urban_street": "road_kerb",
    "construction_site": "barrier_tape",
    "transport_vehicle": "hangar_hazard",
    "kitchen_food": "counter_plate",
    "medical_care": "bedside_cup",
    "lab_science": "bench_beaker",
    "office_school": "desk_pencil",
    "garden_farm": "garden_edging",
    "nature_outdoor": "rocks_log",
    "warehouse_logistics": "pallet_tape",
    "workshop_industrial": "workshop_rail",
    "domestic_indoor": "table_cup",
    "hospitality_venue": "table_cup",
    "retail_market": "market_crate",
    "toys_games": "toy_blocks",
    "arts_crafts": "craft_mat",
    "museum_heritage": "museum_plinth",
    "electronics_tech": "electronics_tray",
}
NEUTRAL_STONE = (168, 164, 156)
CUE_ITEMS: dict[str, list[dict[str, Any]]] = {
    "pool_coping": [
        {"type": "edge_strip", "sides": "all", "width": 0.42, "height": 0.1,
         "material": "stone paving coping", "rgb": [178, 172, 160]},
        {"type": "stripe_marks", "side": "bottom", "style": "tiles", "width": 0.06,
         "offset": 0.5, "rgb": [60, 110, 130]},
    ],
    "tatami_border": [
        {"type": "edge_strip", "sides": "all", "width": 0.14, "height": 0.02,
         "material": "fabric cloth", "rgb": [34, 36, 40]},
        {"type": "slab", "side": "top", "width": 0.9, "height": 0.02,
         "material": "woven straw tatami", "rgb": [176, 160, 108]},
    ],
    "road_kerb": [
        {"type": "edge_strip", "sides": "top", "width": 0.3, "height": 0.12,
         "material": "concrete kerb", "rgb": [150, 148, 142]},
        {"type": "stripe_marks", "side": "bottom", "style": "dashes", "width": 0.1,
         "offset": 0.35, "rgb": [232, 230, 222]},
    ],
    "counter_plate": [
        {"type": "edge_strip", "sides": "bottom", "width": 0.34, "height": 0.05,
         "material": "wood counter", "rgb": [120, 88, 60]},
        {"type": "plate", "corner": "top_left", "radius": 0.55, "height": 0.05,
         "material": "white ceramic", "rgb": [238, 236, 230]},
    ],
    "bedside_cup": [
        {"type": "cup", "corner": "top_right", "radius": 0.26, "height": 0.34,
         "material": "white plastic", "rgb": [226, 230, 232]},
        {"type": "rod", "side": "left", "length": 3.2, "radius": 0.035,
         "material": "plastic cable", "rgb": [70, 72, 76]},
    ],
    "bench_beaker": [
        {"type": "edge_strip", "sides": "bottom", "width": 0.26, "height": 0.06,
         "material": "plastic bench lip", "rgb": [62, 66, 70]},
        {"type": "cup", "corner": "top_right", "radius": 0.28, "height": 0.4,
         "material": "glass beaker", "rgb": [210, 222, 226]},
    ],
    "desk_pencil": [
        {"type": "rod", "side": "right", "length": 1.6, "radius": 0.045,
         "material": "wood pencil", "rgb": [205, 170, 70]},
        {"type": "box", "corner": "top_left", "size": [1.3, 0.95], "height": 0.08,
         "material": "paper notebook", "rgb": [220, 214, 196]},
    ],
    "garden_edging": [
        {"type": "edge_strip", "sides": "top", "width": 0.14, "height": 0.09,
         "material": "wood timber edging", "rgb": [110, 82, 56]},
        {"type": "cup", "corner": "bottom_right", "radius": 0.38, "height": 0.36,
         "material": "terracotta pot", "rgb": [168, 96, 64]},
    ],
    "pallet_tape": [
        {"type": "stripe_marks", "side": "left", "style": "hazard", "width": 0.14,
         "offset": 0.25, "rgb": [214, 180, 40]},
        {"type": "edge_strip", "sides": "bottom", "width": 0.3, "height": 0.1,
         "material": "wood pallet planks", "rgb": [170, 140, 100]},
    ],
    "workshop_rail": [
        {"type": "stripe_marks", "side": "bottom", "style": "hazard", "width": 0.14,
         "offset": 0.25, "rgb": [214, 180, 40]},
        {"type": "rod", "side": "top", "length": 4.0, "radius": 0.06,
         "material": "steel metal rail", "rgb": [150, 152, 156]},
    ],
    "court_lines": [
        {"type": "stripe_marks", "side": "all", "style": "line", "width": 0.07,
         "offset": 0.22, "rgb": [236, 236, 230]},
    ],
    "barrier_tape": [
        {"type": "stripe_marks", "side": "top", "style": "hazard", "width": 0.16,
         "offset": 0.3, "rgb": [214, 180, 40]},
        {"type": "edge_strip", "sides": "bottom", "width": 0.24, "height": 0.14,
         "material": "concrete barrier", "rgb": [160, 158, 150]},
    ],
    "hangar_hazard": [
        {"type": "stripe_marks", "side": "bottom", "style": "hazard", "width": 0.16,
         "offset": 0.3, "rgb": [214, 180, 40]},
        {"type": "stripe_marks", "side": "top", "style": "line", "width": 0.08,
         "offset": 0.3, "rgb": [232, 230, 222]},
    ],
    "rocks_log": [
        {"type": "rock", "corner": "top_left", "radius": 0.5, "height": 0.22,
         "material": "stone rock", "rgb": list(NEUTRAL_STONE)},
        {"type": "rod", "side": "bottom", "length": 2.6, "radius": 0.14,
         "material": "wood bark log", "rgb": [96, 74, 52]},
    ],
    "table_cup": [
        {"type": "edge_strip", "sides": "bottom", "width": 0.3, "height": 0.05,
         "material": "wood table edge", "rgb": [120, 90, 62]},
        {"type": "cup", "corner": "top_right", "radius": 0.3, "height": 0.3,
         "material": "white ceramic mug", "rgb": [232, 230, 224]},
    ],
    "market_crate": [
        {"type": "edge_strip", "sides": "bottom", "width": 0.22, "height": 0.16,
         "material": "wood crate slats", "rgb": [176, 140, 96]},
        {"type": "box", "corner": "top_right", "size": [0.8, 0.5], "height": 0.03,
         "material": "paper price card", "rgb": [236, 232, 220]},
    ],
    "toy_blocks": [
        {"type": "box", "corner": "top_left", "size": [0.5, 0.5], "height": 0.5,
         "material": "wood toy block", "rgb": [190, 160, 118]},
        {"type": "box", "corner": "bottom_right", "size": [0.45, 0.45], "height": 0.45,
         "material": "wood toy block", "rgb": [176, 150, 110]},
    ],
    "craft_mat": [
        {"type": "edge_strip", "sides": "left", "width": 0.3, "height": 0.01,
         "material": "rubber cutting mat", "rgb": [52, 70, 60]},
        {"type": "rod", "side": "right", "length": 1.5, "radius": 0.04,
         "material": "wood pencil", "rgb": [110, 110, 112]},
    ],
    "museum_plinth": [
        {"type": "edge_strip", "sides": "all", "width": 0.2, "height": 0.08,
         "material": "wood plinth", "rgb": [80, 60, 44]},
    ],
    "electronics_tray": [
        {"type": "edge_strip", "sides": "all", "width": 0.16, "height": 0.05,
         "material": "rubber antistatic mat", "rgb": [52, 60, 70]},
        {"type": "rod", "side": "right", "length": 3.0, "radius": 0.03,
         "material": "rubber cable", "rgb": [30, 30, 32]},
    ],
}  # fmt: skip
CUE_ANSWER_HUE_DEG = 20.0
CUE_DESATURATE = 0.25


def cue_kind(domain: dict[str, Any]) -> tuple[str | None, str]:
    """The cue kind for a domain and why (keyword in the card text, or the category)."""
    text = (
        " ".join(str(domain.get(k) or "") for k in ("world", "setting", "structure_map", "key"))
        + " "
        + " ".join(str(d) for d in domain.get("dressing") or [])
    )
    ground = domain.get("ground") or {}
    text += f" {ground.get('description', '')} {ground.get('material_hint', '')}"
    words = set(_words(text.replace("_", " ")))
    for kind, keys in CUE_KEYWORDS:
        hit = sorted(words & keys)
        if hit:
            return kind, f"card words {hit}"
    category = str(domain.get("world_category") or "")
    if category in CUE_BY_CATEGORY:
        return CUE_BY_CATEGORY[category], f"category {category}"
    return None, f"no cue for category {category or 'unknown'}"


def cue_colour(rgb: Any, answer_colours: list[Any]) -> tuple[list[int], bool]:
    """A cue colour kept off every chromatic answer hue (desaturated when it would echo one)."""
    h, s, v = hsv(rgb)
    if s < MARK_CHROMATIC_S:
        return [int(c) for c in list(rgb)[:3]], False
    for answer in answer_colours:
        ah, as_, _ = hsv(answer)
        if as_ >= MARK_CHROMATIC_S and hue_distance(h, ah) < CUE_ANSWER_HUE_DEG:
            r, g, b = colorsys.hsv_to_rgb(h / 360.0, s * CUE_DESATURATE, v)
            return [int(round(r * 255)), int(round(g * 255)), int(round(b * 255))], True
    return [int(c) for c in list(rgb)[:3]], False
