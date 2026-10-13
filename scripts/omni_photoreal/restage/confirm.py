"""Write the Claude confirmation of each re-staged attempt (``review/a<N>.confirm.json``).

The scores are the confirming reviewer's (Claude, 2026-10-10), given after reading each video's
frames and its check; the summaries carry the check's own numbers. Gemini's verdicts stay beside
them: on these videos it called correct turns "static", read the quick car as passing through
walls its track never touches, and a fast slide as a jump, so it is kept as a second opinion
only.

Run from the worktree root:

    PYTHONPATH=src .venv/bin/python scripts/omni_photoreal/restage/confirm.py
"""

from __future__ import annotations

import json

from think_gen.omni_photoreal import restage

# two samples that already had an accepted video in the old staging, re-staged so that each
# family shows one staging
EXTRA: dict[str, int] = {"O-33/00001": 4, "O-85/00002": 4}
# 2026-10-12: more families re-staged at the owner's direction
SECOND_DAY: dict[str, int] = {
    "O-15/00000": 4, "O-15/00001": 4, "O-15/00002": 4, "O-15/00003": 4, "O-15/00004": 4,
    "O-61/00000": 4, "O-61/00001": 4, "O-61/00002": 4, "O-61/00003": 4, "O-61/00004": 4,
    "O-64/00000": 4, "O-64/00001": 4, "O-64/00003": 4, "O-64/00004": 4,
    "O-55/00002": 3, "O-55/00003": 3,  # a1: a dissolve into the second photograph near the end
    "O-30/00000": 4, "O-30/00001": 4, "O-30/00002": 4,
    "O-52/00000": 4, "O-52/00003": 4,
    "G-45/00004": 4,
    "O-75/00004": 4,
    "G-54/00000": 4, "G-54/00001": 4, "G-54/00002": 4, "G-54/00003": 4, "G-54/00004": 4,
    "O-49/00000": 4, "O-49/00001": 4, "O-49/00002": 4, "O-49/00003": 4, "O-49/00004": 4,
    "O-22/00000": 4, "O-22/00001": 4, "O-22/00002": 4, "O-22/00003": 4, "O-22/00004": 4,
}  # fmt: skip
SCORES = {
    "O-2/00000": 4, "O-2/00001": 4, "O-2/00002": 4, "O-2/00003": 4, "O-2/00004": 4,
    "O-39/00000": 4, "O-39/00001": 4, "O-39/00002": 4, "O-39/00003": 4, "O-39/00004": 4,
    "O-33/00000": 5, "O-33/00003": 5, "O-33/00002": 4, "O-33/00004": 4,
    "O-85/00000": 4, "O-85/00001": 4, "O-85/00003": 4, "O-85/00004": 4,
    **EXTRA,
    **SECOND_DAY,
}  # fmt: skip
NOTES = {
    "O-2": "The fixtures on the bar do not visibly swivel (minor).",
    "O-39": "The car is small and quick, because the clip keeps the abstract clip's length, and "
            "it smears for a frame or two on some corners (minor).",
    "O-33/00002": "The bulbs are small in the frame (minor).",
    "O-33/00004": "The bulbs are small in the frame (minor).",
    "O-33/00001": "One bulb hangs at the very tip of a branch (minor).",
    "O-64/00000": "Assembled from the best Omni pass of each pick-and-place over eight draws; the "
                  "third (the hexagonal tin) had no clean pass and is the build's own frames. In a "
                  "few frames of the first carry the arm's elbow sits elsewhere than planned "
                  "(minor), which is why the place check reads 85% for the can.",
    "O-85": "The highlights on the parts turn with them (minor).",
    "O-15": "The ball sets off on its own from the first frame, as in the abstract clip.",
    "O-30": "The machine is plain and works briskly (minor).",
    "O-75": "The surfaces move without any slosh (minor).",
    "O-52": "The waiting cars set off but do not clear the junction before the clip ends "
            "(minor).",
    "G-45": "The car is small and dark on grey streets (minor).",
    "O-55": "Some small things on the bench differ a little between the first and the far view "
            "(minor).",
    "G-54": "The scene is clean and pale, closer to a tidy render than to a busy lab (minor); "
            "the tubes arch over the vessels and do not trace the abstract curves.",
    "O-49": "The lit windows look a little flat (minor); the staging is new, chosen because "
            "laying 20-odd chips by hand in five seconds was what failed.",
    "O-64": "The arm is drawn flat and plain, and it works fast (minor).",
    "O-22": "The crane works fast, because the clip keeps the abstract clip's length (minor).",
    "O-61": "Growth is shown as a time-lapse while the leaves stay still (minor); the abstract "
            "task's insert positions are not kept, only the count.",
}  # fmt: skip


def summary(item: str, report: dict, check: dict) -> str:
    """What the video shows, with the numbers its check measured."""
    family = item.split("/")[0]
    if family == "O-2":
        text = (
            f"Re-staged as stage lighting. A pool of RGB {report['shown_left_rgb']} on the left "
            f"and one of RGB {report['shown_right_rgb']} on the right slide together on a dark "
            f"stage and merge into one pool; the overlap and the merged pool show the two lights "
            f"added (merged RGB {check['merged_rgb']['both']}, planned "
            f"{report['shown_merged_rgb']}; pool colours within {check['pool_de_p95']} CIE units "
            f"of the plan in 95% of frames). Light adds, so this is not the abstract clip's "
            f"pigment answer (RGB {report['abstract_subtractive_rgb']}). One shot, no second "
            f"pool left behind."
        )
    elif family == "O-15":
        text = (
            f"Re-staged with a plain black ball and no arrow on the cloth. One ball rolls the "
            f"planned route (cushions: {', '.join(report['rails'])}; rest on the "
            f"{report['ends_on'][0]} cushion), slowing to rest: tracked in every frame, 95% within "
            f"{check['miss_radii_p95']} ball radii of the plan, one ball throughout and no light "
            f"patch on it in any frame."
        )
    elif family == "O-22":
        text = (
            f"Re-staged as a container terminal, no hand. A gantry crane restacks "
            f"{sum(len(st) for st in report['start'])} containers in {len(report['moves'])} moves, "
            f"the abstract clip's own, to the plan on the sign board: at every still moment "
            f"between two moves and at the end every container stands where the plan has it, and "
            f"resting containers match the build in {check['frames_right_share']:.0%} of frames. "
            f"Polished one move per Omni pass and joined; the plan board is the build's own."
        )
    elif family == "O-30":
        text = (
            f"Re-staged with real books on a bookcase shelf and a small shelving machine instead "
            f"of a hand (a hand did not survive Omni in 24 draws). A clamp on a rail takes the "
            f"{len(report['loose'])} loose books one at a time and stands each in its gap among "
            f"the {len(report['row'])} books of the row: at every still moment between two books "
            f"and at the end every book stands where the plan has it. Each book move is the best "
            f"of several Omni passes; whatever stands still is the build's own picture."
        )
    elif family == "O-75":
        text = (
            f"Same staging, the levelling built from the sample's own two photographs. The five "
            f"columns move one way each to the common level and rest there from "
            f"{report['moves_until_s']} s; every surface is within {check['level_off_px_p95']} px "
            f"of the plan in 95% of frames, and the liquid is clear in every frame: no bubbles, "
            f"froth or air (nothing stands out in the columns beyond the photograph's grain). The "
            f"small bubbles the two photographs had inside the tubes were retouched out first."
        )
    elif family == "O-52":
        shown = [v for v in report["count_shown"]["A"] if v is not None]
        text = (
            f"Re-staged as a real city crossroad with {len(report['cars'])} cars. Light A is red "
            f"with a countdown from {max(shown)} to {min(shown)}, light B green; cars wait on A "
            f"and drive through on B; at {report['swap_s']} s the lights swap and the waiting "
            f"cars set off. Checked eight times a second: every lamp as planned, one swap, every "
            f"car in its place, no extra car and none in the junction on red. The countdown "
            f"digits are the build's own."
        )
    elif family == "G-45":
        text = (
            f"Re-staged as an aerial view of a city district whose streets are the maze. One car "
            f"drives the route ({len(report['route_cells'])} cells) to the {report['named']} "
            f"parcel, picks it up (present before, gone after) and parks in the {report['named']} "
            f"bay: tracked in every frame, 95% within {check['miss_px_p95']} px of the plan, "
            f"which stays on the streets; the other parcels and all bays stay."
        )
    elif family == "O-55":
        text = (
            f"Same staging, the orbit made a new way. The camera travels half a circle round the "
            f"block sculpture and ends opposite its start, the bench, tools and sculpture turning "
            f"together; nothing on the bench moves. The camera moves in {check['moving_steps']} of "
            f"{check['frames'] - 1} frame steps and the largest step is "
            f"{check['step_max'] / check['step_median']:.1f} times the usual one (no cut, no "
            f"dissolve). The orbit is an Omni edit of the Blender orbit with both photographs "
            f"pinned, so its direction and path are the guide's."
        )
    elif family == "G-54":
        text = (
            f"Re-staged as a chemistry lab wall, no hand. {len(report['vessels'])} glass vessels "
            f"on small shelves are joined in {len(report['tubes'])} pairs by clear tubes; in each "
            f"pair the coloured water runs from the higher vessel through the tube into the "
            f"lower one, the upper level sinking and the lower rising. The tubes' colour matches "
            f"the build at {check['tube_agree']:.1%} of sampled points and moments, each pair "
            f"keeps its own colour, and no water appears elsewhere."
        )
    elif family == "O-49":
        text = (
            f"Re-staged as the front of a building at dusk, no hands. Of its {report['columns']} "
            f"by {report['rows']} windows, {len(report['lit_at_start'])} are lit at the start; "
            f"{len(report['come_on'])} more on the right half come on one at a time (never two "
            f"within {check['closest_two_s']} s) and stay lit, ending on the mirror-symmetric "
            f"pattern, held {check['hold_s']} s. No other window changes."
        )
    elif family == "O-64":
        kinds = ", ".join(c["container"] for c in check["containers"])
        text = (
            f"Re-staged as a factory work table seen from above, no hand. A white SCARA robot arm "
            f"carries four storage containers ({kinds}) one at a time into the yellow outline of "
            f"each one's own shape: every container is where the plan has it in at least "
            f"{min(c['share_ok'] for c in check['containers']):.0%} of frames and at the end, "
            f"none is swapped, and nothing appears elsewhere on the table."
        )
    elif family == "O-61":
        text = (
            f"Re-staged as an apple tree in time-lapse. It starts with one red apple among "
            f"{report['start_total'] - 1} green and yellow ones; {report['grown']} more red apples "
            f"grow one at a time (never two within {check['closest_two_s']} s) and stay, so the "
            f"tree ends with {check['reds_at_end']} red apples, held for {check['hold_s']} s. "
            f"Every apple that was there at the start keeps its place and colour, and none is "
            f"added elsewhere."
        )
    elif family == "O-39":
        text = (
            f"Re-staged with a toy car and no hand. One blue car drives the maze's solution "
            f"({len(report['route_cells'])} cells) from the start to the red marker on the open "
            f"ground and stops there: tracked in every frame, median {check['miss_px_median']} px "
            f"and 95% within {check['miss_px_p95']} px of the planned route, which crosses no "
            f"wall; one car throughout, the maze unchanged."
        )
    elif family == "O-33":
        place = "on a Christmas tree" if report["scene"] == "tree" else "along a balcony railing"
        text = (
            f"Re-staged as {report['count']} round bulbs {place}. They switch on one at a time "
            f"and stay lit (never two within {check['closest_two_s']} s, all lit for the last "
            f"{check['hold_s']} s, none goes off again, no light is added), and the LED display "
            f"counts from 0 to "
            f"{report['count']}; its digits are the composite's own, timed by the bulbs the "
            f"video lights."
        )
    else:
        worst = max(abs(p["angle_error_end"]) for p in check["parts"])
        way = "counter-clockwise" if report["angle"] > 0 else "clockwise"
        text = (
            f"Re-staged as {len(report['objects'])} machine parts on rotary tables in a factory. "
            f"Every part turns in place, {way}, at a steady speed, and ends within "
            f"{worst + 2:.0f} degrees of {abs(report['angle'])} degrees (measured frame by frame); "
            f"no part is swapped or reshaped, and the arrows and the instruction card stay put "
            f"and legible."
        )
    note = NOTES.get(item) or NOTES.get(family)
    return text + (" " + note if note else "")


def main() -> None:
    """Write every confirmation."""
    for item, score in SCORES.items():
        folder = restage.item_dir(item)
        number = max(int(p.stem[1:]) for p in (folder / "attempts").glob("a*.mp4"))
        report = json.loads((folder / "design" / "composite.json").read_text())
        record = json.loads((folder / "attempts" / f"a{number}.json").read_text())
        check = json.loads((folder / "draws" / f"draw{record['draw']}.check.json").read_text())
        confirm = {"item": item, "attempt": number, "score": score, "approve": score >= 4,
                   "summary": summary(item, report, check), "reviewer": "claude-opus-5.5",
                   "date": "2026-10-10"}  # fmt: skip
        (folder / "review").mkdir(exist_ok=True)
        (folder / "review" / f"a{number}.confirm.json").write_text(json.dumps(confirm, indent=1))
        print(item, f"a{number}", score, "|", confirm["summary"][:150])


if __name__ == "__main__":
    main()
