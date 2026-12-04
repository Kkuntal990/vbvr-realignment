"""Quality gate, scoring half: score campaign predictions and controls on the abstract twins.

Runs through the real VBVR-EvalKit-natural worker path (``run_natural_adapter_controls``) with
the unchanged upstream scorers, under two backends:

- ``hybrid`` -- VBVR-Pro scorer for the 73 validated tasks, original scorer for the other 27
  (the campaign's scoring backend), and
- ``v1``     -- the original VBVR-Bench scorer for every task (the backend behind our earlier
  A14B reference numbers).

Controls per selected item (selection = abstract items with a ready prediction in any
``--receipts`` tree):

- ``self``             the reference video at native geometry (positive; ceiling is not 1.0),
- ``campaign_format``  the reference re-encoded exactly as a generated video arrives:
                       384 x 384, 24 fps, ``frames_for(duration)`` frames (8n+1, last frame
                       held), H.264 CRF 18. A drop from ``self`` is a pipeline/format defect,
                       not a model error,
- ``frozen``           first frame held (negative),
- ``next_instance``    the next sample's reference (mismatch probe, not always wrong),
- ``model:<cid>``      the real predictions of each configuration.

Writes ``<out>/<backend>/...`` (runner layout) and ``<out>/scores.jsonl`` (one row per
item x control x backend). Scores are not printed, so whoever adjudicates the blind visual
review stays blind to them.

Run with VBVR-EvalKit-natural's ``.venv-legacy`` interpreter (the runner's own environment);
the scorer backend runs in ``--backend-python`` (``.venv-ocr``, which has EasyOCR).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

EVALKIT = Path("/mnt/win2/kkokate/svcl-projects/VBVR-EvalKit-natural")
sys.path.insert(0, str(EVALKIT))
sys.path.insert(0, str(EVALKIT / "scripts"))

from run_natural_adapter_controls import (  # noqa: E402
    model_predictions,
    next_instance_predictions,
    run_control,
)
from vbvr_domains.controls import frozen_predictions  # noqa: E402
from vbvr_domains.io import atomic_json  # noqa: E402
from vbvr_domains.predictions import reference_predictions  # noqa: E402
from vbvr_domains.schema import load_manifest  # noqa: E402


def frames_for(duration: float) -> int:
    """Campaign duration policy: ceil to 8n+1 frames at 24 fps, never shortening."""
    return 8 * math.ceil((math.ceil(duration * 24) - 1) / 8) + 1


def campaign_format_predictions(records: list[dict], root: Path, cache: Path) -> list[dict]:
    """Reference re-encoded in the generated-video format (see module docstring)."""
    import hashlib

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("ffmpeg is required for the campaign_format control")
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in records:
        frames = frames_for(float(r["media"]["duration_seconds"]))
        spec = f"campaign_format/1|{r['video']['sha256']}|384|24|{frames}|crf18"
        out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}.mp4"
        if not out.is_file():
            tmp = out.with_suffix(".partial.mp4")
            subprocess.run(
                [
                    ffmpeg,
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(root / r["video"]["path"]),
                    "-vf",
                    "fps=24,scale=384:384:flags=lanczos,tpad=stop_mode=clone:stop_duration=2",
                    "-frames:v",
                    str(frames),
                    "-an",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "18",
                    "-pix_fmt",
                    "yuv420p",
                    str(tmp),
                ],
                check=True,
                timeout=300,
            )
            tmp.replace(out)
        rows.append(
            {
                "record_id": r["record_id"],
                "status": "ready",
                "control": "campaign_format",
                "video_path": str(out.resolve()),
                "video_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                "prompt_sha256": r["prompt_sha256"],
                "first_frame_sha256": r["first_frame"]["sha256"],
            }
        )
    return rows


def native_view(rows: list[dict], by_id: dict[str, dict], cache: Path, suffix: str) -> list[dict]:
    """Re-encode predictions at the reference's own geometry, frame rate and frame count.

    Data access only (the scorer and its arithmetic are unchanged): the upstream scorers
    were written for videos at the reference geometry, and gate 1 measured that a 384 px /
    24 fps view of the reference itself loses score in 16 families (amendment 2).
    """
    import hashlib

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("ffmpeg is required for --native-view")
    cache.mkdir(parents=True, exist_ok=True)
    out_rows = []
    for row in rows:
        r = by_id[row["record_id"]]
        w, h = int(r["media"]["width"]), int(r["media"]["height"])
        fps, n = r["media"]["fps"], int(r["media"]["frames"])
        spec = f"native/1|{row['video_sha256']}|{w}x{h}|{fps}|{n}|crf18"
        out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}.mp4"
        if not out.is_file():
            tmp = out.with_suffix(".partial.mp4")
            vf = f"scale={w}:{h}:flags=lanczos,fps={fps},tpad=stop_mode=clone:stop_duration=2"
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-i", row["video_path"], "-vf", vf]
                + ["-frames:v", str(n), "-an", "-c:v", "libx264", "-crf", "18"]
                + ["-pix_fmt", "yuv420p", str(tmp)],
                check=True,
                timeout=600,
            )
            tmp.replace(out)
        out_rows.append(
            {
                **row,
                "control": row["control"].replace("model:", "model_native:")
                if row["control"].startswith("model:")
                else row["control"] + suffix,
                "video_path": str(out.resolve()),
                "video_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            }
        )
    return out_rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True, help="abstract manifest.json")
    p.add_argument("--receipts", action="append", required=True, metavar="CID=DIR")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--backend", action="append", default=None, choices=["hybrid", "v1"])
    p.add_argument("--controls", default="self,campaign_format,frozen,next_instance")
    p.add_argument("--backend-python", default=str(EVALKIT / ".venv-ocr" / "bin" / "python"))
    p.add_argument("--workers", type=int, default=4)
    p.add_argument(
        "--native-view",
        action="store_true",
        help="score campaign_format and model predictions re-encoded at the reference geometry, "
        "fps and frame count (controls renamed campaign_format_native / model_native:<cid>)",
    )
    args = p.parse_args()
    backends = args.backend or ["hybrid", "v1"]
    wanted = set(args.controls.split(","))

    manifest = load_manifest(args.manifest)
    if manifest["domain"] != "abstract":
        raise SystemExit("the gate scores the abstract twins only")
    root = Path(manifest["source"]["root"])
    models = {}
    for spec in args.receipts:
        cid, _, folder = spec.partition("=")
        models[cid] = model_predictions(manifest["records"], cid, Path(folder))
    covered = {row["record_id"] for rows in models.values() for row in rows}
    selected = [r for r in manifest["records"] if r["record_id"] in covered]
    # next_instance needs the family's other samples; draw them from the full manifest but
    # keep only rows for the selected items.
    sel_ids = {r["record_id"] for r in selected}
    families = {r["family"] for r in selected}
    family_records = [r for r in manifest["records"] if r["family"] in families]
    controls: dict[str, list[dict]] = {}
    if "self" in wanted:
        controls["self"] = reference_predictions({**manifest, "records": selected}, root)
    if "campaign_format" in wanted:
        controls["campaign_format"] = campaign_format_predictions(
            selected, root, args.out / "cache" / "campaign_format"
        )
    if "frozen" in wanted:
        controls["frozen"] = frozen_predictions(
            {**manifest, "records": selected}, root, args.out / "cache" / "frozen"
        )
    if "next_instance" in wanted:
        controls["next_instance"] = [
            row
            for row in next_instance_predictions(family_records, root)
            if row["record_id"] in sel_ids
        ]
    for cid, rows in models.items():
        controls[f"model:{cid}"] = rows
    if args.native_view:
        by_id = {r["record_id"]: r for r in selected}
        native = {}
        for kind, rows in controls.items():
            if kind == "campaign_format" or kind.startswith("model:"):
                new = native_view(rows, by_id, args.out / "cache" / "native", "_native")
                native[new[0]["control"]] = new
        controls = native

    args.out.mkdir(parents=True, exist_ok=True)
    rows_out = []
    for backend in backends:
        for kind, predictions in controls.items():
            ids = {row["record_id"] for row in predictions}
            records = [r for r in selected if r["record_id"] in ids]
            folder = args.out / backend / kind.replace(":", "_")
            path = folder / "manifest.json"
            folder.mkdir(parents=True, exist_ok=True)
            atomic_json(path, {**manifest, "records": records})
            results = run_control(
                path, predictions, folder, backend, args.backend_python, root, args.workers
            )
            counts = Counter(res["status"] for res in results)
            print(json.dumps({"backend": backend, "control": kind, "status": dict(counts)}))
            for res in results:
                details = (res.get("details") or {}).get("task_specific_details") or {}
                rows_out.append(
                    {
                        "backend": backend,
                        "control": kind,
                        "record_id": res["record_id"],
                        "family": res["family"],
                        "status": res["status"],
                        "score": res.get("score"),
                        "evaluator": details.get("evaluator") or res.get("evaluator"),
                        "error": (res.get("error") or "")[:300] or None,
                    }
                )
    with (args.out / "scores.jsonl").open("w") as fh:
        for row in rows_out:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    print(json.dumps({"rows": len(rows_out), "items": len(selected)}))


if __name__ == "__main__":
    main()
