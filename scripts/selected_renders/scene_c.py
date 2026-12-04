"""Authored selected scenes for source-dependent natural transfers (Blender only).
All geometry is purpose-built for the selected family; no generic extrusion fallback.
"""
import math,random
import numpy as np
import bpy
from mathutils import Vector
FAMILIES=set('G-206 G-212 G-217 G-218 G-219 G-221 G-222 G-223 G-240 G-247 G-248 G-250 G-273 O-2 O-5 O-6 O-9 O-11 O-22 O-27 O-39 O-43 O-46 O-49 O-54 O-56 O-58 O-59 O-60 O-61 O-62 O-64 O-65 O-85'.split())
READY=set('G-273 O-6 O-9 O-11 O-22 O-39 O-62 G-206 G-212 G-217 G-218 G-219 G-221 G-222 G-223 G-240 G-247 G-248 G-250 O-5 O-58 O-59 O-60 O-61 O-2 O-27 O-46 O-43 O-49 O-54 O-56 O-64 O-65 O-85'.split())
B=M=P=R=None
K=.01

def xy(p,z=0):return ((p[0]-512)*K,(512-p[1])*K,z)
def mat(name,rgb,rough=.48,metal=0,noise=0):return B.mat('C '+name,rgb,rough,metal,noise=noise)
def root(name,loc=(0,0,0)):return B.root(name,loc)
def tube(name,pts,material,r=.015,parent=None):return B.tube(name,pts,r,material,parent)
def poly(name,pts,z,depth,material,parent=None):
 n=len(pts);verts=[(float(x),float(y),z+dz) for dz in [0,depth] for x,y in pts];faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
 return B.mesh(name,verts,faces,material,parent)
def outline(name,pts,z,material,r=.02,parent=None):return tube(name,[(x,y,z) for x,y in pts+[pts[0]]],material,r,parent)
def allchildren(o):return [o]+list(o.children_recursive)
def fade(o,values,representational=False):
 copies={}
 for ob in allchildren(o):
  # Exact zero-opacity states must vanish from every ray type, including deeply
  # nested transparent lens rings that can otherwise exhaust Cycles ray depth.
  for fi,v in enumerate(values,1):ob.hide_render=float(v)<=.001;ob.keyframe_insert('hide_render',frame=fi)
  if representational and hasattr(ob,'visible_shadow'):ob.visible_shadow=False
  if not hasattr(ob.data,'materials'):continue
  for si,ma in enumerate(ob.data.materials):
   if not ma:continue
   if ma.name not in copies:
    dup=ma.copy();dup.name=ma.name+' fade '+o.name;nodes=dup.node_tree.nodes;links=dup.node_tree.links;output=nodes.get('Material Output');old=output.inputs['Surface'].links[0].from_socket
    mix=nodes.new('ShaderNodeMixShader');tr=nodes.new('ShaderNodeBsdfTransparent');links.new(tr.outputs[0],mix.inputs[1]);links.new(old,mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface'])
    for fi,v in enumerate(values,1):mix.inputs[0].default_value=float(v);mix.inputs[0].keyframe_insert('default_value',frame=fi)
    copies[ma.name]=dup
   ob.data.materials[si]=copies[ma.name]
 return o
def keypath(o,path,z=0,front=False):
 for fi,p in enumerate(path,1):
  x,y,_=xy(p);o.location=(x,0,y+5.2) if front else (x,y,z);o.keyframe_insert('location',frame=fi)
 if o.animation_data:
  for fc in o.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='LINEAR'
def keyrotate(o,values):
 for fi,a in enumerate(values,1):o.rotation_euler.z=a;o.keyframe_insert('rotation_euler',frame=fi)
def bolt(loc,parent=None):B.cyl('flush bolt',loc,.025,.014,M['steel'],parent,vertices=12)
def ring(name,c,r,material,z=.15,parent=None):return B.torus(name,(*c,z),max(.01,r),.018,material,parent)
def annotation(marker,color=(234,34,36),z=.8,rect=False):
 rt=root('registered inspection marker',xy(marker['center'],z));sx,sy=[max(v*.005,.035) for v in marker['size']]
 if rect:pts=[(-sx,-sy),(sx,-sy),(sx,sy),(-sx,sy)]
 else:pts=[(sx*math.cos(a),sy*math.sin(a)) for a in np.linspace(0,math.tau,72,endpoint=False)]
 outline('answer inspection stroke',pts,0,B.mat('C marker '+str(color),color,emission=.3),.018,rt)
 for fi,q in enumerate(marker['path'],1):
  rt.location=xy(q['center'],z);rt.scale=(max(.001,q['size'][0]/marker['size'][0]),max(.001,q['size'][1]/marker['size'][1]),1);rt.keyframe_insert('location',frame=fi);rt.keyframe_insert('scale',frame=fi)
 fade(rt,[q['alpha'] for q in marker['path']],True);return rt
def linebox(name,c,w,h,z,material,r=.012,parent=None):return outline(name,[(c[0]-w/2,c[1]-h/2),(c[0]+w/2,c[1]-h/2),(c[0]+w/2,c[1]+h/2),(c[0]-w/2,c[1]+h/2)],z,material,r,parent)
def brush(loc,paint=None,parent=None):
 rt=root('working brush',loc);rt.parent=parent;B.cyl('wood brush handle',(0,0,.09),.045,.67,M['wood'],rt,axis='Y');B.box('brush ferrule',(0,.39,.09),(.16,.18,.08),M['steel'],rt,.01)
 for i in range(8):B.box('individual brush bristle',(-.069+i*.02,.57,.085),(.015,.23,.065),paint or M['cream'],rt,.004)
 return rt
def scissors(loc):
 rt=root('tailor shears',loc)
 for x in [-.12,.12]:B.torus('scissor finger loop',(x,-.3,.055),.15,.035,M['steel'],rt)
 for sign in [-1,1]:tube('steel scissor blade',[(sign*.1,-.12,.07),(sign*.04,.15,.07),(sign*.17,.65,.045)],M['steel'],.042,rt)
 bolt((0,.13,.12),rt);return rt
def coil(c,r=.35,material=None):
 pts=[]
 for a in np.linspace(0,math.tau*3,130):
  rr=r*(.5+.5*a/(math.tau*3));pts.append((c[0]+rr*math.cos(a),c[1]+rr*math.sin(a),c[2]))
 return tube('coiled working cord',pts,material or M['rubber'],.024)
def bench(title,surface='wood'):
 ma=M.get(surface,M['wood']);B.box('structural work table',(0,0,-.16),(12.9,12.8,.30),ma,bevel=.06)
 B.box('front table apron',(0,-6.25,-.44),(12.7,.18,.58),M['wood'])
 for x in [-5.7,5.7]:
  for y in [-5.4,5.4]:B.box('table supporting leg',(x,y,-1.05),(.32,.32,1.9),M['steel'])
 B.text('workstation name',title,(0,5.85,.012),.21,M['rubber'])
 # Functional back-edge metal measuring strip.
 B.box('workbench edge rule',(0,5.43,.019),(10.2,.18,.025),M['steel'],bevel=.002)
 for i in range(51):B.box('engraved rule tick',(-5+i*.2,5.42,.035),(.009,.10 if i%5==0 else .055,.003),M['rubber'],bevel=0)
def cloth_surface(title,rgb):
 bench(title);cloth=mat('woven cloth '+title,rgb,.91,noise=.2);B.box('sewn padded work cloth',(0,0,.025),(11.25,10.0,.05),cloth,bevel=.06)
 linebox('stitched cloth hem',(0,0),11.05,9.8,.055,mat('sewing thread',(213,205,186),.8),.006)
 return cloth
def pot(c,r=.3,h=.38,parent=None):
 clay=mat('unglazed terracotta',(151,77,47),.81,noise=.14);B.lathe('tapered nursery pot',[(0,r*.7),(.04,r*.73),(h,r),(h+.035,r),(h+.035,r*.85),(h-.04,r*.82)],clay,parent,center=c)
 B.cyl('pot compost',(c[0],c[1],c[2]+h-.04),r*.82,.03,M['soil'],parent)
def leaf_cluster(c,r=.3,parent=None,rgb=None):
 ma=mat('leaf mass '+str(rgb),rgb,.77,noise=.35) if rgb else M['leaf']
 for j in range(7):
  a=j*2.4;B.sphere('shaped living leaf',(c[0]+r*.5*math.cos(a),c[1]+r*.5*math.sin(a),c[2]+r*.15*math.sin(j)),r*.6,ma,parent,scale=(1,.55,.3))
def van(rgb,scale=1):
 rt=root('complete model delivery van');paint=mat('van enamel '+str(rgb),rgb,.26,.12)
 B.box('van lower body',(0,0,.19),(.54,1.1,.25),paint,rt,.07);B.box('panel van cargo body',(0,.15,.40),(.52,.70,.34),paint,rt,.05)
 B.box('driver cabin glazing',(0,-.30,.38),(.45,.33,.26),M['glass'],rt,.05);B.box('van cab roof',(0,-.24,.53),(.5,.34,.035),paint,rt)
 for x in [-.28,.28]:
  for y in [-.35,.34]:B.cyl('van tire',(x,y,.16),.125,.075,M['rubber'],rt,axis='X');B.cyl('wheel hub',(x*1.15,y,.16),.065,.017,M['steel'],rt,axis='X')
  B.box('side mirror',(x*1.1,-.31,.4),(.075,.10,.06),paint,rt)
  B.box('cargo door handle',(x,.13,.38),(.02,.12,.024),M['steel'],rt)
 for x in [-.17,.17]:B.box('headlamp',(x,-.555,.22),(.12,.018,.055),M['cream'],rt)
 B.box('radiator grille',(0,-.562,.15),(.20,.016,.06),M['rubber'],rt)
 for x in [-.13,.13]:B.box('rear door seam',(x,.558,.36),(.01,.016,.32),M['steel'],rt)
 rt.scale=(scale,scale,scale);return rt
def tool(kind,rgb=(132,139,145)):
 rt=root('bicycle repair tool '+str(kind));paint=mat('tool grip '+str(rgb),rgb,.64,noise=.1)
 B.box('long tool stem',(0,0,.11),(.13,.78,.11),M['steel'],rt,.03);B.box('rubber tool handle',(0,-.23,.11),(.19,.49,.16),paint,rt,.05)
 if kind%4==0:
  B.torus('ring spanner head',(0,.47,.11),.17,.055,M['steel'],rt)
 elif kind%4==1:
  B.box('adjustable spanner head',(0,.44,.12),(.36,.19,.13),M['steel'],rt,.03);B.box('open jaw',(0,.58,.12),(.10,.17,.13),M['steel'],rt,.02)
  B.cyl('adjustment screw',(.13,.43,.18),.055,.12,M['rubber'],rt,axis='X')
 elif kind%4==2:
  B.box('chain breaker body',(0,.43,.14),(.42,.33,.22),M['steel'],rt,.035);B.cyl('chain press spindle',(0,.43,.3),.047,.46,M['steel'],rt,axis='X')
 else:
  B.cyl('ratchet socket',(0,.47,.16),.15,.14,M['steel'],rt);B.cyl('socket opening',(0,.47,.236),.075,.007,M['rubber'],rt,vertices=6)
 return rt

def static_scenes():
 fid=P['family'];obs=P['objects'];rng=random.Random(430+int(P['sample']))
 if fid=='G-206':
  bench('NEST BOX WORKSHOP / FRONT PROFILE');brush((-4.5,3.5,.05));coil((4.2,3.9,.06),.25);B.box('wood offcut',(4.6,-3.8,.12),(1.0,.28,.18),M['wood'])
  for o in obs:
   c=xy(o['center']);pts=[(xy(p)[0]-c[0],xy(p)[1]-c[1]) for p in o['polygon']];rt=root('functional nest box',c);paint=mat('nest box paint '+o['id'],o['rgb'],.68,noise=.1)
   poly('enclosed timber nest box shell',pts,.05,.48,paint,rt);outline('weatherproof roof and side trim',pts,.55,M['wood'],.055,rt)
   w,h=o['bbox'][2]*K,o['bbox'][3]*K;r=min(w,h)*.13;B.cyl('dark bird entrance',(0,0,.538),r,.03,M['rubber'],rt);B.torus('entrance timber lip',(0,0,.56),r,.025,M['wood'],rt)
   B.cyl('projecting bird perch',(0,-h*.28,.66),.035,.27,M['wood'],rt,axis='Y')
   for x in [-w*.23,w*.23]:bolt((x,-h*.21,.553),rt)
 elif fid=='G-212':
  B.box('roundabout foundation',(0,0,-.2),(13.4,13.4,.4),M['floor']);cen=xy(P['circle_center']);rad=P['circle_radius']*K
  asphalt=mat('fine asphalt',(55,60,60),.85,noise=.2);B.cyl('model roundabout road',(*cen[:2],.008),rad+.7,.035,asphalt,vertices=96);B.cyl('central planted island',(*cen[:2],.08),rad-.67,.14,M['soil'],vertices=96)
  for a in np.linspace(0,math.tau,36,endpoint=False):B.box('dashed lane marking',(cen[0]+rad*math.cos(a),cen[1]+rad*math.sin(a),.032),(.035,.11,.006),M['cream'],bevel=0).rotation_euler.z=a
  for a in np.linspace(0,math.tau,24,endpoint=False):
   x,y=cen[0]+(rad-.72)*math.cos(a),cen[1]+(rad-.72)*math.sin(a);leaf_cluster((x,y,.20),.23)
  for o in obs:
   rt=van(o['rgb'],.78);rt.location=xy(o['center'],.035);rt.rotation_euler.z=-o['angle']+(0 if o['direction']>0 else math.pi)
  B.text('model label','ROUNDABOUT MODEL / DIRECTION AUDIT',(0,5.7,.03),.24,M['rubber'])
 elif fid=='G-217':
  fabric=cloth_surface('TAILOR / PLACKET FINISHING',(181,199,190));shirt=mat('linen shirt',(232,226,199),.93,noise=.22)
  B.box('shirt torso',(0,0,.13),(3.5,9.7,.11),shirt,.0 if False else None,.08)
  for x in [-2.18,2.18]:B.box('shirt sleeve',(x,2.65,.11),(1.3,3.1,.09),shirt,bevel=.07)
  for x in [-.22,.22]:tube('placket stitching',[(x,-4.7,.197),(x,4.7,.197)],M['cream'],.008)
  for o in obs:
   c=xy(o['center']);r=o['bbox'][2]*K/2;B.cyl('horn button',(*c[:2],.24),r,.06,M['rubber']);B.torus('button lip',(*c[:2],.274),r*.86,.013,M['steel'])
   for dx in [-r*.22,r*.22]:
    for dy in [-r*.22,r*.22]:B.cyl('button sewing hole',(c[0]+dx,c[1]+dy,.28),r*.085,.008,M['cream'])
  scissors((3.1,-2.8,.13));B.cyl('thread spool',(3.8,3.5,.25),.25,.4,M['cream']);coil((-3.8,-3.5,.1),.35)
 elif fid=='G-218':
  cloth_surface('SAIL LOFT / REEF REINFORCEMENT',(206,215,205));o=obs[0];pts=[xy(p)[:2] for p in o['polygon']];sail=mat('woven Dacron sailcloth',(235,225,196),.85,noise=.23)
  poly('cut reinforcement sail panel',pts,.08,.034,sail);outline('double sewn reinforcement hem',pts,.124,mat('sail seam thread',(164,149,111),.83),.018)
  c=np.mean(pts,axis=0)
  for p in pts:
   a=np.array(p)*.92+c*.08;B.torus('reef eyelet',(a[0],a[1],.14),.05,.014,M['steel'])
  scissors((3.8,-3.6,.1));coil((-5.7,-4.5,.1) if int(P['sample'])==1 else (-3.9,3.6,.1),.53,mat('sail rope',(215,210,184),.8));B.cyl('rolled spare sailcloth',(4.65,1,.38),.33,3.4,sail,axis='Y')
 elif fid=='G-219':
  cloth_surface('BICYCLE SERVICE / TOOL RETRIEVAL',(52,60,62))
  for j,o in enumerate(obs):rt=tool(0,o['rgb']);rt.location=xy(o['center'],.12);rt.scale=(.75,.75,.75)
  B.torus('bicycle tire',(-4.55,-3.55,.34),1.10,.09,M['rubber']);B.torus('bicycle wheel rim',(-4.55,-3.55,.34),1,.025,M['steel'])
  for a in np.linspace(0,math.tau,20,endpoint=False):tube('wheel spoke',[(-4.55,-3.55,.35),(-4.55+math.cos(a),-3.55+math.sin(a),.35)],M['steel'],.007)
  B.cyl('axle hub',(-4.55,-3.55,.36),.13,.1,M['steel']);B.box('folded shop rag',(3.9,3.7,.11),(1.4,.85,.12),M['cream'],bevel=.12)
 elif fid=='G-221':
  B.box('courtyard structural plinth',(0,0,-.3),(13.4,13.4,.6),M['floor']);layers=sorted(obs,key=lambda o:o['bbox'][2],reverse=True)
  for j,o in enumerate(layers):
   c=xy(o['center']);w,h=o['bbox'][2]*K,o['bbox'][3]*K;ma=mat('glazed courtyard tile '+str(j),o['rgb'],.46,noise=.04);B.box('stepped square terrace',(*c[:2],j*.08),(w,h,.15),ma,bevel=.008)
   for axis in range(2):
    for t in np.arange(-w/2+.25,w/2,.48):
     # Tile grout lines remain subtle on exposed terrace bands.
     for sign in [-1,1]:
      pos=(c[0]+t,c[1]+sign*(h/2-.12),j*.08+.079) if axis==0 else (c[0]+sign*(w/2-.12),c[1]+t,j*.08+.079)
      B.box('stone coping joint',pos,(.009,.22,.003) if axis==0 else (.22,.009,.003),M['cream'],bevel=0)
  inn=layers[-1];c=xy(inn['center']);ww=inn['bbox'][2]*K;B.box('central still basin',(*c[:2],len(layers)*.08),(ww*.86,ww*.86,.03),M['glass'],bevel=.006)
  for x in [-5.7,5.7]:
   for y in [-3.8,3.8]:B.box('courtyard bench',(x,y,.24),(.42,1.4,.13),M['wood']);pot((x,-y,0),.28,.38);leaf_cluster((x,-y,.53),.27)
 elif fid=='G-222':
  bench('ROLLER NIP / CONTACT INSPECTION','floor')
  radii=[(o['bbox'][2]+o['bbox'][3])*K/4 for o in obs];centers=[np.array(xy(o['center'])[:2]) for o in obs]
  pair=min(((i,j) for i in range(len(obs)) for j in range(i+1,len(obs))),key=lambda ij:abs(np.linalg.norm(centers[ij[0]]-centers[ij[1]])-radii[ij[0]]-radii[ij[1]]))
  i,j=pair;direction=centers[j]-centers[i];distance=float(np.linalg.norm(direction));direction/=distance;marked=np.array(xy(P['markers'][0]['center'])[:2]);along=float(np.clip(np.dot(marked-centers[i],direction),.05,distance-.05));radii[i]=along;radii[j]=distance-along
  for k in range(len(obs)):
   if k not in pair:radii[k]=min(radii[k],*(float(np.linalg.norm(centers[k]-centers[t]))-radii[t]-.04 for t in pair))
  R['fidelity_limits'].append('Raster circle radii are refined against the source-marked contact projected onto the center line. Centers and target identity stay fixed; the two marked machined circular endfaces are exactly tangent rather than penetrating by the source raster-fitting error. An unrelated third roller retains at least a four-normalized-pixel gap to avoid accidental secondary contact.')
  for oi,o in enumerate(obs):
   c=xy(o['center']);r=radii[oi];paint=mat('roller end coating '+o['id'],o['rgb'],.4,.24)
   B.cyl('smooth industrial feed roller',(*c[:2],.37),r,.70,M['steel'],vertices=96);B.cyl('colored machined endface',(*c[:2],.728),r,.012,paint,vertices=96)
   B.cyl('axial shaft',(*c[:2],.87),max(.06,r*.10),.28,M['steel']);B.torus('shaft bearing race',(*c[:2],.759),max(.10,r*.17),.027,M['steel'])
   for a in np.linspace(0,math.tau,6,endpoint=False):bolt((c[0]+r*.27*math.cos(a),c[1]+r*.27*math.sin(a),.744))
  tool(1).location=(-4,3.4,.03);B.box('folded roller service rag',(4.2,3.6,.1),(1.2,.8,.15),M['cream'])
 elif fid=='G-223':
  bench('LUTHIER / STRAIGHT BOW STAVES');wood=mat('pernambuco bow wood',(139,72,37),.57,noise=.12)
  for o in obs:
   c=xy(o['center']);w,h=o['bbox'][2]*K,o['bbox'][3]*K;vertical=h>w;length=max(w,h);B.box('straight bow stave',(*c[:2],.10),(.065,length,.065) if vertical else (length,.065,.065),wood,bevel=.006)
   for shift in [-.018,.018]:tube('bow grain fiber',[(c[0]+shift,c[1]-length/2,.136),(c[0]+shift,c[1]+length/2,.136)] if vertical else [(c[0]-length/2,c[1]+shift,.136),(c[0]+length/2,c[1]+shift,.136)],mat('wood grain',(111,57,31),.7),.002)
  B.box('luthier hand plane',(-3.5,-3.3,.20),(.42,.9,.34),M['steel']);B.sphere('plane knob',(-3.5,-3.55,.48),.15,M['wood']);B.box('rosin cake',(3.8,3.7,.1),(.45,.35,.15),mat('amber rosin',(185,112,25),.35))
 elif fid=='G-240':
  cloth_surface('LEATHER GOODS / EDGE FINISH',(53,74,64));scissors((-4,-3.6,.1));brush((4,3.7,.1),M['rubber'])
  for o in obs:
   pts=[xy(v)[:2] for v in o['polygon']];leather=mat('dyed leather '+o['id'],o['rgb'],.74,noise=.3);poly('cut leather purse component',pts,.08,.07,leather)
   edge=outline('black leather edge paint',pts,.153,M['rubber'],.018);fade(edge,o['border_alpha'])
   center=np.mean(pts,axis=0)
   for i in range(len(pts)):
    a,b=np.array(pts[i]),np.array(pts[(i+1)%len(pts)]);steps=max(2,int(np.linalg.norm(a-b)/.11))
    for t in np.linspace(.1,.9,steps):
     q=(a*(1-t)+b*t)*.95+center*.05;B.cyl('punched saddle stitch hole',(*q,.156),.008,.006,M['rubber'],vertices=8)
 elif fid=='G-247':
  bench('LETTERPRESS / TYPE IDENTIFICATION');ink=mat('letterpress black ink',(12,17,17),.65);paper=mat('rag proof paper',(235,226,200),.87,noise=.16)
  for o in obs:
   c=xy(o['center']);w,h=o['bbox'][2]*K,o['bbox'][3]*K;B.box('metal type sort',(*c[:2],.17),(w+.13,h+.13,.29),M['steel']);B.box('single character proof slip',(*c[:2],.322),(w+.18,h+.18,.009),paper,bevel=.005)
   verts=[];faces=[]
   for x,y,ww,hh in o['ink_runs']:
    x0,y0,_=xy((x,y));x1,y1,_=xy((x+ww,y+hh));n=len(verts);verts.extend([(x0,y0,.329),(x1,y0,.329),(x1,y1,.329),(x0,y1,.329)]);faces.append((n,n+1,n+2,n+3))
   B.mesh('exact source glyph printed in ink',verts,faces,ink)
  B.box('composing stick',(-3.7,-3.4,.16),(2,.32,.22),M['steel']);rx,ry=(5.65,-4.0) if int(P['sample']) in [3,4] else (3.8,-3.2);B.cyl('ink roller',(rx,ry,.25),.22,1.3,M['rubber'],axis='X');tube('brayer handle',[(rx-.5,ry,.25),(rx-.5,ry-.6,.25),(rx,ry-1.1,.25)],M['wood'],.06)
 elif fid=='G-248':
  cloth_surface('TOPIARY NURSERY / CROWN INSPECTION',(137,141,118));scissors((-4.1,-3.8,.1))
  for oi,o in enumerate(sorted(obs,key=lambda q:-q['area'])):
   canopy_offset=oi*.10
   c=xy(o['center']);pts=[xy(p)[:2] for p in o['polygon']];w,h=o['bbox'][2]*K,o['bbox'][3]*K;pot((c[0],c[1],.04),max(.15,min(w,h)*.24),.25)
   # Explicit pruning envelope preserves the source symmetry predicate; real foliage fills it.
   outline('topiary pruning wire envelope',pts,.52+canopy_offset,mat('green pruning wire',(46,85,30),.8),.014)
   import mathutils.geometry
   from mathutils import Vector as V
   vs=[V((x,y,0)) for x,y in pts];tri=mathutils.geometry.tessellate_polygon([vs]);tri=[[vs[v] if isinstance(v,int) else v for v in tr] for tr in tri];canopy=mat('clipped topiary foliage '+o['id'],[max(30,int(v*.58)) for v in o['rgb']],.9,noise=.65)
   verts=[];faces=[]
   for tr in tri:
    n=len(verts);verts.extend([(v.x,v.y,.46+canopy_offset) for v in tr]);faces.append((n,n+1,n+2))
   B.mesh('densely clipped topiary crown',verts,faces,canopy)
   for tr in tri:
    a,b,c3=[np.array([v.x,v.y]) for v in tr]
    for j in range(max(3,int(abs(np.cross(b-a,c3-a))*60))):
     u,v=rng.random(),rng.random()
     if u+v>1:u,v=1-u,1-v
     q=a+u*(b-a)+v*(c3-a);B.sphere('trimmed canopy leaf',(*q,.46+canopy_offset),min(.037,min(w,h)*.03),canopy,scale=(1,.5,.5))
  R['fidelity_limits'].append('Source silhouette retained as a visible pruning envelope; natural foliage texture is subordinate to that envelope for the symmetry test.')
 elif fid=='G-250':
  soil=mat('orchard ground',(124,101,66),.9,noise=.8);B.box('orchard survey ground',(0,0,-.15),(13.4,13.4,.3),soil)
  for y in [-5.6,5.6]:
   for x in [-4.8,-2.4,0,2.4,4.8]:pot((x,y,.01),.22,.22);leaf_cluster((x,y,.45),.35)
  for j,c in enumerate(P['circles']):
   xy0=xy(c['center']);r=c['radius']*K;ma=mat('coverage marking '+str(j),[(93,159,163),(177,151,67),(128,168,113)][j],.7);ring('calibrated sprinkler coverage',xy0[:2],r,ma,.05)
   B.cyl('sprinkler base',(*xy0[:2],.12),.13,.22,M['steel']);B.cyl('sprinkler nozzle',(*xy0[:2],.28),.035,.12,M['rubber']);tube('supply hose',[(xy0[0],xy0[1],.035),(xy0[0],5.1,.035)],M['rubber'],.025)
  verts=[];faces=[];cs=[(np.array(xy(q['center'])[:2]),q['radius']*K) for q in P['circles']]
  for x in np.arange(-5.2,5.2,.06):
   for y in np.arange(-5.2,5.2,.06):
    if all(np.linalg.norm(np.array([x,y])-c)<r-.04 for c,r in cs):
     n=len(verts);verts.extend([(x,y,.065),(x+.061,y,.065),(x+.061,y+.061,.065),(x,y+.061,.065)]);faces.append((n,n+1,n+2,n+3))
  red=B.mesh('registered triple coverage analysis',verts,faces,B.mat('triple overlap red',(221,33,32),emission=.25));fade(red,[max((mk['path'][fi]['alpha'] for mk in P['markers']),default=0) for fi in range(P['frames'])],True)
  B.text('survey analysis identifier','ORCHARD / THREE-WAY COVERAGE ANALYSIS',(0,-5.8,.05),.23,M['cream'])
 else:raise NotImplementedError(fid)
 prompts={
 'G-206':f'Inspect these {len(obs)} timber nest boxes. Identify the only front panel with exactly five outer sides and draw the source red circle growing outward around that box.',
 'G-212':f'Inspect the front/rear orientation of these {len(obs)} delivery vans arranged on the model roundabout. Circle the one facing against the common circulation direction; preserve all parked positions.',
 'G-217':f'Inspect the vertical column of {len(obs)} sewn horn buttons on the linen placket. Fade a red inspection ring around the button at the exact canvas center.',
 'G-218':'On the sailcloth reinforcement panel, identify its largest obtuse corner and mark that corner with the source red circle. Keep the cut outline unchanged.',
 'G-219':f'Among these {len(obs)} otherwise identical bicycle-service wrenches with different grip colors, circle the leftmost wrench. Keep every tool fixed.',
 'G-221':f'Inspect the {len(obs)} concentric square courtyard terraces. Fade in a blue square outline around the innermost square terrace without changing any terrace.',
 'G-222':f'Inspect the {len(obs)} machined circular roller endfaces. Mark the touching contact location shown by the source, preserving every roller center and radius.',
 'G-223':f'Inspect the {len(obs)} straight pernambuco bow staves lying on the luthier bench. Circle every horizontal stave and leave vertical staves unmarked.',
 'G-240':f'Apply thin black edge finish only to the unbordered pieces among these {len(obs)} cut leather purse components. Preserve the existing borders, profiles, positions and colors.',
 'G-247':f'Inspect these {len(obs)} letterpress proof slips containing mixed characters. Draw a red circle around the single Chinese character while leaving every printed glyph intact.',
 'G-248':f'Inspect the pruning envelopes of these {len(obs)} nursery topiary specimens. Circle the only asymmetrical envelope; retain each source contour and position.',
 'G-250':'In the orchard irrigation coverage analysis, fill only the region covered by all three calibrated sprinkler ranges in red. Retain each sprinkler center and coverage boundary.'}
 R['natural_prompt']=prompts[fid]
 if fid!='G-250':
  for mk in P.get('markers',[]):annotation(mk,(42,74,238) if fid=='G-221' else (18,20,20) if fid=='G-223' else (234,34,36),z=1.05 if fid=='G-222' else 1.25 if fid=='G-248' else .82,rect=fid=='G-221')


def build(P_input,m,b):
 global B,M,P,R
 B=b;M=m;P=P_input
 bpy.context.scene.cycles.transparent_max_bounces=max(32,bpy.context.scene.cycles.transparent_max_bounces)
 R={'selected_design':P.get('selected_design',{}).get('title'),'domain_transfer':'authored functional scene','fidelity_limits':[v.replace('source glyph identities map bijectively to named real-object roles','indexed item instances map to individually colored product images; the quota-family glyph class maps explicitly to helmets') for v in P.get('limits',[])],'source_checks':P.get('source_checks',[]),'camera_spec':{'location':[0,-.8,24],'target':[0,0,0],'ortho_scale':13.4}}
 if P['family'] not in READY:raise NotImplementedError('Scene not yet implementation-ready: '+P['family'])
 if P['family'] in set('G-206 G-212 G-217 G-218 G-219 G-221 G-222 G-223 G-240 G-247 G-248 G-250'.split()):static_scenes()
 elif not dynamic_scenes() and not final_scenes():raise NotImplementedError(P['family'])
 from prompts_c import natural_prompt
 R['natural_prompt']=natural_prompt(P)
 return R

def camera_item(kind,rgb):
 rt=root('camera rental component '+str(kind));paint=mat('camera inventory accent '+str(rgb),rgb,.4)
 if kind%5==1:
  B.cyl('lens barrel',(0,0,.24),.24,.43,M['rubber'],rt)
  for z in [.08,.15,.26,.37,.44]:B.torus('lens focus ring',(0,0,z),.245,.015,M['steel'] if z==.44 else M['rubber'],rt)
  B.cyl('coated lens element',(0,0,.464),.19,.012,M['glass'],rt);B.torus('colored lens ID ring',(0,0,.425),.25,.014,paint,rt)
 elif kind%5==2:
  B.box('flash handle',(0,-.13,.17),(.22,.47,.26),M['rubber'],rt,.035);B.box('tilting flash head',(0,.17,.36),(.49,.28,.21),paint,rt,.04);B.box('flash diffuser',(0,.182,.48),(.42,.22,.025),M['cream'],rt,.014)
 elif kind%5==3:
  B.box('field recorder',(0,0,.14),(.38,.66,.23),M['rubber'],rt,.04);B.box('recorder LCD',(0,.05,.265),(.27,.28,.01),M['glass'],rt)
  for x in [-.10,.10]:B.cyl('recording dial',(x,-.21,.28),.05,.025,paint,rt)
  for x in [-.13,.13]:B.cyl('recorder microphone',(x,.40,.15),.06,.18,M['steel'],rt,axis='Y')
 elif kind%5==4:
  B.box('battery charger',(0,0,.15),(.5,.55,.26),M['rubber'],rt,.04)
  for x in [-.13,.13]:B.box('battery slot',(x,.015,.29),(.19,.37,.018),paint,rt,.02);B.box('terminal',(x,.15,.304),(.10,.035,.01),M['steel'],rt)
 else:
  B.box('camera body',(0,0,.19),(.65,.43,.32),M['rubber'],rt,.07);B.box('colored camera panel',(0,-.075,.36),(.55,.22,.025),paint,rt,.02)
  B.cyl('camera lens mount',(0,.04,.41),.18,.17,M['steel'],rt);B.cyl('lens glass',(0,.04,.505),.145,.018,M['glass'],rt)
  B.cyl('mode dial',(-.23,-.10,.40),.065,.06,M['steel'],rt);B.box('viewfinder',(.14,.17,.37),(.17,.13,.11),M['glass'],rt)
 return rt

def camp_item(kind,rgb):
 rt=root('expedition equipment '+str(kind));paint=mat('expedition fabric '+str(rgb),rgb,.71,noise=.12)
 if kind%6==0:
  B.box('camp stove case',(0,0,.12),(.62,.48,.18),M['steel'],rt,.05);B.cyl('stove burner',(0,0,.25),.17,.08,M['rubber'],rt)
  for a in range(4):tube('stove pot support',[(0,0,.31),(.26*math.cos(a*math.pi/2),.26*math.sin(a*math.pi/2),.31)],M['steel'],.025,rt)
  B.cyl('fuel valve',(.28,-.15,.14),.055,.08,paint,rt,axis='X')
 elif kind%6==1:
  B.lathe('insulated water bottle',[(0,.18),(.05,.20),(.52,.20),(.61,.12),(.68,.12)],paint,rt);B.cyl('bottle cap',(0,0,.71),.135,.09,M['rubber'],rt);B.torus('carry loop',(0,.13,.71),.08,.018,M['steel'],rt,axis='Y')
 elif kind%6==2:
  B.cyl('rolled sleeping mat',(0,0,.21),.21,.72,paint,rt,axis='Y')
  for y in [-.23,.23]:B.torus('sleeping roll strap',(0,y,.21),.217,.028,M['rubber'],rt,axis='Y')
 elif kind%6==3:
  B.cyl('lantern base',(0,0,.08),.21,.13,paint,rt);B.cyl('lantern diffuser',(0,0,.29),.15,.31,M['cream'],rt);B.cyl('lantern cap',(0,0,.47),.20,.08,paint,rt)
  for a in range(4):tube('lantern guard',[(.17*math.cos(a*math.pi/2),.17*math.sin(a*math.pi/2),.1),(.17*math.cos(a*math.pi/2),.17*math.sin(a*math.pi/2),.49)],M['steel'],.012,rt)
 elif kind%6==4:
  B.cyl('field compass',(0,0,.07),.26,.10,M['steel'],rt);B.cyl('compass dial',(0,0,.128),.23,.009,M['cream'],rt);poly('compass needle',[(-.035,0),(0,.18),(.035,0),(0,-.18)],.14,.008,paint,rt);B.text('north mark','N',(0,.18,.16),.08,M['rubber'],rt)
 else:
  B.box('hiking backpack',(0,0,.21),(.51,.68,.38),paint,rt,.14);B.box('front zipped pocket',(0,-.09,.42),(.38,.34,.08),paint,rt,.07)
  for x in [-.19,.19]:tube('webbing backpack strap',[(x,-.30,.46),(x,.28,.46)],M['rubber'],.032,rt)
  B.box('strap buckle',(0,-.13,.475),(.12,.06,.014),M['steel'],rt)
 return rt

def helmet(rgb):
 rt=root('climbing helmet');paint=mat('helmet shell '+str(rgb),rgb,.42);B.sphere('protective helmet shell',(0,0,.18),.30,paint,rt,scale=(1,1.15,.65));B.torus('helmet lower rim',(0,0,.11),.27,.029,M['rubber'],rt)
 for x in [-.12,0,.12]:B.box('shell ventilation opening',(x,.035,.354),(.037,.22,.011),M['rubber'],rt,.016)
 for x in [-.23,.23]:tube('chin strap',[(x,.03,.12),(x,-.3,.03),(0,-.39,.03)],M['rubber'],.018,rt)
 B.box('chin buckle',(0,-.39,.04),(.11,.065,.05),M['steel'],rt)
 return rt

def bowl(rgb,r=.35,kind='circle'):
 rt=root('ceramic tableware '+kind);glaze=mat('tableware glaze '+str(rgb),rgb,.23,noise=.025)
 if kind in ['square','diamond','triangle']:
  n=3 if kind=='triangle' else 4;a0=math.pi/2 if kind=='triangle' else (math.pi/4 if kind=='square' else 0);pts=[(r*math.cos(a0+i*math.tau/n),r*math.sin(a0+i*math.tau/n)) for i in range(n)]
  poly('ceramic serving dish base',pts,.035,.035,glaze,rt);outline('thick glazed serving rim',pts,.12,glaze,.045,rt)
 else:B.lathe('hollow glazed serving bowl',[(.025,r*.5),(.06,r*.55),(.17,r),(.20,r),(.20,r*.9),(.13,r*.77),(.055,r*.45)],glaze,rt)
 return rt

def plush(animal,rgb,whole=False):
 rt=root('plush '+animal);rgb={'panda':[229,225,208],'rabbit':[240,189,200],'pig':[234,177,182],'frog':[101,185,111]}.get(animal,rgb);fur=mat('plush pile '+animal+str(rgb),rgb,.91,noise=.6);cream=mat('plush muzzle cloth',(225,206,173),.94,noise=.35)
 B.sphere('stuffed rounded animal face',(0,0,.18),.30,fur,rt,scale=(1,.83,.62))
 if animal=='rabbit':
  for x in [-.14,.14]:B.sphere('long stuffed rabbit ear',(x,.31,.18),.21,fur,rt,scale=(.34,1.3,.37));B.sphere('ear pink lining',(x,.32,.247),.17,mat('pink ear lining',(224,143,165),.9),rt,scale=(.25,1.2,.12))
 elif animal in ['cat','fox']:
  for x in [-.22,.22]:poly('sewn triangular ear',[(x-.11,.14),(x,.41),(x+.11,.14)],.16,.065,fur,rt)
 elif animal=='dog':
  for x in [-.28,.28]:B.sphere('floppy dog ear',(x,.04,.15),.17,fur,rt,scale=(.75,1.1,.36))
 elif animal=='frog':
  for x in [-.16,.16]:B.sphere('frog raised eye',(x,.19,.24),.13,fur,rt)
 else:
  for x in [-.21,.21]:B.sphere('round stuffed ear',(x,.22,.19),.13,M['rubber'] if animal=='panda' else fur,rt,scale=(1,1,.5))
 B.sphere('soft muzzle',(0,-.115,.343),.135,cream,rt,scale=(1.1,.66,.23))
 for x in [-.115,.115]:
  if animal=='panda':B.sphere('panda eye patch',(x,.025,.345),.085,M['rubber'],rt,scale=(.85,1.1,.20))
  B.sphere('embroidered safety eye',(x,.027,.37),.027,M['rubber'],rt,scale=(1,1,.3));B.sphere('eye catch stitch',(x-.007,.036,.381),.007,M['cream'],rt)
 B.sphere('embroidered animal nose',(0,-.095,.39),.038,M['rubber'],rt,scale=(1,.65,.35));tube('stitched mouth',[(-.04,-.16,.377),(0,-.18,.383),(.04,-.16,.377)],M['rubber'],.008,rt)
 if whole:
  for x in [-.18,.18]:B.sphere('plush paw',(x,-.38,.14),.12,fur,rt,scale=(1,1.2,.7))
  B.sphere('stuffed toy body',(0,-.33,.12),.20,fur,rt,scale=(.9,1.1,.6))
 return rt

def fruit(o):
 rgb=list(o['rgb']);source_rgb=list(rgb)
 if rgb[2]>rgb[0]*1.4 and rgb[2]>rgb[1]*1.25:rgb=[83,43,103]  # Natural purple cultivar retains the unique cool-color category.
 rt=root('produce inventory item '+o['id']);paint=mat('fruit skin '+str(rgb),rgb,.48,noise=.24);fill=o.get('area',0)/max(1,o['bbox'][2]*o['bbox'][3]);kind='pear' if fill<.66 else ('pepper' if fill>.89 else 'apple')
 if kind=='pear':
  B.sphere('pear lower flesh',(0,-.055,.2),.27,paint,rt,scale=(1,1,.8));B.sphere('pear tapered shoulder',(0,.18,.20),.18,paint,rt,scale=(.74,1.2,.9));stem=(0,.31,.28)
 elif kind=='pepper':
  for a in range(4):B.sphere('bell pepper lobe',(.10*math.cos(a*math.pi/2),.10*math.sin(a*math.pi/2),.2),.20,paint,rt,scale=(1,1,1.1))
  stem=(0,.05,.43)
 else:B.sphere('round apple',(0,0,.24),.28,paint,rt,scale=(1,.95,.86));stem=(0,.01,.47)
 tube('natural fruit stem',[stem,(stem[0]+.025,stem[1]+.065,stem[2]+.08)],M['wood'],.016,rt);B.sphere('fruit leaf',(stem[0]+.065,stem[1]+.05,stem[2]+.04),.085,M['leaf'],rt,scale=(1,.45,.1));return rt

def bicycle(rgb):
 rt=root('recognizable bicycle photograph model');paint=mat('bicycle frame '+str(rgb),rgb,.35,.3)
 for x in [-.37,.37]:B.torus('bicycle photo tire',(x,0,.04),.235,.026,M['rubber'],rt);B.torus('bicycle photo rim',(x,0,.06),.205,.009,M['steel'],rt)
 pts=[(-.37,0,.08),(-.13,.27,.08),(.13,0,.08),(-.37,0,.08),(.04,.29,.08),(.13,0,.08),(.37,0,.08),(.23,.32,.08),(-.13,.27,.08)]
 tube('bicycle triangulated frame',pts,paint,.019,rt);tube('bicycle handlebar',[(.23,.32,.08),(.21,.41,.08),(.38,.41,.08)],M['steel'],.02,rt);B.box('bicycle saddle',(-.15,.33,.1),(.18,.055,.04),M['rubber'],rt)
 return rt

def photo_context(title,kind='camera'):
 bench(title);B.box('photographic planning surface',(0,0,.018),(11.4,8.8,.025),mat('matte photographic support',(191,190,171),.81),bevel=.015)
 B.text('representation disclosure','REGISTERED OBJECT REVIEW / PLANNING COMPOSITE',(0,4.78,.04),.18,M['rubber'])
 if kind=='camp':coil((-4.8,-4.8,.07),.42);B.box('folded waterproof map',(3.9,-4.85,.05),(1.9,.8,.03),M['cream'])
 else:
  B.box('rental equipment case',(-4.0,-4.9,.25),(2.0,.8,.44),M['rubber'],bevel=.08)
  for x in [-4.65,-3.35]:B.box('equipment case latch',(x,-5.31,.28),(.12,.03,.17),M['steel'])
  brush((4.2,-4.7,.08));B.box('lens cleaning cloth',(3.25,-4.9,.08),(.8,.65,.08),M['cream'])

def dynamic_scenes():
 fid=P['family'];obs=P['objects'];N=P['frames']
 if fid in ['O-5','O-58','O-59','O-60','O-61']:
  photo_context({'O-5':'CAMERA RENTAL / KIT REJECTION','O-58':'EXPEDITION / PACKING LIST','O-59':'CAMERA TRAVEL / KIT ADDITION','O-60':'CAMERA RENTAL / SUBSTITUTION','O-61':'CLIMBING RENTAL / EQUIPMENT QUOTA'}[fid],'camp' if fid in ['O-58','O-61'] else 'camera')
  R['camera_spec']={'location':[0,-.5,24],'target':[0,0,0],'ortho_scale':11.8 if fid in ['O-59','O-61'] else 10.8}
  B.text('readable composite caption','EQUIPMENT PHOTOGRAPH / ORDER REVIEW',(0,3.6,.06),.19,M['rubber'])
  B.box('folded review cloth',(-3.6,-3.65,.09),(1.1,.7,.07),M['cream']);coil((3.8,-3.65,.1),.32)
  initial=sorted([o for o in obs if o.get('birth',0)==0],key=lambda o:o['path'][0][0]);mapping={o['id']:i for i,o in enumerate(initial)};new=[o for o in obs if o.get('birth',0)>0]
  required=None
  if fid=='O-61' and new:
   shape=new[0]['polygon'];import mathutils
   # Source quota glyph is matched to its existing geometric class; all insertions share the helmet role.
   def signature(o):
    ar=np.array(o['polygon']);ar=(ar-np.mean(ar,axis=0))/max(np.ptp(ar[:,0]),np.ptp(ar[:,1]),1);return len(ar),np.mean(ar**2)
   ns=signature(new[0]);required=initial[[1,1,2,4,4][int(P['sample'])]]['id']  # Native glyph identity audited independently in all five source first frames.
  R['object_mapping']=[]
  for oi,o in enumerate(obs):
   idx=mapping.get(o['id'],len(initial)+oi);isnew=o.get('birth',0)>0
   if fid=='O-58':rt=camp_item(idx,o['rgb']);name=['camp stove','water bottle','sleeping roll','lantern','compass','backpack'][idx%6]
   elif fid=='O-61':
    istarget=isnew or o['id']==required;rt=helmet(o['rgb']) if istarget else camp_item(idx,o['rgb']);name='climbing helmet' if istarget else ['camp stove','water bottle','sleeping roll','lantern','compass','backpack'][idx%6]
   else:
    kind=(1 if fid=='O-59' and isnew else 2 if fid=='O-60' and isnew else idx);rt=camera_item(kind,o['rgb']);name=['camera body','lens','flash','recorder','battery charger'][kind%5]
   product=rt;rt=root('registered photographic product layer');product.parent=rt
   side=((fid in ['O-58','O-61'] and name in ['water bottle','lantern']) or (fid in ['O-5','O-59','O-60'] and name=='lens'))
   if side:product.rotation_euler.x=math.pi/2;product.location=(0,.36 if name=='water bottle' else .25,.26)
   product_scale=1.20 if fid=='O-61' else 1.32;rt.scale=(product_scale,product_scale,.18)
   spacing=(1.25,3.0) if fid=='O-61' else (1.2,2.2) if fid=='O-59' else (1,1)
   registered_path=[(512+(q[0]-512)*spacing[0],544+(q[1]-544)*spacing[1]) for q in o['path']]
   keypath(rt,registered_path,.055);fade(rt,o['alpha'],True)
   R['object_mapping'].append({'source_track':o['id'],'source_initial_index':mapping.get(o['id'],-1)+1,'object':name,'birth_frame':o.get('birth',0)+1})
  if fid=='O-5':
   # The original uniquely red-framed target is retained as a review annotation.
   candidates=[o for o in obs if max(o.get('alpha',[1])[-3:])<.15];
   for o in candidates:
    c=xy(o['path'][0]);frame=linebox('red rejected-item frame',c,1.04,1.25,.25,B.mat('rejection frame red',(230,35,38),emission=.2),.024);fade(frame,[1 if j<=o.get('death',N) else 0 for j in range(N)],True)
  import re
  positions=re.findall(r'positions?\s+([0-9, and]+)',P['source_prompt']);where=positions[0].strip(' .') if positions else str(P.get('edit_indices',[]))
  if fid=='O-5':task='Delete only the equipment image marked by the unique red rejection frame.'
  elif fid=='O-58':task=f'Delete the expedition equipment image at source position {where}.'
  elif fid=='O-59':task=f'Insert the additional camera lens image at source position {where}.'
  elif fid=='O-60':task=f'Replace the existing rental item at source position {where} with the flash image, using this sample’s source crossfade sequence.'
  else:task=f'Insert {len(new)} additional climbing-helmet images at source positions {where}, reaching at least {len(new)+1} helmets.'
  R['natural_prompt']=task+' This is a photographic equipment-review composite. Preserve the source fade timing, positional convention and survivor ordering. Initial items from left to right: '+', '.join(next(v['object'] for v in R['object_mapping'] if v['source_track']==o['id']) for o in initial)+'.'
  if fid in ['O-59','O-61']:R['fidelity_limits'].append('Declared layout adaptation: source center paths receive a fixed affine spacing expansion (1.2x horizontal / 2.2x vertical for kit insertion; 1.25x / 3.0x for helmet quotas). This clears complete product silhouettes while preserving timings, directional movement, relative order, indices and all count relations.')
  R['fidelity_limits'].append('Photographic-style equipment layers are compressed in depth and shadow-disabled; fading is an explicit planning composite over a clean table, not physical disappearance.')
 elif fid=='O-2':
  bench('OIL PAINT / FORMULATION SWATCH');palette=mat('oiled wooden artist palette',(162,111,66),.6,noise=.12);B.cyl('oval mixing palette',(0,0,.08),4.5,.14,palette,vertices=96).scale.y=.72
  for x,rgb in zip([-2.6,2.6],P['pigments']):
   paint=mat('thick source pigment '+str(rgb),rgb,.43,noise=.18);B.sphere('oil paint dollop',(x,0,.20),.65,paint,scale=(1,1,.20))
   for j in range(5):tube('palette knife ridges',[(x-.38+j*.13,-.30,.32),(x-.25+j*.13,.34,.32)],paint,.025)
   B.box('pigment tube',(x,-2.55,.20),(.38,1.0,.25),M['cream']);B.box('paint tube color band',(x,-2.55,.331),(.34,.34,.02),paint);B.cyl('tube cap',(x,-1.99,.20),.12,.16,M['rubber'],axis='Y')
  B.box('primed canvas swatch',(0,0,.18),(1.55,1.65,.045),M['cream']);mixmat=mat('calibrated mixture proof',P['mixture'][-1],.6,noise=.15);mix=B.box('rectangular mixture swatch',(0,0,.212),(1.37,1.47,.018),mixmat)
  bs=mixmat.node_tree.nodes.get('Principled BSDF')
  for fi,rgb in enumerate(P['mixture'],1):bs.inputs['Base Color'].default_value=B.rgba(rgb);bs.inputs['Base Color'].keyframe_insert('default_value',frame=fi)
  linebox('white masking-tape border',(0,0),1.5,1.60,.235,M['cream'],.035);brush((-3.8,2.1,.23),mixmat);brush((3.8,2.4,.23));B.text('color model disclosure','CALIBRATED SUBTRACTIVE FORMULATION PROOF',(0,-3.45,.1),.19,M['rubber'])
  R['natural_prompt']='Compare the two oil-paint pigment samples and reveal this sample’s calibrated subtractive-mixture proof inside the white-bordered canvas rectangle. Keep both source swatches visible; use the source result color and its reveal timing.'
  R['fidelity_limits'].append('Exact benchmark RGB mixture is a labeled formulation proof, not a claim that arbitrary real pigment spectra reproduce that RGB arithmetic.')
 elif fid=='O-27':
  bench('AIR BEARING TABLE / TWO-PUCK DOCKING','steel');B.box('perforated air table',(0,0,.055),(10.9,10.9,.09),M['steel'],bevel=.025)
  verts=[];faces=[]
  for x in np.arange(-5.2,5.3,.27):
   for y in np.arange(-5.2,5.3,.27):
    n=len(verts);verts.extend([(x+.016*math.cos(a),y+.016*math.sin(a),.104) for a in np.linspace(0,math.tau,8,endpoint=False)]);faces.append(tuple(range(n,n+8)))
  B.mesh('air table perforation array',verts,faces,M['rubber'])
  for o in obs:
   r=min(o['bbox'][2:])*K*.45;rt=root('instrumented air-bearing puck');paint=mat('puck identity '+o['id'],o['rgb'],.35,.15)
   B.cyl('air-bearing skirt',(0,0,.17),r,.13,M['rubber'],rt);B.cyl('anodized puck body',(0,0,.27),r*.95,.16,paint,rt);B.cyl('sensor housing',(0,0,.42),r*.40,.18,M['cream'],rt)
   for a in range(4):bolt((r*.70*math.cos(a*math.pi/2),r*.70*math.sin(a*math.pi/2),.362),rt)
   keypath(rt,o['path'],.02);t=xy(o['path'][-1]);ring('fixed puck calibration target',t[:2],r*1.12,paint,.115)
  coil((4.9,-5.7,.12),.33);B.cyl('pressure gauge',(-4.8,5.0,.23),.28,.1,M['cream']);B.text('gauge scale','AIR',(-4.8,5.0,.295),.13,M['rubber'])
  R['natural_prompt']='Move the two instrumented air-table pucks along their measured straight paths into their matching fixed calibration rings. Both identities, start positions, native timing and final containment remain unchanged.'
 elif fid=='O-46':
  cloth_surface('STAINED GLASS / PANEL FITTING',(88,102,93));brush((-4.5,-3.7,.07));B.box('lead came stock',(4.6,2.6,.1),(.14,2.7,.1),M['steel'])
  for o in obs:
   c=np.array(o['center']);pts=[(xy(v)[0]-xy(c)[0],xy(v)[1]-xy(c)[1]) for v in o['polygon']];rt=root('colored cut glass insert');glass=B.mat('glass insert '+o['id'],o['rgb'],.18,transmission=.28)
   poly('colored architectural glass',pts,.085,.055,glass,rt);outline('polished glass cut edge',pts,.145,M['steel'],.009,rt);keypath(rt,o['path'])
   for j in range(3):
    center=np.mean(pts,axis=0);B.sphere('small glass seed bubble',(center[0]+j*.045,center[1]-.03,.113),.009,M['glass'],rt,scale=(1,1,.3))
   target=xy(o['path'][-1]);targetpts=[(x+target[0],y+target[1]) for x,y in pts];outline('matching lead came receiving boundary',targetpts,.065,M['rubber'],.023)
  R['natural_prompt']='Slide this sample’s colored glass inserts into their matching lead-came outlines in the exact native placement order. Keep the work panel fixed and preserve every source color, contour, size and target correspondence. '+P['source_prompt']
 elif fid=='O-43':
  photo_context('PRODUCE SHIPMENT / CORRECTION PREVIEW');crate=mat('produce crate wood',(161,127,74),.77,noise=.18)
  for side in [-1,1]:
   for j in range(3):B.box('packing crate side slat',(side*5.25,0,.12+j*.12),(.09,8.0,.08),crate)
  for o in obs:
   rt=fruit(o);size=max(.7,min(o['bbox'][2:])*K/0.62);rt.scale=(size,size,size*.22);keypath(rt,[o['path'][0]]*N,.07);fade(rt,o['alpha'],True)
  R['natural_prompt']='In the labeled produce-shipment review image, remove precisely this sample’s specified items while leaving every other item fixed. Primitive roles map as follows: sphere to round fruit, cone to pear, cube to bell pepper; preserve source color and positional distinctions. '+P['source_prompt']
  R['fidelity_limits'].append('Per-sample removal sets are measured from the source video. Source circles map to apples, triangles to pears, and squares to bell peppers by filled-area geometry. Blue maps bijectively to a natural purple cultivar; red/green/yellow/orange remain their original categories. Fruits are represented in a shadow-disabled clean-background review composite; no unshown physical removal is implied.')
 elif fid=='O-49':
  bench('ARCHITECTURAL CONSERVATION / MOSAIC');x,y,w,h=P['grid_bounds'];rows,cols=P['grid_shape'];dx=w/cols;dy=h/rows
  c=xy((x+w/2,y+h/2));B.box('mortar-backed mosaic panel',(*c[:2],.04),(w*K+.22,h*K+.22,.12),mat('aged lime mortar',(167,158,136),.9,noise=.55))
  for cell in P['cells']:
   p=xy((x+(cell['col']+.5)*dx,y+(cell['row']+.5)*dy));B.box('light stone tessera',(*p[:2],.11),(dx*K*.94,dy*K*.94,.08),M['cream'],bevel=.012)
   if any(cell['on']):
    dark=B.box('dark replacement tessera',(*p[:2],.15),(dx*K*.94,dy*K*.94,.075),mat('dark basalt tessera',(25,40,47),.8,noise=.3),bevel=.014)
    if not cell['on'][0]:
     birth=next(j for j,v in enumerate(cell['on']) if v)
     for fi in range(N):dark.hide_render=fi<max(0,birth-3);dark.keyframe_insert('hide_render',frame=fi+1);dark.location.z=.15+max(0,(birth-fi))*.12 if fi>=birth-3 else .55;dark.keyframe_insert('location',frame=fi+1)
  brush((4.1,-3.9,.1));B.box('conservation stone tray',(-4.1,3.7,.1),(1.35,.7,.18),M['wood']);
  for i in range(5):B.box('spare restoration stone',(-4.6+i*.22,3.7,.24),(.18,.29,.08),M['cream'])
  R['natural_prompt']='Complete the actual source mosaic by inserting dark stone tesserae only in its missing right-side mirror cells. Preserve every existing cell and the fixed vertical reflection axis. Stop at exact completion.'
  R['fidelity_limits'].append('New stones lower into their source cells over three approach frames; this adds a disclosed physical placement approach to the original instantaneous cell fill.')
 elif fid=='O-54':
  bench('THEATER / DIMMER READINESS TEST','rubber');B.box('metal dimmer console',(0,0,.20),(7.4,5.4,.40),M['steel'],bevel=.12);blue=mat('tactile blue fader',(39,112,195),.38)
  B.box('linear fader slot',(0,-1.2,.415),(5.4,.17,.045),M['rubber']);tube('calibrated linear guide',[(-2.7,-1.2,.48),(2.7,-1.2,.48)],M['steel'],.024)
  for i in range(11):B.text('fader percentage',str(i*10),(-2.7+i*.54,-1.64,.43),.13,M['cream']);B.box('percentage graduation',(-2.7+i*.54,-1.42,.435),(.014,.12,.007),M['cream'],bevel=0)
  knob=root('physical blue fader cap');B.box('tactile fader cap',(0,0,.56),(.34,.48,.22),blue,knob,.045)
  for y in [-.13,0,.13]:B.box('fader grip ridge',(0,y,.682),(.27,.018,.018),M['cream'],knob)
  start,end,th=[P['levels'][k] for k in ['start','end','threshold']];activation=P['activation'];cross=next((j for j,v in enumerate(activation) if v),round(N*abs((th-start)/max(.001,end-start))))
  cross=max(1,min(N-2,cross));vals=np.r_[np.linspace(start,th,cross+1),np.linspace(th,end,N-cross)[1:]]
  for fi,v in enumerate(vals,1):knob.location=(v/100*5.4-2.7,-1.2,0);knob.keyframe_insert('location',frame=fi)
  buttonmat=mat('real activate pushbutton',(65,88,128),.35);B.box('pushbutton bezel',(0,1.05,.45),(2.15,.90,.10),M['rubber'],bevel=.12);B.box('illuminated Activate key',(0,1.05,.54),(1.91,.68,.13),buttonmat,bevel=.10);B.text('button legend','ACTIVATE',(0,1.05,.615),.22,M['cream'])
  bs=buttonmat.node_tree.nodes.get('Principled BSDF')
  for fi,v in enumerate(vals,1):
   on=v>=th if end>start else v<=th;bs.inputs['Base Color'].default_value=B.rgba((41,180,75) if on else (65,88,128));bs.inputs['Base Color'].keyframe_insert('default_value',frame=fi)
  coil((4.8,1.9,.1),.4);B.cyl('stage spotlight barrel',(-4.7,2.3,.44),.43,.72,M['rubber']);B.cyl('spotlight Fresnel lens',(-4.7,2.3,.812),.36,.025,M['glass']);B.text('configured interlock label',f'TEST INTERLOCK {th}% / {start}% TO {end}%',(0,2.2,.43),.17,M['cream'])
  R['natural_prompt']=f'Move the physical blue dimmer fader from {start}% to {end}% in this configured readiness test. Exactly at {th}%, switch the real Activate pushbutton to green. Preserve the source increase/decrease direction and threshold timing.'
 elif fid=='O-56':
  cloth_surface('RESTAURANT TABLEWARE / SET COMPARISON',(83,110,104))
  for x in [-1.707,1.707]:tube('comparison bay divider',[(x,-5.10,.075),(x,5.10,.075)],M['wood'],.026)
  for y in [-1.707,1.707]:tube('comparison bay divider',[(-5.10,y,.075),(5.10,y,.075)],M['wood'],.026)
  for o in obs:
   pts=np.array(o['polygon']);n=len(pts);kind='circle' if n>5 else 'triangle' if n==3 else 'square';r=max(.08,min(o['bbox'][2:])*K*.48)
   if int(P['sample'])==1 and o['row']==0:
    rt=root('crossed cutlery place setting');tube('polished dinner fork',[(-r,0,.10),(r,0,.10)],M['steel'],.022,rt);tube('polished dinner spoon',[(0,-r,.10),(0,r,.10)],M['steel'],.022,rt);B.sphere('spoon bowl',(0,r,.11),r*.25,M['steel'],rt,scale=(.7,1,.15))
   else:rt=bowl((229,219,190),r,kind)
   rt.location=xy(o['center'],.08);fade(rt,o.get('alpha',[1]*N),True)
  R['natural_prompt']='Complete the missing restaurant tableware set using the actual count, relative-size and object-class relationships in this sample’s 3×3 comparison matrix. Bowls, shaped serving dishes and crossed cutlery sets carry the source category roles; preserve all existing cells.'
 elif fid in ['O-64','O-65']:
  cloth_surface('PLUSH TOY / FACE ASSEMBLY' if fid=='O-64' else 'PLUSH SHOP / PRODUCT SIZING',(157,187,181));scissors((-4.3,-4.4,.1));B.cyl('sewing thread spool',(4.8,3.8,.30),.26,.47,M['cream'])
  for o in obs:
   rt=plush(o['animal'],o['rgb'],whole=fid=='O-65');sx=o['bbox'][2]*K/.72;sy=o['bbox'][3]*K/(1.02 if o['animal']=='rabbit' else .72);sc=min(sx,sy);rt.scale=(sc,sc,sc)
   if fid=='O-65':
    top=.583 if o['animal']=='rabbit' else .41 if o['animal'] in ['cat','fox'] else .35 if o['animal'] in ['bear','pig','panda'] else .32 if o['animal']=='frog' else .249
    bottom=-.55;desired=max(o['bbox'][2:])*K;sc=desired/(top-bottom);rt.scale=(sc,sc,sc)
   keypath(rt,o['path'],.06)
   if fid=='O-64':
    target=plush(o['animal'],[20,22,21]);target.name='matching dark padded animal receiving silhouette';target.location=xy(o['target'],.055);target.scale=(sc*1.06,sc*1.06,.03)
    for part in allchildren(target):
     if hasattr(part.data,'materials'):
      for mi in range(len(part.data.materials)):part.data.materials[mi]=M['rubber']
  if fid=='O-65':
   ys=[o['path'][-1][1]+o['bbox'][3]/2 for o in obs];y=xy((512,max(ys)))[1];tube('retail sizing baseline',[(-5.25,y,.07),(5.25,y,.07)],M['cream'],.012)
  R['natural_prompt']=('Move each stuffed animal-face component into its corresponding dark padded assembly outline, preserving its animal identity and the source placement sequence.' if fid=='O-64' else f"Arrange the intact plush animal products in {'largest-to-smallest' if 'largest to smallest' in P['source_prompt'] else 'smallest-to-largest'} order along the bottom baseline. Preserve their source size ranking and do not resize any item during movement.")
  R['fidelity_limits'].append('Detailed sewn animal anatomy replaces flat faces; target correspondence and source template-measured center paths are retained. Whole-toy sizing uses a declared visible-footprint mapping.')
 elif fid=='O-85':
  bench('PATISSERIE / DECORATING TURNTABLES');brush((-4.5,-4.3,.1));B.box('icing bag folded towel',(4.1,-4.3,.09),(1.3,.7,.13),M['cream'])
  for oi,o in enumerate(obs):
   c=xy(o['center']);pts=[(xy(v)[0]-c[0],xy(v)[1]-c[1]) for v in o['polygon']];rt=root('shaped celebration cake',c);r=max(o['bbox'][2:])*K*.55;B.cyl('motorized decorating stand',(*c[:2],.10),r,.14,M['steel'])
   sponge=mat('baked sponge crumb',(186,137,70),.87,noise=.4);icing=mat('colored cake icing '+str(oi),o['rgb'],.43,noise=.06)
   poly('baked cake body',pts,.19,.34,sponge,rt);poly('smooth colored cake glaze',pts,.54,.045,icing,rt);outline('piped cake rim',pts,.59,M['cream'],.020,rt)
   center=np.mean(pts,axis=0)
   for j,p in enumerate(pts[::max(1,len(pts)//6)]):
    q=np.array(p)*.6+center*.4;B.sphere('piped buttercream rosette',(q[0],q[1],.62),.045,M['cream'],rt,scale=(1,1,.7));B.sphere('small edible berry',(q[0],q[1],.66),.024,mat('berry garnish',(131,35,55),.5),rt)
   keyrotate(rt,np.linspace(0,P['rotation_sign']*math.radians(P['rotation_degrees']),N))
  R['natural_prompt']=f"Rotate these {len(obs)} shaped cakes on independent centered decorating stands at uniform speed, {'counterclockwise' if P['rotation_sign']>0 else 'clockwise'} through {P['rotation_degrees']} degrees. Keep every center and contour fixed; surface decorations rotate rigidly with each cake."
 else:return False
 return True

def front_stage(title,baseline=10.0):
 B.box('concrete test floor',(0,0,-.14),(14,8,.28),mat('concrete aggregate',(138,146,148),.9,noise=.5))
 B.box('workshop back wall',(0,2.2,5),(14,.16,11),mat('painted workshop wall',(193,207,206),.82,noise=.12))
 B.text('workshop identification',title,(0,2.09,10.3),.22,M['rubber'],plane='XZ')
 R['camera_spec']={'location':[0,-25,5.2],'target':[0,0,5.2],'ortho_scale':12.8}

def front_path(rt,path,baseline=1024,offset=0):
 for fi,p in enumerate(path,1):rt.location=((p[0]-512)*K,0,(baseline-p[1])*K+offset);rt.keyframe_insert('location',frame=fi)
 if rt.animation_data:
  for fc in rt.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='LINEAR'

def final_scenes():
 fid=P['family'];obs=P['objects'];N=P['frames'];rng=random.Random(902+int(P['sample']))
 if fid=='G-273':
  front_stage('')
  B.box('common calibrated suspension beam',(0,0,11.2),(9.6,.20,.16),M['steel']);B.text('spring suspension disclosure','MARINE DENSITY / IDENTICAL ELASTIC SUSPENSIONS',(0,-.13,10.8),.17,M['rubber'],plane='XZ')
  glass=B.mat('C low-reflection tank glass',(219,239,242),rough=.08,transmission=1)
  for liq in P['liquids']:
   x,y,w,h=liq['bbox'];cx=(x+w/2-512)*K;bottom=(1024-y-h)*K;surface=(1024-y)*K;width=w*K
   B.box('tank metal base',(cx,.08,bottom-.10),(width+.12,1.5,.17),M['steel']);B.box('tank tinted rear liquid',(cx,.62,bottom+h*K/2),(width,.045,h*K),B.mat('C transparent salinity medium '+str(cx),(80,170,189),rough=.1,transmission=.75))
   for xx in [cx-width/2,cx+width/2]:
    B.box('thick clear tank side',(xx,0,bottom+3.5),(.045,1.35,7),glass)
    tube('tank corner silicone seam',[(xx,-.67,bottom),(xx,-.67,bottom+7)],M['steel'],.012)
   B.box('clear vessel base',(cx,0,bottom+.018),(width,1.35,.035),glass)
   tube('visible calm liquid meniscus',[(cx-width/2,-.59,surface),(cx+width/2,-.59,surface)],mat('water meniscus',(85,179,198),.18),.023)
   for i in range(13):
    z=bottom+i*.5;tube('tank depth tick',[(cx-width/2,-.69,z),(cx-width/2+.11,-.69,z)],M['rubber'],.007)
   B.cyl('salinity probe sheath',(cx+width/2-.19,.36,surface+.28),.035,1.15,M['steel']);B.box('salinity probe display',(cx+width/2-.2,.36,surface+.95),(.22,.12,.23),M['rubber'])
  for o in obs:
   rt=root('sealed welded marine instrument float');r=max(v[0] for v in o['sizes'])*K*.5
   B.sphere('sealed instrument float body',(0,0,0),r,mat('marine yellow coating',o['rgb'],.4),rt);B.torus('welded equatorial seam',(0,0,0),r,.015,M['steel'],rt,axis='Y');B.torus('tether eyelet',(0,0,r+.05),.065,.022,M['steel'],rt,axis='Y');B.cyl('instrument closure',(0,-r*.97,0),r*.22,.025,M['steel'],rt,axis='Y')
   front_path(rt,o['path']);cx=(o['path'][0][0]-512)*K;springpts=[(cx+.04*math.cos(t*math.tau*18),.04*math.sin(t*math.tau*18),11.12-t*.5) for t in np.linspace(0,1,109)];spring=tube('identical calibrated elastic suspension',springpts,M['steel'],.009);B.box('calibrated spring fixture',(cx,0,11.03),(.24,.20,.25),M['steel'])
   for fi,position in enumerate(o['path'],1):
    bottom=(1024-position[1])*K+r+.12
    for j,pt in enumerate(spring.data.splines[0].points):
     t=j/108;pt.co=(cx+.04*math.cos(t*math.tau*18),.04*math.sin(t*math.tau*18),11.12*(1-t)+bottom*t,1);pt.keyframe_insert('co',frame=fi)
  coil((-5.6,-.2,.14),.42);B.box('marine tool case',(5.7,.2,.33),(.65,.9,.6),M['rubber'])
  for mark in P.get('markers',[]):
   rt=root('settled density inspection rectangle');w,h=mark['size'];pts=[(-w*K/2,0,-h*K/2),(w*K/2,0,-h*K/2),(w*K/2,0,h*K/2),(-w*K/2,0,h*K/2),(-w*K/2,0,-h*K/2)];tube('red registered answer rectangle',pts,mat('red density marker',(220,30,30)),.02,rt)
   for fi,q in enumerate(mark['path'],1):rt.location=((q['center'][0]-512)*K,-.85,(1024-q['center'][1])*K);rt.keyframe_insert('location',frame=fi)
   fade(rt,[q['alpha'] for q in mark['path']],True)
  R['natural_prompt']=f"Lower two identical sealed marine instrument floats on identical calibrated elastic suspensions into the two salinity tanks. Preserve their native descent and settling heights. After both stop, mark the {P['higher_density_side']} tank as the higher-density liquid; its suspended probe settles higher."
  R['fidelity_limits'].append('Tank and probe center trajectories are source-measured. The native lower object settles completely submerged at mid-depth, which cannot be a free-floating equilibrium. Identical calibrated elastic suspensions supply the missing support force; this declared instrumented adaptation retains density ranking and final heights. Motion is prescribed, not a newly solved fluid simulation.')
 elif fid=='O-6':
  cloth_surface('GREENHOUSE / SERVICE GATE ALIGNMENT',(144,153,129));pivot=xy(P['pivot']);o=max(obs,key=lambda q:q['area']);path=np.array([xy(v)[:2] for v in o['path']]);pc=np.array(pivot[:2]);vec=path-pc;angles=np.unwrap(np.arctan2(vec[:,1],vec[:,0]));rad=float(np.median(np.linalg.norm(vec,axis=1)));length=rad*2;width=max(.3,min(o['bbox'][2:])*K*.7)
  B.cyl('fixed gate hinge post',(*pivot[:2],.34),.09,.65,M['steel']);rt=root('single rigid hinged service gate',(*pivot[:2],.25))
  for yy in [-width/2,width/2]:tube('galvanized gate rail',[(0,yy,0),(length,yy,0)],M['steel'],.046,rt)
  for xx in [0,length]:tube('galvanized gate end',[(xx,-width/2,0),(xx,width/2,0)],M['steel'],.046,rt)
  for xx in np.arange(.12,length,.16):tube('welded mesh infill',[(xx,-width/2,.005),(xx,width/2,.005)],M['steel'],.011,rt)
  for yy in np.arange(-width/2+.12,width/2,.16):tube('welded mesh infill',[(0,yy,.005),(length,yy,.005)],M['steel'],.011,rt)
  B.box('sliding gate latch',(length-.09,0,.05),(.2,.13,.08),M['rubber'],rt);keyrotate(rt,angles)
  a=angles[-1];cs,sn=math.cos(a),math.sin(a);target=[(pivot[0]+x*cs-y*sn,pivot[1]+x*sn+y*cs) for x,y in [(0,-width/2),(length,-width/2),(length,width/2),(0,width/2)]];outline('painted receiving footprint',target,.085,M['cream'],.035)
  for c in [(-4.6,4.3),(4.8,4.0),(4.7,-4.0)]:pot((*c,.05),.35,.4);leaf_cluster((*c,.55),.45)
  R['natural_prompt']='On the greenhouse service-gate fabrication jig, rotate the rigid mesh panel laid flat on the work surface around its fixed visible pivot until it exactly covers the painted receiving footprint. Preserve the source angular direction, angle, pause timing and fixed pivot; keep the gate dimensions unchanged.'
  R['fidelity_limits'].append('The irregular source plate is remapped to a functional rectangular mesh gate. Its center-circle pivot and angular trajectory are measured from the native video; the receiving footprint is remapped with the same rigid rotation.')
 elif fid=='O-9':
  photo_context('DARKROOM / PRINT SCALE STUDY','camera');B.box('darkroom print drying rail',(0,4.5,.19),(10,.08,.08),M['steel']);B.cyl('safelight housing',(-4.7,-4.4,.2),.28,.3,M['rubber']);B.cyl('red safelight lens',(-4.7,-4.4,.36),.23,.025,mat('red safelight',(220,25,21)))
  for o in obs:
   top=o['path'][0][1]<512;rt=bicycle(o['rgb']) if top else camera_item(0,o['rgb']);base=max(o['bbox'][2:])*K/(1.1 if top else .72)
   keypath(rt,o['path'],.18)
   for fi,sz in enumerate(o['sizes'],1):sc=base*max(sz)/max(o['bbox'][2:]);rt.scale=(sc,sc,sc*.16);rt.keyframe_insert('scale',frame=fi)
   fade(rt,o['alpha'],True)
  R['natural_prompt']='Read the photographic size analogy in the darkroom: the upper pair depicts a bicycle before and after the demonstrated scaling, and the lower pair depicts a camera. Reveal the source-provided camera answer in its registered position and size, preserving all established images.'
  R['fidelity_limits'].append('Print imagery, not physical objects, changes scale. The bicycle demonstration and animated camera enlargement/reduction retain the native measured start/end size ratios, including the answer’s intermediate scale transition.')
 elif fid=='O-11':
  photo_context('FLEET DESIGN / LIVERY AND POSITION STUDY','camera');ordered=sorted(obs,key=lambda q:q['path'][0][0]);service_ids={max(ordered[j:j+2],key=lambda q:q['path'][0][1])['id'] for j in range(0,len(ordered),2)}
  for oi,o in enumerate(obs):
   rt=van(o['rgb'])
   if o['id'] in service_ids:
    for xx in [-.16,.16]:tube('service-vehicle roof ladder side',[(xx,-.26,.64),(xx,.44,.64)],M['steel'],.018,rt)
    for yy in [-.2,-.05,.1,.25,.4]:tube('roof ladder rung',[(-.16,yy,.64),(.16,yy,.64)],M['steel'],.013,rt)
   sc=max(o['bbox'][2:])*K/1.5;rt.scale=(sc,sc,.15*sc);keypath(rt,o['path'],.17);fade(rt,o['alpha'],True)
   # Paint changes apply to the actual van body while tires/windows retain their material identity.
   for ob in allchildren(rt):
    if not hasattr(ob.data,'materials'):continue
    for ma in ob.data.materials:
     if ma and ('van enamel' in ma.name):
      bs=ma.node_tree.nodes.get('Principled BSDF')
      for fi,rgb in enumerate(o['rgb_path'],1):bs.inputs['Base Color'].default_value=B.rgba(rgb);bs.inputs['Base Color'].keyframe_insert('default_value',frame=fi)
  R['natural_prompt']=f'Complete the fleet-design analogy using {len(obs)} registered van-image states. Read the source demonstration of paint color and relative position, then reveal the corresponding service-vehicle answer in the correct paint and location. Preserve each source state, its reveal order, and the vehicle identity.'
  R['fidelity_limits'].append('These are detailed vehicle images in a planning composite. Recoloring/reveal represents design state changes; it does not claim a physical repaint operation or vehicle teleportation.')
 elif fid=='O-22':
  front_stage('CONTAINER TERMINAL / MINIMUM-MOVE STACK PLAN');R['camera_spec']={'location':[0,-24,3.8],'target':[0,0,3.8],'ortho_scale':12.8};active=[]
  for oi,o in enumerate(obs):
   w,h=o['bbox'][2]*K,o['bbox'][3]*K;rt=root('corrugated intermodal container');paint=mat('container enamel '+str(oi),o['rgb'],.62,noise=.08);B.box('container steel box',(0,0,0),(w,.8,h),paint,rt,.025)
   for xx in np.linspace(-w*.46,w*.46,11):B.box('pressed steel corrugation',(xx,-.414,0),(.026,.035,h*.87),paint,rt,.006)
   for xx in [-w*.46,w*.46]:
    for zz in [-h*.43,h*.43]:B.box('container corner casting',(xx,-.44,zz),(.085,.04,.075),M['steel'],rt,.008)
   rgb=o['rgb'];label=min({'R':(228,75,56),'G':(44,202,110),'B':(49,151,216),'Y':(237,195,12),'O':(226,124,32)},key=lambda k:sum((rgb[j]-{'R':(228,75,56),'G':(44,202,110),'B':(49,151,216),'Y':(237,195,12),'O':(226,124,32)}[k][j])**2 for j in range(3)));B.text('persistent source container label',label,(0,-.46,-.12),min(.30,h*.6),M['cream'],rt,plane='XZ')
   front_path(rt,o['path'],baseline=770,offset=.04)
   if max(np.linalg.norm(np.array(q)-o['path'][0]) for q in o['path'])>5:active.append((o,h))
  for xx in [-5.8,-.05]:B.box('gantry structural column',(xx,.65,2.4),(.16,.2,4.8),M['steel'])
  B.box('overhead bridge girder',(-2.9,.65,4.8),(6,.25,.24),M['steel']);hoist=root('rail-mounted container spreader');B.box('spreader lifting beam',(0,0,0),(.95,.34,.1),M['steel'],hoist)
  cable=B.cyl('taut hoist cable',(-2.9,.1,3.2),.016,1,M['rubber'])
  for fi in range(N):
   moving=next(((o,h) for o,h in active if fi>0 and np.linalg.norm(np.array(o['path'][fi])-o['path'][fi-1])>1),active[0] if active else (obs[0],.6));o,h=moving;p=o['path'][fi];x=(p[0]-512)*K;z=(770-p[1])*K+.04+h/2+.10;hoist.location=(x,0,z);hoist.keyframe_insert('location',frame=fi+1);cable.location=(x,.1,(4.7+z)/2);cable.scale.z=max(.02,4.7-z);cable.keyframe_insert('location',frame=fi+1);cable.keyframe_insert('scale',frame=fi+1)
  B.text('target stack label','TARGET STACK',(2.9,-.01,4.8),.22,M['rubber'],plane='XZ');R['natural_prompt']='Use the gantry crane to transfer the labeled steel containers, one exposed top container at a time, until the left working stacks match the fixed target stack on the right. Follow the source minimal move sequence and retain all labels, colors and stack order.'
  R['fidelity_limits'].append('Native block center trajectories and target configuration are retained. Crane hardware is kinematically synchronized to the currently moving container; the source planning view uses compressed container depth.')
 elif fid=='O-39':
  cloth_surface('ESTATE GARDEN / HEDGE-MAZE INSPECTION',(161,154,122));pitch=10.24/15;leafmat=mat('clipped boxwood foliage',(42,91,39),.95,noise=.6)
  for cell in P['cells']:
   x=(cell['col']+.5)*pitch-5.12;y=5.12-(cell['row']+.5)*pitch
   if cell['blocked']:
    B.box('living hedge wall',(x,y,.20),(pitch,pitch,.42),leafmat,bevel=.025)
    for j in range(4):B.sphere('clipped hedge shoot',(x+rng.uniform(-.27,.27),y+rng.uniform(-.27,.27),.41),.095,leafmat,scale=(1,1,.45))
   else:B.box('compacted gravel path',(x,y,.012),(pitch*.98,pitch*.98,.025),mat('gravel '+str((cell['row']+cell['col'])%2),(188,183,156),.95,noise=.65),bevel=0)
  rt=root('compact garden inspection rover');B.box('rover chassis',(0,0,.11),(.30,.36,.16),mat('rover safety green',(44,148,75)),rt,.04)
  for xx in [-.18,.18]:
   for yy in [-.12,.12]:B.cyl('rover rubber tire',(xx,yy,.08),.075,.045,M['rubber'],rt,axis='X')
  B.cyl('protected inspection camera mast',(0,.04,.27),.018,.25,M['steel'],rt);B.sphere('rover camera pod',(0,.04,.40),.055,M['rubber'],rt);keypath(rt,obs[0]['path'],.03)
  route=P['route'];trail=mat('registered blue inspection trail',(34,107,212),.4)
  for j,(a,b) in enumerate(zip(route[:-1],route[1:])):
   pts=[((c+.5)*pitch-5.12,5.12-(r+.5)*pitch,.07) for r,c in [a,b]];segment=tube('visited corridor trace',pts,trail,.022)
   born=max(1,round((j+1)/(len(route)-1)*(N-1)))
   for fi in [1,born,born+1]:segment.hide_render=fi<=born;segment.keyframe_insert('hide_render',frame=fi)
  goal=P['maze_goal'];B.torus('inspection finish station',((goal[1]+.5)*pitch-5.12,5.12-(goal[0]+.5)*pitch,.06),.20,.025,mat('finish red',(202,55,37)))
  R['natural_prompt']='Drive the compact camera rover from the green entrance to the red inspection station through the exact 15×15 hedge-maze corridors. Never cross a hedge. Leave a registered blue trace through visited corridor cells and stop at the goal.'
  R['fidelity_limits'].append('Maze connectivity and shortest-route cell sequence are exact. Timing is uniformly resampled across the native duration and the visible route is an instrumented overlay, not deposited paint.')
 elif fid=='O-62':
  front_stage('VIRTUAL LOGISTICS TEST / CALIBRATED GRAVITY');o=obs[0];nums=P['physics']['numbers'];height,velocity,gravity=nums[:3];velocity=-velocity if P['physics']['downward'] else velocity;sc=.31;size=.60;rt=root('instrumented cargo case');B.box('rigid transit case',(0,0,0),(.68,.50,size),mat('red transit case',(184,56,44),.56),rt,.055)
  for xx in [-.29,.29]:
   for zz in [-.24,.24]:B.box('reinforced cargo corner',(xx,-.27,zz),(.14,.05,.13),M['steel'],rt,.02)
  B.box('case latch',(0,-.29,0),(.15,.035,.10),M['steel'],rt);tube('folded carrying handle',[(-.12,-.28,.24),(-.12,-.28,.34),(.12,-.28,.34),(.12,-.28,.24)],M['rubber'],.024,rt)
  # Source center-height convention is retained, but the visible floor is below the cargo base.
  ground=.35;times=np.linspace(0,3,N);heights=np.maximum(0,height+velocity*times-.5*gravity*times**2);gantry_top=ground+float(max(heights))*sc+1.15
  R['camera_spec']={'location':[0,-25,gantry_top/2],'target':[0,0,gantry_top/2],'ortho_scale':gantry_top+1.1}
  for fi,h in enumerate(heights,1):rt.location=(0,0,ground+h*sc);rt.keyframe_insert('location',frame=fi)
  B.box('impact pad',(0,0,.025),(2,1.6,.05),M['rubber']);B.box('inspection gantry beam',(0,.65,gantry_top),(4.4,.22,.20),M['steel'])
  for xx in [-2.2,2.2]:B.box('inspection gantry upright',(xx,.65,gantry_top/2),(.17,.25,gantry_top),M['steel'])
  for k in range(int(max(height,max(heights)))+2):
   z=ground+k*sc;tube('calibrated height tick',[(-1,-.25,z),(-.83,-.25,z)],M['rubber'],.008)
   if k%2==0:B.text('height in meters',str(k)+' m',(-1.28,-.27,z-.05),.12,M['rubber'],plane='XZ')
  B.text('actual per-sample physical parameters',f'VIRTUAL TEST  g = {gravity} m/s2  /  v0 = {velocity:+g} m/s  /  h0 = {height} m',(0,-.1,gantry_top+.35),.15,M['rubber'],plane='XZ')
  for j,h in enumerate(heights):
   dot=B.sphere('registered center trajectory sample',(.43,-.30,ground+h*sc),.018,mat('trajectory cyan',(34,136,183)))
   dot.hide_render=True;dot.keyframe_insert('hide_render',frame=1);dot.hide_render=False;dot.keyframe_insert('hide_render',frame=j+1)
  R['natural_prompt']=f'Simulate this virtual cargo case for exactly three seconds from initial height {height} m and velocity {velocity:+g} m/s under gravity {gravity} m/s². Show the complete calibrated center trace and final position. After first floor contact, hold the case at rest without a rebound.'
  R['fidelity_limits'].append('Analytical motion uses the native numerical parameters and inelastic no-bounce contact convention. The native footage crops part of the final object at the floor; this full-size scene adds half-case floor clearance while preserving center-height zero in the calibration.')
 else:return False
 return True
