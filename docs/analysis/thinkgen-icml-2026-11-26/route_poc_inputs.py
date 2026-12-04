"""Build a small, reproducible G-15 pilot and verify plans derived from the public image."""

import argparse
import json
import runpy
from pathlib import Path

import numpy as np
from PIL import ImageDraw

audit = runpy.run_path(str(Path(__file__).with_name("pair_feasibility.py")))
from think_gen.blender_train import raster  # noqa: E402
from think_gen.blender_train.adapters import g15, grid  # noqa: E402
from think_gen.blender_train.params import SourceClip  # noqa: E402

SIZE = 384
PROMPT = (
    "On this stationary 10 by 10 board, move the yellow disc from the blue start to the "
    "red goal, one cell at a time, up, down, left, or right. Follow a shortest path, "
    "avoid every black X, and stop at the goal. Keep the board and the markers still."
)


def public_layout(image):
    """Read markers and black Xs inside cells from a flat G-15 first frame."""
    im = np.asarray(image.convert("RGB")).astype(int)
    h, w = im.shape[:2]
    blocked, starts, goals = set(), [], []
    for y in range(10):
        for x in range(10):
            region = im[
                round((y + 0.1) * h / 10) : round((y + 0.9) * h / 10),
                round((x + 0.1) * w / 10) : round((x + 0.9) * w / 10),
            ]
            r, g, b = np.moveaxis(region, -1, 0)
            if ((b > 150) & (b - r > 100) & (b - g > 60)).mean() > 0.10:
                starts.append((x, y))
            if ((r > 170) & (r - g > 90) & (r - b > 90)).mean() > 0.15:
                goals.append((x, y))
            if (region.max(axis=-1) < 100).mean() > 0.03:
                blocked.add((x, y))
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError(f"Ambiguous start or goal: {starts}, {goals}")
    return starts[0], goals[0], blocked


def mark_route(image, route):
    marked = image.copy()
    pen = ImageDraw.Draw(marked)
    centers = [tuple(round(v * SIZE / 1024) for v in grid.centre(c)) for c in route]
    for (x, y), (u, v) in zip(centers, centers[1:]):
        for k in (0.26, 0.5, 0.74):
            px, py = round(x + k * (u - x)), round(y + k * (v - y))
            pen.ellipse((px - 2, py - 2, px + 2, py + 2), fill=(146, 46, 193))
    return marked


def make_cases(out):
    shards = audit["REPO"] / "outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet.by-family"
    thresholds = iter((1000, 6000))
    threshold = next(thresholds)
    cases = []
    for media, _, params in audit["rows"](shards, "G-15"):
        if int(media) < threshold:
            continue
        start, end = tuple(params["start"]), tuple(params["end"])
        old = set(map(tuple, params["obstacles"]))
        original = grid.bfs_path(start, end, old, "LUDR")
        if not 5 <= len(original) - 1 <= 7 or grid.count_shortest(start, end, old) != 1:
            continue
        match = None
        for dst in original[1:-1]:
            for src in sorted(old):
                edited = old - {src} | {dst}
                if grid.count_shortest(start, end, edited) != 1:
                    continue
                alternate = grid.bfs_path(start, end, edited, "LUDR")
                if len(alternate) == len(original) and alternate[1] != original[1]:
                    match = (edited, alternate)
                    break
            if match:
                break
        if not match:
            continue
        edited, alternate = match
        for label, blocks, path, sibling in (
            ("original", old, original, alternate),
            ("edited", edited, alternate, original),
        ):
            rec = g15.build(
                SourceClip("G-15", media, "", PROMPT, dict(params, obstacles=sorted(blocks)))
            )
            image = raster.render(rec, 0, SIZE)
            observed = public_layout(image)
            assert observed == (start, end, blocks)
            assert grid.bfs_path(*observed, "LUDR") == path
            name = f"{media}-{label}"
            dest = out / name
            dest.mkdir(parents=True, exist_ok=True)
            image.save(dest / "plain.png")
            plans = {}
            for kind, route in (("correct", path), ("sibling", sibling)):
                mark_route(image, route).save(dest / f"{kind}.png")
                vocab = {(1, 0): "right", (-1, 0): "left", (0, -1): "up", (0, 1): "down"}
                plans[kind] = [vocab[b[0] - a[0], b[1] - a[1]] for a, b in zip(route, route[1:])]
            cases.append(
                dict(
                    name=name,
                    start=start,
                    end=end,
                    obstacles=sorted(blocks),
                    route=path,
                    sibling=sibling,
                    plans=plans,
                )
            )
        threshold = next(thresholds, None)
        if threshold is None:
            break
    assert len(cases) == 4
    (out / "cases.json").write_text(json.dumps(dict(prompt=PROMPT, cases=cases), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    make_cases(parser.parse_args().out)
