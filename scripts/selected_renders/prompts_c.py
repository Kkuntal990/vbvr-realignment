"""Self-contained task prompts: no computed answers or external source dependencies."""
import json,re
from pathlib import Path

def natural_prompt(p):
 f=p['family'];n=len(p['objects']);sid=int(p['sample'])
 fixed={
 'G-206':'Inspect the timber nest-box front panels. Find the only panel with exactly five outer sides, then draw a red circle that grows outward to surround that box. Keep every box fixed.',
 'G-212':'Inspect the parked delivery vans around the model roundabout. Use their cab and rear-door details to determine their facing direction. Circle the only van facing against the common circulation direction; do not move any van.',
 'G-217':'Inspect the vertical column of sewn buttons on the linen placket. Fade in a red ring around the button located at the exact center of the canvas.',
 'G-218':'Inspect the triangular sailcloth reinforcement panel. Mark its largest obtuse corner with a red circle. Keep the cut panel and camera fixed.',
 'G-219':'The bicycle-service wrenches have identical forms and different grip colors. Circle the leftmost wrench without moving any tool.',
 'G-221':'Inspect the concentric square courtyard terraces. Starting with no marker, smoothly fade in a blue square outline around the innermost square terrace.',
 'G-222':'Inspect the circular machined roller endfaces. Circle the tangent point where the two touching endfaces meet. Leave every roller fixed.',
 'G-223':'Inspect the straight wooden bow staves on the luthier bench. Circle every horizontal stave, leaving vertical staves unmarked. Keep all staves fixed.',
 'G-240':'Inspect the cut leather components. Add a thin black edge finish to every component that has no black border. Preserve all existing borders, component profiles, colors and positions.',
 'G-247':'Inspect the mixed characters printed on the letterpress proof slips. Find the single Chinese character and draw a red circle around it. Keep every printed character unchanged.',
 'G-248':'Inspect the nursery topiary pruning envelopes. Circle the only envelope that lacks mirror symmetry. Keep every specimen and its envelope fixed.',
 'G-250':'Inspect the three circular sprinkler-coverage boundaries in the orchard analysis. Fill only the region covered by all three sprinklers in red; preserve every boundary.',
 'G-273':'Lower the two identical marine probes on identical calibrated elastic suspensions into the two liquid tanks and let them settle. Infer which tank contains the denser liquid from the relative settled probe heights. Only after motion ends, draw a red rectangle around the higher-settling probe and keep the rectangle visible.',
 'O-2':'Two pigment swatches are shown on an artist’s palette. Using subtractive color-mixing rules, determine their mixture and reveal that color inside the white-bordered proof rectangle. Keep both starting swatches visible.',
 'O-5':'In this camera-rental review photograph, delete only the equipment image enclosed by the unique red rejection frame. Remove its frame with it. Keep all other equipment images unchanged and in their original left-to-right order, closing the empty slot.',
 'O-6':'On the greenhouse service-gate fabrication jig, rotate the rigid mesh panel laid flat on the work surface around its visible fixed pivot until it precisely covers the painted receiving footprint. Do not resize or deform the panel.',
 'O-9':'In the darkroom print-size analogy, the upper bicycle pair demonstrates a size transformation. Animate the corresponding transformation for the lower camera photograph, preserving its identity, color and proportions. Keep the demonstration prints unchanged.',
 'O-11':'Complete the fleet-design analogy. Infer the paint-color change and relative-position change shown by the upper delivery-van examples, then reveal the corresponding service-van images in the lower row. Preserve the vehicle identities, sizes and established examples.',
 'O-22':'Use the gantry crane to rearrange the labeled steel containers on the left until their stacks match the fixed target arrangement on the right. Move only an exposed top container, one at a time, and use as few moves as possible. Preserve every container’s label and color.',
 'O-27':'Slide both instrumented air-bearing pucks smoothly and directly into their corresponding colored docking rings. Finish with each puck centered inside its matching ring and then stop.',
 'O-39':'Navigate the camera rover from the green entrance to the red inspection station through the 15×15 hedge maze. Move between adjacent open corridor cells in four directions, never crossing a hedge. Show a blue trace through each visited cell and stop at the goal.',
 'O-43':[
  'In this produce-shipment review photograph, identify the item whose kind is unique among the other produce. Make only that item disappear. Keep every other item stationary with its original appearance.',
  'In this produce-shipment review photograph, identify and remove the rightmost produce item or items. Keep all other items stationary and unchanged.',
  'In this produce-shipment review photograph, remove the red pear and both red apples. Keep every other item stationary and unchanged.',
  'In this produce-shipment review photograph, remove the orange pear. Keep every other item stationary and unchanged.',
  'In this produce-shipment review photograph, remove the red apple. Keep every other item stationary and unchanged.'
 ][sid],
 'O-49':'Restore the mosaic by adding dark stone tesserae only to the missing cells on the right. Mirror the left half across the vertical center line, preserve all existing cells, and stop when the mosaic is symmetric. Keep the overhead camera fixed.',
 'O-56':'Complete the empty bottom-right bay of the 3×3 restaurant-tableware comparison. Infer the pattern of serving-item types, counts and relative sizes from the eight completed bays. Preserve every existing bay.',
 'O-64':'Move each stuffed animal-face component into its matching dark padded receiving silhouette. Preserve the animal identities and move each face intact, ending when all receiving silhouettes are filled.'}
 if f in fixed:return fixed[f]
 if f=='O-46':
  orders=['yellow triangular, blue star-shaped, then red diamond-shaped','purple hexagonal, red triangular, blue diamond-shaped, yellow star-shaped, then orange square','purple circular, orange hexagonal, red triangular, green diamond-shaped, then blue square','purple square, orange hexagonal, green star-shaped, then blue circular','yellow star-shaped, orange square, then blue hexagonal']
  return 'Slide the colored architectural-glass inserts into their matching lead-came outlines on the right, in this order: '+orders[sid]+'. Keep the work panel, insert sizes, shapes and colors unchanged. Stop when every outline is filled.'
 if f=='O-54':
  a,z,t=[p['levels'][k] for k in ['start','end','threshold']]
  return f'Move the physical blue dimmer fader from {a}% to {z}%. Exactly when it reaches the configured {t}% interlock, immediately turn the Activate pushbutton green. Keep the console fixed.'
 if f in ['O-58','O-59','O-60']:
  index=int(re.search(r'position\s+(\d+)',p['source_prompt']).group(1))
  if f=='O-58':return f'In the expedition packing photograph, delete the item at position {index}, counting from the left. First fade that item and all items to its right. Remove the selected item, then restore the surviving items and slide them left to close the gap, preserving their order.'
  if f=='O-59':return f'Insert the additional camera-lens photograph at position {index}, counting from the left. Fade it in above the sequence, slide it down into that slot, and shift the later equipment images right to make room. Keep all existing items intact and preserve their order.'
  if sid==3:return f'In the rental-kit photograph, replace the item at position {index}, counting from the left, with the flash image. Crossfade the original item out while the flash fades in at the same location. Leave every other item unchanged.'
  return f'In the rental-kit photograph, replace the item at position {index}, counting from the left, with the flash image. First fade that item and all items to its right; then restore the flash and the original later items in their existing order.'
 if f=='O-61':
  minimum=[3,4,3,4,3][sid];counts=[2,3,2,3,2];positions=['4 and 7','1, 4, and 7','2 and 5','5, 6, and 7','3 and 5'][sid]
  return f'Adjust the climbing-rental list to contain at least {minimum} helmet images. Add {counts[sid]} helmets successively at positions {positions}, using one-based positions in the evolving sequence; a position beyond its current end appends the item. Introduce each new helmet above the list, lower it into position and shift later items right, preserving their order.'
 if f=='O-62':
  h,v,g=p['physics']['numbers'][:3];direction='downward' if p['physics']['downward'] else 'upward'
  return f'Run the virtual cargo-case drop trial for three seconds with initial height {h} m, initial {direction} velocity {v} m/s and gravitational acceleration {g} m/s². Display the complete calibrated center trajectory and final position. The floor contact is inelastic: after landing, the case remains at rest.'
 if f=='O-65':
  direction='largest to smallest' if 'largest to smallest' in p['source_prompt'] else 'smallest to largest'
  return f'Arrange the scattered plush animal products by size from {direction}, in one horizontal row along the bottom baseline. Move the intact toys without resizing them.'
 if f=='O-85':
  direction='counterclockwise' if p['rotation_sign']>0 else 'clockwise'
  return f'Rotate all {n} shaped cakes on their decorating stands {direction} through {p["rotation_degrees"]} degrees at uniform speed. Keep every cake center fixed and rotate its icing decorations rigidly with the cake.'
 raise ValueError(f)

if __name__=='__main__':
 from prepare_c import ROOT,FAMILIES
 rows=[]
 for f in FAMILIES:
  for i in range(5):
   p=json.loads((ROOT/f'outputs/selected-renders-20260921/input/{f}/{i:05d}/input.json').read_text());prompt=natural_prompt(p);assert not re.search(r'\b(source|native|correct answer|provided answer)\b',prompt,re.I),(f,i);rows.append({'family':f,'sample':f'{i:05d}','natural_prompt':prompt})
 out=ROOT/'outputs/selected-renders-20260921/natural-prompts-c.json';out.write_text(json.dumps(rows,indent=2));print(out,len(rows))
