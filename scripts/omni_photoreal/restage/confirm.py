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
SCORES = {
    "O-2/00000": 4, "O-2/00001": 4, "O-2/00002": 4, "O-2/00003": 4, "O-2/00004": 4,
    "O-39/00000": 4, "O-39/00001": 4, "O-39/00002": 4, "O-39/00003": 4, "O-39/00004": 4,
    "O-33/00000": 5, "O-33/00003": 5, "O-33/00002": 4, "O-33/00004": 4,
    "O-85/00000": 4, "O-85/00001": 4, "O-85/00003": 4, "O-85/00004": 4,
    **EXTRA,
}  # fmt: skip
NOTES = {
    "O-2": "The fixtures on the bar do not visibly swivel (minor).",
    "O-39": "The car is small and quick, because the clip keeps the abstract clip's length, and "
            "it smears for a frame or two on some corners (minor).",
    "O-33/00002": "The bulbs are small in the frame (minor).",
    "O-33/00004": "The bulbs are small in the frame (minor).",
    "O-33/00001": "One bulb hangs at the very tip of a branch (minor).",
    "O-85": "The highlights on the parts turn with them (minor).",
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
        (folder / "review" / f"a{number}.confirm.json").write_text(json.dumps(confirm, indent=1))
        print(item, f"a{number}", score, "|", confirm["summary"][:150])


if __name__ == "__main__":
    main()
