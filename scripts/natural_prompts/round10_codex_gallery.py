"""Standalone, file://-compatible review page; never labels pending or rejected clips accepted."""
from collections import Counter
import html
import json
from pathlib import Path
from urllib.parse import quote


def load(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def build_gallery(root: Path, manifest):
    esc = lambda value: html.escape(str(value))
    url = lambda path: quote(str(path.relative_to(root)), safe="/")
    runtime = load(root / "runtime.json", {})
    counts = Counter()
    cards = []
    generated = 0
    for item in manifest["items"]:
        folder = root / item["directory"]
        source = load(folder / "source.json")
        state = load(folder / "state.json", {"stage": "not_prepared"})
        design = load(folder / "design.json", {})
        stage = state["stage"]
        counts[stage] += 1
        generated += state.get("video_n", 0)
        review = state.get("latest_review", {})
        media = []
        for name, label in (("abstract", "Abstract answer"), ("blender", "Blender reference")):
            video = folder / "source" / name / "video.mp4"
            poster = video.parent / "first.png"
            if video.exists():
                media.append(f'<figure><video controls preload="none" poster="{url(poster)}" src="{url(video)}"></video><figcaption>{label}</figcaption></figure>')
        for key, label in (("first", "Natural first frame"), ("middle", "Natural middle frame"), ("last", "Natural last frame")):
            if state.get(key):
                media.append(f'<figure><a href="{quote(state[key], safe="/")}"><img loading="lazy" src="{quote(state[key], safe="/")}"></a><figcaption>{label}</figcaption></figure>')
        attempt_cards = []
        for n in range(1, state.get("video_n", 0)+1):
            call = folder / "calls" / f"video-{n:02d}"
            result = load(call / "result.json", {})
            if not result.get("path"):
                continue
            verdict = load(folder / "calls" / f"video-{n:02d}-review" / "result.json", {}).get("value")
            if state.get("video_adjudications", {}).get(str(n)):
                verdict = load(root / state["video_adjudications"][str(n)], {}).get("value", verdict)
            accepted = state.get("accepted_attempt") == n and stage == "accepted"
            label = "ACCEPTED" if accepted else "Not selected" if verdict else "Awaiting review"
            context = load(call / "context.json", {})
            attempt_cards.append(f'<div class="attempt {"accepted" if accepted else ""}"><h4>Attempt {n} · {label}</h4>'
                f'<video controls preload="none" src="{quote(result["path"], safe="/")}"></video>'
                f'<p>{esc(context.get("mode", ""))} · Score {esc((verdict or {}).get("score", "pending"))}/5</p>'
                f'<pre>{esc(json.dumps(verdict, indent=2) if verdict else "Review pending")}</pre></div>')
        details = []
        photo_attempts = sorted((folder / 'calls').glob('first-*/image.png')) + sorted((folder / 'calls').glob('middle-*/image.png')) + sorted((folder / 'calls').glob('last-*/image.png'))
        if photo_attempts:
            attempts_html = ''.join(f'<figure><a href="{url(path)}"><img loading="lazy" src="{url(path)}"></a><figcaption>{esc(path.parent.name)}</figcaption></figure>' for path in photo_attempts)
            details.append(f'<details><summary>All photographic attempts ({len(photo_attempts)})</summary><div class="media">{attempts_html}</div></details>')
        for label, path in (("Object correspondence", folder / "design.json"), ("Planned prompt", folder / "prompt.txt"),
                            ("Full plan", folder / "plan.json"), ("Run state and frame gate", folder / "state.json")):
            if path.exists():
                details.append(f'<details><summary>{label}</summary><pre>{esc(path.read_text())}</pre></details>')
        frame_reviews = (sorted((folder / "calls").glob("*-review*/result.json"))
                         + sorted((folder / "calls").glob("pair-*/result.json"))
                         + sorted((folder / "calls").glob("size-*/result.json")))
        for path in frame_reviews:
            if path.parent.name.startswith("video-"):
                continue
            details.append(f'<details><summary>{esc(path.parent.name)}</summary><pre>{esc(path.read_text())}</pre></details>')
        for path in sorted(folder.glob('manual*.json')) + sorted(folder.glob('independent*.json')):
            details.append(f'<details><summary>Additional visual review · {esc(path.stem)}</summary><pre>{esc(path.read_text())}</pre></details>')
        cards.append(f'<article data-family="{esc(item["family"])}" data-stage="{esc(stage)}">'
            f'<h3>{esc(item["key"])} <span class="tag">{esc(stage.replace("_", " "))}</span></h3>'
            f'<p>{esc(source["source_prompt"] or source["prompt"])}</p>'
            f'<p class="muted">{esc(design.get("setting") or ("Blender reference: " + source["design_caption"]))}</p>'
            f'<p>{esc(state.get("reason", review.get("summary", "")))}</p>'
            f'<div class="media">{"".join(media)}</div>{"".join(details)}'
            f'<div class="attempts">{"".join(attempt_cards)}</div></article>')
    rejected = sum(n for k, n in counts.items() if k.startswith("rejected"))
    first_images = len(list(root.glob('*/*/calls/first-*/image.png')))
    last_images = len(list(root.glob('*/*/calls/last-*/image.png')))
    stats = {"families": len(manifest["families"]), "samples": len(manifest["items"]), "generated_videos": generated,
             "generated_first_images": first_images, "generated_last_images": last_images,
             "accepted_samples": counts["accepted"], "rejected_samples": rejected, "held_samples": counts["hold"],
             "states": dict(counts), "runtime": runtime}
    (root / "summary.json").write_text(json.dumps(stats, indent=2) + "\n")
    options = ''.join(f'<option>{esc(f)}</option>' for f in manifest["families"])
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Codex · VBVR natural video review</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#10151d;color:#e7edf6;font:16px/1.5 system-ui,sans-serif}
header,main{max-width:1500px;margin:auto;padding:24px}header{padding-bottom:8px}h1{font-size:30px;margin:6px 0}h2{font-size:20px}
.muted{color:#a5b4c8}.banner{border-left:4px solid #e7b962;padding:12px 18px;background:#242332}.stats{display:flex;gap:12px;flex-wrap:wrap}
.stat{background:#1b2636;padding:12px 24px;border-radius:8px}.stat strong{display:block;font-size:26px;color:#91d1ff}
.controls{position:sticky;top:0;background:#10151df2;padding:15px 0;z-index:2;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
select,button{font:inherit;padding:8px;background:#23354c;color:white;border:1px solid #425b7c;border-radius:5px}
article{border:1px solid #344154;background:#18212f;padding:20px;margin:0 0 22px;border-radius:10px}h3{margin:0 0 10px}
.tag{font-size:12px;background:#31425a;border-radius:4px;padding:4px 7px;margin-left:8px}.media,.attempts{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}
figure{margin:0}video,img{display:block;width:100%;max-height:420px;object-fit:contain;background:#090d14;border-radius:5px}
figcaption{color:#adbed5;font-size:13px;padding:6px 0}details{margin:9px 0}summary{cursor:pointer;color:#a8d8fc}
pre{font:13px/1.5 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:480px;overflow:auto;background:#101823;padding:12px}
.attempt{border:1px solid #495164;padding:12px;border-radius:6px}.accepted{border-color:#65c69d}a{color:#a8d8fc}[hidden]{display:none!important}
</style><header><p class="muted">CODEX EXPERIMENT · ROUND 10 + NATURAL LAST FRAME</p><h1>VBVR → photographic videos</h1>'''
    page += f'<p>{len(manifest["families"])} families · {len(manifest["items"])} samples · {esc(manifest["run"])}</p>'
    page += '<p><a href="videos.html"><strong>Watch generated Omni videos →</strong></a> · Playable clips only, approved video first.</p>'
    page += f'<div class="banner"><strong id="runtime-status">{esc(runtime.get("status", "Prepared; generation not started"))}</strong><br><span id="runtime-detail">{esc(runtime.get("reason", ""))}</span></div>'
    page += '<div class="stats">' + ''.join(f'<div class="stat"><strong>{v}</strong>{label}</div>' for label, v in
                    [("Samples", stats["samples"]), ("First photos", first_images), ("Last photos", last_images), ("Generated videos", generated), ("Accepted samples", counts["accepted"]),
                     ("Rejected samples", rejected), ("Held samples", counts["hold"])]) + '</div>'
    page += '<p class="muted">Nano Banana Pro first photo → reviewed last photo → Gemini 3.1 Pro motion plan → Omni → independent Pro video review. Three video attempts maximum; five last-photo attempts maximum. Only reviewed clips scoring 4–5 with all checks passing are accepted.</p>'
    protocol_link = ' · <a href="protocol.json">Method and resume command</a>' if (root / 'protocol.json').exists() else ''
    page += f'<details><summary>Selection and comparison scope</summary><p>Codex: {esc(", ".join(manifest["families"]))}</p><p>Claude (excluded): {esc(", ".join(manifest["excluded_claude_families"]))}</p><p>{esc(manifest["comparison_note"])}</p><a href="manifest.json">Manifest</a> · <a href="summary.json">Live summary</a>{protocol_link}</details></header>'
    page += f'<main><div class="controls"><label>Family <select id="family"><option value="">All 20</option>{options}</select></label><label>Show <select id="status"><option value="">All samples</option><option value="accepted">Accepted only</option><option value="rejected">Rejected only</option><option value="hold">Held only</option></select></label><button onclick="location.reload()">Refresh results</button><span id="visible"></span></div>'
    page += ''.join(cards) + '''</main><script>
function filter(){let n=0;const f=document.querySelector('#family').value,s=document.querySelector('#status').value;
document.querySelectorAll('article').forEach(e=>{e.hidden=!!((f&&e.dataset.family!==f)||(s&&!e.dataset.stage.startsWith(s)));if(!e.hidden)n++});
document.querySelector('#visible').textContent=n+' samples shown'}
document.querySelectorAll('select').forEach(e=>e.addEventListener('change',filter));filter();
if(location.protocol!=='file:')setInterval(async()=>{try{
 const r=await(await fetch('runtime.json?t='+Date.now(),{cache:'no-store'})).json();
 const s=await(await fetch('summary.json?t='+Date.now(),{cache:'no-store'})).json();
 document.querySelector('#runtime-status').textContent=r.status.replaceAll('_',' ');
 document.querySelector('#runtime-detail').textContent=(r.reason||[r.sample,r.stage].filter(Boolean).join(' · '))+' | '+
 (s.generated_first_images||0)+' first photos, '+(s.generated_last_images||0)+' last photos, '+s.generated_videos+' videos, '+s.accepted_samples+' accepted. Refresh results to view new artifacts.';
}catch(e){}},15000);
</script></html>'''
    temp = root / "index.tmp.html"
    if manifest.get("method") == "round11_first_middle_last_reference":
        page = page.replace("ROUND 10 + NATURAL LAST FRAME", "THREE-PHOTO EXPERIMENT")
        page = page.replace("Nano Banana Pro first photo → reviewed last photo → Gemini 3.1 Pro motion plan → Omni → independent Pro video review.", "Reviewed natural first, middle and last photos → Pro motion plan → Omni with a timed middle reference → full-video Pro review and independent agent acceptance review.")
    temp.write_text(page)
    temp.replace(root / "index.html")
