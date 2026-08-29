"""Build a natural clip whose motion comes from the solver, not from an easing curve.

The polyline is byte-identical to the analytic one, so the answer is preserved by
construction; only the arc length reached at each frame changes.  Output goes to
``controls/natural_som.mp4`` so the existing frozen controls are never disturbed and the
two can be gated against each other.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import som_solve  # noqa: E402
from ccnf_make_natural_controls import (  # noqa: E402
    BALL_REST_FRAMES,
    NUM_FRAMES,
    _slide_ball,
    inpaint,
    paste_layer,
    rect_mask,
    write_clip,
)
from gate_ccnf import ItemInputs, expected_path, load_inputs  # noqa: E402

logger = logging.getLogger(__name__)

SOM_NAME = "natural_som.mp4"


def domino_geometry(inputs: ItemInputs) -> tuple[dict[int, dict], float, float]:
    """The row's bodies, its centre-to-centre pitch, and the body height, all in px.

    A body pivoting about its base edge reaches its neighbour when ``L sin(theta)``
    equals the pitch, which is what sets the cascade's stagger.
    """
    bodies = {
        int(str(o["name"]).rsplit("_", 1)[-1]): o
        for o in inputs.objects
        if str(o.get("name", "")).startswith("domino")
    }
    if len(bodies) < 2:
        raise ValueError("a cascade needs at least two bodies in the layout")
    boxes = [bodies[k]["bbox"] for k in sorted(bodies)]
    centres = sorted((b[0] + b[2]) / 2.0 for b in boxes)
    pitch = float(np.median(np.diff(centres)))
    height = float(np.median([b[3] - b[1] for b in boxes]))
    return bodies, pitch, height


def solve_for(inputs: ItemInputs, n_frames: int) -> som_solve.MotionSolution:
    """The physics model that applies to this family."""
    if inputs.family == "O-32":
        return som_solve.solve_rail_climb(
            expected_path(inputs), n_frames, rest_frames=BALL_REST_FRAMES
        )
    if inputs.family == "O-15":
        return som_solve.solve_billiard(expected_path(inputs), n_frames)
    if inputs.family == "O-24":
        bodies, pitch, height = domino_geometry(inputs)
        fallen = [int(i) for i in inputs.expected.get("fallen", [1, 2])]
        direction = -1 if str(inputs.expected.get("fall_direction", "right")) == "left" else 1
        defects = som_solve.validate_cascade_staging(
            {k: v["bbox"] for k, v in bodies.items()}, fallen, direction
        )
        if defects:
            raise ValueError(
                "staging is not physically realisable, so no solve can reproduce the "
                "stated answer: " + "; ".join(defects)
            )
        return som_solve.solve_cascade(len(bodies), pitch, height, n_frames, fallen=fallen)
    raise ValueError(f"no solver-owned motion model for family {inputs.family}")


def build_cascade_frames(
    inputs: ItemInputs, solution: som_solve.MotionSolution, n_frames: int
) -> tuple[list[np.ndarray], dict[str, Any]]:
    """Composite a toppling row, reading each body's angle straight off the solver.

    Mirrors ``ccnf_make_natural_controls.build_o24`` -- same plate, same inpaint, same
    pivot and paste order -- and differs only in where the angle comes from: the rigid
    pendulum instead of a ``smoothstep`` ease.
    """
    plate = inputs.plate
    shape = plate.shape[:2]
    bodies, _, _ = domino_geometry(inputs)
    fallen = [int(i) for i in inputs.expected.get("fallen", [1, 2])]
    direction = -1 if str(inputs.expected.get("fall_direction", "right")) == "left" else 1
    bg = plate.copy()
    for index in fallen:
        bg = inpaint(bg, rect_mask(shape, bodies[index]["bbox"]))
    frames: list[np.ndarray] = []
    for t in range(n_frames):
        canvas = bg.copy()
        for index in sorted(fallen, reverse=True):
            obj = bodies[index]
            x0, y0, x1, y1 = obj["bbox"]
            angle = float(solution.angles[index][min(t, n_frames - 1)])
            pivot = (float(x1), float(y1)) if direction >= 0 else (float(x0), float(y1))
            matrix = cv2.getRotationMatrix2D(pivot, -direction * angle, 1.0)
            layer = np.zeros_like(plate)
            mask = rect_mask(shape, obj["bbox"])
            layer[mask] = plate[mask]
            canvas = paste_layer(canvas, layer, mask, matrix)
        frames.append(canvas)
    return frames, {"timing": "solver", "bodies": sorted(fallen)}


def build_som(
    input_dir: Path, n_frames: int = NUM_FRAMES, force: bool = False
) -> tuple[Path, dict[str, Any]]:
    """Write ``controls/natural_som.mp4`` for one item and return it with its metadata."""
    input_dir = Path(input_dir)
    inputs = load_inputs(input_dir)
    target = input_dir / "controls" / SOM_NAME
    if target.exists() and not force:
        return target, {"built": False, "source": "existing"}
    solution = solve_for(inputs, n_frames)
    if inputs.family == "O-24":
        frames, meta = build_cascade_frames(inputs, solution, n_frames)
    else:
        rest = BALL_REST_FRAMES if inputs.family == "O-32" else 0
        frames, meta = _slide_ball(
            inputs, n_frames, ease_out=False, rest_frames=rest, arc_lengths=solution.arc_length
        )
    write_clip(frames, target)
    payload = {"built": True, "frames": len(frames), "solution": solution.to_dict(), **meta}
    (input_dir / "controls" / "natural_som.json").write_text(json.dumps(payload, indent=2))
    logger.info("%s: wrote %s (%s)", inputs.family, target, som_solve.summarise(solution))
    return target, payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-root", type=Path, default=Path("outputs/natural-alt/input"))
    parser.add_argument("--family", nargs="*", default=["O-24", "O-32__physics_ramp", "O-15"])
    parser.add_argument("--frames", type=int, default=NUM_FRAMES)
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    for key in args.family:
        path, meta = build_som(args.input_root / key, args.frames, args.force)
        sol = meta.get("solution", {})
        logger.info(
            "%s -> %s (%s, %s free parameters)",
            key,
            path,
            sol.get("model", "cached"),
            sol.get("params", {}).get("free_parameters", "-"),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
