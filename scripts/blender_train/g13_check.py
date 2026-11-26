"""Offline checks for G-13 / G-16 over all 10,000 clips of a family (no Blender, no video).

Builds every record, applies the design's prompt rules (parsed from the design module,
which imports bpy) and counts flags, moves and frame counts. With ``--videos`` it also
compares the predicted frame count with every ``ground_truth.mp4`` under that directory
(e.g. the 1,000 balanced-100k clips copied from ``/outputs/vbvr``).

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g13_check.py --family G-13 \
        [--videos DIR]
"""

from __future__ import annotations

import argparse
import ast
import json
import logging
from collections import Counter
from pathlib import Path

from think_gen.blender_train import adapters
from think_gen.blender_train.params import clip_id_from_video, iter_family

logger = logging.getLogger(__name__)
DESIGNS = Path(__file__).resolve().parents[2] / "src/think_gen/blender_train/blender/designs"


def design_constant(family: str, name: str):
    """A literal module-level constant of a design module, parsed without importing it."""
    path = DESIGNS / f"{family.lower().replace('-', '')}.py"
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def phrase_map(text: str, rules: list[tuple[str, str]]) -> str:
    """Same contract as ``blender.common.phrase_map``: every rule must match."""
    for old, new in rules:
        if old not in text:
            raise ValueError(f"prompt rule did not match: {old!r}")
        text = text.replace(old, new)
    return text


def video_frames(path: Path) -> int:
    """Decoded frame count of one clip."""
    import cv2

    cap = cv2.VideoCapture(str(path))
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return n


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True)
    ap.add_argument("--videos", type=Path)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rules = design_constant(a.family, "PROMPT_RULES")
    flags: Counter = Counter()
    moves: Counter = Counter()
    prompts: set[str] = set()
    frames: dict[str, int] = {}
    for clip in iter_family(a.family):
        rec = adapters.build(clip)
        prompts.add(phrase_map(rec.prompt, rules))
        flags.update(rec.flags)
        moves[rec.answer["moves"]] += 1
        frames[clip.clip_id] = rec.frames
    report = {
        "family": a.family,
        "clips": len(frames),
        "flags": dict(flags),
        "moves": dict(sorted(moves.items())),
        "natural_prompts": sorted(prompts),
    }
    if a.videos:
        vids = sorted(a.videos.rglob("ground_truth.mp4"))
        bad = {}
        for v in vids:
            cid = clip_id_from_video(str(v))
            n = video_frames(v)
            if frames.get(cid) != n:
                bad[cid] = [frames.get(cid), n]
        report["video_frame_check"] = {"clips": len(vids), "mismatch": bad}
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
