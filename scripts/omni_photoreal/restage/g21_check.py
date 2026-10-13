"""G-21 train videos checked against their composite: objects kept, hidden, nothing left.

``objects_kept`` is true only if all of these hold for a video in ``draws/``:

* before the train arrives and after it has left, every object's box matches the photograph
  (correlation of the box, a little blurred, with the composite's own first frame);
* every object is hidden (its box correlates with the photograph below ``HIDDEN_NCC`` or is
  ``HIDDEN_UNLIKE`` away from it, grey mean taken out) for at least
  ``HIDDEN_MIN_S`` seconds and in the frames in which the composite hides it;
* the train's leading edge, found from where the picture differs from the video's own first
  frame (the empty station, in the video's own tone), is within
  ``EDGE_SHARE`` of the picture width of the composite's in the sampled frames of the pass;
* after the train has left (in the video: the last frame in which a train is found, and at least
  as late as the composite's), nothing differs from the video's own first frame by more than tone
  (no object moved, gone or new, no train left standing; the 8 strongest 24-px blocks of the
  tone-free difference average at most ``REST_MAX``);
* the clip has the composite's length (within ``LENGTH_SLACK`` frames).

``calibrate`` runs the check on the sample's own composite (it must pass) and on deliberately
wrong ones (each must fail): an object moved, an object gone, a train left standing, an object not
hidden, a train that runs too slowly, a clip that is too short.

Run from the worktree root:

    CHECK=scripts/omni_photoreal/restage/g21_check.py
    PYTHONPATH=src .venv/bin/python $CHECK settle G-21/00000 draw1
    PYTHONPATH=src .venv/bin/python $CHECK G-21/00000 draw1 ...
    PYTHONPATH=src .venv/bin/python $CHECK calibrate G-21/00000
"""

from __future__ import annotations

import json
import sys

import cv2
import numpy as np

from think_gen.omni_photoreal import restage

W, H = restage.SIZE
SAME_NCC = 0.80  # an object in view matches the photograph at least this well (worst frame)
HIDDEN_NCC = 0.30  # an object whose box correlates below this is hidden ...
HIDDEN_UNLIKE = 0.65  # ... and so is one whose box is this far from the photograph (see unlike)
HIDDEN_MIN_S = 0.5  # every object is hidden at least this long
HIDDEN_SHARE = 0.85  # of the frames (not at an edge of a run) in which the composite hides it
EDGE_SHARE = 0.15  # leading edge within this share of the picture width of the composite's
REST_MAX = 14.0  # strongest-block stray (grey levels) after the train has left
LENGTH_SLACK = 3  # frames
EVERY = 3  # sampled frames of the pass
SETTLE = 4  # frames after the train has left (or before it enters) that are not judged
REST_MIN = 5  # sampled frames (every other one) of the empty station that are judged, at least
TRAIN_MIN_PX = 40  # px wide that a run of changed columns must be to count as a train
SLIVER = 120  # px of train in the picture below which the leading edge is not judged
CHANGED = 24  # grey levels from the photograph that make a pixel part of the train
TRAIN_COLUMN = 0.4  # share of a column's rows, in the train's band, that must be changed


def grey_soft(frame: np.ndarray) -> np.ndarray:
    """A frame in grey, a little blurred (a pixel of shift or some grain is not a change)."""
    return cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 2.0)


def ncc(a: np.ndarray, b: np.ndarray, box: list[int]) -> float:
    """Normalised correlation of one box in two soft grey frames."""
    x, y, w, h = box
    p, q = a[y : y + h, x : x + w].ravel(), b[y : y + h, x : x + w].ravel()
    p, q = p - p.mean(), q - q.mean()
    scale = float(np.sqrt((p * p).sum() * (q * q).sum()))
    return float((p * q).sum() / scale) if scale > 1e-3 else 0.0


def unlike(a: np.ndarray, b: np.ndarray, box: list[int]) -> float:
    """How far a box of ``a`` is from ``b``, mean grey out: 0 for the same, about 1 unrelated."""
    x, y, w, h = box
    p, q = a[y : y + h, x : x + w], b[y : y + h, x : x + w]
    p, q = p - p.mean(), q - q.mean()
    return float(np.abs(p - q).mean() / (np.abs(q).mean() + 1e-3))


def stray(frame: np.ndarray, reference: np.ndarray) -> float:
    """Mean of the 8 strongest 24-px blocks of the difference from ``reference``, tone removed."""
    d = frame.astype(np.float32) - reference.astype(np.float32)
    d -= cv2.GaussianBlur(d, (0, 0), 40)
    blocks = cv2.resize(np.abs(d).mean(axis=2), (W // 24, H // 24), interpolation=cv2.INTER_AREA)
    return float(np.sort(blocks.ravel())[-8:].mean())


def train_edges(frame: np.ndarray, photo: np.ndarray, rows: slice) -> tuple[int, int] | None:
    """Left and right end (px) of the largest run of columns that differ from ``photo``."""
    d = np.abs(frame[rows].astype(np.int16) - photo[rows].astype(np.int16)).max(axis=2)
    columns = (d > CHANGED).mean(axis=0) > TRAIN_COLUMN
    closed = cv2.morphologyEx(columns.astype(np.uint8)[None, :], cv2.MORPH_CLOSE,
                              np.ones((1, 31), np.uint8))[0]  # fmt: skip
    edges = np.flatnonzero(np.diff(np.concatenate([[0], closed, [0]])))
    runs = list(zip(edges[::2], edges[1::2]))
    if not runs:
        return None
    a, b = max(runs, key=lambda r: r[1] - r[0])
    return int(a), int(b)


def measure(frames: list[np.ndarray], report: dict, photo: np.ndarray) -> dict:
    """The numbers of the check for a list of frames (any source) against a composite report."""
    train, direction = report["train"], report["train"]["direction"]
    count = report["frames"]
    enters, gone = train["enters_frame"], train["gone_frame"]
    result: dict = {"frames": len(frames), "length_ok": abs(len(frames) - count) <= LENGTH_SLACK}
    use = min(len(frames), count)
    soft_photo = grey_soft(photo)
    soft = [grey_soft(f) for f in frames[:use]]
    ok = bool(result["length_ok"])
    # objects in view, before and after the pass
    still = [k for k in range(use) if k < enters - SETTLE or k >= gone + SETTLE]
    objects = {}
    for item in report["objects"]:
        name, box = item["name"], item["box"]
        hidden_ref = set(report["hidden_frames"][name])
        seen = [ncc(soft[k], soft_photo, box) for k in still[::EVERY]]
        gone_from_view = np.array(
            [
                ncc(s, soft_photo, box) < HIDDEN_NCC or unlike(s, soft_photo, box) > HIDDEN_UNLIKE
                for s in soft
            ]
        )
        hidden = np.flatnonzero(gone_from_view)
        hidden = hidden[(hidden >= enters) & (hidden <= gone)]
        wanted = [k for k in hidden_ref if k - 3 in hidden_ref and k + 3 in hidden_ref]
        share = float(np.mean([gone_from_view[k] for k in wanted if k < use])) if wanted else 1.0
        objects[name] = {
            "match_min": round(min(seen), 3) if seen else None,
            "hidden_s": round(len(hidden) / restage.FPS, 2),
            "hidden_share_of_composite": round(share, 3),
        }
        ok &= bool(seen) and min(seen) >= SAME_NCC
        ok &= len(hidden) / restage.FPS >= HIDDEN_MIN_S and share >= HIDDEN_SHARE
    result["objects"] = objects
    # the leading edge through the pass
    lead_err = []
    rows = slice(train["wheel_y"] - int(0.85 * train["height_px"]),
                 train["wheel_y"] - int(0.1 * train["height_px"]))  # fmt: skip
    for k in range(enters, min(gone + 1, use), EVERY):
        a_ref, b_ref = sorted((report["lead_x"][k], report["trail_x"][k]))
        if min(b_ref, W) - max(a_ref, 0) < SLIVER:
            continue  # no train, or only the sliver of one, in the picture of the composite
        lead_ref = float(np.clip(b_ref if direction > 0 else a_ref, 0, W))
        found = train_edges(frames[k], frames[0], rows)
        entry, far = (0, W) if direction > 0 else (W, 0)
        if found is None:  # no train at all: it has not come yet, or it has already gone
            lead_seen = entry if 0 < report["lead_x"][k] < W else far
        else:
            lead_seen = found[1] if direction > 0 else found[0]
            lead_seen = far if abs(lead_seen - far) <= 3 else lead_seen
        lead_err.append(abs(lead_seen - lead_ref) / W)
    result["lead_err_max"] = round(max(lead_err), 3) if lead_err else None
    result["lead_err_median"] = round(float(np.median(lead_err)), 3) if lead_err else None
    ok &= bool(lead_err) and max(lead_err) <= EDGE_SHARE
    # nothing differs from the first frame once the train has left (in the video itself)
    last = enters
    for k in range(enters, use):
        found = train_edges(frames[k], frames[0], rows)
        if found is not None and found[1] - found[0] >= TRAIN_MIN_PX:
            last = k
    after = [stray(frames[k], frames[0]) for k in range(max(gone, last) + SETTLE, use, 2)]
    result["train_last_frame"] = last
    result["rest_stray_max"] = round(max(after), 2) if after else None
    result["rest_stray_mean"] = round(float(np.mean(after)), 2) if after else None
    ok &= len(after) >= REST_MIN and max(after, default=1e9) <= REST_MAX
    result["objects_kept"] = bool(ok)
    return result


def check(item: str, name: str) -> dict:
    """Measure ``draws/<name>.mp4`` against the composite; write ``draws/<name>.check.json``."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    photo = cv2.imread(str(folder / "design" / "first.png"))
    frames = restage.read_frames(folder / "draws" / f"{name}.mp4")
    result = {"item": item, "video": name, **measure(frames, report, photo)}
    (folder / "draws" / f"{name}.check.json").write_text(json.dumps(result, indent=1))
    return result


# ---- calibration
def wrong_versions(frames: list[np.ndarray], report: dict, photo: np.ndarray) -> dict:
    """The composite's frames with one thing deliberately wrong in each version."""
    train = report["train"]
    gone, count = train["gone_frame"], len(frames)
    boxes = [o["box"] for o in report["objects"]]
    versions = {}

    moved = [f.copy() for f in frames]  # the second object ends up 70 px to the side
    x, y, w, h = boxes[1]
    for k in range(gone, count):
        moved[k][y : y + h, x + 70 : x + 70 + w] = photo[y : y + h, x : x + w]
    versions["object_moved"] = moved

    erased = [f.copy() for f in frames]  # the first object is gone: the wall behind stands there
    x, y, w, h = boxes[0]
    wall = cv2.inpaint(photo, cv2.dilate(np.pad(np.ones((h, w), np.uint8) * 255,
                       ((y, H - y - h), (x, W - x - w))), np.ones((9, 9), np.uint8)), 5,
                       cv2.INPAINT_TELEA)  # fmt: skip
    for k in range(gone, count):
        erased[k][y : y + h, x : x + w] = wall[y : y + h, x : x + w]
    versions["object_gone"] = erased

    stand = max(report["train"]["enters_frame"] + 20, gone // 2)  # train stops in the picture
    versions["train_left_standing"] = [frames[min(k, stand)] for k in range(count)]

    x, y, w, h = boxes[-1]  # the last object is not hidden: it is in front of the train
    front = [f.copy() for f in frames]
    for k in range(count):
        front[k][y : y + h, x : x + w] = photo[y : y + h, x : x + w]
    versions["object_not_hidden"] = front

    versions["train_too_slow"] = [frames[int(k * 0.6)] for k in range(count)]
    versions["clip_too_short"] = frames[: count - 12]
    return versions


def calibrate(item: str) -> dict:
    """Check the composite (must pass) and the wrong versions (each must fail)."""
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    photo = cv2.imread(str(folder / "design" / "first.png"))
    frames = restage.read_frames(folder / "design" / "composite.mp4")
    table = {"composite": measure(frames, report, photo)}
    for name, version in wrong_versions(frames, report, photo).items():
        table[name] = measure(version, report, photo)
    verdict = {k: v["objects_kept"] for k, v in table.items()}
    table["calibrated"] = bool(verdict["composite"] and not any(
        v for k, v in verdict.items() if k != "composite"))  # fmt: skip
    (folder / "design" / "calibration.json").write_text(json.dumps(table, indent=1))
    return table


def settle(item: str, name: str) -> dict:
    """``draws/<name>.still.mp4``: the draw with all that is still taken from the composite."""
    folder = restage.item_dir(item)
    still = folder / "draws" / f"{name}.still.mp4"
    info = restage.keep_still(folder / "draws" / f"{name}.mp4", folder / "design" / "composite.mp4",
                              still, hold=False)  # fmt: skip
    (folder / "draws" / f"{name}.still.json").write_text(json.dumps(info))
    return info


if __name__ == "__main__":
    if sys.argv[1] == "settle":  # settle ITEM draw1 draw2 ...: settled video and both checks
        for video in sys.argv[3:]:
            settle(sys.argv[2], video)
            for name in (video, f"{video}.still"):
                row = check(sys.argv[2], name)
                print(name, {k: v for k, v in row.items() if k not in ("item", "video")})
    elif sys.argv[1] == "calibrate":
        for sample in sys.argv[2:]:
            table = calibrate(sample)
            print(sample, "calibrated:", table["calibrated"])
            for key, row in table.items():
                if key != "calibrated":
                    print("  %-20s kept=%s lead=%s rest=%s %s" % (
                        key, row["objects_kept"], row["lead_err_max"], row["rest_stray_max"],
                        {n: (o["match_min"], o["hidden_s"], o["hidden_share_of_composite"])
                         for n, o in row["objects"].items()}))  # fmt: skip
    else:
        for video in sys.argv[2:]:
            print({k: v for k, v in check(sys.argv[1], video).items() if k != "item"})
