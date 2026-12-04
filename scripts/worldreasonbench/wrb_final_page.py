# ruff: noqa: E501  (HTML/CSS templates)
"""Build the final WorldReasonBench x Omni gallery: one page per dimension plus an index.

Per item: the benchmark prompt, our final Omni video (best-reviewed attempt) with its review
score, attempt count and reviewer summary, and the authors' videos for the same item from
WorldRewardBench (a commercial model where one exists, else none, plus Wan 2.2), re-encoded small.

Usage:
    python scripts/worldreasonbench/wrb_final_page.py            # build pages under outputs/wrb-omni-full/pages
"""

import html
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "outputs/wrb-omni-full"
AUTH = ROOT / "outputs/wrb-omni"
PAGES = RUN / "pages"
DIMS = [
    ("wk", "World Knowledge"),
    ("hc", "Human-Centric"),
    ("lr", "Logic Reasoning"),
    ("ib", "Information-Based"),
]
LABEL = {"Veo-3.1-Fast": "Veo 3.1 Fast", "Kling-3.0": "Kling 3.0", "Seedance-2.0": "Seedance 2.0",
         "Sora-2-8s": "Sora 2", "Wan-2.6": "Wan 2.6"}  # fmt: skip


def esc(text: object) -> str:
    """HTML-escape."""
    return html.escape(str(text), quote=True)


def encode(src: Path, dest: Path, width: int, crf: int) -> None:
    """Re-encode ``src`` to web size (skipped when ``dest`` exists)."""
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    scale = f"scale='if(gt(iw,ih),min({width},iw),-2)':'if(gt(iw,ih),-2,min({width},ih))'"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", scale, "-c:v", "libx264",
         "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
         "48k", "-movflags", "+faststart", str(dest)],
        check=True,
    )  # fmt: skip


def item_card(item: str, plan: dict, page_dir: Path) -> tuple[str, dict]:
    """HTML card for one item and a stats record."""
    d = RUN / item.replace("/", "-")
    meta = json.loads((d / "item.json").read_text())
    final = json.loads((d / "final.json").read_text()) if (d / "final.json").exists() else None
    stem = item.replace("/", "-")
    tiles = []
    stat = {"item": item, "status": "pending", "score": None, "attempts": 0}
    if final and final.get("status") == "ok":
        n_att = len(list((d / "attempts").glob("a*.mp4")))
        stat.update(status="ok", score=final["score"], attempts=n_att)
        encode(d / final["video"], page_dir / "vid" / f"{stem}__omni.mp4", 854, 30)
        verdict = json.loads((d / "review" / f"a{final['attempt']}.verdict.json").read_text())
        history = " → ".join(
            str(json.loads(v.read_text())["score"])
            for v in sorted((d / "review").glob("a*.verdict.json"))
        )
        tiles.append(
            f'<figure class="tile ours"><video controls preload="metadata" playsinline src="vid/{stem}__omni.mp4"></video>'
            f"<figcaption><strong>Ours · Omni + planner v2</strong><span>attempt {final['attempt']} of {n_att} · scores {history}</span></figcaption>"
            f'<p class="rev">{esc(verdict.get("summary", ""))}</p></figure>'
        )
    else:
        reason = (final or {}).get("reason", "in progress")
        stat["status"] = "no_video" if final else "pending"
        tiles.append(
            f'<figure class="tile ours"><div class="gap">No final video ({esc(reason)})</div></figure>'
        )
    auth = plan.get(item)
    if auth and auth.get("commercial"):
        model, _ = auth["commercial"]
        src = AUTH / "authors" / f"{stem}__{model}.mp4"
        if src.exists():
            encode(src, page_dir / "vid" / f"{stem}__{model}.mp4", 640, 32)
            tiles.append(
                f'<figure class="tile"><video controls preload="metadata" playsinline src="vid/{stem}__{model}.mp4"></video>'
                f"<figcaption><strong>{esc(LABEL.get(model, model))}</strong><span>authors</span></figcaption></figure>"
            )
    if auth and auth.get("wan22"):
        src = AUTH / "refmatch" / f"{auth['dim_folder']}__{auth['task_id']}.mp4"
        if src.exists():
            encode(src, page_dir / "vid" / f"{stem}__wan22.mp4", 640, 32)
            tiles.append(
                f'<figure class="tile"><video controls preload="metadata" playsinline src="vid/{stem}__wan22.mp4"></video>'
                f"<figcaption><strong>Wan 2.2 (open)</strong><span>authors</span></figcaption></figure>"
            )
    if not auth:
        tiles.append(
            '<figure class="tile"><div class="gap">No authors\' video for this item</div></figure>'
        )
    score = stat["score"] or 0
    pill = (
        f'<span class="pill s{score}">{score}/5</span>'
        if score
        else '<span class="pill s0">no video</span>'
    )
    card = f"""
    <article class="card" data-sub="{esc(meta["sub_category"])}" data-score="{score}" id="{stem}">
      <header>{pill}<span class="slate">{esc(item.upper().replace("/", "·"))}</span><span class="sub">{esc(meta["sub_category"])}</span></header>
      <p class="prompt">{esc(meta["difficult"])}</p>
      <div class="tiles">{"".join(tiles)}</div>
    </article>"""
    return card, stat


CSS = """
:root{--bg:#EEF1F3;--surface:#fff;--sunk:#E3E8EC;--frame:#D6DCE1;--ink:#141C24;--muted:#56636F;--line:#CCD4DB;--ours:#0F6E56;--accent:#1F5F8B;
--s5:#0F6E56;--s4:#4E9A7E;--s3:#C08A1E;--s2:#C2543A;--s1:#8E2A1C;--s0:#8B96A0;
--f-d:"Barlow Condensed","Arial Narrow",sans-serif;--f-b:"Source Sans 3","Segoe UI",Roboto,Arial,sans-serif;--f-m:"JetBrains Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#0E1317;--surface:#161D23;--sunk:#1B242B;--frame:#0A0E11;--ink:#E4EAEF;--muted:#9AA8B4;--line:#29343D;--ours:#5DCAA5;--accent:#7FB6DD;--s5:#5DCAA5;--s4:#3F8F74;--s3:#D9A441;--s2:#DE6F55;--s1:#B0402E;--s0:#5E6A74}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#0E1317;--surface:#161D23;--sunk:#1B242B;--frame:#0A0E11;--ink:#E4EAEF;--muted:#9AA8B4;--line:#29343D;--ours:#5DCAA5;--accent:#7FB6DD;--s5:#5DCAA5;--s4:#3F8F74;--s3:#D9A441;--s2:#DE6F55;--s1:#B0402E;--s0:#5E6A74}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font-family:var(--f-b);font-size:15px;line-height:1.5}
.wrap{max-width:1400px;margin:0 auto;padding-inline:20px;padding-block:28px 64px}
@media (max-width:520px){.wrap{padding-inline:16px}}
h1{font-family:var(--f-d);font-size:clamp(34px,5vw,52px);line-height:1;margin:0;font-weight:700;text-wrap:balance}
.eyebrow,.slate{font-family:var(--f-m);font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.lede{max-width:80ch}
.stats{display:flex;flex-wrap:wrap;gap:8px 26px;margin:10px 0 0}
.stats div{display:grid}.stats dt{font-family:var(--f-m);font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.stats dd{margin:0;font-family:var(--f-d);font-size:26px;font-weight:600;font-variant-numeric:tabular-nums}
.bar{position:sticky;top:env(safe-area-inset-top,0px);z-index:3;background:color-mix(in srgb,var(--bg) 94%,transparent);backdrop-filter:blur(6px);padding:10px 0;margin-top:18px;display:flex;flex-wrap:wrap;gap:6px;border-bottom:1px solid var(--line)}
.chip{border:1px solid var(--line);background:var(--surface);border-radius:999px;padding:3px 10px;font-size:13px;cursor:pointer;color:var(--ink)}
.chip[aria-pressed="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.cards{display:grid;gap:22px;margin-top:18px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:12px;display:grid;gap:8px}
.card header{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
.sub{font-size:13px;color:var(--muted)}
.prompt{margin:0;font-size:14.5px;max-width:110ch}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(360px,100%),1fr));gap:10px;align-items:start}
.tile{margin:0;border:1px solid var(--line);border-radius:5px;overflow:hidden;background:var(--sunk)}
.tile.ours{border:2px solid var(--ours)}
.tile video{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:var(--frame)}
.tile figcaption{display:flex;justify-content:space-between;gap:8px;padding:6px 9px;font-size:13px;background:var(--surface)}
.tile figcaption span{font-family:var(--f-m);font-size:11px;color:var(--muted)}
.tile.ours strong{color:var(--ours)}
.rev{margin:0;padding:0 9px 8px;font-size:12.5px;color:var(--muted);background:var(--surface)}
.gap{aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;padding:14px;text-align:center;color:var(--muted)}
a{color:var(--accent)}
.pill{font-family:var(--f-m);font-size:11.5px;font-weight:500;padding:1px 8px;border-radius:999px;color:#fff;background:var(--s0)}
.pill.s5{background:var(--s5)}.pill.s4{background:var(--s4)}.pill.s3{background:var(--s3)}.pill.s2{background:var(--s2)}.pill.s1{background:var(--s1)}
.grp{display:flex;flex-wrap:wrap;gap:6px}.bar .grp+.grp{padding-left:10px;border-left:1px solid var(--line)}
.count{margin-left:auto;align-self:center;font-family:var(--f-m);font-size:12px;color:var(--muted)}
.top{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13.5px;margin-bottom:18px}.top b{font-weight:600}
.chip:focus-visible,.idx a:focus-visible,.top a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
h2{font-family:var(--f-d);font-size:28px;margin:34px 0 8px;font-weight:600}
.tbl{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);vertical-align:middle}th{font-family:var(--f-m);font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:500}
td.n{text-align:right}.stack{display:flex;height:14px;min-width:160px;border-radius:3px;overflow:hidden;background:var(--sunk)}
.stack i{display:block;height:100%}.stack .s5{background:var(--s5)}.stack .s4{background:var(--s4)}.stack .s3{background:var(--s3)}.stack .s2{background:var(--s2)}.stack .s1{background:var(--s1)}.stack .s0{background:var(--s0)}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--muted);margin:6px 0}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.legend .s5{background:var(--s5)}.legend .s4{background:var(--s4)}.legend .s3{background:var(--s3)}.legend .s2{background:var(--s2)}.legend .s1{background:var(--s1)}.legend .s0{background:var(--s0)}
.prose{max-width:78ch}.prose li{margin:4px 0}
.idx{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:14px;margin-top:22px}
.idx a{display:grid;gap:4px;padding:14px;background:var(--surface);border:1px solid var(--line);border-radius:6px;text-decoration:none;color:var(--ink)}
.idx a strong{font-family:var(--f-d);font-size:24px}
"""
FONTS = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=JetBrains+Mono:wght@400;500&family=Source+Sans+3:wght@400;600&display=swap">'
JS = """<script>
(function(){const subs=[...document.querySelectorAll('.chip.sb')],fs=[...document.querySelectorAll('.chip.sc')];const cards=[...document.querySelectorAll('.card')];const count=document.querySelector('.count');
let sub=null,f='all';const keep=s=>f==='all'||(f==='acc'&&s>=4)||(f==='low'&&s>0&&s<4)||(f==='none'&&s===0);
function apply(){let n=0;cards.forEach(c=>{c.hidden=(!!sub&&c.dataset.sub!==sub)||!keep(+c.dataset.score);if(!c.hidden)n++;});
subs.forEach(b=>b.setAttribute('aria-pressed',String((b.dataset.sub||null)===sub)));fs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.f===f)));count.textContent=n+' shown';}
subs.forEach(b=>b.addEventListener('click',()=>{sub=b.dataset.sub||null;apply();}));fs.forEach(b=>b.addEventListener('click',()=>{f=b.dataset.f;apply();}));apply();})();
</script>"""
SCORE_CHIPS = ('<button class="chip sc" type="button" data-f="all">All scores</button>'
               '<button class="chip sc" type="button" data-f="acc">Accepted (4–5)</button>'
               '<button class="chip sc" type="button" data-f="low">Below 4</button>'
               '<button class="chip sc" type="button" data-f="none">No video</button>')  # fmt: skip


def top_nav(links: dict, here: str) -> str:
    """Links between the published pages (``pages/links.json``: key -> artifact URL)."""
    names = [("overview", "Overview")] + DIMS
    parts = [
        f"<b>{esc(n)}</b>" if k == here else f'<a href="{esc(links[k])}">{esc(n)}</a>'
        for k, n in names
        if k == here or k in links
    ]
    return f'<nav class="top" aria-label="Pages">{"".join(parts)}</nav>' if len(parts) > 1 else ""


def stats_html(stats: list[dict]) -> str:
    """Summary numbers for a set of items."""
    ok = [s for s in stats if s["status"] == "ok"]
    scores = [s["score"] for s in ok]
    dist = Counter(scores)
    mean = f"{sum(scores) / len(scores):.2f}" if scores else "–"
    return (
        '<dl class="stats">'
        f"<div><dt>Items</dt><dd>{len(stats)}</dd></div>"
        f"<div><dt>Final videos</dt><dd>{len(ok)}</dd></div>"
        f"<div><dt>Mean review score</dt><dd>{mean}</dd></div>"
        f"<div><dt>Score ≥ 4</dt><dd>{sum(v for k, v in dist.items() if k >= 4)}</dd></div>"
        f"<div><dt>Needed &gt; 1 attempt</dt><dd>{sum(s['attempts'] > 1 for s in ok)}</dd></div>"
        "</dl>"
    )


def stack(scores: list[int], n: int) -> str:
    """Stacked score-distribution bar, widths proportional to counts (0 = no video)."""
    dist = Counter(scores)
    return '<div class="stack" role="img" aria-label="{}">{}</div>'.format(
        esc(", ".join(f"{dist[k]} × {k or 'no video'}" for k in (5, 4, 3, 2, 1, 0) if dist[k])),
        "".join(
            f'<i class="s{k}" style="width:{100 * dist[k] / n:.2f}%"></i>'
            for k in (5, 4, 3, 2, 1, 0)
            if dist[k]
        ),
    )


def overview(all_stats: dict, links: dict) -> None:
    """Write pages/overview/index.html: run totals, per-dimension and per-sub-category tables."""
    rows, retry = [], {"regenerate": [0, 0], "correct": [0, 0]}
    for dim, _ in DIMS:
        for s in all_stats[dim]:
            d = RUN / s["item"].replace("/", "-")
            verdicts = [
                json.loads(v.read_text()) for v in sorted((d / "review").glob("a*.verdict.json"))
            ]
            for a, b in zip(verdicts, verdicts[1:]):
                retry[a["action"]][0] += 1
                retry[a["action"]][1] += b["score"] > a["score"]
            reason = json.loads((d / "final.json").read_text()).get("reason", "")
            sub = json.loads((d / "item.json").read_text())["sub_category"]
            rows.append(
                {
                    **s,
                    "dim": dim,
                    "sub": sub,
                    "a1": verdicts[0]["score"] if verdicts else 0,
                    "reason": reason,
                }
            )

    def line(label: str, rs: list[dict]) -> str:
        ok = [r["score"] for r in rs if r["status"] == "ok"]
        return (
            f"<tr><td>{label}</td><td class=n>{len(rs)}</td><td class=n>{len(ok)}</td>"
            f"<td class=n>{sum(ok) / len(ok):.2f}</td><td class=n>{sum(x >= 4 for x in ok)} ({100 * sum(x >= 4 for x in ok) / len(rs):.0f}%)</td>"
            f"<td class=n>{sum(r['a1'] >= 4 for r in rs)}</td><td>{stack([r['score'] or 0 for r in rs], len(rs))}</td></tr>"
        )

    head = "<tr><th>{}</th><th>Items</th><th>Videos</th><th>Mean score</th><th>Accepted (4–5)</th><th>Accepted on draw 1</th><th>Score distribution</th></tr>"
    dim_rows = "".join(
        line(
            f'<a href="{esc(links[k])}">{esc(n)}</a>' if k in links else esc(n),
            [r for r in rows if r["dim"] == k],
        )
        for k, n in DIMS
    )
    dim_rows += line("<b>All</b>", rows)
    sub_rows = ""
    for k, n in DIMS:
        subs = sorted({r["sub"] for r in rows if r["dim"] == k})
        sub_rows += f'<tr><th colspan="7">{esc(n)}</th></tr>' + "".join(
            line(esc(sb), [r for r in rows if r["dim"] == k and r["sub"] == sb]) for sb in subs
        )
    ok = [r for r in rows if r["status"] == "ok"]
    a1 = [r["a1"] for r in rows if r["a1"]]
    blocked = [r["item"] for r in rows if r["status"] != "ok"]
    legend = "".join(
        f'<span><i class="s{k}"></i>{k if k else "no video"}</span>' for k in (5, 4, 3, 2, 1, 0)
    )
    page = f"""<title>WorldReasonBench Omni Run</title>{FONTS}<style>{CSS}</style>
<div class="wrap">
  {top_nav(links, "overview")}
  <p class="eyebrow">WorldReasonBench · Gemini Omni 1.1 Flash · 720p · 8 s · run of 2026-09-28/29</p>
  <h1>One Omni video per WorldReasonBench item</h1>
  <p class="lede">All {len(rows)} image-and-prompt items of WorldReasonBench, each generated by Gemini Omni from the benchmark's first frame and its difficult prompt. Planner v2 wrote every Omni prompt, a reviewer sub-agent scored every draw, and each item got at most three attempts with the best-scored one kept. The dimension pages put each final video beside the authors' videos for the same item.</p>
  <dl class="stats">
    <div><dt>Items</dt><dd>{len(rows)}</dd></div>
    <div><dt>Final videos</dt><dd>{len(ok)}</dd></div>
    <div><dt>Accepted (4–5)</dt><dd>{sum(r["score"] >= 4 for r in ok)}</dd></div>
    <div><dt>Mean review score</dt><dd>{sum(r["score"] for r in ok) / len(ok):.2f}</dd></div>
    <div><dt>Accepted on draw 1</dt><dd>{sum(x >= 4 for x in a1)}</dd></div>
    <div><dt>Draw-1 mean</dt><dd>{sum(a1) / len(a1):.2f}</dd></div>
  </dl>
  <nav class="idx" aria-label="Dimension pages">{"".join(f'<a href="{esc(links[k])}"><strong>{esc(n)}</strong><span>{len(all_stats[k])} items</span></a>' for k, n in DIMS if k in links)}</nav>
  <h2>By dimension</h2>
  <div class="legend">{legend}</div>
  <div class="tbl"><table><thead>{head.format("Dimension")}</thead><tbody>{dim_rows}</tbody></table></div>
  <h2>By sub-category</h2>
  <div class="tbl"><table><thead>{head.format("Sub-category")}</thead><tbody>{sub_rows}</tbody></table></div>
  <h2>How each video was made</h2>
  <ol class="prose">
    <li>The input image is fitted to 1280×720 or 720×1280 by its orientation: a centre crop when that loses at most 10%, otherwise the whole image on blurred bands.</li>
    <li>Planner v2 (Gemini 3.1 Pro) sees the image and the difficult prompt, never the benchmark's answers. It solves the task and writes one continuous-shot Omni prompt with a camera chosen for the task and timed beats that reach the outcome by 6.5 s.</li>
    <li>Gemini Omni generates 8 s at 720p from that prompt and the first frame.</li>
    <li>A Claude reviewer sub-agent reads 12 frames, the last frame and the input, then scores 1–5 for start frame, continuity and camera, physics, task completion, text, identity and quality. It accepts (4–5), asks for an Omni correction turn on the same interaction, or writes a revised prompt for a fresh draw.</li>
    <li>At most three attempts per item; the best-scored attempt is the final video (ties go to the later one).</li>
  </ol>
  <h2>What the retries did</h2>
  <p class="prose">A fresh draw from the reviewer's revised prompt raised the score on the next attempt {retry["regenerate"][1]} of {retry["regenerate"][0]} times. An Omni correction turn raised it {retry["correct"][1]} of {retry["correct"][0]} times: it keeps the video but rarely fixes timing, identity drift or written text. Retries took the accepted count from {sum(x >= 4 for x in a1)} on the first draw to {sum(r["score"] >= 4 for r in ok)}.</p>
  <h2>Reading these numbers</h2>
  <ul class="prose">
    <li>Scores come from the reviewer sub-agent judging the video against the plan. They are not WorldReasonBench's QA-based score, which this run has not computed.</li>
    <li>The final score is the best of up to three scores from the same reviewer, so it is biased upward relative to a single draw. The draw-1 numbers are the unselected baseline.</li>
    <li>{len(blocked)} items have no video: Omni's input policy refused the first frame ({esc(", ".join(blocked))}). The refusals were not worked around.</li>
    <li>Authors' videos come from WorldRewardBench, matched to items by first frame: a commercial model for 130 items (mostly Veo 3.1 Fast) and Wan 2.2 for 426. Ten items have none.</li>
    <li>WorldReasonBench's licence forbids redistribution without the authors' approval. Keep these pages private.</li>
  </ul>
</div>"""
    (PAGES / "overview").mkdir(parents=True, exist_ok=True)
    (PAGES / "overview" / "index.html").write_text(page)
    print("overview", len(rows), "items")


def main() -> int:
    """Write pages/<dim>/index.html and pages/index/index.html."""
    plan = json.loads((AUTH / "author_videos_plan.json").read_text())
    links_file = PAGES / "links.json"
    links = json.loads(links_file.read_text()) if links_file.exists() else {}
    all_stats = {}
    for dim, name in DIMS:
        page_dir = PAGES / dim
        items = sorted(p.name.replace("-", "/", 1) for p in RUN.glob(f"{dim}-*") if p.is_dir())
        cards, stats = [], []
        for item in items:
            card, stat = item_card(item, plan, page_dir)
            cards.append(card)
            stats.append(stat)
        all_stats[dim] = stats
        subs = sorted(
            {
                json.loads((RUN / i.replace("/", "-") / "item.json").read_text())["sub_category"]
                for i in items
            }
        )
        chips = '<button class="chip sb" type="button">All</button>' + "".join(
            f'<button class="chip sb" type="button" data-sub="{esc(s)}">{esc(s)}</button>'
            for s in subs
        )
        page = f"""<title>WorldReasonBench Omni · {esc(name)}</title>{FONTS}<style>{CSS}</style>
<div class="wrap">
  {top_nav(links, dim)}
  <p class="eyebrow">WorldReasonBench · Gemini Omni + planner v2 · reviewed, best of ≤3 attempts</p>
  <h1>{esc(name)}</h1>
  <p class="lede">Each item: the benchmark's difficult prompt, our final Omni video (the best-reviewed of at most three attempts: a first draw, then Omni correction turns or regenerations chosen by a reviewer), and the authors' videos for the same item from WorldRewardBench.</p>
  {stats_html(stats)}
  <nav class="bar" aria-label="Filters"><div class="grp" role="group" aria-label="Sub-category">{chips}</div><div class="grp" role="group" aria-label="Review score">{SCORE_CHIPS}</div><span class="count"></span></nav>
  <div class="cards">{"".join(cards)}</div>
</div>{JS}"""
        page_dir.mkdir(parents=True, exist_ok=True)
        (page_dir / "index.html").write_text(page)
        print(dim, len(items), "items")
    json.dump(all_stats, open(PAGES / "stats.json", "w"), indent=1)
    overview(all_stats, links)
    return 0


if __name__ == "__main__":
    sys.exit(main())
