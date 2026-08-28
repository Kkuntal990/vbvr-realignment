#!/usr/bin/env python3
"""Run the CCNF+ control battery and refuse to proceed unless it reads 100 % correct.

Per prepared item (``outputs/natural-alt/input/<fam>/``):

Positive controls
* ``plate_repeated``  -- the fitted plate 81x: G1/G2/G2b/G2c must PASS and G3 must FAIL
  (nothing happens).
* ``abstract_gt``     -- the abstract twin through G3 only (warped + flat palette): PASS.
* ``natural_positive``-- Task A's fitted clip or ``ccnf_make_natural_controls`` composite:
  every gate PASS (ACCEPT).
* ``shadow_sweep``    -- luminance-only sweep in the key-light lobe of the natural positive:
  G2 and G2c PASS, verdict ACCEPT (the shadow-legitimacy control).

Negative controls (corruptions of the natural positive; each must be caught by the gate it
was built for and the verdict must be REJECT): ``shifted_endpoint`` (G3), ``time_reversed``
(G3), ``bg_drift`` (G2b), ``bg_recolour`` (G2), ``intruder`` (G2c), ``missing_object``
(G3, or G2 when the erased object lies outside the tube).

Diagnostics (reported beside the battery, never counted in it, so the per-item control count
stays 10): ``occluder_parked`` -- the occluder stops at each of several descent fractions and
holds, which is the warehouse_door failure mode and the case where a dark plate's frame-0
static-dark subtraction could let a resting occluder read as 'exited'.  G3 must FAIL in every
arm, and ``earliest_exit_true_fraction`` says how early the plate lets 'exited' fire.

Writes ``outputs/analysis/natural_alt_controls.json`` with expected vs observed per control
and exits non-zero unless every control is correct (docs/natural-route-alt.md section 4.3:
thresholds are frozen only once this is true).

Example:
    python scripts/natural_alt/ccnf_controls.py --input-root outputs/natural-alt/input \\
        --report outputs/analysis/natural_alt_controls.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_corruptions import CORRUPTIONS, TARGET_GATE, corrupt, corruption_context  # noqa: E402
from ccnf_make_natural_controls import NUM_FRAMES, build_positive, write_clip  # noqa: E402
from gate_ccnf import (  # noqa: E402
    ACCEPT,
    FAIL,
    FROZEN_THRESHOLDS,
    PASS,
    REJECT,
    GateResult,
    ItemInputs,
    gate_candidate,
    load_inputs,
    read_video,
)

logger = logging.getLogger(__name__)

NEGATIVE_KINDS = tuple(k for k in CORRUPTIONS if k != "shadow_sweep")
ROOT = Path(__file__).resolve().parents[2]
NOT_TESTABLE = "NOT_TESTABLE"

# Diagnostic (NOT part of the frozen battery, so the per-item control count stays 10):
# fractions of the natural positive at which the occluder is parked and held.  The sweep is
# what makes the reading quantitative -- the shallowest park whose ``door_exited`` reads True
# is how early a resting occluder can be mistaken for one that left.
PARKED_DESCENT_FRACTIONS = (0.60, 0.75, 0.85, 0.92)


def _git_sha(explicit: str | None = None) -> str | None:
    """Freeze SHA: explicit arg > ``git rev-parse`` > the staged tree's marker file.

    On the cluster the staged source has no ``.git`` and the image has no git binary, so
    ``stage_natural_alt.sh`` leaves ``SOURCE_COMMIT`` (and ``COMMIT``) next to the tree.
    """
    if explicit:
        return explicit
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    for name in ("SOURCE_COMMIT", "COMMIT"):
        marker = ROOT / name
        if marker.is_file() and marker.read_text().strip():
            return marker.read_text().strip().splitlines()[0]
    return None


def evaluate(expected: dict[str, Any], result: GateResult) -> tuple[bool, list[str]]:
    """Compare a gate result against a control's expectation.

    ``expected`` keys: ``verdict`` (exact), ``gates`` (name -> status, exact) and
    ``any_fail`` (at least one of these gates must be FAIL).
    """
    statuses = result.statuses()
    problems: list[str] = []
    if expected.get("verdict") and result.verdict != expected["verdict"]:
        problems.append(f"verdict {result.verdict} != {expected['verdict']}")
    for gate, status in expected.get("gates", {}).items():
        if statuses.get(gate) != status:
            problems.append(f"{gate} {statuses.get(gate)} != {status}")
    any_fail = expected.get("any_fail")
    if any_fail and not any(statuses.get(g) == FAIL for g in any_fail):
        problems.append(f"none of {any_fail} failed ({ {g: statuses.get(g) for g in any_fail} })")
    return not problems, problems


def _record(
    name: str,
    clip: Path,
    expected: dict[str, Any],
    result: GateResult,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    correct, problems = evaluate(expected, result)
    report_path = clip.with_name(clip.stem + ".gate_ccnf.json")
    report_path.write_text(json.dumps(result.to_dict(), indent=2))
    entry = {
        "control": name,
        "clip": str(clip),
        "expected": expected,
        "observed": {
            "verdict": result.verdict,
            "gate_statuses": result.statuses(),
            "reasons": {g.name: g.reason for g in result.gates if g.reason},
        },
        "correct": correct,
        "problems": problems,
        "report": str(report_path),
    }
    if extra:
        entry["build"] = extra
    logger.info(
        "  %-18s %-7s %s %s",
        name,
        "ok" if correct else "WRONG",
        result.verdict,
        "; ".join(problems),
    )
    return entry


def occluder_parked_probe(
    input_dir: Path, inputs: ItemInputs, positive_frames: np.ndarray
) -> dict[str, Any] | None:
    """Diagnostic: park the occluder at each of ``PARKED_DESCENT_FRACTIONS`` -- G3 must FAIL.

    ``readout_g21`` builds its door mask by subtracting every frame-0 pixel that already sat
    inside the occluder's colour window, so on a dark plate an occluder resting over dark
    background can erase itself from its own mask and read as 'exited'.  That is exactly the
    warehouse_door failure the restage is answering (the door crept a few pixels and was
    still 42 % in frame), so it deserves a number rather than a caveat.  Each arm replays the
    natural positive up to one park fraction and then holds that frame; the occluder is still
    physically on screen in all of them, so ``door_exited`` must read False and G3 must FAIL.

    ``earliest_exit_true_fraction`` is the headline: the shallowest park a plate lets pass as
    'exited'.  A plate with no dark-on-dark ambiguity holds out to the last swept fraction.

    Returns ``None`` for items with no occluder.  Reported alongside the battery, never inside
    it -- the frozen battery keeps its 10 controls per item.
    """
    if not any(o.get("role") == "occluder" for o in inputs.objects):
        return None
    n = len(positive_frames)
    diag_dir = Path(input_dir) / "controls" / "diagnostics"
    arms: list[dict[str, Any]] = []
    for fraction in PARKED_DESCENT_FRACTIONS:
        hold = max(1, min(n - 1, int(round(fraction * (n - 1)))))
        frames = list(positive_frames[: hold + 1]) + [positive_frames[hold]] * (n - hold - 1)
        clip = diag_dir / f"occluder_parked_{int(round(fraction * 100))}.mp4"
        write_clip(frames, clip)
        result = gate_candidate(clip, input_dir)
        g3 = result.gate("G3")
        measurements = g3.measurements if g3 else {}
        area0 = measurements.get("door_initial_area_px") or 0
        final = measurements.get("door_final_area_px") or 0
        arms.append(
            {
                "descent_fraction": fraction,
                "held_from_frame": hold,
                "clip": str(clip),
                "verdict": result.verdict,
                "gate_statuses": result.statuses(),
                "g3_status": g3.status if g3 else None,
                "g3_reason": g3.reason if g3 else "",
                "door_initial_area_px": area0,
                "door_final_area_px": final,
                "door_final_area_frac": round(final / area0, 4) if area0 else None,
                "door_exited": measurements.get("door_exited"),
                "caught": bool(g3 and g3.status == FAIL),
            }
        )
    exit_true = [a["descent_fraction"] for a in arms if a["door_exited"]]
    entry = {
        "diagnostic": "occluder_parked",
        "expected": {"G3": FAIL, "verdict": REJECT, "door_exited": False},
        "arms": arms,
        "earliest_exit_true_fraction": min(exit_true) if exit_true else None,
        "caught": all(a["caught"] for a in arms),
    }
    logger.info(
        "  %-18s %-7s exit_true_from=%s  final_frac=%s",
        "occluder_parked*",
        "ok" if entry["caught"] else "BLIND",
        entry["earliest_exit_true_fraction"],
        [a["door_final_area_frac"] for a in arms],
    )
    return entry


def battery_for_item(
    input_dir: Path, n_frames: int = NUM_FRAMES, rebuild: bool = False
) -> dict[str, Any]:
    """Run every positive and negative control for one prepared item."""
    input_dir = Path(input_dir)
    inputs = load_inputs(input_dir)
    controls_dir = input_dir / "controls"
    corr_dir = controls_dir / "corruptions"
    corr_dir.mkdir(parents=True, exist_ok=True)
    logger.info("%s (%s)", inputs.family, input_dir)
    entries: list[dict[str, Any]] = []

    # Positive 1: the plate repeated -- nothing moves, nothing may be accepted.
    plate_clip = controls_dir / "plate_repeated.mp4"
    if rebuild or not plate_clip.exists():
        write_clip([inputs.plate] * n_frames, plate_clip)
    result = gate_candidate(plate_clip, input_dir)
    entries.append(
        _record(
            "plate_repeated",
            plate_clip,
            {
                "gates": {"G1": PASS, "G2": PASS, "G2b": PASS, "G2c": PASS, "G3": FAIL},
                "verdict": REJECT,
            },
            result,
        )
    )

    # Positive 2: the abstract twin through the family readout only.
    abstract_clip = controls_dir / "abstract_gt.mp4"
    if not abstract_clip.exists():
        abstract_clip = input_dir / "abstract" / "ground_truth.mp4"
    if abstract_clip.exists():
        result = gate_candidate(abstract_clip, input_dir, gates=["G3"], abstract=True)
        entries.append(
            _record(
                "abstract_gt", abstract_clip, {"gates": {"G3": PASS}, "verdict": ACCEPT}, result
            )
        )
    else:
        entries.append(
            {
                "control": "abstract_gt",
                "clip": None,
                "expected": {"gates": {"G3": PASS}},
                "observed": None,
                "correct": False,
                "problems": ["abstract twin clip missing"],
            }
        )

    # Positive 3: the natural positive control (Task A's fitted clip or our composite).
    positive, build_meta = build_positive(input_dir, n_frames, force=rebuild)
    result = gate_candidate(positive, input_dir)
    entries.append(_record("natural_positive", positive, {"verdict": ACCEPT}, result, build_meta))
    positive_frames = read_video(positive)
    ctx = corruption_context(input_dir)

    # Positive 4: shadow legitimacy.
    frames, meta = corrupt(positive_frames, "shadow_sweep", ctx)
    clip = corr_dir / "shadow_sweep.mp4"
    write_clip(list(frames), clip)
    result = gate_candidate(clip, input_dir)
    entries.append(
        _record(
            "shadow_sweep",
            clip,
            {"gates": {"G2": PASS, "G2c": PASS}, "verdict": ACCEPT},
            result,
            meta,
        )
    )

    # Negatives.
    for kind in NEGATIVE_KINDS:
        frames, meta = corrupt(positive_frames, kind, ctx)
        clip = corr_dir / f"{kind}.mp4"
        write_clip(list(frames), clip)
        (corr_dir / f"{kind}.json").write_text(json.dumps(meta, indent=2))
        gates = meta.get("expected_failing_gates") or [TARGET_GATE[kind]]
        result = gate_candidate(clip, input_dir)
        entry = _record(kind, clip, {"any_fail": gates, "verdict": REJECT}, result, meta)
        if meta.get("not_testable"):
            # The corruption could not be placed where its gate looks (e.g. G-21's declared
            # tube+lobe covers 96 % of the frame, leaving no strip an intruder disc fits in).
            # A REJECT here would be evidence of nothing, so the control is recorded as
            # NOT_TESTABLE for the family rather than 'correct'.
            entry["correct"] = None
            entry["status"] = NOT_TESTABLE
            entry["problems"] = [str(meta.get("not_testable_reason", "corruption not placeable"))]
            logger.warning("  %-18s NOT_TESTABLE %s", kind, entry["problems"][0])
        entries.append(entry)

    diagnostics = [
        e for e in (occluder_parked_probe(input_dir, inputs, positive_frames),) if e is not None
    ]

    testable = [e for e in entries if e["correct"] is not None]
    n_correct = sum(1 for e in testable if e["correct"])
    return {
        "family": inputs.family,
        "variant": inputs.variant,
        "input_dir": str(input_dir),
        "natural_positive": str(positive),
        "background_outside_fraction": float(ctx.tube.info.get("outside_all_fraction", 0.0)),
        "background_outside_tube_fraction": float(ctx.tube.info.get("outside_tube_fraction", 0.0)),
        "controls": entries,
        "diagnostics": diagnostics,
        "n_controls": len(testable),
        "n_not_testable": len(entries) - len(testable),
        "not_testable": [e["control"] for e in entries if e["correct"] is None],
        "n_correct": n_correct,
        "all_correct": n_correct == len(testable),
    }


def run_battery(
    input_root: Path,
    families: list[str] | None,
    n_frames: int = NUM_FRAMES,
    rebuild: bool = False,
    source_commit: str | None = None,
) -> dict[str, Any]:
    """Run the battery over every prepared item under ``input_root``."""
    dirs = sorted(p for p in Path(input_root).iterdir() if (p / "layout.json").exists())
    if families:
        dirs = [d for d in dirs if d.name in families]
    items = {d.name: battery_for_item(d, n_frames, rebuild) for d in dirs}
    n_controls = sum(v["n_controls"] for v in items.values())
    n_correct = sum(v["n_correct"] for v in items.values())
    n_not_testable = sum(v["n_not_testable"] for v in items.values())
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(),
        "input_root": str(input_root),
        "git_sha": _git_sha(source_commit),
        "n_not_testable": n_not_testable,
        "not_testable": {f: v["not_testable"] for f, v in items.items() if v["not_testable"]},
        "diagnostics_blind": {
            f: [d["diagnostic"] for d in v.get("diagnostics", []) if not d["caught"]]
            for f, v in items.items()
            if any(not d["caught"] for d in v.get("diagnostics", []))
        },
        "frozen_thresholds": dict(FROZEN_THRESHOLDS),
        "frames_per_control": n_frames,
        "items": items,
        "n_items": len(items),
        "n_controls": n_controls,
        "n_correct": n_correct,
        "all_correct": bool(items) and n_correct == n_controls,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input-root", type=Path, default=Path("outputs/natural-alt/input"))
    parser.add_argument("--family", nargs="*", help="restrict to these families")
    parser.add_argument(
        "--report", type=Path, default=Path("outputs/analysis/natural_alt_controls.json")
    )
    parser.add_argument("--frames", type=int, default=NUM_FRAMES)
    parser.add_argument(
        "--rebuild", action="store_true", help="rebuild the natural positives and plate clips"
    )
    parser.add_argument(
        "--source-commit",
        default=None,
        help="freeze SHA to record (default: git rev-parse, else the SOURCE_COMMIT marker)",
    )
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    report = run_battery(
        args.input_root, args.family, args.frames, args.rebuild, args.source_commit
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    logger.info(
        "controls: %d/%d correct (%d not testable: %s) git_sha=%s -> %s",
        report["n_correct"],
        report["n_controls"],
        report["n_not_testable"],
        report["not_testable"] or "-",
        report["git_sha"],
        args.report,
    )
    if not report["all_correct"]:
        for family, item in report["items"].items():
            for entry in item["controls"]:
                if entry["correct"] is False:
                    logger.error(
                        "%s %s: %s", family, entry["control"], "; ".join(entry["problems"])
                    )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
