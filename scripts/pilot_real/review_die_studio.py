"""O-13: real cutting dies and leather patches on a craft bench."""
import math
import bpy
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
    records=[];source_styles=styles(P['family'],P['sample']);rowshapes=shapes(P['family'],P['sample'])
    for index,cell in enumerate(P['review_cells']):
        row=cell['row'];col=cell['col'];x=(col-1)*4.65;y=3.55 if row==0 else -2.85
        base=next(c for c in P['review_cells'] if c['row']==row and c['col']==0)['states'][0]
        size=base['size'];rgb=next(c for c in P['review_cells'] if c['row']==0 and c['col']==0)['states'][0]['rgb']
        poly,holes=profile(rowshapes[row]);points=[(q[0]*size[0]*S,-q[1]*size[1]*S) for q in poly]
        inner=[[(q[0]*size[0]*S,-q[1]*size[1]*S) for q in h] for h in holes]
        style=source_styles[col]
        root=b.root('Rigid cutting die board '+str(index))
        b.box('Leatherworker presentation board',(0,0,.10),(4.03,3.55,.20),m['walnut'],root,bevel=.045)
        b.box('Cork die backing',(0,0,.214),(3.90,3.42,.028),surface('Fine cork backing',(194,161,114),.94,170,.009),root,bevel=.016)
        if style=='filled':
            ob=cutout('Precisely cut dyed leather patch',points,inner,.233,.41,surface('Dyed leather patch',rgb,.72,160,.007),root)
            bevel=ob.modifiers.new('Soft leather edges','BEVEL');bevel.width=.014;bevel.segments=3
            for ring in [points,*inner]:b.tube('Leather edge tooling',[(a*.975,v*.975,.412) for a,v in ring+[ring[0]]],.006,m['walnut'],root)
        else:
            pigment=surface('Powder-coated die safety lip',rgb,.36,120,.002)
            for ring in [points,*inner]:
                contraction=1-(.044 if style==1 else .115)/min(size[0]*S,size[1]*S)*2
                hole=inset(ring,contraction)
                ob=ring_mesh('Hollow steel leather cutting die',ring,hole,.233,.69,m['steel'],root)
                bevel=ob.modifiers.new('Folded steel die edge','BEVEL');bevel.width=.006;bevel.segments=2
                ring_mesh('Colored protective die grip',ring,hole,.68,.715,pigment,root)
                b.tube('Sharp polished cutting edge',[(a,v,.238) for a,v in ring+[ring[0]]],.006,m['chrome'],root)
        # Board arrival replaces a diagram fade. Boards slide on the bench and
        # retain fixed geometry. The third board then follows the native shift.
        path=[]
        for f,state in enumerate(cell['states']):
            arrive=smooth((f-cell['birth'])/12) if cell['birth'] else 1
            offset=15*(1-arrive) if cell['birth'] else 0
            shift=-(state['center'][1]-base['center'][1])*nativeS if col==2 else 0
            position=[x+offset,y+shift,0];root.location=position;root.keyframe_insert('location',frame=f+1);path.append(position)
        if row==1 and col==1:b.box('Bench arrival extension',(18,y,-.24),(17,5,.48),m['maple'])
        if col==2:
            for side in (-1,1):b.box('Board motion guide',(x+side*2.09,y,.045),(.065,7.0,.09),m['alu'],bevel=.014)
        b.text('Cutting die comparison label',('ORIGINAL','MATCH THE STYLE','MOVE TO MATCH')[col],(x,y-2.04,.045),.16,m['paperwhite'])
        records.append(dict(row=row,col=col,shape=rowshapes[row],source_size=size,source_style=style,
                            rgb=rgb,polygon=poly,holes=holes,world_path=path,birth=cell['birth'],rigid=True))
    return ((-7.1,-6.8,7.1,9.3,1.1),dict(perspective_elevation=55,frame_cache='all',physical_die_cells=records,
        source_transform=P['review_transform'],natural_prompt='On a detailed leatherworker bench, real steel cutting dies with colored protective lips and precisely cut leather patches demonstrate the reference change in outline thickness or solid fill. Cork-lined wooden presentation boards bring matching pieces in from the right, then the last board slides up or down by the source displacement. All dies, leather pieces and boards remain rigid. A leather roll, rawhide mallet, ruler, work mat and maple bench establish the craft setting.',
        fidelity_note='Reviewed sample-specific silhouettes, nested circular loops, relative rim weights, fill styles and vertical shifts are retained. Separate manufactured exemplars enter on supported boards at the source reveals rather than changing solid geometry.'),'art_studio_2k.hdr',.6)


BUILDERS={'leather_cutting_die_analogy':scene}
