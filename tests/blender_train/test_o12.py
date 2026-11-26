"""O-12 design-constant tests (v4 framing)."""

from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).parents[2]
DESIGN = ROOT / "src/think_gen/blender_train/blender/designs/o12.py"
SHAPES = ROOT / "src/think_gen/blender_train/adapters/data/o12_shapes.json"
VENDOR_S = 12 / 1024  # review_objects.S: world units per source px in the eval builder
COL_PITCH = 3.65  # review_new_scenes.analogy column spacing (three columns)
SIZE = 512
MIN_SPAN = 24  # verify.MIN_SPAN


def design_constant(name: str):
    tree = ast.parse(DESIGN.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    raise KeyError(name)


def extents() -> dict[str, tuple[float, float]]:
    shapes = json.loads(SHAPES.read_text())["scale_1_polygons_px"]
    out = {}
    for k, pts in shapes.items():
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out[k] = (max(xs) - min(xs), max(ys) - min(ys))
    return out


def test_framing_small_heart_legible_and_wide_cells_in_frame() -> None:
    """bulk1: a 0.7 heart spanned 21-22 px under the eval's 14.05 ortho scale."""
    ortho = design_constant("ORTHO_SCALE")
    px_per_world = SIZE / ortho
    ext = extents()
    smallest = min(max(w, h) for w, h in ext.values())
    assert smallest == max(ext["heart"])
    # the top camera is tilted, so x carries the heart's span: 0.7 x 70 px
    assert 0.7 * ext["heart"][0] * VENDOR_S * px_per_world >= MIN_SPAN + 1
    widest = max(w for w, _ in ext.values()) * 1.8 * VENDOR_S / 2
    assert COL_PITCH + widest <= ortho / 2 - 0.4  # >= ~18 px to the frame edge
