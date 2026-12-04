"""Chosen bakery/paving, baggage and pool-maintenance scenes."""
import math
import numpy as np
import bpy
import __main__ as r

def sorting(P,m,b):
 paving=P['design_id']=='G-3-06';surface=m['wood'];b.box('landscape sample workbench' if paving else 'maple bakery counter',(0,0,-.15),(12.6,12.6,.3),surface)
 roots=[];heights=[]
 for i,o in enumerate(P['objects']):
  root=b.empty('sample '+o['id']);roots.append(root);w,h=np.array(o['size'])*.01;size=max(w,h);heights.append(size*.22 if not paving else .12)
  tint=r.color('sample wrapping or concrete pigment '+str(i),o['rgb'],.7 if paving else .52,noise=.48 if paving else .1)
  if o['shape']=='disc':pts=[(w*.5*math.cos(a),h*.5*math.sin(a)) for a in np.linspace(0,math.tau,64,endpoint=False)]
  elif o['shape']=='triangle':pts=[(-w*.5,-h*.5),(w*.5,-h*.5),(0,h*.5)]
  else:pts=[(-w*.5,-h*.5),(w*.5,-h*.5),(w*.5,h*.5),(-w*.5,h*.5)]
  if paving:
   nodes=tint.node_tree.nodes;links=tint.node_tree.links
   grain=nodes.new('ShaderNodeTexNoise');grain.inputs['Scale'].default_value=42;grain.inputs['Detail'].default_value=5
   pigment=nodes.new('ShaderNodeValToRGB');pigment.color_ramp.elements[0].position=.18;pigment.color_ramp.elements[0].color=b.rgba(tuple(int(v*.54) for v in o['rgb']));pigment.color_ramp.elements[1].position=.82;pigment.color_ramp.elements[1].color=b.rgba(tuple(min(255,int(v*.88+29)) for v in o['rgb']))
   links.new(grain.outputs['Fac'],pigment.inputs['Fac']);links.new(pigment.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
   stone=r.poly('cast concrete paving sample',pts,0,.12,tint,root);bev=stone.modifiers.new('small casting edge radius','BEVEL');bev.width=.012;bev.segments=2
   # Sparse mineral chips and tiny pores, all fully within the functional paving surface.
   rng=np.random.default_rng(221+i)
   for j in range(90):
    x,y=rng.uniform(-w*.28,w*.28),rng.uniform(-h*.2,h*.2)
    if o['shape']=='triangle':x*=.55
    b.sphere('exposed aggregate fleck',(float(x),float(y),.121),size*.007,m['floor'],root,scale=(1,.75,.25))
  else:
   crust=r.color('golden baked crust '+str(i),(167,98,36),.79,noise=.40)
   nodes=crust.node_tree.nodes;links=crust.node_tree.links;tex=nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=5;tex.inputs['Detail'].default_value=4;ram=nodes.new('ShaderNodeValToRGB');ram.color_ramp.elements[0].position=.2;ram.color_ramp.elements[0].color=b.rgba((105,49,16));ram.color_ramp.elements[1].position=.8;ram.color_ramp.elements[1].color=b.rgba((222,158,77));links.new(tex.outputs['Fac'],ram.inputs['Fac']);links.new(ram.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
   # Colored fitted paper cradle carries source color identity while bread remains naturally brown.
   r.poly('folded colored bakery paper',pts,0,.07,tint,root)
   if o['shape']=='disc':
    b.sphere('round sourdough loaf',(0,0,size*.18),size*.45,crust,root,scale=(1,1,.52))
    for y in [-.15,0,.15]:r.rail('bread scoring seam',[(-w*.24,h*y,size*.39),(w*.24,h*y+.05,size*.39)],m['cream'],size*.01,root)
   elif o['shape']=='triangle':
    r.poly('triangular focaccia wedge',[(x*.86,y*.86) for x,y in pts],.07,size*.20,crust,root)
    for x in [-.13,0,.13]:b.sphere('focaccia oil dimple',(w*x,-h*.1,size*.275),size*.02,m['wood'],root,scale=(1,1,.15))
   else:
    b.box('rectangular sandwich loaf',(0,0,size*.17),(w*.87,h*.87,size*.30),crust,root,.10)
    for y in [-.22,0,.22]:r.rail('loaf proofing score',[(-w*.24,h*y-.05,size*.326),(0,h*y+.02,size*.331),(w*.24,h*y+.1,size*.326)],m['cream'],size*.009,root)
   for side in [-1,1]:b.box('folded color-coded paper band',(side*w*.44,0,size*.16),(w*.065,h*.8,size*.19),tint,root,.008)
 # One visible padded pick-and-place head handles intact objects with collision-free clearance.
 gripper=b.empty('overhead sample soft gripper');b.cyl('gripper actuator',(0,0,.43),.065,.50,m['steel'],gripper)
 b.box('gripper yoke',(0,0,.19),(.38,.12,.10),m['steel'],gripper)
 for x in [-.19,.19]:b.box('soft gripping finger',(x,0,.06),(.06,.16,.22),m['rubber'],gripper)
 steps=P['frames'];order=P['placement_order'];assert len(order)==6
 for i,o in enumerate(P['objects']):
  root=roots[i];start=12+order.index(i)*12;end=start+12;a=r.xy(o['path'][0]);z=r.xy(o['path'][-1]);lift=1.0
  for f,loc in [(1,a),(start,a),(start+3,(a[0],a[1],lift)),(end-3,(z[0],z[1],lift)),(end,z),(steps,z)]:root.location=loc;root.keyframe_insert('location',frame=f)
  ht=heights[i];scl=max(o['size'])*.01
  for f,loc in [(start,(a[0],a[1],ht+.2)),(start+3,(a[0],a[1],lift+ht+.2)),(end-3,(z[0],z[1],lift+ht+.2)),(end,(z[0],z[1],ht+.2))]:
   gripper.location=loc;gripper.scale=(scl*1.5,scl,scl);gripper.keyframe_insert('location',frame=f);gripper.keyframe_insert('scale',frame=f)
 gripper.location=(0,5.6,1.6);gripper.keyframe_insert('location',frame=1);gripper.keyframe_insert('location',frame=steps)
 for root in roots+[gripper]:
  for fc in root.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='LINEAR'
 if paving:
  for i in range(3):
   b.box('damp planting media tray',(3.4+i,-5.55,.17),(.8,.8,.32),m['rubber']);b.box('moist soil',(3.4+i,-5.55,.34),(.70,.70,.035),m['soil'])
  b.box('trowel wooden handle',(-4.8,3.3,.12),(.13,.8,.13),m['wood']);r.poly('trowel steel blade',[(-5.0,3.7),(-4.6,3.7),(-4.63,4.25),(-4.8,4.45),(-4.98,4.25)],.07,.035,m['steel'])
  b.text('sample station name','LANDSCAPE MATERIALS',(0,5.5,.02),.25,m['rubber'])
 else:
  for i in range(9):r.rail('cooling rack bar',[(-4.9,-4.8+i*.1,.15),(-3.5,-4.8+i*.1,.15)],m['steel'],.012)
  b.box('bakers peel',(-4.7,3.7,.05),(.7,1.0,.06),m['wood']);b.box('peel handle',(-4.7,4.75,.05),(.12,1.3,.06),m['wood'])
  for x in [-.7,.7]:b.box('open delivery carton side',(4.2+x,-3.8,.28),(.04,1.1,.55),r.color('cardboard',(162,121,76),.86))
  b.box('carton floor',(4.2,-3.8,.04),(1.4,1.1,.08),m['wood'])
  b.text('bakery dispatch legend','BAKERY / ORDER PREPARATION',(0,5.5,.02),.23,m['rubber'])
 return {'motion_adaptation':'Sequential visible soft-gripper pick/place replaces crossing abstract slides, retaining all initial/final positions, identities and size order.','placement_order':order,'design_id':P['design_id']}

def suitcase(P,m,b):
 b.box('baggage facility slab',(0,0,-.14),(13.4,13.4,.28),m['floor'],bevel=0)
 moving=next(o for o in P['objects'] if o['moving']);path=moving['path'];ys=r.xy(path[0])[1];lo=min(r.xy(p)[0] for p in path)-.8;hi=max(r.xy(p)[0] for p in path)+.8
 b.box('alignment conveyor steel frame',((lo+hi)/2,ys,.035),(hi-lo,1.42,.12),m['steel'])
 b.box('black rubber belt',((lo+hi)/2,ys,.11),(hi-lo-.06,1.33,.035),m['rubber'],bevel=.01)
 for x in np.arange(lo+.07,hi-.05,.085):b.box('conveyor slat seam',(float(x),ys,.132),(.008,1.28,.004),m['steel'],bevel=0)
 for oi,o in enumerate(P['objects']):
  c=r.xy(o['center']);tint=r.color('luggage shell '+str(oi),o['rgb'],.30)
  root=b.empty('complete luggage case');w,h=np.array(o['bbox'][2:])*.01;w=max(.70,min(w,1.35));h=max(.8,min(h,1.4));z=.15 if o['moving'] else .01
  b.box('ribbed hard shell suitcase',(0,0,z+.17),(w,h,.33),tint,root,.11)
  r.curve_loop('case zipper seam',[(-w*.49,-h*.47),(w*.49,-h*.47),(w*.49,h*.47),(-w*.49,h*.47)],z+.18,m['rubber'],.014,root)
  for x in np.linspace(-w*.33,w*.33,6):b.box('molded shell rib',(float(x),0,z+.342),(.025,h*.66,.016),tint,root,.008)
  for x in [-w*.37,w*.37]:b.cyl('suitcase wheel',(x,h*.51,z+.09),.065,.07,m['rubber'],root,axis='X')
  b.box('carry handle',(0,-h*.5,z+.21),(w*.31,.055,.08),m['rubber'],root)
  b.box('luggage tag',(w*.27,-h*.31,z+.365),(.14,.23,.006),m['cream'],root)
  if o['moving']:
   r.animate(root,path);r.curve_loop('green tracking annotation',[(-w*.6,-h*.62),(w*.6,-h*.62),(w*.6,h*.62),(-w*.6,h*.62)],z+.39,b.mat('tracking green',(0,198,0),emission=.6),.022,root)
  else:root.location=c
  if o['reference']:
   pts=[]
   for j in range(10):a=math.pi/2+j*math.pi/5;rr=.22 if j%2==0 else .09;pts.append((rr*math.cos(a),rr*math.sin(a)))
   r.poly('fixed red inspection star',pts,z+.36,.006,r.color('inspection red',(245,18,20)),root)
 for x in [-5.7,5.7]:
  for y in [-4,0,4]:r.cabinet((x,y,0),(.65,1.35,.5),m['cream'],m)
 b.text('baggage station legend','BAGGAGE / ALIGNMENT INSPECTION',(0,5.6,.02),.24,m['rubber'])
 return {'tracking':'Source target center path retained; green box follows the projected suitcase envelope.'}

def pool(P,m,b):
 # Build full pool deck and submerged tiled working area with obstacles matching the source graph.
 b.box('pool foundation',(0,0,-.2),(13.4,13.4,.40),m['floor'],bevel=0)
 for cell in P['cells']:
  x=(cell['col']-4.5)*1.024;y=(4.5-cell['row'])*1.024;rgb=cell['rgb'];colored=max(rgb)-min(rgb)>65
  tile=r.color('pool ceramic '+str(rgb),rgb if colored else (162,202,206),.32)
  b.box('pool floor tile',(x,y,-.015),(1.0,1.0,.03),tile,bevel=.006)
  if cell['blocked']:
   b.box('heavy maintenance crate',(x,y,.20),(.72,.72,.40),m['steel'],bevel=.02)
   for j in range(7):b.box('drain grate slot',(x-.26+j*.086,y,.405),(.038,.57,.005),m['rubber'],bevel=0)
   b.text('maintenance X','X',(x,y,.417),.36,m['cream'])
 for x in [-5.35,5.35]:b.box('pool side wall',(x,0,.13),(.30,10.95,.56),m['cream'])
 for y in [-5.35,5.35]:b.box('pool end wall',(0,y,.13),(10.95,.30,.56),m['cream'])
 water=b.mat('pool clear water',(218,242,244),.028,transmission=1);water.node_tree.nodes.get('Principled BSDF').inputs['IOR'].default_value=1.333
 b.box('submerged pool surface',(0,0,.42),(10.35,10.35,.025),water,bevel=0)
 ob=P['objects'][0];root=b.empty('tracked pool cleaner');paint=r.color('pool cleaner shell',ob['rgb'],.35)
 b.box('cleaner motor shell',(0,0,.18),(.48,.62,.23),paint,root,.08)
 for x in [-.27,.27]:
  b.box('rubber crawler track',(x,0,.105),(.10,.62,.17),m['rubber'],root,.07)
  for y in np.linspace(-.23,.23,8):b.box('track tread',(x,float(y),.196),(.12,.025,.025),m['rubber'],root)
 b.cyl('front cleaning brush',(0,-.34,.08),.083,.53,m['cream'],root,axis='X')
 for x in np.linspace(-.23,.23,10):b.cyl('brush fin',(float(x),-.34,.08),.096,.013,m['rubber'],root,axis='X')
 b.box('service handle',(0,0,.32),(.28,.07,.08),m['steel'],root)
 r.animate(root,ob['path'])
 for f in range(1,P['frames']+1):
  # Holonomic source motions are realized as short point turns followed by tracked travel.
  prev=max(0,f-2);nxt=min(P['frames']-1,f);d=np.array(ob['path'][nxt])-ob['path'][prev]
  if np.linalg.norm(d)>0:root.rotation_euler.z=math.atan2(-d[1],d[0])+math.pi/2
  root.keyframe_insert('rotation_euler',frame=f)
 b.cyl('tether reel',(-5.75,4.0,.33),.28,.26,m['rubber'],axis='X')
 for y in [-4.6,-4.1]:b.cyl('pool ladder handrail',(-5.1,y,.50),.035,1.1,m['steel'],axis='X')
 b.text('pool maintenance legend','POOL / MAINTENANCE ROUTE',(0,5.77,.03),.23,m['rubber'])
 return {'underwater_scene':True,'blocked_cells':[[c['row'],c['col']] for c in P['cells'] if c['blocked']],'motion':'Source orthogonal centers retained; track orientation follows travel.'}

def build(P,m,b):
 if P['family']=='G-3':return sorting(P,m,b)
 if P['family']=='G-8':return suitcase(P,m,b)
 if P['family']=='G-15':return pool(P,m,b)
 raise ValueError(P['family'])
