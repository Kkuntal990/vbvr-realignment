"""Family pages, abstract original beside our video: open families, accepted ones, open samples.

Reads an ``r12_collect.py`` folder (``manifest.json``). ``--view open`` takes every family with a
sample below score 4 and shows that family's best-scored open sample; ``--view accepted`` takes
every family with an accepted sample and shows its best accepted one; ``--view samples`` shows
every open sample, grouped by family, and ``--view restaged`` every sample whose pick is an
owner-directed re-staging (``restage.py``), likewise. Each clip has the bench's abstract
``ground_truth.mp4`` on the left and the picked Omni video on the right, as long as the longer
of the two. Output:
``<dir>/<view>/media/`` and ``<dir>/<view>/<view>-families.html`` (``open-samples.html`` for
``samples``, ``restaged-samples.html`` for ``restaged``).
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))  # the worktree's own think_gen, whatever the venv installed

from think_gen.omni_photoreal import sources  # noqa: E402
from think_gen.omni_photoreal.campaign import duration_of  # noqa: E402
from think_gen.omni_photoreal.detailed import bench_dir  # noqa: E402
from think_gen.omni_photoreal.run import OUTPUTS  # noqa: E402

logger = logging.getLogger(__name__)

TEMPLATE = Path(__file__).with_name("r12_failed_template.html")
SAMPLES_TEMPLATE = Path(__file__).with_name("r12_open_samples_template.html")
HEIGHT = 360
HOW = {
    "round11": "single take",
    "single-take": "single take",
    "codex": "Codex run",
    "round11-steps": "made in steps",
    "per-step": "made in steps",
    "restaged": "re-staged",
}
VIEWS: dict[str, dict[str, Any]] = {
    "open": {
        "title": "VBVR-Natural Open Families",
        "heading": "{n} families still have a sample without an accepted video",
        "lede": "One sample from each of those families: the abstract VBVR original on the left "
        "and our best photoreal take of the same sample on the right, with the reviewer's reason "
        "it was not accepted. Across all 100 families, {open} of the 500 samples are open and "
        "{accepted} are accepted.",
        "right": "Best Omni take",
        "note": "Why it was not accepted",
        "word": "open",
        "buttons": [(1, "All {n}"), (3, "3 or more open"), (5, "All 5 open")],
    },
    "accepted": {
        "title": "VBVR-Natural Accepted Families",
        "heading": "{n} families have at least one accepted photoreal video",
        "lede": "One accepted sample from each of those families: the abstract VBVR original on "
        "the left and our photoreal video of the same sample on the right, with the reviewer's "
        "note. Across all 100 families, {accepted} of the 500 samples are accepted and {open} "
        "are open.",
        "right": "Accepted Omni video",
        "note": "Reviewer",
        "word": "accepted",
        "buttons": [(1, "All {n}"), (5, "All 5 accepted"), (-4, "Some samples still open")],
    },
}


def pair_clip(abstract: Path, omni: Path, out: Path) -> None:
    """Abstract clip (square) and Omni video (16:9) side by side, last frames held to the end."""
    if out.exists() and out.stat().st_mtime > max(abstract.stat().st_mtime, omni.stat().st_mtime):
        return
    length = max(duration_of(abstract), duration_of(omni))
    side = (
        f"fps=24,scale={{w}}:{HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={{w}}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration=30"
    )
    graph = (
        f"[0:v]{side.format(w=HEIGHT)}[a];[1:v]{side.format(w=HEIGHT * 16 // 9)}[b];"
        "[a][b]hstack=inputs=2[v]"
    )
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(abstract), "-i", str(omni)]
    command += ["-filter_complex", graph, "-map", "[v]", "-t", f"{length:.3f}", "-an"]
    command += ["-c:v", "libx264", "-crf", "30", "-preset", "slow", "-pix_fmt", "yuv420p"]
    command += ["-movflags", "+faststart", str(out)]
    subprocess.run(command, check=True)


def build(folder: Path, view: str) -> Path:
    """Write the clips and the page of one view for the picks in ``folder``.

    Args:
        folder: An ``r12_collect.py`` output folder.
        view: ``open`` or ``accepted``.

    Returns:
        The path of the page written.
    """
    spec = VIEWS[view]
    manifest: dict[str, Any] = json.loads((folder / "manifest.json").read_text())
    items = sources.load_items(OUTPUTS)
    wanted = view == "accepted"
    by_family: dict[str, list[dict[str, Any]]] = {}
    for sample in manifest["samples"]:
        if sample["status"] == "unconfirmed":
            sample["summary"] = (
                f"[Gemini scored this {sample['gemini_score']}; a Claude check is pending] "
                + sample["summary"]
            )
        if (sample["status"] == "accepted") == wanted:
            by_family.setdefault(sample["family"], []).append(sample)
    out = folder / view
    (out / "media").mkdir(parents=True, exist_ok=True)
    rows = []
    for family, samples in by_family.items():
        pick = max(samples, key=lambda s: (s["score"], -int(s["sample"])))
        clip = out / "media" / f"{pick['key'].replace('/', '-')}.mp4"
        pair_clip(bench_dir(items[pick["key"]]) / "ground_truth.mp4", OUTPUTS / pick["video"], clip)
        count = len(samples)
        if wanted:
            tone = "ok" if count == 5 else ""
        else:
            tone = "low" if count >= 3 else ""
        rows.append(
            {
                "family": family,
                "key": pick["key"],
                "count": count,
                "count_label": f"{count} of 5 {spec['word']}",
                "tone": tone,
                "score": pick["score"],
                "n_candidates": pick["n_candidates"],
                "how": HOW.get(pick["source"], pick["source"]),
                "task": pick["task"],
                "summary": pick["summary"],
                "media": f"media/{clip.name}",
            }
        )
    if not wanted:
        rows.sort(key=lambda r: (-r["count"], r["score"]))
    spread = Counter(r["count"] for r in rows)
    counts = manifest["counts"]
    numbers = {
        "n": len(rows),
        "open": counts["total"] - counts["accepted"],
        "accepted": counts["accepted"],
    }
    buttons = "".join(
        f'<button type="button" data-min="{least}" aria-pressed="{str(i == 0).lower()}">'
        f"{label.format(**numbers)}</button>"
        for i, (least, label) in enumerate(spec["buttons"])
    )
    page = TEMPLATE.read_text()
    for token, value in {
        "__TITLE__": spec["title"],
        "__HEADING__": spec["heading"].format(**numbers),
        "__LEDE__": spec["lede"].format(**numbers),
        "__RIGHT__": spec["right"],
        "__NOTE__": spec["note"],
        "__BUTTONS__": buttons,
        "__WHEN__": manifest["generated"][:16].replace("T", " ") + " UTC",
        "__SPREAD__": "".join(
            f"<span><b>{spread[n]}</b> famil{'y' if spread[n] == 1 else 'ies'} with {n} of 5 "
            f"{spec['word']}</span>"
            for n in sorted(spread, reverse=True)
        ),
        "__DATA__": json.dumps(rows, ensure_ascii=False).replace("</", "<\\/"),
    }.items():
        page = page.replace(token, value)
    target = out / f"{view}-families.html"
    target.write_text(page)
    logger.info("wrote %s: %d families", target, len(rows))
    return target


def family_order(family: str) -> tuple[str, int]:
    """Sort key that puts ``G-3`` before ``G-13`` and the G block before the O block."""
    letter, _, number = family.partition("-")
    return letter, int(number)


SAMPLE_VIEWS: dict[str, dict[str, Any]] = {
    "samples": {
        "file": "open-samples.html",
        "title": "VBVR-Natural Open Samples",
        "heading": "{shown} samples in {n} families have no accepted video",
        "lede": "Every sample still open, grouped by family, most open samples first. Each clip "
        "plays the abstract VBVR original on the left and our best photoreal take of the same "
        "sample on the right, with the reviewer's reason it was not accepted. The other "
        "{accepted} of the 500 samples are accepted.",
        "right": "Best Omni take",
        "note": "Why it was not accepted",
        "word": "open",
        "buttons": [(1, "All {n} families"), (3, "3 or more open ({three})"),
                    (5, "All 5 open ({five})")],
    },
    "restaged": {
        "file": "restaged-samples.html",
        "title": "VBVR-Natural Re-staged Families",
        "heading": "{shown} re-staged or repaired videos in {n} families",
        "lede": "Families given a new staging at the owner's direction (a real setting in place "
        "of the earlier table-top one, and where possible a machine, a vehicle or light in "
        "place of a hand), and single samples of other families rebuilt or patched in their "
        "old staging. Each clip plays the abstract VBVR original on the left and the "
        "re-staged video on the right. Every one is built frame by frame on a photograph, so "
        "the route, the colours, the count and the positions hold by construction, then given "
        "an Omni pass and checked against the build. Across the bench, {accepted} of the 500 "
        "samples are now accepted.",
        "right": "Re-staged Omni video",
        "note": "Reviewer",
        "word": "re-staged",
        "buttons": [(1, "All {n} families"), (5, "All 5 re-staged ({five})")],
    },
}  # fmt: skip


def build_samples(folder: Path, view: str = "samples") -> Path:
    """Write the clips and the page of a per-sample view, grouped by family.

    Args:
        folder: An ``r12_collect.py`` output folder.
        view: ``samples`` (every open sample) or ``restaged`` (every re-staged pick).

    Returns:
        The path of the page written.
    """
    spec = SAMPLE_VIEWS[view]
    manifest: dict[str, Any] = json.loads((folder / "manifest.json").read_text())
    items = sources.load_items(OUTPUTS)
    shown: dict[str, list[dict[str, Any]]] = {}
    others: dict[str, list[str]] = {}
    for sample in manifest["samples"]:
        mine = (
            sample["source"] == "restaged" if view == "restaged" else sample["status"] != "accepted"
        )
        if mine:
            shown.setdefault(sample["family"], []).append(sample)
        elif sample["status"] == "accepted":
            others.setdefault(sample["family"], []).append(sample["sample"])
    out = folder / view
    (out / "media").mkdir(parents=True, exist_ok=True)
    families = []
    for family in sorted(shown, key=lambda f: (-len(shown[f]), family_order(f))):
        samples = sorted(shown[family], key=lambda s: s["sample"])
        shared = len({s["task"] for s in samples}) == 1
        source = bench_dir(items[samples[0]["key"]])
        cards = []
        for pick in samples:
            clip = out / "media" / f"{pick['key'].replace('/', '-')}.mp4"
            abstract = bench_dir(items[pick["key"]]) / "ground_truth.mp4"
            pair_clip(abstract, OUTPUTS / pick["video"], clip)
            cards.append(
                {
                    "key": pick["key"],
                    "sample": pick["sample"],
                    "score": pick["score"],
                    "n_candidates": pick["n_candidates"],
                    "how": HOW.get(pick["source"], pick["source"]),
                    "summary": pick["summary"],
                    "task": None if shared else pick["task"],
                    "media": f"media/{clip.name}",
                }
            )
        accepted = sorted(others.get(family, []))
        if view == "restaged":
            tone = "ok"
            siblings = "all five re-staged" if len(samples) == 5 else f"{len(samples)} re-staged"
        else:
            tone = "low" if len(samples) >= 3 else ""
            siblings = "accepted: " + ", ".join(accepted) if accepted else "none accepted"
        families.append(
            {
                "family": family,
                "name": source.parent.name.removeprefix(f"{family}_")
                .removesuffix("_data-generator")
                .replace("_", " "),
                "split": source.parent.parent.name.rsplit("_", 1)[0],
                "count": len(samples),
                "count_label": f"{len(samples)} of 5 {spec['word']}",
                "tone": tone,
                "siblings": siblings,
                "task": samples[0]["task"] if shared else None,
                "samples": cards,
            }
        )
    spread = Counter(f["count"] for f in families)
    counts = manifest["counts"]
    numbers = {
        "n": len(families),
        "shown": sum(f["count"] for f in families),
        "accepted": counts["accepted"],
        "three": sum(1 for f in families if f["count"] >= 3),
        "five": spread[5],
    }
    buttons = "".join(
        f'<button type="button" data-min="{least}" aria-pressed="{str(i == 0).lower()}">'
        f"{label.format(**numbers)}</button>"
        for i, (least, label) in enumerate(spec["buttons"])
    )
    page = SAMPLES_TEMPLATE.read_text()
    for token, value in {
        "__TITLE__": spec["title"],
        "__HEADING__": spec["heading"].format(**numbers),
        "__LEDE__": spec["lede"].format(**numbers),
        "__RIGHT__": spec["right"],
        "__NOTE__": spec["note"],
        "__BUTTONS__": buttons,
        "__WHEN__": manifest["generated"][:16].replace("T", " ") + " UTC",
        "__SPREAD__": "".join(
            f"<span><b>{spread[n]}</b> famil{'y' if spread[n] == 1 else 'ies'} with {n} of 5 "
            f"{spec['word']}</span>"
            for n in sorted(spread, reverse=True)
        ),
        "__DATA__": json.dumps(families, ensure_ascii=False).replace("</", "<\\/"),
    }.items():
        page = page.replace(token, value)
    target = out / spec["file"]
    target.write_text(page)
    logger.info("wrote %s: %d samples in %d families", target, numbers["shown"], len(families))
    return target


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, required=True, help="r12_collect.py output folder")
    parser.add_argument("--view", choices=[*sorted(VIEWS), *sorted(SAMPLE_VIEWS)], default="open")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.view in SAMPLE_VIEWS:
        build_samples(args.dir, args.view)
    else:
        build(args.dir, args.view)


if __name__ == "__main__":
    main()
