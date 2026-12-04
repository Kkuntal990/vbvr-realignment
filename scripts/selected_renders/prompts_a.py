"""Human-readable, per-example prompts for the implemented scenes."""
import re
SETTINGS={
'G-21':'A kiln inspection shelf holds glazed ceramic cups, pitchers and lidded canisters. A rigid opaque heat shield travels down guide rails in front of the shelf.',
'G-25':'A field technician registers complete meters, socket cassettes and scrapers beside a felt-lined tool organizer. Destination silhouettes match the actual tools.',
'G-24':'A mechanic registers complete ratchets and adjustable wrenches in a tool-shadow drawer. Destination silhouettes match the actual tools.',
'G-39':'Two complete watch components rest on a watchmaker’s bench among a loupe and repair tools. Two fixed green camera attention boxes crossfade, following the native reference.',
'G-41':'A yellow environmental sampling rover visits flush priority-labelled ports in a paved research garden surrounded by crop beds and irrigation piping. Show the native stop-motion route and dwell schedule.',
'G-45':'A green archive courier carries physical colored access cards through the original corridor layout to the matching secured doorway.',
'G-47':'A compact green warehouse service robot collects physical key fobs in its visible credential tray before reaching the secured storage-cage doorway.',
'G-51':'Real dyed-yarn bobbins occupy the sequence cradles on a loom preparation bench. The last cradle remains empty until the answer bobbin is revealed.',
'G-131':'Open cake tins form the source size sequence and candidate group on a bakery preparation bench. Preserve the sample’s round, square or triangular product classes.',
'G-134':'Open metal biscuit cutters form the source size sequence and candidate group on a bakery preparation bench. Preserve all candidate sizes, shapes and colors.',
'G-135':'Folded shipping cartons and round mailing containers form the source size sequence and candidate group on a packing bench.',
'G-138':'Sculpted colored resin climbing holds with recessed fixing bolts lie on a grip-installation bench. Count their dominant resin colors, not neutral hardware.',
'G-158':'Real open threaded pipe collars and opaque solid end caps rest on a pale plumbing inspection surface. Genuine through-bores reveal the support beneath them.',
'G-194':'Two same-colored embroidery hoops with tension screws travel on open registration carriers at slightly different heights. Narrow support forks hold the outer rims while leaving the apertures unobstructed and avoiding physical interpenetration.',
'G-147':'A restaurant service tray holds equal-size blue-film tablespoons and one matched-size dessert fork. Mark the unique utensil, preserving its source position.',
'G-160':'Parcel scales with opaque sealed parcels display the exact source numerical readings. All displays have equal styling and no visible mass cue.',
'G-161':'Open round, square or triangular cake tins reproduce this sample’s increasing-size order on a bakery workbench; mark the second-largest rim.',
'G-167':'A real sheet-metal ventilation baffle has the exact source cut perimeter and interior fasteners. Identify its longest edge and mark the midpoint.',
'G-43':'A furnished residential cutaway retains the source partition graph, with real kitchen appliances, bathroom fixtures, beds and storage cabinets.',
'G-29':'A retail analytics exhibit uses physical product-display towers, calibrated share sectors or paired-score pegs appropriate to the source chart type. Retain the exact printed chart data and axes.',
'G-54':'Aircraft wiring connectors with latches and contact pins are paired by exact housing color on a harness-fabrication board. Insulated cables follow the source routes.',
'G-136':'Two calibrated gobo illumination fields overlap on a rehearsal stage with fixed dark test markers. Projector housings and mounting hardware establish the lighting apparatus.',
'G-140':'Sewn garment cutting pieces lie in the source overlap arrangement on a tailor’s table. The authoritative unobscured top contour remains unchanged.',
'G-31':'A parcel carrier moves over a directed conveyor network with rollers, guard rails, junction turntables and one-way markings.'}
def natural_prompt(p):
 fid=p['family'];task=p['source_prompt']
 if fid=='G-39':task='Keep both watch components stationary. Crossfade the attention from '+('right to left' if 'around the right' in task else 'left to right')+', with both boxes at fixed source positions.'
 elif fid=='G-147':task='Circle the single dessert fork among the otherwise matching tablespoons. Keep every utensil stationary and use the original answer position.'
 elif fid=='G-194':task=task.replace('circles','hoops')
 else:
  for a,z in [('colored diamond-shaped keys','colored physical access credentials'),('green circular agent','green service robot'),('yellow Pac-Man agent','yellow sampling rover'),('blue triangular agent','blue parcel carrier'),('shapes','objects'),('shape','object')]:task=task.replace(a,z)
 info=' Keep '+str(len(p['objects']))+' task objects and their recovered positions, identities and dominant colors.' if p.get('objects') and fid not in ['G-41','G-45','G-47','G-31'] else ''
 if fid=='G-160':info=' The readings are '+', '.join(n['text'] for n in p['numbers'])+'.'
 if fid=='G-43':info=' The requested room in this example is the '+p['target_room_type']+'.'
 # The conditioned example remains explicit: each prompt describes its actual palette, positions and dimensions.
 if p.get('objects') and fid not in ['G-41','G-45','G-47','G-31']:
  palette={'red':(225,45,45),'orange':(239,148,32),'yellow':(239,225,65),'green':(69,184,89),'cyan':(62,218,214),'blue':(45,90,230),'purple':(143,71,193),'pink':(233,130,204),'cream':(236,223,183),'gray':(151,157,152),'black':(35,38,39)}
  items=[]
  for o in p['objects']:
   rgb=o.get('rgb',[100,100,100]);color=min(palette,key=lambda k:sum((palette[k][j]-rgb[j])**2 for j in range(3)));cx,cy=o.get('center',[512,512]);position=('left' if cx<400 else 'right' if cx>624 else 'center')+' / '+('upper' if cy<400 else 'lower' if cy>624 else 'middle')
   size=''
   if 'radius' in o:size=', radius '+str(round(o['radius']))+' in the 1024-unit reference layout'
   elif 'bbox' in o:size=', footprint '+str(round(o['bbox'][2]))+' by '+str(round(o['bbox'][3]))+' in the 1024-unit reference layout'
   items.append(color+' at '+position+size)
  info+=' Reference-conditioned objects: '+'; '.join(items)+'.'
 if fid=='G-41':info+=' Priority rows: '+'; '.join(', '.join(map(str,row)) for row in p['costs'])+'.'
 if fid in ['G-45','G-47']:info+=' Access items: '+'; '.join(o['kind']+' at '+str([round(v) for v in o['center']])+' in the 1024-unit reference layout' for o in p['maze_items'])+'.'
 return SETTINGS[fid]+info+' '+task+' Use a fixed near-overhead view, physically supported objects, legible task marks and coherent working equipment outside the task area.'
