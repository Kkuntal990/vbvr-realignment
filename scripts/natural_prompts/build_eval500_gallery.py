"""Live read-only pilot/remaining-set gallery. Photos are never counted as videos."""
import argparse,json,time
from pathlib import Path
from urllib.parse import quote
from run_omni_round10_codex import read,save
from run_eval500 import ROOT,BASE,METHOD_CONFIG

def local_artifact(p):
    """Resolve historical Mac paths for viewing without changing audit JSON."""
    p=Path(p)
    former=Path('/Users/kuntalkokate/svcl-projects/vbvr-realignment')
    try:return BASE/p.relative_to(former)
    except ValueError:return p

def url(p):
    p=local_artifact(p)
    if not p.is_absolute():p=ROOT/p
    try:return '/'+quote(str(p.relative_to(BASE)))
    except ValueError:return None

def build():
    cfg=read(METHOD_CONFIG)
    cohort=read(ROOT/'qualification-cohort.json',{});keys=[x['item']for x in cohort.get('items',[])]
    v2=read(ROOT/'qualification-cohort-v2.json',{});v2keys=[x['item']for x in v2.get('items',[])]
    keys+= [k for k in v2keys if k not in keys]
    groups={k:g for g,ks in cohort.get('groups',{}).items()for k in ks}
    rows=[]
    for k in keys:
        d=ROOT/k;info=read(d/'input.json');plan=read(d/'plan.json');final=read(d/'final.json')
        requests=sorted(d.glob('review/first-*.request.json'));first=read(d/'review/derived-first-active.request.json') or (read(requests[-1]) if requests else None)
        repair=read(d/'review/first-repair.json')
        if repair:
            photo=(d/repair['photo']).resolve();review=(d/repair['verdict']).resolve()
            if (photo.is_relative_to((d/'design').resolve()) and review.is_relative_to((d/'review').resolve())
                and photo.is_file() and review.is_file()):
                first={'photo':str(photo),'verdict_path':str(review)}
        first_v=read(local_artifact(first['verdict_path'])) if first else None
        spec=read(d/'design/steps.json');gate=read(d/'review/keyframes-verdict.json')
        videos=sorted(d.glob('attempts/a*.mp4'));video=d/final['video'] if final and final.get('video') else videos[-1] if videos else None
        verdict=read(d/final['review']) if final and final.get('review') else read(d/'review'/f'{video.stem}.verdict.json') if video else None
        calls=[]
        for p in d.glob('calls/*/call.json'):
            c=read(p);calls.append({'slot':p.parent.name,'state':c['state'],'posts':c.get('posts',0),
              'status':200 if c['state']=='complete' else c.get('status'),'retry_at':c.get('retry_at'), 'started_at':c.get('started_at')})
        state=final['status'] if final else 'awaiting_video_review' if video else 'ready_for_omni' if gate and gate.get('approve') else 'awaiting_anchor_review' if spec else 'preparing_anchors' if first_v and first_v.get('approve') else 'awaiting_first_review' if first else 'preparing_first_photo' if plan else 'planning'
        hold=read(d/'generation-hold.json') or read(d/'needs-attention.json') or read(d/'controller-hold.json')
        if hold and not final:
            state='held_for_attention'
        rows.append({'item':k,'group':('v2 · '+(plan or {}).get('category','planning')) if k in v2keys else ('historical v1 · '+str(groups.get(k))),'state':state,'task':info['task'],
          'source':url(info['source']),'first':url(first['photo']) if first else None,
          'first_review':first_v,'anchors':[url(d/'design'/p)for p in spec['frames']]if spec else [],
          'anchor_review':gate,'video':url(video)if video else None,'review':verdict,
          'attempts':[{'url':url(p),'number':int(p.stem[1:]),
                       'review':read(d/'review'/f'{p.stem}.verdict.json')}for p in videos],
          'plan':plan,'calls':calls,'hold':hold})
    cfg=read(METHOD_CONFIG);remaining=read(ROOT/'remaining-manifest.json',{})
    pause=ROOT/'.defer-submissions'
    current=[x for x in rows if x['item'] in v2keys]
    historical=[x for x in rows if x['item'] not in v2keys]
    def counts(items):
        return {'assigned':len(items),'accepted':sum(x['state']=='accepted' for x in items),
                'items_with_video':sum(bool(x['video']) for x in items),
                'candidate_videos':sum(len(x['attempts']) for x in items),
                'first_photos':sum(bool(x['first']) for x in items)}
    data={'updated_at':time.time(),'phase':cfg['phase'],'submission_hold':pause.read_text().strip() if pause.exists() else None,
      'qualification_notice':cfg.get('hold_reason'),
      'method_protocol':cfg.get('protocol','historical-v1'),
      'current_pilot':counts(current),'historical_pilot':counts(historical),
      'staged_results':read(ROOT/'review/staged-results-v2.json'),
      'pilot_total':len(keys),'accepted':sum(x['state']=='accepted'for x in rows),
      'rejected':sum(x['state'].startswith('rejected')for x in rows),'items_with_video':sum(bool(x['video'])for x in rows),
      'candidate_videos':sum(len(x['attempts'])for x in rows),
      'first_photos':sum(bool(x['first'])for x in rows),'excluded':remaining.get('blocked_count'),
      'untouched_pool':remaining.get('remaining_count'),'items':rows}
    save(ROOT/'gallery-data.json',data);return data

HTML=r'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VBVR · Videos and method validation</title>
<style>body{font:15px system-ui;margin:0;background:#101721;color:#e4eaf0}header,main{max-width:1440px;margin:auto;padding:24px}h1{margin:0 0 8px;font-size:29px}p{color:#aebbc9;line-height:1.5}.stats{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0}.stat{background:#1c2a39;padding:14px 20px;border-radius:10px;font-size:17px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:20px}article{border:1px solid #354557;background:#172330;border-radius:12px;padding:18px;overflow:hidden}h2{font-size:21px;margin:0 0 8px}.badge{display:inline-block;border-radius:6px;padding:5px 8px;background:#34485a;font-size:12px}.accepted{background:#145b44}.rejected{background:#813c44}video,img{display:block;width:100%;border-radius:6px;background:#080d12;margin:12px 0}.photos{display:grid;grid-template-columns:1fr 1fr;gap:8px}details{margin:12px 0;padding-top:8px;border-top:1px solid #354557}summary{cursor:pointer}pre{font:12px system-ui;white-space:pre-wrap;color:#b6c9d8}a{color:#87caff}small{color:#b3c1ce}.controls{display:flex;gap:12px;align-items:center}select{padding:9px;border-radius:6px;background:#203446;color:white;border:1px solid #557080}.notice{border-left:3px solid #6da9da;padding-left:14px} @media(max-width:560px){.grid{grid-template-columns:1fr}header,main{padding:16px}}</style>
<header><h1>VBVR · Videos and method validation</h1><p>Historical v1 videos are preserved below. Source-duration v2 uses a single take first, then capped discrete repairs, with separate first-pass and repair results for each task category.</p><p class="notice">Photos are preparation assets. Only an MP4 counts as a generated video; approval requires a full-motion review.</p><p id="run-hold" class="notice" hidden></p><div id="stats" class="stats"></div><div class="controls"><select id="filter"><option value="all">All pilot items</option><option value="video">With video</option><option value="accepted">Accepted</option><option value="pending">Pending</option></select><small id="updated"></small></div></header><main><div id="cards" class="grid"></div></main>
<script>
let data;const $=s=>document.querySelector(s);const el=(tag,text)=>{let x=document.createElement(tag);if(text!==undefined)x.textContent=text;return x};
function detail(parent,title,text){let d=el('details');d.append(el('summary',title),el('pre',text));parent.append(d);return d}
function media(parent,tag,src){let x=el(tag);x.src=src;if(tag==='video'){x.controls=true;x.preload='metadata'}else{x.loading='lazy'}parent.append(x);return x}
function render(){if(!data)return;let notice=[data.submission_hold,data.qualification_notice].filter(Boolean).join(' ');$('#run-hold').hidden=!notice;$('#run-hold').textContent=notice||'';$('#stats').replaceChildren();for(let [label,value]of [['V2 accepted',(data.current_pilot?.accepted??0)+'/'+(data.current_pilot?.assigned??20)],['V2 items with video',data.current_pilot?.items_with_video??0],['V2 candidate videos',data.current_pilot?.candidate_videos??0],['V2 first photos',data.current_pilot?.first_photos??0],['Historical accepted',data.historical_pilot?.accepted??data.accepted],['Historical candidate videos',data.historical_pilot?.candidate_videos??data.candidate_videos],['Excluded existing/reserved',data.excluded],['Untouched pool',data.untouched_pool]]){let x=el('div',label+': '+value);x.className='stat';$('#stats').append(x)}$('#updated').textContent='Updated '+new Date(data.updated_at*1000).toLocaleTimeString()+' · '+data.phase;
let f=$('#filter').value;$('#cards').replaceChildren();for(let x of data.items){if(f==='video'&&!x.video||f==='accepted'&&x.state!=='accepted'||f==='pending'&&(x.state==='accepted'||x.state.startsWith('rejected')))continue;let card=el('article');card.append(el('h2',x.item+' · '+x.group));let badge=el('span',x.state.replaceAll('_',' '));badge.className='badge '+(x.state==='accepted'?'accepted':x.state.startsWith('rejected')?'rejected':'');card.append(badge);if(x.review)card.append(el('p','Full-video score: '+x.review.overall_score+'/5 · '+(x.review.summary||'')));if(x.video)media(card,'video',x.video);else card.append(el('p','No video generated yet.'));if(x.attempts.length){let rounds=detail(card,'All generated rounds ('+x.attempts.length+')','');rounds.querySelector('pre').remove();for(let a of x.attempts){let row=el('p'),r=a.review;let label='Round '+a.number+(r?' · '+r.overall_score+'/5 · '+(r.accept?'accepted':'rejected'):' · awaiting review');let link=el('a',label);link.href=a.url;link.target='_blank';link.rel='noopener';row.append(link);rounds.append(row)}}if(x.first){let d=detail(card,'Photographic preparation · '+(x.first_review?.approve?'first approved':'first awaiting/rejected review'),'');d.querySelector('pre').remove();media(d,'img',x.first);if(x.anchors.length){let grid=el('div');grid.className='photos';for(let src of x.anchors.slice(1))media(grid,'img',src);d.append(grid)}}detail(card,'Task and abstract source',x.task);let sd=card.lastChild;media(sd,'video',x.source);if(x.plan)detail(card,'Plan, object mapping and photographic prompt',JSON.stringify(x.plan,null,2));if(x.review)detail(card,'Video review evidence',JSON.stringify(x.review,null,2));if(x.hold)detail(card,'Needs attention',JSON.stringify(x.hold,null,2));let now=Date.now()/1000;let calls=x.calls.map(c=>c.slot+': '+c.state+(c.status?' (HTTP '+c.status+')':'')+(c.state==='retry'?' · next in '+Math.max(0,Math.round(c.retry_at-now))+'s':'')).join('\n');detail(card,'Provider progress',calls||'Not submitted yet');$('#cards').append(card)}}
async function update(){try{let response=await fetch('gallery-data.json?t='+Date.now());data=await response.json();if(![...document.querySelectorAll('video')].some(v=>!v.paused&&!v.ended))render()}catch(e){$('#updated').textContent='Waiting for status update'}}$('#filter').onchange=render;update();setInterval(update,15000);
</script></html>'''

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--watch',action='store_true');a=p.parse_args()
    (ROOT/'index.html').write_text(HTML)
    while True:
        try:build()
        except (OSError,ValueError) as e:print(type(e).__name__,str(e),flush=True)
        if not a.watch:break
        time.sleep(10)
