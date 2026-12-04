"""Deterministic photo composition for the user-requested per-action repair method."""
import json
from pathlib import Path
import cv2
import numpy as np
from run_stepwise_repairs import ROOT,ACTOR,preview,save,digest

def im(d,name):
    a=cv2.imread(str(d/'design'/name));assert a is not None,name;return a

def soft(mask,k=3):return cv2.GaussianBlur(mask.astype(np.float32),(k,k),0)
def blend(base,layer,alpha):
    a=alpha[...,None] if alpha.ndim==2 else alpha
    return np.clip(base.astype(float)*(1-a)+layer.astype(float)*a,0,255).astype(np.uint8)
def shift(a,dx,dy):return cv2.warpAffine(a,np.float32([[1,0,dx],[0,1,dy]]),(1280,720))
def region(box):
    m=np.zeros((720,1280),np.float32);x0,y0,x1,y1=box;m[y0:y1,x0:x1]=1;return m

def shadow(base,mask):
    s=cv2.GaussianBlur(shift(mask,3,4).astype(np.float32),(13,13),0)*.24
    return np.clip(base.astype(np.float32)*(1-s[...,None]),0,255).astype(np.uint8)
def largest(mask):
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8)
    return (labels==(1+np.argmax(stats[1:,cv2.CC_STAT_AREA]))).astype(np.float32) if n>1 else mask

def ring_extract(src,box,size,center):
    hsv=cv2.cvtColor(src,cv2.COLOR_BGR2HSV);h,s,v=cv2.split(hsv)
    m=(((h<8)|(h>170))&(s>85)&(v>65)&(region(box)>0)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));m=largest(m)
    ys,xs=np.where(m>0);x0,x1,y0,y1=xs.min()-1,xs.max()+2,ys.min()-1,ys.max()+2
    crop=src[y0:y1,x0:x1];mask=m[y0:y1,x0:x1];w,h=size if isinstance(size,tuple) else (size,size)
    layer=np.zeros_like(src);alpha=np.zeros(src.shape[:2],np.float32);xx,yy=int(center[0]-w/2),int(center[1]-h/2)
    layer[yy:yy+h,xx:xx+w]=cv2.resize(crop,(w,h));alpha[yy:yy+h,xx:xx+w]=cv2.resize(mask,(w,h));return layer,soft(alpha)

def write(d,frames,steps,names=None,extra=None):
    names=names or [f'k{i:02}.png' for i in range(len(frames))]
    for name,f in zip(names,frames):cv2.imwrite(str(d/'design'/name),f)
    spec={'frames':names,'actor':ACTOR,'steps':steps,'join_fade_s':.125,'preserve_theme':True,
        'composition':'Each anchor derives from the approved first photograph; unchanged scene pixels remain fixed. No temporal object scaling.'}
    if extra:spec.update(extra)
    save(d/'design/steps.json',spec);preview(d,spec)
    save(d/'design/composition-record.json',{'frame_sha256':{n:digest(d/'design'/n) for n in names},'first_source_sha256':digest(d/'design/natural_first.png'),'adjacent_changed_pixels':[int((np.max(np.abs(a.astype(int)-b.astype(int)),axis=2)>3).sum()) for a,b in zip(frames,frames[1:])]})

def step(prompt,seconds=4):return {'prompt':prompt,'seconds':seconds}

def compose_simple():
    # O37: only one dome changes per interval. All other scene pixels are immutable.
    d=ROOT/'O-37/00002';base=im(d,'natural_first.png');centers=[204,379,556,735,911,1088]
    frames=[base.copy()];canvas=base.copy()
    for target,donor in [(1,2),(5,4),(0,1)]:
        mask=np.zeros((720,1280),np.uint8);cv2.ellipse(mask,(centers[target],361),(65,63),0,0,360,1,-1)
        patch=shift(base,centers[target]-centers[donor],0);canvas=blend(canvas,patch,soft(mask,5));frames.append(canvas.copy())
    prompts=[]
    for ordinal,state,fixed in [('second','OFF','Only lamp6 stays on; lamps1,2,3,4,5 are off.'),('sixth','OFF','All six lamps are now off.'),('first','ON','Only lamp1 is on; lamps2 through6 stay off.')]:
        prompts.append(step(f'A static overhead photograph of the theatrical technician’s detailed wooden workbench and six fixed push-activated puck lights. One action only in this four-second shot. [0–0.4s] Empty frame, unchanged start. [0.4–2.7s] The hand enters from the top, presses only the {ordinal} puck from the LEFT, turning it {state} at the instant of physical fingertip contact, then releases. [2.7–4s] The hand leaves completely and the exact ending is held. {fixed} No other lamp changes brightness at any moment. Every puck and the rail stay fixed.'))
    write(d,frames,prompts)
    # O34: cumulative real-looking ink with all tools and numbered stickers fixed in anchors.
    d=ROOT/'O-34/00002';base=im(d,'natural_first.png');points=[(557,350),(790,414),(716,472),(520,615),(775,591)];frames=[base.copy()];canvas=base.copy();steps=[]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        mask=np.zeros((720,1280),np.uint8);cv2.line(mask,a,b,255,3,cv2.LINE_AA)
        # Transparent dark red ink: black number glyphs stay legible, unlike opaque overlays.
        alpha=mask.astype(np.float32)/255*.82;alpha[np.min(base,axis=2)<45]*=.12
        ink=np.empty_like(base);ink[:]=(35,40,170);canvas=blend(canvas,ink,alpha);frames.append(canvas.copy())
        steps.append(step(f'Static overhead photographic drafting desk. Draw ONLY the next numbered connection, {i+1} to {i+2}, in this five-second continuous shot. [0–1s] The empty right hand enters from the lower edge and PICKS UP the one existing red fineliner resting vertically to the right of the paper; that resting pen must leave its original spot while held. [1–3.5s] Put the nib at dot{i+1}, then draw one straight, thin dark red ink stroke directly to dot{i+2}, with continuous nib-on-paper contact. The line grows only at the moving nib, in that direction. Existing lines remain identical. No later edge appears. [3.5–5s] Return this same pen to its original right-side resting position and withdraw. The clear ruler, five numbered blue stickers, lamp, mugs, paper and background stay fixed. Final lines connect only the already completed consecutive pairs. No second pen.',5))
    write(d,frames,steps)
    # Real hoops cut out of previous photographs; reuse only ring pixels, not their scenes.
    for item,box,size,center,description in [
        ('G-134/00000',[238,377,512,655],242,(345,508),'the small square navy ceramic ramekin at the LOWER LEFT, which continues the big–small–big pattern; the other five dishes must remain unmarked'),
        ('G-219/00000',[402,80,637,316],200,(515,188),'the GREEN SQUARE coaster at the UPPER LEFT: it is the leftmost of the two square coasters; the triangular brown coaster, small cyan square coaster and pale circular coaster stay unmarked')]:
        d=ROOT/item;base=im(d,'natural_first.png')
        # The G134 donor included red flour/background pixels. Use the clean
        # photographed G219 hoop for both targets, with each target's own size.
        donor=ROOT/'G-219/00000'
        layer,alpha=ring_extract(im(donor,'previous_last.png'),[402,80,637,316],size,center)
        final=blend(shadow(base,alpha),layer,alpha)
        prompt=f'A fixed overhead natural photograph in the existing richly detailed {"baking workspace" if item.startswith("G-134") else "coffee-preparation workspace"}. Exactly one supported placement. [0–0.7s] The hand enters from the bottom-left already visibly pinching the real red hoop shown in the ending image. [0.7–2.9s] Carry the hoop at a low height above the table and lower it flat around {description}. Maintain the hoop’s rigid size and shape, with enough inner clearance around the target. Do not touch, push, relocate or resize any task object. [2.9–4s] Release the hoop only after it rests on the tabletop, then withdraw the empty hand. All original objects, shadows, materials and background stay fixed. The same hoop remains visible throughout its carry; nothing appears magically.'
        write(d,[base,final],[step(prompt)])

if __name__=='__main__':compose_simple()
