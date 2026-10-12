"""O-49 window videos checked against their composites: every window lit or dark as it must be."""

from __future__ import annotations

import json
import sys

import numpy as np

from think_gen.omni_photoreal import restage

# The task is a final pattern, not a timetable: Omni may light the missing windows in its own order
# and at its own moments as long as they come on one at a time, never go off again, and the facade
# ends exactly as the composite's last frame (mirror-symmetric) after a still start and a held end.
# How far each window is from the composite's moment is reported only.
APART_S = 0.10  # two windows must come on at least this far apart (one at a time)
START_S = 0.25  # nothing comes on before this
HOLD_S = 0.8  # the facade is complete at least this long before the end
CONTRAST = 40.0  # gray levels between the lit and the dark windows of the first frame, at least
KEPT = 0.35  # a window that is on must stay above this share of the way from dark to lit
INSIDE = 0.6  # share of a window's rectangle (centred) whose brightness is read


def window_levels(frames: list[np.ndarray], windows: list[dict]) -> np.ndarray:
    """Mean gray level inside every window's rectangle in every frame: (windows, frames)."""
    stack = np.stack(frames).astype(np.float32) @ np.float32([0.114, 0.587, 0.299])
    levels = []
    for window in windows:
        x0, y0, x1, y1 = window["rect"]
        dx, dy = int((x1 - x0) * (1 - INSIDE) / 2), int((y1 - y0) * (1 - INSIDE) / 2)
        levels.append(stack[:, y0 + dy : y1 - dy, x0 + dx : x1 - dx].mean(axis=(1, 2)))
    return np.array(levels)


def smoothed(levels: np.ndarray) -> np.ndarray:
    """Three-frame running median along time (a single bad frame is not a switch)."""
    padded = np.pad(levels, ((0, 0), (1, 1)), mode="edge")
    return np.median(np.stack([padded[:, :-2], padded[:, 1:-1], padded[:, 2:]]), axis=0)


def check(item: str, draw: int) -> dict:
    """Read every window's brightness over ``draws/draw<k>.mp4`` and compare with the composite."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    frames = restage.read_frames(folder / "draws" / f"draw{draw}.mp4")
    windows = report["windows"]
    cells = [tuple(w["cell"]) for w in windows]
    start = {tuple(c) for c in report["lit_at_start"]}
    end = {tuple(c) for c in report["lit_at_end"]}
    wanted = {tuple(e["cell"]): e["half_s"] for e in report["come_on"]}
    levels = smoothed(window_levels(frames, windows))
    seconds = len(frames) / restage.FPS
    first = np.median(levels[:, :6], axis=1)  # the draw's own first frames: what lit and dark are
    lit_ref = float(np.percentile([first[i] for i, c in enumerate(cells) if c in start], 25))
    dark_ref = float(np.percentile([first[i] for i, c in enumerate(cells) if c not in start], 75))
    contrast = lit_ref - dark_ref
    mid = dark_ref + 0.5 * contrast
    low = dark_ref + KEPT * contrast
    last = np.median(levels[:, -10:], axis=1)  # the draw's final state
    per_window, turned_on = [], []
    for i, cell in enumerate(cells):
        above = np.flatnonzero(levels[i] > mid)
        at = float(above[0] / restage.FPS) if len(above) else None
        row = {"cell": list(cell), "start_lit": cell in start, "end_lit": cell in end,
               "start_level": round(float(first[i]), 1), "end_level": round(float(last[i]), 1),
               "max_level": round(float(levels[i].max()), 1),
               "min_level": round(float(levels[i].min()), 1),
               "on_at_s": at}  # fmt: skip
        if cell in wanted:
            row["wanted_s"] = wanted[cell]
            row["late_s"] = None if at is None else round(at - wanted[cell], 2)
            row["off_again"] = bool(
                at is not None and (levels[i][int(at * restage.FPS) + 3 :] < low).any()
            )
            turned_on.append(row)
        per_window.append(row)
    dropped = [w["cell"] for w in per_window if w["start_lit"] and w["min_level"] < low]
    wrong_end = [w["cell"] for w in per_window if (w["end_level"] > mid) != w["end_lit"]]
    lit_early = [w["cell"] for w in per_window if not w["end_lit"] and w["max_level"] > mid]
    never_on = [w["cell"] for w in turned_on if w["on_at_s"] is None]
    off_again = [w["cell"] for w in turned_on if w["off_again"]]
    times = sorted(w["on_at_s"] for w in turned_on if w["on_at_s"] is not None)
    closest = min((b - a for a, b in zip(times, times[1:])), default=9.0)
    first_on = times[0] if times else None
    hold = seconds - times[-1] if times else None
    result = {
        "item": item, "draw": draw, "frames": len(frames), "seconds": round(seconds, 2),
        "columns": report["columns"], "rows": report["rows"], "windows": len(windows),
        "lit_ref": round(lit_ref, 1), "dark_ref": round(dark_ref, 1),
        "contrast": round(contrast, 1),
        "start_lit_dropped": dropped, "end_pattern_wrong": wrong_end,
        "dark_ones_lit": lit_early, "never_came_on": never_on, "switched_off_again": off_again,
        "come_on": len(turned_on), "came_on": len(times),
        "worst_late_s": max((abs(w["late_s"]) for w in turned_on if w["late_s"] is not None),
                            default=None),
        "closest_two_s": round(closest, 2),
        "first_on_s": None if first_on is None else round(first_on, 2),
        "hold_s": None if hold is None else round(hold, 2),
        "per_window": per_window,
    }  # fmt: skip
    result["pattern_kept"] = bool(
        contrast >= CONTRAST and not dropped and not wrong_end and not lit_early
        and not never_on and not off_again and closest >= APART_S
        and first_on is not None and first_on >= START_S and hold >= HOLD_S
    )  # fmt: skip
    (folder / "draws" / f"draw{draw}.check.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    for name in sys.argv[2:]:
        r = check(name, int(sys.argv[1]))
        print(
            r["item"],
            "d",
            r["draw"],
            f"{r['columns']}x{r['rows']}",
            "frames",
            r["frames"],
            "contrast",
            r["contrast"],
            "came on",
            r["came_on"],
            "of",
            r["come_on"],
            "wrong end",
            len(r["end_pattern_wrong"]),
            "dropped",
            len(r["start_lit_dropped"]),
            "lit early",
            len(r["dark_ones_lit"]),
            "off again",
            len(r["switched_off_again"]),
            "worst late",
            r["worst_late_s"],
            "closest two",
            r["closest_two_s"],
            "first",
            r["first_on_s"],
            "hold",
            r["hold_s"],
            "kept",
            r["pattern_kept"],
        )
