"""Source-duration v2: routing, source-relative timing, and reviewed assembly.

Pure local operations. No image or video API calls. Historical v1 artifacts are not
silently upgraded; protocol tags are included in all new bindings.
"""
from __future__ import annotations
import math
import subprocess
from pathlib import Path
import cv2
import numpy as np
from run_omni_round10_codex import Hold, read, save, digest

PROTOCOL = 'source-duration-v2'
CATEGORIES = {'discrete_rigid', 'continuous_physics', 'continuous_camera_state'}
REVIEW_CHECKS = ('raw_clips_reviewed','hand_free_joins_pass','trim_preserves_action','timing_pass')
BASE = Path(__file__).resolve().parents[2]

def local_path(value):
    p=Path(value)
    former=Path('/Users/kuntalkokate/svcl-projects/vbvr-realignment')
    try:return BASE/p.relative_to(former)
    except ValueError:return p

def runtime_info(d):
    info=read(d/'input.json',{})
    for key in ('source','natural_video','abstract_first','abstract_last','recovered_input'):
        if info.get(key):info[key]=str(local_path(info[key]))
    info['family_reference']=dict(info.get('family_reference',{}))
    for key in ('photo','design'):
        if info['family_reference'].get(key):info['family_reference'][key]=str(local_path(info['family_reference'][key]))
    return info

ACTOR = 'the same adult right hand with natural light tan skin, short clean nails, no rings or bracelets, and a bare forearm with no visible sleeve'

def video_info(path):
    cap = cv2.VideoCapture(str(path))
    count, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if count < 1 or not math.isfinite(fps) or fps <= 0:
        raise Hold(f'Unreadable video timing: {path}')
    return {'frames': count, 'fps': fps, 'duration_s': count / fps}

def output_timing(source):
    multiplier=max(1,math.ceil(24/source['fps']))
    return {'frames':source['frames']*multiplier,'fps':source['fps']*multiplier,'duration_s':source['duration_s']}

def source_info(d):
    info = runtime_info(d)
    path = Path(info.get('source', ''))
    if not path.is_file() or digest(path) != info.get('source_sha256'):
        raise Hold('Canonical source must exist and match its recorded hash before timing or dispatch.')
    return {**video_info(path), 'sha256': info['source_sha256']}

def step_cap(seconds):
    # Short sources can still have one continuous action; never zero or fifteen.
    return max(1, math.floor((seconds + 1e-8) / 1.2))

def requested_seconds(seconds):
    if seconds > 10 + 1e-6:
        raise Hold('Source exceeds the supported 10s single-take request. Keep it in coverage as unsupported; do not compress its clock.')
    return max(3, math.ceil(seconds - 1e-8))

def valid_verdict(d, n):
    p = d / f'attempts/a{n}.mp4'
    v = read(d / f'review/a{n}.verdict.json', {})
    r = read(d / f'review/a{n}.request.json', {})
    if (not p.is_file() or not v.get('reviewer') or not v.get('evidence')
            or v.get('video_sha256') != digest(p) or r.get('video_sha256') != digest(p)):
        raise Hold('A hash-bound independent full-video verdict is required before another generation round.')
    if r.get('protocol')!=PROTOCOL:raise Hold('Prior rounds must belong to this method; preserve historical results separately.')
    validate_final_review(d,n,v)
    return v

def passing(v):
    return (v.get('accept') is True and all(type(v.get(k)) is int and 4 <= v[k] <= 5 for k in
        ('overall_score','task_score','physics_score','identity_score','photographic_score','background_score'))
        and not any(i.get('severity') in {'major', 'critical'} for i in v.get('issues', []) if isinstance(i, dict)))

def validate_spec(d, spec, round_number=None):
    if spec.get('protocol') != PROTOCOL:
        raise Hold('Legacy specifications cannot dispatch under source-duration-v2. Preserve their artifacts and budgets.')
    source = source_info(d)
    if spec.get('source_timing') != source:
        raise Hold('Specification timing/hash differs from the actual canonical source.')
    category, strategy = spec.get('category'), spec.get('strategy')
    if category!=read(d/'plan.json',{}).get('category'):
        raise Hold('Task category differs from the independently reviewed first-photo plan.')
    if category not in CATEGORIES or strategy not in {'single_take', 'stepwise_repair'}:
        raise Hold('Explicit reviewed task category and generation strategy required.')
    steps = spec.get('steps', [])
    if not steps or len(spec.get('frames', [])) != len(steps) + 1:
        raise Hold('Every segment needs its two composed boundary photographs.')
    start = spec.get('start_round', 1)
    if type(start) is not int or not 1 <= start <= 3:
        raise Hold('Invalid revision round; moving to v2 cannot reset a budget.')
    if spec.get('actor') != ACTOR or spec.get('hand_policy') not in {'allowed', 'forbid'}:
        raise Hold('Pin one hand and bare forearm; whole-person actors are not supported.')
    if spec.get('join_fade_s', 0) != 0:
        raise Hold('Use hand-free cuts; no dissolves across moving hands.')
    if strategy == 'single_take':
        if len(steps) != 1 or steps[0].get('seconds') != requested_seconds(source['duration_s']):
            raise Hold('The baseline is one source-compatible single take, not an action clip sequence.')
    else:
        if category != 'discrete_rigid' or start < 2:
            raise Hold('Per-step is a reviewed discrete/rigid repair only; never the first pass or continuous physics.')
        if len(steps) > step_cap(source['duration_s']):
            raise Hold(f"Repair exceeds source-duration cap: {len(steps)} > {step_cap(source['duration_s'])} steps.")
        if any(s.get('seconds') != 3 for s in steps):
            raise Hold('Every discrete repair clip is exactly 3s, with action near 1s and withdrawal by 1.4s.')
    for s in steps:
        if s.get('reference_images'):
            raise Hold('Omni I2V accepts only the two endpoints. Extra images stay in review evidence.')
    for name in spec['frames']:
        p = Path(name); root = (d / 'design').resolve()
        if p.is_absolute() or '..' in p.parts or not (root/p).resolve().is_relative_to(root):
            raise Hold('Keyframe paths must remain inside this item design directory.')
    if start > 1:
        previous = valid_verdict(d, start-1)
        gate = read(d / f'review/strategy-r{start}.verdict.json', {})
        if (previous.get('accept') is not False or gate.get('approve') is not True
                or not gate.get('reviewer') or not gate.get('evidence')
                or gate.get('previous_verdict_sha256') != digest(d/f'review/a{start-1}.verdict.json')
                or gate.get('steps_sha256') != digest(d/'design/steps.json')):
            raise Hold('A changed strategy/anchor plan needs independent approval bound to the preceding failure and new specification.')
    if round_number is not None:
        if not start <= round_number <= 3:
            raise Hold('No fourth round or earlier-slot reuse under a new specification.')
        for n in range(1, round_number):
            if valid_verdict(d, n).get('accept') is not False:
                raise Hold('Do not regenerate an accepted or unreviewed video.')
    return source

def validate_composition(d, spec):
    record = read(d / 'design/composition-record.json', {})
    expected = {name: digest(d/'design'/name) for name in spec['frames']}
    if (record.get('protocol') != PROTOCOL or record.get('source_sha256') != digest(d/'design/natural_first.png')
            or record.get('frames') != expected or record.get('methods') != ['compose'] * len(spec['steps'])
            or record.get('anchor_plan_sha256') != digest(d/'anchor-plan.json')
            or any(a.get('method') != 'compose' for a in read(d/'anchor-plan.json', {}).get('anchors', []))):
        raise Hold('All keyframes must be independently reviewed compositions from the same first photo; generated endpoint edits are forbidden.')

def image_count(value):
    if isinstance(value, list):
        return sum(image_count(v) for v in value)
    if not isinstance(value, dict):
        return 0
    if value.get('type') == 'image' or str(value.get('mime_type', value.get('mimeType', ''))).startswith('image/'):
        return 1
    return sum(image_count(v) for v in value.values())

def video_preflight(body):
    n = image_count(body)
    if n > 2:
        raise Hold('Image-to-video permits at most two images; reject locally before reservation or POST.')
    if not body.get('previous_interaction_id') and n != 2:
        raise Hold('A fresh benchmark I2V request requires exactly the approved first and last photos.')

def active_range(path):
    """Conservative proposal, NOT proof of hand-free boundaries. Final agent checks raw clips too."""
    cap = cv2.VideoCapture(str(path)); frames=[]
    while True:
        ok, im=cap.read()
        if not ok: break
        frames.append(cv2.cvtColor(cv2.resize(im,(320,180)),cv2.COLOR_BGR2GRAY))
    cap.release()
    if len(frames) < 2: raise Hold('Raw clip is incomplete.')
    arr=np.asarray(frames,dtype=np.int16)
    a=np.flatnonzero((np.abs(arr-arr[0]) > 18).mean(axis=(1,2)) > .0008)
    b=np.flatnonzero((np.abs(arr-arr[-1]) > 18).mean(axis=(1,2)) > .0008)
    if not len(a) or not len(b) or b[-1] <= a[0]: return 0,len(frames)
    return max(0,int(a[0])-4),min(len(frames),int(b[-1])+5)

def fit_segments(d, spec, segments):
    source=validate_spec(d,spec)
    output=output_timing(source)
    ranges=[]; reason=None
    for path in segments:
        info=video_info(path)
        if spec['category']=='discrete_rigid':
            start,end=active_range(path)
        else:
            # Preserve onset and all clock intervals. Only discard a trailing still
            # provider-duration surplus, never move an initial pause to the end.
            start=0;end=info['frames']
            wanted=min(end,math.floor(source['duration_s']*info['fps']+1e-8))
            _,last_active=active_range(path)
            if wanted<end and last_active<=wanted:end=wanted
            elif wanted<end:
                reason='Continuous action extends beyond source time; keep a full diagnostic and revise the single take.'
        ranges.append({'video':str(path),'sha256':digest(path),'start_frame':start,'end_frame':end,
                       'input_fps':info['fps'],'kept_s':(end-start)/info['fps']})
    duration=sum(r['kept_s'] for r in ranges)
    speed=max(1.,duration/source['duration_s'])
    if spec['category'] != 'discrete_rigid' and speed > 1. + 1e-6:
        reason='Continuous motion cannot fit source time without acceleration; review diagnostic and revise the single take.'
    elif speed > 2.:
        reason='Complete motion needs more than 2x playback; request a brisker remaining-round candidate, never truncate motion.'
    if reason:speed=1.
    target=output['frames'] if not reason else math.ceil(duration*output['fps'])
    for r in ranges:
        r['output_frames']=max(2,math.floor(r['kept_s']/speed*output['fps']+1e-8))
    used=sum(r['output_frames'] for r in ranges)
    if used>target:raise Hold('Frame allocation cannot fit every complete span; do not cut final motion.')
    return {'protocol':PROTOCOL,'source_timing':source,'output_timing':output,'ranges':ranges,'speed':speed,
            'target_frames':target,'pad_frames':target-used,
            'eligible_for_acceptance':reason is None,'diagnostic_reason':reason,
            'boundary_method':'pixel-difference proposal; independent agent must inspect every raw clip, retained action, hand-free cut and final playback',
            'required_review_checks':list(REVIEW_CHECKS)}

def render_join(out, timing):
    inputs=[];filters=[]
    fps=timing['output_timing']['fps']
    for i,r in enumerate(timing['ranges']):
        inputs+=['-i',r['video']]
        count=r['end_frame']-r['start_frame']; wanted=r['output_frames']
        if count<2:raise Hold('Need at least two retained raw frames.')
        # Explicitly map BOTH endpoints to output-frame timestamps. fps alone after
        # speedup can drop a unique final state. A tiny tpad makes the final timestamp
        # sample available to fps; the per-span frame count was budgeted before concat.
        filters.append(f"[{i}:v]trim=start_frame={r['start_frame']}:end_frame={r['end_frame']},tpad=stop_mode=clone:stop=8,settb=1/1000000,setpts=N*({wanted}-1)/({count}-1)/({fps:.12g}*TB),fps={fps:.12g}:round=near,trim=end_frame={wanted},scale=1280:720,setsar=1[v{i}]")
    names=''.join(f'[v{i}]' for i in range(len(timing['ranges'])))
    filters.append(f'{names}concat=n={len(timing["ranges"])}:v=1:a=0[joined]')
    filters.append(f"[joined]tpad=stop_mode=clone:stop={timing['pad_frames']},settb=1/1000000,setpts=N/({fps:.12g}*TB)[out]")
    subprocess.run(['ffmpeg','-v','error','-y','-filter_complex_threads','1',*inputs,
        '-filter_complex',';'.join(filters),'-map','[out]','-an','-r',f'{fps:.12g}','-fps_mode','cfr',
        '-c:v','libx264','-crf','18','-pix_fmt','yuv420p',str(out)],check=True)
    info=video_info(out)
    if info['frames'] != timing['target_frames'] or abs(info['fps']-fps)>1e-3:
        raise Hold('Assembled frame count/FPS differs from the source-duration fitting record.')

def validate_final_review(d,n,v):
    request=read(d/f'review/a{n}.request.json',{})
    timing=request.get('timing',{})
    if timing.get('protocol') != PROTOCOL: raise Hold('Missing source-duration assembly evidence.')
    if v.get('raw_clips_reviewed') is not True:
        raise Hold('Every revision decision requires review of the complete raw clips as well as the assembled video.')
    if v.get('accept') is True:
        if timing.get('eligible_for_acceptance') is not True:
            raise Hold('A timing diagnostic cannot be accepted.')
        if any(v.get(k) is not True for k in REVIEW_CHECKS):
            raise Hold('Review must explicitly verify raw motion, hand-free joins, trimming and final source timing.')
        actual=video_info(d/f'attempts/a{n}.mp4');expected=output_timing(source_info(d))
        if actual['frames']!=expected['frames'] or abs(actual['fps']-expected['fps'])>1e-3:
            raise Hold('Accepted export must have the canonical source duration at the declared output FPS.')
        for r in timing['ranges']:
            if digest(Path(r['video'])) != r['sha256']:
                raise Hold('Raw clip changed after assembly/review.')
