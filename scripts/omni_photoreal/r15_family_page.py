"""The family page: one accepted photoreal video per staging design of each family, with prompts.

Reads ``prompts-r15/{prompts.jsonl,designs.json,notes.json}`` (``r15_prompts.py compile``) and the
picks manifest (``r12_collect.py``), and writes ``<out>/vbvr-natural-families.html`` plus the
clips it plays under ``<out>/media`` (copied from the manifest's side-by-side clips: abstract
original on the left, accepted photoreal video on the right).

Usage: python scripts/omni_photoreal/r15_family_page.py --picks <picks dir> --out <dir>
"""

import argparse
import json
import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "outputs/omni-photoreal/prompts-r15"
TEMPLATE = Path(__file__).with_name("r15_family_template.html")

logger = logging.getLogger(__name__)


def task_name(bench: str) -> tuple[str, str]:
    """The family's readable task name and split from its bench path."""
    split, folder = bench.split("/")[2:4]
    name = re.sub(r"_data-generator$", "", folder.split("_", 1)[1]).replace("_", " ")
    return name, "In-Domain" if split.startswith("In") else "Out-of-Domain"


def build(picks: Path, out: Path) -> None:
    """Write the page and copy its clips."""
    rows = [json.loads(line) for line in (PROMPTS / "prompts.jsonl").read_text().splitlines()]
    designs = json.loads((PROMPTS / "designs.json").read_text())
    by_key = {r["key"]: r for r in rows}
    (out / "media").mkdir(parents=True, exist_ok=True)
    families = []
    for family in sorted(designs, key=lambda f: (f[0], int(f.split("-")[1]))):
        members = [r for r in rows if r["family"] == family]
        packet = json.loads(
            (PROMPTS / "packets" / family / members[0]["sample"] / "packet.json").read_text()
        )
        name, split = task_name(packet["bench"])
        label_of = {}
        cards = []
        for d in designs[family]:
            samples = [s for s in d["samples"] if f"{family}/{s}" in by_key]
            if not samples:
                continue
            rep = d["representative"] if d["representative"] in samples else samples[0]
            r = by_key[f"{family}/{rep}"]
            media = f"media/{family}-{rep}.mp4"
            shutil.copy2(picks / media, out / media)
            others = [s for s in samples if s != rep]
            cards.append({"label": d["label"], "sample": rep, "others": others,
                          "media": media, "source": r["source"]})  # fmt: skip
            for s in samples:
                label_of[s] = d["label"]
        prompts = [{"sample": r["sample"], "prompt": r["prompt"], "old": r["natural_r1"],
                    "changed": r["changed"], "design": label_of.get(r["sample"], "")}
                   for r in members]  # fmt: skip
        families.append({"family": family, "name": name, "split": split, "designs": cards,
                         "prompts": prompts, "task": packet["abstract_revised"]})  # fmt: skip
    notes_path = PROMPTS / "notes.json"
    notes = json.loads(notes_path.read_text()) if notes_path.exists() else []
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_designs = sum(len(f["designs"]) for f in families)
    n_changed = sum(p["changed"] for f in families for p in f["prompts"])
    html = (TEMPLATE.read_text()
            .replace("__STAMP__", stamp)
            .replace("__N_DESIGNS__", str(n_designs))
            .replace("__N_MULTI__", str(sum(len(f["designs"]) > 1 for f in families)))
            .replace("__N_CHANGED__", str(n_changed))
            .replace("__NOTES__", json.dumps(notes).replace("</", "<\\/"))
            .replace("__DATA__", json.dumps(families).replace("</", "<\\/")))  # fmt: skip
    (out / "vbvr-natural-families.html").write_text(html)
    logger.info("%d families, %d designs, %d prompts revised", len(families), n_designs, n_changed)


def main() -> None:
    """Command-line entry point."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--picks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.picks, args.out)


if __name__ == "__main__":
    main()
