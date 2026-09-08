#!/usr/bin/env python3
"""Stage 1 of the Omni error-reduction plan: the information ablation, N draws per arm.

Five arms on O-15 dek_hockey (the family whose V3 clip failed the track gate on
2026-09-08) and two on O-17 glass_filters (the family that works, carried so the winning
change is shown not to break it).  Plates and guide are the ones the theme runners already
built; only the Omni draws are spent.  One change per arm:

| arm | change from V3 |
|---|---|
| A | V3 as run: ``<IMAGE_REF_0/1>``, generic document inputs, long prompt |
| B | A + Omni's own ``<FIRST_FRAME>`` / ``<LAST_FRAME>`` roles, typed inputs, ``task=edit`` |
| C | B + a minimal prompt (three sentences, no negatives) |
| D | B + integer-second timed clauses at the rebound frames (O-15 only) |
| E | B + four intermediate keyframe plates as ``<IMAGE_REF_n>`` (O-15 only; the control) |

Every draw is scored by ``score_clip`` (object gate then track gate).  The decision rule
is in the plan: the arm with the highest track-gate pass rate wins if it beats A by >= 2
of 4 draws; ties go to the shortest prompt.  Draws are cached: re-running skips finished
draws, so an Omni outage costs nothing but time.

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/ablation_omni.py \\
        --family O-15 --arms A B C D E --draws 4
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import google_client as G  # noqa: E402
import o15_theme  # noqa: E402
import o17_themes  # noqa: E402
import score_clip  # noqa: E402

logger = logging.getLogger(__name__)

ABSTRACT_FPS = 16.0
HOLD_FRAMES = o17_themes.HOLD_FRAMES
ATTEMPTS = 4  # per draw; Omni has answered "high demand" 500s for hours at a time
RETRY_SLEEP_S = 90

FAMILIES: dict[str, dict[str, Any]] = {
    "O-15": {
        "theme": "dek_hockey",
        "abstract": Path("/tmp/abstract/O-15/00/abstract"),
        "plates": Path("/tmp/omni_steps/O-15/dek_hockey"),
        "arms": ["A", "B", "C", "D", "E"],
    },
    "O-17": {
        "theme": "glass_filters",
        "abstract": Path("/tmp/abstract/O-17/00/abstract"),
        "plates": Path("/tmp/omni_steps/O-17/glass_filters"),
        "arms": ["A", "C"],
    },
}


def with_roles(prompt: str) -> str:
    """Rewrite the V3 prompt's generic reference tags into Omni's frame-role tags."""
    return prompt.replace("<IMAGE_REF_0>", "<FIRST_FRAME>").replace("<IMAGE_REF_1>", "<LAST_FRAME>")


def minimal_prompt(family: str, theme: Any) -> str:
    """Arm C: three sentences, positive framing, Google's closing line."""
    if family == "O-15":
        return (
            f"Edit this video so it looks like the photographs: <FIRST_FRAME> is the scene, "
            f"{theme.scene}, at the first frame and <LAST_FRAME> is the same scene at the last "
            "frame. "
            f"The {theme.ball_word} {theme.motion_word} exactly along the path of the green disc "
            "in the input video, rebounding off the boards at the same points and the same "
            "moments, and comes to rest where <LAST_FRAME> shows it. "
            "Keep everything else the same."
        )
    return (
        f"Edit this video so it looks like the photographs: <FIRST_FRAME> is the scene, "
        f"{theme.scene}, at the first frame and <LAST_FRAME> is the same scene at the last "
        "frame. "
        "The two filters glide towards each other exactly as the two discs do in the input "
        "video and end lying on top of each other as <LAST_FRAME> shows. "
        "Keep everything else the same."
    )


def wall_of_flip(track: np.ndarray, k: int) -> str:
    """Which boards the ball hit at rebound frame ``k`` (by which axis reversed, and side)."""
    v_before = track[k] - track[k - 1]
    v_after = track[min(k + 1, len(track) - 1)] - track[k]
    if np.sign(v_before[0]) != np.sign(v_after[0]) and abs(v_before[0]) > 0.5:
        return "right" if v_before[0] > 0 else "left"
    return "bottom" if v_before[1] > 0 else "top"


def timed_prompt(theme: Any, abstract_dir: Path) -> str:
    """Arm D: arm B's prompt plus integer-second timed clauses at the rebounds."""
    track = o15_theme.ball_track(abstract_dir)
    keys = o15_theme.rebound_frames(track)
    # Omni documents whole-second windows only; rebounds closer than that share a window
    windows: dict[tuple[int, int], list[str]] = {}
    order: list[tuple[int, int]] = []
    for i in range(len(keys) - 1):
        t0 = int(keys[i] // ABSTRACT_FPS)
        t1 = max(t0 + 1, int(-(-keys[i + 1] // ABSTRACT_FPS)))
        w = (t0, t1)
        if w not in windows:
            windows[w] = []
            order.append(w)
        if i < len(keys) - 2:
            windows[w].append(f"the {wall_of_flip(track, keys[i + 1])} boards")
        else:
            windows[w].append("rest")
    clauses = []
    for w in order:
        hits = [h for h in windows[w] if h != "rest"]
        text = f"[{w[0]}-{w[1]}s] the ball rolls in straight lines"
        if hits:
            text += " and rebounds off " + ", then ".join(hits)
        if "rest" in windows[w]:
            text += ", then comes to rest against the top boards"
        clauses.append(text)
    end_t = int(-(-keys[-1] // ABSTRACT_FPS))
    clauses.append(f"[{end_t}-{end_t + 1}s] the ball stays still exactly as in <LAST_FRAME>")
    base = with_roles(o15_theme.prompt_video(theme))
    return base + " Timing: " + "; ".join(clauses) + "."


def keyframe_refs(
    theme: Any, abstract_dir: Path, plates: Path
) -> tuple[list[Path], list[str | None], str]:
    """Arm E: first/last roles plus the intermediate keyframe plates as references."""
    keys_paths = sorted(plates.glob("plate_key_*.png"), key=lambda p: int(p.stem.split("_")[-1]))
    if len(keys_paths) < 3:
        raise FileNotFoundError(
            f"arm E needs plate_key_*.png in {plates} (run o15_theme --keyframes)"
        )
    track = o15_theme.ball_track(abstract_dir)
    keys = o15_theme.rebound_frames(track)
    mids = keys_paths[1:-1]
    refs = [plates / "plate_first.png", *mids, plates / "plate_final.png"]
    roles: list[str | None] = ["FIRST_FRAME", *([None] * len(mids)), "LAST_FRAME"]
    clauses = []
    for i, k in enumerate(keys[1:-1]):
        t = int(round(k / ABSTRACT_FPS))
        clauses.append(f"at {t}s the ball is exactly where <IMAGE_REF_{i}> shows it")
    prompt = (
        with_roles(o15_theme.prompt_video(theme))
        + " The intermediate photographs show the same scene at the moments the ball rebounds: "
        + "; ".join(clauses)
        + "."
    )
    return refs, roles, prompt


def arm_spec(family: str, arm: str) -> dict[str, Any]:
    """Build the references, roles, prompt and API options for one arm."""
    cfg = FAMILIES[family]
    plates = cfg["plates"]
    first, final = plates / "plate_first.png", plates / "plate_final.png"
    if family == "O-15":
        theme = o15_theme.THEMES[cfg["theme"]]
        base_prompt = o15_theme.prompt_video(theme)
    else:
        theme = o17_themes.THEMES[cfg["theme"]]
        discs, _ = o17_themes.read_discs(cfg["abstract"])
        base_prompt = o17_themes.prompt_video(theme, discs)
    spec: dict[str, Any] = {
        "refs": [first, final],
        "roles": ["FIRST_FRAME", "LAST_FRAME"],
        "task": "edit",
        "typed": True,
    }
    if arm == "A":
        spec.update(prompt=base_prompt, roles=None, task=None, typed=False)
    elif arm == "B":
        spec.update(prompt=with_roles(base_prompt))
    elif arm == "C":
        spec.update(prompt=minimal_prompt(family, theme))
    elif arm == "D":
        spec.update(prompt=timed_prompt(theme, cfg["abstract"]))
    elif arm == "E":
        refs, roles, prompt = keyframe_refs(theme, cfg["abstract"], plates)
        spec.update(refs=refs, roles=roles, prompt=prompt)
    else:
        raise ValueError(arm)
    return spec


def run_draw(client: Any, family: str, arm: str, draw: int, out_root: Path) -> dict[str, Any]:
    """One Omni draw for one arm, cached and scored."""
    cfg = FAMILIES[family]
    out = out_root / family / cfg["theme"] / arm / f"draw_{draw}"
    out.mkdir(parents=True, exist_ok=True)
    video = out / "omni.mp4"
    spec = arm_spec(family, arm)
    (out / "prompt.txt").write_text(spec["prompt"])
    record: dict[str, Any] = {"family": family, "arm": arm, "draw": draw, "video": str(video)}
    if not video.exists():
        guide = cfg["plates"] / "guide_abstract_hold.mp4"
        last_err = ""
        for attempt in range(ATTEMPTS):
            t = time.time()
            try:
                res = G.restyle_video(
                    client,
                    guide,
                    spec["prompt"],
                    video,
                    resolution="720p",
                    aspect_ratio="16:9",
                    workdir=out / "_work",
                    reference=spec["refs"],
                    roles=spec["roles"],
                    task=spec["task"],
                    typed_inputs=spec["typed"],
                )
                (out / "omni_result.json").write_text(json.dumps(res.to_dict(), indent=1))
                record["elapsed_s"] = round(time.time() - t, 1)
                record["interaction_id"] = res.interaction_id
                break
            except Exception as exc:  # noqa: BLE001
                last_err = f"{type(exc).__name__}: {str(exc)[:200]}"
                logger.warning(
                    "%s/%s draw %d attempt %d failed: %s", family, arm, draw, attempt, last_err
                )
                if "ValueError" in last_err or "400" in last_err:
                    break  # ours, not the server's; retrying would repeat it
                time.sleep(RETRY_SLEEP_S)
        if not video.exists():
            record["error"] = last_err
            (out / "record.json").write_text(json.dumps(record, indent=1))
            return record
    rep = score_clip.score(video, cfg["abstract"], cfg["plates"], hold_frames=HOLD_FRAMES)
    record["verdict"] = rep["verdict"]
    record["objects_verdict"] = rep["objects"]["verdict"]
    record["track_verdict"] = rep["track"]["verdict"]
    record["reasons"] = rep["reasons"]
    record["end_blobs"] = o17_themes.end_state(video)
    (out / "record.json").write_text(json.dumps(record, indent=1))
    logger.info("%s/%s draw %d: %s", family, arm, draw, score_clip.summary_line(rep))
    return record


def summarise(records: list[dict[str, Any]]) -> str:
    """Pass rates per family and arm."""
    lines = ["family  arm  draws  objects  track  both"]
    keys = sorted({(r["family"], r["arm"]) for r in records})
    for fam, arm in keys:
        rs = [r for r in records if r["family"] == fam and r["arm"] == arm]
        n = len(rs)
        obj = sum(1 for r in rs if r.get("objects_verdict") == "ACCEPT")
        trk = sum(1 for r in rs if r.get("track_verdict") == "ACCEPT")
        both = sum(1 for r in rs if r.get("verdict") == "ACCEPT")
        err = sum(1 for r in rs if "error" in r)
        lines.append(
            f"{fam:6s}  {arm:3s}  {n:5d}  {obj:7d}  {trk:5d}  {both:4d}"
            + (f"  ({err} failed)" if err else "")
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", nargs="+", default=["O-15", "O-17"], choices=list(FAMILIES))
    parser.add_argument(
        "--arms", nargs="+", default=None, help="subset of arms; default per family"
    )
    parser.add_argument("--draws", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("/tmp/omni_ablate"))
    parser.add_argument("--dry-run", action="store_true", help="print prompts, spend nothing")
    parser.add_argument("--score-only", action="store_true", help="re-score existing draws only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    if args.dry_run:
        for fam in args.family:
            for arm in args.arms or FAMILIES[fam]["arms"]:
                spec = arm_spec(fam, arm)
                names = [p.name for p in spec["refs"]]
                print(
                    f"== {fam} arm {arm}: refs={names} roles={spec['roles']} "
                    f"task={spec['task']} typed={spec['typed']}"
                )
                print(spec["prompt"], "\n")
        return 0
    client = None if args.score_only else G.make_client(timeout_ms=1_500_000)
    records: list[dict[str, Any]] = []
    for draw in range(
        args.draws
    ):  # draw-major so every arm gets its first draw before any gets its second
        for fam in args.family:
            for arm in args.arms or FAMILIES[fam]["arms"]:
                if args.score_only:
                    rec_path = (
                        args.out
                        / fam
                        / FAMILIES[fam]["theme"]
                        / arm
                        / f"draw_{draw}"
                        / "record.json"
                    )
                    if rec_path.exists():
                        video = rec_path.parent / "omni.mp4"
                        if video.exists():
                            records.append(run_draw(None, fam, arm, draw, args.out))
                    continue
                records.append(run_draw(client, fam, arm, draw, args.out))
    (args.out / "records.json").write_text(json.dumps(records, indent=1))
    table = summarise(records)
    (args.out / "summary.txt").write_text(table)
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
