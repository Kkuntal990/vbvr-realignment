#!/usr/bin/env python3
"""Read-only cost/coverage inventory for Claude's Omni campaigns.

No provider imports or calls. Reads retained artifacts; never changes a campaign.
Counts are artifact counts, NOT a billing ledger: old image attempts were deleted,
failed POSTs are incompletely retained, and joined step videos are not API draws.
Optionally aggregate Claude usage without exporting conversation contents. Repeated
streaming records are deduplicated by message ID, taking maximum usage per field.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

FAMILY = re.compile(r"[GO]-\d+")
ATTEMPT = re.compile(r"a(\d+)\.verdict\.json")
TOKENS = (
    "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"
)


def read(path: Path) -> dict:
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def family_from_video(video: str) -> str:
    for part in Path(video).parts:
        family = part.split("_")[0]
        if FAMILY.fullmatch(family):
            return family
    raise ValueError(f"No family in video path: {video}")


def training_inventory(path: Path) -> dict:
    counts: Counter = Counter()
    seen = set()
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            video = row["video"]
            if video in seen:
                raise ValueError(f"Duplicate training video: {video}")
            seen.add(video)
            counts[family_from_video(video)] += 1
    return {"path": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "samples": sum(counts.values()), "families": dict(sorted(counts.items()))}


def distribution(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "median": None, "p95": None, "sum": 0}
    values = sorted(values)
    return {"n": len(values), "mean": round(mean(values), 3),
            "median": round(median(values), 3),
            "p95": round(values[math.ceil(0.95 * len(values)) - 1], 3),
            "sum": round(sum(values), 3)}


def confirmed_pass(verdict: dict, verdict_path: Path) -> bool:
    """Apply the existing collector's Gemini-confirmation rule, not a new judge."""
    if not isinstance(verdict.get("score"), (int, float)) or verdict["score"] < 4:
        return False
    if str(verdict.get("reviewer", "")).startswith("gemini:"):
        confirmation = verdict_path.with_name(verdict_path.name.replace(".verdict.", ".confirm."))
        return confirmation.exists() and read(confirmation).get("approve") is True
    return True


def audit_run(root: Path, *, stepwise: bool = False) -> dict:
    if not root.is_dir():
        raise ValueError(f"Missing run: {root}")
    totals: Counter = Counter()
    families: dict[str, Counter] = defaultdict(Counter)
    by_attempt: dict[int, Counter] = defaultdict(Counter)
    reasons: Counter = Counter()
    reviews: Counter = Counter()
    issues: Counter = Counter()
    latency = []
    request_seconds = []
    accepted_items = []
    errors = []

    for family_dir in sorted(root.iterdir()):
        if not family_dir.is_dir() or not FAMILY.fullmatch(family_dir.name):
            continue
        for item in sorted(family_dir.iterdir()):
            if not item.is_dir() or not item.name.isdigit():
                continue
            row: Counter = Counter(items=1)
            final = read(item / "final.json") if (item / "final.json").exists() else {}
            reasons[final.get("reason", "final_without_reason" if final else "open")] += 1
            accepted = False
            review_dir = item / "review"
            for path in sorted(review_dir.rglob("*.request.json")):
                row["review_requests"] += 1
                if not path.with_name(path.name.replace(".request.", ".verdict.")).exists():
                    row["pending_reviews"] += 1
            for path in sorted(review_dir.rglob("*.verdict.json")):
                try:
                    verdict = read(path)
                    row["review_verdicts"] += 1
                    match = ATTEMPT.fullmatch(path.name)
                    kind = "video" if match else "frames_or_keyframes"
                    reviews[kind] += 1
                    if not match:
                        continue
                    number = int(match[1])
                    relative = path.parent.relative_to(review_dir)
                    video = item / "attempts" / relative / f"a{number}.mp4"
                    if not video.is_file():
                        row["video_verdicts_without_media"] += 1
                        continue
                    passed = confirmed_pass(verdict, path)
                    accepted |= passed
                    row["video_verdicts_with_media"] += 1
                    row["passing_video_verdicts"] += int(passed)
                    if verdict.get("score", 0) >= 4 and not passed:
                        row["unconfirmed_video_verdicts"] += 1
                    # Attempt numbers reset across archived step plans. Exclude those
                    # archives from attempt-level rates, but retain their work counts.
                    if relative == Path("."):
                        by_attempt[number]["reviewed"] += 1
                        by_attempt[number]["passed"] += int(passed)
                    for issue in verdict.get("issues", []):
                        if isinstance(issue, dict):
                            issues[str(issue.get("type", "unspecified"))] += 1
                except (OSError, ValueError, TypeError) as error:
                    errors.append({"path": str(path), "error": type(error).__name__})

            videos = sorted((item / ("segments" if stepwise else "attempts")).rglob("*.mp4"))
            for video in videos:
                row["retained_generation_videos"] += 1
                row["retained_generation_bytes"] += video.stat().st_size
                row["retained_miss_videos"] += int(".miss" in video.name)
                receipt_path = video.with_suffix(".json")
                if not receipt_path.exists():
                    row["generation_videos_without_receipt"] += 1
                    continue
                receipt = read(receipt_path)
                row["generation_receipts"] += 1
                if any(k in receipt for k in ("usage", "usageMetadata", "usage_metadata")):
                    row["generation_receipts_with_usage"] += 1
                if isinstance(receipt.get("elapsed_s"), (int, float)):
                    latency.append(receipt["elapsed_s"])
                if stepwise:
                    seconds = receipt.get("seconds")
                else:
                    prep = read(item / "prep.json") if (item / "prep.json").exists() else {}
                    seconds = prep.get("duration_s")
                if isinstance(seconds, (int, float)):
                    request_seconds.append(seconds)
                for event in receipt.get("history", []):
                    error_text = str(event.get("error", ""))
                    if "UnknownOutcomeError" in error_text or "after sending" in error_text:
                        row["successful_receipts_with_prior_unknown_outcome_events"] += 1

            if stepwise:
                row["assembled_video_files"] = len(list((item / "attempts").rglob("*.mp4")))
            if accepted:
                row["items_with_confirmed_reviewed_pass"] = 1
                accepted_items.append(f"{family_dir.name}/{item.name}")
            totals.update(row)
            families[family_dir.name].update(row)

    return {
        "path": str(root.resolve()), "stepwise": stepwise, "counts": dict(totals),
        "final_reasons": dict(reasons), "reviews_by_kind": dict(reviews),
        "current_plan_reviewed_passes_by_attempt": {
            str(n): {**dict(c), "pass_fraction": c["passed"] / c["reviewed"]}
            for n, c in sorted(by_attempt.items())
        },
        "issue_mentions": dict(issues.most_common()),
        "recorded_generation_elapsed_seconds": distribution(latency),
        "recorded_requested_video_seconds": distribution(request_seconds),
        "families": {k: dict(v) for k, v in sorted(families.items())},
        "accepted_items": accepted_items, "read_errors": errors,
    }


def claude_usage(session: Path, since: str | None = None) -> dict:
    """Read only usage metadata; count snapshots of one API message only once."""
    cutoff = datetime.fromisoformat(since.replace("Z", "+00:00")) if since else None
    if cutoff is not None and cutoff.tzinfo is None:
        raise ValueError("--since must include a timezone")
    files = [session, *sorted((session.with_suffix("") / "subagents").glob("*.jsonl"))]
    messages: dict[str, dict] = {}
    malformed = 0
    times = []
    for path in files:
        with path.open("rb") as stream:
            for line in stream:
                if b'"usage"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    malformed += 1
                    continue
                msg = entry.get("message", {})
                if entry.get("type") != "assistant" or not isinstance(msg, dict):
                    continue
                usage = msg.get("usage")
                if not isinstance(usage, dict) or not msg.get("id"):
                    continue
                timestamp = entry.get("timestamp")
                if not timestamp:
                    continue
                instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if cutoff and instant < cutoff:
                    continue
                key = msg["id"]
                if key not in messages:
                    times.append(timestamp)
                    messages[key] = {"model": msg.get("model", "unknown"),
                                     "scope": "coordinator" if path == session else "subagent",
                                     "usage": {}}
                record = messages[key]["usage"]
                for field in TOKENS:
                    record[field] = max(record.get(field, 0), usage.get(field, 0) or 0)
    totals: Counter = Counter()
    groups: dict[str, Counter] = defaultdict(Counter)
    for record in messages.values():
        totals.update(record["usage"])
        group = groups[f"{record['scope']}:{record['model']}"]
        group.update(record["usage"])
        group["messages"] += 1
    return {
        "session_id": session.stem, "since": since, "files": len(files),
        "unique_messages": len(messages), "usage": dict(totals),
        "by_scope_and_model": {k: dict(v) for k, v in sorted(groups.items())},
        "first_timestamp": min(times) if times else None,
        "last_timestamp": max(times) if times else None, "malformed_lines": malformed,
        "scope_note": "Whole selected session/time window; not attributable solely to r12. "
                      "Cache reads are reported separately, not priced as uncached input. "
                      "These are transcript counters, not a provider invoice.",
    }


def family_catalog(training: dict, cards: dict, audits: list[dict], floor: int) -> list[dict]:
    designed = {key.rsplit("-S", 1)[0] for key in cards["cards"]}
    accepted = {item for audit in audits for item in audit["accepted_items"]}
    counts = Counter(item.split("/")[0] for item in accepted)
    return [
        {"family": family, "available_training_samples": count,
         "design_status": "existing_design_to_parameterize" if family in designed
                          else "new_design_required",
         "reviewed_passes_in_audited_eval_runs": counts[family],
         "minimum_accepted_training_samples": min(floor, count),
         "recipe_status": "unqualified", "production_enabled": False}
        for family, count in sorted(training["families"].items())
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-root", type=Path, required=True)
    parser.add_argument("--runs", nargs="+", default=["eval500-r12", "steps-r12", "real20-r11"])
    parser.add_argument("--stepwise-runs", nargs="*", default=["steps-r12"])
    parser.add_argument("--training-csv", type=Path, required=True)
    parser.add_argument("--cards", type=Path, required=True)
    parser.add_argument("--family-floor", type=int, default=300)
    parser.add_argument("--target-accepted", type=int, default=70000)
    parser.add_argument("--claude-session", type=Path)
    parser.add_argument("--since", help="ISO8601 inclusive cutoff for session usage only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.family_floor < 0 or args.target_accepted < 0:
        parser.error("Coverage targets must be nonnegative")
    # Outputs must never land in a live run or replace the input CSV.
    destination = args.output.resolve()
    runs_root = args.runs_root.resolve()
    if destination == runs_root or runs_root in destination.parents:
        parser.error("--output must be outside the campaign runs")
    training = training_inventory(args.training_csv)
    audits = [audit_run(args.runs_root / name, stepwise=name in args.stepwise_runs)
              for name in args.runs]
    catalog = family_catalog(training, read(args.cards), audits, args.family_floor)
    result = {
        "schema": "omni-scaling-audit/v1", "created_at": datetime.now(timezone.utc).isoformat(),
        "training": training, "runs": dict(zip(args.runs, audits)),
        "coverage_objective": {
            "overall_target_accepted": args.target_accepted,
            "per_family_floor": args.family_floor,
            "fallback_total": sum(r["minimum_accepted_training_samples"] for r in catalog),
            "overall_target_feasible_from_inventory": args.target_accepted <= training["samples"],
            "family_floor_feasible": all(n >= args.family_floor
                                         for n in training["families"].values()),
            "attempt_all_source_samples": True,
        },
        "limitations": [
            "Retained media counts are not billed API calls: deleted artifacts and unknown POST "
            "outcomes are missing; archived files may include copies.",
            "Recorded elapsed_s may cover only the final successful key, "
            "not failures or queue wait.",
            "Requested seconds use receipts or current prep, not decoded historical durations.",
            "Passes reproduce recorded reviewer labels, not newly verified ground truth.",
            "Audited runs overlap in sample identity; their accepted totals must not be added.",
            "Current attempt pass fractions condition on reviewed survivors and prior repairs; "
            "they are not independent-trial probabilities for the training population.",
            "Historical token estimates and generation prices are not an invoice.",
        ],
    }
    if args.claude_session:
        result["claude_usage"] = claude_usage(args.claude_session, args.since)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "family-catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")
    with (args.output / "family-catalog.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(catalog[0]) if catalog else ["family"])
        writer.writeheader()
        writer.writerows(catalog)
    print(json.dumps({"training_samples": training["samples"], "families": len(catalog),
                      "designs": dict(Counter(r["design_status"] for r in catalog)),
                      "output": str(args.output.resolve())}))


if __name__ == "__main__":
    main()
