"""Selected-design Blender scenes. GPU only; inputs preserve source task state."""
import argparse,json,math,sys,itertools,time,hashlib
from pathlib import Path
import bpy,numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import render_designs as b
b.empty=b.root
P=None;ANIM=[];REPORT={};K=.01

def xy(p,z=0):return ((p[0]-512)*K,(512-p[1])*K,z)
def poly(name,pts,z,depth,mat,parent=None):
 n=len(pts);verts=[(*p,z+dz) for dz in [0,depth] for p in pts];faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
 return b.mesh(name,verts,faces,mat,parent)
def rail(name,pts,mat,r=.014,parent=None):return b.tube(name,pts,r,mat,parent)
def color(name,rgb,rough=.42,metal=0,noise=.05):return b.mat(name,rgb,rough,metal,noise=noise)
def animate(obj,path):
 for f,pt in enumerate(path,1):obj.location=xy(pt);obj.keyframe_insert('location',frame=f)
 for fc in obj.animation_data.action.fcurves:
  for k in fc.keyframe_points:k.interpolation='LINEAR'
def curve_loop(name,pts,z,mat,r=.016,parent=None):return rail(name,[(x,y,z) for x,y in pts+[pts[0]]],mat,r,parent)
def material_set():
 return {'steel':color('brushed marine stainless',(160,170,172),.29,.75),'rubber':color('vulcanized rubber',(21,27,29),.78,noise=.14),'cream':color('ivory powder coat',(217,221,206),.4),'glass':color('smoked blue glazing',(37,62,75),.16,.36),'wood':b.pbr('Wood062',(128,92,57),.6),'floor':b.pbr('Concrete034',(150,151,143),.6),'green':color('inspection green',(0,198,0),.3),'leaf':color('living foliage',(35,88,29),.73),'soil':color('wet potting compost',(49,36,24),.9,noise=.65)}
def screw(loc,m,parent=None):b.cyl('stainless fastener',loc,.014,.006,m,parent,vertices=12)
def cabinet(loc,size,paint,m,parent=None):
 w,h,z=size;b.box('equipment cabinet',(*loc[:2],loc[2]+z/2),size,paint,parent,.035)
 b.box('inset cabinet door',(loc[0],loc[1]-.005,loc[2]+z+.01),(w*.88,h*.87,.025),paint,parent,.012)
 for x in [-w*.4,w*.4]:
  for y in [-h*.4,h*.4]:screw((loc[0]+x,loc[1]+y,loc[2]+z+.03),m['steel'],parent)
 b.box('recessed handle',(loc[0]+w*.27,loc[1],loc[2]+z+.045),(.035,h*.26,.035),m['rubber'],parent)
def rope(loc,radius,m):
 pts=[]
 for t in np.linspace(0,math.tau*3,100):
  r=radius*(.55+.45*t/(math.tau*3));pts.append((loc[0]+r*math.cos(t),loc[1]+r*math.sin(t),loc[2]))
 rail('coiled service cable',pts,m,.024)
def basin(m):
 b.box('basin base',(0,0,-.29),(10.9,10.9,.34),m['floor'],bevel=.07)
 for x in [-5.4,5.4]:b.box('wet concrete basin coping',(x,0,-.04),(.42,11.35,.28),m['floor'])
 for y in [-5.4,5.4]:b.box('wet concrete basin coping',(0,y,-.04),(11.35,.42,.28),m['floor'])
 floor=color('pale blue basin lining',(145,182,181),.58,noise=.025);b.box('shallow basin floor',(0,0,-.13),(10.4,10.4,.04),floor,bevel=0)
 water=b.mat('clear still water',(216,239,237),.035,transmission=1)
 bs=water.node_tree.nodes.get('Principled BSDF');bs.inputs['IOR'].default_value=1.333
 b.box('still water surface',(0,0,-.06),(10.36,10.36,.035),water,bevel=0)
 for i in range(10):
  b.box('dock plank',(-5.87,-4.5+i,.035),(.55,.96,.12),m['wood'],bevel=.01)
 for i in range(21):
  b.box('basin ruler tick',(-5.14,-4.8+i*.48,.103),(.13 if i%5==0 else .075,.014,.004),m['rubber'],bevel=0)
 cabinet((5.76,3.8,.02),(.68,1.0,.34),m['cream'],m);rope((-5.82,3.6,.13),.25,m['rubber'])
 b.text('basin identification','COASTAL SYSTEMS / DOCKING TANK',(0,5.48,.12),.17,m['rubber'])
 for y in [-3.2,2.9]:
  b.cyl('stainless mooring bollard',(-5.34,y,.26),.055,.35,m['steel'])
  b.cyl('bollard crossbar',(-5.34,y,.37),.04,.25,m['steel'],axis='X')
def boat(ob,m):
 root=b.empty('autonomous harbor boat '+ob['id']);paint=color('hull enamel '+ob['id'],ob['rgb'],.28)
 outline=[(-.63,0),(-.44,-.34),(.46,-.34),(.59,-.24),(.59,.24),(.46,.34),(-.44,.34)]
 hull=poly('painted shaped hull',outline,-.07,.21,paint,root);be=hull.modifiers.new('rolled hull edge','BEVEL');be.width=.025;be.segments=3
 poly('rubber gunwale',[(x*1.01,y*1.035) for x,y in outline],.095,.038,m['rubber'],root)
 poly('non slip deck',[(x*.93,y*.9) for x,y in outline],.137,.025,paint,root)
 b.box('wheelhouse',(.04,0,.275),(.48,.43,.25),m['cream'],root,.04)
 b.box('colored wheelhouse roof',(.04,0,.414),(.55,.49,.045),paint,root,.025)
 for y in [-.221,.221]:
  for x in [-.095,.06,.21]:b.box('cab light glazing',(x,y,.295),(.105,.012,.12),m['glass'],root,.003)
 b.box('front windscreen',(-.205,0,.295),(.013,.34,.13),m['glass'],root,.006)
 b.box('rear service hatch',(.405,0,.178),(.22,.27,.025),m['cream'],root,.012)
 b.box('hatch inset',(.405,0,.197),(.16,.20,.016),m['rubber'],root,.008)
 for y in [-.36,.36]:
  for x in [-.28,.38]:b.cyl('rubber side fender',(x,y,.09),.053,.19,m['rubber'],root,vertices=20)
 for y in [-.265,.265]:
  pts=[(-.46,y,.28),(-.32,y,.28)]
  for x in [-.46,-.32]:rail('bow rail stanchion',[(x,y,.16),(x,y,.28)],m['steel'],.008,root)
  rail('bow safety rail',pts,m['steel'],.008,root)
 b.cyl('sensor mast',(.07,0,.51),.011,.19,m['steel'],root,vertices=12)
 b.cyl('navigation sensor',(.07,0,.62),.035,.04,m['cream'],root)
 for x in [-.42,.43]:
  for y in [-.12,.12]:screw((x,y,.19),m['steel'],root)
 # Four azimuth thrusters explain controlled lateral motion without rigid hull rotation.
 for x in [-.34,.34]:
  for y in [-.18,.18]:b.cyl('underwater azimuth thruster',(x,y,-.08),.055,.07,m['rubber'],root)
 heading=np.array(ob['path'][-1])-ob['path'][0];root.rotation_euler.z=math.atan2(-heading[1],heading[0])+math.pi
 return root

def harbor(m):
 basin(m);obs=P['objects'];best=(-1,None)
 for order in itertools.permutations(range(len(obs))):
  poses=np.array([o['path'][0] for o in obs]);clear=1e9
  for idx in order:
   for pt in obs[idx]['path']:
    poses[idx]=pt;clear=min(clear,min(np.linalg.norm(poses[a]-poses[b]) for a,b in itertools.combinations(range(len(obs)),2)))
  if clear>best[0]:best=clear,order
 assert best[0]>145,'Boat transit clearance is insufficient'
 total=8+len(obs)*P['frames']+8;P['render_frames']=total
 for i,ob in enumerate(obs):
  c=xy(ob['target']);b.box('flush submerged berth plaque',(c[0],c[1],-.108),(.68,.68,.012),m['cream'],bevel=.025)
  pts=[xy(p)[:2] for p in ob['star']];poly('fixed colored star target',pts,-.099,.002,color('star '+str(i),ob['rgb'],.5))
  root=boat(ob,m);slot=best[1].index(i);start=8+slot*P['frames'];path=[ob['path'][0]]*start+ob['path']+[ob['path'][-1]]*(total-start-P['frames']);animate(root,path)
 REPORT['timing_adaptation']='Departures staggered to prevent hull collisions; original straight paths and matching target centers retained.';REPORT['minimum_center_clearance_source_px']=float(best[0]);REPORT['departure_order']=list(best[1])

def car(m,ob):
 root=b.empty('service vehicle');paint=color('car body paint',ob['rgb'],.24,.2)
 # A complete car on four motorized wheel dollies; body envelope is independent of source square geometry.
 b.box('car sill',(0,0,.23),(.78,1.36,.25),paint,root,.12)
 b.box('passenger greenhouse',(0,.015,.43),(.64,.69,.30),m['glass'],root,.13)
 b.box('painted roof',(0,.04,.59),(.62,.48,.035),paint,root,.04)
 b.box('bonnet',(0,-.47,.37),(.73,.35,.045),paint,root,.04)
 b.box('boot lid',(0,.55,.37),(.72,.23,.04),paint,root,.03)
 for x in [-.405,.405]:
  for y in [-.45,.44]:
   b.cyl('car tire',(x,y,.18),.145,.10,m['rubber'],root,axis='X')
   b.cyl('wheel alloy hub',(x*1.12,y,.18),.085,.014,m['steel'],root,axis='X')
   b.box('motorized wheel dolly',(x,y,.055),(.25,.36,.09),m['steel'],root,.025)
   for yy in [-.1,.1]:b.cyl('dolly omni roller',(x,y+yy,.023),.035,.20,m['rubber'],root,axis='X')
  b.box('door handle',(x,.04,.37),(.026,.1,.025),m['steel'],root)
  b.box('side mirror',(x*1.18,-.18,.45),(.13,.085,.06),paint,root)
 for x in [-.25,.25]:b.box('headlamp',(x,-.682,.27),(.19,.019,.07),m['cream'],root)
 b.box('front grille',(0,-.692,.19),(.35,.02,.07),m['rubber'],root)
 b.box('rear bumper',(0,.70,.17),(.67,.025,.06),m['rubber'],root)
 animate(root,ob['path']);return root

def workshop(m):
 b.box('polished workshop slab',(0,0,-.12),(13.5,13.5,.24),m['floor'],bevel=0)
 for a in range(-6,7,2):
  rail('expansion joint',[(-6.3,a,.005),(6.3,a,.005)],m['rubber'],.008)
 for x in [-5.6,5.6]:
  b.box('lift pedestal',(x,.5,.5),(.32,.4,1.0),m['steel'])
  for y in [-4.8,4.8]:cabinet((x,y,0),(.6,.6,.7),m['cream'],m)
 b.text('workshop floor stencil','VEHICLE CALIBRATION',(0,5.6,.015),.28,m['rubber'])
 for o in P['objects']:
  if o['moving']:
   root=car(m,o);green=b.mat('tracking overlay',(0,198,0),emission=.8)
   pts=[(-.57,-.81),(.57,-.81),(.57,.81),(-.57,.81)]
   border=curve_loop('green camera tracking box',pts,.72,green,.022,root)
   REPORT['tracking']='Green rectangle follows the complete vehicle envelope; source center path retained.'
  else:
   c=xy(o['center']);paint=color('stationary object '+str(c),o['rgb'],.44)
   w,h=o['bbox'][2]*K,o['bbox'][3]*K
   if o['reference']:
    cabinet(c,(w,h,.30),paint,m)
    star=[]
    for j in range(10):
     r=.21 if j%2==0 else .09;a=math.pi/2+j*math.pi/5;star.append((c[0]+r*math.cos(a),c[1]+r*math.sin(a)))
    poly('fixed red star',star,.334,.006,color('red reference star',(246,22,20),.42))
   elif abs(w-h)<.08 and o['rgb'][0]>180 and o['rgb'][1]<140:
    b.cyl('air hose reel',(*c[:2],.13),w/2,.24,paint)
    for rr in np.linspace(.12,w*.44,5):b.torus('coiled pneumatic hose',(*c[:2],.264),rr,.022,m['rubber'])
   else:cabinet(c,(w,h,.22),paint,m)


def slate_scene(m):
 b.box('roofers staging deck',(0,0,-.18),(13,13,.34),m['wood'])
 slatebase=b.pbr('Concrete033',(65,74,79),2)
 for row in range(5):
  for col in range(10):
   b.box('installed overlapping roof slate',(-5.4+col*1.15,-5.85+row*.3,-.012),(1.1,.54,.045),slatebase,bevel=.01)
 for reg in P['regions']:
  pts=[xy(pt)[:2] for pt in reg['polygon']]
  mat=color('rubber inspection mat '+str(reg['center']),(95,104,100),.86,noise=.25);poly('inspection region mat',pts,-.008,.015,mat)
  curve_loop('metal measuring frame',pts,.025,m['steel'],.018)
 for oi,o in enumerate(P['objects']):
  pts=[xy(pt)[:2] for pt in o['polygon']];paint=color('mineral pigmented roofing '+str(oi),[int(v*.72) for v in o['rgb']],.83,noise=.5)
  slab=poly('split edge roofing sample',pts,.04,.055,paint)
  c=xy(o['center']);w,h=o['bbox'][2]*K,o['bbox'][3]*K
  # Recessed dark nail wells stay inside exact source contours.
  for dx in [-w*.14,w*.14]:
   b.cyl('drilled nail-hole lining',(c[0]+dx,c[1]+h*.15,.097),.025,.003,m['rubber'],vertices=16)
   b.torus('worn nail hole edge',(c[0]+dx,c[1]+h*.15,.096),.028,.004,m['steel'])
  line=curve_loop('green inspection result',pts,.102,b.mat('green result emission',(0,198,0),emission=.7),.023)
  for f,visible in enumerate(o['highlight'],1):line.hide_render=not visible;line.keyframe_insert('hide_render',frame=f)
 # Task-independent equipment around the work zone.
 hammer=b.empty('slate hammer',(-4.5,2.7,.06));b.cyl('ash hammer handle',(0,0,.11),.07,1.25,m['wood'],hammer,axis='Y');b.box('slate hammer steel head',(0,.62,.13),(.53,.21,.19),m['steel'],hammer)
 for i in range(13):
  x=3.7+(i%5)*.13;y=2.9+(i//5)*.22;b.cyl('copper roofing nail',(x,y,.11),.015,.18,color('copper',(171,106,66),.32,.75),axis='Y')
 b.box('folded sheet flashing',(4.2,-2.8,.12),(1.3,.55,.12),m['steel'],bevel=.014)
 b.text('roofing station label','ROOFING / PROFILE INSPECTION',(0,3.3,.028),.24,m['rubber'])


def small_robot(m,rgb,fid):
 root=b.empty('mobile task appliance');paint=color('mobile appliance color',rgb,.34)
 b.box('robot low base',(0,0,.15),(.61,.60,.23),paint,root,.085)
 b.box('perimeter bumper',(0,0,.065),(.65,.64,.08),m['rubber'],root,.05)
 for x in [-.30,.30]:
  for y in [-.21,.21]:b.cyl('omnidirectional wheel',(x,y,.09),.083,.075,m['rubber'],root,axis='X')
 if fid=='G-13':
  cabinet((0,0,.25),(.52,.46,.37),m['cream'],m,root)
  b.box('sealed specimen drawer',(0,-.02,.65),(.43,.33,.04),paint,root)
  b.box('bio transport handle',(0,.03,.705),(.25,.055,.055),m['steel'],root)
 elif fid=='G-15':
  b.box('seedling deck',(0,0,.29),(.51,.5,.08),m['cream'],root)
  for x in [-.16,0,.16]:
   for y in [-.14,.06]:
    b.cyl('seedling plug',(x,y,.38),.055,.1,m['soil'],root)
    for a in [0,2.1,4.2]:b.sphere('young seedling leaf',(x+.04*math.cos(a),y+.04*math.sin(a),.46),.055,m['leaf'],root,scale=(1,.4,.15))
 else:
  b.cyl('scan mast',(0,.10,.43),.035,.58,m['steel'],root)
  b.box('barcode camera',(0,.06,.73),(.22,.19,.15),m['rubber'],root)
  b.cyl('camera lens',(0,-.047,.74),.048,.022,m['glass'],root,axis='Y')
 return root

def grid_scene(m):
 fid=P['family'];b.box('service area structural floor',(0,0,-.15),(13.4,13.4,.3),m['floor'],bevel=0)
 for cell in P['cells']:
  row,col=cell['row'],cell['col'];x=(col-4.5)*1.024;y=(4.5-row)*1.024;rgb=cell['rgb']
  colorful=max(rgb)-min(rgb)>65
  base=color('tile '+str(rgb),rgb if colorful else ([184,186,175] if fid=='G-15' else [176,187,185]),.72,noise=.05)
  b.box('traversable service cell',(x,y,-.003),(1.0,1.0,.025),base,bevel=.005)
  if cell['blocked']:
   cabinet((x,y,.02),(.70,.70,.48),m['cream'],m)
   for i in range(3):
    b.cyl('irrigation manifold',(x-.23+i*.23,y,.59),.075,.72,m['steel'],axis='Y')
   b.text('closed cell marker','X',(x,y,.735),.30,m['rubber'])
  elif colorful and rgb[2]>150 and rgb[0]<100 and fid=='G-16':
   b.box('flush barcode plate',(x,y,.019),(.66,.60,.007),m['cream'],bevel=.006)
   for i in range(17):b.box('barcode bar',(x-.25+i*.029,y,.024),(.008 if i%3 else .016,.42,.002),m['rubber'],bevel=0)
 # Original checkpoint labels are rebuilt separately by their source cell centers.
 if fid=='G-13':
  path=np.array(P['objects'][0]['path']);yellow=[c for c in P['cells'] if c['rgb'][0]>180 and c['rgb'][1]>190 and c['rgb'][2]<80]
  yellow.sort(key=lambda c:np.argmin(np.linalg.norm(path-np.array([(c['col']+.5)*102.4,(c['row']+.5)*102.4]),axis=1)))
  for i,c in enumerate(yellow,1):b.text('checkpoint number',i,((c['col']-4.5)*1.024,(4.5-c['row'])*1.024,.017),.35,m['rubber'])
 if fid=='G-18':
  root=b.empty('crane trolley');paint=color('crane paint',P['objects'][0]['rgb'],.32)
  b.box('trolley carriage',(0,0,1.03),(.59,.54,.20),paint,root)
  b.cyl('hoist drum',(0,0,.99),.13,.34,m['steel'],root,axis='X')
  b.box('steel plate lifting fixture',(0,0,.17),(.68,.54,.06),m['steel'],root)
  for x in [-.23,.23]:
   for y in [-.2,.2]:rail('stabilizing suspension',[(x,y,.95),(x,y,.2)],m['steel'],.014,root)
  bridge=b.empty('transverse gantry bridge');b.box('bridge crossbeam',(0,0,1.15),(11.1,.24,.28),paint,bridge)
  for f,p in enumerate(P['objects'][0]['path'],1):bridge.location=(0,xy(p)[1],0);bridge.keyframe_insert('location',frame=f)
  for x in [-5.5,5.5]:b.box('gantry runway',(x,0,1.14),(.23,11.25,.3),m['steel'])
  for x in [-5.5,5.5]:
   for y in [-5.5,5.5]:b.box('gantry support',(x,y,.57),(.27,.27,1.14),m['steel'])
 else:root=small_robot(m,P['objects'][0]['rgb'],fid)
 animate(root,P['objects'][0]['path'])
 # Workplaces are built around the graph, never on legal cells.
 for side in [-1,1]:
  for i in range(5):
   x=side*5.83;y=-4.3+i*2.05
   if fid=='G-15':
    b.box('greenhouse growing bed',(x,y,.20),(.6,1.76,.4),m['wood']);b.box('bed compost',(x,y,.42),(.52,1.67,.04),m['soil'])
    for yy in np.linspace(y-.65,y+.65,5):
     for a in [0,1.4,2.8,4.2]:b.sphere('greenhouse crop foliage',(x+.15*math.cos(a),yy,.64),.20,m['leaf'],scale=(.75,.4,.35))
   elif fid=='G-16':
    b.box('freight pallet',(x,y,.09),(.68,1.5,.15),m['wood']);card=color('corrugated kraft cartons',(159,112,62),.82,noise=.22)
    for j in range(3):b.box('warehouse carton',(x,y-.45+j*.45,.43),(.60,.41,.54),card)
   elif fid=='G-18':
    for j in range(5):b.box('stacked steel stock',(x,y,.04+j*.055),(.65,1.5,.05),m['steel'],bevel=.003)
   else:
    cabinet((x,y,.02),(.60,1.5,.58),m['cream'],m)
    for j in range(4):b.box('folded linen',(x,y-.43+j*.27,.64),(.49,.22,.06),m['cream'])
 b.text('facility identifier',{'G-13':'SPECIMEN LOGISTICS','G-15':'NURSERY SERVICE LANES','G-16':'INVENTORY SCAN FLOOR','G-18':'PLATE HANDLING GANTRY'}[fid],(0,5.8,.03),.27,m['rubber'])


def configure(args):
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=args.samples;s.cycles.use_denoising=True;s.cycles.adaptive_threshold=.025;s.cycles.max_bounces=7;s.cycles.transmission_bounces=5;s.render.use_persistent_data=True
 s.render.resolution_x=s.render.resolution_y=args.size;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.threads_mode='FIXED';s.render.threads=2
 s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.render.fps=round(P['fps']);s.frame_start=1
 prefs=bpy.context.preferences.addons['cycles'].preferences;devices=[]
 for backend in ['OPTIX','CUDA']:
  try:
   prefs.compute_device_type=backend;prefs.get_devices()
   for d in prefs.devices:d.use=d.type==backend
   devices=[d.name for d in prefs.devices if d.use]
   if devices:s.cycles.device='GPU';s.cycles.denoiser='OPTIX' if backend=='OPTIX' else 'OPENIMAGEDENOISE';break
  except Exception:pass
 if not devices:raise RuntimeError('GPU rendering required; CPU fallback disabled')
 REPORT['devices']=devices
 return s

def main():
 global P
 ap=argparse.ArgumentParser();ap.add_argument('--input',required=True);ap.add_argument('--out',required=True);ap.add_argument('--assets',required=True);ap.add_argument('--size',type=int,default=1280);ap.add_argument('--samples',type=int,default=96);ap.add_argument('--probe',action='store_true');ap.add_argument('--design');args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
 P=json.loads(Path(args.input).read_text());P['design_id']=args.design or {'G-8':'G-8-S3','G-15':'G-15-S3'}.get(P['family'],P['family']+'-S1');b.ASSETS=Path(args.assets);s=configure(args);m=material_set()
 if P['family']=='G-3' or P['design_id'] in ['G-8-S1','G-15-S1']:
  import scene_main_extra
  REPORT.update(scene_main_extra.build(P,m,b));hdri='art_studio_2k.hdr'
 elif P['family']=='G-5':harbor(m);hdri='farmland_overcast_2k.hdr'
 elif P['family']=='G-8':workshop(m);hdri='art_studio_2k.hdr'
 elif P['family']=='G-9':slate_scene(m);hdri='farmland_overcast_2k.hdr'
 elif P['family'] in ['G-13','G-15','G-16','G-18']:
  grid_scene(m);hdri='farmland_overcast_2k.hdr' if P['family']=='G-15' else 'art_studio_2k.hdr'
 else:
  import importlib
  found=False
  for module in ['scene_a','scene_b','scene_c']:
   try:mod=importlib.import_module(module)
   except ModuleNotFoundError as e:
    if e.name==module:continue
    raise
   if P['family'] in mod.FAMILIES:
    REPORT.update(mod.build(P,m,b));found=True;break
  if not found:raise RuntimeError('No reviewed scene implementation: '+P['family'])
  hdri='art_studio_2k.hdr'
 b.studio(hdri,.65)
 for lamp in bpy.data.objects:
  if lamp.type=='LIGHT':
   lamp.visible_glossy=False
   if P['family']=='G-5' or P['design_id']=='G-15-S1':
    lamp.data.specular_factor=0;lamp.visible_transmission=False
 if P['family']=='G-5':REPORT['camera_spec']={'location':[0,-7,24],'target':[0,0,0],'ortho_scale':13.4}
 camera=b.camera((0,-11.0,24),(0,0,0));camera.data.type='ORTHO';camera.data.ortho_scale=13.4
 # Nearly normal camera preserves region readability while revealing real thickness.
 if P['family']=='G-9':camera.location=(0,-1.2,24);camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
 camera_spec=REPORT.get('camera_spec')
 if camera_spec:
  camera.location=camera_spec['location'];camera.rotation_euler=(Vector(camera_spec['target'])-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=camera_spec.get('ortho_scale',13.4)
 s.frame_end=REPORT.get('render_frames',P.get('render_frames',P['frames']));out=Path(args.out);out.mkdir(parents=True,exist_ok=True);(out/'frames').mkdir(exist_ok=True)
 REPORT.update({'family':P['family'],'sample':P['sample'],'source_frames':P['frames'],'frames':s.frame_end,'fps':P['fps'],'width':args.size,'height':args.size,'source_sha256':P['source_sha256'],'source_prompt':P['source_prompt'],'renderer':'Blender 4.3.2 Cycles','samples':args.samples,'task_input_sha256':hashlib.sha256(Path(args.input).read_bytes()).hexdigest(),'object_count':len(P.get('objects',[])),'pixel_exact':False,'natural_prompt':REPORT.get('natural_prompt') or P.get('natural_prompt',''),'input_audit':P.get('input_audit',{})})
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'),compress=True)
 targets=sorted(set([1,(s.frame_end+1)//2,s.frame_end])) if args.probe else range(1,s.frame_end+1)
 for f in targets:
  s.frame_set(f);s.render.filepath=str(out/'frames'/f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True);print('SELECTED_FRAME',P['family'],P['sample'],f,s.frame_end,flush=True)
 (out/'render.json').write_text(json.dumps(REPORT,indent=2));print('SELECTED_RENDER_DONE',flush=True)
if __name__=='__main__':main()
