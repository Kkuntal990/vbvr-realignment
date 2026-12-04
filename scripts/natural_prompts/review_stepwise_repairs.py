"""Full candidate/source video review; advisory until independent agent adjudication."""
import argparse,json,logging,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from run_stepwise_repairs import ROOT,make_api,read,save,digest,RetryLater,Hold
from compare_claude_codex_videos import RUBRIC,SCHEMA

def run(watch):
 c,api=make_api()
 while True:
  requests=[p for p in ROOT.glob('*/*/review/a*.request.json') if not p.with_name(p.name.replace('.request.json','.pro.json')).exists()]
  def one(p):
   r=read(p);d=p.parent.parent;n=r['attempt'];video=Path(r['video']);assert digest(video)==r['video_sha256'];info=read(d/'input.json')
   frames=[Path(x) for x in r['frames']];stride=max(1,len(frames)//16);frames=frames[::stride][:16]
   prompt=RUBRIC.format(task=r['task'],mapping=json.dumps(info['mapping']))+'\nThis candidate uses consecutive per-action segments with fixed matching photographic anchors. Assess continuity across joins and exact action order; no bonus for the generation method. Planned actions (not proof of completion): '+json.dumps(r['steps'])+'\nInspect the full video including entry/exit, grip, occlusion and joins. Flag the exact action number where a failure occurs and name the smallest correction. A physical hoop is an allowed natural counterpart of circling when the source does not specifically require drawing. Do not demand schematic fades from real objects: supported removal and return are valid when the required intermediate empty state is shown.'
   body=c.json_request([video,Path(r['source'])]+frames,prompt,SCHEMA);result=api.call(d/'calls'/f'full-review-a{n}',body)
   save(d/f'review/a{n}.pro.json',result['value']);return {'item':info['item'],'attempt':n,'score':result['value']['overall_score'],'summary':result['value']['summary']}
  with ThreadPoolExecutor(max_workers=2) as pool:
   for f in as_completed([pool.submit(one,p) for p in requests]):
    try:print(json.dumps(f.result()),flush=True)
    except (RetryLater,Hold) as e:print(json.dumps({'waiting':str(e)}),flush=True)
    except Exception as e:print(json.dumps({'error':repr(e)}),flush=True)
  if not watch:break
  time.sleep(30)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--watch',action='store_true');a=p.parse_args();logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s');run(a.watch)
