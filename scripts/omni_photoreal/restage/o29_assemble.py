"""O-29: build ``draws/draw<N>.still.mp4`` from the best clean Omni take of each part.

Usage (from the worktree root)::

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/o29_assemble.py 00003 1 2 3

For every part of the polish (the stretch between two cuts) each draw's take is tried in the
composite on its own: the part's frames in place of the composite's, everything else the
composite's. A take is kept only when

* the red group's path runs with the composite's (it lags by at most 3 frames: Omni is
  sometimes a second late, and a late push would put the balls twice into a frame once
  everything still is taken from the composite), and
* ``o29_check`` passes the whole video (no ball added, lost or recoloured, nothing stray).

Among the kept takes the one closest to the composite is used; a part without one is the
composite's own frames. The parts are joined (tone matched at the cuts), everything that is
still is taken from the composite (``restage.keep_still``), the plaque is put back
(``restage.restored``) and the result is checked. The choice of each part is written to
``draws/draw<N>.json`` (``parts_from``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import o29_check as chk  # noqa: E402
from o29_rake import SAMPLES  # noqa: E402

from think_gen.omni_photoreal import prepare, restage  # noqa: E402

NUMBER = 20
LAG_MAX = 3  # frames
LAGS = range(-8, 50)


def group_path(frames: list[np.ndarray], allowed: np.ndarray, report: dict, lo: int, hi: int,
               ks: list[int]) -> np.ndarray:  # fmt: skip
    """The centre (x, y) of the red balls in each of frames ``lo`` to ``hi``."""
    refs = chk.references(frames, report, allowed, ks)
    path = []
    for k in range(lo, hi):
        ys, xs = np.nonzero(chk.ball_masks(frames[k], allowed, refs)["red"])
        path.append([xs.mean() * 2, ys.mean() * 2] if len(xs) else [np.nan, np.nan])
    return np.array(path)


def lag_of(have: np.ndarray, want_all: np.ndarray, lo: int) -> tuple[int, float]:
    """Frames the take runs behind the composite (best match of the two paths), and the misfit."""
    best = (0, 1e9)
    for lag in LAGS:
        index = np.clip(np.arange(lo, lo + len(have)) - lag, 0, len(want_all) - 1)
        error = float(np.nanmean(np.abs(have - want_all[index])))
        if error < best[1]:
            best = (lag, error)
    return best


def distance(clip: list[np.ndarray], wanted: list[np.ndarray]) -> float:
    """How far a take is from the composite's part (as ``restage.best_parts`` scores it)."""
    apart = []
    for mine, theirs in zip(clip, wanted):
        diff = mine.astype(np.float32) - theirs.astype(np.float32)
        diff -= diff.mean(axis=(0, 1))
        apart.append(float(np.abs(diff).mean()))
    return float(np.percentile(apart, 90))


def assemble(sample: str, draws: list[int], number: int = NUMBER) -> dict[str, Any]:
    """Pick the parts, build the video, check it. Returns the record written beside it."""
    folder = restage.item_dir(f"O-29/{sample}")
    out = folder / "draws"
    spec = json.loads((folder / "design" / "polish.json").read_text())
    report = json.loads((folder / "design" / "composite.json").read_text())
    composite = restage.read_frames(folder / "design" / "composite.mp4")
    allowed = chk.cloth_allowed(composite[0], SAMPLES[sample])
    want_path = group_path(composite, allowed, report, 0, len(composite), list(range(2, 9)))
    bounds = [0, *spec["cuts"], len(composite)]
    segments = chk.segments(report)
    clips: list[list[np.ndarray]] = []
    chosen: list[dict[str, Any]] = []
    for k in range(len(bounds) - 1):
        lo, hi = bounds[k], bounds[k + 1]
        wanted = composite[lo:hi]
        tried: dict[str, Any] = {}
        best: tuple[float, int, list[np.ndarray]] | None = None
        for d in draws:
            raw = out / (f"draw{d}.part{k}.raw.mp4" if spec["cuts"] else f"draw{d}.mp4")
            clip = restage.fitted(restage.read_frames(raw), hi - lo) if raw.exists() else []
            if len(clip) != hi - lo:
                tried[str(d)] = "short"
                continue
            # a take is judged against the composite in a copy of it with only this part replaced
            pad = list(composite)
            pad[lo:hi] = clip
            ks = segments[k][2]
            lag, misfit = lag_of(group_path(pad, allowed, report, lo, hi, ks), want_path, lo)
            candidate = out / "candidate.mp4"
            prepare.write_video(pad, candidate, restage.FPS)
            verdict = chk.check(sample, "candidate")
            keep = abs(lag) <= LAG_MAX and misfit <= 3.0 and verdict["balls_ok_without_plaque"]
            tried[str(d)] = {"lag": lag, "misfit_px": round(misfit, 1), "kept": bool(keep),
                             "balls_kept": verdict["balls_ok_without_plaque"]}  # fmt: skip
            score = distance(clip, wanted)
            tried[str(d)]["score"] = round(score, 2)
            if keep and (best is None or score < best[0]):
                best = (score, d, clip)
        if best is None:
            clips.append(wanted)
            chosen.append({"part": k, "from": "composite", "tried": tried})
        else:
            clips.append(best[2])
            chosen.append({"part": k, "from": best[1], "score": round(best[0], 2), "tried": tried})
        print(sample, "part", k, "->", chosen[-1]["from"], json.dumps(tried))
    (out / "candidate.mp4").unlink(missing_ok=True)
    joined = restage.join_parts(clips, spec["cuts"]) if spec["cuts"] else clips[0]
    prepare.write_video(joined, out / f"draw{number}.mp4", restage.FPS)
    tmp = out / f"draw{number}.tmp.mp4"
    info = restage.keep_still(out / f"draw{number}.mp4", folder / "design" / "composite.mp4", tmp,
                              hold=False)  # fmt: skip
    restage.restored(tmp, folder / "design" / "composite.mp4", report["plaque"]["corners"],
                     out / f"draw{number}.still.mp4")  # fmt: skip
    tmp.unlink()
    record = {
        "item": f"O-29/{sample}",
        "draw": number,
        "kind": "restage:composite-edit, best clean parts",
        "status": "ok",
        "parts_from": chosen,
        "keep_still": info,
        "text": spec["prompt"],
        "errors": [],
    }
    (out / f"draw{number}.json").write_text(json.dumps(record, indent=1))
    for stem in (f"draw{number}", f"draw{number}.still"):
        chk.show(chk.check(sample, stem))
    return record


if __name__ == "__main__":
    assemble(sys.argv[1], [int(v) for v in sys.argv[2:]] or [1, 2, 3])
