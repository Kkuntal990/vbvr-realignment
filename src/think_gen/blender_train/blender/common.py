"""Shared types and helpers for training designs (imported inside Blender)."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bpy
import render_designs as b
from mathutils import Vector

HDRIS_INDOOR = ("art_studio_2k.hdr",)


@dataclass
class DesignContext:
    """Per-clip inputs that are not part of the task record."""

    seed: int
    assets: Path
    size: int

    def rng(self, salt: str = "") -> random.Random:
        """A deterministic RNG for nuisance variation (lights, props, camera jitter)."""
        return random.Random(f"{self.seed}:{salt}")


@dataclass
class Built:
    """What a design hands back to the runtime.

    ``entity_objects`` maps record entity ids to the Blender root objects that depict them
    (used for the mask pass). ``anchors`` maps entity ids to a function frame -> world point
    whose projection the verifier compares with the mask (e.g. a hand tip, a ball centre).
    """

    camera: bpy.types.Object
    entity_objects: dict[str, list[bpy.types.Object]]
    anchors: dict[str, Callable[[int], tuple[float, float, float]]]
    prompt: str
    audit: dict[str, Any] = field(default_factory=dict)
    state_key: Callable[[int], str] | None = None
    # Parts that carry an entity's identity colour (e.g. a painted cover, not its steel
    # handle). The mask pass gives them their own colour; the verifier samples colour there.
    identity_objects: dict[str, list[bpy.types.Object]] = field(default_factory=dict)


def ortho_camera(
    location: tuple[float, float, float], target: tuple[float, float, float], scale: float
) -> bpy.types.Object:
    """A fixed orthographic camera."""
    cam = b.camera(location, target, 50)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    cam.data.clip_end = 500
    return cam


def jitter(rng: random.Random, value: float, frac: float) -> float:
    """``value`` scaled by a uniform factor in ``[1 - frac, 1 + frac]``."""
    return value * (1 + rng.uniform(-frac, frac))


def lighting(hdri: str, power: float, softbox: tuple[float, float, float], energy: float) -> None:
    """The eval close-up lighting: HDRI studio, window and fill areas, plus a softbox."""
    b.studio(hdri, power)
    b.area("Close-up softbox", softbox, energy, 8, (0, 0, 0), (1, 0.97, 0.92))


def constant_keys() -> None:
    """Per-frame keyframes hold their value (states are exact per frame, never eased)."""
    for ob in bpy.context.scene.objects:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = "CONSTANT"


def rotate_y_point(length: float, angle_deg: float, y: float) -> tuple[float, float, float]:
    """Point at ``length`` along a dial hand in the XZ plane (wall faces -Y)."""
    a = math.radians(angle_deg)
    return (length * math.cos(a), y, length * math.sin(a))


def world(ob: bpy.types.Object) -> Vector:
    """World-space location of an object at the current frame."""
    return ob.matrix_world.translation.copy()


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Apply abstract->natural vocabulary rules to a v8 prompt.

    Every rule must match at least once, otherwise the clip is refused: a rule that silently
    misses leaves an abstract noun ("black X marks") describing a scene that has none, the
    prompt/video disagreement defect of the eval set.
    """
    for old, new in rules:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text
