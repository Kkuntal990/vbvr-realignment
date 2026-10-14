"""Collect the best video of every one of the 500 VBVR bench samples, ready for a web page.

Reads the Omni runs under ``outputs/omni-photoreal/runs`` (never writes there) and, per sample,
gathers every reviewed video from four sources, in this order:

1. round 11 (``real20-r11``) and its per-step runs (``steps-pilot``, ``steps-repair``,
   ``steps-repair2``; picked by ``r11_page.stepwise_pick``);
2. Codex's accepted videos (``eval500-r12/scope.json`` -> ``accepted_elsewhere``, every entry
   whose label is not round 11);
3. the single-take run ``eval500-r12``;
4. the per-step run ``steps-r12`` (including the older plans kept in ``v1``-style subfolders).

The pick is the highest score. Ties go, in order, to: a single take over a per-step video unless
the per-step verdict says ``vs_round11 == "better"`` (then the per-step video wins); the later
source in the list above; the attempt the run's own ``final.json`` names (then one an older
``final.*.json`` names); the higher attempt number. A sample is accepted at score 4 or 5.

Writes ``<out>/manifest.json`` and ``<out>/media/<F>-<S>.mp4`` (reference on the left, pick on
the right, 480x270 each, the pick's length). The reference is the run's Blender guide, or the
bench's own ground-truth clip when no run prepared a guide for the sample. Besides the fields the
page needs, each manifest row carries ``video`` and ``guide`` (paths relative to ``outputs/``) and
``reference`` (``"blender-guide"`` or ``"bench-gt"``); a clip is re-encoded when either input
changed or is newer than it.

Usage: PYTHONPATH=src python scripts/omni_photoreal/r12_collect.py --out <dir>
"""

import argparse
import concurrent.futures
import json
import logging
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))  # the worktree's own think_gen, whatever the venv installed

from r11_page import stepwise_pick  # noqa: E402

from think_gen.omni_photoreal import sources  # noqa: E402
from think_gen.omni_photoreal.campaign import duration_of  # noqa: E402
from think_gen.omni_photoreal.detailed import bench_dir  # noqa: E402
from think_gen.omni_photoreal.run import OUTPUTS, RUN_ROOT  # noqa: E402

logger = logging.getLogger(__name__)

R11_RUN = "real20-r11"
R11_STEP_RUNS = ["steps-pilot", "steps-repair", "steps-repair2"]
SINGLE_RUN = "eval500-r12"
STEP_RUN = "steps-r12"
# Where to look for a sample's Blender guide after the picked video's own run.
GUIDE_RUNS = (STEP_RUN, SINGLE_RUN, R11_RUN, *reversed(R11_STEP_RUNS))
# Owner-directed re-stagings (restage.py): a composite on a photograph, polished by Omni. They
# replace the old staging of their families, so at equal score they are the pick, and they are
# shown beside the bench clip (the Blender guide still shows the old staging).
RESTAGE_RUN = "restage-r14"
SOURCE_RANK = {"round11": 1, "round11-steps": 1, "codex": 2, "single-take": 3, "per-step": 4,
               "restaged": 5}  # fmt: skip
STEP_SOURCES = ("round11-steps", "per-step")
ATTEMPT_VERDICT = re.compile(r"a(\d+)\.verdict\.json")
ACCEPT_SCORE = 4
SUMMARY_MAX = 600
PANE = (
    "fps=24,scale=480:270:force_original_aspect_ratio=decrease,"
    "pad=480:270:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
)


@dataclass
class Candidate:
    """One reviewed video of a sample.

    Attributes:
        score: Reviewer score, 1 to 5.
        source: ``round11``, ``round11-steps``, ``codex``, ``single-take`` or ``per-step``.
        run: Run folder name under the runs directory.
        attempt: Attempt number, or None when the run records none.
        video: The video file.
        summary: The reviewer's summary of this video.
        steps: Number of per-step clips joined into the video, or None for a single take.
        better: A per-step video whose verdict says ``vs_round11 == "better"``.
        final: 2 if the run's ``final.json`` names this video, 1 if only an older
            ``final.*.json`` does, else 0.
        unconfirmed: The score came from the Gemini reviewer and no Claude confirmation
            (``a<N>.confirm.json`` with ``approve``) exists; the score is capped at 3.
        gemini_score: That Gemini score, when ``unconfirmed``.
        confirmed: A confirmation file set the score; it outranks the run's own ``final.json``.
    """

    score: int
    source: str
    run: str
    attempt: int | None
    video: Path
    summary: str = ""
    steps: int | None = None
    better: bool = False
    final: int = 0
    unconfirmed: bool = False
    confirmed: bool = False
    gemini_score: int | None = None
    gemini_reviewed: bool = False

    def rank(self) -> tuple[int, int, int, int, int, int]:
        """Sort key; the greatest is the pick (see the module docstring for the tie rules).

        An accepted re-staged video outranks every other: it exists only because the owner asked
        for that family or sample to be redone, so an earlier staging's higher score must not
        bring the old video back.
        """
        lean = 0 if self.source not in STEP_SOURCES else 1 if self.better else -1
        redone = int(self.source == "restaged" and self.score >= ACCEPT_SCORE)
        return (redone, self.score, lean, SOURCE_RANK[self.source], self.final, self.attempt or 0)

    def to_dict(self) -> dict[str, Any]:
        """JSON-serialisable view."""
        return {
            "score": self.score,
            "source": self.source,
            "run": self.run,
            "attempt": self.attempt,
            "video": str(self.video),
            "summary": self.summary,
            "steps": self.steps,
            "better": self.better,
            "final": self.final,
        }


def read_json(path: Path) -> dict[str, Any] | None:
    """A JSON object from ``path``, or None if it is missing or half-written (the runs are live)."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        if path.exists():
            logger.warning("unreadable %s: %s", path, error)
        return None
    return data if isinstance(data, dict) else None


def collapse(text: str, limit: int | None = None) -> str:
    """``text`` with whitespace collapsed, cut to ``limit`` characters."""
    text = " ".join(str(text or "").split())
    if limit is not None and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def step_count(record: Path) -> int | None:
    """Number of per-step clips in a joined attempt (``attempts/a<n>.json`` -> ``segments``)."""
    segments = (read_json(record) or {}).get("segments")
    return len(segments) if isinstance(segments, list) else None


def reviewed_attempts(
    item_dir: Path, source: str, run: str, per_step: bool
) -> dict[Path, Candidate]:
    """Every attempt of a sample that has both a scored verdict and its video.

    Args:
        item_dir: ``<runs>/<run>/<F>/<S>``.
        source: Source label for the candidates.
        run: Run folder name.
        per_step: Also read the older plans' subfolders (``review/v1`` with ``attempts/v1``) and
            the per-step fields (``vs_round11``, number of clips).

    Returns:
        Video path -> candidate.
    """
    review = item_dir / "review"
    folders = [review]
    if per_step and review.is_dir():
        folders += sorted(p for p in review.iterdir() if p.is_dir())
    found: dict[Path, Candidate] = {}
    for folder in folders:
        attempts = item_dir / "attempts" / folder.relative_to(review)
        for verdict_file in sorted(folder.glob("a*.verdict.json")):
            match = ATTEMPT_VERDICT.fullmatch(verdict_file.name)
            verdict = read_json(verdict_file)
            if not match or verdict is None or not isinstance(verdict.get("score"), int):
                continue
            number = int(match.group(1))
            video = attempts / f"a{number}.mp4"
            if not video.exists():
                continue
            score = verdict["score"]
            gemini_score = None
            summary = verdict.get("summary", "")
            by_gemini = str(verdict.get("reviewer", "")).startswith("gemini")
            confirm = read_json(folder / f"a{number}.confirm.json") or {}
            confirmed = bool(confirm) and isinstance(confirm.get("score"), int)
            if confirmed:
                score = confirm["score"]
                summary = confirm.get("summary") or summary
            elif by_gemini and score >= ACCEPT_SCORE:
                gemini_score, score = score, ACCEPT_SCORE - 1
            found[video] = Candidate(
                score=score,
                source=source,
                run=run,
                attempt=number,
                video=video,
                summary=summary,
                steps=step_count(attempts / f"a{number}.json") if per_step else None,
                better=per_step and verdict.get("vs_round11") == "better",
                gemini_reviewed=by_gemini,
                unconfirmed=gemini_score is not None,
                gemini_score=gemini_score,
                confirmed=confirmed,
            )
    return found


def run_candidates(run: str, key: str, source: str, per_step: bool) -> list[Candidate]:
    """A sample's candidates in one campaign run: its ``final.json`` pick and reviewed attempts.

    ``final.json`` is the authority on its own attempt (score and summary). Without one, a
    single-take run's older ``final.*.json`` files stand in, but a verdict on disk outranks what
    they say (an attempt may have been rescored since). A per-step run's older finals are skipped:
    their videos were moved into the old plan's subfolder and are read from the verdicts there.

    Args:
        run: Run folder name.
        key: ``"<family>/<sample>"``.
        source: Source label for the candidates.
        per_step: Whether the run joins per-step clips.

    Returns:
        The candidates, in no particular order.
    """
    item_dir = RUN_ROOT / run / key
    if not item_dir.is_dir():
        return []
    found = reviewed_attempts(item_dir, source, run, per_step)
    current = read_json(item_dir / "final.json")
    if current is not None:
        finals = [(current, 2)]
    elif per_step:
        finals = []
    else:
        finals = [(read_json(p), 1) for p in sorted(item_dir.glob("final.*.json"))]
    for final, level in finals:
        if not final or final.get("status") != "ok" or not final.get("video"):
            continue
        video = item_dir / final["video"]
        if not video.exists() or not isinstance(final.get("score"), int):
            continue
        known = found.get(video)
        if known is not None and level == 1:
            known.final = 1
            continue
        # a later confirmation (an owner's acceptance, a Claude check) outranks the run's own final
        reviewed = known is not None and (known.gemini_reviewed or known.confirmed)
        found[video] = Candidate(
            score=known.score if reviewed else final["score"],
            source=source,
            run=run,
            attempt=final.get("attempt"),
            video=video,
            unconfirmed=bool(known and known.unconfirmed),
            gemini_score=known.gemini_score if known else None,
            summary=(known.summary if reviewed else final.get("summary"))
            or (known.summary if known else ""),
            steps=step_count(video.with_suffix(".json")) if per_step else None,
            better=per_step
            and (final.get("vs_round11") == "better" or bool(known and known.better)),
            final=2,
        )
    return list(found.values())


def round11_step_candidate(key: str) -> list[Candidate]:
    """The round-11 per-step pick of a sample (``r11_page.stepwise_pick``), if there is one."""
    picked = stepwise_pick(key, R11_STEP_RUNS)
    if picked is None:
        return []
    score, video, verdict = picked
    record = read_json(video.with_suffix(".json")) or {}
    attempt = record.get("from_attempt") or record.get("attempt")
    if attempt is None and video.stem[1:].isdigit():
        attempt = int(video.stem[1:])
    return [
        Candidate(
            score=score,
            source="round11-steps",
            run=video.relative_to(RUN_ROOT).parts[0],
            attempt=attempt,
            video=video,
            summary=verdict.get("summary", ""),
            steps=step_count(video.with_suffix(".json")),
            better=verdict.get("vs_round11") == "better",
            final=2,
        )
    ]


def codex_candidate(key: str, entry: list[Any]) -> list[Candidate]:
    """Codex's accepted video of a sample, from a ``scope.json`` ``accepted_elsewhere`` entry.

    Args:
        key: ``"<family>/<sample>"``.
        entry: ``[source label, score, video path relative to the runs folder or None]``. Without
            a path the video is the ``selected_video`` of the item's ``state.json`` in the run
            folder that the label names.

    Returns:
        One candidate, or none when the video cannot be found.
    """
    label, score, rel = entry
    if rel:
        video = RUN_ROOT / rel
        item_dir = video.parent.parent
        final = read_json(item_dir / "final.json") or {}
        review = final.get("review") or f"review/{video.stem}.verdict.json"
        summary = (read_json(item_dir / review) or {}).get("summary", "")
        attempt = int(video.stem[1:]) if video.stem[1:].isdigit() else final.get("attempt")
        steps = step_count(video.with_suffix(".json"))
    else:
        states = sorted(RUN_ROOT.glob(f"{label}-*/{key}/state.json"))
        state = (read_json(states[0]) if states else None) or {}
        chosen = state.get("selected_video") or state.get("video")
        if not chosen:
            logger.warning("%s: no video recorded for the Codex entry %s", key, label)
            return []
        video = states[0].parents[2] / chosen
        summary = (state.get("latest_review") or {}).get("summary", "")
        attempt = state.get("accepted_attempt")
        steps = None
    if not video.exists():
        logger.warning("%s: the Codex video %s is missing", key, video)
        return []
    return [
        Candidate(
            score=int(score),
            source="codex",
            run=video.relative_to(RUN_ROOT).parts[0],
            attempt=attempt,
            video=video,
            summary=summary,
            steps=steps,
            final=2,
        )
    ]


def candidates_for(key: str, elsewhere: dict[str, list[Any]]) -> list[Candidate]:
    """Every reviewed video of a sample, over all four sources."""
    found = run_candidates(R11_RUN, key, "round11", per_step=False)
    if (RUN_ROOT / R11_RUN / key).is_dir():
        found += round11_step_candidate(key)
    entry = elsewhere.get(key)
    if entry and "r11" not in entry[0]:
        found += codex_candidate(key, entry)
    found += run_candidates(SINGLE_RUN, key, "single-take", per_step=False)
    found += run_candidates(STEP_RUN, key, "per-step", per_step=True)
    found += run_candidates(RESTAGE_RUN, key, "restaged", per_step=False)
    return found


def reference_for(key: str, run: str, item: sources.Item) -> tuple[Path | None, str]:
    """The clip shown beside a sample's pick: (path, ``"blender-guide"`` or ``"bench-gt"``).

    The Blender guide of the pick's own run, else of another run that prepared the sample, else
    the bench's ground-truth clip.
    """
    for name in () if run == RESTAGE_RUN else dict.fromkeys((run, *GUIDE_RUNS)):
        guide = RUN_ROOT / name / key / "guide" / "guide.mp4"
        if guide.exists():
            return guide, "blender-guide"
    for guide in () if run == RESTAGE_RUN else sorted(RUN_ROOT.glob(f"*/{key}/guide/guide.mp4")):
        return guide, "blender-guide"
    truth = bench_dir(item) / "ground_truth.mp4"
    return (truth, "bench-gt") if truth.exists() else (None, "")


def pair_clip(reference: Path, pick: Path, out: Path) -> None:
    """Reference (left) and pick (right), 480x270 each at 24 fps, exactly the pick's length.

    A reference shorter than the pick holds its last frame; a longer one is cut. Written to a
    temporary file first, so an interrupted encode never leaves a clip that looks finished.
    """
    partial = out.with_name(out.stem + ".partial.mp4")
    graph = (
        f"[0:v]{PANE},tpad=stop_mode=clone:stop=-1[a];[1:v]{PANE}[b];"
        "[a][b]hstack=inputs=2:shortest=1[v]"
    )
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(reference), "-i", str(pick),
             "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
             "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(partial)],
            check=True, capture_output=True, text=True,
        )  # fmt: skip
        partial.replace(out)
    finally:
        partial.unlink(missing_ok=True)


def is_fresh(out: Path, row: dict[str, Any], before: dict[str, Any] | None) -> bool:
    """Whether ``out`` was made from the same two inputs and is newer than both."""
    if before is None or not out.exists():
        return False
    if any(before.get(name) != row[name] for name in ("video", "guide")):
        return False
    made = out.stat().st_mtime
    return all(made > (OUTPUTS / row[name]).stat().st_mtime for name in ("video", "guide"))


def sort_key(key: str) -> tuple[str, int, str]:
    """Family order: G before O, numeric within, then the sample."""
    family, sample = key.split("/")
    return (family[0], int(family[2:]), sample)


def build_rows(elsewhere: dict[str, list[Any]]) -> list[dict[str, Any]]:
    """One manifest row per bench sample (``media`` is filled in once its clip is encoded)."""
    items = sources.load_items(OUTPUTS)
    rows = []
    for key in sorted(items, key=sort_key):
        item = items[key]
        task = collapse((bench_dir(item) / "prompt.txt").read_text())
        found = candidates_for(key, elsewhere)
        row: dict[str, Any] = {
            "key": key,
            "family": item.family,
            "sample": item.sample,
            "task": task,
            "status": "no_video",
            "score": None,
            "source": None,
            "run": None,
            "attempt": None,
            "n_candidates": len(found),
            "duration_s": None,
            "steps": None,
            "gemini_score": None,
            "summary": "",
            "media": None,
            "video": None,
            "guide": None,
            "reference": None,
        }
        if found:
            pick = max(found, key=Candidate.rank)
            guide, kind = reference_for(key, pick.run, item)
            if guide is None:
                logger.warning("%s: no Blender guide and no bench clip", key)
            row.update(
                status=(
                    "accepted"
                    if pick.score >= ACCEPT_SCORE
                    else "unconfirmed"
                    if pick.unconfirmed
                    else "best_below_4"
                ),
                gemini_score=pick.gemini_score,
                score=pick.score,
                source=pick.source,
                run=pick.run,
                attempt=pick.attempt,
                duration_s=round(duration_of(pick.video), 2),
                steps=pick.steps,
                summary=collapse(pick.summary, SUMMARY_MAX),
                video=str(pick.video.relative_to(OUTPUTS)),
                guide=str(guide.relative_to(OUTPUTS)) if guide else None,
                reference=kind or None,
            )
        rows.append(row)
    return rows


def encode_all(rows: list[dict[str, Any]], out: Path, jobs: int) -> list[str]:
    """Write ``media/<slug>.mp4`` for every row with a video; returns the keys that failed."""
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)
    old = read_json(out / "manifest.json") or {}
    before = {r["key"]: r for r in old.get("samples", []) if isinstance(r, dict)}
    todo = []
    for row in rows:
        if not (row["video"] and row["guide"]):
            continue
        target = media / f"{row['key'].replace('/', '-')}.mp4"
        if is_fresh(target, row, before.get(row["key"])):
            row["media"] = f"media/{target.name}"
        else:
            todo.append((row, target))
    logger.info("encoding %d clips (%d up to date)", len(todo), sum(1 for r in rows if r["media"]))
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {
            pool.submit(pair_clip, OUTPUTS / row["guide"], OUTPUTS / row["video"], target): (
                row,
                target,
            )
            for row, target in todo
        }
        for done, future in enumerate(concurrent.futures.as_completed(futures), 1):
            row, target = futures[future]
            try:
                future.result()
                row["media"] = f"media/{target.name}"
            except subprocess.CalledProcessError as error:
                failed.append(row["key"])
                logger.error("%s: ffmpeg failed: %s", row["key"], error.stderr.strip()[-400:])
            if done % 50 == 0:
                logger.info("encoded %d/%d", done, len(todo))
    return failed


def count_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The manifest's ``counts`` block."""
    status = Counter(r["status"] for r in rows)
    accepted = Counter(r["source"] for r in rows if r["status"] == "accepted")
    return {
        "total": len(rows),
        "accepted": status["accepted"],
        "best_below_4": status["best_below_4"],
        "unconfirmed": status["unconfirmed"],
        "no_video": status["no_video"],
        "accepted_by_source": {name: accepted[name] for name in SOURCE_RANK},
    }


def table(rows: list[dict[str, Any]]) -> str:
    """Counts by source (rows) and status (columns), as plain text."""
    statuses = ("accepted", "unconfirmed", "best_below_4", "no_video")
    cells = Counter((r["source"] or "-", r["status"]) for r in rows)
    lines = [f"{'source':<14}" + "".join(f"{s:>14}" for s in (*statuses, "total"))]
    for name in (*SOURCE_RANK, "-"):
        counts = [cells[(name, s)] for s in statuses]
        if sum(counts):
            lines.append(f"{name:<14}" + "".join(f"{c:>14}" for c in (*counts, sum(counts))))
    totals = [sum(1 for r in rows if r["status"] == s) for s in statuses]
    lines.append(f"{'all':<14}" + "".join(f"{c:>14}" for c in (*totals, len(rows))))
    return "\n".join(lines)


def main() -> None:
    """Collect the picks, encode the clips and write the manifest."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="folder for manifest.json and media/")
    parser.add_argument("--jobs", type=int, default=6, help="ffmpeg encodes run at once")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    scope = read_json(RUN_ROOT / SINGLE_RUN / "scope.json") or {}
    rows = build_rows(scope.get("accepted_elsewhere", {}))
    failed = encode_all(rows, out, args.jobs)
    counts = count_rows(rows)
    manifest = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": counts,
        "samples": rows,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))

    clips = [p for p in (out / "media").iterdir() if p.is_file()]
    size = sum(p.stat().st_size for p in clips)
    print(json.dumps(counts, indent=1))
    print(table(rows))
    print(f"media: {len(clips)} files, {size / 1e6:.1f} MB")
    if failed:
        raise SystemExit(f"{len(failed)} clips failed to encode: {' '.join(failed)}")


if __name__ == "__main__":
    main()
