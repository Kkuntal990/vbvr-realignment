"""Family-specific rank-one physical assets for batch B; Blender runs only on cluster.

No source image is used as the scene surface. Source measurements drive complete
objects and mechanisms. Metadata declares changed timing, semantic mappings and
cases requiring probe review; it never claims unmeasured pixel equivalence.
"""
from __future__ import annotations
import math,re
import bpy
import numpy as np
from mathutils import Vector,Quaternion
FAMILIES=set('O-10 O-12 O-13 O-14 O-15 O-16 O-18 O-19 O-21 O-23 O-24 O-25 O-29 O-30 O-31 O-32 O-33 O-34 O-36 O-37 O-38 O-44 O-45 O-47 O-52 O-53 O-55 O-75 G-168 G-169 G-174 G-189 G-193 G-202'.split())
P=M=B=None

def xy(p,z=0):return ((p[0]-512)*.01,(512-p[1])*.01,z)
def paint(name,rgb,rough=.45,metal=0,noise=.04):return B.mat(name,tuple(int(v) for v in rgb),rough,metal,noise=noise)
def root(name,loc=(0,0,0),parent=None):return B.root(name,loc,parent)
def key(ob,attr,value,f):setattr(ob,attr,value);ob.keyframe_insert(attr,frame=f)
def linear(ob):
 if ob.animation_data and ob.animation_data.action:
  for fc in ob.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='CONSTANT' if fc.data_path in ['hide_render','hide_viewport'] else 'LINEAR'
def all_children(ob):return [ob]+list(ob.children_recursive)
def show(ob,on,f):
 for q in all_children(ob):key(q,'hide_render',not on,f)
def visibility(ob,birth=0,death=None):
 death=P.get('render_frames',P['frames'])-1 if death is None else death
 show(ob,birth<=0,1)
 if birth>0:show(ob,False,birth);show(ob,True,birth+1)
 if death<P.get('render_frames',P['frames'])-1:show(ob,True,death+1);show(ob,False,death+2)
 for q in all_children(ob):linear(q)
def follow(ob,path,z=0,scale=None):
 for f,p in enumerate(path,1):key(ob,'location',xy(p,z),f)
 if scale:
  for f,v in enumerate(scale,1):key(ob,'scale',v,f)
 linear(ob)
def line(name,pts,mat=None,r=.018,parent=None):return B.tube(name,pts,r,mat or M['steel'],parent)
def ring(name,c,r,mat=None,z=.25,parent=None):
 return line(name,[(c[0]+r*math.cos(t),c[1]+r*math.sin(t),z) for t in np.linspace(0,math.tau,65)],mat or M['steel'],.018,parent)
def polygon(name,pts,z,depth,mat,parent=None):
 n=len(pts);verts=[(x,y,z+v) for v in [0,depth] for x,y in pts];faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
 return B.mesh(name,verts,faces,mat,parent)
def screw(loc,parent=None,r=.025):
 B.cyl('slotted steel fastener',loc,r,.012,M['steel'],parent,vertices=16)
 line('screw slot',[(loc[0]-r*.65,loc[1],loc[2]+.008),(loc[0]+r*.65,loc[1],loc[2]+.008)],M['rubber'],.003,parent)
def label(text,loc,size=.13,parent=None,mat=None):return B.text('readable '+str(text),str(text),loc,size,mat or M['rubber'],parent)
def board(name,loc,size,mat=None):return B.box(name,loc,size,mat or M['wood'],bevel=.025)
def curve_reveal(ob,start=1,end=None):
 end=end or P['frames'];ob.data.bevel_factor_end=0;ob.data.keyframe_insert('bevel_factor_end',frame=start);ob.data.bevel_factor_end=1;ob.data.keyframe_insert('bevel_factor_end',frame=end)
 for fc in ob.data.animation_data.action.fcurves:
  for k in fc.keyframe_points:k.interpolation='LINEAR'
def red():return paint('nonphysical registered inspection ink',(230,30,34),.35)
def tool(loc,kind='driver'):
 x,y,z=loc
 if kind=='driver':
  B.cyl('screwdriver rubber grip',(x,y,z+.06),.075,.55,M['rubber'],axis='Y');B.cyl('steel screwdriver blade',(x,y+.43,z+.06),.022,.42,M['steel'],axis='Y')
 elif kind=='brush':
  board('wooden brush handle',(x,y,z+.04),(.13,.65,.07));board('brush ferrule',(x,y+.33,z+.04),(.21,.2,.1),M['steel'])
  for j in range(12):line('brush bristles',[(x-.09+j*.016,y+.4,z+.04),(x-.09+j*.016,y+.62,z+.045)],M['cream'],.007)
 elif kind=='ruler':
  board('engraved steel rule',(x,y,z+.015),(.24,1.5,.025),M['steel'])
  for j in range(31):board('ruler division',(x-.07,y-.7+j*.047,z+.03),(.08 if j%5==0 else .04,.008,.002),M['rubber'])
 elif kind=='spool':
  B.cyl('spool wooden core',(x,y,z+.17),.15,.30,M['wood']);B.cyl('thread winding',(x,y,z+.17),.23,.21,M['cream'])
  for zz in [z+.025,z+.325]:B.cyl('spool flange',(x,y,zz),.28,.025,M['wood'])

def setting(kind,title):
 """Coherent work area; tools occupy margin outside measured task envelope."""
 material=M['wood'] if kind in ['bakery','tailor','jewelry','library','garden','archive'] else M['floor']
 board(kind+' structural work surface',(0,0,-.2),(13.5,13.5,.35),material)
 if kind=='bakery':
  parchment=paint('silicone baking parchment',(220,209,181),.9,noise=.17);board('continuous parchment work sheet',(0,0,-.009),(10.5,10.5,.012),parchment)
  for x in [-5.83,5.83]:
   for i in range(15):line('cooling rack wire',[(x-.37,-2+i*.3,.11),(x+.37,-2+i*.3,.11)],M['steel'],.012)
  B.cyl('rolling pin barrel',(-3.8,5.72,.2),.16,1.3,M['wood'],axis='X');B.cyl('rolling pin handles',(-3.8,5.72,.2),.055,1.9,M['wood'],axis='X');tool((4.6,5.6,.04),'brush')
  for y in [-5.65,5.7]:board('steel baking tray folded lip',(0,y,.02),(10.5,.08,.13),M['steel'])
 elif kind=='tailor':
  fabric=paint('woven sailcloth',(211,209,191),.91,noise=.24);board('stretched sailcloth cutting surface',(0,0,-.004),(10.65,10.65,.019),fabric)
  tool((-5.7,3.4,.02),'spool');tool((5.8,3.3,.02),'ruler')
  for i in range(6):B.cyl('rolled fabric stock',(-3.2+i*.48,5.7,.17),.17,.8,M['cream'],axis='Y')
 elif kind=='jewelry':
  velvet=paint('charcoal jewellers velvet',(35,43,48),.95,noise=.35);board('velvet lined stone tray',(0,0,-.004),(10.5,7.8,.016),velvet);tool((-5.75,2.8,.04),'spool');tool((5.7,3,.04),'driver')
  for j in range(7):B.torus('chain links',(4.5+j*.1,5.8,.035),.055,.012,M['steel'])
 elif kind=='library':
  for x in [-5.85,5.85]:
   board('display edge rail',(x,0,.14),(.14,10.5,.28))
   for j in range(7):
    col=paint('context book '+str(j),(85+j*12,66+j*7,58+j*8),.8);board('closed repair stock book',(x,-2.5+j*.48,.42),(.46,.39,.58),col)
  tool((4.5,5.7,.03),'brush')
 elif kind=='garden':
  for x in [-5.8,5.8]:
   for y in [-3.8,-1.6,.6,2.8]:
    B.cyl('terracotta growing pot',(x,y,.18),.28,.38,paint('terracotta',(151,82,48),.9));B.cyl('potting compost',(x,y,.385),.24,.016,M['soil'])
    for a in [0,1.6,3.1,4.8]:B.sphere('seedling leaf',(x+.15*math.cos(a),y+.15*math.sin(a),.51),.2,M['leaf'],scale=(1,.45,.2))
 elif kind=='survey':
  for x in [-5.8,5.8]:
   for j in range(8):board('stacked foundation masonry',(x,-3+j*.8,.17),(.55,.66,.34),M['cream'])
  tool((4.4,5.8,.02),'ruler')
 else:
  for x in [-5.8,5.8]:
   for y in [-3.8,3.8]:
    board('service cabinet',(x,y,.24),(.65,1.4,.48),M['cream']);board('cabinet recessed handle',(x,y,.49),(.06,.35,.03),M['steel'])
  tool((4.4,5.8,.02));tool((-4.2,5.8,.02),'ruler')
 label(title,(0,6,.02),.17)

def inspector(o,idx):
 c=xy(o['center']);r=max(o['size'])*.006+.09;rr=ring('registered selection result',c,r,red(),.65)
 visibility(rr,max(1,int(P['frames']*.18)),P['frames']-1)
 # When available use measured annotation-onset proximity rather than a universal time.
 hits=[]
 for f,rows in enumerate(P.get('red_annotations',[])):
  if any(np.linalg.norm(np.array(v['center'])-o['center'])<r*90 for v in rows):hits.append(f)
 if hits:visibility(rr,min(hits),P['frames']-1)
 return rr

def bread(o,parent=None):
 r=min(o['size'])*.005;rt=root('individual baked bread roll',parent=parent);gold=paint('baked golden crust',(185,113,49),.74,noise=.23)
 B.sphere('domed crust',(0,0,r*.43+.055),r,gold,rt,scale=(1,1,.53));B.cyl('baked roll base',(0,0,.07),r*.94,.11,gold,rt)
 for j in [-1,0,1]:
  pts=[(x,j*r*.28+.12*x,r*.96+.08-.27*r*(x/r)**2) for x in np.linspace(-r*.57,r*.57,16)];line('opened bread scoring',pts,paint('flour in crust score',(232,197,133),.95),r*.035,rt)
 return rt

def kettle(o):
 rt=root('manufactured kettle variant');rad=o['size'][0]*.0042;body=paint('kettle enamel '+str(o['rgb']),o['rgb'],.27,.25)
 if o.get('row')==1:
  B.lathe('tapered electric gooseneck body',[(.03,rad*.72),(.10,rad*.88),(rad*.25,rad*.88),(rad*1.20,rad*.58)],body,rt);B.cyl('electric docking base',(0,0,.045),rad*.89,.09,M['rubber'],rt);B.cyl('brushed docking trim',(0,0,.092),rad*.87,.02,M['steel'],rt);B.cyl('removable kettle lid',(0,0,rad*1.22),rad*.59,.055,body,rt);B.sphere('wood lid grip',(0,0,rad*1.35),rad*.13,M['wood'],rt)
  line('closed angular side handle',[(rad*.55,rad*.45,rad*.3),(rad*1.0,rad*.80,rad*.38),(rad*1.0,rad*.80,rad*1.04),(rad*.55,rad*.45,rad*1.12)],M['wood'],rad*.065,rt)
  line('long curved gooseneck spout',[(-rad*.62,-rad*.08,rad*.4),(-rad*.96,-rad*.1,rad*.45),(-rad*1.16,-rad*.17,rad*.75),(-rad*1.32,-rad*.25,rad*1.14),(-rad*1.5,-rad*.32,rad*1.26)],body,rad*.065,rt);B.cyl('dark pouring mouth',(-rad*1.5,-rad*.32,rad*1.28),rad*.046,.012,M['rubber'],rt);line('power lead',[(rad*.3,rad*.65,.055),(rad*.6,rad*1.05,.055),(rad*.4,rad*1.35,.055)],M['rubber'],rad*.025,rt)
  return rt

 B.lathe('enamel kettle body',[(.03,rad*.63),(.1,rad*.85),(rad*.5,rad),(rad,rad*.81),(rad*1.2,rad*.63)],body,rt)
 B.cyl('brushed kettle base',(0,0,.055),rad*.71,.09,M['steel'],rt);B.cyl('separate kettle lid',(0,0,rad*1.21),rad*.64,.055,body,rt);B.sphere('lid grip',(0,0,rad*1.3),rad*.12,M['rubber'],rt)
 pts=[(rad*.65,rad*.65,rad*.4),(rad*.95,rad*.98,rad*.6),(rad*.83,rad*1.14,rad*1.15),(-rad*.2,rad*1.04,rad*1.25)];line('arched insulated kettle handle',pts,M['rubber'],rad*.075,rt)
 pts=[(-rad*.7,-rad*.05,rad*.48),(-rad*1.04,-rad*.15,rad*.65),(-rad*1.18,-rad*.19,rad*.98)];line('tapered pouring spout',pts,body,rad*.15,rt);B.cyl('spout dark opening',(-rad*1.18,-rad*.19,rad*.99),rad*.095,.013,M['rubber'],rt)
 return rt

def biscuit(o,outline=False,mold=False):
 rt=root('complete biscuit or pastry tool');c=np.array(o['center']);pts=[tuple((np.array(q)-c)*[.01,-.01]) for q in o['polygon']]
 dough=paint('baked biscuit edge',(181,117,58),.76,noise=.2);icing=paint('colored icing '+str(o['rgb']),o['rgb'],.38,noise=.04)
 if not mold:polygon('baked biscuit body',pts,.02,.13,dough,rt)
 if outline:
  line('continuous rolled cutter wall' if mold else 'piped perimeter icing',[(x,y,.21 if mold else .175) for x,y in pts+[pts[0]]],M['steel'] if mold else icing,.045 if mold else .033,rt)
  if mold:
   for j in [.12,.20]:line('cutter wall rim',[(x,y,j) for x,y in pts+[pts[0]]],M['steel'],.025,rt)
 else:polygon('silicone impression mold' if mold else 'flooded icing face',[(x*.94,y*.94) for x,y in pts],.16,.035,icing,rt)
 return rt

def analogies():
 fid=P['family'];setting('tailor' if fid=='O-13' else 'industrial' if fid=='O-12' else 'bakery',{'O-10':'ICING STYLE COMPARISON','O-12':'KETTLE / FINISH AND SCALE','O-13':'TAILOR PATTERN REGISTRATION','O-14':'PASTRY TOOL COMPARISON'}[fid]);obs=P['analogy_samples'];cols=max(o['col'] for o in obs)+1;refs=[o for o in obs if o['row']==0];query=next(o for o in obs if o['row']==1 and o['col']==0);built=[]
 for i,raw in enumerate(obs):
  o=dict(raw);row=o['row'];col=o['col'];birth=0 if row==0 or col==0 else 15 if cols==2 else 20 if col==1 else 45
  # Reuse each row's object identity while transferring measured reference style and size relationships.
  if row==1:
   proto=query;ratio=refs[col]['size'][0]/refs[0]['size'][0] if col else 1;o['polygon']=(np.array(proto['center'])+(np.array(proto['polygon'])-proto['center'])*ratio).tolist();o['center']=proto['center'];o['size']=(np.array(proto['size'])*ratio).tolist();o['rgb']=refs[col]['rgb'] if fid=='O-12' else query['rgb'];o['outline']=refs[col]['outline']
  if fid=='O-12':rt=kettle(o)
  elif fid=='O-13':
   rt=root('garment pattern panel '+str(i));c=np.array(o['center']);pts=[tuple((np.array(q)-c)*[.01,-.01]) for q in o['polygon']];mat=paint('woven denim and bound pattern '+str(i),(44,75,115),.87,noise=.3)
   if not o['outline']:polygon('cut garment cloth',pts,.02,.018,mat,rt)
   line('bound cloth or template perimeter',[(x,y,.065) for x,y in pts+[pts[0]]],mat,float(np.clip(.025*refs[col]['ink_fraction']/max(refs[0]['ink_fraction'],.1),.011,.06)),rt)
   for x,y in pts[::max(1,len(pts)//4)]:B.cyl('pattern registration eyelet',(x*.9,y*.9,.085),.018,.008,M['steel'],rt)
  else:rt=biscuit(o,outline=o['outline'],mold=fid=='O-14')
  x=(col-(cols-1)/2)*(3.6 if cols==3 else 5.8);y=2.1 if row==0 else -1.8;pos=np.array([x,y,0.]);rt.location=pos;visibility(rt,birth)
  if fid=='O-13' and col==cols-1:
   delta=-P['analogy_vertical_shift']*.01
   if row==0:rt.location.y+=delta
   else:
    key(rt,'location',pos,birth+1);key(rt,'location',pos+[0,delta,0],min(P['frames'],birth+25));linear(rt)
  label('REFERENCE' if row==0 and col==0 else 'QUERY' if col==0 else 'STEP '+str(col),(x,y-1.35,.03),.12)
  if birth:
   cover=root('neutral answer cloche',(x,y,0));B.box('answer tray lid',(0,0,.65),(max(o['size'][0]*.014,.9),max(o['size'][1]*.014,.8),.08),M['cream'],cover);label('?',(0,0,.7),.27,cover);visibility(cover,0,birth-1)
  built.append({'row':row,'column':col,'birth':birth,'outline':o['outline'],'color':o['rgb'],'size':o['size']})
 return {'analogy_objects':built,'timing_adaptation':'Six separate manufactured or cut samples preserve the two-step comparison; covered query samples reveal in native stage order. The final cloth sample translates by the measured reference displacement.','layout_adaptation':'Separated comparison trays prevent the native overlapping diagram contours from creating intersecting solid objects. Source row identity and measured reference style/scale relationships are retained.','material_mapping':'Garment panels use contrasting denim-blue binding; color is nonessential to the fill/outline and translation rule. Relative boundary weights are derived from reference ink coverage.','source_prompt_limit':'Some supplied source prompts say fill-to-outline although the actual reference video reverses it; scene follows the visible reference states.'}

def billiards():
 setting('industrial','CUSHION REBOUND DRILL');felt=B.pbr('Fabric042',(29,79,64),2);lo,hi=P['bounds'];x0,y1,_=xy(lo);x1,y0,_=xy(hi);r=P['ball']['radius_px']*.01
 board('woven billiard cloth',((x0+x1)/2,(y0+y1)/2,.015),(x1-x0,y1-y0,.04),felt)
 for x in [x0-r,x1+r]:board('rubber cushion',(x,(y0+y1)/2,.11),(.18,y1-y0+.32,.22),M['rubber']);board('polished table rail',(x+(-.17 if x<x0 else .17),(y0+y1)/2,.11),(.25,y1-y0+.7,.29),M['wood'])
 for y in [y0-r,y1+r]:board('rubber cushion',((x0+x1)/2,y,.11),(x1-x0+.2,.18,.22),M['rubber'])
 ball=B.sphere('billiards drill ball',(0,0,r+.04),r,paint('ivory billiard phenolic resin',(230,223,198),.22));follow(ball,P['ball']['path'],r+.04)
 p0=np.array(P['ball']['path'][0]);p1=np.array(P['ball']['path'][1]);direction=(p1-p0)/np.linalg.norm(p1-p0);start=np.array(xy(p0));v=np.array([direction[0],-direction[1],0]);cue=line('wooden cue strike',[tuple(start-v*.35+[0,0,r]),tuple(start-v*2.5+[0,0,r])],M['wood'],.028)
 visibility(cue,0,2)
 return {'bounce_count_required':P['bounce_count'],'motion':'Measured native ball centers replayed against contact-aligned cushion faces; rolling cue sphere replaces diagram dot.','physics_status':'Kinematic measured contact replay; not a new free-body validation.'}

def lighting():
 setting('industrial','THEATER FOLLOW-SPOT ALIGNMENT');board('neutral diffuse rehearsal floor',(0,0,.005),(10.4,10.4,.02),paint('stage neutral floor',(155,155,155),.95))
 spots=P['spots'];mid=np.mean([o['center'] for o in spots],0)
 for i,o in enumerate(spots):
  rt=root('complete follow spot '+str(i));loc=(-5.65 if i==0 else 5.65,3.2,2.7);rt.location=loc
  B.cyl('projector body',(0,0,0),.27,.55,M['rubber'],rt);B.torus('projector lens rim',(0,0,-.29),.23,.025,M['steel'],rt)
  for x in [-.3,.3]:B.box('lamp yoke',(x,0,.12),(.05,.55,.45),M['steel'],rt)
  data=bpy.data.lights.new('gelled follow spot','SPOT');data.energy=1800;data.color=B.rgba(o['rgb'])[:3];data.spot_blend=0;data.shadow_soft_size=.02;light=bpy.data.objects.new('actual additive light',data);bpy.context.collection.objects.link(light);light.location=(loc[0],loc[1],8)
  radius=float(np.mean([min(v['size']) for v in spots]))*.005;data.spot_size=2*math.atan(radius/8)
  for f,t in enumerate(np.linspace(0,1,P['frames']),1):
   pos=np.array(o['center'])*(1-t)+mid*t;target=Vector(xy(pos,.02));key(light,'location',(target.x,target.y,8),f);light.rotation_euler=(0,0,0)
  linear(light)
 def dim_rehearsal(scene):
  if scene.get('follow_spot_lighting_configured'):return
  if scene.world and scene.world.use_nodes:
   for node in scene.world.node_tree.nodes:
    if node.type=='BACKGROUND':node.inputs['Strength'].default_value=.035
  for ob in bpy.data.objects:
   if ob.type=='LIGHT' and ob.data.type!='SPOT':ob.data.energy*=.035
  scene['follow_spot_lighting_configured']=True
 bpy.app.handlers.frame_change_pre.append(dim_rehearsal)
 return {'motion':'Equal-speed overhead follow-spot translation to the source midpoint; physically additive lamp contributions on neutral receiving floor.','domain_mapping':'Source circles are illuminated footprints, not rigid balls.'}

def optics():
 setting('industrial','OPTICAL ALIGNMENT / INSTRUMENTED RAY');start=np.array(xy(P['ray_start'],.24));hit=np.array(xy(P['ray_hit'],.24));coef=P['optical_coefficient'];y=hit[1]
 glass=B.mat('calibrated optical block',(213,229,232),.04,transmission=1);glass.node_tree.nodes.get('Principled BSDF').inputs['IOR'].default_value=coef if P['family']=='O-18' else 1.5
 if P['family']=='O-18':board('large flat transparent specimen',(0,y-2.3,.09),(10.8,4.6,.16),glass)
 else:
  mirror=paint('specified mirror reflectivity',(int(coef*255),)*3,.02,1);board('planar mirror surface',(0,y,.10),(10.8,.075,.30),mirror)
 for x in [-5.3,5.3]:board('kinematic optical clamp',(x,y,.13),(.20,.5,.26),M['steel']);screw((x,y,.27))
 line('source incident instrumentation ray',[tuple(start),tuple(hit)],paint('incident blue trace',(25,65,232),.25),.02)
 if 'ray_end' in P:end=np.array(xy(P['ray_end'],.24))
 else:
  v=(hit-start)/np.linalg.norm(hit-start);normal=np.array([0,1,0]);out=v-2*np.dot(v,normal)*normal if P['family']=='O-19' else np.array([v[0]/coef,-math.sqrt(1-(v[0]/coef)**2),0]);end=hit+out*7
 ray=line('predicted continuation annotation',[tuple(hit),tuple(end)],red(),.023);curve_reveal(ray,2,P['frames'])
 board('collimated laser housing',tuple(start+np.array([.3,.3,.10])),(.55,.38,.20),M['steel']);label(('n = ' if P['family']=='O-18' else 'R = ')+str(coef),(-3.6,4.8,.03),.18)
 return {'coefficient':coef,'ray_scope':'Instrumented source-measured ray over real optical apparatus; not a volumetric glowing beam.','source_hit_point':P['ray_hit']}


def bread_count():
 setting('bakery','BAKERY / COOLING RACK INVENTORY');obs=[o for o in P['initial_objects'] if o['area']>150]
 for y in np.linspace(-5,5,34):line('cooling rack crosswire',[(-5,y,.025),(5,y,.025)],M['steel'],.011)
 for x in np.linspace(-5,5,25):line('cooling rack support wire',[(x,-5,.015),(x,5,.015)],M['steel'],.011)
 for j,o in enumerate(obs):
  if 'star-shaped' in P['source_prompt']:rt=biscuit(dict(o,rgb=[219,175,97]),outline=True)
  elif 'square objects' in P['source_prompt']:
   rt=root('square pull-apart bread bun');r=min(o['size'])*.005;crust=paint('golden bun crust',(185,113,49),.76,noise=.23);B.box('square baked bun',(0,0,r*.36+.06),(r*2,r*2,r*.7),crust,rt,min(.11,r*.22));line('scored bun cross',[(-r*.65,0,r*.72+.08),(r*.65,0,r*.72+.08)],M['cream'],r*.025,rt);line('scored bun cross',[(0,-r*.65,r*.72+.08),(0,r*.65,r*.72+.08)],M['cream'],r*.025,rt)
  else:rt=bread(o)
  rt.location=xy(o['center'],.03);c=xy(o['center']);mark_z=.24 if 'star-shaped' in P['source_prompt'] else .7;mark=ring('completed count marker',c,min(o['size'])*.005+.07,red(),mark_z);visibility(mark,int((j+.5)/len(obs)*P['frames']*.82));txt=label(str(j+1),(c[0],c[1],mark_z+.06),.16);visibility(txt,int((j+.5)/len(obs)*P['frames']*.82))
 total=label('TOTAL '+str(len(obs)),(0,-4.8,.75),.30);visibility(total,int(P['frames']*.88))
 return {'counted_objects':len(obs),'count_order':'Stable raster-order native first-frame identities, each marked exactly once.'}

def survey_connect():
 setting('survey','FOUNDATION SURVEY / NUMBERED ANCHORS');anchors=sorted(P['anchors'],key=lambda o:o['number']);caps=[]
 for o in anchors:
  c=xy(o['center']);B.cyl('survey pin',(c[0],c[1],.16),.055,.32,M['steel']);B.cyl('blue numbered pin cap',(c[0],c[1],.34),.19,.06,paint('blue survey cap',(45,76,190),.5));label(o['number'],(c[0],c[1]+.025,.376),.20,mat=M['cream']);B.torus('center cord eyelet',(c[0],c[1]-.10,.375),.032,.009,M['steel']);caps.append((c[0],c[1],.385))
 for j in range(4):
  cord=line('tensioned red survey cord '+str(j+1),[caps[j],caps[j+1]],red(),.019);curve_reveal(cord,1+round(j*P['frames']/4),round((j+1)*P['frames']/4))
 return {'anchor_labels':[o['number'] for o in anchors],'connection_order':[1,2,3,4,5],'motion':'Tensioned cord payout; source centers and consecutive straight spans retained.'}

def lamp_sequence():
 setting('industrial','THEATER / FOOTLIGHT COMMISSIONING');wood=paint('dark stage boards',(64,46,35),.72);board('stage apron',(0,0,-.005),(10.8,6,.03),wood)
 for j,o in enumerate(P['lamps']):
  c=xy(o['center']);rt=root('footlight fixture '+str(j+1),c);r=min(o['size'])*.005
  B.cyl('footlight metal housing',(0,0,.20),r*1.55,.38,M['rubber'],rt);B.torus('machined lens bezel',(0,0,.405),r*1.12,.035,M['steel'],rt)
  mat=paint('independent warm lens '+str(j),(245,191,30),.24);bs=mat.node_tree.nodes.get('Principled BSDF');B.cyl('frosted circular lens',(0,0,.405),r,.027,mat,rt)
  for f,on in enumerate(o['on'],1):
   bs.inputs['Base Color'].default_value=B.rgba((236,175,25) if on else (83,87,87));bs.inputs['Base Color'].keyframe_insert('default_value',frame=f);bs.inputs['Emission Color'].default_value=B.rgba((245,191,30));bs.inputs['Emission Strength'].default_value=2.5 if on else 0;bs.inputs['Emission Strength'].keyframe_insert('default_value',frame=f)
  for x in [-r*1.4,r*1.4]:B.box('footlight barn door',(x,0,.47),(.055,r*2.4,.17),M['rubber'],rt)
  line('individual power lead',[(0,-r*1.4,.05),(0,-.65,.05),(.25,-.85,.05)],M['rubber'],.018,rt);label(j+1,(c[0],c[1]-.6,.025),.12)
 return {'light_count':len(P['lamps']),'final_on_indices':[j+1 for j,o in enumerate(P['lamps']) if o['on'][-1]],'state_source':'Native per-frame center-pixel state recovery; per-example counts and masks.'}

def normalized(p):
 a=P['normalization'];return [p[0]*a['scale']+a['offset'][0],p[1]*a['scale']+a['offset'][1]]

def irrigation_rotors():
 setting('garden','IRRIGATION CASSETTE ALIGNMENT');d=P['rotors'];scale=P['normalization']['scale']*.01;radius=d['tile_side_px']*.46*scale;length=d['pipe_arm_extent_px']*scale
 blue=paint('blue pressure pipe',(42,114,204),.36);brass=paint('brass docking unions',(176,129,52),.32,.72)
 for j,cpx in enumerate(d['centres_px']):
  c=xy(normalized(cpx));side=d['tile_side_px']*scale
  for sx in [-1,1]:B.box('fixed square cassette side frame',(c[0]+sx*side*.51,c[1],.12),(.075,side+.13,.24),M['wood'])
  for sy in [-1,1]:B.box('fixed square cassette end frame',(c[0],c[1]+sy*side*.51,.12),(side+.13,.075,.24),M['wood'])
  B.torus('stationary recessed circular bearing',(c[0],c[1],.10),radius+.035,.033,M['steel']);rt=root('circular pipe rotor '+str(j),c)
  B.cyl('round rotor carrier',(0,0,.11),radius,.07,M['cream'],rt,vertices=64)
  line('rigid ninety-degree pipe elbow',[(-length,0,.23),(-.15,0,.23),(-.05,.05,.23),(0,.15,.23),(0,length,.23)],blue,.048,rt)
  for x,y in [(-length,0),(0,length)]:B.torus('pipe port union',(x,y,.23),.065,.012,brass,rt)
  for a in [0,math.pi/2,math.pi,math.pi*1.5]:
   x,y=math.cos(a)*(radius+.07),math.sin(a)*(radius+.07);B.cyl('fixed port socket',(c[0]+x,c[1]+y,.21),.065,.12,brass)
  angles=np.asarray(d['angles_image_clockwise_deg'])[:,j];angles=np.unwrap(np.radians(-angles))
  for f,a in enumerate(angles,1):key(rt,'rotation_euler',(0,0,float(a)),f)
  linear(rt);label(j+1,(c[0],c[1]-.25,.165),.11)
 centers=[np.array(xy(normalized(c))) for c in d['centres_px']]
 for j,a in enumerate(centers):
  for k,c in enumerate(centers):
   if k<=j:continue
   delta=c-a
   if min(abs(delta[0]),abs(delta[1]))>.01:continue
   dist=np.linalg.norm(delta[:2]);u=delta/max(dist,.001);start=a+u*length;end=c-u*length;start[2]=end[2]=.23;line('stationary open docking sleeve',[tuple(start),tuple(end)],brass,.07)
 return {'camera_spec':{'location':[0,-2,24],'target':[0,0,0],'ortho_scale':8.1},'rotor_count':4,'mechanism':'Circular carriers rotate within fixed square frames; docking ports unpressurized.','timing_adaptation':'Native quarter-turn states retained; linearly interpolated between successive source states. Video stops at final connection.','final_adjacency':d['final_intended_adjacency']}

def bracelet():
 setting('jewelry','BRACELET RESTRINGING / COLOR CYCLE');beads=P['beads'];answer=P['answer_index']
 for j,o in enumerate(beads):
  c=xy(o['center']);r=min(o['size'])*.005;mat=paint('polished stone bead '+str(j),o['rgb'],.23,.1);B.box('individual velvet groove',(c[0],c[1],.01),(r*2.3,r*2.2,.025),M['rubber'])
  rt=root('drilled gemstone bead '+str(j),c)
  if P.get('sequence_kind')=='arithmetic':
   B.cyl('engraved brass number charm',(0,0,.10),r,.14,mat,rt);label(o['number'],(0,0,.175),r*.9,rt)
  elif P.get('sequence_kind')=='shape':
   pts=[tuple((np.array(q)-o['center'])*[.01,-.01]) for q in o['polygon']];polygon('shaped gemstone charm',pts,.04,.15,mat,rt);B.torus('charm suspension eyelet',(0,r+.035,.12),.035,.012,M['steel'],rt)
  else:
   B.sphere('rounded gemstone body',(0,0,r+.04),r,mat,rt);B.cyl('drilled center opening',(0,0,2*r+.04),r*.13,.012,M['rubber'],rt);B.torus('polished bore lip',(0,0,2*r+.04),r*.15,r*.025,mat,rt)
  if j==answer:
   birth=P['answer_birth'];visibility(rt,birth);key(rt,'location',(c[0],c[1],.7),max(1,birth));key(rt,'location',c,min(P['frames'],birth+5));linear(rt)
   plaque=B.box('neutral missing bead tag',(c[0],c[1],.06),(r*1.8,r*1.8,.08),M['cream']);question=label('?',(c[0],c[1],.105),r*.9);visibility(plaque,0,birth-1);visibility(question,0,birth-1)
 return {'color_sequence':[o['rgb'] for o in beads],'answer_index':answer,'answer_onset':P['answer_birth'],'mechanism':'Pre-existing correct bead lowered into a neutral covered final slot.'}

def pallet_buffer():
 setting('industrial','MACHINING PALLET BUFFER');tiles=P['tiles'];side=min(tiles[0]['size'])*.01
 for x in np.linspace(-4.8,4.8,16):
  for y in np.linspace(-4.8,4.8,16):B.sphere('ball transfer bearing',(x,y,.035),.046,M['steel'])
 for j,o in enumerate(tiles):
  rt=root('numbered clamping pallet '+str(o['number']));r=side*.47;mat=paint('pallet blue enamel',(51,104,158),.46)
  B.box('pallet steel platen',(0,0,.13),(r*2,r*2,.18),mat,rt,.035);B.box('machined housing',(0,.12,.37),(r*1.22,r*.92,.31),M['steel'],rt,.06)
  for x in [-r*.43,r*.43]:B.cyl('housing machined bore',(x,.13,.535),r*.14,.014,M['rubber'],rt);B.torus('bore steel lip',(x,.13,.539),r*.15,.016,M['steel'],rt)
  for x in [-r*.78,r*.78]:
   B.box('pallet work clamp',(x,.1,.32),(.13,r*.9,.14),M['rubber'],rt);screw((x,.1,.402),rt)
  label(o['number'],(0,-r*.65,.233),r*.43,rt,M['cream']);smoothed=np.array(o['path'],float)
  for f in range(1,len(o['path'])):
   before=np.array(o['path'][f-1]);after=np.array(o['path'][f])
   if np.linalg.norm(after-before)>30:
    start=max(0,f-6)
    for k in range(start,f+1):a=(k-start)/max(1,f-start);smoothed[k]=before*(1-a)+after*a
  follow(rt,smoothed)
 return {'tile_identities':[o['number'] for o in tiles],'motion':'Native digit-template tile identities and adjacent buffer moves replayed on a two-axis transfer deck; each source instantaneous transition is spread over the preceding six frames without overlapping consecutive moves.','validation_required':'GPU preview must verify recovered OCR identities and one adjacent move per source transition.'}

def watch():
 setting('industrial','WATCHMAKER / INDEPENDENT HOUR SETTING');r=2.65;B.cyl('stainless watch case',(0,0,.22),r,.36,M['steel'],vertices=96);B.cyl('watch ivory dial',(0,0,.418),r*.92,.025,M['cream'],vertices=96);B.torus('polished bezel',(0,0,.43),r*.96,.10,M['steel'])
 leather=paint('stitched leather watch strap',(55,35,26),.72,noise=.2)
 for y in [-3.85,3.85]:
  B.box('leather strap',(0,y,.17),(1.65,2.2,.17),leather,bevel=.05)
  for x in [-.7,.7]:
   for yy in np.arange(y-.95,y+.95,.13):line('strap saddle stitch',[(x,yy,.262),(x,yy+.065,.262)],M['cream'],.008)
 for j in range(60):
  a=j*math.tau/60;x,y=math.sin(a),math.cos(a);line('dial hour division',[(x*r*.82,y*r*.82,.443),(x*r*(.88 if j%5 else .92),y*r*(.88 if j%5 else .92),.443)],M['rubber'],.009 if j%5 else .018)
 for j in range(1,13):
  a=j*math.tau/12;label(j,(math.sin(a)*r*.68,math.cos(a)*r*.68,.451),.19)
 hand=root('independent hour hand');pts=[(-.11,0),(0,-.13),(1.64,0),(0,.13)];polygon('hour pointer',pts,.46,.025,M['rubber'],hand)
 for f,a in enumerate(P['hour_angles'],1):key(hand,'rotation_euler',(0,0,a),f)
 linear(hand);B.cyl('hand pivot',(0,0,.49),.09,.045,M['steel']);B.cyl('watch setting crown',(2.85,0,.24),.18,.27,M['steel'],axis='X')
 for i in range(12):line('crown grip flute',[(2.73,-.18+i*.03,.22),(2.99,-.18+i*.03,.22)],M['rubber'],.008)
 return {'hours_advance':P['hours_advance'],'hour_angle_source':'Measured source hand endpoints, unwrapped without substituting four-hour defaults.','mechanism':'Independent-hour setting watch; no minute hand added to source hour-only dial.'}

def manifold():
 setting('industrial','MODULAR VENTILATION / ORBIT INSPECTION');d=P['polycube'];vox=np.array(d['fit']['voxels']);vox=vox-vox.mean(0);vox[:,2]-=vox[:,2].min();s=1.2;body=paint('galvanized ventilation shell',(156,166,169),.46,.65,noise=.04)
 for j,v in enumerate(vox):
  x,y,z=v*s;z+=s*.5+.22;B.box('cubic ventilation chamber '+str(j),(x,y,z),(s,s,s),body,bevel=.012)
  # All grilles remain recessed into cube envelopes, preserving occupancy.
  for yy in [-1,1]:
   for k in range(7):B.box('recessed ventilation louver',(x,y+yy*(s*.501),z-.39+k*.13),(s*.7,.008,.027),M['rubber'],bevel=0)
  for xx in [-s*.39,s*.39]:
   for yy in [-s*.39,s*.39]:screw((x+xx,y+yy,z+s*.51),r=.025)
  B.box('flush top service seam',(x,y,z+s*.502),(s*.85,.014,.004),M['rubber'],bevel=0)
 board('fixed manifold inspection stand',(0,0,.11),(6,4,.22),M['steel']);target=(0,0,float(vox[:,2].max()*s/2+.75));el=math.radians(d['elevation_deg']);azimuths=d['azimuths_deg']
 def orbit(scene):
  if not scene.camera:return
  idx=min(max(scene.frame_current-1,0),len(azimuths)-1);a=math.radians(azimuths[idx]);distance=16;loc=Vector((target[0]+distance*math.cos(el)*math.cos(a),target[1]+distance*math.cos(el)*math.sin(a),target[2]+distance*math.sin(el)));scene.camera.location=loc;scene.camera.rotation_euler=(Vector(target)-loc).to_track_quat('-Z','Y').to_euler()
 bpy.app.handlers.frame_change_pre.append(orbit)
 return {'camera_spec':{'location':[10,-12,9],'target':list(target),'ortho_scale':10.5},'block_count':len(vox),'camera_orbit_azimuths':azimuths,'camera_elevation_deg':d['elevation_deg'],'geometry_status':d['status'],'source_geometry_iou':d['fit'].get('mean_iou'),'motion':'Fixed physical eight-or-source-count housings; only camera moves.'}

def fluids():
 setting('industrial','COMMUNICATING VESSEL CALIBRATION');n=len(P['heights_cm']);cols=P['fluid_columns'];assert len(cols)==n,(n,len(cols));spacing=1.3;rad=.29;top=4.3;glass=B.mat('clear calibrated glass tubes',(218,239,243),.02,transmission=1);glass.node_tree.nodes.get('Principled BSDF').inputs['IOR'].default_value=1.46;fluid=B.mat('colored calibration water',tuple(P['fluid_color']),.28,transmission=0)
 nt=glass.node_tree;bs=nt.nodes.get('Principled BSDF');out=nt.nodes.get('Material Output');clear=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.88;nt.links.new(bs.outputs[0],mix.inputs[1]);nt.links.new(clear.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs['Surface'])
 B.box('white vessel inspection backboard',(0,.87,2.3),(max(5,n*1.3+.5),.08,4.6),M['cream'])
 # Fit image level coordinate to the prompt's measured centimetres, then replay each measured level.
 initial=np.array([c['levels_y'][0] for c in cols]);slope,offset=np.polyfit(initial,np.array(P['heights_cm']),1);heights=np.array([np.array(c['levels_y'])*slope+offset for c in cols]);heights-=(heights.sum(axis=0)-sum(P['heights_cm']))/n;heights[:,0]=P['heights_cm']
 if np.ptp(heights[:,-1])<.25:heights[:,-1]=sum(P['heights_cm'])/n
 for j,c in enumerate(cols):
  x=(j-(n-1)/2)*spacing
  B.lathe('open glass column',[(.22,rad), (top,rad),(top,rad-.026),(.22,rad-.026)],glass,center=(x,0,0),n=48)
  for z in [.5,top-.2]:B.torus('column support clamp',(x,0,z),rad+.018,.027,M['steel']);line('clamp stand strut',[(x,0,z),(x,.55,z)],M['steel'],.035)
  B.cyl('steel laboratory stand',(x,.55,top/2),.035,top,M['steel']);B.box('stand foot',(x,.55,.075),(.7,.65,.15),M['steel'])
  liquid=B.cyl('continuous liquid column',(x,0,1),rad-.034,1,fluid,vertices=48)
  for f,y in enumerate(c['levels_y'],1):
   h=max(.04,float(heights[j,f-1])*.14);key(liquid,'scale',(1,1,h),f);key(liquid,'location',(x,0,.27+h/2),f)
  linear(liquid)
  for cm in range(0,26,5):
   z=.27+cm*.14;line('column graduation',[(x+rad+.03,-.02,z),(x+rad+.17,-.02,z)],M['rubber'],.01);B.text('centimetre graduation',str(cm),(x+rad+.25,-.025,z),.1,M['rubber'],plane='XZ')
  line('bottom communicating elbow',[(x,0,.29),(x,0,.15)],glass,rad*.65)
 line('shared lower glass manifold',[(-(n-1)*spacing/2,0,.15),((n-1)*spacing/2,0,.15)],glass,.20);line('continuous colored liquid in manifold',[(-(n-1)*spacing/2,0,.15),((n-1)*spacing/2,0,.15)],fluid,.17)
 return {'camera_spec':{'location':[0,-17,5.6],'target':[0,0,2.1],'ortho_scale':max(7.2,n*1.3+.9)},'tube_count':n,'initial_heights_cm':P['heights_cm'],'damping':P['damping'],'gravity':9.8,'glass_rendering':'Thin transparent inspection-wall approximation blends clear transmission with a glass surface lobe so menisci remain legible under the render bounce budget.','fluid_motion':'Source-measured meniscus heights calibrated to each prompt, common bottom manifold; not unvalidated free CFD.','level_pixel_calibration':[float(slope),float(offset)],'volume_constraint':'Per-frame equal-area column sum normalized to the exact initial total, removing subpixel recovery drift; subpixel final equilibrium spread snapped to the common mean.'}

def picture_frames():
 setting('industrial','FRAME GLAZING / ASPECT RATIO');obs=[o for o in P['initial_objects'] if min(o['size'])>40]
 for j,o in enumerate(obs):
  c=xy(o['center']);w,h=np.array(o['size'])*.01;r=min(w,h)*.07;mat=paint('frame enamel '+str(j),o['rgb'],.43,.08)
  for x in [-w/2+r/2,w/2-r/2]:B.box('frame side moulding',(c[0]+x,c[1],.14),(r,h,.20),mat)
  for y in [-h/2+r/2,h/2-r/2]:B.box('frame end moulding',(c[0],c[1]+y,.14),(w-r*2,r,.20),mat)
  B.box('frame mat board',(c[0],c[1],.07),(w-r*2,h-r*2,.025),M['cream']);B.box('restrained reflective glazing',(c[0],c[1],.093),(w-r*2.2,h-r*2.2,.014),B.mat('glazing', (210,222,228),.08,transmission=.8))
  for dx in [-w*.4,w*.4]:screw((c[0]+dx,c[1]-h*.43,.25),r=.012)
 target=min(obs,key=lambda o:abs(o['size'][0]/o['size'][1]-1));inspector(target,0)
 return {'candidate_count':len(obs),'selected_source_center':target['center'],'aspect_ratios':[o['size'][0]/o['size'][1] for o in obs]}

def crossing_strings():
 setting('survey','FOUNDATION / STRING INTERSECTION');segments=P['segments'];a,b=map(np.array,segments[0]);c,d=map(np.array,segments[1]);u=b-a;v=d-c;t=np.linalg.solve(np.stack([u,-v],axis=1),c-a)[0];q=a+t*u
 for j,seg in enumerate(segments):
  z=.35+j*.035;line('taut survey string',[xy(k,z) for k in seg],paint('survey twine '+str(j),(35,48,39),.75),.017)
  for end in seg:
   e=xy(end);B.cyl('survey peg',(e[0],e[1],.18),.07,.36,M['wood']);B.torus('string peg head',(e[0],e[1],.37),.076,.014,M['steel'])
 rr=ring('registered projected intersection',xy(q),.17,red(),.48);curve_reveal(rr,max(1,P['frames']//4),P['frames']//2)
 return {'intersection_source_xy':q.tolist(),'geometry':'Strings at separate heights; red marker denotes their projected centerline intersection, not physical intersection.'}

def sailcloth():
 setting('tailor','SAIL LOFT / CROSS-SEAM REGISTRATION');ys=[xy((512,y))[1] for y in P['parallel_y']]
 for y in ys:board('straight seam guide batten',(0,y,.09),(10.7,.09,.16),M['wood'])
 for o in P['pins']:
  c=xy(o['center']);B.cyl('blue registration pin',(c[0],c[1],.055),.044,.045,paint('pin blue',(25,44,215),.42));B.sphere('pin head',(c[0],c[1],.08),.042,paint('pin blue',(25,44,215),.42),scale=(1,1,.5))
 start=xy(P['chosen_point'],.04);endx=xy((P['cross_x'],512))[0]
 for y in ys:
  cord=line('red chalk cross seam',[start,(endx,y,.041)],red(),.014);curve_reveal(cord,int(P['frames']*.23),P['frames'])
  pen=root('guided chalk holder');B.box('wooden chalk carriage',(0,0,.14),(.19,.19,.20),M['wood'],pen);B.cyl('red chalk tip',(0,0,.035),.018,.06,red(),pen)
  for f,t in enumerate(np.linspace(0,1,P['frames']),1):a=np.clip((t-.23)/.77,0,1);key(pen,'location',tuple(np.array(start)*(1-a)+np.array([endx,y,.04])*a),f)
  linear(pen)
 return {'chosen_source_point':P['chosen_point'],'reference_boundary_y':P['parallel_y'],'construction':'Opposing chalk carriages create the perpendicular through the exact source-selected point.'}

def medallions():
 setting('bakery','PIPED CONFECTIONERY / SIZE CYCLE');obs=P['icing_pieces']
 for j,o in enumerate(obs):
  c=xy(o['center']);rt=root('piped confectionery '+str(j),c);mat=paint('icing shade '+str(j),o['rgb'],.42,noise=.03);pts=[tuple((np.array(q)-o['center'])*[.01,-.01]) for q in o['polygon']];polygon('deposited icing body',pts,.02,.11,mat,rt);line('soft piped edge',[(x,y,.12) for x,y in pts+[pts[0]]],mat,.025,rt)
  if j==len(obs)-1:
   start=int(P['frames']*.2);end=int(P['frames']*.8);visibility(rt,start)
   for f in range(start+1,P['frames']+1):a=np.clip((f-start)/(end-start),.01,1);key(rt,'scale',(a,a,1),f)
   linear(rt);nozzle=root('working icing nozzle');B.cyl('stainless piping tip',(0,0,.31),.035,.32,M['steel'],nozzle);B.sphere('cloth piping bag',(0,0,.65),.15,M['cream'],nozzle,scale=(1,1,2))
   for f in range(start+1,end+1):a=(f-start)/(end-start);pt=pts[int(a*(len(pts)-1))];key(nozzle,'location',(c[0]+pt[0]*a,c[1]+pt[1]*a,0),f)
   visibility(nozzle,start,end);linear(nozzle)
 return {'piece_count':len(obs),'size_cycle':'large-medium-small-large-medium-small','contour':'Native per-sample silhouettes retained, including triangular piped pieces.','timing_adaptation':'Authored deposition reveal replaces line drawing; existing five pieces remain rigid.'}

def pleated_filter():
 setting('industrial','PLEATED FILTER / CREST INSPECTION');profile=P['profile'];pts=[xy(p,.14) for p in profile]
 # A physical folded strip has two parallel measured edges connected through depth.
 verts=[(x,y,z) for x,y,z in pts]+[(x,y,z+.42) for x,y,z in pts];n=len(pts);faces=[(i,i+1,i+1+n,i+n) for i in range(n-1)];paper=paint('fibrous filter paper',(194,187,147),.91,noise=.26);B.mesh('complete pleated filter media strip',verts,faces,paper);line('source measured blue folded edge',[(x,y,.61) for x,y,_ in pts],paint('blue edge seal',(28,67,185),.48),.028)
 for z in [.12,.59]:line('pleated cartridge side seal',[(x,y,z) for x,y,_ in pts],M['cream'],.03)
 for end in [pts[0],pts[-1]]:board('filter end clamp',(end[0],end[1],.33),(.15,.7,.7),M['steel'])
 seen=[]
 for f,rows in enumerate(P['red_annotations']):
  for o in rows:
   if o['area']<20:continue
   if any(np.linalg.norm(np.array(o['center'])-q)<30 for q in seen):continue
   c=xy(o['center']);rr=ring('peak ring',c,.14,red(),.7);dot=B.cyl('filled peak center',(c[0],c[1],.71),.035,.016,red());visibility(rr,f);visibility(dot,f);seen.append(np.array(o['center']))
 return {'peak_count':len(seen),'profile_samples':len(profile),'domain_mapping':'Exact source waveform is the designated folded-media edge; contextual strip edges are not additional tested curves.'}

def pan_lids():
 setting('industrial','RESTAURANT / PAN LID ORGANIZER');obs=P.get('circles',P['initial_objects']);rads=[min(o['size'])*.005 for o in obs];order=sorted(range(len(obs)),key=lambda j:-rads[j]);width=sum(rads)*2+.18*(len(obs)-1);cursor=-width/2;targets={}
 for j in order:targets[j]=(cursor+rads[j],-3.5,0);cursor+=rads[j]*2+.18
 n=P['frames'];P['render_frames']=max(n,len(obs)*14+10)
 for j,o in enumerate(obs):
  rt=root('complete pan lid '+str(j));r=rads[j];mat=paint('lid enamel '+str(j),o['rgb'],.28,.48);B.lathe('pressed lid body',[(.04,r*.99),(.10,r),(.17,r*.8),(.22,r*.3)],mat,rt);B.torus('rolled circular steel rim',(0,0,.09),r*.98,.027,M['steel'],rt);B.box('recessed lid handle',(0,0,.31),(r*.63,.10,.12),M['rubber'],rt);B.cyl('steam vent',(r*.65,0,.17),.025,.007,M['rubber'],rt)
  start=xy(o['center']);dest=targets[j];s=5+order.index(j)*14;fend=s+14
  # A visible overhead lifter permits crossing source-overlapping planar paths without collisions.
  for f,loc in [(1,start),(s,start),(s+3,(start[0],start[1],1.0)),(s+9,(dest[0],dest[1],1.0)),(s+12,dest),(P['render_frames'],dest)]:key(rt,'location',loc,f)
  linear(rt);grip=root('rubber padded lid lifter',parent=rt);B.box('gantry pickup crossbar',(0,0,.6),(r*.9,.08,.06),M['steel'],grip)
  for x in [-r*.4,r*.4]:line('padded lifting fingers',[(x,0,.6),(x,0,.23)],M['rubber'],.021,grip)
  visibility(grip,s-1,s+12)
 return {'final_descending_identity_order':order,'timing_adaptation':'Sequential supported pickup placements avoid source-overlap collisions; durations extended while preserving size, identity and final descending row.','design_adaptation':'Padded overhead lifter replaces planar pusher where source paths would intersect rigid lids.','render_frames':P['render_frames']}

def warehouse_shift():
 setting('industrial','WAREHOUSE / SYNCHRONOUS TRANSFER DECK');count=P['grid_n'];cell=10.24/count
 for i in range(count+1):
  a=-5.12+i*cell;line('fixed deck cell seam',[(a,-5.12,.018),(a,5.12,.018)],M['rubber'],.012);line('fixed deck cell seam',[(-5.12,a,.018),(5.12,a,.018)],M['rubber'],.012)
 for x in np.arange(-5,5,.45):
  for y in np.arange(-5,5,.45):B.sphere('omnidirectional floor bearing',(x,y,.035),.032,M['steel'])
 obs=P['pallets']
 for j,o in enumerate(obs):
  rt=root('loaded parcel pallet '+str(j));r=min(o['size'])*.0045;blue=paint('blue pallet coating',o['rgb'],.46)
  for x in [-r*.7,0,r*.7]:B.box('pallet under runner',(x,0,.09),(.16,r*2,.15),blue,rt)
  for y in np.linspace(-r*.85,r*.85,5):B.box('pallet top slat',(0,y,.205),(r*2,r*.29,.065),blue,rt)
  kraft=paint('corrugated packing carton',(164,121,67),.85,noise=.19)
  for x in [-r*.43,r*.43]:
   B.box('strapped parcel carton',(x,0,.44),(r*.79,r*1.56,.41),kraft,rt);B.box('paper parcel tape',(x,0,.652),(.055,r*1.56,.008),M['cream'],rt);label('PARCEL',(x,0,.662),.095,rt)
  follow(rt,o['path'])
 return {'mover_count':len(obs),'grid':[count,count],'direction':P['direction'],'step_count':P['step_count'],'mechanism':'Synchronized occupied transfer bearings under supported parcel pallets preserve the sample-specific direction and number of cells.'}

def archival_shelf():
 setting('archive','ARCHIVE / HEIGHT CLUSTER ACCESSION');obs=P['archive_cartons'];base=0;incoming_order=sorted([j for j,o in enumerate(obs) if o['incoming']],key=lambda j:obs[j]['insertion_position']);P['render_frames']=max(P['frames'],len(incoming_order)*16+12)
 for j,o in enumerate(obs):
  width=o['size'][0]*.01;h=o['size'][1]*.01;rt=root('archive accession carton '+str(j));kraft=paint('acid free archive greyboard',(172,159,124),.84,noise=.11);B.box('complete archival storage carton',(0,0,h/2+.06),(width,.68,h),kraft,rt,.017);B.box('removable carton lid',(0,0,h+.07),(width*1.025,.71,.08),kraft,rt,.012)
  band=paint('archive identification band '+str(j),o['rgb'],.56);B.box('gold or azure stock-status band',(0,-.346,h*.71),(width*.88,.012,.13),band,rt);B.box('catalog label sleeve',(0,-.356,h*.40),(width*.62,.014,.22),M['cream'],rt);B.text('accession identifier',str(j+1),(0,-.371,h*.40),.085,M['rubber'],rt,plane='XZ');B.torus('cloth pull-tab',(0,-.37,h*.15),.045,.012,M['rubber'],rt,axis='Y')
  startx=(o['center'][0]-512)*.01
  if o['incoming']:
   finalx=(o['path'][-1][0]-512)*.01;start=5+incoming_order.index(j)*16
   for frame,pos in [(1,(startx,0,0)),(start,(startx,0,0)),(start+4,(startx,-1.05,0)),(start+11,(finalx,-1.05,0)),(start+15,(finalx,0,0)),(P['render_frames'],(finalx,0,0))]:key(rt,'location',pos,frame)
   tag=B.text('zero based insertion position',str(o['insertion_position']),(0,-.38,h*.22),.13,M['cream'],rt,plane='XZ');visibility(tag,start+15)
  else:key(rt,'location',(startx,0,0),1)
  linear(rt)
 board('level archival shelf with front transfer aisle',(0,-.50,.01),(11,2.12,.10),M['wood'])
 for x in np.linspace(-5.2,5.2,40):
  for y in [-1.32,-1.05,-.78]:B.sphere('recessed omnidirectional shelf bearing',(x,y,.04),.024,M['steel'])
 board('shelf back',(0,.43,1.35),(11,.06,2.9),M['wood'])
 return {'camera_spec':{'location':[0,-18,8],'target':[0,0,1.2],'ortho_scale':12.5},'carton_count':len(obs),'motion':'Recovered native carton identities, heights, and final slots; sequential supported front-aisle routing preserves solid-object contact and avoids passing through occupied slots.','insertion_positions':P['insertion_positions'],'timing_adaptation':'One incoming carton at a time pulls forward onto the supported transfer aisle, slides past occupied shelf positions, and inserts into its exact final slot. Duration extends to avoid interpenetration; labels show zero-based final positions.','render_frames':P['render_frames']}

def bridge_signals():
 setting('survey','CLOSED BRIDGE / SIGNAL COMMISSIONING');water=B.mat('river water',(53,99,108),.1,.25);board('river channel',(0,0,-.04),(11,8,.10),water);board('single lane bridge deck',(0,0,.15),(9.8,2.8,.34),M['floor'])
 for y in [-1.45,1.45]:
  line('steel bridge guardrail',[(-5,y,.8),(5,y,.8)],M['steel'],.04)
  for x in np.linspace(-4.8,4.8,12):line('guardrail upright',[(x,y,.3),(x,y,.8)],M['steel'],.032)
 for j,signal in enumerate(P['signals']):
  x=-3.5 if j==0 else 3.5;y=0;B.box('signal service pedestal',(x,y,.24),(.55,.75,.45),M['rubber']);B.cyl('circular signal housing',(x,y,.65),.47,.3,M['rubber']);B.torus('signal weather bezel',(x,y,.82),.39,.045,M['steel']);mat=paint('signal lens '+str(j),(239,30,25),.28);bs=mat.node_tree.nodes.get('Principled BSDF');B.cyl('signal diagnostic face',(x,y,.821),.34,.016,mat)
  for f,on in enumerate(signal['red'],1):
   rgb=(239,25,22) if on else (23,222,35)
   for socket in ['Base Color','Emission Color']:bs.inputs[socket].default_value=B.rgba(rgb);bs.inputs[socket].keyframe_insert('default_value',frame=f)
   bs.inputs['Emission Strength'].default_value=1.4
  label('A' if j==0 else 'B',(x,.70,.36),.24,mat=M['cream']);B.box('closed commissioning barrier',(x+(.8 if j==0 else -.8),0,.58),(.15,2.55,.10),M['cream'])
  if any(v is not None for v in signal['digits']):
   board('countdown housing',(x,-.75,.42),(.65,.45,.17),M['rubber'])
   for value in sorted({v for v in signal['digits'] if v is not None}):
    digit=label(value,(x,-.75,.52),.27,mat=M['cream']);ff=[f for f,v in enumerate(signal['digits']) if v==value];visibility(digit,min(ff),max(ff))
 return {'initial_countdown':P['countdown_start'],'signal_states_measured':True,'countdown_recovery':P['countdown_recovery'],'mode':'Closed commissioning test; no traffic released under the source complementary lamp transitions.'}

def bearing_route():
 setting('industrial','BEARING INSPECTION / OPEN CHUTE');d=P['bearing'];path=np.array([xy(q,.62) for q in d['path']]);rad=d['radius_px']*.01
 # Source has only a projected curve. A supported machine route retains that projection.
 length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path[:,:2],axis=0),axis=1))];unique=[path[0]]
 for q in path[1:]:
  if np.linalg.norm(q-unique[-1])>.006:unique.append(q)
 pts=np.array(unique);tangent=np.gradient(pts[:,:2],axis=0);tangent/=np.maximum(np.linalg.norm(tangent,axis=1)[:,None],1e-5);normal=np.c_[-tangent[:,1],tangent[:,0]]
 for side in [-1,1]:
  railpts=[(p[0]+side*n[0]*(rad+.045),p[1]+side*n[1]*(rad+.045),p[2]-.01) for p,n in zip(pts,normal)];line('stainless guide rail',railpts,M['steel'],.025)
 verts=[(p[0]+side*n[0]*(rad+.085),p[1]+side*n[1]*(rad+.085),p[2]-rad) for side in [-1,1] for p,n in zip(pts,normal)];N=len(pts);B.mesh('continuous machined support trough',verts,[(i,i+1,i+1+N,i+N) for i in range(N-1)],M['steel'])
 for i in range(0,N,max(1,N//10)):
  p=pts[i];deck_z=p[2]-rad;B.cyl('chute adjustable support',(p[0],p[1],deck_z/2),.045,deck_z,M['steel'])
  n=normal[i];line('underslung mounting crossbar',[(p[0]-n[0]*(rad+.23),p[1]-n[1]*(rad+.23),deck_z-.055),(p[0]+n[0]*(rad+.23),p[1]+n[1]*(rad+.23),deck_z-.055)],M['steel'],.035)
  for side in [-1,1]:screw((p[0]+side*n[0]*(rad+.2),p[1]+side*n[1]*(rad+.2),deck_z-.035),r=.023)
 bearing=B.sphere('polished steel inspection bearing',tuple(path[0]),rad,paint('bearing hardened steel',(193,203,205),.14,.93))
 for f,(p,arc) in enumerate(zip(path,length),1):key(bearing,'location',tuple(p),f);key(bearing,'rotation_euler',(arc/max(rad,.001),0,0),f)
 linear(bearing)
 for o in P['platforms']:
  c=xy(o['center']);B.box('machined platform mounting foot',(c[0],c[1],.06),(.14,.14,.12),M['steel']);screw((c[0],c[1],.13),r=.018)
 mid=path[:,:2].mean(axis=0);extent=np.ptp(path[:,:2],axis=0);zoom=max(5.1,float(extent.max())+rad*2+1.45)
 return {'camera_spec':{'location':[float(mid[0]),float(mid[1])-3,24],'target':[float(mid[0]),float(mid[1]),0],'ortho_scale':zoom},'route_points':len(d['path']),'center_path_source':'Native measured projected sphere centers','depth_limitation':'Source is a 2D projected path without recoverable metric depth; this supported inspection chute instantiates that projection in one physical plane.','motion':'Kinematic motor-assisted test run; no claim of recovered free-gravity three-dimensional dynamics. Bearing contacts the elevated trough; all mounting hardware remains beneath or outside the rolling lane.'}

BUILDERS={'O-10':analogies,'O-12':analogies,'O-13':analogies,'O-14':analogies,'O-15':billiards,'O-16':lighting,'O-18':optics,'O-19':optics,'O-30':archival_shelf,'O-32':bearing_route,'O-33':bread_count,'O-34':survey_connect,'O-36':warehouse_shift,'O-37':lamp_sequence,'O-44':irrigation_rotors,'O-45':bracelet,'O-47':pallet_buffer,'O-52':bridge_signals,'O-53':watch,'O-55':manifold,'O-75':fluids,'G-168':picture_frames,'G-169':crossing_strings,'G-174':pan_lids,'G-189':sailcloth,'G-193':medallions,'G-202':pleated_filter}

def build(p,m,b):
 global P,M,B
 P,M,B=p,m,b
 if P['family'] not in BUILDERS:raise ValueError('Specific scene implementation not yet ready: '+P['family'])
 report=BUILDERS[P['family']]()
 semantic={'O-10':len(P.get('analogy_samples',[])),'O-12':len(P.get('analogy_samples',[])),'O-13':len(P.get('analogy_samples',[])),'O-14':len(P.get('analogy_samples',[])),'O-15':1,'O-16':2,'O-18':1,'O-19':1,'O-21':len(P.get('parquet_main',[]))+len(P.get('parquet_gap',[])),'O-23':P.get('toppling',{}).get('source_contract',{}).get('object_count'),'O-24':P.get('toppling',{}).get('source_contract',{}).get('object_count'),'O-25':len(P.get('modules',{}).get('static_parts',[]))+1,'O-29':sum(g['count'] for g in P.get('parcel_batches',[])),'O-30':len(P.get('archive_cartons',[])),'O-31':1+len([o for o in P['objects'] if o['birth']==0 and o['rgb'][0]>150 and o['rgb'][1]<100]),'O-32':1,'O-33':len(P['initial_objects']),'O-34':5,'O-36':len(P.get('pallets',[])),'O-37':len(P.get('lamps',[])),'O-38':len(P['initial_objects']),'O-44':4,'O-45':len(P.get('beads',[])),'O-47':len(P.get('tiles',[])),'O-52':2,'O-53':1,'O-55':P.get('polycube',{}).get('block_count'),'O-75':len(P.get('fluid_columns',[])),'G-168':report.get('candidate_count'),'G-169':2,'G-174':len(P.get('circles',[])),'G-189':len(P.get('pins',[])),'G-193':len(P.get('icing_pieces',[])),'G-202':1}
 report['semantic_object_count']=semantic[P['family']]
 report.update({'scene_implementation':'scene_b / specific manufactured and natural object builders','selection_id':P['family']+'-S1','pixel_exact':False,'natural_prompt':__import__('prompts_b').natural_prompt(P)})
 return report

def kinetic_books():
 d=P['toppling'];ph=d['physics'];contract=d['source_contract'];w,depth,h=ph['collision_envelope_dimensions'];n=contract['object_count'];scene=bpy.context.scene
 positions=np.array(ph.get('initial_centres_xy',[[x,0] for x in ph.get('initial_centres_x',[])]),float);yaws=ph.get('initial_yaws_rad',[-math.pi/2]*n);ground=.012
 floor=B.box('collision ground',(0,0,ground-.1),(40,40,.2),None,bevel=0);bpy.context.view_layer.objects.active=floor;bpy.ops.rigidbody.object_add();floor.rigid_body.type='PASSIVE';floor.rigid_body.friction=.76;floor.rigid_body.restitution=.005;bodies=[]
 for j,(x,y) in enumerate(positions):
  ob=B.box('book collision envelope',(x,y,ground+h/2),(w,depth,h),None,bevel=0);ob.rotation_mode='QUATERNION';ob.rotation_quaternion=Quaternion((0,0,1),yaws[j]);bpy.context.view_layer.objects.active=ob;bpy.ops.rigidbody.object_add();rb=ob.rigid_body;rb.type='ACTIVE';rb.collision_shape='BOX';rb.mass=.2;rb.friction=.70;rb.restitution=.005;rb.linear_damping=.18;rb.angular_damping=.24;rb.use_margin=True;rb.collision_margin=.0005;rb.use_deactivation=True;rb.deactivate_linear_velocity=.025;rb.deactivate_angular_velocity=.04;bodies.append(ob)
 world=scene.rigidbody_world;world.substeps_per_frame=48;world.solver_iterations=100;world.point_cache.frame_start=1;world.point_cache.frame_end=P['frames'];world.time_scale=1.4 if P['family']=='O-23' else 1
 ob=bodies[0];shift=-8 if P['family']=='O-23' else 0;ob.rigid_body.kinematic=True
 for f in [1,20+shift]:ob.rigid_body.keyframe_insert('kinematic',frame=f)
 ob.rigid_body.kinematic=False;ob.rigid_body.keyframe_insert('kinematic',frame=21+shift);direction=np.array([-math.sin(yaws[0]),math.cos(yaws[0])]);axis=Vector((-direction[1],direction[0],0));initial=Quaternion((0,0,1),yaws[0])
 for f,theta in [(1,0),(14,0),(16,.06),(18,.16),(20,.34)]:
  f=max(1,f+shift);key(ob,'rotation_quaternion',Quaternion(axis,theta)@initial,f);pos=positions[0]+direction*(depth/2-depth/2*math.cos(theta)+h/2*math.sin(theta));key(ob,'location',(pos[0],pos[1],ground+depth/2*math.sin(theta)+h/2*math.cos(theta)),f)
 for ob in bodies:
  linear(ob)
  if ob.animation_data and ob.animation_data.action:
   for fc in ob.animation_data.action.fcurves:
    if 'kinematic' in fc.data_path:
     for k in fc.keyframe_points:k.interpolation='CONSTANT'
 poses=[]
 for f in range(1,P['frames']+1):
  scene.frame_set(f);deps=bpy.context.evaluated_depsgraph_get();row=[]
  for ob in bodies:
   loc,q,_=ob.evaluated_get(deps).matrix_world.decompose();row.append((list(loc),list(q)))
  poses.append(row)
 angles=[math.degrees(math.acos(np.clip((Quaternion(q)@Vector((0,0,1))).z,-1,1))) for loc,q in poses[-1]];fallen=[j+1 for j,a in enumerate(angles) if a>35];standing=[j+1 for j,a in enumerate(angles) if a<3]
 if fallen!=contract['fallen_expected'] or standing!=contract['standing_expected']:raise ValueError(('Contact simulation does not match source outcome',fallen,standing,contract['fallen_expected'],contract['standing_expected']))
 for ob in bodies+[floor]:bpy.data.objects.remove(ob,do_unlink=True)
 scene.frame_set(1);setting('library','BOOK WORKSHOP / CONTACT CASCADE');palette=[(119,37,31),(22,82,75),(30,61,103),(139,103,42)];center=positions.mean(axis=0)
 for j in range(n):
  rt=root('complete hardcover book '+str(j+1));cloth=paint('book cloth '+str(j),palette[j%4],.87,noise=.22);paper=paint('cream cut paper',(224,211,178),.83,noise=.09)
  B.box('bound page block',(0,0,0),(w*.94,depth*.76,h*.95),paper,rt,.008)
  for y in [-depth*.46,depth*.46]:B.box('cloth hardcover board',(0,y,0),(w,depth*.08,h),cloth,rt,.008)
  B.box('rounded cloth spine',(-w*.48,0,0),(w*.065,depth,h),cloth,rt,.025)
  for z in np.linspace(-h*.44,h*.44,20):line('fine page signatures',[(w*.473,-depth*.32,z),(w*.473,depth*.32,z)],M['wood'],.0025,rt)
  B.text('printed book title','FIELD\nNOTES',(0,-depth*.508,.10),.13,M['cream'],rt,plane='XZ');B.text('book identity',str(j+1),(0,-depth*.51,-.40),.12,M['cream'],rt,plane='XZ');rt.rotation_mode='QUATERNION'
  for f,row in enumerate(poses,1):loc,q=row[j];key(rt,'location',(loc[0]-center[0],loc[1]-center[1],loc[2]),f);key(rt,'rotation_quaternion',q,f)
  linear(rt)
 pusher=root('single initiating push rod');B.cyl('wood push pad',(0,0,0),.08,.11,M['wood'],pusher);start=np.r_[positions[0]-center-direction*(depth/2+.15),h*.72];end=start+np.r_[direction*.35,0]
 for f,pos in [(1,start),(max(1,14+shift),start),(20+shift,end),(24+shift,start-np.r_[direction*.6,0])]:key(pusher,'location',pos,f)
 linear(pusher);visibility(pusher,0,24+shift);span=max(np.ptp(positions[:,0])+h*2,np.ptp(positions[:,1])+h*2,9)
 return {'fallen_final':fallen,'standing_final':standing,'physics':'Fresh Bullet contact simulation with conservative book envelopes; rendered poses replay the validated collision result.','timing_adaptation':'Native duration and rate, physical contact timing replaces schematic source pivots.','camera_spec':{'location':[7,-11,14],'target':[0,0,.5],'ortho_scale':span+2}}

def garden_blocks():
 setting('garden','LANDSCAPE / KEYED WALL MODULE');d=P['modules'];allparts=d['static_parts']+[d['incoming_part']];scale=.53;colors={'red':(147,63,40),'blue':(77,99,118),'black':(43,48,44),'white':(180,172,148)}
 for j,part in enumerate(allparts):
  rt=root('cast retaining wall unit '+str(j));sz=np.array(part['size_studs'])*[scale,scale,1.2*scale];w,dep,h=sz;mat=paint('cast mineral '+part['colour_class'],colors[part['colour_class']],.93,noise=.48)
  B.box('cast concrete module',(w/2,-dep/2,h/2),(w-.016,dep-.016,h-.025),mat,rt,.035)
  for x in np.linspace(.12,w-.12,max(2,int(w/.23))):line('cast drainage groove',[(x,-dep-.004,.12),(x,-dep-.004,h-.10)],M['rubber'],.012,rt)
  for x in [.08,w-.08]:B.box('interlock shoulder',(x,-dep/2,h-.01),(.10,dep*.72,.065),mat,rt,.015)
  for x in [w*.2,w*.8]:B.box('lifting socket',(x,-dep*.5,h+.023),(.08,.10,.015),M['rubber'],rt,.01)
  if j<len(allparts)-1:
   pos=np.array(part['position_grid'])*[scale,-scale,1.2*scale];rt.location=pos
   if pos[2]>.05:
    for x in [pos[0]+.12,pos[0]+w-.12]:B.cyl('temporary shoring post',(x,pos[1]-.12,pos[2]/2),.045,pos[2],M['steel']);B.box('shoring foot',(x,pos[1]-.12,.035),(.24,.24,.07),M['steel'])
  else:
   for pose in d['trajectory']['poses']:
    key(rt,'location',np.array(pose['position_grid'])*[scale,-scale,1.2*scale],pose['frame']+1);show(rt,pose['visible'],pose['frame']+1)
   linear(rt);beam=root('lifting yoke');B.box('lifting crossbar',(w/2,-dep/2,h+.45),(w+.2,.11,.12),M['steel'],beam)
   for x in [w*.2,w*.8]:line('taut lifting sling',[(x,-dep/2,h+.03),(x,-dep/2,h+.45)],M['rubber'],.018,beam)
   line('hoist cable',[(w/2,-dep/2,h+.5),(w/2,-dep/2,h+9)],M['steel'],.013,beam)
   for pose in d['trajectory']['poses']:key(beam,'location',np.array(pose['position_grid'])*[scale,-scale,1.2*scale],pose['frame']+1);show(beam,pose['visible'],pose['frame']+1)
   linear(beam)
 return {'module_count':len(allparts),'source_grid':d['camera']['grid_to_physical_matrix'],'support':'Visible crane slings support the incoming unit; temporary posts carry source cantilevers.','camera_spec':{'location':[-12,-12,14],'target':[0,0,2.2],'ortho_scale':12.7}}

BUILDERS.update({'O-23':kinetic_books,'O-24':kinetic_books,'O-25':garden_blocks})

def parcel_rover():
 setting('industrial','DISPATCH / GATED PARCEL CONSOLIDATION');batches=P['parcel_batches'];moving=next(g for g in batches if g['moving']);total=sum(g['count'] for g in batches);rt=root('omnidirectional parcel rover');coat=paint('rover red coating',(191,42,34),.44,.15)
 B.box('rover chassis',(0,0,.18),(1.1,.9,.24),coat,rt);B.box('rubber safety bumper',(0,0,.11),(1.17,.96,.09),M['rubber'],rt)
 for x in [-.46,.46]:
  for y in [-.4,.4]:B.cyl('omni traction wheel',(x,y,.105),.11,.09,M['rubber'],rt,axis='Y');B.cyl('wheel bearing',(x,y,.105),.045,.096,M['steel'],rt,axis='Y')
 B.box('parcel tote base',(0,0,.35),(.99,.79,.07),M['cream'],rt)
 for x in [-.5,.5]:B.box('transparent tote side',(x,0,.59),(.025,.80,.48),M['glass'],rt)
 for y in [-.4,.4]:B.box('transparent tote end',(0,y,.59),(1,.025,.48),M['glass'],rt)
 follow(rt,moving['path']);cursor=0;counter=[]
 for gi,g in enumerate(batches):
  c=xy(g['center']);pickup=0 if g['moving'] else g['pickup_frame'];counter.append((pickup,g['count']))
  if not g['moving']:
   B.box('stationary transfer cradle',(c[0],c[1],.07),(1.12,.9,.12),M['steel'])
   for j in range(6):B.cyl('cradle transfer roller',(c[0]-.43+j*.17,c[1],.15),.045,.78,M['rubber'],axis='Y')
   label('BATCH '+str(g['count']),(c[0],c[1]-.60,.03),.13)
  for j in range(g['count']):
   parcel=root('conserved parcel '+str(cursor));width=.15;dest=np.array([-.38+(cursor%5)*.19,-.27+((cursor//5)%3)*.19,.45+(cursor//15)*.13]);color=paint('parcel batch band '+str(gi),g['rgb'],.6)
   B.box('kraft parcel sleeve',(0,0,0),(width,.15,.11),M['wood'],parcel,.012);B.box('colored tracking band',(0,0,.06),(.045,.151,.008),color,parcel);B.box('barcode label',(.036,0,.066),(.058,.078,.008),M['cream'],parcel)
   for k in range(5):B.box('barcode bar',(.012+k*.009,0,.072),(.003,.052,.004),M['rubber'],parcel,0)
   for f,roverpos in enumerate(moving['path']):
    target=np.array(xy(roverpos))+dest;start=np.array([c[0]-.35+(j%4)*.21,c[1]-.22+(j//4)*.21,.23]);a=1 if g['moving'] else np.clip((f-(pickup-5))/5,0,1);pos=start*(1-a)+target*a;pos[2]+=.13*math.sin(math.pi*a);key(parcel,'location',pos,f+1)
   linear(parcel);cursor+=1
 counts=sorted(counter);value=0
 for j,(f,add) in enumerate(counts):
  value+=add;ob=label(value,(0,0,.87),.23,rt,M['rubber']);visibility(ob,f,counts[j+1][0]-1 if j+1<len(counts) else None)
 centers=np.array([g['center'] for g in batches]);world=np.array([xy(c) for c in centers]);mid=world.mean(0);extent=max(np.ptp(world[:,0]),np.ptp(world[:,1]))+3.3
 return {'camera_spec':{'location':[float(mid[0]),float(mid[1]-3),24],'target':[float(mid[0]),float(mid[1]),0],'ortho_scale':max(8,extent)},'parcel_count_conserved':total,'batch_sizes':[g['count'] for g in batches],'pickup_frames':[g['pickup_frame'] for g in batches if not g['moving']],'timing_adaptation':'Five-frame visible pickup interpolation replaces instantaneous source reassignment; each acquired parcel remains visible in the tote.','rule':'Collector count equals initial parcel count plus complete eligible transferred batches.'}

def vacuum_collection():
 setting('industrial','WORKSHOP / CALIBRATED VACUUM INTAKE');black=[o for o in P['objects'] if max(o['rgb'])<65];collector=max(black,key=lambda o:o['observations']);targets=[o for o in P['objects'] if o['birth']==0 and o['rgb'][0]>150 and o['rgb'][1]<100];head=root('telescopic iris service head');ordered=sorted(targets,key=lambda o:o['death']);base=max(min(collector['size']),min(ordered[0]['size']))*.005
 B.cyl('open dark intake well',(0,0,.23),base*.94,.10,M['rubber'],head);B.torus('calibrated aperture rim',(0,0,.31),base,.035,M['steel'],head)
 for j in range(12):
  a=j*math.tau/12;leaf=B.box('overlapping iris leaf',(math.cos(a)*base,math.sin(a)*base,.25),(.11,base*.40,.025),M['steel'],head,.005);leaf.rotation_euler.z=a;label(str(j),(math.cos(a)*(base+.05),math.sin(a)*(base+.05),.33),.032,head)
 for f,pt in enumerate(collector['path'],1):
  key(head,'location',xy(pt),f);ratio=1.0
  for o in ordered:ratio*=1+.4*float(np.clip((f-1-o['death'])/5,0,1))
  key(head,'scale',(ratio,ratio,1),f)
 linear(head);can=(5.0,4.6,.7);binradius=max(min(o['size'])*.005 for o in targets)+.08;clearwall=B.mat('clear inspection vacuum acrylic',(223,237,239),.08,transmission=.45);nt=clearwall.node_tree;bs=nt.nodes.get('Principled BSDF');out=nt.nodes.get('Material Output');transparent=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.91;nt.links.new(bs.outputs[0],mix.inputs[1]);nt.links.new(transparent.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs['Surface']);B.lathe('clear cylindrical catch chamber',[(.04,binradius),(1.4,binradius),(1.4,binradius-.018),(.04,binradius-.018)],clearwall,center=(can[0],can[1],0));B.cyl('transparent sealed inspection lid',(can[0],can[1],1.42),binradius,.025,clearwall);B.torus('catch chamber lower rim',(can[0],can[1],.055),binradius,.026,M['steel']);B.torus('catch chamber upper seal',(can[0],can[1],1.42),binradius,.023,M['rubber']);B.box('offset vacuum filter motor',(3.6,5.65,.43),(.65,.7,.8),M['rubber']);line('vacuum exhaust connection',[(can[0],can[1],1.44),(4,5.4,1.55),(3.6,5.65,.86)],M['rubber'],.055)
 def hosepoint(f,t):
  start=np.array(xy(collector['path'][min(f,P['frames']-1)],.32));end=np.array([can[0],can[1],1.38]);pt=start*(1-t)+end*t;pt[2]+=1.3*math.sin(math.pi*t);return pt
 hose=line('clear flexible capture hose',[tuple(hosepoint(0,t)) for t in np.linspace(0,1,25)],clearwall,.13)
 for f in range(P['frames']):
  for point,t in zip(hose.data.splines[0].points,np.linspace(0,1,25)):point.co=(*hosepoint(f,t),1);point.keyframe_insert('co',frame=f+1)

 order=sorted(targets,key=lambda o:o['death']);radii=[]
 for j,o in enumerate(order):
  c=np.array(xy(o['center'],.09));r=min(o['size'])*.005;foam=paint('red test foam '+str(j),o['rgb'],.92,noise=.38);plug=B.cyl('conserved foam test plug',c,r,.15,foam);pickup=o['death']+1;end=np.array([can[0],can[1],.12+j*.17]);radii.append(r)
  # Captured plugs are visibly compressed through the clear transport line, then recover in the catch bin.
  for f in range(P['frames']):
   a=np.clip((f-pickup)/6,0,1);pos=c if f<pickup else hosepoint(f,min(a/.8,1)) if a<.8 else np.array([can[0],can[1],1.38])*(1-(a-.8)/.2)+end*((a-.8)/.2);key(plug,'location',pos,f+1);s=1 if f<pickup or a>=1 else min(.10/r,1);key(plug,'scale',(s,s,1),f+1)
  linear(plug)
 return {'capture_target_diameters':[r*2 for r in radii],'intake_size_source':'Native initial diameter with at most contour-quantization correction for first eligible foam plug; each completed intake expansion is exactly 1.4×, interpolated over five frames.','mechanism_limit':'Compressible foam plugs use an authored six-frame transparent-transfer trajectory; source disappearance is replaced by visible collection.','targets_conserved':len(targets)}

def candy_inspection():
 setting('bakery','INSPECTION / REGISTERED COLOR FILTER');obs=P['initial_objects'];majority=P['majority_rgb'];collection=bpy.data.collections.new('Non-majority sweets and their shadows');bpy.context.scene.collection.children.link(collection);count=len(obs);cols=5;rows=math.ceil(count/cols)
 B.box('confectionery tray backing',(0,0,.03),(8.5,rows*1.5+.3,.12),M['wood'])
 for j,o in enumerate(obs):
  c=((j%cols-2)*1.65,(rows/2-.5-j//cols)*1.5,.19);rt=root('wrapped sweet '+str(j),c);foil=paint('foil '+str(o['rgb']),o['rgb'],.27,.64,noise=.14);B.box('wrapped candy center',(0,0,.14),(.83,.64,.26),foil,rt,.11)
  for side in [-1,1]:
   for k in range(7):line('crimped foil twist',[(side*.4,(k-3)*.06,.14),(side*.66,(k-3)*.1,.10+.02*(k%2))],foil,.025,rt)
  B.box('embossed wrapper seam',(0,0,.282),(.52,.015,.007),M['cream'],rt,.001)
  B.box('tray pocket divider',(c[0]-.79,c[1],.14),(.025,1.45,.2),M['cream'])
  minority=o['rgb']!=majority
  for q in all_children(rt):
   if minority:
    for old in list(q.users_collection):old.objects.unlink(q)
    collection.objects.link(q)
   else:q.pass_index=87
 scene=bpy.context.scene;full=scene.view_layers[0];full.name='Full assortment';full.use_pass_object_index=True;clean=scene.view_layers.new('Registered clean plate');clean.layer_collection.children[collection.name].exclude=True;scene.use_nodes=True;tree=scene.node_tree;tree.nodes.clear();a=tree.nodes.new('CompositorNodeRLayers');a.layer=full.name;b=tree.nodes.new('CompositorNodeRLayers');b.layer=clean.name;mix=tree.nodes.new('CompositorNodeMixRGB');tree.links.new(a.outputs['Image'],mix.inputs[1]);tree.links.new(b.outputs['Image'],mix.inputs[2])
 for f,alpha in enumerate(P['fade_alpha'],1):mix.inputs[0].default_value=1-alpha;mix.inputs[0].keyframe_insert('default_value',frame=f)
 mask=tree.nodes.new('CompositorNodeIDMask');mask.index=87;tree.links.new(a.outputs['IndexOB'],mask.inputs[0]);lock=tree.nodes.new('CompositorNodeMixRGB');tree.links.new(mask.outputs[0],lock.inputs[0]);tree.links.new(mix.outputs[0],lock.inputs[1]);tree.links.new(a.outputs['Image'],lock.inputs[2]);output=tree.nodes.new('CompositorNodeComposite');tree.links.new(lock.outputs[0],output.inputs[0])
 return {'category_counts':P['category_counts'],'majority_rgb':majority,'mechanism':'Full scene and registered clean plate composited by source-derived alpha, including minority shadows and reflections; majority object mask retains its full-scene pixels.','layout_adaptation':'Separated tray pockets preserve category frequency rather than overlapping source silhouettes.','transfer_type':'representational'}

BUILDERS.update({'O-29':parcel_rover,'O-31':vacuum_collection,'O-38':candy_inspection})

def parquet_repair():
 setting('tailor','PARQUET REPAIR / FIT THE MISSING PANEL');main=P['parquet_main'];gap=P['parquet_gap'];candidates=P['parquet_candidates'];pitch=.70;wood=B.pbr('WoodFloor051',(126,85,46),3)
 def grid(obs):
  pts=np.array([o['center'] for o in obs]);delta=pts-pts.min(0);steps=[v for a in [0,1] for v in np.diff(sorted(set(np.round(pts[:,a]/2)*2))) if v>20];step=min(steps) if steps else 60;return np.rint(delta/step).astype(int)
 target=grid(gap);signature=lambda pts:sorted(map(tuple,pts));matches=[j for j,obs in enumerate(candidates) if obs and signature(grid(obs))==signature(target)]
 if len(matches)!=1:raise ValueError(('Parquet candidate ambiguity',matches,[grid(q).tolist() if q else [] for q in candidates],target.tolist()))
 selected=matches[0];gcenter=np.mean([o['center'] for o in gap],0);gxy=np.array(xy(gcenter));dshape=target-target.mean(0)
 def tile(parent,pos,j):
  x,y=pos
  for k in range(3):B.box('tongue-and-groove parquet strip',(x,y+(k-1)*pitch/3,.10),(pitch-.022,pitch/3-.010,.15),wood,parent,.008)
  line('fine endgrain seam',[(x-pitch*.43,y-pitch*.35,.18),(x+pitch*.43,y-pitch*.35,.18)],M['rubber'],.004,parent)
 for j,o in enumerate(main):c=xy(o['center']);tile(None,c[:2],j)
 for j,obs in enumerate(candidates):
  pts=grid(obs);pts=pts-pts.mean(0);c=np.array([(j-1.5)*2.30,-3.65,0]);rt=root('candidate repair panel '+str(j+1),c)
  for k,(x,y) in enumerate(pts):tile(rt,(x*pitch,-y*pitch),k)
  label(j+1,(c[0],c[1]-.96,.035),.19)
  if j==selected:
   grip=root('panel lifting yoke',parent=rt);B.box('lifting crossbar',(0,0,.6),(1.7,.08,.10),M['steel'],grip)
   for x in [-.55,.55]:B.cyl('panel suction grip',(x,0,.23),.12,.06,M['rubber'],grip);line('short lifting suspension',[(x,0,.26),(x,0,.6)],M['steel'],.017,grip)
   line('lifting hoist cable',[(0,0,.65),(0,0,7)],M['steel'],.01,grip);visibility(grip,int(P['frames']*.34),int(P['frames']*.78))
   for f,t in [(1,0),(int(P['frames']*.35),0),(int(P['frames']*.75),1),(P['frames'],1)]:pos=c*(1-t)+gxy*t;pos[2]=.45 if 0<t<1 else 0;key(rt,'location',pos,f)
   # Explicit lift, translate, lower stages keep the repair panel clear of the existing parquet.
   key(rt,'location',c+[0,0,.55],int(P['frames']*.44));key(rt,'location',gxy+[0,0,.55],int(P['frames']*.70));linear(rt)
 for o in gap:
  c=xy(o['center']);w=grid(gap);rr=line('gap inspection chalk',[(c[0]-.34,c[1]-.34,.022),(c[0]+.34,c[1]-.34,.022),(c[0]+.34,c[1]+.34,.022),(c[0]-.34,c[1]+.34,.022),(c[0]-.34,c[1]-.34,.022)],red(),.012);visibility(rr,0,int(P['frames']*.75))
 tool((5.7,-1,.03),'brush')
 return {'selected_candidate':selected+1,'gap_cells':len(gap),'candidate_cell_counts':[len(q) for q in candidates],'layout_adaptation':'Candidate staging positions and cell pitch normalized to physical-size repair panels; gap pattern, candidate order, and answer retained.','timing_adaptation':'Supported lift–translate–lower placement replaces two-dimensional source scaling and placement.'}

BUILDERS['O-21']=parquet_repair
