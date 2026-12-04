"""Copy immutable pilot evidence to the existing private PVC and verify every byte.

This never deletes local artifacts. Only frozen metadata or final-reviewed item folders
are copied, so an active generation is not uploaded as if it were a complete output.
"""
import argparse,hashlib,json,subprocess,sys,tempfile,time,tarfile
from pathlib import Path
from run_eval500 import ROOT
from run_omni_round10_codex import read,save,digest

KUBE=['kubectl','--context','nautilus','-n','svcl-self-improve']
POD='omni-eval500-stage-20261005'
REMOTE='/outputs/omni-eval500-20261005'

def copy_verify(source,relative):
    src=Path(source);rel=Path(relative)
    if '..' in rel.parts or rel.is_absolute():raise ValueError('Unsafe archive path')
    files=[p for p in src.rglob('*')if p.is_file()] if src.is_dir() else [src]
    expected={str(rel/(p.relative_to(src))) if src.is_dir() else str(rel):digest(p) for p in files}
    target=REMOTE+'/'+str(rel)
    subprocess.run([*KUBE,'exec',POD,'--','mkdir','-p',REMOTE],check=True)
    # Extract at a fixed archive root. kubectl cp to an existing directory can
    # nest the source basename on a repeat; explicit tar members are idempotent.
    with tempfile.TemporaryFile() as stream:
        with tarfile.open(fileobj=stream,mode='w') as archive:
            archive.add(src,arcname=str(rel))
        stream.seek(0)
        subprocess.run([*KUBE,'exec','-i',POD,'--','tar','xf','-','-C',REMOTE],stdin=stream,check=True)
    code='''import pathlib,hashlib,json,sys
root=pathlib.Path(sys.argv[1]);expected=json.load(sys.stdin);bad=[]
for rel,sha in expected.items():
 p=root/rel
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:bad.append(rel)
print(json.dumps({'verified_files':len(expected)-len(bad),'mismatches':bad}))
sys.exit(bool(bad))
'''
    result=subprocess.run([*KUBE,'exec','-i',POD,'--','python','-c',code,REMOTE],input=json.dumps(expected),text=True,capture_output=True,check=True)
    return {'source':str(src),'remote':target,'sha256':expected,'verification':json.loads(result.stdout),'verified_at':time.time()}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--metadata-only',action='store_true');p.add_argument('--items',nargs='*');a=p.parse_args();records=[]
    if a.metadata_only:
        records.append(copy_verify(ROOT/'provenance/pilot-start','provenance/pilot-start'))
        records.append(copy_verify(ROOT/'qualification-cohort.json','qualification-cohort.json'))
    for item in a.items or []:
        d=ROOT/item;final=read(d/'final.json')
        if not final:raise ValueError('Only terminal reviewed items can be archived: '+item)
        if any(read(c).get('state') in {'submitting','received'} for c in d.glob('calls/*/call.json')):raise ValueError('Item has active calls: '+item)
        records.append(copy_verify(d,item))
    out=ROOT/'archive';out.mkdir(exist_ok=True)
    save(out/(str(int(time.time()))+'.json'),{'records':records,'local_files_deleted':False})
    print(json.dumps({'archived_records':len(records),'verified_files':sum(r['verification']['verified_files']for r in records),'local_files_deleted':False}))
