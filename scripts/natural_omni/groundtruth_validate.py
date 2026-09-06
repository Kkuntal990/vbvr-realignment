"""All-frame, fixed-coordinate diagnostics for the five photographic composites.

These deliberately narrow color/geometry detectors are not semantic benchmark judges.
A failed detection is inconclusive unless the observed geometry establishes a violation.
No temporal shifting, optical-flow alignment, or output correction is performed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .client import sha256, write_json
from .detailed import FAMILIES
from .groundtruth_state import clean, components
from .report import latest_complete
from .smoke import probe


def iou(a, b):
    union = np.count_nonzero(a | b)
    return float(np.count_nonzero(a & b) / union) if union else 1.0


def task_masks(rgb, family):
    r, g, b = [rgb[..., i].astype(float) for i in range(3)]
    if family == "G-12":
        candidates = clean((r > 140) & (g > 85) & (b < 70) & (r > g), 200)
        return {"agent": candidates}
    if family == "O-15":
        candidates = clean((g > 45) & (g > 1.5 * r) & (b < 0.38 * g), 200)
        return {"agent": candidates}
    if family == "O-17":
        warm = clean((r > 120) & (r > 1.4 * g) & (r > 1.4 * b), 35)
        teal = clean((g > 75) & (b > 100) & (r < 0.7 * g) & (r < 0.65 * b), 35)
        return {"warm": warm, "teal": teal}
    if family == "O-18":
        return {
            "blue": clean((b > 140) & (b > 1.8 * r) & (b > 1.5 * g), 2, False),
            "red": clean((r > 150) & (r > 1.8 * b) & (r > 1.8 * g), 2, False),
        }
    return {
        "amber": clean((r > 130) & (g > 100) & (g > 0.55 * r) & (g < 0.9 * r) & (b < 0.45 * g), 20),
        "hedge": (g > 25) & (g > 1.1 * r) & (g > 1.15 * b),
    }


def cells_from_mask(mask, threshold, radius=14):
    cells = set()
    for row in range(15):
        for col in range(15):
            x, y = int((col + 0.5) * 1024 / 15), int((row + 0.5) * 1024 / 15)
            patch = mask[y - radius : y + radius + 1, x - radius : x + radius + 1]
            if float(patch.mean()) >= threshold:
                cells.add((row, col))
    return cells


def wall_cells(mask):
    # Task lights occupy cell centers. Inspect the surrounding material annulus,
    # retaining every cell, including the start and goal, in the topology check.
    yy, xx = np.indices((61, 61))
    ring = (xx - 30) ** 2 + (yy - 30) ** 2 > 24**2
    result = set()
    for row in range(15):
        for col in range(15):
            x, y = int((col + 0.5) * 1024 / 15), int((row + 0.5) * 1024 / 15)
            if mask[y - 30 : y + 31, x - 30 : x + 31][ring].mean() >= 0.30:
                result.add((row, col))
    return result


def template_agent(rgb, template):
    response = cv2.matchTemplate(rgb, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(response)
    height, width = template.shape[:2]
    response[max(0, y - height) : y + height + 1, max(0, x - width) : x + width + 1] = -1
    second_score = float(response.max())
    return {
        "measurable": score >= 0.70 and second_score < 0.70,
        "template_score": score,
        "second_template_score": second_score,
        "agent_center": [x + (width - 1) / 2, y + (height - 1) / 2],
        "footprint_note": "Fixed-template position check; "
        "object area is not independently measured",
    }


def measure(rgb, labels, state, static, family, template=None):
    detected = task_masks(rgb, family)
    result = {}
    if family in {"G-12", "O-15"}:
        parts = components(detected["agent"], 200)
        parts = [p for p in parts if p["area"] < 9000]
        result["agent_candidates"] = len(parts)
        result["measurable"] = len(parts) == 1
        if len(parts) == 1:
            result["agent_center"] = parts[0]["center"]
            result["center_error_px"] = float(
                np.linalg.norm(np.array(parts[0]["center"]) - state["1"]["center"])
            )
            result["area_ratio"] = parts[0]["area"] / state["1"]["pixels"]
        if family == "O-15" and template is not None:
            result = template_agent(rgb, template)
            result["center_error_px"] = float(
                np.linalg.norm(np.array(result["agent_center"]) - state["1"]["center"])
            )
        if family == "G-12":
            visible = []
            for label, (row, col) in {2: (2, 1), 3: (8, 1), 4: (9, 6)}.items():
                x, y = int((col + 0.5) * 102), int((row + 0.5) * 102)
                patch = rgb[y - 22 : y + 23, x - 22 : x + 23].astype(float)
                r, g, b = [patch[..., i] for i in range(3)]
                if label == 2:
                    mask = (r > 150) & (g > 100) & (g < 0.85 * r) & (b > 65) & (b < 0.72 * g)
                elif label == 3:
                    mask = (r > 130) & (b > 150) & (b > 1.3 * g)
                else:
                    mask = (r > 150) & (g < 0.7 * r) & (b < 0.7 * r) & (b > 55)
                visible.append(bool(mask.sum() > 120))
            expected = [state[str(i)]["pixels"] > 0 for i in (2, 3, 4)]
            result.update(
                token_visibility=visible,
                expected_tokens=expected,
                token_mismatches=sum(a != b for a, b in zip(visible, expected)),
            )
    elif family == "O-17":
        result.update(
            measurable=True,
            warm_iou=iou(detected["warm"], (labels == 1) | (labels == 2)),
            teal_iou=iou(detected["teal"], labels == 3),
            teal_pixels=int(detected["teal"].sum()),
            warm_pixels=int(detected["warm"].sum()),
        )
    elif family == "O-18":
        result["measurable"] = True
        for name, label in [("blue", 1), ("red", 2)]:
            mask = detected[name]
            result[f"{name}_iou"] = iou(mask, labels == label)
            y, x = np.where(mask)
            result[f"{name}_pixels"] = len(x)
            if len(y):
                result[f"{name}_tip"] = [float(x[y == y.max()].mean()), int(y.max())]
                if state[str(label)].get("tip"):
                    result[f"{name}_tip_error_px"] = float(
                        np.linalg.norm(np.array(result[f"{name}_tip"]) - state[str(label)]["tip"])
                    )
    else:
        visited = cells_from_mask(detected["amber"], 0.03) - {(5, 0), (10, 12)}
        expected = set(map(tuple, state["visited_cells"]))
        walls = wall_cells(detected["hedge"])
        expected_walls = cells_from_mask(static == 1, 0.50)
        result.update(
            measurable=True,
            visited_cells=[list(x) for x in sorted(visited)],
            missing_cells=[list(x) for x in sorted(expected - visited)],
            extra_cells=[list(x) for x in sorted(visited - expected)],
            wall_cell_errors=len(walls ^ expected_walls),
        )
    result["checks_passed"] = frame_passes(result, family)
    return result


def frame_passes(result, family):
    if not result.get("measurable"):
        return False
    if family in {"G-12", "O-15"}:
        return (
            result["center_error_px"] <= 5
            and 0.75 <= result.get("area_ratio", 1) <= 1.25
            and result.get("token_mismatches", 0) == 0
        )
    if family == "O-17":
        return min(result["warm_iou"], result["teal_iou"]) >= 0.92
    if family == "O-18":
        # One-pixel thin traces are sensitive to codec/resampling. Endpoints have a
        # separate strict check; onset is evaluated by the empty/nonempty mask IoU.
        return (
            min(result["red_iou"], result["blue_iou"]) >= 0.55
            and result.get("red_tip_error_px", 0) <= 5
            and result.get("blue_tip_error_px", 0) <= 5
        )
    return not (result["missing_cells"] or result["extra_cells"] or result["wall_cell_errors"])


def validate(root: Path, family: str, kind="draft"):
    directory = root / ("drafts" if kind == "draft" else "polished") / family
    if kind == "polished":
        directory = latest_complete(directory)
        if directory is None:
            raise ValueError(f"No completed Google polish: {family}")
    path = directory / ("draft-native.mp4" if kind == "draft" else "raw.mp4")
    controls = root / "controls" / family
    source = json.loads((controls / "states.json").read_text())
    with np.load(controls / "masks.npz") as data:
        labels, static = data["labels"], data["static"]
    facts = probe(path)
    if (facts["width"], facts["height"]) not in {(1024, 1024), (1280, 720)}:
        raise ValueError("Unexpected framing; explicit registration is required")
    source_hash_ok = sha256(controls / "source.mp4") == source["source_sha256"]
    mask_hash_ok = sha256(controls / "masks.npz") == source["mask_sha256"]
    metadata_hash_ok = sha256(controls / "metadata.json") == source["metadata_sha256"]
    capture = cv2.VideoCapture(str(path))
    template = None
    if family == "O-15":
        anchor = np.asarray(Image.open(root / "drafts" / family / "first.png").convert("RGB"))
        y, x = np.where(labels[0] == 1)
        template = anchor[y.min() : y.max() + 1, x.min() : x.max() + 1].copy()
    results, first = [], None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if facts["width"] == 1280:
            rgb = cv2.resize(rgb[:, 280:1000], (1024, 1024), interpolation=cv2.INTER_LINEAR)
        if first is None:
            first = rgb
        time = len(results) / facts["fps"]
        index = min(int(time * source["stream"]["fps"] + 1e-6), len(labels) - 1)
        diagnostic = measure(
            rgb, labels[index], source["frames"][index]["state"], static, family, template=template
        )
        results.append({"frame": len(results), "time": time, "source_frame": index, **diagnostic})
    capture.release()
    stream_passed = (
        len(results) == facts["frames"]
        and abs(facts["duration"] - source["stream"]["duration"]) < 0.07
    )
    failed = [r["frame"] for r in results if not r["checks_passed"]]
    summary = {
        "family": family,
        "kind": kind,
        "video_sha256": sha256(path),
        "stream": facts,
        "source_hash_ok": source_hash_ok,
        "mask_hash_ok": mask_hash_ok,
        "metadata_hash_ok": metadata_hash_ok,
        "decoded_frames": len(results),
        "stream_passed": stream_passed,
        "failed_frame_count": len(failed),
        "failed_frames": failed,
        "all_frame_diagnostics_passed": not failed and stream_passed,
        "last_frame_passed": bool(results and results[-1]["checks_passed"]),
        "method": "Fixed source coordinates and presentation times; source frame=floor(t*16). "
        "No alignment or retiming.",
        "scope": "Narrow color and geometry diagnostics; "
        "not an independent semantic or photorealism certification.",
        "frames": results,
    }
    if family in {"G-12", "O-15"}:
        errors = [r["center_error_px"] for r in results if "center_error_px" in r]
        summary.update(
            max_center_error_px=max(errors, default=None),
            mean_center_error_px=float(np.mean(errors)) if errors else None,
            unmeasurable_frames=sum(not r["measurable"] for r in results),
        )
    if kind == "draft":
        manifest = json.loads((directory / "manifest.json").read_text())
        original = np.asarray(Image.open(directory / "first.png").convert("RGB"))
        first_mae = float(np.abs(first.astype(float) - original.astype(float)).mean())
        hashes_ok = all(
            sha256(directory / name) == manifest[field]
            for name, field in [
                ("draft-native.mp4", "native_sha256"),
                ("draft.mp4", "video_sha256"),
                ("reference.png", "reference_sha256"),
            ]
        )
        padded = probe(directory / "draft.mp4")
        padded_ok = (padded["width"], padded["height"], padded["fps"], padded["frames"]) == (
            1280,
            720,
            16.0,
            len(labels),
        )
        summary.update(
            first_frame_mae=first_mae,
            output_hashes_ok=hashes_ok,
            padded_stream_passed=padded_ok,
            construction_passed=bool(
                not failed
                and stream_passed
                and source_hash_ok
                and mask_hash_ok
                and metadata_hash_ok
                and hashes_ok
                and padded_ok
                and first_mae < 4
            ),
        )
    write_json(directory / "validation.json", summary)
    print(
        json.dumps({k: v for k, v in summary.items() if k not in {"frames", "failed_frames"}}),
        flush=True,
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    parser.add_argument("--families", nargs="+", default=FAMILIES, choices=FAMILIES)
    parser.add_argument("--kind", default="draft", choices=["draft", "polished"])
    args = parser.parse_args()
    for family in args.families:
        validate(args.root.resolve(), family, args.kind)
