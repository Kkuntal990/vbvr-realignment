import json,subprocess,shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'apps/family-review'
families=json.loads((ROOT/'outputs/blender-natural-2500-20260917/planning/family-inventory.json').read_text())['families']
def one(f):
 s=f['samples'][0];d=OUT/'public/media'/f['family_id'];d.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(ROOT/s['first_frame_path'],d/'first.png')
 subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(ROOT/s['video_path']),'-an','-c:v','libx264','-threads','2','-preset','fast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(d/'video.mp4')],check=True)
 p=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=codec_name,width,height,avg_frame_rate,nb_read_frames,duration','-of','json',str(d/'video.mp4')]))['streams'][0]
 n=s['native_video'];assert p['codec_name']=='h264' and p['width']==n['width'] and p['height']==n['height'];assert p['avg_frame_rate']==n['avg_frame_rate'];assert int(p['nb_read_frames'])==int(n['nb_frames'])
 return {'id':f['family_id'],'name':f['family_name'].replace('_',' '),'split':f['split'],'sample':s['sample_id'],'prompt':(ROOT/s['video_path']).with_name('prompt.txt').read_text(),'firstFrame':f"/media/{f['family_id']}/first.png",'video':f"/media/{f['family_id']}/video.mp4",'source':{'video':s['video_path'],'firstFrame':s['first_frame_path'],'promptSha256':s['prompt_sha256']},'width':p['width'],'height':p['height'],'fps':p['avg_frame_rate'],'frames':int(p['nb_read_frames']),'duration':float(p['duration'])}
with ThreadPoolExecutor(max_workers=3) as pool:
 result=list(pool.map(one,families))
(OUT/'data/families.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('Prepared and verified',len(result),'source examples',flush=True)
