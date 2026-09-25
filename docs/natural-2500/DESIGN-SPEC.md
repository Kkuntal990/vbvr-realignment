# natural-2500 — design specification

**Campaign.** 100 VBVR-Bench families x 5 source samples x **5 natural variants = 2500 videos**,
rendered in Blender. This file is the contract every design must satisfy. A design that does not
satisfy it is rejected before it reaches the renderer.

**Quality bar.** The 16 design-preview videos of 2026-09-17 (`../vbvr-realignment/docs/design-preview-v2-ideas.md`,
gallery `outputs/design-previews-v2-20260917/index.html`). Read three of those briefs before
designing anything:

> **Heritage cafe dominoes.** Cream faces over dark wooden backs, a visible layer seam, recessed
> black pips with correct one-to-six arrangements, a fine centre groove and a small brass pin. Give
> each tile restrained edge wear and distinct wood grain. Stage the chain on a worn cafe table with
> a sliding-lid case, handwritten score slip and espresso cup at the side of the frame. Use broad
> window light so the cream, brass and wood respond differently.

> **Chocolate-coated wafer fingers.** Short, thick wafer fingers with rounded chocolate shoulders, a
> fine coating ripple and a small pre-existing chipped top corner exposing wafer and cream layers.
> Keep the supporting end flat. Set them on a wooden pastry board with creased parchment and an
> opened wrapper off to the side. Soft side light to reveal the layers.

> **Tracked pool cleaner.** An articulated tracked cleaner follows a tiled pool route under rippled
> water, with a floating hose, brush rollers and a filter housing.

That is the level: **a named place, a named real object described by its construction, and two to
four props.** "A blue panel on a timber board" is not a design; it is what the previous pass wrote,
and it rendered as a flat diagram in real materials.

## 0. The one rule that outranks everything

**The answer must remain exactly the answer of the abstract clip.** Every design inherits the
family's recovered `state.json`: positions, sizes, timings, counts, colours-as-recovered. A staging
may change what an object *is*; it may never change where it is, when it moves, how many there are,
or which one is the answer. If a scene idea requires moving, resizing, retiming or re-ordering
anything, the idea is wrong — pick another scene.

Second rule, from the owner (2026-09-16): **a staging is judged first by whether a person would
recognise the place and the things in it**, and only then by gate scores. If a constraint makes the
scene less recognisable, change the constraint, not the scene.

## 1. What a design is

Five variants per family, written to
`outputs/blender-natural-2500-20260917/designs/<FAMILY>.json` (schema `natural2500-design/v1`) with a
human-readable twin at `designs/<FAMILY>.md`.

### Variant fields

| field | meaning |
|---|---|
| `index` | 0-4 |
| `key` | `<fam_lower>_<world>_<object>`, globally unique, snake_case |
| `title` | Gallery title, e.g. "Heritage cafe dominoes" — a name, not a sentence |
| `one_line` | One sentence for the gallery card, naming object + place |
| `world.place` | The real place, specific: "a worn cafe table by a rain-streaked window", not "a table" |
| `world.category` | One of the catalogue categories (domestic, food_drink, workshop, retail, sport_games, transport, industrial, institutional, outdoor_nature, water, performance, lab_technical) |
| `world.environment_key` | Key from the environment catalogue (`vocab/environments.json`) |
| `world.setting` | 3-5 sentences. The place, the surface, what is behind, what time of day, why these objects are here at all |
| `camera.view` | `top_down` / `oblique_low` / `side` — **fixed by the family**, never changed |
| `camera.height_deg`, `camera.lens_mm`, `camera.framing` | Framing notes; the action must fill the frame the way the source clip does |
| `lighting.*` | `key` (window / overhead / floodlight / practical), `hdri_hint`, `time`, `mood`, `practicals` (list of named light sources visible in shot) |
| `ground.surface`, `ground.material`, `ground.lightness_class` | The surface the action happens on. `lightness_class` is `P` (pale, L* >= 85), `D` (dark, L* <= 20) or `C` (chromatic, only where the catalogue allows it) |
| `backdrop.*` | What is behind/around: wall, window, shelving, water, sky. Must be out of the action area |
| `objects[]` | One entry per element in the packet's element table — see below |
| `props[]` | 2-5 context objects: `name`, `where` (never inside the action area), `why` (what it tells you about the place) |
| `references[]` | 1-3 real references with `url`, `what` (what the reference actually is) and `use` (what we take from it). Real objects have real proportions; cite them |
| `answer_preservation` | One paragraph: for this staging, what carries the answer and why the re-staging cannot damage it |
| `plausibility` | One paragraph: why this place physically permits this motion. Objects must move for a reason a person would accept |
| `distinct_from` | One line naming the other four variants of this family and why this one cannot be confused with them |

### Object fields (`objects[]`)

| field | meaning |
|---|---|
| `element_id` | The packet's element id (`e_domino`, `e_ground`, ...) — every element must be mapped or explicitly `"drop": true` with a reason |
| `real_object` | The real thing: "a heritage bone-and-ebony domino tile" |
| `object_class` | Key from the object catalogue (`vocab/objects.json`); the builder is per class |
| `construction[]` | **3-8 bullets of real construction**: layers, seams, bevels, fasteners, printing, inclusions, how it is made. This is where the detail lives and it is the field most often written too thinly |
| `size_m` | Real dimensions `{w, d, h}` in metres, with the reference they come from |
| `materials[]` | Per part: `part`, `base_colour` (or `from_state` when the abstract colour must be kept), `roughness`, `metallic`, `coat`, `texture` |
| `wear[]` | 1-3 signs of use: edge polish, chips, fingerprints, scuffs, patina. Restrained |
| `colour_binding` | `keep_hue` (the recovered hue is the answer), `keep_exact`, or `free` |
| `answer_role` | `answer` / `mover` / `static` / `structure` / `annotation` / `dressing` |
| `mark_presentation` | For annotation elements only: how a red circle / green outline / caption exists in this world — chalk, projected light, cut vinyl, printed card, LED, pinned tape, flour dusting. **Never a floating 2D overlay** |

## 2. Hard constraints

1. **Five different worlds and five different hero objects per family.** If variant 0 uses LEGO,
   none of the other four may use LEGO, bricks, or studded plates. Enforced against
   `allocation/allocation.json` and checked by `validate_designs.py`.
2. **Global variety.** No `(environment, object_class)` pair is used twice in the whole campaign; no
   environment more than 12 times; no object class more than 8 times.
3. **Contrast.** Every answer element must be predicted to clear its ground by dL* >= 20 or
   dE00 >= 40. Pale objects go on dark grounds and vice versa. A near-black object on a dark slate
   bench is a rejected design.
4. **The action area is sacred.** Props, backdrop and dressing sit outside the region the source
   clip's elements sweep through, and nothing may cast a hard shadow across an answer mark.
5. **Physical plausibility of the motion.** Objects that slide must be on something that lets them
   slide; objects that appear must enter from an edge, be uncovered, or be switched on; objects that
   recolour must have a mechanism (a lamp, a glaze, a printed face turning over, ink). A cut is not
   a mechanism.
6. **No text the task does not have**, and no physical number plaques invented as props. Captions
   exist only where the family's element table has a text element, and then as something real: a
   chalk board, a printed card, a departure-board flap, a price gun label.
7. **Camera stays fixed** for the clip and matches the family's view. No dolly, no zoom, no shake.
8. **Native geometry.** Each variant renders at its source sample's native resolution, frame count
   and fps (they are in the packet header).

## 3. Rejection checklist

A design is rejected if any is true:

- [ ] The hero object is described by shape and colour only ("a blue rectangle in plastic").
- [ ] `construction[]` has fewer than three bullets, or the bullets restate the silhouette.
- [ ] No real reference for the object's proportions where a real reference exists.
- [ ] The scene is a studio table with a coloured backdrop — i.e. a diagram with better materials.
- [ ] The place does not explain why the objects are there.
- [ ] Two variants of the family could be described by the same sentence.
- [ ] The answer mark is an overlay rather than a thing in the world.
- [ ] A prop sits in the action area, or the backdrop is inside it.
- [ ] It requires changing a position, size, count or timing recovered from the source.

## 4. Where the abstract genuinely has no natural twin

Some families are intrinsically abstract (Raven's matrices, Venn outlines, sequence-editing rows of
symbols, glyph search). They are still designed, using one of these conventions — chosen per variant,
not defaulted:

| abstract thing | natural conventions to pick from |
|---|---|
| a cell in a matrix | letterpress type in a composing tray, seed trays, muffin tin, museum drawer of specimens, pegboard bins, printer's galley, tile sample board |
| an outline region (Venn, zone) | overlapping projected light pools, overlapping gel filters on a lightbox, chalk circles on a yard, hoops on grass, rope rings on sand, flour rings on a worktop |
| a "?" placeholder | an empty slot with its outline still visible: an empty mould cavity, a missing tile, a blank price tag, an unfilled cookie cutter, a vacant parking bay |
| a caption / title | chalkboard, split-flap board, e-ink shelf label, printed job card clipped to the bench, engraved plate |
| a red circle / marker ring | chalk ring, vinyl decal, rope hoop, cake ring, LED ring light, paint ring from a stencil, pinned tape |
| an arrow | a real pointer: a pin, a ruler, a tool laid down, a painted floor arrow, a signpost |
| a numeral | stamped, engraved, printed or woven numerals on real objects: lane numbers, price tags, jersey numbers, die pips, clock digits |

## 5. Deliverables per family

1. `designs/<FAMILY>.json` — validates against `natural2500-design/v1`.
2. `designs/<FAMILY>.md` — the five briefs in prose, in the style of the design-preview brief.
3. Every element in the packet table mapped or explicitly dropped with a reason.
