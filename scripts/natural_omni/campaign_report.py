"""Incremental, API-free campaign gallery and evidence-backed domain usage accounting."""

# Embedded HTML/CSS stays readable as complete elements and selectors.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import html
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from .campaign_revision import history as revision_history

DEFAULT_ROOT = Path("outputs/natural-omni-500x5-v1")
VERSION = "campaign-gallery-v6"


def read(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {} if default is None else default


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def duplicate_groups(sources: list[dict], outputs: list[dict]) -> dict:
    """Report byte identity without collapsing benchmark IDs or seed candidates."""
    native, generated, within = defaultdict(list), defaultdict(list), defaultdict(list)
    for source in sources:
        if source.get("source_sha256"):
            native[source["source_sha256"]].append(
                {"family": source["family"], "sample": source["sample"]}
            )
    for output in outputs:
        if output.get("sha256"):
            generated[output["sha256"]].append(output)
            within[(output["family"], output["sample"], output["sha256"])].append(output)
    return {
        "policy": "Retain every original sample ID and every seed even when media bytes repeat.",
        "current_outputs_with_reported_hash": sum(len(v) for v in generated.values()),
        "unique_reported_output_hashes": len(generated),
        "original_source_groups": [
            {"sha256": sha, "members": members}
            for sha, members in native.items()
            if len(members) > 1
        ],
        "within_source_output_groups": [
            {"sha256": key[2], "members": members}
            for key, members in within.items()
            if len(members) > 1
        ],
        "across_source_output_groups": [
            {"sha256": sha, "members": members}
            for sha, members in generated.items()
            if len({(m["family"], m["sample"]) for m in members}) > 1
        ],
    }


def file_hash(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(part)
    return result.hexdigest()


def write_changed(path: Path, text: str) -> bool:
    """Avoid touching unchanged Ceph files; unique temporary names prevent writer collisions."""
    if path.exists() and path.read_text() == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(text)
    temporary.replace(path)
    return True


def write_json(path: Path, value) -> bool:
    return write_changed(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def safe_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Artifact path escapes campaign root: {relative}")
    return path


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def link(path: str, label: str, prefix: str = "../") -> str:
    return f'<a href="{esc(prefix + quote(path, safe="/"))}">{esc(label)}</a>'


STYLE = """
:root{color-scheme:light;font:16px/1.5 system-ui,sans-serif;background:#f4f2ed;color:#202522}
[hidden]{display:none!important}
body{margin:0}main{max-width:1560px;margin:auto;padding:22px}a{color:#075b78}
h1,h2,h3,p{margin:0 0 12px}h1{font-size:1.8rem}h2{font-size:1.35rem}h3{font-size:1rem}
.muted{color:#59635e}.notice{padding:14px;background:#fff5d9;border-left:4px solid #b47712}
.counts,.grid,.family-grid{display:grid;gap:14px}.counts{grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin:20px 0}
.metric,.card,details.sample,.family-card{background:#fff;border:1px solid #d5dbd6;border-radius:10px;padding:14px}
.metric strong{display:block;font-size:1.35rem}.grid{grid-template-columns:repeat(auto-fit,minmax(275px,1fr))}
.family-grid{grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}.family-card img{width:100%;max-height:150px;object-fit:contain;background:#111}
video,.reference{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#171c1b;border-radius:5px}
.placeholder{display:flex;aspect-ratio:16/9;align-items:center;justify-content:center;background:#edf0eb;color:#657066;border-radius:5px;padding:0 12px;text-align:center}
.media-error{padding:10px;background:#fff2dd;color:#725019}.media-error[hidden]{display:none}
summary{cursor:pointer;font-weight:650;padding:7px 0}details.sample{margin:18px 0}details.sample>summary{font-size:1.15rem}
.card p,.card ul{font-size:.88rem;margin:8px 0}.card ul{padding-left:18px}.badge{display:inline-block;padding:3px 8px;border-radius:5px;background:#e6edf0;margin:3px}
.good{background:#d9efdf;color:#235a35}.bad{background:#ffe5df;color:#773022}.best{outline:3px solid #4d8190}.source-row{margin-bottom:14px}
.evidence{margin-top:12px;font-size:.9rem}.evidence a{margin-right:12px}code{overflow-wrap:anywhere;font-size:.8rem}nav{margin-bottom:15px}
input{font:inherit;padding:10px;border:1px solid #bbc5bc;border-radius:6px;width:min(500px,90%);margin:15px 0}
.actions{display:flex;gap:12px;flex-wrap:wrap;margin:15px 0}button{font:inherit;padding:7px 12px;border:1px solid #9baba2;border-radius:5px;background:white;cursor:pointer}
"""
SCRIPT = """
document.querySelectorAll('video').forEach(v=>{
 v.addEventListener('play',()=>document.querySelectorAll('video').forEach(o=>{if(o!==v)o.pause()}));
 v.addEventListener('error',()=>{const e=v.parentElement.querySelector('.media-error');if(e)e.hidden=false});
});
document.querySelectorAll('img').forEach(im=>im.addEventListener('error',()=>{
 im.hidden=true;const e=document.createElement('p');e.className='media-error';
 e.textContent='Preview has not reached this mirror yet. Use the artifact link or reload after synchronization.';im.after(e);
}));
const search=document.querySelector('#family-search');if(search)search.addEventListener('input',()=>{
 const q=search.value.toLowerCase();document.querySelectorAll('.family-card').forEach(c=>c.hidden=!c.textContent.toLowerCase().includes(q));
});
document.querySelectorAll('[data-open-samples]').forEach(b=>b.addEventListener('click',()=>
 document.querySelectorAll('details.sample').forEach(d=>d.open=b.dataset.openSamples==='true')));
"""


def page(title: str, body: str) -> str:
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)}</title><style>{STYLE}</style></head><body><main>{body}"
        f"</main><script>{SCRIPT}</script></body></html>\n"
    )


def video_card(
    video: str | None, poster: str | None, title: str, prefix="../", missing="Video pending"
) -> str:
    if not video:
        return f'<h3>{esc(title)}</h3><div class="placeholder">{esc(missing)}</div>'
    poster_attribute = f' poster="{esc(prefix + quote(poster, safe="/"))}"' if poster else ""
    return (
        f'<h3>{esc(title)}</h3><video controls preload="none" playsinline{poster_attribute} '
        f'aria-label="{esc(title)}"><source src="{esc(prefix + quote(video, safe="/"))}" '
        'type="video/mp4"></video><p class="media-error" hidden>'
        "This video is not available on the current mirror yet. Try the direct MP4 link after synchronization."
        f"</p><p>{link(video, 'Open MP4', prefix)}</p>"
    )


def derived_policy() -> dict:
    from . import annotation_geometry

    return {
        "policy_sha256": annotation_geometry.policy_identity()["policy_sha256"],
        "decision_implementation_sha256": file_hash(
            Path(__file__).with_name("selection_review.py")
        ),
        "manual_veto_implementation_sha256": file_hash(Path(__file__).with_name("manual_veto.py")),
    }


def manual_veto_index(root: Path) -> dict:
    """Hash sparse authored veto records/proofs, never scan or decode campaign videos."""
    directory = root / "manual-review-vetoes"
    if not directory.is_dir():
        return {}
    records = {}
    for path in sorted(directory.rglob("*.json")):
        relative = str(path.relative_to(root))
        safe_path(root, relative)
        record = {"sha256": file_hash(path), "evidence_sha256": {}}
        try:
            for proof in read(path).get("evidence", []):
                target = safe_path(root, proof["path"])
                record["evidence_sha256"][proof["path"]] = (
                    file_hash(target) if target.is_file() else None
                )
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            record["error"] = str(exc)
        records[relative] = record
    return records


def publication_review_identity(
    root: Path, policy: dict | None = None, vetoes: dict | None = None
) -> dict:
    return {
        **(policy or derived_policy()),
        "manual_veto_files": manual_veto_index(root) if vetoes is None else vetoes,
    }


def gallery_manual_veto(
    root: Path,
    item: dict,
    seed: int,
    video_hash: str,
    reference_hash: str | None,
    policy: dict,
    vetoes: dict,
) -> dict:
    """Conservative metadata check using recorded media hashes; full validation is delivery's job."""
    from . import manual_veto

    path = manual_veto.path_for(root, item, {"seed": seed, "video_sha256": video_hash})
    relative = str(path.relative_to(root))
    indexed = vetoes.get(relative)
    result = {
        "status": "absent",
        "veto_file": relative,
        "veto_sha256": None,
        "evidence": [],
        "issues": [],
    }
    if indexed is not None:
        value = read(path)
        if (
            indexed.get("error")
            or value.get("version") != manual_veto.VERSION
            or value.get("disposition") != "reject"
        ):
            raise ValueError("Manual record is invalid or is not a rejection")
        for key, expected in (
            ("family", item["family"]),
            ("sample", item["sample"]),
            ("seed", seed),
            ("video_sha256", video_hash),
        ):
            if value.get(key) != expected:
                raise ValueError("Manual rejection identity is stale")
        if (
            any(
                not re.fullmatch(r"[a-f0-9]{64}", value.get(key, ""))
                for key in ("source_native_sha256", "reference_sha256", "video_sha256")
            )
            or not value.get("reviewer")
            or not value.get("observed_at_utc")
        ):
            raise ValueError("Manual rejection lacks exact provenance")
        result.update(veto_sha256=indexed["sha256"], status="not_applicable")
        if (
            value["source_native_sha256"] == item.get("source_sha256")
            and value["reference_sha256"] == reference_hash
        ):
            issues, proofs = value.get("issues"), value.get("evidence")
            if (
                not issues
                or not proofs
                or any(
                    issue.get("severity") not in {"major", "critical"}
                    or not issue.get("observation")
                    or not 0 <= issue["start_s"] <= issue["end_s"]
                    for issue in issues
                )
            ):
                raise ValueError("Manual rejection lacks concrete defects and proof")
            if any(
                indexed["evidence_sha256"].get(proof["path"]) != proof["sha256"] for proof in proofs
            ):
                raise ValueError("Manual rejection supporting evidence changed")
            result.update(status="applied", evidence=proofs, issues=issues)
    result["pins"] = {
        "manual_veto_sha256": result["veto_sha256"],
        "manual_veto_status": result["status"],
        "manual_veto_evidence_sha256": {p["path"]: p["sha256"] for p in result["evidence"]},
        "manual_veto_implementation_sha256": policy["manual_veto_implementation_sha256"],
    }
    return result


def derived_candidate(
    root: Path, entry: dict, candidate: dict, item: dict, policy: dict, vetoes: dict | None = None
) -> dict:
    """Read small existing evidence only: never decode media or rewrite provider/derived files."""
    if not candidate.get("review") or not candidate.get("video"):
        return {}
    try:
        review_path = safe_path(root, candidate["review"])
        assessment_path = review_path.parent / "assessment-with-annotation-geometry.json"
        measurement_path = review_path.parent / "annotation-geometry.json"
        raw, assessed, measured = read(review_path), read(assessment_path), read(measurement_path)
        inputs = assessed["inputs"]
        response = read(safe_path(root, str(Path(candidate["video"]).parent / "response.json")))
        expected = {
            **policy,
            "provider_review_sha256": file_hash(review_path),
            "candidate_sha256": response.get("output_sha256"),
            "source_native_sha256": item.get("source_sha256"),
            "source_actual_sha256": item.get("source_sha256"),
            "active_box": item.get("box"),
        }
        reference = read(
            root / "generation-specs" / entry["family"] / (entry["sample"] + ".json")
        ).get("reference_sha256")
        if reference is not None and raw["evidence"].get("reference_sha256") != reference:
            return {}
        reference = reference or raw["evidence"].get("reference_sha256")
        manual = gallery_manual_veto(
            root,
            item,
            candidate["seed"],
            expected["candidate_sha256"],
            reference,
            policy,
            manual_veto_index(root) if vetoes is None else vetoes,
        )
        expected.update(manual["pins"])
        supplement = root / "inputs" / entry["family"] / entry["sample"] / "recovered-geometry.json"
        expected["supplement_sha256"] = file_hash(supplement) if supplement.is_file() else None
        if supplement.is_file():
            source_artifact = read(supplement).get("measurement_artifact")
            source_measurement = safe_path(root, source_artifact) if source_artifact else None
            expected["measurement_sha256"] = (
                file_hash(source_measurement)
                if source_measurement and source_measurement.is_file()
                else None
            )
        evidence = raw["evidence"]
        measurement_sha = file_hash(measurement_path)
        if (
            response.get("status") != "completed"
            or not expected["candidate_sha256"]
            or any(inputs.get(key) != value for key, value in expected.items())
            or evidence.get("source_sha256") != item.get("padded_sha256")
            or evidence.get("source_prompt_sha256") != digest(item.get("source_prompt"))
            or evidence.get("candidate_sha256")
            != {str(candidate["seed"]): expected["candidate_sha256"]}
            or measured.get("inputs") != inputs
            or assessed.get("measurement_sha256") != measurement_sha
            or assessed.get("measurement_artifact") != str(measurement_path.relative_to(root))
            or assessed.get("provider_review_preserved") is not True
        ):
            return {}
        geometry = assessed["decision"]["technical"]["annotation_geometry"]
        if (
            geometry.get("measurement_sha256") != measurement_sha
            or geometry.get("policy_sha256") != policy["policy_sha256"]
        ):
            return {}
        effective_manual = assessed["decision"]["technical"].get("manual_veto", {})
        if any(
            effective_manual.get(key) != manual[key]
            for key in ("status", "veto_file", "veto_sha256", "evidence", "issues")
        ) or (manual["status"] == "applied" and assessed["decision"].get("automated_acceptance")):
            return {}
        return {
            "assessment": str(assessment_path.relative_to(root)),
            "assessment_sha256": file_hash(assessment_path),
            "measurement": str(measurement_path.relative_to(root)),
            "measurement_sha256": measurement_sha,
            "decision": assessed["decision"],
            "geometry_status": assessed.get("geometry_status"),
            "geometry_veto": assessed.get("geometry_veto"),
            "candidate_sha256": expected["candidate_sha256"],
            "manual_veto": manual,
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def checked_selection(
    root: Path,
    entry: dict,
    seeds: list[int],
    derived: dict | None = None,
    policy: dict | None = None,
) -> tuple[dict, str]:
    """Use only the controller-published selection for the same five current candidate paths."""
    if not entry.get("selection"):
        return {}, "Specialist comparison pending."
    value = read(safe_path(root, entry["selection"]))
    if not value:
        return {}, "Selection report is pending synchronization."
    candidates = {c["seed"]: c.get("video") for c in entry["candidates"]}
    ranking = value.get("ranking", [])
    if (
        len(ranking) != 5
        or {r.get("seed") for r in ranking} != set(seeds)
        or any(
            not candidates.get(r["seed"]) or r.get("video") != candidates[r["seed"]]
            for r in ranking
        )
        or value.get("family") != entry["family"]
        or value.get("sample") != entry["sample"]
    ):
        return (
            {},
            "Selection is stale or incomplete for the current five candidates; no winner is shown.",
        )
    if (
        value.get("best_available") not in ranking
        or (
            value.get("accepted_best") is not None
            and (
                value["accepted_best"] not in ranking
                or not value["accepted_best"].get("automated_acceptance")
                or value["accepted_best"] != value["best_available"]
            )
        )
        or value.get("all_failed_acceptance")
        != (not any(r.get("automated_acceptance") for r in ranking))
    ):
        return {}, "Selection publication is inconsistent; no winner is shown."
    policy = policy or derived_policy()
    if derived is None:
        item = next(
            (
                s
                for s in read(root / "manifest.json").get("samples", [])
                if (s["family"], s["sample"]) == (entry["family"], entry["sample"])
            ),
            {},
        )
        derived = {
            c["seed"]: derived_candidate(root, entry, c, item, policy) for c in entry["candidates"]
        }
    pins = {
        str(seed): {
            key: derived[seed][key]
            for key in ("assessment", "assessment_sha256", "measurement_sha256")
        }
        for seed in seeds
        if derived.get(seed)
    }
    if (
        len(pins) != 5
        or value.get("derived_measurements")
        != {"policy_sha256": policy["policy_sha256"], "candidates": pins}
        or any(
            r.get("video_sha256") != derived[r["seed"]]["candidate_sha256"]
            or (
                r.get("automated_acceptance")
                and not derived[r["seed"]]["decision"].get("automated_acceptance")
            )
            for r in ranking
            if derived.get(r["seed"])
        )
    ):
        return (
            {},
            "Derived geometry review is pending or stale; no current acceptance or winner is shown.",
        )
    return value, ""


def delivery_panel(root: Path, review_identity: dict | None = None) -> str:
    status = read(root / "delivery/finisher-status.json")
    fragments = []
    if status:
        state = status.get("status", "pending")
        label = "Final delivery failed" if state == "failed" else "Final delivery: " + state
        fragments.append(
            f'<p class="notice">{esc(label)}. '
            + esc(status.get("error") or status.get("reason", ""))
            + " "
            + link("delivery/finisher-status.json", "Status and diagnostics", "")
        )
        if status.get("log"):
            safe_path(root, status["log"])
            fragments.append(link(status["log"], "Retained delivery log", ""))
        fragments.append("</p>")
        if state != "completed":
            return "".join(fragments)
    archives = read(root / "delivery/archives.json")
    if not archives.get("manifest_sha256") or not archives.get("state_sha256"):
        return "".join(fragments)
    if (
        archives["manifest_sha256"] != file_hash(root / "manifest.json")
        or archives["state_sha256"] != file_hash(root / "campaign-state.json")
        or archives.get("selected_sources") != 500
        or archives.get("current_seed_videos") != 2500
        or archives.get("review_publication_identity")
        != (review_identity or publication_review_identity(root))
    ):
        fragments.append(
            '<p class="muted">Earlier archives do not match the current campaign snapshot; '
            "current download links are withheld.</p>"
        )
        return "".join(fragments)
    for key, filename in (("selected", "selected-500.zip"), ("all_candidates", "all-2500.zip")):
        artifact = archives.get(key, {})
        path = root / "delivery" / filename
        if (
            artifact.get("path") != filename
            or artifact.get("zip_crc_passed") is not True
            or not path.is_file()
            or path.stat().st_size != artifact.get("bytes")
        ):
            return "".join(fragments)
    fragments.append(
        '<section class="card"><h2>Completed video archives</h2><p>'
        + link("delivery/selected-500.zip", "Download 500 best-available videos", "")
        + link(
            "delivery/all-2500.zip",
            "Download all 2,500 current candidates and retained history",
            "",
        )
        + link("delivery/acceptance-manifest.json", "Acceptance manifest", "")
        + link("delivery/archives.json", "Archive SHA256 and integrity records", "")
        + f"</p><p>{esc(archives.get('accepted_best_count', 'unreported'))}/500 best-available "
        "videos pass automated acceptance. Rejected best-available videos remain included; "
        "automated acceptance is not benchmark certification.</p></section>"
    )
    return "".join(fragments)


def family_page(
    root: Path,
    family: str,
    entries: list[dict],
    items: dict,
    seeds: list[int],
    policy: dict | None = None,
    vetoes: dict | None = None,
) -> tuple[str, dict, list[dict]]:
    first = items[(family, entries[0]["sample"])]
    domain = first.get("natural_domain", {})
    body = [
        '<nav><a href="../index.html">← All families</a></nav>',
        f"<h1>{esc(family)} · {esc(domain.get('title', first['task']))}</h1>",
        f"<p>{esc(domain.get('scene', ''))}</p>",
        '<p class="notice">Best available is a comparison winner, even when every seed fails. '
        "Passing automated review is separate from benchmark certification.</p>",
        '<div class="actions"><button data-open-samples="true">Show all five samples</button>'
        '<button data-open-samples="false">Collapse samples</button>'
        '<button onclick="location.reload()">Refresh progress</button></div>',
    ]
    family_counts = Counter()
    output_hashes = []
    policy = policy or derived_policy()
    vetoes = manual_veto_index(root) if vetoes is None else vetoes
    for index, entry in enumerate(entries):
        number = entry["sample"]
        item = items[(family, number)]
        derived = {
            c["seed"]: derived_candidate(root, entry, c, item, policy, vetoes)
            for c in entry["candidates"]
        }
        selection, pending = checked_selection(root, entry, seeds, derived, policy)
        best = selection.get("best_available", {})
        accepted = selection.get("accepted_best")
        family_counts["videos"] += sum(bool(c.get("video")) for c in entry["candidates"])
        family_counts["references"] += bool(entry.get("reference"))
        family_counts["selections"] += bool(selection)
        family_counts["accepted_best"] += bool(accepted)
        family_counts["all_failed_acceptance"] += bool(selection.get("all_failed_acceptance"))
        opened = " open" if index == 0 else ""
        body.append(
            f'<details class="sample" id="sample-{esc(number)}"{opened}>'
            f"<summary>Sample {esc(number)} · {sum(bool(c.get('video')) for c in entry['candidates'])}/5 videos</summary>"
        )
        if selection.get("all_failed_acceptance"):
            body.append('<p class="badge bad">All five failed automated acceptance</p>')
        if best:
            body.append(f'<p class="badge">Best available: seed {best["seed"]}</p>')
        if accepted:
            body.append(
                f'<p class="badge good">Passes automated review: seed {accepted["seed"]}</p>'
            )
        if pending:
            body.append(f'<p class="muted">{esc(pending)}</p>')
        source = "source/" + item["source_prefix"] + "/ground_truth.mp4"
        input_dir = f"inputs/{family}/{number}"
        body.append(
            '<div class="grid source-row"><section class="card">'
            + video_card(source, input_dir + "/first.png", "Original abstract source")
            + f"<p>{esc(item.get('source_prompt', ''))}</p>"
            + f"<p>Native source SHA256: <code>{esc(item.get('source_sha256', 'pending'))}</code></p>"
            + f"<p>{link(input_dir + '/qa/timeline.jpg', 'Source timeline')}"
            + f" · {link(input_dir + '/qa/final.png', 'Actual final frame')}</p></section>"
        )
        reference = entry.get("reference")
        if reference:
            safe_path(root, reference)
            directory = str(Path(reference).parent)
            body.append(
                '<section class="card"><h3>Natural appearance reference</h3>'
                f'<img class="reference" src="../{esc(quote(reference, safe="/"))}" '
                'loading="lazy" alt="Actual selected natural opening reference">'
                "<p>Same reference and event prompt for all five seeds.</p>"
                + "<p>"
                + link(reference, "Open image")
                + " · "
                + link(directory + "/prompt.txt", "Exact image prompt")
                + " · "
                + link(directory + "/request.json", "Image request and input hashes")
                + " · "
                + link(directory + "/response.json", "Image response and output hash")
                + "</p></section>"
            )
        else:
            body.append(
                '<section class="card"><h3>Natural appearance reference</h3>'
                '<div class="placeholder">Reference pending</div></section>'
            )
        body.append('</div><div class="grid">')
        ranking = {r["seed"]: r for r in selection.get("ranking", [])}
        sample_hashes = defaultdict(list)
        for candidate in entry["candidates"]:
            seed = candidate["seed"]
            video = candidate.get("video")
            directory = str(Path(video).parent) if video else None
            if video:
                safe_path(root, video)
            ranked = ranking.get(seed, {})
            output_hash = ranked.get("video_sha256")
            if video and not output_hash:
                response = read(safe_path(root, str(Path(video).parent / "response.json")))
                if response.get("status") == "completed":
                    output_hash = response.get("output_sha256")
            if output_hash:
                output_hashes.append(
                    {
                        "family": family,
                        "sample": number,
                        "seed": seed,
                        "video": video,
                        "sha256": output_hash,
                    }
                )
                sample_hashes[output_hash].append(seed)
            css = "card best" if best.get("seed") == seed else "card"
            body.append(
                f'<section class="{css}">'
                + video_card(
                    video, directory + "/qa/first.png" if directory else None, f"Seed {seed}"
                )
            )
            if ranked:
                body.append(
                    f"<p>Rank {ranked['rank']} · fidelity {ranked.get('fidelity_score', '—')} "
                    f"· realism {ranked.get('realism_score', '—')}</p>"
                )
                failures = ranked.get("critical_failures", []) + ranked.get(
                    "critical_uncertainties", []
                )
                if failures:
                    body.append(
                        "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in failures[:4]) + "</ul>"
                    )
                body.append(
                    f"<p>Video SHA256: <code>{esc(ranked.get('video_sha256', ''))}</code></p>"
                )
            if candidate.get("review"):
                body.append(
                    "<p>"
                    + link(candidate["review"], "Original specialist candidate review")
                    + "</p>"
                )
                effective = derived.get(seed)
                if effective:
                    body.append(
                        "<p>"
                        + link(effective["assessment"], "Effective review with geometry checks")
                        + " · "
                        + link(effective["measurement"], "Measured annotation geometry")
                        + f"</p><p>Geometry evidence: {esc(effective['geometry_status'])}. "
                        + (
                            "Measured error vetoes acceptance."
                            if effective["geometry_veto"]
                            else "This check does not certify task correctness."
                        )
                        + "</p>"
                    )
                    manual = effective["manual_veto"]
                    if manual["status"] == "applied":
                        body.append(
                            '<p class="badge bad">Rejected by pinned manual evidence</p><p>'
                            + link(manual["veto_file"], "Exact-media rejection record")
                            + " ".join(
                                link(proof["path"], "Supporting evidence")
                                for proof in manual["evidence"]
                            )
                            + "</p><ul>"
                            + "".join(
                                f"<li>{esc(issue['observation'])}</li>"
                                for issue in manual["issues"]
                            )
                            + "</ul>"
                        )
                else:
                    body.append(
                        '<p class="muted">Derived geometry review pending or stale; raw review is retained without an acceptance claim.</p>'
                    )
            elif video:
                body.append('<p class="muted">Specialist review pending.</p>')
            if candidate.get("inventory"):
                body.append(
                    "<p>" + link(candidate["inventory"], "Unanchored candidate inventory") + "</p>"
                )
            if directory:
                body.append(
                    '<details class="evidence"><summary>Prompts, frames and request evidence</summary><p>'
                    + link(directory + "/prompt.txt", "Exact video prompt")
                    + link(directory + "/response.json", "Response and output hash")
                    + link(directory + "/qa/timeline.jpg", "Timeline")
                    + link(directory + "/qa/final.png", "Actual final frame")
                    + link(directory + "/qa/verification.json", "Decode and timing checks")
                )
                if item.get("video_edit_eligible", True):
                    body.append(link(directory + "/request.json", "Video request and input hashes"))
                else:
                    body.append(
                        link(directory + "/assembly.json", "Complete-source segment assembly")
                    )
                body.append("</p></details>")
            body.append("</section>")
        repeats = [values for values in sample_hashes.values() if len(values) > 1]
        if repeats:
            body.append(
                '<p class="notice">Byte-identical generated outputs: '
                + esc("; ".join("seeds " + ", ".join(map(str, values)) for values in repeats))
                + ". Every requested seed is retained; changing the seed does not guarantee unique media.</p>"
            )
        body.append(
            '</div><p class="evidence">'
            + link(f"generation-specs/{family}/{number}.json", "Frozen shared inputs and hashes")
            + link(f"inputs/{family}/{number}/prompt.txt", "Original task instructions")
        )
        if entry.get("selection"):
            body.append(link(entry["selection"], "Full best-of-five selection"))
        if selection.get("comparison"):
            body.append(link(selection["comparison"], "Independent comparative review"))
        body.append("</p>")
        revisions = entry.get("_input_revisions", [])
        if revisions:
            body.append(
                '<details class="evidence"><summary>Superseded attempts — retained history</summary>'
                "<p>These earlier attempts do not count toward the current five seeds. "
                "Their original responses, prompts and outcomes are retained.</p>"
            )
            for record in revisions:
                body.append(
                    f"<h3>Input revision {record['revision']:03d}</h3>"
                    f"<p>{esc(record['reason'])} {esc(record['input_change'])}</p><p>"
                    + link(record["record_path"], "Immutable revision and original hashes")
                    + link(
                        record["archive"] + "/evidence/" + record["evidence_name"],
                        "Defect evidence",
                    )
                    + link(record["archive"] + "/snapshots/" + record["old_plan"], "Exact old plan")
                    + link(
                        record["archive"] + "/snapshots/" + record["old_reference"],
                        "Exact old reference",
                    )
                    + '</p><div class="grid">'
                )
                for attempt in record["attempts"]:
                    if attempt.get("previously_superseded"):
                        continue
                    directory = attempt["directory"]
                    label = f"Superseded seed {attempt['seed']} · attempt {attempt['attempt']}"
                    if attempt.get("chunk"):
                        label += f" · segment {attempt['chunk']}"
                    body.append(
                        '<section class="card">'
                        + video_card(
                            attempt.get("video"),
                            directory + "/qa/first.png",
                            label,
                            missing="No video artifact retained",
                        )
                        + f"<p>Retained outcome: {esc(attempt['retained_outcome'])}. "
                        f"Provider status: {esc(attempt.get('provider_status') or 'not recorded')}.</p>"
                        + "<p>"
                        + link(directory + "/response.json", "Unchanged original response")
                        + link(directory + "/request.json", "Original request")
                        + link(directory + "/prompt.txt", "Exact original prompt")
                        + link(directory + "/superseded.json", "Explicit supersession marker")
                        + "</p></section>"
                    )
                body.append("</div>")
            body.append("</details>")
        body.append("</details>")
    return (
        page(family + " · five-seed natural videos", "".join(body)),
        dict(family_counts),
        output_hashes,
    )


def report(root: Path) -> dict:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "gallery.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _report_locked(root)


def _report_locked(root: Path) -> dict:
    manifest = read(root / "manifest.json")
    if not manifest.get("samples"):
        write_changed(
            root / "index.html",
            page(
                "Natural video campaign",
                "<h1>Natural video campaign</h1>"
                "<p>Source preparation is running. Family previews appear after the manifest is ready.</p>",
            ),
        )
        return {"status": "waiting_for_manifest", "family_pages_written": 0}
    state = read(root / "campaign-state.json")
    retained_history = revision_history(root)
    revisions_by_source = defaultdict(list)
    for revision in retained_history["revisions"]:
        revisions_by_source[(revision["family"], revision["sample"])].append(revision)
    seeds = manifest.get("seeds", [101, 202, 303, 404, 505])
    items = {(s["family"], s["sample"]): s for s in manifest["samples"]}
    records = {(s["family"], s["sample"]): s for s in state.get("samples", [])}
    groups = defaultdict(list)
    for key, item in items.items():
        if not re.fullmatch(r"[GO]-\d+", key[0]) or not re.fullmatch(r"\d{5}", key[1]):
            raise ValueError("Unsafe family or sample identifier in manifest")
        records.setdefault(
            key,
            {
                "family": key[0],
                "sample": key[1],
                "task": item["task"],
                "domain_id": item.get("natural_domain", {}).get("domain_id"),
                "reference": None,
                "selection": None,
                "candidates": [{"seed": seed, "video": None, "review": None} for seed in seeds],
            },
        )
        groups[key[0]].append(records[key])
        if revisions_by_source[key]:
            records[key]["_input_revisions"] = revisions_by_source[key]
            # A delayed state mirror must not restore an explicitly superseded video as current.
            old_directories = {
                a["directory"] for r in revisions_by_source[key] for a in r["attempts"]
            }
            for candidate in records[key]["candidates"]:
                if (
                    candidate.get("video")
                    and str(Path(candidate["video"]).parent) in old_directories
                ):
                    candidate["video"] = candidate["inventory"] = candidate["review"] = None
            selected_reference = root / "selections" / key[0] / (key[1] + ".json")
            if not selected_reference.exists():
                records[key]["reference"] = None
    cache_path = root / "gallery-state.json"
    cache = read(cache_path)
    prior = cache.get("families", {}) if cache.get("version") == VERSION else {}
    policy = derived_policy()
    vetoes = manual_veto_index(root)
    family_states = {}
    writes = 0
    for family, entries in sorted(groups.items()):
        entries.sort(key=lambda s: s["sample"])
        # State references are controller-validated. Include tiny published-selection file stats
        # so delayed mirror arrival or selection replacement triggers only that family's render.
        selection_stats = []
        for entry in entries:
            small_artifacts = [entry["selection"]] if entry.get("selection") else []
            for candidate in entry["candidates"]:
                if candidate.get("review"):
                    directory = Path(candidate["review"]).parent
                    small_artifacts.extend(
                        str(directory / name)
                        for name in (
                            "review.json",
                            "assessment-with-annotation-geometry.json",
                            "annotation-geometry.json",
                        )
                    )
                    if candidate.get("video"):
                        small_artifacts.append(
                            str(Path(candidate["video"]).parent / "response.json")
                        )
            supplement = f"inputs/{family}/{entry['sample']}/recovered-geometry.json"
            small_artifacts.append(supplement)
            if (root / supplement).exists():
                measurement = read(root / supplement).get("measurement_artifact")
                if measurement:
                    small_artifacts.append(measurement)
            for relative in small_artifacts:
                path = safe_path(root, relative)
                st = path.stat() if path.exists() else None
                selection_stats.append(
                    (relative, st.st_mtime_ns, st.st_size) if st else (relative, None)
                )
        signature = digest(
            [
                entries,
                [items[(family, e["sample"])] for e in entries],
                selection_stats,
                policy,
                {key: value for key, value in vetoes.items() if Path(key).parts[1] == family},
            ]
        )
        previous = prior.get(family, {})
        output = root / "families" / (family + ".html")
        if previous.get("signature") == signature and output.exists():
            family_states[family] = previous
            continue
        rendered, counts, output_hashes = family_page(
            root, family, entries, items, seeds, policy, vetoes
        )
        writes += write_changed(output, rendered)
        family_states[family] = {
            "signature": signature,
            "counts": counts,
            "output_hashes": output_hashes,
        }
    totals = Counter()
    for family in family_states.values():
        totals.update(family["counts"])
    duplicates = duplicate_groups(
        list(items.values()),
        [output for f in family_states.values() for output in f.get("output_hashes", [])],
    )
    write_json(root / "media-duplicates.json", duplicates)
    counts = state.get("counts", {})
    expected = len(items) * len(seeds)
    updated = state.get("updated_unix")
    timestamp = (
        dt.datetime.fromtimestamp(updated, dt.timezone.utc).isoformat()
        if updated
        else "Waiting for first controller snapshot"
    )
    body = [
        "<h1>VBVR natural videos · 500 sources × 5 seeds</h1>",
        "<p>Open a family to compare each original source, its natural reference and all five generated videos.</p>",
        '<p class="notice">These are diagnostic candidates. Best available does not mean accepted. '
        "Automated acceptance is not benchmark certification; all five seeds may fail.</p>",
        f'<p class="muted">Controller snapshot: {esc(timestamp)}. Refresh to see newly synchronized results.</p>',
        '<div class="counts">',
    ]
    body.insert(-1, delivery_panel(root, publication_review_identity(root, policy, vetoes)))
    if state.get("paused_for_input_revision"):
        paused = state["paused_for_input_revision"]
        body.insert(
            -1,
            f'<p class="notice">Paused for input revision: {esc(paused["family"])} / '
            f"{esc(paused['sample'])}. Its current pointers were cleared. "
            "Other source coverage retains the timestamp of the previous controller snapshot.</p>",
        )
    if retained_history["superseded_attempt_count"]:
        body.insert(
            -1,
            f"<p>{retained_history['superseded_candidate_output_count']} superseded candidate "
            f"videos and {retained_history['superseded_attempt_count']} earlier attempts are "
            "retained separately in family histories; they do not count toward the current 2,500.</p>",
        )
    for label, value, target in [
        ("Source plans", counts.get("plans", 0), len(items)),
        ("Independent source contracts", counts.get("source_contracts", 0), len(items)),
        ("Natural references", counts.get("references", totals["references"]), len(items)),
        ("Videos", counts.get("videos", totals["videos"]), expected),
        ("Candidate reviews", counts.get("candidate_reviews", 0), expected),
        ("Independent candidate inventories", counts.get("candidate_inventories", 0), expected),
        ("Five-seed selections", totals["selections"], len(items)),
        ("Best passes automated review", totals["accepted_best"], len(items)),
        ("All five rejected", totals["all_failed_acceptance"], len(items)),
    ]:
        body.append(f'<div class="metric"><strong>{value}/{target}</strong>{esc(label)}</div>')
    body.append(
        '</div><p class="evidence">'
        + link("campaign-state.json", "Progress and blocked jobs", "")
        + link("domain-catalog.json", "Frozen family domain plans", "")
        + link("manifest.json", "Source manifest and hashes", "")
        + link("domain-use-events.jsonl", "Actual domain-use events", "")
        + link("media-duplicates.json", "Identical output and original-source groups", "")
        + (
            link("revisions/index.json", "Input revisions and retained history", "")
            if retained_history["revisions"]
            else ""
        )
        + '</p><input id="family-search" type="search" aria-label="Find a family" '
        'placeholder="Find family, task or natural setting"><div class="family-grid">'
    )
    for index, (family, entries) in enumerate(sorted(groups.items())):
        first = items[(family, entries[0]["sample"])]
        domain = first.get("natural_domain", {})
        count = family_states[family]["counts"]
        target = "families/" + family + ".html"
        poster = next(
            (e["reference"] for e in entries if e.get("reference")),
            f"inputs/{family}/{entries[0]['sample']}/first.png",
        )
        loading = "eager" if index == 0 else "lazy"
        body.append(
            f'<article class="family-card"><h2>{esc(family)} · {esc(domain.get("title", first["task"]))}</h2>'
            + f'<a href="{esc(target)}"><img src="{esc(quote(poster, safe="/"))}" loading="{loading}" '
            f'alt="{esc(family)} actual reference or source preview"></a>'
            + f"<p>{esc(domain.get('scene', ''))}</p><p>{count.get('videos', 0)}/{len(entries) * len(seeds)} videos · "
            + f"{count.get('selections', 0)}/{len(entries)} selections</p>"
            + link(target, "Open five samples and all seeds", "")
            + "</article>"
        )
    body.append("</div>")
    write_changed(root / "index.html", page("VBVR natural video campaign", "".join(body)))
    summary = {
        "version": VERSION,
        "families": family_states,
        "counts": dict(totals),
        "quality_certified": False,
        "source_state_updated_unix": updated,
    }
    write_json(cache_path, summary)
    return {
        "status": "reported",
        "families": len(groups),
        "family_pages_written": writes,
        "counts": dict(totals),
        "expected_videos": expected,
    }


def _event_evidence(root: Path, row: dict, manifest: dict) -> list[dict]:
    """Enrich one completed worker record without equating worker success with API success."""
    directory = row.get("directory")
    if not directory:
        return []
    base = safe_path(root, directory)
    request_path, response_path = base / "request.json", base / "response.json"
    response = read(response_path)
    request = read(request_path)
    core = {
        "run_id": manifest.get("run_id", root.name),
        "domain_id": row["domain_id"],
        "catalog_sha256": manifest.get("domain_catalog_sha256"),
        "family": row.get("family"),
        "source_sample": row.get("sample"),
        "seed_or_null": row.get("seed"),
        "stage": row.get("stage"),
        "attempt": int(base.name.split("-")[-1])
        if re.fullmatch(r"attempt-\d+", base.name)
        else row.get("attempt"),
        "directory": directory,
        "timestamp_utc": response.get("started_at_utc")
        or dt.datetime.fromtimestamp(row.get("finished_unix", 0), dt.timezone.utc).isoformat(),
        "request_sha256": response.get("request_sha256"),
        "request_path_or_null": str(request_path.relative_to(root)) if request else None,
        "response_path_or_null": str(response_path.relative_to(root)) if response else None,
        "provider_status": response.get("status"),
        "artifact_sha256_or_null": None,
    }
    results = []
    if request:
        core["request_artifact_sha256"] = file_hash(request_path)
        if not core["request_sha256"]:
            core["request_sha256"] = digest(request)
            core["request_hash_scope"] = (
                "local sanitized request JSON; provider request hash unavailable"
            )
        results.append({**core, "status": "request_attempted"})
    elif response.get("provider_request") is not False:
        return [
            {
                **core,
                "status": "request_evidence_pending"
                if row.get("exit_code") == 0 or response
                else "worker_failed_before_request",
                "error": row.get("error", "No request artifact exists"),
            }
        ]
    if response.get("status") == "completed":
        is_video = row.get("stage") in {"videos", "video-segment"}
        output_name = "raw.mp4" if is_video else "raw.jpg"
        artifact = base / output_name
        if not artifact.exists():
            results.append({**core, "status": "artifact_pending_or_missing"})
        else:
            actual = file_hash(artifact)
            if actual != response.get("output_sha256"):
                results.append(
                    {
                        **core,
                        "status": "artifact_integrity_failed",
                        "claimed_output_sha256": response.get("output_sha256"),
                        "observed_output_sha256": actual,
                    }
                )
            else:
                results.append(
                    {
                        **core,
                        "status": "video_segment_generated"
                        if row.get("stage") == "video-segment"
                        else "video_generated"
                        if is_video
                        else "reference_generated",
                        "artifact": str(artifact.relative_to(root)),
                        "artifact_sha256_or_null": actual,
                        "artifact_bytes": artifact.stat().st_size,
                        "provider_request": response.get("provider_request", True),
                    }
                )
    elif request:
        status = (
            "request_failed"
            if (
                response.get("status")
                in {"failed", "error", "provider_response_without_usable_artifact"}
                or re.search(r"Google HTTP [45]\d\d:", response.get("error", ""))
            )
            else "request_unknown"
        )
        results.append(
            {
                **core,
                "status": status,
                "error": response.get("error", "Provider outcome not established"),
            }
        )
    if response.get("provider_request") is False and row.get("stage") == "videos":
        assembly = read(base / "assembly.json")
        segment_base = safe_path(
            root, f"segments/{row['family']}/{row['sample']}/seed-{row['seed']}"
        )
        children = {
            str(path.parent.relative_to(root))
            for path in segment_base.glob("chunk-*/attempt-*/response.json")
        }
        children.update(
            str(Path(selected["path"]).parent) for selected in assembly.get("selected_outputs", [])
        )
        for child_directory in sorted(children):
            child = {
                **row,
                "directory": child_directory,
                "stage": "video-segment",
            }
            results.extend(_event_evidence(root, child, manifest))
    for event in results:
        event["event_id"] = event_identity(event)
    return results


def event_identity(event: dict) -> str:
    if event["status"] == "request_attempted":
        return digest(
            [
                event["run_id"],
                event["directory"],
                "request_attempted",
                event["request_artifact_sha256"],
            ]
        )
    return digest(
        [
            event.get(key)
            for key in (
                "run_id",
                "domain_id",
                "directory",
                "stage",
                "status",
                "request_artifact_sha256",
                "artifact_sha256_or_null",
                "observed_output_sha256",
                "provider_status",
                "error",
            )
        ]
    )


def synchronize_usage(root: Path, registryfile: Path, *, max_rows: int = 100) -> dict:
    """Consume new JSONL lines and revisit pending outcomes; never alter the frozen catalog."""
    if max_rows <= 0:
        raise ValueError("Usage synchronization row limit must be positive")
    root = root.resolve()
    registryfile = registryfile.resolve()
    registryfile.parent.mkdir(parents=True, exist_ok=True)
    with registryfile.with_suffix(registryfile.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _synchronize_locked(root, registryfile, max_rows=max_rows)


def _synchronize_locked(root: Path, registryfile: Path, *, max_rows: int, discovered=None) -> dict:
    manifest = read(root / "manifest.json")
    if not manifest:
        return {"status": "waiting_for_manifest", "new_events": 0}
    registry = read(registryfile)
    domains = {d["domain_id"]: d for d in registry.get("selected_domains", [])}
    domains.update({d["domain_id"]: d for d in registry.get("reserved_domains", [])})
    if not domains:
        raise ValueError("Usage registry does not contain the authored selected/reserved domains")
    if registry.get("catalog_sha256") != manifest.get("domain_catalog_sha256"):
        raise ValueError("Usage registry and run reference different frozen catalogs")
    journal = root / "domain-use-events.jsonl"
    cursor_path = root / "domain-usage-sync.json"
    cursor = read(cursor_path, {"offset": 0, "pending": {}, "event_ids": []})
    offset = cursor.get("offset", 0)
    pending = dict(cursor.get("pending", {}))
    # Rotate a bounded number of unknown outcomes without starving newly completed jobs.
    rows = {key: pending.pop(key) for key in list(pending)[:25]}
    for row in discovered or []:
        rows[digest(row)] = row
    if journal.exists():
        if journal.stat().st_size < offset:
            raise ValueError(
                "Domain use journal was truncated; preserve history before reconciling"
            )
        with journal.open("rb") as stream:
            stream.seek(offset)
            for _ in range(max_rows):
                line = stream.readline()
                if not line:
                    break
                if not line.endswith(b"\n"):
                    break  # The controller may still be writing the last line.
                row = json.loads(line)
                rows[digest(row)] = row
                offset = stream.tell()
    seen = set(cursor.get("event_ids", []))
    # Registry is authoritative if a crash occurred after registry publication but before cursor save.
    seen.update(e["event_id"] for d in domains.values() for e in d.get("usage_events", []))
    # Older publisher versions included worker finish time in some IDs. Recognize their
    # evidence identity too, so a final scan cannot count the same request/output twice.
    seen.update(event_identity(e) for d in domains.values() for e in d.get("usage_events", []))
    new_events = []
    for row_id, row in rows.items():
        if row.get("domain_id") not in domains:
            raise ValueError("Run used an unregistered natural domain")
        events = _event_evidence(root, row, manifest)
        for event in events:
            event.setdefault("event_id", event_identity(event))
            if event["event_id"] not in seen:
                new_events.append(event)
                domains[row["domain_id"]].setdefault("usage_events", []).append(event)
                seen.add(event["event_id"])
        if any(
            e["status"]
            in {
                "request_unknown",
                "request_evidence_pending",
                "artifact_pending_or_missing",
                "artifact_integrity_failed",
            }
            for e in events
        ):
            pending[row_id] = row
    rank = {
        "selected_unused": 0,
        "reserved_unused": 0,
        "request_attempted": 1,
        "reference_generated": 2,
        "video_generated": 3,
    }
    for domain in domains.values():
        events = domain.get("usage_events", [])
        statuses = Counter(e["status"] for e in events)
        domain["usage_counts"] = dict(statuses)
        progress = [e["status"] for e in events if e["status"] in rank]
        if progress:
            domain["status"] = max(
                [domain.get("status", "selected_unused"), *progress], key=lambda x: rank.get(x, 0)
            )
        if events:
            domain["last_event_utc"] = max(e["timestamp_utc"] for e in events)
    locator = {
        "run_id": manifest.get("run_id", root.name),
        "root": str(root),
        "journal": "domain-use-events.jsonl",
        "catalog_sha256": manifest.get("domain_catalog_sha256"),
    }
    ledgers = registry.setdefault("run_usage_ledgers", [])
    if locator not in ledgers:
        ledgers.append(locator)
    registry["status"] = "live_usage_inventory"
    write_json(registryfile, registry)
    write_json(cursor_path, {"offset": offset, "pending": pending, "event_ids": sorted(seen)})
    return {
        "status": "synchronized",
        "new_events": len(new_events),
        "pending_workers": len(pending),
        "domains_used": sum(
            d.get("status") not in {"selected_unused", "reserved_unused"} for d in domains.values()
        ),
    }


def reconcile_usage(root: Path, registryfile: Path) -> dict:
    """Explicit final/startup scan repairs journal gaps after a controller crash; no API calls."""
    root, registryfile = root.resolve(), registryfile.resolve()
    manifest = read(root / "manifest.json")
    items = {(s["family"], s["sample"]): s for s in manifest["samples"]}
    rows = []
    for stage in ("images", "videos", "segments"):
        directories = {p.parent for p in (root / stage).rglob("request.json")}
        directories.update(p.parent for p in (root / stage).rglob("response.json"))
        for directory in sorted(directories):
            parts = directory.relative_to(root).parts
            if len(parts) < 4 or (parts[1], parts[2]) not in items:
                continue
            family, number = parts[1:3]
            seed_part = next((p for p in parts if p.startswith("seed-")), None)
            response_path = directory / "response.json"
            evidence_file = response_path if response_path.exists() else directory / "request.json"
            rows.append(
                {
                    "family": family,
                    "sample": number,
                    "seed": int(seed_part.split("-")[-1]) if seed_part else None,
                    "attempt": int(directory.name.split("-")[-1]),
                    "stage": "video-segment" if stage == "segments" else stage,
                    "directory": str(directory.relative_to(root)),
                    "finished_unix": evidence_file.stat().st_mtime,
                    "exit_code": 0,
                    "domain_id": items[(family, number)]["natural_domain"]["domain_id"],
                }
            )
    with registryfile.with_suffix(registryfile.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = _synchronize_locked(root, registryfile, max_rows=2**31, discovered=rows)
    return {
        **result,
        "discovered_attempt_directories": len(rows),
        "journal_gap_reconciliation": True,
    }


def publish(root: Path, registry: Path) -> dict:
    """One publication tick; a usage error cannot suppress the visible gallery."""
    result = {}
    for label, operation in (
        ("gallery", lambda: report(root)),
        ("usage", lambda: synchronize_usage(root, registry)),
    ):
        try:
            result[label] = operation()
        except Exception as exc:
            result[label] = {"status": "error", "error": str(exc), "type": type(exc).__name__}
    return result


def _bounded_publish(command: list[str], timeout: float, stopping: list[bool]) -> dict:
    """Only this credential-free publisher child is terminated on timeout or shutdown."""
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.monotonic() + timeout
    while not stopping[0] and time.monotonic() < deadline:
        try:
            stdout, stderr = child.communicate(
                timeout=min(1, max(0.01, deadline - time.monotonic()))
            )
            if child.returncode:
                return {"status": "error", "exit_code": child.returncode, "error": stderr[-3000:]}
            try:
                return {"status": "completed", "result": json.loads(stdout)}
            except json.JSONDecodeError:
                return {
                    "status": "error",
                    "error": "Publisher returned invalid status JSON",
                    "stdout": stdout[-3000:],
                }
        except subprocess.TimeoutExpired:
            pass
    child.terminate()
    try:
        stdout, stderr = child.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        stdout, stderr = child.communicate()
    return {"status": "stopped" if stopping[0] else "timeout", "error": stderr[-3000:]}


def watch(
    root: Path,
    registry: Path,
    *,
    interval: float = 120,
    tick_timeout: float = 300,
    max_ticks: int | None = None,
    exit_when_complete: bool = True,
) -> dict:
    """Keep publishing independently of generation; every tick has a wall-clock bound."""
    if interval <= 0 or tick_timeout <= 0 or (max_ticks is not None and max_ticks <= 0):
        raise ValueError("Publisher intervals, timeout and optional tick limit must be positive")
    root, registry = root.resolve(), registry.resolve()
    root.mkdir(parents=True, exist_ok=True)
    stopping = [False]
    old_handlers = {}
    for signum in (signal.SIGTERM, signal.SIGINT):
        old_handlers[signum] = signal.signal(signum, lambda *_: stopping.__setitem__(0, True))
    ticks = 0
    completed = False
    command = [
        sys.executable,
        "-m",
        "scripts.natural_omni.campaign_report",
        "publish",
        "--root",
        str(root),
        "--registry",
        str(registry),
    ]
    try:
        with (root / "publisher.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            while not stopping[0] and (max_ticks is None or ticks < max_ticks):
                started = time.monotonic()
                if exit_when_complete:
                    # Import at call time: delivery also uses this module for its final gallery.
                    from .campaign_finisher import completion

                    ready_before = completion(root)
                try:
                    status = _bounded_publish(command, tick_timeout, stopping)
                except Exception as exc:
                    status = {"status": "error", "error": str(exc), "type": type(exc).__name__}
                status.update(
                    timestamp_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    elapsed_s=round(time.monotonic() - started, 3),
                    tick=ticks + 1,
                )
                failed = status["status"] != "completed" or any(
                    r.get("status") == "error" for r in status.get("result", {}).values()
                )
                if exit_when_complete and not failed:
                    ready = completion(root)
                    if (
                        ready["status"] == ready_before["status"] == "ready"
                        and ready["state_sha256"] == ready_before["state_sha256"]
                        and ready["manifest_sha256"] == ready_before["manifest_sha256"]
                    ):
                        completed = True
                        status["publisher_exit"] = "complete_coverage_and_controller_stopped"
                try:
                    write_json(root / "publisher-status.json", status)
                    if failed:
                        with (root / "publication-errors.jsonl").open("a") as output:
                            output.write(json.dumps(status) + "\n")
                except OSError as exc:
                    status["status_write_error"] = str(exc)
                print(json.dumps(status), flush=True)
                ticks += 1
                if completed:
                    break
                if max_ticks is not None and ticks >= max_ticks:
                    break
                until = time.monotonic() + max(0, interval - (time.monotonic() - started))
                while not stopping[0] and time.monotonic() < until:
                    time.sleep(min(1, until - time.monotonic()))
    finally:
        for signum, handler in old_handlers.items():
            signal.signal(signum, handler)
    return {"status": "completed" if completed else "stopped", "ticks": ticks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["report", "usage", "reconcile-usage", "publish", "watch"]
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--interval", type=float, default=120)
    parser.add_argument("--tick-timeout", type=float, default=300)
    parser.add_argument("--max-ticks", type=int)
    parser.add_argument("--keep-watching-complete", action="store_true")
    args = parser.parse_args()
    registry = args.registry or args.root / "domain-usage-registry.json"
    if args.command == "report":
        result = report(args.root)
    elif args.command == "usage":
        result = synchronize_usage(args.root, registry)
    elif args.command == "reconcile-usage":
        result = reconcile_usage(args.root, registry)
    elif args.command == "publish":
        result = publish(args.root, registry)
    else:
        result = watch(
            args.root,
            registry,
            interval=args.interval,
            tick_timeout=args.tick_timeout,
            max_ticks=args.max_ticks,
            exit_when_complete=not args.keep_watching_complete,
        )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
