"""Task record: the complete, renderer-independent description of one clip.

Coordinates are VBVR canvas pixels (1024 x 1024, origin top-left, y down) so that a record
can be checked directly against the abstract source video. Angles are degrees,
counter-clockwise, measured with y pointing *up* (the convention the VBVR generators store).

Every entity carries a per-frame ``track``. Tracks are produced from parameters plus a
per-family timing model, never from the pixels of the source video. Frames are 0-based.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

CANVAS = 1024

# Roles decide what the verifier demands of an entity.
#   task    - carries task state; must stay visible, keep identity and land where stated
#   marker  - a cue that is part of the task statement (start, goal, obstacle, gap mark)
#   static  - scene structure drawn by the source (grid, dial, legend); geometry only
ROLES = ("task", "marker", "static")


@dataclass
class Geom:
    """Abstract 2-D geometry of an entity, in canvas pixels, before the track transform.

    Types:
        ``circle``  - ``r``
        ``ring``    - ``r``, ``width`` (an outline circle)
        ``rect``    - ``w``, ``h`` (centred on the anchor)
        ``segment`` - ``length``, ``width``; runs from the anchor along the track angle
        ``poly``    - ``points``: local vertices around the anchor
        ``cross``   - ``size``, ``width`` (an X mark)
        ``grid``    - ``rows``, ``cols``, ``cell``, ``origin`` (top-left of cell 0,0)
    """

    type: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class Entity:
    """One thing in the scene, with its state on every frame."""

    id: str
    kind: str
    role: str
    geom: Geom
    color: tuple[int, int, int] | None
    track: list[dict[str, Any]]
    answer_dependent: bool = False
    attrs: dict[str, Any] = field(default_factory=dict)

    def state(self, frame: int) -> dict[str, Any]:
        """Return the state at ``frame`` (clamped to the track)."""
        return self.track[max(0, min(frame, len(self.track) - 1))]


@dataclass
class TaskRecord:
    """Everything needed to build, render, verify and describe one clip."""

    family: str
    clip_id: str
    video: str
    frames: int
    fps: float
    prompt: str
    entities: list[Entity]
    answer: dict[str, Any]
    background: tuple[int, int, int] = (255, 255, 255)
    scene: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    schema: str = "blender-train-record/v1"

    def entity(self, entity_id: str) -> Entity:
        """Look up an entity by id."""
        for e in self.entities:
            if e.id == entity_id:
                return e
        raise KeyError(entity_id)

    def validate(self) -> None:
        """Raise ``ValueError`` if the record is internally inconsistent."""
        if self.frames <= 0 or self.fps <= 0:
            raise ValueError(f"{self.clip_id}: frames/fps must be positive")
        seen = set()
        for e in self.entities:
            if e.id in seen:
                raise ValueError(f"{self.clip_id}: duplicate entity {e.id}")
            seen.add(e.id)
            if e.role not in ROLES:
                raise ValueError(f"{self.clip_id}: entity {e.id} has role {e.role}")
            if len(e.track) != self.frames:
                raise ValueError(
                    f"{self.clip_id}: entity {e.id} track {len(e.track)} != frames {self.frames}"
                )
            for s in e.track:
                if "x" not in s or "y" not in s:
                    raise ValueError(f"{self.clip_id}: entity {e.id} state without x/y")

    def to_dict(self) -> dict[str, Any]:
        """Serialise to plain JSON types."""
        return asdict(self)

    def to_json(self) -> str:
        """Serialise to a compact JSON string."""
        return json.dumps(self.to_dict(), separators=(",", ":"))

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TaskRecord:
        """Inverse of :meth:`to_dict`."""
        ents = [
            Entity(
                id=e["id"],
                kind=e["kind"],
                role=e["role"],
                geom=Geom(**e["geom"]),
                color=tuple(e["color"]) if e["color"] is not None else None,
                track=e["track"],
                answer_dependent=e.get("answer_dependent", False),
                attrs=e.get("attrs", {}),
            )
            for e in d["entities"]
        ]
        fields = {k: v for k, v in d.items() if k != "entities"}
        fields["background"] = tuple(fields.get("background", (255, 255, 255)))
        return cls(entities=ents, **fields)


def state(x: float, y: float, **extra: Any) -> dict[str, Any]:
    """Build a track state with rounded coordinates (keeps records small and stable)."""
    out: dict[str, Any] = {"x": round(float(x), 2), "y": round(float(y), 2)}
    for k, v in extra.items():
        out[k] = round(float(v), 3) if isinstance(v, float) else v
    return out


def constant_track(frames: int, **s: Any) -> list[dict[str, Any]]:
    """A track that holds one state for the whole clip."""
    one = state(**s)
    return [dict(one) for _ in range(frames)]


NAMED_COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "red": (255, 0, 0),
    "green": (0, 128, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "orange": (255, 165, 0),
    "purple": (128, 0, 128),
}


def rgb(value: Any) -> tuple[int, int, int]:
    """Parse a VBVR colour value (``#RRGGBB``, a CSS name or an RGB list) to a tuple."""
    if isinstance(value, (list, tuple)):
        return tuple(int(v) for v in value[:3])  # type: ignore[return-value]
    s = str(value).strip()
    if s.lower() in NAMED_COLORS:
        return NAMED_COLORS[s.lower()]
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]
    raise ValueError(f"unknown colour {value!r}")
