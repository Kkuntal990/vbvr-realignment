"""Verify one rendered training clip (host side, CPU only).

Inputs per clip directory: ``video.mp4`` (absent for probes), ``manifest.json``,
``masks/mask_NNNN.png`` (flat Workbench pass, 0-based frame numbers) and
``frames/frame_NNNN.png`` (beauty key frames, 1-based numbers).

Checks (plan section 8.1; numbers are starting values, to be calibrated on the control
battery before they gate anything):

* ``media``     - decodes; frame count, size and rate match; no black or blank frame
* ``visible``   - every task/marker entity covers at least ``MIN_PX`` mask pixels and its
                  mask spans at least ``MIN_SPAN`` px on every key frame (class 3, 12)
* ``anchor``    - the projected anchor lies within ``ANCHOR_TOL`` px of the entity's own
                  mask on every key frame (classes 4, 6, 8, 10)
* ``frame``     - anchors stay inside the frame with a ``MARGIN`` border (class 12)
* ``identity``  - entities whose record colours differ stay distinguishable in the beauty
                  frame (median RGB distance at least ``MIN_COLOR_SEP``) (class 9)
* family checks - e.g. O-23 fall onsets ordered along every chain (class 6)
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

MIN_PX = 40
MIN_SPAN = 24
ANCHOR_TOL = 6.0
MARGIN = 0.02
MIN_COLOR_SEP = 25.0
SAME_CHROMA_TOL = 0.035
SAME_VALUE_RATIO = 1.35
BLACK_MEAN = 8.0
BLANK_STD = 2.0


@dataclass
class ClipCheck:
    """Verification outcome for one clip."""

    clip: str
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Plain-dict form."""
        return asdict(self)


def _fail(res: ClipCheck, check: str, why: str) -> None:
    res.checks[check] = False
    res.reasons.append(f"{check}: {why}")


def check_media(d: Path, m: dict, res: ClipCheck) -> None:
    """Decode the video and compare it with the manifest."""
    res.checks["media"] = True
    if m.get("probe"):
        return
    cap = cv2.VideoCapture(str(d / "video.mp4"))
    fps = cap.get(cv2.CAP_PROP_FPS)
    n = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if f.shape[0] != m["size"] or f.shape[1] != m["size"]:
            _fail(res, "media", f"frame size {f.shape[:2]} != {m['size']}")
            break
        g = f.mean(axis=2)
        if g.mean() < BLACK_MEAN or g.std() < BLANK_STD:
            _fail(res, "media", f"black or blank frame {n}")
            break
        n += 1
    cap.release()
    if n != m["frames"]:
        _fail(res, "media", f"decoded {n} frames, expected {m['frames']}")
    if abs(fps - m["fps"]) > 0.01:
        _fail(res, "media", f"fps {fps} != {m['fps']}")


@lru_cache(maxsize=48)
def _mask_image(path: str, mtime_ns: int) -> np.ndarray:
    """Decoded mask frame, cached: every check and control reads the same few frames once per
    entity, and re-decoding them dominated bulk verification (2-4x the render time)."""
    del mtime_ns  # part of the cache key only
    return np.asarray(Image.open(path).convert("RGB")).astype(np.int16)


def _mask(d: Path, f: int, color: list[int]) -> np.ndarray:
    path = d / "masks" / f"mask_{f:04d}.png"
    im = _mask_image(str(path), path.stat().st_mtime_ns)
    return np.abs(im - np.asarray(color, dtype=np.int16)).sum(-1) <= 6


def check_masks(  # noqa: C901
    d: Path, m: dict, res: ClipCheck, record: dict | None = None
) -> dict[str, dict[int, np.ndarray]]:
    """Visibility, anchor and frame checks on every key frame.

    Where the record says an entity does not exist yet (``visible: false``) its mask must be
    empty instead: an early reveal is an answer leak (defect class 7).
    """
    for c in ("visible", "anchor", "frame", "hidden"):
        res.checks[c] = True
    hidden = {}
    for e in (record or {}).get("entities", []):
        hidden[e["id"]] = {f for f, s in enumerate(e["track"]) if s.get("visible") is False}
    size = m["size"]
    masks: dict[str, dict[int, np.ndarray]] = {}
    worst: dict[str, float] = {}
    ident = {k.split("#")[0]: v for k, v in m["mask_colors"].items() if k.endswith("#identity")}
    for eid, color in m["mask_colors"].items():
        if eid.endswith("#identity"):
            continue
        masks[eid] = {}
        for f in m["key_frames"]:
            mk = _mask(d, f, color)
            if eid in ident:
                part = _mask(d, f, ident[eid])
                masks[f"{eid}#identity"] = {**masks.get(f"{eid}#identity", {}), f: part}
                mk = mk | part
            masks[eid][f] = mk
            ys, xs = np.nonzero(mk)
            if f in hidden.get(eid, ()):
                if len(xs) >= MIN_PX:
                    _fail(res, "hidden", f"{eid} frame {f}: {len(xs)} px before it exists")
                continue
            if len(xs) < MIN_PX:
                _fail(res, "visible", f"{eid} frame {f}: {len(xs)} px")
                continue
            span = max(xs.max() - xs.min(), ys.max() - ys.min()) + 1
            if span < MIN_SPAN:
                _fail(res, "visible", f"{eid} frame {f}: span {span} px")
            a = m["anchors"].get(eid, {}).get(str(f))
            if a is None:
                continue
            ax, ay = a[0], a[1]
            if not (MARGIN * size <= ax <= (1 - MARGIN) * size) or not (
                MARGIN * size <= ay <= (1 - MARGIN) * size
            ):
                _fail(res, "frame", f"{eid} frame {f}: anchor ({ax:.0f},{ay:.0f}) at edge")
            dist = float(np.min(np.hypot(xs - ax, ys - ay)))
            worst[eid] = max(worst.get(eid, 0.0), dist)
            if dist > ANCHOR_TOL:
                _fail(res, "anchor", f"{eid} frame {f}: anchor {dist:.1f} px from mask")
    res.stats["anchor_worst_px"] = {k: round(v, 2) for k, v in worst.items()}
    return masks


def _chroma_gap(a: list[float], b: list[float]) -> tuple[float, float]:
    """(rg-chromaticity distance, brighter/darker value ratio) of two RGB colours."""
    sa, sb = max(sum(a), 1e-6), max(sum(b), 1e-6)
    ca = np.array([a[0] / sa, a[1] / sa])
    cb = np.array([b[0] / sb, b[1] / sb])
    va, vb = max(max(a), 1.0), max(max(b), 1.0)
    return float(np.linalg.norm(ca - cb)), max(va, vb) / min(va, vb)


def identity_frame(m: dict) -> int:
    """Key frame the identity check samples: the last, unless the design names another.

    A design may set ``audit["identity_frame"]`` (a key frame) when its colour-carrying
    entities are not all visible on the last frame (O-16: the two pools have merged).
    """
    f = m.get("audit", {}).get("identity_frame")
    return int(f) if f is not None and int(f) in m["key_frames"] else m["key_frames"][-1]


def check_identity(
    d: Path, m: dict, record: dict, masks: dict[str, dict[int, np.ndarray]], res: ClipCheck
) -> None:
    """Relative colour identity on the last key frame (or ``identity_frame``).

    Entities the record gives the same colour must render with the same chromaticity (within
    ``SAME_CHROMA_TOL``) and a bounded brightness ratio (``SAME_VALUE_RATIO``): shading and
    size change brightness, not hue. Entities with different colours must stay apart by at
    least ``MIN_COLOR_SEP`` RGB. Absolute colour is not checked.
    """
    res.checks["identity"] = True
    f = identity_frame(m)
    colors = {}
    for e in record["entities"]:
        s = e["track"][min(f, len(e["track"]) - 1)]
        c = s.get("color", e["color"])
        colors[e["id"]] = tuple(c) if c is not None else None
    beauty = np.asarray(Image.open(d / "frames" / f"frame_{f + 1:04d}.png").convert("RGB"))
    med: dict[str, list[float]] = {}
    for eid, by_frame in masks.items():
        if eid.endswith("#identity"):
            continue
        # Sample the declared colour-carrying part when the design names one.
        by_frame = masks.get(f"{eid}#identity", by_frame)
        mk = cv2.erode(by_frame[f].astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        if mk.sum() < 10:
            mk = by_frame[f]
        if mk.sum():
            med[eid] = np.median(beauty[mk], axis=0).tolist()
    res.stats["rendered_rgb"] = {k: [round(v) for v in c] for k, c in med.items()}
    # Designs declare which entities carry colour identity; others may be recoloured.
    declared = m.get("audit", {}).get("identity_entities")
    ids = sorted(k for k in med if declared is None or k in declared)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            sep = float(np.linalg.norm(np.subtract(med[a], med[b])))
            if colors.get(a) == colors.get(b):
                chroma, ratio = _chroma_gap(med[a], med[b])
                if chroma > SAME_CHROMA_TOL or ratio > SAME_VALUE_RATIO:
                    _fail(
                        res,
                        "identity",
                        f"{a} vs {b}: same paint renders chroma {chroma:.3f}, value x{ratio:.2f}",
                    )
            elif sep < MIN_COLOR_SEP:
                # Opt-in (design audit ``identity_record_sep``): a pair the record itself
                # puts closer than MIN_COLOR_SEP cannot be asked to render further apart
                # (G-9's 100-colour palette has distinct pairs 19 RGB apart). Default off.
                rec_sep = (
                    float(np.linalg.norm(np.subtract(colors[a], colors[b])))
                    if colors.get(a) and colors.get(b)
                    else None
                )
                if (
                    m.get("audit", {}).get("identity_record_sep")
                    and rec_sep is not None
                    and rec_sep < MIN_COLOR_SEP
                ):
                    res.stats.setdefault("identity_near_pairs", []).append(
                        [a, b, round(rec_sep, 1), round(sep, 1)]
                    )
                    continue
                _fail(res, "identity", f"{a} vs {b}: rendered colours {sep:.1f} apart")


def check_o23(m: dict, record: dict, res: ClipCheck) -> None:
    """Event order: along every chain, simulated fall onsets strictly increase (class 6)."""
    res.checks["event_order"] = True
    onset = m["audit"].get("onset_frame", {})
    chains = record["scene"]["chains"]
    for branch in ("A", "B"):
        seq = [p for p in chains["trunk"] + chains[branch] if p in onset]
        frames = [onset[p] for p in seq]
        if frames != sorted(frames) or len(set(frames)) != len(frames):
            _fail(res, "event_order", f"branch {branch} onsets {dict(zip(seq, frames))}")
    late = [p for p, f in onset.items() if f >= record["frames"] - 3]
    if late:
        _fail(res, "event_order", f"pieces start falling at the clip end: {late}")


CAMERA_TOL_DEG = 0.5


def check_o55(m: dict, record: dict, res: ClipCheck) -> None:
    """Camera orbit: on every key frame the camera sits at the record's azimuth and elevation.

    Azimuth (from +x towards +y) and elevation are read from the camera's world position
    relative to the design's look-at point (``audit["camera_target"]``), and the camera must
    look at that point. Needs the per-key-frame camera (``camera_key_frames``) (class 6).
    """
    import math

    res.checks["camera_orbit"] = True
    cams = m.get("camera_key_frames")
    target = m.get("audit", {}).get("camera_target")
    if not cams or target is None:
        _fail(res, "camera_orbit", "manifest has no per-key-frame camera or camera target")
        return
    az, elev = record["scene"]["azimuth"], record["scene"]["true_elevation"]
    for f in m["key_frames"]:
        mw = np.asarray(cams[str(f)], float)
        off = mw[:3, 3] - np.asarray(target, float)
        a = math.degrees(math.atan2(off[1], off[0]))
        e = math.degrees(math.atan2(off[2], math.hypot(off[0], off[1])))
        da = abs((a - az[f] + 180) % 360 - 180)
        look = -mw[:3, 2]  # camera looks along its local -Z
        cos = float(look @ -off / (np.linalg.norm(off) * np.linalg.norm(look)))
        if da > CAMERA_TOL_DEG or abs(e - elev) > CAMERA_TOL_DEG or cos < 0.9999:
            _fail(
                res,
                "camera_orbit",
                f"frame {f}: azimuth {a:.2f} vs {az[f]:.2f}, elevation {e:.2f} vs {elev:.2f}",
            )


FAMILY_CHECKS = {"O-23": check_o23, "O-55": check_o55}


def verify_clip(d: Path, record: dict) -> ClipCheck:
    """Run every check on one clip directory."""
    res = ClipCheck(d.name, False)
    if (d / "error.txt").exists():
        res.reasons.append("render error: " + (d / "error.txt").read_text()[-300:])
        return res
    m = json.loads((d / "manifest.json").read_text())
    check_media(d, m, res)
    masks = check_masks(d, m, res, record)
    check_identity(d, m, record, masks, res)
    if record["family"] in FAMILY_CHECKS:
        FAMILY_CHECKS[record["family"]](m, record, res)
    res.stats["seconds"] = m.get("seconds")
    res.stats["unique_renders"] = m.get("unique_renders")
    res.passed = all(res.checks.values()) and not res.reasons
    return res


def anchor_controls(d: Path, record: dict | None = None) -> dict[str, bool]:
    """Negative controls for the anchor check; each value must be False (control rejected).

    ``shift``: every anchor moved 25 px right. ``swap``: anchors rotated between entities
    (needs at least two). A check that accepts either is blind and must not gate.
    """
    import copy

    m = json.loads((d / "manifest.json").read_text())
    out = {}
    shifted = copy.deepcopy(m)
    for eid, by_frame in shifted["anchors"].items():
        for f, a in by_frame.items():
            mk = _mask(d, int(f), m["mask_colors"][eid])
            ys, xs = np.nonzero(mk)
            span = max(xs.max() - xs.min(), ys.max() - ys.min()) if len(xs) else 0
            # Off the object by construction: a 25 px shift stays inside a large object.
            a[0] += max(25.0, 0.75 * float(span) + ANCHOR_TOL)
    r = ClipCheck(d.name, False)
    check_masks(d, shifted, r, record)
    out["shift"] = r.checks.get("anchor", True)
    ids = sorted(m["anchors"])
    if len(ids) >= 2:
        swapped = copy.deepcopy(m)
        swapped["anchors"] = {
            ids[i]: m["anchors"][ids[(i + 1) % len(ids)]] for i in range(len(ids))
        }
        r = ClipCheck(d.name, False)
        check_masks(d, swapped, r, record)
        out["swap"] = r.checks.get("anchor", True)
    return out


def identity_control(d: Path, record: dict) -> bool | None:
    """Negative control for the identity check; must return False.

    Relabels one declared identity entity with the colour of a differently coloured one, so
    the record claims two rendered colours are the same paint. None if there is no pair.
    """
    import copy

    m = json.loads((d / "manifest.json").read_text())
    declared = m.get("audit", {}).get("identity_entities")
    f = identity_frame(m)
    ents = [e for e in record["entities"] if declared is None or e["id"] in declared]
    col = {e["id"]: tuple(e["track"][f].get("color", e["color"]) or ()) for e in ents}
    pairs = [(a, b) for a in col for b in col if a < b and col[a] and col[b] and col[a] != col[b]]
    pair = pairs[0] if pairs else None
    if pairs and m.get("audit", {}).get("identity_control_farthest"):
        # Opt-in (G-51): with free palettes the first pair can be a near-duplicate (17 RGB),
        # which ``identity_record_sep`` exempts and the same-paint tolerance cannot resolve,
        # so relabelling it tests nothing. Relabel the pair farthest apart in the record.
        pair = max(pairs, key=lambda p: float(np.linalg.norm(np.subtract(col[p[0]], col[p[1]]))))
    if pair is None:
        return None
    rec = copy.deepcopy(record)
    for e in rec["entities"]:
        if e["id"] == pair[0]:
            e["color"] = list(col[pair[1]])
            for s in e["track"]:
                s["color"] = list(col[pair[1]])
    r = ClipCheck(d.name, False)
    masks = check_masks(d, m, r, rec)
    check_identity(d, m, rec, masks, r)
    return r.checks.get("identity", True)
