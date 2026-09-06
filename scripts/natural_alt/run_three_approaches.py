#!/usr/bin/env python3
"""Three approaches, one item set, one gate: A1 generative, A2 deterministic, A3 hybrid.

For every staging in ``variants50.json``:

* **Stage 1** -- VIPE-style element-wise plates with the hard object gate
  (``vipe_plate.build_plates``): ``plate_first`` / ``plate_bg`` / ``plate_final``.
* **A1  abstract-guided edit** -- Omni Flash edits the ABSTRACT clip into real footage,
  with ``plate_first`` as ``<IMAGE_REF_0>`` and a substitution-style, timed prompt.  The
  model owns the motion.  This is the owner's original recipe, and the arm that says
  whether a frontier editor can carry a flat diagram all the way to footage.
* **A2  deterministic composite** -- ``compose_deterministic``: plates plus the abstract
  clip's own masks and tracks.  We own the motion.  Exactly correct by construction;
  the control arm and the fallback.
* **A3  polish-and-enforce** -- Omni Flash is given A2's composite as the edit target and
  asked only to make it read as one continuous recording (contact shadows, motion blur,
  seam removal).  The smallest possible edit, so the highest expected preservation;
  the object gate then enforces it.

Every output passes through ``gate_objects`` (nothing extra, nothing missing, nothing
lingering, against the abstract state) and the result table is the deliverable.  A
side-by-side ``abstract | A1 | A2 | A3`` is written per staging for the owner.

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/run_three_approaches.py \\
        --variants scripts/natural_alt/variants50.json --abstract-root /tmp/abstract \\
        --out /tmp/three --pilot        # first variant of each family only
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import compose_deterministic  # noqa: E402
import enforce_objects  # noqa: E402
import gate_objects  # noqa: E402
import google_client  # noqa: E402
import vipe_plate  # noqa: E402

logger = logging.getLogger(__name__)

DURATION_S: dict[str, float] = {"G-12": 6.0, "O-15": 5.0, "O-17": 5.0, "O-18": 4.4, "O-39": 6.0}

# Per-family motion and final-state templates, filled with the variant's real names.
MOTION: dict[str, str] = {
    "G-12": (
        "[0.0-{t1:.1f}s] {agent} drives from {start} along the lanes, one cell at a time and only "
        "up, down, left or right, at a steady pace with smooth turns, and each of {rewards} "
        "vanishes the moment it reaches it. [{t1:.1f}-{T:.1f}s] it drives onto {goal} and stops. "
        "In the final frame, {agent} rests on {goal}, none of {rewards} remain, and {start} is "
        "exactly where it was."
    ),
    "O-15": (
        "[0.0-0.2s] {arrow} sets {ball} moving. [0.2-{t1:.1f}s] {ball} glides in straight lines at "
        "constant speed and rebounds off {walls} six times, leaving each wall at the angle it "
        "arrived. [{t1:.1f}-{T:.1f}s] after the sixth rebound it comes to rest against that wall. "
        "In the final frame, {ball} is at rest against the wall of the sixth rebound, exactly "
        "where the source's last frame has it, and {arrow} lies where it started."
    ),
    "O-17": (
        "[0.0-{t1:.1f}s] {disc_a} and {disc_b} slide toward each other along a straight line at "
        "the same steady speed, and where they overlap, {overlap} shows exactly the colour the "
        "source shows there. [{t1:.1f}-{T:.1f}s] they stop fully overlapped at the midpoint. In "
        "the final frame, a single round shape rests at the midpoint in exactly the colour of "
        "the source's last frame."
    ),
    "O-18": (
        "[0.0-0.4s] {incident} reaches {interface} at the centre. [0.4-{T:.1f}s] from that point "
        "{refracted} extends in a straight line at a slightly steeper angle, growing smoothly and "
        "steadily until it reaches the far edge. In the final frame, both segments are visible, "
        "sharp, and the lower one ends exactly where the source's last frame ends it."
    ),
    "O-39": (
        "[0.0-{t1:.1f}s] {trail} appear one after another along the corridors, tracing a single "
        "route from {start} to {goal} at a steady pace, each staying put once it appears. "
        "[{t1:.1f}-{T:.1f}s] the last one appears beside {goal}. In the final frame, an unbroken "
        "line of {trail} runs from {start} to {goal} along exactly the corridors the source "
        "shows, and no wall has moved."
    ),
}


def reals(variant: dict[str, Any]) -> dict[str, str]:
    """Map element keys to their real substitutes for one variant.

    Args:
        variant: A ``variants50.json`` entry.

    Returns:
        ``{key: real}``.
    """
    return {e["key"]: e["real"] for e in variant["element_map"]}


def prompt_a1(family: str, variant: dict[str, Any]) -> str:
    """The abstract-to-footage edit prompt: input roles, substitutions, timed motion, end.

    Args:
        family: VBVR family id.
        variant: The staging.

    Returns:
        The prompt.
    """
    r = reals(variant)
    T = DURATION_S[family]
    subs = "; ".join(
        f"{e['abstract']} is {e['real']}" for e in variant["element_map"] if e["real"] != "nothing"
    )
    motion = MOTION[family].format(T=T, t1=round(T * 0.85, 1), **r)
    return (
        f"Edit this abstract diagram video into real footage of {variant['place']}. The "
        "uploaded video is the structure and motion reference: every element stays exactly "
        "where it is and moves exactly as it does there. <IMAGE_REF_0> is the first frame of "
        "this video as a real photograph: match its materials, colours and lighting in every "
        f"frame. In the video, {subs}. {motion} Nothing appears that is not in the source, and "
        "nothing in the source disappears except when the source shows it disappearing. The "
        "camera stays fixed straight down with the same framing. Keep everything else the same."
    )


def prompt_a3(family: str, variant: dict[str, Any]) -> str:
    """The polish prompt for the deterministic composite: continuity only, no content change.

    Args:
        family: VBVR family id.
        variant: The staging.

    Returns:
        The prompt.
    """
    r = reals(variant)
    mover_keys = {
        "G-12": ["agent"],
        "O-15": ["ball"],
        "O-17": ["disc_a", "disc_b"],
        "O-18": ["refracted"],
        "O-39": ["trail"],
    }[family]
    movers = " and ".join(r[k] for k in mover_keys)
    return (
        f"This video is real footage of {variant['place']} assembled from photographs. Make it "
        "read as one continuous real recording: add a natural contact shadow and subtle motion "
        f"blur to {movers}, keep the lighting consistent across frames, and remove any cut-out "
        "edges. Do not move, add, remove, resize or recolour any object; every object keeps its "
        "exact path, timing and final position. <IMAGE_REF_0> is the first frame; keep its look. "
        "The camera stays fixed straight down. Keep everything else the same."
    )


@dataclass
class ArmResult:
    """One approach's output for one staging."""

    video: str = ""
    gate: str = ""
    frames_ok: int = 0
    frames_checked: int = 0
    worst: dict[str, Any] = field(default_factory=dict)
    elapsed_s: float = 0.0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class StagingResult:
    """All three arms for one staging."""

    family: str
    variant: str
    plates: str = ""
    plate_ok: bool = False
    plate_errors: list[str] = field(default_factory=list)
    a1: ArmResult = field(default_factory=ArmResult)
    a2: ArmResult = field(default_factory=ArmResult)
    a3: ArmResult = field(default_factory=ArmResult)

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return asdict(self)


def run_gate(video: Path, abstract_dir: Path, plates_dir: Path, arm: ArmResult) -> None:
    """Gate one output and fill the arm record.

    Args:
        video: The output clip.
        abstract_dir: The abstract item dir.
        plates_dir: The plates dir.
        arm: Record to fill.
    """
    rep = gate_objects.gate(video, abstract_dir, plates_dir)
    arm.gate = rep.verdict
    arm.frames_ok = rep.frames_ok
    arm.frames_checked = rep.frames_checked
    arm.worst = rep.worst
    video.with_suffix(".objects.json").write_text(json.dumps(rep.to_dict(), indent=1))


def four_way(abstract: Path, a1: Path | None, a2: Path | None, a3: Path | None, dest: Path) -> None:
    """Write ``abstract | A1 | A2 | A3`` at 16 fps, 384 px each, blank where an arm is missing.

    Args:
        abstract: Abstract clip.
        a1: A1 clip or None.
        a2: A2 clip or None.
        a3: A3 clip or None.
        dest: Output mp4.
    """
    inputs: list[str] = []
    chains: list[str] = []
    labels = []
    for i, p in enumerate((abstract, a1, a2, a3)):
        if p is None or not p.exists():
            chains.append(f"color=c=black:s=384x384:r=16:d=1[v{i}]")
            labels.append(None)
        else:
            inputs += ["-i", str(p)]
            chains.append(
                f"[{len(inputs) // 2 - 1}:v]scale=384:384,fps=16,pad=392:384:0:0:white[v{i}]"
            )
            labels.append(p)
    fc = ";".join(chains) + ";[v0][v1][v2][v3]hstack=inputs=4"
    dest.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-shortest",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(dest)]  # fmt: skip
    if subprocess.run(command, check=False).returncode != 0:
        logger.error("four-way failed for %s", dest)


def run_staging(
    client: Any,
    family: str,
    variant: dict[str, Any],
    abstract_dir: Path,
    out_root: Path,
    candidates: int,
    arms: set[str],
) -> StagingResult:
    """Run stage 1 and the requested arms for one staging.

    Args:
        client: A ``google.genai`` client.
        family: VBVR family id.
        variant: The staging.
        abstract_dir: The abstract item dir.
        out_root: Output root.
        candidates: Best-of-N for the first plate.
        arms: Subset of ``{"a1", "a2", "a3"}``.

    Returns:
        The staging's results.
    """
    vid = variant["id"]
    res = StagingResult(family=family, variant=vid)
    base = out_root / family / vid
    plates_dir = base / "plates"
    logger.info("=== %s / %s : stage 1", family, vid)
    rep = vipe_plate.build_plates(client, family, variant, abstract_dir, plates_dir, candidates)
    res.plates = str(plates_dir)
    res.plate_errors = rep["errors"]
    res.plate_ok = bool(rep["chosen_first"]) and bool(rep["plate_bg"]) and bool(rep["plate_final"])
    if not res.plate_ok:
        logger.error("  %s/%s: plates incomplete: %s", family, vid, rep["errors"])
        return res

    a1_path = base / "a1_omni_abstract.mp4"
    a2_path = base / "a2_composite.mp4"
    a3_path = base / "a3_omni_polish.mp4"

    if "a2" in arms or "a3" in arms:
        t0 = time.time()
        try:
            compose_deterministic.compose(plates_dir, abstract_dir, a2_path, add_shadow=True)
            res.a2.video = str(a2_path)
            run_gate(a2_path, abstract_dir, plates_dir, res.a2)
        except Exception as exc:  # noqa: BLE001 - recorded, the other arms continue
            res.a2.error = f"{type(exc).__name__}: {exc}"
        res.a2.elapsed_s = round(time.time() - t0, 1)
        logger.info("  A2 %s %s", res.a2.gate or "FAILED", res.a2.error[:80])

    if "a1" in arms:
        t0 = time.time()
        try:
            if a1_path.exists():
                logger.info("  A1 reusing %s", a1_path.name)
            else:
                google_client.restyle_video(
                    client=client, guide=abstract_dir / "ground_truth.mp4",
                    instruction=prompt_a1(family, variant), dest=a1_path, resolution="1080p",
                    reference=plates_dir / "plate_first.png", workdir=base / "_work_a1",
                )  # fmt: skip
            res.a1.video = str(a1_path)
            run_gate(a1_path, abstract_dir, plates_dir, res.a1)
        except Exception as exc:  # noqa: BLE001 - recorded, the other arms continue
            res.a1.error = f"{type(exc).__name__}: {exc}"
        res.a1.elapsed_s = round(time.time() - t0, 1)
        logger.info("  A1 %s %s", res.a1.gate or "FAILED", res.a1.error[:80])

    if "a3" in arms and res.a2.video:
        t0 = time.time()
        try:
            if a3_path.exists():
                logger.info("  A3 reusing %s", a3_path.name)
            else:
                google_client.restyle_video(
                    client=client, guide=a2_path, instruction=prompt_a3(family, variant),
                    dest=a3_path, resolution="1080p", reference=plates_dir / "plate_first.png",
                    workdir=base / "_work_a3",
                )  # fmt: skip
            # Raw polish is gated for the record; what ships is the ENFORCED clip -- the
            # composite pasted back wherever an object ever existed (2026-09-06: the raw
            # polish re-instated a collected parcel).
            raw = ArmResult(video=str(a3_path))
            run_gate(a3_path, abstract_dir, plates_dir, raw)
            a3_enf = base / "a3_enforced.mp4"
            enforce_objects.enforce(a2_path, a3_path, abstract_dir, a3_enf)
            res.a3.video = str(a3_enf)
            run_gate(a3_enf, abstract_dir, plates_dir, res.a3)
            res.a3.worst["raw_gate"] = f"{raw.gate} {raw.frames_ok}/{raw.frames_checked}"
        except Exception as exc:  # noqa: BLE001 - recorded
            res.a3.error = f"{type(exc).__name__}: {exc}"
        res.a3.elapsed_s = round(time.time() - t0, 1)
        logger.info("  A3 %s %s", res.a3.gate or "FAILED", res.a3.error[:80])

    four_way(
        abstract_dir / "ground_truth.mp4",
        a1_path if res.a1.video else None,
        a2_path if res.a2.video else None,
        Path(res.a3.video) if res.a3.video else None,
        out_root / "sbs" / f"{family}_{vid}_abs_a1_a2_a3.mp4",
    )
    (base / "staging_report.json").write_text(json.dumps(res.to_dict(), indent=1))
    return res


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", default=str(SCRIPT_DIR / "variants50.json"))
    parser.add_argument("--abstract-root", default="/tmp/abstract")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument("--variant-ids", nargs="*", default=None)
    parser.add_argument("--pilot", action="store_true", help="first variant of each family only")
    parser.add_argument("--arms", nargs="*", default=["a1", "a2", "a3"])
    parser.add_argument("--candidates", type=int, default=3)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the selected stagings through the selected arms and print the table.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parse_args(argv)
    variants = json.loads(Path(args.variants).read_text())
    jobs: list[tuple[str, dict[str, Any]]] = []
    for family, items in sorted(variants.items()):
        if args.families and family not in set(args.families):
            continue
        chosen = items[:1] if args.pilot else items
        for v in chosen:
            if args.variant_ids and v["id"] not in set(args.variant_ids):
                continue
            jobs.append((family, v))
    arms = set(args.arms)
    n_omni = len(jobs) * (("a1" in arms) + ("a3" in arms))
    n_img = len(jobs) * (args.candidates + 2)
    logger.info(
        "%d stagings; ~%d image edits (~$%.0f) + %d Omni videos (~$%.0f)",
        len(jobs),
        n_img,
        n_img * 0.134,
        n_omni,
        n_omni * 0.6,
    )
    for family, v in jobs:
        logger.info("  %s / %s", family, v["id"])
    if args.dry_run:
        return 0

    client = google_client.make_client(args.api_key, timeout_ms=600_000)
    out_root = Path(args.out)
    results: list[StagingResult] = []
    for family, v in jobs:
        results.append(
            run_staging(
                client,
                family,
                v,
                Path(args.abstract_root) / family / "00" / "abstract",
                out_root,
                args.candidates,
                arms,
            )  # fmt: skip
        )
    (out_root / "summary.json").write_text(json.dumps([r.to_dict() for r in results], indent=1))

    print("\nfamily  variant                     plates  A1        A2        A3")
    for r in results:

        def cell(a: ArmResult) -> str:
            return f"{a.gate or ('ERR' if a.error else '-'):7s}" + (
                f"{a.frames_ok:2d}/{a.frames_checked:<2d}" if a.frames_checked else "     "
            )

        print(
            f"{r.family:6s}  {r.variant:26s}  {'ok' if r.plate_ok else 'FAIL':6s}  "
            f"{cell(r.a1)} {cell(r.a2)} {cell(r.a3)}"
        )
    accept = {
        k: sum(1 for r in results if getattr(r, k).gate == "ACCEPT") for k in ("a1", "a2", "a3")
    }
    print(
        f"\nACCEPT: A1 {accept['a1']}/{len(results)}  A2 {accept['a2']}/{len(results)}  "
        f"A3 {accept['a3']}/{len(results)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
