"""Pure, self-contained task prompts for batch B.

Use natural_prompt(input_dict) when collecting existing render metadata. This
function requires no Blender, file access, or hidden state. It intentionally
omits derived answers (counts, majority frequencies, and missing sequence terms).
"""
import re

def natural_prompt(p):
 f=p['family'];src=p['source_prompt'].strip();get=p.get
 if f=='O-10':return 'On the bakery board, infer the change in icing coverage or outline style between the two reference cookies. Reveal the missing query cookie with the same change, preserving its identity and size.'
 if f=='O-12':return 'At an appliance finish workshop, compare the three reference kettles. Apply their two changes in order—first finish color, then size—to the query kettle, revealing one matching variant in each covered position.'
 if f=='O-13':return 'On the tailor’s worktable, compare the three reference garment patterns. Apply the same outline or fill change to the query pattern, then move the final pattern vertically by the same direction and distance shown in the reference row. Preserve the pattern’s identity.'
 if f=='O-14':return 'At a pastry-tool workbench, compare the three reference samples. Complete the query sequence by applying the same size change followed by the same solid-mold or outline-cutter style change. Preserve the query contour.'
 if f=='O-15':return f"Continue the billiard ball's motion on the felt practice table, reflecting it at each cushion. Stop immediately after cushion contact number {p['bounce_count']}."
 if f=='O-16':return 'Two colored theatrical spotlights illuminate a matte stage. Move their circular pools toward each other at equal speeds until their centers coincide at the midpoint. Keep both radii fixed and equal; the overlap must show the additive mixture of the original colors. Stop at complete overlap.'
 if f=='O-18':return f"At the optical bench, use the shown incident ray and glass boundary to construct the refracted ray for refractive index {p['optical_coefficient']}. Extend the red continuation to the edge of the inspection area."
 if f=='O-19':return f"At the optical bench, construct the reflected ray from the shown incident ray and mirror surface with reflectivity {p['optical_coefficient']}. The reflection angle must equal the incidence angle. Extend the red continuation to the edge of the inspection area."
 if f=='O-21':return 'Repair the highlighted missing parquet section. Compare the four candidate panels in their displayed order, select the one whose cell pattern fits the gap exactly, and lift it into place. Keep the existing floor and the other candidates fixed.'
 if f=='O-23':
  extra=' Both branches are connected; show all books falling.' if 'all dominos' in src.lower() else ' A gap in one branch can stop contact propagation; make the final fallen and upright groups clear.'
  return 'Give the first book at the start of the branching bookshop display one nudge. Let the reaction propagate only through actual book-to-book contacts, splitting at the junction.'+extra
 if f=='O-24':return 'Nudge the first book in the library spacing experiment. Animate each reachable neighbor toppling in sequence until a gap stops contact propagation. Show which book falls last and leave every unreachable book upright.'
 if f=='O-25':
  action='Add the next offset module to the ascending stepped wall, maintaining its step height and offset.' if re.search(r'stair|step',src,re.I) else 'Lower the small cap module onto the exposed upper connection of the paired base modules.' if re.search(r'vehicle|car|chassis',src,re.I) else 'Lower the incoming retaining-wall module to join the open end of the existing wall.'
  return action+' Keep all existing modules fixed and seat the incoming unit against the visible keyed connection.'
 if f=='O-29':return 'Only the red parcel-consolidation rover travels; all batch cradles remain stationary. A batch is eligible when its parcel count is no greater than the rover’s current count. Collect one eligible batch at a time, transfer every parcel visibly into the clear tote, and increase the counter by exactly that batch’s size. Continue until all parcels are consolidated, conserving their total number.'
 if f=='O-30':return 'The archival cartons already on the shelf form groups of adjacent similar heights. For each incoming carton initially staged at the right, choose the original group whose mean height is closest to its height. Insert it at that group’s end without changing existing-carton order. Insert multiple newcomers assigned to the same group in increasing height order. Show each newcomer’s final zero-based shelf position.'
 if f=='O-31':return 'Move the black workshop vacuum intake toward the largest red foam plug whose diameter is no greater than the current opening. Capture that plug through the transparent hose into the catch chamber. After each capture, expand the intake diameter by exactly 1.4 times, then choose the largest newly eligible plug. Continue until every plug has been collected.'
 if f=='O-32':return 'Move the steel inspection bearing from the entrance along the visible curved support chute, passing its successive mounting stations in order. Keep the route visible and stop the bearing at the terminal end.'
 if f=='O-33':
  noun='star-shaped cookies' if 'star-shaped' in src else 'square bread buns' if 'square objects' in src else 'round bread rolls'
  return f'Count all the {noun} on the bakery cooling rack systematically. Mark each piece exactly once, without missing or repeating any piece, then display the total.'
 if f=='O-34':return 'Connect the five numbered survey anchors with straight taut red spans in the order 1 → 2 → 3 → 4 → 5. Keep every anchor fixed; grow each consecutive span before starting the next.'
 if f=='O-36':return f"Move all {len(p['pallets'])} loaded parcel pallets simultaneously {p['direction']} by exactly {p['step_count']} grid cells on the {p['grid_n']} × {p['grid_n']} transfer deck. Preserve all identities and relative spacing, and keep every pallet within the deck."
 if f=='O-37':
  targets=', '.join(str(j+1) for j,o in enumerate(p['lamps']) if o['on'][-1])
  return f"On the service bench with {len(p['lamps'])} fixed footlights, change the initial lamp states so that positions {targets}, counted from the left starting at 1, are on and every other lamp is off. On lamps glow warm yellow; off lamps are gray. Do not move the fixtures."
 if f=='O-38':return 'Identify the foil color that occurs most frequently among the wrapped sweets. Keep sweets of that color unchanged and visible. In the labeled image-analysis inspection view, fade all other sweets and their associated shadows and reflections into the registered empty-tray image until they disappear.'
 if f=='O-44':return 'Turn the four circular irrigation-channel carriers inside their fixed square frames, using quarter-turns, until their channels connect through the docking sleeves. Keep the frames and sleeves fixed and stop when the continuous connection is complete.'
 if f=='O-45':
  kind=get('sequence_kind','color')
  if kind=='arithmetic':return f"The engraved bracelet charms show {', '.join(map(str,p['number_sequence'][:-1]))}, followed by a question mark. Infer the constant arithmetic step and replace the question mark with the correctly numbered charm. Keep all existing charms unchanged."
  return f"The bracelet tray shows a repeating {kind} sequence followed by a question mark. Infer the cycle and lower the correct next {'shaped charm' if kind=='shape' else 'colored bead'} into the missing position. Keep every existing piece unchanged."
 if f=='O-47':
  moves=re.search(r'exactly (\d+) moves',src,re.I);moves=int(moves.group(1)) if moves else 5
  return f'Rearrange the numbered machining pallets into grid order: 1–3 across the top row, 4–6 across the middle, and 7–8 followed by the empty bay across the bottom. Move only one pallet adjacent to the empty bay into that bay at a time. Complete the arrangement in exactly {moves} moves, with no extra moves. Keep the deck and camera fixed.'
 if f=='O-52':
  second='B is green with countdown 5' if p['sample']=='00003' else 'B is green without a displayed countdown'
  return f"During a closed bridge signal test, A is red with countdown {p['countdown_start']} and {second}. Decrease every displayed countdown by one per tick. When the first active countdown finishes, switch both lamps so that their colors remain opposite, hide the finished test counters, and hold the final state."
 if f=='O-53':return f"On the independent-hour setting watch, advance the hour hand clockwise by {p['hours_advance']} hours from its initial reading. Keep the dial fixed and stop on the correct resulting hour."
 if f=='O-55':
  d=p['polycube'];az=d['azimuths_deg'];return f"The connected manifold has {d['block_count']} block housings and remains fixed on its stand. Orbit the camera horizontally from azimuth {az[0]:g}° to {az[-1]:g}°, maintaining elevation {d['elevation_deg']:g}°. Preserve the structure and its connectivity throughout the smooth half-turn."
 if f=='O-75':return f"The communicating glass columns have equal cross-sectional areas and initial fluid heights {p['heights_cm']} cm. With their common bottom connection open, show damped liquid oscillations toward a common level. Use gravity 9.8 m/s² and damping coefficient {p['damping']}; conserve the total fluid volume."
 if f=='G-168':return 'At the frame-glazing workbench, identify and circle the rectangular frame whose width-to-height ratio is closest to one. Keep all candidate frames and their positions fixed.'
 if f=='G-169':return 'Mark the projected centerline intersection of the two taut survey strings with a red ring. Do not move either string or its endpoints.'
 if f=='G-174':return 'Use the padded overhead lifter to place all pan lids in a single row from largest diameter on the left to smallest on the right. Preserve each lid, its color, and its diameter.'
 if f=='G-189':return 'Find the blue registration pin aligned with the horizontal midpoint of the two equal-length guide battens. Grow a red cross seam from that pin outward toward both horizontal battens, forming a perpendicular that ends exactly at the two parallel boundaries.'
 if f=='G-193':return 'The piped confectionery pieces follow a large–medium–small–large–medium size pattern. Pipe the next piece in the empty position with the matching contour and correct next size. Keep the five existing pieces unchanged.'
 if f=='G-202':return 'Inspect the blue designated edge of the folded filter strip from left to right. Mark every local maximum with a red hollow ring and a filled red center dot. Mark each crest once and leave the strip unchanged.'
 raise KeyError('No natural prompt template for '+f)
