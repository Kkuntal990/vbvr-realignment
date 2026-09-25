#!/usr/bin/env python3
"""Enumerate bench500 Blender work units and balance them across Kubernetes shards.

Two stages are enumerated from the local bench mirror:

* ``state`` units -- one per bench sample (500), card-agnostic: ``extract_state.py`` then
  ``compile_plans.py`` (the plan step is skipped at run time for families without a card).
* ``render`` units -- one per (sample, domain) for every family whose card exists and is
  valid: 100 families x 5 samples x 5 domains = 2,500 when all cards are in.

Each unit carries cluster-style absolute paths (``/outputs/...``) laid out as in section 1 of
``docs/bench500-blender-interfaces.md``, and an estimated cost ``frames x width x height``.
Units are assigned to shards greedily: largest cost first, each to the currently least-loaded
shard (LPT), which keeps the slowest shard close to the mean.

Outputs (under ``--out``):

* ``units.json`` -- every unit of both stages, shard assignments, per-shard costs, and the
  families with missing or invalid cards.
* ``shards/render-<k>.json`` and ``shards/state-<k>.json`` -- self-contained per-shard unit
  lists, directly usable by ``run_shard.py --units-file``.

``--push`` copies the output directory to ``/outputs/bench500-blender/units/`` through the
``think-gen-mon`` pod (atomic swap; refuses while a ``b500-render``/``b500-state`` job is active
unless ``--force``).

Example:
    .venv/bin/python scripts/bench500/make_units.py --render-shards 60 --state-shards 20 --push
"""

from __future__ import annotations

import argparse
import heapq
import io
import json
import logging
import subprocess
import sys
import tarfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
SPLITS = ("In-Domain_50", "Out-of-Domain_50")
NAMESPACE = "svcl-self-improve"
MON_POD = "think-gen-mon"

PVC_ROOT = "/outputs/bench500-blender"
PVC_BENCH = "/outputs/vbvr-bench"
UNITS_SCHEMA = "bench500-units/v1"
SHARD_SCHEMA = "bench500-shard/v1"
CARD_SCHEMA = "bench500-card/v1"
DOMAINS_PER_SAMPLE = 5


@dataclass
class Sample:
    """One bench sample and its native clip geometry."""

    family: str
    sample: str
    split: str
    generator: str
    width: int
    height: int
    fps: float
    frames: int
    geometry_source: str = "packet"

    @property
    def cost(self) -> int:
        """Estimated render/decode cost: frames x width x height."""
        return int(self.frames) * int(self.width) * int(self.height)


@dataclass
class CardCheck:
    """Result of validating one family card."""

    family: str
    ok: bool
    domains: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""


def family_of(generator_dir: str) -> str:
    """Return the family id (``G-12``) from a generator directory name."""
    return generator_dir.split("_", 1)[0]


def sample_paths(root: str, bench: str, s: Sample) -> dict[str, str]:
    """Cluster paths shared by every unit of a sample.

    Args:
        root: PVC root of this route (``/outputs/bench500-blender``).
        bench: PVC bench root (``/outputs/vbvr-bench``).
        s: The sample.

    Returns:
        Mapping of path names to absolute cluster paths.
    """
    return {
        "clip": f"{bench}/{s.split}/{s.generator}/{s.sample}/ground_truth.mp4",
        "prompt": f"{bench}/{s.split}/{s.generator}/{s.sample}/prompt.txt",
        "state_dir": f"{root}/state/{s.family}/{s.sample}",
        "state": f"{root}/state/{s.family}/{s.sample}/state.json",
        "masks": f"{root}/state/{s.family}/{s.sample}/masks.npz",
        "plans_dir": f"{root}/plans/{s.family}/{s.sample}",
        "card": f"configs/bench500/families/{s.family}.json",
    }


def domain_paths(root: str, family: str, sample: str, domain_index: int) -> dict[str, str]:
    """Cluster paths of one render unit (sample x domain)."""
    return {
        "plan": f"{root}/plans/{family}/{sample}/{domain_index}.json",
        "render_dir": f"{root}/renders/{family}/{sample}/{domain_index}",
        "render_json": f"{root}/renders/{family}/{sample}/{domain_index}/render.json",
        "video": f"{root}/renders/{family}/{sample}/{domain_index}/video.mp4",
        "gate": f"{root}/gates/{family}/{sample}/{domain_index}.json",
    }


def read_geometry_cv2(clip: Path) -> tuple[int, int, float, int]:
    """Read width, height, fps and an exact frame count by decoding the clip."""
    import cv2  # local import: only needed when a packet is missing

    cap = cv2.VideoCapture(str(clip))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return w, h, fps, n


def enumerate_samples(bench: Path, packets: Path | None) -> list[Sample]:
    """List every bench sample with geometry, preferring ideation packets over decoding.

    Args:
        bench: Local bench mirror root holding ``In-Domain_50`` and ``Out-of-Domain_50``.
        packets: Directory of per-family ``packet.json`` files, or None to always decode.

    Returns:
        Samples sorted by family then sample id.
    """
    out: list[Sample] = []
    for split in SPLITS:
        split_dir = bench / split
        if not split_dir.is_dir():
            logger.warning("missing split dir %s", split_dir)
            continue
        for gen_dir in sorted(p for p in split_dir.iterdir() if p.is_dir()):
            fam = family_of(gen_dir.name)
            geo: dict[str, dict[str, Any]] = {}
            pkt = packets / fam / "packet.json" if packets else None
            if pkt is not None and pkt.exists():
                for row in json.loads(pkt.read_text()).get("samples", []):
                    geo[row["sample"]] = row
            for sdir in sorted(p for p in gen_dir.iterdir() if p.is_dir()):
                clip = sdir / "ground_truth.mp4"
                if not clip.exists():
                    continue
                row = geo.get(sdir.name)
                if row and all(k in row for k in ("width", "height", "fps", "frames")):
                    w, h, fps, n = int(row["width"]), int(row["height"]), row["fps"], row["frames"]
                    src = "packet"
                else:
                    w, h, fps, n = read_geometry_cv2(clip)
                    src = "decode"
                out.append(
                    Sample(fam, sdir.name, split, gen_dir.name, w, h, float(fps), int(n), src)
                )
    out.sort(key=lambda s: (s.family, s.sample))
    return out


def check_card(path: Path, family: str) -> CardCheck:
    """Validate a family card enough to enumerate its domains.

    Args:
        path: Card path (``configs/bench500/families/<F>.json``).
        family: Expected family id.

    Returns:
        A CardCheck; ``ok`` is False with a reason for a missing, partial or malformed card.
    """
    if not path.exists():
        return CardCheck(family, False, reason="missing")
    try:
        card = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as exc:  # a card may be mid-write
        return CardCheck(family, False, reason=f"unreadable: {exc}")
    if card.get("schema") != CARD_SCHEMA:
        return CardCheck(family, False, reason=f"schema {card.get('schema')!r}")
    if card.get("family") != family:
        return CardCheck(family, False, reason=f"family field {card.get('family')!r}")
    domains = card.get("domains")
    if not isinstance(domains, list):
        return CardCheck(family, False, reason="domains is not a list")
    idx = sorted(d.get("index", -1) for d in domains if isinstance(d, dict))
    # At least DOMAINS_PER_SAMPLE, contiguous from zero.  The 2026-09-15 re-seed appends
    # corrective domains 5..7 to the families whose first five all failed their gates, and
    # every one of those must enumerate as a render unit.
    if len(idx) < DOMAINS_PER_SAMPLE or idx != list(range(len(idx))):
        return CardCheck(
            family,
            False,
            reason=f"domain indices {idx}, want 0..n-1 with at least {DOMAINS_PER_SAMPLE}",
        )
    keys = [d.get("key") for d in domains]
    if any(not isinstance(k, str) or not k for k in keys) or len(set(keys)) != len(keys):
        return CardCheck(family, False, reason="domain keys missing or duplicated")
    doms = [{"index": int(d["index"]), "key": d["key"]} for d in domains]
    return CardCheck(family, True, domains=sorted(doms, key=lambda d: d["index"]))


def balance(costs: list[tuple[str, int]], num_shards: int) -> tuple[dict[str, int], list[int]]:
    """Greedy LPT assignment: largest cost first, each to the least-loaded shard.

    Ties on load go to the shard with fewer units, then the lower index, so the result is
    deterministic for a given input.

    Args:
        costs: ``(unit_id, cost)`` pairs.
        num_shards: Number of shards (>= 1).

    Returns:
        ``(assignment, loads)``: unit id -> shard index, and total cost per shard.
    """
    if num_shards < 1:
        raise ValueError("num_shards must be >= 1")
    heap = [(0, 0, k) for k in range(num_shards)]
    loads = [0] * num_shards
    assignment: dict[str, int] = {}
    for uid, cost in sorted(costs, key=lambda c: (-c[1], c[0])):
        load, count, k = heapq.heappop(heap)
        assignment[uid] = k
        loads[k] = load + cost
        heapq.heappush(heap, (load + cost, count + 1, k))
    return assignment, loads


def build_units(
    samples: list[Sample],
    cards_dir: Path,
    render_shards: int,
    state_shards: int,
    root: str = PVC_ROOT,
    bench: str = PVC_BENCH,
) -> dict[str, Any]:
    """Build the full units document for both stages.

    Args:
        samples: Enumerated bench samples.
        cards_dir: Local directory holding family cards.
        render_shards: Shard count of the render Indexed Job.
        state_shards: Shard count of the state Indexed Job.
        root: PVC root of this route.
        bench: PVC bench root.

    Returns:
        The ``bench500-units/v1`` document.
    """
    families = sorted({s.family for s in samples})
    cards = {f: check_card(cards_dir / f"{f}.json", f) for f in families}

    state_units: list[dict[str, Any]] = []
    render_units: list[dict[str, Any]] = []
    for s in samples:
        base = {
            "family": s.family,
            "sample": s.sample,
            "split": s.split,
            "generator": s.generator,
            "width": s.width,
            "height": s.height,
            "fps": s.fps,
            "frames": s.frames,
            "cost": s.cost,
            "geometry_source": s.geometry_source,
            **sample_paths(root, bench, s),
        }
        state_units.append({"id": f"{s.family}/{s.sample}", "stage": "state", **base})
        cc = cards[s.family]
        if not cc.ok:
            continue
        for d in cc.domains:
            render_units.append(
                {
                    "id": f"{s.family}/{s.sample}/{d['index']}",
                    "stage": "render",
                    **base,
                    "domain_index": d["index"],
                    "domain_key": d["key"],
                    **domain_paths(root, s.family, s.sample, d["index"]),
                }
            )

    doc: dict[str, Any] = {
        "schema": UNITS_SCHEMA,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "pvc_root": root,
        "pvc_bench": bench,
        "families": len(families),
        "samples": len(samples),
        "families_with_card": sorted(f for f, c in cards.items() if c.ok),
        "missing_cards": sorted(f for f, c in cards.items() if c.reason == "missing"),
        "invalid_cards": {
            f: c.reason for f, c in sorted(cards.items()) if not c.ok and c.reason != "missing"
        },
    }
    for stage, units, k in (
        ("state", state_units, state_shards),
        ("render", render_units, render_shards),
    ):
        assignment, loads = balance([(u["id"], u["cost"]) for u in units], k)
        for u in units:
            u["shard"] = assignment[u["id"]]
        counts = [0] * k
        for u in units:
            counts[u["shard"]] += 1
        mean = sum(loads) / k if k else 0.0
        doc[stage] = {
            "num_shards": k,
            "units_total": len(units),
            "cost_total": sum(loads),
            "shard_costs": loads,
            "shard_units": counts,
            "max_over_mean": round(max(loads) / mean, 4) if mean else None,
            "units": units,
        }
    return doc


def shard_name(stage: str, k: int) -> str:
    """Canonical shard name, also the log file stem (``render-007``)."""
    return f"{stage}-{k:03d}"


def write_outputs(doc: dict[str, Any], out: Path) -> list[Path]:
    """Write ``units.json`` and the per-shard lists; stale shard files are removed first."""
    shards_dir = out / "shards"
    shards_dir.mkdir(parents=True, exist_ok=True)
    for old in shards_dir.glob("*.json"):
        old.unlink()
    written = [out / "units.json"]
    (out / "units.json").write_text(json.dumps(doc, indent=1))
    for stage in ("state", "render"):
        block = doc[stage]
        for k in range(block["num_shards"]):
            units = [u for u in block["units"] if u["shard"] == k]
            p = shards_dir / f"{shard_name(stage, k)}.json"
            p.write_text(
                json.dumps(
                    {
                        "schema": SHARD_SCHEMA,
                        "stage": stage,
                        "shard": k,
                        "name": shard_name(stage, k),
                        "num_shards": block["num_shards"],
                        "cost": block["shard_costs"][k],
                        "units": units,
                    },
                    indent=1,
                )
            )
            written.append(p)
    return written


def active_b500_jobs(prefixes: tuple[str, ...] = ("b500-render", "b500-state")) -> list[str]:
    """Names of b500 jobs with active pods, or [] when kubectl is unavailable."""
    try:
        res = subprocess.run(
            ["kubectl", "get", "jobs", "-n", NAMESPACE, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("could not list jobs: %s", exc)
        return []
    names = []
    for item in json.loads(res.stdout).get("items", []):
        name = item["metadata"]["name"]
        if name.startswith(prefixes) and (item.get("status", {}).get("active") or 0) > 0:
            names.append(name)
    return names


def push(out: Path, dest: str, force: bool) -> None:
    """Copy ``out`` to ``dest`` on the PVC via the monitor pod with an atomic swap.

    Args:
        out: Local units directory.
        dest: PVC destination; must live under ``/outputs/bench500-blender/``.
        force: Push even while a b500 render/state job is active.
    """
    if not dest.startswith(PVC_ROOT + "/"):
        raise SystemExit(f"refusing to push outside {PVC_ROOT}/: {dest}")
    active = active_b500_jobs()
    if active and not force:
        raise SystemExit(f"refusing to swap units while jobs are active: {active} (use --force)")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for p in sorted(out.rglob("*.json")):
            tar.add(p, arcname=str(p.relative_to(out)))
    staging = f"{dest}.staging"
    script = (
        "set -eu; "
        f'rm -rf "{staging}"; mkdir -p "{staging}"; tar -x -C "{staging}" -f -; '
        f'if [ -e "{dest}" ]; then rm -rf "{dest}.old"; mv "{dest}" "{dest}.old"; fi; '
        f'mv "{staging}" "{dest}"; rm -rf "{dest}.old"; '
        f'echo "pushed $(find "{dest}" -type f | wc -l) files to {dest}"'
    )
    res = subprocess.run(
        ["kubectl", "exec", "-i", MON_POD, "-n", NAMESPACE, "--", "sh", "-c", script],
        input=buf.getvalue(),
        capture_output=True,
        timeout=300,
    )
    sys.stdout.write(res.stdout.decode())
    if res.returncode != 0:
        raise SystemExit(f"push failed rc={res.returncode}: {res.stderr.decode()[-2000:]}")


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--bench", type=Path, default=REPO / "outputs/bench500/vbvr-bench")
    ap.add_argument("--packets", type=Path, default=REPO / "outputs/bench500-blender/packets")
    ap.add_argument("--cards-dir", type=Path, default=REPO / "configs/bench500/families")
    ap.add_argument("--out", type=Path, default=REPO / "outputs/bench500-blender/units")
    ap.add_argument("--render-shards", type=int, default=60)
    ap.add_argument("--state-shards", type=int, default=20)
    ap.add_argument("--pvc-root", default=PVC_ROOT)
    ap.add_argument("--pvc-bench", default=PVC_BENCH)
    ap.add_argument("--push", action="store_true", help="copy --out to the PVC units dir")
    ap.add_argument("--push-dest", default=f"{PVC_ROOT}/units")
    ap.add_argument("--force", action="store_true", help="push even while b500 jobs are active")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    samples = enumerate_samples(args.bench, args.packets if args.packets.is_dir() else None)
    if not samples:
        raise SystemExit(f"no samples under {args.bench}")
    doc = build_units(
        samples,
        args.cards_dir,
        args.render_shards,
        args.state_shards,
        args.pvc_root,
        args.pvc_bench,
    )
    written = write_outputs(doc, args.out)
    decoded = sum(1 for s in samples if s.geometry_source != "packet")
    r, st = doc["render"], doc["state"]
    logger.info(
        "%d families, %d samples (%d decoded for geometry); cards ok %d, missing %d, invalid %d",
        doc["families"],
        doc["samples"],
        decoded,
        len(doc["families_with_card"]),
        len(doc["missing_cards"]),
        len(doc["invalid_cards"]),
    )
    logger.info(
        "state: %d units / %d shards, max/mean %.3f",
        st["units_total"],
        st["num_shards"],
        st["max_over_mean"] or 0,
    )
    logger.info(
        "render: %d units / %d shards, cost %.3g px-frames, max/mean %s",
        r["units_total"],
        r["num_shards"],
        r["cost_total"],
        r["max_over_mean"],
    )
    if doc["missing_cards"]:
        logger.info(
            "missing cards (%d): %s", len(doc["missing_cards"]), " ".join(doc["missing_cards"])
        )
    for fam, why in doc["invalid_cards"].items():
        logger.info("invalid card %s: %s", fam, why)
    logger.info("wrote %d files under %s", len(written), args.out)
    if args.push:
        push(args.out, args.push_dest, args.force)


if __name__ == "__main__":
    main()
