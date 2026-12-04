"""Review-queue helper for the WorldReasonBench x Omni campaign (see ``wrb_campaign.py``).

Reviewer sub-agents work on claimed batches so two agents never review the same video.

Usage:
    python scripts/worldreasonbench/wrb_review.py claim --max 10 --batch b007   # prints JSON list
    python scripts/worldreasonbench/wrb_review.py release --older-than 90       # free stale claims
    python scripts/worldreasonbench/wrb_review.py status
"""

import argparse
import json
import sys
import time
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "outputs/wrb-omni-full"


def pending() -> list[Path]:
    """Review requests without a verdict, oldest first."""
    reqs = [
        r
        for r in OUT.glob("*/review/a*.request.json")
        if not r.with_name(r.name.replace("request", "verdict")).exists()
    ]
    return sorted(reqs, key=lambda r: r.stat().st_mtime)


def claim_path(req: Path) -> Path:
    """Claim marker next to a request."""
    return req.with_name(req.name.replace("request.json", "claim"))


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("claim")
    c.add_argument("--max", type=int, default=10)
    c.add_argument("--batch", required=True)
    c.add_argument("--out", help="also write the claimed list to this JSON file")
    r = sub.add_parser("release")
    r.add_argument("--older-than", type=float, default=90, help="minutes")
    sub.add_parser("status")
    args = parser.parse_args(argv)

    if args.cmd == "claim":
        out = []
        for req in pending():
            if len(out) >= args.max:
                break
            if claim_path(req).exists():
                continue
            claim_path(req).write_text(json.dumps({"batch": args.batch, "t": time.time()}))
            data = json.loads(req.read_text())
            out.append({"request": str(req), "verdict_path": data["verdict_path"]})
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(json.dumps(out, indent=1))
        print(json.dumps(out, indent=1))
    elif args.cmd == "release":
        freed = 0
        for req in pending():
            cp = claim_path(req)
            if cp.exists() and time.time() - cp.stat().st_mtime > 60 * args.older_than:
                cp.unlink()
                freed += 1
        print(f"released {freed}")
    else:
        reqs = pending()
        claimed = sum(claim_path(r).exists() for r in reqs)
        verdicts = list(OUT.glob("*/review/a*.verdict.json"))
        finals = [json.loads(p.read_text()) for p in OUT.glob("*/final.json")]
        scores = [f.get("score", 0) for f in finals if f.get("status") == "ok"]
        print(json.dumps({
            "pending_unclaimed": len(reqs) - claimed, "pending_claimed": claimed,
            "verdicts": len(verdicts), "final": len(finals),
            "final_mean_score": round(sum(scores) / len(scores), 2) if scores else None,
            "final_no_video": sum(f.get("status") != "ok" for f in finals),
        }, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
