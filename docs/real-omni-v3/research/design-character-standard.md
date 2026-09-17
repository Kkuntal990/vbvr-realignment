# The object-character standard, extracted from the v2 design reference

Source material, all read 2026-09-17:

- `http://127.0.0.1:8766/index.html` — the local gallery, "Objects with character · 16 new
  motion studies" (D1–D4 dominoes, C1–C4 chocolate, P1–P4 phones, R1–R4 curved routes).
- `http://127.0.0.1:8766/design-brief.md` — byte-identical to the in-repo
  `docs/design-preview-v2-ideas.md`.
- `docs/blender-natural-2500-reference-guide.md` — "The visual standard inherited from v2",
  the seven-item brief contents list, the S01–S30 setting library, and "Decision rules for
  family-specific implementation".
- `scripts/design_previews/README.md`, `run_v2_batch.py`, `v2_assets.py`, `render_v2.py` —
  what was actually modelled, as opposed to what was merely named.

This is a **design** standard for object character and construction detail. It is not a
photographic-realism reference and the sixteen scenes are not a menu to copy. Nothing here
claims that richer objects improve transfer; the gallery footer says the same ("design
studies, not benchmark-certified replacements").

---

## 1. What makes these objects "have character"

The reference guide states the standard directly:

> The delivered v2 close-ups establish a useful construction-detail standard: actual pip
> recesses and layered tile backs; moulded chocolate divisions and visible wafer
> cross-sections; separate keycaps, camera lenses and case seams; rails and bogies; track
> rollers; sweeper brushes; boat windows, vents and fenders. **These features make an object
> recognizable before texture noise is added.**

That last clause is the whole thesis. Character is **geometry that names the subtype** —
silhouette, moulding, hardware, seams, cross-sections — not surface noise. The brief says so
again from the other direction: "Microscopic scratches cannot substitute for silhouette,
moulding or hardware," and "The first visible differences should survive at the delivered
960 × 640 size."

### 1a. Every construction feature named in the reference

Per design, verbatim from the brief (and cross-checked against the object names actually
built in `v2_assets.py` / `render_v2.py`):

| ID | Construction features named in the brief | Confirmed modelled in code |
|---|---|---|
| D1 heritage dominoes | cream face over dark wooden back, **visible layer seam**, **recessed black pips** with correct one-to-six arrangements, **fine centre groove**, **small brass pin**, restrained edge wear, distinct wood grain | `Genuinely recessed pip wells` (boolean sphere cut) + `Dark concave pip inlay`, `Layer seam`, `Centre engraved divider`, `Brass spinner pin`, `Dark timber back` / `Cream domino face` as separate bodies |
| D2 acrylic dominoes | solid translucent tiles, **polished narrow bevels**, **deep opaque pip inlays**, small handling scratches, two restrained tints | `Tinted optical acrylic` at IOR 1.49 with transmission, `Opaque cream pip infill` in the same boolean wells |
| D3 potter's cobalt | cream body, **cobalt-filled pip wells**, **glazed face**, **unglazed back**, glaze pooling, individual brush marks, **flat deliberately finished bases** | `Unglazed clay body` + `Glazed ceramic face` as separate bodies, `Cobalt glaze`, `Cobalt edge brushstroke`, `Pooled cream glaze` |
| D4 garden timber | **end grain on the short edges**, **routed black pips**, **small roundovers**, believable dents | `Visible top endgrain` with its own axis-rotated grain shader, `Solid garden timber` |
| C1 artisan tablets | **irregularly sized moulded sections**, **sloping groove walls**, **shallow maker's emblem**, smooth reverse, tiny mould-release imperfections | `Moulded chocolate segment`, `Embossed maker`, `Solid chocolate backing`, `Cocoa percentage` |
| C2 wafer fingers | **rounded chocolate shoulders**, **fine coating ripple**, **a chipped top corner exposing wafer and cream layers**, flat supporting end | `Fine coating ripple` (wave texture), `Snapped wafer end tool` (boolean), `Exposed wafer cross section`, `Exposed wafer end` |
| C3 inclusion bars | **moulded front**, **reverse with embedded sourdough crumbs / nut fragments / salt crystals**, continuous chocolate base | `Embedded bread crumb`, `Embedded salt crystal`, `Sourdough toasted crumb` |
| C4 praline batons | **moulded ridge**, **thin shell seam**, sparse cocoa-butter decoration, a cut sample showing the filling | `Moulded diagonal ridge`, `Praline shell`, `Painted cocoa-butter stroke`, `Cocoa butter fleck` |
| P1 keypad phones | **small inset screen**, **individually sculpted rubber keys**, **navigation pad**, **earpiece slots**, **removable-back seam**, polish on frequently pressed keys, worn legends | `Sculpted rubber key`, `Key legend`, `Navigation rim` / `Navigation centre`, `Earpiece slot`, `Removable rear cover`, `Inset monochrome LCD` |
| P2 modern phones | **separate glass, frame and case layers**, **camera islands**, **lens rings**, **recessed ports**, **speaker perforations**, **side buttons**, **antenna breaks**, one scuffed clear case | `Raised camera island`, `Camera machined ring`, `Lens coating reflection`, `USB-C port`, `Bottom speaker port`, `Volume button`, `Power button`, `Antenna break`, `Brushed aluminium edge`, `OLED cover glass` |
| P3 transparent backs | **layered internal covers**, **visible screws**, **NFC coil**, **flex-circuit shapes**, **camera lenses behind a transparent back**, constant white light strips | `Internal structural plate`, `Ceramic internal cover`, `Recessed screw head` + `Screw slot`, `NFC copper coil` / `Visible NFC winding`, `Flex circuit routing`, `Graphite shield`, `Transparent back cover` |
| P4 rugged phones | **ribbed grips**, **corner bumpers**, **recessed camera**, **distinct physical buttons**, dust in seams, grip wear | `Rubber grip rib`, `Corner impact bumper`, `Camera cutout`, `Textured protective rubber` |
| R1 camera dolly | **camera body, lens, tripod head, wheeled bogies, cable loops attached to the rig** | `Cinema camera body`, `Cinema lens barrel`, `Focus ring`, `Matte box`, `Fluid head`, `Hydraulic pedestal`, `Operator monitor`, `Dolly chassis`, `Curved dolly rail`, `Track cross tie`, `Attached camera cable` |
| R2 pool cleaner | **sealed shell, intake grille, rubber tracks, filter hatch** | `Cleaner chassis`, `Filter cover`, `Filter vent`, `Rubber track band`, `Moving track cleat`, `Track tread`, `Front scrubbing roller`, `Status LED` |
| R3 street sweeper | **glazed cab, front brushes, hopper, treaded wheels** | `Cab windshield glass`, `Cab door pillar`, `Wing mirror`, `Headlamp`, `Amber beacon lens`, `Waste hopper`, `Hopper ventilation`, `Rotating sweeper brush`, `Sweeper bristles` |
| R4 narrowboat | **long painted hull, cabin windows, roof vents, fenders** | `Shaped narrowboat hull`, `Hull rubbing strip`, `Cabin window glass` + `Window brass frame`, `Roof mushroom vent`, `Stove chimney`, `Rope fender`, `Stern tiller`, `Bow well deck` |

### 1b. The checklist a brief must satisfy

The reference guide's brief-contents list sets the floor explicitly:

> **Primary object:** a specific subtype, plausible proportions, **at least three visible
> construction features**, and distinct materials where the construction calls for them.

Three is the stated floor. Every delivered v2 object actually clears **four or more**, so
four is the operational bar for v3 — and the four must not all be the same *kind* of feature
(four different recesses is still one idea). The eight feature kinds the sixteen studies draw
from:

1. **Subtype-accurate silhouette and proportions**, taken from a named measured reference
   (H5 domino 24 : 48 : 7.5 mm; iPhone 16 7.8 : 147.6; HMD 3210 122 × 52 × 13.14 mm; Pavoni
   praline 37 × 16 × 14 mm). *Always required; it is clause 1, not an optional feature.*
2. **Layer / seam / joint** — layered tile back and layer seam, removable-back seam, case
   seam, praline shell seam, mould seam, the glazed-face / unglazed-back boundary,
   glass–frame–case as separate layers.
3. **Recess / cut / aperture** — pip wells, centre groove, routed pips, recessed ports,
   speaker perforations, earpiece slots, camera cutout, intake grille, hopper ventilation,
   cooling slots.
4. **Raised / moulded relief** — camera island, moulded chocolate divisions, moulded
   diagonal ridge, embossed maker's emblem, rubber grip ribs, coating ripple, roundovers,
   polished narrow bevels.
5. **Hardware and fittings** — brass pin, recessed screws, machined lens rings, side
   buttons, antenna breaks, bogies, cross ties, wing mirrors, beacons, fenders, tiller,
   mooring hardware, brackets.
6. **Cross-section / interior reveal** — the chipped corner exposing wafer and cream layers,
   the cut praline showing filling, end grain on the short edges, NFC coil and flex circuits
   behind a transparent back, embedded crumbs on a reverse face.
7. **Two or more co-present materials with different light response** — cream over dark wood
   over brass; glaze over raw clay; glass vs anodised metal vs rubber; tempered chocolate
   satin against matte wafer. The brief's lighting clause exists to *show* this
   ("so the cream, brass and wood respond differently").
8. **Articulated sub-parts that move with the motion** — bogies, rollers, track cleats,
   rotating brushes, steered wheels, a tiller. *Required for any moving family;* the guide's
   "Use operationally plausible motion" rule makes wheels rotate with travel and a boat's
   heading follow its tangent.

**The bar:** ≥ 4 named construction features, spanning ≥ 3 of kinds 2–8, on top of a named
subtype with proportions from a real reference (kind 1), plus at least one material contrast
(kind 7). Moving families must include kind 8. Every feature must be legible at the delivered
frame size — for the Omni pipeline that is the 960 × 640-class output, not a close-up.

---

## 2. What is NOT sufficient — the sibling-distinction rule

Stated in "The visual standard inherited from v2", and this is the sentence the owner's
complaint maps onto:

> Use this standard as a floor, then broaden categories. **The D1–D4 variants are all
> dominoes and P1–P4 are all phones; those are not sufficiently different siblings for the
> current request. Four props on the same tabletop do not constitute four backgrounds. Five
> settings must differ in their active object class, construction, working surface,
> surroundings and contextual props. Lighting differences reinforce those differences rather
> than carrying the entire variation.**

Reinforced twice more:

- Brief-contents item 6 — **Sibling distinction:** "name the object class and environment of
  all other variants. **A new paint color or new countertop is not a new category.**"
- Decision rule "Do not confuse categories with names" — "'Industrial robot,' 'warehouse
  robot,' 'cleaning robot' and 'delivery robot' may still be the same generic wheeled box.
  Reject siblings whose silhouettes, construction and setting are nearly identical. **A
  practical check is whether someone can name the five activities from unlabeled first
  frames.**"

And the failure it was written against, from "What needs rebuilding": B1, B4 and B5 "all
inherit the same 1.75-unit height, nearly the same width, the same tabletop composition and
camera. They read as variations of one rectangular prop."

**The rule, precisely.** For a family's five variants, all five must differ **simultaneously
on five axes**: (a) active object class, (b) its construction, (c) the working surface,
(d) the surrounding room or outdoor envelope, (e) the contextual props. Lighting is a sixth
axis that may *reinforce* but may never *carry* the distinction. Each brief must name the
object class and environment of its four siblings so the separation is checkable at write
time. Acceptance test: five unlabeled first frames, and a reader must be able to name five
different **activities** — not five colours, five countertops or five words for the same
wheeled box.

The guide's own worked separations (five patterns, each five genuinely different activities):
toppling — bookshop hardbacks / tile-shop samples / soapmaker's bars / timber offcuts /
confectioner's wafer fingers. Route-following — film dolly on rails / tracked cleaner on a
pool floor / sweeper beside a curb / boat in a canal / greenhouse cart on a service lane.
Polygon selection — tailoring patterns / stamped metal blanks / pastry cutter shapes /
glass inlay / die-cut packaging. Pair connection — embroidery eyelets / studio patch sockets
/ irrigation ports / terminal posts / map pins and route cord. Sorting — book volumes /
measured bottles / pottery vessels / tool sockets / market grading tray.

The S01–S30 setting library exists to supply those categories; the guide is explicit that it
is "not a global five-scene template" — a family picks five *compatible and distinct*
entries, and each still needs a sample-specific check.

---

## 3. Context props — how many, where, under what constraint

Brief-contents item 4:

> **Context:** three to six visible, appropriate secondary objects with a reason to be
> present. Their silhouettes must read at video resolution. Keep them outside task-critical
> paths and apertures.

Decision rule "Make scene density purposeful":

> Reserve a **task envelope**, a **context band** and a **distant background**. Put three to
> six informative props in the context band, and larger structural anchors beyond it. More
> objects are useful only when they establish scale and activity while leaving the task
> legible. No arbitrary scatter over a route, supporting base, cutout boundary or graph
> connection.

From the design brief itself: "Place context props beside the action where the viewer can see
them" — written against the diagnosed defect "Context objects sit behind the row and are
largely hidden." Per-variant instances: "Wrappers and folded foil sit beside the chain; they
do not conceal the bases or connect neighbours"; "keep a continuous chocolate base supporting
each tablet"; "Keep cables disconnected and away from the chain"; "a caliper outside the
chain"; context "out of the contact area".

**The rule, precisely.** Three to six props, in a **context band** between the task envelope
and the distant background, **beside** the action and visible to the camera (never behind it
and occluded). Each needs a stated reason to be present given the named activity. Each
silhouette must read at delivered resolution. Constraints that are absolute: nothing inside
the task envelope — no prop over a route, a supporting base, a contact path, a cutout
boundary, a graph connection or an aperture; nothing bridging a gap; nothing concealing a
base or a contact; nothing that connects two active objects; and nothing whose presence,
placement or appearance correlates with the answer ("decorative changes that reveal the
stopping position"). Structural anchors — walls, shelving, a pool deck, a garden wall — go
*beyond* the context band and do not count toward the three-to-six. Physical number plaques
and visible identifiers are banned outright: "Keep IDs in metadata and review overlays unless
the task explicitly requires visible identifiers."

---

## 4. Use marks and wear

The guide's one paragraph on this, verbatim:

> Add small, **location-specific** use marks: wear at handles, compressed rubber at contacts,
> flour at a pastry board edge, dust in a grille, water at a drain. **Avoid uniform
> scratches, blanket dirt, exaggerated bevels and generic grids applied to every material.**

The prompt-construction clause order calls for **"limited use marks"**, and the brief adds
the priority rule: **"Microscopic scratches cannot substitute for silhouette, moulding or
hardware."**

The per-variant vocabulary is consistently restrained and always sited: "restrained edge wear
and distinct wood grain"; "small handling scratches"; "slight glaze pooling and individual
brush marks"; "believable dents"; "tiny mould-release imperfections"; "slight polishing on
frequently pressed keys and a few worn legends"; "light fingerprints and restrained
screen-protector wear"; "modest dust in seams and wear where the devices are gripped".

Two hard exclusions on *where* wear may go:

- **Never on the task-bearing geometry.** D3: "Use flat, deliberately finished bases; keep
  handmade irregularity away from the supporting edge." S22: "Damage belongs on noncritical
  surfaces." S19: "hems, folds and fraying cannot change the predicate or make the boundary
  ambiguous." S23: "Slight natural irregularity cannot alter the geometric answer."
- **Never correlated with the answer.** "Sample appearance independently of the gap position
  and fall outcome"; avoid "decorative changes that reveal the stopping position". C4 says it
  operationally: "Alternate the location of the decorative stroke **without correlating it
  with which objects fall**."

**The rule, precisely.** Two to four wear marks per object class, each named with its
location and its cause (where the object is held, where it contacts, where the material is
worked). Never uniform or blanket; never a substitute for construction; never on a supporting
face, contact face, cut boundary, aperture or identity-bearing region; never varying with the
answer. Wear is the *fourth* clause, after construction and material response, because it is
the smallest-signal element of the three.

---

## 5. The recommended clause order, and the D1 worked example

### 5a. Clause order, verbatim from "Prompt construction"

> Describe the object in this order: **recognizable subtype and proportions; construction
> features; material response; limited use marks; reason for the arrangement; surface and a
> few context props; lighting and task visibility.** The first visible differences should
> survive at the delivered 960 × 640 size. Microscopic scratches cannot substitute for
> silhouette, moulding or hardware.

So, seven clauses:

1. Recognizable subtype and proportions
2. Construction features
3. Material response
4. Limited use marks
5. Reason for the arrangement
6. Surface and a few context props
7. Lighting and task visibility

All three worked examples then append an eighth clause not in the enumerated list — the
**protected-state / preservation instruction** ("Preserve the supplied ordering and gap
layout", "Keep context props outside the contact path"). Treat it as clause 8 in practice;
it is the clause that maps onto our pipeline's gates.

A separation rule governs what must *not* enter these clauses:

> These are renderer/art-direction instructions. **Keep the reasoning prompt separate**: for
> example, "Show what happens after the leftmost phone is pushed toward the next one." The
> predicted stopping location belongs in ground-truth metadata, not in the model's task
> instruction.

### 5b. The D1 visual brief, verbatim

> A documentary photograph of nine heritage dominoes deliberately arranged for a tipping
> demonstration on a worn café table. Each tile has a cream face over a dark wooden back,
> correctly arranged recessed black pips, a shallow centre groove and a small brass pin.
> Subtle individual edge wear and wood grain. A sliding-lid case and score slip sit beside
> the row. Soft window light reveals the layered edges and brass. A fixed three-quarter view
> shows every base and the open spaces between tiles. Preserve the source object's ordering
> and the supplied gap layout. Keep context props outside the contact path.

Clause-by-clause, this is exactly the order above:

| Clause | Text |
|---|---|
| 1 subtype + count + arrangement | "nine heritage dominoes deliberately arranged for a tipping demonstration" |
| 2 construction features | "a cream face over a dark wooden back, correctly arranged recessed black pips, a shallow centre groove and a small brass pin" (4 features, 3 kinds) |
| 3 material response | carried by clause 7 here — "reveals the layered edges and brass" |
| 4 limited use marks | "Subtle individual edge wear and wood grain" |
| 5 reason for the arrangement | "a tipping demonstration on a worn café table" |
| 6 surface + context props | "worn café table"; "A sliding-lid case and score slip sit beside the row" |
| 7 lighting + task visibility | "Soft window light…"; "A fixed three-quarter view shows every base and the open spaces between tiles" |
| 8 protected state | "Preserve the source object's ordering and the supplied gap layout. Keep context props outside the contact path." |

The other two worked examples (C2, P1) follow the same skeleton and are in
`docs/design-preview-v2-ideas.md` under "Prompt construction".

---

## 6. Anti-patterns, collected

Every one of these is a named defect in the reference material, not an invention here.

1. **Variations of one rectangular prop** — same height, near-same width, same tabletop, same
   camera across siblings (the diagnosed B1/B4/B5 failure).
2. **Naming a feature without building it** — B1 "uses cylinders placed on the face for pips,
   despite naming them recessed", and its pip layouts are not conventional domino layouts.
3. **Borrowed proportions** — B4 at ~2.6× a bare iPhone 16's depth/height ratio; and the
   opposite error, "assuming H5's proportions apply to every domino". Each subtype gets its
   own measured reference.
4. **A slab plus a texture** — B5's "raised boxes attached to a brown slab"; and "a uniformly
   rough brown finish is not a universal realism improvement" when tempered chocolate has a
   satin gloss.
5. **Uniform scratches, blanket dirt, exaggerated bevels, generic grids** on every material.
6. **Microscopic detail standing in for silhouette, moulding or hardware.**
7. **Context props behind the action and largely hidden.**
8. **Props that bridge the stopping gap, conceal bases, or connect neighbours**; loose
   wrappers across a gap; cables into the chain; decorative traces creating false graph edges
   (S24).
9. **Appearance correlated with the answer** — decorative changes that reveal the stopping
   position; illuminated screens reacting before contact; answer text in signage or screen
   content.
10. **Visible identifiers as props** — "Physical number plaques reinforce the experimental-prop
    appearance."
11. **A new paint colour or a new countertop offered as a new category**; four robot names for
    the same generic wheeled box.
12. **Lighting carrying the entire sibling variation.**
13. **Wear or handmade irregularity on a supporting edge, contact face, cut boundary or
    identity-bearing region.**
14. **Invisible support** — "Actual thin phones and bars must not depend on invisible supports;
    a rounded base that cannot stand makes that particular object unsuitable."
15. **Calling authored motion physics** — "Reusing the current rotations cannot establish
    physical realism"; "record that conflict rather than silently calling the result an exact
    twin."

---

## 7. How this lands on the Omni v3 prompt

Our pipeline is not Blender, so three translations apply.

- **Clauses 1–4 belong in the element `real` text** of a variant (the "replace `<abstract
  element>` with `<real element>`" string in `docs/natural-domain-variants-contract.md`).
  Today that string is one phrase; under this standard it becomes subtype + proportions +
  ≥ 4 construction features + material response + 2–4 sited use marks.
- **Clauses 5–7 belong in the ground/scene text**: the activity that explains the
  arrangement, the working surface, the room or outdoor envelope, 3–6 named context props
  with their band placement, and the light source with what it is there to reveal.
- **Clause 8 is already enforced mechanically** — same size, position and count; hue
  preservation; the deterministic final plate; the trajectory gate. The prompt should still
  *state* it, because Nano Banana and Omni both drift without it.

Two pipeline-specific constraints ride on top of the standard and outrank it where they
conflict: every tracked element must keep a **saturated, distinct hue** (the gates track by
colour), and **no text, digits, hands, people or faces** may appear — which removes the
lettered wrappers, score slips and fleet lettering that the Blender studies used freely.
Substitute unlettered equivalents (a blank paper slip, a plain enamel panel) rather than
dropping the prop.

Finally, the guide's own caveat, which this document inherits: five visually different
siblings are a deliverable, not evidence. "Twelve visual themes alone do not establish
generalization."
