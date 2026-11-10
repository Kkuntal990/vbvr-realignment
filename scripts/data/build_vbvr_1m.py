"""Replay the v3 -> v8 prompt revision over the FULL 1M-clip VBVR training set.

The published snapshots (v5 ... v8) cover the balanced 100k subset (1,000 clips per family).
Every stage of that revision is a deterministic text rule, so the same rules can be run over
all 10,000 clips of every family:

    VBVR-Reorganized new_prompts_all.csv (1M)                            = reorg base
      -> v5: ``apply_prompt_edits.py`` PHRASE_EDITS / CONST_REWRITES + G-18's slot edit
      -> v6, v7, v8: ``apply_review_edits_v6.py`` with ``review_edits_v{6,7,8}/``

Two things do not carry over unchanged and are rebuilt here:

* **Per-clip lists** (``only_videos_file``): G-19's row-vs-column clips and O-3's two-row
  clips were computed from the generator parameters of the 100k. They are recomputed from
  ``metadata.parquet`` for all 1M clips, and the 100k restriction must equal the committed list.
* **G-18's v3 edit** was a token-slot edit on the dominant 100k template. At 1M the family
  has templates the 100k never showed, so it is expressed as an equivalent phrase rule.

Gate: restricted to the 99,958 rows of the published subset, every stage must reproduce the
published snapshot byte for byte (v5 ``a8f156b0``, v6 ``9049cdac``, v7 ``11a7a6b8``, v8
``681ab1c3``). A family that refuses at 1M (a rule meeting a prompt variant the 100k never
showed) is reported, not shipped: its rows keep the previous stage's text and the build exits
non-zero unless ``--allow-refused``.

    uv run python scripts/data/build_vbvr_1m.py \\
        --reorg outputs/vbvr-1m/inputs/vbvr-reorg_csvs_new_prompts_all.csv \\
        --parquet outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet \\
        --published-dir outputs/vbvr-1m/published --out-dir outputs/vbvr-1m/build
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import importlib.util
import json
import logging
import re
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
csv.field_size_limit(10**9)

HERE = Path(__file__).resolve().parent
STAGES = ("v5", "v6", "v7", "v8")
REVIEW_DIRS = {s: HERE / f"review_edits_{s}" for s in ("v6", "v7", "v8")}
REORG_PREFIX = "extracted/"

# G-18's v3 slot edit removed the start / agent / end colours ("a pink start square" ->
# "a start square", "a red end square" -> "an end square"). Token alignment cannot reach the
# 1M templates the 100k never showed, so the same edit is stated on the literals around it.
G18_PHRASE_RULES: list[tuple[str, str | Callable[[re.Match[str]], str]]] = [
    (r"\b(the|an?) (?!start\b)\w+ start square", lambda m: f"{m.group(1)} start square"),
    (r"\(containing an? \w+ circular agent\)", "(containing a circular agent)"),
    (r"\b(the|an?) (?!end\b)\w+ end square", lambda m: f"{m.group(1)} end square"),
]


def _load_module(name: str, path: Path):
    """Import a sibling script as a module (they are not a package)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ape = _load_module("apply_prompt_edits", HERE / "apply_prompt_edits.py")
are = _load_module("apply_review_edits_v6", HERE / "apply_review_edits_v6.py")


def family_of(video: str) -> str:
    """Return the generator directory name of a clip path."""
    return video.split("/")[0]


def short_of(video_or_family: str) -> str:
    """Return the short family id (``G-18``)."""
    return video_or_family.split("/")[0].split("_")[0]


def sha256_rows(rows: list[tuple[str, str]]) -> str:
    """SHA-256 of the ``video,prompt`` CSV as ``csv.writer`` serialises it."""
    h = hashlib.sha256()
    h.update(b"video,prompt\r\n")
    for vid, prompt in rows:
        buf = _csv_line(vid, prompt)
        h.update(buf.encode("utf-8"))
    return h.hexdigest()


def _csv_line(vid: str, prompt: str) -> str:
    """One CSV record exactly as ``csv.writer`` writes it."""
    import io

    s = io.StringIO()
    csv.writer(s).writerow([vid, prompt])
    return s.getvalue()


def load_csv(path: Path, strip_prefix: str = "") -> dict[str, str]:
    """Load ``video,prompt`` keyed by video path, preserving file order."""
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["video"].removeprefix(strip_prefix): r["prompt"] for r in csv.DictReader(fh)}


@dataclass
class StageReport:
    """Outcome of one revision stage over the 1M rows."""

    stage: str
    rows_changed: int = 0
    families_ok: list[str] = field(default_factory=list)
    families_refused: dict[str, list[str]] = field(default_factory=dict)
    changed_by_family: dict[str, int] = field(default_factory=dict)
    subset_match: bool | None = None
    subset_mismatches: dict[str, int] = field(default_factory=dict)
    subset_sha256: str = ""

    def to_dict(self) -> dict:
        """Serialise for the JSON report."""
        return asdict(self)


def build_lists(parquet: Path) -> dict[str, list[str]]:
    """Recompute the per-clip rule lists from the generator parameters (all 1M clips).

    Returns:
        ``{list file name: [video, ...]}`` for the names the v8 rule files reference.
    """
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    t = pq.read_table(parquet, columns=["generator", "metadata_json", "ground_truth_video_path"])
    out: dict[str, list[str]] = {}

    s = t.filter(pc.starts_with(t["generator"], "G-19_"))
    out["G-19_left_right_videos.json"] = sorted(
        v
        for v, m in zip(s["ground_truth_video_path"].to_pylist(), s["metadata_json"].to_pylist())
        if json.loads(m)["parameters"]["arrange"] == "left-right"
    )
    s = t.filter(pc.starts_with(t["generator"], "O-3_"))
    out["O-3_two_row_videos.json"] = sorted(
        v
        for v, m in zip(s["ground_truth_video_path"].to_pylist(), s["metadata_json"].to_pylist())
        if len({o["initial_center"][1] for o in json.loads(m)["parameters"]["objects"]}) > 1
    )
    return out


def check_lists(lists: dict[str, list[str]], subset: set[str]) -> None:
    """The 100k restriction of every recomputed list must equal the committed list."""
    for name, vids in lists.items():
        committed = set(json.loads((REVIEW_DIRS["v8"] / "lists" / name).read_text()))
        got = {v for v in vids if v in subset}
        if got != committed:
            raise SystemExit(
                f"{name}: recomputed list disagrees with the committed one on the 100k "
                f"(+{len(got - committed)} / -{len(committed - got)})"
            )
        logger.info("list %s: %d clips at 1M, 100k restriction matches", name, len(vids))


def stage_v5(base: dict[str, str], orig: dict[str, str]) -> tuple[dict[str, str], StageReport]:
    """Apply the v3-v5 additive rewrite (phrase rules, constant rewrites, G-18)."""
    rep = StageReport(stage="v5")
    phrase = {k: v for k, v in ape.PHRASE_EDITS.items()}
    phrase["G-18"] = G18_PHRASE_RULES
    reorg_touched = {short_of(v) for v in base if base[v] != orig[v]}
    by_fam: dict[str, list[str]] = collections.defaultdict(list)
    for v in base:
        by_fam[family_of(v)].append(v)
    out = dict(base)
    for fam, vids in sorted(by_fam.items()):
        code = short_of(fam)
        if code not in phrase and code not in ape.CONST_REWRITES:
            continue
        if code in reorg_touched:
            logger.warning("%s rewritten by VBVR-Reorganized -> left alone (policy)", code)
            continue
        reasons: collections.Counter[str] = collections.Counter()
        new_of: dict[str, str] = {}
        for v in vids:
            p = base[v]
            if code in ape.CONST_REWRITES:
                new = ape.CONST_REWRITES[code]
            else:
                new = ape.rewrite_phrases(p, phrase[code])
                if new is not None and code == "G-18":
                    # the slot edit's article repair: "a end square" -> "an end square"
                    new = re.sub(r"\ba (?=[aeiouAEIOU])", "an ", new)
                    new = re.sub(r"\ban (?=[^aeiouAEIOU\s])", "a ", new)
            if new is None or new == p:
                reasons["rule missed or row unchanged"] += 1
                continue
            introduced = set(ape.scan(new)) - set(ape.scan(p))
            if introduced:
                reasons[f"new defect {sorted(introduced)}"] += 1
                continue
            new_of[v] = new
        if reasons:
            rep.families_refused[fam] = [f"{k} (x{n})" for k, n in reasons.most_common()]
            continue
        out.update(new_of)
        rep.families_ok.append(fam)
        rep.changed_by_family[fam] = len(new_of)
    rep.rows_changed = sum(rep.changed_by_family.values())
    return out, rep


def stage_review(
    stage: str,
    base: dict[str, str],
    orig: dict[str, str],
    lists: dict[str, list[str]],
) -> tuple[dict[str, str], StageReport]:
    """Apply one ``review_edits_v*`` rule directory with the v6 engine's refusal logic."""
    rep = StageReport(stage=stage)
    by_fam: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for v, p in base.items():
        by_fam[family_of(v)].append((v, p))
    out = dict(base)
    for f in sorted(REVIEW_DIRS[stage].glob("*.json")):
        spec = json.loads(f.read_text(encoding="utf-8"))
        for rule in spec["rules"]:
            if "only_videos_file" in rule:
                name = Path(rule["only_videos_file"]).name
                if name not in lists:
                    raise SystemExit(f"{f.name}: no 1M list for {name}")
                rule["only_videos"] = set(lists[name])
        fam = spec["family"]
        res, new = are.process_family(spec, by_fam[fam], orig)
        if res.refused:
            rep.families_refused[fam] = res.reasons
            logger.warning("%s %s REFUSED: %s", stage, short_of(fam), res.reasons[:4])
            continue
        out.update(new)
        rep.families_ok.append(fam)
        rep.changed_by_family[fam] = sum(1 for v, p in new.items() if p != base[v])
    rep.rows_changed = sum(rep.changed_by_family.values())
    return out, rep


def gate_subset(rep: StageReport, built: dict[str, str], published: dict[str, str] | None) -> None:
    """Compare the build, restricted to the published 100k rows, with the published snapshot."""
    if published is None:
        return
    rows = [(v, built[v]) for v in published]
    mism = collections.Counter(short_of(v) for v, p in rows if p != published[v])
    rep.subset_mismatches = dict(sorted(mism.items()))
    rep.subset_match = not mism
    rep.subset_sha256 = sha256_rows(rows)
    level = logging.INFO if rep.subset_match else logging.ERROR
    logger.log(
        level,
        "%s 100k gate: %s (sha %s) mismatches %s",
        rep.stage,
        "MATCH" if rep.subset_match else "MISMATCH",
        rep.subset_sha256[:8],
        rep.subset_mismatches,
    )


def write_csv(path: Path, rows: dict[str, str]) -> str:
    """Write ``video,prompt`` and return its SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "prompt"])
        w.writerows(rows.items())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reorg", type=Path, required=True, help="reorg new_prompts_all.csv (1M)")
    p.add_argument("--parquet", type=Path, required=True, help="VBVR data/metadata.parquet")
    p.add_argument(
        "--published-dir",
        type=Path,
        default=None,
        help="dir holding v5.csv ... v8.csv (the published 100k) for the subset gate",
    )
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--stages", default=",".join(STAGES), help="stop after the last one listed")
    p.add_argument("--allow-refused", action="store_true", help="write despite refusals")
    return p.parse_args()


def main() -> None:
    """Build every stage over 1M rows, gate on the 100k, write CSVs and a report."""
    import pyarrow.parquet as pq

    args = parse_args()
    stages = [s for s in STAGES if s in args.stages.split(",")]
    base = load_csv(args.reorg, REORG_PREFIX)
    t = pq.read_table(args.parquet, columns=["prompt", "ground_truth_video_path"])
    orig = dict(zip(t["ground_truth_video_path"].to_pylist(), t["prompt"].to_pylist()))
    if set(orig) != set(base):
        raise SystemExit("reorg CSV and parquet do not cover the same clips")
    logger.info("base: %d rows, %d families", len(base), len({family_of(v) for v in base}))

    published = {}
    if args.published_dir:
        for s in stages:
            published[s] = load_csv(args.published_dir / f"{s}.csv")
        subset = set(next(iter(published.values())))
    lists = build_lists(args.parquet)
    if published:
        check_lists(lists, subset)
    list_dir = args.out_dir / "lists"
    list_dir.mkdir(parents=True, exist_ok=True)
    for name, vids in lists.items():
        (list_dir / name).write_text(json.dumps(vids, indent=0))

    reports: list[StageReport] = []
    cur = base
    shas: dict[str, str] = {}
    for s in stages:
        if s == "v5":
            cur, rep = stage_v5(cur, orig)
        else:
            cur, rep = stage_review(s, cur, orig, lists)
        gate_subset(rep, cur, published.get(s))
        reports.append(rep)
        logger.info(
            "%s: %d rows changed, %d families ok, %d refused",
            s,
            rep.rows_changed,
            len(rep.families_ok),
            len(rep.families_refused),
        )
        shas[s] = write_csv(args.out_dir / f"{s}_1m.csv", cur)

    refused = {r.stage: r.families_refused for r in reports if r.families_refused}
    gate_ok = all(r.subset_match is not False for r in reports)
    total_changed = sum(1 for v in base if cur[v] != base[v])
    (args.out_dir / "build_report.json").write_text(
        json.dumps(
            {
                "rows": len(base),
                "rows_changed_vs_reorg": total_changed,
                "rows_changed_vs_original": sum(1 for v in base if cur[v] != orig[v]),
                "sha256": shas,
                "subset_gate_passed": gate_ok,
                "refused": refused,
                "stages": [r.to_dict() for r in reports],
            },
            indent=1,
            ensure_ascii=False,
        )
    )
    logger.info("rows changed vs reorg: %d / %d", total_changed, len(base))
    if not gate_ok:
        raise SystemExit("100k subset gate FAILED - the replay does not reproduce the snapshot")
    if refused and not args.allow_refused:
        raise SystemExit(f"refused families: {refused}")


if __name__ == "__main__":
    main()
