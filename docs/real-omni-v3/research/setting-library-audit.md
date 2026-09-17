# Setting library v1 — merge report and coverage audit

**Input:** the six group catalogues `settings-{contact,optics,place,read,route,select}.json`,
60 entries each, 360 total.
**Output:** [`setting-library-v1.json`](setting-library-v1.json) — one object,
`{"version": 1, …, "settings": [360]}`, with globally unique `id` and `domain_tag`, one
normalised colour schema, and an explicit crosswalk onto the 17 canonical mechanic classes
in [`family-mechanics-map.json`](family-mechanics-map.json).

**Verdict up front: the library is NOT yet sufficient for 100 families × 3 variants = 300
pairwise-distinct domains. The maximum achievable is 252 of 300.** It is not short of
settings — it has 360 for 300 slots — it is short of settings *where the families are*. The
six catalogues were authored as six equal blocks of 60, but the family distribution across
mechanic classes is wildly uneven, and 13 of the 17 classes can be served by exactly one
catalogue. Details in §3 and §4; the shortfall is 48 slots and it is repairable.

---

## 1. Merge

| step | result |
|---|---|
| entries read | 360 (60 × 6) |
| `id` collisions | **0** — the six prefixes (`CONTACT-`, `OPTICS-`, `PLACE-`, `READ-`, `ROUTE-`, `SELECT-`) were already disjoint |
| `domain_tag` collisions | **1**, resolved by rename (below) |
| unique `domain_tag` after merge | **360 / 360** |
| pairwise-distinct *domains* after near-duplicate collapse | **343** (§2) |

### 1.1 The one hard collision

`lane_closure_cone_taper` was claimed by **CONTACT-08** and **ROUTE-17**. Development score
(prose length over the seven descriptive fields + 120 per named construction feature / use
mark / prop + 90 per honestly-carried hue):

| id | name | camera | classes | score | outcome |
|---|---|---|---|---|---|
| CONTACT-08 | Lane-closure cone taper | low three-quarter | toppling-cascade, elastic-collision | **3605** | **keeps `lane_closure_cone_taper`** |
| ROUTE-17 | Cone taper on a carriageway closure | directly above | route-following, directed-traversal | 3280 | renamed → **`carriageway_taper_cone_run`** |

Both entries survive: they stage the same object for different mechanics from different
cameras. They are, however, the same *scene*, so they are also in exclusion group XG-01
together with **READ-57** (`lane_closure_cone_taper_row`), which no tag check would have
caught because its tag was already distinct. **A tag check is not a duplicate check** — the
catalogues each verified their own tags against the other five and still produced fifteen
same-scene groups.

### 1.2 Normalisation applied

The six catalogues had drifted on three fields; all are now uniform.

- **`colour_carriers`** had four conventions: a full 7-key dict with the string
  `"unsupported — …"` as a value (contact), a dict with hues simply absent (optics, place,
  route, select), explicit `null` values (read), plus side-channels `unsupported: [...]` +
  `note` (route), `hues_unavailable` (place) and `colour_gaps` (read). Now: **all 7 keys
  always present**, value = the carrier phrase or `null`; `hues_supported` /
  `hues_unavailable` derived; the prose reasons preserved in `colour_note`.
- **`fit_conditions`** was a paragraph in four catalogues and a list in route → list of
  strings everywhere.
- **`answer_risks`** was bare codes (`"T9"`) in four and annotated sentences
  (`"T28 - a cone is a tall object…"`) in route/select → original strings kept in
  `answer_risks`, parsed codes added as `answer_risk_codes`.
- Catalogue-specific extras are kept, not dropped: `archetype`, `environment`,
  `surface_noun` (unifying `surface_head_noun`), `text_strategy`, `derived_from`, and
  `mark_carriers` (unifying read's singular `mark_carrier` with select's plural).
- **`mechanic_classes` now means the canonical class**; the catalogue's own label is kept as
  `staging_classes`. See §3.

---

## 2. Near-duplicates

The test is the brief's: **same object class + same surface + same surround, differing only
cosmetically**. 360 × 359 / 2 pairs were scored on token-set Jaccard over object class,
surface, surround and the whole entry, and every candidate above threshold was read by hand.

### 2.1 Fifteen cosmetic-duplicate groups — 32 settings, collapsed to 15 usable domains

Resolution: **differentiate at the campaign level rather than delete.** Each group keeps
every member (they serve different mechanic classes and different cameras, and deleting one
would remove that class's only copy of the staging), but the group carries
`exclusion_group: XG-nn` and the rule **a campaign may use at most one member of a group
across all 300 stagings**. The highest-scoring member is marked `status: "primary"`, the
others `status: "reserve"` with `superseded_by`. Reserve does not mean worse — it means
*same domain*; pick by fit, never by rank.

| group | the shared domain | members (primary first) | why they are one domain |
|---|---|---|---|
| XG-01 | road cones on a worn asphalt carriageway | CONTACT-08, ROUTE-17, READ-57 | same 750 mm cone, same asphalt + lane line, same works van and barrier; only the camera differs |
| XG-02 | casino chips on napped burgundy card cloth | PLACE-09, READ-03 | same 39 mm clay-composite chip, same burgundy nap, same low pendant and leather rail |
| XG-03 | soap bars on a slatted curing shelf | CONTACT-04, SELECT-36 | same cold-process bar, same slatted shelf, same cure room |
| XG-04 | glazed tiles on a combed adhesive bed | OPTICS-57, SELECT-53 | same tile, same notched-trowel ribs, same room mid-refurbishment |
| XG-05 | map pins in a pressed-cork wall | ROUTE-51, SELECT-57 | same cork lining described in near-identical words, same club room |
| XG-06 | seed trays on glasshouse staging | PLACE-59, READ-28 | same moulded tray, same expanded-metal staging, same commercial glasshouse |
| XG-07 | cheese truckles on spruce ageing planks | OPTICS-54, PLACE-32 | same truckle, same unplaned spruce plank, same vaulted maturing cave |
| XG-08 | royal icing on a honed Carrara pastry slab | OPTICS-10, SELECT-01 | same slab prose, same bakery with tiled splashback and cooling racks |
| XG-09 | clothes pegs on a washing line | READ-41, SELECT-43 | same peg, same catenary line, same brick wall with a climbing rose and a shed |
| XG-10 | climbing holds on a T-nut ply wall | PLACE-05, READ-05, SELECT-11 | same PU hold, same grey sand-textured ply with a T-nut grid, same bouldering gym |
| XG-11 | curling stones on pebbled ice | CONTACT-25, SELECT-13 | same stone with a coloured handle, same pebbled sheet and painted house, both top-down |
| XG-12 | a dressed sandstone ghat step | OPTICS-09, OPTICS-35 | same step, same parapet with a rope-rubbed lip, same river beyond — object and time of day differ |
| XG-13 | a limewashed brick wall with a hanging rail | OPTICS-13, OPTICS-49 | the surface sentence is near-verbatim; both hang items from a rail with one empty hook |
| XG-14 | a batt-washed silicon-carbide kiln shelf | OPTICS-14, SELECT-33 | same shelf, same working pottery — the test piece differs |
| XG-15 | painted hive components on apiary grass | READ-04, SELECT-37 | same national-pattern boxes, same mown strip, same hedged field apiary |

Two of the fifteen (XG-12, XG-13) are *within* one catalogue, so the "no collisions with the
five sibling libraries" check each catalogue ran would not have caught them either.

**Cost to the campaign: 17 domains.** 360 → **343 pairwise-distinct domains**.

### 2.2 Ten advisory groups — shared apparatus, genuinely different places

These share the *device* but not the surface or the surround, so a reader shown both first
frames would name two different activities. They are recorded as
`exclusion_group: AG-nn, kind: "shared-apparatus"` and are **not** collapsed; the flag exists
so a planner does not put both into the same family's three variants.

AG-01 float blocks in two side-by-side tanks (CONTACT-56 farm brine yard / CONTACT-58
aquatics shop) · AG-02 joined external sight-glass columns (CONTACT-50 microbrewery /
CONTACT-59 maple sugar shack) · AG-03 pucks on a perforated air table (CONTACT-14 pier arcade
/ CONTACT-20 school physics lab) · AG-04 bourdon dials with a coloured zone ring (READ-15 dive
compressor room / READ-24 waterworks valve compound) · AG-05 a model locomotive on ballasted
track (ROUTE-08 garden rockery, 16 mm live steam / ROUTE-54 club layout, HO) · AG-06 an
autonomous scanning robot on a night aisle (ROUTE-26 records store / ROUTE-42 supermarket) ·
AG-07 a ball on a sprung sealed-timber sports floor (CONTACT-15 glass-back court / CONTACT-38
sports hall) · AG-08 hard-shell suitcases (PLACE-17 baggage make-up carts / PLACE-54 station
lockers) · AG-09 a seaside crazy-golf hole (CONTACT-32 painted concrete / ROUTE-29 artificial
turf) · AG-10 shuffleboard discs (CONTACT-29 ship's promenade deck / PLACE-02 seafront
concrete court).

### 2.3 Rejected as false positives

The optics catalogue produces high object-class similarity across ~20 entries because the
tracked object in every `reflection` and `refraction` entry *is a beam of light* — OPTICS-29
(submarine periscope well), OPTICS-30 (night motorway taper) and OPTICS-33 (depot platform
end) all read "a near-white-cored beam striking a flat mirror" and are otherwise three
completely different places. Same for the `beam` cluster OPTICS-16..24. Intrinsic to the
class, not duplication.

---

## 3. The vocabulary mismatch, and the crosswalk

**The six catalogues were written against a 31-label staging vocabulary that is not the
authoritative one.** `family-mechanics-map.json` defines **17** canonical classes; the
catalogues use 31 finer labels, of which only 7 (`toppling-cascade`, `occlusion-reveal`,
`liquid-level`, `pick-and-place`, `rotation-alignment`, `appearance-transform`,
`annotation-marking`) are spelled the same. Nothing in the six files binds
`rolling-and-stopping` to `physical-trajectory` or `odd-one-out` to `set-edit`, so **no
planner could have selected settings by family before this merge**. The library now carries
`mechanic_crosswalk` and every setting carries both vocabularies.

| canonical class (map) | admits these staging labels |
|---|---|
| toppling-cascade | toppling-cascade |
| physical-trajectory | projectile-bounce, rolling-and-stopping, gravity-fall, elastic-collision |
| occlusion-reveal | occlusion-reveal |
| merge-combine | colour-mixing, elastic-collision, rolling-and-stopping |
| optics | refraction, reflection |
| liquid-level | liquid-level |
| route-planning | route-following, grid-navigation, maze-solving, graph-connection, directed-traversal |
| pick-and-place | pick-and-place, packing-fitting |
| sorting-rearranging | sorting-ordering, swap-and-reorder |
| rotation-alignment | rotation-alignment |
| device-state | clock-and-dial-reading, illumination-sequence, state-change-sequence |
| chart-diagram-reading | chart-reading |
| sequence-pattern | pattern-continuation, state-change-sequence |
| appearance-transform | appearance-transform |
| set-edit | count-and-compare, state-change-sequence, pick-and-place |
| annotation-marking | annotation-marking, odd-one-out, shape-selection, region-identification |
| geometry-drawing | annotation-marking, region-identification |

This crosswalk is **conservative**: it admits a setting to a class only where the
catalogue's own stated remit covers it. §4.4 prices the alternative.

---

## 4. Audit

### 4.1 Colour coverage — how many settings can carry each tracked hue

A setting "carries" a hue when `colour_carriers[hue]` names a physically honest way for that
hue to appear on a **tracked object** in that domain (not on the ground, not on a prop).

| hue | settings / 360 | % | families that need it |
|---|---|---|---|
| red | **349** | 97% | 81 |
| yellow | **343** | 95% | 60 |
| orange | **335** | 93% | 59 |
| green | **323** | 90% | 64 |
| blue | **320** | 89% | 75 |
| **magenta** | **273** | **76%** | 47 |
| **cyan** | **253** | **70%** | 49 |

Settings carrying **all seven**: **220 of 360 (61%)**.

Demand is not a long tail: hue need was taken from `hue_sets_per_sample` in the family map,
binned on the OpenCV hue circle (red ≤8 or ≥170, orange 9–20, yellow 21–34, green 35–80, cyan
81–99, blue 100–130, magenta 131–169) and unioned over each family's five samples, because a
variant domain is applied to all five. **19 of the 100 families need all seven hues**; 34 need
six or seven; only 9 need one or none.

**Flagged: cyan (70%) and magenta (76%).** Both fail for the reason all six catalogues
independently recorded — they survive only on *dyed, moulded or powder-coated manufactured
goods*, and any domain whose objects are grown, quarried, regulated or period-correct
records a null. That is honest art direction, not an error, but it means **the 140 settings
that cannot do both are unusable for the 19 all-seven families**, and the remaining 220 must
cover every class.

**The flag that actually bites is not global, it is per class.** Hue thinness is very
unevenly distributed:

| class | pool | red | orange | yellow | green | cyan | blue | magenta | all 7 |
|---|---|---|---|---|---|---|---|---|---|
| annotation-marking | 60 | 60 | 60 | 60 | 60 | 50 | 55 | 58 | 50 |
| geometry-drawing | 59 | 59 | 59 | 59 | 59 | 49 | 54 | 57 | 49 |
| set-edit | 101 | 101 | 100 | 101 | 99 | 81 | 95 | 88 | 78 |
| sequence-pattern | 63 | 63 | 63 | 63 | 62 | 50 | 58 | 55 | 50 |
| pick-and-place | 55 | 55 | 55 | 55 | 54 | 49 | 53 | 49 | 45 |
| sorting-rearranging | 47 | 47 | 47 | 47 | 46 | 41 | 45 | 41 | 37 |
| route-planning | 60 | 60 | 59 | 59 | 47 | 45 | 59 | 45 | 29 |
| device-state | 51 | 51 | 47 | 51 | 46 | 24 | 41 | 29 | 24 |
| merge-combine | 43 | 43 | 38 | 40 | 38 | 27 | 42 | 32 | 23 |
| physical-trajectory | 38 | 38 | 34 | 35 | 33 | 22 | 37 | 27 | 18 |
| appearance-transform | 17 | 17 | 17 | 13 | 16 | 10 | 15 | 11 | **7** |
| liquid-level | 15 | 11 | 15 | 14 | 11 | 12 | 14 | 12 | 7 |
| **optics** | **20** | 13 | 5 | 12 | 11 | **2** | **3** | **2** | **2** |

**`optics` is the fatal one.** Its tracked object *is a light ray*, and 18 of its 20 settings
can only tint that ray to what a dust, haze or water beam plausibly shows — red, yellow, a
little green. Both optics families, **O-18 (refraction) and O-19 (reflection), need red and
blue**, and exactly **three** settings in the whole library carry both: OPTICS-15
(`physics_room_surface_plate_optics`), OPTICS-20 (`scenic_dock_haze_rig`), OPTICS-25
(`dance_studio_mirror_wall_plot`). Two families × 3 variants = 6 slots against 3 domains.
**Deficit 3, and no amount of reshuffling fixes it** — it needs new optics settings whose beam
can legitimately be blue (a dyed-water ray tank, a coloured-gel followspot rig, a laser-level
line, a stained-glass caustic).

### 4.2 Mechanic coverage — the 3× rule

The brief's rule: every class needs at least 3× as many compatible settings as it has
families. Counted on the canonical class after crosswalk, **before** the hue filter:

| class | families | slots needed | settings | 3× rule |
|---|---|---|---|---|
| annotation-marking | 17 | 51 | 60 | pass |
| pick-and-place | 11 | 33 | 55 | pass |
| geometry-drawing | 11 | 33 | 59 | pass |
| route-planning | 9 | 27 | 60 | pass |
| sequence-pattern | 8 | 24 | 63 | pass |
| **appearance-transform** | 7 | **21** | **17** | **FAIL (−4)** |
| set-edit | 7 | 21 | 101 | pass |
| sorting-rearranging | 6 | 18 | 47 | pass |
| merge-combine | 4 | 12 | 43 | pass |
| rotation-alignment | 4 | 12 | 16 | pass (margin 4) |
| device-state | 4 | 12 | 51 | pass |
| physical-trajectory | 3 | 9 | 38 | pass |
| toppling-cascade | 2 | 6 | 13 | pass |
| optics | 2 | 6 | 20 | pass |
| liquid-level | 2 | 6 | 15 | pass |
| chart-diagram-reading | 2 | 6 | 16 | pass |
| occlusion-reveal | 1 | 3 | 14 | pass |

Applying the hue filter and the exclusion-group cap turns two of those passes into failures:

| class | slots needed | **distinct domains that also carry the families' hues** | verdict |
|---|---|---|---|
| appearance-transform | 21 | **15** | **FAIL (−6)** |
| optics | 6 | **3** | **FAIL (−3)** |
| rotation-alignment | 12 | 16 | pass, margin 4 |
| every other class | — | — | pass |

### 4.3 The 3× rule is necessary but not sufficient — the class pools overlap

Fifteen classes pass individually and the campaign still cannot be built, because the pools
are not disjoint. **`geometry-drawing`'s pool is a strict subset of `annotation-marking`'s**
(both are served only by the SELECT catalogue), so the two classes — 28 families, 84 slots —
share **60** settings between them. Enumerating all 2¹⁷ class subsets for Hall's condition,
with the hue filter and the exclusion-group cap applied:

> **Maximal deficiency: 48 slots.**
> The set {annotation-marking, appearance-transform, chart-diagram-reading, geometry-drawing,
> optics, pick-and-place, rotation-alignment, sequence-pattern, set-edit, sorting-rearranging}
> is **75 families = 225 slots**, and the union of everything compatible with any of them is
> **177 distinct domains**.

A max-flow assignment (families → 3 each, settings → 1 each, exclusion groups → 1 each,
hue-compatible edges only) confirms the bound is tight: **252 of 300 slots fillable.**

The cause is visible in one table. Each catalogue is 60 entries; the demand its classes carry
is not:

| catalogue | settings | slots its classes demand | balance | classes it can serve |
|---|---|---|---|---|
| select | 60 | 108 | **−48** | annotation-marking, geometry-drawing, sequence-pattern |
| place | 60 | 84 | **−24** | pick-and-place, rotation-alignment, sorting-rearranging, set-edit |
| read | 60 | 66 | −6 | chart-diagram-reading, device-state, occlusion-reveal, sequence-pattern, set-edit |
| optics | 60 | 51 | +9 | optics, appearance-transform, device-state, merge-combine |
| contact | 60 | 33 | **+27** | toppling-cascade, physical-trajectory, liquid-level, merge-combine |
| route | 60 | 27 | **+33** | route-planning |

**13 of the 17 classes are sole-sourced from one catalogue**: annotation-marking and
geometry-drawing from select; pick-and-place, sorting-rearranging and rotation-alignment from
place; optics and appearance-transform from optics; route-planning from route;
physical-trajectory, toppling-cascade and liquid-level from contact; chart-diagram-reading and
occlusion-reveal from read. Sixty settings each was a fair split of the *authoring* work and
an unfair split of the *campaign*: ROUTE's 60 settings chase 27 slots while SELECT's 60 chase
108.

### 4.4 What closes the gap

Two levers, and they do not fully substitute for each other.

**(a) Widen the crosswalk, at a documented cost.** Two widenings are defensible on the
catalogues' own text:

- `annotation-marking` + `geometry-drawing` admit **any setting that declares a
  `mark_carriers`**. 120 settings do (all 60 select *and* all 60 read) — read's own header
  defines `mark_carrier` as "the physical identity of the answer stroke, for `mark`-kind
  families". This lifts the joint pool from 60 to 120 for 84 slots.
- `appearance-transform` admits `pattern-continuation` and `state-change-sequence`: all three
  stage a row of like objects in two states with one slot open, which is the analogy layout
  the class needs.

Measured effect (max flow, all constraints): **252 → 260 of 300.** Both widenings together
still leave 40 slots unfilled, and each admitted setting needs a desk check — a READ setting
is built around a *quantity* read with motion, not a static arrangement whose discriminating
property survives natural materials, and `pattern-continuation` was never written against the
"the example pair must read as an example pair" constraint. **Widening alone does not close
the gap.**

**(b) Author more settings where the deficit is, not more settings.** The minimum new work,
if the conservative crosswalk is kept:

| target | new settings | why |
|---|---|---|
| annotation-marking / geometry-drawing (select-flavoured) | **~24** | 28 families, 84 slots, 60 domains; static arrangements whose discriminating property survives natural materials |
| pick-and-place / sorting-rearranging / rotation-alignment (place-flavoured) | **~12** | 21 families, 63 slots, 60 domains before the hue filter |
| appearance-transform | **~6** | 7 families, 21 slots, 15 hue-compatible domains |
| optics, carrying a blue ray honestly | **~3** | both families need red **and** blue; only 3 domains can |
| **total** | **~45** | |

The surplus is the funding: **CONTACT and ROUTE hold 120 settings against 60 slots.** Sixty of
those are already written to the full design standard and could be re-staged for the
static-answer classes at far less cost than authoring from nothing — a curling sheet, a
records-store aisle or a piste is perfectly capable of hosting a static arrangement plus a
drawn mark; it simply was not written that way.

**Also raise the hue floor while doing it.** Any new setting should carry all seven hues, and
the ~45 should be chosen from manufactured-goods domains (dyed plastics, powder coat, lacquer,
anodising, confectionery colour, textile dye) so cyan and magenta rise from 70%/76% toward the
level red and yellow already hold.

---

## 5. Verdict

**No — not as merged.** The library is large (360 settings, 360 unique domain tags, 343
pairwise-distinct domains after collapsing 15 cosmetic-duplicate groups) and it is genuinely
diverse in staging character. But **300 pairwise-distinct domains cannot be assigned: the
ceiling is 252**, with a certified Hall deficiency of 48 slots concentrated in the
static-answer block (annotation-marking + geometry-drawing, 84 slots against 60 domains),
the placement block (63 against 60), `appearance-transform` (21 against 15) and `optics`
(6 against 3).

The shortfall is one of **proportion, not volume**. 120 settings sit in CONTACT and ROUTE
against 60 slots, while SELECT is 48 short. Closing it needs roughly **45 further settings
aimed at the deficit classes** — or ~24 re-staged from the surplus — plus a decision on
whether the READ catalogue's `mark_carriers` settings are admitted to the two static classes
(worth 8 slots, and it needs a desk check per setting, not a blanket rule).

**Do not start the 300-variant plan against this library as it stands.** Two of its
seventeen classes cannot supply three distinct variants for their own families under any
assignment, so a planner working family by family will get most of the way through and then
find `optics` and `appearance-transform` unsatisfiable.

### Hard blocks, in priority order

1. **`optics` — 3 domains for 6 slots.** O-18 and O-19 both need a red *and* a blue ray;
   only OPTICS-15, OPTICS-20, OPTICS-25 can carry both. Needs 3+ new optics settings with an
   honestly blue ray.
2. **`appearance-transform` — 15 hue-compatible domains for 21 slots.** Fails the 3× rule
   outright (17 settings, 21 needed) and again after the hue filter.
3. **annotation-marking + geometry-drawing — 60 domains for 84 slots**, sole-sourced from
   SELECT. The largest single deficit (24) and the one that decides the campaign, since these
   two classes are 28 of the 100 families.
4. **cyan at 70% and magenta at 76%**, and only 61% of settings carrying all seven — against
   19 families that need all seven.

### What was already fixed here

- 1 `domain_tag` collision renamed (`ROUTE-17` → `carriageway_taper_cone_run`).
- 15 cosmetic-duplicate groups found and made machine-enforceable (at most one member per
  campaign); 10 shared-apparatus groups flagged as advisory.
- The 31-label staging vocabulary bound to the 17 canonical mechanic classes, without which
  no setting could be selected by family at all.
- Four divergent colour conventions normalised to one, so `hues_supported` is now a
  computable filter rather than four prose side-channels.
