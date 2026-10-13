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

KEPT = {"O-2": "colours_kept", "O-39": "route_kept", "O-33": "count_kept", "O-85": "angles_kept",
        "O-15": "kept", "O-22": "stacks_kept", "O-61": "count_kept", "O-64": "places_kept",
        "O-30": "books_kept", "O-49": "pattern_kept", "G-54": "flow_kept", "O-55": "orbit_kept",
        "O-52": "lights_kept", "G-45": "route_kept", "O-75": "levels_kept"}  # fmt: skip
# Families whose installed video keeps only the moving part of the Omni draw (the hand and what
# it carries); everything that stands still is the composite's, in the draw's tone.
SETTLE = ("O-30",)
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
    "O-15": (
        "One plain black ball rolls on the green cloth of a billiard table without pockets: it "
        "sets off on its own from the first frame, rebounds off the cushions, slows and comes to "
        "rest against a cushion. There is no arrow and nothing else on the cloth. Only the "
        "motion is judged, and that the ball stays one plain black ball."
    ),
    "O-22": (
        "In a container terminal a gantry crane restacks {count} shipping containers so that "
        "they match the plan on the sign board: its trolley runs along the girder, lowers a "
        "spreader on cables, lifts the top container of a stack and sets it on another, {moves} "
        "moves in all. A container moves only while the spreader holds it. The crane works "
        "fast because the clip keeps the task's length; that is intended."
    ),
    "O-75": (
        "A laboratory rig: five glass tubes joined at the bottom by one pipe and filled with "
        "blue liquid, standing at different levels. The liquid runs through the pipe until all "
        "five stand at the same level, each surface moving one way only, and then rests. The "
        "liquid must stay clear: no bubbles, foam, air pockets or splashes anywhere."
    ),
    "O-52": (
        "A city crossroad seen from a high corner, with two traffic lights that are always "
        "opposite: light A (left pole) starts red with a countdown, light B (right pole) starts "
        "green. Cars wait at the red light while other cars drive through on green. The "
        "countdown runs down {counts}; when it runs out the two lights swap (A green, B red) and "
        "the waiting cars set off. No car enters the junction against a red light."
    ),
    "G-45": (
        "An aerial view straight down on a city district whose streets form a maze. One car "
        "drives through the streets on its own: first to the {colour} parcel, which it picks up "
        "(the parcel is gone when the car drives on), then to the parking bay outlined in "
        "{colour}, where it stops. It stays on the streets and never crosses a building. The "
        "car is small in the picture; that is intended."
    ),
    "O-55": (
        "A sculpture of glued wooden cubes stands on a workbench among tools. Nothing on the "
        "bench moves. The camera travels half a circle around the sculpture at a steady height "
        "and tilt and ends on the view from the opposite side, then holds. Check that it is a "
        "real orbit: the bench, the tools and the sculpture turn in the picture together, every "
        "frame is a real in-between view (no fade, blend or jump), and the sculpture and tools "
        "keep their shape and place on the bench."
    ),
    "G-54": (
        "A chemistry lab wall, seen straight on: {count} glass vessels (beakers, conical flasks, "
        "round flasks) on small shelves, joined in {pairs} pairs by clear tubes. In each pair "
        "the higher vessel holds coloured water, and the lower one a little of the same colour. "
        "The water runs through each tube from the higher vessel to the lower: the colour "
        "advances along the tube, the higher level sinks and the lower rises. Each pair keeps "
        "its own colour."
    ),
    "O-49": (
        "The front of a building at dusk, seen straight on, with a {columns} by {rows} grid of "
        "windows. Some windows are lit at the start. Then {count} more windows on the right half "
        "light up one at a time and stay lit, until the pattern of lit windows is the mirror "
        "image, left to right, about the building's vertical centre line. Nothing else changes."
    ),
    "O-30": (
        "One shelf of a bookcase, seen straight on. A row of {row_colour} books stands on "
        "it with {loose} one-book gaps, and {loose} loose {loose_colour} books stand at the right "
        "end. A small shelving machine (a carriage on a rail under the upper shelf, a rod and a "
        "clamp) takes the loose books one at a time by the head, carries each in front of the "
        "row and stands it in a gap, drawing the rod up between books. A carried book passes in "
        "front of the standing ones; that is intended. At the end the row is unbroken, with the "
        "{loose_colour} books in the gaps. Check hard for the faults these videos usually have: "
        "a book that vanishes or appears, a book that changes size, shape or colour or bends, a "
        "book left floating, or a person."
    ),
    "O-64": (
        "Seen from straight above, a factory work table. A white SCARA robot arm (two flat links "
        "on a round base) picks up four different storage containers one at a time and sets "
        "each down inside the yellow painted outline of its own shape. A container moves only "
        "while the gripper holds it. The arm is fast; that is intended."
    ),
    "O-61": (
        "An apple tree filmed as a time-lapse. At the start it carries one red apple and some "
        "green and yellow apples. Then {grown} more red apples grow on it, one at a time, each "
        "swelling from a small green bud and ripening to red, and stay. At the end there are "
        "exactly {count} red apples; the green and yellow apples never change."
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
    "O-15": (
        " Measured on this video: a tracker found one ball in every frame, within {miss} ball "
        "radii of the planned path in 95% of frames, and no light patch on it. The image "
        "labelled TRACK shows where the ball was in every frame, joined in time order: read the "
        "path from it, and use the stills for how the ball and the table look."
    ),
    "O-22": (
        " Measured on this video: every container is where the plan has it, in its own colour, "
        "in {share} of the sampled frames and at the end. Do not re-derive the moves from the "
        "stills; judge how the crane, the cables and the containers look and whether anything "
        "appears, vanishes or changes."
    ),
    "O-75": (
        " Measured on this video: each tube's surface is within {off} pixels of the planned "
        "level in 95% of frames, and nothing stands out inside the liquid columns beyond the "
        "photograph's own grain (no bubbles)."
    ),
    "O-52": (
        " Measured on this video, eight times a second: every lamp is lit or dark as planned, "
        "the swap happens once, every car is where the plan has it, no extra car appears and no "
        "car is in the junction on red. The countdown digits are the plan's own."
    ),
    "G-45": (
        " Measured on this video: a tracker found one car in every frame, within {miss} pixels "
        "of the planned route in 95% of frames; the parcel is there before the pick-up and gone "
        "after it, and the other parcels and all bays stay. The image labelled TRACK shows where "
        "the car was in every frame: read the path from it."
    ),
    "O-55": (
        " Measured on this video: the camera moves in {moving} of {frames} frame steps and no "
        "step is larger than {ratio} times the usual one (no cut)."
    ),
    "G-54": (
        " Measured on this video: along every tube the colour matches the planned one in "
        "{agree} of the sampled points and moments, the levels end where planned, and no "
        "coloured water appears anywhere else."
    ),
    "O-49": (
        " Measured on this video: all {count} windows come on, one at a time (never two within "
        "{apart} s), none goes off again, no other window lights, and the final pattern is the "
        "planned mirror-symmetric one. Do not re-count the windows; judge how it looks."
    ),
    "O-30": (
        " Measured on this video: at every still moment between two books and at the end, every "
        "book stands where the plan has it, and the standing row matches the plan in {row} of "
        "sampled frames. How the machine and the carried book look has NOT been measured: judge it."
    ),
    "O-64": (
        " Measured on this video: every container is where the plan has it in at least {share} "
        "of the sampled frames and at the end, each is the same container as in the first "
        "frame, and nothing container-sized appears elsewhere on the table."
    ),
    "O-61": (
        " Measured on this video: {count} red apples at the end, the new ones grown one at a "
        "time (never two within {apart} s), every apple that was there at the start still there "
        "in its own colour, and no apple added elsewhere."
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
    elif family == "O-15":
        values = {"miss": check["miss_radii_p95"]}
    elif family == "O-75":
        values = {"off": check["level_off_px_p95"]}
    elif family == "O-52":
        shown = report["count_shown"]["A"]
        values = {"counts": f"from {max(v for v in shown if v is not None)}"}
    elif family == "G-45":
        values = {"colour": report["named"],
                  "miss": check["miss_px_p95"]}  # fmt: skip
    elif family == "O-55":
        values = {"moving": check["moving_steps"], "frames": check["frames"] - 1,
                  "ratio": round(check["step_max"] / check["step_median"], 1)}  # fmt: skip
    elif family == "G-54":
        values = {"count": len(report["vessels"]), "pairs": len(report["tubes"]),
                  "agree": f"{check['tube_agree']:.1%}"}  # fmt: skip
    elif family == "O-49":
        values = {"columns": report["columns"], "rows": report["rows"],
                  "count": len(report["come_on"]), "apart": check["closest_two_s"]}  # fmt: skip
    elif family == "O-30":
        words = json.loads((folder / "design" / "generate.json").read_text())["prompt"]
        colours = (words.split("A row of ")[1].split(" books stands")[0],
                   words.split(" loose ")[1].split(" books stand")[0])  # fmt: skip
        values = {"loose": len(report["loose"]), "row_colour": colours[0],
                  "loose_colour": colours[1], "row": f"{check['row_right_share']:.0%}"}  # fmt: skip
    elif family == "O-64":
        values = {"share": f"{min(c['share_ok'] for c in check['containers']):.0%}"}
    elif family == "O-61":
        values = {"count": report["count"], "grown": report["grown"],
                  "apart": check["closest_two_s"]}  # fmt: skip
    elif family == "O-22":
        values = {"count": sum(len(s) for s in report["start"]), "moves": len(report["moves"]),
                  "share": f"{check['frames_right_share']:.0%}"}  # fmt: skip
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


def install(item: str, draw: int, why: str = "") -> int:
    """Copy a checked draw into ``attempts/`` as the next attempt; returns its number.

    A draw whose check did not pass is installed only with ``why``: the reason a person who
    looked at the frames gives for overruling the check; it is kept in the attempt's record.
    """
    folder = restage.item_dir(item)
    family = item.split("/")[0]
    check = json.loads((folder / "draws" / f"draw{draw}.check.json").read_text())
    if not check[KEPT[family]] and not why:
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
    elif family == "O-52":
        # Omni redraws the countdown digits (a 5 for a 3): both displays are the composite's own
        report = json.loads((folder / "design" / "composite.json").read_text())
        first = folder / "draws" / f"draw{draw}.display-a.mp4"
        composite = folder / "design" / "composite.mp4"
        restage.restored(source, composite, report["display"]["A"], first)
        restage.restored(first, composite, report["display"]["B"], target)
        first.unlink()
        restored = "both countdown displays"
    elif family in SETTLE:
        # what stands still in the composite is taken from the composite (restage.keep_still)
        composite = folder / "design" / "composite.mp4"
        check["settled"] = restage.keep_still(source, composite, target, hold=False)
        restored = "everything that is still in the composite"
    elif family == "O-22":
        # each part's Omni pass may redraw the plan board (bars, arrows): the composite's goes back
        report = json.loads((folder / "design" / "composite.json").read_text())
        x0, y0, x1, y1 = report["sign_box"]
        restage.restored(source, folder / "design" / "composite.mp4",
                         [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], target)  # fmt: skip
        restored = "plan board"
    else:
        shutil.copyfile(source, target)
    installed = {
        "item": item, "attempt": number, "kind": record["kind"], "text": record["text"],
        "started": record["started"], "status": "ok", "key": record["key"],
        "interaction_id": record["interaction_id"], "elapsed_s": record["elapsed_s"],
        "history": [], "derived_from": "design/composite.mp4", "draw": draw,
        "restored_from_composite": restored, "check": check, "check_overruled": why or None,
    }  # fmt: skip
    (folder / "attempts" / f"a{number}.json").write_text(json.dumps(installed, indent=1))
    return number


def review(item: str, pool: judge.Pool) -> dict:
    """Gemini's verdict on the latest attempt of ``item``."""
    folder = restage.item_dir(item)
    number = numbers(folder)[-1]
    first_photo = folder / "design" / "first.png"
    if not first_photo.exists():
        first_photo = folder / "design" / "natural_first.png"
    parts = [judge.text(RUBRIC.format(brief=brief_for(item))),
             judge.text("The planned first frame:"),
             judge.photo(first_photo),
             judge.text("The video under review:")]  # fmt: skip
    if item.startswith(("O-39", "O-15", "G-45")):
        parts += [judge.text("TRACK (the position in every frame, yellow, a red dot every "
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
    put = commands.add_parser("install")
    put.add_argument("picks", nargs="+", help="F/S:draw")
    put.add_argument("--why", default="", help="reason for installing a draw its check failed")
    commands.add_parser("review").add_argument("items", nargs="+")
    args = parser.parse_args()
    if args.command == "install":
        for pick in args.picks:
            item, draw = pick.split(":")
            print(item, "draw", draw, "-> attempt", install(item, int(draw), args.why))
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
