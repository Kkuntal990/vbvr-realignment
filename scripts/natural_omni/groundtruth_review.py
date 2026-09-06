"""Google VLM material selection, with explicit rejection and source hashes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

from .client import generate, media, sha256, write_json
from .groundtruth_assets import ASSETS


def review(root: Path):
    inputs, candidates = [], {}
    for name in ASSETS:
        paths = sorted((root / "assets" / name).glob("*/image.png"))
        if not paths:
            raise ValueError(f"No completed candidate for {name}")
        candidates[name] = {
            p.parent.name: {"path": str(p.relative_to(root)), "sha256": sha256(p)} for p in paths
        }
        sheet = Image.new(
            "RGB", (384 * min(3, len(paths)), 414 * ((len(paths) + 2) // 3)), "#eeeeee"
        )
        for i, path in enumerate(paths):
            x, y = (i % 3) * 384, (i // 3) * 414
            sheet.paste(Image.open(path).convert("RGB").resize((384, 384)), (x, y + 30))
            ImageDraw.Draw(sheet).text((x + 8, y + 8), name + " " + path.parent.name, fill="black")
        dest = root / f"{name}-candidates.png"
        sheet.save(dest)
        inputs += [
            {"type": "text", "text": f"{name} candidates: " + ", ".join(candidates[name])},
            media(dest, "image"),
        ]
    instructions = "\n".join(f"{name}: {spec[2]}" for name, spec in ASSETS.items())
    prompt = (
        "Review these labeled candidate sheets as a strict photographic material selector. "
        "Choose one usable candidate for each asset, or reject the entire group if none is usable. "
        "These are MATERIALS for a deterministic compositor, not finished benchmark frames. "
        "The compositor will place all moving objects and task geometry. Reject extra objects, "
        "fake text, perspective tilt, wrong camera view and materially incoherent surfaces. "
        "For glass choose the cleanest SINGLE horizontal air/glass interface, "
        "favor no bottom edge. "
        "Small side-edge margins may be cropped before registration to the exact source interface. "
        "For the table favor photographic wood rails reaching the image edge "
        "and clean unmarked felt. "
        "For props require one circular footprint with good shading and no protruding parts. "
        "Do not claim that material selection validates motion or reasoning correctness. "
        "For each group return asset, candidate (attempt-NN or none), usable boolean, "
        "and short reason.\n" + instructions
    )
    inputs.append({"type": "text", "text": prompt})
    schema = {
        "type": "object",
        "properties": {
            "selections": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "asset": {"type": "string"},
                        "candidate": {"type": "string"},
                        "usable": {"type": "boolean"},
                        "reason": {"type": "string"},
                    },
                    "required": ["asset", "candidate", "usable", "reason"],
                },
            }
        },
        "required": ["selections"],
    }
    request = {
        "model": "gemini-3.1-pro-preview",
        "input": inputs,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": True,
        "background": False,
    }
    directory = root / "material-review" / "attempt-01"
    write_json(root / "material-review" / "candidates.json", candidates)
    record = generate(request, directory, "text", root / "ledger.json", budget=35)
    result = json.loads((directory / "raw.txt").read_text())
    selections = {}
    for selection in result["selections"]:
        name, chosen = selection["asset"], selection["candidate"]
        if name not in candidates or name in selections:
            raise ValueError("Invalid or duplicate asset in review")
        selections[name] = {
            **selection,
            "decision": "rejected_material",
            "review_model": record["model"],
        }
        if selection["usable"]:
            selections[name].update(candidates[name][chosen], decision="accepted_material")
    if selections.keys() != candidates.keys():
        raise ValueError("Incomplete asset review")
    write_json(root / "asset_review.json", selections)
    print(json.dumps(selections, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("outputs/natural-omni-groundtruth"))
    review(parser.parse_args().root.resolve())
