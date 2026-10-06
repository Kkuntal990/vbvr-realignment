# ruff: noqa: E501  (inline HTML/CSS template and ffmpeg filter strings)
"""Build the round-11 final-picks page: one video per finished sample (the best-scored attempt).

Writes ``<out>/index.html`` and ``<out>/media/`` (each pick side by side with its Blender
reference, 960x270 H.264, plus the natural first and last photographs). Publish ``index.html``
with the ``media/`` files.

Usage: python scripts/omni_photoreal/r11_page.py --out <dir>
"""

import argparse
import html
import json
import subprocess
from pathlib import Path

RUNS = Path(__file__).resolve().parents[2] / "outputs/omni-photoreal/runs"
RUN = RUNS / "real20-r11"


def stepwise_pick(item: str, step_runs: list[str]) -> tuple[int, Path, dict] | None:
    """The best original-length per-step video of ``item`` in the given stepwise runs:
    (score, video, verdict) -- the final-joiner refit (``attempts/fit.mp4``) when reviewed, else
    the run's final attempt if it was joined at the original length."""
    best = None
    for run in step_runs:
        d = RUNS / run / item
        fit_v = d / "review" / "fit.verdict.json"
        if fit_v.exists() and (d / "attempts" / "fit.mp4").exists():
            v = json.loads(fit_v.read_text())
            cand = (v.get("score", 0), d / "attempts" / "fit.mp4", v)
        elif (d / "final.json").exists():
            f = json.loads((d / "final.json").read_text())
            rec = d / "attempts" / f"a{f.get('attempt')}.json"
            if not (rec.exists() and json.loads(rec.read_text()).get("target_s")):
                continue
            v = json.loads((d / "review" / f"a{f['attempt']}.verdict.json").read_text())
            cand = (f.get("score", 0), d / f["video"], v)
        else:
            continue
        if best is None or cand[0] > best[0]:
            best = cand
    return best


def sh(cmd: list[str]) -> None:
    """Run a command, raising on failure."""
    subprocess.run(cmd, check=True)


def pair_clip(blender: Path, omni: Path, out: Path) -> None:
    """Blender guide (left) and Omni pick (right), 480x270 each, Omni's length."""
    if out.exists():
        return
    sh(["ffmpeg", "-v", "error", "-y", "-i", str(blender), "-i", str(omni), "-filter_complex",
        "[0:v]scale=480:270,setsar=1,fps=24[a];[1:v]scale=480:270,setsar=1,fps=24[b];"
        "[a][b]hstack=inputs=2[v]", "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "slow",
        "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", str(out)])  # fmt: skip


def thumb(src: Path, out: Path) -> None:
    """320 px wide JPEG."""
    if not out.exists():
        sh(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "scale=320:-2", "-q:v", "4",
            str(out)])  # fmt: skip


def main() -> None:
    """Build the page."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument(
        "--steps",
        nargs="*",
        default=["steps-pilot", "steps-repair", "steps-repair2"],
        help="stepwise runs whose better original-length videos replace round 11's",
    )
    args = parser.parse_args()
    out = Path(args.out)
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)
    cards = []
    counts = {"accepted": 0, "flawed": 0, "failed": 0, "open": 0}
    for d in sorted(
        RUN.glob("*/0000*"), key=lambda p: (p.parent.name[0], int(p.parent.name[2:]), p.name)
    ):
        item = f"{d.parent.name}/{d.name}"
        final = d / "final.json"
        if not final.exists():
            counts["open"] += 1
            continue
        f = json.loads(final.read_text())
        if f.get("status") != "ok":
            counts["failed"] += 1
            cards.append((item, None, f, None))
            continue
        n = f["attempt"]
        score = f.get("score", 0)
        video = d / "attempts" / f"a{n}.mp4"
        verdict = json.loads((d / "review" / f"a{n}.verdict.json").read_text())
        stepwise = stepwise_pick(item, args.steps)
        # a tie goes to the per-step video only when its reviewer judged it better than round 11
        if stepwise and (
            stepwise[0] > score
            or (stepwise[0] == score and stepwise[2].get("vs_round11") == "better")
        ):
            score, video, verdict = stepwise
            f = dict(f, score=score)
        tier = "accepted" if score >= 4 else "flawed" if score == 3 else "failed"
        counts[tier] += 1
        slug = item.replace("/", "_")
        pair_clip(d / "guide" / "guide.mp4", video, media / f"{slug}.mp4")
        thumb(d / "design" / "natural_first.png", media / f"{slug}_first.jpg")
        thumb(d / "design" / "natural_last.png", media / f"{slug}_last.jpg")
        tags = []
        if stepwise and video == stepwise[1]:
            tags.append("per-step keyframes")
        if (d / "design" / "composite.json").exists():
            tags.append("composed frames")
        if (d / "final.r11.json").exists():
            tags.append("extra draws")
        verdict["_tags"] = tags
        cards.append((item, tier, f, verdict))

    def card(item: str, tier: str | None, f: dict, v: dict | None) -> str:
        slug = item.replace("/", "_")
        if tier is None:
            return (f'<article class="card failed" data-tier="failed"><h3>{item}</h3>'
                    f'<p class="why">No video: {html.escape(f.get("reason", ""))}</p></article>')  # fmt: skip
        tries = f["attempt"]
        return f"""<article class="card {tier}" data-tier="{tier}">
  <div class="head"><h3>{item}{"".join(f' <span class="tag">{t}</span>' for t in v.get("_tags", []))}</h3><span class="score s{f['score']}">{f['score']}/5</span></div>
  <video src="media/{slug}.mp4" controls muted loop playsinline preload="metadata"></video>
  <div class="cap"><span>Blender reference</span><span>Omni video (attempt {tries})</span></div>
  <p class="sum">{html.escape(v.get('summary', ''))}</p>
  <details><summary>Natural first and last photos</summary>
    <div class="ph"><img src="media/{slug}_first.jpg" alt="first frame" loading="lazy"><img src="media/{slug}_last.jpg" alt="last frame" loading="lazy"></div>
  </details>
</article>"""  # fmt: skip

    body = "\n".join(card(*c) for c in cards)
    page = TEMPLATE.replace("__CARDS__", body)
    for key, value in counts.items():
        page = page.replace(f"__{key.upper()}__", str(value))
    page = page.replace("__TOTAL__", str(sum(counts.values())))
    (out / "index.html").write_text(page)
    print(json.dumps(counts))


TEMPLATE = """<title>VBVR Natural Videos</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap">
<style>
:root{--bg:#f6f5f2;--surface:#fff;--ink:#1d1c1a;--muted:#6b6862;--line:#e3e0da;--acc:#2f6f5e;
--ok:#2f7d4f;--ok-s:#e3f1e8;--warn:#9a6a12;--warn-s:#f6ecd8;--bad:#a23b32;--bad-s:#f6e1de}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161615;--surface:#1f1e1c;
--ink:#ecebe7;--muted:#a19e97;--line:#34322e;--acc:#7cc2ad;--ok:#7fcf9c;--ok-s:#1f3326;
--warn:#e2b45c;--warn-s:#3a2f19;--bad:#e8867c;--bad-s:#3d2220;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#161615;--surface:#1f1e1c;--ink:#ecebe7;--muted:#a19e97;--line:#34322e;
--acc:#7cc2ad;--ok:#7fcf9c;--ok-s:#1f3326;--warn:#e2b45c;--warn-s:#3a2f19;--bad:#e8867c;--bad-s:#3d2220;color-scheme:dark}
body{background:var(--bg);color:var(--ink);font:14px/1.5 Inter,system-ui,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding-inline:16px;padding-block:24px 48px;display:grid;gap:20px}
h1{font-size:24px;margin:0;text-wrap:balance}.lede{color:var(--muted);max-width:75ch;margin:0}
.stats{display:flex;flex-wrap:wrap;gap:8px}.stat{background:var(--surface);border:1px solid var(--line);
border-radius:8px;padding:8px 12px;font-variant-numeric:tabular-nums}.stat b{font-size:18px;margin-right:6px}
.filters{display:flex;flex-wrap:wrap;gap:8px}.filters button{font:inherit;border:1px solid var(--line);
background:var(--surface);color:var(--ink);border-radius:999px;padding:5px 12px;cursor:pointer}
.filters button[aria-pressed="true"]{background:var(--acc);border-color:var(--acc);color:var(--bg)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr));gap:16px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px;display:grid;gap:8px}
.card.failed{opacity:.85}.head{display:flex;justify-content:space-between;align-items:center}
h3{margin:0;font-size:15px}.score{font-weight:600;border-radius:6px;padding:2px 8px;font-variant-numeric:tabular-nums}
.s5,.s4{background:var(--ok-s);color:var(--ok)}.s3{background:var(--warn-s);color:var(--warn)}
.s2,.s1,.s0{background:var(--bad-s);color:var(--bad)}
video{width:100%;max-width:100%;aspect-ratio:32/9;background:#000;border-radius:6px}
.cap{display:grid;grid-template-columns:1fr 1fr;color:var(--muted);font-size:12px;text-align:center}
.tag{font-size:11px;font-weight:500;color:var(--acc);border:1px solid var(--line);border-radius:999px;padding:1px 7px;margin-left:6px;vertical-align:2px}
.sum{margin:0;color:var(--ink)}.why{margin:0;color:var(--muted)}
.ph{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px}.ph img{width:100%;border-radius:4px}
details summary{cursor:pointer;color:var(--muted);font-size:13px}
</style>
<div class="wrap">
  <header style="display:grid;gap:8px">
    <h1>VBVR Natural Videos</h1>
    <p class="lede">Round 11: one video per VBVR bench sample, made by Gemini Omni from a natural first photograph and a natural last photograph (real everyday objects, detailed backgrounds) with a planned prompt. Each frame pair and each video was checked by a reviewer; a sample gets up to three Omni attempts and the best-scored one is shown. Scores: 4–5 accepted, 3 right ending with one visible flaw, 1–2 failed. The Blender reference plays on the left. Fixes after the first pass (owner, 2026-10-01): samples with one flaw got up to two more Omni draws with reviewer-written prompts ("extra draws"), and samples whose image-model frames were rejected three times got <em>composed</em> frames — the first photograph's own objects cut out and moved to their end pose, so sizes and the rest of the scene cannot change ("composed frames"). Samples whose single take kept faking the middle of a multi-step task (relabelled boxes, bent pipes, stretched clock hands, duplicated toys) were remade with a composed photograph at every step and one short Omni clip per step, joined at the original length ("per-step keyframes").</p>
  </header>
  <div class="stats"><span class="stat"><b>__ACCEPTED__</b>accepted</span><span class="stat"><b>__FLAWED__</b>one flaw</span><span class="stat"><b>__FAILED__</b>failed or no video</span><span class="stat"><b>__OPEN__</b>still in progress</span><span class="stat"><b>__TOTAL__</b>samples</span></div>
  <div class="filters" role="group" aria-label="Filter">
    <button type="button" data-f="accepted" aria-pressed="true">Accepted</button>
    <button type="button" data-f="flawed" aria-pressed="false">One flaw</button>
    <button type="button" data-f="failed" aria-pressed="false">Failed</button>
    <button type="button" data-f="all" aria-pressed="false">All finished</button>
  </div>
  <section class="grid" id="grid">
__CARDS__
  </section>
</div>
<script>
const btns=[...document.querySelectorAll('.filters button')];
function apply(f){btns.forEach(b=>b.setAttribute('aria-pressed',b.dataset.f===f?'true':'false'));
document.querySelectorAll('.card').forEach(c=>{c.hidden=!(f==='all'||c.dataset.tier===f)});}
btns.forEach(b=>b.addEventListener('click',()=>apply(b.dataset.f)));apply('accepted');
</script>
"""


if __name__ == "__main__":
    main()
