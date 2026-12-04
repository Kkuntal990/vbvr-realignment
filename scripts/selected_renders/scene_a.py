"""Functional natural-domain assets for selected family A. Imported only inside Blender."""
import math,json,copy
import numpy as np
FAMILIES=set('G-21 G-25 G-29 G-31 G-39 G-41 G-43 G-45 G-51 G-131 G-134 G-138 G-158 G-194 G-24 G-47 G-54 G-135 G-136 G-140 G-147 G-160 G-161 G-167'.split())
B=M=P=None

def xy(p,z=0):return ((p[0]-512)*.01,(512-p[1])*.01,z)
def mat(n,c,rough=.48,metal=0,noise=0,emission=0):return B.mat('a '+n,c,rough,metal,noise=noise,emission=emission)
def box(n,p,s,m,parent=None,bevel=.018):return B.box(n,p,s,m,parent,bevel)
def tube(n,pts,m,r=.015,parent=None):return B.tube(n,pts,r,m,parent)
def loop(n,pts,z,m,r=.015,parent=None):return tube(n,[(x,y,z) for x,y in pts+[pts[0]]],m,r,parent)
def poly(n,pts,z,h,m,parent=None):
 N=len(pts);verts=[(x,y,z+v) for v in [0,h] for x,y in pts];faces=[tuple(reversed(range(N))),tuple(range(N,2*N))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)];return B.mesh(n,verts,faces,m,parent)
def open_lathe(n,profile,material,center=(0,0,0)):
 # The shared convenience lathe caps its first/last rings, which would seal a bore.
 N=64;verts=[(center[0]+r*math.cos(math.tau*j/N),center[1]+r*math.sin(math.tau*j/N),center[2]+z) for z,r in profile for j in range(N)];faces=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(len(profile)-1) for j in range(N)];return B.mesh(n,verts,faces,material)
def ring(n,p,r,thick,m,parent=None):return B.torus(n,p,r,thick,m,parent)
def screw(p,parent=None,r=.022):
 B.cyl('captive screw',p,r,.012,M['steel'],parent,vertices=12);box('screw slot',(p[0],p[1],p[2]+.008),(r*1.2,.006,.003),M['rubber'],parent,0)
def animate(root,path,angles=None,z=0):
 for i,pt in enumerate(path,1):
  root.location=xy(pt,z);root.keyframe_insert('location',frame=i)
  if angles is not None:root.rotation_euler.z=-angles[i-1];root.keyframe_insert('rotation_euler',frame=i)
 if root.animation_data:
  for fc in root.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='LINEAR'
def visibility(o,on):
 for i,v in enumerate(on,1):o.hide_render=not v;o.keyframe_insert('hide_render',frame=i)
def label(n,text,p,size=.16,material=None,parent=None):return B.text(n,text,p,size,material or M['rubber'],parent)
def plane_outline(o,expand=1):
 c=np.array(o['center']);return [tuple((np.array(x)-c)*np.array([.01,-.01])*expand) for x in o['polygon']]
def bboxoutline(w,h):return [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
def dashloop(n,pts,z,material,parent=None):
 for a,c in zip(pts,pts[1:]+pts[:1]):
  a=np.array(a);v=np.array(c)-a;N=max(2,math.ceil(np.linalg.norm(v)/.16))
  for j in range(N):
   p=a+v*j/N;q=a+v*min(1,(j+.55)/N);tube(n,[(p[0],p[1],z),(q[0],q[1],z)],material,.009,parent)
def board(title,theme='workshop'):
 wood=M['wood'];floor=M['floor'];cream=M['cream'];rubber=M['rubber']
 top=wood if theme in ['bakery','textile','watch','packaging'] else mat('porcelain inspection top',(205,215,214),.58,noise=.025) if theme in ['plumbing','climbing'] else floor
 box(title+' work surface',(0,0,-.15),(13.1,13.1,.3),top,bevel=.035)
 for x in [-6.25,6.25]:box('rolled edge rail',(x,0,.01),(.11,12.6,.10),M['steel'])
 for y in [-6.25,6.25]:box('rolled edge rail',(0,y,.01),(12.6,.11,.10),M['steel'])
 label('workstation identifier',title,(0,5.86,.03),.21)
 # Equipment is functional and never occupies source centers.
 if theme=='bakery':
  root=B.root('cooling rack',(-4.8,-5.75,.06))
  for x in np.linspace(-.7,.7,8):tube('cooling rack wire',[(x,-.3,.06),(x,.3,.06)],M['steel'],.012,root)
  for y in [-.3,.3]:tube('cooling rack rim',[(-.75,y,.06),(.75,y,.06)],M['steel'],.022,root)
  B.cyl('rolling pin barrel',(4.5,-5.75,.16),.12,1.2,wood,axis='X')
  for x in [3.72,5.28]:B.cyl('rolling pin handle',(x,-5.75,.16),.055,.32,wood,axis='X')
  box('folded parchment',(4.6,5.45,.025),(1.2,.56,.02),cream)
 elif theme=='textile':
  for i in range(5):
   c=mat('thread '+str(i),[(180,48,62),(233,211,154),(74,141,154),(113,89,154),(182,161,133)][i],.75,noise=.15)
   B.cyl('wound thread spool',(-4.8+i*.38,-5.7,.18),.13,.30,c)
   for z in [.03,.34]:B.cyl('spool end flange',(-4.8+i*.38,-5.7,z),.155,.025,wood)
  for x in [4.8,5.1]:ring('tailor shear grip',(x,-5.63,.06),.17,.032,M['steel'])
  tube('tailor shear blade',[(4.8,-5.48,.06),(5.42,-4.95,.06)],M['steel'],.035)
 elif theme=='watch':
  brass=mat('watch brass',(174,134,63),.3,.76)
  ring('bench loupe rim',(-5.1,-5.65,.19),.26,.075,rubber);B.cyl('loupe optical glass',(-5.1,-5.65,.13),.25,.025,M['glass'])
  for i in range(3):tube('fine tweezer tine',[(4.7+i*.08,-5.9,.09),(5.0+i*.02,-5.17,.09)],brass,.015)
  box('folded watch strap',(4.7,5.45,.045),(.4,1.0,.06),rubber)
 elif theme=='plumbing':
  B.cyl('PTFE seal tape spool',(-5,-5.7,.14),.25,.19,cream);ring('tape core',(-5,-5.7,.25),.105,.035,rubber)
  box('pipe cutter frame',(4.7,-5.7,.1),(.55,.55,.18),M['steel']);B.cyl('pipe cutter screw',(5.1,-5.7,.12),.045,.48,M['steel'],axis='X');ring('pipe cutter knob',(5.36,-5.7,.12),.11,.03,rubber,axis='X') if False else None
 elif theme=='climbing':
  for j in range(9):screw((-5.2+j*.16,-5.75,.065),r=.03)
  tube('torque wrench shaft',[(4.2,-5.7,.07),(5.45,-5.7,.07)],M['steel'],.035);box('torque wrench grip',(4.2,-5.7,.07),(.5,.14,.12),rubber)
 elif theme=='packaging':
  for k in range(5):box('flat shipping blank',(-4.8,-5.6,.022+k*.018),(1.5,.65,.016),mat('kraft stock',(177,130,78),.82,noise=.2))
  ring('packing tape roll',(4.8,-5.65,.15),.22,.08,cream)
 else:
  for j in range(6):screw((-5.2+j*.18,-5.75,.045))
  tube('screwdriver shaft',[(4.5,-5.65,.08),(5.4,-5.65,.08)],M['steel'],.03);box('driver rubber grip',(4.5,-5.65,.08),(.48,.16,.15),rubber)

def annotations(z=.62,override=None,alpha=None):
 frames=P.get('annotation',[])
 if not frames or not frames[-1]:return
 pigment=override or mat('answer border',(244,23,20),emission=.3)
 if alpha is not None:
  nodes=pigment.node_tree.nodes;links=pigment.node_tree.links;mix=nodes.new('ShaderNodeMixShader');transparent=nodes.new('ShaderNodeBsdfTransparent');links.new(transparent.outputs[0],mix.inputs[1]);links.new(nodes.get('Principled BSDF').outputs[0],mix.inputs[2]);links.new(mix.outputs[0],nodes.get('Material Output').inputs['Surface'])
  for k,a in enumerate(alpha,1):mix.inputs[0].default_value=a;mix.inputs[0].keyframe_insert('default_value',frame=k)
 # Each connected final outline is a geometrical tube; answer onset is independently recovered per region.
 for j,contour in enumerate(frames[-1]):
  arr=np.array(contour);xmin,ymin=arr.min(0);xmax,ymax=arr.max(0)
  if xmax-xmin<3 or ymax-ymin<3:continue
  pts=[xy(v,z) for v in contour];cu=tube('source result contour '+str(j),pts+[pts[0]],pigment,.018)
  presence=[]
  for fr in frames:
   count=0
   for c in fr:
    a=np.array(c);center=a.mean(0)
    if xmin-8<=center[0]<=xmax+8 and ymin-8<=center[1]<=ymax+8:count+=len(c)
   presence.append(count>0)
  visibility(cu,[a>0 for a in alpha] if alpha is not None else presence)

def ceramic(o,idx):
 root=B.root('fired ceramic vessel '+str(idx),xy(o['center']));w,h=o['bbox'][2]*.01,o['bbox'][3]*.01;r=min(w,h)*.43;paint=mat('glaze '+str(idx),o['rgb'],.22,noise=.045)
 if o['shape']=='square':
  box('ceramic storage canister',(0,0,.24),(w*.86,h*.86,.45),paint,root,.075);box('fitted ceramic lid',(0,0,.49),(w*.90,h*.9,.06),paint,root,.055);B.sphere('lid knob',(0,0,.56),r*.16,paint,root)
 else:
  B.lathe('hollow fired vessel',[(.02,r*.66),(.05,r*.84),(.12,r),(.45,r*.87),(.5,r*.9),(.51,r*.78),(.43,r*.75),(.09,r*.75),(.08,0)],paint,root)
  ring('glazed rim',(0,0,.5),r*.84,.025,paint,root)
  if o['shape']=='triangle':
   sp=[(-r*.25,r*.74),(r*.25,r*.74),(0,r*1.08)];poly('functional pouring spout',sp,.39,.065,paint,root)
  ring('ceramic handle',(r*.88,0,.27),r*.33,.05,paint,root)
 return root

def kiln():
 board('KILN INSPECTION / TRAVELING SAFETY SHIELD','workshop')
 clay=mat('refractory clay',(177,143,100),.87,noise=.65)
 for i in range(12):box('refractory shelf brick',(-5.55+i*1.0,0,-.01),(.97,2.15,.17),clay)
 for i,o in enumerate(P['objects']):ceramic(o,i)
 s=P['shield'];w,h=s['bbox'][2]*.01,s['bbox'][3]*.01;root=B.root('traveling opaque heat shield');dark=mat('heat resistant shield',(55,62,64),.65,.35,noise=.12)
 box('solid shield',(0,0,1.08),(w,h,.12),dark,root)
 for x in [-w/2,w/2]:box('shield guide carriage',(x,0,1.14),(.08,h,.11),M['steel'],root)
 for x in [-w/2-.12,w/2+.12]:box('vertical guide rail',(x,0,.98),(.10,13,.18),M['steel'])
 for x in [-w*.4,w*.4]:
  for y in [-h*.4,h*.4]:screw((x,y,1.16),root)
 box('lower shield receiving channel',(0,-5.9,1.32),(w+.3,1.56,.24),dark)
 animate(root,s['path'])
 # Once the source shield has completely left its aperture, it is inside the
 # receiver. Do not reveal its off-source continuation in our extra context margin.
 show=[pt[1]-s['bbox'][3]/2<1024 for pt in s['path']]
 for child in root.children:visibility(child,show)
 return {'occlusion':'Real solid shield at z1.08 passes in front of fixed vessels; source count and vertical center trajectory retained. Fully departed shield is hidden inside its lower receiver rather than exposed in the added context margin.'}

def tool(o,idx,mechanic=False):
 root=B.root('functional tool '+str(idx));w,h=o['bbox'][2]*.01,o['bbox'][3]*.01;s=max(w,h);paint=mat('tool enamel '+str(idx),o['rgb'],.38);rub=M['rubber'];steel=M['steel']
 if mechanic:
  # Elongated service tools replace source silhouettes; targets are generated from these exact new outlines.
  s=max(.55,s);w=s*.30;h=s;outline=[(-w*.45,-h*.5),(w*.45,-h*.5),(w*.32,h*.15),(w*.72,h*.35),(w*.58,h*.5),(-w*.58,h*.5),(-w*.72,h*.35),(-w*.32,h*.15)]
  poly('forged service tool',outline,.05,.07,steel,root);box('rubber tool handle',(0,-h*.23,.10),(w*.85,h*.48,.055),paint,root)
  if idx%2:
   box('adjustable wrench jaw',(0,h*.34,.15),(w*.78,h*.17,.08),steel,root);box('open wrench jaw',(0,h*.4,.20),(w*.38,h*.12,.03),rub,root);B.cyl('worm adjuster',(0,h*.22,.15),w*.13,w*.85,steel,root,axis='X')
  else:
   B.cyl('ratchet gear head',(0,h*.34,.14),w*.47,.11,steel,root);B.cyl('square socket driver',(0,h*.34,.22),w*.18,.05,rub,root,vertices=4)
 else:
  outline=plane_outline(o)
  if o['shape']=='triangle':
   poly('hardened scraper blade',outline,.05,.035,steel,root);box('scraper grip',(0,-h*.13,.13),(max(.12,w*.46),max(.14,h*.34),.15),paint,root,.035);screw((0,-h*.13,.217),root)
  elif o['shape']=='circle':
   B.cyl('socket cassette body',(0,0,.16),min(w,h)*.47,.25,paint,root);ring('cassette rubber edge',(0,0,.28),min(w,h)*.43,.03,rub,root)
   for a in np.linspace(0,math.tau,7)[:-1]:B.cyl('hex socket tool',(w*.23*math.cos(a),h*.23*math.sin(a),.33),min(w,h)*.095,.12,steel,root,vertices=6)
  else:
   poly('rugged meter body',outline,.035,.23,paint,root);box('meter display',(0,h*.12,.277),(w*.53,h*.31,.025),rub,root);label('meter scale','0.00',(0,h*.12,.294),min(w,h)*.10,M['cream'],root)
   for a in [-.2,0,.2]:B.cyl('meter control',(a*w,-h*.2,.29),min(w,h)*.065,.045,rub,root)
   for a in [-.3,.3]:screw((a*w,-h*.36,.285),root,r=min(w,h)*.025)
 return root,outline

def tools_scene():
 mechanic=P['family']=='G-24';board('FIELD SERVICE / TOOL REGISTRATION' if not mechanic else 'MECHANIC TOOL-SHADOW ORGANIZER','workshop')
 targetpoints=[]
 for i,o in enumerate(P['objects']):
  root,outline=tool(o,i,mechanic);angle=o['angles'] if not mechanic else [0]*P['frames'];animate(root,o['path'],angle)
  a=-angle[-1];R=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]]);target=np.array(xy(o['path'][-1])[:2]);pts=[tuple(R@np.array(v)+target) for v in outline];dashloop('fixed matching tool silhouette',pts,.065,M['cream'])
  targetpoints.extend(pts)
 # The flush transfer tray contains every complete final tool, including rotated corners.
 targets=np.array(targetpoints);lo=targets.min(0)-.32;hi=targets.max(0)+.32;cx,cy=(lo+hi)/2;ww,hh=hi-lo
 box('open tool organizer backing',(cx,cy,-.014),(ww,hh,.065),mat('dark felt liner',(59,67,69),.92,noise=.4))
 for x in [lo[0],hi[0]]:box('flush drawer frame',(x,cy,.012),(.06,hh+.06,.055),M['steel'])
 for y in [lo[1],hi[1]]:box('flush drawer end',(cx,y,.012),(ww,.06,.055),M['steel'])
 for x in [cx-ww*.3,cx+ww*.3]:
  box('case latch mounting',(x,lo[1]-.18,.06),(.34,.26,.10),M['steel']);box('case latch clasp',(x,lo[1]-.20,.125),(.14,.24,.045),M['rubber'])
 tube('service case carrying handle',[(cx-.5,hi[1]+.14,.06),(cx-.5,hi[1]+.42,.06),(cx+.5,hi[1]+.42,.06),(cx+.5,hi[1]+.14,.06)],M['rubber'],.07)
 for j in range(4):ring('coiled test lead',(-4.9+j*.10,4.95,.05),.23,.022,M['rubber'])
 box('automatic loading controller',(-4.7,-4.9,.10),(1.25,.55,.19),M['steel']);box('loader status display',(-4.93,-4.9,.208),(.40,.25,.02),M['rubber']);B.cyl('cycle control',(-4.35,-4.9,.23),.09,.06,mat('controller green',(32,149,69)))
 return {'mapping':'Source objects replaced by functioning service tools; each fixed dashed destination is generated from its new tool silhouette at the source final center/orientation.','motion':'Recovered per-frame centers and relative rotations; no new target positions. The flush tray permits horizontal transfer. Under-deck automated handling is implied; its hidden mechanism is not simulated.'}

def watch_scene():
 board('WATCHMAKER / COMPONENT INSPECTION','watch');brass=mat('movement brass',(167,130,62),.27,.82)
 for i,o in enumerate(sorted(P['objects'],key=lambda o:o['center'][0])):
  c=xy(o['center']);r=max(.23,min(o['bbox'][2:])*.005*.92);paint=mat('watch finish '+str(i),o['rgb'],.35,.25)
  if i==0:
   B.cyl('movement baseplate',(c[0],c[1],.12),r,.18,paint);ring('movement retaining ring',(c[0],c[1],.225),r*.88,.025,M['steel'])
   for dx,dy,k in [(-.3,.25,.29),(.3,.22,.25),(0,-.3,.28)]:
    rr=r*k;x,y=c[0]+r*dx,c[1]+r*dy;B.cyl('watch train wheel',(x,y,.23),rr,.035,brass);ring('gear rim',(x,y,.255),rr,.01,M['steel']);screw((x,y,.267),r=.013)
    for a in np.linspace(0,math.tau,12)[:-1]:box('gear tooth',(x+rr*math.cos(a),y+rr*math.sin(a),.25),(.018,.018,.025),brass)
   box('balance bridge',(c[0],c[1]-.15*r,.285),(r*.78,.055,.035),M['steel'])
  else:
   w,h=o['bbox'][2]*.01,o['bbox'][3]*.01;box('square watch case',(c[0],c[1],.12),(w*.88,h*.88,.2),paint,bevel=.055);box('watchcase dial seat',(c[0],c[1],.231),(w*.67,h*.67,.026),M['rubber'],bevel=.035)
   for x in [-w*.27,w*.27]:
    for y in [-h*.50,h*.50]:box('strap lug',(c[0]+x,c[1]+y,.13),(w*.16,h*.14,.13),M['steel'])
   B.cyl('winding crown',(c[0]+w*.51,c[1],.13),.05,.12,M['steel'],axis='X')
 for bi,item in enumerate(P['attention_boxes']):
  x,y,w,h=item['bbox'];c=xy([x+w/2,y+h/2]);paint=mat('green attention '+str(bi),(22,146,43),emission=.45)
  nodes=paint.node_tree.nodes;links=paint.node_tree.links;out=nodes.get('Material Output');bs=nodes.get('Principled BSDF');mix=nodes.new('ShaderNodeMixShader');transparent=nodes.new('ShaderNodeBsdfTransparent');links.new(transparent.outputs[0],mix.inputs[1]);links.new(bs.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],out.inputs['Surface'])
  obj=loop('fixed camera attention box '+str(bi),[(c[0]+xx,c[1]+yy) for xx,yy in bboxoutline(w*.01,h*.01)],.40,paint,.021)
  for k,alpha in enumerate(item['alpha'],1):mix.inputs[0].default_value=alpha;mix.inputs[0].keyframe_insert('default_value',frame=k)

 return {'attention':'Two fixed camera attention boxes crossfade exactly as the native reference; real components stay fixed. Source direction preserved separately for every sample.'}

def bakeware(o,idx,cutter=False):
 root=B.root('functional bakeware '+str(idx),xy(o['center']));paint=mat('bakeware enamel '+str(idx),o['rgb'],.38,.2);outline=plane_outline(o);w,h=o['bbox'][2]*.01,o['bbox'][3]*.01
 if o['shape']=='circle':outline=[(min(w,h)*.47*math.cos(a),min(w,h)*.47*math.sin(a)) for a in np.linspace(0,math.tau,48)[:-1]]
 height=max(.045,min(.28,min(w,h)*.23))
 if not cutter:poly('removable tin base',[(x*.94,y*.94) for x,y in outline],.045,.025,paint,root)
 for a,c in zip(outline,outline[1:]+outline[:1]):
  # True open sidewalls, not opaque polygon slabs.
  B.mesh('folded bakeware sidewall',[(a[0],a[1],.05),(c[0],c[1],.05),(c[0],c[1],height),(a[0],a[1],height)],[(0,1,2,3)],paint,root)
 loop('rolled bakeware lip',outline,height,paint if cutter else M['steel'],max(.014,min(w,h)*.025),root)
 if min(w,h)>.5:
  for x in [-w*.20,w*.20]:screw((x,-h*.19,.08),root,r=.013)
 return root

def sequence_scene():
 fid=P['family'];theme='packaging' if fid=='G-135' else 'bakery';board('PACKING / SIZE SEQUENCE' if fid=='G-135' else 'BAKEWARE / SIZE COMPARISON',theme)
 if theme=='bakery':box('pale silicone pastry mat',(0,0,.012),(10.9,10.9,.022),mat('pastry mat',(223,218,202),.86,noise=.025),bevel=.035)
 for i,o in enumerate(P['objects']):
  if fid=='G-135':
   c=xy(o['center']);w,h=o['bbox'][2]*.01,o['bbox'][3]*.01;paint=mat('blue carton sleeve '+str(i),o['rgb'],.76,noise=.12)
   if o['shape']=='circle':
    B.cyl('round mailing container',(c[0],c[1],max(.035,w*.2)),w*.47,max(.055,w*.35),paint);ring('mailing can lid',(c[0],c[1],max(.065,w*.38)),w*.44,.01,M['cream'])
   else:
    pts=[xy(v)[:2] for v in o['polygon']];poly('folded parcel box',pts,.025,max(.045,w*.3),paint);tube('sealed carton seam',[(c[0],c[1]-h*.35,.03+w*.3),(c[0],c[1]+h*.35,.03+w*.3)],M['cream'],max(.006,w*.03))
    if w>.25:box('blank shipping label',(c[0],c[1],.036+w*.3),(w*.45,h*.23,.003),M['cream'],bevel=.002)
  else:bakeware(o,i,cutter=fid=='G-134')
 annotations(.63);return {'size_fidelity':'Native centers, class and all relative size ratios retained. Sequence objects are uniformly enlarged 2.0 times about their own fixed centers for readable product details; associated answer contours receive the same transform. G-161 retains original absolute sizes. No literal resizing animation.'}

def yarn_scene():
 board('LOOM PREPARATION / COLOR ORDER','textile')
 for i,o in enumerate(P['objects']):
  c=xy(o['center']);w=o['bbox'][2]*.01;root=B.root('yarn bobbin '+str(i),c);paint=mat('dyed yarn '+str(i),o['rgb'],.8,noise=.35)
  box('bobbin cradle',(c[0],c[1],.025),(w*.95,w*.95,.05),M['wood'])
  B.cyl('wooden spool core',(0,0,.21),w*.18,.4,M['wood'],root)
  B.cyl('wound yarn',(0,0,.21),w*.39,.30,paint,root)
  B.cyl('lower bobbin flange',(0,0,.045),w*.44,.045,M['wood'],root)
  # An open upper flange exposes the actual dyed winding to the fixed overhead camera.
  ring('open upper bobbin flange',(0,0,.38),w*.43,max(.01,w*.018),M['wood'],root)
  for a in [0,math.tau/3,math.tau*2/3]:tube('upper flange spoke',[(w*.18*math.cos(a),w*.18*math.sin(a),.38),(w*.43*math.cos(a),w*.43*math.sin(a),.38)],M['wood'],max(.008,w*.012),root)
  for z in np.linspace(.08,.34,13):ring('visible yarn winding',(0,0,float(z)),w*.39,.008,paint,root)
  if o['birth']:
   for child in root.children:visibility(child,[k>=o['birth'] for k in range(P['frames'])])
 return {'answer_reveal':'Finished answer bobbin appears at the exact source reveal frame on its empty cradle; no earlier color leakage.'}

def holds_scene():
 board('CLIMBING HOLD BATCH / COLOR AUDIT','climbing')
 for i,o in enumerate(P['objects']):
  root=B.root('resin climbing hold '+str(i),xy(o['center']));pts=plane_outline(o);paint=mat('resin grip '+str(i),o['rgb'],.77,noise=.5);w,h=o['bbox'][2]*.01,o['bbox'][3]*.01
  # Sculpted domed top and perimeter shoulder create a grip rather than a colored slab.
  n=len(pts);verts=[(x,y,.035) for x,y in pts]+[(x*.83,y*.83,.17+min(w,h)*.12) for x,y in pts]+[(0,0,.21+min(w,h)*.17)];faces=[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]+[(j+n,(j+1)%n+n,2*n) for j in range(n)];B.mesh('sculpted resin hold',verts,faces,paint,root)
  B.cyl('recessed hold bolt well',(0,0,.22+min(w,h)*.17),min(w,h)*.09,.025,M['rubber'],root);screw((0,0,.238+min(w,h)*.17),root,r=min(w,h)*.045)
  if min(w,h)>.7:
   for a in [-.18,0,.18]:B.sphere('finger grip scallop',(a*w,-h*.15,.20+min(w,h)*.14),min(w,h)*.075,paint,root,scale=(1,.75,.45))
 annotations(.95,mat('black selection',(8,10,12),emission=.1));return {'color_invariant':'Dominant source color retained for each true resin hold; bolt wells are neutral and outside color-count semantics.'}

def plumbing_scene():
 board('PIPE FITTINGS / THROUGH-BORE CHECK','plumbing')
 steel=mat('black phosphate fittings',(43,48,49),.38,.68)
 for i,o in enumerate(P['objects']):
  c=xy(o['center']);r=min(o['bbox'][2:])*.0047
  if o['hollow']:
   profile=[(.035,r),(.26,r),(.285,r*.91),(.285,r*.67),(.055,r*.67),(.035,r)]
   open_lathe('open threaded pipe collar',profile,steel,center=c)
   for z in np.linspace(.07,.24,5):ring('machined external thread',(c[0],c[1],float(z)),r*.997,.012,M['steel'])
  else:
   B.cyl('opaque solid pipe end cap',(c[0],c[1],.15),r,.25,steel);ring('cap machined shoulder',(c[0],c[1],.24),r*.91,.018,M['steel'])
 annotations(.35);return {'hollow_fidelity':'Every source hollow circle is an actual through-bore showing the pale support. Solid examples have opaque closed tops.'}

def embroidery_scene():
 board('EMBROIDERY / CONCENTRIC REGISTRATION','textile');fabric=mat('linen backing',(202,191,165),.92,noise=.65);box('stretched linen',(0,0,.005),(10.8,10.8,.04),fabric)
 for i,o in enumerate(P['objects']):
  root=B.root('embroider hoop '+str(i));r=o['radius']*.01;paint=mat('enamel hoop '+str(i),o['rgb'],.5,noise=.1);z=.16+i*.22
  for rr in [r-.02,r+.02]:ring('laminated hoop band',(0,0,z),rr,.035,paint,root)
  box('hoop clamp ear',(r,0,z),(.2,.20,.10),M['wood'],root);B.cyl('hoop tension screw',(r+.03,0,z+.07),.023,.3,M['steel'],root,axis='Y')
  # Open carriers avoid the dark refractive discs seen in the first GPU preview.
  # A narrow support fork holds each hoop outside its aperture at a separate height.
  for sign in [-1,1]:
   tube('registration fixture support fork',[(sign*r*.95,0,z-.09),(sign*(r+.18),0,z-.09),(sign*(r+.18),-r-.25,z-.09)],M['steel'],.018,root)
   box('hoop support clip',(sign*r*.97,0,z-.015),(.13,.10,.085),M['wood'],root)
  tube('open carrier crossmember',[(-r-.18,-r-.25,z-.09),(r+.18,-r-.25,z-.09)],M['steel'],.018,root)
  animate(root,o['path'])
 return {'support':'Two vertically separated open registration carriers support the hoops outside their apertures and avoid hoop collisions while retaining exact projected radii and concentric endpoint. Carrier translation is an instrumented alignment demonstration.'}

def cutlery_scene():
 board('RESTAURANT SERVICE / CUTLERY AUDIT','workshop');obs=P['objects'];kinds=[o['shape'] for o in obs];from collections import Counter
 rare=min(Counter(kinds),key=Counter(kinds).get);film=mat('blue protective cutlery film',(10,28,204),.24,.35)
 for i,o in enumerate(obs):
  c=xy(o['center']);h=1.35;w=h*.28;root=B.root('dessert fork' if o['shape']==rare else 'tablespoon',c)
  box('stamped cutlery handle',(0,-h*.22,.07),(w*.36,h*.55,.035),film,root,.028)
  if o['shape']==rare:
   box('fork shoulder',(0,h*.10,.065),(w*.90,h*.18,.035),film,root)
   for x in np.linspace(-w*.33,w*.33,4):box('fork tine',(x,h*.28,.068),(w*.11,h*.33,.025),film,root,.014)
  else:
   bowl=B.lathe('hollow pressed spoon bowl',[(.045,0),(.05,w*.25),(.095,w*.51),(.11,w*.50),(.069,w*.25),(.063,0)],film,root,center=(0,h*.21,0));bowl.scale=(1,1.45,1)
   lip=ring('spoon bowl rolled lip',(0,h*.21,.108),w*.50,.009,M['steel'],root);lip.scale=(1,1.45,1)
 annotations(.32);return {'object_mapping':'Uniform source class maps to equal-size tablespoons; the unique class maps to one matched-size dessert fork. Source unique identity and selection preserved.'}

def scales_scene():
 board('PARCEL DISPATCH / WEIGHT COMPARISON','packaging')
 for i,n in enumerate(P['numbers']):
  x,y,w,h=n['bbox'];c=xy([x+w/2,y+h/2]);size=max(.8,w*.011);root=B.root('parcel scale '+str(i),c)
  box('scale housing',(0,0,.1),(size, .48,.2),M['cream'],root,.045);box('readout recess',(0,0,.22),(size*.88,.32,.035),M['rubber'],root,.025);label('exact numerical reading',n['text'],(0,0,.248),.27,M['cream'],root)
  box('weighing platform',(0,.40,.13),(size*.87,.27,.07),M['steel'],root);box('sealed parcel',(0,.40,.27),(size*.72,.23,.22),mat('opaque kraft parcel',(154,117,80),.76,noise=.18),root);box('parcel tape',(0,.40,.381),(.07,.23,.004),M['cream'],root,0)
 annotations(.54);return {'numerical_fidelity':'Original values and association preserved on equally styled displays; sealed equal-size parcels provide no mass shortcut.'}

def baffle_scene():
 board('DUCT FABRICATION / MOUNTING EDGE','workshop');o=P['objects'][0];pts=[xy(v)[:2] for v in o['polygon']];poly('cut sheet-metal ventilation baffle',pts,.07,.055,M['steel']);loop('deburred baffle edge',pts,.133,M['rubber'],.010)
 c=np.mean(np.array(pts),axis=0)
 for i,v in enumerate(pts):
  p=np.array(v)*.75+c*.25;screw((p[0],p[1],.138),r=.025)
 # Contextual duct section, separate from the answer-bearing perimeter.
 box('folded duct exterior',(-5.1,4.85,.22),(1.4,.7,.4),M['steel']);box('duct dark opening',(-5.1,4.85,.43),(1.1,.46,.025),M['rubber'])
 annotations(.21);return {'longest_edge':'Baffle perimeter is recovered native polygon; longest-edge midpoint independently computed before applying source annotation.'}

def rover(root,paint,scale=1,lab=False):
 s=scale;box('low rover chassis',(0,0,.18*s),(.90*s,.94*s,.30*s),paint,root,.09*s);box('protective bumper',(0,0,.10*s),(1.0*s,1.04*s,.12*s),M['rubber'],root,.07*s)
 for x in [-.48,.48]:
  for y in [-.32,.32]:
   B.cyl('powered omni wheel',(x*s,y*s,.13*s),.13*s,.11*s,M['rubber'],root,axis='X');B.cyl('wheel hub',(x*1.12*s,y*s,.13*s),.075*s,.02*s,M['steel'],root,axis='X')
 box('instrument deck',(0,0,.36*s),(.77*s,.77*s,.09*s),M['cream'],root)
 if lab:
  B.cyl('sample carousel',(0,.13*s,.49*s),.27*s,.17*s,M['steel'],root)
  for a in np.linspace(0,math.tau,7)[:-1]:
   B.cyl('sealed sample vial',(.19*s*math.cos(a),.13*s+.19*s*math.sin(a),.63*s),.057*s,.21*s,M['cream'],root);B.cyl('vial cap',(.19*s*math.cos(a),.13*s+.19*s*math.sin(a),.75*s),.06*s,.045*s,paint,root)
  tube('folded sampling arm',[(0,-.2*s,.43*s),(.24*s,-.3*s,.7*s),(.1*s,-.38*s,.7*s)],M['steel'],.035*s,root)
 else:
  box('secure document drawer',(0,.12*s,.58*s),(.70*s,.58*s,.35*s),M['cream'],root,.045*s);box('drawer grip',(0,-.19*s,.63*s),(.3*s,.03*s,.05*s),M['rubber'],root)
 B.cyl('lidar mast',(0,.26*s,.85*s),.027*s,.45*s,M['steel'],root);B.cyl('navigation lidar',(0,.26*s,1.08*s),.1*s,.10*s,M['rubber'],root)

def garden():
 box('research garden ground',(0,0,-.16),(13.4,13.4,.30),M['soil'],bevel=0)
 for r in range(4):
  for c in range(4):
   x=(c+.5)*2.56-5.12;y=5.12-(r+.5)*2.56;paint=mat('garden paver',(191,194,179),.82,noise=.11)
   if (r,c)==(0,0):paint=mat('green home paver',(73,174,76),.6)
   if (r,c)==(3,3):paint=mat('red return paver',(240,66,52),.6)
   box('flush paved sampling cell',(x,y,-.012),(2.50,2.50,.065),paint)
   B.cyl('flush sample-port lid',(x,y-.20,.035),.49,.04,M['steel']);ring('port seal',(x,y-.20,.06),.46,.018,M['rubber']);label('sampling priority',P['costs'][r][c],(x,y+.22,.065),.43)
 for x in [-5.65,5.65]:
  for y in np.linspace(-4.6,4.6,7):
   box('raised bed timber',(x,y,.13),(.72,1.15,.27),M['wood']);box('bed compost',(x,y,.28),(.62,1.04,.03),M['soil'])
   for a in range(6):B.sphere('research crop leaf',(x+.18*math.cos(a),y+.23*math.sin(a),.41),.18,M['leaf'],scale=(1,.42,.3))
  tube('irrigation main',[(x-.35,-5.3,.10),(x-.35,5.3,.10)],M['rubber'],.028)
 root=B.root('environmental sample rover');rover(root,mat('yellow field rover',(238,211,14),.36),1,True);animate(root,P['objects'][0]['path'])
 label('research station plate','FIELD SAMPLING / PRIORITY ROUNDS',(0,5.65,.035),.24)
 return {'path_validation':P['checks'],'motion_adaptation':'Source framewise grid dwell/jump schedule retained as stop-motion demonstration. This is not asserted to be continuous robot locomotion.'}

def maze_scene():
 from maze_items_a import MAZE_ITEMS
 items=MAZE_ITEMS[P['family']+'/'+P['sample']]
 item_counts={kind:sum(o['kind']==kind for o in items) for kind in ['key','door']}
 assert item_counts==({'key':3,'door':3} if P['family']=='G-45' else {'key':2,'door':1})
 fid=P['family'];box('facility floor',(0,0,-.15),(13.3,13.3,.3),M['floor']);sz=10.24/13
 for cell in P['cells']:
  x=(cell['col']+.5)*sz-5.12;y=5.12-(cell['row']+.5)*sz
  if cell['blocked']:
   material=mat('archive plaster',(185,192,185),.72) if fid=='G-45' else M['steel'];box('corridor partition',(x,y,.29 if fid=='G-45' else .065),(sz+.006,sz+.006,.58 if fid=='G-45' else .13),material,bevel=.008)
   if fid=='G-47':
    # Real mesh storage cages contain boxed inventory; their footprint remains blocked.
    for dx in [-sz*.46,sz*.46]:
     for dy in [-sz*.46,sz*.46]:box('cage corner upright',(x+dx,y+dy,.36),(.035,.035,.58),M['steel'])
    box('stored inventory carton',(x,y,.31),(sz*.63,sz*.64,.35),M['wood']);box('inventory carton tape',(x,y,.491),(.055,sz*.62,.008),M['cream'])
    for d in [-.24,-.08,.08,.24]:
     tube('storage cage lid wire',[(x-sz*.46,y+d,.655),(x+sz*.46,y+d,.655)],M['steel'],.010)
     tube('storage cage cross wire',[(x+d,y-sz*.46,.655),(x+d,y+sz*.46,.655)],M['steel'],.010)
    for zz in [.22,.43,.65]:loop('storage cage perimeter',[(x-sz*.46,y-sz*.46),(x+sz*.46,y-sz*.46),(x+sz*.46,y+sz*.46),(x-sz*.46,y+sz*.46)],zz,M['steel'],.010)
   elif (cell['row']+cell['col'])%7==0:
    box('archive humidity sensor',(x,y,.612),(.18,.23,.055),M['cream']);box('sensor LCD',(x,y+.035,.643),(.105,.07,.004),M['rubber'])
  else:box('clear aisle tile',(x,y,.01),(sz-.01,sz-.01,.022),M['cream'],bevel=.002)
 root=B.root('archive credential courier' if fid=='G-45' else 'warehouse cage access robot');rover(root,mat('green service robot',(0,195,48),.4),.43);animate(root,P['objects'][0]['path'])
 acquired=[]
 for i,o in enumerate(items):
  c=xy(o['center']);paint=mat('credential '+str(i),o['rgb'],.38);w=max(.22,o['bbox'][2]*.01);h=max(.22,o['bbox'][3]*.01)
  if o['kind']=='door':
   box('flush access threshold',(c[0],c[1],.024),(w,h,.03),paint)
   loop('colored doorway frame',[(c[0]-w*.55,c[1]-h*.55),(c[0]+w*.55,c[1]-h*.55),(c[0]+w*.55,c[1]+h*.55),(c[0]-w*.55,c[1]+h*.55)],.12,paint,.033)
   for dx in [-w*.58,w*.58]:box('door post',(c[0]+dx,c[1],.20),(.045,h,.4),M['steel'])
   box('access reader housing',(c[0]+w*.57,c[1]+h*.19,.425),(.10,.13,.055),M['rubber']);box('reader indicator',(c[0]+w*.57,c[1]+h*.20,.456),(.045,.025,.004),paint)
  else:
   key=B.root('physical access card '+str(i),c);box('colored credential housing',(0,0,.10),(w*.80,h*.78,.075),paint,key,.025);box('card printed chip',(-w*.12,0,.145),(w*.25,h*.24,.004),M['steel'],key);ring('fob eye',(w*.19,h*.17,.147),.027,.008,M['rubber'],key)
   box('card pickup cradle',(c[0],c[1],.018),(w,h,.032),M['steel'])
   if o['pickup_frame'] is not None:
    pickup=o['pickup_frame'];acquired.append(i)
    for k,pt in enumerate(P['objects'][0]['path'],1):
     key.location=xy(o['center']) if k-1<pickup else (xy(pt)[0]+.09*(len(acquired)-1),xy(pt)[1]-.05,.32)
     key.keyframe_insert('location',frame=k)
 for i in range(8):
  x=-5.8 if i<4 else 5.8;y=-4.6+(i%4)*2.8;box('service storage cabinet',(x,y,.45),(.65,1.6,.9),M['wood'] if fid=='G-45' else M['steel'])
  for d in [-.48,0,.48]:box('cabinet door inset',(x,y+d,.91),(.55,.43,.025),M['cream']);screw((x+.19,y+d,.935))
 label('facility sign','ARCHIVE ACCESS' if fid=='G-45' else 'SECURE STORAGE ACCESS',(0,5.7,.035),.24)
 return {'maze_validation':P['checks'],'semantic_item_counts':item_counts,'item_recovery':'Original first-frame hue masks grouped by maze cell; dominant hue and fill fraction recover one real credential or doorway per occupied cell. Full-frame black backgrounds and thin border fragments are excluded.','credentials':'Actual colored cards/fobs visibly transfer to the moving robot at source visit times. All distractor credentials and doors retained.'}

def apartment():
 box('architectural model base',(0,0,-.15),(12.7,12.7,.3),M['wood'])
 for i,r in enumerate(P['rooms']):
  x,y,w,h=r['bbox'];cx,cy,_=xy([x+w/2,y+h/2]);ww,hh=w*.01,h*.01;rgb=r['rgb'];floor=mat('room floor '+str(i),rgb,.8,noise=.035);box('room floor',(cx,cy,.007),(ww,hh,.025),floor,bevel=0)
  kind=r['kind']
  # Furniture is constrained inside existing rooms; native wall graph remains authoritative.
  if kind=='kitchen':
   x0=cx-ww*.25;y0=cy+hh*.28;len_=max(.8,ww*.82);box('fitted kitchen cabinet run',(cx,y0,.28),(len_,max(.40,hh*.28),.52),M['wood']);box('stone worktop',(cx,y0,.56),(len_+.05,max(.42,hh*.29),.055),M['cream']);
   sinkx=cx-len_*.28;box('sink inset',(sinkx,y0,.594),(len_*.23,hh*.18,.025),M['steel']);box('sink dark basin',(sinkx,y0,.61),(len_*.19,hh*.13,.015),M['rubber']);tube('kitchen faucet',[(sinkx,y0+.15,.62),(sinkx,y0+.15,.81),(sinkx,y0,.81)],M['steel'],.023)
   hobx=cx+len_*.18;box('cooktop glass',(hobx,y0,.598),(len_*.32,hh*.22,.03),M['rubber'])
   for dx in [-.10,.10]:
    for dy in [-.11,.11]:ring('electric cooktop burner',(hobx+dx,y0+dy,.622),.062,.01,M['steel'])
   box('refrigerator',(cx+ww*.34,cy-hh*.25,.40),(ww*.22,hh*.28,.79),M['cream']);box('fridge handle',(cx+ww*.39,cy-hh*.25,.805),(.035,hh*.15,.03),M['steel'])
   box('kitchen preparation table',(cx-ww*.16,cy-hh*.26,.26),(ww*.38,hh*.22,.48),M['wood'])
  elif kind=='bathroom':
   box('tub outer shell',(cx-ww*.23,cy+hh*.10,.22),(ww*.34,hh*.66,.42),M['cream'],bevel=.10);box('recessed tub interior',(cx-ww*.23,cy+hh*.10,.436),(ww*.25,hh*.55,.022),mat('bathtub water shadow',(161,185,194),.26),bevel=.08)
   B.sphere('porcelain toilet bowl',(cx+ww*.25,cy-hh*.22,.20),min(ww,hh)*.13,M['cream'],scale=(.8,1.1,.55));ring('toilet seat',(cx+ww*.25,cy-hh*.22,.29),min(ww,hh)*.095,.035,M['cream']);box('toilet cistern',(cx+ww*.25,cy-hh*.06,.25),(ww*.19,hh*.12,.4),M['cream'])
   box('bathroom vanity',(cx+ww*.24,cy+hh*.29,.23),(ww*.31,hh*.22,.44),M['wood']);B.cyl('vanity washbasin',(cx+ww*.24,cy+hh*.29,.49),min(ww,hh)*.11,.08,M['cream'])
  elif kind=='bedroom':
   box('bed frame',(cx-ww*.1,cy,.15),(ww*.54,hh*.72,.25),M['wood']);box('bed mattress',(cx-ww*.1,cy,.32),(ww*.50,hh*.67,.18),M['cream']);box('folded duvet',(cx-ww*.1,cy-hh*.10,.425),(ww*.50,hh*.46,.06),mat('woven duvet',(133,163,175),.83,noise=.4));box('pillow',(cx-ww*.1,cy+hh*.22,.45),(ww*.35,hh*.16,.09),M['cream'],bevel=.065)
  elif kind=='living':
   rug=mat('woven living room rug',(173,157,134),.94,noise=.3);sofa=mat('upholstered sofa',(147,163,155),.83,noise=.3);box('living room area rug',(cx,cy,.04),(ww*.74,hh*.71,.04),rug);box('sofa platform',(cx,cy+hh*.23,.17),(ww*.70,hh*.27,.27),M['wood']);box('sofa back',(cx,cy+hh*.34,.33),(ww*.70,hh*.10,.37),sofa)
   for q in [-1,0,1]:box('sofa seat cushion',(cx+q*ww*.215,cy+hh*.21,.33),(ww*.205,hh*.20,.13),sofa,bevel=.035)
   box('coffee table',(cx,cy-hh*.13,.22),(ww*.41,hh*.22,.08),M['wood']);box('closed reading book',(cx,cy-hh*.13,.272),(ww*.15,hh*.14,.025),M['cream'])
  else:
   for q in [-.3,.3]:
    box('archive shelving unit',(cx+ww*q,cy,.35),(ww*.25,hh*.72,.65),M['steel'])
    for yy in [-.23,0,.23]:box('storage bin lid',(cx+ww*q,cy+hh*yy,.69),(ww*.22,hh*.20,.04),M['cream'])
 for x,y,w,h in P['wall_rects']:
  if max(w,h)<60:continue
  c=xy([x+w/2,y+h/2]);box('native floorplan wall',(c[0],c[1],.23),(w*.01,h*.01,.46),mat('white architectural plaster',(211,215,207),.78),bevel=.004)
 annotations(.93,mat('room selection green',(64,138,64),emission=.2),P['highlight_alpha']);label('model plaque','RESIDENTIAL CUTAWAY / ROOM FUNCTION',(0,5.84,.03),.21)
 return {'room_target':P['target_room_type'],'wall_geometry':'Native partition mask reconstructed as real walls; functional room furniture rebuilt inside recovered rooms.','furniture_adaptation':'Furniture details are new functional 3D assets; kitchen versus bathroom is chosen from each actual sample prompt, never sample00000 alone.'}

def retail_chart():
 board('RETAIL ANALYTICS / PHYSICAL DATA EXHIBIT','packaging');glass=B.mat('exhibit clear acrylic',(221,236,239),.1,transmission=.75)
 box('pale printed exhibit backing',(0,0,.013),(10.8,10.8,.022),mat('museum print board',(237,235,225),.83,noise=.012),bevel=.015)
 for i,o in enumerate(P['objects']):
  pts=[xy(v)[:2] for v in o['polygon']];c=xy(o['center']);paint=mat('data column '+str(i),o['rgb'],.46);w,h=o['bbox'][2]*.01,o['bbox'][3]*.01
  if P['chart_type']=='bar':
   box('calibrated display tower',(c[0],c[1],.13),(w,h,.25),paint)
   for yy in np.arange(c[1]-h/2+.15,c[1]+h/2-.1,.31):
    box('packaged display product',(c[0],float(yy),.30),(w*.73,.22,.10),paint);box('product label',(c[0],float(yy),.358),(w*.54,.085,.004),M['cream'],bevel=.001)
   for xx in [-w*.5,w*.5]:box('clear tower sidewall',(c[0]+xx,c[1],.3),(.018,h,.42),glass)
  elif P['chart_type']=='pie':
   poly('calibrated merchandise share sector',pts,.045,.18,paint);loop('share-platform edge',pts,.23,M['steel'],.015)
   # Perimeter fittings give the shape a physical platform identity; no extra count encodes sales.
   screw((c[0],c[1],.25),r=.03)
  else:
   rr=max(.045,w*.48);B.cyl('paired-score product peg',(c[0],c[1],.16),rr,.26,paint);ring('peg identification rim',(c[0],c[1],.295),rr*.86,.013,M['steel'])
 # Only the original print/axis alpha mask is texture-mapped, preserving letter counters.
 import base64,tempfile,bpy
 with tempfile.NamedTemporaryFile(suffix='.png') as tf:
  tf.write(base64.b64decode(P['print_alpha_png']));tf.flush();image=bpy.data.images.load(tf.name);image.pack()
 ink=mat('native chart print',(15,18,20));nodes=ink.node_tree.nodes;links=ink.node_tree.links;tex=nodes.new('ShaderNodeTexImage');tex.image=image;mix=nodes.new('ShaderNodeMixShader');transparent=nodes.new('ShaderNodeBsdfTransparent');links.new(tex.outputs['Alpha'],mix.inputs[0]);links.new(transparent.outputs[0],mix.inputs[1]);links.new(nodes.get('Principled BSDF').outputs[0],mix.inputs[2]);links.new(mix.outputs[0],nodes.get('Material Output').inputs['Surface'])
 ob=B.mesh('printed chart labels and axes',[(-5.12,-5.12,.34),(5.12,-5.12,.34),(5.12,5.12,.34),(-5.12,5.12,.34)],[(0,1,2,3)],ink);uv=ob.data.uv_layers.new();coords=[(0,0),(1,0),(1,1),(0,1)]
 for k in range(4):uv.data[k].uv=coords[k]
 annotations(.68);return {'chart_type':P['chart_type'],'text':'Native numerical labels and axes retained as a packed transparent print texture; colored data objects are rebuilt as physical product fixtures.','adaptation':'Bar/pie/scatter cases use appropriate physical display construction rather than incorrectly forcing all samples into bars.'}

def harness():
 from harness_tracks_a import HARNESS_TRACKS
 board('AIRCRAFT HARNESS / PAIR ROUTING','workshop')
 for i,o in enumerate(P['objects']):
  c=xy(o['center']);w,h=o['bbox'][2]*.01,o['bbox'][3]*.01;s=max(.34,min(w,h)*.70);paint=mat('connector housing '+str(i),o['rgb'],.42)
  box('electrical connector housing',(c[0],c[1],.14),(s,s*.75,.23),paint,.0 if False else None,.045);box('connector pin recess',(c[0],c[1],.265),(s*.68,s*.44,.028),M['rubber'])
  for dx in [-.20,0,.20]:
   for dy in [-.13,.13]:B.cyl('gold contact pin',(c[0]+dx*s,c[1]+dy*s,.30),s*.027,.05,mat('gold contact',(185,150,61),.3,.8))
  for dx in [-s*.55,s*.55]:box('connector latch tab',(c[0]+dx,c[1],.15),(.07,s*.30,.06),paint)
 # Source-derived centerlines are actual round insulated cables, progressively laid down.
 for cable in HARNESS_TRACKS[P['family']+'/'+P['sample']]:
  paint=mat('cable insulation '+str(cable['rgb']),cable['rgb'],.55);pts=[xy(v,.09) for v in cable['path']];obj=tube('progressively routed insulated cable',pts,paint,.016)
  obj.data.bevel_factor_mapping_end='SPLINE'
  for k,progress in enumerate(cable['progress'],1):obj.data.bevel_factor_end=max(.0001,progress);obj.data.keyframe_insert('bevel_factor_end',frame=k);obj.hide_render=progress<=0;obj.keyframe_insert('hide_render',frame=k)
 return {'routing':'Exact final source centerlines become round insulated cables. Growth is recovered only from newly colored pixels relative to frame0, excluding stationary anchors; first revealed pixels determine drawing direction. Arc-length mapping controls physical cable growth. Connectors stay fixed.','initial_cable_progress':[c['progress'][0] for c in HARNESS_TRACKS[P['family']+'/'+P['sample']]]}

def gobo_scene():
 box('matte rehearsal stage',(0,0,-.14),(13.2,13.2,.28),mat('stage charcoal',(69,71,74),.9,noise=.08))
 for i,o in enumerate(P['objects']):
  pts=[xy(v)[:2] for v in o['polygon']];poly('calibrated gobo footprint '+str(i),pts,.015,.001,mat('projected field '+str(i),o['rgb'],.85,emission=.45))
 for pt in P['points']:B.cyl('fixed black stage test marker',xy(pt,.030),.025,.012,M['rubber'],vertices=12)
 for x in [-5.8,5.8]:
  box('spotlight mounting yoke',(x,3.5,.22),(.52,.65,.40),M['steel']);B.cyl('gobo projector housing',(x,3.5,.54),.26,.50,M['rubber']);B.cyl('projector lens',(x,3.5,.805),.22,.025,M['glass']);
  for d in [-.32,.32]:box('projector barn door',(x+d,3.5,.81),(.11,.48,.02),M['rubber'])
 annotations(.10);return {'illumination_adaptation':'Projection footprints are baked calibrated illumination meshes reconstructed from native regions, including overlap; not claimed to be an optical ray-traced gobo simulation.','point_count':len(P['points'])}

def garment_stack():
 board('TAILOR / GARMENT CUTTING STACK','textile');objects=P['objects'][:-1]
 for i,o in enumerate(objects):
  pts=[xy(v)[:2] for v in o['polygon']];paint=mat('woven garment cloth '+str(i),o['rgb'],.86,noise=.4);z=.045+i*.018;poly('garment cutting piece',pts,z,.015,paint);loop('bound sewn edge',pts,z+.016,paint,.009)
  center=np.mean(pts,axis=0);inner=[tuple(center+(np.array(v)-center)*.93) for v in pts];dashloop('functional stitching',inner,z+.018,M['cream'])
 # Exact top outline is authoritative even where source blends created several color regions.
 pts=[xy(v)[:2] for v in P['top_outline']];poly('unobscured top garment panel',pts,.33,.024,mat('top cloth',P['top_rgb'],.82,noise=.35));loop('top panel bound edge',pts,.357,M['cream'],.013)
 annotations(.39);return {'stack_reconstruction':'Color-connected visible fragments are grouped into distinct cloth pieces and ordered from recovered overlap ownership; the selected top perimeter and its actual color are exact.','limitation':'Occluded full garment contours are not inferable from a single view; only visible region geometry and authoritative top contour are asserted.'}

def conveyor():
 box('parcel facility slab',(0,0,-.15),(13.3,13.3,.3),M['floor']);nodes=P['nodes'];lanes=[]
 # Grade-separated lanes use localized smooth ramps at geometric crossings. Neither crossing creates a node.
 for ei,e in enumerate(P['edges']):
  a=np.array(xy(nodes[e['a']])[:2]);z=np.array(xy(nodes[e['b']])[:2]);v=z-a;length=np.linalg.norm(v);u=v/length;perp=np.array([-u[1],u[0]]);bumps=[]
  for old in lanes:
   if {e['a'],e['b']}&{old['edge']['a'],old['edge']['b']}:continue
   A=np.column_stack([v,-old['v']]);det=np.linalg.det(A)
   if abs(det)<1e-7:continue
   t,q=np.linalg.solve(A,old['a']-a)
   if .035<t<.965 and .035<q<.965:
    target=old['height'](float(q))+.56;span=min(.43,max(.12,1.1/length),t*.95,(1-t)*.95);bumps.append((float(t),float(span),target-.15))
  def height(t,bumps=bumps):
   return .15+max([0]+[amp*(.5+.5*math.cos(math.pi*(t-center)/span)) for center,span,amp in bumps if abs(t-center)<span])
  lane={'a':a,'v':v,'u':u,'length':length,'edge':e,'height':height};lanes.append(lane)
  for t in np.linspace(0,1,max(8,int(length/.13))):
   c=a+v*t;zz=height(float(t));p=c-perp*.115;q=c+perp*.115;tube('powered conveyor roller',[(p[0],p[1],zz),(q[0],q[1],zz)],M['steel'],.033)
  for side in [-1,1]:
   pts=[]
   for t in np.linspace(0,1,60):
    c=a+v*t+perp*side*.155;pts.append((c[0],c[1],height(float(t))+.07))
   tube('continuous conveyor guard',pts,M['steel'],.025)
  strip=[]
  for t in np.linspace(0,1,60):
   c=a+v*t;zz=height(float(t))-.04;strip.extend([(c[0]-perp[0]*.14,c[1]-perp[1]*.14,zz),(c[0]+perp[0]*.14,c[1]+perp[1]*.14,zz)])
  B.mesh('supported sloping conveyor belt',strip,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(59)],M['rubber'])
  for t in [.23,.51,.76]:
   c=a+v*t;zz=height(t);box('conveyor trestle',(c[0],c[1],zz/2),(.09,.09,max(.02,zz-.06)),M['steel'])
  t=.80;ar=a+v*t;pts=[tuple(ar+u*.12),tuple(ar-u*.1+perp*.09),tuple(ar-u*.1-perp*.09)];poly('one-way conveyor arrow',pts,height(t)+.055,.003,M['cream'])
 for i,n in enumerate(nodes):
  c=xy(n);paint=mat('intake green',(14,140,35),.45) if i==P['start_node'] else mat('dispatch red',(225,29,23),.42) if i==P['goal_node'] else M['cream']
  B.cyl('junction transfer turntable',(c[0],c[1],.10),.31,.17,M['steel']);B.cyl('junction identification plate',(c[0],c[1],.197),.275,.028,paint);ring('junction safety ring',(c[0],c[1],.22),.28,.016,M['rubber'])
 root=B.root('blue parcel carrier');paint=mat('parcel blue',(24,58,220),.62);box('carrier pallet',(0,0,.055),(.30,.28,.04),M['wood'],root);box('sealed shipment',(0,0,.17),(.25,.24,.20),paint,root);box('shipping tape',(0,0,.275),(.04,.24,.005),M['cream'],root)
 # The carrier follows native XY positions and the support height of its actual directed lane.
 for k,pt in enumerate(P['objects'][0]['path'],1):
  c=np.array(xy(pt)[:2]);best=None
  for lane in lanes:
   t=float(np.dot(c-lane['a'],lane['v'])/np.dot(lane['v'],lane['v']));distance=np.linalg.norm(c-(lane['a']+lane['v']*min(1,max(0,t))))
   if (lane['edge']['a'],lane['edge']['b']) not in set(zip(P['node_route'],P['node_route'][1:])):continue
   if best is None or distance<best[0]:best=(distance,lane,min(1,max(0,t)))
  zz=best[1]['height'](best[2]) if best else .15;root.location=(c[0],c[1],zz);root.keyframe_insert('location',frame=k)
 for x in [-5.7,5.7]:
  for y in [-4,0,4]:box('freight storage carton',(x,y,.32),(.62,1.1,.62),mat('freight carton',(147,112,76),.8,noise=.2))
 label('routing station','PARCEL TRANSFER / DIRECTED NETWORK',(0,5.75,.02),.22)
 return {'graph_validation':P['checks'],'crossings':'Non-node crossings have distinct elevations with smooth local ramps, supporting rollers and trestles. Carrier Z follows its directed lane; native XY path retained.','geometry_adaptation':'Additional vertical motion only supplies physically separate crossover lanes; graph nodes, arrows and minimum-step route are unchanged.'}

def build(P_in,m,b):
 global P,M,B
 P,M,B=copy.deepcopy(P_in),m,b
 if P['family'] in ['G-131','G-134','G-135']:
  factor=2.0;centers=[np.array(o['center']) for o in P['objects']]
  for o,c in zip(P['objects'],centers):
   x,y,w,h=o['bbox'];o['bbox']=[float(c[0]+(x-c[0])*factor),float(c[1]+(y-c[1])*factor),w*factor,h*factor];o['polygon']=[(c+(np.array(v)-c)*factor).tolist() for v in o['polygon']]
  for frame in P.get('annotation',[]):
   for j,contour in enumerate(frame):
    arr=np.array(contour);ac=(arr.min(0)+arr.max(0))/2;c=min(centers,key=lambda v:np.linalg.norm(v-ac));frame[j]=(c+(arr-c)*factor).tolist()
  P['natural_prompt']+=' For rendered legibility, uniformly enlarge every sequence/candidate product 2.0 times about its fixed center and apply the same scaling to its answer outline; preserve every inter-object size ratio and order.'
 dispatch={'G-21':kiln,'G-25':tools_scene,'G-24':tools_scene,'G-39':watch_scene,'G-51':yarn_scene,'G-131':sequence_scene,'G-134':sequence_scene,'G-135':sequence_scene,'G-161':sequence_scene,'G-138':holds_scene,'G-158':plumbing_scene,'G-194':embroidery_scene,'G-147':cutlery_scene,'G-160':scales_scene,'G-167':baffle_scene,'G-41':garden,'G-45':maze_scene,'G-47':maze_scene,'G-43':apartment,'G-29':retail_chart,'G-54':harness,'G-136':gobo_scene,'G-140':garment_stack,'G-31':conveyor}
 result=dispatch[P['family']]()
 if P['family'] not in ['G-21','G-25','G-24','G-31','G-41','G-45','G-47']:
  result['camera_spec']={'location':[0,0,24],'target':[0,0,0],'ortho_scale':13.4}
  result['camera_reason']='Normal overhead projection keeps answer outlines aligned with raised task objects and preserves source planar predicates.'
 result.update(scene_module='scene_a',input_checks=P.get('checks',{}),natural_prompt=P.get('natural_prompt',''),source_geometry='normalized1024; native video metadata retained',pixel_exact=False)
 return result
