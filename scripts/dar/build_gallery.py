#!/usr/bin/env python3
"""Build a local side-by-side review page for the 12 held-out DAR clips."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def video(path: Path) -> str:
    return (
        '<video controls loop muted playsinline preload="metadata">'
        f'<source src="{html.escape(path.as_posix())}" type="video/mp4">'
        "</video>"
    )


def main() -> None:
    args = parse_args()
    cases = json.loads((args.root / "data/cases.json").read_text())
    cards: list[str] = []
    for case in cases:
        family = case["family"]
        variant = case["variant"]
        relative_target = Path("data/heldout") / family / "00" / variant / "target.mp4"
        relative_result = Path("results") / family / variant / "dar.mp4"
        reference = Path("data/heldout") / family / "00" / variant / "reference.png"
        cards.append(
            f"""
            <article>
              <h2>{html.escape(family)} · {html.escape(variant.replace("_", " "))}</h2>
              <div class="grid">
                <section><h3>Deterministic natural target</h3>{video(relative_target)}</section>
                <section><h3>DAR reproduction</h3>{video(relative_result)}</section>
                <section class="anchor"><h3>First-frame anchor</h3>
                  <img src="{html.escape(reference.as_posix())}" alt="first-frame anchor"></section>
              </div>
            </article>
            """
        )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>VBVR DAR smoke</title><style>
:root {{ color-scheme: dark; font-family: Inter, system-ui, sans-serif; }}
body {{ margin: 0 auto; padding: 28px; max-width: 1500px; background: #101216; color: #f3f4f6; }}
h1 {{ margin-bottom: 8px; }} .note {{ color: #aeb6c4; margin-bottom: 30px; }}
article {{ padding: 20px; margin: 18px 0; background: #181c22; border: 1px solid #303641;
  border-radius: 12px; }}
h2 {{ margin-top: 0; font-size: 20px; }} h3 {{ font-size: 13px; color: #aeb6c4; }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr 0.42fr; gap: 16px; align-items: start; }}
video, img {{ display: block; width: 100%; border-radius: 8px; background: #090a0c; }}
@media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} .anchor {{ display: none; }} }}
</style></head><body><h1>VBVR → natural-domain DAR smoke</h1>
<p class="note">Held-out sample 00. Left is the deterministic renderer target; right is the
video generated from only the first-frame anchor plus the 33-channel state control.</p>
{"".join(cards)}</body></html>"""
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(document)
    print(args.output)


if __name__ == "__main__":
    main()
