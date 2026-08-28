#!/usr/bin/env python3
"""Static review page for a CCNF+ run: one row per family, every seed with its verdict.

Columns per family: abstract twin | fitted plate (+ layout overlay) | control-signal video
| CAUSE seeds | WRONG-CAUSE seeds | NO-CAUSE seeds. Each seed cell carries its gate badge
(ACCEPT / REJECT / REVIEW / UNGATED) and key numbers (first failing gate, G3 residual,
elapsed minutes, GPU). Browser-safe H.264 yuv420p copies of every clip are written under
``<out-dir>/media/`` so the page is self-contained and relocatable; the page itself is
``<out-dir>/index.html`` (default ``outputs/natural-alt/<run>/index.html``).

Works on partial runs: missing arms and seeds render as explicit pending cells, and the
page never fails because a clip is absent.
"""

# HTML and CSS are intentionally kept as readable long literals.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ccnf_postprocess import (  # noqa: E402
    ARMS,
    CONTRACT_NAME,
    SOURCE_NAME,
    GateSummary,
    SeedDir,
    iter_seed_dirs,
    read_gate,
    read_json,
)

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
ARM_LABELS = {"cause": "CAUSE", "wrong": "WRONG-CAUSE", "nocause": "NO-CAUSE"}
EXPECTED_SEEDS = {"cause": 8, "wrong": 4, "nocause": 4}
BADGE_CLASS = {
    "ACCEPT": "accept",
    "REJECT": "reject",
    "REVIEW": "review",
    "UNGATED": "ungated",
    "PENDING": "pending",
}
GPU_SHORT = {
    "NVIDIA-RTX-A6000": "A6000",
    "NVIDIA-L40": "L40",
    "NVIDIA-L40S": "L40S",
    "NVIDIA-A40": "A40",
    "NVIDIA-GeForce-RTX-3090": "3090",
    "NVIDIA-A10": "A10",
    "NVIDIA-GeForce-RTX-4090": "4090",
    "NVIDIA-RTX-A5000": "A5000",
    "NVIDIA-L4": "L4",
    "NVIDIA-A100-SXM4-80GB": "A100",
}


# --------------------------------------------------------------------------------------
# Media
# --------------------------------------------------------------------------------------


def browser_copy(source: Path, destination: Path, transcode: bool = True) -> Path | None:
    """Write a browser-safe copy of a clip (H.264 yuv420p, faststart).

    Args:
        source: Original clip.
        destination: Where the copy goes.
        transcode: When False the file is copied byte-for-byte (tests, or clips already
            known to be yuv420p H.264).

    Returns:
        The destination, or None when the source is missing.
    """
    if not source.is_file():
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and destination.stat().st_mtime >= source.stat().st_mtime:
        return destination
    if not transcode or shutil.which("ffmpeg") is None:
        shutil.copyfile(source, destination)
        return destination
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(destination),
        ],
        check=True,
    )
    return destination


def copy_image(source: Path, destination: Path) -> Path | None:
    """Copy an image into the media tree (None when missing)."""
    if not source.is_file():
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.is_file() or destination.stat().st_mtime < source.stat().st_mtime:
        shutil.copyfile(source, destination)
    return destination


# --------------------------------------------------------------------------------------
# HTML fragments
# --------------------------------------------------------------------------------------


def rel(path: Path | None, out_dir: Path) -> str | None:
    """URL relative to the page directory."""
    return None if path is None else path.relative_to(out_dir).as_posix()


def video_tag(url: str | None, label: str, sync: str) -> str:
    """A looping muted video panel, or an explicit pending panel."""
    if url is None:
        return (
            f'<div class="media pending"><span>{html.escape(label)}</span><div>pending</div></div>'
        )
    return (
        f'<div class="media"><span>{html.escape(label)}</span>'
        f'<video controls muted loop playsinline preload="metadata" data-sync="{html.escape(sync)}" src="{html.escape(url)}"></video></div>'
    )


def image_tag(url: str | None, label: str) -> str:
    """An image panel, or an explicit pending panel."""
    if url is None:
        return (
            f'<div class="media pending"><span>{html.escape(label)}</span><div>missing</div></div>'
        )
    return (
        f'<div class="media"><span>{html.escape(label)}</span>'
        f'<img loading="lazy" src="{html.escape(url)}" alt="{html.escape(label)}"></div>'
    )


def badge(verdict: str) -> str:
    """Verdict badge."""
    cls = BADGE_CLASS.get(verdict, "review")
    return f'<span class="badge {cls}">{html.escape(verdict)}</span>'


def seed_numbers(
    gate: GateSummary | None, gen: dict[str, Any] | None, post: dict[str, Any] | None
) -> str:
    """Key numbers for a seed cell."""
    parts: list[str] = []
    if gate is not None:
        if gate.first_failure:
            parts.append(f"fails {gate.first_failure}")
        g3 = [(k, v) for k, v in gate.numbers.items() if k.startswith("G3")]
        if g3:
            key, value = g3[0]
            parts.append(f"{key.split('.', 1)[-1]} {value:g}")
        outside = gate.numbers.get("G2.outside_fraction")
        if outside is not None:
            # Fraction of the frame the background gates judged; below 0.10 the G2/G2b/G2c
            # verdicts are near-vacuous (G-21's door sweep leaves 0.077).
            parts.append(f"bg judged {outside:.2f}" + (" near-vacuous" if outside < 0.10 else ""))
    if post and post.get("spliced"):
        parts.append(f"spliced (PSNR {post.get('pre_splice_frame0_psnr')})")
    if gen:
        if isinstance(gen.get("elapsed_s"), (int, float)):
            parts.append(f"{float(gen['elapsed_s']) / 60:.1f} min")
        gpu = str(gen.get("gpu_product") or "")
        if gpu:
            parts.append(GPU_SHORT.get(gpu, gpu))
    return " · ".join(parts) or "no report"


def seed_cell(seed: SeedDir, out_dir: Path, transcode: bool) -> str:
    """One seed panel: clip, badge, numbers."""
    gate = read_gate(seed.gate)
    gen = read_json(seed.gen_report)
    post = read_json(seed.post_report)
    clip = seed.contract if seed.contract.is_file() else seed.source
    media = out_dir / "media" / seed.family / seed.arm / f"seed_{seed.seed}.mp4"
    url = rel(browser_copy(clip, media, transcode), out_dir)
    if gate is None:
        verdict = "UNGATED" if clip.is_file() else "PENDING"
    else:
        verdict = gate.verdict if gate.verdict in BADGE_CLASS else "REVIEW"
    label = f"seed {seed.seed}" + (
        "" if clip.name == CONTRACT_NAME or not clip.is_file() else f" ({SOURCE_NAME})"
    )
    return (
        f'<div class="seed" data-verdict="{verdict}">'
        f"{video_tag(url, label, seed.family)}"
        f'<div class="meta">{badge(verdict)}<small>{html.escape(seed_numbers(gate, gen, post))}</small></div>'
        "</div>"
    )


def pending_cells(count: int) -> str:
    """Placeholders for seeds that have not been generated yet."""
    return "".join(
        '<div class="seed"><div class="media pending"><span>pending</span><div>not generated</div></div>'
        f'<div class="meta">{badge("PENDING")}<small>&nbsp;</small></div></div>'
        for _ in range(count)
    )


def family_section(
    family: str,
    seeds: list[SeedDir],
    input_root: Path | None,
    out_dir: Path,
    decision: dict[str, Any] | None,
    transcode: bool,
) -> str:
    """The whole row for one family."""
    media = out_dir / "media" / family
    abstract = input_root / family / "abstract" if input_root else None
    images = input_root / family / "images" if input_root else None
    twin_url = (
        rel(
            browser_copy(abstract / "ground_truth.mp4", media / "abstract_gt.mp4", transcode),
            out_dir,
        )
        if abstract
        else None
    )
    twin_first = (
        rel(copy_image(abstract / "first_frame.png", media / "abstract_first.png"), out_dir)
        if abstract
        else None
    )
    plate_url = (
        rel(copy_image(images / "plate.png", media / "plate.png"), out_dir) if images else None
    )
    overlay_url = (
        rel(
            copy_image(input_root / family / "layout_overlay.png", media / "layout_overlay.png"),
            out_dir,
        )
        if input_root
        else None
    )
    caption = ""
    if input_root and (input_root / family / "caption.txt").is_file():
        caption = (input_root / family / "caption.txt").read_text().strip()

    by_arm: dict[str, list[SeedDir]] = {arm: [] for arm in ARMS}
    for seed in seeds:
        # setdefault, not [] -- iter_seed_dirs also yields the endpoint arms, which this
        # gallery does not render (it iterates ARMS below).  Indexing would KeyError.
        by_arm.setdefault(seed.arm, []).append(seed)
    control_urls: dict[str, str | None] = {}
    for arm in ("cause", "wrong"):
        control_urls[arm] = None
        for seed in by_arm[arm]:
            signal = seed.path / "control_signal.mp4"
            if signal.is_file():
                control_urls[arm] = rel(
                    browser_copy(signal, media / f"control_signal_{arm}.mp4", transcode), out_dir
                )
                break

    counts = []
    for arm in ARMS:
        gated = [read_gate(s.gate) for s in by_arm[arm]]
        accepted = sum(1 for g in gated if g and g.verdict == "ACCEPT")
        n_gated = sum(1 for g in gated if g)
        counts.append(
            f"{ARM_LABELS[arm]} {accepted}/{n_gated} gated of {len(by_arm[arm])} generated"
        )
    decision_html = ""
    if decision:
        decision_html = (
            f'<div class="decision"><span class="badge decision-{html.escape(decision["status"].lower())}">{html.escape(decision["status"])}</span>'
            f"<small>{html.escape('; '.join(decision.get('reasons', [])))}</small></div>"
        )

    arm_blocks = []
    for arm in ARMS:
        cells = "".join(seed_cell(s, out_dir, transcode) for s in by_arm[arm])
        cells += pending_cells(max(0, EXPECTED_SEEDS[arm] - len(by_arm[arm])))
        arm_blocks.append(
            f'<div class="arm arm-{arm}"><h3>{ARM_LABELS[arm]} <small>{len(by_arm[arm])}/{EXPECTED_SEEDS[arm]} generated</small></h3>'
            f'<div class="seeds">{cells}</div></div>'
        )

    twin_panel = (
        video_tag(twin_url, "abstract twin (GT)", family)
        if twin_url
        else image_tag(twin_first, "abstract twin (first frame)")
    )
    return (
        f'<section class="family" data-family="{html.escape(family)}">'
        f'<div class="family-head"><div><p class="eyebrow">{html.escape(family)}</p><h2>{html.escape(caption or family)}</h2>'
        f"<p>{html.escape(' · '.join(counts))}</p></div>"
        f'<div><button class="sync" data-family="{html.escape(family)}">&#9654; play row in sync</button>{decision_html}</div></div>'
        '<div class="reference">'
        f"{twin_panel}"
        f"{image_tag(plate_url, 'fitted plate 832x480')}"
        f"{image_tag(overlay_url, 'layout overlay')}"
        f"{video_tag(control_urls['cause'], 'control signal · CAUSE', family)}"
        f"{video_tag(control_urls['wrong'], 'control signal · WRONG-CAUSE', family)}"
        "</div>"
        f"{''.join(arm_blocks)}"
        "</section>"
    )


def build(
    run_root: Path,
    input_root: Path | None,
    out_dir: Path,
    report: dict[str, Any] | None,
    families: Iterable[str] | None,
    transcode: bool,
) -> str:
    """Return the complete page and write its media tree."""
    seeds = iter_seed_dirs(run_root, families)
    grouped: dict[str, list[SeedDir]] = {}
    for seed in seeds:
        grouped.setdefault(seed.family, []).append(seed)
    if input_root is not None and input_root.is_dir():
        for family_dir in sorted(p for p in input_root.iterdir() if p.is_dir()):
            if families and family_dir.name not in families:
                continue
            grouped.setdefault(family_dir.name, [])
    decisions = {}
    kills: dict[str, Any] = {}
    controls_status = "unknown"
    if report:
        decisions = {f: e.get("decision") for f, e in report.get("families", {}).items()}
        kills = report.get("kills", {})
        controls_status = str(report.get("controls", {}).get("status", "unknown"))

    sections = [
        family_section(family, family_seeds, input_root, out_dir, decisions.get(family), transcode)
        for family, family_seeds in sorted(grouped.items())
    ]
    total = len(seeds)
    gated = sum(1 for s in seeds if s.gate.is_file())
    accepted = sum(1 for s in seeds if (g := read_gate(s.gate)) and g.verdict == "ACCEPT")
    kill_rows = "".join(
        f"<li><strong>{html.escape(k)}</strong> {html.escape(str(v.get('status')))} — {html.escape(str(v.get('detail', '')))}</li>"
        for k, v in kills.items()
    )
    options = "".join(
        f'<option value="{html.escape(f)}">{html.escape(f)}</option>' for f in sorted(grouped)
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CCNF+ · {html.escape(run_root.name)}</title><style>
:root{{--bg:#0b0d0b;--panel:#171a16;--line:#353a31;--ink:#f3efe7;--muted:#aaa99f;--accent:#c8ff78;--warn:#ffc66d;--bad:#ff7a6d;--ok:#8fe388}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}}
main{{width:min(1720px,calc(100% - 36px));margin:auto;padding:40px 0 90px}}.hero{{display:grid;grid-template-columns:1.3fr .7fr;gap:36px;align-items:end;border-bottom:1px solid var(--line);padding-bottom:28px}}
h1{{font-size:clamp(38px,5vw,68px);line-height:.95;letter-spacing:-.05em;margin:8px 0 16px}}h2{{font-size:26px;letter-spacing:-.03em;margin:2px 0}}h3{{font-size:16px;letter-spacing:.04em;text-transform:uppercase;margin:18px 0 8px;color:#d8d4ca}}h3 small{{color:var(--muted);text-transform:none;letter-spacing:0;font-weight:400}}p{{margin:0;color:var(--muted)}}
.eyebrow{{color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.15em;text-transform:uppercase}}.status{{display:inline-block;border:1px solid #536940;color:var(--accent);padding:9px 14px;border-radius:999px;margin-bottom:14px}}
.warning{{border:1px solid #5b4a2c;background:#211c13;padding:14px;border-radius:12px;color:#dbc9a5}}.warning ul{{margin:8px 0 0;padding-left:18px}}
.toolbar{{position:sticky;top:0;z-index:5;background:rgba(11,13,11,.92);backdrop-filter:blur(10px);padding:12px 0;border-bottom:1px solid var(--line);display:flex;gap:18px;align-items:center}}
select,button{{background:#171a16;color:var(--ink);border:1px solid var(--line);padding:8px 12px;border-radius:9px;font:inherit;cursor:pointer}}button.sync{{border-color:#536940;color:var(--accent)}}
.family{{margin-top:44px;border:1px solid var(--line);border-radius:15px;background:var(--panel);padding:18px}}.family-head{{display:flex;justify-content:space-between;gap:22px;align-items:start;margin-bottom:14px}}
.reference{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}}.seeds{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}}
.media{{background:#050605;border:1px solid var(--line);border-radius:10px;overflow:hidden}}.media span{{display:block;padding:7px 10px;color:#cecac1;font-size:12px}}
.media img,.media video{{display:block;width:100%;aspect-ratio:832/480;object-fit:contain;background:#050605}}.pending>div{{aspect-ratio:832/480;display:grid;place-items:center;background:#070907;color:#767a71}}
.seed .meta{{display:flex;gap:8px;align-items:center;padding:6px 2px 0;flex-wrap:wrap}}.seed small{{color:var(--muted);font-size:11px}}
.badge{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.08em;padding:3px 8px;border-radius:999px;border:1px solid var(--line)}}
.badge.accept{{color:#08140a;background:var(--ok);border-color:var(--ok)}}.badge.reject{{color:#1a0906;background:var(--bad);border-color:var(--bad)}}.badge.review{{color:#1d1607;background:var(--warn);border-color:var(--warn)}}
.badge.ungated{{color:var(--muted)}}.badge.pending{{color:#767a71;border-style:dashed}}.badge.decision-promote,.badge.decision-promote_provisional{{color:#08140a;background:var(--ok)}}.badge.decision-k2_void,.badge.decision-k0_blocked{{color:#1a0906;background:var(--bad)}}
.decision{{margin-top:8px;display:flex;flex-direction:column;gap:4px;max-width:420px}}.decision small{{color:var(--muted)}}
.arm-cause h3{{color:var(--accent)}}.arm-wrong h3{{color:var(--warn)}}.arm-nocause h3{{color:#9fb7ff}}
footer{{margin-top:48px;padding-top:18px;border-top:1px solid var(--line)}}
@media(max-width:1100px){{.reference{{grid-template-columns:repeat(2,minmax(0,1fr))}}.hero{{grid-template-columns:1fr}}.family-head{{flex-direction:column}}}}
</style></head><body><main>
<div class="hero"><div><p class="eyebrow">VBVR-Natural · CCNF+ (Goal Force on Wan2.2-I2V-A14B)</p><h1>{html.escape(run_root.name)}</h1>
<p>One row per family: abstract twin, fitted 832x480 plate, the impulse control signal, then every seed of the CAUSE, WRONG-CAUSE and NO-CAUSE arms with its gate verdict. Nothing of our motion enters the generator; acceptance is by rejection against the twin's answer.</p></div>
<div><div class="status">{accepted} accepted · {gated}/{total} gated · controls {html.escape(controls_status)}</div>
<div class="warning"><strong>Verdicts are the product; realism is reported, never gated.</strong> An ACCEPT means G1–G4 all passed on the read-out final state. A WRONG-CAUSE ACCEPT rate at or above CAUSE voids that family (K2).<ul>{kill_rows}</ul></div></div></div>
<div class="toolbar"><label for="family">Show family&nbsp;</label><select id="family"><option value="all">All families</option>{options}</select>
<label for="verdict">Verdict&nbsp;</label><select id="verdict"><option value="all">all</option><option>ACCEPT</option><option>REJECT</option><option>REVIEW</option><option>UNGATED</option></select></div>
{"".join(sections)}
<footer><p>Clips are browser copies (H.264 yuv420p) of the contract candidates; originals live under the run root. The abstract twin is never re-derived from a generated clip.</p></footer></main>
<script>
const fam=document.querySelector('#family'),ver=document.querySelector('#verdict');
function apply(){{document.querySelectorAll('.family').forEach(s=>s.hidden=fam.value!=='all'&&s.dataset.family!==fam.value);
document.querySelectorAll('.seed[data-verdict]').forEach(c=>c.hidden=ver.value!=='all'&&c.dataset.verdict!==ver.value);}}
fam.addEventListener('change',apply);ver.addEventListener('change',apply);
document.querySelectorAll('button.sync').forEach(b=>b.addEventListener('click',()=>{{
  document.querySelectorAll(`video[data-sync="${{b.dataset.family}}"]`).forEach(v=>{{v.currentTime=0;v.play().catch(()=>{{}});}});}}));
const io=new IntersectionObserver(es=>es.forEach(e=>{{const v=e.target;if(e.isIntersecting){{v.play().catch(()=>{{}});}}else{{v.pause();}}}}),{{threshold:0.25}});
document.querySelectorAll('video').forEach(v=>io.observe(v));
</script></body></html>"""


def default_out_dir(run_root: Path) -> Path:
    """``outputs/natural-alt/<run>/`` next to the runs tree, else ``<run_root>/gallery``."""
    if run_root.parent.name == "runs":
        return run_root.parent.parent / run_root.name
    return run_root / "gallery"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, default=None)
    parser.add_argument(
        "--out-dir", type=Path, default=None, help="page directory (index.html + media/)"
    )
    parser.add_argument(
        "--report", type=Path, default=None, help="natural_alt_<run>.json for decision badges"
    )
    parser.add_argument("--families", nargs="*", default=None)
    parser.add_argument(
        "--no-transcode", action="store_true", help="copy clips instead of re-encoding"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    out_dir = args.out_dir or default_out_dir(args.run_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = (
        args.report or ROOT / "outputs" / "analysis" / f"natural_alt_{args.run_root.name}.json"
    )
    report = read_json(report_path)
    page = build(
        args.run_root, args.input_root, out_dir, report, args.families, not args.no_transcode
    )
    (out_dir / "index.html").write_text(page)
    logger.info("wrote %s", out_dir / "index.html")


if __name__ == "__main__":
    main()
