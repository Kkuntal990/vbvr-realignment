"""Natural gate, scoring half: score campaign predictions and controls on the natural twins.

Natural counterpart of ``quality_gate_score.py`` (gate 1 scored the abstract twins only).
Runs the real VBVR-EvalKit-natural worker path with the ``hybrid-natural`` backend
(natural perception + unchanged upstream arithmetic) on a bound Blender or photoreal
manifest. Protocol: ``docs/analysis/quality-gate-natural-2026-11-30.md``.

Every receipt is checked first (``preflight``): one canonical receipt per manifest record,
the expected configuration, prompt and first-frame hashes equal to the manifest's, the
downloaded view's digest, decoded frame count and size equal to the generation record, and
the conditioning image's digest equal to the receipt's ``prepared_image_sha256``. Any
failure stops the run; every key gets an explicit status in ``<out>/preflight.json``.

Arms per item:

- ``self``                    the natural reference (positive; ceiling is not 1.0),
- ``campaign_format``         the reference through the campaign's own delivery path:
                              24 fps, ``frames_for(duration)`` frames (last frame held),
                              scaled into the content box of a black 384 square, written as
                              the generator's raw file (libx264 CRF 10 = DiffSynth
                              ``save_video(quality=8)`` via imageio-ffmpeg), then cropped to
                              the content box and re-encoded at CRF 18, exactly as the view,
- ``frozen``                  first frame held at native geometry (negative),
- ``next_instance``           next sample's reference (mismatch probe, not always wrong),
- ``model:<cid>``             the real predictions (the campaign view),
- with ``--native-view``, ``campaign_format_native`` and ``model_native:<cid>``: the same
  videos taken to the reference's width, height, fps and frame count by an
  ENDPOINT-PRESERVING index map (output frame k = input frame round(k (G-1)/(R-1))), so the
  last generated frame is always the last scored frame. Truncating at the reference frame
  count would drop up to 7 final generated frames, where a late answer may appear.

Writes ``<out>/<control>/...`` (runner layout) and ``<out>/scores.jsonl``. Scores are not
printed, so the adjudicator of the blind review stays blind to them.

Run with VBVR-EvalKit-natural's ``.venv-legacy`` interpreter; the scorer runs in
``--backend-python`` (``.venv-ocr``: O-29, O-33, G-13 and G-16 read printed digits).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from quality_gate_score import EVALKIT, frames_for  # noqa: E402
from run_natural_adapter_controls import (  # noqa: E402
    next_instance_predictions,
    run_control,
)
from vbvr_domains.controls import frozen_predictions  # noqa: E402
from vbvr_domains.io import atomic_json  # noqa: E402
from vbvr_domains.predictions import reference_predictions  # noqa: E402
from vbvr_domains.schema import load_manifest  # noqa: E402

RAW_CRF, VIEW_CRF = "10", "18"  # imageio-ffmpeg: crf = int((1 - quality / 10) * 51); quality 8
THREADS = ["-threads", "2"]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe is None:
        raise SystemExit("ffmpeg is required")
    return exe


def decoded_frames(path: Path) -> int:
    cap = cv2.VideoCapture(str(path))
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return n


def receipt_path(folder: Path, r: dict) -> Path:
    return folder / "receipts" / r["domain"] / r["family"] / f"{r['sample']}.json"


def preflight(records: list[dict], cid: str, folder: Path, cond: Path) -> dict[str, dict]:
    """Per manifest record: the verified receipt, or the reasons it is unusable."""
    out = {}
    for r in records:
        path = receipt_path(folder, r)
        errors, rec = [], None
        if not path.is_file():
            errors.append("missing receipt")
        else:
            rec = json.loads(path.read_text())
            meta = rec.get("view_meta") or {}
            checks = {
                "status": rec.get("status") == "ready",
                "configuration": rec.get("configuration") == cid,
                "record_id": rec.get("record_id") == r["record_id"],
                "prompt_sha256": rec.get("prompt_sha256") == r["prompt_sha256"],
                "first_frame_sha256": rec.get("first_frame_sha256") == r["first_frame"]["sha256"],
            }
            errors += [k for k, ok in checks.items() if not ok]
            view = Path(rec.get("view") or "")
            if not view.is_file():
                errors.append("view file missing")
            else:
                if sha256(view) != meta.get("sha256"):
                    errors.append("view digest")
                if decoded_frames(view) != meta.get("frames"):
                    errors.append("view decoded frame count")
                cap = cv2.VideoCapture(str(view))
                size = [
                    int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                    int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                ]
                cap.release()
                if size != list(meta.get("size") or []) or size != list(rec["content_box"][2:]):
                    errors.append("view size")
            png = cond / r["domain"] / r["family"] / f"{r['sample']}.png"
            if not png.is_file() or sha256(png) != rec.get("prepared_image_sha256"):
                errors.append("conditioning digest")
        out[r["record_id"]] = {"ok": not errors, "errors": errors, "receipt": rec}
    return out


def model_rows(records: list[dict], cid: str, checked: dict[str, dict]) -> list[dict]:
    rows = []
    for r in records:
        rec = checked[r["record_id"]]["receipt"]
        rows.append(
            {
                "record_id": r["record_id"],
                "status": "ready",
                "control": f"model:{cid}",
                "video_path": str(Path(rec["view"]).resolve()),
                "video_sha256": rec["view_meta"]["sha256"],
                "prompt_sha256": r["prompt_sha256"],
                "first_frame_sha256": r["first_frame"]["sha256"],
            }
        )
    return rows


def _unique_tmp(out: Path) -> Path:
    fd, name = tempfile.mkstemp(prefix=out.stem + ".", suffix=".partial.mp4", dir=out.parent)
    os.close(fd)
    return Path(name)


def campaign_write(src_args: list[str], frames: int, box: list[int], out: Path) -> None:
    """Campaign delivery path: 384 square raw (CRF 10) -> crop to content box -> CRF 18.

    ``src_args`` are ffmpeg input arguments plus a ``-vf`` chain that ends at the content
    box size (w x h) and 24 fps; this function pads into the 384 square at (x, y).
    """
    x, y, w, h = box
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = _unique_tmp(out)
    view = _unique_tmp(out)
    try:
        # Decode to raw RGB frames and encode from a rawvideo pipe, as imageio-ffmpeg does for
        # the generator: no colour or container metadata of the source reaches the output.
        decode = subprocess.Popen(
            [ffmpeg(), "-v", "error", *src_args[:-1]]
            + [f"{src_args[-1]},pad=384:384:{x}:{y}:black"]
            + ["-frames:v", str(frames), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", *THREADS]
            + ["-"],
            stdout=subprocess.PIPE,
        )
        subprocess.run(
            [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-vcodec", "rawvideo"]
            + ["-s", "384x384", "-pix_fmt", "rgb24", "-r", "24.00", "-i", "-", "-an"]
            + ["-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", RAW_CRF, *THREADS, str(raw)],
            stdin=decode.stdout,
            check=True,
            timeout=600,
        )
        decode.stdout.close()
        if decode.wait(timeout=60) != 0:
            raise RuntimeError(f"decoding failed for {out.name}")
        subprocess.run(
            [ffmpeg(), "-v", "error", "-y", "-i", str(raw), "-vf", f"crop={w}:{h}:{x}:{y}"]
            + ["-an", "-c:v", "libx264", "-crf", VIEW_CRF, "-pix_fmt", "yuv420p", *THREADS]
            + [str(view)],
            check=True,
            timeout=600,
        )
        got = decoded_frames(view)
        if got != frames:
            raise RuntimeError(f"{out.name}: decoded {got} frames, expected {frames}")
        view.replace(out)
    finally:
        raw.unlink(missing_ok=True)
        view.unlink(missing_ok=True)


def campaign_format_video(video: Path, duration: float, box: list[int], cache: Path, tag: str):
    """A reference video through the campaign delivery path (cached by content)."""
    frames = frames_for(duration)
    spec = f"campaign_format_natural/2|{sha256(video)}|{box}|{frames}|crf{RAW_CRF}+{VIEW_CRF}"
    out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}{tag}.mp4"
    if not out.is_file():
        w, h = box[2], box[3]
        vf = f"fps=24,scale={w}:{h}:flags=lanczos,tpad=stop_mode=clone:stop_duration=2"
        campaign_write(["-i", str(video), "-vf", vf], frames, box, out)
    return out


def campaign_still_video(png: Path, duration: float, box: list[int], cache: Path) -> Path:
    """The conditioning image held still, through the campaign delivery path (frozen copy)."""
    frames = frames_for(duration)
    spec = f"campaign_still/1|{sha256(png)}|{box}|{frames}|crf{RAW_CRF}+{VIEW_CRF}"
    out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}.mp4"
    if not out.is_file():
        x, y, w, h = box
        vf = f"crop={w}:{h}:{x}:{y},fps=24"
        campaign_write(["-loop", "1", "-r", "24", "-i", str(png), "-vf", vf], frames, box, out)
    return out


def campaign_format_predictions(
    records: list[dict], root: Path, cache: Path, boxes: dict[str, list[int]]
) -> list[dict]:
    rows = []
    for r in records:
        out = campaign_format_video(
            root / r["video"]["path"],
            float(r["media"]["duration_seconds"]),
            boxes[r["record_id"]],
            cache,
            "",
        )
        rows.append(
            {
                "record_id": r["record_id"],
                "status": "ready",
                "control": "campaign_format",
                "video_path": str(out.resolve()),
                "video_sha256": sha256(out),
                "prompt_sha256": r["prompt_sha256"],
                "first_frame_sha256": r["first_frame"]["sha256"],
            }
        )
    return rows


def diagnostic_predictions(records: list[dict], root: Path, cache: Path, kind: str) -> list[dict]:
    """Minimal-pair wrong answers built from the reference (scored only, never reviewed).

    ``reversed``  the reference played backwards: same motion, ends at the start state;
    ``half_hold`` the reference up to its middle frame, that frame held to full length:
                  partial progress. Expected direction for both: below ``self``.
    """
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in records:
        src = root / r["video"]["path"]
        n = int(r["media"]["frames"])
        spec = f"{kind}/2|{r['video']['sha256']}|{n}|crf{VIEW_CRF}"
        out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}.mp4"
        if not out.is_file():
            frames = read_all(src)
            if kind == "reversed":
                seq = frames[::-1]
            elif kind == "half_hold":
                mid = max(1, len(frames) // 2)
                seq = frames[:mid] + [frames[mid - 1]] * (len(frames) - mid)
            else:
                raise ValueError(kind)
            h, w = frames[0].shape[:2]
            write_frames(seq, w, h, float(r["media"]["fps"]), out)
        rows.append(
            {
                "record_id": r["record_id"],
                "status": "ready",
                "control": kind,
                "video_path": str(out.resolve()),
                "video_sha256": sha256(out),
                "prompt_sha256": r["prompt_sha256"],
                "first_frame_sha256": r["first_frame"]["sha256"],
            }
        )
    return rows


def read_all(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise ValueError(f"no frames decoded from {path}")
    return frames


def write_frames(seq: list[np.ndarray], w: int, h: int, fps: float, out: Path) -> None:
    """Write BGR frames (resized to w x h) as H.264 CRF 18 and check the decoded count."""
    tmp = _unique_tmp(out)
    try:
        proc = subprocess.Popen(
            [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24"]
            + ["-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-", "-an", "-c:v", "libx264"]
            + ["-crf", VIEW_CRF, "-pix_fmt", "yuv420p", *THREADS, str(tmp)],
            stdin=subprocess.PIPE,
        )
        for frame in seq:
            if frame.shape[1] != w or frame.shape[0] != h:
                frame = cv2.resize(frame, (w, h), interpolation=cv2.INTER_LANCZOS4)
            proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        proc.stdin.close()
        if proc.wait(timeout=600) != 0:
            raise RuntimeError(f"ffmpeg failed writing {out}")
        got = decoded_frames(tmp)
        if got != len(seq):
            raise RuntimeError(f"{out.name}: decoded {got} frames, expected {len(seq)}")
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)


def native_endpoint(video: Path, w: int, h: int, fps: float, n: int, out: Path) -> None:
    """Endpoint-preserving map to the reference geometry, fps and frame count."""
    src = read_all(video)
    g = len(src)
    idx = [round(k * (g - 1) / (n - 1)) if n > 1 else g - 1 for k in range(n)]
    write_frames([src[i] for i in idx], w, h, fps, out)


def native_view(rows: list[dict], by_id: dict[str, dict], cache: Path, suffix: str) -> list[dict]:
    cache.mkdir(parents=True, exist_ok=True)
    out_rows = []
    for row in rows:
        r = by_id[row["record_id"]]
        w, h = int(r["media"]["width"]), int(r["media"]["height"])
        fps, n = float(r["media"]["fps"]), int(r["media"]["frames"])
        spec = f"native_endpoint/1|{row['video_sha256']}|{w}x{h}|{fps}|{n}|crf{VIEW_CRF}"
        out = cache / f"{hashlib.sha256(spec.encode()).hexdigest()[:24]}.mp4"
        if not out.is_file():
            native_endpoint(Path(row["video_path"]), w, h, fps, n, out)
        kind = row["control"]
        out_rows.append(
            {
                **row,
                "control": kind.replace("model:", "model_native:")
                if kind.startswith("model:")
                else kind + suffix,
                "video_path": str(out.resolve()),
                "video_sha256": sha256(out),
            }
        )
    return out_rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True, help="bound natural manifest")
    p.add_argument("--configuration", required=True, help="campaign configuration id")
    p.add_argument("--receipts", type=Path, required=True, help="local receipts tree root")
    p.add_argument("--conditioning", type=Path, required=True, help="conditioning PNG root")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--backend", default="hybrid-natural")
    p.add_argument(
        "--arms", default="self,campaign_format,frozen,next_instance,reversed,half_hold,model"
    )
    p.add_argument("--backend-python", default=str(EVALKIT / ".venv-ocr" / "bin" / "python"))
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--native-view", action="store_true")
    p.add_argument("--preflight-only", action="store_true")
    args = p.parse_args()
    wanted = set(filter(None, args.arms.split(",")))

    manifest = load_manifest(args.manifest)
    if manifest["domain"] not in ("blender", "photoreal"):
        raise SystemExit("the natural gate scores Blender or photoreal manifests only")
    root = Path(manifest["source"]["root"])
    checked = preflight(manifest["records"], args.configuration, args.receipts, args.conditioning)
    args.out.mkdir(parents=True, exist_ok=True)
    atomic_json(
        args.out / "preflight.json",
        {rid: {"ok": c["ok"], "errors": c["errors"]} for rid, c in checked.items()},
    )
    bad = {rid: c["errors"] for rid, c in checked.items() if not c["ok"]}
    print(json.dumps({"domain": manifest["domain"], "preflight_ok": len(checked) - len(bad)}))
    if bad:
        raise SystemExit(f"preflight failed for {len(bad)} records, e.g. {next(iter(bad.items()))}")
    if args.preflight_only:
        return
    selected = list(manifest["records"])
    boxes = {rid: c["receipt"]["content_box"] for rid, c in checked.items()}
    cache = args.out / "cache"
    controls: dict[str, list[dict]] = {}
    if "self" in wanted:
        controls["self"] = reference_predictions({**manifest, "records": selected}, root)
    if "campaign_format" in wanted:
        controls["campaign_format"] = campaign_format_predictions(
            selected, root, cache / "campaign_format", boxes
        )
    for kind in ("reversed", "half_hold"):
        if kind in wanted:
            controls[kind] = diagnostic_predictions(selected, root, cache / kind, kind)
    if "frozen" in wanted:
        controls["frozen"] = frozen_predictions(
            {**manifest, "records": selected}, root, cache / "frozen"
        )
    if "next_instance" in wanted:
        controls["next_instance"] = next_instance_predictions(selected, root)
    if "model" in wanted:
        controls[f"model:{args.configuration}"] = model_rows(selected, args.configuration, checked)
    if args.native_view:
        by_id = {r["record_id"]: r for r in selected}
        for kind in [k for k in controls if k == "campaign_format" or k.startswith("model:")]:
            new = native_view(controls[kind], by_id, cache / "native", "_native")
            controls[new[0]["control"]] = new

    rows_out = []
    for kind, predictions in controls.items():
        ids = {row["record_id"] for row in predictions}
        records = [r for r in selected if r["record_id"] in ids]
        folder = args.out / kind.replace(":", "_")
        path = folder / "manifest.json"
        folder.mkdir(parents=True, exist_ok=True)
        atomic_json(path, {**manifest, "records": records})
        results = run_control(
            path, predictions, folder, args.backend, args.backend_python, root, args.workers
        )
        counts = Counter(res["status"] for res in results)
        print(json.dumps({"domain": manifest["domain"], "control": kind, "status": dict(counts)}))
        for res in results:
            details = (res.get("details") or {}).get("task_specific_details") or {}
            rows_out.append(
                {
                    "backend": args.backend,
                    "domain": manifest["domain"],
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
