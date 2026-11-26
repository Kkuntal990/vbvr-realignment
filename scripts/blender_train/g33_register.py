"""Count the G-33 source-defect register (D6) over all 10,000 clips with the shipped adapter.

Usage (on the cluster, see the COMPUTE RULE)::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g33_register.py [--out PATH]

Prints, per defect class, the clips and block exits it touches, the exit sides before and
after the register, the natural departure delays and the clips that build no record (refused).
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from think_gen.blender_train.adapters import g33
from think_gen.blender_train.params import iter_family


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    clips = collections.Counter()
    exits = collections.Counter()
    sides = {"source": collections.Counter(), "shipped": collections.Counter()}
    delays = collections.Counter()
    refused, n = [], 0
    for clip in iter_family("G-33"):
        n += 1
        try:
            rec = g33.build(clip)
            rec.validate()
        except Exception as exc:  # noqa: BLE001 - counted, not raised
            refused.append([clip.clip_id, repr(exc)[:120]])
            continue
        for f in rec.flags:
            clips[f] += 1
        clips["any"] += bool(rec.flags)
        for e in rec.entities:
            sides["source"][e.attrs["source_exit"]] += 1
            sides["shipped"][e.attrs["exit"]] += 1
            delays[e.attrs["move_start"] - e.attrs["source_start"]] += 1
            cls = rec.scene["resolved"].get(e.id)
            if cls:
                exits[cls] += 1
            elif e.attrs["exit"] in "LR" and e.track[0]["y"] > g33.MIDDLE:
                exits["side_exit_rises_followed"] += 1
    out = {
        "clips": n,
        "clips_per_class": dict(clips),
        "exits_per_class": dict(exits),
        "exit_sides": {k: dict(v) for k, v in sides.items()},
        "departure_delay_frames": dict(sorted(delays.items())),
        "refused": len(refused),
        "refused_examples": refused[:10],
    }
    text = json.dumps(out, indent=1)
    print(text)
    if a.out:
        a.out.write_text(text + "\n")


if __name__ == "__main__":
    main()
