"""Expose earlier clips and diagnostic stills without promoting them to revisions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from PIL import Image
from review_gallery import browser_reference

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'apps/family-review'
RUN = ROOT / 'outputs/owner-review-20260922'


def main():
    revisions = json.loads((SITE / 'data/revisions.json').read_text())
    catalog = json.loads((SITE / 'data/renders.json').read_text())
    families = {f['id']: f for f in json.loads((SITE / 'data/families.json').read_text())}
    designs = [d.copy() for d in revisions['designs']
               if any(s['status'] != 'rendered' for s in d['samples'])]
    old174 = next(d for d in catalog['designs'] if d['id'] == 'G-174-S1')
    if 'G-174' not in {d['family'] for d in revisions['designs']}:
      designs.append(dict(id=old174['id'], family='G-174', title='Kitchen counter circle sorting',
        goal='Arrange the circular objects from largest to smallest.',
        feedback='Replace the lids with recognizable kitchen objects. Keep them clearly separated and make the motion natural.',
        samples=[dict(s, status='needs_revision', reviewStatus='New kitchen scene pending')
                 for s in old174['samples']]))
    audit = []

    def sample_unit(args):
        design, sample = args
        f, sid = design['family'], sample['id']
        P = json.loads((ROOT / 'outputs/selected-renders-20260921/input' / f / sid / 'input.json').read_text())
        baseline = ROOT / 'outputs/pilot-real-20260921/videos' / (f + '-S1') / sid
        report = json.loads((baseline / 'render.json').read_text())
        assert report['source_sha256'] == P['source_sha256']
        video = baseline / 'web.mp4'
        assert video.exists() and (baseline / 'complete.json').exists()
        meta = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=codec_name,pix_fmt,width,height,nb_frames,r_frame_rate',
            '-of', 'json', str(video)]))['streams'][0]
        assert meta['codec_name'] == 'h264' and meta['pix_fmt'] == 'yuv420p'
        assert int(meta['nb_frames']) == P['frames']
        n, d = map(int, meta['r_frame_rate'].split('/'))
        assert abs(n/d-P['fps']) < 1e-6
        subprocess.run(['ffmpeg', '-v', 'error', '-threads', '1', '-i', str(video),
                        '-f', 'null', '-'], check=True, capture_output=True)
        dest = SITE / 'public/pending' / f / sid
        dest.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        shutil.copy2(video, dest / 'earlier.mp4')
        png = dest / 'poster.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-frames:v', '1', str(png)], check=True)
        poster = Image.open(png).convert('RGB'); poster.thumbnail((384, 384))
        poster.save(dest / 'poster.jpg', quality=80, optimize=True); png.unlink()
        root = f'/pending/{f}/{sid}'
        entry = dict(sample, candidateVideo=root + '/earlier.mp4?v=' + digest[:10],
            candidateFirst=root + '/poster.jpg', candidateKind='earlier_render',
            candidateNote='Earlier version — your requested revision is still pending. This is the existing preview encode.',
            candidateDuration=P['frames']/P['fps'],
            candidateResolution=f"{meta['width']} × {meta['height']}",
            candidatePrompt=report.get('natural_prompt'),
            candidateVideoSha256=digest, sourcePrompt=P['source_prompt'])
        # Do not reuse stale natural-video fields on the newly flagged G-174.
        if f == 'G-174':
            for key in ('video', 'first', 'naturalPrompt'):
                entry.pop(key, None)
            native = ROOT / families[f]['source']['video']
            native = native.parent.parent / sid / native.name
            abstract, source_sha = browser_reference(native, dest, P)
            shutil.copy2(native.with_name('first_frame.png'), dest / 'source.png')
            entry.update(sourceVideo=root + '/' + abstract.name, sourceFirst=root + '/source.png',
                         abstractSourceSha256=source_sha)
        probes = []
        for batch in RUN.iterdir():
            p = batch / 'probe' / (f + '-S1') / sid
            if (p / 'complete.json').exists() and (p / 'render.json').exists():
                probes.append(p)
        if probes:
            newest = max(probes, key=lambda p: (p/'render.json').stat().st_mtime)
            probe_report = json.loads((newest / 'render.json').read_text())
            assert probe_report['source_sha256'] == P['source_sha256']
            images = []
            for name, label in [('first', 'Start'), ('middle', 'Middle'), ('last', 'End')]:
                original = newest / (name + '.png')
                if original.exists():
                    im = Image.open(original).convert('RGB');im.thumbnail((512, 512))
                    im.save(dest / ('draft-' + name + '.jpg'), quality=80, optimize=True)
                    images.append(dict(src=root + '/draft-' + name + '.jpg', label=label))
            entry.update(previewFrames=images, previewPrompt=probe_report.get('natural_prompt'),
                         previewNote='Newer design preview — still under revision. These are diagnostic frames; the full motion has not been rendered.')
        record=dict(family=f,sample=sid,kind='earlier_render',source=str(video.relative_to(ROOT)),
                    sha256=digest,frames=int(meta['nb_frames']),fps=n/d,width=meta['width'],height=meta['height'],
                    full_decode_passed=True,newer_preview=bool(probes))
        return entry, record

    with ThreadPoolExecutor(max_workers=5) as pool:
        for design in designs:
            results=list(pool.map(sample_unit,[(design,s) for s in design['samples']]))
            design['samples']=[e for e,r in results];audit.extend(r for e,r in results)
    payload=dict(updatedAt=datetime.now(timezone.utc).isoformat(),
                 candidateClips=len(audit),families=len(designs),
                 previewSamples=sum(a['newer_preview'] for a in audit),designs=designs)
    assert len(audit)==sum(len(d['samples']) for d in designs)
    (SITE/'data/pending-reviews.json').write_text(json.dumps(payload,indent=2)+'\n')
    (SITE/'public/pending-reviews.json').write_text(json.dumps(payload)+'\n')
    (RUN/'pending-gallery-checks.json').write_text(json.dumps(dict(clips=len(audit),families=len(designs),checks=audit),indent=2)+'\n')
    retained={d['family'] for d in designs}
    for directory in (SITE/'public/pending').iterdir():
        if directory.is_dir() and directory.name not in retained:shutil.rmtree(directory)
    print(json.dumps({k:v for k,v in payload.items() if k!='designs'}))


if __name__=='__main__':
    main()
