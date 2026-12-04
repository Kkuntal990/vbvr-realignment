"""Run the WorldReasonBench QA judge over several video arms and compute Score_PR.

Wraps the authors' ``eval_qa.py`` (our minimally patched copy ``eval_qa_wrb.py``): shards each
arm's items over parallel judge processes pinned to one of several vLLM servers (static
assignment keeps a video's five questions on one server, so its prefix cache is reused), resumes
by skipping items already present in earlier runs, and aggregates the paper's metrics:

    Acc_QA  = per-case mean of the four phase scores (state, process, fidelity, mechanism)
    s_dyn   = per-case mean of the process (temporal) and mechanism (reasoning) scores
    Score_PR = mean(Acc_QA) ** 0.8 * mean(s_dyn) ** 0.2          (paper Sec. 3, App. N)

Usage (in the judge pod):
    python wrb_judge_run.py run --root /outputs/wrb-judge --arms ours,wan22,veo \
        --servers http://127.0.0.1:30000/v1,http://127.0.0.1:30001/v1 --shards 12
    python wrb_judge_run.py aggregate --root outputs/wrb-judge
"""

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIMS = {
    "wk": "World-Knowledge",
    "hc": "Human-Centric",
    "lr": "Logic-Reasoning",
    "ib": "Information-based-reasoning",
}


def done_ids(arm_dir: Path) -> set[str]:
    """Item ids with a complete per-video result in any earlier run of this arm."""
    ids: set[str] = set()
    for f in arm_dir.glob("r*/s*/full_results.json"):
        try:
            ids |= {v["id"] for v in json.loads(f.read_text())["per_video"]}
        except (json.JSONDecodeError, KeyError):
            continue
    return ids


def run(args: argparse.Namespace) -> int:
    """Launch sharded judge processes for every arm and wait for them."""
    root = Path(args.root)
    servers = args.servers.split(",")
    run_tag = f"r{time.strftime('%Y%m%d-%H%M%S')}"
    procs = []
    k = 0
    for arm in args.arms.split(","):
        vids = sorted(p.stem for p in (root / "videos" / arm).glob("*.mp4"))
        todo = [i for i in vids if i not in done_ids(root / "out" / arm)]
        if args.limit_per_arm:
            todo = todo[: args.limit_per_arm]
        random.Random(0).shuffle(todo)  # mix dimensions so shards finish together
        print(f"[{arm}] {len(vids)} videos, {len(todo)} to judge", flush=True)
        n = min(args.shards, len(todo))
        for j in range(n):
            ids = todo[j::n]
            out = root / "out" / arm / run_tag / f"s{j:02d}"
            out.mkdir(parents=True, exist_ok=True)
            cmd = [
                sys.executable, str(HERE / "eval_qa_wrb.py"),
                "--qa_json", str(root / "qa_wrb436.json"),
                "--video_dir", str(root / "videos" / arm),
                "--output_dir", str(out),
                "--base_url", servers[k % len(servers)],
                "--model", "default",
                "--qa_mode", "open_ended",
                "--video_fps", "4", "--use_mm_processor_kwargs",
                "--answer_thinking", "on", "--judge_thinking", "off",
                "--max_answer_tokens", str(args.max_answer_tokens),
                "--max_judge_tokens", "1000",
                "--temperature", "0.0",
                "--timeout", "1800", "--max_retries", "2",
                "--id_list", ",".join(ids),
                "--no_progress",
            ]  # fmt: skip
            log = open(out / "run.log", "w")
            procs.append((arm, j, subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)))
            k += 1
    t0 = time.time()
    while any(p.poll() is None for _, _, p in procs):
        time.sleep(60)
        n_done = {a: len(done_ids(root / "out" / a)) for a in args.arms.split(",")}
        alive = sum(p.poll() is None for _, _, p in procs)
        print(f"[{(time.time() - t0) / 60:.0f} min] alive={alive} done={n_done}", flush=True)
    bad = [(a, j, p.returncode) for a, j, p in procs if p.returncode]
    print("exit codes non-zero:", bad, flush=True)
    return 1 if bad else 0


def case_metrics(v: dict) -> tuple[float, float | None]:
    """(Acc_QA, s_dyn) for one judged video, phase-equal as in the paper."""
    phases = [
        v.get(k)
        for k in ("state_score", "process_satisfaction", "fidelity_score", "mechanism_score")
    ]
    present = [p for p in phases if p is not None]
    acc = sum(present) / len(present) if present else 0.0
    dyn = [p for p in (v.get("process_satisfaction"), v.get("mechanism_score")) if p is not None]
    return acc, (sum(dyn) / len(dyn) if dyn else None)


def score_pr(cases: list[tuple[float, float | None]]) -> dict:
    """Acc_QA, s_dyn and Score_PR (percent) over a set of cases."""
    if not cases:
        return {"n": 0}
    acc = sum(a for a, _ in cases) / len(cases)
    dyns = [d for _, d in cases if d is not None]
    dyn = sum(dyns) / len(dyns) if dyns else 0.0
    return {"n": len(cases), "acc_qa": round(100 * acc, 2), "s_dyn": round(100 * dyn, 2),
            "score_pr": round(100 * acc**0.8 * dyn**0.2, 2)}  # fmt: skip


def bootstrap(cases: list, b: int = 2000, seed: int = 0) -> list[float]:
    """95% percentile interval of Score_PR under case-level resampling."""
    rng = random.Random(seed)
    vals = sorted(score_pr([rng.choice(cases) for _ in cases])["score_pr"] for _ in range(b))
    return [vals[int(0.025 * b)], vals[int(0.975 * b) - 1]]


def aggregate(args: argparse.Namespace) -> int:
    """Summarise every arm: overall and per-dimension Score_PR, parse rates, paired deltas."""
    root = Path(args.root)
    per_arm: dict[str, dict[str, dict]] = {}
    report: dict = {"arms": {}}
    for arm_dir in sorted((root / "out").iterdir()):
        vids: dict[str, dict] = {}
        for f in sorted(arm_dir.glob("r*/s*/full_results.json")):
            for v in json.loads(f.read_text())["per_video"]:
                vids[v["id"]] = v  # later runs win
        per_arm[arm_dir.name] = vids
        qs = [q for v in vids.values() for q in v["questions"]]
        nq = max(len(qs), 1)
        cases = {i: case_metrics(v) for i, v in vids.items()}
        unclear = sum(q["predicted_answer"] == "unclear from the video" for q in qs)
        entry = {
            "overall": score_pr(list(cases.values())),
            "overall_ci95": bootstrap(list(cases.values())) if cases else None,
            "raw_question_mean": round(100 * sum(q["score"] for q in qs) / nq, 2),
            "answer_parse_rate": round(sum(q.get("answer_parse_ok", False) for q in qs) / nq, 4),
            "judge_parse_rate": round(sum(q.get("judge_parse_ok", False) for q in qs) / nq, 4),
            "unclear_rate": round(unclear / nq, 4),
        }
        for k in DIMS:
            entry[k] = score_pr([c for i, c in cases.items() if i.startswith(k)])
        if arm_dir.name == "ours":  # blocked items (no video) counted as 0
            n_all = len(json.loads((root / "qa_wrb436.json").read_text()))
            zero = list(cases.values()) + [(0.0, 0.0)] * (n_all - len(cases))
            entry["overall_missing_as_zero"] = score_pr(zero)
        report["arms"][arm_dir.name] = entry
    # paired comparisons on shared items
    if "ours" in per_arm:
        report["paired"] = {}
        for other in [a for a in per_arm if a != "ours"]:
            shared = sorted(set(per_arm["ours"]) & set(per_arm[other]))
            if not shared:  # e.g. smoke runs judge disjoint random items
                continue
            a = [case_metrics(per_arm["ours"][i]) for i in shared]
            b = [case_metrics(per_arm[other][i]) for i in shared]
            rng = random.Random(1)
            deltas = []
            for _ in range(2000):
                idx = [rng.randrange(len(shared)) for _ in shared]
                deltas.append(
                    score_pr([a[i] for i in idx])["score_pr"]
                    - score_pr([b[i] for i in idx])["score_pr"]
                )
            deltas.sort()
            report["paired"][f"ours_vs_{other}"] = {
                "n_shared": len(shared), "ours": score_pr(a), other: score_pr(b),
                "delta_score_pr": round(score_pr(a)["score_pr"] - score_pr(b)["score_pr"], 2),
                "delta_ci95": [round(deltas[50], 2), round(deltas[1949], 2)],
            }  # fmt: skip
    out = root / "judge_summary.json"
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--root", required=True)
    r.add_argument("--arms", default="ours,wan22,veo")
    r.add_argument("--servers", default="http://127.0.0.1:30000/v1")
    r.add_argument("--shards", type=int, default=12)
    r.add_argument("--max-answer-tokens", type=int, default=8192)
    r.add_argument("--limit-per-arm", type=int, default=0)
    a = sub.add_parser("aggregate")
    a.add_argument("--root", required=True)
    args = p.parse_args(argv)
    return run(args) if args.cmd == "run" else aggregate(args)


if __name__ == "__main__":
    sys.exit(main())
