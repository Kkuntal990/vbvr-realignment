#!/usr/bin/env python3
"""Schema and cross-reference checks for real-v2 environment registries.

One file per environment under ``configs/bench500/environments/<id>.json`` (SPEC real-v2 §3.1,
schema ``bench500-environment/v1``). The registry replaces the v1 card's free-text ``world`` /
``setting`` / ``ground`` / ``dressing`` and the noun-keyed ``world_cue``, so every rule the
environment catalogue measured is enforced here rather than by prose. FAILURES (non-zero exit):

* JSON parses; ``schema``; ``id`` equals the file stem; ``scale.frame_m`` is an ordered positive
  range that contains the nominal frame ``8.2 x m_per_unit_nominal`` (play area at coverage
  0.82); ``views`` and per-view ``coverage``.
* ``surface``: numeric ``value_target_l`` (never a word); **D** = L* <= 20, **P** = L* >= 85,
  both chroma <= 6; **C** only where the catalogue names one (billiards) with ``chroma_max``
  recorded; a named PBR set exists in the asset index, carries no ``stripes`` / ``fine_noise``
  render-scale hazard and is within one stop (tint gain 0.5-2x) of its target, else a flat
  colour with ``variation`` <= 0.05 whose sRGB actually has the target L*; roughness >= 0.35.
* ``board``: an enabled board has a height, an indexed ``surround_pbr`` and a ``rim`` at least
  as wide as the on-board edge strips it carries; ``on: board`` items need a board.
* side-capable environments carry a ``backdrop`` obeying the same class rules (R5: the
  backdrop is the play surface the gates sample).
* ``frame_kit`` items use an engine cue kind (v1 ``cue_primitives`` plus the eight new kinds),
  one of ``rgb`` / ``pbr``, and stay at <= 25 % saturation (R3); ``props`` name ``proc:<key>``
  from the procedural catalogue (or ``model:<id>``), and a chromatic prop carries a
  ``drop_rule``; tall props under a sun stand >= 1.0 out.
* ``lighting``: hints are indexed HDRI stems; key 4500-6000 K at >= 60 deg; a sun needs an
  outdoor map and >= 50 deg; a warm map (index tag ``warm``) only with ``warm_ok``.
* ``structure_bindings`` keys are shape-class unions and values are ``structure`` objects in
  the object registry; ``object_classes`` exist there; ``mechanisms`` non-empty.

WARNINGS (exit 0 unless ``--strict``): play-area roughness under 0.45 (R5), asymmetric
env/object pairings, a PBR frame-kit item over 25 % saturation without a drop rule.

Example:
    .venv/bin/python scripts/bench500/validate_environments.py configs/bench500/environments
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from validate_cards import CAMERAS, SHAPE_CLASSES, is_rgb, split_shape_classes

logger = logging.getLogger(__name__)

ENV_SCHEMA = "bench500-environment/v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENVIRONMENTS = REPO_ROOT / "configs" / "bench500" / "environments"
DEFAULT_OBJECTS = REPO_ROOT / "configs" / "bench500" / "objects"
DEFAULT_INDEX = REPO_ROOT / "configs" / "bench500" / "asset_index.json"

SURFACE_CLASSES: frozenset[str] = frozenset({"D", "P", "C"})
# D4: a chromatic surface exists only where the registry names one; the pilot names billiards.
C_ALLOWED: frozenset[str] = frozenset({"billiards_table"})
D_MAX_L = 20.0
P_MIN_L = 85.0
CLASS_CHROMA_MAX = 6.0
FLAT_L_TOLERANCE = 3.0
VARIATION_MAX = 0.05
TINT_GAIN = (0.5, 2.0)
ROUGHNESS_FLOOR = 0.35
ROUGHNESS_PLAY_AREA = 0.45
BANNED_GROUND_HAZARDS: frozenset[str] = frozenset({"stripes", "fine_noise"})
PLAY_UNITS = 8.2  # WORLD_SIDE 10 x coverage 0.82: the play area's width in world units
KEY_K_RANGE = (4500.0, 6000.0)
KEY_ELEVATION_MIN = 60.0
SUN_ELEVATION_MIN = 50.0
TALL_PROP_MIN_OUT = 1.0
FRAME_KIT_SATURATION_MAX = 0.25
TIMES: frozenset[str] = frozenset({"day", "evening", "night"})
V1_CUE_KINDS: frozenset[str] = frozenset(
    {"edge_strip", "slab", "stripe_marks", "plate", "cup", "rock", "box", "rod"}
)
NEW_CUE_KINDS: frozenset[str] = frozenset(
    {"ticks", "pocket", "channel", "arc_marks", "cone", "roller_bank", "lathe", "model_instance"}
)
FRAME_KIT_TYPES = V1_CUE_KINDS | NEW_CUE_KINDS
ON_VALUES: frozenset[str] = frozenset({"board", "surround", "ground"})
SIDES: frozenset[str] = frozenset({"top", "bottom", "left", "right"})
CORNERS: frozenset[str] = frozenset({"top_left", "top_right", "bottom_left", "bottom_right"})
STRIPE_STYLES: frozenset[str] = frozenset({"line", "dashes", "hazard", "tiles"})
BACKDROP_CLASSES: frozenset[str] = frozenset({"same_as_surface", "flat", "pbr"})
# SPEC §1 procedural catalogue: every ``proc:<key>`` a prop may name (plus any object key).
PROC_CATALOGUE: frozenset[str] = frozenset(
    {
        "billiard_ball", "bowling_ball", "plain_ball", "tennis_ball", "hockey_puck",
        "poker_chip", "checker", "bottle_cap", "coin_metal", "saucer_cone", "traffic_cone",
        "plate", "coaster", "lid", "mug", "bottle_hdpe", "can_labelled", "lego_brick",
        "domino_tile", "die", "wood_block", "cube", "cardboard_box", "crate_top", "book",
        "floor_tile", "rubber_mat", "card", "post_it", "wedge", "hex_nut", "washer", "o_ring",
        "hoop", "ring_toss", "gasket", "tyre", "rope", "hose", "cable", "rod", "dowel", "kerb",
        "road_sign", "chess_piece", "candle", "peg", "bollard", "fruit_lathe", "toy_car",
        "coin_stack", "chip_stack", "robot_vacuum", "wooden_block_kit", "foam_cutout_kit",
        "cookie_kit", "sign_blank_kit", "gobo_light_kit", "paver_kit", "magnet_sticker_kit",
        "cushion_kit", "led_ring", "led_dot", "light_pool", "led_sign",
    }
)  # fmt: skip
MODEL_RE = re.compile(r"^(proc|model):([a-z0-9][a-z0-9_]*)$")
DROP_RULE_RE = re.compile(r"^answer_hue_within_deg:\[\s*-?\d+(\.\d+)?\s*,\s*\d+(\.\d+)?\s*\]$")
WEAR_RE = re.compile(r"^[a-z0-9_]+(:[a-z0-9_,]+)?$")
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
LIGHTING_KEYS: frozenset[str] = frozenset(
    {
        "hdri_hints", "key_k", "key_elevation_min", "sun", "time", "warm_ok",
        "sun_elevation_min", "tall_props_down_sun", "tall_props_min_out",
    }
)  # fmt: skip


@dataclass
class EnvReport:
    """Validation result for one environment registry.

    Attributes:
        path: Registry file.
        env_id: Environment id read from the file (or the stem).
        failures: Contract violations; any one makes the registry invalid.
        warnings: Quality issues the compiler still accepts.
    """

    path: str
    env_id: str
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when the registry has no failures."""
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {**asdict(self), "ok": self.ok}


@dataclass
class AssetIndex:
    """The parts of ``asset_index.json`` the registry checks read.

    Attributes:
        pbr: PBR set name -> index entry.
        hdri: HDRI stem -> index entry.
    """

    pbr: dict[str, dict[str, Any]]
    hdri: dict[str, dict[str, Any]]


def is_number(value: Any) -> bool:
    """True for an int or float that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def srgb_to_linear(channel: float) -> float:
    """One sRGB channel (0-255) to linear reflectance."""
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance_y(rgb: list[float]) -> float:
    """Relative luminance Y (D65) of an sRGB triple."""
    r, g, b = (srgb_to_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def lab_of(rgb: list[float]) -> tuple[float, float, float]:
    """CIE L*, a*, b* of an sRGB triple (D65)."""
    r, g, b = (srgb_to_linear(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    return 116.0 * f(y) - 16.0, 500.0 * (f(x) - f(y)), 200.0 * (f(y) - f(z))


def y_of_l(lightness: float) -> float:
    """Relative luminance of a CIE L* value."""
    fy = (lightness + 16.0) / 116.0
    return fy**3 if fy**3 > 0.008856 else (fy - 16.0 / 116.0) / 7.787


def hsv_saturation(rgb: list[float]) -> float:
    """HSV saturation of an sRGB triple."""
    high, low = max(rgb), min(rgb)
    return 0.0 if high <= 0 else (high - low) / high


def load_asset_index(path: Path) -> AssetIndex:
    """Read the asset index into name-keyed maps.

    Args:
        path: ``asset_index.json``.

    Returns:
        The index; empty maps when the file is missing or unreadable (every reference then
        fails as unknown, which is the honest outcome).
    """
    try:
        document = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        logger.warning("asset index unreadable at %s: %s", path, error)
        return AssetIndex({}, {})
    pbr = {p["name"]: p for p in document.get("pbr", []) if isinstance(p, dict)}
    hdri = {h["stem"]: h for h in document.get("hdri", []) if isinstance(h, dict)}
    return AssetIndex(pbr, hdri)


def load_registry(directory: Path) -> dict[str, dict[str, Any]]:
    """Read every ``*.json`` under ``directory`` keyed by file stem (unreadable files skipped)."""
    registry: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return registry
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            document = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("skipping unreadable %s: %s", path, error)
            continue
        if isinstance(document, dict):
            registry[path.stem] = document
    return registry


def _check_surface_entry(
    cls: str, entry: Any, index: AssetIndex, env_id: str, where: str, report: EnvReport
) -> None:
    """Apply the class rules (SPEC §3.1) to one surface or backdrop entry."""
    fail, warn = report.failures.append, report.warnings.append
    if not isinstance(entry, dict):
        fail(f"{where} must be an object")
        return
    target = entry.get("value_target_l")
    if not is_number(target):
        fail(f"{where}.value_target_l {target!r} must be numeric, never a word")
        return
    if cls == "D" and target > D_MAX_L:
        fail(f"{where} is class D but value_target_l {target} > {D_MAX_L}")
    if cls == "P" and target < P_MIN_L:
        fail(f"{where} is class P but value_target_l {target} < {P_MIN_L}")
    if cls == "C":
        if env_id not in C_ALLOWED:
            fail(f"{where}: a C surface is only allowed for {sorted(C_ALLOWED)} (SPEC D4)")
        if not is_number(entry.get("chroma_max")):
            fail(f"{where}.chroma_max must be recorded for a C surface")
    roughness = entry.get("roughness")
    if not is_number(roughness) or not ROUGHNESS_FLOOR <= roughness <= 1.0:
        fail(f"{where}.roughness {roughness!r} must be in [{ROUGHNESS_FLOOR}, 1]")
    elif roughness < ROUGHNESS_PLAY_AREA:
        warn(f"{where}.roughness {roughness} < {ROUGHNESS_PLAY_AREA} inside the play area (R5)")
    pbr = entry.get("pbr")
    if pbr is not None:
        scan = index.pbr.get(pbr)
        if scan is None:
            fail(f"{where}.pbr {pbr!r} is not in the asset index")
            return
        hazards = set(scan.get("ground_hazards") or []) & BANNED_GROUND_HAZARDS
        if hazards:
            fail(f"{where}.pbr {pbr!r} carries render-scale hazards {sorted(hazards)} (R2)")
        albedo = scan.get("albedo_rgb")
        if is_rgb(albedo):
            lightness, a, b = lab_of(albedo)
            chroma = math.hypot(a, b)
            if cls in ("D", "P") and chroma > CLASS_CHROMA_MAX:
                fail(f"{where}.pbr {pbr!r} albedo chroma {chroma:.1f} > {CLASS_CHROMA_MAX}")
            gain = y_of_l(target) / max(y_of_l(lightness), 1e-6)
            if not TINT_GAIN[0] <= gain <= TINT_GAIN[1]:
                fail(
                    f"{where}.pbr {pbr!r} (L* {lightness:.1f}) needs a x{gain:.2f} gain to reach "
                    f"L* {target}: more than one stop, replace it with a flat colour + variation"
                )
        tile = entry.get("tile_m")
        if not is_number(tile) or tile <= 0:
            fail(f"{where}.tile_m {tile!r} must be a positive tile width in metres")
    else:
        rgb = entry.get("rgb")
        if not is_rgb(rgb):
            fail(f"{where} is flat (pbr null) but rgb {rgb!r} is not an sRGB triple")
        else:
            lightness, a, b = lab_of(rgb)
            chroma = math.hypot(a, b)
            if abs(lightness - target) > FLAT_L_TOLERANCE:
                fail(f"{where}.rgb {rgb} has L* {lightness:.1f}, target {target}")
            limit = entry.get("chroma_max") if cls == "C" else CLASS_CHROMA_MAX
            if is_number(limit) and chroma > limit:
                fail(f"{where}.rgb {rgb} chroma {chroma:.1f} > {limit}")
        variation = entry.get("variation")
        if variation is not None and (
            not is_number(variation) or not 0.0 <= variation <= VARIATION_MAX
        ):
            fail(f"{where}.variation {variation!r} must be in [0, {VARIATION_MAX}]")
        normal_from = entry.get("normal_from")
        if normal_from is not None and normal_from not in index.pbr:
            fail(f"{where}.normal_from {normal_from!r} is not in the asset index")
    override = entry.get("lighting_override")
    if override is not None:
        if not isinstance(override, dict) or not set(override) <= LIGHTING_KEYS:
            fail(f"{where}.lighting_override keys must be a subset of {sorted(LIGHTING_KEYS)}")
        else:
            for stem in override.get("hdri_hints") or []:
                if stem not in index.hdri:
                    fail(f"{where}.lighting_override names unknown HDRI {stem!r}")


def _check_surfaces(doc: dict[str, Any], index: AssetIndex, report: EnvReport) -> set[str]:
    """Validate ``surface``; return the classes it offers."""
    fail = report.failures.append
    surface = doc.get("surface")
    if not isinstance(surface, dict) or not set(surface) <= SURFACE_CLASSES:
        fail(f"surface must be an object keyed by {sorted(SURFACE_CLASSES)}")
        return set()
    offered = {cls for cls, entry in surface.items() if entry is not None}
    if not offered & {"D", "P"}:
        fail("surface must offer at least one of D / P")
    env_id = str(doc.get("id"))
    for cls in sorted(offered):
        _check_surface_entry(cls, surface[cls], index, env_id, f"surface.{cls}", report)
    return offered


def _check_board(doc: dict[str, Any], index: AssetIndex, report: EnvReport) -> bool:
    """Validate ``board`` against its on-board frame-kit items; return whether it is enabled."""
    fail = report.failures.append
    board = doc.get("board")
    if not isinstance(board, dict) or not isinstance(board.get("enabled"), bool):
        fail("board must be an object with a boolean 'enabled'")
        return False
    for name in ("height", "rim"):
        if not is_number(board.get(name)) or board.get(name) < 0:
            fail(f"board.{name} must be a number >= 0")
    enabled = board["enabled"]
    surround = board.get("surround_pbr")
    if enabled:
        if not is_number(board.get("height")) or board.get("height") <= 0:
            fail("an enabled board needs a positive height")
        if surround not in index.pbr:
            fail(f"board.surround_pbr {surround!r} is not in the asset index")
    elif surround is not None:
        fail("board.surround_pbr must be null when the board is disabled")
    return enabled


def _check_item(
    item: Any,
    where: str,
    board_enabled: bool,
    offered: set[str],
    index: AssetIndex,
    report: EnvReport,
) -> None:
    """Validate one ``frame_kit`` entry."""
    fail, warn = report.failures.append, report.warnings.append
    if not isinstance(item, dict):
        fail(f"{where} is not an object")
        return
    kind = item.get("type")
    if kind not in FRAME_KIT_TYPES:
        fail(f"{where}.type {kind!r} not in the cue vocabulary {sorted(FRAME_KIT_TYPES)}")
    on = item.get("on")
    if on not in ON_VALUES:
        fail(f"{where}.on {on!r} not in {sorted(ON_VALUES)}")
    elif on == "board" and not board_enabled:
        fail(f"{where} is 'on: board' but the environment has no board")
    elif on == "surround" and not board_enabled:
        fail(f"{where} is 'on: surround' but the environment has no board (use 'ground')")
    has_rgb, has_pbr = "rgb" in item, "pbr" in item
    if has_rgb == has_pbr:
        fail(f"{where} must carry exactly one of rgb / pbr")
    if has_rgb:
        if not is_rgb(item["rgb"]):
            fail(f"{where}.rgb {item['rgb']!r} is not an sRGB triple")
        elif hsv_saturation(item["rgb"]) > FRAME_KIT_SATURATION_MAX and "drop_rule" not in item:
            fail(
                f"{where}.rgb saturation {hsv_saturation(item['rgb']):.2f} > "
                f"{FRAME_KIT_SATURATION_MAX} without a drop_rule (R3: frame-kit colours "
                "<= 25 % saturation, or desaturated / dropped near an answer hue)"
            )
    if has_pbr:
        scan = index.pbr.get(item["pbr"])
        if scan is None:
            fail(f"{where}.pbr {item['pbr']!r} is not in the asset index")
        else:
            if not is_number(item.get("value_target_l")):
                fail(f"{where}.value_target_l must be numeric when a pbr set is named")
            if (
                is_number(scan.get("saturation"))
                and scan["saturation"] > FRAME_KIT_SATURATION_MAX
                and "drop_rule" not in item
            ):
                warn(f"{where}.pbr {item['pbr']!r} exceeds 25 % saturation without a drop_rule")
    for name in ("width", "height", "radius", "length", "depth", "pitch", "offset", "count"):
        value = item.get(name)
        if value is not None and (not is_number(value) or value <= 0):
            fail(f"{where}.{name} {value!r} must be a positive number")
    for name in ("sides", "side"):
        value = item.get(name)
        if value is None or value == "all":
            continue
        parts = value.split(",") if isinstance(value, str) else value
        if not isinstance(parts, list) or any(str(p).strip() not in SIDES for p in parts):
            fail(f"{where}.{name} {value!r} must be 'all' or sides from {sorted(SIDES)}")
    if "corner" in item and item["corner"] not in CORNERS:
        fail(f"{where}.corner {item['corner']!r} not in {sorted(CORNERS)}")
    if kind == "stripe_marks" and item.get("style") not in STRIPE_STYLES:
        fail(f"{where}.style {item.get('style')!r} not in {sorted(STRIPE_STYLES)}")
    when = item.get("when_surface")
    if when is not None and when not in offered:
        fail(f"{where}.when_surface {when!r} is not a surface this environment offers")
    if "drop_rule" in item and not (
        isinstance(item["drop_rule"], str) and DROP_RULE_RE.fullmatch(item["drop_rule"])
    ):
        fail(f"{where}.drop_rule {item.get('drop_rule')!r} must read answer_hue_within_deg:[h,tol]")


def _check_prop(
    prop: Any,
    where: str,
    board_enabled: bool,
    sun: bool,
    objects: dict[str, dict[str, Any]] | None,
    report: EnvReport,
) -> None:
    """Validate one ``props`` entry."""
    fail = report.failures.append
    if not isinstance(prop, dict):
        fail(f"{where} is not an object")
        return
    model = prop.get("model")
    match = MODEL_RE.fullmatch(model) if isinstance(model, str) else None
    if match is None:
        fail(f"{where}.model {model!r} must read proc:<key> or model:<asset_id>")
    elif match.group(1) == "proc":
        key = match.group(2)
        known = key in PROC_CATALOGUE or (objects is not None and key in objects)
        if not known:
            fail(f"{where}.model proc:{key} is neither in the SPEC §1 catalogue nor the registry")
    on = prop.get("on")
    if on not in ON_VALUES:
        fail(f"{where}.on {on!r} not in {sorted(ON_VALUES)}")
    elif on in ("board", "surround") and not board_enabled:
        fail(f"{where} is 'on: {on}' but the environment has no board")
    if not isinstance(prop.get("anchor"), str) or not prop.get("anchor"):
        fail(f"{where}.anchor must name a margin anchor")
    rgb = prop.get("rgb")
    if rgb is not None:
        if not is_rgb(rgb):
            fail(f"{where}.rgb {rgb!r} is not an sRGB triple")
        elif hsv_saturation(rgb) > FRAME_KIT_SATURATION_MAX and "drop_rule" not in prop:
            fail(
                f"{where} is chromatic (saturation {hsv_saturation(rgb):.2f}) without a "
                "drop_rule (R3: a prop near an answer hue is desaturated or dropped)"
            )
    if "drop_rule" in prop and not (
        isinstance(prop["drop_rule"], str) and DROP_RULE_RE.fullmatch(prop["drop_rule"])
    ):
        fail(f"{where}.drop_rule {prop.get('drop_rule')!r} must read answer_hue_within_deg:[h,tol]")
    if prop.get("tall") is True and sun:
        min_out = prop.get("min_out")
        if not is_number(min_out) or min_out < TALL_PROP_MIN_OUT:
            fail(
                f"{where} is tall under a sun but min_out {min_out!r} < {TALL_PROP_MIN_OUT} "
                "(SPEC §3.1: tall props down-sun and >= 1.0 out)"
            )
    for name in ("radius", "height", "length", "count", "min_out", "tube"):
        value = prop.get(name)
        if value is not None and (not is_number(value) or value <= 0):
            fail(f"{where}.{name} {value!r} must be a positive number")


def _check_lighting(doc: dict[str, Any], index: AssetIndex, report: EnvReport) -> bool:
    """Validate ``lighting``; return whether a sun is enabled."""
    fail = report.failures.append
    lighting = doc.get("lighting")
    if not isinstance(lighting, dict):
        fail("lighting must be an object")
        return False
    unknown = sorted(set(lighting) - LIGHTING_KEYS)
    if unknown:
        fail(f"lighting has unknown keys {unknown}")
    hints = lighting.get("hdri_hints")
    outdoor = False
    if not isinstance(hints, list) or not hints:
        fail("lighting.hdri_hints must be a non-empty list of HDRI stems")
    else:
        for stem in hints:
            entry = index.hdri.get(stem)
            if entry is None:
                fail(f"lighting.hdri_hints names {stem!r}, not an indexed HDRI stem")
                continue
            tags = set(entry.get("tags") or [])
            outdoor = outdoor or "outdoor" in tags
            if "warm" in tags and lighting.get("warm_ok") is not True:
                fail(
                    f"lighting.hdri_hints names the warm map {stem!r} without warm_ok "
                    "(SPEC §3.1: warm HDRIs only when warm_ok and no colour answer)"
                )
    key_k = lighting.get("key_k")
    if not is_number(key_k) or not KEY_K_RANGE[0] <= key_k <= KEY_K_RANGE[1]:
        fail(f"lighting.key_k {key_k!r} must be within {KEY_K_RANGE} K")
    elevation = lighting.get("key_elevation_min")
    if not is_number(elevation) or elevation < KEY_ELEVATION_MIN:
        fail(f"lighting.key_elevation_min {elevation!r} must be >= {KEY_ELEVATION_MIN} deg")
    sun = lighting.get("sun")
    if not isinstance(sun, bool):
        fail("lighting.sun must be a boolean")
        sun = False
    if sun:
        sun_elevation = lighting.get("sun_elevation_min")
        if not is_number(sun_elevation) or sun_elevation < SUN_ELEVATION_MIN:
            fail(f"lighting.sun_elevation_min {sun_elevation!r} must be >= {SUN_ELEVATION_MIN}")
        if lighting.get("tall_props_down_sun") is not True:
            fail("lighting.tall_props_down_sun must be true under a sun (SPEC §3.1)")
        if not outdoor:
            fail("lighting.sun is true but no hdri_hint is an outdoor map")
    if lighting.get("time") not in TIMES:
        fail(f"lighting.time {lighting.get('time')!r} not in {sorted(TIMES)}")
    if not isinstance(lighting.get("warm_ok"), bool):
        fail("lighting.warm_ok must be a boolean")
    return sun


def _check_bindings(
    doc: dict[str, Any], objects: dict[str, dict[str, Any]] | None, report: EnvReport
) -> None:
    fail, warn = report.failures.append, report.warnings.append
    bindings = doc.get("structure_bindings")
    if not isinstance(bindings, dict):
        fail("structure_bindings must be an object {shape classes: structure key | null}")
        return
    env_id = doc.get("id")
    for pattern, key in bindings.items():
        classes = split_shape_classes(pattern)
        if not classes or any(c not in SHAPE_CLASSES for c in classes):
            fail(f"structure_bindings key {pattern!r} is not a shape-class union")
        if key is None:
            continue
        if not isinstance(key, str) or not key:
            fail(f"structure_bindings[{pattern!r}] must be null or an object key")
            continue
        if objects is None:
            continue
        target = objects.get(key)
        if target is None:
            fail(f"structure_bindings[{pattern!r}] = {key!r} is not in the object registry")
        elif target.get("kind") != "structure":
            fail(f"structure_bindings[{pattern!r}] = {key!r} is kind {target.get('kind')!r}")
        elif env_id not in (target.get("envs") or []):
            warn(f"structure object {key!r} does not list {env_id!r} in envs")


def validate_environment(
    doc: Any,
    path: Path | None,
    index: AssetIndex,
    objects: dict[str, dict[str, Any]] | None = None,
) -> EnvReport:
    """Validate one parsed environment registry.

    Args:
        doc: Parsed JSON document.
        path: File it came from; its stem must equal the registry's id.
        index: Asset index (PBR sets and HDRI stems).
        objects: Object registry keyed by key, for structure / object_classes cross-references.

    Returns:
        The report.
    """
    stem = path.stem if path is not None else ""
    report = EnvReport(path=str(path) if path else "", env_id=stem)
    fail, warn = report.failures.append, report.warnings.append
    if not isinstance(doc, dict):
        fail("registry is not a JSON object")
        return report
    if doc.get("schema") != ENV_SCHEMA:
        fail(f"schema is {doc.get('schema')!r}, want {ENV_SCHEMA!r}")
    env_id = doc.get("id")
    if not isinstance(env_id, str) or not KEY_RE.fullmatch(env_id):
        fail(f"id {env_id!r} must be lowercase [a-z0-9_]")
    elif path is not None and stem != env_id:
        fail(f"id {env_id!r} does not match file name {path.name!r}")
    else:
        report.env_id = env_id

    scale = doc.get("scale")
    if not isinstance(scale, dict):
        fail("scale must be an object")
    else:
        m_per_unit = scale.get("m_per_unit_nominal")
        frame = scale.get("frame_m")
        if not is_number(m_per_unit) or m_per_unit <= 0:
            fail(f"scale.m_per_unit_nominal {m_per_unit!r} must be positive")
        if (
            not isinstance(frame, list)
            or len(frame) != 2
            or not all(is_number(v) for v in frame)
            or not 0 < frame[0] < frame[1]
        ):
            fail(f"scale.frame_m {frame!r} must be [lo, hi] with 0 < lo < hi")
        elif is_number(m_per_unit) and m_per_unit > 0:
            nominal = PLAY_UNITS * m_per_unit
            if not frame[0] <= nominal <= frame[1]:
                fail(
                    f"scale.frame_m {frame} does not contain the nominal frame "
                    f"{nominal:.2f} m (= {PLAY_UNITS} units x {m_per_unit})"
                )
            if frame[1] / frame[0] > 20:
                warn(f"scale.frame_m spans a x{frame[1] / frame[0]:.0f} range")

    views = doc.get("views")
    if not isinstance(views, list) or not views or any(v not in CAMERAS for v in views):
        fail(f"views {views!r} must be a non-empty subset of {sorted(CAMERAS)}")
        views = []
    coverage = doc.get("coverage")
    if not isinstance(coverage, dict) or set(coverage) != set(views):
        fail("coverage must carry exactly one entry per view")
    else:
        for view, value in coverage.items():
            if not is_number(value) or not 0.5 < value <= 1.0:
                fail(f"coverage.{view} {value!r} must be in (0.5, 1]")

    offered = _check_surfaces(doc, index, report)
    board_enabled = _check_board(doc, index, report)

    backdrop = doc.get("backdrop")
    if "side" in views:
        if not isinstance(backdrop, dict):
            fail("a side-capable environment must carry a backdrop (R5: it is the play surface)")
        else:
            cls = backdrop.get("class")
            if cls not in BACKDROP_CLASSES:
                fail(f"backdrop.class {cls!r} not in {sorted(BACKDROP_CLASSES)}")
            elif cls != "same_as_surface":
                for_class = backdrop.get("for_class")
                if for_class not in offered:
                    fail(f"backdrop.for_class {for_class!r} must be an offered surface class")
                else:
                    _check_surface_entry(
                        for_class, backdrop, index, str(env_id), "backdrop", report
                    )
            roughness = backdrop.get("roughness")
            if roughness is not None and (not is_number(roughness) or roughness < ROUGHNESS_FLOOR):
                fail(f"backdrop.roughness {roughness!r} must be >= {ROUGHNESS_FLOOR}")
    elif backdrop is not None:
        fail("backdrop must be null unless the environment offers a side view")

    _check_bindings(doc, objects, report)

    sun = _check_lighting(doc, index, report)

    frame_kit = doc.get("frame_kit")
    if not isinstance(frame_kit, list):
        fail("frame_kit must be a list")
        frame_kit = []
    for position, item in enumerate(frame_kit):
        _check_item(item, f"frame_kit[{position}]", board_enabled, offered, index, report)
    if board_enabled and isinstance(doc.get("board"), dict):
        rim = doc["board"].get("rim")
        widths: dict[str, float] = {s: 0.0 for s in SIDES}
        for item in frame_kit:
            if (
                isinstance(item, dict)
                and item.get("type") == "edge_strip"
                and item.get("on") == "board"
                and is_number(item.get("width"))
            ):
                sides = item.get("sides", "all")
                parts = list(SIDES) if sides in (None, "all") else str(sides).split(",")
                for side in parts:
                    widths[side.strip()] = widths.get(side.strip(), 0.0) + item["width"]
        needed = max(widths.values()) if widths else 0.0
        if is_number(rim) and rim + 1e-9 < needed:
            fail(
                f"board.rim {rim} is narrower than the on-board edge strips it carries "
                f"({needed:.2f}); rim replaces BOARD_RIM_FRACTION and must hold them"
            )

    props = doc.get("props")
    if not isinstance(props, list):
        fail("props must be a list")
        props = []
    for position, prop in enumerate(props):
        _check_prop(prop, f"props[{position}]", board_enabled, sun, objects, report)

    wear = doc.get("wear")
    if not isinstance(wear, list) or any(
        not isinstance(w, str) or not WEAR_RE.fullmatch(w) for w in wear
    ):
        fail("wear must be a list of 'name' or 'name:where' strings")

    classes = doc.get("object_classes")
    if not isinstance(classes, list) or not classes or any(not isinstance(c, str) for c in classes):
        fail("object_classes must be a non-empty list of object keys")
    elif objects is not None:
        for key in classes:
            target = objects.get(key)
            if target is None:
                fail(f"object_classes names {key!r}, not in the object registry")
            elif env_id not in (target.get("envs") or []):
                warn(f"object {key!r} does not list {env_id!r} in envs (asymmetric pairing)")

    mechanisms = doc.get("mechanisms")
    if not isinstance(mechanisms, list) or not mechanisms:
        fail("mechanisms must be a non-empty list")
    else:
        for position, mechanism in enumerate(mechanisms):
            if (
                not isinstance(mechanism, dict)
                or not isinstance(mechanism.get("name"), str)
                or not mechanism.get("name")
                or not isinstance(mechanism.get("motions"), list)
                or not mechanism.get("motions")
                or any(not isinstance(m, str) for m in mechanism["motions"])
            ):
                fail(f"mechanisms[{position}] must be {{name, motions: [..]}}")

    variants = doc.get("variants")
    if variants is not None:
        if not isinstance(variants, dict) or not variants:
            fail("variants must be a non-empty object when present")
        else:
            for name, variant in variants.items():
                where = f"variants.{name}"
                if not KEY_RE.fullmatch(str(name)) or not isinstance(variant, dict):
                    fail(f"{where} must be a lowercase key naming an object")
                    continue
                if not set(variant) <= {"surface", "frame_kit", "props", "note"}:
                    fail(f"{where} keys must be a subset of surface / frame_kit / props / note")
                for cls, entry in (variant.get("surface") or {}).items():
                    if cls not in offered:
                        fail(f"{where}.surface.{cls} overrides a class the base does not offer")
                    else:
                        _check_surface_entry(
                            cls, entry, index, str(env_id), f"{where}.surface.{cls}", report
                        )
                for position, item in enumerate(variant.get("frame_kit") or []):
                    _check_item(
                        item,
                        f"{where}.frame_kit[{position}]",
                        board_enabled,
                        offered,
                        index,
                        report,
                    )
                for position, prop in enumerate(variant.get("props") or []):
                    _check_prop(
                        prop, f"{where}.props[{position}]", board_enabled, sun, objects, report
                    )

    provenance = doc.get("provenance")
    if (
        not isinstance(provenance, dict)
        or provenance.get("pbr") != "asset_index"
        or not isinstance(provenance.get("models"), list)
    ):
        fail("provenance must be {pbr: 'asset_index', models: [..]}")
    return report


def load_and_validate(
    path: Path, index: AssetIndex, objects: dict[str, dict[str, Any]] | None = None
) -> tuple[Any, EnvReport]:
    """Read one registry file and validate it.

    Args:
        path: Registry JSON file.
        index: Asset index.
        objects: Object registry for cross-references.

    Returns:
        ``(document_or_None, report)``.
    """
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        report = EnvReport(path=str(path), env_id=path.stem)
        report.failures.append(f"unreadable: {error}")
        return None, report
    return doc, validate_environment(doc, path, index, objects)


def registry_paths(targets: list[Path]) -> list[Path]:
    """Expand directories into their ``*.json`` files, sorted."""
    paths: list[Path] = []
    for target in targets:
        if target.is_dir():
            paths.extend(sorted(p for p in target.glob("*.json") if not p.name.startswith(".")))
        else:
            paths.append(target)
    return paths


def validate_paths(
    paths: list[Path], index: AssetIndex, objects_dir: Path | None = None
) -> list[EnvReport]:
    """Validate registries against the asset index and (optionally) the object registry."""
    objects = load_registry(objects_dir) if objects_dir is not None else None
    return [load_and_validate(path, index, objects)[1] for path in paths]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("targets", nargs="+", type=Path, help="registry files or directories")
    parser.add_argument("--asset-index", type=Path, default=DEFAULT_INDEX, help="asset index")
    parser.add_argument(
        "--objects", type=Path, default=DEFAULT_OBJECTS, help="object registry directory"
    )
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="print the reports as JSON")
    parser.add_argument("--report", type=Path, default=None, help="also write reports here")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Validate registries and return the exit code.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Returns:
        0 when every registry passes, 1 on any failure (or warning under --strict), 2 when no
        registry was found.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    paths = registry_paths(args.targets)
    if not paths:
        logger.error("no registries found under %s", [str(t) for t in args.targets])
        return 2
    index = load_asset_index(args.asset_index)
    reports = validate_paths(paths, index, args.objects if args.objects.is_dir() else None)
    bad = 0
    for report in reports:
        failed = bool(report.failures) or (args.strict and bool(report.warnings))
        bad += failed
        if not args.json:
            status = "FAIL" if failed else "ok"
            print(
                f"{status:4s} {report.env_id or report.path}  "
                f"{len(report.failures)} failures, {len(report.warnings)} warnings"
            )
            for message in report.failures:
                print(f"     FAIL {message}")
            for message in report.warnings:
                print(f"     warn {message}")
    document = {
        "environments": len(reports),
        "failed": bad,
        "strict": args.strict,
        "reports": [r.to_dict() for r in reports],
    }
    if args.json:
        print(json.dumps(document, indent=2))
    else:
        print(f"{len(reports)} environments, {bad} failed")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(document, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
