"""Summarise the bench blind A/B: pooled accuracy per arm, paired deltas with family-clustered intervals, and splits."""

import collections
import json
import random
import sys

sys.path.insert(0, "scripts/natural_reasoning")
from final_policy import final_policy  # noqa: E402

ROOT = "outputs/natural-reasoning-20261007"
LEAK = ("REMOVE_OUTCOME", "REMOVE_RULE", "REMOVE_DERIVATION")


def boot(by_family: dict[str, list[float]], n: int = 4000, seed: int = 7) -> tuple[float, float, float]:
    """Mean of per-item values with a family-clustered 95% bootstrap interval."""
    rng = random.Random(seed)
    fams = sorted(by_family)
    flat = [v for f in fams for v in by_family[f]]
    if not flat:
        return float("nan"), float("nan"), float("nan")
    mean = sum(flat) / len(flat)
    draws = []
    for _ in range(n):
        pick = [rng.choice(fams) for _ in fams]
        vals = [v for f in pick for v in by_family[f]]
        draws.append(sum(vals) / len(vals))
    draws.sort()
    return mean, draws[int(0.025 * n)], draws[int(0.975 * n)]


def main() -> None:
    """Print the summary and write blind_ab_summary.json."""
    final = {(r["family"], r["sample"]): r for r in map(json.loads, open(f"{ROOT}/final/prompts.jsonl"))}
    leak_fams = set()
    for fam in {k[0] for k in final}:
        if any(a["action"] in LEAK and "(natural only)" not in a["text"].lower()[:20] for a in final_policy(fam)):
            leak_fams.add(fam)
    out = {}
    for domain in ("natural", "abstract"):
        data = json.load(open(f"{ROOT}/blind_ab_natbench_{domain}.json"))
        rows = data["per_item"]
        arm = collections.defaultdict(dict)  # (id, draw) -> arm -> row
        for r in rows:
            arm[(r["id"], r["draw"])][r["arm"]] = r
        acc = {}
        for a in ("blind_a", "blind_a2", "blind_b", "sighted_a", "sighted_a2", "sighted_b"):
            rs = [v[a] for v in arm.values()]
            parsed = [r for r in rs if r["chosen"] is not None]
            acc[a] = (sum(r["ok"] for r in parsed) / len(parsed), len(parsed) / len(rs), len(rs))
        print(f"\n===== {domain}: {len(arm)} item-draws, {len({k[0] for k in arm})} items")
        for a, (v, c, n) in acc.items():
            print(f"  {a:11s} accuracy {v:.3f}  coverage {c:.3f}")

        def delta(kind: str, other: str, keep) -> tuple:
            by = collections.defaultdict(list)
            for (iid, _), v in arm.items():
                fam, sample = iid.split("/")[1], iid.split("/")[2]
                if not keep(fam, sample):
                    continue
                x, y = v[f"{kind}_a"], v[f"{kind}_{other}"]
                if x["chosen"] is None or y["chosen"] is None:
                    continue  # paired over items parsed in both arms
                by[fam].append(float(y["ok"]) - float(x["ok"]))
            m, lo, hi = boot(by)
            return m, lo, hi, sum(len(v) for v in by.values()), len(by)

        splits = {
            "all clips": lambda f, s: True,
            "prompt changed": lambda f, s: (final[(f, s)]["prompt"] != final[(f, s)]["prompt_original"]) if domain == "natural"
            else (final[(f, s)]["source_prompt_revised"] != final[(f, s)]["source_prompt"]),
            "prompt byte-identical (control)": lambda f, s: (final[(f, s)]["prompt"] == final[(f, s)]["prompt_original"]) if domain == "natural"
            else (final[(f, s)]["source_prompt_revised"] == final[(f, s)]["source_prompt"]),
            "families that lost an outcome, rule or worked step": lambda f, s: f in leak_fams,
            "other families": lambda f, s: f not in leak_fams,
        }
        res = {"arms": {a: {"accuracy": round(v, 4), "coverage": round(c, 4)} for a, (v, c, n) in acc.items()}, "deltas": {}}
        for name, keep in splits.items():
            for kind in ("blind", "sighted"):
                for other, label in (("b", "after - before"), ("a2", "before again - before")):
                    m, lo, hi, n, nf = delta(kind, other, keep)
                    if n == 0:
                        continue
                    res["deltas"][f"{name} | {kind} | {label}"] = {"delta": round(m, 4), "ci95": [round(lo, 4), round(hi, 4)], "pairs": n, "families": nf}
                    if other == "b" or name == "all clips":
                        print(f"  {name:52s} {kind:8s} {label:22s} {m:+.3f}  [{lo:+.3f}, {hi:+.3f}]  pairs {n} / families {nf}")
        out[domain] = res
    json.dump(out, open(f"{ROOT}/blind_ab_summary.json", "w"), indent=1)
    print("\nfamilies that lost an outcome, rule or worked step:", len(leak_fams))


if __name__ == "__main__":
    main()
