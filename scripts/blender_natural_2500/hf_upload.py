"""Incrementally publish the blender-natural-2500 campaign to a HF dataset repo.

Designed to run **on the cluster** with the campaign PVC mounted at ``/outputs``: the
renders never leave the namespace except to go straight to the Hub, so no bytes pass
through a laptop.

The campaign is still rendering, so this is a resumable, batched publisher:

* a unit is publishable when it has a ``complete.json`` marker whose ``video_verified``
  is true and whose ``video.mp4`` exists on disk;
* units are committed **one family at a time** (one commit per family per pass), which
  keeps each commit ~20 MB and makes a partial run trivially resumable;
* every published unit is recorded in a PVC-side state file keyed by its ``video.mp4``
  SHA-256, so a re-rendered unit is re-uploaded and an unchanged one never is;
* ``metadata.csv`` and ``README.md`` are regenerated once per pass, after the family
  commits, so the index always describes bytes that are already on the Hub.

With ``--watch`` the publisher keeps polling until every expected key is published or
``--max-hours`` elapses, which is what lets it ride a live render campaign.

    python hf_upload.py --repo xvreason/vbvr-natural-2500 --watch
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", force=True)
logger = logging.getLogger(__name__)

DEFAULT_ROOT = Path("/outputs/blender-natural-2500-20260917")
EXPECTED_UNITS = 2500
SAMPLES_PER_FAMILY = 5
VARIANTS_PER_SAMPLE = 5
UNITS_PER_FAMILY = SAMPLES_PER_FAMILY * VARIANTS_PER_SAMPLE

#: The campaign PVC is cephfs, and its MDS is shared with the render workers. A cold
#: ``open()`` there costs ~1 s of round-trip under load, so a serial 2,500-marker walk
#: takes hours while doing almost no work. Metadata requests are independent, so fan
#: them out: the latency overlaps and the walk drops to ~a minute.
SCAN_THREADS = 48

#: Per-unit payload that ships to the Hub. ``video.mp4`` goes up as its own LFS object;
#: everything else is folded into the family JSONL so the repo stays ~2.5k files.
VIDEO_FILE = "video.mp4"
TEXT_FILES = ("natural_prompt.txt", "source_prompt.txt")
JSON_FILES = ("render.json", "complete.json", "plan.json")

CSV_COLUMNS = (
    "video",
    "prompt",
    "source_prompt",
    "family",
    "sample",
    "variant",
    "domain_key",
    "domain_index",
    "width",
    "height",
    "fps",
    "frames",
    "seed",
    "video_sha256",
)


@dataclass
class Unit:
    """One rendered (family, sample, variant) unit on the campaign PVC."""

    family: str
    sample: str
    variant: str
    directory: Path
    video_sha256: str
    video_bytes: int
    marker_mtime: int

    @property
    def key(self) -> str:
        """Stable identity of this unit across passes."""
        return f"{self.family}/{self.sample}/{self.variant}"

    @property
    def repo_video_path(self) -> str:
        """Where this unit's video lives inside the dataset repo."""
        return f"videos/{self.family}/{self.sample}/{self.variant}/video.mp4"

    def to_dict(self) -> dict[str, Any]:
        """Serialisable view, used for the state file."""
        return {
            "family": self.family,
            "sample": self.sample,
            "variant": self.variant,
            "video_sha256": self.video_sha256,
            "video_bytes": self.video_bytes,
            "marker_mtime": self.marker_mtime,
        }


@dataclass
class PassReport:
    """What one publish pass actually pushed."""

    families: list[str] = field(default_factory=list)
    units: int = 0
    published_total: int = 0
    skipped_unverified: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialisable view, used for logging."""
        return {
            "families": self.families,
            "units": self.units,
            "published_total": self.published_total,
            "skipped_unverified": self.skipped_unverified,
        }


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="campaign root on the PVC")
    p.add_argument("--repo", default="xvreason/vbvr-natural-2500", help="target dataset repo")
    p.add_argument(
        "--state",
        type=Path,
        default=None,
        help="state file (default: <root>/hf-upload/state.json)",
    )
    p.add_argument("--watch", action="store_true", help="keep polling for new families")
    p.add_argument("--poll-seconds", type=int, default=600, help="wait between passes")
    p.add_argument("--max-hours", type=float, default=48.0, help="stop watching after this")
    p.add_argument(
        "--max-families-per-pass",
        type=int,
        default=0,
        help="0 = no cap; useful for a smoke run",
    )
    p.add_argument("--dry-run", action="store_true", help="scan and plan, commit nothing")
    return p.parse_args()


def read_json(path: Path) -> dict[str, Any] | None:
    """Load a JSON file, returning None if it is missing or unparsable."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _list_dirs(parent: Path) -> list[str]:
    """Names of the sub-directories of ``parent``, empty when it cannot be read."""
    try:
        return sorted(os.listdir(parent))
    except OSError:
        return []


def _probe_unit(
    family: str, sample: str, variant: str, unit_dir: Path, prior: dict[str, Any] | None
) -> tuple[Unit | None, bool]:
    """Decide whether one unit is publishable.

    Returns:
        The unit (or None), and whether it was skipped for an unverified video.
    """
    marker_path = unit_dir / "complete.json"
    try:
        marker_mtime = int(marker_path.stat().st_mtime)
    except OSError:
        return None, False
    if prior and prior.get("marker_mtime") == marker_mtime:
        # Already published and the marker has not moved: trust the recorded digest
        # rather than paying another cephfs open() to re-read the same bytes.
        return (
            Unit(
                family,
                sample,
                variant,
                unit_dir,
                prior["video_sha256"],
                prior.get("video_bytes", 0),
                marker_mtime,
            ),
            False,
        )
    marker = read_json(marker_path)
    if marker is None:
        return None, False
    try:
        size = (unit_dir / VIDEO_FILE).stat().st_size
    except OSError:
        return None, False
    if not marker.get("video_verified"):
        return None, True
    recorded = (marker.get("files") or {}).get(VIDEO_FILE) or {}
    sha = recorded.get("sha256") or ""
    if not sha:
        # No recorded digest: fall back to an identity that still changes when the
        # render does, rather than hashing 2.4k videos every pass.
        sha = f"size:{size}:mtime:{int((unit_dir / VIDEO_FILE).stat().st_mtime)}"
    return Unit(family, sample, variant, unit_dir, sha, size, marker_mtime), False


def scan_units(
    videos_root: Path, published: dict[str, Any] | None = None
) -> tuple[dict[str, Unit], int]:
    """Find every publishable unit under ``videos/``.

    A unit qualifies when its ``complete.json`` reports a verified video and the
    ``video.mp4`` is present. The marker already carries the video's SHA-256, so this
    never re-hashes the renders.

    ``published`` is the state file's unit map; a unit already published whose marker
    has not changed is resolved from it with a single ``stat``.

    Both the directory walk and the per-unit probe run on a thread pool. That is not an
    optimisation but a requirement: see ``SCAN_THREADS``.

    Returns:
        The publishable units keyed by ``family/sample/variant``, and the number of
        units that had a marker but did not qualify.
    """
    known = published or {}
    if not videos_root.is_dir():
        return {}, 0

    started = time.time()
    families = _list_dirs(videos_root)
    with ThreadPoolExecutor(max_workers=SCAN_THREADS) as pool:
        samples_by_family = dict(
            zip(families, pool.map(lambda f: _list_dirs(videos_root / f), families), strict=True)
        )
        sample_dirs = [
            (family, sample, videos_root / family / sample)
            for family in families
            for sample in samples_by_family[family]
        ]
        variants = pool.map(lambda item: _list_dirs(item[2]), sample_dirs)
        unit_dirs = [
            (family, sample, variant, sample_dir / variant)
            for (family, sample, sample_dir), names in zip(sample_dirs, variants, strict=True)
            for variant in names
        ]
        probed = pool.map(
            lambda item: _probe_unit(
                item[0], item[1], item[2], item[3], known.get(f"{item[0]}/{item[1]}/{item[2]}")
            ),
            unit_dirs,
        )
        units: dict[str, Unit] = {}
        skipped = 0
        for unit, was_skipped in probed:
            if unit is not None:
                units[unit.key] = unit
            skipped += int(was_skipped)
    logger.info(
        "scanned %d unit dirs in %.1fs: %d publishable, %d unverified",
        len(unit_dirs),
        time.time() - started,
        len(units),
        skipped,
    )
    return units, skipped
    for family in sorted(os.listdir(videos_root)):
        family_dir = videos_root / family
        if not family_dir.is_dir():
            continue
        for sample in sorted(os.listdir(family_dir)):
            sample_dir = family_dir / sample
            if not sample_dir.is_dir():
                continue
            for variant in sorted(os.listdir(sample_dir)):
                unit_dir = sample_dir / variant
                if not unit_dir.is_dir():
                    continue
                marker_path = unit_dir / "complete.json"
                try:
                    marker_mtime = int(marker_path.stat().st_mtime)
                except OSError:
                    continue
                key = f"{family}/{sample}/{variant}"
                prior = known.get(key)
                if prior and prior.get("marker_mtime") == marker_mtime:
                    units[key] = Unit(
                        family,
                        sample,
                        variant,
                        unit_dir,
                        prior["video_sha256"],
                        prior.get("video_bytes", 0),
                        marker_mtime,
                    )
                    continue
                marker = read_json(marker_path)
                video = unit_dir / VIDEO_FILE
                if marker is None:
                    continue
                try:
                    size = video.stat().st_size
                except OSError:
                    continue
                if not marker.get("video_verified"):
                    skipped += 1
                    continue
                recorded = (marker.get("files") or {}).get(VIDEO_FILE) or {}
                sha = recorded.get("sha256") or ""
                if not sha:
                    # No recorded digest: fall back to an identity that still changes
                    # when the render does, rather than hashing 2.4k files every pass.
                    sha = f"size:{size}:mtime:{int(video.stat().st_mtime)}"
                unit = Unit(family, sample, variant, unit_dir, sha, size, marker_mtime)
                units[unit.key] = unit
    return units, skipped


def unit_record(unit: Unit) -> dict[str, Any]:
    """Build the family-JSONL row for one unit: prompts, plan, render and marker."""
    row: dict[str, Any] = {
        "family": unit.family,
        "sample": unit.sample,
        "variant": int(unit.variant) if unit.variant.isdigit() else unit.variant,
        "video": unit.repo_video_path,
        "video_sha256": unit.video_sha256,
        "video_bytes": unit.video_bytes,
    }
    for name in TEXT_FILES:
        path = unit.directory / name
        try:
            row[name[: -len(".txt")]] = path.read_text()
        except OSError:
            row[name[: -len(".txt")]] = None
    for name in JSON_FILES:
        row[name[: -len(".json")]] = read_json(unit.directory / name)
    return row


def csv_row(record: dict[str, Any]) -> dict[str, Any]:
    """Flatten a family-JSONL row into the top-level ``metadata.csv`` shape."""
    render = record.get("render") or {}
    plan = record.get("plan") or {}
    output = render.get("output") or plan.get("output") or {}
    return {
        "video": record["video"],
        "prompt": record.get("natural_prompt") or "",
        "source_prompt": record.get("source_prompt") or "",
        "family": record["family"],
        "sample": record["sample"],
        "variant": record["variant"],
        "domain_key": render.get("domain_key") or plan.get("domain_key") or "",
        "domain_index": render.get("domain_index", plan.get("domain_index", "")),
        "width": output.get("width", ""),
        "height": output.get("height", ""),
        "fps": output.get("fps", ""),
        "frames": output.get("frames", ""),
        "seed": render.get("seed", plan.get("seed", "")),
        "video_sha256": record["video_sha256"],
    }


def render_metadata_csv(rows: list[dict[str, Any]]) -> bytes:
    """Serialise every published unit into a real CSV (prompts contain newlines)."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in sorted(rows, key=lambda r: (r["family"], r["sample"], str(r["variant"]))):
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def write_row_cache(cache_dir: Path, family: str, rows: list[dict[str, Any]]) -> None:
    """Persist one family's ``metadata.csv`` rows next to the state file."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache_dir / f"{family}.json.tmp.{os.getpid()}"
    tmp.write_text(json.dumps(rows))
    tmp.replace(cache_dir / f"{family}.json")


def read_row_cache(cache_dir: Path) -> list[dict[str, Any]]:
    """Read back every cached family's index rows."""
    rows: list[dict[str, Any]] = []
    if not cache_dir.is_dir():
        return rows
    for name in sorted(os.listdir(cache_dir)):
        if not name.endswith(".json"):
            continue
        cached = read_json(cache_dir / name)
        if isinstance(cached, list):
            rows.extend(cached)
    return rows


def render_readme(
    repo_id: str, per_family: dict[str, int], total: int, complete_families: int
) -> bytes:
    """Build the dataset card, including a live progress line."""
    stamp = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime())
    lines = [
        "---",
        "license: other",
        "task_categories:",
        "  - image-to-video",
        "  - text-to-video",
        "language:",
        "  - en",
        "tags:",
        "  - video-reasoning",
        "  - vbvr",
        "  - blender",
        "  - synthetic",
        "pretty_name: VBVR-Natural 2500",
        "configs:",
        "  - config_name: default",
        "    data_files: metadata.csv",
        "---",
        "",
        "# VBVR-Natural 2500",
        "",
        "Natural-domain re-stagings of VBVR reasoning tasks, rendered in Blender (Cycles).",
        "Each unit re-stages one VBVR bench sample in a natural visual domain while",
        "reconstructing the motion analytically from the stored latent state, so the",
        "answer is preserved by construction rather than estimated from pixels.",
        "",
        "**100 families x 5 samples x 5 natural domain variants = 2,500 videos.**",
        "",
        "## Status",
        "",
        f"- Published units: **{total} / {EXPECTED_UNITS}**",
        f"- Families complete at {UNITS_PER_FAMILY}/{UNITS_PER_FAMILY}: "
        f"**{complete_families} / 100**",
        f"- Last updated: {stamp}",
        "",
        "The render campaign is still running; this repo is updated in per-family",
        "batches as units finish. Videos here are **rendered and geometry-verified**,",
        "but visual and semantic review is a separate, later gate.",
        "",
        "## Layout",
        "",
        "```",
        "metadata.csv                                  # one row per published unit",
        "meta/<family>.jsonl                           # prompts + plan + render + marker",
        "videos/<family>/<sample>/<variant>/video.mp4  # 1024x1024, 50 frames, 10 fps",
        "```",
        "",
        "## Fields",
        "",
        "| column | meaning |",
        "|---|---|",
        "| `video` | path to the clip inside this repo |",
        "| `prompt` | the natural-domain prompt the clip was rendered for |",
        "| `source_prompt` | the original abstract VBVR prompt it re-stages |",
        "| `family` / `sample` | the VBVR generator family and bench sample |",
        "| `variant` | which of the 5 natural domains (0-4) |",
        "| `domain_key` | the named domain, e.g. `g13_terminal` |",
        "",
        "`meta/<family>.jsonl` carries the same rows plus the full Blender `plan.json`,",
        "the `render.json` provenance (Blender version, device, seed, Cycles settings)",
        "and the `complete.json` marker with per-file SHA-256 digests.",
        "",
        "## Per-family unit counts",
        "",
        "| family | units | family | units | family | units | family | units |",
        "|---|---|---|---|---|---|---|---|",
    ]
    families = sorted(per_family)
    for i in range(0, len(families), 4):
        chunk = families[i : i + 4]
        cells: list[str] = []
        for fam in chunk:
            cells += [fam, str(per_family[fam])]
        cells += [""] * (8 - len(cells))
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        f"Generated by `scripts/blender_natural_2500/hf_upload.py` into `{repo_id}`.",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def load_state(path: Path) -> dict[str, Any]:
    """Load the PVC-side publish state, or start an empty one."""
    state = read_json(path)
    if not isinstance(state, dict) or "units" not in state:
        return {"repo": "", "units": {}, "passes": 0}
    return state


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Write the publish state atomically (the PVC is shared)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True))
    tmp.replace(path)


def with_retry(what: str, call, attempts: int = 5):  # noqa: ANN001, ANN201
    """Run a Hub call, retrying with exponential backoff on transient failures."""
    delay = 10.0
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:  # noqa: BLE001 - the Hub raises a wide family
            if attempt == attempts:
                raise
            logger.warning(
                "%s failed (attempt %d/%d): %s - retrying in %.0fs",
                what,
                attempt,
                attempts,
                exc,
                delay,
            )
            time.sleep(delay)
            delay = min(delay * 2, 300.0)
    raise RuntimeError("unreachable")


def head_index(api, repo_id: str) -> dict[str, dict[str, str]]:  # noqa: ANN001
    """Return the ``metadata.csv`` rows currently on the Hub, keyed by video path."""
    from huggingface_hub import hf_hub_download
    from huggingface_hub.utils import EntryNotFoundError

    try:
        path = hf_hub_download(repo_id, "metadata.csv", repo_type="dataset", token=api.token)
    except EntryNotFoundError:
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {row["video"]: row for row in csv.DictReader(fh)}


def guard_against_head(head: dict[str, dict[str, str]], videos: set[str], what: str) -> None:
    """Refuse a write that would drop rows the Hub holds now.

    The dataset was re-laid out after this campaign (owner-review revisions, then the
    audited prompt column at tag ``natural-prompts-v2``). Rebuilding ``metadata.csv`` or a
    family JSONL from this campaign's rows would silently delete the current rows.
    """
    dropped = sorted(set(head) - videos)
    if dropped:
        raise SystemExit(
            f"refusing to write {what}: it would drop {len(dropped)} row(s) now on the Hub "
            f"(e.g. {dropped[:3]}); this uploader predates the current dataset layout"
        )


def head_prompt(head: dict[str, dict[str, str]], video: str, video_sha256: str) -> str:
    """The Hub's prompt for an unchanged video, else ``""``.

    The prompt column is owned by ``scripts/natural_prompts`` (tag ``natural-prompts-v2``);
    a new or re-rendered clip goes up with an empty prompt and gets one from its frames.
    """
    row = head.get(video)
    return row.get("prompt", "") if row and row.get("video_sha256") == video_sha256 else ""


def publish_pass(  # noqa: PLR0913
    api,  # noqa: ANN001
    repo_id: str,
    videos_root: Path,
    state: Path,
    max_families: int,
    dry_run: bool,
) -> PassReport:
    """Scan the PVC and push every family that has unpublished units."""
    from huggingface_hub import CommitOperationAdd

    published = load_state(state)
    head = head_index(api, repo_id)
    units, skipped = scan_units(videos_root, published["units"])
    report = PassReport(skipped_unverified=skipped)

    pending: dict[str, list[Unit]] = {}
    for key, unit in units.items():
        known = published["units"].get(key)
        if known and known.get("video_sha256") == unit.video_sha256:
            continue
        pending.setdefault(unit.family, []).append(unit)

    report.published_total = len(published["units"])
    if not pending:
        logger.info(
            "nothing new: %d/%d units already published (%d unverified on disk)",
            report.published_total,
            EXPECTED_UNITS,
            skipped,
        )
        return report

    families = sorted(pending)
    if max_families:
        families = families[:max_families]
    logger.info(
        "pass: %d families with new units (%d units), %d already published",
        len(families),
        sum(len(pending[f]) for f in families),
        report.published_total,
    )

    for family in families:
        new_units = sorted(pending[family], key=lambda u: (u.sample, u.variant))
        # The family JSONL is rewritten whole, so it must cover every unit of this
        # family that is on disk now - not just the new ones.
        family_units = sorted(
            (u for u in units.values() if u.family == family),
            key=lambda u: (u.sample, u.variant),
        )
        # 5 cold opens per unit on a contended MDS: fan these out too.
        with ThreadPoolExecutor(max_workers=SCAN_THREADS) as pool:
            records = list(pool.map(unit_record, family_units))
        guard_against_head(
            {v: r for v, r in head.items() if r.get("family") == family},
            {r["video"] for r in records},
            f"meta/{family}.jsonl",
        )
        for r in records:
            r["natural_prompt"] = head_prompt(head, r["video"], r["video_sha256"])
        jsonl = ("\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n").encode()

        operations = [
            CommitOperationAdd(
                path_in_repo=u.repo_video_path, path_or_fileobj=str(u.directory / VIDEO_FILE)
            )
            for u in new_units
        ]
        operations.append(
            CommitOperationAdd(path_in_repo=f"meta/{family}.jsonl", path_or_fileobj=jsonl)
        )
        message = (
            f"{family}: +{len(new_units)} units ({len(family_units)}/{UNITS_PER_FAMILY} rendered)"
        )
        if dry_run:
            logger.info("[dry-run] would commit %s (%d ops)", message, len(operations))
        else:
            with_retry(
                f"commit {family}",
                lambda ops=operations, msg=message: api.create_commit(
                    repo_id=repo_id,
                    repo_type="dataset",
                    operations=ops,
                    commit_message=msg,
                ),
            )
            for unit in new_units:
                published["units"][unit.key] = unit.to_dict()
            published["repo"] = repo_id
            save_state(state, published)
            # Cache this family's index rows so rebuilding metadata.csv never has to
            # re-read 2.4k plan.json files off cephfs again.
            write_row_cache(state.parent / "rows", family, [csv_row(r) for r in records])
            logger.info("committed %s", message)
        report.families.append(family)
        report.units += len(new_units)

    if dry_run:
        return report

    # One index commit per pass, after the bytes it describes are already up.
    all_rows = read_row_cache(state.parent / "rows")
    guard_against_head(head, {row["video"] for row in all_rows}, "metadata.csv")
    for row in all_rows:
        row["prompt"] = head_prompt(head, row["video"], row["video_sha256"])
    per_family: dict[str, int] = {}
    for row in all_rows:
        per_family[row["family"]] = per_family.get(row["family"], 0) + 1
    complete_families = sum(1 for n in per_family.values() if n >= UNITS_PER_FAMILY)
    index_ops = [
        CommitOperationAdd(
            path_in_repo="metadata.csv", path_or_fileobj=render_metadata_csv(all_rows)
        ),
        CommitOperationAdd(
            path_in_repo="README.md",
            path_or_fileobj=render_readme(repo_id, per_family, len(all_rows), complete_families),
        ),
    ]
    with_retry(
        "commit index",
        lambda: api.create_commit(
            repo_id=repo_id,
            repo_type="dataset",
            operations=index_ops,
            commit_message=f"index: {len(all_rows)}/{EXPECTED_UNITS} units, "
            f"{complete_families}/100 families complete",
        ),
    )
    published["passes"] = published.get("passes", 0) + 1
    save_state(state, published)
    report.published_total = len(published["units"])
    logger.info(
        "index updated: %d rows, %d/%d units, %d/100 families complete",
        len(all_rows),
        report.published_total,
        EXPECTED_UNITS,
        complete_families,
    )
    return report


def main() -> None:
    """Publish once, or watch the campaign and publish every new family."""
    from huggingface_hub import HfApi

    args = parse_args()
    videos_root = args.root / "videos"
    state = args.state or (args.root / "hf-upload" / "state.json")
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if not token and not args.dry_run:
        raise SystemExit("HF_TOKEN is not set")
    api = HfApi(token=token)

    deadline = time.time() + args.max_hours * 3600
    while True:
        report = publish_pass(
            api, args.repo, videos_root, state, args.max_families_per_pass, args.dry_run
        )
        logger.info("pass report %s", json.dumps(report.to_dict()))
        if not args.watch or args.dry_run:
            return
        if report.published_total >= EXPECTED_UNITS:
            logger.info("all %d units published - done", EXPECTED_UNITS)
            return
        if time.time() >= deadline:
            logger.info("max-hours reached with %d units published", report.published_total)
            return
        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    main()
