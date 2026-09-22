import json, math, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, '.')
from measure_projection import INPUTS, OPEN_ENVS, calibrate, centre_of, footprint, project

ROOT = Path('../..').resolve()
root = ROOT/'outputs/pilot-real-20260921/videos'
hue_err, sat_src, sat_got, val_src, val_got = [], [], [], [], []
n_ok = 0
for rj in sorted(root.glob('*/00000/render.json')):
    r = json.loads(rj.read_text())
    if r.get('schema') != 'pilot-real/v2': continue
    f = rj.parent/'first.png'
    if not f.exists(): continue
    img = cv2.imread(str(f)); P = json.loads((INPUTS/r['family']/r['sample']/'input.json').read_text())
    if img is None: continue
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(float)
    h_img, w_img = img.shape[:2]
    s,(cx,cy) = calibrate(P, r['environment'] in OPEN_ENVS)
    heights = r.get('object_heights', {})
    for i,o in enumerate(P.get('objects', [])):
        rgb = o.get('rgb')
        if not rgb: continue
        # only chromatic source colours: hue is undefined for near-grey
        src = cv2.cvtColor(np.uint8([[rgb[::-1]]]), cv2.COLOR_BGR2HSV)[0,0].astype(float)
        if src[1] < 40: continue
        p = centre_of(o); wx, wy = (p[0]-cx)*s, -(p[1]-cy)*s
        hgt = float(heights.get(str(o.get('id', i)), heights.get(str(i), 0.0)))
        u,v = project(np.array([wx,wy,hgt/2]), r['camera'], w_img, h_img)
        if math.isnan(u) or not (0<=u<w_img and 0<=v<h_img): continue
        edge = project(np.array([wx+footprint(o,s)[0]/2, wy, hgt/2]), r['camera'], w_img, h_img)
        rad = max(abs(edge[0]-u)*0.5, 3)
        y0,y1 = max(int(v-rad),0), min(int(v+rad)+1, h_img)
        x0,x1 = max(int(u-rad),0), min(int(u+rad)+1, w_img)
        if x1<=x0 or y1<=y0: continue
        patch = hsv[y0:y1, x0:x1].reshape(-1,3)
        patch = patch[patch[:,1] > 30]           # ignore unsaturated pixels
        if len(patch) < 8: 
            sat_got.append(0.0); sat_src.append(src[1]); continue
        got_h = np.median(patch[:,0]); d = abs(got_h-src[0]); d = min(d, 180-d)  # OpenCV hue is 0..179
        hue_err.append(d*2)                       # report in degrees
        sat_src.append(src[1]); sat_got.append(np.median(patch[:,1]))
        val_src.append(src[2]); val_got.append(np.median(patch[:,2]))
        n_ok += 1
h = np.array(hue_err)
print(f'chromatic elements measured: {n_ok}')
if n_ok:
    print(f'  hue error:      median {np.median(h):.0f}deg   within 20deg: {(h<=20).mean():.0%}   within 40deg: {(h<=40).mean():.0%}')
    print(f'  saturation:     source median {np.median(sat_src):.0f}/255 -> rendered {np.median(sat_got):.0f}/255')
    print(f'  value:          source median {np.median(val_src):.0f}/255 -> rendered {np.median(val_got):.0f}/255')
