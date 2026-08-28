#!/usr/bin/env python3
"""Audit which VBVR-Bench items we can recover generator latent state for, and how.

Component 3 (VBVR-Natural) wants to derive an *answer mask* analytically from the
generator's latent state, composite the answer deterministically inside it, and let a
generative model work only outside it.  That is only buildable if we can obtain the latent
state of a bench item.  The published bench ships four files per item -- ``first_frame.png``,
``final_frame.png``, ``ground_truth.mp4``, ``prompt.txt`` -- and no ``metadata.json``, so the
state has to come from somewhere else.  This script measures, per family, which of five
routes is actually available:

``local_metadata``
    A per-item ``metadata.json`` exists on the PVC for this family (bench item itself, or a
    training clip of the same family that is byte-identical to the bench clip).
``regenerable``
    No per-item file, but the generator's parameter schema, ``param_hash`` and ``seed`` are
    in hand for this family somewhere on the PVC (training corpus or a regenerated
    ``theme-smoke`` / ``natural-alt`` item), so bench state can be re-fitted or the natural
    twins can be built from *training* items that do carry state.
``prompt_derivable``
    The prompt varies per instance and its varying slots carry instance parameters
    (numbers, colour names, coordinates).
``pixel_derivable``
    Nothing textual, but the abstract render separates into a small, stable set of saturated
    colour clusters, so state can be re-extracted from pixels.
``none``
    None of the above cleared its bar.

Everything reported is measured from the filesystem: file inventories, the real key sets of
``VBVR-Bench.json`` and ``bench_metadata.csv``, token-aligned prompt slots, and cv2 colour
clustering on sampled frames.  Nothing is inferred from documentation.

Example:
    python scripts/natural_alt/audit_bench_state.py \\
        --bench-root /outputs/vbvr-bench --train-root /outputs/vbvr \\
        --review-root /outputs/theme-smoke --review-root /outputs/natural-alt/input \\
        --sample-items 2 --out /outputs/analysis/vbvr_bench_state_audit.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import cv2
import numpy as np

logger = logging.getLogger(__name__)

SCHEMA = "vbvr-bench-state-audit/v1"

ITEM_FILES = ("first_frame.png", "final_frame.png", "ground_truth.mp4", "prompt.txt")
STATE_FILES = ("metadata.json", "params.json", "state.json")

ROUTE_LOCAL = "local_metadata"
ROUTE_REGEN = "regenerable"
ROUTE_PROMPT = "prompt_derivable"
ROUTE_PIXEL = "pixel_derivable"
ROUTE_NONE = "none"
ROUTE_ORDER = (ROUTE_LOCAL, ROUTE_REGEN, ROUTE_PROMPT, ROUTE_PIXEL, ROUTE_NONE)

# Key names in a bench index that would mean the publishers shipped generator state.
STATE_KEY_RE = re.compile(r"seed|param|hash|state|metadata|config|answer|label|gt_|solution", re.I)

FAMILY_RE = re.compile(r"^([GO]-\d+)")
# <family>_<generator>_data-generator -- the generator name is what metadata.json records.
TASK_DIR_RE = re.compile(r"^([GO]-\d+)_(.+?)_data-generator$")

COLOUR_WORDS = frozenset(
    """red green blue yellow purple orange pink brown black white grey gray cyan magenta
    violet indigo maroon navy teal olive lime aqua beige gold silver crimson turquoise
    lavender salmon coral khaki tan azure amber scarlet emerald""".split()
)
NUMBER_RE = re.compile(r"(?<![A-Za-z])-?\d+(?:\.\d+)?")
COORD_RE = re.compile(r"\(\s*-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?\s*\)|\b\d+\s*[xX]\s*\d+\b")

# Colour-cluster thresholds. Saturated == S >= SAT_MIN and V >= VAL_MIN in OpenCV HSV
# (H 0-179, S/V 0-255); a blob must cover MIN_AREA_FRAC of the frame to count.
SAT_MIN = 60
VAL_MIN = 40
HUE_BINS = 18
MIN_AREA_FRAC = 2.5e-4

# Bars for the pixel route: enough distinct clusters to encode a state, few enough that they
# are objects rather than texture, and a hue palette that survives to the final frame.
PIXEL_MIN_CLUSTERS = 2
PIXEL_MAX_CLUSTERS = 60
PIXEL_MIN_HUE_JACCARD = 0.5


@dataclass
class ColourClusters:
    """Saturated colour blobs found on one frame."""

    n_clusters: int
    saturated_frac: float
    hue_bins: list[int]
    clusters: list[dict[str, Any]]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        return asdict(self)


@dataclass
class PixelState:
    """Colour-separability of a family's abstract renders, sampled over items."""

    n_items_sampled: int
    per_item: list[dict[str, Any]] = field(default_factory=list)
    median_clusters_first: float = 0.0
    median_clusters_final: float = 0.0
    median_hue_jaccard: float = 0.0
    count_stable_frac: float = 0.0
    separable: bool = False
    first_frame_separable: bool = False
    blocker: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        return asdict(self)


@dataclass
class PromptState:
    """How much instance state a family's prompt text carries."""

    n_bench_prompts: int
    n_bench_distinct: int
    n_train_prompts: int
    n_train_distinct: int
    dominant_template_frac: float
    n_slots: int
    slots: list[dict[str, Any]] = field(default_factory=list)
    has_numbers: bool = False
    has_colour_words: bool = False
    has_coordinates: bool = False
    carries_instance_params: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        return asdict(self)


@dataclass
class TrainFamilyState:
    """What the 100k training corpus holds for one family."""

    present: bool
    task_dirs: list[str] = field(default_factory=list)
    n_clips: int = 0
    n_clips_scanned: int = 0
    n_with_metadata: int = 0
    metadata_coverage: float = 0.0
    extra_files: dict[str, int] = field(default_factory=dict)
    metadata_keys: list[str] = field(default_factory=list)
    parameter_keys: list[str] = field(default_factory=list)
    has_seed: bool = False
    has_param_hash: bool = False
    generator_repo: str | None = None
    generator_commit: str | None = None
    example_metadata_path: str | None = None
    bench_clip_matches: int = 0
    bench_clip_match_checked: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        return asdict(self)


@dataclass
class ReviewFamilyState:
    """Regenerated latent state we already produced for one family."""

    present: bool
    n_metadata_files: int = 0
    parameter_keys: list[str] = field(default_factory=list)
    generators: list[str] = field(default_factory=list)
    has_seed: bool = False
    has_param_hash: bool = False
    generator_repo: str | None = None
    example_paths: list[str] = field(default_factory=list)
    example_parameters: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        return asdict(self)


@dataclass
class FamilyAudit:
    """Per-family verdict plus every measurement it rests on."""

    family_id: str
    generator: str
    split: str
    task_dir: str
    n_items: int
    item_ids: list[str]
    item_files: dict[str, int]
    items_missing_files: list[str]
    item_state_files: dict[str, int]
    train: TrainFamilyState
    review: ReviewFamilyState
    prompt: PromptState
    pixel: PixelState
    state_route: str
    route_evidence: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable view."""
        out = asdict(self)
        return out


def family_of(name: str) -> str:
    """Return the ``G-nn`` / ``O-nn`` family id embedded in a directory name."""
    m = FAMILY_RE.match(name)
    return m.group(1) if m else name


def split_task_dir(name: str) -> tuple[str, str]:
    """Split a bench task directory into ``(family_id, generator_name)``."""
    m = TASK_DIR_RE.match(name)
    if m:
        return m.group(1), m.group(2)
    return family_of(name), name


def _read_text(path: Path) -> str:
    """Read a text file, tolerating undecodable bytes."""
    return path.read_text(encoding="utf-8", errors="replace")


def analyse_frame_colours(
    image_bgr: np.ndarray,
    min_area_frac: float = MIN_AREA_FRAC,
) -> ColourClusters:
    """Find saturated colour blobs on one frame.

    Args:
        image_bgr: Frame as an OpenCV BGR array.
        min_area_frac: Minimum blob area as a fraction of the frame, to skip antialiasing.

    Returns:
        The blobs, their hue bins, areas and centroids.
    """
    if image_bgr is None or image_bgr.size == 0:
        return ColourClusters(0, 0.0, [], [], error="empty image")
    h, w = image_bgr.shape[:2]
    total = float(h * w)
    min_area = max(4, int(round(min_area_frac * total)))
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    sat_mask = (hsv[:, :, 1] >= SAT_MIN) & (hsv[:, :, 2] >= VAL_MIN)
    saturated_frac = float(sat_mask.sum() / total)

    hue = hsv[:, :, 0].astype(np.int32)
    bin_width = max(1, int(round(180 / HUE_BINS)))
    hue_bin = np.clip(hue // bin_width, 0, HUE_BINS - 1)

    clusters: list[dict[str, Any]] = []
    bins_present: list[int] = []
    for b in range(HUE_BINS):
        mask = (sat_mask & (hue_bin == b)).astype(np.uint8)
        if int(mask.sum()) < min_area:
            continue
        n_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
        used = False
        for lab in range(1, n_labels):
            area = int(stats[lab, cv2.CC_STAT_AREA])
            if area < min_area:
                continue
            used = True
            sel = labels == lab
            mean_bgr = image_bgr[sel].mean(axis=0)
            clusters.append(
                {
                    "hue_bin": b,
                    "area_px": area,
                    "area_frac": round(area / total, 6),
                    "centroid": [
                        round(float(centroids[lab][0]), 2),
                        round(float(centroids[lab][1]), 2),
                    ],
                    "mean_rgb": [
                        int(round(float(mean_bgr[2]))),
                        int(round(float(mean_bgr[1]))),
                        int(round(float(mean_bgr[0]))),
                    ],
                }
            )
        if used:
            bins_present.append(b)
    clusters.sort(key=lambda c: -c["area_px"])
    return ColourClusters(
        n_clusters=len(clusters),
        saturated_frac=round(saturated_frac, 5),
        hue_bins=bins_present,
        clusters=clusters[:24],
    )


def _jaccard(a: Sequence[int], b: Sequence[int]) -> float:
    """Return the Jaccard overlap of two small integer sets."""
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / max(1, len(sa | sb))


def analyse_pixel_state(item_dirs: Sequence[Path]) -> PixelState:
    """Measure colour separability and first/final stability over sampled items.

    Args:
        item_dirs: Bench item directories to sample.

    Returns:
        Per-item cluster readings plus the family-level separability verdict.
    """
    per_item: list[dict[str, Any]] = []
    firsts: list[int] = []
    finals: list[int] = []
    jaccards: list[float] = []
    stable = 0
    for d in item_dirs:
        fp, lp = d / "first_frame.png", d / "final_frame.png"
        entry: dict[str, Any] = {"item": d.name}
        if not fp.exists() or not lp.exists():
            entry["error"] = "missing frame"
            per_item.append(entry)
            continue
        first = cv2.imread(str(fp), cv2.IMREAD_COLOR)
        final = cv2.imread(str(lp), cv2.IMREAD_COLOR)
        cf = analyse_frame_colours(first)
        cl = analyse_frame_colours(final)
        j = _jaccard(cf.hue_bins, cl.hue_bins)
        entry["first"] = cf.to_dict()
        entry["final"] = cl.to_dict()
        entry["hue_jaccard"] = round(j, 4)
        entry["count_stable"] = cf.n_clusters == cl.n_clusters
        per_item.append(entry)
        firsts.append(cf.n_clusters)
        finals.append(cl.n_clusters)
        jaccards.append(j)
        stable += int(cf.n_clusters == cl.n_clusters)

    n = len(firsts)
    med_first = float(np.median(firsts)) if firsts else 0.0
    med_final = float(np.median(finals)) if finals else 0.0
    med_j = float(np.median(jaccards)) if jaccards else 0.0
    first_ok = bool(n > 0 and PIXEL_MIN_CLUSTERS <= med_first <= PIXEL_MAX_CLUSTERS)
    separable = bool(first_ok and med_j >= PIXEL_MIN_HUE_JACCARD)

    # Why the strict bar failed matters: the causes have opposite design consequences.
    # 'no_saturated_colour' is a greyscale/outline family whose state may well be recoverable
    # by shape -- this instrument measures COLOUR separability only and cannot see it.
    # 'palette_changes' is a family whose ANSWER is a colour change (O-16 colour addition):
    # first-frame separability is intact and the low Jaccard is the task, not a bad render.
    blocker: str | None = None
    if n == 0:
        blocker = "no_items_sampled"
    elif med_first < PIXEL_MIN_CLUSTERS:
        blocker = "no_saturated_colour" if med_first == 0 else "too_few_clusters"
    elif med_first > PIXEL_MAX_CLUSTERS:
        blocker = "too_many_clusters"
    elif med_j < PIXEL_MIN_HUE_JACCARD:
        blocker = "palette_changes"
    return PixelState(
        n_items_sampled=len(item_dirs),
        per_item=per_item,
        median_clusters_first=med_first,
        median_clusters_final=med_final,
        median_hue_jaccard=round(med_j, 4),
        count_stable_frac=round(stable / n, 4) if n else 0.0,
        separable=separable,
        first_frame_separable=first_ok,
        blocker=blocker,
    )


def _classify_slot_values(values: Sequence[str]) -> str:
    """Label a prompt slot by what its varying values look like."""
    vals = [v.strip(" .,;:()[]") for v in values]
    if any(COORD_RE.search(v) for v in vals):
        return "coordinate"
    if all(v and NUMBER_RE.fullmatch(v) for v in vals if v):
        return "numeric"
    if any(v.lower() in COLOUR_WORDS for v in vals):
        return "colour"
    if any(NUMBER_RE.search(v) for v in vals):
        return "numeric_mixed"
    return "word"


def analyse_prompt_slots(
    bench_prompts: Sequence[str],
    train_prompts: Sequence[str],
    max_slot_values: int = 6,
) -> PromptState:
    """Token-align a family's prompts and classify the positions that vary.

    Alignment is by whitespace token index within the dominant token-count group, the same
    idea as ``recover_prompt_fields.py``: any position whose value differs across prompts is
    an instance slot.

    Args:
        bench_prompts: The family's bench ``prompt.txt`` contents.
        train_prompts: The family's prompts from the training ``metadata.csv``.
        max_slot_values: How many example values to keep per slot.

    Returns:
        Slot inventory plus the surface-level parameter flags.
    """
    pool = [p for p in (list(train_prompts) or list(bench_prompts)) if p]
    groups: dict[int, list[list[str]]] = defaultdict(list)
    for p in pool:
        toks = p.split()
        groups[len(toks)].append(toks)
    slots: list[dict[str, Any]] = []
    dominant_frac = 0.0
    if pool and groups:
        n_tok, rows = max(groups.items(), key=lambda kv: len(kv[1]))
        dominant_frac = len(rows) / len(pool)
        for i in range(n_tok):
            vals = {r[i] for r in rows}
            if len(vals) <= 1:
                continue
            sample = sorted(vals)[:max_slot_values]
            slots.append(
                {
                    "token_index": i,
                    "n_values": len(vals),
                    "kind": _classify_slot_values(sorted(vals)[:64]),
                    "sample_values": sample,
                }
            )

    joined = " ".join(pool[:200])
    has_numbers = bool(NUMBER_RE.search(joined))
    has_colours = any(w.strip(" .,;:()[]").lower() in COLOUR_WORDS for w in joined.split())
    has_coords = bool(COORD_RE.search(joined))
    param_kinds = {"numeric", "numeric_mixed", "coordinate", "colour"}
    carries = bool(slots) and any(s["kind"] in param_kinds for s in slots)
    return PromptState(
        n_bench_prompts=len(bench_prompts),
        n_bench_distinct=len(set(bench_prompts)),
        n_train_prompts=len(train_prompts),
        n_train_distinct=len(set(train_prompts)),
        dominant_template_frac=round(dominant_frac, 4),
        n_slots=len(slots),
        slots=slots[:40],
        has_numbers=has_numbers,
        has_colour_words=has_colours,
        has_coordinates=has_coords,
        carries_instance_params=carries,
    )


def _carries_parameters(keys: Iterable[str]) -> bool:
    """Return True if any field name would hold generator parameters."""
    return any(k.lower().startswith(("param", "arg", "config", "state")) for k in keys)


def summarise_bench_index(path: Path, preview: int = 100) -> dict[str, Any]:
    """Report every field ``VBVR-Bench.json`` carries and whether any is generator state.

    Args:
        path: Path to ``VBVR-Bench.json``.
        preview: Characters of each value to quote.

    Returns:
        Key union, per-key types/sizes, and explicit parameter/seed/hash flags.
    """
    if not path.exists():
        return {"path": str(path), "present": False}
    try:
        data = json.loads(_read_text(path))
    except (ValueError, OSError) as exc:
        return {"path": str(path), "present": True, "error": f"{type(exc).__name__}: {exc}"}
    records = data if isinstance(data, list) else data.get("data", data.get("items", []))
    if isinstance(records, dict):
        records = list(records.values())
    keys: Counter[str] = Counter()
    kinds: dict[str, set[str]] = defaultdict(set)
    examples: dict[str, str] = {}
    maxlen: dict[str, int] = defaultdict(int)
    for rec in records:
        if not isinstance(rec, dict):
            continue
        for k, v in rec.items():
            keys[k] += 1
            kinds[k].add(type(v).__name__)
            s = str(v)
            maxlen[k] = max(maxlen[k], len(s))
            examples.setdefault(k, s[:preview])
    key_report = [
        {
            "key": k,
            "n_records_with_key": keys[k],
            "types": sorted(kinds[k]),
            "max_len": maxlen[k],
            "is_data_uri": examples[k].startswith("data:"),
            "example": examples[k],
            "name_matches_state_pattern": bool(STATE_KEY_RE.search(k)),
        }
        for k in sorted(keys)
    ]
    matched = [r["key"] for r in key_report if r["name_matches_state_pattern"]]
    return {
        "path": str(path),
        "present": True,
        "n_records": len(records),
        "keys": sorted(keys),
        "key_report": key_report,
        "keys_matching_state_pattern": matched,
        "carries_parameters": _carries_parameters(keys),
        "carries_seed": any(k.lower() == "seed" for k in keys),
        "carries_param_hash": any("param_hash" in k.lower() for k in keys),
    }


def summarise_bench_csv(path: Path) -> dict[str, Any]:
    """Report the fields ``bench_metadata.csv`` carries (real CSV reader, never ``cut``)."""
    if not path.exists():
        return {"path": str(path), "present": False}
    with path.open(newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.DictReader(fh)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    newline_rows = sum(1 for r in rows if any("\n" in (v or "") for v in r.values()))
    return {
        "path": str(path),
        "present": True,
        "n_rows": len(rows),
        "fieldnames": fields,
        "rows_with_embedded_newline": newline_rows,
        "fields_matching_state_pattern": [f for f in fields if STATE_KEY_RE.search(f)],
        "carries_parameters": _carries_parameters(fields),
        "carries_seed": any(f.lower() == "seed" for f in fields),
        "carries_param_hash": any("param_hash" in f.lower() for f in fields),
        "example_row": rows[0] if rows else None,
    }


def load_train_prompts(train_root: Path, metadata_csv: Path | None = None) -> dict[str, list[str]]:
    """Group the 100k training prompts by family, using a real CSV reader.

    ~5 % of prompts contain newlines, so ``cut``/``split`` on the raw file is wrong.

    Args:
        train_root: ``/outputs/vbvr``.
        metadata_csv: Override for the balanced metadata CSV.

    Returns:
        ``{family_id: [prompt, ...]}``.
    """
    path = metadata_csv or (train_root / "Wan2.2-TI2V-5B" / "metadata.csv")
    out: dict[str, list[str]] = defaultdict(list)
    if not path.exists():
        logger.warning("training metadata.csv not found at %s", path)
        return out
    with path.open(newline="", encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh):
            video = (row.get("video") or "").strip()
            if not video:
                continue
            out[family_of(video.split("/")[0])].append(row.get("prompt") or "")
    return dict(out)


def _scandirs(parent: Path) -> list[Path]:
    """List a directory's subdirectories with one readdir (``d_type``, no per-entry stat).

    cephfs makes a per-entry ``stat`` expensive at 10k clips x 100 families, so the training
    corpus is walked with ``os.scandir`` throughout.

    Args:
        parent: Directory to list.

    Returns:
        Sorted subdirectory paths (empty if unreadable).
    """
    try:
        with os.scandir(parent) as it:
            return sorted((Path(e.path) for e in it if e.is_dir()), key=lambda p: p.name)
    except OSError:
        return []


def _digest(path: Path, chunk: int = 1 << 20) -> str:
    """Return the md5 of a file."""
    h = hashlib.md5()  # noqa: S324 - content identity, not security
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def match_bench_clips_to_train(
    bench_items: Sequence[Path],
    task_dirs: Sequence[Path],
    max_clips: int = 20000,
) -> int:
    """Count bench clips that are byte-identical to a training clip of the same family.

    Size is the prefilter (one ``stat`` per clip); md5 confirms only size collisions, so a
    10k-clip family costs a few hundred hashes rather than 10k full reads.

    Args:
        bench_items: Bench item directories.
        task_dirs: Training task directories for the same family.
        max_clips: Cap on training clips inspected.

    Returns:
        Number of bench items matched to a training clip.
    """
    want: dict[int, list[Path]] = defaultdict(list)
    for item in bench_items:
        clip = item / "ground_truth.mp4"
        if clip.exists():
            want[clip.stat().st_size].append(clip)
    if not want:
        return 0
    bench_digests: dict[Path, str] = {}
    matched: set[Path] = set()
    seen = 0
    for task_dir in task_dirs:
        for clip_dir in _scandirs(task_dir):
            seen += 1
            if seen > max_clips:
                break
            try:
                size = (clip_dir / "ground_truth.mp4").stat().st_size
            except OSError:
                continue
            candidates = [c for c in want.get(size, ()) if c not in matched]
            if not candidates:
                continue
            digest = _digest(clip_dir / "ground_truth.mp4")
            for cand in candidates:
                if cand not in bench_digests:
                    bench_digests[cand] = _digest(cand)
                if bench_digests[cand] == digest:
                    matched.add(cand)
    return len(matched)


def audit_train_family(
    train_root: Path,
    family_id: str,
    scan_clips: int,
    bench_items: Sequence[Path],
    hash_match: bool,
) -> TrainFamilyState:
    """Measure what the training corpus holds for one family.

    Args:
        train_root: ``/outputs/vbvr``.
        family_id: ``G-18`` etc.
        scan_clips: How many clips to stat for extra files.
        bench_items: Bench item dirs, for the byte-identity check.
        hash_match: Run the bench/train clip identity check.

    Returns:
        Clip counts, metadata coverage, parameter schema and identity-match count.
    """
    fam_dirs = [d for d in _scandirs(train_root) if d.name.startswith(f"{family_id}_")]
    if not fam_dirs:
        return TrainFamilyState(present=False)
    task_dirs = [t for d in fam_dirs for t in _scandirs(d)]
    clips = [c for t in task_dirs for c in _scandirs(t)]
    scanned = clips if scan_clips <= 0 else clips[:scan_clips]
    extra: Counter[str] = Counter()
    n_meta = 0
    example: Path | None = None
    for clip in scanned:
        try:
            with os.scandir(clip) as it:
                names = [e.name for e in it]
        except OSError:
            continue
        for name in names:
            if name != "ground_truth.mp4":
                extra[name] += 1
            if name == "metadata.json":
                n_meta += 1
                example = example or (clip / "metadata.json")
    state = TrainFamilyState(
        present=True,
        task_dirs=[str(t.relative_to(train_root)) for t in task_dirs],
        n_clips=len(clips),
        n_clips_scanned=len(scanned),
        n_with_metadata=n_meta,
        metadata_coverage=round(n_meta / len(scanned), 4) if scanned else 0.0,
        extra_files=dict(extra),
    )
    if example is not None:
        try:
            meta = json.loads(_read_text(example))
        except (ValueError, OSError) as exc:
            logger.warning("unreadable %s: %s", example, exc)
            meta = {}
        params = meta.get("parameters")
        gen = meta.get("generation") or {}
        git = gen.get("git") or {}
        state.metadata_keys = sorted(meta)
        state.parameter_keys = sorted(params) if isinstance(params, dict) else []
        state.has_seed = "seed" in gen or "seed" in meta
        state.has_param_hash = "param_hash" in meta
        state.generator_repo = git.get("repo") or None
        state.generator_commit = git.get("commit") or None
        state.example_metadata_path = str(example)
    # Byte-identity only buys something where the matched training clip carries state, so the
    # scan (1M cephfs stats if run over every family) is restricted to families whose training
    # clips have metadata.json. Elsewhere a match would prove nothing.
    if hash_match and bench_items and task_dirs and n_meta:
        state.bench_clip_match_checked = True
        state.bench_clip_matches = match_bench_clips_to_train(bench_items, task_dirs)
    return state


def scan_review_state(
    review_roots: Sequence[Path], max_depth: int = 8
) -> dict[str, ReviewFamilyState]:
    """Collect regenerated ``metadata.json`` latent state, keyed by family.

    The layout has moved between runs (``review-v2`` -> ``*-video/<FAM>/<NN>/variants/<v>/``
    and ``natural-alt/input/<KEY>/abstract/``), so the family is read off whichever path
    component looks like ``G-nn`` / ``O-nn`` rather than assumed from a fixed depth.

    Args:
        review_roots: Roots to walk.
        max_depth: Directory depth cap below each root.

    Returns:
        ``{family_id: ReviewFamilyState}``.
    """
    out: dict[str, ReviewFamilyState] = {}
    for root in review_roots:
        if not root.exists():
            logger.info("review root missing: %s", root)
            continue
        for path in root.rglob("metadata.json"):
            try:
                rel = path.relative_to(root)
            except ValueError:
                continue
            if len(rel.parts) > max_depth:
                continue
            fams = [p for p in rel.parts if FAMILY_RE.fullmatch(p)]
            if not fams:
                continue
            fam = fams[0]
            entry = out.setdefault(fam, ReviewFamilyState(present=True))
            entry.n_metadata_files += 1
            if len(entry.example_paths) < 3:
                entry.example_paths.append(str(path))
            if entry.parameter_keys and entry.example_parameters is not None:
                continue
            try:
                meta = json.loads(_read_text(path))
            except (ValueError, OSError):
                continue
            params = meta.get("parameters")
            gen = meta.get("generation") or {}
            git = gen.get("git") or {}
            if isinstance(params, dict) and not entry.parameter_keys:
                entry.parameter_keys = sorted(params)
                entry.example_parameters = params
            g = meta.get("generator")
            if g and g not in entry.generators:
                entry.generators.append(g)
            entry.has_seed = entry.has_seed or "seed" in gen
            entry.has_param_hash = entry.has_param_hash or "param_hash" in meta
            entry.generator_repo = entry.generator_repo or (git.get("repo") or None)
    return out


def decide_route(
    item_state_files: dict[str, int],
    train: TrainFamilyState,
    review: ReviewFamilyState,
    prompt: PromptState,
    pixel: PixelState,
) -> tuple[str, list[str]]:
    """Pick the best available state route for a family and record why.

    Args:
        item_state_files: Counts of state files sitting in the bench item dirs.
        train: Training-corpus reading for the family.
        review: Regenerated-state reading for the family.
        prompt: Prompt-slot reading.
        pixel: Colour-separability reading.

    Returns:
        ``(state_route, evidence)`` -- evidence lists every route that cleared, best first.
    """
    evidence: list[str] = []
    routes: list[str] = []
    if item_state_files:
        routes.append(ROUTE_LOCAL)
        evidence.append(f"bench items carry state files: {item_state_files}")
    if train.present and train.bench_clip_matches:
        routes.append(ROUTE_LOCAL)
        evidence.append(
            f"{train.bench_clip_matches} bench clips are byte-identical to training clips "
            f"whose dirs carry metadata.json (coverage {train.metadata_coverage:.2f})"
        )
    if train.present and train.n_with_metadata:
        routes.append(ROUTE_REGEN)
        evidence.append(
            f"training corpus has {train.n_with_metadata}/{train.n_clips_scanned} scanned clips "
            f"with metadata.json (params {train.parameter_keys}, seed={train.has_seed}, "
            f"param_hash={train.has_param_hash}, repo={train.generator_repo})"
        )
    if review.present and review.parameter_keys:
        routes.append(ROUTE_REGEN)
        evidence.append(
            f"regenerated state on PVC: {review.n_metadata_files} metadata.json, "
            f"parameters {review.parameter_keys}, repo={review.generator_repo}"
        )
    if prompt.carries_instance_params:
        routes.append(ROUTE_PROMPT)
        kinds = sorted({s["kind"] for s in prompt.slots})
        evidence.append(
            f"prompt varies: {prompt.n_train_distinct} distinct of {prompt.n_train_prompts}, "
            f"{prompt.n_slots} slots, kinds {kinds}"
        )
    if pixel.separable:
        routes.append(ROUTE_PIXEL)
        evidence.append(
            f"colour clusters median {pixel.median_clusters_first} first / "
            f"{pixel.median_clusters_final} final, hue jaccard {pixel.median_hue_jaccard}, "
            f"count stable on {pixel.count_stable_frac:.2f} of sampled items"
        )
    if not routes:
        note = (
            "no route cleared: no metadata, prompt carries no instance slots, pixel blocker="
            f"{pixel.blocker} (first-frame colour clusters median "
            f"{pixel.median_clusters_first}, first_frame_separable={pixel.first_frame_separable})"
        )
        return ROUTE_NONE, [note]
    best = min(routes, key=ROUTE_ORDER.index)
    return best, evidence


def audit_bench_state(
    bench_root: Path,
    train_root: Path | None,
    review_roots: Sequence[Path],
    sample_items: int = 2,
    scan_train_clips: int = 200,
    hash_match: bool = True,
    metadata_csv: Path | None = None,
) -> dict[str, Any]:
    """Run the full inventory and return the report dict.

    Args:
        bench_root: ``/outputs/vbvr-bench``.
        train_root: ``/outputs/vbvr``, or None to skip the corpus cross-reference.
        review_roots: Roots holding regenerated ``metadata.json`` state.
        sample_items: Items per family to run the pixel analysis on.
        scan_train_clips: Training clips per family to stat (0 = all).
        hash_match: Run the bench/train byte-identity check.
        metadata_csv: Override for the training metadata CSV.

    Returns:
        A ``vbvr-bench-state-audit/v1`` document.
    """
    splits = sorted(d.name for d in bench_root.iterdir() if d.is_dir() and d.name.endswith("_50"))
    train_prompts = load_train_prompts(train_root, metadata_csv) if train_root else {}
    review_state = scan_review_state([Path(r) for r in review_roots])

    families: list[dict[str, Any]] = []
    all_item_files: Counter[str] = Counter()
    total_items = 0
    for split in splits:
        for task in sorted(d for d in (bench_root / split).iterdir() if d.is_dir()):
            fam, gen = split_task_dir(task.name)
            items = sorted(d for d in task.iterdir() if d.is_dir())
            total_items += len(items)
            file_counts: Counter[str] = Counter()
            state_counts: Counter[str] = Counter()
            missing: list[str] = []
            prompts: list[str] = []
            for item in items:
                names = {e.name for e in item.iterdir()}
                file_counts.update(names)
                all_item_files.update(names)
                state_counts.update(n for n in names if n in STATE_FILES)
                if not set(ITEM_FILES) <= names:
                    missing.append(item.name)
                if "prompt.txt" in names:
                    prompts.append(_read_text(item / "prompt.txt").strip())

            train = (
                audit_train_family(train_root, fam, scan_train_clips, items, hash_match)
                if train_root
                else TrainFamilyState(present=False)
            )
            review = review_state.get(fam, ReviewFamilyState(present=False))
            prompt = analyse_prompt_slots(prompts, train_prompts.get(fam, []))
            pixel = analyse_pixel_state(items[: max(0, sample_items)])
            route, evidence = decide_route(dict(state_counts), train, review, prompt, pixel)
            families.append(
                FamilyAudit(
                    family_id=fam,
                    generator=gen,
                    split=split,
                    task_dir=task.name,
                    n_items=len(items),
                    item_ids=[i.name for i in items],
                    item_files=dict(file_counts),
                    items_missing_files=missing,
                    item_state_files=dict(state_counts),
                    train=train,
                    review=review,
                    prompt=prompt,
                    pixel=pixel,
                    state_route=route,
                    route_evidence=evidence,
                ).to_dict()
            )

    route_counts = Counter(f["state_route"] for f in families)
    items_by_route: Counter[str] = Counter()
    for f in families:
        items_by_route[f["state_route"]] += f["n_items"]

    train_with_meta = sorted(
        {
            f["family_id"]
            for f in families
            if f["train"]["present"] and f["train"]["n_with_metadata"]
        }
    )
    corpus: dict[str, Any] = {
        "bench": {
            "root": str(bench_root),
            "splits": splits,
            "n_families": len(families),
            "n_items": total_items,
            "item_file_counts": dict(all_item_files),
            "expected_item_files": list(ITEM_FILES),
            "n_items_missing_expected_files": sum(len(f["items_missing_files"]) for f in families),
            "n_items_with_state_file": sum(sum(f["item_state_files"].values()) for f in families),
        },
        "bench_index": summarise_bench_index(bench_root / "VBVR-Bench.json"),
        "bench_metadata_csv": summarise_bench_csv(bench_root / "bench_metadata.csv"),
        "train": {
            "root": str(train_root) if train_root else None,
            "n_families_seen": len({f["family_id"] for f in families if f["train"]["present"]}),
            "families_with_metadata": train_with_meta,
            "n_families_with_metadata": len(train_with_meta),
            "clips_with_metadata_scanned": sum(f["train"]["n_with_metadata"] for f in families),
            "n_bench_clips_matched_to_train": sum(
                f["train"]["bench_clip_matches"] for f in families
            ),
            "train_state_exceeds_bench": bool(train_with_meta),
            "note": (
                "Training clips in these families carry the full generator record "
                "(parameters + param_hash + seed + generator git repo) that NO bench item has. "
                "If this list is non-empty the natural set can be built from training items "
                "with state in hand, instead of re-fitting bench items."
            ),
        },
        "review": {
            "roots": [str(r) for r in review_roots],
            "families": sorted(review_state),
            "n_metadata_files": sum(v.n_metadata_files for v in review_state.values()),
        },
        "route_counts": {r: route_counts.get(r, 0) for r in ROUTE_ORDER},
        "items_by_route": {r: items_by_route.get(r, 0) for r in ROUTE_ORDER},
        "pixel": {
            "n_families_strict_separable": sum(1 for f in families if f["pixel"]["separable"]),
            "n_families_first_frame_separable": sum(
                1 for f in families if f["pixel"]["first_frame_separable"]
            ),
            "blockers": dict(
                Counter(f["pixel"]["blocker"] for f in families if f["pixel"]["blocker"])
            ),
            "note": (
                "This instrument measures COLOUR separability only. A 'no_saturated_colour' "
                "family is greyscale/outline-coded, which is NOT evidence its state is "
                "unrecoverable -- only that colour is the wrong probe for it. "
                "'palette_changes' families (e.g. colour addition) ARE first-frame separable; "
                "their low hue Jaccard is the task, not a failure."
            ),
        },
    }
    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "params": {
            "sample_items": sample_items,
            "scan_train_clips": scan_train_clips,
            "hash_match": hash_match,
            "pixel_thresholds": {
                "sat_min": SAT_MIN,
                "val_min": VAL_MIN,
                "hue_bins": HUE_BINS,
                "min_area_frac": MIN_AREA_FRAC,
                "min_clusters": PIXEL_MIN_CLUSTERS,
                "max_clusters": PIXEL_MAX_CLUSTERS,
                "min_hue_jaccard": PIXEL_MIN_HUE_JACCARD,
            },
        },
        "corpus": corpus,
        "families": families,
    }


def build_parser() -> argparse.ArgumentParser:
    """Return the CLI parser."""
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--bench-root", type=Path, default=Path("/outputs/vbvr-bench"))
    p.add_argument("--train-root", type=Path, default=Path("/outputs/vbvr"))
    p.add_argument(
        "--review-root",
        type=Path,
        action="append",
        default=None,
        help="Root holding regenerated metadata.json (repeatable).",
    )
    p.add_argument(
        "--metadata-csv", type=Path, default=None, help="Override training metadata.csv."
    )
    p.add_argument(
        "--sample-items", type=int, default=2, help="Items per family for pixel analysis."
    )
    p.add_argument(
        "--scan-train-clips",
        type=int,
        default=200,
        help="Training clips per family to stat for extra files (0 = all).",
    )
    p.add_argument(
        "--no-hash-match", action="store_true", help="Skip the bench/train byte-identity check."
    )
    p.add_argument(
        "--no-train", action="store_true", help="Skip the training-corpus cross-reference."
    )
    p.add_argument(
        "--out", type=Path, default=Path("/outputs/analysis/vbvr_bench_state_audit.json")
    )
    p.add_argument("--log-level", default="INFO")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)s %(message)s")
    review_roots = args.review_root or [
        Path("/outputs/theme-smoke"),
        Path("/outputs/natural-alt/input"),
    ]
    if not args.bench_root.exists():
        logger.error("bench root not found: %s", args.bench_root)
        return 2
    report = audit_bench_state(
        bench_root=args.bench_root,
        train_root=None if args.no_train else args.train_root,
        review_roots=review_roots,
        sample_items=args.sample_items,
        scan_train_clips=args.scan_train_clips,
        hash_match=not args.no_hash_match,
        metadata_csv=args.metadata_csv,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    corpus = report["corpus"]
    print(f"wrote {args.out}")
    print(f"bench: {corpus['bench']['n_families']} families / {corpus['bench']['n_items']} items")
    print(f"bench item state files: {corpus['bench']['n_items_with_state_file']}")
    print(f"VBVR-Bench.json keys: {corpus['bench_index'].get('keys')}")
    print(f"bench_metadata.csv fields: {corpus['bench_metadata_csv'].get('fieldnames')}")
    print(f"train families with metadata.json: {corpus['train']['families_with_metadata']}")
    print(f"route counts (families): {corpus['route_counts']}")
    print(f"route counts (items):    {corpus['items_by_route']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
