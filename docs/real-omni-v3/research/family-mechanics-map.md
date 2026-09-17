# VBVR bench: the 100-family mechanic map

**Date:** 2026-09-17 · **Scope:** all 100 bench families / 500 samples (50 In-Domain, 50 Out-of-Domain) · **Status:** index, nothing rendered.

This is the key every `real-omni-v3` planning agent binds to. One row per family: what the task is, which **mechanic class** it belongs to, whether its colours are **FIXED or VARYING** across the five samples (which decides hue-keyed vs hue-agnostic binding), how much of the scene actually moves, and how hard the family is to re-stage naturally.

## Where the numbers come from

| Column | Source | Kind |
|---|---|---|
| task invariant, invariant motion | `outputs/blender-natural-2500-20260917/planning/family-inventory.md` | source-grounded, read off all 500 sample clips |
| tracks / moving / late-born / seconds / fps / size / hues | `outputs/analysis/bench500_abstract_summary.json`, aggregated per family over its 5 samples | measured |
| mechanic class, difficulty, staging note | this document | **judgement**, derived from the two rows above |
| cross-check on theme tiering | `docs/family-classification.md` | historical, training-corpus classification - *not* the bench family list |

Design reference for the level of object character the plans must reach: the local gallery at `http://127.0.0.1:8766/index.html` (16 Blender studies, D1-D4 / C1-C4 / P1-P4 over O-24 and R1-R4 over O-32) and its `design-brief.md`. It is a **design** reference - construction detail, material behaviour, coherent setting - not a list of scenes to copy and not a photographic-realism claim.

Four caveats that bound every column below:

- n_tracks / n_moving / n_late_born come from a hue-blob tracker over the abstract clips: monochrome content (black outlines, white ground) is invisible to it, so 0 tracks means 'no saturated colour', not 'empty scene' (O-53, O-56).
- A mark that fades in is counted as a late-born track, not as motion; families with n_moving 0 and many late-born tracks are static scenes whose ANSWER appears. A mark that GROWS (an expanding ring) does register as a moving track, which is why 26 families measure as static while 28 belong to the two static classes - the difference is ring animation, not scene motion.
- Colour binding is measured on hue sets present per sample, not on semantic roles. FIXED means every sample draws from the same hue set, so a hue-keyed bind is safe; VARYING means the bind must be hue-agnostic (role/motion/geometry).
- Difficulty is a natural-staging flag, not a prediction about benchmark score. abstract-only-risk means re-staging plausibly destroys or trivialises the task, so those families are candidate abstract negative controls.

## Mechanic classes

17 classes over 100 families. The class answers one question for a planner: *what does the video have to show?* Two classes (`annotation-marking`, `geometry-drawing`) cover 28 families in which **nothing moves at all** and the answer is a drawn mark - the single largest staging problem in the bench, and the one the previous Omni pass handled worst.

| Class | n | OOD | Definition | Staging signature |
|---|---|---|---|---|
| `toppling-cascade` | 2 | 0 | A physical chain reaction propagates through a line of standing pieces; which pieces end fallen and which end standing is the answer. | Row/branch of identical standing objects on a level surface, contact-driven timing, a visible gap that stops the chain. |
| `physical-trajectory` | 3 | 1 | A single free body moves under physics (bounce, roll, fall) along a determined path and comes to rest. | One hero actor + a bounded arena (rails, rails-and-pockets, a track, a ground plane); the path and the rest point are both graded. |
| `occlusion-reveal` | 1 | 0 | An occluder passes in front of a static row and leaves; hidden objects must return unchanged (object permanence). | A moving screen/shutter/curtain plus a frozen row behind it. |
| `merge-combine` | 4 | 1 | Two or more bodies come together and combine into one whose property (colour, count, size) is the answer. | Convergent motion ending in contact, plus a readable combined-state cue (mixed colour, printed total, new size). |
| `optics` | 2 | 0 | A light ray meets an interface and continues at a rule-determined angle; the outgoing ray is the answer. | A visible beam (haze, dust, water tank), a transparent block or mirror, a dark surround so the ray reads. |
| `liquid-level` | 2 | 1 | Liquid redistributes or a body settles in liquid; the final level or depth is the answer. | Transparent vessels seen side-on, a coloured liquid with a crisp meniscus, a fixed camera so levels are comparable. |
| `route-planning` | 9 | 2 | An agent (or an ordered trail) advances cell by cell / node by node through a discrete grid, maze or graph under adjacency constraints. | A discretised environment whose cells stay countable, a start and a goal that read as such, and a route that is legible as an ordered path. |
| `pick-and-place` | 11 | 4 | One or more objects translate (sometimes rotating) onto designated targets: markers, outlines, slots, studs. | Distinct movers, stationary targets that read as targets before they are filled, straight-line motion, nothing else disturbed. |
| `sorting-rearranging` | 6 | 3 | Several objects are rearranged into a globally ordered or target arrangement (sorted row, stack, solved board). | A set of same-family objects differing in one graded property, a defined final layout line/row, crossing paths tolerated. |
| `rotation-alignment` | 4 | 2 | An object, a tile set or the camera rotates to a target orientation; nothing translates. | A rotatable hero object with visible orientation cues (asymmetry, grain, a pivot), or a camera orbit around a fixed subject. |
| `device-state` | 4 | 1 | A real device changes discrete state (lamp on/off, signal colour, hand angle, slider/toggle) according to a rule. | A recognisable device whose state is legible from a distance; state semantics (red vs green) are untouchable. |
| `chart-diagram-reading` | 2 | 0 | A rendered document (chart, floorplan) must be read and the answer element outlined. | The document must remain a readable document in the natural scene - printed, projected or on a screen - with numbers intact. |
| `sequence-pattern` | 8 | 4 | A pattern over a row or matrix determines a missing item, which is either drawn into an empty slot or circled among candidates. | Slotted layout (row + empty slot, or matrix + candidate row). Intrinsically diagrammatic: the T3 negative-control cohort. |
| `appearance-transform` | 7 | 3 | An example pair defines a transform (colour, scale, style, shift); the same transform is applied to a query item in place. | Example row + arrow + query row. The analogy layout itself carries the task, so natural staging risks erasing it. |
| `set-edit` | 7 | 6 | Members of a row or scatter are removed, inserted or replaced; survivors either hold position or reflow. | A fixed layout of countable items where appearance/disappearance needs a physical cover story (an item lifted away, a slot filled). |
| `annotation-marking` | 17 | 12 | Nothing moves; a drawn mark (ring, outline, box) appears on the object that satisfies a predicate. | A static arrangement whose discriminating property (shape, colour multiplicity, size order, orientation, occlusion depth) survives natural materials, plus a mark that stays visible through h264. |
| `geometry-drawing` | 11 | 10 | Nothing moves; a geometric construction (point, line, region, curve) is drawn as the answer. | Metric fidelity is the whole game: angles, lengths, intersections and tangencies must survive re-staging, and the drawn element must be crisp. |

Families per class:

- **toppling-cascade** (2) — `O-23`, `O-24`
- **physical-trajectory** (3) — `O-15`, `O-32`, `O-62`
- **occlusion-reveal** (1) — `G-21`
- **merge-combine** (4) — `O-16`, `O-29`, `O-31`, `O-2`
- **optics** (2) — `O-18`, `O-19`
- **liquid-level** (2) — `O-75`, `G-273`
- **route-planning** (9) — `G-13`, `G-15`, `G-16`, `G-18`, `G-31`, `G-41`, `G-45`, `G-47`, `O-39`
- **pick-and-place** (11) — `G-5`, `G-8`, `G-25`, `G-194`, `O-21`, `O-25`, `O-36`, `G-24`, `O-27`, `O-46`, `O-64`
- **sorting-rearranging** (6) — `G-3`, `O-30`, `O-47`, `G-174`, `O-22`, `O-65`
- **rotation-alignment** (4) — `O-44`, `O-55`, `O-6`, `O-85`
- **device-state** (4) — `O-37`, `O-52`, `O-53`, `O-54`
- **chart-diagram-reading** (2) — `G-29`, `G-43`
- **sequence-pattern** (8) — `G-51`, `G-131`, `G-134`, `O-45`, `G-135`, `G-193`, `O-49`, `O-56`
- **appearance-transform** (7) — `O-10`, `O-12`, `O-13`, `O-14`, `G-240`, `O-9`, `O-11`
- **set-edit** (7) — `O-38`, `O-5`, `O-43`, `O-58`, `O-59`, `O-60`, `O-61`
- **annotation-marking** (17) — `G-9`, `G-39`, `G-138`, `G-158`, `O-33`, `G-140`, `G-147`, `G-160`, `G-161`, `G-168`, `G-206`, `G-212`, `G-219`, `G-221`, `G-223`, `G-247`, `G-248`
- **geometry-drawing** (11) — `O-34`, `G-54`, `G-136`, `G-167`, `G-169`, `G-189`, `G-202`, `G-217`, `G-218`, `G-222`, `G-250`

## Read through the OOD lens

The programme endpoint is the **Out-of-Domain mean over 50 families**, so the OOD column of the class table is the one that decides where planning effort pays. It says something uncomfortable:

- **22 of the 50 OOD families are `annotation-marking` or `geometry-drawing`** - static scenes whose answer is a drawn mark. Half the endpoint is a mark-survival problem, not a dynamics problem.
- **10 of the 50 OOD families are `easy`**: `G-161`, `G-174`, `G-219`, `G-24`, `O-22`, `O-27`, `O-46`, `O-62`, `O-64`, `O-65`. These are where recognisable objects and a real setting can be designed with no fight against the task.
- **7 of the 50 OOD families are `abstract-only-risk`**: `G-135`, `G-193`, `G-247`, `O-11`, `O-49`, `O-56`, `O-9` - the OOD half of the sequence/analogy block.
- The physics classes that the design gallery covers best - `toppling-cascade`, `optics`, `occlusion-reveal`, `chart-diagram-reading` - are **0 OOD families each**. Their value is domain variety and physical answer types, not endpoint movement. Say so when reporting them.

## Difficulty flags

| Flag | n | Meaning |
|---|---|---|
| `easy` | 24 | A real scene with recognisable objects exists and the required motion is physical or a plain translation; the answer reads off object state or position. |
| `medium` | 36 | A real analogue exists but the answer is an added mark, or the layout (grid, row, document) constrains the staging hard. |
| `hard` | 24 | The answer is a precise geometric construction or a fine mark, or objects must appear/vanish without a physical cause. Metric fidelity or mark survival is the binding constraint. |
| `abstract-only-risk` | 16 | The content **is** the abstraction (analogy rows, Raven matrices, candidate rows, glyph identity, node-link graphs). Natural re-staging plausibly destroys or trivialises the task - these are the candidate abstract negative controls. |

## Colour binding

**10 FIXED / 90 VARYING.** FIXED = every one of the family's five samples draws from the same hue set, so a variant may key on hue. VARYING = the hue set moves between samples, so the variant registry must bind by **role, motion or geometry**, never by hue.

- **FIXED (10):** `G-13` (0,20,30,60), `G-15` (0,24,90,108), `G-16` (2,20,60,120), `G-31` (0,60,120), `G-41` (2,30,61), `O-31` (0), `O-52` (0,60), `O-53` (monochrome), `G-217` (178), `O-56` (monochrome)

Even inside a VARYING family, the hues listed in `hues_in_all_samples` in the JSON are present in all five samples - typically hue 0, the red answer mark. Those are safe to key on; the rest are not.

## Master index

| Family | Split | Task | Mechanic class | Colour | Moving (min-max) | Motion profile | Difficulty |
|---|---|---|---|---|---|---|---|
| `G-3` | ID | stable sort | `sorting-rearranging` | VARYING | 5-10 | many actors move | easy |
| `G-5` | ID | multi object placement | `pick-and-place` | VARYING | 2-3 | few actors move | easy |
| `G-8` | ID | track object movement | `pick-and-place` | VARYING | 2-2 | few actors move | easy |
| `G-9` | ID | identify objects in region | `annotation-marking` | VARYING | 0-1 | static-scene + appearing answer | medium |
| `G-13` | ID | grid number sequence | `route-planning` | FIXED | 4-5 | many actors move | medium |
| `G-15` | ID | grid avoid obstacles | `route-planning` | FIXED | 1-1 | few actors move | medium |
| `G-16` | ID | grid go through block | `route-planning` | FIXED | 1-2 | few actors move | medium |
| `G-18` | ID | grid shortest path | `route-planning` | VARYING | 1-3 | few actors move | medium |
| `G-21` | ID | multiple occlusions vertical | `occlusion-reveal` | VARYING | 5-8 | many actors move | easy |
| `G-25` | ID | seperate object spinning | `pick-and-place` | VARYING | 2-5 | few actors move | medium |
| `G-29` | ID | chart extreme with data | `chart-diagram-reading` | VARYING | 0-0 | static-scene + appearing answer | medium |
| `G-31` | ID | directed graph navigation | `route-planning` | FIXED | 1-1 | few actors move | abstract-only-risk |
| `G-39` | ID | attention shift different | `annotation-marking` | VARYING | 1-2 | few actors move | medium |
| `G-41` | ID | grid highest cost | `route-planning` | FIXED | 0-0 | static-scene + appearing answer | hard |
| `G-43` | ID | understand scene structure | `chart-diagram-reading` | VARYING | 14-28 | many actors move | medium |
| `G-45` | ID | key door matching | `route-planning` | VARYING | 1-2 | few actors move | medium |
| `G-51` | ID | predict next color | `sequence-pattern` | VARYING | 0-1 | static-scene + appearing answer | abstract-only-risk |
| `G-131` | ID | select next figure increasing size sequence | `sequence-pattern` | VARYING | 0-2 | few actors move | abstract-only-risk |
| `G-134` | ID | select next figure large small alternating sequence | `sequence-pattern` | VARYING | 0-0 | static-scene + appearing answer | abstract-only-risk |
| `G-138` | ID | spot unique non repeated color | `annotation-marking` | VARYING | 0-0 | static-scene + appearing answer | medium |
| `G-158` | ID | identify all hollow points | `annotation-marking` | VARYING | 0-0 | static-scene + appearing answer | hard |
| `G-194` | ID | construct concentric ring | `pick-and-place` | VARYING | 1-2 | few actors move | hard |
| `O-10` | ID | shape outline fill | `appearance-transform` | VARYING | 0-1 | few actors move | abstract-only-risk |
| `O-12` | ID | shape color then scale | `appearance-transform` | VARYING | 0-7 | few actors move | abstract-only-risk |
| `O-13` | ID | shape outline then move | `appearance-transform` | VARYING | 1-27 | few actors move | abstract-only-risk |
| `O-14` | ID | shape scale then outline | `appearance-transform` | VARYING | 0-8 | few actors move | abstract-only-risk |
| `O-15` | ID | ball bounces given time | `physical-trajectory` | VARYING | 1-1 | few actors move | easy |
| `O-16` | ID | color addition | `merge-combine` | VARYING | 2-8 | many actors move | medium |
| `O-18` | ID | glass refraction | `optics` | VARYING | 1-2 | few actors move | hard |
| `O-19` | ID | mirror reflection | `optics` | VARYING | 1-2 | few actors move | hard |
| `O-21` | ID | construction blueprint | `pick-and-place` | VARYING | 8-23 | many actors move | medium |
| `O-23` | ID | domino chain branch path prediction | `toppling-cascade` | VARYING | 0-4 | few actors move | easy |
| `O-24` | ID | domino chain gap analysis | `toppling-cascade` | VARYING | 23-33 | many actors move | easy |
| `O-25` | ID | LEGO construction assembly | `pick-and-place` | VARYING | 2-20 | many actors move | easy |
| `O-29` | ID | ballcolor | `merge-combine` | VARYING | 4-9 | many actors move | medium |
| `O-30` | ID | bookshelf | `sorting-rearranging` | VARYING | 6-12 | many actors move | easy |
| `O-31` | ID | ball eating | `merge-combine` | FIXED | 1-2 | few actors move | medium |
| `O-32` | ID | rolling ball | `physical-trajectory` | VARYING | 8-12 | many actors move | easy |
| `O-33` | ID | counting object | `annotation-marking` | VARYING | 0-3 | few actors move | medium |
| `O-34` | ID | dot to dot task | `geometry-drawing` | VARYING | 0-5 | few actors move | medium |
| `O-36` | ID | grid shift | `pick-and-place` | VARYING | 0-52 | many actors move | medium |
| `O-37` | ID | light sequence | `device-state` | VARYING | 1-4 | few actors move | easy |
| `O-38` | ID | majority color | `set-edit` | VARYING | 4-13 | many actors move | hard |
| `O-44` | ID | rotation puzzle | `rotation-alignment` | VARYING | 5-8 | many actors move | medium |
| `O-45` | ID | sequence completion | `sequence-pattern` | VARYING | 0-8 | static-scene + appearing answer | abstract-only-risk |
| `O-47` | ID | sliding puzzle | `sorting-rearranging` | VARYING | 5-13 | many actors move | medium |
| `O-52` | ID | traffic light | `device-state` | FIXED | 0-0 | static-scene + appearing answer | easy |
| `O-53` | ID | clock | `device-state` | FIXED | 0-0 | static scene | easy |
| `O-55` | ID | rotation | `rotation-alignment` | VARYING | 208-389 | many actors move | easy |
| `O-75` | ID | communicating vessels | `liquid-level` | VARYING | 0-1 | few actors move | medium |
| `G-24` | OOD | separate objects no spin | `pick-and-place` | VARYING | 2-3 | few actors move | easy |
| `G-47` | OOD | multiple keys for one door | `route-planning` | VARYING | 1-1 | few actors move | medium |
| `G-54` | OOD | connecting color | `geometry-drawing` | VARYING | 2-4 | few actors move | hard |
| `G-135` | OOD | select next figure small large alternating sequence | `sequence-pattern` | VARYING | 0-1 | few actors move | abstract-only-risk |
| `G-136` | OOD | locate point in overlapping area | `geometry-drawing` | VARYING | 0-3 | few actors move | hard |
| `G-140` | OOD | locate topmost unobscured figure | `annotation-marking` | VARYING | 1-1 | few actors move | medium |
| `G-147` | OOD | identify unique figure in uniform set | `annotation-marking` | VARYING | 2-4 | few actors move | medium |
| `G-160` | OOD | circle largest numerical value | `annotation-marking` | VARYING | 0-0 | static-scene + appearing answer | medium |
| `G-161` | OOD | mark second largest shape | `annotation-marking` | VARYING | 0-0 | static-scene + appearing answer | easy |
| `G-167` | OOD | select longest polygon side | `geometry-drawing` | VARYING | 0-0 | static-scene + appearing answer | hard |
| `G-168` | OOD | identify nearest to square rectangle | `annotation-marking` | VARYING | 2-5 | few actors move | medium |
| `G-169` | OOD | locate intersection of segments | `geometry-drawing` | VARYING | 0-1 | few actors move | hard |
| `G-174` | OOD | arrange circles by circumference | `sorting-rearranging` | VARYING | 5-7 | many actors move | easy |
| `G-189` | OOD | draw midpoint perpendicular line | `geometry-drawing` | VARYING | 0-0 | static-scene + appearing answer | hard |
| `G-193` | OOD | draw next sized shape | `sequence-pattern` | VARYING | 0-0 | static-scene + appearing answer | abstract-only-risk |
| `G-202` | OOD | mark wave peaks | `geometry-drawing` | VARYING | 1-2 | few actors move | hard |
| `G-206` | OOD | identify pentagons | `annotation-marking` | VARYING | 3-73 | few actors move | medium |
| `G-212` | OOD | find incorrect arrow direction | `annotation-marking` | VARYING | 1-5 | few actors move | medium |
| `G-217` | OOD | circle central dot | `geometry-drawing` | FIXED | 0-0 | static-scene + appearing answer | hard |
| `G-218` | OOD | identify largest angle in triangle | `geometry-drawing` | VARYING | 0-1 | static-scene + appearing answer | hard |
| `G-219` | OOD | select leftmost shape | `annotation-marking` | VARYING | 3-5 | few actors move | easy |
| `G-221` | OOD | outline innermost square | `annotation-marking` | VARYING | 0-0 | static-scene + appearing answer | hard |
| `G-222` | OOD | mark tangent point of circles | `geometry-drawing` | VARYING | 0-0 | static-scene + appearing answer | hard |
| `G-223` | OOD | highlight horizontal lines | `annotation-marking` | VARYING | 0-0 | static scene | medium |
| `G-240` | OOD | add borders to unbordered shapes | `appearance-transform` | VARYING | 0-11 | static-scene + appearing answer | hard |
| `G-247` | OOD | identify chinese character | `annotation-marking` | VARYING | 1-1 | few actors move | abstract-only-risk |
| `G-248` | OOD | mark asymmetrical shape | `annotation-marking` | VARYING | 4-7 | many actors move | medium |
| `G-250` | OOD | color triple intersection red | `geometry-drawing` | VARYING | 0-1 | few actors move | hard |
| `G-273` | OOD | high density liquid | `liquid-level` | VARYING | 2-2 | few actors move | medium |
| `O-2` | OOD | pigment color mixing subtractive | `merge-combine` | VARYING | 1-1 | few actors move | medium |
| `O-5` | OOD | symbol deletion | `set-edit` | VARYING | 4-7 | many actors move | hard |
| `O-6` | OOD | 2d geometric transformation | `rotation-alignment` | VARYING | 1-3 | few actors move | medium |
| `O-9` | OOD | shape scaling | `appearance-transform` | VARYING | 0-0 | static-scene + appearing answer | abstract-only-risk |
| `O-11` | OOD | shape color then move | `appearance-transform` | VARYING | 1-5 | few actors move | abstract-only-risk |
| `O-22` | OOD | construction stack | `sorting-rearranging` | VARYING | 6-18 | many actors move | easy |
| `O-27` | OOD | move 2 object to 2 target | `pick-and-place` | VARYING | 14-21 | many actors move | easy |
| `O-39` | OOD | maze | `route-planning` | VARYING | 0-0 | static-scene + appearing answer | medium |
| `O-43` | OOD | object subtraction | `set-edit` | VARYING | 0-3 | few actors move | hard |
| `O-46` | OOD | shape sorter | `pick-and-place` | VARYING | 14-20 | many actors move | easy |
| `O-49` | OOD | symmetry completion | `sequence-pattern` | VARYING | 39-105 | many actors move | abstract-only-risk |
| `O-54` | OOD | control panel | `device-state` | VARYING | 0-1 | static-scene + appearing answer | medium |
| `O-56` | OOD | raven | `sequence-pattern` | FIXED | 0-0 | static scene | abstract-only-risk |
| `O-58` | OOD | symbol delete | `set-edit` | VARYING | 1-10 | few actors move | hard |
| `O-59` | OOD | symbol insert | `set-edit` | VARYING | 6-10 | many actors move | hard |
| `O-60` | OOD | symbol substitute | `set-edit` | VARYING | 4-12 | many actors move | hard |
| `O-61` | OOD | symbol edit | `set-edit` | VARYING | 6-8 | many actors move | hard |
| `O-62` | OOD | gravity physics | `physical-trajectory` | VARYING | 1-1 | few actors move | easy |
| `O-64` | OOD | animal matching | `pick-and-place` | VARYING | 50-87 | many actors move | easy |
| `O-65` | OOD | animal size sorting | `sorting-rearranging` | VARYING | 2-54 | many actors move | easy |
| `O-85` | OOD | 2d object rotation | `rotation-alignment` | VARYING | 0-0 | static-scene + appearing answer | medium |

## Full table, by mechanic class

Each entry: the one-line task invariant (what must stay true), the measured invariant motion (what the abstract clip actually does), and the staging note (what a natural plan must preserve).

### `toppling-cascade` — 2 families (0 OOD)

*A physical chain reaction propagates through a line of standing pieces; which pieces end fallen and which end standing is the answer.* **Staging signature:** Row/branch of identical standing objects on a level surface, contact-driven timing, a visible gap that stops the chain.

**`O-23` — domino chain branch path prediction** · ID · **easy** · colours **VARYING** (J=0.472) · moving 0-4 of 10-18 tracks · late-born 0-3 · 3.6-3.87s · 1024x1024

- *Invariant:* Predict how a toppling chain started at START propagates down a trunk and splits into two branches, and which pieces beyond a gap stay standing.
- *Measured motion:* START turns about its centre and darkens, then each trunk piece in order; at the junction both branches propagate in parallel, and pieces beyond a gap never turn and keep their bright colour.
- *Natural staging must preserve:* Branching chain of standing pieces; trunk topples, both branches propagate, pieces past the gap must stay visibly upright to the last frame.

**`O-24` — domino chain gap analysis** · ID · **easy** · colours **VARYING** (J=0.56) · moving 23-33 of 59-81 tracks · late-born 46-65 · 6.6-8.93s · 2400x1200

- *Invariant:* From the spacing of a row of numbered standing dominoes, predict which domino falls last before a gap too wide to bridge stops the chain.
- *Measured motion:* The arrow and badge vanish, domino 1 tips right and each falling domino knocks the next and turns red until the gap; then a distance line, the TOO FAR bracket and the green ellipse appear and the caption names the stop domino.
- *Natural staging must preserve:* Single row, uneven spacing; the last faller and the first survivor are the answer, so standing-vs-fallen must read at a glance in the final frame.

### `physical-trajectory` — 3 families (1 OOD)

*A single free body moves under physics (bounce, roll, fall) along a determined path and comes to rest.* **Staging signature:** One hero actor + a bounded arena (rails, rails-and-pockets, a track, a ground plane); the path and the rest point are both graded.

**`O-15` — ball bounces given time** · ID · **easy** · colours **VARYING** (J=0.188) · moving 1-1 of 3-4 tracks · late-born 2-3 · 5.0s · 1024x1024

- *Invariant:* Predict where a ball launched along the velocity arrow travels inside a rectangular box, reflecting off the walls, and stop it after the stated number of bounces.
- *Measured motion:* The ball moves at constant speed in straight lines, reflects off the walls with equal angles, leaves a growing orange trail and stops at the 2nd, 3rd or 5th bounce.
- *Natural staging must preserve:* Cue-ball style launch inside a rail-bounded table; every rail reflection and the stop-after-N-bounces rest point must land where the abstract path lands.

**`O-32` — rolling ball** · ID · **easy** · colours **VARYING** (J=0.657) · moving 8-12 of 14-23 tracks · late-born 3-8 · 5.0s · 1024x1024

- *Invariant:* Roll the red ball along the continuous curved chain of blue platforms from its start end to rest on the final platform.
- *Measured motion:* Only the red ball moves, following the dashed curve smoothly from its first dash to its last dash, then rests there for the remaining frames.
- *Natural staging must preserve:* One body follows a fixed curved route over a chain of supports and comes to rest on the final one (gallery R1-R4 is exactly this family).

**`O-62` — gravity physics** · OOD · **easy** · colours **VARYING** (J=0.686) · moving 1-1 of 5-7 tracks · late-born 0-2 · 3.0s · 1200x1600

- *Invariant:* Given start height, initial vertical velocity and g, simulate the ball's vertical motion for 3 s and show where it ends up.
- *Measured motion:* The ball rises briefly if launched upward, then falls with constant acceleration and vanishes into the ground strip on reaching it.
- *Natural staging must preserve:* Vertical launch/fall under gravity for a fixed 3 s; the end height (or ground contact) is the answer, so the ground plane must be unambiguous.

### `occlusion-reveal` — 1 families (0 OOD)

*An occluder passes in front of a static row and leaves; hidden objects must return unchanged (object permanence).* **Staging signature:** A moving screen/shutter/curtain plus a frozen row behind it.

**`G-21` — multiple occlusions vertical** · ID · **easy** · colours **VARYING** (J=0.243) · moving 5-8 of 6-8 tracks · late-born 3-4 · 4.0s · 1024x1024

- *Invariant:* Slide the grey rectangular occluder straight down across the row of objects and out of frame, with every object reappearing unchanged in place, shape and colour.
- *Measured motion:* The occluder starts above the row, translates straight down at steady speed, covers the objects mid-clip and exits the bottom edge, while the objects never change.
- *Natural staging must preserve:* A rigid occluder sweeps down across a row and exits; every hidden object must reappear identical in place, shape and colour (object permanence).

### `merge-combine` — 4 families (1 OOD)

*Two or more bodies come together and combine into one whose property (colour, count, size) is the answer.* **Staging signature:** Convergent motion ending in contact, plus a readable combined-state cue (mixed colour, printed total, new size).

**`O-16` — color addition** · ID · **medium** · colours **VARYING** (J=0.02) · moving 2-8 of 2-10 tracks · late-born 1-8 · 3.5s · 1024x1024

- *Invariant:* Move two coloured discs toward each other at equal speed until they merge at the midpoint, showing the additive colour mix in their overlap and in the merged disc.
- *Measured motion:* Both discs travel in a straight line toward their midpoint at equal speed; the overlap appears in the additive colour and grows until they coincide as one mixed disc that holds.
- *Natural staging must preserve:* Two emitters converge and overlap; the overlap and the merged body must show the ADDITIVE mix - stage as light, never pigment.

**`O-29` — ballcolor** · ID · **medium** · colours **VARYING** (J=0.33) · moving 4-9 of 12-21 tracks · late-born 4-8 · 3.2-7.8s · 1024x1024

- *Invariant:* Move the red ball cluster A to absorb each coloured cluster whose count does not exceed A's, until one red cluster holds TOTAL balls with its label showing that sum.
- *Measured motion:* Cluster A glides in straight legs to one target cluster at a time; on contact the target and its label vanish and A regrows as a larger red grid with its label count increased, until only A remains.
- *Natural staging must preserve:* A host cluster absorbs each cluster it can dominate; the surviving cluster carries a numeric total, so a legible count readout must exist in the natural scene.

**`O-31` — ball eating** · ID · **medium** · colours **FIXED** (J=1.0) · moving 1-2 of 3-6 tracks · late-born 0-0 · 8.9-9.8s · 1024x1024

- *Invariant:* Move the black ball to eat every red ball greedily, each time taking the largest red ball no bigger than itself, growing 1.4x after each meal.
- *Measured motion:* The black disc glides in straight legs to one red disc at a time in largest-edible-first order; on contact the red disc vanishes and the black disc steps up in size, until no red disc remains.
- *Natural staging must preserve:* One body consumes the largest body it can and grows 1.4x each time; the growth is non-physical, so the scale step must still read as the same object.

**`O-2` — pigment color mixing subtractive** · OOD · **medium** · colours **VARYING** (J=0.013) · moving 1-1 of 4-7 tracks · late-born 0-3 · 4.0s · 1024x1024

- *Invariant:* Given two pigment colours on the left and right, work out their subtractive mix and show it filling the black-outlined square mixing zone between them.
- *Measured motion:* Nothing moves; over about 30 of 40 frames the square interior shifts uniformly from white to the subtractive mix of the two disc colours and then holds.
- *Natural staging must preserve:* Two pigment sources feed a bounded mixing zone that fills with the SUBTRACTIVE mix; the mixed patch is a copied swatch, not a physically derived blend.

### `optics` — 2 families (0 OOD)

*A light ray meets an interface and continues at a rule-determined angle; the outgoing ray is the answer.* **Staging signature:** A visible beam (haze, dust, water tank), a transparent block or mirror, a dark surround so the ray reads.

**`O-18` — glass refraction** · ID · **hard** · colours **VARYING** (J=0.6) · moving 1-2 of 2-4 tracks · late-born 1-3 · 3.5s · 1024x1024

- *Invariant:* Given the incident ray, its angle and the glass refractive index in the prompt, draw the refracted ray from the incidence point into the glass to the image edge.
- *Measured motion:* The angle label vanishes after ~3 frames, then the red refracted ray grows along a fixed direction until it reaches the image edge.
- *Natural staging must preserve:* A beam enters a transparent block and bends; the refracted ray's angle is the answer and must be drawn/rendered to the abstract angle, not physically re-derived.

**`O-19` — mirror reflection** · ID · **hard** · colours **VARYING** (J=0.517) · moving 1-2 of 2-3 tracks · late-born 1-2 · 3.5s · 1024x1024

- *Invariant:* Given the incident ray and its angle to the normal, draw the reflected ray leaving the mirror at the equal angle to the image edge.
- *Measured motion:* The angle label vanishes after ~3 frames, then the red reflected ray grows along the mirror-image direction until it reaches the image edge.
- *Natural staging must preserve:* A beam strikes a mirror and leaves at the equal angle; beam visibility (haze/dust) is the whole staging problem.

### `liquid-level` — 2 families (1 OOD)

*Liquid redistributes or a body settles in liquid; the final level or depth is the answer.* **Staging signature:** Transparent vessels seen side-on, a coloured liquid with a crisp meniscus, a fixed camera so levels are comparable.

**`O-75` — communicating vessels** · ID · **medium** · colours **VARYING** (J=0.164) · moving 0-1 of 1-6 tracks · late-born 0-3 · 3.25-3.3s · 1024x1024

- *Invariant:* Predict how liquid in 3-5 vertical tubes joined at the bottom flows under gravity from unequal starting heights until every tube settles at the same common level.
- *Measured motion:* Tall columns fall and short ones rise with damped overshoot over about 65 frames at 20 fps, total volume conserved, until all columns stand level; nothing else changes.
- *Natural staging must preserve:* 3-5 joined vertical tubes equalise to one common level; the final level line must be readable across all tubes.

**`G-273` — high density liquid** · OOD · **medium** · colours **VARYING** (J=0.78) · moving 2-2 of 6-6 tracks · late-born 2-2 · 7.0s · 1024x1024

- *Invariant:* Two identical yellow cubes drop into two side-by-side tanks of liquid, and the solver must let each settle at its buoyant depth and outline in red the cube that floats higher (the denser liquid).
- *Measured motion:* Both cubes fall together from above the rims, enter the liquid, sink to different equilibrium depths and stop; in the last frames a red outline appears around the cube resting higher and stays.
- *Natural staging must preserve:* Two identical cubes sink to different equilibrium depths in two tanks; the higher-floating cube gets the answer mark, so both depths must be simultaneously visible.

### `route-planning` — 9 families (2 OOD)

*An agent (or an ordered trail) advances cell by cell / node by node through a discrete grid, maze or graph under adjacency constraints.* **Staging signature:** A discretised environment whose cells stay countable, a start and a goal that read as such, and a route that is legible as an ordered path.

**`G-13` — grid number sequence** · ID · **medium** · colours **FIXED** (J=1.0) · moving 4-5 of 9-10 tracks · late-born 3-4 · 5.0s · 1024x1024

- *Invariant:* Move the orange agent from the green start cell through the yellow cells numbered 1, 2 and 3 in that order and then to the red end cell, taking a shortest 4-connected (up/down/left/right) path on the 10x10 grid for every leg.
- *Measured motion:* Only the orange agent moves. It hops discretely from cell centre to cell centre, one orthogonal cell per step with no in-between positions (measured on 00000 and 00003: integer cell coordinates in every frame), dwelling 1-2 frames per cell after an initial 5-6 frame hold on the green cell. It visits cells 1, 2, 3 in order, may pass back over already-visited cells and over the red cell before finishing (00003 crosses the red cell at frames 19-20), and ends parked on the red cell for the last 2-3 frames. While on a coloured cell it covers that cell's centre and digit. The grid, start, end and numbered cells never move, recolour, appear or vanish; visited cells are not marked and there is no trail. 50 frames, 10 fps, 1024x1024, top-down.
- *Natural staging must preserve:* 10x10 grid, ordered waypoints 1-2-3 then goal; cell identity and the numbered waypoints must stay countable in the natural staging.

**`G-15` — grid avoid obstacles** · ID · **medium** · colours **FIXED** (J=1.0) · moving 1-1 of 4-4 tracks · late-born 0-0 · 3.0-5.0s · 1024x1024

- *Invariant:* On a 10x10 four-connected grid, move the yellow agent from the blue start cell to the red end cell along a shortest route that never enters a cell marked with a black X (the solver must find the obstacle-avoiding shortest path cell by cell).
- *Measured motion:* Everything is static except the yellow agent: the grid, the blue start square, the red end square and every black X stay unchanged for the whole clip. The agent holds centred on the blue start square for the opening frames (8 frames in 00000/00002, 6 in 00004), then jumps one orthogonal cell per step (up/down/left/right, never diagonal, no in-between positions: measured integer cell centres in every frame of 00000, 00002 and 00004), dwelling 4 frames per cell (2 frames in the 16-step sample 00004). It follows a shortest obstacle-free route (9, 9, 5, 10, 16 steps for samples 00000-00004; 00001 detours around two X cells) and ends centred on the red end square, holding there for the final ~2-6 frames. No appear, vanish, recolour or rotation events. Frame counts 46, 46, 30, 50, 42 at 10 fps, 1024x1024.
- *Natural staging must preserve:* 10x10 grid with blocked cells; the agent's cell-by-cell route must avoid every obstacle cell and remain traceable.

**`G-16` — grid go through block** · ID · **medium** · colours **FIXED** (J=1.0) · moving 1-2 of 6-6 tracks · late-born 0-0 · 4.8-5.0s · 1024x1024

- *Invariant:* On a 10x10 four-connected grid, move the orange agent from the green start cell to the red end cell along the shortest route that visits all three blue cells before arriving at the red cell (the solver must choose the visiting order and the cell-by-cell path).
- *Measured motion:* Only the orange agent changes. It starts centred in the green start cell, holds there for a few frames, then hops exactly one cell per frame to a 4-neighbour cell (no diagonal moves, no in-between positions: every frame it is centred in a cell), following a shortest route that passes over all three blue cells in the solver-chosen order, and finally stops centred on the red end cell and holds until the last frame. Shortest route lengths are 19/19/19/16/22 steps over 25/25/25/24/24 frames (5 fps, 1024x1024), so the remaining frames are start and end holds. Pads never change colour when visited, the green pad stays after the agent leaves, the agent leaves no trail, and the grid is static. No appear/vanish/recolour events.
- *Natural staging must preserve:* 10x10 grid, visit three waypoint cells in a solver-chosen order before the goal.

**`G-18` — grid shortest path** · ID · **medium** · colours **VARYING** (J=0.37) · moving 1-3 of 3-4 tracks · late-born 0-1 · 1.4-4.6s · 1024x1024

- *Invariant:* Move the circular agent cell by cell (4-neighbour) from its coloured start square to the coloured end square along a shortest path on a 10x10 grid.
- *Measured motion:* Only the agent moves, gliding one cell at a time in axis-aligned steps from the start cell to the end cell along a shortest path (13-45 frames), then rests there.
- *Natural staging must preserve:* Plain shortest path on a 10x10 grid; simplest member of the block and the natural pilot for the whole grid cohort.

**`G-31` — directed graph navigation** · ID · **abstract-only-risk** · colours **FIXED** (J=1.0) · moving 1-1 of 3-3 tracks · late-born 0-0 · 2.0-4.0s · 1024x1024

- *Invariant:* Find the minimum-step path from the green start node to the red goal node using only edges in their arrow direction, then move the blue triangular agent along it node by node.
- *Measured motion:* Only the blue triangle moves. It holds on the green node for the first 5-6 frames, then translates in a straight line along each edge of the shortest directed path at constant speed, about 9-10 frames per edge whatever the edge length. It passes through each intermediate node (stopped there for a single frame) and holds on the red node for the last 5-6 frames. It never rotates. Sample 00000 (40 frames) takes 3 steps through 2 white nodes (green, lower-right white, lower-left white, red). Samples 00001-00004 (20 frames each) take a single direct edge from green to red. Nodes, edges and arrowheads are static: nothing appears, vanishes or changes colour. The agent is painted over the green disc at the start, the red disc at the end, and the edges and arrowheads it crosses. Clips are 1024x1024 at 10 fps with an off-white uniform background, and the graph spans most of the frame (content bbox as wide as x 136-894, y 88-951).
- *Natural staging must preserve:* Directed node-link graph; arrows ARE the constraint and a node-link diagram has no physical analogue - keep abstract or stage as a signed route map.

**`G-41` — grid highest cost** · ID · **hard** · colours **FIXED** (J=1.0) · moving 0-0 of 19-20 tracks · late-born 15-16 · 6.0s · 1024x1024

- *Invariant:* On a 4x4 grid whose cells are printed with costs 10-50, move the yellow agent one orthogonal step at a time from the green top-left start cell to the red bottom-right goal cell along the simple path whose visited-cell costs sum to the maximum; since start and goal share a chessboard parity the best path covers 15 of the 16 cells, and in all five samples it skips the cheapest cell of the opposite parity.
- *Measured motion:* 180 frames at 30 fps, 1024x1024, identical timing in all five samples. The agent sits on the green start cell for frames 0-24, then at frames 25, 35, 45, ..., 155 (every 10 frames = 1/3 s) it jumps exactly one cell (256 px) up, down, left or right in a SINGLE frame, with no in-between positions, and holds there until the next jump; 14 jumps, ending on the red goal cell for frames 155-179. The white arrow never rotates. Whichever cell the agent occupies has its digit hidden; the digit reappears unchanged the frame the agent leaves. Nothing else changes: no trail, no recolouring of visited cells, the tiles, digits and grid are static. Paths (row,col): 00000 (0,0)(1,0)(2,0)(3,0)(3,1)(2,1)(1,1)(1,2)(0,2)(0,3)(1,3)(2,3)(2,2)(3,2)(3,3) skipping (0,1)=10; 00001 ...(1,1)(0,1)(0,2)(1,2)(1,3)(2,3)(2,2)(3,2)(3,3) skipping (0,3)=20; 00002 and 00003 ...(0,1)(0,2)(0,3)(1,3)(1,2)(2,2)(2,3)(3,3) skipping (3,2)=10; 00004 ...(0,1)(0,2)(0,3)(1,3)(2,3)(2,2)(3,2)(3,3) skipping (1,2)=10. All five open with the same serpentine down column 0 and up column 1.
- *Natural staging must preserve:* 4x4 grid whose cells carry printed costs 10-50; the numbers are task input, so digit legibility survives or the family dies.

**`G-45` — key door matching** · ID · **medium** · colours **VARYING** (J=0.787) · moving 1-2 of 7-10 tracks · late-born 0-3 · 4.7-6.1s · 1024x1024

- *Invariant:* Guide the green agent through the maze to the key of the named colour and then on to the hollow door of the same colour, cell by cell without crossing walls.
- *Measured motion:* The agent steps along corridors to the named key, which vanishes on contact, then continues to the matching door and stops inside it; walls and other items stay fixed.
- *Natural staging must preserve:* Walled maze, collect the key of colour X then reach the door of colour X; the key/door colour pairing is semantic and must be preserved exactly.

**`G-47` — multiple keys for one door** · OOD · **medium** · colours **VARYING** (J=0.613) · moving 1-1 of 4-4 tracks · late-born 0-0 · 6.8-10.0s · 1024x1024

- *Invariant:* In a black-walled grid maze, the solver must route the green agent to collect both diamond keys in the optimal order and then reach the red hollow door, all along shortest paths.
- *Measured motion:* The green agent travels corridor cells along the shortest route, each key disappears the moment the agent reaches it, and the agent finishes inside the red door outline; walls and door never change.
- *Natural staging must preserve:* Walled maze, two keys in the optimal order then the door; same colour-pairing constraint as G-45.

**`O-39` — maze** · OOD · **medium** · colours **VARYING** (J=0.51) · moving 0-0 of 44-90 tracks · late-born 41-88 · 6.7-9.1s · 1024x1024

- *Invariant:* Find the route through a 15x15 wall maze from the green start marker to the red flag, moving only between adjacent open cells, and mark each visited cell in order.
- *Measured motion:* Walls, start and flag never change; yellow dots appear one per frame along the solution route from the start cell toward the flag and stay until the end.
- *Natural staging must preserve:* 15x15 wall maze; the answer is an ordered trail of ~44-90 marked cells, so the route marking (stepping stones, footprints, chalk) is the design problem, not the walls.

### `pick-and-place` — 11 families (4 OOD)

*One or more objects translate (sometimes rotating) onto designated targets: markers, outlines, slots, studs.* **Staging signature:** Distinct movers, stationary targets that read as targets before they are filled, straight-line motion, nothing else disturbed.

**`G-5` — multi object placement** · ID · **easy** · colours **VARYING** (J=0.332) · moving 2-3 of 4-6 tracks · late-born 0-0 · 3.0s · 1024x1024

- *Invariant:* Move every coloured object in a straight line so its centre lands on the small star marker of the same colour, leaving the stars in place.
- *Measured motion:* All objects glide simultaneously along straight lines at steady speed and stop centred on their same-coloured stars, which end up hidden beneath them.
- *Natural staging must preserve:* Each object translates in a straight line onto the same-coloured marker; markers stay put, so colour pairing is the binding.

**`G-8` — track object movement** · ID · **easy** · colours **VARYING** (J=0.469) · moving 2-2 of 6-6 tracks · late-born 0-0 · 6.0s · 1024x1024

- *Invariant:* Slide the green-bordered object horizontally until it sits directly below the object marked with a red star, keeping the border on it and every other object still.
- *Measured motion:* Only the bordered object and its green frame translate horizontally together by a short distance until their centre lines up under the starred target, then stop.
- *Natural staging must preserve:* One highlighted object slides horizontally until vertically aligned under a starred object; everything else is frozen.

**`G-25` — seperate object spinning** · ID · **medium** · colours **VARYING** (J=0.037) · moving 2-5 of 3-13 tracks · late-born 0-5 · 1.7s · 1024x1024

- *Invariant:* For each coloured flat piece on the left, find the dashed outline on the right with the same shape and size (it sits at the same height), rotate the piece in place to that outline's orientation, then slide it straight right until it fits exactly inside the outline.
- *Measured motion:* 17 frames at 10 fps, 1024x1024, top-down. Frames 0-2 hold. Frames 3-6: every piece rotates in place about its own centre, all at once, to its outline's angle (discs show no change). Frame 7 holds. Frames 8-14: every piece translates purely in +x at constant y, all at once (~60-90 px per frame), to its outline; pieces that must cross paths pass over one another (00001, 00003, 00004: visible piece area drops to 55% / 64% / 78% of frame 0 mid-slide, the piece drawn on top is consistent through the crossing). Frames 14-16: each piece sits exactly on its dashed outline, hiding it except for dash ends at the rim; frames 15-16 hold. Nothing appears, vanishes or changes colour; the outlines never move.
- *Natural staging must preserve:* Rotate in place to the target orientation, then slide right into a same-shape outline; rotation angle is part of the answer.

**`G-194` — construct concentric ring** · ID · **hard** · colours **VARYING** (J=0.15) · moving 1-2 of 2-2 tracks · late-born 1-1 · 4.0s · 1024x1024

- *Invariant:* Translate two same-coloured circle outlines of different radii, each starting off-centre and crossing the other, along straight lines to the centre of the frame so they end concentric, keeping both radii and the shared colour unchanged.
- *Measured motion:* Near-white [252,252,252] canvas, no static structure, no marks. Frames 0-5 static with the two rings overlapping; frames 5-34 both rings glide simultaneously in straight lines at the same constant speed, each covering ~150 px from its own start centre to the frame centre (512,512), their outlines crossing and then separating; frames 34-39 static, concentric. Radii, stroke width and colour never change; nothing appears, vanishes, rotates or recolours. 40 frames, 10 fps, 1024x1024.
- *Natural staging must preserve:* Two same-colour rings of different radii translate to a shared centre and end concentric; concentricity is the graded property.

**`O-21` — construction blueprint** · ID · **medium** · colours **VARYING** (J=0.442) · moving 8-23 of 48-71 tracks · late-born 31-49 · 5.0-5.1s · 1024x1024

- *Invariant:* Choose which of four numbered candidate polyominoes exactly matches the dashed gap in a blue square-cell structure, then move it into the gap.
- *Measured motion:* Panels are tested in turn (orange frame, lavender overlay) and marked pink X or green check; a copy of the chosen piece then slides into the gap, turns green and the dashed outline vanishes.
- *Natural staging must preserve:* Pick which of four candidate pieces fits the gap, then move it in; the gap and the piece must interlock exactly (jigsaw/masonry staging).

**`O-25` — LEGO construction assembly** · ID · **easy** · colours **VARYING** (J=0.273) · moving 2-20 of 5-35 tracks · late-born 4-32 · 3.47s · 1024x1024

- *Invariant:* Following an instruction-step callout and arrow, place the shown brick at the correct stud position and height on the existing structure.
- *Measured motion:* The callout brick and arrow vanish, the brick appears upper right in a yellow halo, slides down to its seat on the structure over a few frames, then the halo vanishes and the brick stays.
- *Natural staging must preserve:* Place the called-out brick at the right stud position and height on an existing build - already a real-object family.

**`O-36` — grid shift** · ID · **medium** · colours **VARYING** (J=0.067) · moving 0-52 of 0-92 tracks · late-born 0-38 · 3.5s · 1024x1024

- *Invariant:* Translate every coloured block on a square grid by the stated number of cells in the stated direction, all blocks moving together and staying inside the grid.
- *Measured motion:* All blocks slide together in straight lines by 1-3 cells left, right or down and stop aligned to cells; the grid never moves.
- *Natural staging must preserve:* Every block on the grid translates together by n cells in one direction and stays cell-aligned; the grid itself never moves.

**`G-24` — separate objects no spin** · OOD · **easy** · colours **VARYING** (J=0.07) · moving 2-3 of 2-5 tracks · late-born 0-2 · 3.0s · 1024x1024

- *Invariant:* Slide each coloured object straight to the right, without rotating, until it sits exactly inside its matching stationary dashed target outline.
- *Measured motion:* All objects translate horizontally right together over the clip with no rotation, passing over each other's paths where needed, and stop covering their dashed outlines exactly in the final frame.
- *Natural staging must preserve:* Each object slides right, no rotation, into its own matching outline; outlines are targets and must stay empty-looking until filled.

**`O-27` — move 2 object to 2 target** · OOD · **easy** · colours **VARYING** (J=0.664) · moving 14-21 of 35-45 tracks · late-born 8-15 · 3.5s · 1024x1024

- *Invariant:* Given a pink ball, a blue ball and two dashed target rings of matching colours, the solver must slide each ball in a straight line into the ring of its own colour.
- *Measured motion:* Both balls start moving together and glide in straight lines at easing speed until each stops centred inside its same-colour dashed ring; the rings never change.
- *Natural staging must preserve:* Two balls slide into two colour-matched rings; the simplest two-actor placement in the bench.

**`O-46` — shape sorter** · OOD · **easy** · colours **VARYING** (J=0.296) · moving 14-20 of 21-38 tracks · late-born 4-18 · 4.73-5.0s · 1536x1024

- *Invariant:* Slide each coloured shape card from the left staging area into the right-side outline of the same shape, one card at a time in the stated order, until every outline is filled.
- *Measured motion:* Cards glide one at a time in straight smooth moves across the divider and settle exactly inside their matching outline, in the prompt order; nothing else changes.
- *Natural staging must preserve:* Shape-sorter: cards move one at a time in a stated order into same-shape holes - a real toy already.

**`O-64` — animal matching** · OOD · **easy** · colours **VARYING** (J=0.473) · moving 50-87 of 68-105 tracks · late-born 39-72 · 4.0s · 2400x1500

- *Invariant:* Move each of four coloured animal faces from the left pile into the dark outline on the right whose silhouette matches it.
- *Measured motion:* The four faces start overlapping on the left, then glide one after another in straight moves into their matching outlines and stay there.
- *Natural staging must preserve:* Four animal faces move into the silhouettes that match them; silhouette matching survives natural staging well.

### `sorting-rearranging` — 6 families (3 OOD)

*Several objects are rearranged into a globally ordered or target arrangement (sorted row, stack, solved board).* **Staging signature:** A set of same-family objects differing in one graded property, a defined final layout line/row, crossing paths tolerated.

**`G-3` — stable sort** · ID · **easy** · colours **VARYING** (J=0.287) · moving 5-10 of 14-28 tracks · late-born 8-22 · 8.0s · 1024x1024

- *Invariant:* Six flat pieces (two shape types x three sizes) lie scattered; slide them into one horizontal row on the image midline, grouped by shape type, each group ordered smallest to largest from left to right, without changing any piece's shape, size or colour.
- *Measured motion:* All 5 samples: 1024x1024, 12 fps, 96 frames, exactly 6 pieces = 2 shape types x 3 sizes (00000 blue discs + orange squares; 00001 orange triangles + green squares; 00002 red discs + blue squares; 00003 orange discs + orange triangles; 00004 blue squares + orange triangles). Frames 0-18 are a static hold of the scattered layout. Over frames 19-77 all six pieces move at the same time, each on a straight line at constant speed (checked on 00000: the frame-48 positions sit at the midpoint of start and end), from its scattered start to its slot in one horizontal row whose piece centres lie on the image midline (y ~512), leftmost edge ~x 60 and rightmost ~x 960, ~20 px gaps; the type group that goes first is fixed by the generator. Pieces never rotate, resize, recolour, appear or vanish, but their paths cross: pieces overlap for most of the move (00000 visible piece count drops from 6 to 2 blobs; 00003 from 6 to 2), and a smaller piece can be fully covered (00000 frame 48: the small blue disc is entirely hidden under the large blue disc; the large square is drawn over the medium square). Frames 78-95 are a static hold of the sorted row.
- *Natural staging must preserve:* Six pieces (2 types x 3 sizes) slide into one row grouped by type and ordered by size; paths cross and pieces overlap mid-move, so identity must survive occlusion.

**`O-30` — bookshelf** · ID · **easy** · colours **VARYING** (J=0.0) · moving 6-12 of 13-17 tracks · late-born 0-3 · 4.1-4.3s · 1024x1024

- *Invariant:* Cluster the standing row of existing items by adjacent height, then insert each new item at the end of the cluster whose mean height is closest, ties in ascending height.
- *Measured motion:* Existing items right of each insertion point slide right to open a gap while the new items slide left along the baseline into their slots, ending as one contiguous row.
- *Natural staging must preserve:* New items are inserted at the end of the height cluster whose mean height is closest - already a bookshelf.

**`O-47` — sliding puzzle** · ID · **medium** · colours **VARYING** (J=0.717) · moving 5-13 of 31-42 tracks · late-born 17-25 · 5.0s · 1200x1200

- *Invariant:* Solve a 3x3 sliding puzzle of numbered tiles in the stated number of moves, sliding one tile at a time into the empty cell until tiles read 1-8 in row order with the gap bottom-right.
- *Measured motion:* One tile at a time slides one cell into the empty space, 3-5 moves in sequence, ending with 1-8 in order and the gap at the bottom right; the frame never moves.
- *Natural staging must preserve:* 3x3 sliding puzzle solved in a stated number of moves; tile numbers must stay legible through the staging.

**`G-174` — arrange circles by circumference** · OOD · **easy** · colours **VARYING** (J=0.323) · moving 5-7 of 5-7 tracks · late-born 0-1 · 8.0s · 1024x1024

- *Invariant:* Move scattered circles of different sizes into one horizontal row through the image centre, ordered left to right from largest circumference to smallest.
- *Measured motion:* All circles glide simultaneously along smooth paths, sometimes passing over each other, and settle in a centred horizontal row sorted largest to smallest left to right.
- *Natural staging must preserve:* Circles regroup into one centred row ordered largest-to-smallest; size ordering is the only graded property.

**`O-22` — construction stack** · OOD · **easy** · colours **VARYING** (J=0.328) · moving 6-18 of 38-55 tracks · late-born 30-47 · 6.4-15.2s · 1920x1440

- *Invariant:* The solver must rearrange lettered coloured blocks across three stack positions, moving only top blocks one at a time, to match the target arrangement in the fewest moves.
- *Measured motion:* One top block at a time lifts, moves sideways and drops onto another stack, the counter increments, and a green solved message appears at the end; the target panel never changes.
- *Natural staging must preserve:* Top-block-only moves across three stacks to match a target arrangement in the fewest moves; a move counter and a target panel are on screen.

**`O-65` — animal size sorting** · OOD · **easy** · colours **VARYING** (J=0.045) · moving 2-54 of 2-60 tracks · late-born 0-30 · 2.5s · 1024x1024

- *Invariant:* Order the scattered animal faces by size (ascending or descending as prompted) and line them up left to right on the bottom baseline.
- *Measured motion:* All faces glide simultaneously from their scattered spots to a left-to-right row resting on the baseline, ordered by size, then hold.
- *Natural staging must preserve:* Faces glide into one baseline row ordered by size; already an animal family.

### `rotation-alignment` — 4 families (2 OOD)

*An object, a tile set or the camera rotates to a target orientation; nothing translates.* **Staging signature:** A rotatable hero object with visible orientation cues (asymmetry, grain, a pivot), or a camera orbit around a fixed subject.

**`O-44` — rotation puzzle** · ID · **medium** · colours **VARYING** (J=0.867) · moving 5-8 of 11-12 tracks · late-born 1-3 · 7.0-9.0s · 1536x1024

- *Invariant:* Rotate each of four square tiles in a 2x2 block by quarter turns so their L-shaped pipe elbows join into one closed square loop, without moving any tile.
- *Measured motion:* Tiles stay in place while mis-oriented ones turn about their own centres by 90 or 180 degrees, one after another, until the four elbows form a closed square loop; the clip then holds.
- *Natural staging must preserve:* Four tiles rotate in place by quarter turns until their elbow pipes form one closed loop; tiles never translate.

**`O-55` — rotation** · ID · **easy** · colours **VARYING** (J=0.525) · moving 208-389 of 253-429 tracks · late-born 141-263 · 3.5s · 1200x1200

- *Invariant:* Given an 8-9 cube polycube seen from a tilted viewpoint, show how it looks after the viewpoint orbits 180 degrees horizontally at constant elevation.
- *Measured motion:* The polycube stays rigid while the view orbits 180 degrees about the vertical axis at fixed elevation over 35 frames, so its projected silhouette and visible faces change smoothly.
- *Natural staging must preserve:* Pure 180-degree camera orbit at constant elevation around a fixed polycube - the strongest pretrained prior in the bench.

**`O-6` — 2d geometric transformation** · OOD · **medium** · colours **VARYING** (J=0.0) · moving 1-3 of 1-3 tracks · late-born 0-2 · 3.73s · 1024x1024

- *Invariant:* Rotate the solid polygon about the marked pivot until it lands exactly on the dashed target outline.
- *Measured motion:* The polygon turns rigidly about the pivot at steady speed, sometimes over a large angle, until it covers the dashed outline and holds.
- *Natural staging must preserve:* A solid polygon rotates about a marked pivot onto a dashed target outline; the pivot must be a visible physical hinge.

**`O-85` — 2d object rotation** · OOD · **medium** · colours **VARYING** (J=0.13) · moving 0-0 of 2-5 tracks · late-born 0-1 · 1.1s · 1024x1024

- *Invariant:* Rotate every shape about its own centroid by the stated angle in the stated direction at uniform speed.
- *Measured motion:* All shapes turn in place about their centroids at the same uniform rate until each has rotated the stated angle; arrows and text stay fixed.
- *Natural staging must preserve:* Every shape spins about its own centroid by a stated angle and direction at uniform speed; no translation at all.

### `device-state` — 4 families (1 OOD)

*A real device changes discrete state (lamp on/off, signal colour, hand angle, slider/toggle) according to a rule.* **Staging signature:** A recognisable device whose state is legible from a distance; state semantics (red vs green) are untouchable.

**`O-37` — light sequence** · ID · **easy** · colours **VARYING** (J=0.431) · moving 1-4 of 7-17 tracks · late-born 4-15 · 3.5s · 1024x1024

- *Invariant:* Given a row of lamps and a positional rule (named positions, odd positions, left or right half, rightmost k), switch each lamp so that exactly the lamps the rule selects are lit.
- *Measured motion:* Nothing moves; lamps that must change cross-fade between grey and gold (glow appearing or fading) over about two seconds while correct lamps hold their state.
- *Natural staging must preserve:* A row of lamps switches so exactly the rule-selected lamps are lit; lit-vs-unlit must read unambiguously in daylight.

**`O-52` — traffic light** · ID · **easy** · colours **FIXED** (J=1.0) · moving 0-0 of 4-4 tracks · late-born 2-2 · 9.0-14.0s · 1200x1200

- *Invariant:* Count the displayed countdown down to zero one step per second and then switch both opposite traffic lights so the red one turns green and the green one turns red.
- *Measured motion:* Nothing moves; at 2 fps the countdown digit steps down by one each second, and when it reaches zero the two lights swap red and green and the countdown box vanishes.
- *Natural staging must preserve:* A countdown ticks to zero and both opposite signals swap red/green; colour IS the answer, so signal colour semantics are untouchable.

**`O-53` — clock** · ID · **easy** · colours **FIXED** (J=0.0) · moving 0-0 of 0-0 tracks · late-born 0-0 · 4.0s · 1024x1024

- *Invariant:* Read the hour shown by a single hour hand on a 12-hour dial and rotate the hand clockwise by the stated number of hours (4 to 16) to show the later time.
- *Measured motion:* Only the hour hand moves, sweeping clockwise about the fixed centre at a steady rate over 40 frames, possibly more than one full turn, and stops at the later hour.
- *Natural staging must preserve:* A single hour hand rotates by the stated number of hours on a 12-hour dial; hand angle is the answer.

**`O-54` — control panel** · OOD · **medium** · colours **VARYING** (J=0.795) · moving 0-1 of 5-5 tracks · late-born 1-3 · 4.0s · 1024x1024

- *Invariant:* Slide the blue level slider from its start to end percent and, at the threshold, flip the toggle and turn the button green.
- *Measured motion:* The slider knob glides from start to end percent with its readout counting; past the threshold the toggle snaps over and recolours and the button turns green.
- *Natural staging must preserve:* A slider travels start->end percent with a counting readout, then a toggle flips and a button turns green past the threshold.

### `chart-diagram-reading` — 2 families (0 OOD)

*A rendered document (chart, floorplan) must be read and the answer element outlined.* **Staging signature:** The document must remain a readable document in the natural scene - printed, projected or on a screen - with numbers intact.

**`G-29` — chart extreme with data** · ID · **medium** · colours **VARYING** (J=0.416) · moving 0-0 of 5-10 tracks · late-born 1-1 · 3.0s · 1024x1024

- *Invariant:* Read the chart (bar heights, pie-sector sizes or scatter-point heights, backed by the printed numbers) to find the extreme item the prompt asks for (lowest bar, largest sector, highest point) and outline exactly that item in red.
- *Measured motion:* 30 frames at 10 fps, 1024x1024. Frames 0-14 are identical except codec drift at frames 1 and 12 (230-1400 px of compression flicker, not content). At frame 15 the red outline appears in a single frame around the answer item and holds unchanged to frame 29. Nothing moves, recolours or vanishes. Bar samples: the rectangle covers the answer's 3 px black rim, 1.0-1.4k px of the bar's own fill and the foot of its value label (63 px of '9966' in 00000). Pie: the band straddles the answer sector's boundary and covers 8.2k px of it plus 2.2k px of the orange and 1.7k px of the steel-blue neighbours. Scatter: the thin square touches nothing. Answers: 00000 May bar (pink), 00001 the 42.1% sky-blue sector, 00002 Jan bar (steel blue), 00003 Mon bar (steel blue), 00004 the top-right point.
- *Natural staging must preserve:* Read a bar/pie/scatter chart backed by printed numbers and outline the extreme item; the chart must stay a readable document in the natural scene.

**`G-43` — understand scene structure** · ID · **medium** · colours **VARYING** (J=0.387) · moving 14-28 of 53-82 tracks · late-born 10-20 · 2.8s · 1024x1024

- *Invariant:* Read a top-down floorplan of 4-9 furnished rectangular rooms, identify the room named in the prompt from its furniture (kitchen: counter + sink + four-burner stove + fridge; bathroom: toilet + bathtub + vanity) and draw a green rectangular box tightly around that room.
- *Measured motion:* Nothing moves and no furniture or wall changes. 28 frames at 10 fps, 1024x1024. Frames 0-3 equal the input floorplan. From about frame 4 a green rectangular outline around the target room fades in uniformly (opacity rises roughly linearly, ~0.055 per frame, measured as an alpha blend over frame 0) until about frame 21, then holds fully opaque at ~(64,138,64) to frame 27. Measured on all 5 clips: target kitchen in 00000/00001/00004, bathroom in 00002/00003; box bboxes 564-981 x 426-981, 44-319 x 346-707, 44-641 x 662-981, 44-467 x 650-981, 294-727 x 44-443. No green pixels exist before the fade.
- *Natural staging must preserve:* Identify a named room in a furnished top-down floorplan from its furniture and box it; furniture identity (stove, bathtub) carries the answer.

### `sequence-pattern` — 8 families (4 OOD)

*A pattern over a row or matrix determines a missing item, which is either drawn into an empty slot or circled among candidates.* **Staging signature:** Slotted layout (row + empty slot, or matrix + candidate row). Intrinsically diagrammatic: the T3 negative-control cohort.

**`G-51` — predict next color** · ID · **abstract-only-risk** · colours **VARYING** (J=0.3) · moving 0-1 of 6-8 tracks · late-born 2-3 · 4.0s · 1024x1024

- *Invariant:* Work out the repeating colour pattern shown by the four filled squares in a row and fill the empty fifth square with the colour that continues it.
- *Measured motion:* 512x512, 30 fps, 120 frames, top-down flat diagram with no gravity involved. Frames 0-59 hold: slots 1-4 show their coloured squares with black strokes, slot 5 is an empty light-grey outline on the white ground. At frame 60, in a single frame, slot 5 becomes a filled square of the predicted colour with a black stroke identical to the other four, covering the grey outline exactly (same footprint). Frames 60-119 hold. Nothing moves, nothing else changes, and all five samples switch at the same frame 60 (measured on 00000 and 00003; the contact sheet agrees for all five).
- *Natural staging must preserve:* Four filled slots plus one empty slot; the empty slot fills with the colour continuing the cycle. Stageable as beads, but the reasoning is pure pattern (T3).

**`G-131` — select next figure increasing size sequence** · ID · **abstract-only-risk** · colours **VARYING** (J=0.8) · moving 0-2 of 6-11 tracks · late-born 0-5 · 2.0s · 1024x1024

- *Invariant:* Given a top row of three same-shape figures growing in fixed 20 px steps (all blue, or cycling red-green-blue), find the candidate in the bottom row that continues the sequence - same shape class, next size up (81 px), next colour in the cycle - and circle it.
- *Measured motion:* Nothing moves and nothing recolours. Background is near-white (252,252,252); a sequence row of 3 figures sits at y~256 (x 256/512/768, bbox 21/41/61 px) and a candidate row of 3 (x 256/512/768) or 4 (x 204/409/614/819) figures at y~768, sizes 20-81 px, all static for the 60 frames (30 fps, 1024x1024). At frame ~5 a red (252,12,12) ring with a constant ~7 px stroke appears at the centre of the correct candidate and its outer radius grows ~2.5 px/frame to ~60 px (121 px diameter) at frame 29, drawn over the candidate (it sweeps across the blue answers in 00000/00002/00003 and crosses their outer corners at full size); it then holds unchanged to frame 59. When the circled candidate is itself red (00001 disc, 00004 triangle) the growing ring is invisible until it clears the shape and then touches it. Answers: 00000 blue square at x256, 00001 red disc at x614, 00002 blue disc at x614, 00003 blue triangle at x512, 00004 red triangle at x768.
- *Natural staging must preserve:* Top row grows in fixed size steps; circle the candidate below that continues size and colour cycle. Candidate-row layout has no natural analogue.

**`G-134` — select next figure large small alternating sequence** · ID · **abstract-only-risk** · colours **VARYING** (J=0.867) · moving 0-0 of 7-11 tracks · late-born 1-5 · 2.0s · 1024x1024

- *Invariant:* From a top row of three same-class shapes alternating big-small-big, circle the candidate in the bottom row that continues the pattern: the SMALL piece of the SAME shape class, rejecting a bigger same-class piece and a different-class piece (colour is irrelevant).
- *Measured motion:* 1024x1024, 30 fps, 60 frames, near-white ground (252,252,252). Six pieces are static in every frame: the sequence row at y~256 (x 256/512/768; 61, 30, 61 px) and the candidate row at y~768 (one 30 px answer of the sequence's class, one 61 px and one 81 px distractor). From about frame 4-5 a red ring (stroke ~8 px) appears as a point at the answer's centre and its radius grows linearly (~2 px/frame) to an outer diameter of 121 px by about frame 30, drawn over the answer piece while smaller than it; it then holds unchanged to the last frame. Nothing moves, recolours or vanishes.
- *Natural staging must preserve:* Big-small-big top row; circle the SMALL same-class candidate below, colour irrelevant.

**`O-45` — sequence completion** · ID · **abstract-only-risk** · colours **VARYING** (J=0.067) · moving 0-8 of 0-22 tracks · late-born 0-6 · 2.5s · 1024x1024

- *Invariant:* Read a left-to-right row of items (a colour cycle of circles, a shape cycle, or an arithmetic run of numbers) and replace the final question mark with the item that continues the pattern.
- *Measured motion:* Nothing moves; the question mark cross-fades over about a second into the missing item at the same spot while the given items stay unchanged.
- *Natural staging must preserve:* A '?' slot cross-fades into the item continuing a colour, shape or arithmetic run; numeric variants need legible digits.

**`G-135` — select next figure small large alternating sequence** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.867) · moving 0-1 of 7-11 tracks · late-born 1-5 · 2.0s · 1024x1024

- *Invariant:* From a top row of three shapes alternating small-big-small, pick the candidate in the lower row that continues the pattern as the next big shape of the right kind, and circle it in red.
- *Measured motion:* All shapes stay still; within the first few frames a red ring traces around one candidate and then stays for the rest of the 60-frame clip.
- *Natural staging must preserve:* Small-big-small top row; circle the next big shape of the right class below.

**`G-193` — draw next sized shape** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.0) · moving 0-0 of 0-6 tracks · late-born 0-1 · 3.0s · 1024x1024

- *Invariant:* A row of five same-colour shapes follows a large-medium-small size cycle; draw the next shape, at the correct size, inside the designated box.
- *Measured motion:* The row and the box stay still; after a short hold a new shape grows from a dot at the box centre to the small size, then holds, and a tiny glyph appears beneath it.
- *Natural staging must preserve:* Large-medium-small cycle in a row; the next shape is DRAWN at the right size inside a designated box.

**`O-49` — symmetry completion** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.663) · moving 39-105 of 71-157 tracks · late-born 38-81 · 3.5s · 1782x1188

- *Invariant:* Complete a small square cell grid by filling the right-half cells so the pattern mirrors the left half across the vertical centre line.
- *Measured motion:* Nothing moves; over roughly 20 of 35 frames the missing right-half cells darken together from pale grey to navy, leaving a left-right symmetric pattern.
- *Natural staging must preserve:* Right-half cells darken so the cell grid becomes left-right mirror symmetric; the substrate is a cell grid, not an object.

**`O-56` — raven** · OOD · **abstract-only-risk** · colours **FIXED** (J=0.0) · moving 0-0 of 0-0 tracks · late-born 0-0 · 3.5s · 1350x1350

- *Invariant:* Infer the row/column rule of a 3x3 Raven-style matrix of black outline shapes and fill the empty bottom-right cell with the missing pattern.
- *Measured motion:* Nothing moves; after a few frames the missing pattern fades in over roughly five frames in the bottom-right cell and then holds.
- *Natural staging must preserve:* Raven 3x3 matrix; the missing bottom-right pattern fades in. The matrix IS the abstraction - the designated negative control.

### `appearance-transform` — 7 families (3 OOD)

*An example pair defines a transform (colour, scale, style, shift); the same transform is applied to a query item in place.* **Staging signature:** Example row + arrow + query row. The analogy layout itself carries the task, so natural staging risks erasing it.

**`O-10` — shape outline fill** · ID · **abstract-only-risk** · colours **VARYING** (J=0.033) · moving 0-1 of 4-8 tracks · late-born 1-2 · 6.0s · 1024x1024

- *Invariant:* Apply the example pair's style change (thin outline, bold outline or fill) to the query shape in the question-mark slot.
- *Measured motion:* Nothing moves; the question mark vanishes and the answer shape fades in at its slot and holds.
- *Natural staging must preserve:* Example pair fixes a style change (thin outline / bold outline / fill); apply it to the query shape in the '?' slot.

**`O-12` — shape color then scale** · ID · **abstract-only-risk** · colours **VARYING** (J=0.082) · moving 0-7 of 7-29 tracks · late-born 2-20 · 9.0s · 2400x1200

- *Invariant:* Apply the top row's two steps, a colour change then a scale change, to the bottom-left shape and fill both empty slots.
- *Measured motion:* The middle answer appears and blends to the new colour, then the right answer appears and scales to final size; nothing moves.
- *Natural staging must preserve:* Two-step rule: colour change then scale change; two empty slots get filled.

**`O-13` — shape outline then move** · ID · **abstract-only-risk** · colours **VARYING** (J=0.007) · moving 1-27 of 6-50 tracks · late-born 2-38 · 9.0s · 2400x1200

- *Invariant:* Apply the top row's two steps, a style change (fill, outline or thin outline) then a vertical shift up or down, to the bottom-left shape.
- *Measured motion:* The middle answer appears and settles in the new style, then the right answer appears level with the row and slides up or down to the example offset.
- *Natural staging must preserve:* Two-step rule: style change then vertical shift.

**`O-14` — shape scale then outline** · ID · **abstract-only-risk** · colours **VARYING** (J=0.015) · moving 0-8 of 7-51 tracks · late-born 3-39 · 9.0s · 2400x1200

- *Invariant:* Apply the top row's two steps, a scale change then a style change between fill and outline, to the bottom-left shape.
- *Measured motion:* Nothing moves; the middle answer fades in at the new scale, then the right answer appears in the old style and switches to the new fill or outline, and both hold.
- *Natural staging must preserve:* Two-step rule: scale change then style change between fill and outline.

**`G-240` — add borders to unbordered shapes** · OOD · **hard** · colours **VARYING** (J=0.0) · moving 0-11 of 3-12 tracks · late-born 0-10 · 3.5s · 1024x1024

- *Invariant:* Among filled coloured shapes, some with a thin black border and some without, add a thin black border to every shape that lacks one.
- *Measured motion:* Shapes never move; from about frame 10 a black outline sweeps around each unbordered shape until closed, then holds.
- *Natural staging must preserve:* A closed border sweeps onto every shape that lacks one; 'has a border' must be a visible construction feature of the natural object (rim, piping, frame).

**`O-9` — shape scaling** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.558) · moving 0-0 of 4-12 tracks · late-born 1-5 · 6.0s · 1024x1024

- *Invariant:* Infer the scale factor from the top pair A to A' and produce B' as shape B scaled by the same factor at the bottom-right slot.
- *Measured motion:* A, A', B and the arrows stay fixed; B' appears at the right of the bottom row, then scales smoothly about its centre to the size that matches the A to A' ratio and holds.
- *Natural staging must preserve:* Example pair A->A' fixes a scale factor; B' appears and scales to match. Example-row-plus-arrow layout is intrinsically diagrammatic.

**`O-11` — shape color then move** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.104) · moving 1-5 of 8-22 tracks · late-born 4-16 · 9.0s · 2400x1200

- *Invariant:* From an example row where a shape changes colour and then shifts vertically, the solver must apply the same colour change and the same vertical shift to the query shape in the second row.
- *Measured motion:* The example row and arrows stay fixed; the bottom-middle shape appears and blends from the query colour into the target colour, then the bottom-right shape appears in the target colour and slides vertically to the example offset.
- *Natural staging must preserve:* Two-step rule: colour change then vertical shift, applied to the query row.

### `set-edit` — 7 families (6 OOD)

*Members of a row or scatter are removed, inserted or replaced; survivors either hold position or reflow.* **Staging signature:** A fixed layout of countable items where appearance/disappearance needs a physical cover story (an item lifted away, a slot filled).

**`O-38` — majority color** · ID · **hard** · colours **VARYING** (J=0.168) · moving 4-13 of 32-54 tracks · late-born 16-40 · 4.0s · 1024x1024

- *Invariant:* Among scattered, sometimes overlapping squares, circles and ellipses of several colours, find the colour with the most objects, keep those objects and fade every other-coloured object away.
- *Measured motion:* Nothing moves; over about three seconds every minority-colour object fades uniformly in place until only the majority-colour objects remain.
- *Natural staging must preserve:* Every minority-colour object fades away, leaving only the majority colour; fading objects need a natural cover story (clearing a table, removing items).

**`O-5` — symbol deletion** · OOD · **hard** · colours **VARYING** (J=0.307) · moving 4-7 of 5-16 tracks · late-born 0-10 · 3.07s · 1024x1024

- *Invariant:* Remove the one symbol enclosed by a red square frame from a horizontal row of coloured shapes, keeping every other shape in its original place.
- *Measured motion:* The framed shape fades toward white over a few frames and then disappears together with its red frame, leaving a gap; all other shapes stay put.
- *Natural staging must preserve:* The framed symbol fades out of a row and the others hold position; disappearance has no physical cause, so stage it as an item lifted/removed from a fixed layout.

**`O-43` — object subtraction** · OOD · **hard** · colours **VARYING** (J=0.337) · moving 0-3 of 8-11 tracks · late-born 1-5 · 3.5s · 1024x1024

- *Invariant:* Among scattered coloured flat shapes, identify the object(s) named by the rule (odd one out, rightmost, or a named colour and shape) and remove exactly those, leaving all others unchanged.
- *Measured motion:* Nothing moves; over roughly frames 2-6 the target shape or shapes fade to the background and are gone, while every other shape stays identical.
- *Natural staging must preserve:* Only the rule-named object(s) fade out and vanish; every other object stays byte-identical.

**`O-58` — symbol delete** · OOD · **hard** · colours **VARYING** (J=0.281) · moving 1-10 of 9-29 tracks · late-born 3-17 · 2.3s · 4800x1200

- *Invariant:* Delete the named symbol at the given position from a horizontal row of coloured symbols and close the gap by shifting the later symbols left.
- *Measured motion:* The target and every symbol to its right fade out, the target is removed, then the right-hand symbols fade back in one slot further left, leaving the left symbols untouched.
- *Natural staging must preserve:* Named symbol deleted at a position, later symbols shift left to close the gap; 4800x1200 strip - the aspect ratio is itself a staging constraint.

**`O-59` — symbol insert** · OOD · **hard** · colours **VARYING** (J=0.251) · moving 6-10 of 8-19 tracks · late-born 3-14 · 2.8s · 4800x1200

- *Invariant:* Insert the named symbol at the given position in a horizontal row of coloured symbols, shifting later symbols right to make room.
- *Measured motion:* The new symbol fades in just above the row at its slot, slides down into the row while the symbols from that slot onward slide one slot right, then everything holds.
- *Natural staging must preserve:* Named symbol inserted at a position, later symbols shift right; same wide-strip constraint.

**`O-60` — symbol substitute** · OOD · **hard** · colours **VARYING** (J=0.155) · moving 4-12 of 17-40 tracks · late-born 12-32 · 2.0s · 4800x1200

- *Invariant:* Replace the named symbol at the given position in a horizontal row of coloured symbols with a new symbol, leaving every other symbol in place.
- *Measured motion:* The target and the symbols to its right fade out, the replacement fades in at the target slot, then the right-hand symbols fade back in their original places; nothing moves.
- *Natural staging must preserve:* Named symbol at a position replaced in place; same wide-strip constraint.

**`O-61` — symbol edit** · OOD · **hard** · colours **VARYING** (J=0.188) · moving 6-8 of 9-26 tracks · late-born 5-22 · 4.6-6.4s · 4800x1200

- *Invariant:* Edit a row of coloured symbols to meet a minimum-count constraint by inserting copies of the named symbol at the stated positions.
- *Measured motion:* One insertion at a time: a copy fades in above its target slot and slides down while later symbols slide right, repeated for 2-3 copies until the row satisfies the count.
- *Natural staging must preserve:* Copies of a symbol inserted at stated positions to meet a minimum count; same wide-strip constraint.

### `annotation-marking` — 17 families (12 OOD)

*Nothing moves; a drawn mark (ring, outline, box) appears on the object that satisfies a predicate.* **Staging signature:** A static arrangement whose discriminating property (shape, colour multiplicity, size order, orientation, occlusion depth) survives natural materials, plus a mark that stays visible through h264.

**`G-9` — identify objects in region** · ID · **medium** · colours **VARYING** (J=0.377) · moving 0-1 of 3-5 tracks · late-born 1-3 · 2.0s · 1024x1024

- *Invariant:* Outline in green every object of the named shape that lies inside the named region (the square or the circular outline), ignoring matching shapes in the other region.
- *Measured motion:* Nothing moves; a few frames in, a thin green outline appears around each matching shape inside the named region and stays to the end.
- *Natural staging must preserve:* Outline every named shape inside the named region and none outside it; the two regions must be visibly distinct enclosures.

**`G-39` — attention shift different** · ID · **medium** · colours **VARYING** (J=0.272) · moving 1-2 of 5-9 tracks · late-born 3-6 · 2.5s · 1024x1024

- *Invariant:* Two static objects sit left and right with a green square attention box around one of them; the solver must see which object is boxed and hand the box to the other object, re-fitted to that object's size, while both objects stay unchanged.
- *Measured motion:* Nothing moves. 25 frames at 10 fps, 1024x1024. Frames 0-5: only the source box, at full strength, around one object. Frames 6-19: a linear cross-fade measured on all five clips: the source box blends toward the background while the target box, already at its final position and size around the other object, blends in; both sit at about half strength near frame 12. Frames 19-24: only the target box, full strength. Neither box slides, grows or shrinks, and both objects are pixel-identical in every frame (mean abs change < 2.2 levels). Direction is left to right in 00000/00003/00004 and right to left in 00001/00002.
- *Natural staging must preserve:* The attention frame cross-fades from one object to the other and re-fits to its size; both objects stay unchanged.

**`G-138` — spot unique non repeated color** · ID · **medium** · colours **VARYING** (J=0.0) · moving 0-0 of 4-5 tracks · late-born 0-1 · 1.3s · 1024x1024

- *Invariant:* Among 3-5 static flat pastel shapes (triangles, hexagons, rectangles/squares, possibly circles), find the single shape whose fill colour occurs exactly once while every other colour occurs at least twice regardless of shape class or size, and outline that shape with a black contour.
- *Measured motion:* 1024x1024, 30 fps, 39 frames, near-white ground (~252,253,250). Every piece is static for the whole clip and no fill ever changes. Frames 0-15 equal the first frame. From f16 a black contour (~3-4 px stroke centred on the unique piece's edge, ~2-3 px over the fill and 1-2 px on the ground) fades in linearly: mean value inside the final contour mask 214 at f15, 191 at f18, 134 at f24, 81 at f30, 25 at f36, then holds black to f38. No motion, no other marks. Measured on all five clips; the family evaluator reads the final frame only. Shape inventory: 00000 = 2 magenta triangles + 1 magenta hexagon + 1 salmon hexagon (answer); 00001 = 3 green hexagons + 1 violet triangle (answer); 00002 = violet hexagon + violet triangle + yellow-green hexagon (answer); 00003 = 2 mint rectangles + magenta triangle + magenta square + blue hexagon (answer); 00004 = mint tall rectangle + 2 mint triangles + 1 lavender triangle (answer).
- *Natural staging must preserve:* Exactly one colour occurs once; that object gets a dark outline. Colour multiplicity is the whole task - natural materials must not blur two colours together.

**`G-158` — identify all hollow points** · ID · **hard** · colours **VARYING** (J=0.8) · moving 0-0 of 2-8 tracks · late-born 2-8 · 4.6-13.6s · 1024x1024

- *Invariant:* Among a scatter of equal-size black points, find every hollow point (thin black outline with an empty interior) and circle each one with a red ring, leaving every solid (filled black) point unmarked.
- *Measured motion:* Nothing moves and no point changes. All solid and hollow points are static for the whole clip. From frame 15 onward one red ring appears fully formed (in a single frame) around one hollow point every 15 frames (1.5 s at 10 fps) and stays until the last frame, so clip length = 16 + 15 x hollow count (76/136/76/46/61 frames). No ring ever appears around a solid point; the final frame shows every hollow point ringed. Order observed in 00000: bottom-most hollow point first, moving upward.
- *Natural staging must preserve:* Ring every hollow point among dozens of equal-size points; hollow-vs-solid is a fine construction detail that must survive compression.

**`O-33` — counting object** · ID · **medium** · colours **VARYING** (J=0.505) · moving 0-3 of 12-60 tracks · late-born 6-41 · 5.0-11.5s · 1024x1024

- *Invariant:* Count every filled, black-outlined shape (circles, squares or stars) scattered in the scene exactly once and display the total.
- *Measured motion:* Nothing moves; a yellow ring visits objects one at a time in no fixed order while the scene tone dims slightly, then the ring goes off and the 'Count: N' box appears and stays.
- *Natural staging must preserve:* A ring visits objects one at a time, then a 'Count: N' readout appears; the natural scene needs a plausible counter surface.

**`G-140` — locate topmost unobscured figure** · OOD · **medium** · colours **VARYING** (J=0.181) · moving 1-1 of 5-7 tracks · late-born 1-1 · 2.5s · 1024x1024

- *Invariant:* Among 4-5 partially overlapping flat coloured figures, find the one lying on top of the stack (no other figure covers it) and trace a thin red outline around it.
- *Measured motion:* Figures never move; a thin red line grows along the perimeter of the topmost figure over the middle of the clip until it closes and stays.
- *Natural staging must preserve:* Mark the figure no other figure covers; natural overlapping staging (stacked cards, papers, leaves) suits this family unusually well.

**`G-147` — identify unique figure in uniform set** · OOD · **medium** · colours **VARYING** (J=0.867) · moving 2-4 of 8-10 tracks · late-born 3-5 · 2.0s · 1024x1024

- *Invariant:* In a small group of same-colour, similar-size blue figures, find the single figure whose shape differs from all the others and circle it in red.
- *Measured motion:* Figures stay still; a red ring appears at the odd figure's centre and expands radially until it encircles that figure, then holds.
- *Natural staging must preserve:* One figure differs in shape from an otherwise uniform same-colour group; ring it.

**`G-160` — circle largest numerical value** · OOD · **medium** · colours **VARYING** (J=0.333) · moving 0-0 of 1-2 tracks · late-born 1-2 · 2.67s · 1024x1024

- *Invariant:* Read the scattered two-digit numbers and circle the one with the largest value in red.
- *Measured motion:* Numbers stay fixed; midway a red ring appears on the largest number and expands radially until it encloses it, then holds.
- *Natural staging must preserve:* Ring the largest of several scattered two-digit numbers; digits are the task, so number legibility is the gate.

**`G-161` — mark second largest shape** · OOD · **easy** · colours **VARYING** (J=0.44) · moving 0-0 of 4-5 tracks · late-born 1-1 · 1.33s · 1024x1024

- *Invariant:* Three same-shape figures sit in a row growing in size from left to right; mark the second largest (middle) one with a red outline.
- *Measured motion:* Nothing moves; about halfway through the clip a red outline appears at once around the middle figure and stays.
- *Natural staging must preserve:* Three same-shape items grow left-to-right; mark the middle one. Size ordering must be unmistakable.

**`G-168` — identify nearest to square rectangle** · OOD · **medium** · colours **VARYING** (J=0.324) · moving 2-5 of 9-16 tracks · late-born 5-9 · 4.0s · 1024x1024

- *Invariant:* Among 4-6 coloured axis-aligned rectangles, find the one whose width-to-height ratio is closest to 1:1 and circle it in red.
- *Measured motion:* Rectangles stay fixed; a red ring appears at the most square rectangle's centre and expands until it circles it, then holds.
- *Natural staging must preserve:* Ring the rectangle whose width:height is closest to 1:1; aspect ratios must be preserved exactly by the staging.

**`G-206` — identify pentagons** · OOD · **medium** · colours **VARYING** (J=0.105) · moving 3-73 of 8-75 tracks · late-born 4-71 · 3.5s · 1024x1024

- *Invariant:* Among a few differently coloured filled polygons, find the only pentagon and surround it with a red circle that expands outward from its centre.
- *Measured motion:* All polygons stay still; a thin red ring appears at the pentagon's centre and expands smoothly over about half the clip until it encloses the pentagon, then holds.
- *Natural staging must preserve:* Ring the only pentagon among differently coloured polygons; side counts must survive natural materials.

**`G-212` — find incorrect arrow direction** · OOD · **medium** · colours **VARYING** (J=0.478) · moving 1-5 of 6-12 tracks · late-born 6-12 · 2.0s · 1024x1024

- *Invariant:* In a ring of black arrows laid tangent to a thin grey circle, all pointing the same way round, find the one arrow pointing the opposite way and circle it in red.
- *Measured motion:* Arrows and circle stay still; from about frame 15 a red ring around the odd arrow fades in over roughly 25 frames and then holds to the end.
- *Natural staging must preserve:* In a ring of co-oriented arrows find the reversed one; arrow direction must stay unambiguous.

**`G-219` — select leftmost shape** · OOD · **easy** · colours **VARYING** (J=0.058) · moving 3-5 of 11-23 tracks · late-born 9-20 · 4.0s · 1024x1024

- *Invariant:* Among a few scattered flat coloured shapes (squares, triangles, discs), find the leftmost one and circle it in red.
- *Measured motion:* Shapes stay still; after a short pause a red ring grows outward from the centre of the leftmost shape until it encloses it, then holds for the rest of the 120 frames.
- *Natural staging must preserve:* Ring the leftmost scattered object; purely positional, so any natural domain works.

**`G-221` — outline innermost square** · OOD · **hard** · colours **VARYING** (J=0.027) · moving 0-0 of 3-8 tracks · late-born 0-3 · 2.83s · 1024x1024

- *Invariant:* In a set of concentric filled squares of random colours and widths, find the innermost square and trace its edge with a blue square outline.
- *Measured motion:* The squares never change; from about frame 25 a thin blue outline fades in exactly on the innermost square's border and holds to frame 85.
- *Natural staging must preserve:* Concentric filled squares; trace the innermost one's edge. Nesting order and the innermost edge must be pixel-clean.

**`G-223` — highlight horizontal lines** · OOD · **medium** · colours **VARYING** (J=0.206) · moving 0-0 of 4-7 tracks · late-born 0-0 · 2.0s · 1024x1024

- *Invariant:* Among short straight coloured line segments, find every horizontal one and circle it with a dark ring, leaving vertical segments unmarked.
- *Measured motion:* Segments never move; from about frame 10 a ring around every horizontal segment fades in simultaneously from faint grey to near-black and holds to the last frame.
- *Natural staging must preserve:* Ring every horizontal segment, leave verticals unmarked; orientation is the predicate.

**`G-247` — identify chinese character** · OOD · **abstract-only-risk** · colours **VARYING** (J=0.1) · moving 1-1 of 1-1 tracks · late-born 1-1 · 10.0s · 1024x1024

- *Invariant:* Among scattered black glyphs (Latin letters, digits, punctuation) find the single Chinese character and draw a red circle around it.
- *Measured motion:* Glyphs never move; from about frame 10 a red arc starts below the Chinese character and sweeps around it until the circle closes, then holds.
- *Natural staging must preserve:* Find the single Chinese character among Latin glyphs; glyph identity is the task and does not survive re-staging as objects.

**`G-248` — mark asymmetrical shape** · OOD · **medium** · colours **VARYING** (J=0.177) · moving 4-7 of 11-19 tracks · late-born 8-13 · 6.0s · 1024x1024

- *Invariant:* Among coloured shapes that are all symmetrical except one, find the single asymmetrical shape and circle it in red.
- *Measured motion:* Shapes never move; from about frame 15 a red ring around the asymmetrical shape fades in from faint pink to full red and holds.
- *Natural staging must preserve:* Ring the one asymmetrical shape among symmetrical ones; symmetry must be a real property of the chosen objects.

### `geometry-drawing` — 11 families (10 OOD)

*Nothing moves; a geometric construction (point, line, region, curve) is drawn as the answer.* **Staging signature:** Metric fidelity is the whole game: angles, lengths, intersections and tangencies must survive re-staging, and the drawn element must be crisp.

**`O-34` — dot to dot task** · ID · **medium** · colours **VARYING** (J=0.448) · moving 0-5 of 13-20 tracks · late-born 3-11 · 7.0s · 1024x1024

- *Invariant:* Connect five numbered blue dots with red straight segments in strict numerical order from 1 to 5.
- *Measured motion:* Dots and digits stay fixed; red segments 1-2, 2-3, 3-4 and 4-5 appear one after another at even intervals and remain, and later segments may cross earlier ones.
- *Natural staging must preserve:* Connect five numbered dots with straight segments in strict 1->5 order; a pen-on-paper staging is the natural fit.

**`G-54` — connecting color** · OOD · **hard** · colours **VARYING** (J=0.333) · moving 2-4 of 4-8 tracks · late-born 0-1 · 3.0s · 1024x1024

- *Invariant:* Given scattered pastel shapes where exactly two share each colour, the solver must join every same-colour pair with a smooth curve of that colour without crossing other shapes or curves.
- *Measured motion:* Shapes never move; over the clip each pair's curve extends progressively from one shape to its partner, all curves growing at the same time, and stays drawn at the end.
- *Natural staging must preserve:* Join each same-colour pair with a smooth non-crossing curve; the curves are the answer, so cables/ropes/paint strokes must not cross.

**`G-136` — locate point in overlapping area** · OOD · **hard** · colours **VARYING** (J=0.158) · moving 0-3 of 3-20 tracks · late-born 1-18 · 2.3s · 1024x1024

- *Invariant:* Among hundreds of scattered black points, find the few that lie inside the region where two semi-transparent shapes overlap and circle each one in red.
- *Measured motion:* Nothing moves; after about a second small red rings appear one after another around each point inside the overlap and stay to the end of the 69-frame clip.
- *Natural staging must preserve:* Ring only the points inside the overlap of two translucent regions; translucency plus tiny marks is the hardest combination in the bench.

**`G-167` — select longest polygon side** · OOD · **hard** · colours **VARYING** (J=0.25) · moving 0-0 of 1-6 tracks · late-born 1-5 · 0.83s · 1024x1024

- *Invariant:* Compare the side lengths of an irregular thin-outlined polygon and mark the single longest side with a small red circle at its midpoint.
- *Measured motion:* The outline never changes; in the second half a small red circle appears as a dot at the longest side's midpoint, widens to its final radius within a few frames and stays.
- *Natural staging must preserve:* Mark the midpoint of the longest side of an irregular polygon with a small ring; side lengths must be metrically preserved.

**`G-169` — locate intersection of segments** · OOD · **hard** · colours **VARYING** (J=0.347) · moving 0-1 of 2-6 tracks · late-born 2-6 · 3.0s · 1024x1024

- *Invariant:* Given two crossing black line segments, locate their intersection point and circle it with a red ring.
- *Measured motion:* The two segments stay fixed; around mid-clip a red ring at their crossing fades in over about a second and stays to the end.
- *Natural staging must preserve:* Ring the crossing point of two segments; the intersection is a point, so sub-degree geometry fidelity is required.

**`G-189` — draw midpoint perpendicular line** · OOD · **hard** · colours **VARYING** (J=0.867) · moving 0-0 of 7-16 tracks · late-born 1-1 · 5.0s · 1024x1024

- *Invariant:* Between two horizontal parallel lines scattered with blue points, find the middle point of the set and draw a red line through it perpendicular to the parallels, reaching both.
- *Measured motion:* Parallels and points never move; a red line starts at the middle point and extends symmetrically up and down over about two seconds, then holds spanning the gap between the parallels.
- *Natural staging must preserve:* Draw a perpendicular through the middle point of a scatter, reaching both parallels; the drawn line is the answer.

**`G-202` — mark wave peaks** · OOD · **hard** · colours **VARYING** (J=0.414) · moving 1-2 of 13-30 tracks · late-born 12-29 · 4.0-7.0s · 1024x1024

- *Invariant:* Given a blue multi-peaked wave, find every local maximum and mark each with a red ring that has a solid red centre dot.
- *Measured motion:* The wave stays fixed while red ring-and-dot markers appear one at a time from left to right on its peaks and remain to the end; a few generator markers also land on troughs and must be kept as recorded.
- *Natural staging must preserve:* Ring every local maximum of a multi-peaked wave with a dotted centre; peak count and positions must be preserved exactly.

**`G-217` — circle central dot** · OOD · **hard** · colours **FIXED** (J=1.0) · moving 0-0 of 1-1 tracks · late-born 1-1 · 2.0s · 1024x1024

- *Invariant:* In a vertical column of unevenly spaced black dots, find the dot that sits at the exact centre of the canvas and circle it in red.
- *Measured motion:* The dots never move; from about frame 15 a thin red ring fades in around the centre dot over roughly 25 frames and holds to the end.
- *Natural staging must preserve:* Ring the dot at the exact canvas centre among a column of dots; 'centre' is a frame property, so any re-framing breaks it.

**`G-218` — identify largest angle in triangle** · OOD · **hard** · colours **VARYING** (J=0.217) · moving 0-1 of 3-7 tracks · late-born 3-7 · 1.88s · 1024x1024

- *Invariant:* Given a thin black triangle outline, find the vertex with the largest (obtuse) interior angle and mark it with a small red circle.
- *Measured motion:* The triangle never changes; a small red circle fades in at the obtuse vertex over the short 30-frame clip and holds.
- *Natural staging must preserve:* Mark the obtuse vertex of a thin triangle; angle magnitudes must survive the staging.

**`G-222` — mark tangent point of circles** · OOD · **hard** · colours **VARYING** (J=0.114) · moving 0-0 of 3-5 tracks · late-born 1-2 · 2.0s · 1024x1024

- *Invariant:* Among two or three filled coloured discs, find the pair that touch externally and mark their single tangent point with a tiny black circle.
- *Measured motion:* The discs never move; from about frame 15 a tiny black circle fades in at the tangent point of the touching pair and holds to frame 60.
- *Natural staging must preserve:* Mark the single external tangency point of two touching discs; contact must be exact, not approximate.

**`G-250` — color triple intersection red** · OOD · **hard** · colours **VARYING** (J=0.1) · moving 0-1 of 1-1 tracks · late-born 1-1 · 2.0s · 1024x1024

- *Invariant:* In a three-circle Venn diagram drawn as thin black outlines, colour red exactly the region inside all three circles.
- *Measured motion:* The circles never move; from about frame 10 the triple-intersection region fills uniformly with red, pale at first and saturated by the last frames, bounded exactly by the three arcs.
- *Natural staging must preserve:* Fill exactly the triple-overlap region of three thin circle outlines; region boundaries must stay crisp.

## How a planning agent should use this

1. **Bind on the class, not the family name.** The class fixes what the video must show; the variant plan then chooses objects, setting and detail. Families in one class share a plan skeleton (`toppling-cascade` = D1-D4/C1-C4/P1-P4 in the gallery; `physical-trajectory` = R1-R4).
2. **Check the colour flag before writing a single object.** VARYING families must not have an object described by its hue in the prompt unless the hue is re-read per sample.
3. **Read the motion profile before promising motion.** In 28 families (`annotation-marking` + `geometry-drawing`, 22 of them OOD) nothing in the scene moves at all - the only change is the answer mark arriving. For those the prompt's job is object character, setting and background detail plus a mark that survives h264, and *not* dynamics. 26 families measure as static by tracker median; the two counts differ only because an expanding ring registers as a moving track.
4. **Treat `abstract-only-risk` as a control cohort, not a backlog.** 16 families are candidates to ship abstract; re-staging them is a measurement risk, not just effort.
5. **Difficulty is about staging, not score.** `hard` means the metric content (angles, tangencies, tiny marks, vanishing objects) is what the staging endangers.

