"""O-10: deep rolled-steel cutters, filled pastry and a supported answer tray."""
import math
import random
import bpy
import render_designs as b
from review_props import cutout
from review_objects import surface
from review_kitchen_motion import smooth


def scene(P,m,api):
    scale=.018
    b.box('Baker maple countertop',(0,.5,-.22),(16,15,.44),m['maple'],bevel=.07)
    b.box('Pale kitchen backsplash',(0,7.4,2.2),(20,.16,4.4),m['cream_ptd'])
    for x in range(-10,11):b.box('Backsplash grout',(x,7.30,2.1),(.012,.006,4.2),m['paperwhite'],bevel=0)
    for z in (.6,1.2,1.8,2.4,3.0,3.6):b.box('Subway tile grout',(0,7.29,z),(20,.006,.012),m['paperwhite'],bevel=0)
    b.cyl('Rolling pin barrel',(-1.0,5.7,.23),.23,3.0,m['maple'],axis='X')
    for x in (-2.85,.85):b.cyl('Rolling pin wood handle',(x,5.7,.23),.075,.7,m['walnut'],axis='X')
    b.box('Bakers folded linen',(-5.2,5.9,.07),(1.5,1.1,.14),surface('Woven baking linen',(224,218,202),.98,150,.012))
    b.box('Pastry bench scraper',(2.6,5.8,.045),(1.25,.74,.025),m['steel'])
    b.cyl('Scraper wooden grip',(2.6,6.18,.10),.10,1.30,m['walnut'],axis='X')
    flour=b.root('Flour bowl',(4.7,5.7,0))
    b.lathe('White ceramic flour bowl',[(0,0),(0,.35),(.14,.47),(.50,.72),(.58,.74),(.60,.71),(.54,.67),(.19,.39),(.16,0)],m['cream_ptd'],flour,n=64)
    flourmat=surface('Loose baking flour',(226,218,198),.97,100,.013)
    b.lathe('Mounded flour',[(.17,0),(.19,.35),(.35,.49),(.39,.3),(.41,0)],flourmat,flour)
    rng=random.Random(P['sample'])
    for j in range(65):
        x=rng.uniform(3.65,5.65);y=rng.uniform(4.8,6.6)
        b.sphere('Scattered flour',(x,y,.008),rng.uniform(.006,.020),flourmat,scale=(1,1,.17))
    records=[]
    for ci,c in enumerate(P['physical_outline_cells']):
        x=-3.25 if c['col']==0 else 3.25;y=2.3 if c['row']==0 else -2.2
        root=b.root('Rigid pastry presentation tray '+str(ci))
        points=[(a*scale,-v*scale) for a,v in c['polygon']]
        holes=[[(a*scale,-v*scale) for a,v in hole] for hole in c['holes']]
        w=max(4.25,c['source_size'][0]*scale+.55);h=max(3.35,c['source_size'][1]*scale+.5)
        b.box('Baking presentation board',(0,0,.055),(w,h,.11),m['walnut'],root,bevel=.04)
        b.box('Parchment sheet',(0,0,.115),(w-.14,h-.14,.012),m['paperwhite'],root,bevel=.012)
        if c['filled']:
            dough=surface('Golden baked biscuit',(194,131,65),.83,100,.017)
            cookie=cutout('Shaped baked cookie',points,[],.124,.39,dough,root)
            mod=cookie.modifiers.new('Baked rounded edge','BEVEL');mod.width=.018;mod.segments=3
            cutout('Fondant cookie face',[(a*.96,v*.96) for a,v in points],[],.386,.422,surface('Colored fondant',c['rgb'],.44,130,.004),root)
        else:
            # Extrude the source's actual ring region, including secondary loops.
            # Tall walls and rolled lips expose the hollow construction in perspective.
            rim=surface('Colored silicone cutter grip',c['rgb'],.39,100,.004)
            for loop in c['loops']:
                outer=[(a*scale,-v*scale) for a,v in loop['polygon']]
                inner=[[(a*scale,-v*scale) for a,v in hole] for hole in loop['holes']]
                cutter=cutout('Rolled stainless steel cookie cutter',outer,inner,.124,.70,m['steel'],root)
                mod=cutter.modifiers.new('Safe rolled cutter edges','BEVEL');mod.width=.006;mod.segments=2
                cutout('Colored silicone grip cap',outer,inner,.695,.724,rim,root)
                for outline in [outer,*inner]:
                    b.tube('Colored rolled grip lip',[(a,v,.705) for a,v in outline+[outline[0]]],.013,rim,root)
                    b.tube('Steel cutting edge',[(a,v,.130) for a,v in outline+[outline[0]]],.009,m['chrome'],root)
            # A welded join on the outside wall reads as a manufactured tool.
            a,v=points[0];b.box('Cutter welded seam',(a,v,.43),(.025,.020,.48),m['alu'],root,bevel=.003)
        # Supported arrival: the answer sits on its wooden board throughout.
        # It slides in along the empty right edge, with no overlap or morphing.
        motion=[]
        for f in range(P['frames']):
            u=smooth((f-c['birth'])/12) if c['birth'] else 1
            offset=12*(1-u) if c['birth'] else 0
            root.location=(x+offset,y,0);root.keyframe_insert('location',frame=f+1)
            motion.append(list(root.location))
        if c['birth']:
            # Extension tray supports the board before it enters the close-up.
            b.box('Counter extension for serving board',(13,y,-.22),(10,5,.44),m['maple'])
        b.text('Pastry example label','REFERENCE' if c['row']==0 else 'MATCH THE CHANGE',
               (x,y-h/2-.18,.010),.14,m['black_ptd'])
        records.append(dict(**c,world_path=motion,geometry_scale=scale,
            real_object='fondant iced biscuit' if c['filled'] else 'hollow rolled stainless steel cookie cutter',
            physical_height=.30 if c['filled'] else .59,tray_size=[w,h],constant_geometry=True))
    for y in (2.3,-2.2):
        b.tube('Bench comparison arrow',[(-.6,y,.014),(.6,y,.014)],.022,m['black_ptd'])
        b.mesh('Arrow head',[(.6,y,.019),(.36,y+.12,.019),(.36,y-.12,.019)],[(0,1,2)],m['black_ptd'])
    return ((-6.1,-4.5,6.1,6.6,1.05),dict(perspective_elevation=56,frame_cache='all',
        physical_outline_cells=records,source_transform=P['review_transform'],
        natural_prompt='In a close perspective view of a detailed bakery counter, real stainless steel cookie cutters stand on parchment-lined wooden boards. Deep reflective walls, rolled colored rims, welded seams and cast shadows show their hollow construction. Read the demonstrated outline, rim weight or filled-cookie style. A supported serving board slides the matching answer in from the right without changing its shape. Flour, a rolling pin, scraper and folded linen establish the baking setting.',
        fidelity_note='Final native colored regions and every interior contour determine the manufactured cutters or filled biscuits. The answer enters on a serving board over twelve frames beginning at its native reveal, replacing an abstract fade with a physical arrival. All geometry stays rigid.'),
        'art_studio_2k.hdr',.65)


BUILDERS={'deep_pastry_cutters':scene}
