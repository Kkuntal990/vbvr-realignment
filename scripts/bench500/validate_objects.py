#!/usr/bin/env python3
"""Schema and cross-reference checks for real-v2 object descriptors.

One file per object under ``configs/bench500/objects/<key>.json`` (SPEC real-v2 §2.1, schema
``bench500-object/v1``). A descriptor is what the v2 card binds and what the compiler, engine
and gates read instead of the v1 card's ``archetype`` / ``height_rule`` / ``material_hint``, so
every check here is one the compiler would otherwise trip over three stages later. FAILURES
(non-zero exit):

* JSON parses; ``schema``; ``key`` equals the file stem and is ``[a-z0-9_]``; ``kind`` in the
  PILOT vocabulary; ``build.kind`` is ``param`` (archetype in the v1 engine vocabulary) or
  ``model`` (asset id, blend, accepts, long axis, tintable, top/side fills).
* ``footprint``: the three cameras, each null or ``{class, iou, aspect}`` with classes from the
  state vocabulary; at least one camera usable.
* ``size_m`` ordered and positive, ``variability`` with ``values`` for ``discrete``;
  ``height_ratio`` zero for marks and lights and positive for solids.
* ``colour``: ``visible_fraction`` per usable camera; ``metallic`` 0 and roughness >= 0.35 on a
  colourable solid (SPEC §1 materials); hues and carrier vocabularies.
* ``dynamics`` obey the kind table (SPEC §4.2 ``blocked_dynamics``: solids never scale,
  recolour or overlap; flat items stack; marks are only drawn; lights and fluids are
  penetrable / merge; structures never move).
* ``measured``: a hand-written descriptor carries ``tool: null`` and may fill only fields listed
  in ``derived`` (closed forms); ``gate_version`` must equal the current gate when set; a
  ``model`` build must have been measured; anchor mode follows the build kind (SPEC D3).
* ``provenance``: ``generated`` is false (no generative image models, PILOT invariant); a
  ``model`` build carries a CC0 / CC-BY licence, a sha256 and attribution for CC-BY.
* kits: ``members`` exist, are not kits, share the kit's ``member_kind`` and each member's
  top-down footprint carries the class it is registered under; the PILOT-required member
  classes are all present.

WARNINGS (exit 0 unless ``--strict``): footprint IoU under the 0.60 dressing bar or, for a
solid / flat item, under the 0.80 answer-bearing bar at ``top_down``; a colourable region under
0.6 of the top-down silhouette (``keep_hue`` refused); a mark without a contrast carrier; an
environment in ``envs`` that is not in the environment registry, or an asymmetric pairing
between ``object.envs`` and ``environment.object_classes``.

Example:
    .venv/bin/python scripts/bench500/validate_objects.py configs/bench500/objects
    .venv/bin/python scripts/bench500/validate_objects.py configs/bench500/objects --json
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from validate_cards import ARCHETYPES, CAMERAS, ROLES, SHAPE_CLASSES, split_shape_classes

logger = logging.getLogger(__name__)

OBJECT_SCHEMA = "bench500-object/v1"
GATE_VERSION = "real-v2.0"
MEASURE_TOOL = "measure_model.py"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OBJECTS = REPO_ROOT / "configs" / "bench500" / "objects"
DEFAULT_ENVIRONMENTS = REPO_ROOT / "configs" / "bench500" / "environments"

KINDS: frozenset[str] = frozenset(
    {"solid", "flat_item", "mark", "light", "fluid", "emissive_device", "structure", "kit"}
)
BUILD_KINDS: frozenset[str] = frozenset({"param", "model"})
VARIABILITY: frozenset[str] = frozenset({"fixed", "discrete", "continuous"})
FINISHES: frozenset[str] = frozenset({"matte", "satin", "gloss", "emissive"})
CARRIERS: frozenset[str] = frozenset({"none", "rim", "band", "plate"})
HEADINGS: frozenset[str] = frozenset({"none", "axial", "front", "turn_in_place"})
OVERLAPS: frozenset[str] = frozenset({"forbid", "stack", "merge", "penetrable"})
# ``appear`` / ``vanish`` vocabularies: booleans plus the named mechanisms of SPEC §4.2/§4.3
# (drop in from the frame edge, roll into a pocket, set down between frames, drawn
# progressively, dimmer fade, brushed away).
APPEAR_VALUES: frozenset[Any] = frozenset({True, False, "edge_only", "placed", "drawn", "fade"})
VANISH_VALUES: frozenset[Any] = frozenset(
    {True, False, "edge_only", "edge_or_pocket", "placed", "fade", "cut"}
)
ROTATE_VALUES: frozenset[Any] = frozenset({True, False, "invisible"})
DYNAMICS_KEYS: tuple[str, ...] = (
    "translate", "rotate", "scale", "recolour", "appear", "vanish", "overlap", "stack",
)  # fmt: skip
ANCHORS: frozenset[str] = frozenset({"centroid", "base"})
SURFACE_CLASSES: frozenset[str] = frozenset({"D", "P", "C"})
SOURCES: frozenset[str] = frozenset({"param", "objaverse", "polyhaven", "khronos", "ycb", "gso"})
LICENCES: frozenset[str] = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0"})
MEASURED_KEYS: tuple[str, ...] = (
    "gate_version", "tool", "view_class", "albedo_lab", "roughness_min", "top_fill",
    "top_mean_rgb", "anchor", "faces", "bbox_m",
)  # fmt: skip
# Fields a hand-written (param) descriptor may fill from a closed form; anything else in
# ``measured`` comes only from measure_model.py (SPEC D12: "written by the tool, never by hand").
DERIVABLE: frozenset[str] = frozenset(
    {"view_class", "anchor", "top_fill", "bbox_m", "roughness_min"}
)
VIEW_BUCKETS: tuple[str, ...] = ("0", "12", "30")
STRUCTURE_ARCHETYPES: frozenset[str] = frozenset(
    {"rod_rail", "wall_strip", "groove", "rope_line", "extruded_slab", "decal_paint", "foliage"}
)
# Mirror of PILOT.json ``kit_members_required`` (tests assert the two agree).
KIT_MEMBERS_REQUIRED: dict[str, tuple[str, ...]] = {
    "cookie_kit": ("disc", "square", "triangle", "polygon", "ring"),
    "foam_cutout_kit": ("disc", "square", "triangle", "polygon", "rect", "ring"),
    "sign_blank_kit": ("disc", "triangle", "square", "polygon", "rect"),
    "wooden_block_kit": ("disc", "square", "rect", "triangle"),
}
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
IOU_ANSWER_BAR = 0.80
IOU_DRESSING_BAR = 0.60
COLOURABLE_SHARE_BAR = 0.6
ROUGHNESS_FLOOR = 0.35


@dataclass
class ObjectReport:
    """Validation result for one descriptor.

    Attributes:
        path: Descriptor file.
        key: Object key read from the file (or the stem).
        failures: Contract violations; any one makes the descriptor invalid.
        warnings: Quality issues the compiler still accepts.
    """

    path: str
    key: str
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when the descriptor has no failures."""
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready dict."""
        return {**asdict(self), "ok": self.ok}


def is_number(value: Any) -> bool:
    """True for an int or float that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_range(value: Any) -> bool:
    """True for ``[lo, hi]`` with ``0 < lo < hi``."""
    return (
        isinstance(value, list)
        and len(value) == 2
        and all(is_number(v) for v in value)
        and 0 < value[0] < value[1]
    )


def footprint_classes(entry: dict[str, Any] | None) -> list[str]:
    """Shape classes a footprint entry accepts (``"disc|dot"`` -> ``["disc", "dot"]``)."""
    if not isinstance(entry, dict):
        return []
    return split_shape_classes(entry.get("class"))


def load_registry(directory: Path) -> dict[str, dict[str, Any]]:
    """Read every ``*.json`` under ``directory`` keyed by file stem.

    Args:
        directory: Registry directory (objects or environments).

    Returns:
        ``{stem: document}``; unreadable files are logged and skipped so a cross-reference
        against them fails as "unknown key" rather than crashing the caller.
    """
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


def _check_footprint(doc: dict[str, Any], report: ObjectReport) -> list[str]:
    """Validate ``footprint``; return the cameras that are usable (non-null)."""
    fail, warn = report.failures.append, report.warnings.append
    footprint = doc.get("footprint")
    if not isinstance(footprint, dict) or set(footprint) != set(CAMERAS):
        fail(f"footprint must be an object with exactly the cameras {sorted(CAMERAS)}")
        return []
    usable: list[str] = []
    kind = doc.get("kind")
    for camera in sorted(CAMERAS):
        entry = footprint.get(camera)
        if entry is None:
            continue
        if not isinstance(entry, dict):
            fail(f"footprint.{camera} must be null or an object")
            continue
        classes = footprint_classes(entry)
        unknown = [c for c in classes if c not in SHAPE_CLASSES]
        if not classes or unknown:
            fail(f"footprint.{camera}.class {entry.get('class')!r} not in the state vocabulary")
        iou = entry.get("iou")
        if not is_number(iou) or not 0.0 <= iou <= 1.0:
            fail(f"footprint.{camera}.iou {iou!r} must be a number in [0, 1]")
        else:
            if iou < IOU_DRESSING_BAR:
                warn(
                    f"footprint.{camera}.iou {iou} is below the {IOU_DRESSING_BAR} dressing bar; "
                    "the compiler refuses every binding at this camera (blocked_footprint)"
                )
            elif (
                camera == "top_down"
                and kind in ("solid", "flat_item", "kit")
                and (iou < IOU_ANSWER_BAR)
            ):
                warn(
                    f"footprint.top_down.iou {iou} is below the {IOU_ANSWER_BAR} answer-bearing "
                    "bar; only decorative bindings compile"
                )
        aspect = entry.get("aspect")
        if (
            not isinstance(aspect, list)
            or len(aspect) != 2
            or not all(is_number(a) for a in aspect)
            or not 0 < aspect[0] <= aspect[1]
        ):
            fail(f"footprint.{camera}.aspect {aspect!r} must be [lo, hi] with 0 < lo <= hi")
        usable.append(camera)
    if not usable:
        fail("footprint has no usable camera (all three are null)")
    return usable


def _check_build(doc: dict[str, Any], report: ObjectReport) -> str | None:
    """Validate ``build``; return its kind."""
    fail = report.failures.append
    build = doc.get("build")
    if not isinstance(build, dict):
        fail("build must be an object")
        return None
    build_kind = build.get("kind")
    if build_kind not in BUILD_KINDS:
        fail(f"build.kind {build_kind!r} not in {sorted(BUILD_KINDS)}")
        return None
    kind = doc.get("kind")
    if build_kind == "param":
        archetype = build.get("archetype")
        if kind == "kit":
            if archetype is not None:
                fail("a kit's build.archetype must be null (members carry the builds)")
        elif archetype not in ARCHETYPES:
            fail(f"build.archetype {archetype!r} not in the v1 engine vocabulary")
        elif kind == "structure" and archetype not in STRUCTURE_ARCHETYPES:
            fail(f"structure build.archetype {archetype!r} not in {sorted(STRUCTURE_ARCHETYPES)}")
        if not isinstance(build.get("recipe"), str) or not build.get("recipe").strip():
            fail("build.recipe must be a non-empty string")
        features = build.get("features")
        if not isinstance(features, list) or not all(isinstance(f, str) for f in features):
            fail("build.features must be a list of strings")
    else:
        if kind == "kit":
            fail("a kit cannot be a model build")
        for name in ("asset_id", "blend", "long_axis"):
            if not isinstance(build.get(name), str) or not build.get(name):
                fail(f"model build.{name} missing or not a string")
        if isinstance(build.get("blend"), str) and not build["blend"].endswith(".blend"):
            fail("model build.blend must name a .blend file")
        if build.get("long_axis") not in ("x", "y"):
            fail(f"model build.long_axis {build.get('long_axis')!r} must be 'x' or 'y'")
        accepts = build.get("accepts")
        if (
            not isinstance(accepts, list)
            or not accepts
            or any(a not in SHAPE_CLASSES for a in accepts)
        ):
            fail(f"model build.accepts {accepts!r} must be a non-empty list of shape classes")
        if not isinstance(build.get("tintable"), bool):
            fail("model build.tintable must be a boolean")
        for view in ("top", "side"):
            entry = build.get(view)
            if not isinstance(entry, dict) or not is_number(entry.get("fill")):
                fail(f"model build.{view} must carry a numeric fill")
    return build_kind


def _check_size(doc: dict[str, Any], report: ObjectReport) -> dict[str, Any] | None:
    fail, warn = report.failures.append, report.warnings.append
    size = doc.get("size_m")
    if not isinstance(size, dict):
        fail("size_m must be an object")
        return None
    if not isinstance(size.get("axis"), str) or not size.get("axis"):
        fail("size_m.axis must be a non-empty string")
    numbers = [size.get(k) for k in ("min", "nominal", "max")]
    if not all(is_number(v) and v > 0 for v in numbers):
        fail("size_m.min / nominal / max must be positive numbers")
        return size
    lo, nominal, hi = numbers
    if not lo <= nominal <= hi:
        fail(f"size_m must satisfy min <= nominal <= max, got {lo} <= {nominal} <= {hi}")
    variability = size.get("variability")
    if variability not in VARIABILITY:
        fail(f"size_m.variability {variability!r} not in {sorted(VARIABILITY)}")
    elif variability == "discrete":
        values = size.get("values")
        if (
            not isinstance(values, list)
            or not values
            or not all(is_number(v) and lo <= v <= hi for v in values)
            or values != sorted(values)
        ):
            fail("size_m.values must be a sorted non-empty list inside [min, max] for 'discrete'")
    elif variability == "fixed" and (hi - lo) / nominal > 0.3:
        warn(f"size_m is 'fixed' but spans {(hi - lo) / nominal:.0%} of nominal")
    elif variability != "discrete" and "values" in size:
        fail("size_m.values is only valid with variability 'discrete'")
    return size


def _check_colour(doc: dict[str, Any], usable: list[str], report: ObjectReport) -> None:
    fail, warn = report.failures.append, report.warnings.append
    colour = doc.get("colour")
    if not isinstance(colour, dict):
        fail("colour must be an object")
        return
    kind = doc.get("kind")
    for name in ("colourable", "white_ok", "black_ok", "pastel_ok"):
        if not isinstance(colour.get(name), bool):
            fail(f"colour.{name} must be a boolean")
    if not isinstance(colour.get("region"), str) or not colour.get("region"):
        fail("colour.region must be a non-empty string")
    visible = colour.get("visible_fraction")
    if not isinstance(visible, dict):
        fail("colour.visible_fraction must be an object keyed by camera")
    else:
        if usable and set(visible) != set(usable):
            fail(
                f"colour.visible_fraction cameras {sorted(visible)} must equal the usable "
                f"footprint cameras {sorted(usable)}"
            )
        for camera, share in visible.items():
            if not is_number(share) or not 0.0 <= share <= 1.0:
                fail(f"colour.visible_fraction.{camera} {share!r} must be in [0, 1]")
        top = visible.get("top_down")
        if colour.get("colourable") is True and is_number(top) and top < COLOURABLE_SHARE_BAR:
            warn(
                f"colour.visible_fraction.top_down {top} < {COLOURABLE_SHARE_BAR}: a keep_hue "
                "binding is refused (the colour gate reads the whole silhouette)"
            )
    if colour.get("finish") not in FINISHES:
        fail(f"colour.finish {colour.get('finish')!r} not in {sorted(FINISHES)}")
    roughness = colour.get("roughness")
    if roughness is not None and (not is_number(roughness) or not 0.0 <= roughness <= 1.0):
        fail(f"colour.roughness {roughness!r} must be null or in [0, 1]")
    elif (
        is_number(roughness)
        and roughness < ROUGHNESS_FLOOR
        and kind in ("solid", "flat_item", "kit")
        and colour.get("colourable") is True
    ):
        fail(
            f"colour.roughness {roughness} < {ROUGHNESS_FLOOR} on a colourable body "
            "(SPEC §1 materials: roughness 0.35-0.6, the gate's mechanical floor)"
        )
    highlight = colour.get("highlight_fraction")
    if not is_number(highlight) or not 0.0 <= highlight <= 1.0:
        fail(f"colour.highlight_fraction {highlight!r} must be in [0, 1]")
    if colour.get("metallic") != 0:
        fail(f"colour.metallic {colour.get('metallic')!r} must be 0 (SPEC §1 materials)")
    hues = colour.get("hues")
    if isinstance(hues, str):
        if hues not in ("any", "achromatic"):
            fail(f"colour.hues {hues!r} must be 'any', 'achromatic' or a list of [h0, h1]")
    elif (
        not isinstance(hues, list)
        or not hues
        or not all(
            isinstance(h, list) and len(h) == 2 and all(is_number(v) and 0 <= v <= 360 for v in h)
            for h in hues
        )
    ):
        fail(f"colour.hues {hues!r} must be 'any', 'achromatic' or a list of [h0, h1] degrees")
    carrier = colour.get("contrast_carrier")
    if carrier not in CARRIERS:
        fail(f"colour.contrast_carrier {carrier!r} not in {sorted(CARRIERS)}")
    elif (
        kind == "mark" and carrier == "none" and "annotation_answer" in (doc.get("roles_ok") or [])
    ):
        warn(
            "mark without a contrast carrier: compiles only where the predictor clears "
            "dL* 20 / dE00 40 on every frame (blocked_carrier otherwise)"
        )


def _check_dynamics(doc: dict[str, Any], report: ObjectReport) -> None:
    fail = report.failures.append
    dynamics = doc.get("dynamics")
    if not isinstance(dynamics, dict):
        fail("dynamics must be an object")
        return
    missing = [k for k in DYNAMICS_KEYS if k not in dynamics]
    if missing:
        fail(f"dynamics missing {missing}")
        return
    for name in ("translate", "scale", "recolour", "stack"):
        if not isinstance(dynamics.get(name), bool):
            fail(f"dynamics.{name} must be a boolean")
    if dynamics.get("rotate") not in ROTATE_VALUES:
        fail(f"dynamics.rotate {dynamics.get('rotate')!r} must be true, false or 'invisible'")
    if dynamics.get("appear") not in APPEAR_VALUES:
        fail(f"dynamics.appear {dynamics.get('appear')!r} not in {sorted(map(str, APPEAR_VALUES))}")
    if dynamics.get("vanish") not in VANISH_VALUES:
        fail(f"dynamics.vanish {dynamics.get('vanish')!r} not in {sorted(map(str, VANISH_VALUES))}")
    if dynamics.get("overlap") not in OVERLAPS:
        fail(f"dynamics.overlap {dynamics.get('overlap')!r} not in {sorted(OVERLAPS)}")
    # The kind table of SPEC §4.2 (blocked_dynamics) and object-vocabulary §3, enforced on the
    # descriptor so a card can never bind a "vanishing" disc to a body that cannot vanish.
    kind = doc.get("kind")
    if kind == "kit":
        kind = doc.get("member_kind")
    rules: dict[str, dict[str, Any]] = {
        "solid": {"scale": False, "recolour": False, "overlap": "forbid"},
        "flat_item": {"scale": False, "recolour": False, "overlap": "stack"},
        "mark": {"translate": False, "rotate": False, "overlap": "penetrable", "scale": False},
        "light": {"overlap": "penetrable"},
        "fluid": {"overlap": "merge"},
        "emissive_device": {"translate": False, "recolour": True},
        "structure": {"translate": False, "appear": False, "vanish": False, "scale": False},
    }
    for name, want in rules.get(str(kind), {}).items():
        if dynamics.get(name) != want:
            fail(f"dynamics.{name} must be {want!r} for kind {kind!r} (SPEC §4.2 kind table)")
    if kind == "solid" and dynamics.get("appear") in ("drawn", "fade"):
        fail("a solid cannot appear by drawing or fading (SPEC §4.2: drop-in from the edge only)")
    if kind == "solid" and dynamics.get("vanish") in ("fade", "cut"):
        fail("a solid cannot vanish by fading or a cut (SPEC §4.2: roll off-frame or pocket)")
    if kind == "mark" and dynamics.get("vanish") not in (False, "cut"):
        fail("a mark never vanishes except by a cut (erasing occludes)")


def _check_measured(doc: dict[str, Any], build_kind: str | None, report: ObjectReport) -> None:
    fail = report.failures.append
    measured = doc.get("measured")
    if not isinstance(measured, dict):
        fail("measured must be an object")
        return
    missing = [k for k in MEASURED_KEYS if k not in measured]
    if missing:
        fail(f"measured missing {missing}")
        return
    tool, version = measured.get("tool"), measured.get("gate_version")
    if tool not in (None, MEASURE_TOOL):
        fail(f"measured.tool {tool!r} must be null or {MEASURE_TOOL!r}")
    if version is not None and version != GATE_VERSION:
        fail(
            f"measured.gate_version {version!r} != {GATE_VERSION!r}: provenance FAIL until "
            "re-measured (SPEC §2.1)"
        )
    if tool == MEASURE_TOOL and version is None:
        fail("measured by the tool but gate_version is null")
    derived = measured.get("derived", [])
    if not isinstance(derived, list) or any(d not in DERIVABLE for d in derived):
        fail(f"measured.derived {derived!r} must list only {sorted(DERIVABLE)}")
        derived = []
    if tool is None:
        for name in MEASURED_KEYS:
            if name in ("gate_version", "tool"):
                continue
            if measured.get(name) is not None and name not in derived:
                fail(
                    f"measured.{name} is filled by hand: only measure_model.py writes it "
                    "(SPEC D12) unless it is listed in measured.derived"
                )
    if build_kind == "model" and tool is None:
        fail("a model build must be measured by measure_model.py before it can be bound")
    view_class = measured.get("view_class")
    if view_class is not None:
        if not isinstance(view_class, dict) or set(view_class) != set(VIEW_BUCKETS):
            fail(f"measured.view_class must have exactly the buckets {list(VIEW_BUCKETS)}")
        else:
            for bucket, entry in view_class.items():
                if entry is None:
                    continue
                if not isinstance(entry, dict) or any(
                    not is_number(entry.get(k)) or not 0.0 <= entry.get(k) <= 2.0
                    for k in ("cover", "ratio", "colourable")
                ):
                    fail(f"measured.view_class.{bucket} needs cover / ratio / colourable in [0, 2]")
    anchor = measured.get("anchor")
    if anchor is not None and anchor not in ANCHORS:
        fail(f"measured.anchor {anchor!r} must be null, 'centroid' or 'base'")
    elif build_kind == "param" and anchor == "base":
        fail("a param build keeps v1 centroid compensation; anchor must be 'centroid' (SPEC D3)")
    elif build_kind == "model" and anchor == "centroid":
        fail("a model build sits on its base; anchor must be 'base' (SPEC D3)")
    bbox = measured.get("bbox_m")
    if bbox is not None:
        if (
            not isinstance(bbox, list)
            or len(bbox) != 3
            or not all(is_number(v) and v >= 0 for v in bbox)
        ):
            fail("measured.bbox_m must be [x, y, z] metres")
        else:
            size = doc.get("size_m")
            nominal = size.get("nominal") if isinstance(size, dict) else None
            if is_number(nominal) and not any(abs(v - nominal) <= 0.05 * nominal for v in bbox):
                fail(
                    f"measured.bbox_m {bbox} does not contain size_m.nominal {nominal} on any axis"
                )
    for name in ("top_fill", "roughness_min"):
        value = measured.get(name)
        if value is not None and (not is_number(value) or not 0.0 <= value <= 1.0):
            fail(f"measured.{name} {value!r} must be null or in [0, 1]")


def _check_provenance(doc: dict[str, Any], build_kind: str | None, report: ObjectReport) -> None:
    fail = report.failures.append
    provenance = doc.get("provenance")
    if not isinstance(provenance, dict):
        fail("provenance must be an object")
        return
    source = provenance.get("source")
    if source not in SOURCES:
        fail(f"provenance.source {source!r} not in {sorted(SOURCES)}")
    if provenance.get("generated") is not False:
        fail("provenance.generated must be false: no generative image models (PILOT invariant)")
    if build_kind == "param":
        if source != "param":
            fail("a param build must have provenance.source 'param'")
        return
    licence = provenance.get("licence")
    if licence not in LICENCES:
        fail(
            f"provenance.licence {licence!r} not in {sorted(LICENCES)} (SPEC §4.1 asset_provenance)"
        )
    sha = provenance.get("sha256")
    if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
        fail("provenance.sha256 must be 64 hex characters for a model build")
    for name in ("url", "source_id", "fetched"):
        if not isinstance(provenance.get(name), str) or not provenance.get(name):
            fail(f"provenance.{name} required for a model build")
    if isinstance(licence, str) and licence.startswith("CC-BY"):
        attribution = provenance.get("attribution")
        if not isinstance(attribution, str) or not attribution.strip():
            fail("provenance.attribution must be non-empty for a CC-BY asset")


def _check_kit(
    doc: dict[str, Any], registry: dict[str, dict[str, Any]] | None, report: ObjectReport
) -> None:
    fail, warn = report.failures.append, report.warnings.append
    members = doc.get("members")
    if doc.get("kind") != "kit":
        if members is not None:
            fail("only a kit carries members")
        return
    if not isinstance(members, dict) or not members:
        fail("kit members must be a non-empty object {shape_class: object key}")
        return
    member_kind = doc.get("member_kind")
    if member_kind not in KINDS or member_kind == "kit":
        fail(f"kit member_kind {member_kind!r} must be a non-kit object kind")
    required = KIT_MEMBERS_REQUIRED.get(str(doc.get("key")), ())
    missing = [c for c in required if c not in members]
    if missing:
        fail(f"kit is missing the PILOT-required member classes {missing}")
    for shape, member_key in members.items():
        if shape not in SHAPE_CLASSES:
            fail(f"kit member class {shape!r} not in the state vocabulary")
        if not isinstance(member_key, str) or not member_key:
            fail(f"kit member for {shape!r} must be an object key")
            continue
        if registry is None:
            continue
        member = registry.get(member_key)
        if member is None:
            fail(f"kit member {member_key!r} ({shape}) does not exist in the registry")
            continue
        if member.get("kind") == "kit":
            fail(f"kit member {member_key!r} is itself a kit")
        elif member_kind in KINDS and member.get("kind") != member_kind:
            fail(
                f"kit member {member_key!r} is kind {member.get('kind')!r}, "
                f"kit member_kind is {member_kind!r}"
            )
        top = footprint_classes((member.get("footprint") or {}).get("top_down"))
        if shape not in top:
            fail(
                f"kit member {member_key!r} top-down footprint {top} does not carry the class "
                f"{shape!r} it is registered under"
            )
        kit_envs = set(doc.get("envs") or [])
        if kit_envs and not kit_envs <= set(member.get("envs") or []):
            warn(f"kit member {member_key!r} is not registered for every kit environment")


def validate_object(
    doc: Any,
    path: Path | None = None,
    registry: dict[str, dict[str, Any]] | None = None,
    environments: dict[str, dict[str, Any]] | None = None,
) -> ObjectReport:
    """Validate one parsed descriptor.

    Args:
        doc: Parsed JSON document.
        path: File it came from; its stem must equal the descriptor's key.
        registry: Every descriptor keyed by object key, for kit member cross-references.
        environments: Environment registry keyed by id, for ``envs`` cross-references.

    Returns:
        The report.
    """
    stem = path.stem if path is not None else ""
    report = ObjectReport(path=str(path) if path else "", key=stem)
    fail, warn = report.failures.append, report.warnings.append
    if not isinstance(doc, dict):
        fail("descriptor is not a JSON object")
        return report
    if doc.get("schema") != OBJECT_SCHEMA:
        fail(f"schema is {doc.get('schema')!r}, want {OBJECT_SCHEMA!r}")
    key = doc.get("key")
    if not isinstance(key, str) or not KEY_RE.fullmatch(key):
        fail(f"key {key!r} must be lowercase [a-z0-9_]")
    elif path is not None and stem != key:
        fail(f"key {key!r} does not match file name {path.name!r}")
    else:
        report.key = key
    if not isinstance(doc.get("name"), str) or not doc.get("name"):
        fail("name missing or not a string")
    kind = doc.get("kind")
    if kind not in KINDS:
        fail(f"kind {kind!r} not in {sorted(KINDS)}")

    build_kind = _check_build(doc, report)
    usable = _check_footprint(doc, report)
    _check_size(doc, report)
    ratio = doc.get("height_ratio")
    if not is_number(ratio) or ratio < 0:
        fail(f"height_ratio {ratio!r} must be a number >= 0")
    elif kind in ("mark", "light") and ratio != 0:
        fail(f"height_ratio must be 0 for kind {kind!r} (an exact mask on the plane)")
    elif kind == "solid" and ratio <= 0:
        fail("height_ratio must be positive for a solid")
    _check_colour(doc, usable, report)
    if doc.get("heading") not in HEADINGS:
        fail(f"heading {doc.get('heading')!r} not in {sorted(HEADINGS)}")
    elif doc.get("heading") in ("front", "turn_in_place") and kind != "solid":
        fail(f"heading {doc.get('heading')!r} is only meaningful on a solid")
    symmetry = doc.get("symmetry")
    if not isinstance(symmetry, int) or isinstance(symmetry, bool) or symmetry < 0:
        fail(f"symmetry {symmetry!r} must be an integer >= 0")
    _check_dynamics(doc, report)
    roles = doc.get("roles_ok")
    if not isinstance(roles, list) or not roles or any(r not in ROLES for r in roles):
        fail(f"roles_ok {roles!r} must be a non-empty subset of the roles vocabulary")
    envs = doc.get("envs")
    if not isinstance(envs, list) or not envs or not all(isinstance(e, str) for e in envs):
        fail("envs must be a non-empty list of environment ids")
    elif environments is not None:
        # A kit member is paired through its kit: the environment lists the kit, not the member.
        listed_as = {key} | {
            k
            for k, other in (registry or {}).items()
            if other.get("kind") == "kit" and key in (other.get("members") or {}).values()
        }
        for env_id in envs:
            if env_id not in environments:
                warn(f"envs names {env_id!r}, which is not in the environment registry")
            elif not listed_as & set(environments[env_id].get("object_classes") or []):
                warn(f"environment {env_id!r} does not list {key!r} in object_classes")
    if not is_range(doc.get("frame_m")):
        fail(f"frame_m {doc.get('frame_m')!r} must be [lo, hi] with 0 < lo < hi")
    surfaces = doc.get("surfaces_ok")
    if surfaces is not None and (
        not isinstance(surfaces, list)
        or not surfaces
        or any(s not in SURFACE_CLASSES for s in surfaces)
    ):
        fail(f"surfaces_ok {surfaces!r} must be a non-empty subset of {sorted(SURFACE_CLASSES)}")
    _check_measured(doc, build_kind, report)
    _check_provenance(doc, build_kind, report)
    _check_kit(doc, registry, report)
    if not isinstance(doc.get("notes"), str):
        fail("notes must be a string")
    return report


def load_and_validate(
    path: Path,
    registry: dict[str, dict[str, Any]] | None = None,
    environments: dict[str, dict[str, Any]] | None = None,
) -> tuple[Any, ObjectReport]:
    """Read one descriptor file and validate it.

    Args:
        path: Descriptor JSON file.
        registry: Object registry for cross-references.
        environments: Environment registry for cross-references.

    Returns:
        ``(document_or_None, report)``.
    """
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        report = ObjectReport(path=str(path), key=path.stem)
        report.failures.append(f"unreadable: {error}")
        return None, report
    return doc, validate_object(doc, path, registry, environments)


def descriptor_paths(targets: list[Path]) -> list[Path]:
    """Expand directories into their ``*.json`` files, sorted."""
    paths: list[Path] = []
    for target in targets:
        if target.is_dir():
            paths.extend(sorted(p for p in target.glob("*.json") if not p.name.startswith(".")))
        else:
            paths.append(target)
    return paths


def validate_paths(paths: list[Path], environments_dir: Path | None = None) -> list[ObjectReport]:
    """Validate descriptors with cross-references among them and to the environment registry.

    Args:
        paths: Descriptor files; the registry for member lookups is built from these.
        environments_dir: Environment registry directory (``None`` skips env checks).

    Returns:
        One report per file.
    """
    registry: dict[str, dict[str, Any]] = {}
    for path in paths:
        try:
            doc = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict):
            registry[path.stem] = doc
    environments = load_registry(environments_dir) if environments_dir is not None else None
    return [load_and_validate(path, registry, environments)[1] for path in paths]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("targets", nargs="+", type=Path, help="descriptor files or directories")
    parser.add_argument(
        "--environments",
        type=Path,
        default=DEFAULT_ENVIRONMENTS,
        help="environment registry directory for envs cross-references",
    )
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="print the reports as JSON")
    parser.add_argument("--report", type=Path, default=None, help="also write reports here")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Validate descriptors and return the exit code.

    Args:
        argv: Optional argument list (defaults to sys.argv).

    Returns:
        0 when every descriptor passes, 1 on any failure (or warning under --strict), 2 when
        no descriptor was found.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    paths = descriptor_paths(args.targets)
    if not paths:
        logger.error("no descriptors found under %s", [str(t) for t in args.targets])
        return 2
    reports = validate_paths(paths, args.environments if args.environments.is_dir() else None)
    bad = 0
    for report in reports:
        failed = bool(report.failures) or (args.strict and bool(report.warnings))
        bad += failed
        if not args.json:
            status = "FAIL" if failed else "ok"
            print(
                f"{status:4s} {report.key or report.path}  "
                f"{len(report.failures)} failures, {len(report.warnings)} warnings"
            )
            for message in report.failures:
                print(f"     FAIL {message}")
            for message in report.warnings:
                print(f"     warn {message}")
    document = {
        "objects": len(reports),
        "failed": bad,
        "strict": args.strict,
        "reports": [r.to_dict() for r in reports],
    }
    if args.json:
        print(json.dumps(document, indent=2))
    else:
        print(f"{len(reports)} objects, {bad} failed")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(document, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
