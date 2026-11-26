"""Render a frozen short batch on local Blender Metal, avoiding idle cluster GPUs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import time

ROOT=Path(__file__).resolve().parents[2]


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--batch',required=True);ap.add_argument('--families',nargs='+',required=True)
    ap.add_argument('--samples',nargs='+',default=[f'{i:05d}' for i in range(5)])
    ap.add_argument('--blender',default='/Applications/Blender.app/Contents/MacOS/Blender')
    args=ap.parse_args();run=ROOT/'outputs/owner-review-20260922'/args.batch;run.mkdir(parents=True,exist_ok=True)
    archive=run/'source.tar.gz'
    assert not (run/'videos').exists(),'Use a fresh batch name; never rewrite a frozen completed batch'
    with tarfile.open(archive,'w:gz') as bundle:
        for p in sorted((ROOT/'scripts/pilot_real').glob('*.py')):bundle.add(p,arcname=p.name)
        for name in ('render_designs.py','v2_assets.py'):bundle.add(ROOT/'scripts/design_previews'/name,arcname=name)
        bundle.add(ROOT/'scripts/selected_renders/harness_tracks_a.py',arcname='harness_tracks_a.py')
        bundle.add(ROOT/'configs/pilot_real/cards.json',arcname='cards.json')
        for family in args.families:
            for p in sorted((ROOT/'outputs/selected-renders-20260921/input'/family).glob('*/input.json')):bundle.add(p,arcname=f'input/{family}/{p.parent.name}/input.json')
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (run/'bundle.json').write_text(json.dumps(dict(sha256=digest,path=str(archive),families=args.families,execution='local-metal'),indent=2)+'\n')
    frozen=run/'frozen-source';frozen.mkdir()
    with tarfile.open(archive) as bundle:bundle.extractall(frozen,filter='data')
    for family in args.families:
        for sample in args.samples:
            out=run/'videos'/(family+'-S1')/sample;out.mkdir(parents=True)
            start=time.time()
            cmd=[args.blender,'-b','-t','4','--python-exit-code','1','--python',str(frozen/'render_any.py'),'--',
                 '--design',family+'-S1','--family',family,'--sample',sample,'--cards',str(frozen/'cards.json'),
                 '--inputs',str(frozen/'input'),'--assets',str(ROOT/'assets/theme-real-v3'),'--out',str(out),
                 '--size','1024','--samples','96','--device','metal']
            with (out/'render.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
            P=json.loads((out/'render.json').read_text())
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-framerate',str(P['fps']),'-i',str(out/'frames/frame_%04d.png'),
                            '-c:v','libx264','-preset','fast','-crf','17','-threads','4','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'video.mp4')],check=True)
            subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(out/'video.mp4'),'-f','null','-'],check=True)
            for name,f in [('first',1),('middle',P['frames']//2),('last',P['frames'])]:shutil.copy2(out/'frames'/f'frame_{f:04d}.png',out/(name+'.png'))
            P.update(bundle_sha256=digest,execution='local-metal',elapsed_seconds=round(time.time()-start,1),video_sha256=hashlib.sha256((out/'video.mp4').read_bytes()).hexdigest())
            for name in ('render.json','complete.json'):(out/name).write_text(json.dumps(P,indent=2)+'\n')
            shutil.rmtree(out/'frames');print('LOCAL_COMPLETE',family,sample,P['elapsed_seconds'],flush=True)


if __name__=='__main__':main()
