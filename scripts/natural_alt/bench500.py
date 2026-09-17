#!/usr/bin/env python3
"""Bench-scale natural staging: every VBVR-Bench item on the generic Omni recipe.

``generic_theme`` runs one hand-written :class:`Staging` on sample 00 of one family, with
its elements bound to abstract track ids.  This module runs the SAME recipe on all 500
bench items (100 families x 5 samples) from a JSON registry of natural variants
(``outputs/analysis/natural_variants_v1.json``, written by the ideation workflow), binding
each element to the sample's abstract tracks BY HUE at run time -- track ids differ from
sample to sample, hues do not.

Per item it produces, under ``<out>/<family>/<sample>/``: the plates, ``n`` Omni draws each
scored by ``score_clip`` (trajectory rule), a contact sheet per draw and one of the abstract,
and ``selection.json`` -- the deterministic pre-selection (gate verdicts, a margin score,
the realism rank) that the reviewer agent then reads.  Everything is idempotent, so a
killed shard resumes for free.

Sharding: ``--shard-index i --shard-count k`` takes every item whose position in the sorted
item list is ``i mod k``; a Kubernetes Indexed Job sets these from
``JOB_COMPLETION_INDEX``.

Example:
    python scripts/natural_alt/bench500.py --summarize            # abstract summary for ideation
    GOOGLE_API_KEY=... python scripts/natural_alt/bench500.py --families G-8 --samples 00000 \\
        --draws 5 --out /tmp/bench500/out
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402
import generic_theme as GT  # noqa: E402
import google_client as G  # noqa: E402
from generic_theme import Element, Staging  # noqa: E402

logger = logging.getLogger(__name__)

REPO = SCRIPT_DIR.parents[1]
DEFAULT_SPEC = REPO / "outputs" / "analysis" / "natural_variants_v1.json"
DEFAULT_SUMMARY = REPO / "outputs" / "analysis" / "bench500_abstract_summary.json"
LOCAL_ROOT = REPO / "outputs" / "bench500"  # a local mirror of the bench (macOS purges /tmp)
DEFAULT_BENCH = Path(
    "/outputs/vbvr-bench"
    if Path("/outputs/vbvr-bench").exists()
    else str(LOCAL_ROOT / "vbvr-bench")
)
DEFAULT_OUT = Path(
    "/outputs/natural-bench500" if Path("/outputs").exists() else str(LOCAL_ROOT / "out")
)
DOMAINS = ("In-Domain_50", "Out-of-Domain_50")
HUE_TOL_DEFAULT = 12  # OpenCV hue units, half-width
STATIC_PATH_PX = 40.0  # at 1024: an abstract path shorter than this is a static object
MIN_AREA_AGNOSTIC = 400  # px at 1024: hue-agnostic matches ignore blobs smaller than this
SHEET_FRAMES = 8


# ---------------------------------------------------------------- items


@dataclass
class Item:
    """One bench sample."""

    family: str
    domain: str
    famdir: str
    sample: str
    abstract_dir: Path

    @property
    def key(self) -> str:
        """``G-8/00000``."""
        return f"{self.family}/{self.sample}"


def list_items(bench_root: Path) -> list[Item]:
    """Every sample of every family, sorted by family then sample."""
    items: list[Item] = []
    for dom in DOMAINS:
        for famdir in sorted(p.name for p in (bench_root / dom).iterdir() if p.is_dir()):
            family = famdir.split("_", 1)[0]
            for sdir in sorted(p for p in (bench_root / dom / famdir).iterdir() if p.is_dir()):
                if (sdir / "ground_truth.mp4").exists():
                    items.append(Item(family, dom, famdir, sdir.name, sdir))
    return sorted(items, key=lambda i: (i.family, i.sample))


# ---------------------------------------------------------------- abstract summary


def path_length(t: Any, scale: float) -> float:
    """Length of a track's centroid path at 1024 scale."""
    pts = np.array([c for c in t.centroids if c is not None], dtype=np.float32)
    if len(pts) < 2:
        return 0.0
    return float(np.hypot(*np.diff(pts, axis=0).T).sum() / scale)


def track_row(t: Any, scale: float) -> dict[str, Any]:
    """A track as a summary row."""
    c0 = t.centroids[t.first_frame]
    c1 = t.centroids[t.last_frame]
    plen = path_length(t, scale)
    return {
        "id": t.track_id,
        "hue": int(round(t.hue)),
        "bgr": [int(x) for x in t.bgr],
        "max_area": int(max(t.areas)),
        "first": t.first_frame,
        "last": t.last_frame,
        "moving": plen >= STATIC_PATH_PX,
        "path_px": round(plen, 1),
        "start": [int(c0[0] / scale), int(c0[1] / scale)],
        "end": [int(c1[0] / scale), int(c1[1] / scale)],
    }


def summarize_item(item: Item, cache_dir: Path) -> dict[str, Any]:
    """Frame geometry and tracks of one sample (on the upscaled copy the runner uses)."""
    ab = GT.upscaled_abstract(item.abstract_dir, cache_dir)
    tracks, frames, fps = GT.tracks_for(ab)
    h, w = frames[0].shape[:2]
    scale = min(h, w) / 1024
    rows = [track_row(t, scale) for t in tracks]
    prompt = (item.abstract_dir / "prompt.txt").read_text().strip()
    return {
        "sample": item.sample,
        "size": [w, h],
        "fps": fps,
        "n_frames": len(frames),
        "seconds": round(len(frames) / fps, 2),
        "prompt": prompt,
        "n_tracks": len(rows),
        "n_moving": sum(1 for r in rows if r["moving"]),
        "n_late_born": sum(1 for r in rows if r["first"] > 0),
        "tracks": rows[:60],
        "tracks_truncated": max(0, len(rows) - 60),
    }


def summarize(items: list[Item], dest: Path, cache_root: Path) -> None:
    """Write the per-family abstract summary the ideation workflow reads.

    Per-family files under ``<dest stem>/`` are written as each family completes, so shards
    running in parallel (``--shard-count``) fill the directory together; the combined file
    is rebuilt from the directory at the end of every shard.
    """
    out: dict[str, Any] = {}
    per = dest.parent / dest.stem
    per.mkdir(parents=True, exist_ok=True)
    last_family = None
    for item in items:
        if last_family is not None and item.family != last_family:
            (per / f"{last_family}.json").write_text(json.dumps(out[last_family], indent=1))
        last_family = item.family
        fam = out.setdefault(
            item.family,
            {
                "family": item.family,
                "title": item.famdir.split("_", 1)[1].replace("_data-generator", ""),
                "domain": item.domain,
                "famdir": item.famdir,
                "samples": [],
            },
        )
        try:
            fam["samples"].append(summarize_item(item, cache_root / item.family / item.sample))
        except Exception as exc:  # noqa: BLE001
            fam["samples"].append({"sample": item.sample, "error": f"{type(exc).__name__}: {exc}"})
        logger.info("summarised %s", item.key)
        hues: dict[int, list[int]] = {}
        for smp in fam["samples"]:
            for r in smp.get("tracks", []):
                hues.setdefault(int(round(r["hue"] / 10.0)) * 10, []).append(r["id"])
        fam["hue_bins_present"] = sorted(hues)
    if last_family is not None:
        (per / f"{last_family}.json").write_text(json.dumps(out[last_family], indent=1))
    merged = {f.stem: json.loads(f.read_text()) for f in sorted(per.glob("*.json"))}
    dest.write_text(json.dumps(merged, indent=1))
    logger.info("wrote %s (%d families) from %s/", dest, len(merged), per)


# ---------------------------------------------------------------- binding


@dataclass
class Binding:
    """Elements resolved to one sample's tracks."""

    staging: Staging
    ignore: set[int]
    report: dict[str, Any] = field(default_factory=dict)


def hue_matches(t: Any, hue: float, tol: float) -> bool:
    """Circular hue distance within tol."""
    return abstract_state.hue_distance(float(t.hue), float(hue)) <= tol


def sample_aspects(abstract_dir: Path) -> tuple[str, str]:
    """(Nano Banana aspect, Omni aspect) from the sample's own frame shape."""
    f0 = cv2.imread(str(abstract_dir / "first_frame.png"))
    h, w = f0.shape[:2]
    r = w / h
    if r < 0.9:
        return "3:4", "9:16"
    if r > 1.15:
        return "3:2", "16:9"
    return "1:1", "16:9"


def bind(spec: dict[str, Any], tracks: list[Any], abstract_dir: Path) -> Binding:
    """Resolve a registry spec's elements to this sample's abstract tracks by hue.

    Element ``match`` values, with a hue: ``largest`` (one track, the largest of its hue
    alive at frame 0), ``each`` (one element per track of the hue alive at frame 0),
    ``late`` (a trail: the markers of that hue born after frame 0), ``any`` (a beam: every
    track of the hue).  Hue-agnostic, for families whose colours change from sample to
    sample (G-24's shapes, O-43's odd one out): ``moving`` (every track alive at frame 0
    whose path is at least STATIC_PATH_PX), ``largest_moving`` (the largest of those),
    ``still`` (every track alive at frame 0 that does not move), ``vanishing`` (every track
    that ends before the clip does), ``late`` with ``hue: null`` (every late-born track).
    Elements with ``hue: null`` and no match are untracked (a table, an outline the gates
    ignore).  Tracks bound to no element are ignored by the gates and counted in the report.
    """
    elements: list[Element] = []
    bound: set[int] = set()
    rep: dict[str, Any] = {"elements": [], "unbound": []}
    h, w = cv2.imread(str(abstract_dir / "first_frame.png")).shape[:2]
    scale = min(h, w) / 1024
    n_frames = max((len(t.centroids) for t in tracks), default=0)

    def moves(t: Any) -> bool:
        return path_length(t, scale) >= STATIC_PATH_PX

    # bind in kind priority, not listing order: a static "each" of the same hue must never
    # take the tracks a mover or vanisher needs (O-43's red statics vs its red vanishers)
    order = {"beam": 0, "trail": 1, "vanisher": 2, "mover": 3, "annotation": 4, "exiter": 5}
    for e in sorted(spec["elements"], key=lambda e: order.get(e.get("kind", "static"), 9)):
        kind = e.get("kind", "static")
        hue = e.get("hue")
        match = e.get("match")
        if kind == "mark":
            # no track of its own: drawn from the abstract's changed pixels in the given hue
            elements.append(
                Element(
                    e["abstract"],
                    e["real"],
                    None,
                    kind,
                    e.get("sprite"),
                    hue=hue,
                    detail=e.get("detail"),
                )
            )
            rep["elements"].append(
                {"abstract": e["abstract"], "kind": kind, "hue": hue, "tracks": []}
            )
            continue
        if hue is None and match in (None, "largest", "each", "any"):
            elements.append(
                Element(
                    e["abstract"], e["real"], None, kind, e.get("sprite"), detail=e.get("detail")
                )
            )
            rep["elements"].append({"abstract": e["abstract"], "kind": kind, "tracks": []})
            continue
        tol = float(e.get("hue_tol") or HUE_TOL_DEFAULT)
        # spec areas are px at 1024; hue-agnostic matches default to a floor that drops the
        # fading residue the tracker leaves behind a vanishing object (O-43: 60-170 px)
        min_area = int((e.get("min_area") or (MIN_AREA_AGNOSTIC if hue is None else 0)) * scale**2)
        cands = [
            t
            for t in tracks
            if (hue is None or hue_matches(t, hue, tol))
            and max(t.areas) >= min_area
            and t.track_id not in bound
        ]
        match = match or "largest"
        chosen: list[Any] = []
        if match == "moving":
            chosen = sorted(
                [t for t in cands if t.first_frame == 0 and moves(t)], key=lambda t: -max(t.areas)
            )
        elif match == "largest_moving":
            mv = [t for t in cands if t.first_frame == 0 and moves(t)]
            if mv:
                chosen = [max(mv, key=lambda t: max(t.areas))]
        elif match == "still":
            chosen = sorted(
                [t for t in cands if t.first_frame == 0 and not moves(t)],
                key=lambda t: -max(t.areas),
            )
        elif match == "vanishing":
            # any birth: a sinking or shrinking object is re-tracked under new ids as its
            # area changes (O-43's odd one out is five fragments in sample 00002); one
            # element per hue, the earliest-born fragment, the rest bound and ignored
            van = sorted(
                [t for t in cands if t.last_frame < n_frames - 1], key=lambda t: t.first_frame
            )

            def fragment(t: Any) -> bool:
                c0 = t.centroids[t.first_frame]
                for c in chosen:
                    k = min(t.first_frame, c.last_frame)
                    cc = c.centroids[k] if c.centroids[k] is not None else c.centroids[c.last_frame]
                    if cc is not None and np.hypot(cc[0] - c0[0], cc[1] - c0[1]) <= 80 * scale:
                        return True
                return False

            for t in van:
                if fragment(t):
                    bound.add(t.track_id)
                else:
                    chosen.append(t)
        elif match == "largest":
            alive = [t for t in cands if t.first_frame == 0] or cands
            if alive:
                chosen = [max(alive, key=lambda t: max(t.areas))]
        elif match == "each":
            chosen = sorted([t for t in cands if t.first_frame == 0], key=lambda t: -max(t.areas))
        elif match == "late":
            late = [t for t in cands if t.first_frame > 0]
            if late:
                chosen = [min(late, key=lambda t: t.first_frame)]
                bound |= {t.track_id for t in late}
        elif match == "any":
            if cands:
                chosen = [max(cands, key=lambda t: max(t.areas))]
                bound |= {t.track_id for t in cands}
        for t in chosen:
            elements.append(
                Element(
                    e["abstract"],
                    e["real"],
                    t.track_id,
                    kind,
                    e.get("sprite"),
                    detail=e.get("detail"),
                )
            )
            bound.add(t.track_id)
        rep["elements"].append(
            {
                "abstract": e["abstract"],
                "kind": kind,
                "hue": hue,
                "match": match,
                "tracks": [t.track_id for t in chosen],
                "candidates": len(cands),
            }
        )
        if not chosen and kind in ("mover", "vanisher", "trail", "beam"):
            rep.setdefault("missing", []).append(e["abstract"])
    ignore = set()
    for t in tracks:
        if t.track_id in bound:
            continue
        ignore.add(t.track_id)
        rep["unbound"].append(
            {
                "id": t.track_id,
                "hue": int(round(t.hue)),
                "max_area": int(max(t.areas)),
                "moving": moves(t),
            }
        )
    rep["unbound_moving"] = sum(1 for u in rep["unbound"] if u["moving"] and u["max_area"] >= 400)
    listing = {e["abstract"]: k for k, e in enumerate(spec["elements"])}
    elements.sort(key=lambda e: listing.get(e.abstract, 99))
    aspect_image, aspect_video = sample_aspects(abstract_dir)
    sp = Staging(
        family=spec["family"],
        key=spec["key"],
        scene=spec["scene"],
        camera=spec["camera"],
        ground_abstract=spec["ground_abstract"],
        ground=spec["ground"],
        elements=elements,
        motion=spec["motion"],
        bans=spec.get("bans") or "hands, people, labels or text",
        aspect_image=spec.get("aspect_image") or aspect_image,
        aspect_video=spec.get("aspect_video") or aspect_video,
        ignore_tracks=tuple(sorted(ignore)),
        layout=spec.get("layout"),
        setting=spec.get("setting") or "",
        lighting=spec.get("lighting") or "",
        props=tuple(spec.get("props") or ()),
        style=spec.get("style") or "",
        motion_detail=spec.get("motion_detail") or "",
        variant=spec.get("variant") or "",
    )
    return Binding(sp, ignore, rep)


# ---------------------------------------------------------------- selection


def contact_sheet(video: Path, dest: Path, n: int = SHEET_FRAMES, side: int = 320) -> Path | None:
    """``n`` evenly spaced frames in one row, frame index stamped."""
    cap = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    if not frames:
        return None
    idx = np.linspace(0, len(frames) - 1, n).astype(int)
    tiles = []
    for i in idx:
        f = frames[i]
        h, w = f.shape[:2]
        s = side / max(h, w)
        t = cv2.resize(f, (max(1, int(w * s)), max(1, int(h * s))))
        cv2.putText(t, str(int(i)), (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)
        tiles.append(t)
    hmax = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, hmax - t.shape[0], 0, 2, cv2.BORDER_CONSTANT) for t in tiles]
    cv2.imwrite(str(dest), np.hstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return dest


def margin_score(score: dict[str, Any]) -> float:
    """How far inside the trajectory bars a draw sits (0 = perfect; >1 somewhere = failing).

    Per object, each measured quantity is divided by its bar and the mean is taken; the
    draw's score is the mean over objects.  Used only to ORDER accepted draws before the
    reviewer looks; never to accept.
    """
    objs = score.get("track", {}).get("objects", [])
    if not objs:
        return 9.0
    per = []
    for o in objs:
        parts = []
        miss = [m for m in o.get("waypoint_miss_px", []) if m >= 0]
        if miss:
            parts.append(max(miss) / 160.0)
        for k, bar in (("end_px", 60.0), ("frame0_px", 60.0), ("settle_px", 25.0)):
            v = o.get(k)
            if v is not None and np.isfinite(v):
                parts.append(v / bar)
        parts.append(o.get("speed_ratio", 0.0) / 4.0)
        parts.append(max(0, o.get("flips_video", 0) - o.get("flips_abstract", 0)) / 2.0)
        parts.append(o.get("colour_shift_lab", 0.0) / 50.0)
        parts.append((1.0 - o.get("found_frac", 1.0)) / 0.7)
        per.append(float(np.mean(parts)))
    return float(np.mean(per))


def write_selection(out: Path, res: Any) -> dict[str, Any]:
    """Pre-selection over the draws: gate verdicts, margin, realism rank."""
    rows = []
    realism_order = (res.realism or {}).get("order") if res.realism else None
    passers = [d for d in res.draws if d.get("verdict") == "ACCEPT"]
    for d in res.draws:
        sc_path = Path(d["video"]).with_suffix(".score.json")
        margin = 9.0
        if sc_path.exists():
            margin = margin_score(json.loads(sc_path.read_text()))
        rank = None
        if realism_order and d in passers:
            rank = (
                realism_order.index(passers.index(d)) if passers.index(d) in realism_order else None
            )
        rows.append(
            {
                "draw": d["draw"],
                "video": d["video"],
                "verdict": d.get("verdict"),
                "reasons": d.get("reasons", []),
                "margin": round(margin, 3),
                "realism_rank": rank,
                "error": d.get("error"),
            }
        )
    accepted = sorted(
        [r for r in rows if r["verdict"] == "ACCEPT"],
        key=lambda r: (r["realism_rank"] if r["realism_rank"] is not None else 99, r["margin"]),
    )
    sel = {
        "verdict": "ACCEPT" if accepted else "REJECT",
        "prelim_best": accepted[0]["draw"] if accepted else None,
        "order": [r["draw"] for r in accepted]
        + [r["draw"] for r in sorted(rows, key=lambda r: r["margin"]) if r["verdict"] != "ACCEPT"],
        "draws": rows,
    }
    (out / "selection.json").write_text(json.dumps(sel, indent=1))
    return sel


# ---------------------------------------------------------------- specs


def load_specs(path: Path, want: list[str] | None = None) -> dict[str, list[dict[str, Any]]]:
    """Load the variant registry as ``{family: [spec, ...]}``.

    Two shapes are accepted.  The v3 registry gives each family THREE stagings --
    ``{"G-8": {"variants": [{...}, {...}, {...}]}}`` -- which is what a diverse run needs: one
    family's five samples are re-staged three different ways rather than five times in the same
    kitchen.  The v1 shape, ``{"G-8": {"chosen": {...}}}``, is still read so an older registry
    keeps working.

    Args:
        path: The registry JSON.
        want: Variant ids to keep (``["A", "C"]``), or None for all.

    Returns:
        Family -> list of specs, each carrying ``family`` and ``key``.
    """
    raw = json.loads(path.read_text())
    out: dict[str, list[dict[str, Any]]] = {}
    keep = set(want) if want else None
    for fam, v in raw.items():
        variants = v.get("variants") or ([v["chosen"]] if v.get("chosen") else [])
        specs = []
        for k, spec in enumerate(variants):
            vid = spec.get("variant") or "ABCDEFGH"[k]
            if keep and vid not in keep:
                continue
            specs.append(dict(spec) | {"family": fam, "key": spec["key"], "variant": vid})
        keys = [x["key"] for x in specs]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{fam}: duplicate variant keys {keys}")
        if specs:
            out[fam] = specs
    return out


# ---------------------------------------------------------------- run


def run_variant(
    client: Any,
    item: Item,
    spec: dict[str, Any],
    out_root: Path,
    m: int,
    n: int,
    skip_video: bool,
) -> dict[str, Any]:
    """The whole recipe for one bench item under ONE variant, plus sheets and pre-selection.

    Products live under ``<out>/<family>/<sample>/<variant key>/``; the upscaled abstract and
    its contact sheet stay one level up at ``<family>/<sample>/``, shared by the family's three
    variants rather than decoded three times.
    """
    sample_dir = out_root / item.family / item.sample
    out = sample_dir / spec["key"]
    out.mkdir(parents=True, exist_ok=True)
    done = out / "item.json"
    if done.exists():
        prev = json.loads(done.read_text())
        if prev.get("complete") and not (skip_video and prev.get("verdict") != "PLATES_ONLY"):
            logger.info("%s already complete (%s)", item.key, prev.get("verdict"))
            return prev
    abstract_dir = GT.upscaled_abstract(item.abstract_dir, sample_dir)
    tracks, frames, fps = GT.tracks_for(abstract_dir)
    b = bind(spec, tracks, abstract_dir)
    rec: dict[str, Any] = {
        "item": item.key,
        "family": item.family,
        "sample": item.sample,
        "domain": item.domain,
        "variant": spec["key"],
        "variant_id": spec.get("variant", ""),
        "domain_tag": spec.get("domain_tag", ""),
        "binding": b.report,
        "complete": False,
    }
    if not (abstract_dir / "prompt.txt").exists() and (item.abstract_dir / "prompt.txt").exists():
        shutil.copyfile(item.abstract_dir / "prompt.txt", abstract_dir / "prompt.txt")
    shutil.copyfile(item.abstract_dir / "prompt.txt", sample_dir / "prompt.txt")
    if b.report.get("missing"):
        rec["verdict"] = "BIND_FAIL"
        rec["reasons"] = [f"no track for {x}" for x in b.report["missing"]]
        rec["complete"] = True
        done.write_text(json.dumps(rec, indent=1))
        logger.warning("%s: %s", item.key, rec["reasons"])
        return rec
    res = GT.run_staging(client, b.staging, out_root, m, n, skip_video, abstract_dir, out)
    (out / "spec.json").write_text(json.dumps(spec, indent=1))
    rec["verdict"] = res.verdict
    rec["plates"] = res.plates.get("status")
    rec["draws"] = res.draws
    rec["best"] = res.best
    # sheets for the reviewer (and the gallery); the abstract sheet is per SAMPLE, not per variant
    if not (sample_dir / "abstract_sheet.jpg").exists():
        contact_sheet(abstract_dir / "ground_truth.mp4", sample_dir / "abstract_sheet.jpg")
    for name in ("plate_first", "plate_final", "plate_first_overlay", "plate_final_overlay"):
        src = out / f"{name}.png"
        if src.exists():
            im = cv2.imread(str(src))
            h, w = im.shape[:2]
            s = 640 / max(h, w)
            cv2.imwrite(
                str(out / f"{name}.jpg"),
                cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA),
                [cv2.IMWRITE_JPEG_QUALITY, 82],
            )
    for d in res.draws:
        v = Path(d["video"])
        if v.exists() and not (v.parent / "sheet.jpg").exists():
            contact_sheet(v, v.parent / "sheet.jpg")
    if not skip_video:
        rec["selection"] = write_selection(out, res)
        rec["complete"] = True
    done.write_text(json.dumps(rec, indent=1))
    return rec


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    p.add_argument("--bench-root", type=Path, default=DEFAULT_BENCH)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--families", nargs="*", default=None)
    p.add_argument("--samples", nargs="*", default=None, help="e.g. 00000 00001")
    p.add_argument(
        "--variants",
        nargs="*",
        default=None,
        help="which of a family's stagings to run, by variant id: A B C (default: all)",
    )
    p.add_argument(
        "--shard-index", type=int, default=int(os.environ.get("JOB_COMPLETION_INDEX", 0))
    )
    p.add_argument("--shard-count", type=int, default=int(os.environ.get("SHARD_COUNT", 1)))
    p.add_argument("--candidates", type=int, default=5)
    p.add_argument("--draws", type=int, default=5)
    p.add_argument("--skip-video", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="bind and print, no API calls")
    p.add_argument("--list", action="store_true")
    p.add_argument("--summarize", action="store_true", help="write the abstract summary")
    p.add_argument("--summary-out", type=Path, default=DEFAULT_SUMMARY)
    p.add_argument("--cache-root", type=Path, default=LOCAL_ROOT / "up")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    items = list_items(args.bench_root)
    if args.families:
        items = [i for i in items if i.family in set(args.families)]
    if args.samples:
        items = [i for i in items if i.sample in set(args.samples)]
    if args.list:
        for i in items:
            print(i.key, i.domain, i.famdir)
        return 0
    if args.summarize:
        # shard by FAMILY so a family's five samples stay in one shard
        fams = sorted({i.family for i in items})
        mine = {f for k, f in enumerate(fams) if k % args.shard_count == args.shard_index}
        summarize([i for i in items if i.family in mine], args.summary_out, args.cache_root)
        return 0
    specs = load_specs(args.spec, args.variants)
    items = [i for i in items if i.family in specs]
    # the unit of work is (item, variant): 500 items x 3 variants = 1500 units, sharded evenly
    units = [(i, v) for i in items for v in specs[i.family]]
    units = [u for k, u in enumerate(units) if k % args.shard_count == args.shard_index]
    logger.info(
        "shard %d/%d: %d units (%d items x up to %d variants)",
        args.shard_index,
        args.shard_count,
        len(units),
        len(items),
        max((len(v) for v in specs.values()), default=0),
    )
    if args.dry_run:
        for i, spec in units:
            ab = GT.upscaled_abstract(i.abstract_dir, args.cache_root / i.family / i.sample)
            tracks, _f, _fps = GT.tracks_for(ab)
            b = bind(spec, tracks, ab)
            print(
                i.key,
                spec["key"],
                "elements",
                [(e.kind, e.track) for e in b.staging.elements],
                "ignore",
                len(b.ignore),
                "missing",
                b.report.get("missing", []),
            )
        return 0
    # 10 min per request: an Omni draw takes 1-4 min, a Nano Banana edit under a minute; a
    # hung request (one sat 12+ min on 2026-09-14) must fail fast enough to be retried
    client = G.make_client(timeout_ms=600_000)
    rows = []
    for i, spec in units:
        try:
            rec = run_variant(
                client, i, spec, args.out, args.candidates, args.draws, args.skip_video
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("%s/%s failed: %s", i.key, spec["key"], exc)
            rec = {
                "item": i.key,
                "variant": spec["key"],
                "verdict": "ERROR",
                "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            }
            d = args.out / i.family / i.sample / spec["key"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "item.json").write_text(json.dumps(rec, indent=1))
        passed = sum(1 for d in rec.get("draws", []) if d.get("verdict") == "ACCEPT")
        rows.append(
            f"{i.key:14s} {spec['key']:28s} {rec.get('verdict', '?'):12s} "
            f"pass={passed}/{len(rec.get('draws', []))}"
        )
        logger.info(rows[-1])
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
