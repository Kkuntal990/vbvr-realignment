"""Locate everything the Omni pass needs for one bench item.

An item is one VBVR-Bench sample (family + sample id). Its inputs are:

* the published final Blender clip from the local HF snapshot (``hf-44dc965``);
* the render folder that produced that clip, found by video SHA-256 (it holds ``render.json``,
  whose ``natural_prompt`` is the render-time design caption);
* the abstract VBVR twin (``ground_truth.mp4``, first/final frames, task prompt), which is the
  authority on the answer when the Blender clip carries a wrong-outcome flag.
"""

import csv
import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Relative to the repo's outputs/ directory.
DEFAULT_SNAPSHOT = "natural-eval/hf-44dc965"
DEFAULT_BENCH = "bench500/vbvr-bench"
RENDER_GLOBS = (
    "pilot-real-20260921/videos/*/*/video.mp4",
    "owner-review-20260922/*/videos/*/*/video.mp4",
    "*-takeover-20260925/**/video.mp4",
    "*-rerender-2026092*/**/video.mp4",
)


@dataclass
class Item:
    """One bench sample and the paths of its inputs.

    Attributes:
        family: VBVR family id, e.g. ``"O-24"``.
        sample: Five-digit sample id, e.g. ``"00000"``.
        video: Published final Blender clip (1024x1024, native fps).
        fps: Native frame rate of the clip.
        frames: Native frame count of the clip.
        prompt: Published natural prompt (HF ``prompt`` column; never written by this pass).
        source_prompt: The abstract VBVR task prompt.
        design_caption: Render-time design caption (``render.json`` ``natural_prompt``), or "".
        render_flags: Known render defects from the HF meta row.
        render_dir: Folder that rendered the clip, or None if it is not on this machine.
        abstract_dir: Abstract VBVR twin folder, or None if the bench mirror lacks it.
    """

    family: str
    sample: str
    video: Path
    fps: float
    frames: int
    prompt: str
    source_prompt: str
    design_caption: str = ""
    render_flags: list[Any] = field(default_factory=list)
    render_dir: Path | None = None
    abstract_dir: Path | None = None

    @property
    def key(self) -> str:
        """``"<family>/<sample>"``."""
        return f"{self.family}/{self.sample}"

    @property
    def duration(self) -> float:
        """Native duration in seconds."""
        return self.frames / self.fps

    def to_dict(self) -> dict[str, Any]:
        """JSON-serialisable view."""
        out = asdict(self)
        for name in ("video", "render_dir", "abstract_dir"):
            out[name] = str(out[name]) if out[name] is not None else None
        return out


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build_render_index(outputs: Path, snapshot: Path, cache: Path | None = None) -> dict[str, str]:
    """Map ``"<family>/<sample>"`` to the local render folder whose video matches the snapshot.

    Args:
        outputs: The repo's outputs/ directory.
        snapshot: Local HF snapshot directory (holds ``metadata.csv``).
        cache: Optional JSON file; read if present, written after a fresh build.

    Returns:
        Item key -> render folder path (as a string).
    """
    if cache is not None and cache.exists():
        return json.loads(cache.read_text())
    with open(snapshot / "metadata.csv", newline="") as handle:
        wanted = {r["video_sha256"]: f"{r['family']}/{r['sample']}" for r in csv.DictReader(handle)}
    index: dict[str, str] = {}
    for pattern in RENDER_GLOBS:
        for video in sorted(outputs.glob(pattern)):
            key = wanted.get(sha256_file(video))
            if key is not None and key not in index:
                index[key] = str(video.parent)
    logger.info("render index: %d/%d items matched a local render folder", len(index), len(wanted))
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(index, indent=1, sort_keys=True))
    return index


def abstract_dirs(bench: Path) -> dict[str, Path]:
    """Map ``"<family>/<sample>"`` to its abstract VBVR-Bench folder."""
    out: dict[str, Path] = {}
    for split in sorted(p for p in bench.iterdir() if p.is_dir()):
        for family_dir in sorted(p for p in split.iterdir() if p.is_dir()):
            family = family_dir.name.split("_", 1)[0]
            for sample_dir in sorted(p for p in family_dir.iterdir() if p.is_dir()):
                out[f"{family}/{sample_dir.name}"] = sample_dir
    return out


def load_items(
    outputs: Path,
    snapshot: Path | None = None,
    bench: Path | None = None,
    render_index: dict[str, str] | None = None,
) -> dict[str, Item]:
    """Load every item of the final natural set.

    Args:
        outputs: The repo's outputs/ directory.
        snapshot: Local HF snapshot; defaults to ``outputs/natural-eval/hf-44dc965``.
        bench: Abstract bench mirror; defaults to ``outputs/bench500/vbvr-bench``.
        render_index: Result of :func:`build_render_index`; built (uncached) when None.

    Returns:
        Item key -> :class:`Item`.
    """
    snapshot = snapshot or outputs / DEFAULT_SNAPSHOT
    bench = bench or outputs / DEFAULT_BENCH
    if render_index is None:
        render_index = build_render_index(outputs, snapshot)
    abstract = abstract_dirs(bench) if bench.exists() else {}
    items: dict[str, Item] = {}
    for meta_file in sorted((snapshot / "meta").glob("*.jsonl")):
        for line in meta_file.read_text().splitlines():
            row = json.loads(line)
            key = f"{row['family']}/{row['sample']}"
            render_dir = Path(render_index[key]) if key in render_index else None
            caption = ""
            if render_dir is not None and (render_dir / "render.json").exists():
                caption = json.loads((render_dir / "render.json").read_text()).get(
                    "natural_prompt", ""
                )
            items[key] = Item(
                family=row["family"],
                sample=row["sample"],
                video=snapshot / row["video"],
                fps=float(row["fps"]),
                frames=int(row["frames"]),
                prompt=row["prompt"],
                source_prompt=row["source_prompt"],
                design_caption=caption or "",
                render_flags=list(row.get("render_flags") or []),
                render_dir=render_dir,
                abstract_dir=abstract.get(key),
            )
    return items
