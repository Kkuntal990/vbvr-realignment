"""Port the G-160 ring fix into the live working tree (card-gated; no other family touched).

Applies the same three render_any.py hunks as build.py (each anchor must occur exactly
once, and the port refuses to run twice) and adds `answer_rings` to the live G-160-S1 card,
refusing if that card no longer equals the frozen one the rings were designed against.
cards.json keeps its on-disk format (json indent=1 + newline); only G-160-S1 changes.

    .venv/bin/python scripts/g160_rerender/port_live.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
LIVE_RA = REPO / "scripts/pilot_real/render_any.py"
LIVE_CARDS = REPO / "configs/pilot_real/cards.json"


def main() -> None:
    frozen = json.loads((B.OUT / "cluster/frozen/src/cards.json").read_text())["cards"]["G-160-S1"]
    patched = json.loads((B.PATCHED / "src/cards.json").read_text())["cards"]["G-160-S1"]
    text = LIVE_RA.read_text()
    assert "answer_rings" not in text, "already ported"
    text = B.patch_once(text, B.OLD_GLOBALS, B.NEW_GLOBALS)
    text = B.patch_once(text, B.OLD_STROKE, B.NEW_STROKE)
    text = B.patch_once(text, B.OLD_REPORT, B.NEW_REPORT)
    raw = LIVE_CARDS.read_text()
    cards = json.loads(raw)
    assert json.dumps(cards, indent=1) + "\n" == raw, "cards.json format changed"
    assert cards["cards"]["G-160-S1"] == frozen, "live G-160-S1 card diverged from the frozen one"
    before = {k: v for k, v in cards["cards"].items() if k != "G-160-S1"}
    cards["cards"]["G-160-S1"]["answer_rings"] = patched["answer_rings"]
    assert {k: v for k, v in cards["cards"].items() if k != "G-160-S1"} == before
    LIVE_RA.write_text(text)
    LIVE_CARDS.write_text(json.dumps(cards, indent=1) + "\n")
    print(
        "ported:",
        LIVE_RA.relative_to(REPO),
        LIVE_CARDS.relative_to(REPO),
        sorted(patched["answer_rings"]),
    )


if __name__ == "__main__":
    main()
