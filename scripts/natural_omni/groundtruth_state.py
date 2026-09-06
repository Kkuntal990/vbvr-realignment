"""Recover task masks from every native abstract frame, retaining its presentation clock."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import cv2
import numpy as np

from .client import sha256, write_json
from .detailed import FAMILIES
from .smoke import probe

PALETTES = {
    "G-12": [(255, 165, 0), (255, 180, 100), (200, 150, 255), (255, 100, 100)],
    "O-15": [(0, 128, 0), (255, 165, 0)],
    "O-17": [(213, 78, 56), (239, 120, 112), (0, 144, 161)],
    "O-18": [(0, 0, 255), (255, 0, 0)],
    "O-39": [(255, 200, 0), (50, 200, 50), (200, 50, 50)],
}


def components(mask: np.ndarray, minimum: int = 10) -> list[dict]:
    count, _, stats, centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    return [
        {
            "area": int(stats[i, 4]),
            "bbox": [int(x) for x in stats[i, :4]],
            "center": [float(x) for x in centers[i]],
        }
        for i in range(1, count)
        if stats[i, 4] >= minimum
    ]


def clean(mask: np.ndarray, minimum: int, fill: bool = True) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    accepted = [i for i in range(1, count) if stats[i, 4] >= minimum]
    result = np.isin(labels, accepted).astype(np.uint8)
    if fill:
        contours, _ = cv2.findContours(result, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(result, contours, -1, 1, -1)
    return result.astype(bool)


def extract_labels(frame: np.ndarray, family: str) -> np.ndarray:
    """Input is RGB. Color classifiers operate only on abstract source pixels."""
    rgb = frame.astype(np.float32)
    palette = np.asarray(PALETTES[family], dtype=np.float32)
    distances = np.stack([np.sum((rgb - color) ** 2, axis=2) for color in palette])
    nearest = distances.argmin(axis=0)
    labels = np.where(distances.min(axis=0) < 85**2, nearest + 1, 0).astype(np.uint8)
    if family == "G-12":
        # Only the three original token sites can carry token identities. This avoids
        # assigning compression fringes on the moving orange agent to orange tokens.
        for label, (row, col) in {2: (2, 1), 3: (8, 1), 4: (9, 6)}.items():
            roi = np.zeros(labels.shape, bool)
            x, y = int((col + 0.5) * 102), int((row + 0.5) * 102)
            roi[y - 27 : y + 28, x - 27 : x + 28] = True
            labels[(labels == label) & ~roi] = 0
    cleaned = np.zeros_like(labels)
    for label in range(1, len(palette) + 1):
        minimum = 1 if family == "O-18" else 35
        mask = clean(labels == label, minimum, fill=family != "O-18")
        mask &= (labels == label) | (labels == 0)
        cleaned[mask] = label
    labels = cleaned
    if family == "O-18":
        yy, xx = np.indices(labels.shape)
        labels[(labels == 1) & ((yy > 515) | (xx < 430) | (xx > 535))] = 0
        labels[(labels == 2) & ((yy < 512) | (xx < 505) | (xx > 565))] = 0
    return labels


def frame_state(labels: np.ndarray, family: str) -> dict:
    result = {}
    for label in range(1, len(PALETTES[family]) + 1):
        mask = labels == label
        y, x = np.where(mask)
        result[str(label)] = {
            "pixels": int(mask.sum()),
            "center": [float(x.mean()), float(y.mean())] if len(x) else None,
            "components": components(mask, 1 if family == "O-18" else 35),
        }
        if family == "O-18" and len(y):
            result[str(label)]["tip"] = [float(x[y == y.max()].mean()), int(y.max())]
    if family == "O-39":
        cells = {
            (min(14, int(c["center"][1] * 15 / 1024)), min(14, int(c["center"][0] * 15 / 1024)))
            for c in result["1"]["components"]
        }
        # The source draws path dots underneath the persistent start/goal markers.
        # Their exposed fringes are not additional visited interior cells.
        result["visited_cells"] = [list(cell) for cell in sorted(cells - {(5, 0), (10, 12)})]
    return result


def prepare(root: Path, previous: Path, families: list[str]) -> None:
    manifest = {"families": [], "method": "Decoded native source masks; no inferred new motion"}
    for family in families:
        source = previous / "inputs" / family / "source.mp4"
        metadata = previous / "inputs" / family / "metadata.json"
        directory = root / "controls" / family
        directory.mkdir(parents=True, exist_ok=True)
        facts = probe(source)
        if (facts["width"], facts["height"], facts["fps"]) != (1024, 1024, 16.0):
            raise ValueError(
                "This smoke implementation requires the pinned 1024-square, 16-fps fixtures"
            )
        capture = cv2.VideoCapture(str(source))
        masks, states, first = [], [], None
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            if first is None:
                first = rgb
            labels = extract_labels(rgb, family)
            states.append(
                {
                    "frame": len(states),
                    "time": len(states) / facts["fps"],
                    "state": frame_state(labels, family),
                }
            )
            masks.append(labels)
        capture.release()
        if len(masks) != facts["frames"]:
            raise ValueError(f"Incomplete source decode: {family}")
        static = np.zeros((1024, 1024), np.uint8)
        if family == "O-39":
            static[clean(first.max(axis=2) < 85, 500)] = 1
        elif family == "G-12":
            for label, (row, col) in {1: (1, 0), 2: (4, 3)}.items():
                static[row * 102 + 1 : (row + 1) * 102, col * 102 + 1 : (col + 1) * 102] = label
        elif family == "O-18":
            static[512:] = 1
        elif family == "O-15":
            static[:60] = static[964:] = 1
            static[:, :60] = static[:, 964:] = 1
        controls = np.stack(masks)
        np.savez_compressed(directory / "masks.npz", labels=controls, static=static)
        cv2.imwrite(str(directory / "first.png"), cv2.cvtColor(first, cv2.COLOR_RGB2BGR))
        shutil.copy2(metadata, directory / "metadata.json")
        shutil.copy2(source, directory / "source.mp4")
        record = {
            "family": family,
            "source_sha256": sha256(source),
            "metadata_sha256": sha256(metadata),
            "stream": facts,
            "palette_rgb": PALETTES[family],
            "mask_sha256": sha256(directory / "masks.npz"),
            "frames": states,
        }
        validate_source(record, json.loads(metadata.read_text())["parameters"])
        write_json(directory / "states.json", record)
        manifest["families"].append({k: v for k, v in record.items() if k != "frames"})
        print("CONTROLS", family, len(states), flush=True)
    write_json(root / "control_manifest.json", manifest)


def validate_source(record: dict, parameters: dict) -> None:
    family = record["family"]
    states = [f["state"] for f in record["frames"]]
    if family in {"G-12", "O-15"}:
        if any(len(s["1"]["components"]) != 1 for s in states):
            raise ValueError(f"Expected exactly one source agent in every frame: {family}")
        expected = parameters["objects"][0]["final_center"] if family == "O-15" else [357, 459]
        if np.linalg.norm(np.array(states[-1]["1"]["center"]) - expected) > 2:
            raise ValueError("Source endpoint failed metadata check")
    if family == "G-12":
        if any(states[-1][str(i)]["pixels"] for i in [2, 3, 4]):
            raise ValueError("Source rewards were not all collected")
        for label in [2, 3, 4]:
            visibility = [s[str(label)]["pixels"] > 0 for s in states]
            if any(b and not a for a, b in zip(visibility, visibility[1:])):
                raise ValueError("A collected source token reappeared")
    if family == "O-17":
        if states[0]["3"]["pixels"] or states[-1]["1"]["pixels"] or states[-1]["2"]["pixels"]:
            raise ValueError("Unexpected spotlight opening or ending")
        if np.linalg.norm(np.array(states[-1]["3"]["center"]) - [316, 567]) > 2:
            raise ValueError("Unexpected final spotlight center")
    if family == "O-18":
        if states[0]["2"]["pixels"] or abs(states[-1]["2"]["tip"][1] - 974) > 3:
            raise ValueError("Unexpected refracted-ray opening or endpoint")
    if family == "O-39":
        expected = {tuple(p) for p in parameters["objects"][2]["positions"][1:-1]}
        if {tuple(p) for p in states[-1]["visited_cells"]} != expected:
            raise ValueError("Recovered maze ending differs from the ground-truth path")
        for old, new in zip(states, states[1:]):
            if not set(map(tuple, old["visited_cells"])) <= set(map(tuple, new["visited_cells"])):
                raise ValueError("Source visited cells must accumulate")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    parser.add_argument("--previous", type=Path, default=Path("outputs/natural-omni-detailed"))
    parser.add_argument("--families", nargs="+", default=FAMILIES, choices=FAMILIES)
    args = parser.parse_args()
    prepare(args.root.resolve(), args.previous.resolve(), args.families)
