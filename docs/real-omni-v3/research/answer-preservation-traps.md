# Answer-preservation traps in a natural re-staging

**Date:** 2026-09-17 · **Scope:** every VBVR-Bench family × variant brief written for the
real-omni-v3 (VIPE-style) prompt pass. **Status:** research + checklist. Nothing here is a
claim that any clip has been rendered or gated.

**Companions:** [`../../natural-domain-variants-contract.md`](../../natural-domain-variants-contract.md)
(the input contract the checks below extend) ·
[`../../natural-domain-quality-gate.md`](../../natural-domain-quality-gate.md) ·
[`../../blender-natural-2500-reference-guide.md`](../../blender-natural-2500-reference-guide.md)
("Decision rules") · [`../../eval-metrics.md`](../../eval-metrics.md) ·
[`../../family-classification.md`](../../family-classification.md).

---

## 0. Why this list exists, and what it is actually guarding

The richer the brief, the more the staging **decides physics on the model's behalf**. A thin
prompt ("a red disc on a white table") leaves the abstract answer untouched because nothing
in the scene entails anything. A VIPE-grade brief ("a dimpled golf ball on 4 mm short-pile
turf in a putting bay, rolling into a cup with a real lip") commits the scene to a mechanism,
and mechanisms compute answers.

**The failure this catalogue guards against is not usually an erased answer.** In the
bench500 Omni recipe the final plate is built deterministically — the mover's sprite is cut
from the first plate and pasted where the *abstract* ends, marks are stamped from the
abstract's own changed pixels, beams are drawn along the abstract's ray mask
(`docs/natural-domain-variants-contract.md` §3). So the pasted answer almost always arrives.
The failure is that **the natural scene no longer entails it**:

> A viewer (or a model, or a downstream evaluator) who reasons *correctly about the scene as
> staged* now computes a **different** answer from the one the video displays.

That inverts the benchmark. The item still has a key; the key is now wrong for the picture.
Correct reasoning gets marked wrong, and the whole item-matched-twin claim — "same reasoning
problem, same latent state, same answer, only the visual domain changed"
(`CLAUDE.md`, Component 3) — is false for that item. A clip that fails this way is worse than
a clip that never rendered, because it looks finished.

Three further consequences worth internalising before reading the table:

1. **The deterministic final plate hides the damage.** The construction gates (hue gate on
   the first plate, trajectory gate on the clip, mark/beam end-state gates) check *that the
   drawn answer is present and reached plausibly*. None of them checks *that the scene implies
   that answer*. Every trap below is invisible to the automated gates by construction; they
   are caught **at brief-writing time or not at all**.
2. **An unsupported terminal state is also a realism failure.** When the natural physics
   disagrees with the pasted endpoint, Omni is being asked to interpolate to a state its prior
   says is impossible — and it degrades exactly the way it has degraded before
   (measured: the O-24 natural plate where "domino 2's tip lands at 357 while domino 3's edge
   is at 329" is unreachable, and the A3 arm that re-instated an already-collected parcel).
   Answer preservation and video quality are the *same* constraint here, not a trade-off.
3. **Measurability is not answer preservation, but losing it is still fatal.** `UNMEASURABLE`
   never passes (`score_clip.py`). A brief that preserves the answer perfectly but makes it
   untrackable ships nothing.

### Mechanic-class vocabulary used below

`colour-mix` · `colour-identity` · `optics-refraction` · `optics-reflection` ·
`bounce-elastic` · `ballistic` · `rolling-route` · `toppling-cascade` · `buoyancy-density` ·
`fluid-level` · `occlusion-permanence` · `grid-navigation` · `graph-topology` ·
`transport-placement` · `shape-predicate` · `geometry-measure` · `sorting-order` ·
`counting-set` · `assembly-stacking` · `merging-growth` · `symmetry-transform` ·
`camera-3d` · `state-machine-signal` · `text-numeral` · `annotation-mark`.

Family identifiers are the 100 bench families as they exist on disk
(`outputs/analysis/bench500_abstract_summary.json`), not the names in
`family-classification.md` — 16 of those are training-corpus families with no bench presence.

---

## 1. Catalogue at a glance

| # | Trap | Mechanic classes | The answer changes because… |
|---|---|---|---|
| T1 | **Divergent outcome** (the master trap) | all | the staged mechanism, solved correctly, gives a different result than the abstract |
| T2 | Pigment-vs-light mixing | colour-mix | the generator's mix patch is a *copied convention*, not any physical blend |
| T3 | Transparent overlap computes its own colour | colour-mix, shape-predicate, annotation-mark | real filters/glass physically determine the overlap colour |
| T4 | Refractive-index substitution | optics-refraction | a real material's n ≠ the stated n, and the bend angle is the answer |
| T5 | Boundary reversed / medium order swapped | optics-refraction | going dense→sparse bends the ray the other way |
| T6 | Absorbing or diffusing surface | optics-reflection, bounce-elastic | a matte/soft surface scatters or absorbs instead of reflecting |
| T7 | Restitution and friction eat the count | bounce-elastic, rolling-route | a real cushion/felt stops the object before the required Nth bounce |
| T8 | Gravity is not 9.8 in the abstract | ballistic, fluid-level, toppling-cascade | the sample states a non-Earth g; a real scene implies Earth g |
| T9 | Toppling contact geometry | toppling-cascade | propagation depends on gap:height; new objects re-rank which gap stops it |
| T10 | Float/sink density error | buoyancy-density | the substituted object sinks in both, floats in neither, or differs invisibly |
| T11 | Vessel bore, meniscus, capillarity | fluid-level | equilibrium level is area-weighted; narrow bores add capillary rise |
| T12 | Roll-vs-slide and forbidden spin | transport-placement, rolling-route | a rolling object spins, and spin is the discriminator in G-24 vs G-25 |
| T13 | Turn radius the vehicle cannot achieve | rolling-route, grid-navigation | a wheeled/railed body cannot take the abstract's corner |
| T14 | Cannot stand, cannot rest, cannot be supported | toppling-cascade, assembly-stacking, transport-placement | the pasted terminal state is unreachable or unstable in the staged scene |
| T15 | A colour identity the material cannot carry | colour-identity, state-machine-signal, sorting-order | the identity hue is unavailable, or arrives on the wrong object |
| T16 | Shape predicate broken by hems, bevels, irregularity | shape-predicate, geometry-measure | a handmade edge changes which object satisfies the predicate |
| T17 | Deformation and compliant contact | shape-predicate, toppling-cascade, transport-placement | soft objects change outline, endpoint and contact timing |
| T18 | Symmetry the object does or does not have | symmetry-transform, camera-3d | intrinsic asymmetry breaks a mirror; rotational symmetry hides a rotation |
| T19 | Merging, growth and consumption | merging-growth, counting-set | the substituted object cannot absorb, grow ×1.4, or disappear on contact |
| T20 | Perspective foreshortening reorders the answer | geometry-measure, sorting-order, shape-predicate | image-space size/length/angle ≠ world-space under a non-orthographic camera |
| T21 | Unrequested (or missing) camera motion | camera-3d, all position-based | every position-based answer is expressed in image coordinates |
| T22 | Occluder that is not opaque; reflections and shadows | occlusion-permanence, counting-set | a translucent screen, a mirror ground or a cast shadow reveals or duplicates |
| T23 | Context props intrude on the task envelope | grid-navigation, graph-topology, assembly-stacking, toppling-cascade | a prop closes a passage, bridges a gap or adds a false edge |
| T24 | Duplicate or extra instances of a tracked identity | counting-set, colour-identity, all gated | a second thing of the same colour changes the count and steals the track |
| T25 | Coloured light shifts every measured hue | colour-identity, colour-mix, annotation-mark | warm/coloured lighting moves object hue past the tolerance |
| T26 | A text, number or glyph the task depends on | text-numeral | the task reads a numeral the staging cannot render or must not show |
| T27 | Event timing and duration re-based | ballistic, state-machine-signal, text-numeral | "after 3 s / 4 hours / countdown 9→0" is tied to the abstract's clock |
| T28 | Annotation mark collides with the scene | annotation-mark | the answer stroke is invisible, ambiguous, or severed by the codec |
| T29 | The scene answers the question | all | the natural affordance or the decor gives the answer away |
| T30 | The identity the tracker cannot see | all (verification) | unsaturated/dark materials make the clip `UNMEASURABLE`, so it never ships |
| T31 | The evaluator cannot read the natural answer | all (scoring) | 77/100 evaluators hardcode a colour; 15 diff raw GT pixels |
| T32 | Scale errors, both kinds | all | too small to animate, or physically implausible against its own scene |

---

## 2. The traps

### T1 — Divergent outcome (the master trap)

**Classes:** all. **Examples:** every family below is an instance.

**How the answer changes.** The brief specifies a mechanism with its own physics; solved
honestly, that mechanism produces a different endpoint, count, order, colour or route than
the abstract sample's stored answer, which is what the final plate pastes in.

**Check.** For each of the family's **five** samples, write one sentence of the form
*"in this scene, X happens because Y"* — derived only from the staged objects, surfaces and
lighting, without looking at the abstract answer. Then compare that sentence with the abstract
answer. If they disagree for any sample, the brief is wrong, not the sample. (Read all five:
the rule can differ per sample — O-43 removes "the red cone and the two red spheres" in one
sample and one odd shape in another.) Record the sentence in the variant's
`answer_preserved_by` field; if you cannot write it without hedging, feasibility is `low`.

---

### T2 — Pigment-vs-light mixing (the mix patch is copied, never derived)

**Classes:** `colour-mix`, `colour-identity`. **Examples:** O-2 `pigment_color_mixing_subtractive`
(OOD), O-16 `color_addition` (ID).

**How the answer changes.** Any renderer, editor or model told to make the scene realistic
will render the colour the mixture *should* be — and the generator's recorded mix is not that
colour. Measured on O-17 (training family, five samples): the recorded mix is unrelated to a
multiplicative blend and **4 of 5 have R = 0, the fifth B = 0**. Re-measured in this session
on the bench family **O-2** from the abstract tracks: sample 00002 inputs RGB (121,56,160) and
(83,117,78) give a recorded patch RGB **(23,2,62)** against a multiplicative prediction of
(39,26,49) — the green channel is driven to ~0; sample 00003 inputs (95,184,97) and
(246,107,147) give **(93,73,20)** against (92,77,56) — R and G match to within 4, blue
collapses by 36. The convention is "zero a channel", not Kubelka–Munk, not RGB multiply.

Physically, the two conventions genuinely disagree: red + green **light** is yellow; red +
green **paint** is brown, because each pigment subtracts a different part of the spectrum and
you see only what is left. Pigment behaviour needs Kubelka–Munk, which no RGB compositor
implements — which is why blue + yellow makes grey in most paint software.

**Check.** (a) State in the brief, verbatim, that the mixed patch's colour is **copied from
the abstract, never derived**, and that "correcting" a colour that looks wrong for the
material is forbidden. (b) Match the *medium* to the *operation*: O-16 (additive) must be
**emitters** — lamps, gels, projected patches on a matte cyclorama; O-2 (subtractive) must be
**pigment or filters**. Never the reverse, and never a medium whose own physics would produce
a third answer. (c) Forbid any staging where the two source colours physically interact:
overlapping real gels, wet paint, translucent inks. Use adjacent opaque swatches and a
separately-filled mix zone. (d) Keep coloured spill off the swatches (see T25).

---

### T3 — Transparent overlap computes its own colour

**Classes:** `colour-mix`, `shape-predicate`, `annotation-mark`.
**Examples:** G-250 `color_triple_intersection_red`, G-136 `locate_point_in_overlapping_area`,
O-2, G-54 `connecting_color`.

**How the answer changes.** G-250's answer is "colour the triple intersection **red**". Stage
the Venn as three overlapping stained-glass discs or gel filters and the triple overlap has a
*physically determined* colour — dark, muddy, and not red. The scene then contradicts the
answer it displays, and a correct solver reports the physical colour.

**Check.** If the family's answer is a colour **assigned** to a region, the region's
constituents must be **opaque** — paper cut-outs, painted zones, printed rings, tape on a
light table with the overlaps pre-printed. Ask: "does light pass through two of my objects at
once anywhere in the frame?" If yes, either make them opaque or drop the variant. A
translucent staging is only admissible when the family's answer *is* the transmitted colour
and the generator computed it physically — which, per T2, it does not.

---

### T4 — Refractive-index substitution

**Classes:** `optics-refraction`. **Examples:** O-18 `glass_refraction` (ID).

**How the answer changes.** O-18 states the index per sample (measured across the bench: 1.43,
1.47, …) and the answer is where the refracted ray crosses the image edge. Substituting a
named real material substitutes its index and moves the ray. At 45° incidence the refracted
angle is 29.64° for n = 1.43, 28.75° for 1.47, **27.72° for crown glass 1.52**, 28.33° for
acrylic 1.49, 28.97° for fused quartz 1.46 and **32.04° for water 1.333**. So "a block of
crown glass" costs 1.9° and "a tank of water" costs 2.4° against a stated 1.43 — and the
pipeline's own beam gate is `BEAM_ANGLE_TOL = 2.0°`. Worse, the *whole signal* is small: the
recipe's note records O-18 bending a 6.9° beam to 3.8°, i.e. a total deviation near 3°, so a
2° index error is roughly **two-thirds of the answer**.

**Check.** Never name a material for the refracting medium. Write "a transparent block whose
refractive index is exactly the value stated in the prompt" and let the geometry come from the
abstract (the beam is drawn along the abstract's ray mask, so the *plate* is safe; the risk is
a brief that invites Omni or a Blender rebuild to re-derive it). If a brief must name a
domain, choose one where index is not implied by the object's identity — an unlabelled optics
bench sample in a holder, a gelatin cell, a resin blank — and explicitly ban "glass", "water",
"crystal", "diamond", "acrylic" as *identity words* in the prompt. Also ban a wedge or curved
face: the stated n assumes a single planar boundary.

---

### T5 — Boundary reversed or medium order swapped

**Classes:** `optics-refraction`, `optics-reflection`. **Examples:** O-18, O-19.

**How the answer changes.** Snell's law is directional. Air → medium bends the ray **toward**
the normal; medium → air bends it **away**, and past the critical angle (48.8° for water,
~41° for crown glass, 24.4° for diamond) there is no refracted ray at all — total internal
reflection, and the answer ray simply does not exist. A staging that puts the source inside
the water tank, or that reads the bench's beam as leaving a block rather than entering it,
flips the sign of the answer.

**Check.** In the brief, name the **entry** face and state that the source is in air outside
the medium. Trace the abstract's own ray: which side of the boundary is the incident segment
on, and does the abstract bend toward or away from the normal? Reproduce that sense. If the
abstract's incidence angle exceeds the critical angle of any material the brief's imagery
suggests, the imagery is wrong.

---

### T6 — A bounce off a surface that would absorb, deform or diffuse

**Classes:** `optics-reflection`, `bounce-elastic`. **Examples:** O-19 `mirror_reflection`,
O-15 `ball_bounces_given_time`, G-48/G-35-class rail bounces.

**How the answer changes.** Two distinct versions.

*Optical.* The law of reflection holds locally on any surface, but **specular** reflection —
one outgoing ray at the mirror angle — requires roughness far below the wavelength of light.
A brushed-metal panel, a rippling pool, a whiteboard or a painted wall reflects **diffusely**:
the answer ray dissolves into a glow with no measurable direction, and the beam gate's angle
and far-end checks have nothing to measure. Note also that O-19 supplies a *reflectivity*
(0.43, 0.47 …) that in the abstract modulates brightness and **not** direction; a brief that
reads 0.43 as "a dull, half-absorbing surface" and stages a matte grey plate has converted an
intensity parameter into a geometry change.

*Mechanical.* A wall that gives — a cushion, a foam bumper, a curtain, sand, cloth — absorbs
the normal component and shortens or kills the rebound.

**Check.** For an optical bounce: the reflecting object must be an actual mirror surface
(first-surface mirror, polished plate, still water in a sealed tray), stated as "optically
flat and clean"; ban ripples, brushing, condensation, dust and any "worn/scuffed" use marks on
the reflecting face specifically (put the wear on the frame). For a mechanical bounce: the
wall must be rigid and hard relative to the ball (slate rail, steel V-block, acrylic barrier),
and the brief must say so.

---

### T7 — Restitution and friction eat the bounce count or the path length

**Classes:** `bounce-elastic`, `rolling-route`. **Examples:** O-15 (prompts literally say
"demonstrate 4–5 bounces … Stop after the 5th bounce"), O-32 `rolling_ball`.

**How the answer changes.** The abstract ball is perfectly elastic and never slows; the answer
is the position after N bounces. Real ball-rail coefficients of restitution are **0.6–0.9**
(ball-table 0.5–0.7), and kinetic energy retained goes as e². After five cushions the entry
speed is 0.59× at e = 0.9, 0.33× at e = 0.8 and **0.08× at e = 0.6** — with rolling resistance
on cloth on top of that. A billiards staging that behaves like billiards stops before the
fifth rail, the pasted endpoint becomes unreachable, and the trajectory gate's "at rest over
the last 6 frames" starts to fight the "visits every waypoint in order" clause.

**Check.** Compute the required speed ratio: the abstract's final segment speed divided by its
first segment speed (both are in the abstract summary's track path). If that ratio is ≈ 1.0 —
it is, for O-15 — the staging must be one where **near-elastic, near-frictionless** motion is
plausible: an air-hockey puck on a live table, a steel ball in a machined V-block channel, a
magnetic levitation toy, a low-friction bearing raceway. Explicitly ban visible energy-loss
cues in the motion sentence ("the ball keeps the same speed throughout; it does not slow,
settle or spin down"). Reject any surface the brief describes as cloth, felt, turf, carpet,
sand, gravel or grass for an N-bounce family. Conversely, if the abstract *does* decelerate,
a frictionless staging is equally wrong.

---

### T8 — Gravity is not 9.8 m/s² in the abstract

**Classes:** `ballistic`, `fluid-level`, `toppling-cascade`. **Examples:** O-62
`gravity_physics` (OOD; samples state g = 8.3 and 6.8 m/s²), O-75 (states g = 9.8, which is
Earth — fine), O-24/O-23 timing.

**How the answer changes.** O-62's answer is the trajectory and final position over 3 s from
stated h₀, v₀ and **g**. Every recognisably terrestrial staging — a ball tossed in a gym, a
crate off a loading dock — commits the viewer and the model to 9.81. For sample 0
(h₀ = 12.7 m, v₀ = +4.9 m/s, g = 8.3): at t = 2 s the object is at **5.90 m** under the stated
gravity and **2.88 m** under Earth gravity, and it lands at t = 2.44 s instead of 2.18 s. The
pasted endpoint is then a position the staged scene says is wrong by ~24% of the initial
height mid-flight.

**Check.** Read the prompt for a stated g, and compare it to 9.81. If it differs by more than
~2%, the staging must **not** imply a terrestrial free-fall context: use a scene where the
vertical law is visibly *not* free fall (a body on a guided vertical track, a counterweighted
lift, a float in a viscous column, a scale-model shot that reads as slowed) or accept a
stylised, explicitly non-photographic vertical rig. Never add scale cues (a person's height, a
doorway, a familiar vehicle) to a non-Earth-g sample: the scale cue is what converts "some
motion" into "falls too slowly". Also check the *direction*: a stated upward v₀ with a
downward g means the object rises first.

---

### T9 — Toppling contact geometry (gap : height is the answer)

**Classes:** `toppling-cascade`. **Examples:** O-24 `domino_chain_gap_analysis` (the answer
*is* which gap stops the chain), O-23 `domino_chain_branch_path_prediction`.

**How the answer changes.** A domino chain propagates while the spacing between tiles is
**less than their height**, and the maximum size-growth factor from one tile to the next is
about **2**. So the stopping index is a function of `gap / height`, not of `gap`. Substitute
hardback books, tiles, soap bars, timber offcuts or wafer fingers with a different height and
you re-rank every gap against the threshold: a gap that stopped the abstract chain at position
4 is now bridged, the chain runs to the end, and the answer ("the chain breaks at gap 4")
becomes false while the video still paints the fallen/standing pattern the abstract had.
Thickness and spacing also set the propagation *speed* (∝ √(λ·δ)/h), so timing shifts even
when the stopping index survives.

**Check.** Express every inter-object gap in the sample as a **fraction of the abstract tile's
height**, and require the natural object's height to be scaled by the *same* factor as the
spacing — i.e. the brief must fix the aspect ratio `gap_i / h` for all i, not just the look.
State the chosen object's real height:width:thickness (the design reference's own worked
example: H5 competition dominoes are 24 : 48 : 7.5 mm, much thinner relative to height than a
generic slab). Then check the two adjacent gaps around the stopping index: the last bridged
gap must stay < h and the stopping gap must stay > h with margin. If the chosen object is
taller than ~2× the abstract tile relative to spacing, reject the variant. Also verify the
count convention the evaluator uses — O-24 counts **standing**, not fallen.

---

### T10 — Float/sink density error

**Classes:** `buoyancy-density`. **Examples:** G-273 `high_density_liquid` (OOD).

**How the answer changes.** The answer is "put a red outline around the object in the
**higher-density** liquid", and the discriminator is that the object **floats higher** there.
Physically the submerged fraction equals ρ_object / ρ_fluid, so a denser fluid pushes the
object up. Three ways a staging breaks it: (a) the substituted object is denser than both
liquids and **sinks in both** — there is no "floats higher", and both markers are equally
(in)valid; (b) the object is far less dense than both (a ping-pong ball, ρ ≈ 0.08) so it
floats with ~95% proud in both and the difference is invisible; (c) the two liquids are too
close in density — water 1.000 vs brine 1.03 moves a ρ = 0.5 block from 50.0% to 48.5%
submerged, **1.5% of its height**, well under one pixel of waterline at output size.

**Check.** Pick ρ_object and the two ρ_fluid explicitly in the brief and compute the two
submerged fractions. Require ρ_object to sit **between 0.4 and 0.8 of the lighter fluid** and
the two fluids to differ by ≥ 20% (water 1.00 vs glycerol 1.26 gives 50.0% vs 39.7% for a
ρ = 0.5 block — about 10% of block height). Then convert: the waterline difference must be
≥ 8 px at the sample's output resolution. Also require both liquids to be **visually
distinguishable but not colour-confusable** with the object or the answer mark, and require
the object to be the *same* object in both containers (the prompt says "two identical square
objects"), so no "a cork here, a wooden block there".

---

### T11 — Vessel bore, meniscus and capillarity

**Classes:** `fluid-level`. **Examples:** O-75 `communicating_vessels` (ID; 3- and 5-tube
samples with stated initial heights and a damping k).

**How the answer changes.** The abstract equalises to the **mean** of the initial heights,
which is only correct when every tube has the same cross-section — the true equilibrium is the
area-weighted mean ΣA_i h_i / ΣA_i. Stage the apparatus as a row of assorted laboratory
glassware, a set of bottles, or a manifold of different pipes and the common level moves. A
narrow bore adds capillary rise on top (water in a 1 mm-radius glass tube climbs ~15 mm), a
wetting liquid adds a visible meniscus that shifts the *read* level, and a foaming or
viscous liquid never settles inside the clip.

**Check.** The brief must state that **all tubes/columns share one internal diameter**, that
the bore is wide enough for capillarity to be negligible (≥ ~8 mm), and that the liquid is
non-foaming, non-wetting-dramatic and opaque enough to read a flat line. Compute the abstract's
final level as the mean of the stated heights (sample: [7,17,11,16,10] → 12.2) and require the
staged geometry to give the same number. Ban decorative graduations that are *numerals* (T26)
while keeping the physical tick marks that make the level legible.

---

### T12 — Roll-vs-slide, and the forbidden spin

**Classes:** `transport-placement`, `rolling-route`. **Examples:** G-24
`separate_objects_no_spin` vs G-25 `seperate_object_spinning` (the pair differ *only* in
whether the object rotates), O-32, G-8 `track_object_movement`.

**How the answer changes.** G-24 requires objects to translate horizontally into their
outlines **without rotating**; G-25 requires a rotate-in-place *then* translate. Spin is the
entire discriminator between two sibling families. Any natural staging where the object rolls
— a ball, a barrel, a wheel, a coin on edge, a fruit — rotates by necessity: rolling without
slipping ties rotation to translation at the contact point. A brief that answers G-24 with
"an orange rolls across the bench" has converted G-24 into G-25.

**Check.** Read the prompt for rotation language. If the family forbids spin, the mover must
**slide, be carried or be lifted**: a card on a felt mat, a tray on rails, a magnetic puck, a
part on a conveyor, a piece nudged by an off-frame pusher. State "the object keeps its
orientation throughout; it does not roll, tumble or turn." If the family *requires* rotation,
the object must have a visible orientation cue (a printed arrow-free asymmetry: a notch, a
handle, a grain direction) or the rotation is invisible — see T18. And whichever it is,
"operationally plausible motion" still applies: if the object has wheels, the wheels must turn
with travel.

---

### T13 — A route whose turn radius the chosen vehicle cannot achieve

**Classes:** `rolling-route`, `grid-navigation`. **Examples:** O-32 `rolling_ball`, O-39
`maze` (OOD), G-15/G-16/G-18/G-41/G-45 grid routes.

**How the answer changes.** The answer is the route. A wheeled body's minimum turning radius
is R = L / tan φ for wheelbase L and steer angle φ, with a practical maximum cut near 35°; a
railed bogie is stiffer still, and a boat cannot translate sideways at all. Stage a grid path
with 90° cell-to-cell turns as a film dolly on rails, a narrowboat or a street sweeper and
either the corner gets rounded — cutting the corner cell and changing which cells were visited
— or the vehicle pivots on the spot, which its own construction says it cannot do. Grid
families are the worst case because the *cells visited* are the answer.

**Check.** Measure the abstract path's tightest turn radius in cells (a right-angle turn
between adjacent cells has radius ≈ 0 — a pivot). Then: if the abstract turns on the spot,
the mover must be something that legitimately pivots (an omni-wheel carrier, a gantry head on
two axes, a hand-placed piece — but hands and people are banned, so a carrier) or a body with
no heading at all (a ball, a puck, a marker). Reserve dollies, boats, sweepers and cars for
families whose abstract path is already smooth and whose corner radii exceed the vehicle's
L / tan 35°. Also require that the corridor width ≥ vehicle width plus clearance — a sweeper
wider than the maze corridor is a different, unsolvable maze.

---

### T14 — Cannot stand, cannot rest, cannot be supported

**Classes:** `toppling-cascade`, `assembly-stacking`, `transport-placement`, `sorting-order`.
**Examples:** O-24/O-23, O-22 `construction_stack`, O-25 `LEGO_construction_assembly`, O-30
`bookshelf`, O-46 `shape_sorter`, O-65 `animal_size_sorting`.

**How the answer changes.** The final plate pastes each mover where the **abstract** ends. If
that position is unsupported in the staged scene, the video's terminal state is physically
impossible, Omni is asked to interpolate into an impossible state, and the item's answer is
carried by a picture that contradicts itself. This has been measured here: the O-24 natural
plate where "domino 2's tip lands at 357 while domino 3's edge is at 329" is unrealisable —
two solid bodies interpenetrate. The design reference records the same failure class for
objects that cannot stand at all: a curved-back phone has no flat supporting edge, "thickness
alone does not ensure that a curved phone will stand"; fruit, bottles and rounded soaps do not
stand on end.

**Check.** Three questions per brief. (a) **Standing:** does the chosen object have a genuinely
flat support face at the scale used, and is its centre of mass over that face? Say so in the
brief, and put handmade irregularity *away from* the supporting edge. (b) **Resting:** take the
abstract's terminal positions and ask whether two staged bodies overlap or hover there — a
fallen tile's tip must land on the floor or on the next body's face, not inside it; a ball must
end on a level surface, not mid-slope. Where the abstract's endpoint geometry cannot be
realised by the chosen object's silhouette, change the object, not the endpoint. (c) **Being
placed:** if the abstract shows an object arriving somewhere, either a plausible manipulator is
visible or the brief labels it an *arranged demonstration*; never imply a hidden mechanism.

---

### T15 — A colour identity the natural material cannot carry

**Classes:** `colour-identity`, `state-machine-signal`, `sorting-order`, `counting-set`.
**Examples:** O-38 `majority_color`, G-138 `spot_unique_non_repeated_color`, G-54
`connecting_color`, O-52 `traffic_light`, O-37 `light_sequence`, O-29 `ballcolor`, G-45
`key_door_matching` ("find the **Blue** key … navigate to the matching **Blue** door").

**How the answer changes.** For these families the hue *is* the answer key. Three failure
modes: (a) the material cannot be that colour without looking absurd, so the render quietly
shifts it — an "azure book", a cyan apple, a magenta brick; (b) the natural object has a
*dominant* colour that is not the identity colour, so the largest blob of that hue is the
wrong object — the measured `Fabric054` case, an 83%-red tartan that put a decoy under G-161;
(c) the identity colour lands on a region too small or too dark to read — the measured
`Wood067` at V = 55 rendering near-black, which no `tint` multiply can rescue.

**Check.** Read the hue from the abstract summary's tracks (they are the generator's own
colours, not a guess) and, for each identity-bearing element, name a **real material that is
natively that colour**: anodised aluminium, powder-coated steel, dyed felt, coloured gel,
printed tape, glazed ceramic, painted enamel. Require the identity region to be ≥ some
fraction of the object's silhouette and visible from the stated camera. Then **audit by
measurement, not by name**: any texture or material named in the brief must be checked for its
actual dominant hue and value, because names lie. Finally, check the ground and every context
prop against every tracked hue — the contract requires the ground not to share a hue with any
tracked element, and a decoy of the same hue elsewhere in the frame is trap T24.

---

### T16 — A shape predicate broken by hems, bevels, fraying or irregularity

**Classes:** `shape-predicate`, `geometry-measure`. **Examples:** G-206 `identify_pentagons`,
G-168 `identify_nearest_to_square_rectangle`, G-147 `identify_unique_figure_in_uniform_set`,
G-248 `mark_asymmetrical_shape`, G-221 `outline_innermost_square`, G-167
`select_longest_polygon_side`, G-218 `identify_largest_angle_in_triangle`, O-21
`construction_blueprint`, O-46 `shape_sorter`.

**How the answer changes.** These answers are exact predicates over outlines: *which* polygon
has five sides, *which* rectangle is nearest to square, *which* side is longest, *which* angle
is largest. Natural fabrication adds hems, seam allowances, rounded corners, kerf, glaze
pooling, browned edges and fraying — and any of them can change the ranking. "Nearest to
square" can flip on a 2% edge difference; a bevel adds an apparent sixth side; a fray makes a
boundary ambiguous, and ambiguity alone breaks a predicate that must have a unique answer.
G-248's answer is asymmetry, so handmade irregularity *creates* false positives everywhere.

**Check.** Compute the predicate's **margin** on the actual sample: for G-168, the aspect-ratio
gap between the winner and the runner-up; for G-167, the length gap between the longest and
second-longest side; for G-218, the angle gap. Then require the staging's edge treatment to be
smaller than a fraction (say 1/3) of that margin, expressed in pixels. Where the margin is
thin, the staging must be **die-cut, laser-cut, stamped or machined** — gasket blanks,
packaging panels, cutter-cut pastry with a clean profile, cut glass with foil edges — never
hand-torn, hand-thrown, fried, baked-and-spread, or knitted. Put the "use marks" on the
non-critical surfaces, as the design reference's own fit conditions do ("shape edges are task
data: hems, folds and fraying cannot change the predicate"). For G-248, state that every
object's irregularity is identical except the intended one.

---

### T17 — Deformation and compliant contact

**Classes:** `shape-predicate`, `toppling-cascade`, `transport-placement`, `assembly-stacking`.
**Examples:** O-24, O-22, O-25, O-46, G-24/G-25.

**How the answer changes.** The abstract bodies are rigid. A soft substitute — bread, foam,
fruit, cloth, a filled praline, a rubber gasket under load — flattens at contact, so the
effective height and gap change during the cascade (T9), the outline changes during the clip
(T16), and a "fits exactly within its outline" test (G-24, O-46) is satisfied or not depending
on how hard it is pressed. Compliance also changes contact timing, which matters for the five
families that read the GT video rather than only the endpoints.

**Check.** State rigidity explicitly: "the pieces are rigid and do not bend, squash, chip or
shed during the sequence." If the family has no fracture in the source, ban fracture; the
design reference's own tile rule is the template ("standing tiles must be thick enough to
stand and remain intact if the source contains no fracture"). If a soft object is
unavoidable for domain variety, check that no answer depends on its outline or its contact
geometry — i.e. it is scenery, not a tracked element.

---

### T18 — Symmetry the object does or does not have

**Classes:** `symmetry-transform`, `camera-3d`, `shape-predicate`. **Examples:** O-49
`symmetry_completion`, O-6 `2d_geometric_transformation`, O-85 `2d_object_rotation`, O-44
`rotation_puzzle`, O-9 `shape_scaling`, O-55 `rotation` (camera), G-248.

**How the answer changes.** Two opposite errors. (a) **Too much symmetry:** O-55's answer is a
180° camera azimuth change around an 8-block sculpture; stage the subject as a vase, a bowl, a
ball or a symmetric lamp and the final frame is indistinguishable from the first — the answer
becomes unverifiable and, to a viewer, absent. Same for O-85/O-44: rotating a plain disc by
90° is a no-op. (b) **Too little symmetry:** O-49 mirrors the left half of a pattern into the
right; stage the cells as mugs, tools, leaves or any handed object and the mirrored copies are
*mirror images*, which real objects usually are not — a mug's handle flips sides, a label reads
backwards, and the "symmetric" completion is visibly wrong or the staging quietly un-mirrors
it and breaks the symmetry.

**Check.** For a rotation/pose family: confirm the subject has **no rotational symmetry** about
the motion axis and that at least two named features distinguish every 90° view — say them in
the brief. For a mirror family: use objects that are **genuinely achiral** (plain tiles, dots,
squares, unlabelled discs, stripes) or state that the mirrored instances are physically
mirrored and choose a material with no readable handedness (no text, no logo, no handle, no
directional grain).

---

### T19 — Merging, growth and consumption the natural object cannot do

**Classes:** `merging-growth`, `counting-set`. **Examples:** O-31 `ball_eating` (black ball
grows **1.4×** after each meal), O-29 `ballcolor` (clusters merge and the count label sums),
O-16 (two balls merge into one), O-43 `object_subtraction`.

**How the answer changes.** The answer is a final size, a final count or a final set. A
natural stand-in that collects rather than absorbs — a basket, a vacuum, a tray, a magnet —
does not grow, so the 1.4× chain of sizes is gone and the endpoint size is wrong. A stand-in
that cannot fuse (two marbles cannot merge into one larger marble) forces Omni to either keep
both, which adds an object the object gate will see as "extra", or to vanish one, which is a
different answer. And the eaten object must **stay** gone: the measured A3 failure was an arm
that re-instated an already-collected parcel.

**Check.** Ask whether the staged domain has a *real* fusion or growth mechanism: dough balls
kneaded together, soap bubbles coalescing, ink pools joining, snow accumulating on a rolling
ball, a magnet picking up and visibly enlarging a clump, a solder bead. If none exists, pick a
different domain for that family — do not substitute collection for absorption. State that
consumed objects do not reappear, and that the survivor's size follows the stated ratio.

---

### T20 — Perspective foreshortening reorders a size, length or angle answer

**Classes:** `geometry-measure`, `sorting-order`, `shape-predicate`, `counting-set`.
**Examples:** G-174 `arrange_circles_by_circumference`, O-65 `animal_size_sorting`, G-167,
G-218, G-168, G-222 `mark_tangent_point_of_circles`, G-219 `select_leftmost_shape`.

**How the answer changes.** The abstract is orthographic and flat: image size *is* world size.
Any perspective camera makes nearer objects larger, tilts circles into ellipses, shortens
receding edges and changes measured angles. "Sort by circumference" then sorts by *distance
from camera* as much as by size; "largest angle in the triangle" changes under projection;
"leftmost" changes under a rotated camera. This repo has already measured a related version of
the error — per-family `ortho_scale` of 11.2–11.4 against a `WORLD_SIZE` of 10 introduced a
~12% coordinate error, so **every natural-domain reading must apply the family's own
projection**.

**Check.** If the answer is a *metric* comparison (size, length, angle, area, order along an
axis) or a *coincidence* (tangency, intersection, containment), require the camera to be
**orthographic or effectively so**: "seen from directly above, telephoto, with the working
plane parallel to the sensor". Put all compared objects in one plane at one depth. Then verify
numerically: project the abstract's compared quantities through the brief's camera and confirm
the ranking is unchanged, with the same margin test as T16. If the brief wants a three-quarter
"natural" angle for beauty, the family must be one whose answer is topological (a route, a
count, an event order), not metric.

---

### T21 — Unrequested (or missing) camera motion

**Classes:** `camera-3d`, plus every position-based family. **Examples:** O-55 (camera motion
*is* the answer), and the ~90 families where it must not happen.

**How the answer changes.** Every answer in this benchmark is expressed in **image
coordinates** — where the mover ends, which cells were visited, where a mark sits. A pan,
push-in, handheld wobble or parallax drift moves all of those without moving anything in the
world, and the trajectory gate's 60 px start/end tolerances are consumed by camera motion
before the object has moved at all. Conversely, O-55's answer is a 180° azimuth change at
fixed 23° elevation; a staging that holds the camera still, or that rotates the *object*
instead of the camera, answers a different question (and a rotating turntable is not a camera
orbit — the lighting and background reveal which).

**Check.** Put "the camera is locked off; it does not pan, zoom, shake or drift" in the motion
sentence of every non-O-55 brief, and ban the words that invite it ("documentary handheld",
"drone shot", "cinematic push"). For O-55, state the elevation and both azimuths from the
prompt, state that the **subject and its shadow stay fixed** while the camera moves around it,
and require background parallax to be visible (a static backdrop that rotates with the subject
proves a turntable).

---

### T22 — An occluder that is not opaque; reflections, shadows and caustics

**Classes:** `occlusion-permanence`, `counting-set`, `shape-predicate`. **Examples:** G-21
`multiple_occlusions_vertical`, G-140 `locate_topmost_unobscured_figure`, G-136, O-33
`counting_object`.

**How the answer changes.** G-21's answer is that objects are **temporarily blocked from
view** and return unchanged — object permanence. A frosted screen, a scrim, a glass panel, a
mesh, a grille or a shallow-depth blur leaves the objects partly visible, so nothing is
occluded and the task evaporates. In the other direction, a glossy floor, a mirrored backsplash
or a polished bench **reflects the hidden object**, revealing what must stay hidden — the
design reference's own museum-aisle rule. And a hard cast shadow, a caustic under a glass, or
a specular highlight becomes an extra blob: it adds to a count (O-33), steals a track, or
reads as a second object to the object gate.

**Check.** State the occluder as **fully opaque, matte and untextured on the camera-facing
side**, wider and taller than the union of what it must hide. Sweep the frame for reflective
surfaces: the working surface, any glass, any polished metal, any liquid — each must be matte
or angled away. Require soft, low-contrast lighting so cast shadows do not read as objects,
and state that no object casts a shadow that separates from its base. For a counting family,
require objects to be **non-overlapping and separated** so the count is recoverable, because a
natural pile hides members the abstract laid out flat.

---

### T23 — Context props intrude on the task envelope

**Classes:** `grid-navigation`, `graph-topology`, `assembly-stacking`, `toppling-cascade`,
`transport-placement`. **Examples:** O-39, G-15/G-16/G-18/G-41/G-45/G-47, G-31
`directed_graph_navigation`, G-54, O-34 `dot_to_dot_task`, O-24.

**How the answer changes.** This is the trap the VIPE-style brief *creates*: the whole point of
the new prompts is more props, and a prop in the wrong place is a change to the problem. A
pallet in a warehouse aisle deletes a traversable cell and changes the shortest path. A cable
on a bench creates a graph edge that was not in the adjacency list. A crate leaning between two
dominoes bridges the stopping gap. A decorative line on the cutting mat becomes a candidate
"horizontal line" for G-223. A rack protrusion narrows a maze corridor below the mover's width.

**Check.** Draw three zones in the brief and name them: **task envelope** (every cell, corridor,
path, aperture, contact gap, outline and graph edge the answer touches, plus a clearance
margin), **context band** (3–6 props, with a reason to be there), and **background**. State
explicitly that **no prop, cable, shadow or texture line enters the task envelope**, and that
props may not connect two task objects. For grid and maze families, add "the walkable cells are
exactly those in the source layout; nothing adds or removes a cell" — and use the contract's
`layout: "dark_walls"` rebuild so the walls come from the abstract's own mask at IoU ≥ 0.90,
since a free-hand edit has been measured to simplify a 15×15 maze to IoU 0.72. For connect /
dot-to-dot / graph families, state that only task edges are drawn and that decorative traces,
seams, grout lines and silkscreen must not read as links.

---

### T24 — Duplicate or extra instances of a tracked identity

**Classes:** `counting-set`, `colour-identity`, and every gated family. **Examples:** O-33,
O-38, G-138, O-29, plus every `mover`/`vanisher` element.

**How the answer changes.** The object gate's contract is "nothing extra, nothing missing,
nothing lingering". A second object of a tracked hue — a red fire extinguisher behind a red
puck, a second yellow lamp, a matching pair of props — changes a count answer directly, and
steals the `largest`-of-that-hue binding so the gate follows the wrong body. Generative
staging does this on its own: measured here, Nano Banana drew a **third lens** past a
position-only gate, and Omni "adds extra objects even in a keep-everything polish", which is
why halo enforcement exists.

**Check.** Enumerate, per element, every other thing in the brief that shares its hue family
(within ±12 OpenCV hue units) and delete or recolour them — including the ground, the
background, reflections and the answer mark. For counting families, state the exact count in
the brief and add "no other object of this kind appears anywhere in the frame, including
partially cropped at the edges". Prefer `match: each` over `largest` where the family's rule is
over a set. And keep the ban list live: `bans` should name the domain's own temptations (a
billiards brief invites a second ball; a lab brief invites a second beaker).

---

### T25 — Coloured light shifts every measured hue

**Classes:** `colour-identity`, `colour-mix`, `annotation-mark`, `sorting-order`.
**Examples:** O-16, O-2, O-37, O-52, O-38, G-138, G-54, G-45.

**How the answer changes.** The gates key on hue (±12 units) and Lab distance (≤ 50). A
tungsten interior, a sunset, a neon sign, a coloured gel wash or a strongly coloured bounce
surface moves every object's measured hue — an orange key under warm light reads red, a white
prop reads amber — and for the colour families it contaminates the very quantity being read.
The Exploratorium's coloured-shadows demonstration is the reason additive families need real
emitters *and* the reason their spill must be controlled: the same lamps that make the answer
also recolour everything else in the room.

**Check.** Specify **neutral white lighting (≈ 5000–5600 K), soft, from above or a window**,
for any family with a colour-bearing answer, and ban coloured gels, neon, sunset, candlelight,
sodium street light and strongly coloured walls or floors. For additive families where the
lamps *are* the task, require the receiving surface to be a **matte neutral cyclorama** and
require every identity-bearing object to sit outside the coloured spill. Sanity-check by
naming the expected hue for each tracked element under the specified light, and compare it to
the abstract track hue.

---

### T26 — A text, number or glyph the task depends on

**Classes:** `text-numeral`, `state-machine-signal`. **Examples:** G-160
`circle_largest_numerical_value`, G-247 `identify_chinese_character`, G-29
`chart_extreme_with_data`, G-13 `grid_number_sequence` (numbered cells 1, 2, 3), O-45
`sequence_completion`, O-53 `clock`, O-52 (countdown 9→0), O-5/O-58/O-59/O-60/O-61 symbol
edits, O-56 `raven`.

**How the answer changes.** The contract bans text and digits outright — Nano Banana cannot
place a glyph reliably and Omni degrades it frame to frame. But some families' answers *are*
glyphs: the largest numeral, the one Chinese character, the lowest bar of a labelled chart, the
cell numbered 2. Two failure modes: (a) the staging removes or garbles the glyph and the task
becomes unsolvable while still showing its answer mark; (b) the staging adds *incidental* text
— a label, a keyboard, a price tag, a book spine, signage — which either leaks the answer or
introduces a competing numeral, exactly what the reference guide warns about ("keep answer
metadata out of decorative signage and screen content").

**Check.** First classify: does the answer require reading a symbol? If **yes**, the only safe
stagings are ones where the symbol is a **physical, non-generated object** — engraved tiles,
stamped number plates, pip counts, tally marks, a printed card composited deterministically —
and the brief must say the glyphs are copied from the abstract, not re-typed; if that is not
achievable, mark the variant `feasibility: low` and ship the family abstract-only. If **no**,
ban all text in `bans` and sweep the brief for props that carry writing (books, packaging,
screens, rulers, keyboards, labels, clocks). Where the abstract uses a numeral purely as an
identifier, replace it with a *non-textual* physical mark (a pip count, a coloured band, a
notch) and confirm the family's rule survives the substitution. Note also the measured limit
that motivates this: a clock face is not reliably readable even to a VLM (O-53's legibility
probe read ~0.48–0.61), so "photograph a real clock" does not rescue a symbolic answer.

---

### T27 — Event timing and duration re-based

**Classes:** `ballistic`, `state-machine-signal`, `text-numeral`, `bounce-elastic`.
**Examples:** O-62 ("over the next 3 seconds"), O-53 ("4 hours later"), O-52 (countdown 9→0),
O-15 ("stop after the 5th bounce"), O-75 (damping k, "until stable equilibrium").

**How the answer changes.** These answers are indexed to a clock. The natural clip inherits the
abstract's frame count and fps, so any staging that implies a *different* real duration — a
scale model that reads as slow motion, a plodding vehicle, a viscous liquid, a cascade whose
propagation speed changed with the object's geometry (T9) — makes the stated interval false
even though the endpoint is pasted correctly. A viewer times the clip and gets a different
answer.

**Check.** Take the stated interval and the sample's frame count / fps from the abstract
summary (e.g. 50 frames at 10 fps = 5.0 s) and ask whether the staged scene, played at that
rate, is a plausible depiction of the stated duration. If the scene's implied scale makes the
motion read as slowed or sped-up, remove the scale cues (T8) or change the domain. For counted
events (bounces, dominoes, countdown steps), count them in the abstract and require the same
count in the same order in the motion sentence.

---

### T28 — The annotation mark collides with the scene

**Classes:** `annotation-mark`. **Examples:** the large "circle / outline / mark / highlight"
block — G-161, G-217, G-221, G-223, G-212, G-202, G-136, G-140, G-250, G-160, G-247, G-29,
G-273, G-240.

**How the answer changes.** For these families the *mark* is the entire answer. The pipeline
draws it from the abstract's own changed pixels in a chosen hue and gates it on coverage
(≥ 50% of the abstract mark's pixels) and spill (≤ 3× its area). Three ways a rich natural
brief breaks it: (a) the chosen mark hue is within 12 units of an object hue or the ground, so
the gate cannot separate it and a viewer cannot either; (b) the mark is drawn thin — measured,
h264 4:2:0 chroma subsampling **severs a 6 px ring**, dropping the contour area EvalKit scores
from 4059 to slivers of 340/270, which is why the stroke is stamped at 14 px at 1024 and why
judgement must be on frames extracted from the encoded mp4; (c) the mark's physical story is
incoherent — a "chalk line" on a wet surface, "icing" on a metal bench, a "laser trace" in a
bright room — so Omni either omits it or invents a different mark.

**Check.** Choose the mark hue **after** listing every object hue in all five samples plus the
ground, and require ≥ 12 hue units of separation from each. Give the mark a **physical
identity** the scene supports and name it in `real` (a bead of piped icing, a chalk line on
matte slate, a strip of coloured tape, a grease-pencil ring on a light box, a laser trace in
haze). State in the motion sentence that the mark appears at the end tracing the abstract's
mark, that nothing else moves, and that no other mark of that colour exists. Verify on the
extracted `final_frame.png`, never on an uncompressed probe render.

---

### T29 — The scene answers the question

**Classes:** all. **Examples:** shape predicates (G-206, G-168), route families (O-39, G-18),
sorting (O-65, G-174), region families (G-9, G-136).

**How the answer changes.** Not by moving the answer, but by removing the reasoning. A hedge
maze with a worn dirt path along the solution, a shape sorter whose outlines are already
shaped like their cards, a "nearest to square" set where one object is obviously a square, a
fruit crate where the round ones are *obviously* the round ones — the item still scores, but it
no longer measures what the abstract measured, so the matched-twin claim is again false, this
time in the other direction. The second necessary condition the repo already enforces on
prompts applies to pixels too: a detail that is doing *referential* work, or that shortcuts the
task, is not decoration.

**Check.** After writing the brief, ask: "could someone answer this from the first frame
without doing the reasoning step the abstract required?" Specifically — is the answer object
the only one of its kind, the only clean one, the only lit one, the only centred one? Is the
route worn, paved, lit, arrowed or de-cluttered relative to the alternatives? Does any prop or
sign name or gesture at the answer? Do context props correlate with which objects act (the
design reference's own praline rule: "alternate the location of the decorative stroke without
correlating it with which objects fall")? Every distractor must be as plausible and as
carefully made as the answer.

---

### T30 — The identity the tracker cannot see (verification, not answer)

**Classes:** all (verification layer).

**How the answer changes.** It does not — but the clip cannot be certified, and `UNMEASURABLE`
never passes. The gates key on saturation: black, white and grey objects have no hue, so a
grey mover cannot be gated. Measured here, the gate was once **blind on photographic plates**
because objects carried `hsv: None` and the fallback mask matched 399360/399360 px — the gate
read 7/10 with both positives rejected. A brief full of stainless steel, slate, concrete,
kraft paper and black rubber is a brief full of untrackable objects.

**Check.** Every tracked element (`mover`, `vanisher`, `trail`, `beam`, and any `static` the
family's rule depends on) must be a **saturated colour** in the staged material, distinct from
the ground and from every other tracked element by ≥ 12 hue units. Reserve the neutral
materials for scenery. If a family genuinely demands neutral objects, say so in `risks` and
set `feasibility` accordingly rather than shipping an ungateable variant.

---

### T31 — The evaluator cannot read the natural answer (scoring layer)

**Classes:** all (scoring layer). **Examples:** the 15 raw-pixel families G-193, G-21, O-12,
O-14, O-21, O-23, O-25, O-27, O-29, O-30, O-33, O-34, O-37, O-47, O-62; plus the 77 families
whose live scorer hardcodes a colour value.

**How the answer changes.** Not the answer, the *score*. Measured in the 2026-08-28 EvalKit
audit: **77 of 100** evaluators hardcode a colour value reachable from the live scorer, and
**15 families difference raw pixels against the GT final frame** — a natural restaging changes
every pixel, so those score ≈ 0 however correct the reasoning. Only 7 of the 22 themeable
families are both endpoint-only and pixel-identity-free (G-3, G-29, O-18, O-19, O-38, O-39,
O-55). This is downstream of the construction gate, but it decides whether the item is usable.

**Check.** Before writing a brief, look up the family's evaluator class: does it (a) diff raw
pixels against GT, (b) hardcode a colour, or (c) neither? For (a), the natural item cannot be
scored by the stock evaluator at all — plan the natural-domain detection layer, keep criteria
and weights unchanged, and record the item as requiring it. For (b), the hardcoded hue is a
**hard constraint on the brief**, not a preference: the answer-bearing object must keep that
exact colour, which usually forces the identity-material choice of T15. Never silently remap a
semantic colour; a remapping needs synchronized prompt, ground truth and evaluator.

---

### T32 — Scale errors, both kinds

**Classes:** all.

**How the answer changes.** Two distinct failures with the same name. (a) **Too small to
animate:** the contract is explicit that "a 20 px object becomes a thumbnail Omni ignores";
the natural element must sit where the abstract one sits **at the same size**, and a brief that
turns a 200 px disc into a realistic 15 px screw loses the mover entirely. (b) **Implausible
against its own scene:** a 2 m domino beside an espresso cup, a marble the size of a bowling
ball, textures at the wrong scale — measured here, textures were ~10× oversized in *all*
families, and a scene that looks like a miniature re-bases the implied duration (T27) and the
implied gravity (T8).

**Check.** (a) For every tracked element, state its size in the brief as "exactly the same
size, position and shape as the element it replaces", and confirm the abstract track's
`max_area` is large enough that a real version reads at the delivered resolution — the design
reference's bar is that the first visible differences survive at 960 × 640. (b) Fix a **scale
anchor** per brief (one object with a known real size) and check every other object and every
texture against it, including the ground texture's feature size. Never place two objects whose
real-world sizes contradict their on-screen sizes, since that is what makes a viewer re-read
the whole scene as a miniature.

---

## 3. The one-page check, in the order to apply it

Run this over each family × variant brief, against **all five** samples, before any API spend.

1. **T1 first.** Write the "in this scene, X happens because Y" sentence per sample from the
   staging alone. Compare with the abstract answer. Disagreement ⇒ stop.
2. **Read the prompt for stated constants** — refractive index, gravity, reflectivity, damping,
   densities, counts, durations, bounce numbers, colour names. Each one is a constraint the
   staging must not re-derive (T4, T8, T6, T11, T10, T27).
3. **Classify the answer type**: metric (size/length/angle) ⇒ orthographic camera (T20);
   symbolic ⇒ T26; colour ⇒ T2/T3/T15/T25; route/topology ⇒ T13/T23; event order ⇒ T9/T27;
   annotation ⇒ T28.
4. **Check the mechanism** the brief commits to: restitution and friction (T7), roll vs slide
   and spin (T12), turn radius (T13), contact spacing (T9), buoyancy (T10), rigidity (T17),
   fusion/growth (T19).
5. **Check the terminal state is physically reachable and supported** for every mover at its
   pasted endpoint (T14). Look for interpenetration and for objects at rest on nothing.
6. **Sweep the frame**: props out of the task envelope (T23); no duplicate tracked hues (T24);
   opaque occluders, no mirrors, no separating shadows (T22); neutral light (T25); saturated
   trackable identities (T30); no incidental text (T26); scale anchor consistent (T32).
7. **Check the mark** hue separation, physical identity and 14 px stroke (T28).
8. **Check the task is still hard** (T29): can the first frame be answered without reasoning?
9. **Check the evaluator can read it** (T31), and record which of the three cases the family is.
10. **Write it down.** `answer_preserved_by` gets the T1 sentence; `risks` gets every trap
    number that came close; `feasibility` drops to `medium`/`low` when a check passed only
    marginally. A brief with an empty `risks` list on a physics family has not been checked.

---

## 4. Sources

Physics and measurement references consulted 2026-09-17. Scene proposals and checks above are
our design inferences, not claims made by these sources.

- Domino toppling: [Wikipedia — Domino toppling](https://en.wikipedia.org/wiki/Domino_toppling) ·
  [Scaling law for the propagation speed of domino toppling, AIP Advances](https://pubs.aip.org/aip/adv/article/10/9/095124/990986/Scaling-law-for-the-propagation-speed-of-domino) ·
  [How many dominoes will topple a cathedral tower? — Physics World](https://physicsworld.com/a/how-many-dominoes-will-topple-a-cathedral-tower/) ·
  [Domino Magnification (arXiv:1301.0615)](https://arxiv.org/pdf/1301.0615) ·
  [The physics of toppling dominoes](https://zmatt.net/domino-physics/) ·
  [H5 domino specifications](https://www.hevesh5.com/h5dominocreations)
- Restitution: [Dr Dave — Pool physics property constants](https://drdavepoolinfo.com/faq/physics/physical-properties/) ·
  [Coefficient of restitution — Wikipedia](https://en.wikipedia.org/wiki/Coefficient_of_restitution) ·
  [Mathavan et al., billiard ball dynamics under cushion impacts](https://www.researchgate.net/profile/Senthan-Mathavan/publication/245388279_A_theoretical_analysis_of_billiard_ball_dynamics_under_cushion_impacts/links/0deec52fbcc84ca039000000/A-theoretical-analysis-of-billiard-ball-dynamics-under-cushion-impacts.pdf)
- Refraction: [Snell's law — Wikipedia](https://en.wikipedia.org/wiki/Snell%27s_law) ·
  [Refraction — The Physics Hypertextbook](https://physics.info/refraction/) ·
  [Refractive index and critical angle — US Faceters Guild](https://usfacetersguild.org/refractive-index-and-critical-angle/)
- Reflection: [Specular vs diffuse reflection — The Physics Classroom](https://www.physicsclassroom.com/class/refln/lesson-1/specular-vs-diffuse-reflection) ·
  [Specular reflection — RP Photonics](https://www.rp-photonics.com/specular_reflection.html)
- Rolling vs sliding: [Rolling motion — OpenStax University Physics Vol. 1 §11.1](https://pressbooks.online.ucf.edu/osuniversityphysics/chapter/11-1-rolling-motion/) ·
  [Rolling resistance contribution to drag, Physics of Fluids](https://pubs.aip.org/aip/pof/article/36/10/103340/3315992/Contribution-of-rolling-resistance-to-the-drag)
- Turning geometry: [Turning radius — Wikipedia](https://en.wikipedia.org/wiki/Turning_radius) ·
  [Ackermann system — Britannica](https://www.britannica.com/technology/Ackermann-system)
- Buoyancy: [Archimedes' principle and buoyancy — OpenStax §14.4](https://courses.lumenlearning.com/suny-osuniversityphysics/chapter/14-4-archimedes-principle-and-buoyancy/) ·
  [Density and Archimedes' principle — JoVE](https://www.jove.com/science-education/v/12737/density-and-archimedes-principle)
- Colour mixing: [Sochorová & Jamriška, Practical pigment mixing for digital painting (SIGGRAPH Asia 2021)](https://dcgi.fel.cvut.cz/wp-content/wpallimport-dist/publications/pdf/publications-2021-sochorova-tog-pigments-paper.pdf) ·
  [Colour mixing with light — Colorado State](https://www.bmb.colostate.edu/wp-content/uploads/sites/6/2021/07/color-mixing.pdf) ·
  [Exploratorium — Colored Shadows](https://www.exploratorium.edu/snacks/colored-shadows) ·
  [Exploratorium — Laser Jello](https://www.exploratorium.edu/snacks/laser-jello)
- Design reference (local, 2026-09-17): `http://127.0.0.1:8766/index.html` and its
  [design brief](http://127.0.0.1:8766/design-brief.md) — object character and construction
  detail only, not a photographic-realism or scene-copying reference.

In-repo measurements cited: `docs/natural-domain-variants-contract.md` (gate tolerances),
`docs/natural-domain-quality-gate.md`, `docs/blender-natural-2500-reference-guide.md`
("Decision rules"), `docs/eval-metrics.md`, the EvalKit/bench audit as summarised in
`CLAUDE.md`, and the O-17 colour-convention measurement. The O-2 numbers in T2, the O-18
refraction angles in T4, the O-62 trajectory numbers in T8, the restitution decay in T7 and
the buoyancy fractions in T10 were computed in this session from
`outputs/analysis/bench500_abstract_summary.json` and the cited references.
