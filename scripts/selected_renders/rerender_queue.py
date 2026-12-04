"""Owner re-render queue for the selected-renders-20260921 designs.

Each entry records one family (or one of its designs), the samples it applies to, and
the owner's instruction for the next render pass. The queue is the hand-off between the
review session and the scene modules: nothing is re-rendered unless it is queued here.

Usage:
    python scripts/selected_renders/rerender_queue.py add G-3|ALL "instruction" [--samples 00001 00003] [--design G-3-06] [--action rerender|drop|keep]
    python scripts/selected_renders/rerender_queue.py list [--status queued]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/selected-renders-20260921"
QUEUE = RUN / "rerender-queue.json"
REQUESTS = RUN / "requests.json"
ACTIONS = ("rerender", "drop", "keep")


def load_queue() -> list[dict]:
    """Return the queue entries, or an empty list if the queue does not exist yet."""
    return json.loads(QUEUE.read_text()) if QUEUE.exists() else []


def save_queue(entries: list[dict]) -> None:
    """Write the queue back to disk, pretty-printed for review."""
    QUEUE.write_text(json.dumps(entries, indent=1) + "\n")


def designs_for(family: str) -> list[dict]:
    """Return the request entries (design_id, samples, selection) for one family."""
    requests = json.loads(REQUESTS.read_text())["requests"]
    return [r for r in requests if r["family"] == family]


def add(
    family: str,
    instruction: str,
    samples: list[str] | None,
    design: str | None,
    action: str,
    source: str,
) -> list[dict]:
    """Append one entry per affected design and return the new entries."""
    if family == "ALL":
        # A global directive: one entry, applies to every design in the next pass.
        entries = load_queue()
        entry = {
            "id": max((e["id"] for e in entries), default=0) + 1,
            "family": "ALL",
            "design": "ALL",
            "samples": "all",
            "action": action,
            "instruction": instruction.strip(),
            "status": "queued",
            "source": source,
            "added_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        entries.append(entry)
        save_queue(entries)
        return [entry]
    matches = designs_for(family)
    if not matches:
        raise SystemExit(f"{family}: not in requests.json")
    if design:
        matches = [m for m in matches if m["design_id"] == design]
        if not matches:
            raise SystemExit(f"{design}: not a design of {family}")
    elif len(matches) > 1:
        # Default to the owner's first choice; the alternates need an explicit --design.
        matches = [m for m in matches if m["selection"] == "first_choice"]
    entries = load_queue()
    next_id = max((e["id"] for e in entries), default=0) + 1
    created = []
    for m in matches:
        chosen = samples or m["samples"]
        unknown = sorted(set(chosen) - set(m["samples"]))
        if unknown:
            raise SystemExit(f"{m['design_id']}: unknown samples {unknown}")
        entry = {
            "id": next_id,
            "family": family,
            "design": m["design_id"],
            "samples": sorted(chosen),
            "action": action,
            "instruction": instruction.strip(),
            "status": "queued",
            "source": source,
            "added_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        entries.append(entry)
        created.append(entry)
        next_id += 1
    save_queue(entries)
    return created


def samples_str(entry: dict) -> str:
    """Render an entry's sample list for the terminal."""
    return entry["samples"] if isinstance(entry["samples"], str) else ",".join(entry["samples"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add", help="queue an instruction for a family")
    p_add.add_argument("family")
    p_add.add_argument("instruction")
    p_add.add_argument("--samples", nargs="+", help="sample ids; default = all five")
    p_add.add_argument("--design", help="design id when the family has an alternate")
    p_add.add_argument("--action", choices=ACTIONS, default="rerender")
    p_add.add_argument("--source", default="owner review 2026-09-21")
    p_list = sub.add_parser("list", help="print the queue")
    p_list.add_argument("--status", help="filter by status")
    args = parser.parse_args()

    if args.cmd == "add":
        for e in add(args.family, args.instruction, args.samples, args.design, args.action, args.source):
            print(f"#{e['id']:>3} {e['design']:<10} {e['action']:<8} {samples_str(e)}  {e['instruction']}")
    else:
        entries = [e for e in load_queue() if not args.status or e["status"] == args.status]
        for e in entries:
            print(f"#{e['id']:>3} {e['design']:<10} {e['action']:<8} {e['status']:<8} {samples_str(e)}  {e['instruction']}")
        print(f"{len(entries)} entries")


if __name__ == "__main__":
    main()
