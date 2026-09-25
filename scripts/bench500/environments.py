"""Environments in the engine: the real-v2 registry, surface classes, frame kits and lighting.

SPEC ``docs/real-v2/SPEC.md`` section 3 (registry ``bench500-environment/v1``, the D/P/C
surface rules, the build-order row 0 engine prerequisite) and section 7 "section 5 engine".
A v2 plan is one that names ``plan["environment"]`` (a registry id, or a dict carrying the id
plus overrides); ``blender_engine`` routes such a plan through :func:`resolve_plan_environment`
and the v1 path is untouched for everything else (PILOT invariant 1).

What lives here, all of it numpy/JSON only so it is testable without Blender:

* the registry loader and validator (numeric ``value_target_l`` never a word; D = L* <= 20,
  P = L* >= 85, chroma <= 6; C only where the registry names it; no ``stripes``/``fine_noise``
  scan inside the play area; the on-board kit must fit the rim);
* surface class resolution: a scan is scaled to its class lightness with a **tint gain
  <= x2** (one stop), else replaced by a flat colour with ``variation`` <= 0.05 -- the
  measured rule from the environment catalogue section 2;
* ``on: board`` placement bookkeeping (row 0 of the build order): board items stand on the rim
  at ``n0 = 0`` with successive edge strips stacked outward, surround items keep the v1
  placement at ``n0 = -board.height``, and side views put identity on the floor slab's side
  margins only (the backdrop IS the play surface, R5);
* the registry-driven replacement of ``world_cue`` (``frame_kit`` + ``props``, ``drop_rules``
  enforced in code), wear items as thin decals outside the play area;
* HDRI selection from ``lighting.hdri_hints`` against the asset index with ``warm_ok``, the
  4500-6000 K key, indoor key elevation >= 60 deg, outdoor sun >= 50 deg and the down-sun rule
  for tall props;
* ``render.json.objects[]`` records (SPEC section 4).

Nothing here imports ``bpy``: the Blender-side builders for the resolved kit live in
``environment_build.py`` (lazy imports) so this module imports cleanly under pytest.
"""

from __future__ import annotations

import colorsys
import hashlib
import json
import logging
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cue_kinds as ck
import engine_geometry as eg
import numpy as np
import presentation as pr

logger = logging.getLogger("bench500.environments")

ENVIRONMENT_SCHEMA = "bench500-environment/v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_DIR = REPO_ROOT / "configs" / "bench500" / "environments"
SURFACE_CLASSES = ("D", "P", "C")
VIEWS = ("top_down", "oblique_low", "side")
# Environment catalogue section 1, R1: the measured mid-grey failure (dL* 5.9 "just under")
# forces two classes only, tighter than the 30/75 first proposal.
D_MAX_L = 20.0
P_MIN_L = 85.0
NEUTRAL_CHROMA_MAX = 6.0
FLAT_L_TOLERANCE = 4.0
# A scan more than one stop from its class is replaced by a flat colour (catalogue section 2).
TINT_GAIN_MAX = 2.0
TINT_GAIN_MIN = 1.0 / TINT_GAIN_MAX
FLAT_VARIATION_MAX = 0.05
FLAT_VARIATION = 0.04
MIN_SURFACE_ROUGHNESS = 0.35
SURFACE_HAZARDS = frozenset({"stripes", "fine_noise"})
KEY_K_RANGE = (4500.0, 6000.0)
INDOOR_KEY_ELEVATION_MIN = 60.0
OUTDOOR_SUN_ELEVATION_MIN = 50.0
SUN_MIN_KEY_FRACTION = 0.3
SUN_ENERGY = 3.2
TALL_PROP_HEIGHT = 0.3
TALL_PROP_CLEARANCE = 1.0
WARM_HDRI_STEMS = frozenset({"lythwood_lounge", "theater_01"})
WARM_CCT_K = 4300.0
NIGHT_OUTDOOR_STEM = "dikhololo_night"
KIT_SATURATION_MAX = 0.25
WEAR_DELTA_L = 5.0
WEAR_VARIATION = 0.1
DEFAULT_COVERAGE = 0.82
WOOD_PLACEHOLDER = "Wood0xx"
WOOD_CANDIDATES = ("Wood028", "Wood048", "Wood051", "Wood062", "Wood067")
WOOD_MAX_FINE_CONTRAST = 18.0
# Blender's world side (10 units) at coverage 0.82 shows ~1.1 units of margin per side; a
# frame kit on the board rim must fit inside it (the rim itself is registry-owned).
FLOOR_ITEM_GAP = 0.3
FLOOR_ITEM_FRONT = 0.05
ANCHOR_SIDES = {
    "head_rail": "top",
    "top_rail": "top",
    "foot_rail": "bottom",
    "bottom_rail": "bottom",
    "left_rail": "left",
    "right_rail": "right",
    "top": "top",
    "bottom": "bottom",
    "left": "left",
    "right": "right",
    "top_margin": "top",
    "bottom_margin": "bottom",
    "left_margin": "left",
    "right_margin": "right",
}
PROP_ROD_KEYS = frozenset({"rod", "dowel", "cue", "kerb", "rope", "hose", "cable", "rail"})
PROP_BOX_KEYS = frozenset(
    {"cube", "box", "wood_block", "cardboard_box", "crate_top", "book", "die", "lego_brick",
     "chalk", "crate"}
)  # fmt: skip
PROP_LATHE_KEYS = {"peg": "peg", "candle": "peg", "bollard": "bollard", "pin": "pin",
                   "chess_piece": "pawn", "vase": "vase", "mallet": "mallet"}  # fmt: skip
PROP_CONE_KEYS = frozenset({"cone", "traffic_cone", "saucer_cone"})
PROP_PLATE_KEYS = frozenset({"plate", "coaster", "lid", "saucer", "spool"})
PROP_CUP_KEYS = frozenset({"mug", "cup", "bottle_hdpe", "can_labelled", "bucket", "robot_vacuum",
                           "pot"})  # fmt: skip
PROP_BALL_KEYS = frozenset({"ball", "plain_ball", "billiard_ball", "tennis_ball", "bowling_ball"})
PROP_HOOP_KEYS = frozenset({"hoop", "o_ring", "ring_toss", "tyre", "gasket", "tape_roll"})
WEAR_SURROUND_WORDS = ("margin", "surround", "ground", "beyond")
WEAR_BOARD_WORDS = ("rail", "edge", "play")
PROP_CAR_KEYS = frozenset({"toy_car", "car"})
WEAR_KINDS = {
    "smudge": "smudge",
    "stain": "stain",
    "wear": "edge_wear",
    "scuff": "edge_wear",
    "arcs": "scuff_arcs",
    "ring": "scuff_arcs",
    "crack": "crack",
    "scar": "crack",
    "drip": "drips",
    "mark": "drips",
}


# --------------------------------------------------------------------------------------------
# Colour math (sRGB <-> CIELAB, D65)
# --------------------------------------------------------------------------------------------


def srgb_to_linear(rgb255: Any) -> np.ndarray:
    """8-bit sRGB to scene-linear."""
    return np.asarray(eg.srgb_to_linear(rgb255), dtype=np.float64)


def linear_to_srgb255(lin: Any) -> list[int]:
    """Scene-linear to 8-bit sRGB (clipped)."""
    lin = np.clip(np.asarray(lin, dtype=np.float64), 0.0, 1.0)
    srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return [int(round(float(c) * 255.0)) for c in srgb]


def luminance(lin: Any) -> float:
    """Rec. 709 luminance of a linear colour."""
    r, g, b = (float(c) for c in lin)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def y_from_l(lightness: float) -> float:
    """CIE Y (0-1) of an L* value."""
    fy = (float(lightness) + 16.0) / 116.0
    return fy**3 if fy > 6.0 / 29.0 else 3.0 * (6.0 / 29.0) ** 2 * (fy - 4.0 / 29.0)


def l_from_y(y: float) -> float:
    """CIE L* of a Y (0-1) value."""
    y = max(0.0, float(y))
    fy = y ** (1.0 / 3.0) if y > 0.008856 else 7.787 * y + 16.0 / 116.0
    return 116.0 * fy - 16.0


def lab_of(rgb255: Any) -> tuple[float, float, float]:
    """CIELAB (D65) of an 8-bit sRGB colour."""
    lin = srgb_to_linear(rgb255)
    x = 0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    z = 0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    fx, fy, fz = f(x / 0.95047), f(y), f(z / 1.08883)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def lightness_of(rgb255: Any) -> float:
    """CIE L* of an 8-bit sRGB colour."""
    return lab_of(rgb255)[0]


def chroma_of(rgb255: Any) -> float:
    """CIELAB chroma of an 8-bit sRGB colour."""
    _, a, b = lab_of(rgb255)
    return math.hypot(a, b)


def neutral_rgb_for_l(lightness: float) -> list[int]:
    """The neutral grey at an L* value."""
    y = y_from_l(lightness)
    return linear_to_srgb255([y, y, y])


def scale_rgb_to_l(rgb255: Any, lightness: float) -> tuple[list[int], float]:
    """Scale a colour uniformly in linear light to an L* (hue kept).

    Returns:
        ``(rgb, gain)``; the gain is the linear multiplier that was needed (before clipping).
    """
    lin = srgb_to_linear(rgb255)
    current = luminance(lin)
    if current <= 1e-6:
        return neutral_rgb_for_l(lightness), float("inf")
    gain = y_from_l(lightness) / current
    return linear_to_srgb255(lin * gain), float(gain)


def cap_saturation(rgb255: Any, max_s: float) -> tuple[list[int], bool]:
    """Clamp HSV saturation (R3: frame-kit colours <= 25 %)."""
    h, s, v = pr.hsv(rgb255)
    if s <= max_s:
        return [int(c) for c in list(rgb255)[:3]], False
    r, g, b = colorsys.hsv_to_rgb(h / 360.0, max_s, v)
    return [int(round(r * 255)), int(round(g * 255)), int(round(b * 255))], True


def cct_to_rgb(kelvin: float) -> tuple[float, float, float]:
    """Approximate linear RGB (max channel 1) of a black body at ``kelvin`` (Helland fit)."""
    t = max(1000.0, min(40000.0, float(kelvin))) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255.0
    rgb = np.clip(np.array([r, g, b]) / 255.0, 0.0, 1.0)
    lin = srgb_to_linear(rgb * 255.0)
    lin = lin / max(float(lin.max()), 1e-6)
    return float(lin[0]), float(lin[1]), float(lin[2])


# --------------------------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------------------------


@dataclass
class SurfaceClassSpec:
    """One surface class of an environment (SPEC section 3.1 ``surface.<D|P|C>``)."""

    cls: str
    pbr: str | None
    rgb: list[int] | None
    value_target_l: float
    roughness: float
    tile_m: float | None = None
    normal_from: str | None = None
    chroma_max: float | None = None
    variation: float | None = None
    hdri_hints: list[str] | None = None
    sun: bool | None = None

    @classmethod
    def from_dict(cls, name: str, raw: dict[str, Any]) -> "SurfaceClassSpec":
        target = raw.get("value_target_l")
        if not isinstance(target, (int, float)) or isinstance(target, bool):
            raise ValueError(f"surface {name}: value_target_l must be numeric, got {target!r}")
        # The registry nests a per-class lighting override (parking_lot's indoor deck level).
        override = raw.get("lighting_override") or {}
        hints = raw.get("hdri_hints") or override.get("hdri_hints")
        return cls(
            cls=name,
            pbr=raw.get("pbr"),
            rgb=[int(c) for c in raw["rgb"]] if raw.get("rgb") else None,
            value_target_l=float(target),
            roughness=float(raw.get("roughness") if raw.get("roughness") is not None else 0.6),
            tile_m=float(raw["tile_m"]) if raw.get("tile_m") else None,
            normal_from=raw.get("normal_from"),
            chroma_max=float(raw["chroma_max"]) if raw.get("chroma_max") is not None else None,
            variation=float(raw["variation"]) if raw.get("variation") is not None else None,
            hdri_hints=list(hints) if hints else None,
            sun=raw.get("sun") if raw.get("sun") is not None else override.get("sun"),
        )


@dataclass
class Environment:
    """A registry entry, typed where the engine reads it and raw everywhere else."""

    id: str
    scale_m_per_unit: float
    frame_m: list[float]
    views: list[str]
    coverage: dict[str, float]
    board: dict[str, Any]
    surface: dict[str, SurfaceClassSpec]
    backdrop: dict[str, Any] | None
    structure_bindings: dict[str, Any]
    frame_kit: list[dict[str, Any]]
    props: list[dict[str, Any]]
    wear: list[str]
    lighting: dict[str, Any]
    object_classes: list[str]
    mechanisms: list[dict[str, Any]]
    drop_rules: list[dict[str, Any]]
    provenance: dict[str, Any]
    raw: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    sha256: str | None = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any], path: Path | None = None) -> "Environment":
        if raw.get("schema") != ENVIRONMENT_SCHEMA:
            raise ValueError(f"environment schema {raw.get('schema')!r} != {ENVIRONMENT_SCHEMA!r}")
        scale = raw.get("scale") or {}
        m_per_unit = scale.get("m_per_unit_nominal", raw.get("scale_m_per_unit"))
        if m_per_unit is None:
            raise ValueError(f"environment {raw.get('id')!r} has no scale.m_per_unit_nominal")
        surfaces = {
            name: SurfaceClassSpec.from_dict(name, spec)
            for name, spec in (raw.get("surface") or {}).items()
            if spec is not None
        }
        return cls(
            id=str(raw["id"]),
            scale_m_per_unit=float(m_per_unit),
            frame_m=[float(v) for v in (scale.get("frame_m") or [0.0, 0.0])],
            views=[str(v) for v in (raw.get("views") or ["top_down"])],
            coverage={str(k): float(v) for k, v in (raw.get("coverage") or {}).items()},
            board=dict(raw.get("board") or {"enabled": False}),
            surface=surfaces,
            backdrop=raw.get("backdrop"),
            structure_bindings=dict(raw.get("structure_bindings") or {}),
            frame_kit=list(raw.get("frame_kit") or []),
            props=list(raw.get("props") or []),
            wear=[str(w) for w in (raw.get("wear") or [])],
            lighting=dict(raw.get("lighting") or {}),
            object_classes=[str(o) for o in (raw.get("object_classes") or [])],
            mechanisms=list(raw.get("mechanisms") or []),
            drop_rules=list(raw.get("drop_rules") or []),
            provenance=dict(raw.get("provenance") or {}),
            raw=raw,
            path=path,
            sha256=hashlib.sha256(
                json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        )

    def to_dict(self) -> dict[str, Any]:
        """The registry entry as loaded."""
        return dict(self.raw)

    @property
    def side_capable(self) -> bool:
        """Whether the environment lists a ``side`` view."""
        return "side" in self.views

    def coverage_for(self, view: str) -> float:
        """Registry coverage for a camera mode (0.82 when unlisted)."""
        return float(self.coverage.get(view, self.coverage.get("top_down", DEFAULT_COVERAGE)))


def load_environment(ref: str | Path, root: Path | None = None) -> Environment:
    """Load a registry entry by id or path.

    Args:
        ref: A registry id (``billiards_table``) resolved under ``root``, or a JSON path.
        root: Registry directory (default ``configs/bench500/environments``).

    Returns:
        The environment.
    """
    root = Path(root) if root is not None else REGISTRY_DIR
    path = Path(ref)
    if path.suffix != ".json" or not path.is_file():
        path = root / f"{ref}.json"
    if not path.is_file():
        raise FileNotFoundError(f"environment {ref!r} not found under {root}")
    raw = json.loads(path.read_text())
    env = Environment.from_dict(raw, path)
    if env.id != path.stem:
        raise ValueError(f"environment id {env.id!r} != file stem {path.stem!r}")
    return env


def load_registry(root: Path | None = None) -> dict[str, Environment]:
    """Every environment under the registry directory, keyed by id."""
    root = Path(root) if root is not None else REGISTRY_DIR
    out: dict[str, Environment] = {}
    for path in sorted(root.glob("*.json")):
        env = load_environment(path, root)
        out[env.id] = env
    return out


def pbr_entry(asset_index: dict[str, Any] | None, name: str | None) -> dict[str, Any] | None:
    """The asset-index entry of a PBR set (placeholders like ``Wood0xx`` resolved)."""
    if not name or not asset_index:
        return None
    name = resolve_pbr_placeholder(name, asset_index)
    for entry in asset_index.get("pbr") or []:
        if entry.get("name") == name:
            return entry
    return None


def resolve_pbr_placeholder(name: str, asset_index: dict[str, Any] | None) -> str:
    """``Wood0xx`` -> the first indexed wood set without stripes and with fine contrast < 18.

    The catalogue names the placeholder because Planks012 (stripes 14.5 / 0.95) is banned as a
    surface and which wood scan is safe is a property of the index, not the environment.
    """
    if name != WOOD_PLACEHOLDER or not asset_index:
        return name
    by_name = {e.get("name"): e for e in asset_index.get("pbr") or []}
    for candidate in WOOD_CANDIDATES:
        entry = by_name.get(candidate)
        if entry is None:
            continue
        if SURFACE_HAZARDS & set(entry.get("ground_hazards") or []):
            continue
        if float(entry.get("fine_contrast") or 0.0) >= WOOD_MAX_FINE_CONTRAST:
            continue
        return candidate
    return name


def hdri_entry(asset_index: dict[str, Any] | None, stem: str) -> dict[str, Any] | None:
    """The asset-index entry of an HDRI by stem (or file name)."""
    if not asset_index or not stem:
        return None
    wanted = re.sub(r"[^a-z0-9]+", "_", stem.lower()).strip("_")
    for entry in asset_index.get("hdri") or []:
        if entry.get("stem") == wanted or Path(str(entry.get("name"))).stem == wanted:
            return entry
    for entry in asset_index.get("hdri") or []:
        if str(entry.get("stem", "")).startswith(wanted):
            return entry
    return None


def hdri_is_warm(entry: dict[str, Any]) -> bool:
    """A warm map: the two named lounges, a ``warm`` tag or a CCT below 4300 K."""
    if entry.get("stem") in WARM_HDRI_STEMS:
        return True
    if "warm" in (entry.get("tags") or []):
        return True
    cct = entry.get("cct_k")
    return cct is not None and float(cct) < WARM_CCT_K


def validate_environment(env: Environment, asset_index: dict[str, Any] | None) -> list[str]:
    """Every rule of SPEC section 3.1 an entry must obey, as a list of failures (empty = ok)."""
    issues: list[str] = []
    for view in env.views:
        if view not in VIEWS:
            issues.append(f"view {view!r} not in {VIEWS}")
        cov = env.coverage_for(view)
        if not 0.5 <= cov <= 1.0:
            issues.append(f"coverage[{view}] = {cov} outside [0.5, 1]")
    if not env.surface:
        issues.append("no surface classes")
    for name, spec in env.surface.items():
        if name not in SURFACE_CLASSES:
            issues.append(f"surface class {name!r} not in {SURFACE_CLASSES}")
            continue
        target = spec.value_target_l
        if name == "D" and target > D_MAX_L:
            issues.append(f"surface D value_target_l {target} > {D_MAX_L}")
        if name == "P" and target < P_MIN_L:
            issues.append(f"surface P value_target_l {target} < {P_MIN_L}")
        if name == "C" and spec.chroma_max is None:
            issues.append("surface C must record chroma_max")
        if spec.roughness < MIN_SURFACE_ROUGHNESS:
            issues.append(f"surface {name} roughness {spec.roughness} < {MIN_SURFACE_ROUGHNESS}")
        if spec.variation is not None and spec.variation > FLAT_VARIATION_MAX:
            issues.append(f"surface {name} variation {spec.variation} > {FLAT_VARIATION_MAX}")
        if spec.rgb is not None:
            l_star, chroma = lightness_of(spec.rgb), chroma_of(spec.rgb)
            if abs(l_star - target) > FLAT_L_TOLERANCE:
                issues.append(f"surface {name} rgb L* {l_star:.1f} != target {target}")
            limit = spec.chroma_max if name == "C" else NEUTRAL_CHROMA_MAX
            if limit is not None and chroma > limit + 0.5:
                issues.append(f"surface {name} rgb chroma {chroma:.1f} > {limit}")
        if spec.pbr is not None and asset_index:
            entry = pbr_entry(asset_index, spec.pbr)
            if entry is None:
                issues.append(f"surface {name} pbr {spec.pbr!r} not in the asset index")
            elif SURFACE_HAZARDS & set(entry.get("ground_hazards") or []):
                issues.append(
                    f"surface {name} pbr {spec.pbr!r} carries a stripes/fine_noise hazard"
                )
        if (
            spec.normal_from is not None
            and asset_index
            and pbr_entry(asset_index, spec.normal_from) is None
        ):
            issues.append(f"surface {name} normal_from {spec.normal_from!r} not in the asset index")
    board = env.board
    if board.get("enabled"):
        rim = float(board.get("rim") or 0.0)
        height = float(board.get("height") or 0.0)
        if rim <= 0 or height <= 0:
            issues.append(f"board enabled needs rim > 0 and height > 0, got {rim}, {height}")
        needed = board_kit_width(env.frame_kit)
        if needed > rim + 1e-9:
            issues.append(f"on-board frame kit needs {needed:.3f} of rim but board.rim is {rim}")
    for item in env.frame_kit:
        kind = str(item.get("type"))
        if kind not in ck.V1_CUE_KINDS + ck.NEW_CUE_KINDS:
            issues.append(f"frame_kit type {kind!r} unknown")
        if str(item.get("on") or "surround") not in ("board", "surround", "ground", "floor"):
            issues.append(
                f"frame_kit item {kind}: on={item.get('on')!r} not board|surround|ground|floor"
            )
        if item.get("drop_rule") and parse_drop_rule(str(item["drop_rule"])) is None:
            issues.append(f"frame_kit item {kind}: drop_rule {item['drop_rule']!r} unparsable")
    for prop in env.props:
        model = str(prop.get("model") or "")
        if not model.startswith(("proc:", "model:")):
            issues.append(f"prop model {model!r} must start with proc: or model:")
        if prop.get("drop_rule") and parse_drop_rule(str(prop["drop_rule"])) is None:
            issues.append(f"prop {model}: drop_rule {prop['drop_rule']!r} unparsable")
    lighting = env.lighting
    key_k = lighting.get("key_k")
    if key_k is None or not KEY_K_RANGE[0] <= float(key_k) <= KEY_K_RANGE[1]:
        issues.append(f"lighting.key_k {key_k!r} outside {KEY_K_RANGE}")
    elevation = float(lighting.get("key_elevation_min") or 0.0)
    if lighting.get("sun"):
        if elevation < OUTDOOR_SUN_ELEVATION_MIN:
            issues.append(f"outdoor key_elevation_min {elevation} < {OUTDOOR_SUN_ELEVATION_MIN}")
    elif elevation < INDOOR_KEY_ELEVATION_MIN:
        issues.append(f"indoor key_elevation_min {elevation} < {INDOOR_KEY_ELEVATION_MIN}")
    hints = list(lighting.get("hdri_hints") or [])
    if not hints:
        issues.append("lighting.hdri_hints is empty")
    for hint in hints:
        entry = hdri_entry(asset_index, hint) if asset_index else None
        if asset_index and entry is None:
            issues.append(f"hdri hint {hint!r} not in the asset index")
        elif entry is not None and hdri_is_warm(entry) and not lighting.get("warm_ok"):
            issues.append(f"hdri hint {hint!r} is warm but warm_ok is false")
    if env.side_capable:
        if env.backdrop is None:
            issues.append("side-capable environment has no backdrop entry")
        else:
            issues.extend(_validate_backdrop(env, asset_index))
    return issues


def _validate_backdrop(env: Environment, asset_index: dict[str, Any] | None) -> list[str]:
    """R1/R2 on the backdrop: plain and in class, like a ground."""
    backdrop = env.backdrop or {}
    cls = str(backdrop.get("class") or "same_as_surface")
    if cls == "same_as_surface":
        return []
    issues = []
    if cls not in env.surface and cls != "flat":
        issues.append(f"backdrop class {cls!r} is neither same_as_surface nor an offered class")
    rgb = backdrop.get("rgb")
    target = backdrop.get("value_target_l")
    if rgb is not None:
        l_star, chroma = lightness_of(rgb), chroma_of(rgb)
        if not (l_star <= D_MAX_L or l_star >= P_MIN_L):
            issues.append(f"backdrop rgb L* {l_star:.1f} is in neither class band")
        if chroma > NEUTRAL_CHROMA_MAX + 0.5:
            issues.append(f"backdrop rgb chroma {chroma:.1f} > {NEUTRAL_CHROMA_MAX}")
        if target is not None and abs(float(target) - l_star) > FLAT_L_TOLERANCE:
            issues.append(f"backdrop rgb L* {l_star:.1f} != value_target_l {target}")
    if backdrop.get("pbr") and asset_index:
        entry = pbr_entry(asset_index, backdrop["pbr"])
        if entry is None:
            issues.append(f"backdrop pbr {backdrop['pbr']!r} not in the asset index")
        elif SURFACE_HAZARDS & set(entry.get("ground_hazards") or []):
            issues.append(f"backdrop pbr {backdrop['pbr']!r} carries a stripes/fine_noise hazard")
    return issues


def board_kit_width(frame_kit: list[dict[str, Any]]) -> float:
    """Widest stack of on-board edge strips (plus the cue gap) over the four sides."""
    per_side = {s: ck.CUE_GAP for s in ck.SIDES}
    any_strip = False
    for item in frame_kit:
        if str(item.get("on") or "surround") != "board":
            continue
        if item.get("type") not in ("edge_strip", "slab"):
            continue
        any_strip = True
        for side in ck.sides_of(item.get("sides", item.get("side"))):
            per_side[side] += float(item.get("width") or 0.3)
    return max(per_side.values()) if any_strip else 0.0


# --------------------------------------------------------------------------------------------
# Surface classes
# --------------------------------------------------------------------------------------------


@dataclass
class SurfaceResolution:
    """A surface class resolved against the asset index (SPEC section 3.1 rules)."""

    cls: str
    pbr: str | None
    tint_linear: list[float] | None
    base_rgb: list[int]
    expected_rgb: list[int]
    roughness: float
    tile_world: float | None
    variation: float
    normal_from: str | None
    normal_tile_world: float | None
    value_target_l: float
    gain: float | None
    note: str
    source: str

    def to_spec(self) -> dict[str, Any]:
        """A plan ``ground``-shaped dict the engine's ``surface_spec_material`` accepts."""
        spec: dict[str, Any] = {
            "pbr": self.pbr,
            "base_rgb": list(self.base_rgb),
            "expected_rgb": list(self.expected_rgb),
            "roughness": self.roughness,
            "tile_world": self.tile_world,
            "keep_colour": False,
            "variation": self.variation,
            "class": self.cls,
            "value_target_l": self.value_target_l,
            "source": self.source,
            "note": self.note,
        }
        if self.pbr is not None:
            spec["tint_linear"] = self.tint_linear
            # The scan keeps its roughness map, clamped from below at the registry value
            # (Marble006 honed to 0.6 kills its glossy hazard; the map alone reads 0.10).
            spec["roughness_floor"] = self.roughness
        if self.normal_from is not None:
            spec["normal_from"] = self.normal_from
            spec["normal_tile_world"] = self.normal_tile_world
        return spec


def tile_world_for(
    entry: dict[str, Any] | None, tile_m: float | None, m_per_unit: float
) -> float | None:
    """``tile_world = tile_m / m_per_unit`` (R2): the index tile width is life-size metres."""
    if tile_m is None and entry is not None and entry.get("tile_world"):
        tile_m = float(entry["tile_world"])
    if tile_m is None:
        return None
    return float(tile_m) / max(float(m_per_unit), 1e-6)


def resolve_surface(
    env: Environment, cls: str, asset_index: dict[str, Any] | None
) -> SurfaceResolution:
    """Resolve a surface class to a material spec.

    A scan is scaled uniformly (hue kept) so its mean albedo lands on ``value_target_l``; when
    that needs a gain outside [1/2, 2] (one stop either way, catalogue section 2) the scan is
    replaced by a flat colour -- the class ``rgb`` when the registry names one, else a neutral
    at the target -- with ``variation`` <= 0.05. ``normal_from`` keeps a scan's relief under a
    flat colour (ivory felt with the cloth's weave).

    Args:
        env: The environment.
        cls: ``D``, ``P`` or ``C``; must be offered by the environment.
        asset_index: The asset index (``None`` resolves every scan as a flat colour).

    Returns:
        The resolution.
    """
    if cls not in env.surface:
        raise KeyError(f"environment {env.id} offers {sorted(env.surface)}, not {cls!r}")
    spec = env.surface[cls]
    target = spec.value_target_l
    m_per_unit = env.scale_m_per_unit
    source = f"registry:{env.id}/{cls}"
    normal_entry = pbr_entry(asset_index, spec.normal_from) if spec.normal_from else None
    normal_from = (
        resolve_pbr_placeholder(spec.normal_from, asset_index) if spec.normal_from else None
    )
    normal_tile = tile_world_for(normal_entry, spec.tile_m, m_per_unit) if normal_from else None
    flat_rgb = spec.rgb if spec.rgb is not None else neutral_rgb_for_l(target)
    variation = spec.variation if spec.variation is not None else FLAT_VARIATION
    variation = min(variation, FLAT_VARIATION_MAX)
    entry = pbr_entry(asset_index, spec.pbr) if spec.pbr else None
    if spec.pbr and entry is not None:
        name = resolve_pbr_placeholder(spec.pbr, asset_index)
        albedo = entry.get("albedo_linear") or srgb_to_linear(entry.get("albedo_rgb") or [128] * 3)
        current = luminance(albedo)
        gain = y_from_l(target) / max(current, 1e-6)
        if TINT_GAIN_MIN <= gain <= TINT_GAIN_MAX:
            expected = linear_to_srgb255(np.asarray(albedo, dtype=np.float64) * gain)
            return SurfaceResolution(
                cls=cls,
                pbr=name,
                tint_linear=[round(gain, 5)] * 3,
                base_rgb=expected,
                expected_rgb=expected,
                roughness=spec.roughness,
                tile_world=tile_world_for(entry, spec.tile_m, m_per_unit),
                variation=0.0,
                normal_from=None,
                normal_tile_world=None,
                value_target_l=target,
                gain=round(gain, 4),
                note=f"{name} scaled x{gain:.3f} to L* {target:g}",
                source=source,
            )
        note = f"{name} needs x{gain:.2f} to reach L* {target:g} (> one stop): flat colour instead"
        if spec.rgb is None:
            # Keep the scan's own hue at the target lightness so the flat stand-in still
            # reads as that material's colour family.
            flat_rgb, _ = scale_rgb_to_l(entry.get("albedo_rgb") or flat_rgb, target)
            if chroma_of(flat_rgb) > NEUTRAL_CHROMA_MAX and cls != "C":
                flat_rgb = neutral_rgb_for_l(target)
        # A flat stand-in keeps the scan's relief: the normal map alone is not a colour.
        if normal_from is None:
            normal_from = name
            normal_tile = tile_world_for(entry, spec.tile_m, m_per_unit)
        return SurfaceResolution(
            cls=cls,
            pbr=None,
            tint_linear=None,
            base_rgb=list(flat_rgb),
            expected_rgb=list(flat_rgb),
            roughness=spec.roughness,
            tile_world=None,
            variation=variation,
            normal_from=normal_from,
            normal_tile_world=normal_tile,
            value_target_l=target,
            gain=round(gain, 4),
            note=note,
            source=source,
        )
    note = "flat colour" if not spec.pbr else f"{spec.pbr} not indexed: flat colour"
    if spec.rgb is not None and abs(lightness_of(spec.rgb) - target) > FLAT_L_TOLERANCE:
        flat_rgb, _ = scale_rgb_to_l(spec.rgb, target)
        note += f"; rgb rescaled to L* {target:g}"
    if cls == "C" and spec.chroma_max is not None and chroma_of(flat_rgb) > spec.chroma_max:
        note += f"; chroma {chroma_of(flat_rgb):.1f} > chroma_max {spec.chroma_max}"
    return SurfaceResolution(
        cls=cls,
        pbr=None,
        tint_linear=None,
        base_rgb=list(flat_rgb),
        expected_rgb=list(flat_rgb),
        roughness=spec.roughness,
        tile_world=None,
        variation=variation,
        normal_from=normal_from,
        normal_tile_world=normal_tile,
        value_target_l=target,
        gain=None,
        note=note,
        source=source,
    )


def resolve_kit_material(
    item: dict[str, Any], asset_index: dict[str, Any] | None, m_per_unit: float
) -> dict[str, Any]:
    """Material spec of a frame-kit item, prop or surround (scan untinted or scaled, else flat).

    The same one-stop rule as the surface: ``value_target_l`` scales the scan within x2, else
    the item becomes a flat colour at the target in the scan's hue. Without a target the scan
    is used as scanned. Flat items follow ``rgb``.
    """
    name = item.get("pbr")
    target = item.get("value_target_l")
    entry = pbr_entry(asset_index, name) if name else None
    if name and entry is not None:
        resolved = resolve_pbr_placeholder(str(name), asset_index)
        albedo = np.asarray(
            entry.get("albedo_linear") or srgb_to_linear(entry.get("albedo_rgb") or [128] * 3)
        )
        tile = tile_world_for(entry, item.get("tile_m"), m_per_unit)
        roughness = float(item.get("roughness") or entry.get("roughness_mean") or 0.6)
        if target is None:
            expected = linear_to_srgb255(albedo)
            return {"pbr": resolved, "tint_linear": None, "base_rgb": expected,
                    "expected_rgb": expected, "roughness": roughness, "tile_world": tile,
                    "variation": 0.0, "note": f"{resolved} as scanned"}  # fmt: skip
        gain = y_from_l(float(target)) / max(luminance(albedo), 1e-6)
        if TINT_GAIN_MIN <= gain <= TINT_GAIN_MAX:
            expected = linear_to_srgb255(albedo * gain)
            return {"pbr": resolved, "tint_linear": [round(gain, 5)] * 3, "base_rgb": expected,
                    "expected_rgb": expected, "roughness": roughness, "tile_world": tile,
                    "variation": 0.0, "note": f"{resolved} scaled x{gain:.3f}"}  # fmt: skip
        flat, _ = scale_rgb_to_l(
            entry.get("albedo_rgb") or linear_to_srgb255(albedo), float(target)
        )
        return {"pbr": None, "tint_linear": None, "base_rgb": flat, "expected_rgb": flat,
                "roughness": roughness, "tile_world": None, "variation": FLAT_VARIATION,
                "note": f"{resolved} needs x{gain:.2f}: flat colour"}  # fmt: skip
    rgb = [int(c) for c in (item.get("rgb") or item.get("base_rgb") or [150, 150, 150])[:3]]
    if target is not None and abs(lightness_of(rgb) - float(target)) > FLAT_L_TOLERANCE:
        rgb, _ = scale_rgb_to_l(rgb, float(target))
    note = "flat colour" if not name else f"{name} not indexed: flat colour"
    variation = item.get("variation")
    variation = FLAT_VARIATION if variation is None else float(variation)
    return {"pbr": None, "tint_linear": None, "base_rgb": rgb, "expected_rgb": rgb,
            "roughness": float(item.get("roughness") or 0.55), "tile_world": None,
            "variation": variation, "note": note}  # fmt: skip


def resolve_backdrop(
    env: Environment, surface: SurfaceResolution, asset_index: dict[str, Any] | None
) -> SurfaceResolution:
    """Side views: the backdrop IS the play surface the gates sample (R5); plain and in class."""
    backdrop = env.backdrop or {}
    cls = str(backdrop.get("class") or "same_as_surface")
    if cls == "same_as_surface" or cls == surface.cls and not backdrop.get("rgb"):
        return SurfaceResolution(**{**surface.__dict__, "source": surface.source + "/backdrop"})
    target = float(backdrop.get("value_target_l") or surface.value_target_l)
    material = resolve_kit_material(
        {"pbr": backdrop.get("pbr"), "rgb": backdrop.get("rgb"), "value_target_l": target,
         "roughness": backdrop.get("roughness") or surface.roughness},
        asset_index, env.scale_m_per_unit,
    )  # fmt: skip
    return SurfaceResolution(
        cls=surface.cls,
        pbr=material["pbr"],
        tint_linear=material["tint_linear"],
        base_rgb=material["base_rgb"],
        expected_rgb=material["expected_rgb"],
        roughness=float(material["roughness"]),
        tile_world=material["tile_world"],
        variation=float(material["variation"]),
        normal_from=None,
        normal_tile_world=None,
        value_target_l=target,
        gain=None,
        note=f"backdrop: {material['note']}",
        source=f"registry:{env.id}/backdrop",
    )


# --------------------------------------------------------------------------------------------
# Lighting
# --------------------------------------------------------------------------------------------


def select_hdri(
    lighting: dict[str, Any],
    asset_index: dict[str, Any] | None,
    *,
    colour_answer: bool,
    hdri_root: Path | None = None,
    extra_hints: list[str] | None = None,
) -> dict[str, Any]:
    """Pick the environment map from ``lighting.hdri_hints`` in order.

    A warm map (``lythwood_lounge``, ``theater_01``, a ``warm`` tag or CCT < 4300 K) is taken
    only when the registry says ``warm_ok`` **and** the family has no colour answer (SPEC
    section 3.1). A night outdoor recipe prefers ``dikhololo_night``. When ``hdri_root`` is
    given a hint whose file is missing is skipped. With no usable hint the first neutral
    indexed map on the right side of indoor/outdoor is taken and the report says so.

    Returns:
        ``{"hdri", "hdri_strength", "stem", "reason", "rejected", "entry"}``.
    """
    hints = [str(h) for h in (extra_hints or [])]
    if lighting.get("sun") and str(lighting.get("time") or "") == "night":
        hints.append(NIGHT_OUTDOOR_STEM)
    hints.extend(str(h) for h in (lighting.get("hdri_hints") or []))
    warm_allowed = bool(lighting.get("warm_ok")) and not colour_answer
    rejected: list[dict[str, str]] = []
    for hint in hints:
        entry = hdri_entry(asset_index, hint)
        if entry is None:
            rejected.append({"hint": hint, "reason": "not in the asset index"})
            continue
        if hdri_is_warm(entry) and not warm_allowed:
            why = (
                "warm map; warm_ok is false"
                if not lighting.get("warm_ok")
                else ("warm map; the family has a colour answer")
            )
            rejected.append({"hint": hint, "reason": why})
            continue
        if hdri_root is not None and not (Path(hdri_root) / str(entry["name"])).is_file():
            rejected.append({"hint": hint, "reason": f"file missing under {hdri_root}"})
            continue
        return {
            "hdri": str(entry["name"]),
            "hdri_strength": float(entry.get("strength_suggested") or 1.0),
            "stem": entry.get("stem"),
            "reason": f"hint {hint!r}",
            "rejected": rejected,
            "entry": entry,
        }
    wanted = "outdoor" if lighting.get("sun") else "indoor"
    for entry in (
        sorted(asset_index.get("hdri") or [], key=lambda e: str(e.get("stem")))
        if asset_index
        else []
    ):
        tags = set(entry.get("tags") or [])
        if wanted not in tags or hdri_is_warm(entry):
            continue
        if hdri_root is not None and not (Path(hdri_root) / str(entry["name"])).is_file():
            continue
        return {
            "hdri": str(entry["name"]),
            "hdri_strength": float(entry.get("strength_suggested") or 1.0),
            "stem": entry.get("stem"),
            "reason": f"no usable hint; first neutral {wanted} map",
            "rejected": rejected,
            "entry": entry,
        }
    return {"hdri": None, "hdri_strength": 1.0, "stem": None,
            "reason": "no usable hint and no neutral map indexed", "rejected": rejected,
            "entry": None}  # fmt: skip


def sun_spec(lighting: dict[str, Any], entry: dict[str, Any] | None) -> dict[str, Any]:
    """A sun aligned with the chosen map's key, only where the registry lights outdoors.

    Elevation is raised to >= 50 deg (SPEC section 3.1) so tall props down-sun and 1.0 out
    cast nothing across the play area; the azimuth follows ``rr.add_sun``'s convention
    (argument - 90 = world azimuth), as ``compile_plans.sun_for`` does.
    """
    if not lighting.get("sun"):
        return {"enabled": False, "reason": "registry: no sun (indoor or overcast recipe)"}
    if entry is None:
        return {"enabled": False, "reason": "no HDRI"}
    tags = set(entry.get("tags") or [])
    if "outdoor" not in tags or tags & {"overcast", "night"}:
        return {"enabled": False, "reason": f"{entry.get('stem')} is not a sunlit outdoor map"}
    if float(entry.get("key_fraction") or 0.0) < SUN_MIN_KEY_FRACTION:
        return {"enabled": False, "reason": "HDRI key light too diffuse for a sun"}
    elevation = max(float(entry.get("key_elevation_deg") or 0.0), OUTDOOR_SUN_ELEVATION_MIN)
    return {
        "enabled": True,
        "elevation_deg": round(elevation, 3),
        "azimuth_deg": round((float(entry.get("key_azimuth_deg") or 0.0) + 90.0) % 360.0, 3),
        "energy": SUN_ENERGY,
        "direction": entry.get("key_direction"),
        "raised_from_deg": round(float(entry.get("key_elevation_deg") or 0.0), 3),
    }


def key_light_positions(view: str, min_elevation_deg: float) -> list[tuple]:
    """The engine's key/fill area lights, raised so the key's elevation >= the registry minimum.

    Returns:
        ``[(label, (a, b, n), energy_scale, size), ...]`` in plane-local coordinates.
    """
    table = {
        "top_down": [["key", [-4.5, -3.0, 9.0], 1.0, 7.0], ["fill", [4.5, 2.5, 7.0], 0.55, 6.0]],
        "side": [["key", [-4.5, 3.0, 9.0], 1.0, 7.0], ["fill", [4.5, 1.0, 7.0], 0.55, 6.0]],
    }
    out = []
    for label, local, scale, size in table["side" if view == "side" else "top_down"]:
        a, b, n = local
        horizontal = math.hypot(a, b)
        needed = horizontal * math.tan(math.radians(min_elevation_deg))
        if label == "key" and n < needed:
            n = needed
        out.append((label, (a, b, n), scale, size))
    return out


def light_vector_ab(
    sun: dict[str, Any] | None, entry: dict[str, Any] | None
) -> tuple[float, float]:
    """The in-plane (a, b) direction toward the dominant light (top-down), for the down-sun rule."""
    if sun and sun.get("enabled") and sun.get("direction"):
        d = sun["direction"]
        return float(d[0]), float(d[1])
    if entry is not None and entry.get("key_direction"):
        d = entry["key_direction"]
        return float(d[0]), float(d[1])
    return 0.0, 0.0


# --------------------------------------------------------------------------------------------
# Drop rules and answer colours
# --------------------------------------------------------------------------------------------


def parse_drop_rule(rule: str) -> tuple[str, list[float]] | None:
    """``"answer_hue_within_deg:[220,20]"`` -> ``("answer_hue_within_deg", [220, 20])``."""
    text = rule.strip()
    if text in ("any_answer_chromatic", "never", "none"):
        return text, []
    match = re.fullmatch(r"([a-z_]+):\[([^\]]*)\]", text)
    if not match:
        return None
    name = match.group(1)
    try:
        values = [float(v) for v in match.group(2).split(",") if v.strip()]
    except ValueError:
        return None
    if name == "answer_hue_within_deg" and len(values) == 2:
        return name, values
    if name == "answer_lightness_within" and len(values) == 2:
        return name, values
    return None


def answer_colours(plan: dict[str, Any]) -> list[list[int]]:
    """Colours of the plan's built, answer-bearing bindings (what the surface must clear)."""
    out = []
    for binding in plan.get("bindings") or []:
        if binding.get("build") is False or binding.get("answer_bearing") is not True:
            continue
        rgb = binding.get("expected_rgb") or binding.get("base_rgb")
        if rgb:
            out.append([int(round(float(c))) for c in list(rgb)[:3]])
    return out


def drop_reason(rule: str | None, answers: list[list[int]]) -> str | None:
    """Why a drop rule fires against the answer colours, or None when the item stays."""
    if not rule:
        return None
    parsed = parse_drop_rule(rule)
    if parsed is None:
        return f"unparsable drop_rule {rule!r}"
    name, values = parsed
    chromatic = [rgb for rgb in answers if pr.hsv(rgb)[1] >= pr.MARK_CHROMATIC_S]
    if name == "any_answer_chromatic":
        return "an answer is chromatic" if chromatic else None
    if name == "answer_hue_within_deg":
        hue, tol = values
        for rgb in chromatic:
            if pr.hue_distance(pr.hsv(rgb)[0], hue) <= tol:
                return f"answer {rgb} within {tol:g} deg of hue {hue:g}"
        return None
    if name == "answer_lightness_within":
        target, tol = values
        for rgb in answers:
            if abs(lightness_of(rgb) - target) <= tol:
                return f"answer {rgb} within {tol:g} L* of {target:g}"
    return None


# --------------------------------------------------------------------------------------------
# Frame kit and props -> placed cue items
# --------------------------------------------------------------------------------------------


@dataclass
class PlacedItem:
    """One cue item with its placement decided (SPEC section 3.2 row 0)."""

    item: dict[str, Any]
    on: str
    inner: tuple[float, float]
    reach: tuple[float, float]
    n0: float
    material: dict[str, Any]
    label: str
    gaps: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    tall: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Record for ``render.json``."""
        return {
            "label": self.label,
            "type": self.item.get("type"),
            "on": self.on,
            "inner": [round(v, 4) for v in self.inner],
            "n0": round(self.n0, 4),
            "pbr": self.material.get("pbr"),
            "base_rgb": self.material.get("base_rgb"),
            "tall": self.tall,
            "gaps": self.gaps,
            "notes": self.notes,
        }


def prop_to_item(prop: dict[str, Any]) -> dict[str, Any] | None:
    """Translate a registry prop (``proc:<key>`` / ``model:<id>``) into a cue item.

    Procedural props are set dressing built from the cue kinds -- never through the archetype
    registry, which is reserved for state layers (D15) -- so each key maps to the nearest
    pass-index-free primitive.
    """
    model = str(prop.get("model") or "")
    anchor = str(prop.get("anchor") or prop.get("side") or prop.get("corner") or "top")
    base: dict[str, Any] = {k: v for k, v in prop.items() if k not in ("model", "anchor", "note")}
    base["on"] = prop.get("on") or "surround"
    base["label"] = prop.get("note") or model
    placement = anchor_placement(anchor)
    if placement is None:
        base["side"] = "top"
        base["label"] = f"{base['label']} (anchor {anchor!r} unknown -> top)"
    elif placement[0] == "corners":
        base["corner"] = "all"
    else:
        base[placement[0]] = placement[1]
    if prop.get("min_out") is not None:
        # SPEC section 3.1: tall props >= 1.0 out; the registry may say so per prop.
        base["offset"] = max(float(prop["min_out"]), float(base.get("offset") or 0.0))
    raw_size = prop.get("size")
    size = float(raw_size) if isinstance(raw_size, (int, float)) else 0.3
    if isinstance(raw_size, (list, tuple)) and len(raw_size) == 3 and not prop.get("dims"):
        base["dims"] = [float(v) for v in raw_size]
    if model.startswith("model:"):
        return {**base, "type": "model_instance", "builder": "blend", "asset_id": model[6:]}
    if not model.startswith("proc:"):
        return None
    key = model[5:]
    if key in PROP_ROD_KEYS:
        return {**base, "type": "rod", "length": float(prop.get("length") or 1.5),
                "radius": float(prop.get("radius") or 0.04)}  # fmt: skip
    if key in PROP_BOX_KEYS:
        dims = base.get("dims") or prop.get("dims") or [size, size, size]
        return {**base, "type": "box", "size": [float(dims[0]), float(dims[1])],
                "height": float(dims[2])}  # fmt: skip
    if key in PROP_LATHE_KEYS:
        return {**base, "type": "lathe", "profile": prop.get("profile") or PROP_LATHE_KEYS[key],
                "radius": float(prop.get("radius") or size / 2.0),
                "height": float(prop.get("height") or 2.5 * size)}  # fmt: skip
    if key in PROP_CONE_KEYS:
        return {**base, "type": "cone", "radius": float(prop.get("radius") or 0.15),
                "height": float(prop.get("height") or 0.3)}  # fmt: skip
    if key in PROP_PLATE_KEYS:
        return {**base, "type": "plate", "radius": float(prop.get("radius") or size),
                "height": float(prop.get("height") or 0.06)}  # fmt: skip
    if key in PROP_CUP_KEYS:
        return {**base, "type": "cup", "radius": float(prop.get("radius") or size / 2.0),
                "height": float(prop.get("height") or size)}  # fmt: skip
    if key in PROP_BALL_KEYS:
        radius = float(prop.get("radius") or size / 2.0)
        return {**base, "type": "rock", "radius": radius, "height": 2.0 * radius}
    if key in PROP_HOOP_KEYS:
        radius = float(prop.get("radius") or size)
        return {**base, "type": "hoop", "radius": radius,
                "tube": float(prop.get("tube") or prop.get("height") or 0.25 * radius)}  # fmt: skip
    if key in PROP_CAR_KEYS:
        if isinstance(raw_size, (list, tuple)) and len(raw_size) >= 2:
            size_lw = [float(raw_size[0]), float(raw_size[1])]
        else:
            size_lw = [float(prop.get("length") or 1.8), float(prop.get("width") or 0.72)]
        return {**base, "type": "model_instance", "builder": "make_car",
                "size": prop.get("size_lw") or size_lw}  # fmt: skip
    return {**base, "type": "box", "size": [size, size], "height": size,
            "label": f"{base['label']} (unknown proc key -> box)"}  # fmt: skip


def normalise_kit_item(item: dict[str, Any]) -> dict[str, Any]:
    """Registry spellings (``along: long_rails``, ``at``, ``anchor``) -> cue-kind keys."""
    out = dict(item)
    along = out.get("along")
    if isinstance(along, str):
        out.pop("along")
        token = along.replace("_rails", "").replace("_rail", "")
        out.setdefault("sides", token)
    anchor = out.pop("anchor", None)
    if anchor and "side" not in out and "corner" not in out and "sides" not in out:
        placement = anchor_placement(str(anchor))
        if placement is None:
            out["side"] = "top"
        elif placement[0] == "corners":
            out["corner"] = "all"
        else:
            out[placement[0]] = placement[1]
    return out


def anchor_placement(anchor: str) -> tuple[str, str] | None:
    """``("corner" | "side" | "corners", value)`` for a registry anchor, None when unknown.

    Registry spellings: ``head_rail`` / ``bottom_rail`` (a side of the board), ``top_margin``
    / ``right_margin`` (a side of the surround), ``corners`` (all four), a corner name, or a
    word carrying one of those tokens (``brick_bin`` is unknown and lands on ``top``).
    """
    token = str(anchor or "").lower().strip()
    if token in ("corners", "all_corners", "all"):
        return "corners", "all"
    if token in ck._CORNER_SIGNS:
        return "corner", token
    if token in ANCHOR_SIDES:
        return "side", ANCHOR_SIDES[token]
    for suffix in ("_margin", "_rail", "_edge", "_side"):
        if token.endswith(suffix) and token[: -len(suffix)] in ANCHOR_SIDES:
            return "side", ANCHOR_SIDES[token[: -len(suffix)]]
    for corner in ck._CORNER_SIGNS:
        if corner in token:
            return "corner", corner
    for side in ck.SIDES:
        if side in token.split("_"):
            return "side", side
    return None


def item_height(item: dict[str, Any]) -> float:
    """The standing height of an item (for the tall-prop rule)."""
    kind = str(item.get("type"))
    if kind == "model_instance":
        size = item.get("size") or [1.8, 0.72]
        return float(item.get("height") or ck.CAR_REFERENCE_HEIGHT * float(size[0])
                     / ck.CAR_REFERENCE_LENGTH)  # fmt: skip
    if kind == "rod":
        return 2.0 * float(item.get("radius") or 0.04)
    if kind == "hoop":
        return 2.0 * float(item.get("tube") or 0.25 * float(item.get("radius") or 0.4))
    if kind in ("stripe_marks", "ticks", "arc_marks"):
        return ck.PAINT_HEIGHT
    if kind == "pocket":
        return 2.0 * ck.POCKET_RIM_FRACTION * float(item.get("radius") or 0.3)
    if kind == "roller_bank":
        return 2.0 * float(item.get("radius") or 0.06)
    return float(item.get("height") or 0.1)


def layout_kit(
    items: list[dict[str, Any]],
    *,
    half_a: float,
    half_b: float,
    view: str,
    board: dict[str, Any] | None,
    reach: tuple[float, float],
    asset_index: dict[str, Any] | None,
    m_per_unit: float,
    answers: list[list[int]],
    light_ab: tuple[float, float] = (0.0, 0.0),
    sun_enabled: bool = False,
    surface_class: str | None = None,
) -> tuple[list[PlacedItem], list[dict[str, Any]]]:
    """Decide where every frame-kit item and prop stands (SPEC section 3.2 row 0).

    ``on: board`` items stand on the rim at ``n0 = 0``: successive edge strips stack outward
    from the play edge (the first ``CUE_GAP`` out, each next one flush with the previous), a
    closed ring reaches exactly to its own outer edge, and point items (pockets, plates, rods)
    stand on the tallest band. ``on: surround`` items keep the v1 placement beyond the board
    at ``n0 = -board.height`` (or beyond the play area + clearance without a board). Side views
    take only ``floor`` items (or items listing ``side`` in ``views``) on the floor slab's side
    margins. Drop rules and the R3 colour rules are applied here, in code.

    Returns:
        ``(placed, dropped)``.
    """
    placed: list[PlacedItem] = []
    dropped: list[dict[str, Any]] = []
    rim = float(board.get("rim") or 0.0) if board else 0.0
    board_height = float(board.get("height") or 0.0) if board else 0.0
    band_outer = {s: 0.0 for s in ck.SIDES}  # outer edge of the last on-board strip per side
    band_inner = {s: 0.0 for s in ck.SIDES}  # inner edge of that strip (for its mid line)
    band_top = 0.0
    down_sun = ck.down_sun_sides(light_ab) if sun_enabled else list(ck.SIDES)
    for index, raw in enumerate(items):
        item = normalise_kit_item(raw)
        label = str(item.pop("label", None) or f"{item.get('type')}#{index}")
        views = item.pop("views", None)
        if views and view not in views and not (view == "top_down" and "oblique_low" in views):
            dropped.append({"label": label, "reason": f"not for view {view}"})
            continue
        reason = drop_reason(item.pop("drop_rule", None), answers)
        if reason:
            dropped.append({"label": label, "reason": reason})
            continue
        when = item.pop("when_surface", None)
        if when and surface_class and str(when) != surface_class:
            dropped.append({"label": label, "reason": f"only for surface class {when}"})
            continue
        on = str(item.pop("on", None) or "surround")
        if on == "ground":
            on = "surround"  # the open-ground spelling: beyond the play area, no board
        material = resolve_kit_material(item, asset_index, m_per_unit)
        if item.get("emissive"):
            material["emissive"] = True
        notes: list[str] = []
        if material["pbr"] is None:
            rgb, desaturated = pr.cue_colour(material["base_rgb"], answers)
            if desaturated:
                notes.append("desaturated off an answer hue")
            rgb, capped = cap_saturation(rgb, KIT_SATURATION_MAX)
            if capped:
                notes.append(f"saturation capped at {KIT_SATURATION_MAX:g}")
            material["base_rgb"] = material["expected_rgb"] = rgb
        gaps = list(item.pop("gaps", None) or [])
        height = item_height(item)
        tall = height > TALL_PROP_HEIGHT
        if view == "side":
            if on != "floor" and not (views and "side" in views):
                dropped.append({"label": label, "reason": "side view: identity on the floor only"})
                continue
            placed.append(PlacedItem(item, "floor", (half_a, half_b), reach, 0.0, material, label,
                                     notes=notes, tall=tall))  # fmt: skip
            continue
        if on == "floor":
            dropped.append({"label": label, "reason": "floor items belong to side views"})
            continue
        if on == "board" and board:
            kind = str(item.get("type"))
            sides = ck.sides_of(item.get("sides", item.get("side")), half_a, half_b)
            if kind in ("edge_strip", "slab"):
                width = float(item.get("width") or 0.3)
                start = max(band_outer[s] for s in sides)
                shift = max(0.0, start - ck.CUE_GAP)
                outer = shift + ck.CUE_GAP + width
                if outer > rim + 1e-9:
                    dropped.append(
                        {"label": label, "reason": f"band to {outer:.3f} exceeds rim {rim}"}
                    )
                    continue
                for s in sides:
                    band_outer[s], band_inner[s] = outer, shift + ck.CUE_GAP
                band_top = max(band_top, height)
                inner = (half_a + shift, half_b + shift)
                placed.append(PlacedItem(item, "board", inner, inner, 0.0, material, label,
                                         gaps=gaps, notes=notes, tall=tall))  # fmt: skip
                continue
            n0 = band_top
            band_sides = [s for s in sides if band_outer[s] > 0.0] or [
                s for s in ck.SIDES if band_outer[s] > 0.0
            ]
            band_mid = (
                max((band_inner[s] + band_outer[s]) / 2.0 for s in band_sides)
                if band_sides
                else None
            )
            if kind == "channel" and item.get("length") is None and band_sides:
                # SPEC section 3.2: a channel on a rail is a gap cut in it (air-hockey goals):
                # the registry's ``width`` is the gap's run along the side, the trough spans
                # the rail band, and the strips already laid on those sides get the gap.
                gap_len = float(item.get("width") or 0.9)
                item["length"] = gap_len
                item["width"] = max(band_outer[s] for s in band_sides) - ck.CUE_GAP
                for prior in placed:
                    prior_sides = ck.sides_of(
                        prior.item.get("sides", prior.item.get("side")), half_a, half_b
                    )
                    if (
                        prior.on == "board"
                        and prior.item.get("type") in ("edge_strip", "slab")
                        and set(sides) & set(prior_sides)
                    ):
                        prior.gaps.append({"sides": ",".join(sides), "length": gap_len})
                n0 = 0.0
                notes.append(f"gap {gap_len:g} cut into the rail on {sides}")
            elif kind not in ("pocket",) and item.get("offset") is None and band_mid is not None:
                # Point items and rods on the rim stand on the outermost band's mid line (the
                # sight diamonds and the cue lie on the rail, an LED strip on the rail top).
                item["offset"] = band_mid if kind == "rod" else max(band_mid - ck.CUE_GAP, 0.0)
                notes.append(f"placed on the rim band mid line at {band_mid:.3f}")
            notes.append(f"stands on the rim band at n0 {n0:.3f}")
            outer_reach = (half_a + rim, half_b + rim)
            placed.append(
                PlacedItem(item, "board", (half_a, half_b), outer_reach, n0, material, label,
                           gaps=gaps, notes=notes, tall=tall)
            )  # fmt: skip
            continue
        if board:
            inner = (half_a + rim, half_b + rim)
            n0 = -board_height
        else:
            inner = (half_a + 0.3, half_b + 0.3)  # blender_engine.WORLD_CUE_CLEARANCE
            n0 = 0.0
        if tall and sun_enabled:
            # SPEC section 3.1: tall props stand only down-sun and >= 1.0 out.
            key = "sides" if "sides" in item else "side"
            sides = ck.sides_of(item.get(key), half_a, half_b) if item.get(key) else []
            moved = [s if s in down_sun else ck.opposite_side(s) for s in sides]
            moved = [s for s in moved if s in down_sun] or down_sun[:1]
            if sides and moved != sides:
                notes.append(f"moved down-sun: {sides} -> {moved}")
                item[key] = ",".join(moved)
            if float(item.get("offset") or 0.0) < TALL_PROP_CLEARANCE:
                item["offset"] = TALL_PROP_CLEARANCE
                notes.append(f"offset raised to {TALL_PROP_CLEARANCE} (tall prop)")
        placed.append(PlacedItem(item, "surround", inner, reach, n0, material, label, gaps=gaps,
                                 notes=notes, tall=tall))  # fmt: skip
    return placed, dropped


def wear_kind(spec: str) -> str | None:
    """The wear decal kind named by a registry wear string (``chalk_smudge:head_rail``)."""
    head = spec.split(":", 1)[0]
    for token, kind in WEAR_KINDS.items():
        if token in head:
            return kind
    return None


def wear_items(
    wear: list[str],
    *,
    board: dict[str, Any] | None,
    surface_rgb: list[int],
    surround_rgb: list[int] | None,
    rim_rgb: list[int] | None,
) -> list[dict[str, Any]]:
    """Registry wear strings -> cue items (thin decals outside the play area).

    Each decal takes the colour of what it lies on, moved ``WEAR_DELTA_L`` in L* toward the
    opposite tone (lighter on a dark base) and neutral for stains/cracks/arcs, so it reads as
    use rather than as a mark: SPEC section 3.1 puts identity in wear and relief at the edge,
    never inside the play area.
    """
    out: list[dict[str, Any]] = []
    for spec in wear:
        kind = wear_kind(spec)
        if kind is None:
            continue
        head, anchor = (spec.split(":", 1) + [""])[:2]
        tokens = [t for t in re.split(r"[,+|]", anchor) if t]
        placements = [anchor_placement(t) for t in tokens]
        sides = [p[1] for p in placements if p and p[0] == "side"]
        corners = [p[1] for p in placements if p and p[0] == "corner"]
        on_board = bool(board) and (
            not tokens
            or any(w in anchor for w in WEAR_BOARD_WORDS)
            or head.startswith("rail")
            or bool(sides and not any(w in anchor for w in WEAR_SURROUND_WORDS))
        )
        if any(w in anchor for w in WEAR_SURROUND_WORDS):
            on_board = False
        on = "board" if on_board else "surround"
        base = (rim_rgb or surface_rgb) if on == "board" else (surround_rgb or surface_rgb)
        l_star = lightness_of(base)
        target = l_star + WEAR_DELTA_L if l_star < 50.0 else l_star - WEAR_DELTA_L
        if kind in ("stain", "crack", "scuff_arcs"):
            rgb = neutral_rgb_for_l(target)
        else:
            rgb, _ = scale_rgb_to_l(base, target)
        item: dict[str, Any] = {"type": kind, "rgb": rgb, "on": on, "label": spec,
                                "roughness": 0.7, "variation": WEAR_VARIATION}  # fmt: skip
        if corners:
            item["corner"] = ",".join(corners)
        elif sides:
            item["sides"] = ",".join(sides)
            item["side"] = sides[0]
        elif kind == "edge_wear":
            item["sides"] = "all"
        else:
            item["side"] = "top"
        out.append(item)
    return out


def wear_skipped(wear: list[str]) -> list[str]:
    """Registry wear strings no decal kind covers (reported, never built)."""
    return [spec for spec in wear if wear_kind(spec) is None]


# --------------------------------------------------------------------------------------------
# The v2 plan resolution
# --------------------------------------------------------------------------------------------


@dataclass
class EnvironmentPlan:
    """Everything the engine needs from the registry for one v2 plan."""

    env: Environment
    surface_class: str
    surface_fallback: str | None
    surface: SurfaceResolution
    backdrop: SurfaceResolution | None
    camera_mode: str
    view: str
    coverage: float
    board: dict[str, Any] | None
    surround: dict[str, Any] | None
    kit_items: list[dict[str, Any]]
    wear: list[str]
    lighting: dict[str, Any]
    hdri: dict[str, Any]
    sun: dict[str, Any]
    answers: list[list[int]]
    colour_answer: bool
    notes: list[str] = field(default_factory=list)

    @property
    def m_per_unit(self) -> float:
        """Nominal metres per world unit (anchor-less stagings, D6)."""
        return self.env.scale_m_per_unit

    def to_dict(self) -> dict[str, Any]:
        """Record for ``render.json.environment``."""
        return {
            "id": self.env.id,
            "registry_sha256": self.env.sha256,
            "surface_class": self.surface_class,
            "surface_fallback": self.surface_fallback,
            "surface": self.surface.to_spec(),
            "backdrop": self.backdrop.to_spec() if self.backdrop else None,
            "camera_mode": self.camera_mode,
            "coverage": self.coverage,
            "board": self.board,
            "surround": self.surround,
            "m_per_unit_nominal": self.m_per_unit,
            "lighting": self.lighting,
            "hdri_selection": {k: v for k, v in self.hdri.items() if k != "entry"},
            "sun": self.sun,
            "colour_answer": self.colour_answer,
            "notes": self.notes,
        }


def environment_variant(env: Environment, variant: str) -> Environment:
    """The registry entry with one of its ``variants`` applied (kitchen_counter/baking_tray).

    A variant overrides surface classes by name and replaces ``frame_kit`` / ``props`` /
    ``wear`` wholesale when it lists them.
    """
    variants = env.raw.get("variants") or {}
    if variant not in variants:
        raise KeyError(f"environment {env.id} has no variant {variant!r}; {sorted(variants)}")
    raw = json.loads(json.dumps(env.raw))
    spec = variants[variant]
    for name, surface in (spec.get("surface") or {}).items():
        raw.setdefault("surface", {})[name] = surface
    for key in ("frame_kit", "props", "wear", "board", "lighting"):
        if key in spec:
            raw[key] = spec[key]
    raw["variant"] = variant
    return Environment.from_dict(raw, env.path)


def choose_surface_class(
    env: Environment, requested: str | None, answers: list[list[int]]
) -> tuple:
    """The class to build, honouring ``auto`` and downgrading an unoffered class.

    ``auto`` takes the class farther in L* from the answers' mean lightness (the class holding
    more answer-mark contrast); an unoffered class falls back P -> D -> first offered and the
    fallback is recorded (SPEC section 4.2 ``surface_fallback``).
    """
    offered = [c for c in SURFACE_CLASSES if c in env.surface]
    if not offered:
        raise ValueError(f"environment {env.id} offers no surface class")
    wanted = str(requested or "auto")
    if wanted == "auto":
        mean_l = float(np.mean([lightness_of(rgb) for rgb in answers])) if answers else 50.0
        prefer = ["D", "P"] if mean_l >= 50.0 else ["P", "D"]
        for cls in prefer:
            if cls in offered:
                return cls, None
        return offered[0], None
    if wanted in offered:
        return wanted, None
    for cls in ("P", "D"):
        if cls in offered:
            return cls, "not_offered"
    return offered[0], "not_offered"


def resolve_plan_environment(
    plan: dict[str, Any],
    *,
    registry_root: Path | None = None,
    asset_index: dict[str, Any] | None = None,
    hdri_root: Path | None = None,
) -> EnvironmentPlan | None:
    """Resolve a plan's environment, or None for a v1 plan (no ``environment`` key).

    ``plan["environment"]`` is a registry id or a dict with ``id`` and optional overrides
    (``frame_kit``, ``props``, ``wear``, ``lighting`` -- the card's allowed ``lighting``
    override of ``hdri_hint``/``time``). ``plan["surface_class"]`` selects D/P/C/auto.
    """
    ref = plan.get("environment")
    if not ref:
        return None
    overrides: dict[str, Any] = {}
    if isinstance(ref, dict):
        overrides = dict(ref)
        ref = overrides.pop("id", None) or overrides.pop("environment", None)
        if not ref:
            raise ValueError("plan.environment is a dict without an id")
    env = load_environment(str(ref), registry_root)
    variant = overrides.pop("variant", None)
    if variant:
        env = environment_variant(env, str(variant))
    answers = answer_colours(plan)
    colour_answer = any(pr.hsv(rgb)[1] >= pr.MARK_CHROMATIC_S for rgb in answers) or any(
        b.get("colour_rule") == "keep_exact" and b.get("answer_bearing")
        for b in plan.get("bindings") or []
    )
    cls, fallback = choose_surface_class(env, plan.get("surface_class"), answers)
    if plan.get("surface_fallback") and fallback is None:
        fallback = str(plan["surface_fallback"])
    surface = resolve_surface(env, cls, asset_index)
    camera = plan.get("camera") or {}
    camera_mode = str(camera.get("mode") or plan.get("view") or "top_down")
    view = "side" if camera_mode == "side" or plan.get("view") == "side" else "top_down"
    notes: list[str] = []
    if camera_mode not in env.views:
        notes.append(f"camera {camera_mode} not listed in {env.id}.views {env.views}")
    coverage = float(camera.get("coverage") or env.coverage_for(camera_mode))
    board = None
    surround = None
    # The compiler's environment block may switch the board off (side views) or restate its
    # numbers; the registry supplies everything it leaves out.
    board_spec = {**env.board, **(overrides.get("board") or {})}
    if board_spec.get("enabled") and view == "top_down" and coverage < 1.0:
        board = {
            "enabled": True,
            "height": float(board_spec.get("height") or 0.12),
            "rim": float(board_spec.get("rim") or 0.25),
        }
        surround = resolve_kit_material(
            {"pbr": board_spec.get("surround_pbr"), "rgb": board_spec.get("surround_rgb"),
             "value_target_l": board_spec.get("surround_value_target_l")},
            asset_index, env.scale_m_per_unit,
        )  # fmt: skip
        surround["board"] = True
    plan_ground = plan.get("ground") or {}
    if plan_ground.get("expected_rgb"):
        delta = abs(lightness_of(plan_ground["expected_rgb"]) - lightness_of(surface.expected_rgb))
        if delta > FLAT_L_TOLERANCE:
            notes.append(
                f"plan.ground expected L* differs from the registry resolution by {delta:.1f}; "
                "the engine builds the registry surface"
            )
    backdrop = resolve_backdrop(env, surface, asset_index) if view == "side" else None
    lighting = {**env.lighting, **(overrides.get("lighting") or {})}
    class_spec = env.surface[cls]
    if class_spec.sun is not None:
        lighting["sun"] = bool(class_spec.sun)
    extra_hints = list(class_spec.hdri_hints or [])
    card_hint = (overrides.get("lighting") or {}).get("hdri_hint")
    if card_hint:
        extra_hints.insert(0, str(card_hint))
    hdri = select_hdri(lighting, asset_index, colour_answer=colour_answer, hdri_root=hdri_root,
                       extra_hints=extra_hints)  # fmt: skip
    sun = sun_spec(lighting, hdri.get("entry"))
    kit_items = []
    for raw_item in overrides.get("frame_kit") or env.frame_kit:
        item = dict(raw_item)
        by_class = item.pop("rgb_by_class", None)
        if isinstance(by_class, dict) and "rgb" not in item:
            # Frame-kit paint takes the opposite class to the surface (pale lines on D, dark
            # on P): the registry writes both and the built class picks.
            item["rgb"] = by_class.get(cls) or next(iter(by_class.values()))
        kit_items.append(item)
    for prop in overrides.get("props") or env.props:
        item = prop_to_item(prop)
        if item is not None:
            kit_items.append(item)
    return EnvironmentPlan(
        env=env,
        surface_class=cls,
        surface_fallback=fallback,
        surface=surface,
        backdrop=backdrop,
        camera_mode=camera_mode,
        view=view,
        coverage=coverage,
        board=board,
        surround=surround,
        kit_items=kit_items,
        wear=list(overrides.get("wear") or env.wear),
        lighting=lighting,
        hdri=hdri,
        sun=sun,
        answers=answers,
        colour_answer=colour_answer,
        notes=notes,
    )


# --------------------------------------------------------------------------------------------
# render.json objects[]
# --------------------------------------------------------------------------------------------


def object_records(plan: dict[str, Any], runtimes: list[Any]) -> list[dict[str, Any]]:
    """``render.json.objects[]`` (SPEC section 4): one record per built layer.

    ``archetype`` keeps the runtime's builder name (a v1 name, ``proc:<key>`` or
    ``model:<id>``); ``object``/``kind``/``features`` come from the plan binding when the
    compiler wrote them. ``anchor_mode`` follows D3: ``base`` for a ``model:`` build, else
    ``centroid`` (v1 ray compensation).
    """
    bindings = {str(b.get("layer")): b for b in plan.get("bindings") or []}
    out = []
    for runtime in runtimes:
        binding = bindings.get(runtime.layer.id, {})
        requested = str(runtime.spec.requested_archetype or "")
        anchor = "base" if requested.startswith("model:") else "centroid"
        out.append(
            {
                "layer": runtime.layer.id,
                "pass_index": runtime.spec.pass_index,
                "element": runtime.spec.element,
                "object": binding.get("object"),
                "kind": binding.get("kind"),
                "archetype": runtime.archetype.name,
                "requested_archetype": requested or None,
                "build_kind": "model"
                if requested.startswith("model:")
                else ("proc" if requested.startswith("proc:") else "v1"),
                "features": list(binding.get("features") or []),
                "carrier": binding.get("carrier"),
                "anchor_mode": anchor,
                "mode": runtime.mode,
                "height_world": round(float(runtime.depth), 6),
                "base_n": round(float(runtime.base), 6),
                "primaries": [o.name for o in runtime.primaries()],
                "carrier_parts": [p.obj.name for p in runtime.parts if p.role != "primary"],
                "part_roles": {p.obj.name: p.role for p in runtime.parts},
            }
        )
    return out
