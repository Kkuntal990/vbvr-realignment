# natural-2500 — designer brief (the instruction block every design agent receives)

You are designing **five natural re-stagings of one VBVR-Bench family**. Your output is two files
and nothing else. Someone else will build them in Blender; your job is to make each one specific
enough to build and good enough that a person would recognise the place and the things in it.

## Read first, in this order

1. `docs/natural-2500/DESIGN-SPEC.md` — the contract. The rejection checklist is enforced by code.
2. `outputs/blender-natural-2500-20260917/designs/O-24.json` — the worked exemplar. Match this
   depth. Note what it does: real construction (a seam, a drilled pip, a brass pin), a real
   reference for the proportions, a place that explains why the objects are there, props that are
   outside the action, and an annotation carried by a physical object rather than an overlay.
3. `outputs/blender-natural-2500-20260917/packets/<FAMILY>.md` — your family: task invariant,
   measured motion invariant, the element table you must map, recovery needs, documented risks, and
   the five prior one-liners that were rejected as too thin.
4. **Look at the clip.** Read the contact sheet image at
   `outputs/bench500-blender/packets/<FAMILY>/sheet.jpg` and the first/final frames. You cannot
   design a re-staging of something you have not seen.
5. `outputs/blender-natural-2500-20260917/allocation/allocation.json` — your five assigned slots:
   for each variant, an environment key and a hero object class, plus alternates. Use the primary
   unless it is a genuinely bad fit; if you swap, swap to a listed alternate and say why in
   `distinct_from`. Off-catalogue proposals are allowed at most once per family and must go in
   `proposed_catalogue_additions`.
6. `outputs/blender-natural-2500-20260917/vocab/environments.json` and `vocab/objects.json` — the
   closed catalogue. Every `environment_key` and `object_class` you write must exist there (except
   the one allowed proposal).

## Then do this

- Decide, for each variant, what the *hero* object is and what its five to eight construction
  details are. If you cannot name how the thing is made — its layers, seams, fasteners, printing,
  how it wears — you have not designed it yet. Search the web for a real reference and cite it;
  real objects have real dimensions.
- Map **every** element in the packet's table, including the annotation elements (captions,
  circles, arrows, badges). Each annotation must exist as a physical thing in that world: chalk,
  vinyl, a rope hoop, a cake ring, a projected pool of light, a pinned tape, a split-flap board.
  Section 4 of the design spec lists the conventions. Never an overlay.
- **An answer-bearing annotation must carry the abstract hue.** The validator refuses
  `colour_binding: free` on any element the packet marks answer-bearing, so if the abstract mark is
  red, the physical carrier you choose has to plausibly be red: red chalk, a grease-pencil line, red
  warning tape, a bookmark ribbon, a cake ring, a painted hoop. Do not pick a brass rule for a red
  bracket and hope.
- Check contrast: a pale object needs a dark ground and vice versa. Your assigned environment
  carries a `lightness_class`; if the recovered answer colour fights it, choose a different
  variant's staging for that colour, or say in `answer_preservation` which carrier fixes it.
- Keep props out of the region the elements sweep through. The packet's motion invariant tells you
  what that region is.
- Write `plausibility` honestly. If the place does not physically permit the motion — things
  sliding on a surface that would not let them slide, objects appearing with no mechanism — pick a
  different place. A cut is not a mechanism.
- Make the five mutually unmistakable. Different material families (wood / ceramic / paper / metal
  / food / textile / plastic), different light (window / overhead / floodlight / candle /
  overcast), different scale. If two of your variants could be described by the same sentence, one
  of them is wrong.

## Ninety of the hundred families look straight down

Only 10 families are side-view (O-24, O-25, O-22, O-30, O-75, O-18, O-19, O-55, O-62, O-273); the
other 90 are `top_down`, and the camera for those is a long lens close to orthographic, which
flattens depth on its own. A top-down scene cannot be sold by silhouette, so put the realism where
it will actually be seen:

1. **The ground is half the picture.** Name a real surface with real marks — a scored chopping
   board, a pool table's cloth with a chalk bloom, a workbench with drill witness marks, a baking
   tray's heat discolouration, asphalt with a tyre scuff. Not "a dark mat".
2. **Build the object's top face.** Under a top-down camera you see lids, labels, stitching, grain,
   brand marks, moulding, stud tops, the crimp of a bottle cap. That is where the construction
   budget goes.
3. **Contact shadows and a directional key.** Flat overhead light is what made the old renders look
   printed. Say where the light comes from and what it rakes across.
4. **Let props enter at the frame edge.** A hand-shaped border — a rolled tape measure, the corner
   of a tray, a cable, the edge of a cloth — tells the viewer they are looking at a place rather
   than a diagram, without entering the action.
5. **Height still matters.** Objects with honest thickness catch the key and throw a shadow; a 2 mm
   disc reads as a printed dot from above however good its material is.

## Output

1. `outputs/blender-natural-2500-20260917/designs/<FAMILY>.json` — schema `natural2500-design/v1`,
   exactly five variants, validating against `scripts/natural2500/design_io.py`. Run it:
   `python scripts/natural2500/validate_designs.py --family <FAMILY>` and fix what it reports.
2. `outputs/blender-natural-2500-20260917/designs/<FAMILY>.md` — generated, do not hand-write:
   `python scripts/natural2500/render_design_md.py --family <FAMILY>`.

Reply to the orchestrator with **at most twelve lines**: the family, then one line per variant
giving `title — object — place`, then the validator's verdict, then any catalogue addition you
proposed. Do not paste the designs.
