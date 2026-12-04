"""Download encoded artifacts and make QA sheets from actual decoded video frames."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,urllib.request,hashlib,cv2
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[2];CAM=ROOT/'outputs/selected-renders-20260921'
rows=json.loads((CAM/'video-index.json').read_text());BASE='http://localhost:18081/videos/'
contacts=CAM/'full-contacts';contacts.mkdir(exist_ok=True)
def one(d):
 key=d['design_id']+'/'+d['sample'];folder=CAM/'downloads'/key;folder.mkdir(parents=True,exist_ok=True);video=folder/'video.mp4'
 if not video.exists() or hashlib.sha256(video.read_bytes()).hexdigest()!=d['video_sha256']:
  urllib.request.urlretrieve(BASE+key+'/video.mp4',video)
 actual=hashlib.sha256(video.read_bytes()).hexdigest()
 if actual!=d['video_sha256']:
  fresh=json.load(urllib.request.urlopen(BASE+key+'/complete.json',timeout=30))
  assert actual==fresh['video_sha256'],key
  fresh.pop('gpu_utilization_samples',None);d=fresh
 meta=folder/'meta.json';contact=folder/'contact.jpg'
 if not meta.exists() or json.loads(meta.read_text())['video_sha256']!=d['video_sha256'] or json.loads(meta.read_text()).get('qa_contact_version')!=2 or not contact.exists():
  cap=cv2.VideoCapture(str(video));assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==d['frames'],key
  canvas=Image.new('RGB',(1080,398),'#eeece7');draw=ImageDraw.Draw(canvas)
  for i,(label,frame) in enumerate([('first',0),('middle',(d['frames']+1)//2-1),('last',d['frames']-1)]):
   cap.set(cv2.CAP_PROP_POS_FRAMES,frame);ok,pixels=cap.read();assert ok,key
   im=Image.fromarray(cv2.cvtColor(pixels,cv2.COLOR_BGR2RGB))
   if i==0:im.save(folder/'first.jpg',quality=94)
   im.thumbnail((360,360));canvas.paste(im,(i*360,28));draw.text((i*360+8,9),key+' '+label,fill='black')
  cap.release();canvas.save(contact,quality=93);d['qa_contact_version']=2;meta.write_text(json.dumps(d,indent=2))
 return d['design_id'],d['sample'],contact
def safe_one(d):
 try:return one(d)
 except Exception as e:print('REVIEW_FETCH_RETRY',d['design_id'],d['sample'],str(e),flush=True);return None
with ThreadPoolExecutor(max_workers=6) as ex:results=[r for r in ex.map(safe_one,rows) if r]
for design in sorted(set(d for d,s,p in results)):
 paths=sorted((s,p) for d,s,p in results if d==design);canvas=Image.new('RGB',(1080,398*len(paths)))
 for i,(s,p) in enumerate(paths):canvas.paste(Image.open(p),(0,i*398))
 canvas.save(contacts/(design+'.jpg'),quality=92)
print('Downloaded and decoded',len(rows),'videos;',len(set(d for d,s,p in results)),'family sheets',flush=True)
