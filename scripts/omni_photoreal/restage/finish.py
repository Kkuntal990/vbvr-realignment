"""Install checked re-staged draws as attempts and have Gemini review them.

``install F/S:draw ...`` copies a draw whose check passed into ``attempts/a<N>.mp4`` (for O-33
with the display's digits put back from the composite), with its record. ``review F/S ...`` asks
Gemini 3.1 Pro for a verdict on the latest attempt (stills about six a second, the composite's
first frame, and what this re-staging must show) and writes ``review/a<N>.verdict.json``. A
Gemini accept still needs a Claude confirmation (``a<N>.confirm.json``) to count, as in the other
runs.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/finish.py ...
"""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from think_gen.omni_photoreal import judge, restage

KEPT = {"O-2": "colours_kept", "O-39": "route_kept", "O-33": "count_kept", "O-85": "angles_kept"}
BRIEF = {
    "O-2": (
        "Two stage spotlights each throw one round pool of coloured light on a white backdrop, "
        "on a dark stage. The pools slide towards each other and merge into a single pool in the "
        "middle. Light adds: where the pools overlap, and in the merged pool, the colour must be "
        "the two lights added together, lighter than either. Start: left pool about RGB {left}, "
        "right pool about RGB {right}. The merged pool should be about RGB {mix}."
    ),
    "O-39": (
        "A small blue toy car with a white roof drives by itself through a maze of low green "
        "walls, from where it starts to the red marker, always on the open ground between the "
        "walls, and stops on the red marker. It is a toy with wheels, so driving by itself is "
        "fine. The car is small in the picture and quick; that is intended."
    ),
    "O-33": (
        "{count} round light bulbs ({where}) are unlit at the start. They switch on one at a "
        "time and stay lit; a small LED display counts them, from 0 to {count}. At the end "
        "exactly {count} bulbs are lit and the display reads {count}."
    ),
    "O-85": (
        "Seen from straight above, {count} steel machine parts lie on round rotary tables on a "
        "factory work table. Each rotary table turns its part about its own centre by {angle} "
        "degrees {way} at a steady speed, then stops. Yellow painted arrows and an "
        "instruction card show the turn. The tables are motorised, so turning by themselves is "
        "fine."
    ),
}
# What was measured frame by frame on the installed video (its check), told to the reviewer so
# that it judges how the video looks and does not re-estimate these from stills a sixth of a
# second apart: on the first pass it called three correctly turning videos "static" or "90
# degrees" (measured 78, 114, 120 for 77, 113, 121) and read the fast car as teleporting.
MEASURED = {
    "O-2": (
        " Measured on this video: the merged pool is RGB {merged}; the colour of the pools and "
        "of their overlap stays within {de} CIE units of the planned one in 95% of frames. The "
        "fixtures are small and far away: whether they visibly swivel is not judged."
    ),
    "O-39": (
        " Measured on this video: a tracker found exactly one car in every frame, and in 95% of "
        "frames it is within {miss} pixels of the planned route, which never crosses a wall. "
        "The image labelled TRACK shows where the car was in every frame, joined in time order. "
        "The car moves several car lengths between two stills, so never infer a jump from two "
        "consecutive stills: read the path from TRACK, and use the stills for how the car and "
        "the scene look."
    ),
    "O-33": (
        " Measured on this video: all {count} bulbs light, each once and one at a time (no two "
        "within {apart} s), none goes off again and no light is added. The display's digits "
        "are set from the bulbs this video has lit."
    ),
    "O-85": (
        " Measured on this video, frame by frame: every part turns steadily and ends within "
        "{error} degrees of {angle} degrees {way}. Do not estimate the angle from "
        "the stills; judge whether the parts turn in place, keep their shape and identity, and "
        "whether anything else is wrong."
    ),
}
RUBRIC = """\
You review one generated video for a benchmark of visual reasoning tasks. The video re-stages an \
abstract task as real camera footage. What this video must show:

{brief}

Check, in order: (1) the outcome above is reached and is right; (2) one continuous shot from a \
static camera, no cut; (3) the process is plausible: nothing teleports, jumps, fades in or out, \
or passes through something; (4) every object keeps its kind, colour, size and count in every \
frame: no extra copy, no object swapped for another, nothing growing or shrinking, no person; \
(5) only severe visual defects count against realism.

Score: 5 = right outcome, clean process, no visible defect. 4 = right outcome and process, minor \
cosmetic flaws only. 3 = right ending but one clear defect on the way, or a slightly-off ending. \
2 = wrong outcome or broken process. 1 = unusable.

The stills are samples about a sixth of a second apart: an object that is somewhere else in the \
next still simply moved; motion blur, soft shadows and compression noise are normal. Report a \
defect only when you can name the still that shows it and say exactly what is in that still. \
Cite times from the frame labels."""
ASK = """\
Return JSON: walkthrough (what happens from first to last frame, by time, under 150 words); \
issues (every defect, each with type, t and detail; start cosmetic ones with "minor:"); score \
(1 to 5 by the table); summary (two or three sentences); revised_prompt (leave empty)."""


def brief_for(item: str) -> str:
    """What the re-staged video of ``item`` must show, with its sample's and its check's numbers."""
    family = item.split("/")[0]
    folder = restage.item_dir(item)
    report = json.loads((folder / "design" / "composite.json").read_text())
    check = check_of(folder, numbers(folder)[-1])
    if family == "O-2":
        values = {"left": report["shown_left_rgb"], "right": report["shown_right_rgb"],
                  "mix": report["shown_merged_rgb"], "merged": check["merged_rgb"]["both"],
                  "de": check["pool_de_p95"]}  # fmt: skip
    elif family == "O-39":
        values = {"miss": check["miss_px_p95"]}
    elif family == "O-33":
        values = {"count": report["count"], "apart": check["closest_two_s"],
                  "where": "on a Christmas tree" if report["scene"] == "tree"
                  else "on a string along a balcony railing"}  # fmt: skip
    else:
        values = {"count": len(report["objects"]), "angle": abs(report["angle"]),
                  "way": "counter-clockwise" if report["angle"] > 0 else "clockwise",
                  "error": max(abs(p["angle_error_end"]) for p in check["parts"]) + 2}  # fmt: skip
    return (BRIEF[family] + MEASURED[family]).format(**values)


def track_image(folder: Path, number: int) -> np.ndarray:
    """The first frame of an O-39 attempt with the tracked car positions drawn on it."""
    capture = cv2.VideoCapture(str(folder / "attempts" / f"a{number}.mp4"))
    _, frame = capture.read()
    check = check_of(folder, number)
    points = np.array([p for p in check["track"] if p], np.int32)
    cv2.polylines(frame, [points.reshape(-1, 1, 2)], False, (0, 255, 255), 2, cv2.LINE_AA)
    for x, y in points[::12]:
        cv2.circle(frame, (int(x), int(y)), 3, (0, 0, 255), -1, cv2.LINE_AA)
    return frame


def check_of(folder: Path, number: int) -> dict:
    """The check of the draw an attempt was installed from, as it stands now."""
    record = json.loads((folder / "attempts" / f"a{number}.json").read_text())
    return json.loads((folder / "draws" / f"draw{record['draw']}.check.json").read_text())


def numbers(folder: Path) -> list[int]:
    """Attempt numbers already installed."""
    return sorted(int(p.stem[1:]) for p in (folder / "attempts").glob("a*.mp4"))


def install(item: str, draw: int) -> int:
    """Copy a checked draw into ``attempts/`` as the next attempt; returns its number."""
    folder = restage.item_dir(item)
    family = item.split("/")[0]
    check = json.loads((folder / "draws" / f"draw{draw}.check.json").read_text())
    if not check[KEPT[family]]:
        raise RuntimeError(f"{item} draw {draw} did not pass its check")
    record = json.loads((folder / "draws" / f"draw{draw}.json").read_text())
    (folder / "attempts").mkdir(exist_ok=True)
    number = max(numbers(folder), default=0) + 1
    target = folder / "attempts" / f"a{number}.mp4"
    source = folder / "draws" / f"draw{draw}.mp4"
    restored = None
    if family == "O-33":
        # Omni may redraw the digits (an 18 became a 19) and lights a bulb a few frames off the
        # composite's moment, so the composite's own digits go back in, and each frame shows
        # the number of bulbs the video itself has lit by then
        report = json.loads((folder / "design" / "composite.json").read_text())
        lit = sorted(b["lit_at_s"] for b in check["per_bulb"])
        first_with = {n: report["shown"].index(n) for n in range(report["count"] + 1)}
        pick = [
            first_with[sum(t <= k / restage.FPS for t in lit)] for k in range(len(report["shown"]))
        ]
        restage.restored(source, folder / "design" / "composite.mp4", report["screen"], target,
                         pick=pick)  # fmt: skip
        restored = "display, timed by the video's own bulbs"
    else:
        shutil.copyfile(source, target)
    installed = {
        "item": item, "attempt": number, "kind": record["kind"], "text": record["text"],
        "started": record["started"], "status": "ok", "key": record["key"],
        "interaction_id": record["interaction_id"], "elapsed_s": record["elapsed_s"],
        "history": [], "derived_from": "design/composite.mp4", "draw": draw,
        "restored_from_composite": restored, "check": check,
    }  # fmt: skip
    (folder / "attempts" / f"a{number}.json").write_text(json.dumps(installed, indent=1))
    return number


def review(item: str, pool: judge.Pool) -> dict:
    """Gemini's verdict on the latest attempt of ``item``."""
    folder = restage.item_dir(item)
    number = numbers(folder)[-1]
    parts = [judge.text(RUBRIC.format(brief=brief_for(item))),
             judge.text("The planned first frame:"),
             judge.photo(folder / "design" / "first.png"),
             judge.text("The video under review:")]  # fmt: skip
    if item.startswith("O-39"):
        parts += [judge.text("TRACK (the car's position in every frame, yellow, a red dot every "
                             "half second):"),
                  judge.still(track_image(folder, number), 1024)]  # fmt: skip
    parts += judge.labelled(judge.sample(folder / "attempts" / f"a{number}.mp4"), "video",
                            judge.FRAME_PX)  # fmt: skip
    parts.append(judge.text(ASK))
    answer = pool.ask(parts, judge.VERDICT_SCHEMA)
    verdict = {**answer, "approve": bool(answer["score"] >= 4), "reviewer": judge.REVIEWER,
               "confirmed": False, "item": item, "attempt": number}  # fmt: skip
    (folder / "review").mkdir(exist_ok=True)
    (folder / "review" / f"a{number}.verdict.json").write_text(json.dumps(verdict, indent=1))
    return verdict


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("install").add_argument("picks", nargs="+", help="F/S:draw")
    commands.add_parser("review").add_argument("items", nargs="+")
    args = parser.parse_args()
    if args.command == "install":
        for pick in args.picks:
            item, draw = pick.split(":")
            print(item, "draw", draw, "-> attempt", install(item, int(draw)))
        return
    pool = judge.Pool()
    with ThreadPoolExecutor(6) as workers:
        for verdict in workers.map(lambda item: review(item, pool), args.items):
            print(
                verdict["item"],
                f"a{verdict['attempt']}",
                "score",
                verdict["score"],
                "|",
                verdict["summary"][:260],
            )
            for issue in verdict["issues"]:
                print("     -", issue["type"], issue["t"], issue["detail"][:200])


if __name__ == "__main__":
    main()
