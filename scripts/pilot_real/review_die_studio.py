"""O-13: real cutting dies and leather patches on a craft bench."""
import math
import bpy
import kits as K
import render_designs as b
from review_objects import surface
from review_props import cutout
from review_analogy_profiles import profile, shapes, styles, inset
from review_kitchen_motion import smooth


def ring_mesh(name,outer,inner,low,high,material,root):
    n=len(outer);assert n==len(inner)
    vertices=[(x,y,z) for z in (low,high) for ring in (outer,inner) for x,y in ring]
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces += [(i,j,j+2*n,i+2*n),(i+n,i+3*n,j+3*n,j+n),
                  (i+2*n,j+2*n,j+3*n,i+3*n),(i,i+n,j+n,j)]
    return b.mesh(name,vertices,faces,material,root)


def style_timeline(P,cell,shape):
    """Per-frame style of one cell from the recorded state: 'filled', 2 (thick lip) or 1 (thin lip).

    Owner review (O-13): the outline must appear and then be filled, exactly when the abstract
    does it. The recovered state measures each frame's fill and stroke coverage; a cell clipped
    by the frame edge (the moved copy in 00000 leaves the canvas at frame 66 and then reads as
    solid) keeps its previous style, and single-frame flickers are removed.
    Coverage is measured inside the outer contour, so a solid shape with a hole (the crescent of
    00001) covers only its ring: 'filled' is judged against that shape's own solid coverage.
    """
    poly,holes=profile(shape)
    area=lambda r:abs(sum(r[i][0]*r[i-1][1]-r[i-1][0]*r[i][1] for i in range(len(r))))/2
    solid=1-sum(area(h) for h in holes)/area(poly)
    norm=P.get('normalization') or {'scale':1.0,'offset':[0.0,0.0]}
    top=norm['offset'][1];bottom=top+P['height']*norm['scale']
    left=norm['offset'][0];right=left+P['width']*norm['scale']
    raw=[];prev=None
    for st in cell['states']:
        cx,cy=st['center'];w,h=st['size']
        clipped=cy-h/2<top+2 or cy+h/2>bottom-2 or cx-w/2<left+2 or cx+w/2>right-2
        if st.get('coverage',0)>=.9*solid:style='filled'
        elif st.get('coverage',0)>=.2:style=2
        else:style=1
        if clipped and prev is not None:style=prev
        raw.append(style);prev=style
    out=list(raw)
    for i in range(1,len(raw)-1):
        if raw[i-1]==raw[i+1]!=raw[i]:out[i]=raw[i-1]
    return out


def scene(P,m,api):
    S=.020;nativeS=12/1024
    b.box('Leatherworking maple bench',(0,0,-.24),(21,22,.48),m['maple'],bevel=.08)
    b.box('Leather studio plaster wall',(0,11,4),(30,.2,9),m['cream_ptd'])
    leather=surface('Supple vegetable-tanned leather',(151,95,49),.82,130,.010)
    b.box('Leather cutting mat',(0,0,.017),(14.7,14.8,.034),surface('Worn cutting board',(100,126,113),.89,120,.004),bevel=.04)
    b.cyl('Rolled leather hide',(-4,8.4,.54),.53,3.5,leather,axis='X')
    for x in (-5.76,-2.24):b.cyl('Leather roll hollow core',(x,8.4,.54),.19,.014,m['walnut'],axis='X')
    b.box('Loose leather hide',(1.1,8.5,.045),(2.7,2.1,.06),leather,bevel=.03)
    b.cyl('Leather mallet handle',(4.4,8.1,.20),.095,1.9,m['walnut'],axis='Y')
    b.cyl('Leatherworking rawhide mallet head',(4.4,8.95,.30),.30,.96,m['cream_ptd'],axis='X')
    b.box('Steel cutting ruler',(-6.4,7.7,.06),(.32,3.3,.06),m['steel'],bevel=.008)
    for j in range(30):b.box('Ruler tick',(-6.42,6.24+j*.10,.094),(.20 if j%5==0 else .10,.01,.003),m['black'],bevel=0)
    # Owner review: photorealistic detail. Props that occlude and cast onto each other
    # are what read as depth; an empty bench renders flat however good the materials are.
    tool=b.root('Leatherworker tool block',(6.2,7.4,0))
    b.box('Awl block',(0,0,.38),(1.5,1.0,.76),m['walnut'],tool,bevel=.05)
    for j,(dx,h) in enumerate([(-.5,1.5),(-.18,1.25),(.16,1.7),(.5,1.35)]):
        b.cyl('Awl handle',(dx,0,.76+h*.28),.075,h*.56,m['walnut'],tool)
        b.cyl('Awl steel shaft',(dx,0,.76+h*.72),.022,h*.5,m['steel'],tool)
    for j,(sx,col) in enumerate([(-7.0,(158,42,44)),(-7.0,(46,72,132)),(-7.0,(196,168,72))]):
        b.cyl('Waxed thread spool',(sx+j*.86,5.3,.34),.30,.68,
              surface('Waxed linen thread',col,.86,220,.012),axis='Z')
        b.cyl('Spool core',(sx+j*.86,5.3,.70),.10,.06,m['walnut'])
    b.box('Leather offcut',(3.0,-6.0,.045),(2.3,1.3,.05),leather,bevel=.03)
    b.box('Leather offcut',(3.6,-6.4,.10),(1.7,1.0,.05),leather,bevel=.03)
    b.cyl('Enamel mug',(-6.5,-5.6,.44),.42,.88,m['cream_ptd'])
    b.torus('Mug handle',(-6.02,-5.6,.50),.24,.045,m['cream_ptd'],axis='X')
    b.box('Bench edge strop',(-7.6,.4,.10),(.9,5.0,.12),leather,bevel=.02)
    records=[];source_styles=styles(P['family'],P['sample']);rowshapes=shapes(P['family'],P['sample'])
    # Dye colour = the source's solid pigment, the median colour of every solid state. The
    # reference outline's anti-aliased strokes read paler (00001: 164,56,75 against a solid
    # 162,40,40), which the now-visible leather fill would carry as pink instead of red.
    solid_rgb=[st['rgb'] for c in P['review_cells']
               for st,look in list(zip(c['states'],style_timeline(P,c,rowshapes[c['row']])))[c['birth']:] if look=='filled']
    dye=[sorted(v[k] for v in solid_rgb)[len(solid_rgb)//2] for k in range(3)] if solid_rgb else None
    for index,cell in enumerate(P['review_cells']):
        row=cell['row'];col=cell['col'];x=(col-1)*4.65;y=3.55 if row==0 else -2.85
        base=next(c for c in P['review_cells'] if c['row']==row and c['col']==0)['states'][0]
        size=base['size'];rgb=dye or next(c for c in P['review_cells'] if c['row']==0 and c['col']==0)['states'][0]['rgb']
        poly,holes=profile(rowshapes[row]);points=[(q[0]*size[0]*S,-q[1]*size[1]*S) for q in poly]
        inner=[[(q[0]*size[0]*S,-q[1]*size[1]*S) for q in h] for h in holes]
        timeline=style_timeline(P,cell,rowshapes[row])
        used=set(timeline[cell['birth']:])
        style=timeline[cell['birth']]
        root=b.root('Rigid cutting die board '+str(index))
        b.box('Leatherworker presentation board',(0,0,.10),(4.03,3.55,.20),m['walnut'],root,bevel=.045)
        b.box('Cork die backing',(0,0,.214),(3.90,3.42,.028),surface('Fine cork backing',(194,161,114),.94,170,.009),root,bevel=.016)
        # Every board carries a real steel die: the outline. Its coloured lip is thin or thick
        # as the source outline is; a dyed leather insert pressed into the die is the fill.
        pigment=surface('Powder-coated die safety lip',rgb,.36,120,.002)
        lips={};wall=min(size[0]*S,size[1]*S)
        for ring in [points,*inner]:
            thin_hole=inset(ring,1-.044/min(size[0]*S,size[1]*S)*2)
            ob=ring_mesh('Hollow steel leather cutting die',ring,thin_hole,.233,1.16,m['steel'],root)
            bevel=ob.modifiers.new('Folded steel die edge','BEVEL');bevel.width=.006;bevel.segments=2
            for k in range(7):
                z=.42+k*.095
                b.tube('Knurled die grip band',[(a,v,z) for a,v in ring+[ring[0]]],.0075,
                       m['black_ptd'] if k%2 else m['steel'],root)
            b.tube('Sharp polished cutting edge',[(a,v,.238) for a,v in ring+[ring[0]]],.008,m['chrome'],root)
            b.tube('Die shoulder highlight',[(a,v,1.205) for a,v in ring+[ring[0]]],.010,m['chrome'],root)
            for weight,depth in ((1,.044),(2,.115)):
                if weight in used or ('filled' in used and weight==1):
                    hole=inset(ring,1-depth/wall*2)
                    lips.setdefault(weight,[]).append(ring_mesh('Colored protective die grip',ring,hole,1.13,1.20,pigment,root))
        patch=None
        if 'filled' in used:
            patch=b.root('Pressed leather fill '+str(index))
            patch.parent=root
            # Review flag (render_attribute_mismatch, "no die is solid, the fill change is
            # subtle"): the insert fills the die up to just under its lip, so a filled die reads
            # as one solid dyed shape and removing the insert leaves an open steel frame. Its
            # footprint sits 8 mm inside the steel wall (and outside a hole's wall) so no face
            # is coplanar with the die.
            # The profile is mirrored into bench y, which turns its loops clockwise; the prism
            # and its boolean hole cutter need counter-clockwise loops or the crescent's hole
            # is not cut (the boolean of two inside-out solids leaves the insert whole).
            ccw=lambda r:r if sum(r[i-1][0]*r[i][1]-r[i][0]*r[i-1][1] for i in range(len(r)))>0 else r[::-1]
            body=ccw(inset(points,1-(.044+.008)/wall*2));gaps=[ccw(inset(h,1+.008/wall*2)) for h in inner]
            ob=cutout('Dyed leather die insert',body,gaps,.233,1.10,surface('Dyed leather patch',rgb,.72,160,.020),patch)
            bevel=ob.modifiers.new('Soft leather edges','BEVEL');bevel.width=.014;bevel.segments=3
            for ring in [inset(body,.975),*[inset(h,1.025) for h in gaps]]:
                b.tube('Leather edge tooling',[(a,v,1.102) for a,v in ring+[ring[0]]],.008,m['walnut'],patch)
        styled=set()
        for f,st in enumerate(timeline):
            alive=not cell['birth'] or f>=cell['birth']
            lip=1 if st=='filled' else st
            for weight,obs in lips.items():
                for ob in obs:
                    api.set_visible(ob,alive and weight==lip,f+1);styled.add(ob.name)
            if patch is not None:
                # The fill is pressed in: it is visible from the source frame, dropping the last
                # 0.9 units into the die over three frames; on the source frame that removes the
                # fill it is gone, leaving the open die.
                on=st=='filled' and alive
                start=max(next((g for g in range(f,-1,-1) if (timeline[g]=='filled')!=(st=='filled')),-1)+1,cell['birth'])
                # a fill already present when the board is set down arrives with the board
                u=1.0 if start==cell['birth'] else min(1.0,(f-start+1)/3)
                patch.location=(0,0,.9*(1-u) if on else .9)
                patch.keyframe_insert('location',frame=f+1)
                for ob in [patch,*patch.children_recursive]:
                    api.set_visible(ob,on,f+1);styled.add(ob.name)
        # Boards retain fixed geometry; the third board follows the native shift.
        # Owner review (O-13): the source shows each new shape appear IN PLACE and then change
        # style there. A board sliding in from the right spent the source's short "filled" phase
        # in motion, so a board is now set down in place at the source's birth frame (a short
        # 3-frame lowering) and is absent before it.
        path=[]
        for f,state in enumerate(cell['states']):
            birth=cell['birth']
            lower=0.0 if not birth else (1.0-smooth((f-birth+1)/3)) if f>=birth else 1.0
            shift=-(state['center'][1]-base['center'][1])*nativeS if col==2 else 0
            position=[x,y+shift,1.2*lower];root.location=position;root.keyframe_insert('location',frame=f+1);path.append(position)
            if birth:
                for ob in [root,*root.children_recursive]:
                    if ob.name in styled:
                        continue  # lips and the fill carry their own per-frame visibility
                    api.set_visible(ob,f>=birth,f+1)
        if col==2:
            for side in (-1,1):b.box('Board motion guide',(x+side*2.09,y,.045),(.065,7.0,.09),m['alu'],bevel=.014)
        # Review flag (render_extra_cue): the printed labels marked the empty answer places.
        # The abstract shows only arrows between the columns, so the bench carries those.
        if col<2:
            ax=x+2.325
            b.tube('Chalk comparison arrow',[(ax-.42,y,.035),(ax+.30,y,.035)],.035,m['paperwhite'])
            K.prism('Chalk arrow tip',[(ax+.42,y),(ax+.22,y+.16),(ax+.22,y-.16)],.03,.04,m['paperwhite'])
        records.append(dict(row=row,col=col,shape=rowshapes[row],source_size=size,source_style=style,style_timeline=timeline,
                            rgb=rgb,polygon=poly,holes=holes,world_path=path,birth=cell['birth'],rigid=True))
    b.area('Leather bench key light',(-5.5,-4.0,11.0),2200,6,(0,1.0,0.4),(1,.95,.88))
    b.area('Leather bench rim light',(7.5,6.5,7.5),700,5,(0,0,0.4),(.86,.90,1))
    # Camera stays at the published 55 degrees (the staging was not part of the request); the
    # insert now fills the die to its lip, so the fill reads without looking straight down.
    return ((-7.1,-6.8,7.1,9.3,1.35),dict(perspective_elevation=55,frame_cache='all',physical_die_cells=records,
        source_transform=P['review_transform'],natural_prompt='On a detailed leatherworker bench, real steel cutting dies with colored protective lips stand on cork-lined wooden presentation boards; a die holding a dyed leather insert is the solid shape, an empty die is the outline. New boards are set down in place when the reference shows a new shape, inserts are pressed into or taken out of the dies when the reference fills or empties a shape, and the last board slides up or down by the source displacement. All dies, leather inserts and boards remain rigid. A leather roll, rawhide mallet, ruler, work mat and maple bench establish the craft setting.',
        fidelity_note='Reviewed sample-specific silhouettes, nested circular loops, relative rim weights and vertical shifts are retained. Each cell follows the per-frame fill/outline timeline recovered from the source (insert in = filled, empty die = outline, lip weight = stroke weight) and appears at its source birth frame in place.'),'art_studio_2k.hdr',.34)


BUILDERS={'leather_cutting_die_analogy':scene}
