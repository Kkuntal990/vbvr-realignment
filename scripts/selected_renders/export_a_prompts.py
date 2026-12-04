"""Export gallery task prompts without changing frozen geometry or input hashes."""
from pathlib import Path
import json,re,colorsys
ROOT=Path('outputs/selected-renders-20260921')
IDS=json.load(open(ROOT/'readiness-a.json'))['families']
def color(rgb):
 r,g,b=[v/255 for v in rgb];h,s,v=colorsys.rgb_to_hsv(r,g,b)
 if v<.20:return 'black'
 if s<.15:return 'gray'
 if h<.035 or h>=.96:return 'red'
 if h<.13:return 'orange'
 if h<.19:return 'yellow'
 if h<.46:return 'green'
 if h<.55:return 'cyan'
 if h<.72:return 'blue'
 if h<.88:return 'purple'
 return 'pink'
def prompt(p):
 f=p['family'];n=len(p.get('objects',[]));text=p['source_prompt'];common=' Keep the view fixed, the task marks legible, and surrounding equipment clear of the working area.'
 if f=='G-21':
  body=f'On a ceramics-kiln inspection bench, {n} glazed vessels rest motionless in a horizontal row on a refractory brick shelf. Handles, pouring lips and fitted lids distinguish their uses. A rigid dark heat shield begins above them on guide rails. Lower the shield continuously in front of the vessels so that it temporarily hides them, then passes into the lower service channel and leaves the viewing aperture. The vessels must remain unchanged throughout.'
 elif f in ['G-24','G-25']:
  items='ratchets and adjustable wrenches' if f=='G-24' else 'electronic meters, socket modules and a scraper'
  body=f'A tool-loading station has {n} service tools on the left, drawn from {items}, beside a felt-lined equipment tray with latches and a carrying handle. The fixed dashed silhouettes on the right correspond to the complete tool outlines. '
  body+=('First rotate each tool in place to match its silhouette, then move it horizontally right into an exact fit.' if f=='G-25' else 'Move each tool horizontally right into an exact fit with its matching silhouette.')+' Keep all destination silhouettes stationary.'
 elif f=='G-29':
  exhibit={'bar':'calibrated product-display towers','pie':'a segmented merchandise-share platform','scatter':'paired-score product pegs'}[p['chart_type']]
  task=text.replace('The scene shows','The printed exhibit shows').replace('Find the week with the lowest visits','Find the weekday with the fewest visits')
  body='A retail analytics exhibit presents '+exhibit+' on a pale printed display board, with small product labels, fixture edges and packing supplies nearby. '+task+' Keep every displayed value and all labels unchanged while adding the border.'
 elif f=='G-31':
  body=f'A blue parcel carrier waits on the green intake turntable of a conveyor network with {len(p["nodes"])} junctions. The red turntable is the dispatch destination. Rollers, guard rails, supports and one-way arrows make each connection visible; overpasses remain separate routes without an extra junction. Move the carrier to the red destination using the fewest conveyor connections. Follow arrow directions, never travel backward, and count each move between adjacent junctions as one step.'
 elif f=='G-39':
  direction='right to left' if 'around the right' in text else 'left to right'
  body='A round watch movement and a rectangular watch case rest on a repair bench beside a loupe, tweezers and a strap. Both components remain stationary. Transfer inspection attention from '+direction+' by fading out the green box at the starting component while fading in the fixed green box at the other component. Keep both box locations and dimensions fixed during the crossfade.'
 elif f=='G-41':
  body='A yellow environmental sampling rover begins on the green upper-left paver of a four-by-four research-garden grid. Every paver carries a visible numerical sampling priority and a flush service port. The red lower-right paver is the goal; crop beds and irrigation lines surround the grid. Move the rover orthogonally between adjacent pavers, visiting each paver at most once, and maximize the sum of priorities visited, including the start and goal. Show the entire route one step at a time, with a pause at each visited port.'
 elif f=='G-43':
  body=f'A residential cutaway contains {len(p["rooms"])} rooms with real appliances, sanitary fixtures, beds, sofas or storage shelves. Read the rooms by their furnishings. Identify the {p["target_room_type"]} and gradually reveal a green rectangular outline around that room. Keep the partitions, furniture and all other rooms unchanged.'
 elif f=='G-45':
  match=re.search(r'Find the (\w+) key',text);target=match.group(1).lower()
  body=f'A green archive courier moves through narrow corridors among document-storage rooms. Colored physical access cards wait in pickup cradles, and the secured doorway frames use matching colors. Find the {target} card, visibly collect it into the courier’s holder, and then navigate to the matching {target} doorway. Show the complete movement step by step, respecting walls and corridor openings. Other cards, doorway readers and archive equipment remain visible.'
 elif f=='G-47':
  body='A green warehouse service robot waits in aisles bounded by mesh inventory cages containing cartons. Two differently colored key fobs sit in docking holders, and a red-framed secured doorway is the destination. Collect both fobs, showing them in the robot’s credential holder after pickup, then reach the red doorway. Choose the pickup order and legal aisle route with the fewest steps. Do not cross cage footprints or invent new aisle connections.'
 elif f=='G-51':
  initial=sorted([o for o in p['objects'] if not o.get('birth')],key=lambda o:o['center'][0]);order=', '.join(color(o['rgb']) for o in initial)
  body=f'On a loom-preparation bench, {len(initial)} dyed-yarn bobbins sit in a horizontal row of cradles. Their visible left-to-right colors are {order}. Open flange spokes leave the dyed winding visible, and one further cradle is empty. Infer the next color in the sequence, then reveal one bobbin of that color in the empty cradle. Keep the existing bobbins fixed and do not reveal the missing color in advance.'
 elif f in ['G-131','G-134','G-135']:
  noun={'G-131':'open cake tins','G-134':'open biscuit cutters with rolled metal rims','G-135':'shipping cartons and mailing containers'}[f]
  setting='pale pastry mat on a bakery bench, with a cooling rack and rolling pin nearby' if f!='G-135' else 'packing bench with tape and folded carton blanks nearby'
  relation={'G-131':'increasing size','G-134':'alternating large-small-large sizes','G-135':'alternating small-large-small sizes'}[f]
  body=f'On a {setting}, three {noun} form an upper sequence with {relation}. A separate lower candidate area contains {n-3} products. Compare the sequence’s product shape and relative sizes, then circle the candidate that correctly continues it. Keep every product and candidate stationary; the answer must be a choice from the displayed candidates.'
 elif f=='G-138':
  body=f'A climbing-hold installation bench carries {n} sculpted resin holds with grip features and recessed fixing bolts. Several holds share resin colors, while one resin color occurs only once. Compare the colored resin bodies, ignoring neutral screws and bolt wells, and trace a black outline around the hold with the unique color. Keep the holds and workshop tools stationary.'
 elif f=='G-158':
  body=f'On a pale plumbing inspection surface, {n} dark machined pipe fittings include open threaded collars and closed end caps. Compare their central openings from above: a true through-bore reveals the pale surface below, whereas a cap closes the opening. Draw a red circle around every fitting with a through-bore. Do not mark closed fittings or move any parts.'
 elif f=='G-194':
  body='Two same-colored embroidery hoops with tension screws begin at different positions above stretched linen. Their radii differ. Open support forks hold the rims at slightly different heights so that the hoops can pass in projection without colliding. Translate both hoops to the middle until their centers coincide and they form concentric rings. Keep their radii, colors and shapes unchanged; thread spools and scissors remain outside the travel area.'
 elif f=='G-54':
  body=f'An aircraft-harness assembly bench holds {n} fixed colored electrical connectors with latch tabs, pin recesses and gold contacts. Each housing color identifies connectors that belong together. Progressively lay a smooth insulated cable between the connectors of each matching color. The routes must avoid other connectors and must not cross one another. Keep all connector positions unchanged.'
 elif f=='G-136':
  body='Two differently colored, shaped illumination fields partially overlap on a rehearsal-stage test surface. Small dark test markers are scattered both inside and outside the fields; projector housings and mounting hardware stand at the sides. Compare the visible field boundaries and circle every marker lying in the intersection of both fields. Leave all other markers unmarked and keep the lighting footprints stationary.'
 elif f=='G-140':
  body=f'On a tailor’s cutting table, {n} colored fabric panels with bound edges and stitching partially overlap. Thread spools and tailoring shears sit outside the stack. Use the visible occlusions to identify the single panel lying on top of the others, then trace its complete perimeter in red. Keep all panels in place and preserve every overlap.'
 elif f=='G-147':
  body=f'A restaurant-service inspection bench holds {n} equally sized utensils with matching blue protective film. Compare their functional shapes rather than their color or position. Identify the one utensil whose kind differs from all the others, and circle it in red. Keep all utensils stationary and do not add a distinguishing label or advance highlight.'
 elif f=='G-160':
  body=f'A parcel-dispatch bench holds {len(p["numbers"])} scales with sealed opaque parcels. Each scale has an equally styled, legible numerical readout, while the parcels provide no visible mass cue. Read every displayed number, compare the values, and draw a red circle around the display with the largest value. Keep all parcels, scales and readings unchanged.'
 elif f=='G-161':
  body=f'Three open cake tins are arranged in increasing size from left to right on a pale pastry mat. Their enamel finishes and rolled rims remain visible, with bakery equipment outside the comparison area. Compare their sizes and mark the second-largest tin with a red outline. Keep all three tins stationary.'
 elif f=='G-167':
  body='A cut sheet-metal ventilation baffle rests on a fabrication bench beside a separate duct section and hand tools. Its irregular perimeter has edges of different lengths. Compare every straight perimeter edge and draw one small red circle at the midpoint of the longest edge. Do not alter the baffle, move its fasteners or mark any other edge.'
 else:raise ValueError(f)
 return body+common
out={}
for f in IDS:
 for path in sorted((ROOT/'input'/f).glob('*/input.json')):
  p=json.load(open(path));out[f+'/'+p['sample']]=prompt(p)
assert len(out)==120
for k,v in out.items():
 assert not re.search(r'\b(source|reference|recovered|authoritative|designated|native)\b',v,re.I),(k,v)
for k,v in out.items():
 if k.startswith('G-147/'):assert not any(w in v.lower() for w in ['fork','spoon'])
(ROOT/'natural-prompts-a.json').write_text(json.dumps(out,indent=2))
print('Exported',len(out),'self-contained task prompts; frozen inputs were not modified.')
