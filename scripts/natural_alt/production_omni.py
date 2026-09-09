#!/usr/bin/env python3
"""Stage 2 of the Omni error-reduction plan: the best-of-N production protocol.

Per staging (``docs/omni-error-reduction-plan-2026-09.md`` Stage 2):

1. **Plates.** The theme runner builds ``m`` Nano Banana Pro first-plate candidates under
   its deterministic gate (exact count, position within tolerance, no annotation residue).
   Among the passers, one listwise Gemini call with VIPE's structure rubric picks the
   plate (``judge.pick_plate``); the ground and final plates are rebuilt from it.  Zero
   passers -> ``PLATE_FAIL``, no video spend.
2. **Videos.** ``n`` Omni draws with the Stage 1 arm (``--arm``), each scored by
   ``score_clip`` (object gate, then track gate).  Only clips passing both are candidates.
3. **Realism ranking.** One listwise Gemini call orders the passers (``judge.rank_realism``);
   it never promotes a failed clip.
4. **One correction turn**, only when 0 of ``n`` pass and every failure names the same
   defect class; one sentence on the stored interaction, re-scored, then stop.
5. **Yield accounting** in ``staging_report.json`` and a run-level ``yield.json``.

Draws and plates are cached; re-running resumes.  Requires the plates of a staging to have
been built by ``o15_theme.py`` / ``o17_themes.py`` (or lets this script call them).

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/production_omni.py \\
        --stagings O-15:dek_hockey O-17:glass_filters --arm C --draws 4 --plates-m 5
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import ablation_omni  # noqa: E402
import google_client as G  # noqa: E402
import judge  # noqa: E402
import o15_theme  # noqa: E402
import o17_themes  # noqa: E402
import score_clip  # noqa: E402

logger = logging.getLogger(__name__)

HOLD_FRAMES = o17_themes.HOLD_FRAMES
ATTEMPTS = 4
RETRY_SLEEP_S = 90
PY = sys.executable

RUNNERS: dict[str, dict[str, Any]] = {
    "O-15": {
        "script": SCRIPT_DIR / "o15_theme.py",
        "theme_flag": "--theme",
        "abstract": Path("/tmp/abstract/O-15/00/abstract"),
        "themes": o15_theme.THEMES,
        "object_word": "ball",
    },
    "O-17": {
        "script": SCRIPT_DIR / "o17_themes.py",
        "theme_flag": "--themes",
        "abstract": Path("/tmp/abstract/O-17/00/abstract"),
        "themes": o17_themes.THEMES,
        "object_word": "discs",
    },
}


def run_runner(family: str, theme: str, out_root: Path, candidates: int) -> Path:
    """Build (or complete) a staging's plates with the theme runner, no video."""
    r = RUNNERS[family]
    cmd = [
        PY, str(r["script"]), r["theme_flag"], theme, "--out", str(out_root / family),
        "--candidates", str(candidates), "--skip-video", "--abstract", str(r["abstract"]),
    ]  # fmt: skip
    logger.info("runner: %s", " ".join(cmd))
    subprocess.run(cmd, check=True)
    return out_root / family / theme


def select_plate(client: Any, family: str, staging: Path, m: int) -> dict[str, Any]:
    """Listwise VIPE filter over the runner's gated candidates; rebuild derived plates."""
    cached = staging / "plate_pick.json"
    if cached.exists():
        # a rerun of the theme runner rewrites result.json without the candidate list, so
        # the pick made on the first pass is the record
        pick = json.loads(cached.read_text())
        return {
            "status": "OK",
            "candidates_ok": pick.get("candidates_ok", 0),
            "candidates": m,
            "chosen": pick.get("chosen"),
            "judge_changed_pick": pick.get("changed", False),
        }
    result = json.loads((staging / "result.json").read_text())
    all_cands = result.get("first_candidates", [])
    cands = [c for c in all_cands if c.get("ok")]
    paths = [Path(c["path"]) for c in cands]
    if not paths:
        api_errors = [e for e in result.get("errors", []) if "first_cand_" in e]
        if len(all_cands) < m and api_errors:
            # the editor did not answer (500 "high demand" / spurious 401): not a verdict
            # on the staging; rerunning regenerates the missing candidates
            return {
                "status": "PLATE_ERROR",
                "candidates_ok": len(paths),
                "candidates": len(all_cands),
                "errors": api_errors[:2],
            }
        return {"status": "PLATE_FAIL", "candidates_ok": 0, "candidates": m}
    prompt = result.get("prompt_first") or (staging / "prompt_first.txt").read_text()
    original = RUNNERS[family]["abstract"] / "first_frame.png"
    pick = judge.pick_plate(client, original, paths, prompt)
    idx = pick["index"] if pick["index"] >= 0 else 0
    chosen = paths[idx]
    current = staging / "plate_first.png"
    changed = chosen.read_bytes() != current.read_bytes()
    if changed:
        shutil.copyfile(chosen, current)
        for derived in ("plate_ground.png", "plate_final.png"):
            (staging / derived).unlink(missing_ok=True)
        run_runner(family, staging.name, staging.parent.parent, m)
    (staging / "plate_pick.json").write_text(
        json.dumps(
            {"chosen": str(chosen), "changed": changed, "candidates_ok": len(paths), **pick},
            indent=1,
        )
    )
    return {
        "status": "OK",
        "candidates_ok": len(paths),
        "candidates": m,
        "chosen": str(chosen),
        "judge_changed_pick": changed,
    }


def defect_class(reasons: list[str]) -> str:
    """Collapse score_clip reasons into one correctable class."""
    text = " | ".join(reasons)
    if "frame 0 is" in text:
        return "frame0"
    if "lingering" in text and "lingering=[]" not in text:
        return "lingering"
    if "extra=" in text and "extra=0" not in text:
        return "extra"
    if "end is" in text:
        return "end"
    if "mean error" in text or "max error" in text or "reversals" in text:
        return "path"
    return "other"


def correction_sentence(cls: str, family: str) -> str | None:
    """The one sentence a correction turn may say, per defect class; None = not correctable."""
    obj = RUNNERS[family]["object_word"]
    table = {
        "frame0": f"Start exactly on the first photograph: the {obj} must begin where it shows.",
        "end": f"At the end the {obj} must rest exactly where the last photograph shows.",
        "lingering": (
            "Anything that disappears in the input video must be gone in the output too."
        ),
        "extra": (
            "Remove everything that is not in the input video; nothing else may appear or move."
        ),
    }
    s = table.get(cls)
    return None if s is None else s + " Keep everything else the same."


def omni_draw(
    client: Any, guide: Path, spec: dict[str, Any], video: Path, workdir: Path
) -> dict[str, Any] | None:
    """One Omni draw with retries; returns the VideoResult dict, or None on failure."""
    last = ""
    for attempt in range(ATTEMPTS):
        try:
            res = G.restyle_video(
                client, guide, spec["prompt"], video, resolution="720p", aspect_ratio="16:9",
                workdir=workdir, reference=spec["refs"], roles=spec["roles"],
                task=spec["task"], typed_inputs=spec["typed"],
            )  # fmt: skip
            return res.to_dict()
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {str(exc)[:200]}"
            logger.warning("draw attempt %d failed: %s", attempt, last)
            if "ValueError" in last or "400" in last:
                break
            time.sleep(RETRY_SLEEP_S)
    logger.error("draw failed: %s", last)
    return None


def run_staging(
    client: Any, family: str, theme: str, out_root: Path, arm: str, n: int, m: int
) -> dict[str, Any]:
    """The whole protocol for one staging."""
    r = RUNNERS[family]
    t_start = time.time()
    staging = out_root / family / theme
    report: dict[str, Any] = {"family": family, "theme": theme, "arm": arm, "draws": n}
    # 1. plates
    if not (staging / "plate_final.png").exists():
        run_runner(family, theme, out_root, m)
    plate = select_plate(client, family, staging, m)
    report["plates"] = plate
    if plate["status"] != "OK":
        report["verdict"] = plate["status"]
        (staging / "staging_report.json").write_text(json.dumps(report, indent=1))
        return report
    # 2. draws
    ablation_omni.FAMILIES[family]["plates"] = staging  # arm_spec reads plates from here
    ablation_omni.FAMILIES[family]["theme"] = theme
    spec = ablation_omni.arm_spec(family, arm)
    (staging / f"prompt_arm_{arm}.txt").write_text(spec["prompt"])
    guide = staging / "guide_abstract_hold.mp4"
    draws: list[dict[str, Any]] = []
    for i in range(n):
        d = staging / f"draw_{i}"
        d.mkdir(exist_ok=True)
        video = d / "omni.mp4"
        rec: dict[str, Any] = {"draw": i, "video": str(video)}
        if not video.exists():
            res = omni_draw(client, guide, spec, video, d / "_work")
            if res is None:
                rec["error"] = "omni failed"
                draws.append(rec)
                continue
            (d / "omni_result.json").write_text(json.dumps(res, indent=1))
        if (d / "omni_result.json").exists():
            res_d = json.loads((d / "omni_result.json").read_text())
            rec["interaction_id"] = res_d.get("interaction_id", "")
            rec["pad"] = res_d.get("pad")
        sc = score_clip.score(video, r["abstract"], staging, hold_frames=HOLD_FRAMES)
        rec.update(verdict=sc["verdict"], reasons=sc["reasons"], defect=defect_class(sc["reasons"]))
        logger.info("%s/%s draw %d: %s", family, theme, i, score_clip.summary_line(sc))
        draws.append(rec)
    report["draw_records"] = draws
    passers = [d for d in draws if d.get("verdict") == "ACCEPT"]
    report["pass_rate"] = len(passers) / max(n, 1)
    # 3. realism ranking among passers
    if passers:
        scene = r["themes"][theme].scene
        rank = judge.rank_realism(
            client, [Path(p["video"]) for p in passers], scene, staging / "_judge"
        )
        best = passers[rank["order"][0]]
        report["realism"] = rank
        report["best"] = best["video"]
        report["verdict"] = "ACCEPT"
        shutil.copyfile(best["video"], staging / "best.mp4")
    else:
        # 4. one correction turn, only for one shared, correctable defect
        failed = [d for d in draws if "verdict" in d]
        classes = {d["defect"] for d in failed}
        report["correction"] = {"attempted": False, "classes": sorted(classes)}
        sentence = correction_sentence(next(iter(classes)), family) if len(classes) == 1 else None
        target = next((d for d in failed if d.get("interaction_id")), None)
        if sentence and target:
            d = staging / f"draw_{target['draw']}"
            fixed = d / "omni_corrected.mp4"
            report["correction"].update(attempted=True, sentence=sentence, on=target["video"])
            try:
                if not fixed.exists():
                    res = G.continue_video(
                        client, target["interaction_id"], sentence, fixed, target.get("pad"),
                        workdir=d / "_work_fix",
                    )  # fmt: skip
                    (d / "omni_corrected.json").write_text(json.dumps(res.to_dict(), indent=1))
                sc = score_clip.score(fixed, r["abstract"], staging, hold_frames=HOLD_FRAMES)
                report["correction"].update(verdict=sc["verdict"], reasons=sc["reasons"])
                if sc["verdict"] == "ACCEPT":
                    report["best"] = str(fixed)
                    shutil.copyfile(fixed, staging / "best.mp4")
            except G.GoogleApiError as exc:
                report["correction"]["error"] = str(exc)[:200]
        report["verdict"] = "ACCEPT" if report.get("best") else "REJECT"
    report["elapsed_s"] = round(time.time() - t_start, 1)
    (staging / "staging_report.json").write_text(json.dumps(report, indent=1))
    return report


def yield_table(reports: list[dict[str, Any]]) -> str:
    """Per-staging yield lines."""
    lines = ["family  theme                     plates(ok/m)  video pass  correction  verdict"]
    for rep in reports:
        p = rep.get("plates", {})
        c = rep.get("correction", {})
        corr = "-" if not c.get("attempted") else c.get("verdict", "?")
        plates = f"{p.get('candidates_ok', 0)}/{p.get('candidates', 0)}"
        lines.append(
            f"{rep['family']:6s}  {rep['theme']:24s}  {plates:12s}  "
            f"{rep.get('pass_rate', 0.0):9.2f}  {corr:10s}  {rep.get('verdict', '?')}"
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stagings", nargs="+", required=True, help="FAMILY:theme, e.g. O-15:dek_hockey"
    )
    parser.add_argument("--arm", default="C", choices=["A", "B", "C", "D"])
    parser.add_argument("--draws", type=int, default=4)
    parser.add_argument("--plates-m", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("/tmp/omni_prod"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    client = G.make_client(timeout_ms=1_500_000)
    reports = []
    for s in args.stagings:
        family, theme = s.split(":", 1)
        reports.append(
            run_staging(client, family, theme, args.out, args.arm, args.draws, args.plates_m)
        )
    (args.out / "yield.json").write_text(json.dumps(reports, indent=1))
    table = yield_table(reports)
    (args.out / "yield.txt").write_text(table)
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
