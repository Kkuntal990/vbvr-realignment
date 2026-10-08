"""One clip per family that still has an unaccepted sample: abstract original beside our best take.

Reads an ``r12_collect.py`` folder (``manifest.json``), and for every family with a sample below
score 4 takes that family's best-scored open sample, writes a side-by-side clip (the bench's
abstract ``ground_truth.mp4`` on the left, the picked Omni video on the right, as long as the
longer of the two) to ``<dir>/open/media/`` and the page ``<dir>/open/open-families.html``.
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
PAGE_NAME = "open-families.html"
HEIGHT = 360
HOW = {
    "round11": "single take",
    "single-take": "single take",
    "codex": "Codex run",
    "round11-steps": "made in steps",
    "per-step": "made in steps",
}


def pair_clip(abstract: Path, omni: Path, out: Path) -> None:
    """Abstract clip (square) and Omni video (16:9) side by side, last frames held to the end."""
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


def build(folder: Path) -> Path:
    """Write the clips and the page for the open families of the picks in ``folder``.

    Args:
        folder: An ``r12_collect.py`` output folder.

    Returns:
        The path of the page written.
    """
    manifest: dict[str, Any] = json.loads((folder / "manifest.json").read_text())
    items = sources.load_items(OUTPUTS)
    open_by_family: dict[str, list[dict[str, Any]]] = {}
    for sample in manifest["samples"]:
        if sample["status"] != "accepted":
            open_by_family.setdefault(sample["family"], []).append(sample)
    out = folder / "open"
    (out / "media").mkdir(parents=True, exist_ok=True)
    rows = []
    for family, samples in open_by_family.items():
        pick = max(samples, key=lambda s: (s["score"], -int(s["sample"])))
        clip = out / "media" / f"{pick['key'].replace('/', '-')}.mp4"
        pair_clip(bench_dir(items[pick["key"]]) / "ground_truth.mp4", OUTPUTS / pick["video"], clip)
        rows.append(
            {
                "family": family,
                "key": pick["key"],
                "open": len(samples),
                "score": pick["score"],
                "n_candidates": pick["n_candidates"],
                "how": HOW.get(pick["source"], pick["source"]),
                "task": pick["task"],
                "summary": pick["summary"],
                "media": f"media/{clip.name}",
            }
        )
    rows.sort(key=lambda r: (-r["open"], r["score"]))
    spread = Counter(r["open"] for r in rows)
    counts = manifest["counts"]
    page = TEMPLATE.read_text()
    for token, value in {
        "__WHEN__": manifest["generated"][:16].replace("T", " ") + " UTC",
        "__FAMILIES__": str(len(rows)),
        "__OPEN__": str(counts["total"] - counts["accepted"]),
        "__ACCEPTED__": str(counts["accepted"]),
        "__SPREAD__": "".join(
            f"<span><b>{spread[n]}</b> famil{'y' if spread[n] == 1 else 'ies'} with {n} of 5 open"
            "</span>"
            for n in sorted(spread, reverse=True)
        ),
        "__DATA__": json.dumps(rows, ensure_ascii=False).replace("</", "<\\/"),
    }.items():
        page = page.replace(token, value)
    target = out / PAGE_NAME
    target.write_text(page)
    logger.info("wrote %s: %d families, %d clips", target, len(rows), len(rows))
    return target


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, required=True, help="r12_collect.py output folder")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    build(args.dir)


if __name__ == "__main__":
    main()
