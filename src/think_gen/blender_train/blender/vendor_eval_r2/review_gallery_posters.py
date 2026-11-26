"""Losslessly compress gallery PNG posters; leave every video byte unchanged."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
SITE=ROOT/'apps/family-review'


def main():
    public=SITE/'public'
    def convert(path):
        image=Image.open(path).convert('RGBA' if Image.open(path).mode=='RGBA' else 'RGB')
        output=path.with_suffix('.webp');image.save(output,lossless=True,method=6,exact=True)
        assert Image.open(output).convert(image.mode).tobytes()==image.tobytes()
        if output.stat().st_size>=path.stat().st_size:output.unlink();return None
        return '/'+str(path.relative_to(public)),'/'+str(output.relative_to(public)),path.stat().st_size-output.stat().st_size
    with ThreadPoolExecutor(max_workers=4) as pool:results=[r for r in pool.map(convert,sorted(public.rglob('*.png'))) if r]
    mapping={a:b for a,b,_ in results}
    def rewrite(value):
        if isinstance(value,str):return mapping.get(value,value)
        if isinstance(value,list):return [rewrite(v) for v in value]
        if isinstance(value,dict):return {k:rewrite(v) for k,v in value.items()}
        return value
    for path in [*sorted((SITE/'data').glob('*.json')),*sorted(public.glob('*.json'))]:
        data=json.loads(path.read_text());changed=rewrite(data)
        if changed!=data:path.write_text(json.dumps(changed,indent=2)+'\n')
    for old in mapping:(public/old.lstrip('/')).unlink()
    print(json.dumps({'posters_losslessly_compressed':len(results),'bytes_saved':sum(v for _,_,v in results),'video_bytes_changed':0}))


if __name__=='__main__':main()
