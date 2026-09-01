#!/usr/bin/env python3
"""Bake Infinigen asset factories to reusable .blend / .obj files.

Infinigen pins ``bpy==4.2.0`` and ``python==3.11``; our renderer runs on standalone
Blender 4.3.2. That version gap is why this is a SEPARATE offline step rather than an
import inside the renderer: asset synthesis happens once here, the results land on the PVC
as ordinary mesh files, and the renderer loads them like any other asset. Mesh files cross
the version boundary; a live ``import infinigen`` would not.

This calls the factory API directly rather than going through
``infinigen_examples.generate_individual_assets``. That script wants ``gin`` configuration
files and a slurm-shaped argument surface, none of which buys us anything when all we need
is "build one plant and write it to disk".

Each asset is written three ways:

* ``<name>.blend`` -- keeps Infinigen's shader graphs, which are a real part of why its
  organics read as organic. Blender appends forward across 4.2 -> 4.3.
* ``<name>.obj`` -- portable geometry, used if the append path ever fails.
* an entry in ``manifest.json`` recording the world-space bounding box, so the renderer can
  scale each asset to the footprint the latent state dictates instead of guessing. Answer
  preservation depends on the footprint, never on the mesh inside it.

Example::

    python scripts/themes/bake_infinigen_assets.py \\
        --factory infinigen.assets.objects.monocot.MaizeMonocotFactory \\
        --factory infinigen.assets.objects.trees.BushFactory \\
        --variants 3 --output-root /outputs/assets/infinigen
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import logging
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class BakedAsset:
    """One generated asset and the geometry facts the renderer needs about it."""

    factory: str
    name: str
    seed: int
    blend: str
    obj: str
    dimensions: list[float]
    bound_min: list[float]
    bound_max: list[float]
    vertices: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--factory",
        action="append",
        required=True,
        help="dotted path, e.g. infinigen.assets.objects.monocot.MaizeMonocotFactory",
    )
    parser.add_argument("--variants", type=int, default=3)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--seed-base", type=int, default=20260901)
    return parser.parse_args()


def reset_scene() -> None:
    """Empty the file so one asset's geometry cannot leak into the next one's export."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)


def descendants(obj) -> list:
    """Return ``obj`` and every child under it.

    Infinigen returns a single object, but plants routinely parent leaves and tassels to
    the stalk. Exporting only the returned object would silently ship a bare stem.
    """
    out = [obj]
    stack = list(obj.children)
    while stack:
        node = stack.pop()
        out.append(node)
        stack.extend(node.children)
    return out


def measure(objects: list) -> tuple[list[float], list[float], int]:
    """World-space bounding box and vertex count over a group of objects."""
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    verts = 0
    for obj in objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        verts += len(obj.data.vertices)
        for corner in obj.bound_box:
            world = obj.matrix_world @ __import__("mathutils").Vector(corner)
            for axis in range(3):
                lo[axis] = min(lo[axis], world[axis])
                hi[axis] = max(hi[axis], world[axis])
    if verts == 0:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0
    return lo, hi, verts


def bake_one(factory_path: str, index: int, seed: int, out_dir: Path) -> BakedAsset | None:
    """Generate a single asset from one factory and write it to disk."""
    import bpy

    module_path, _, class_name = factory_path.rpartition(".")
    module = importlib.import_module(module_path)
    factory_cls = getattr(module, class_name)

    reset_scene()
    # The factory constructors are not uniform. AssetFactory takes `factory_seed`, but the
    # tree family takes a positional `seed` -- BushFactory.__init__(self, seed, coarse=...)
    # -- and passing the wrong one raises before any geometry is built. Measured: all three
    # BushFactory variants failed with "missing 1 required positional argument: 'seed'"
    # while MaizeMonocotFactory baked fine in the same run.
    params = inspect.signature(factory_cls.__init__).parameters
    if "factory_seed" in params:
        factory = factory_cls(factory_seed=seed)
    else:
        factory = factory_cls(seed)
    # distance=0 is passed explicitly so spawn_asset never reaches
    # detail.scatter_res_distance(), which is gin-configurable and raises when the example
    # scripts' gin files have not been loaded.
    obj = factory.spawn_asset(i=index, distance=0)
    if obj is None:
        logger.warning("%s produced no object at seed %d", factory_path, seed)
        return None

    group = [o for o in descendants(obj) if o.type == "MESH" and o.data is not None]
    if not group:
        logger.warning("%s seed %d produced no mesh geometry", factory_path, seed)
        return None

    # JOIN before saving, and this is not tidiness. `bpy.ops.wm.append(filename=...)` on
    # the consumer side appends the NAMED object and its data dependencies; a child object
    # is not a dependency of its parent, so a plant saved as stem + leaves would come back
    # as a bare stem. Collapsing to one object makes append-by-name complete, and matches
    # the one-joined-mesh contract maize_plant_template already sets for instancing.
    bpy.ops.object.select_all(action="DESELECT")
    for node in group:
        node.select_set(True)
    bpy.context.view_layer.objects.active = group[0]
    if len(group) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object

    lo, hi, verts = measure([obj])
    if verts == 0:
        logger.warning("%s seed %d joined to empty geometry", factory_path, seed)
        return None

    name = f"{class_name}_{index:02d}"
    obj.name = name
    out_dir.mkdir(parents=True, exist_ok=True)
    blend_path = out_dir / f"{name}.blend"
    obj_path = out_dir / f"{name}.obj"

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.wm.obj_export(
        filepath=str(obj_path), export_selected_objects=True, export_materials=True
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    logger.info(
        "%s seed=%d  verts=%d  dims=%.2f x %.2f x %.2f",
        name,
        seed,
        verts,
        hi[0] - lo[0],
        hi[1] - lo[1],
        hi[2] - lo[2],
    )
    return BakedAsset(
        factory=factory_path,
        name=name,
        seed=seed,
        blend=str(blend_path),
        obj=str(obj_path),
        dimensions=[hi[i] - lo[i] for i in range(3)],
        bound_min=lo,
        bound_max=hi,
        vertices=verts,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()

    baked: list[BakedAsset] = []
    failures: list[dict[str, str]] = []
    for factory_path in args.factory:
        short = factory_path.rpartition(".")[2]
        out_dir = args.output_root / short
        for index in range(args.variants):
            seed = args.seed_base + index
            try:
                asset = bake_one(factory_path, index, seed, out_dir)
            except Exception as exc:  # noqa: BLE001 - one bad factory must not lose the run
                logger.exception("%s variant %d failed", factory_path, index)
                failures.append({"factory": factory_path, "index": str(index), "error": str(exc)})
                continue
            if asset is not None:
                baked.append(asset)

    args.output_root.mkdir(parents=True, exist_ok=True)
    manifest = args.output_root / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "assets": [a.to_dict() for a in baked],
                "failures": failures,
                "variants_requested": args.variants,
            },
            indent=2,
        )
    )
    logger.info("baked %d asset(s); %d failure(s); wrote %s", len(baked), len(failures), manifest)

    # Fail loudly on an empty bake. The first attempt at this step "Completed" green while
    # producing zero files, because every factory failed inside a `|| continue`.
    #
    # Per FACTORY, not just overall: the second attempt baked three maize plants and zero
    # bushes and still exited 0, which reads as success and leaves the missing half to be
    # discovered by a downstream job.
    empty = [f for f in args.factory if not any(a.factory == f for a in baked)]
    if empty:
        for factory_path in empty:
            logger.error("factory produced nothing: %s", factory_path)
        sys.exit(1)


if __name__ == "__main__":
    main()
