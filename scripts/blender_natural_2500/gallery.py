#!/usr/bin/env python3
"""Publish the natural Blender campaign gallery as renders arrive on the PVC.

Only index.html and gallery.json are written below --root. Media and job markers
remain owned by render workers. No PIL, Blender, network or third-party package
is required; publication and marker reading use Python's standard library.
"""

# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

STATUSES = ("planned", "probe", "rendered", "blocked", "failed")
MARKERS = {"complete.json", "blocked.json", "failure.json"}


def read_json(path):
    return json.loads(Path(path).read_text())


def atomic_write(path, value):
    path = Path(path)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(value, encoding="utf-8")
    temporary.replace(path)


def relative_url(path, root):
    return "/" + "/".join(quote(part, safe="") for part in path.relative_to(root).parts)


def marker_candidates(root):
    """Read existing leaves, rather than stat every planned media filename."""
    paths = []
    for phase in ("videos", "probes"):
        base = root / phase
        if not base.is_dir():
            continue
        for folder, directories, files in os.walk(base):
            depth = len(Path(folder).relative_to(base).parts)
            if depth >= 3:
                directories[:] = []
                paths.extend(Path(folder) / name for name in files if name in MARKERS)
    return paths


def read_marker(path):
    try:
        data = read_json(path)
        stamp = max(
            float(data.get(k, 0) or 0) for k in ("completed_unix", "updated_unix", "started_unix")
        )
        return path, data, max(stamp, path.stat().st_mtime)
    except (OSError, ValueError, TypeError):
        # Publication uses atomic rename. A damaged marker is not a success.
        return path, {"status": "failed", "error": "Unreadable progress marker"}, 0


def scan_progress(root):
    root = Path(root)
    indexed = {}
    paths = marker_candidates(root)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for path, marker, stamp in pool.map(read_marker, paths):
            pieces = path.relative_to(root).parts
            if len(pieces) != 5:
                continue
            phase, family, sample, variant, _ = pieces
            try:
                int(variant)
            except ValueError:
                continue
            key = (phase, family, sample, int(variant))
            if key in indexed and indexed[key]["stamp"] > stamp:
                continue
            status = marker.get("status")
            if path.name == "blocked.json":
                status = "blocked"
            elif path.name == "failure.json":
                status = "failed"
            elif status not in {"probe", "rendered"}:
                status = "failed"
            leaf = path.parent
            files = set(marker.get("files", {}))
            # A completion marker alone never gives a playable-video claim.
            if status == "rendered" and not (leaf / "video.mp4").is_file():
                status = "failed"
                marker = {**marker, "error": "Completed marker has no video.mp4"}
            stills = {}
            for label, names in {
                "first": ("probe_first.png", "first_frame.png", "first.png"),
                "mid": ("probe_mid.png", "middle.png", "middle_frame.png"),
                "last": ("probe_last.png", "last_frame.png", "last.png", "final_frame.png"),
            }.items():
                for name in names:
                    if name in files or (leaf / name).is_file():
                        stills[label] = relative_url(leaf / name, root)
                        break
            if status == "probe" and not stills:
                status = "failed"
                marker = {**marker, "error": "Probe marker has no review images"}
            review_path = leaf / "review.json"
            if review_path.is_file():
                try:
                    review = read_json(review_path)
                    reviewed_file = "video.mp4" if status == "rendered" else "render.json"
                    if (
                        review.get("bundle_id") == marker.get("bundle_id")
                        and review.get("artifact_sha256")
                        == marker.get("files", {}).get(reviewed_file, {}).get("sha256")
                    ):
                        marker = {
                            **marker,
                            "visual_review": review.get("visual_review", "pending"),
                            "semantic_review": review.get("semantic_review", "pending"),
                        }
                except (OSError, ValueError, TypeError):
                    pass
            indexed[key] = {
                "status": status,
                "stamp": stamp,
                "bundle_id": marker.get("bundle_id"),
                "video": relative_url(leaf / "video.mp4", root) if status == "rendered" else None,
                "stills": stills,
                "marker": relative_url(path, root),
                "report": relative_url(leaf / "render.json", root)
                if (leaf / "render.json").is_file()
                else None,
                "log": next(
                    (
                        relative_url(leaf / name, root)
                        for name in ("render.log", "render.log.gz")
                        if (leaf / name).is_file()
                    ),
                    None,
                ),
                "reasons": marker.get("reasons", []),
                "error": marker.get("error"),
                "visual_review": marker.get("visual_review", "pending"),
                "semantic_review": marker.get("semantic_review", "pending"),
            }
    return indexed


def load_designs(configs, inventory):
    configs = Path(configs)
    if (configs / "families").is_dir():
        configs = configs / "families"
    families = read_json(inventory)["families"]
    designs = []
    for family in families:
        fid = family["family_id"]
        card = read_json(configs / f"{fid}.json")
        variants = card["variants"]
        if len(variants) != 5 or sorted(v["index"] for v in variants) != list(range(5)):
            raise ValueError(f"{fid}: expected five indexed designs")
        for design in variants:
            designs.append(
                {
                    "id": f"{fid}/{design['index']}",
                    "family": fid,
                    "family_name": family.get("family_name", fid),
                    "split": family.get("split"),
                    "variant": design["index"],
                    "title": design["title"],
                    "subject_category": design["subject_category"],
                    "environment": design["environment"],
                    "task_fit": design.get("task_fit", ""),
                    "object_details": design.get("object_details", []),
                    "props": design.get("props", []),
                    "protected_state": design.get("protected_state", []),
                    "physical_limits": design.get("physical_limits", []),
                    "task_carrier": design.get("task_carrier"),
                    "samples": [
                        {
                            "sample": s["sample_id"],
                            "prompt": s.get("prompt", ""),
                            "native_video": s.get("native_video", {}),
                        }
                        for s in family["samples"]
                    ],
                }
            )
    return designs


def build_snapshot(root, designs):
    progress = scan_progress(root)
    counts = dict.fromkeys(STATUSES, 0)
    probe_counts = dict.fromkeys(STATUSES, 0)
    cards = []
    for original in designs:
        card = {k: v for k, v in original.items() if k != "samples"}
        samples = []
        representative = original["samples"][0]["sample"]
        fallback = progress.get(("probes", original["family"], representative, original["variant"]))
        probe_counts[fallback["status"] if fallback else "planned"] += 1
        for sample in original["samples"]:
            key = (original["family"], sample["sample"], original["variant"])
            full = progress.get(("videos", *key))
            probe = progress.get(("probes", *key))
            current = full or probe
            status = current["status"] if current else "planned"
            counts[status] += 1
            entry = {**sample, **(current or {}), "status": status}
            if not entry.get("stills") and fallback and fallback.get("stills"):
                entry["representative_probe"] = {
                    "sample": representative,
                    "stamp": fallback["stamp"],
                    "status": fallback["status"],
                    "stills": fallback["stills"],
                    "report": fallback.get("report"),
                }
            samples.append(entry)
        card["samples"] = samples
        cards.append(card)
    return {
        "schema": "blender-natural-2500-gallery/v1",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "target_videos": sum(len(c["samples"]) for c in cards),
        "design_count": len(cards),
        "family_count": len({c["family"] for c in cards}),
        "counts": counts,
        "probe_counts": probe_counts,
        "review_note": "Rendered means a published video exists. Visual and semantic review remain pending unless explicitly recorded.",
        "cards": cards,
    }


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Natural Blender · 2,500-video review</title>
<style>
:root{color-scheme:dark;--bg:#101719;--panel:#192326;--line:#314247;--text:#ecf2ee;--muted:#a5b8b8;--mint:#a4dbc0;--blue:#9ac6ed;--amber:#e4c28b;--red:#efaaa1}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}a{color:var(--mint)}button,select,input{font:inherit}button,select{cursor:pointer}header{max-width:1540px;margin:auto;padding:38px 28px 24px}.eyebrow{font:12px/1.2 ui-monospace,monospace;letter-spacing:.12em;color:var(--mint);text-transform:uppercase}h1{font-size:clamp(26px,3vw,42px);line-height:1.12;letter-spacing:-.03em;margin:13px 0 10px}header p{max-width:880px;color:var(--muted);margin:0}.meta{margin-top:12px!important;font-size:12px}.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:25px 0 0}.stat{border-top:2px solid var(--line);padding:12px 2px}.stat b{font-size:27px;font-weight:550;display:block}.stat span{font-size:12px;color:var(--muted);text-transform:capitalize}.stat[data-status=rendered]{border-color:var(--mint)}.stat[data-status=probe]{border-color:var(--blue)}.stat[data-status=blocked]{border-color:var(--amber)}.stat[data-status=failed]{border-color:var(--red)}.progress{height:5px;background:#27363a;margin-top:12px;overflow:hidden;border-radius:3px}.progress>div{height:100%;background:var(--mint);width:0;transition:width .4s}.toolbar{position:sticky;top:0;z-index:5;background:#101719f3;border-top:1px solid var(--line);border-bottom:1px solid var(--line);backdrop-filter:blur(14px)}.tools{max-width:1540px;margin:auto;padding:14px 28px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}.tools select,.tools input,.refresh{background:var(--panel);color:var(--text);border:1px solid var(--line);padding:9px 12px;border-radius:6px}.tools input{min-width:180px;flex:1}.tools label{display:flex;gap:7px;align-items:center;color:var(--muted);font-size:12px}.tools select{max-width:245px}.refresh{margin-left:auto}.count{max-width:1540px;margin:18px auto 0;padding:0 28px;color:var(--muted);font-size:12px}.grid{max-width:1540px;margin:auto;padding:18px 28px 60px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.card{border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:hidden}.card[hidden]{display:none}.cardtop{padding:15px 17px 12px}.kicker{font-size:11px;color:var(--muted);display:flex;gap:7px;align-items:center;flex-wrap:wrap}.badge{font-size:10px;letter-spacing:.04em;text-transform:uppercase;border:1px solid currentColor;padding:2px 5px;border-radius:4px;margin-left:auto}.badge.planned{color:var(--muted)}.badge.probe{color:var(--blue)}.badge.rendered{color:var(--mint)}.badge.blocked{color:var(--amber)}.badge.failed{color:var(--red)}h2{font-size:18px;line-height:1.3;margin:8px 0 5px;font-weight:580}.category{font-size:12px;color:var(--muted);min-height:18px}.media{aspect-ratio:1.5;background:#0a1012;display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden}.media img,.media video{display:block;width:100%;height:100%;object-fit:contain}.placeholder{padding:26px;color:#8da4a4;text-align:center;font-size:13px;max-width:290px}.placeholder b{display:block;color:var(--text);font-size:15px;margin-bottom:8px;font-weight:500}.media-caption{font:11px/1.4 ui-monospace,monospace;padding:9px 17px;color:var(--muted);min-height:33px}.controls{display:flex;flex-wrap:wrap;gap:7px;align-items:center;padding:0 17px 12px}.samples{display:flex;gap:3px;margin-right:auto}.samples button,.frames button{border:1px solid var(--line);background:transparent;color:var(--muted);border-radius:4px;font-size:11px;padding:4px 7px}.samples button.active,.frames button.active{color:var(--text);background:#324b47;border-color:#648379}.frames{display:flex;gap:3px}.frames button:disabled{opacity:.3;cursor:default}.links{padding:0 17px 12px;font-size:11px;display:flex;gap:12px;flex-wrap:wrap}.review{font-size:11px;color:var(--muted);padding:0 17px 12px}.error{margin:0 17px 12px;padding:10px;border-left:2px solid var(--amber);background:#302b22;color:#e0ceb2;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere;max-height:140px;overflow:auto}.card details{border-top:1px solid var(--line);padding:10px 17px;font-size:12px}.card summary{cursor:pointer;color:#c5d5cd;user-select:none}.card details p{margin:10px 0}.card h3{font-size:11px;text-transform:uppercase;letter-spacing:.05em;margin:14px 0 6px;color:var(--muted)}.card ul{padding-left:18px;margin:6px 0 10px}.card li{margin-bottom:5px}.prompt{white-space:pre-wrap;overflow-wrap:anywhere;color:#becdc8}.empty{grid-column:1/-1;padding:60px;text-align:center;color:var(--muted)}.connection{color:var(--amber)}@media(max-width:1100px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:650px){.grid{grid-template-columns:1fr;padding:15px}.tools,header{padding:20px 15px}.stats{gap:4px}.stat b{font-size:23px}.tools select{max-width:180px}.tools input{width:100%;flex-basis:100%}.count{padding:0 15px}.tools{gap:7px}.refresh{margin-left:0}.stat span{font-size:10px}}
</style></head><body>
<header><div class="eyebrow">Blender / Namespace renders / Progressive review</div><h1>Five worlds for every family.</h1><p id="scope">Loading the design catalogue…</p><p class="meta" id="note">New videos appear here as workers publish them. Probes and full renders are labeled separately.</p><div class="stats" id="stats"></div><div class="progress"><div id="progress"></div></div><p class="meta" id="updated">Waiting for campaign data.</p></header>
<div class="toolbar"><div class="tools"><input id="search" type="search" placeholder="Search objects, themes or families" aria-label="Search designs"><select id="family" aria-label="Family"><option value="">All families</option></select><select id="status" aria-label="Status"><option value="">All statuses</option><option>rendered</option><option>probe</option><option>planned</option><option>blocked</option><option>failed</option></select><label>Sample<select id="sample" aria-label="Set sample for all designs"><option value="0">0</option><option value="1">1</option><option value="2">2</option><option value="3">3</option><option value="4">4</option></select></label><select id="sort" aria-label="Card order"><option value="ready">Available first</option><option value="family">Family order</option></select><button class="refresh" id="refresh">Refresh</button></div></div>
<div class="count" id="count"></div><main class="grid" id="grid"></main>
<script>
const $=id=>document.getElementById(id), states=['planned','probe','rendered','blocked','failed'];
let snapshot=null, cardMap=new Map(), busy=false;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function list(a){return '<ul>'+a.map(x=>'<li>'+esc(typeof x==='object'?(x.id||x.key||JSON.stringify(x)):x)+'</li>').join('')+'</ul>'}
function createCard(d){
 const el=document.createElement('article');el.className='card';el.dataset.id=d.id;
 el.innerHTML='<div class="cardtop"><div class="kicker"><span>'+esc(d.family)+' · '+esc(d.family_name)+'</span><span>Variant '+(d.variant+1)+'</span><span class="badge"></span></div><h2>'+esc(d.title)+'</h2><div class="category">'+esc(d.subject_category)+'</div></div><div class="media"></div><div class="media-caption"></div><div class="controls"><div class="samples" aria-label="Source sample"></div><div class="frames"><button data-frame="first">First</button><button data-frame="mid" class="active">Mid</button><button data-frame="last">Last</button><button data-frame="video">Video</button></div></div><div class="links"></div><div class="review"></div><div class="error" hidden></div><details><summary>Scene design &amp; preserved task</summary><p>'+esc(d.task_fit)+'</p><h3>Object construction</h3>'+list(d.object_details)+'<h3>Setting &amp; additional objects</h3><p>'+esc(typeof d.environment==='string'?d.environment.replaceAll('_',' '):JSON.stringify(d.environment))+'</p>'+list(d.props)+(d.task_carrier?'<h3>Task carrier</h3><p>'+esc(d.task_carrier.construction||JSON.stringify(d.task_carrier))+'</p>':'')+'<h3>Protected state</h3>'+list(d.protected_state)+'<h3>Physical limits</h3>'+list(d.physical_limits)+'</details><details><summary>Original source prompt</summary><p class="prompt"></p></details>';
 const c={el,data:d,sample:Number($('sample').value),frame:'mid',signature:null};
 d.samples.forEach((s,i)=>{const b=document.createElement('button');b.textContent=i;b.title='Source sample '+s.sample;b.addEventListener('click',()=>{c.sample=i;c.frame='mid';updateCard(c);filter()});el.querySelector('.samples').append(b)});
 el.querySelectorAll('[data-frame]').forEach(b=>b.addEventListener('click',()=>{c.frame=b.dataset.frame;updateCard(c)}));
 cardMap.set(d.id,c);return c;
}
function updateCard(c){
 const s=c.data.samples[c.sample], e=c.el, rep=s.representative_probe;
 const stills=Object.keys(s.stills||{}).length?s.stills:(rep?.stills||{});
 const badge=e.querySelector('.badge');badge.className='badge '+s.status;badge.textContent=s.status;
 e.querySelectorAll('.samples button').forEach((b,i)=>{b.classList.toggle('active',i===c.sample);b.setAttribute('aria-pressed',String(i===c.sample));b.title='Sample '+c.data.samples[i].sample+' · '+c.data.samples[i].status});
 const frameButtons=e.querySelectorAll('[data-frame]');
 frameButtons.forEach(b=>{b.disabled=b.dataset.frame==='video'?!s.video:!stills[b.dataset.frame];b.classList.toggle('active',b.dataset.frame===c.frame)});
 let frame=c.frame;
 if(frame==='video'&&!s.video)frame='mid';
 if(frame!=='video'&&!stills[frame]&&s.video)frame='video';
 if(frame!=='video'&&!stills[frame])frame=['mid','first','last'].find(k=>stills[k])||'none';
 const url=frame==='video'?s.video:stills[frame], revision=s.stamp||rep?.stamp||0, signature=[s.status,frame,url,s.sample,rep?.sample,revision].join('|');
 if(signature!==c.signature){
   const media=e.querySelector('.media');media.replaceChildren();
   if(url){const node=document.createElement(frame==='video'?'video':'img');node.src=url+(url.includes('?')?'&':'?')+'v='+revision;if(frame==='video'){node.controls=true;node.preload='none';node.playsInline=true;node.poster=stills.first||stills.mid||''}else{node.loading='lazy';node.alt=c.data.title+', '+frame+' frame';node.addEventListener('error',()=>{media.innerHTML='<div class="placeholder"><b>Image unavailable</b>Publication may still be completing. The next refresh will update this card.</div>';c.signature=null})}media.append(node)}else{const msg={planned:['Design ready','This source variant has not been published yet.'],blocked:['Needs a source or semantic repair','The reason is recorded below.'],failed:['Render needs attention','The worker reported a failure.'],probe:['Probe publishing','Waiting for review images.'],rendered:['Video publishing','Waiting for playable media.']}[s.status];media.innerHTML='<div class="placeholder"><b>'+esc(msg[0])+'</b>'+esc(msg[1])+'</div>'}
   c.signature=signature;
 }
 const usingRep=!Object.keys(s.stills||{}).length&&rep&&frame!=='video';
 e.querySelector('.media-caption').textContent=usingRep?'Representative '+frame+' probe · sample '+rep.sample+' (selected sample '+s.sample+' remains '+s.status+')':url?(frame==='video'?'Full video':'Review still · '+frame)+' · source sample '+s.sample:'Source sample '+s.sample+' · no media published';
 const links=[];if(s.video)links.push('<a href="'+esc(s.video)+'" download>Download MP4</a>');if(s.report)links.push('<a href="'+esc(s.report)+'" target="_blank" rel="noopener">Render record</a>');if(s.log)links.push('<a href="'+esc(s.log)+'" target="_blank" rel="noopener">Worker log</a>');e.querySelector('.links').innerHTML=links.join('');
 e.querySelector('.review').textContent=(s.status==='rendered'||s.status==='probe')?'Visual review: '+(s.visual_review||'pending')+' · semantic review: '+(s.semantic_review||'pending'):'';
 const why=[s.error,...(s.reasons||[])].filter(Boolean).join('\n');e.querySelector('.error').hidden=!why;e.querySelector('.error').textContent=why;
 e.querySelector('.prompt').textContent=s.prompt||'No source prompt in inventory.';
 frameButtons.forEach(b=>b.classList.toggle('active',b.dataset.frame===frame));
}
function filter(){
 const search=$('search').value.trim().toLowerCase(),family=$('family').value,status=$('status').value;
 const rank={rendered:0,probe:1,failed:2,blocked:3,planned:4};
 let visible=0;
 const cards=Array.from(cardMap.values());
 cards.sort((a,b)=>($('sort').value==='ready'?(rank[a.data.samples[a.sample].status]-rank[b.data.samples[b.sample].status]):0)||a.data.family.localeCompare(b.data.family,undefined,{numeric:true})||a.data.variant-b.data.variant);
 let index=0; for(const c of cards){const d=c.data,s=d.samples[c.sample],text=[d.family,d.family_name,d.title,d.subject_category,d.environment,...d.props].join(' ').toLowerCase();const show=(!family||d.family===family)&&(!status||s.status===status)&&(!search||text.includes(search));c.el.hidden=!show;if(show)visible++;if($('grid').children[index]!==c.el)$('grid').insertBefore(c.el,$('grid').children[index]||null);index++}
 $('count').textContent=visible+' of '+cards.length+' scene designs shown · each card has five source samples';
}
function apply(data){
 snapshot=data;$('scope').textContent=data.family_count+' families · '+data.design_count+' scene designs · '+data.target_videos.toLocaleString()+' planned videos. Each family has five different object and setting combinations.';
 $('note').textContent=data.review_note;
 $('stats').innerHTML=states.map(s=>'<div class="stat" data-status="'+s+'"><b>'+data.counts[s].toLocaleString()+'</b><span>'+s+(s==='probe'?' samples':'')+'</span></div>').join('');
 $('progress').style.width=(100*data.counts.rendered/data.target_videos)+'%';
 $('updated').classList.remove('connection');$('updated').textContent='Published videos: '+data.counts.rendered+' / '+data.target_videos+' · representative probes: '+data.probe_counts.probe+' / '+data.design_count+' · updated '+new Date(data.updated_at).toLocaleTimeString()+' · refreshes every 30 s';
 if($('family').options.length===1){const by=new Map();for(const d of data.cards)by.set(d.family,d.family_name);for(const [id,name] of [...by].sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true}))){const opt=document.createElement('option');opt.value=id;opt.textContent=id+' · '+name;$('family').append(opt)}}
 for(const d of data.cards){const c=cardMap.get(d.id)||createCard(d);c.data=d;updateCard(c)}filter();
}
async function refresh(){if(busy)return;busy=true;$('refresh').textContent='Refreshing…';try{const r=await fetch('gallery.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);apply(await r.json())}catch(e){$('updated').textContent='Gallery connection unavailable: '+e.message+'. Retrying in 30 seconds.';$('updated').classList.add('connection')}finally{busy=false;$('refresh').textContent='Refresh'}}
$('search').addEventListener('input',filter);['family','status','sort'].forEach(id=>$(id).addEventListener('change',filter));$('sample').addEventListener('change',()=>{for(const c of cardMap.values()){c.sample=Number($('sample').value);c.frame='mid';updateCard(c)}filter()});$('refresh').addEventListener('click',refresh);refresh();setInterval(refresh,30000);
</script></body></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--configs", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--watch", type=float, help="Republish every N seconds")
    parser.add_argument("--serve-port", type=int, help="Start a standard-library HTTP server")
    args = parser.parse_args()
    if args.watch is not None and args.watch < 2:
        parser.error("--watch must be at least two seconds")
    if args.serve_port and not args.watch:
        parser.error("--serve-port requires --watch so the server remains supervised")
    args.root.mkdir(parents=True, exist_ok=True)
    designs = load_designs(args.configs, args.inventory)
    atomic_write(args.root / "index.html", HTML)
    server = None
    try:
        if args.serve_port:
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "http.server",
                    str(args.serve_port),
                    "--bind",
                    "0.0.0.0",
                    "--directory",
                    str(args.root),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
        while True:
            started = time.monotonic()
            result = build_snapshot(args.root, designs)
            atomic_write(
                args.root / "gallery.json",
                json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
            )
            print(
                json.dumps(
                    {
                        "updated": result["updated_at"],
                        "counts": result["counts"],
                        "scan_seconds": round(time.monotonic() - started, 3),
                    }
                ),
                flush=True,
            )
            if not args.watch:
                return 0
            if server and server.poll() is not None:
                raise RuntimeError(f"Gallery HTTP server exited with code {server.returncode}")
            time.sleep(max(0.1, args.watch - (time.monotonic() - started)))
    except KeyboardInterrupt:
        return 0
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
