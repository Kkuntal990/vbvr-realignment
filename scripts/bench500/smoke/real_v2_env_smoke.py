#!/usr/bin/env python3
"""Smoke-render real-v2 environments with no objects and check the play area's lightness class.

For each ``<environment>:<class>[:<camera>]`` a zero-layer state and a v2 plan are written, the
real engine renders one 512 px frame through Blender (``--probe``, CPU), the first frame is
copied to ``<out>/env_<id>.png`` and the play area's mean CIE L* (the central half of the frame:
the play area spans ``coverage`` 0.82 of each side) is checked against the class band --
D <= 20 + 8, P >= 85 - 8, C within 12 of the registry target. The +/- 8 L* is the rendering
allowance for lighting and exposure on top of an albedo-defined class; the measured values are
reported, never rounded into the band. Also asserts the v2 outputs exist: ``geometry.npz``,
``render.json.environment`` and ``render.json.objects``.

Run::

    .venv/bin/python scripts/bench500/smoke/real_v2_env_smoke.py \\
        --envs billiards_table:C craft_table:D workbench:P:side \\
        --out outputs/bench500-blender/real-v2/smoke
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))

import environments as envs  # noqa: E402

DEFAULT_BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
DEFAULT_ASSETS = REPO / "outputs" / "bench500-blender" / "assets-local" / "theme-real-v3"
ENGINE = HERE.parent / "blender_engine.py"
RENDER_TOLERANCE_L = 8.0
C_TOLERANCE_L = 12.0
CENTRAL_FRACTION = 0.5


def zero_state(size: int, view: str) -> dict[str, Any]:
    """A ``bench500-state/v1`` state with no layers: one frame, uniform background."""
    return {
        "schema": "bench500-state/v1",
        "family": "ENV",
        "sample": "smoke",
        "split": "smoke",
        "source": "none",
        "source_sha256": "none",
        "width": size,
        "height": size,
        "fps": 16.0,
        "frames": 1,
        "background": {"rgb": [255, 255, 255], "kind": "uniform"},
        "palette": [{"id": 0, "rgb": [255, 255, 255], "frac": 1.0}],
        "static_layers": [],
        "tracks": [],
        "events": [],
        "roundtrip": {"mean_iou": 1.0, "min_iou": 1.0, "worst_frame": 0, "pass": True},
        "view": view,
    }


def v2_plan(env_id: str, cls: str, camera: str, size: int, state_path: Path, samples: int) -> dict:
    """The smallest v2 plan: ``environment`` + ``surface_class``; no bindings, no dressing."""
    view = "side" if camera == "side" else "top_down"
    return {
        "schema": "bench500-plan/v1",
        "family": "ENV",
        "sample": "smoke",
        "domain_index": 0,
        "domain_key": f"env_{env_id}_{cls.lower()}_{camera}",
        "seed": 1,
        "status": "ready",
        "state": str(state_path),
        "output": {"width": size, "height": size, "fps": 16.0, "frames": 1},
        "view": view,
        "camera": {"mode": camera, "tilt_deg": 0.0, "azimuth_deg": 0.0, "focal_mm": 105.0},
        "environment": {"id": env_id},
        "surface_class": cls,
        "world": {},
        "bindings": [],
        "unbound": [],
        "render": {"engine": "cycles", "samples": samples, "denoise": True},
    }


def mean_lightness(png: Path, fraction: float = CENTRAL_FRACTION) -> dict[str, float]:
    """Mean and median CIE L* over the central ``fraction`` of the frame."""
    from PIL import Image

    image = np.asarray(Image.open(png).convert("RGB"), dtype=np.float64) / 255.0
    h, w = image.shape[:2]
    y0, y1 = int(h * (0.5 - fraction / 2)), int(h * (0.5 + fraction / 2))
    x0, x1 = int(w * (0.5 - fraction / 2)), int(w * (0.5 + fraction / 2))
    crop = image[y0:y1, x0:x1]
    lin = np.where(crop <= 0.04045, crop / 12.92, ((crop + 0.055) / 1.055) ** 2.4)
    y = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    l_star = np.vectorize(envs.l_from_y)(y)
    mean_rgb = crop.reshape(-1, 3).mean(axis=0) * 255.0
    return {
        "mean_l": round(float(l_star.mean()), 2),
        "median_l": round(float(np.median(l_star)), 2),
        "mean_rgb": [round(float(v), 1) for v in mean_rgb],
        "chroma": round(envs.chroma_of([int(round(v)) for v in mean_rgb]), 2),
    }


def class_band(cls: str, target: float) -> tuple[float, float]:
    """``(low, high)`` rendered L* band for a class (registry band + the render allowance)."""
    if cls == "D":
        return 0.0, envs.D_MAX_L + RENDER_TOLERANCE_L
    if cls == "P":
        return envs.P_MIN_L - RENDER_TOLERANCE_L, 100.0
    return target - C_TOLERANCE_L, target + C_TOLERANCE_L


def run_one(
    spec: str, out: Path, blender: str, assets: Path, size: int, samples: int, threads: int
) -> dict[str, Any]:
    parts = spec.split(":")
    env_id, cls = parts[0], parts[1] if len(parts) > 1 else "D"
    camera = parts[2] if len(parts) > 2 else "top_down"
    work = out / f"{env_id}_{cls}_{camera}"
    work.mkdir(parents=True, exist_ok=True)
    view = "side" if camera == "side" else "top_down"
    state_path = work / "state.json"
    state_path.write_text(json.dumps(zero_state(size, view), indent=1))
    plan_path = work / "plan.json"
    plan_path.write_text(
        json.dumps(v2_plan(env_id, cls, camera, size, state_path, samples), indent=1)
    )
    render_dir = work / "render"
    cmd = [
        blender, "-b", "--python-exit-code", "1", "--python", str(ENGINE), "--",
        "--plan", str(plan_path), "--out", str(render_dir), "--assets-root", str(assets),
        "--probe", "--device", "cpu", "--overwrite", "--samples", str(samples),
        "--threads", str(threads),
    ]  # fmt: skip
    started = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    (work / "engine.log").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr)
    result: dict[str, Any] = {
        "spec": spec,
        "environment": env_id,
        "surface_class": cls,
        "camera": camera,
        "rc": proc.returncode,
        "seconds": round(time.time() - started, 1),
        "checks": {},
    }
    render_json = render_dir / "render.json"
    record = json.loads(render_json.read_text()) if render_json.is_file() else {}
    result["render_status"] = record.get("status")
    if record.get("status") != "probe":
        result["error"] = record.get("error") or proc.stderr[-2000:]
        result["ok"] = False
        return result
    env_rec = record.get("environment") or {}
    surface = env_rec.get("surface") or {}
    target = float(surface.get("value_target_l") or 0.0)
    png = render_dir / "probe_first.png"
    dest = out / f"env_{env_id}.png"
    if len(parts) > 1 and any(s.startswith(env_id + ":") and s != spec for s in SPECS_SEEN):
        dest = out / f"env_{env_id}_{cls}_{camera}.png"
    shutil.copy2(png, dest)
    measured = mean_lightness(png)
    low, high = class_band(cls, target)
    checks = result["checks"]
    checks["lightness_in_band"] = low <= measured["mean_l"] <= high
    checks["geometry_npz"] = (render_dir / "geometry.npz").is_file()
    checks["render_json_environment"] = bool(env_rec)
    checks["render_json_objects"] = isinstance(record.get("objects"), list)
    checks["kit_built"] = int(((env_rec.get("kit") or {}).get("built")) or 0) > 0
    checks["hdri_selected"] = bool((record.get("lights") or {}).get("hdri"))
    result.update(
        {
            "png": str(dest),
            "measured": measured,
            "band": [low, high],
            "value_target_l": target,
            "expected_rgb": surface.get("expected_rgb"),
            "hdri": (record.get("lights") or {}).get("hdri"),
            "hdri_reason": ((record.get("lights") or {}).get("hdri_selection") or {}).get("reason"),
            "kit": {
                k: (env_rec.get("kit") or {}).get(k)
                for k in ("built", "dropped", "dropped_intruding")
            },
            "exposure_stops": ((record.get("realism") or {}).get("auto_exposure") or {}).get(
                "exposure_stops"
            ),
            "ok": all(checks.values()),
        }
    )
    return result


SPECS_SEEN: list[str] = []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--envs", nargs="+", default=["billiards_table:C", "craft_table:D", "workbench:P:side"]
    )
    parser.add_argument("--out", type=Path, default=REPO / "outputs/bench500-blender/real-v2/smoke")
    parser.add_argument("--blender", default=DEFAULT_BLENDER)
    parser.add_argument("--assets-root", type=Path, default=DEFAULT_ASSETS)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    SPECS_SEEN.extend(args.envs)
    args.out.mkdir(parents=True, exist_ok=True)
    results = [
        run_one(
            spec, args.out, args.blender, args.assets_root, args.size, args.samples, args.threads
        )
        for spec in args.envs
    ]
    report = {"schema": "bench500-real-v2-env-smoke/v1", "results": results}
    (args.out / "smoke_report.json").write_text(json.dumps(report, indent=1) + "\n")
    for r in results:
        print(json.dumps({k: v for k, v in r.items() if k != "error"}))
        if r.get("error"):
            print("  ERROR:", str(r["error"])[-600:])
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
