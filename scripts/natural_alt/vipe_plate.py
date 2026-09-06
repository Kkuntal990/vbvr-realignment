#!/usr/bin/env python3
"""Stage 1, VIPE-style: element-wise substitution plates with a HARD object gate.

VIPE's editor prompt (docs/vipe-quality-survey.md, verbatim) is the template here:

    "Transform this into a realistic photograph, without changing the camera perspective
    that is facing the wall dead on. Replace the white circle with a small red billiard
    ball. Replace each black line by a wooden shelf board of exactly the same length,
    orientation, and placement. Do not add anything else."

Every abstract element is substituted by name, with its invariant stated.  Where VIPE
then relies on a *soft* best-of-5 VLM filter, this module gates each candidate hard,
because our plates go on to define ground truth and theirs did not:

* **structure** -- dilated-Canny edge IoU against the abstract frame (its edges ARE the
  layout: every shape outline, every grid line);
* **objects** -- a vision model counts the substituted objects and boxes them; the count
  must equal the abstract's and every expected object must be found near its abstract
  centroid.  That is VIPE's filter turned into a pass/fail, and it is what stops a plate
  with an extra ball or a missing marker from ever becoming a reference frame.

Three plates are produced per staging, all in one consistent look:

1. ``plate_first.png``  -- the abstract FIRST frame substituted (the appearance reference);
2. ``plate_bg.png``     -- the same plate with every object removed (the compositor's ground);
3. ``plate_final.png``  -- the abstract FINAL frame substituted with plate 1 as the look
   reference (sprites for anything that appears during the clip, and the end state).

Example:
    GOOGLE_API_KEY=$(cat ~/.config/gemini.key) python scripts/natural_alt/vipe_plate.py \\
        --family O-15 --variant curling_house --abstract-root /tmp/abstract \\
        --variants scripts/natural_alt/variants50.json --out /tmp/plates50 --candidates 3
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import abstract_state  # noqa: E402
import google_client  # noqa: E402

logger = logging.getLogger(__name__)

COUNTER_MODELS: tuple[str, ...] = (
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",  # slow, but it was the one answering when Flash 503'd
)
PLATE_SIZE = 1024
EDGE_SIDE = 512
POSITION_TOL_FRAC = 0.06  # of frame side; an object found further than this is "elsewhere"
MIN_EDGE_IOU = 0.05  # only a gross reframe fails this; count + position are the real gate
THIN_FILL = 0.2  # area / bbox area below this is a line, not a blob


@dataclass
class Substitution:
    """One abstract element and its real replacement."""

    abstract: str
    real: str
    invariant: str
    kind: str = "object"  # ground | structure | object | appearing
    expected_count: int | None = None
    key: str = ""
    colours: list[str] = field(default_factory=list)
    pick: str = "all"
    thin: bool = False  # a line-like object: counted, but its box centre is no centroid

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        return asdict(self)


@dataclass
class PlateCandidate:
    """One candidate plate and its gate readings."""

    path: str
    edge_iou: float = 0.0
    counts_ok: bool = False
    positions_ok: bool = False
    found: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    @property
    def passed(self) -> bool:
        """True when every hard check passed."""
        return (
            not self.error
            and self.counts_ok
            and self.positions_ok
            and self.edge_iou >= MIN_EDGE_IOU
        )

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a JSON-serialisable mapping."""
        d = asdict(self)
        d["passed"] = self.passed
        return d


def vipe_instruction(subs: list[Substitution], lighting: str, place: str) -> str:
    """Compose the element-wise substitution prompt on VIPE's template.

    Args:
        subs: The substitutions, ground and structure first.
        lighting: One clause of light.
        place: The staging, for the opening sentence.

    Returns:
        The prompt.
    """
    parts = [
        "Transform this into a realistic photograph, without changing the camera perspective, "
        f"which is facing straight down. The scene is {place}."
    ]
    for s in subs:
        inv = s.invariant.rstrip(".")
        if s.real.strip().lower() == "nothing":
            parts.append(f"Remove {s.abstract} entirely, leaving the surface plain there.")
        else:
            parts.append(f"Replace {s.abstract} with {s.real}, {inv}.")
    parts.append(f"Lighting: {lighting.rstrip('.')}.")
    parts.append(
        "Keep every object at exactly the same position, size and count as in the source. "
        "Do not add anything else."
    )
    return " ".join(parts)


def background_instruction(object_names: list[str], ground: str) -> str:
    """Prompt to remove every object from a plate, leaving the ground intact.

    Args:
        object_names: The real objects to remove.
        ground: The real ground/surface to fill with.

    Returns:
        The prompt.
    """
    names = "; ".join(object_names)
    return (
        f"Using the provided image, remove completely: {names}. Fill each removed area with the "
        f"surrounding {ground} so the surface continues seamlessly, with matching texture, "
        "grain and lighting. Change nothing else: keep the camera, the framing, and every "
        "remaining structure exactly the same. Do not add anything."
    )


def final_instruction(appearing: list[Substitution], place: str) -> str:
    """Prompt for the final-state plate: retexture flat shapes already in place.

    The flat shapes of everything that appears by the end are pasted onto the first plate at
    their exact abstract positions BEFORE the model sees the image, so it only has to make
    each one look real -- not decide where it goes.  Asking it to place objects from a
    diagram produced two large overlapping gels where the source ends with one small disc
    (2026-09-06).

    Args:
        appearing: Substitutions of kind ``appearing``.
        place: The staging.

    Returns:
        The prompt.
    """
    parts = [
        f"Using the provided photograph of {place}, which has some flat, uniformly coloured "
        "shapes pasted onto it, change only those flat shapes into real objects:"
    ]
    for s in appearing:
        inv = s.invariant.rstrip(".")
        parts.append(f"replace {s.abstract} with {s.real}, {inv};")
    parts.append(
        "each one exactly where the flat shape is, exactly its size and outline, keeping its "
        "colour. Keep everything else in the photograph exactly the same. Do not add anything."
    )
    return " ".join(parts)


def final_source(
    plate_first: np.ndarray, abstract_first: np.ndarray, abstract_final: np.ndarray
) -> np.ndarray:
    """The first plate with the abstract final frame's NEW object pixels pasted flat on top.

    New means: object pixels in the final frame that are not object pixels in the first
    frame (an object that merely moved is not pasted -- the compositor moves it).

    Args:
        plate_first: The gated first plate, 1024^2.
        abstract_first: Abstract first frame.
        abstract_final: Abstract final frame.

    Returns:
        BGR image.
    """
    h, w = plate_first.shape[:2]
    a0 = cv2.resize(abstract_first, (w, h), interpolation=cv2.INTER_AREA)
    a1 = cv2.resize(abstract_final, (w, h), interpolation=cv2.INTER_AREA)
    new = abstract_state.object_mask(a1) & ~abstract_state.object_mask(a0)
    new = cv2.morphologyEx(new.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(
        bool
    )
    out = plate_first.copy()
    out[new] = a1[new]
    return out


def edge_iou(a: np.ndarray, b: np.ndarray) -> float:
    """Dilated-Canny IoU between two images at :data:`EDGE_SIDE`.

    Args:
        a: First BGR image.
        b: Second BGR image.

    Returns:
        IoU in [0, 1].
    """

    def edges(img: np.ndarray) -> np.ndarray:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (EDGE_SIDE, EDGE_SIDE), interpolation=cv2.INTER_AREA)
        e = cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), 60, 160)
        return cv2.dilate(e, np.ones((3, 3), np.uint8)) > 0

    ea, eb = edges(a), edges(b)
    union = np.logical_or(ea, eb).sum()
    return float(np.logical_and(ea, eb).sum() / union) if union else 0.0


def count_objects(client: Any, plate: Path, object_subs: list[Substitution]) -> dict[str, Any]:
    """Ask a vision model to count and box each substituted object type.

    Args:
        client: A ``google.genai`` client.
        plate: The candidate plate.
        object_subs: Substitutions of kind ``object``.

    Returns:
        ``{real_name: {"count": int, "boxes": [[x0,y0,x1,y1] in 0-1000 units], ...}}``.

    Raises:
        google_client.GoogleApiError: If the model fails or returns unparsable JSON.
    """
    from google.genai import types  # noqa: PLC0415

    names = [s.real for s in object_subs]
    prompt = (
        "Look at this straight-down photograph. For EACH of the following object types, count "
        "how many distinct instances are visible and give a bounding box for each, in "
        "normalised coordinates 0-1000 as [ymin, xmin, ymax, xmax]. Count only clearly "
        "separate objects; ignore texture, shadows, reflections and faint glows. Object types: "
        + "; ".join(f'"{n}"' for n in names)
        + '. Return ONLY JSON: {"<object type>": {"count": <int>, '
        + '"boxes": [[ymin,xmin,ymax,xmax], ...]}, ...}'
    )
    last = ""
    for model in COUNTER_MODELS:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=[
                        types.Part.from_bytes(data=plate.read_bytes(), mime_type="image/png"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json", temperature=0.0
                    ),
                )
                return json.loads(response.text or "{}")
            except Exception as exc:  # noqa: BLE001 - the SDK raises many concrete types
                last = f"{model}: {type(exc).__name__}: {str(exc)[:120]}"
                time.sleep(3 * (attempt + 1))
    raise google_client.GoogleApiError(f"counter failed on {plate.name}: {last}")


def expected_centroids(
    state: abstract_state.AbstractState,
    object_subs: list[Substitution],
    frame_idx: int = 0,
) -> dict[str, list[tuple[float, float]]]:
    """Assign abstract tracks present at ``frame_idx`` to substitutions by colour and pick.

    Elements are processed in order and each claims its tracks, so "the orange agent"
    (largest orange) is taken before "the three rewards" (all remaining orange/purple/red).
    Substitutions of kind ``appearing`` claim tracks that were NOT present at frame 0.

    Args:
        state: Recovered abstract state.
        object_subs: Substitutions of kind ``object`` or ``appearing``, in element order.
        frame_idx: Which frame's layout to describe (0 for the first plate, -1 for the last).

    Returns:
        ``{real_name: [(x, y), ...]}`` in abstract pixels.
    """
    idx = frame_idx if frame_idx >= 0 else state.n_frames + frame_idx
    tracks = [t for t in state.tracks if t.centroids[idx] is not None]
    free = list(range(len(tracks)))
    out: dict[str, list[tuple[float, float]]] = {}
    for s in object_subs:
        cands = [
            i
            for i in free
            if (s.kind != "appearing") == tracks[i].present_at_start
            and (
                not s.colours
                or s.kind == "appearing"
                or colour_name(tracks[i].bgr[2], tracks[i].bgr[1], tracks[i].bgr[0]) in s.colours
            )
        ]
        if s.pick == "largest":
            cands.sort(key=lambda i: -tracks[i].areas[idx])
        elif s.pick == "smallest":
            cands.sort(key=lambda i: tracks[i].areas[idx])
        elif s.pick == "topmost":
            cands.sort(key=lambda i: tracks[i].centroids[idx][1])  # type: ignore[index]
        elif s.pick == "bottommost":
            cands.sort(key=lambda i: -tracks[i].centroids[idx][1])  # type: ignore[index]
        n = s.expected_count if (s.pick != "all" and s.expected_count) else len(cands)
        chosen = cands[:n]
        out[s.real] = [tracks[i].centroids[idx] for i in chosen]  # type: ignore[misc]
        for i in chosen:
            free.remove(i)
    return out


def gate_candidate(
    client: Any,
    plate: Path,
    abstract_frame: np.ndarray,
    object_subs: list[Substitution],
    expected_centroids: dict[str, list[tuple[float, float]]],
) -> PlateCandidate:
    """Run the hard checks on one candidate plate.

    Args:
        client: A ``google.genai`` client.
        plate: The candidate.
        abstract_frame: The abstract frame it was made from.
        object_subs: Substitutions of kind ``object`` with ``expected_count`` set.
        expected_centroids: ``{real_name: [(x, y), ...]}`` in plate pixels.

    Returns:
        The candidate with readings filled in.
    """
    cand = PlateCandidate(path=str(plate))
    img = cv2.imread(str(plate))
    if img is None:
        cand.error = "unreadable"
        return cand
    cand.edge_iou = round(edge_iou(abstract_frame, img), 4)
    try:
        found = count_objects(client, plate, object_subs)
    except google_client.GoogleApiError as exc:
        cand.error = str(exc)
        return cand
    cand.found = found
    counts_ok = True
    positions_ok = True
    h, w = img.shape[:2]
    tol = POSITION_TOL_FRAC * max(h, w)
    for s in object_subs:
        rec = found.get(s.real) or {}
        got = int(rec.get("count", -1))
        if s.thin:
            # a thin line tracks as fragments in the abstract but is one object in a photo
            if got < 1:
                counts_ok = False
        elif s.expected_count is not None and got != s.expected_count:
            counts_ok = False
        if s.thin:
            continue
        boxes = rec.get("boxes") or []
        centres = [
            ((b[1] + b[3]) / 2000.0 * w, (b[0] + b[2]) / 2000.0 * h) for b in boxes if len(b) == 4
        ]
        for ex, ey in expected_centroids.get(s.real, []):
            if not any(np.hypot(cx - ex, cy - ey) <= tol for cx, cy in centres):
                positions_ok = False
    cand.counts_ok = counts_ok
    cand.positions_ok = positions_ok
    return cand


def to_plate_size(path: Path) -> None:
    """Force an image to :data:`PLATE_SIZE` square in place.

    Args:
        path: Image path, overwritten.
    """
    img = cv2.imread(str(path))
    if img is not None and img.shape[:2] != (PLATE_SIZE, PLATE_SIZE):
        cv2.imwrite(
            str(path), cv2.resize(img, (PLATE_SIZE, PLATE_SIZE), interpolation=cv2.INTER_AREA)
        )


def build_plates(
    client: Any,
    family: str,
    variant: dict[str, Any],
    abstract_dir: Path,
    out_dir: Path,
    candidates: int = 3,
) -> dict[str, Any]:
    """Produce first / background / final plates for one staging, gated.

    Args:
        client: A ``google.genai`` client.
        family: VBVR family id.
        variant: One curated proposal from ``variants50.json``.
        abstract_dir: The abstract item dir (``first_frame.png``, ``final_frame.png``,
            ``ground_truth.mp4``).
        out_dir: Where plates and the report go.
        candidates: Best-of-N for the first plate.

    Returns:
        A report mapping; ``report["chosen_first"]`` is empty when no candidate passed.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = out_dir / "plate_report.json"
    if existing.is_file():
        prior = json.loads(existing.read_text())
        if all(
            Path(prior.get(k) or "").is_file() for k in ("chosen_first", "plate_bg", "plate_final")
        ):
            logger.info("  %s/%s: reusing gated plates in %s", family, variant["id"], out_dir)
            return prior
    first_png = abstract_dir / "first_frame.png"
    final_png = abstract_dir / "final_frame.png"
    state = abstract_state.analyse(abstract_dir / "ground_truth.mp4")
    frame0 = cv2.imread(str(first_png))

    subs = [
        Substitution(**{k: v for k, v in e.items() if k in Substitution.__dataclass_fields__})
        for e in variant["element_map"]
    ]
    object_subs = [s for s in subs if s.kind == "object"]
    expected = expected_centroids(state, object_subs)
    comps0 = abstract_state.components(frame0)
    for s in object_subs:
        for pt in expected.get(s.real, []):
            near = min(
                comps0,
                key=lambda c: (c.centroid[0] - pt[0]) ** 2 + (c.centroid[1] - pt[1]) ** 2,
                default=None,
            )
            if near is not None and near.area < THIN_FILL * near.bbox[2] * near.bbox[3]:
                s.thin = True
    for name, pts in expected.items():
        logger.info("  expect %-45s at %s", name[:45], [tuple(round(v) for v in p) for p in pts])

    # The first frame contains no "appearing" element yet -- listing one made the model
    # draw O-18's refracted beam into the first frame (2026-09-06).
    first_subs = [s for s in subs if s.kind != "appearing"]
    prompt_first = vipe_instruction(
        first_subs, variant.get("lighting", "soft natural light"), variant["place"]
    )
    report: dict[str, Any] = {
        "family": family,
        "variant": variant["id"],
        "prompt_first": prompt_first,
        "candidates": [],
        "chosen_first": "",
        "plate_bg": "",
        "plate_final": "",
        "errors": [],
        "warnings": [],
    }

    gated: list[PlateCandidate] = []
    for i in range(candidates):
        dest = out_dir / f"first_cand_{i}.png"
        try:
            if not dest.is_file():  # a candidate already paid for is re-gated, not redrawn
                google_client.edit_image(
                    client, first_png, prompt_first, dest, image_size="2K", aspect_ratio="1:1"
                )
                to_plate_size(dest)
            cand = gate_candidate(client, dest, frame0, object_subs, expected)
        except google_client.GoogleApiError as exc:
            cand = PlateCandidate(path=str(dest), error=str(exc))
        logger.info(
            "  %s/%s cand_%d edge=%.3f counts=%s positions=%s %s",
            family,
            variant["id"],
            i,
            cand.edge_iou,
            cand.counts_ok,
            cand.positions_ok,
            "PASS" if cand.passed else "fail" + (f" ({cand.error[:60]})" if cand.error else ""),
        )
        gated.append(cand)
    report["candidates"] = [c.to_dict() for c in gated]
    passing = [c for c in gated if c.passed]
    if not passing:
        report["errors"].append("no first-plate candidate passed the object gate")
        (out_dir / "plate_report.json").write_text(json.dumps(report, indent=1))
        return report
    best = max(passing, key=lambda c: c.edge_iou)
    chosen = out_dir / "plate_first.png"
    cv2.imwrite(str(chosen), cv2.imread(best.path))
    report["chosen_first"] = str(chosen)

    ground = next((s.real for s in subs if s.kind == "ground"), "surface")
    try:
        bg = out_dir / "plate_bg.png"
        google_client.edit_image(
            client,
            chosen,
            background_instruction([s.real for s in object_subs], ground),
            bg,
            image_size="2K",
            aspect_ratio="1:1",
        )
        to_plate_size(bg)
        report["plate_bg"] = str(bg)
        try:
            leftover = count_objects(client, bg, object_subs)
            remaining = sum(int((leftover.get(s.real) or {}).get("count", 0)) for s in object_subs)
            report["plate_bg_leftover_objects"] = remaining
            if remaining:
                report["warnings"].append(f"background plate still shows {remaining} object(s)")
        except google_client.GoogleApiError as exc:
            report["warnings"].append(f"background leftover check skipped: {exc}")
    except google_client.GoogleApiError as exc:
        report["errors"].append(f"background plate: {exc}")

    # Final plate: the first plate with the abstract's NEW final-frame shapes pasted flat at
    # their exact positions, then retextured. Gated on the appearing objects' count and
    # position against the abstract's last frame.
    appearing_subs = [s for s in subs if s.kind == "appearing"]
    expected_final = expected_centroids(state, appearing_subs, frame_idx=-1)
    countable_final = [
        Substitution(
            s.abstract, s.real, s.invariant, "object", len(expected_final[s.real]),
            s.key, s.colours, s.pick,
        )
        for s in appearing_subs
        if 0 < len(expected_final.get(s.real, [])) <= 6
    ]  # fmt: skip
    comps_last = abstract_state.components(cv2.imread(str(final_png)))
    for s in countable_final:
        for pt in expected_final.get(s.real, []):
            near = min(
                comps_last,
                key=lambda c: (c.centroid[0] - pt[0]) ** 2 + (c.centroid[1] - pt[1]) ** 2,
                default=None,
            )
            if near is not None and near.area < THIN_FILL * near.bbox[2] * near.bbox[3]:
                s.thin = True
    prompt_final = final_instruction(appearing_subs, variant["place"])
    report["prompt_final"] = prompt_final
    abstract_final = cv2.imread(str(final_png))
    src_final = out_dir / "final_source.png"
    cv2.imwrite(str(src_final), final_source(cv2.imread(str(chosen)), frame0, abstract_final))
    final_cands: list[PlateCandidate] = []
    if not appearing_subs:
        # nothing appears: the final plate IS the first plate
        fin = out_dir / "plate_final.png"
        cv2.imwrite(str(fin), cv2.imread(str(chosen)))
        report["plate_final"] = str(fin)
    for i in range(max(2, candidates - 1) if appearing_subs else 0):
        dest = out_dir / f"final_cand_{i}.png"
        try:
            if not dest.is_file():
                google_client.edit_image(
                    client, src_final, prompt_final, dest, image_size="2K", aspect_ratio="1:1"
                )
                to_plate_size(dest)
            cand = gate_candidate(
                client, dest, abstract_final, countable_final,
                {s.real: expected_final[s.real] for s in countable_final},
            )  # fmt: skip
        except google_client.GoogleApiError as exc:
            cand = PlateCandidate(path=str(dest), error=str(exc))
        logger.info(
            "  %s/%s final_cand_%d edge=%.3f counts=%s positions=%s %s",
            family, variant["id"], i, cand.edge_iou, cand.counts_ok, cand.positions_ok,
            "PASS" if cand.passed else "fail",
        )  # fmt: skip
        final_cands.append(cand)
        if cand.passed:
            break
    report["final_candidates"] = [c.to_dict() for c in final_cands]
    passing_final = [c for c in final_cands if c.passed]
    if passing_final:
        fin = out_dir / "plate_final.png"
        cv2.imwrite(str(fin), cv2.imread(passing_final[0].path))
        report["plate_final"] = str(fin)
    elif appearing_subs:
        # No retexture held the layout (O-17: the model recolours a non-physical mix every
        # time). The flat-pasted source IS a valid final plate: the appearing objects are
        # exactly where and what the abstract says, just untextured -- copied, never derived.
        fin = out_dir / "plate_final.png"
        cv2.imwrite(str(fin), cv2.imread(str(src_final)))
        report["plate_final"] = str(fin)
        report["warnings"].append("final plate is the flat-pasted source: no retexture passed")

    (out_dir / "plate_report.json").write_text(json.dumps(report, indent=1))
    return report


def colour_name(r: float, g: float, b: float) -> str:
    """Return a coarse colour word for an RGB triple, matching the ideator's vocabulary.

    Args:
        r: Red.
        g: Green.
        b: Blue.

    Returns:
        One of red/orange/yellow/green/teal/blue/purple/pink, or "".
    """
    hsv = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2HSV)[0, 0]
    h, s, v = int(hsv[0]), int(hsv[1]), int(hsv[2])
    if s < 50 or v < 50:
        return ""
    if h < 8 or h >= 170:
        return "red" if s > 120 else "pink"
    if h < 25:
        return "orange"
    if h < 35:
        return "yellow"
    if h < 80:
        return "green"
    if h < 100:
        return "teal"
    if h < 130:
        return "blue"
    if h < 155:
        return "purple"
    return "pink"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        The parsed namespace.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", required=True, help="variants50.json")
    parser.add_argument("--abstract-root", default="/tmp/abstract")
    parser.add_argument("--out", required=True)
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument("--variant-ids", nargs="*", default=None)
    parser.add_argument("--candidates", type=int, default=3)
    parser.add_argument("--api-key", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Build plates for every selected staging.

    Args:
        argv: Argument vector, or None to read ``sys.argv``.

    Returns:
        Process exit code; 1 when nothing was built.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = parse_args(argv)
    client = google_client.make_client(args.api_key)
    variants = json.loads(Path(args.variants).read_text())
    built = 0
    for family, items in sorted(variants.items()):
        if args.families and family not in set(args.families):
            continue
        for variant in items:
            if args.variant_ids and variant["id"] not in set(args.variant_ids):
                continue
            logger.info("=== %s / %s", family, variant["id"])
            rep = build_plates(
                client,
                family,
                variant,
                Path(args.abstract_root) / family / "00" / "abstract",
                Path(args.out) / family / variant["id"],
                candidates=args.candidates,
            )
            built += bool(rep["chosen_first"])
    logger.info("%d stagings have a gated first plate", built)
    return 0 if built else 1


if __name__ == "__main__":
    raise SystemExit(main())
