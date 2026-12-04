# ruff: noqa: E501  (HTML/CSS templates)
"""Build the comparison page for the WorldReasonBench Omni trials (``outputs/wrb-omni/page``).

Per item it shows the first frame, the benchmark's Difficult prompt, the planner's solution and
Omni prompt, our two Omni draws (raw prompt, planned prompt) and the reference videos other
generators produced for the same item (WorldRewardBench), re-encoded to web size.

Usage:
    python scripts/worldreasonbench/omni_page.py
"""

import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/wrb-omni"
PAGE = OUT / "page"
ITEMS = [
    ("wk-046", "wk", "World Knowledge"),
    ("hc-001", "hc", "Human-Centric"),
    ("lr-099", "lr", "Logic Reasoning"),
    ("lr-064", "lr", "Logic Reasoning"),
    ("ib-066", "ib", "Information-Based"),
]
REF_ORDER = [
    "Veo-3.1-Fast", "Seedance-2.0", "Kling-3.0", "Sora-2-8s", "Wan-2.6", "Wan-2.2",
    "LTX-2.3", "HunyuanVideo-1.5", "LongCat-Video", "UniVideo",
]  # fmt: skip
REF_LABEL = {
    "Veo-3.1-Fast": "Veo 3.1 Fast",
    "Seedance-2.0": "Seedance 2.0",
    "Kling-3.0": "Kling 3.0",
    "Sora-2-8s": "Sora 2",
    "Wan-2.6": "Wan 2.6",
    "Wan-2.2": "Wan 2.2 (open)",
    "LTX-2.3": "LTX 2.3 (open)",
    "HunyuanVideo-1.5": "HunyuanVideo 1.5 (open)",
    "LongCat-Video": "LongCat-Video (open)",
    "UniVideo": "UniVideo (open)",
}


def probe(path: Path) -> str:
    """``"1280x720 · 8.0 s"`` for a video, from ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    info = json.loads(out)
    stream = info["streams"][0]
    return f"{stream['width']}×{stream['height']} · {float(info['format']['duration']):.1f} s"


def motion(path: Path) -> float:
    """Mean absolute frame-to-frame change (0-255 grey levels) at 64x36, 8 fps: a speed proxy."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", "fps=8,scale=64:36,format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 36, 64).astype(float)
    return float(np.abs(np.diff(frames, axis=0)).mean())


def esc(text: str) -> str:
    """HTML-escape ``text``."""
    return html.escape(text, quote=True)


def video_tile(src: str, label: str, meta: str, cls: str = "") -> str:
    """One labelled video tile."""
    return (
        f'<figure class="tile {cls}"><video controls preload="metadata" playsinline '
        f'src="{src}"></video><figcaption><strong>{esc(label)}</strong>'
        f"<span>{esc(meta)}</span></figcaption></figure>"
    )


def missing_tile(label: str, why: str) -> str:
    """Placeholder for an arm with no video yet."""
    return (
        f'<figure class="tile ours missing"><div class="gap">{esc(why)}</div>'
        f"<figcaption><strong>{esc(label)}</strong><span>no video yet</span></figcaption></figure>"
    )


def item_section(item: str, dim: str, dim_name: str) -> str:
    """HTML for one item."""
    base = OUT / item
    meta = json.loads((base / "item.json").read_text())
    plans = {
        name: json.loads((base / f).read_text())
        for name, f in (("v1", "plan.json"), ("v2", "plan_v2.json"))
        if (base / f).exists()
    }
    plan = plans.get("v2") or plans.get("v1")
    Image.open(base / "first_frame.png").convert("RGB").save(
        PAGE / "img" / f"{item}.jpg", quality=85
    )

    ours = []
    arms = (
        ("raw", "Omni · benchmark prompt"),
        ("plan", "Omni · planned v1 (static camera)"),
        ("plan2", "Omni · planned v2 (camera + pacing)"),
    )
    for arm, label in arms:
        mp4 = base / f"{arm}.mp4"
        if mp4.exists():
            shutil.copy(mp4, PAGE / "vid" / f"{item}__omni-{arm}.mp4")
            info = f"{probe(mp4)} · motion {motion(mp4):.1f}"
            ours.append(video_tile(f"vid/{item}__omni-{arm}.mp4", label, info, "ours"))
        else:
            log = base / f"{arm}.log.json"
            why = "Not generated yet."
            if log.exists():
                entry = json.loads(log.read_text())
                n = len(entry.get("history", [])) or 1
                why = f"The Omni API stalled on {n} attempt(s); retrying."
            ours.append(missing_tile(label, why))

    refs = []
    tag = item.replace("-", "")
    for model in REF_ORDER:
        src = PAGE / "vid" / f"{tag}__{model}.mp4"
        raw = OUT / "refs" / f"{tag}__{model}.mp4"
        if src.exists() and raw.exists():
            info = f"{probe(raw)} · motion {motion(raw):.1f}"
            refs.append(video_tile(f"vid/{src.name}", REF_LABEL[model], info, "ref"))

    plan_html = "<p class='note'>The planner has not returned yet.</p>"
    if plan:
        text = "".join(f"<li>“{esc(t)}”</li>" for t in plan.get("onscreen_text", []))
        model = esc(plan["_model"])
        text_html = f"<p><b>Text to write:</b></p><ul>{text}</ul>" if text else ""
        camera = esc(plan.get("camera", ""))
        camera_html = f'<p class="mech"><b>Camera (v2).</b> {camera}</p>' if camera else ""
        prompts_html = ""
        for version, entry in sorted(plans.items(), reverse=True):
            words = len(entry["omni_prompt"].split())
            prompts_html += (
                f"<details><summary>Omni prompt, planned {version} ({words} words)</summary>"
                f'<p class="prompt">{esc(entry["omni_prompt"])}</p></details>'
            )
        plan_html = f"""
        <details open><summary>Planner's solution <span class="muted">({model})</span></summary>
          <p>{esc(plan["solution"])}</p>
          <p class="mech"><b>Mechanism.</b> {esc(plan["mechanism"])}</p>
          {text_html}
        </details>
        {camera_html}
        {prompts_html}"""

    return f"""
    <section class="item" data-dim="{dim}" id="{item}">
      <header class="ihead">
        <span class="dim">{esc(dim_name)}</span>
        <h2>{esc(meta["sub_category"])}</h2>
        <span class="slate">{esc(item.upper().replace("-", "·"))}</span>
      </header>
      <div class="top">
        <figure class="first"><img src="img/{item}.jpg" alt="First frame of {esc(item)}">
          <figcaption>First frame (cropped to 16:9, 1280×720)</figcaption></figure>
        <div class="texts">
          <p class="lbl">Benchmark prompt (difficult)</p>
          <p class="bench">{esc(meta["difficult"])}</p>
          {plan_html}
        </div>
      </div>
      <p class="lbl">Our Omni videos · 720p · 8 s · 16:9 · one draw each · motion = mean frame-to-frame change</p>
      <div class="row ours-row">{"".join(ours)}</div>
      <p class="lbl">Same item, other generators (from WorldRewardBench, their native settings)</p>
      <div class="row">{"".join(refs) or "<p class='note'>No reference videos.</p>"}</div>
    </section>"""


CSS = """
:root{--bg:#EEF1F3;--surface:#fff;--sunk:#E3E8EC;--frame:#D6DCE1;--ink:#141C24;--muted:#56636F;
--line:#CCD4DB;--accent:#1F5F8B;--ours:#0F6E56;--wk:#3F7A2E;--hc:#B04A3C;--lr:#4450A8;--ib:#9A6A0A;
--f-d:"Barlow Condensed","Arial Narrow",sans-serif;--f-b:"Source Sans 3","Segoe UI",Roboto,Arial,sans-serif;
--f-m:"JetBrains Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#0E1317;--surface:#161D23;
--sunk:#1B242B;--frame:#0A0E11;--ink:#E4EAEF;--muted:#9AA8B4;--line:#29343D;--accent:#7FB6DD;--ours:#5DCAA5;
--wk:#8CC06C;--hc:#E68A7B;--lr:#A2ABF2;--ib:#E0B24E}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#0E1317;--surface:#161D23;--sunk:#1B242B;--frame:#0A0E11;
--ink:#E4EAEF;--muted:#9AA8B4;--line:#29343D;--accent:#7FB6DD;--ours:#5DCAA5;--wk:#8CC06C;--hc:#E68A7B;
--lr:#A2ABF2;--ib:#E0B24E}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font-family:var(--f-b);font-size:15px;line-height:1.5}
.wrap{max-width:1360px;margin:0 auto;padding-inline:20px;padding-block:28px 64px}
@media (max-width:520px){.wrap{padding-inline:16px}}
h1,h2{font-family:var(--f-d);font-weight:600;margin:0;text-wrap:balance}
h1{font-size:clamp(38px,5.5vw,58px);line-height:.95;font-weight:700}
.eyebrow,.lbl,.slate,.dim{font-family:var(--f-m);font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.intro{display:grid;gap:12px;max-width:900px}
.intro p{margin:0}
.recipe{margin-top:28px;background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:16px 18px;display:grid;gap:10px}
.recipe h2{font-size:24px}
.recipe ol{margin:0;padding-left:20px;display:grid;gap:6px}
.recipe code,.prompt{font-family:var(--f-m);font-size:12.5px}
.item{margin-top:40px;display:grid;gap:12px}
[data-dim="wk"]{--dc:var(--wk)}[data-dim="hc"]{--dc:var(--hc)}[data-dim="lr"]{--dc:var(--lr)}[data-dim="ib"]{--dc:var(--ib)}
.ihead{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;border-bottom:3px solid var(--dc);padding-bottom:6px}
.ihead h2{font-size:32px}
.ihead .dim{color:var(--dc)}
.ihead .slate{margin-left:auto}
.top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:18px;align-items:start}
@media (max-width:860px){.top{grid-template-columns:1fr}}
.first{margin:0}
.first img{display:block;width:100%;border-radius:4px;background:var(--frame)}
.first figcaption{font-size:12.5px;color:var(--muted);margin-top:4px}
.texts{display:grid;gap:8px;align-content:start;min-width:0}
.texts p{margin:0}
.bench{font-size:16px}
details{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:8px 12px}
summary{cursor:pointer;font-weight:600}
details p,details ul{margin:6px 0 0}
.mech{color:var(--muted)}
.muted,.note{color:var(--muted)}
.prompt{white-space:pre-wrap;overflow-wrap:anywhere}
.row{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:12px}
.ours-row{grid-template-columns:repeat(auto-fill,minmax(min(380px,100%),1fr))}
.tile{margin:0;background:var(--surface);border:1px solid var(--line);border-radius:6px;overflow:hidden}
.tile.ours{border:2px solid var(--ours)}
.tile video{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:var(--frame)}
.tile figcaption{display:flex;justify-content:space-between;gap:8px;padding:7px 10px;font-size:13.5px}
.tile figcaption span{font-family:var(--f-m);font-size:11.5px;color:var(--muted)}
.tile.ours figcaption strong{color:var(--ours)}
.gap{aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;padding:16px;text-align:center;background:var(--sunk);color:var(--muted)}
"""


def main() -> int:
    """Write ``outputs/wrb-omni/page/index.html``."""
    (PAGE / "img").mkdir(parents=True, exist_ok=True)
    (PAGE / "vid").mkdir(parents=True, exist_ok=True)
    sections = "".join(item_section(*it) for it in ITEMS)
    done = len(list(PAGE.glob("vid/*__omni-*.mp4")))
    page = f"""<title>Omni WorldReasonBench Trials</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=JetBrains+Mono:wght@400;500&family=Source+Sans+3:wght@400;600&display=swap">
<style>{CSS}</style>
<div class="wrap">
  <header class="intro">
    <p class="eyebrow">WorldReasonBench · Gemini Omni (gemini-omni-1.1-flash) · image-to-video</p>
    <h1>Omni WorldReasonBench Trials</h1>
    <p>Five items from five different sub-categories, covering all four dimensions. For each, Omni animated the
    benchmark's first frame three times: from the benchmark's own Difficult prompt, and from two versions of a prompt
    written by a planner model that first solves the item. All at 720p, 8 s, 16:9, thinking level high, one draw each
    ({done} of 15 videos generated). Below them are the videos other generators made for the same item.</p>
    <p><b>v1 → v2.</b> v1 forced a static camera and paced one event per 2 s with a 1.5–2 s still hold, so objects
    that left the frame were lost (the falling ball and feathers) and processes ran slowly (2–10× less motion than the
    benchmark-prompt videos). v2 lets the planner choose the camera per task and asks for the complete process at
    real-time speed.</p>
  </header>
  <section class="recipe" aria-label="How the planned prompt is built">
    <h2>How the planned prompt is built</h2>
    <ol>
      <li><b>Solve first.</b> A reasoning model (<code>gemini-3.1-pro-preview</code>) sees only the first frame and the
      Difficult prompt, never the benchmark's questions or answers. It lists what is in the frame (with any text verbatim), states what the task asks,
      works out the correct outcome and the mechanism behind it, and computes any numbers.</li>
      <li><b>Choose the camera (v2).</b> Static only if everything that matters stays in frame; otherwise one smooth
      tilt, pan or follow that ends framed on the outcome. Never a cut.</li>
      <li><b>Script the shot.</b> It writes 3–5 timed beats that show the complete process at real-time speed (v2): the first
      change within 1 s, slow processes as a time-lapse, the outcome reached by 6.5 s and held at most 1 s, and a hand
      shown whenever something must be moved by a person.</li>
      <li><b>Write the Omni prompt</b> (90–200 words): “In a single continuous shot with no cuts,” plus the chosen camera, a one-line
      scene anchor, the beats with <code>[0-2s]</code> timecodes and speed words, one mechanism sentence, any text to write
      (verbatim, at most 4 strings), what must stay unchanged, then negatives (no cuts, no slow motion, no captions, no music
      or voice-over, no unrelated new objects) and “Use this image as the starting frame.” v1 instead always used a
      static, locked-off camera and “no camera movement”.</li>
    </ol>
    <p class="note">Why: commercial generators already rewrite prompts with an LLM (Veo, Wan's <code>prompt_extend</code>, Seedance,
    LTX). Turning Wan 2.5's rewriter off drops its GSM8K accuracy from 78.4% to 0% (Thinking with Video, arXiv 2511.04570).
    Omni is multi-shot by default and does not follow final-state-only prompts well, and WorldReasonBench's questions penalise jumping
    straight to the answer. The reasoning in the planned arm is the planner's, so read it as <i>planner + Omni</i>.</p>
  </section>
  {sections}
</div>"""
    (PAGE / "index.html").write_text(page)
    print(PAGE / "index.html", done, "Omni videos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
