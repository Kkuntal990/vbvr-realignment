# Design preview v2: recognizable objects and plausible staging

Research and design briefs, 2026-09-17. All sixteen concepts below have been
implemented and rendered as procedural Blender videos in `svcl-self-improve`.
Review artifacts live in `outputs/design-previews-v2-20260917/`, with IDs
D1–D4, C1–C4, P1–P4 and R1–R4. The concepts are our proposals inspired by the linked
references, not scenes claimed to appear in those references.

## What needs rebuilding

Inspected the B1, B4 and B5 first frames in
`outputs/design-previews-20260916/videos/` and the corresponding geometry in
`scripts/design_previews/render_designs.py`.

- All three inherit the same 1.75-unit height, nearly the same width, the same
  tabletop composition and camera. They read as variations of one rectangular
  prop. Context objects sit behind the row and are largely hidden.
- B1 uses cylinders placed on the face for pips, despite naming them recessed.
  The incremental pip layouts are not conventional domino layouts. Its
  width:height:depth is 0.68:1.75:0.50. For a specific real toppling reference,
  H5 specifies 24:48:7.5 mm: wider and much thinner relative to height. A heritage
  playing set should use its own measured reference rather than assuming H5's
  proportions apply to every domino. [H5 specifications](https://www.hevesh5.com/h5dominocreations)
- B4 is a thick case with a flat display, repeated clock and rectangular widgets.
  It has no rear camera assembly. Its depth/height ratio is 0.24/1.75, about
  2.6 times a bare iPhone 16's 7.8/147.6. A case adds thickness, but that addition
  should be modelled around an accurately proportioned device. [Apple dimensions](https://www.apple.com/iphone-16/specs/)
- B5 consists of raised boxes attached to a brown slab. The segment transitions,
  moulded edges and surface finish need a chocolate-specific construction.
  Properly tempered chocolate has a satin gloss; a uniformly rough brown finish
  is not a universal realism improvement. [Callebaut tempering reference](https://www.callebaut.com/en-US/learning/free-tutorials/tempering/how-to)
- Physical number plaques reinforce the experimental-prop appearance. Keep IDs
  in metadata and review overlays unless the task explicitly requires visible
  identifiers.
- The animation is authored contact-constrained tipping, not rigid-body
  simulation. New silhouettes need new contacts, spacing and settling. Reusing
  the current rotations cannot establish physical realism.

VIPE's gallery supplies useful examples of complete settings, including kitchen
prep, industrial chutes, office supplies and a garage chain reaction. Our design
inference is to specify a coherent object/material/setting combination while
keeping the task visible. VIPE does not establish that any proposal below will
improve our training generalization. [VIPE project](https://visual-prompt-engineering.github.io/)

## Twelve focused O-24 variants

### Dominoes

**D1 — Heritage café set. First rebuild candidate.**

Cream faces over dark wooden backs, a visible layer seam, recessed black pips
with correct one-to-six arrangements, a fine centre groove and a small brass
pin. Give each tile restrained edge wear and distinct wood grain. Stage the
chain on a worn café table with a sliding-lid case, handwritten score slip and
espresso cup at the side of the frame. Use broad window light so the cream,
brass and wood respond differently. The layered construction and concave pips
come from an actual historical set; the café scene is our invention.
[Object reference](https://www.bada.org/object/ebony-and-bone-mid-20th-century-dominoes)

**D2 — Amber and teal acrylic set.**

Solid translucent tiles, polished narrow bevels, deep opaque pip inlays and
small handling scratches. Use two restrained tints, with no change of tint at
the stopping gap. Place them on pale travertine next to their fitted case.
Directional daylight should reveal thickness, internal reflection and coloured
transmission without making the pips or gaps disappear. The material direction
is inspired by real acrylic game pieces; this domino design is our proposal.
[Material reference](https://jonathanadler.com/products/acrylic-chess-set-2)

**D3 — Potter's cobalt set.**

Handmade stoneware dominoes with a cream body, cobalt-filled pip wells, a glazed
face and an unglazed back. Slight glaze pooling and individual brush marks give
variation within a coherent set. Use flat, deliberately finished bases; keep
handmade irregularity away from the supporting edge. Stage on a pottery
workbench with a brush and glaze test card to one side. Keep every active tile
intact during the cascade. This is a proposed artisan design.

**D4 — Oversized garden set.**

Large solid wooden dominoes with end grain on the short edges, routed black pips,
small roundovers and believable dents. Stage a low-angle view across a level
patio slab with a canvas storage bag and garden furniture in the background.
This changes object scale, edge construction and camera height as well as the
setting. Recompute timing and contacts for the larger objects. This is a
proposed wooden game design.

### Chocolate

**C1 — Uneven artisan tablets.**

Thick tasting tablets with irregularly sized moulded sections, sloping groove
walls and a shallow maker's emblem. Add a smooth reverse and tiny mould-release
imperfections. Choose milk or dark chocolate per clip. Wrappers and folded foil
sit beside the chain; they do not conceal the bases or connect neighbours.
Stage on a packing bench with paper labels and a chocolate mould out of the
contact area. Unequal segmentation is a real alternative to the current grid.
[Tony's moulding reference](https://tonyschocolonely.com/pages/faqs)

**C2 — Chocolate-coated wafer fingers. First rebuild candidate.**

Short, thick wafer fingers with rounded chocolate shoulders, a fine coating
ripple and a small pre-existing chipped top corner exposing wafer and cream
layers. Keep the supporting end flat. The exposed cross-section is part of one
intact object, not loose debris. Set them on a wooden pastry board with creased
parchment and an opened wrapper off to the side. Use soft side light to reveal
the layers. Wafer-filled chocolate is a real construction; the finger shape and
staged cascade are our adaptation. [Loacker construction reference](https://www.loacker.com/int/en/products/chocolate-bars/specialty-chocolate-creme)

**C3 — Bakery inclusion bars.**

Broad chocolate tablets with a moulded front and a reverse containing embedded
sourdough crumbs, small nut fragments or salt crystals. Choose one recipe per
clip rather than adding every ingredient. Let some reverse faces be visible
from the camera; keep a continuous chocolate base supporting each tablet.
Place the row on a baker's worktop with a bread heel and ingredient bowl outside
the action. Pump Street's sourdough bar is a concrete inclusion reference.
[Recipe and product reference](https://pumpstreetchocolate.com/en-eu/collections/craft-chocolate/products/sourdough-sea-salt-66)

**C4 — Painted praline batons.**

Short filled chocolate batons with a moulded ridge, a thin shell seam and sparse
coloured cocoa-butter decoration. Alternate the location of the decorative
stroke without correlating it with which objects fall. A cut sample in the
background can show the filling; active pieces stay intact. Stage on a cool
pastry counter with a mould and piping bag at the side. Pavoni's 37 × 16 × 14 mm
rectangular praline is a useful size and contour reference. Standing orientation
needs a flat support face and a stability check before animation.
[Pavoni mould reference](https://pavonitalia.com/en/products/pc108)

### Phones

**P1 — Refurbished keypad phones. First rebuild candidate.**

Recognizable candybar phones with small inset screens, individually sculpted
rubber keys, a navigation pad, earpiece slots and a removable-back seam. Add
slight polishing on frequently pressed keys and a few worn legends. Stage on
a repair counter with a disconnected charger, SIM envelopes and a parts tray
at the side. Use one family of bodies with restrained shell variation. HMD's
3210 provides a modern reference for this form: 122 × 52 × 13.14 mm. Choose or
model a genuinely flat supporting edge; thickness alone does not ensure that a
curved phone will stand. [HMD reference](https://www.hmd.com/en_gb/nokia-3210/specs)

**P2 — Modern refurbishment bench.**

Accurately proportioned smartphones with separate glass, frame and case layers;
camera islands and lens rings; recessed ports; speaker perforations; side
buttons and antenna breaks. Show both front and rear details using controlled
orientation variations. Include one scuffed clear case, light fingerprints and
restrained screen-protector wear. Use powered-off or individually varied static
screens. Stage a deliberately arranged tipping demonstration on an electronics
bench; ensure cases have flat supporting edges. Keep cables disconnected and
away from the chain. [Body and component reference](https://www.apple.com/iphone-16/specs/)

**P3 — Transparent-back engineering samples.**

Rear-facing phones with layered internal covers, visible screws, an NFC coil,
flex-circuit shapes and camera lenses behind a transparent back. Use restrained
white light strips that remain constant throughout the clip. Stage on an
industrial-design desk with technical sketches and a caliper outside the
chain. Transparency should reveal layered construction rather than an arbitrary
PCB texture pasted onto a slab. This borrows a design vocabulary, not an exact
product replica. [Nothing Phone (2a) design reference](https://sg.nothing.tech/products/phone-2a)

**P4 — Rugged field-phone test.**

Work phones in fitted protective cases with ribbed grips, corner bumpers, a
recessed camera and distinct physical buttons. Add modest dust in seams and
wear where the devices are gripped. Stage the arranged test on a field-service
workbench with a closed equipment case and folded gloves. Case geometry should
explain the thicker silhouette and flat base. Include rubber compression or
small settling only if supported by the animation method. [Rugged hardware reference](https://images.samsung.com/SamsungUS/samsungbusiness/solutions/industries/transportation/field-service-solutions/11232020/SE-7284-20-HHP-MFG-XCOVERPRO-OTTERBOXUNIVERSE-FLYER-JUL20T_C12.pdf)

## Additional O-32 directions

These are fresh proposals for the curved-route family, beyond the three weak
O-24 sets. Match each mechanism to the source path before accepting it.

| Proposal | Recognizable construction | Setting and motion |
|---|---|---|
| Film-set camera dolly | Camera body, lens, tripod head, wheeled bogies, cable loops attached to the rig | Curved rails on a studio floor; bogies follow the rails while the filming camera remains fixed. [Equipment reference](https://www.chapman-leonard.com/products/camera-dollies/) |
| Robotic pool cleaner | Sealed shell, intake grille, rubber tracks, filter hatch | Moves along a curved route on a tiled pool floor; water caustics provide setting detail, while the device remains clearly visible. |
| Miniature street sweeper | Glazed cab, front brushes, hopper, treaded wheels | Follows a curved curb on a model street; wheels and brushes have separate, plausible motion. |
| Toy canal narrowboat | Long painted hull, cabin windows, roof vents, fenders | Follows a narrow winding canal in a scale model; add a restrained wake and keep the bow aligned with the path. |

## Prompt construction

Describe the object in this order: recognizable subtype and proportions;
construction features; material response; limited use marks; reason for the
arrangement; surface and a few context props; lighting and task visibility.
The first visible differences should survive at the delivered 960 × 640 size.
Microscopic scratches cannot substitute for silhouette, moulding or hardware.

Example **D1 visual brief**:

> A documentary photograph of nine heritage dominoes deliberately arranged for
> a tipping demonstration on a worn café table. Each tile has a cream face over
> a dark wooden back, correctly arranged recessed black pips, a shallow centre
> groove and a small brass pin. Subtle individual edge wear and wood grain.
> A sliding-lid case and score slip sit beside the row. Soft window light reveals
> the layered edges and brass. A fixed three-quarter view shows every base and
> the open spaces between tiles. Preserve the source object's ordering and the
> supplied gap layout. Keep context props outside the contact path.

Example **C2 visual brief**:

> Nine short chocolate-coated wafer fingers stand on their flat ends in a
> deliberately arranged pastry demonstration. Rounded chocolate shoulders,
> satin highlights and a small chipped top corner expose alternating wafer
> and cream layers. Each remains one intact piece. Creased parchment rests on
> a wooden pastry board; an opened wrapper lies beside the action. Soft side
> light makes the coating and wafer cross-sections distinguishable. A fixed
> camera shows every supporting end, contact and gap. Preserve the supplied
> ordering and gap layout.

Example **P1 visual brief**:

> Nine refurbished candybar phones stand on flat bottom edges for an arranged
> tipping test on a repair-shop counter. Each has an inset display, individual
> rubber number keys, a navigation pad, earpiece slots and a removable-back
> seam. Keys show slight use polish and the shells have restrained wear.
> A disconnected charger and parts tray sit outside the contact path. Cool
> window light and a warm task lamp distinguish screen glass from plastic.
> A fixed three-quarter camera shows the keypads, body depth, bases and every
> gap. Preserve the supplied ordering and gap layout.

These are renderer/art-direction instructions. Keep the reasoning prompt
separate: for example, “Show what happens after the leftmost phone is pushed
toward the next one.” The predicted stopping location belongs in ground-truth
metadata, not in the model's task instruction.

## Motion and diversity requirements for the next preview batch

For the current O-24 review case, retain nine active objects, source order and
the gap-defined outcome (1–5 fallen, 6–9 upright). Those are design-preview
constraints, not proof of benchmark equivalence. Rebuild and validate contacts
after changing object dimensions or orientations. Actual thin phones and bars
must not depend on invisible supports; a rounded base that cannot stand makes
that particular object unsuitable. A rigid-body trial is needed before claiming
physical plausibility. Exact source timing and natural settling may conflict;
record that conflict rather than silently calling the result an exact twin.

Frame all contacts and the gap clearly. Keep the camera fixed within each
clip; different designs can use different review compositions. Avoid loose
wrappers bridging the gap, illuminated screens reacting before contact, or
decorative changes that reveal the stopping position. Place context props
beside the action where the viewer can see them.

For generalization experiments, sample appearance independently of the gap
position and fall outcome. Hold out entire object subtypes or settings, such as
transparent phones or ceramic dominoes. Render matched abstract/natural cases
and measure transfer before claiming a benefit. Twelve visual themes alone do
not establish generalization.

Recommended first comparison: **D1 heritage dominoes, C2 wafer fingers and P1
keypad phones**. They offer clearly different construction and familiar visual
cues. Review the first frame and a contact frame before committing to a full
video batch.
