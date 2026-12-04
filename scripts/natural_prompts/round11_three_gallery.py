"""Local three-photo experiment gallery with actual videos and paired baseline results."""
import html
import json
import subprocess
from pathlib import Path
from urllib.parse import quote


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def build(root, manifest):
    rows = []
    for item in manifest["items"]:
        folder = root / item["directory"]
        state = read(folder / "state.json", {})
        source = read(folder / "source.json", {})
        videos = []
        for n in range(1, state.get("video_n", 0) + 1):
            call = folder / "calls" / f"video-{n:02d}"
            result = read(call / "result.json", {})
            if not result.get("path"):
                continue
            verdict = read(folder / "calls" / f"video-{n:02d}-review/result.json", {}).get("value")
            override = state.get("video_adjudications", {}).get(str(n))
            if override:
                verdict = read(root / override, {}).get("value", verdict)
            videos.append({"attempt": n, "src": result["path"], "review": verdict,
                "accepted": state.get("stage") == "accepted" and state.get("accepted_attempt") == n,
                "context": read(call / "context.json", {})})
        old = read(root / "baseline" / item["directory"] / "state.json", {})
        basevideo = old.get("selected_video") or old.get("video")
        rows.append({"key": item["key"], "family": item["family"], "stage": state.get("stage", "prepared"),
            "reason": state.get("reason", ""), "task": source.get("source_prompt"), "videos": videos,
            "photos": {k: state.get(k) for k in ("first", "middle", "last")},
            "midpoint": state.get("middle_plan", {}), "gate": state.get("frame_gate"),
            "audit": read(folder / "independent-audit.json"),
            "independent_triplet_reviews": read(folder / "independent-triplet-reviews.json", []),
            "baseline": {"src": "baseline/" + basevideo if basevideo else None,
                         "review": old.get("latest_review"), "stage": old.get("stage")}})
    summary = read(root / "summary.json", {})
    summary["generated_middle_images"] = len(list(root.glob("*/*/calls/middle-*/image.png")))
    summary["method"] = manifest["method"]
    (root / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (root / "results.json").write_text(json.dumps({"method": manifest["method"], "summary": summary, "families": rows}, indent=2) + "\n")
    payload = json.dumps({"rows": rows, "summary": summary}).replace("</", "<\\/")
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VBVR · Three-photo video experiment</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#101820;color:#edf2f7;font:16px/1.5 system-ui}header,main{max-width:1450px;margin:auto;padding:24px}h1{font-size:32px;margin:.2em 0}h2{font-size:22px}.muted{color:#a9bacb}a{color:#9dd6ff}button,select{font:inherit;color:inherit;background:#223649;border:1px solid #435d74;padding:8px;border-radius:5px}.controls{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.stats{padding:14px;background:#213243;border-radius:6px;margin:16px 0}article{background:#192633;border:1px solid #34495b;border-radius:10px;padding:20px;margin-bottom:24px}video,img{width:100%;display:block;max-height:480px;object-fit:contain;background:#080d12}.clips,.photos{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}.photos{grid-template-columns:repeat(3,1fr)}figure{margin:0}figcaption{font-size:13px;color:#becada;padding:7px 0}.badge{font-size:13px;padding:4px 8px;border-radius:4px;background:#34475c}.accepted{background:#215f4a}.pending{background:#735829}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;background:#101b25;padding:14px;max-height:450px;overflow:auto}details{margin:12px 0}summary{cursor:pointer;color:#9dd6ff}.empty{padding:28px;border:1px dashed #526579;color:#becada}[hidden]{display:none!important}@media(max-width:650px){.photos{grid-template-columns:1fr}header,main{padding:14px}}</style>
<header><p class="muted">VBVR / FIRST · MIDDLE · LAST</p><h1>20-family video rework</h1>
<p>One continuous shot guided by three reviewed natural photographs. The middle image is a timed reference, not a guaranteed fixed keyframe.</p>
<div class="stats" id="stats"></div><p id="runtime" class="muted"></p>
<div class="controls"><select id="filter"><option value="generated">New videos</option><option value="accepted">Accepted videos only</option><option value="all">All 20 families and frame progress</option></select><select id="family"><option value="">All families</option></select><button onclick="location.reload()">Refresh results</button><a href="index.html">Complete prompts and reviews</a></div></header><main id="cards"></main><script>
const DATA=__DATA__;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const media=p=>encodeURI(p).replace(/'/g,'%27');
const detail=(title,value)=>`<details><summary>${esc(title)}</summary><pre>${esc(JSON.stringify(value,null,2))}</pre></details>`;
function render(){const f=document.querySelector('#family').value,filter=document.querySelector('#filter').value;
let rows=DATA.rows.filter(r=>(!f||r.family===f)&&(filter==='all'||(filter==='accepted'?r.videos.some(v=>v.accepted):r.videos.length)));
rows.sort((a,b)=>Number(b.stage==='accepted')-Number(a.stage==='accepted'));
document.querySelector('#cards').innerHTML=rows.length?rows.map(r=>{
const clips=r.videos.filter(v=>filter!=='accepted'||v.accepted).sort((a,b)=>Number(b.accepted)-Number(a.accepted)).map(v=>`<section><h3>Three photos · attempt ${v.attempt} <span class="badge ${v.accepted?'accepted':!v.review?'pending':''}">${v.accepted?'ACCEPTED':v.review?'NOT SELECTED':'AWAITING REVIEW'} · ${v.review?.score??'?'}/5</span></h3><video controls playsinline preload="metadata" src="${media(v.src)}"></video><p>${esc(v.review?.summary||'Review pending; this video is not approved.')}</p>${detail('Full video review and midpoint evidence',v.review)}${detail('Generation prompt and correction',v.context)}</section>`).join('');
const baseline=r.baseline.src?`<details><summary>Compare previous two-photo result · ${r.baseline.review?.score??'?'}/5 (${esc(r.baseline.stage)})</summary><video controls playsinline preload="none" src="${media(r.baseline.src)}"></video>${detail('Previous review',r.baseline.review)}</details>`:'<p class="muted">No baseline video passed the previous frame gate.</p>';
const photos=['first','middle','last'].map(k=>`<figure>${r.photos[k]?`<a href="${media(r.photos[k])}"><img loading="lazy" src="${media(r.photos[k])}"></a>`:'<div class="empty">Not generated yet</div>'}<figcaption>Natural ${k} ${k==='middle'&&r.midpoint.midpoint_time_ms?'· '+r.midpoint.midpoint_time_ms/1000+'s':''}</figcaption></figure>`).join('');
return `<article><h2>${esc(r.key)} <span class="badge">${esc(r.stage.replaceAll('_',' '))}</span></h2><p>${esc(r.task)}</p>${r.audit?`<p>${esc(r.audit.review_assessment)}</p>${detail('Independent audit evidence and repair guidance',r.audit)}`:''}${r.reason?detail('Runner stop reason (original review preserved)',r.reason):''}<div class="clips">${clips||'<div class="empty">No new video yet. See the stage and audit for remaining work.</div>'}</div>${baseline}<details ${r.videos.length?'':'open'}><summary>First / middle / last photos and checkpoint</summary><div class="photos">${photos}</div><p>${esc(r.midpoint.checkpoint||'Checkpoint planning pending.')}</p>${detail('Full middle-frame plan',r.midpoint)}${detail('Three-photo approval record',r.gate)}${detail('Independent three-photo reviews',r.independent_triplet_reviews)}</details></article>`;
}).join(''):'<div class="empty">No new reviewed results in this view yet. Select “All 20 families and frame progress” to inspect preparation. Photographs are not counted as videos.</div>';
}
document.querySelector('#family').innerHTML+=DATA.rows.map(r=>`<option>${esc(r.family)}</option>`).join('');
document.querySelectorAll('select').forEach(x=>x.onchange=render);
const requested=new URLSearchParams(location.search).get('view');if(['all','accepted','generated'].includes(requested))document.querySelector('#filter').value=requested;
function status(s){document.querySelector('#stats').textContent=`${s.generated_videos||0} new videos · ${s.accepted_samples||0}/20 accepted families · ${s.generated_first_images||0} first / ${s.generated_middle_images||0} middle / ${s.generated_last_images||0} last photos`;
document.querySelector('#runtime').textContent=(s.runtime?.status||'Prepared').replaceAll('_',' ')+' · '+(s.runtime?.reason||'');}
status(DATA.summary);render();if(location.protocol!=='file:')setInterval(async()=>{try{const s=await(await fetch('summary.json?t='+Date.now(),{cache:'no-store'})).json();if(s.generated_videos!==DATA.summary.generated_videos||s.accepted_samples!==DATA.summary.accepted_samples){if(![...document.querySelectorAll('video')].some(v=>!v.paused))location.reload();}status(s);}catch(e){}},30000);
</script></html>'''.replace("__DATA__", payload)
    tmp = root / "videos.tmp.html"
    tmp.write_text(page)
    tmp.replace(root / "videos.html")
    marker = root / ".opened-reviewed-videos"
    all_done = all(row["stage"] in {"accepted", "rejected_frames", "rejected_source", "rejected_video", "hold"} for row in rows)
    ready = summary.get("accepted_samples", 0) > 0 or (all_done and any(row["videos"] for row in rows))
    if manifest.get("auto_open_reviewed") and ready and not marker.exists():
        view = "accepted" if summary.get("accepted_samples", 0) else "generated"
        url = manifest["browser_url"] + "?view=" + view
        result = subprocess.run(["open", "-a", "Google Chrome", url], capture_output=True, timeout=15)
        if result.returncode == 0:
            marker.write_text(url + "\n")
