#!/usr/bin/env python3
"""Contact sheets and candidate lists for the bench500 reviewer (interface doc §7).

For one sample writes, under ``<root>/review/<F>/<S>/``:

* ``sheet.jpg`` — the abstract ground-truth row, then one row per candidate domain, 8 evenly
  spaced frames each (wide clips wrap to two lines of 4). Every row is captioned with its
  index, domain key, world and a one-line gate summary; rejected rows are captioned in red,
  ``not_rendered`` rows (plan needs a plugin, sample blocked) in amber with empty cells.
* ``endpoints.jpg`` — first and last frame of the abstract clip and of every candidate at a
  larger size, so answer-bearing marks can be read.
* ``candidates.json`` — paths, gate verdicts, per-gate values, soft metrics, the eligible set
  and the deterministic pre-ranking.

Example:
    python scripts/bench500/make_sheets.py --root outputs/bench500-blender \
        --family O-27 --sample 00000
    python scripts/bench500/make_sheets.py --root outputs/bench500-blender --all
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import select_best as sb  # noqa: E402

logger = logging.getLogger(__name__)

SCHEMA = "bench500-candidates/v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BENCH = REPO_ROOT / "outputs" / "bench500" / "vbvr-bench"
DEFAULT_CARDS = REPO_ROOT / "configs" / "bench500" / "families"
SPLITS = ("In-Domain_50", "Out-of-Domain_50")

SHEET_WIDTH = 1580
MARGIN = 8
GAP = 4
CAPTION_H = 40
FRAMES = 8
WIDE_ASPECT = 1.6
ENDPOINT_CELL = 400
JPEG_QUALITY = 90
FONT = cv2.FONT_HERSHEY_SIMPLEX
BG = (24, 24, 24)
CAPTION_BG = (48, 48, 48)
WHITE = (235, 235, 235)
GREEN = (120, 220, 120)
RED = (90, 90, 245)
AMBER = (80, 190, 240)


def ascii_text(text: str) -> str:
    """Fold text to ASCII so Hershey fonts can draw it."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(folded.split())


def fit_text(text: str, max_px: int, scale: float) -> str:
    """Truncate text with an ellipsis so it fits ``max_px`` at ``scale``."""
    text = ascii_text(text)
    if cv2.getTextSize(text, FONT, scale, 1)[0][0] <= max_px:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if cv2.getTextSize(text[:mid] + "...", FONT, scale, 1)[0][0] <= max_px:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + "..."


def evenly_spaced(n_total: int, n: int) -> list[int]:
    """``n`` evenly spaced indices over ``range(n_total)`` (may repeat for short clips)."""
    if n_total <= 0:
        return []
    if n_total == 1:
        return [0] * n
    return [round(i * (n_total - 1) / (n - 1)) for i in range(n)]


def _decode_keep(path: Path, wanted: set[int]) -> tuple[dict[int, np.ndarray], int]:
    """Decode a clip, keeping only ``wanted`` frame indices; returns the decoded count too."""
    cap = cv2.VideoCapture(str(path))
    kept: dict[int, np.ndarray] = {}
    count = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            if count in wanted:
                kept[count] = frame
            count += 1
    finally:
        cap.release()
    return kept, count


def read_frames(path: Path | None, n: int) -> tuple[dict[int, np.ndarray], int, list[int]]:
    """Decode a clip and keep ``n`` evenly spaced frames.

    The container's frame count picks the indices; if decoding disagrees with it, the clip is
    decoded a second time with indices spread over what actually decoded.

    Args:
        path: Video path or None.
        n: Frames to keep.

    Returns:
        ``(frames by index, decoded frame count, chosen indices)``.
    """
    if path is None or not path.exists():
        return {}, 0, []
    cap = cv2.VideoCapture(str(path))
    reported = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    idx = evenly_spaced(reported, n)
    kept, count = _decode_keep(path, set(idx))
    if count != reported:
        idx = evenly_spaced(count, n)
        kept, count = _decode_keep(path, set(idx))
    return kept, count, idx


def fit_cell(img: np.ndarray | None, w: int, h: int, label: str = "") -> np.ndarray:
    """Letterbox an image into a ``w × h`` cell, with an optional corner label."""
    cell = np.full((h, w, 3), 64, np.uint8)
    if img is None:
        cv2.putText(cell, "no frame", (6, h // 2), FONT, 0.45, WHITE, 1, cv2.LINE_AA)
        return cell
    ih, iw = img.shape[:2]
    s = min(w / iw, h / ih)
    rw, rh = max(1, round(iw * s)), max(1, round(ih * s))
    interp = cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR
    r = cv2.resize(img, (rw, rh), interpolation=interp)
    y, x = (h - rh) // 2, (w - rw) // 2
    cell[y : y + rh, x : x + rw] = r
    if label:
        (tw, th), _ = cv2.getTextSize(label, FONT, 0.38, 1)
        cv2.rectangle(cell, (0, 0), (tw + 6, th + 6), (0, 0, 0), -1)
        cv2.putText(cell, label, (3, th + 2), FONT, 0.38, WHITE, 1, cv2.LINE_AA)
    return cell


def caption(width: int, line1: str, line2: str, colour2: tuple[int, int, int]) -> np.ndarray:
    """Two-line caption band."""
    band = np.full((CAPTION_H, width, 3), CAPTION_BG, np.uint8)
    cv2.putText(band, fit_text(line1, width - 12, 0.45), (6, 15), FONT, 0.45, WHITE, 1, cv2.LINE_AA)
    cv2.putText(
        band, fit_text(line2, width - 12, 0.42), (6, 33), FONT, 0.42, colour2, 1, cv2.LINE_AA
    )
    return band


def layout(width: int, height: int) -> tuple[int, int, int]:
    """Frames per line and cell size for a clip geometry."""
    aspect = width / max(1, height)
    per_line = FRAMES if aspect < WIDE_ASPECT else FRAMES // 2
    inner = SHEET_WIDTH - 2 * MARGIN
    cell_w = (inner - (per_line - 1) * GAP) // per_line
    cell_h = max(24, round(cell_w / aspect))
    return per_line, cell_w, cell_h


COMPACT_WIDTH = 880
COMPACT_FRAMES = 4


def compact_sheet(
    rows: Sequence[tuple[str, str, dict[int, np.ndarray], Sequence[int], tuple[int, int, int]]],
    width: int,
    height: int,
) -> np.ndarray:
    """A small review sheet: the abstract row and the eligible candidates, 4 frames each.

    The reviewer agent reads this instead of the full sheet when a sample is only a close call,
    which keeps a family's worth of review inside one agent's context.

    Args:
        rows: ``(line1, line2, frames, indices, colour)`` per row; ``indices`` are the full
            sheet's 8 frame indices, of which first, one third, two thirds and last are kept.
        width: Native clip width.
        height: Native clip height.

    Returns:
        The BGR sheet image.
    """
    inner = COMPACT_WIDTH - 2 * MARGIN
    cell_w = (inner - (COMPACT_FRAMES - 1) * GAP) // COMPACT_FRAMES
    cell_h = max(24, round(cell_w / max(1e-6, width / max(1, height))))
    body = []
    for line1, line2, frames, indices, colour in rows:
        idx = list(indices)
        pick = [idx[0], idx[len(idx) // 3], idx[(2 * len(idx)) // 3], idx[-1]] if idx else []
        band = np.full((cell_h, inner, 3), BG, np.uint8)
        for j in range(COMPACT_FRAMES):
            fi = pick[j] if j < len(pick) else None
            img = frames.get(fi) if fi is not None else None
            x = j * (cell_w + GAP)
            band[:, x : x + cell_w] = fit_cell(
                img, cell_w, cell_h, f"f{fi}" if fi is not None else ""
            )
        body += [caption(inner, line1, line2, colour), band, np.full((GAP, inner, 3), BG, np.uint8)]
    stack = np.vstack(body)
    out = np.full((stack.shape[0] + 2 * MARGIN, COMPACT_WIDTH, 3), BG, np.uint8)
    out[MARGIN : MARGIN + stack.shape[0], MARGIN : COMPACT_WIDTH - MARGIN] = stack
    return out


def strip(
    frames: dict[int, np.ndarray], indices: Sequence[int], per_line: int, cell_w: int, cell_h: int
) -> np.ndarray:
    """Grid of frame cells, ``per_line`` per line."""
    inner = SHEET_WIDTH - 2 * MARGIN
    lines = []
    idx = list(indices) or [None] * FRAMES  # type: ignore[list-item]
    for start in range(0, FRAMES, per_line):
        canvas = np.full((cell_h, inner, 3), BG, np.uint8)
        for j in range(per_line):
            k = start + j
            fi = idx[k] if k < len(idx) else None
            img = frames.get(fi) if fi is not None else None
            cell = fit_cell(img, cell_w, cell_h, f"f{fi}" if fi is not None else "")
            x = j * (cell_w + GAP)
            canvas[:, x : x + cell_w] = cell
        lines.append(canvas)
        if start + per_line < FRAMES:
            lines.append(np.full((GAP, inner, 3), BG, np.uint8))
    return np.vstack(lines)


def find_clip(state: dict[str, Any] | None, family: str, sample: str, bench: Path) -> Path | None:
    """Abstract ground-truth clip: the state's source, else the bench mirror."""
    if state and state.get("source") and Path(state["source"]).exists():
        return Path(state["source"])
    splits = [state["split"]] if state and state.get("split") in SPLITS else list(SPLITS)
    for split in splits:
        for gen in sorted((bench / split).glob(f"{family}_*")):
            clip = gen / sample / "ground_truth.mp4"
            if clip.exists():
                return clip
    return None


def rel(path: Path | str | None, root: Path) -> str | None:
    """Path relative to ``root`` when inside it."""
    if path is None:
        return None
    p = Path(path)
    try:
        return str(p.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


def load_json(path: Path) -> dict[str, Any] | None:
    """Read JSON or return None."""
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def build_sample(
    root: Path,
    family: str,
    sample: str,
    bench: Path = DEFAULT_BENCH,
    cards: Path = DEFAULT_CARDS,
    expect: int = sb.EXPECTED_DOMAINS,
) -> dict[str, Any]:
    """Write ``sheet.jpg``, ``endpoints.jpg`` and ``candidates.json`` for one sample.

    Args:
        root: Output root.
        family: Family id.
        sample: Sample id.
        bench: Bench mirror root (fallback for the abstract clip).
        cards: Family card directory.
        expect: Expected number of domains.

    Returns:
        The ``candidates.json`` record.
    """
    out_dir = root / "review" / family / sample
    out_dir.mkdir(parents=True, exist_ok=True)
    gates = sb.load_gates(root, family, sample)
    state_path = root / "state" / family / sample / "state.json"
    state = load_json(state_path)
    first_gate = next(iter(gates.values()), None)
    if state is None and first_gate and first_gate.get("state"):
        state = load_json(Path(first_gate["state"]))
    card_path = cards / f"{family}.json"
    card = load_json(card_path)
    domains = {int(d.get("index", -1)): d for d in (card or {}).get("domains", [])}

    clip = find_clip(state, family, sample, bench)
    prompt = ""
    if clip is not None and (clip.parent / "prompt.txt").exists():
        prompt = (clip.parent / "prompt.txt").read_text().strip()
    abstract, abstract_total, abstract_idx = read_frames(clip, FRAMES)
    geom = next(iter(abstract.values()), None)
    width = int((state or {}).get("width") or (geom.shape[1] if geom is not None else 512))
    height = int((state or {}).get("height") or (geom.shape[0] if geom is not None else 512))
    per_line, cell_w, cell_h = layout(width, height)

    split = (state or {}).get("split") or (clip.parents[2].name if clip is not None else None)
    rows = [
        caption(
            SHEET_WIDTH - 2 * MARGIN,
            f"[A] abstract ground truth  {family}/{sample}  {split or ''}  "
            f"{abstract_total} frames @ {(state or {}).get('fps', '?')} fps  {width}x{height}",
            f"prompt: {prompt}" if prompt else "prompt: (not found)",
            AMBER,
        ),
        strip(abstract, abstract_idx, per_line, cell_w, cell_h),
    ]
    end_rows: list[tuple[str, np.ndarray | None, np.ndarray | None, tuple[int, int, int], str]] = []
    first_abs = abstract.get(abstract_idx[0]) if abstract_idx else None
    last_abs = abstract.get(abstract_idx[-1]) if abstract_idx else None
    end_rows.append(("[A] abstract", first_abs, last_abs, AMBER, "first | last"))
    compact_rows = [
        (
            f"[A] {family}/{sample}",
            f"prompt: {prompt}" if prompt else "",
            abstract,
            abstract_idx,
            AMBER,
        )
    ]

    candidates = []
    for d in sorted(gates):
        gate = gates[d]
        render_dir = Path(gate.get("render_dir") or root / "renders" / family / sample / str(d))
        video = Path(gate.get("video") or render_dir / "video.mp4")
        if not video.exists():
            local = root / "renders" / family / sample / str(d) / "video.mp4"
            video = local if local.exists() else video
        dom = domains.get(d, {})
        key = gate.get("domain_key") or dom.get("key") or f"domain_{d}"
        world = dom.get("world") or "?"
        verdict = gate.get("verdict", "FAIL")
        not_rendered = verdict == sb.NOT_RENDERED
        frames, total, idx = ({}, 0, []) if not_rendered else read_frames(video, FRAMES)
        colour = GREEN if verdict == "PASS" else AMBER if not_rendered else RED
        soft = gate.get("soft") or {}
        soft_txt = "  ".join(
            f"{name} {soft[k]:.2f}" if isinstance(soft.get(k), float) else f"{name} {soft.get(k)}"
            for name, k in (
                ("flat", "flatness"),
                ("tex", "ground_texture_energy"),
                ("sat90", "saturation_p90"),
                ("dress", "dressing_count"),
                ("sec", "render_seconds"),
            )
        )
        head = f"[{d}] {key} | {world}  |  {soft_txt}"
        if not_rendered:
            head = f"[{d}] NOT RENDERED  {key} | {world}"
        elif verdict != "PASS":
            head = f"[{d}] REJECTED  {key} | {world}  |  {soft_txt}"
        rows.append(np.full((GAP * 2, SHEET_WIDTH - 2 * MARGIN, 3), BG, np.uint8))
        rows.append(caption(SHEET_WIDTH - 2 * MARGIN, head, gate.get("summary", ""), colour))
        rows.append(strip(frames, idx, per_line, cell_w, cell_h))
        end_rows.append(
            (
                f"[{d}] {key}",
                frames.get(idx[0]) if idx else None,
                frames.get(idx[-1]) if idx else None,
                colour,
                "NOT RENDERED"
                if not_rendered
                else verdict
                if not gate.get("failed")
                else "FAIL " + ",".join(gate["failed"]),
            )
        )
        if verdict == "PASS":
            compact_rows.append(
                (f"[{d}] {key} | {world}", gate.get("summary", ""), frames, idx, GREEN)
            )
        hard = gate.get("hard") or {}
        candidates.append(
            {
                "index": d,
                "row": len(candidates) + 1,
                "domain_key": key,
                "world": world,
                "setting": dom.get("setting"),
                "camera": dom.get("camera"),
                "video": rel(video, root),
                "render_dir": rel(render_dir, root),
                "plan": rel(gate.get("plan"), root),
                "gate": rel(root / "gates" / family / sample / f"{d}.json", root),
                "verdict": verdict,
                "failed": gate.get("failed", []),
                "not_rendered": (gate.get("not_rendered") or {}).get("reason") or "not rendered"
                if not_rendered
                else None,
                "summary": gate.get("summary", ""),
                "hard": {
                    g: {k: v.get(k) for k in ("status", "value", "threshold", "worst_layer")}
                    for g, v in hard.items()
                },
                "soft": {k: v for k, v in soft.items() if k not in ("frames_measured",)},
                "margin": sb.gate_margin(gate),
                "frame_count": total,
                "frame_indices": idx,
                "eligible": verdict == "PASS",
            }
        )

    body = np.vstack(rows)
    sheet = np.full((body.shape[0] + 2 * MARGIN, SHEET_WIDTH, 3), BG, np.uint8)
    sheet[MARGIN : MARGIN + body.shape[0], MARGIN : SHEET_WIDTH - MARGIN] = body
    cv2.imwrite(str(out_dir / "sheet.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    endpoints = endpoint_sheet(end_rows, width, height)
    cv2.imwrite(str(out_dir / "endpoints.jpg"), endpoints, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    compact = compact_sheet(compact_rows, width, height)
    cv2.imwrite(str(out_dir / "compact.jpg"), compact, [cv2.IMWRITE_JPEG_QUALITY, 85])

    eligible = [c["index"] for c in candidates if c["eligible"]]
    record = {
        "schema": SCHEMA,
        "family": family,
        "sample": sample,
        "split": split,
        "prompt": prompt,
        "native": {
            "width": width,
            "height": height,
            "fps": (state or {}).get("fps"),
            "frames": (state or {}).get("frames", abstract_total),
        },
        "abstract": {
            "video": str(clip) if clip else None,
            "frame_count": abstract_total,
            "frame_indices": abstract_idx,
        },
        "state": rel(state_path, root) if state_path.exists() else None,
        "card": str(card_path) if card else None,
        "family_task": (card or {}).get("task"),
        "family_dynamics": (card or {}).get("dynamics"),
        "sheet": rel(out_dir / "sheet.jpg", root),
        "endpoints": rel(out_dir / "endpoints.jpg", root),
        "compact": rel(out_dir / "compact.jpg", root),
        "sheet_px": [int(sheet.shape[1]), int(sheet.shape[0])],
        "rows": ["abstract"] + [c["index"] for c in candidates],
        "expected_domains": expect,
        "missing_domains": [d for d in range(expect) if d not in gates],
        "candidates": candidates,
        "eligible": eligible,
        "not_rendered": [c["index"] for c in candidates if c["not_rendered"] is not None],
        "pre_ranking": sb.rank_candidates(candidates),
        "review_file": rel(out_dir / "review.json", root),
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (out_dir / "candidates.json").write_text(json.dumps(record, indent=2))
    return record


def endpoint_sheet(
    rows: Sequence[tuple[str, np.ndarray | None, np.ndarray | None, tuple[int, int, int], str]],
    width: int,
    height: int,
) -> np.ndarray:
    """First/last frames at a larger size, one row per clip."""
    aspect = width / max(1, height)
    cell_w = ENDPOINT_CELL if aspect < WIDE_ASPECT else (SHEET_WIDTH - 2 * MARGIN - GAP) // 2
    cell_h = max(24, round(cell_w / aspect))
    inner = 2 * cell_w + GAP
    parts = []
    for label, first, last, colour, note in rows:
        parts.append(caption(inner, label, note, colour))
        line = np.full((cell_h, inner, 3), BG, np.uint8)
        line[:, :cell_w] = fit_cell(first, cell_w, cell_h, "first")
        line[:, cell_w + GAP :] = fit_cell(last, cell_w, cell_h, "last")
        parts.append(line)
        parts.append(np.full((GAP * 2, inner, 3), BG, np.uint8))
    body = np.vstack(parts)
    out = np.full((body.shape[0] + 2 * MARGIN, inner + 2 * MARGIN, 3), BG, np.uint8)
    out[MARGIN : MARGIN + body.shape[0], MARGIN : MARGIN + inner] = body
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Arguments.

    Returns:
        0 on success, 1 when a sample had no gate files.
    """
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--family")
    ap.add_argument("--sample")
    ap.add_argument("--all", action="store_true", help="every sample with gate files")
    ap.add_argument("--bench", type=Path, default=DEFAULT_BENCH)
    ap.add_argument("--cards", type=Path, default=DEFAULT_CARDS)
    ap.add_argument("--expect", type=int, default=sb.EXPECTED_DOMAINS)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.all:
        pairs = sb.gated_samples(args.root)
    elif args.family and args.sample:
        pairs = [(args.family, args.sample)]
    else:
        ap.error("give --family and --sample, or --all")
    code = 0
    for fam, sample in pairs:
        if not sb.load_gates(args.root, fam, sample):
            logger.error("%s/%s: no gate files", fam, sample)
            code = 1
            continue
        rec = build_sample(args.root, fam, sample, args.bench, args.cards, args.expect)
        logger.info(
            "%s/%s: %d candidates, eligible %s, pre-ranking %s -> %s",
            fam,
            sample,
            len(rec["candidates"]),
            rec["eligible"],
            rec["pre_ranking"],
            rec["sheet"],
        )
    return code


if __name__ == "__main__":
    sys.exit(main())
