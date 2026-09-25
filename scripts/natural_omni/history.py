"""Build a family-by-family experiment history from saved requests, without API calls."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
from collections import Counter
from pathlib import Path

from .client import write_json

FAMILIES = {
    "G-12": "Robot collection",
    "O-15": "Bouncing ball",
    "O-17": "Color mixing",
    "O-18": "Refraction",
    "O-39": "Maze navigation",
    "G-21": "Occlusion",
    "O-24": "Domino-chain interruption",
    "O-45": "Sequence completion",
    "O-55": "Camera orbit around a rigid sculpture",
    "O-62": "Vertical motion under gravity",
}
ASSET_FAMILIES = {
    "courtyard": "G-12",
    "puck": "G-12",
    "table": "O-15",
    "ball": "O-15",
    "stage": "O-17",
    "glass": "O-18",
    "soil": "O-39",
    "foliage": "O-39",
}


def read(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def content_parts(value):
    """Flatten both historical flat inputs and SDK user_input envelopes."""
    if isinstance(value, list):
        for item in value:
            yield from content_parts(item)
    elif isinstance(value, dict):
        if value.get("type") == "user_input":
            yield from content_parts(value.get("content", []))
        else:
            yield value


def family_for(path: Path, manifest: dict) -> str:
    direct = [part for part in path.parts if re.fullmatch(r"[GO]-\d+", part)]
    if direct:
        return direct[0]
    if "assets" in path.parts:
        return ASSET_FAMILIES.get(path.parts[path.parts.index("assets") + 1], "shared")
    if manifest.get("family") in FAMILIES:
        return manifest["family"]
    families = manifest.get("families", [])
    if isinstance(families, list) and len(families) == 1:
        return families[0]["family"]
    return "shared"


def link(target: Path, document: Path) -> str:
    return os.path.relpath(target, document.parent).replace(os.sep, "/")


def natural_key(value: str):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value)]


def render_html(collected: dict, repo: Path, destination: Path) -> None:
    """Render an escaped, searchable reading view of the same immutable prompt text."""
    page = destination / "index.html"
    chunks = [
        '<!doctype html><html lang="en"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Natural Omni family history</title><style>",
        "body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:0 24px;"
        "line-height:1.6;background:#f5f4ef;color:#222}"
        "details{margin:16px 0;padding:12px 18px;background:#fff;border:1px solid #ddd;"
        "border-radius:8px}summary{cursor:pointer;font-weight:600}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px}"
        "a{color:#185a73}nav{position:sticky;top:0;background:#f5f4ef;padding:10px}",
        "</style><h1>Natural Omni · Steps and prompts by family</h1>",
        "<p>Saved Google requests, including failures. Provider completion does not establish "
        "visual correctness. The Markdown and JSON logs preserve review evidence, input hashes "
        'and settings. <a href="README.md">History index</a></p><nav>',
        " · ".join(f'<a href="#{family}">{family}</a>' for family in collected),
        "</nav>",
    ]
    for family, runs in collected.items():
        if not runs:
            continue
        chunks.append(f'<h2 id="{family}">{family}</h2>')
        chunks.append(f'<p><a href="{family}/README.md">Review evidence and metadata</a></p>')
        for run in runs:
            chunks.append(
                "<details><summary>"
                + html.escape(run["run"])
                + f" · {len(run['attempts'])} requests</summary><p>"
                + html.escape(str(run["scope"]))
                + "</p><ol>"
            )
            chunks.extend("<li>" + html.escape(step) + "</li>" for step in run["steps"])
            chunks.append("</ol>")
            for attempt in run["attempts"]:
                request = attempt["request"]
                seed = request.get("generation_config", {}).get("seed", "unset")
                title = (
                    f"{attempt['attempt']} · {request['model']} · "
                    f"seed {seed} · {attempt['provider_status']}"
                )
                chunks.append("<details><summary>" + html.escape(title) + "</summary>")
                if attempt.get("error"):
                    chunks.append("<p>" + html.escape(attempt["error"]) + "</p>")
                if attempt.get("output"):
                    target = html.escape(link(repo / attempt["output"], page), quote=True)
                    chunks.append(f'<p><a href="{target}">Raw output</a></p>')
                roles = ", ".join(p["role"] for p in attempt["input_roles"])
                chunks.append("<p>Roles: " + html.escape(roles or "See input metadata") + "</p>")
                chunks.extend(
                    "<pre>" + html.escape(p["text"]) + "</pre>" for p in attempt["prompts"]
                )
                chunks.append("</details>")
            chunks.append("</details>")
    chunks.append("</html>")
    page.write_text("".join(chunks))


def build(repo: Path, destination: Path) -> dict:
    """Retain every recorded attempt, its exact text, settings, hashes and evidence links."""
    collected = {family: [] for family in [*FAMILIES, "shared"]}
    methods = read(destination / "methods.json", {})
    vace = read(repo / "docs/natural-vace-50-exact-prompts.json", {})
    roots = sorted((repo / "outputs").glob("natural-omni*"), key=lambda p: natural_key(p.name))
    scanned = 0
    for root in roots:
        manifest = read(root / "manifest.json", {})
        groups = {}
        for request_path in sorted(root.rglob("request.json")):
            request = read(request_path)
            if not isinstance(request, dict) or "model" not in request or "input" not in request:
                continue
            parts = list(content_parts(request["input"]))
            if any("data" in part for part in parts):
                raise ValueError(
                    f"Expected sanitized metadata, found inline payload: {request_path}"
                )
            family = family_for(request_path.relative_to(root), manifest)
            attempt_id = request_path.parent.relative_to(root).as_posix()
            folder = destination / family / root.name / attempt_id
            response = read(request_path.with_name("response.json"), {})
            prompts = []
            for i, part in enumerate(part for part in parts if part.get("type") == "text"):
                text = part["text"]
                file = folder / f"prompt-{i + 1:02d}.txt"
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)
                prompts.append(
                    {
                        "path": file.relative_to(destination).as_posix(),
                        "sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "text": text,
                    }
                )
            text = "\n".join(part["text"] for part in parts if part.get("type") == "text")
            roles = re.findall(r"<([A-Z_0-9]+)>@([A-Za-z]+\d+)", text)
            evidence = []
            for file in sorted(request_path.parent.rglob("*review*.json")):
                evidence.append(file.relative_to(repo).as_posix())
            item = {
                "attempt": attempt_id,
                "stage": request.get("response_format", {}).get("type", "unknown"),
                "started_at_utc": response.get("started_at_utc"),
                "provider_status": response.get("status", "no_response_record"),
                "error": response.get("error"),
                "request": request,
                "request_sha256": response.get("request_sha256"),
                "input_roles": [{"role": role, "name": name} for role, name in roles],
                "input_media": [part for part in parts if part.get("type") in {"image", "video"}],
                "prompts": prompts,
                "output_sha256": response.get("output_sha256"),
                "output_bytes": response.get("output_bytes"),
                "stream": read(request_path.with_name("stream.json")),
                "evidence": evidence,
                "original_request": request_path.relative_to(repo).as_posix(),
                "original_response": request_path.with_name("response.json")
                .relative_to(repo)
                .as_posix()
                if request_path.with_name("response.json").exists()
                else None,
            }
            suffix = {"video": "raw.mp4", "image": "raw.jpg", "text": "raw.txt"}.get(item["stage"])
            output = request_path.with_name(suffix) if suffix else None
            item["output"] = (
                output.relative_to(repo).as_posix() if output and output.exists() else None
            )
            groups.setdefault(family, []).append(item)
            scanned += 1
        for family, attempts in groups.items():
            attempts.sort(key=lambda a: (a["started_at_utc"] or "9999", a["attempt"]))
            filtered_manifest = dict(manifest)
            if isinstance(manifest.get("families"), list):
                filtered_manifest["families"] = [
                    f for f in manifest["families"] if f.get("family") == family
                ]
            docs = sorted((repo / "docs").glob(root.name + "*.md"))
            if root.name == "natural-omni-robot-home":
                docs = [p for p in docs if not re.match(r"-v\d", p.name[len(root.name) :])]
            reviews = sorted(
                p
                for p in set(root.rglob("*review*.json")) | set(root.glob("*results*.json"))
                if family_for(p.relative_to(root), manifest) in {family, "shared"}
            )
            collected.setdefault(family, []).append(
                {
                    "run": root.name,
                    "scope": manifest.get(
                        "scope",
                        manifest.get("experiment", "See saved requests and method evidence."),
                    ),
                    "manifest": filtered_manifest,
                    "steps": manifest.get("steps")
                    or methods.get(root.name)
                    or [
                        "Read the saved manifest and reference selection records.",
                        "Follow the chronological requests below, including every image, "
                        "video and review attempt. Input roles and settings are recorded exactly.",
                        "Consult the linked review evidence for correctness; "
                        "provider completion alone is not a quality pass.",
                    ],
                    "method_evidence": [p.relative_to(repo).as_posix() for p in docs],
                    "review_evidence": [p.relative_to(repo).as_posix() for p in reviews],
                    "attempts": attempts,
                }
            )
    summary = {"schema_version": 1, "recorded_requests": scanned, "families": {}}
    for family, runs in collected.items():
        if not runs:
            continue
        directory = destination / family
        directory.mkdir(parents=True, exist_ok=True)
        historical = [item for item in vace.get("items", []) if item.get("family") == family]
        write_json(
            directory / "history.json",
            {
                "family": family,
                "runs": runs,
                "historical_vace": {
                    "provenance_note": vace.get("provenance_note"),
                    "items": historical,
                    "comparison_limit": "Historical variants; no claim of matched smoke fixtures. "
                    "No non-Google models were run for the restoration experiment.",
                }
                if historical
                else None,
            },
        )
        index = directory / "README.md"
        title = FAMILIES.get(family, "Recorded family" if family != "shared" else "Shared")
        lines = [
            f"# {family} — {title}",
            "",
            "Exact request history. Provider completion and visual correctness are separate. "
            "Failed attempts are retained. Prompts come from submitted metadata, with role tags; "
            "the JSON also retains settings, input hashes and source evidence.",
            "",
            "[Machine-readable history](history.json)",
            "",
        ]
        if historical:
            baseline = directory / "historical-vace.json"
            write_json(
                baseline, {"provenance_note": vace.get("provenance_note"), "items": historical}
            )
            lines += [
                "Historical VACE: [recovered image/video/negative prompts and inference settings]"
                "(historical-vace.json). These historical variants are not asserted to use "
                "the same smoke fixture. No non-Google inference ran in this restoration.",
                "",
            ]
        for run in runs:
            lines += [f"## {run['run']}", "", str(run["scope"]), "", "Steps:", ""]
            lines += [f"{i}. {step}" for i, step in enumerate(run["steps"], 1)]
            lines += [
                "",
                "Evidence: "
                + " · ".join(
                    f"[{Path(p).name}]({link(repo / p, index)})"
                    for p in run["method_evidence"] + run["review_evidence"]
                )
                if run["method_evidence"] or run["review_evidence"]
                else "Evidence: saved request and response records below.",
                "",
                "| Attempt | Stage / model / seed / task | Actual media roles | "
                "Provider result | Exact prompts | Output |",
                "|---|---|---|---|---|---|",
            ]
            for item in run["attempts"]:
                request = item["request"]
                config = request.get("generation_config", {})
                task = config.get("video_config", {}).get("task", "automatic")
                roles = (
                    ", ".join(p["role"] for p in item["input_roles"])
                    or ", ".join(p["type"] for p in item["input_media"])
                    or "text"
                )
                prompts = " · ".join(
                    f"[{i}]({link(destination / p['path'], index)})"
                    for i, p in enumerate(item["prompts"], 1)
                )
                result = item["provider_status"]
                output = f"[raw]({link(repo / item['output'], index)})" if item["output"] else "—"
                lines.append(
                    f"| [{item['attempt']}]({link(repo / item['original_request'], index)}) | "
                    f"{item['stage']} / {request['model']} / "
                    f"{config.get('seed', 'unset')} / {task} | "
                    f"{roles} | {result} | {prompts} | {output} |"
                )
            lines.append("")
        index.write_text("\n".join(lines))
        counts = Counter(item["provider_status"] for run in runs for item in run["attempts"])
        summary["families"][family] = {
            "runs": len(runs),
            "requests": sum(counts.values()),
            "statuses": dict(counts),
        }
    assert sum(f["requests"] for f in summary["families"].values()) == scanned
    write_json(destination / "index.json", summary)
    lines = [
        "# Natural Omni experiment history",
        "",
        "One history per smoke family, backfilled from saved Google requests. Each attempt retains "
        "exact prompts, input hashes and roles, model, seed, task, provider status, output links "
        "and review evidence. Historical artifacts are never overwritten. Videos remain under "
        "`outputs/`; text and request histories are in this directory.",
        "",
        "| Family | Recorded runs | Recorded requests | History |",
        "|---|---:|---:|---|",
    ]
    for family, counts in summary["families"].items():
        lines.append(
            f"| {family} — {FAMILIES.get(family, 'recorded family')} | {counts['runs']} | "
            f"{counts['requests']} | [steps and prompts]({family}/README.md) |"
        )
    lines += [
        "",
        "Rebuild after each generation or review, without API calls:",
        "",
        "```bash",
        "python -m scripts.natural_omni.history",
        "```",
        "",
        "Counts cover saved requests, including failed calls. They are not an invoice, "
        "a count of accepted videos, or a claim that every network request left a record. "
        "Requests with no defensible family assignment remain in the shared history.",
        "",
    ]
    (destination / "README.md").write_text("\n".join(lines))
    render_html(collected, repo, destination)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()
    print(json.dumps(build(repo, args.destination or repo / "docs/natural-omni-history"), indent=2))


if __name__ == "__main__":
    main()
