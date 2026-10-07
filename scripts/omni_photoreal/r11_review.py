"""Review queue for the round-11 campaign (``think_gen.omni_photoreal.campaign``).

Reviewer sub-agents work on claimed batches so two agents never review the same request.

Usage:
    python scripts/omni_photoreal/r11_review.py claim --max 6 --batch b001   # prints JSON list
    python scripts/omni_photoreal/r11_review.py release --older-than 60      # free stale claims
    python scripts/omni_photoreal/r11_review.py status
    python scripts/omni_photoreal/r11_review.py reopen G-194/00002 O-6/00001   # more draws
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "outputs/omni-photoreal/runs"


def pending(run: str) -> list[Path]:
    """Review requests without a verdict; frame reviews first (they gate Omni), oldest first."""
    reqs = [
        r
        for r in (ROOT / run).glob("*/*/review/*.request.json")
        if not r.with_name(r.name.replace("request", "verdict")).exists()
    ]
    return sorted(reqs, key=lambda r: (not r.name.startswith("frames"), r.stat().st_mtime))


def claim_path(req: Path) -> Path:
    """Claim marker next to a request."""
    return req.with_name(req.name.replace("request.json", "claim"))


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run", default="real20-r11")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("claim")
    c.add_argument("--max", type=int, default=6)
    c.add_argument("--batch", required=True)
    r = sub.add_parser("release")
    r.add_argument("--older-than", type=float, default=60, help="minutes")
    sub.add_parser("status")
    o = sub.add_parser("reopen", help="move final.json aside (to final.<tag>.json) for more draws")
    o.add_argument("items", nargs="+")
    o.add_argument("--tag", default="r11")
    args = parser.parse_args(argv)

    if args.cmd == "claim":
        out = []
        for req in pending(args.run):
            if len(out) >= args.max:
                break
            try:  # exclusive create: two reviewers started in the same second both passed an
                # exists() check and reviewed the same request (G-15/00003, 2026-10-07)
                with claim_path(req).open("x") as fh:
                    fh.write(json.dumps({"batch": args.batch, "t": time.time()}))
            except FileExistsError:
                continue
            data = json.loads(req.read_text())
            out.append(
                {"kind": data["kind"], "request": str(req), "verdict_path": data["verdict_path"]}
            )
        print(json.dumps(out, indent=1))
    elif args.cmd == "reopen":
        for key in args.items:
            final = ROOT / args.run / key / "final.json"
            if not final.exists():
                print(f"{key}: no final.json, skipped")
                continue
            final.rename(final.with_name(f"final.{args.tag}.json"))
            print(f"{key}: reopened")
    elif args.cmd == "release":
        freed = 0
        for req in pending(args.run):
            cp = claim_path(req)
            if cp.exists() and time.time() - cp.stat().st_mtime > 60 * args.older_than:
                cp.unlink()
                freed += 1
        print(f"released {freed}")
    else:
        run = ROOT / args.run
        reqs = pending(args.run)
        claimed = sum(claim_path(r).exists() for r in reqs)
        finals = [json.loads(p.read_text()) for p in run.glob("*/*/final.json")]
        scores = [f.get("score", 0) for f in finals if f.get("status") == "ok"]
        reasons: dict[str, int] = {}
        for f in finals:
            reasons[f.get("reason", "?")] = reasons.get(f.get("reason", "?"), 0) + 1
        print(json.dumps({
            "pending_unclaimed": len(reqs) - claimed, "pending_claimed": claimed,
            "videos": len(list(run.glob("*/*/attempts/a*.mp4"))), "final": len(finals),
            "final_mean_score": round(sum(scores) / len(scores), 2) if scores else None,
            "final_reasons": reasons,
        }, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
