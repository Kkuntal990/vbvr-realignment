from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,urllib.request,sys
ROOT=Path(__file__).resolve().parents[2];name=sys.argv[1];j=json.loads((ROOT/'k8s/selected-renders'/('selected-design-probe-'+name+'.json')).read_text());env={x['name']:x['value'] for x in j['spec']['template']['spec']['containers'][0]['env']};units=json.loads(env['UNITS']);dest=ROOT/'outputs/selected-renders-20260921'/(name+'-contacts');dest.mkdir(exist_ok=True)
def get(unit):
 f,s,d=unit;p=dest/(d+'-'+s+'.jpg');url=f'http://localhost:18081/probe/{d}/{s}/'
 try:
  meta=json.load(urllib.request.urlopen(url+'complete.json',timeout=25))
  if meta['bundle_sha256']!=env['BUNDLE_SHA']:
   p.unlink(missing_ok=True);return d+'/'+s+' pending matching bundle'
  urllib.request.urlretrieve(url+'contact.jpg',p);p.with_suffix('.json').write_text(json.dumps(meta,indent=2));return d+'/'+s+' verified'
 except Exception as e:
  p.unlink(missing_ok=True);return d+'/'+s+' pending '+str(e)
with ThreadPoolExecutor(max_workers=8) as ex:print('\n'.join(ex.map(get,units)))
