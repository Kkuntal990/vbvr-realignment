"""Read-only source audit; direct frame review, blinded API pilot and comparison gallery."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import hashlib
import html
import importlib.util
import json
import logging
import os
from pathlib import Path
import sys
import time

import cv2
import numpy as np

BASE = Path(__file__).resolve().parents[2]
RUNS = BASE / 'outputs/omni-photoreal/runs'
OUT = RUNS / 'claude-codex-review-20261005'
sys.path.insert(0, str(Path(__file__).parent))
from run_omni_round10_codex import API, Hold, RetryLater


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp.json')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schema_obj(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties)}


S = {'type': 'string'}
SCORE = {'type': 'integer', 'minimum': 1, 'maximum': 5}
SCHEMA = schema_obj({
    'overall_score': SCORE,
    'task_score': SCORE, 'physics_score': SCORE, 'identity_score': SCORE,
    'photographic_score': SCORE, 'background_score': SCORE,
    'accept': {'type': 'boolean'}, 'task_pass': {'type': 'boolean'},
    'confidence': {'type': 'string', 'enum': ['high', 'medium', 'low']},
    'source_task_interpretation': S, 'visible_process': S,
    'observations': {'type': 'array', 'items': schema_obj({'time': S, 'evidence': S})},
    'issues': {'type': 'array', 'items': schema_obj({
        'type': {'type': 'string', 'enum': ['task', 'physics', 'identity', 'count', 'size',
            'morph', 'contact', 'motion', 'camera', 'join', 'appearance', 'background']},
        'severity': {'type': 'string', 'enum': ['minor', 'major']},
        'time': S, 'evidence': S, 'confidence': S})},
    'strengths': {'type': 'array', 'items': S},
    'summary': S, 'best_next_fix': S,
})

RUBRIC = """You are an independent blinded reviewer of generated natural photographic videos.
You are not told the author, generation method, previous scores or selection status.
Video1 is the COMPLETE generated candidate. Video2 is the authoritative abstract task answer.
The following numbered images sample Video1 chronologically and include timestamps, but watch
the COMPLETE Video1: still frames alone cannot establish correct motion or contact.
Original task: {task}
Proposed abstract-to-natural mapping (verify, do not assume correct): {mapping}

The goal is physically credible natural footage executing the same reasoning task with real
everyday objects and a detailed background. Exact colors, coordinates or speeds need not match,
except where color, order, shape, labels, relative size or trajectory is task-bearing. Infer
identities from the objects: never accept a planner that silently changes the task. Source
TARGET panels are answer diagrams, not extra physical objects. Source fades/trails are schematic;
real manipulation is an allowed substitution preserving the task relationship and required order.
Every object needs a coherent cause of movement, continuous path, plausible contact/support,
stable rigid dimensions, identity and count. Correct endpoints alone are insufficient. Inspect
the middle, contacts, hands, occlusions and the intervals between actions. A hand entering/leaving
is normal; transient finger softness is minor unless it breaks contact or task execution. Do not
mistake legitimate occlusion, rotation or perspective for duplication or growth. Cite two nearby
times or a clear persistent feature for alleged temporal defects. Report uncertainty honestly.
For size claims use static landmarks and orientation; do not invent precise percentages. For
ballistics use visible scale and elapsed time when available; do not declare gravity correct
from smooth motion. For numbers track physical objects rather than merely reading the ending.
Look for abrupt joins, ghosting, hand changes and background restaging, but assess actual visible
discontinuities rather than guessing how a video was assembled. Shadows and real support count.
Photographic score assesses camera-like texture/material/light/hands; background score assesses
detailed real setting (not merely many props). A beautiful wrong-task video must score low overall.

Apply this EXACT common scale to all clips:
5 = correct task and complete causal process, stable identities, photographic, no visible defect.
4 = correct task and causal process, minor cosmetic flaws only.
3 = substantially right ending but one clear process/identity/physics defect, or noticeably weak look.
2 = wrong task/outcome, missing required stage, or substantially broken process/physics.
1 = unusable.
accept requires overall>=4, task_pass=true and no MAJOR issues. Overall must be<=3 for a major
continuity defect and<=2 for a wrong reasoning answer or omitted essential task stage.
Give >=3 timestamped observations spanning beginning, active motion and ending. Distinguish
observed defects from uncertainty; don't pad the issue list. No generic claims without evidence.
Assess what is visible; don't assume an animation is real just because the frames look photographic.
"""


def prepare():
    if (OUT / 'inventory.json').exists():
        return read(OUT / 'inventory.json')
    bench = BASE / 'outputs/bench500/vbvr-bench'
    families = {p.name.split('_', 1)[0]: p for p in bench.glob('*/*') if p.is_dir()}
    rows = []
    summaries = []
    for run, group in [('real20-r11', 'claude_two_photo'), ('steps-pilot', 'claude_stepwise')]:
        finals = sorted((RUNS / run).glob('*/*/final.json'))
        scores = Counter()
        for p in finals:
            final = read(p)
            video = p.parent / final['video']
            family, sample = p.parent.parent.name, p.parent.name
            abstract = families[family] / sample / 'ground_truth.mp4'
            task = (abstract.parent / 'prompt.txt').read_text().strip()
            design = read(p.parent / 'design/design.json', {})
            rows.append({'group': group, 'run': run, 'family': family, 'sample': sample,
                'video': str(video), 'source': str(abstract), 'task': task,
                'mapping': {'setting': design.get('setting'), 'objects': design.get('objects')},
                'saved_score': final['score'], 'saved_accepted': final['score'] >= 4,
                'attempt': final['attempt'], 'saved_summary': final['summary']})
            scores[final['score']] += 1
        summaries.append({'run': run, 'selected_results': len(finals), 'saved_scores': dict(scores),
            'generated_attempt_videos': len(list((RUNS / run).glob('*/*/attempts/a*.mp4'))),
            'generated_segments': len(list((RUNS / run).glob('*/*/segments/*.mp4')))})
    for run in ['codex20-r10-last-20260930', 'codex20-extra-r10-20261001']:
        states = sorted((RUNS / run).glob('*/*/state.json'))
        available = 0
        for p in states:
            state, source = read(p), read(p.parent / 'source.json')
            candidates = []
            for video in sorted(p.parent.glob('calls/video-*/video.mp4')):
                n = int(video.parent.name.split('-')[-1])
                review = read(p.parent / f'calls/video-{n:02d}-review/result.json', {}).get('value', {})
                override = state.get('video_adjudications', {}).get(str(n))
                if override:
                    review = read(RUNS / run / override, {}).get('value', review)
                candidates.append((review.get('score', 0), -n, video, review))
            if not candidates:
                continue
            available += 1
            score, negative_n, video, review = max(candidates)
            if state.get('stage') == 'accepted':
                selected = RUNS / run / (state.get('selected_video') or state['video'])
                score, negative_n, video, review = next(x for x in candidates if x[2] == selected)
            design = read(p.parent / 'design.json', {})
            rows.append({'group': 'codex_two_photo', 'run': run, 'family': source['family'],
                'sample': source['sample'], 'video': str(video),
                'source': str(p.parent / 'source/abstract/video.mp4'),
                'task': source.get('source_prompt') or source['prompt'],
                'mapping': {'setting': design.get('setting'), 'objects': design.get('objects')},
                'saved_score': score, 'saved_accepted': state.get('stage') == 'accepted',
                'attempt': -negative_n, 'saved_summary': review.get('summary', '')})
        summaries.append({'run': run, 'planned_samples': len(states), 'selected_results': available,
            'saved_accepted': sum(read(p).get('stage') == 'accepted' for p in states),
            'generated_attempt_videos': len(list((RUNS / run).glob('*/*/calls/video-*/video.mp4'))),
            'states': dict(Counter(read(p).get('stage') for p in states))})
    # Stable shuffled order; provider sees anonymous IDs and no filesystem paths or saved scores.
    rows.sort(key=lambda x: hashlib.sha256((x['run']+'/'+x['family']+'/'+x['sample']).encode()).hexdigest())
    for n, row in enumerate(rows, 1):
        row['id'] = f'clip-{n:03d}'
        for field in ['video', 'source']:
            assert Path(row[field]).exists(), row[field]
            row[field + '_sha256'] = digest(Path(row[field]))
        folder = OUT / row['id']
        frames = folder / 'frames'
        frames.mkdir(parents=True, exist_ok=True)
        cap = cv2.VideoCapture(row['video'])
        count, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
        assert count > 1 and fps > 0
        row['duration_s'] = count/fps
        row['frames'] = []
        thumbs = []
        for i, index in enumerate(np.unique(np.linspace(0, count-1, 16).astype(int))):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(index)); ok, frame = cap.read(); assert ok
            frame = cv2.resize(frame, (768,432))
            frame = cv2.copyMakeBorder(frame, 28,0,0,0,cv2.BORDER_CONSTANT,value=(20,20,20))
            cv2.putText(frame, f'{index/fps:.3f}s', (8,20),cv2.FONT_HERSHEY_SIMPLEX,.55,(255,255,255),1,cv2.LINE_AA)
            fp = frames / f'{i:02d}.jpg';cv2.imwrite(str(fp),frame,[cv2.IMWRITE_JPEG_QUALITY,88])
            row['frames'].append(str(fp));thumbs.append(cv2.resize(frame,(384,230)))
        cap.release()
        sheet = np.vstack([np.hstack(thumbs[i:i+4]) for i in range(0,16,4)])
        cv2.imwrite(str(folder/'contact.jpg'),sheet,[cv2.IMWRITE_JPEG_QUALITY,90])
        save(folder/'provenance.json', row)
    value = {'created_at': time.time(), 'selection': 'All100 selected Claude main results, all10 selected stepwise pilot results, and best saved reviewed attempt for all24 Codex samples with videos. No new generation. Scores/authorship excluded from fresh reviewer input.',
        'rubric': RUBRIC, 'prior_run_counts': summaries, 'clips': rows}
    save(OUT/'inventory.json', value)
    return value


def client_api():
    path = RUNS/'codex20-three-frame-20261002/provenance/source_snapshot/think_gen/omni_photoreal/client.py'
    spec = importlib.util.spec_from_file_location('comparison_google_client', path)
    client = importlib.util.module_from_spec(spec);sys.modules[spec.name] = client;spec.loader.exec_module(client)
    api = API(OUT,client,{'max_concurrent_paid_calls':3,'disabled_key_names':['key-05'],
        'primary_transport_json':'generateContent','transport_retry_delays_s':[60,180,600],
        'provider_failure_pause_s':[900,1800,3600]})
    return client, api


def review(rows, limit=None):
    client, api = client_api()
    def one(row):
        folder = OUT/row['id'];slot = folder/'calls/review'
        for field in ['video','source']:
            assert digest(Path(row[field])) == row[field+'_sha256']
        instruction = RUBRIC.format(task=row['task'],mapping=json.dumps(row['mapping']))
        body = client.json_request([Path(row['video']),Path(row['source'])]+[Path(p) for p in row['frames']],instruction,SCHEMA)
        try:
            result = api.call(slot,body)
            save(folder/'review.json',result['value'])
            return row['id'], 'complete', result['value']['overall_score']
        except (RetryLater,Hold) as exc:
            save(folder/'waiting.json',{'error':str(exc),'at':getattr(exc,'at',None),'checked_at':time.time()})
            return row['id'], type(exc).__name__, str(exc)
    if limit: rows = rows[:limit]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(one,row) for row in rows]
        for future in as_completed(futures):
            print(json.dumps(future.result()),flush=True)


def gallery(inventory):
    rows=[]
    fields=['overall_score','task_score','physics_score','identity_score','photographic_score','background_score']
    for row in inventory['clips']:
        row=dict(row)
        row['pilot_review']=read(OUT/row['id']/'review.json')
        row['review']=read(OUT/row['id']/'manual-review.json')
        row['evidence_files']=[p.name for p in sorted((OUT/row['id']).glob('*.jpg')) if p.name!='contact.jpg']
        rows.append(row)
    stats={}
    for group in ['claude_two_photo','claude_stepwise','codex_two_photo']:
        selected=[r for r in rows if r['group']==group]
        done=[r for r in selected if r['review']]
        stats[group]={'selected':len(selected),'reviewed':len(done),'accept':sum(r['review']['accept'] for r in done),
            'saved_accepted':sum(r['saved_accepted'] for r in selected),
            'scores':dict(Counter(r['review']['overall_score'] for r in done)),
            'major_issue_clips':dict(Counter(t for r in done for t in {x['type'] for x in r['review'].get('issues',[]) if x['severity']=='major'})),
            'duration_median_s':float(np.median([r['duration_s'] for r in selected]))}
        if done:
            for field in fields:
                stats[group][field]=round(sum(r['review'][field] for r in done)/len(done),3)
        # Family-balanced means help expose the Codex concentration in repeated samples,
        # but cannot correct differing family difficulty or incomplete runs.
        families={r['family'] for r in done}
        stats[group]['families_reviewed']=len(families)
        if families:
            stats[group]['family_balanced_overall']=round(float(np.mean([np.mean([r['review']['overall_score'] for r in done if r['family']==f]) for f in families])),3)
    pairs=[]
    for r in rows:
        if r['group']!='claude_stepwise':continue
        baseline=next(x for x in rows if x['group']=='claude_two_photo' and (x['family'],x['sample'])==(r['family'],r['sample']))
        pairs.append({'family':r['family'],'sample':r['sample'],'baseline':baseline,'stepwise':r,
            'delta':r['review']['overall_score']-baseline['review']['overall_score'] if r['review'] and baseline['review'] else None})
    paired_summary={'pairs':len(pairs),'improved':sum(p['delta'] is not None and p['delta']>0 for p in pairs),
        'unchanged':sum(p['delta']==0 for p in pairs),'worse':sum(p['delta'] is not None and p['delta']<0 for p in pairs),
        'baseline_pass':sum(bool(p['baseline']['review'] and p['baseline']['review']['accept']) for p in pairs),
        'stepwise_pass':sum(bool(p['stepwise']['review'] and p['stepwise']['review']['accept']) for p in pairs)}
    methodology={
        'primary':'Direct visual audit of 16 timestamped frames spanning each selected video, with targeted denser frames, source comparisons and measurements where needed. Scores are provisional, not continuous-playback certification.',
        'reviewers':'Three agents divided the candidates. Source and run context were visible; this direct audit was not blinded. A small cross-review calibration checks selected examples, not every rating.',
        'selection':'All 100 Claude main selected results, all 10 joined stepwise pilot results, and all 24 Codex samples that have videos. Codex uses the previously accepted draw where available, otherwise the highest saved score (earliest draw breaks ties). Not all generated attempts were reviewed.',
        'confounds':'Different tasks, retry budgets, duration and completion rates prevent a controlled author comparison. Both pipelines use the same underlying generation models. Scores describe these selected artifacts, not intrinsic author ability or first-draw success.',
        'pilot':'Five anonymized Gemini 3.1 Pro reviews received complete candidate and source videos plus frames. A clear false-positive pivot-disappearance claim prompted direct evidence checks. Pilot scores are retained for transparency and excluded from the primary averages.',
        'three_frame':'The Codex three-photo campaign has zero generated videos and is excluded. No conclusion about its video quality is possible.',
        'original_runs':'Source video files and campaign verdicts were not changed. Fresh provisional pass counts are separate from prior campaign approvals.'}
    value={'stats':stats,'paired_summary':paired_summary,'pairs':pairs,'methodology':methodology,
        'prior_run_counts':inventory['prior_run_counts'],'clips':rows}
    save(OUT/'results.json',value)
    payload=json.dumps(value).replace('</','<\\/')
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VBVR · Claude / Codex review</title>
<style>:root{color-scheme:dark;--muted:#abbccd;--line:#3d5368}*{box-sizing:border-box}body{margin:0;background:#101820;color:#edf2f7;font:16px/1.55 system-ui}header,main{max-width:1450px;margin:auto;padding:24px}h1{font-size:clamp(28px,4vw,45px);line-height:1.15}h2{font-size:23px}h3{font-size:18px}a{color:#9dd6ff}.muted{color:var(--muted)}article,.panel{padding:22px;margin:22px 0;background:#1a2938;border:1px solid #263d50;border-radius:12px}video{width:100%;max-height:460px;display:block;background:#070b10;border-radius:7px}select,button,input{font:inherit;color:inherit;background:#22374b;padding:10px;border:1px solid #435d74;border-radius:5px}button,a{cursor:pointer}table{border-collapse:collapse;width:100%;margin:20px 0}td,th{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line)}.scroll{overflow-x:auto}.media{display:grid;grid-template-columns:2fr 1fr;gap:22px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:22px}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:450px;overflow:auto;background:#102030;padding:15px}img{width:100%}details{margin:14px 0}summary{cursor:pointer;color:#9dd6ff}.score,.pass{color:#b1e4bf}.fail{color:#ffc598}.controls{display:flex;gap:12px;flex-wrap:wrap;position:sticky;top:0;padding:12px;background:#101820ed;z-index:2}.pill{display:inline-block;padding:3px 9px;margin:3px 6px 3px 0;border:1px solid #435d74;border-radius:999px;font-size:13px}.lead{font-size:20px;max-width:1050px}.thumbs{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}.thumbs a{color:inherit;text-decoration:none}.thumbs img{aspect-ratio:16/9;object-fit:cover;border-radius:6px}.note{border-left:3px solid #73bbdb;padding-left:16px}.evidence{padding-left:20px}.evidence li{margin:8px 0}article:target{outline:2px solid #73bbdb}@media(max-width:800px){.media,.pair,.thumbs{grid-template-columns:1fr}header,main{padding:16px}.controls{position:static}td,th{padding:8px}}</style>
<header><p class="muted">VBVR / VIDEO QUALITY AUDIT / 5 OCTOBER 2026</p><h1>Claude and Codex: what actually improved?</h1><p class="lead">Claude’s selected set is more consistently photographic and its stepwise repairs fix some multi-action failures. The strongest Codex clips are competitive. Correct final frames remain an unreliable guarantee of the process in either set.</p><p class="note"><strong>Provisional visual audit:</strong> 16 timestamped frames per video, with denser checks for suspected defects. This is not continuous playback certification. The runs have different families, budgets and completion rates.</p>
<div id="stats" class="scroll"></div><p class="muted">A pass means ≥4/5 with a correct task and no observed major defect. Score 3 means a substantial process or presentation issue; 2 means a wrong task, omitted essential stage or substantially broken process. A 5 means no defect was visible in the inspected evidence, not proven perfection.</p>
<details><summary>Coverage, generation counts and limits of the comparison</summary><div id="methods"></div><div id="coverage" class="scroll"></div><p>Claude’s main campaign used 256 generated attempts for 100 samples. Its stepwise pilot has 21 joined candidate files built from 48 generated segment files; joined files are not additional model generations. This session produced 65 attempts across 24 samples. The latest three-photo run has 0 videos and is excluded.</p></details>
<div class="panel"><h2>What the review found</h2><ul><li><strong>Appearance:</strong> Claude’s set more consistently fills the frame with detailed real settings. Some Codex clips retain gray side panels and a miniature/render-like look; our paint-jar, lamp and cube clips show the stronger standard.</li><li><strong>Sequence matters:</strong> both sets sometimes reach the right end state while skipping, reversing or combining required actions. These remain task failures.</li><li><strong>Intermediate anchors help discrete actions:</strong> book duplication and changing puzzle labels are repaired in the stepwise examples below. Several already-good baselines stay equally good.</li><li><strong>Numerical physics remains unresolved:</strong> the projectile examples violate specified height or timing even after stepwise generation. Smooth motion alone is insufficient.</li><li><strong>Reviewers also make errors:</strong> legitimate occlusion, folding and off-screen grips were sometimes called disappearance or impossible motion. This audit preserves evidence instead of copying the previous labels.</li></ul><p><strong>Practical next step:</strong> preserve photographed object cutouts when constructing intermediate states; use one anchored segment per discrete action; verify source-relevant shape, order and counts before generation; use trajectory measurements for numerical physics; require timestamped evidence for rejection.</p></div>
<h2>Start with these examples</h2><div class="thumbs" id="featured"></div>
<div class="panel"><h2>Same-sample comparison: Claude’s stepwise pilot</h2><p id="pairSummary"></p><p class="muted">These 10 pairs control the source sample better than the cross-session table, but the stepwise method also changes duration, anchors and retry budget. It does not isolate the effect of adding one middle image to a single generation.</p><div id="pairs"></div></div>
<h2>All 134 selected videos</h2><p class="muted">Original video, abstract task, score, timestamped findings and prior verdict are available for every card. Source campaign approvals remain unchanged.</p>
<div class="controls"><select id="group"><option value="">All methods</option><option value="claude_two_photo">Claude: two photos</option><option value="claude_stepwise">Claude: stepwise</option><option value="codex_two_photo">Codex: two photos</option></select><select id="status"><option value="">All audit scores</option><option value="pass">Provisional pass</option><option value="fail">Needs work</option></select><select id="family"><option value="">All families</option></select><input id="search" aria-label="Search clips" placeholder="Clip ID or sample"><button id="reset">Reset filters</button></div><p id="count" class="muted"></p></header><main id="cards"></main><script>
const DATA=__DATA__;const labels={claude_two_photo:'Claude · two photos',claude_stepwise:'Claude · stepwise',codex_two_photo:'Codex · two photos'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const media=p=>encodeURI(p.replace('__BASE__','../../../..')).replace(/'/g,'%27');
const detail=(name,value)=>`<details><summary>${esc(name)}</summary><pre>${esc(JSON.stringify(value,null,2))}</pre></details>`;
const vid=r=>`<video controls playsinline preload="none" poster="${r.id}/frames/00.jpg" src="${media(r.video)}"></video>`;
const score=r=>r.review?.overall_score??'pending';
const ev=r=>(r.review?.evidence||r.review?.observations||[]).map(e=>`<li><strong>${esc(e.time)}</strong> — ${esc(e.evidence)}</li>`).join('');
document.querySelector('#stats').innerHTML='<table><tr><th>Selected set</th><th>Audited</th><th>Provisional pass</th><th>Overall /5</th><th>Photo /5</th><th>Background /5</th><th>Physics /5</th></tr>'+Object.entries(DATA.stats).map(([k,s])=>`<tr><td>${labels[k]}</td><td>${s.reviewed}/${s.selected}</td><td>${s.accept}/${s.reviewed} (${Math.round(100*s.accept/s.reviewed)}%)</td><td>${s.overall_score?.toFixed(2)??'—'}</td><td>${s.photographic_score?.toFixed(2)??'—'}</td><td>${s.background_score?.toFixed(2)??'—'}</td><td>${s.physics_score?.toFixed(2)??'—'}</td></tr>`).join('')+'</table>';
document.querySelector('#methods').innerHTML=Object.values(DATA.methodology).map(x=>`<p>${esc(x)}</p>`).join('');
document.querySelector('#coverage').innerHTML='<table><tr><th>Run</th><th>Generated attempts / joined files</th><th>Samples with selected result</th><th>Previously approved</th></tr>'+DATA.prior_run_counts.map(s=>`<tr><td>${esc(s.run)}</td><td>${s.generated_attempt_videos}${s.generated_segments?' joined + '+s.generated_segments+' segments':''}</td><td>${s.selected_results}${s.planned_samples?' / '+s.planned_samples+' planned':''}</td><td>${s.saved_accepted??Object.entries(s.saved_scores).filter(([k])=>+k>=4).reduce((n,[k,v])=>n+v,0)}</td></tr>`).join('')+'</table>';
const featured=[['clip-045','Codex: strong paint-jar sequence'],['clip-121','Codex: five coherent cube transfers'],['clip-127','Claude stepwise: repaired numbered puzzle'],['clip-080','Claude stepwise: repaired object sequence'],['clip-068','Claude: attractive footage, wrong physics'],['clip-115','Codex: correct ending, wrong drawing order']];
document.querySelector('#featured').innerHTML=featured.map(([id,label])=>{const r=DATA.clips.find(r=>r.id===id);return `<a href="#${id}" onclick="showClip('${id}');return false"><img loading="lazy" src="${id}/frames/00.jpg"><h3>${esc(label)} · ${score(r)}/5</h3><p class="muted">${esc(r.family+'/'+r.sample)}</p></a>`}).join('');
const ps=DATA.paired_summary;document.querySelector('#pairSummary').textContent=`Fresh audit: ${ps.baseline_pass}/${ps.pairs} two-photo baselines and ${ps.stepwise_pass}/${ps.pairs} stepwise results provisionally pass. Scores improve in ${ps.improved} pairs, are unchanged in ${ps.unchanged}, and decrease in ${ps.worse}.`;
document.querySelector('#pairs').innerHTML=DATA.pairs.sort((a,b)=>a.family.localeCompare(b.family)||a.sample.localeCompare(b.sample)).map(p=>`<details><summary>${esc(p.family+'/'+p.sample)} · two photos ${score(p.baseline)}/5 → stepwise ${score(p.stepwise)}/5</summary><div class="pair">${[p.baseline,p.stepwise].map(r=>`<section><h3>${esc(labels[r.group])} · ${r.duration_s.toFixed(1)}s</h3>${vid(r)}<p>${esc(r.review?.summary)}</p><a href="#${r.id}" onclick="showClip('${r.id}');return false">Full review</a></section>`).join('')}</div></details>`).join('');
const group=document.querySelector('#group'),family=document.querySelector('#family'),statusSelect=document.querySelector('#status'),search=document.querySelector('#search');
family.innerHTML+=[...new Set(DATA.clips.map(r=>r.family))].sort().map(f=>`<option>${esc(f)}</option>`).join('');
function render(){let rows=DATA.clips.filter(r=>(!group.value||r.group===group.value)&&(!family.value||r.family===family.value)&&(!statusSelect.value||(r.review&&(statusSelect.value==='pass'?r.review.accept:!r.review.accept)))&&(!search.value||[r.id,r.family,r.sample].join(' ').toLowerCase().includes(search.value.toLowerCase())));rows.sort((a,b)=>(b.review?.overall_score??0)-(a.review?.overall_score??0)||a.id.localeCompare(b.id));document.querySelector('#count').textContent=`Showing ${rows.length} videos`;
document.querySelector('#cards').innerHTML=rows.map(r=>`<article id="${r.id}"><h2>${esc(labels[r.group])} · ${esc(r.family+'/'+r.sample)} <span class="${r.review?.accept?'pass':'fail'}">${score(r)}/5</span></h2><p>${esc(r.review?.summary||'Direct review pending.')}</p><p><span class="pill">${esc(r.id)}</span><span class="pill">${r.review?.accept?'Provisional pass':'Needs work'}</span><span class="pill">Photo ${r.review?.photographic_score??'—'}/5</span><span class="pill">Physics ${r.review?.physics_score??'—'}/5</span></p><div class="media"><section>${vid(r)}<p class="muted">Attempt ${r.attempt} · ${r.duration_s.toFixed(1)} seconds · prior score ${r.saved_score}/5 · previously ${r.saved_accepted?'approved':'not approved'}</p><ul class="evidence">${ev(r)}</ul>${detail('Full provisional direct review',r.review)}${r.pilot_review?detail('Full-video Pro pilot review (excluded from aggregate)',r.pilot_review):''}</section><section><details><summary>Original abstract task and video</summary><p>${esc(r.task)}</p><video controls playsinline preload="none" src="${media(r.source)}"></video></details><details><summary>16-frame visual evidence</summary><a href="${r.id}/contact.jpg"><img loading="lazy" src="${r.id}/contact.jpg"></a></details>${r.evidence_files.length?`<details><summary>Additional close-up evidence</summary>${r.evidence_files.map(f=>`<p><a href="${r.id}/${encodeURIComponent(f)}">${esc(f)}</a></p>`).join('')}</details>`:''}${detail('Earlier saved review',r.saved_summary)}${detail('Natural object mapping',r.mapping)}<p><a href="${media(r.video)}">Open video directly</a> · <a href="${r.id}/provenance.json">Provenance</a></p></section></div></article>`).join('');}
function reset(){group.value='';family.value='';statusSelect.value='';search.value='';render()}
function showClip(id){reset();history.replaceState(null,'','#'+id);document.getElementById(id)?.scrollIntoView({behavior:'smooth',block:'start'})}
document.querySelectorAll('select').forEach(s=>s.onchange=render);search.oninput=render;document.querySelector('#reset').onclick=reset;render();if(location.hash)requestAnimationFrame(()=>document.querySelector(location.hash)?.scrollIntoView());
</script></html>'''.replace('__DATA__',payload).replace('__BASE__',str(BASE))
    (OUT/'index.html').write_text(page)
    print(json.dumps({'stats':stats,'paired_summary':paired_summary}),flush=True)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','review','gallery']);parser.add_argument('--limit',type=int);parser.add_argument('--ids',nargs='+');args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    inventory=prepare()
    if args.command=='review':
        rows=inventory['clips']
        if args.ids:rows=[r for r in rows if r['id'] in args.ids]
        review(rows,args.limit)
    gallery(inventory)


if __name__=='__main__':main()
