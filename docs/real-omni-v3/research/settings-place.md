# Setting library - Placement & manipulation

**60 natural staging concepts for the mechanic classes `pick-and-place`, `sorting-ordering`, `rotation-alignment`, `packing-fitting` and `swap-and-reorder`.** Machine-readable twin: [`settings-place.json`](settings-place.json) - this page is rendered from that file, so the two cannot disagree.

Written for the `real-omni-v3` campaign against [`gates-rulebook.md`](gates-rulebook.md) (what the pipeline enforces), [`design-character-standard.md`](design-character-standard.md) (the construction-detail bar), [`real-object-vocabulary.md`](real-object-vocabulary.md) (the nouns), [`answer-preservation-traps.md`](answer-preservation-traps.md) (T1-T32) and [`prior-campaign-diagnosis.md`](prior-campaign-diagnosis.md) (the banned and overused list). Object character is calibrated against the local design gallery at `http://127.0.0.1:8766/index.html` - a **design** reference for construction detail, not a photographic reference and not a list of scenes to copy.

A setting is not a variant spec. It supplies the `scene`, `camera` and `ground` strings and the per-element `real` material for a family plan; the family's own hues, counts, positions and motion still come from that family's five samples, and every setting must be re-checked against them before use. Nothing here is measured: this is art direction chosen to satisfy the gates, not evidence that richer staging scores better.

## How to read an entry

| field | what it is for |
|---|---|
| `activity` | the real human activity that explains the arrangement - design-brief clause 5 |
| `camera` | one of the three legal values; a metric answer (size, length, angle) needs `from directly above` (T20) |
| `surface` / `surround` / `lighting` | the `ground` and `scene` strings - clauses 6 and 7 |
| `object_class` / `construction_features` / `materials` / `use_marks` | the element `real` text - clauses 1-4 |
| `props` | 3-6 context-band objects, each with a reason to exist and a placement OUTSIDE the task envelope (RULE 9.3) |
| `colour_carriers` | how each saturated hue is carried naturally here |
| `hues_unavailable` | hues this domain genuinely cannot carry - a hard filter, not a caveat |
| `fit_conditions` | when NOT to use this setting |
| `answer_risks` | the traps that apply, by number |

## Diversity ledger

- **60 settings**, 23 outdoor / 37 indoor, on **57 distinct working surfaces**.
- Archetype spread: retail/warehouse/industrial 16, sports/game 10, craft/trade 9, street/vehicle 8, kitchen/food 7, kitchen/food/domestic 6, arts/performance 1, hobby/domestic 1, leisure/outdoor 1, institutional 1.
- Camera spread: from directly above 34, from the side at eye level 14, from a low three-quarter angle 12.
- Class coverage (settings are multi-class): `packing-fitting` 40, `pick-and-place` 50, `rotation-alignment` 16, `sorting-ordering` 41, `swap-and-reorder` 18.
- Hue support: red 60, orange 60, yellow 60, green 59, cyan 54, blue 58, magenta 53 of 60.
- Primary-surface head nouns - the prior campaign's collapse point, capped at two each: table 1, desk 0, board 1, bench 1, counter 0, tray 2, panel 0, mat 0.
- Wood as the active object's material: 5 of 60 (the prior campaign turned 34% of its task objects into 'wooden' something).
- No entry reuses a `domain_tag` from `outputs/analysis/natural_variants_used.json`, none uses a term from the banned list, and no `domain_tag` or scene name collides with the five sibling libraries in this directory.

Against the quota table in `prior-campaign-diagnosis.md`. The floors are for all 300 v3 stagings; this library is one of six, so a fair share is a fifth of each floor:

| axis | prior campaign | v3 floor (300) | fair share (60) | this library |
|---|---|---|---|---|
| outdoor / natural light | 0 / 201 | 40 | 8 | **23** |
| kitchen / food / domestic | 4 / 201 | 30 | 6 | **14** |
| sports / game / play | 1 / 201 | 20 | 4 | **11** |
| street / vehicle / transport | 0 / 201 | 20 | 4 | **8** |
| retail / warehouse / industrial | 1 / 201 | 20 | 4 | **16** |
| object named by subtype | 1 / 201 | 300 | 60 | **60** |
| construction features named | 3 / 201 | 300 | 60 | **60** (>= 4 each, spanning >= 3 feature kinds) |
| use marks named | 3 / 253 | 300 | 60 | **60** (2-3 each, every one sited) |
| lighting direction named | 1 / 201 | 300 | 60 | **60** |

Two entries are deliberately narrow and should be read as filters rather than options: **PLACE-24** (pigmented concrete pavers) carries only red, orange and yellow, and **PLACE-43** / **PLACE-45** / **PLACE-57** (architectural ceramic and brick) carry no magenta at all. Their `hues_unavailable` blocks disqualify a family outright rather than inviting a workaround.

## Choosing three of these for one family

The design reference's sibling rule is the acceptance test: **show three unlabelled first frames and a reader must be able to name three different activities** - not three colours, three surfaces or three words for the same box. Pick entries that differ simultaneously on active object class, construction, working surface, surrounding envelope and context props; lighting may reinforce the separation but may never carry it. Worked triples from this library:

- **pick-and-place onto marked targets:** PLACE-07 training-pitch marker discs / PLACE-11 car-park bays / PLACE-51 sterile-services kit foam. A rubber disc on turf, a painted steel car on concrete, an anodised instrument in foam.
- **sorting by a graded property:** PLACE-04 change plates by diameter / PLACE-18 quay fish crates by size / PLACE-53 ski-hire boots by shell length.
- **rotation in place:** PLACE-31 preserving-jar bands / PLACE-47 riddling pupitre / PLACE-49 valve-skid lever handles - three different rotation cues (painted stripe, chalk stripe, moulded lever) and three different reasons to turn.
- **packing into an exact aperture:** PLACE-28 praline box insert / PLACE-41 mosaic lacuna / PLACE-46 hive frame rebate.
- **swap and reorder in a bounded grid:** PLACE-15 puzzle-parking pallets / PLACE-54 station lockers / PLACE-60 bottle-shop crate wall.
- **viewpoint change (O-55 only):** PLACE-55 brewery yard crate stack / PLACE-56 nursery block tower / PLACE-57 kiln-car brick setting - all three are irregular cuboid assemblies with a background that shows parallax, which is what separates a camera orbit from a turntable.

Four standing cautions when a family is bound to a setting, all traceable to a measurement upstream:

1. **Read all five samples' hues first** (`outputs/analysis/bench500_abstract_summary/<FAMILY>.json`). A setting whose `hues_unavailable` block names a hue the family carries is disqualified, not adjustable.
2. **The ground must sit at least 25 OpenCV hue units from every tracked hue** (PROHIBITION 4). Several entries here own a hue - turf owns green, the card cloth owns burgundy, foliage owns green in every horticultural entry - and each says so in its `fit_conditions`.
3. **Only three strings reach a model** (RULE 1.1). Construction detail belongs in `elements[].real`; activity, surface, props and lighting belong in `scene` and `ground`. Detail written anywhere else is dead text.
4. **Richer prompts buy domain appearance, not trajectory fidelity.** The 176-clip archive measured context-rich staging highest on domain appearance (3.96 against a 3.62 mean) and no better on initial, final or trajectory. Nothing in this library rescues a family that fails the motion gate.

## Index

| id | name | classes | camera | environment | surface | domain_tag |
|---|---|---|---|---|---|---|
| PLACE-01 | Theatre props table pre-set | pick-and-place, sorting-ordering, packing-fitting | from directly above | indoor | props table | `props_table_taped_outlines` |
| PLACE-02 | Seafront deck shuffleboard court | pick-and-place, sorting-ordering, swap-and-reorder | from directly above | outdoor | court | `shuffleboard_deck_court` |
| PLACE-03 | Showjumping arena poles and cups | pick-and-place, packing-fitting | from a low three-quarter angle | outdoor | sand arena | `showjump_sand_arena` |
| PLACE-04 | Weightlifting platform change plates | sorting-ordering, packing-fitting | from directly above | indoor | platform | `lifting_platform_plates` |
| PLACE-05 | Bouldering wall route setting | pick-and-place, rotation-alignment | from the side at eye level | indoor | wall | `bouldering_hold_wall` |
| PLACE-06 | Boathouse blade rack | sorting-ordering, pick-and-place | from the side at eye level | indoor | rack | `boathouse_blade_rack` |
| PLACE-07 | Training-pitch marker grid | pick-and-place, swap-and-reorder, sorting-ordering | from directly above | outdoor | pitch | `turf_marker_discs` |
| PLACE-08 | Fairground quoits pitch | pick-and-place, rotation-alignment, packing-fitting | from directly above | outdoor | stall floor | `fairground_quoits_pitch` |
| PLACE-09 | Card-room chip fill | sorting-ordering, pick-and-place, packing-fitting | from directly above | indoor | cloth | `baize_chip_fill` |
| PLACE-10 | Mahjong parlour wall | swap-and-reorder, sorting-ordering, pick-and-place | from directly above | indoor | cloth | `mahjong_wall_cloth` |
| PLACE-11 | Car-park deck bays | pick-and-place, packing-fitting, sorting-ordering | from directly above | outdoor | deck | `car_park_deck_bays` |
| PLACE-12 | Container terminal stack | pick-and-place, packing-fitting, sorting-ordering | from directly above | outdoor | hardstanding | `container_stack_yard` |
| PLACE-13 | Hump-yard wagon sorting | sorting-ordering, swap-and-reorder, pick-and-place | from directly above | outdoor | sidings | `hump_yard_sidings` |
| PLACE-14 | Cycle-share docking rank | pick-and-place, packing-fitting, swap-and-reorder | from a low three-quarter angle | outdoor | footway | `cycle_dock_rank` |
| PLACE-15 | Puzzle-parking pallet shuffle | swap-and-reorder, pick-and-place | from the side at eye level | indoor | pallet grid | `puzzle_parking_grid` |
| PLACE-16 | Car-transporter deck load | packing-fitting, sorting-ordering, pick-and-place | from a low three-quarter angle | outdoor | transporter deck | `transporter_deck_load` |
| PLACE-17 | Baggage make-up carts | pick-and-place, sorting-ordering, packing-fitting | from a low three-quarter angle | indoor | cart deck | `baggage_makeup_carts` |
| PLACE-18 | Harbour quay fish crates | sorting-ordering, packing-fitting, pick-and-place | from directly above | outdoor | quay setts | `quay_fish_crates` |
| PLACE-19 | Model-railway fiddle-yard traverser | swap-and-reorder, pick-and-place, sorting-ordering | from directly above | indoor | trackbed | `fiddle_yard_traverser` |
| PLACE-20 | Warehouse gravity-lane totes | pick-and-place, packing-fitting, sorting-ordering | from the side at eye level | indoor | roller lanes | `gravity_lane_totes` |
| PLACE-21 | Conveyor-belt sushi service | sorting-ordering, pick-and-place, swap-and-reorder | from the side at eye level | indoor | belt | `kaiten_belt_plates` |
| PLACE-22 | Dairy crate loading dock | sorting-ordering, swap-and-reorder, packing-fitting | from a low three-quarter angle | outdoor | apron | `dairy_crate_dock` |
| PLACE-23 | Nursery gravel pot beds | sorting-ordering, pick-and-place, packing-fitting | from directly above | outdoor | gravel bed | `nursery_gravel_pots` |
| PLACE-24 | Builder's merchant paver pallet | packing-fitting, pick-and-place, swap-and-reorder | from directly above | outdoor | pallet | `paver_pallet_bond` |
| PLACE-25 | Recycling picking-line chutes | sorting-ordering, pick-and-place | from a low three-quarter angle | indoor | belt | `mrf_picking_belt` |
| PLACE-26 | Fixings-shop bin wall | pick-and-place, sorting-ordering, packing-fitting | from the side at eye level | indoor | bin wall | `fixings_bin_wall` |
| PLACE-27 | Die-cut blank skid at a box maker | packing-fitting, sorting-ordering, pick-and-place | from directly above | indoor | skid | `diecut_blank_skid` |
| PLACE-28 | Chocolatier's boxing insert | packing-fitting, pick-and-place, sorting-ordering | from directly above | indoor | box insert | `praline_box_insert` |
| PLACE-29 | Patisserie macaron sheet | sorting-ordering, pick-and-place | from directly above | indoor | baking sheet | `macaron_perforated_sheet` |
| PLACE-30 | Gelateria lolly-mould rack | packing-fitting, pick-and-place, sorting-ordering | from directly above | indoor | mould rack | `lolly_mould_rack` |
| PLACE-31 | Preserving kitchen lid quarter-turn | rotation-alignment | from directly above | indoor | worktop | `preserve_lid_quarter_turn` |
| PLACE-32 | Cheese cave turning shelves | rotation-alignment, sorting-ordering, pick-and-place | from a low three-quarter angle | indoor | plank shelf | `cheese_cave_planks` |
| PLACE-33 | Cake-decorating banding wheel | rotation-alignment | from directly above | indoor | wheel head | `cake_banding_wheel` |
| PLACE-34 | Beach-hire deckchair row | pick-and-place, sorting-ordering, packing-fitting | from a low three-quarter angle | outdoor | shingle terrace | `deckchair_hire_shingle` |
| PLACE-35 | Bento compartment packing | packing-fitting, pick-and-place, sorting-ordering | from directly above | indoor | tray | `bento_compartments` |
| PLACE-36 | Butler-sink dish rack | sorting-ordering, packing-fitting, pick-and-place | from the side at eye level | indoor | dish rack | `dish_rack_slots` |
| PLACE-37 | Windowsill propagator modules | pick-and-place, swap-and-reorder, packing-fitting | from directly above | indoor | tray | `windowsill_module_cells` |
| PLACE-38 | Watercolour half-pan palette | packing-fitting, sorting-ordering, pick-and-place, swap-and-reorder | from directly above | indoor | palette box | `halfpan_palette_box` |
| PLACE-39 | Tailor's lay-planning felt | packing-fitting, pick-and-place, rotation-alignment | from directly above | indoor | felt | `lay_plan_felt` |
| PLACE-40 | Stained-glass cartoon bed | packing-fitting, rotation-alignment, pick-and-place | from directly above | indoor | lay-up bed | `glass_came_cartoon` |
| PLACE-41 | Terrace mosaic lacuna repair | packing-fitting, pick-and-place, sorting-ordering | from directly above | outdoor | pavement | `terrace_mosaic_lacuna` |
| PLACE-42 | Workshop tool shadow wall | pick-and-place, sorting-ordering, swap-and-reorder | from the side at eye level | indoor | shadow board | `shadow_board_tool_wall` |
| PLACE-43 | Glazed pantile roof course | packing-fitting, sorting-ordering, pick-and-place | from a low three-quarter angle | outdoor | roof slope | `pantile_roof_course` |
| PLACE-44 | Encaustic tile floor bay | packing-fitting, swap-and-reorder, pick-and-place, rotation-alignment | from directly above | indoor | floor bay | `encaustic_floor_bay` |
| PLACE-45 | Garden wall brick course | pick-and-place, packing-fitting, sorting-ordering | from the side at eye level | outdoor | wall head | `garden_wall_course` |
| PLACE-46 | Apiary brood-frame rebate | packing-fitting, sorting-ordering, pick-and-place | from directly above | outdoor | hive rebate | `apiary_frame_rebate` |
| PLACE-47 | Winery riddling pupitre | rotation-alignment | from the side at eye level | indoor | pupitre | `riddling_pupitre` |
| PLACE-48 | Polytunnel irrigation elbows | rotation-alignment, packing-fitting, pick-and-place | from directly above | outdoor | gravel path | `polytunnel_elbow_manifold` |
| PLACE-49 | Valve-skid quarter-turn check | rotation-alignment | from directly above | outdoor | grating | `valve_skid_grating` |
| PLACE-50 | Canal lock gate beam | rotation-alignment | from directly above | outdoor | coping | `lock_gate_beam` |
| PLACE-51 | Sterile-services kit foam | packing-fitting, pick-and-place, sorting-ordering | from directly above | indoor | foam insert | `kit_foam_pockets` |
| PLACE-52 | Dive-boat cylinder rack | packing-fitting, sorting-ordering, pick-and-place | from the side at eye level | outdoor | gunwale rack | `dive_cylinder_rack` |
| PLACE-53 | Ski-hire boot size run | sorting-ordering, swap-and-reorder, pick-and-place | from the side at eye level | indoor | drying rail | `ski_boot_size_run` |
| PLACE-54 | Station left-luggage lockers | swap-and-reorder, pick-and-place, packing-fitting | from the side at eye level | indoor | locker bank | `leftluggage_locker_grid` |
| PLACE-55 | Brewery yard crate stack | rotation-alignment, packing-fitting, sorting-ordering | from a low three-quarter angle | outdoor | yard setts | `brewery_crate_stack` |
| PLACE-56 | Nursery carpet block tower | rotation-alignment, pick-and-place, packing-fitting | from a low three-quarter angle | indoor | carpet | `nursery_block_tower` |
| PLACE-57 | Brickworks kiln-car stack | rotation-alignment, packing-fitting, sorting-ordering | from a low three-quarter angle | indoor | kiln-car deck | `kiln_car_brick_stack` |
| PLACE-58 | Playroom rug toy-railway loop | rotation-alignment, packing-fitting, pick-and-place | from directly above | indoor | rug | `playroom_rail_loop` |
| PLACE-59 | Greenhouse rolling-bench shift | swap-and-reorder, pick-and-place, sorting-ordering | from directly above | indoor | bench top | `rolling_bench_shift` |
| PLACE-60 | Bottle-shop crate wall | swap-and-reorder, sorting-ordering, packing-fitting | from the side at eye level | indoor | crate wall | `bottle_crate_wall` |

---

## PLACE-01 - Theatre props table pre-set

`props_table_taped_outlines` · **pick-and-place, sorting-ordering, packing-fitting** · from directly above · indoor · arts/performance · surface: props table

**Activity.** the pre-set check before curtain: every hand prop is returned to its own taped outline on the props table so the stage manager can see at a glance that the show is complete.

**Surface.** a props table topped with black wool serge and marked out in narrow white spike tape: each outline is a taped silhouette of the prop that belongs in it, the serge wholly matte and swallowing every highlight, the tape edges lifting slightly where they have been peeled and re-laid, and one outline's tape yellowed from an earlier production.

**Surround.** a theatre wing: a flight case with its lid shut standing against the back wall, a cable run taped down along the floor, a tallescope leg cropped at one edge, and the dark depth of the wing with a faint spill of stage light beyond.

**Lighting.** a low blue work light from above plus a small warm running light at the table's edge; the brief must specify the working light as neutral white over the table itself so the props read at their true hue while the wing behind stays dark.

**Active object.** a hand prop with a strong silhouette - an enamelled tin cup 90 mm tall, a lacquered fan 220 mm folded, a dyed leather pouch 140 mm across.

**Construction features.**
- a rolled rim and a spot-welded handle loop on the tin cup, with the enamel chipped through to dark steel at the rim
- riveted fan ribs with a pivot washer and a visible glued paper joint along each fold
- a saddle-stitched seam around the pouch with a waxed thread and a punched hole line
- a turned wooden finial on the fan's guard, with a lathe step visible at its shoulder
- a stamped base ring on the cup that keeps it standing square on the serge

**Materials.** vitreous enamel with a semi-gloss that reads as a broad soft sweep, lacquered paper that is nearly matte, and vegetable-tanned leather with a waxy sheen - three different light responses against a serge that reflects nothing at all, which is why a props table is the highest-contrast hue ground in this library.

**Use marks.**
- enamel chipped through at the cup's rim where it is picked up every night
- a softened, slightly furred fold on the fan's outermost leaf, the one always opened first
- a darkened handling patch on the pouch's flap, away from its stitched outline

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a flight case with the lid shut | props travel and are stored in it | against the back wall at the top of frame, beyond the table |
| a torch lying with its beam off | the stage manager checks the table in the dark | on the table's outer margin at the bottom edge, outside every outline |
| a roll of spike tape on a hook | outlines are re-taped between shows | on the wall at the right edge, off the table |
| a running-order clip with the written face turned to the wall | the pre-set is worked from a list | hooked at the far left, writing hidden |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-enamelled tin prop - stage props are chosen and painted for visibility, so full saturation is normal |
| orange | an orange lacquered fan |
| yellow | a yellow dyed-leather pouch |
| green | a green enamelled prop |
| cyan | a turquoise enamelled prop - vitreous enamel reaches a true turquoise |
| blue | a blue lacquered prop |
| magenta | a magenta dyed-silk prop |

**Fit conditions.** The taped outline is a target that reads as a target before it is filled, which is exactly what the placement families need. Use only where the abstract's targets are shaped outlines; if the abstract's targets are plain markers, use a setting whose targets are plain. The serge is black, so every tracked element must be saturated or it vanishes. Not for stacking or contact families.

**Answer risks.**
- T29 - a silhouette outline tells the viewer which prop belongs in it; that is faithful where the abstract also shows shape-matched outlines, and a leak everywhere else - check the abstract before choosing this setting
- T30 - a black serge ground is unforgiving: any prop that is not strongly saturated will be untrackable, so no neutral or metallic props may be tracked
- T25 - theatre wings are lit blue; specify the working light over the table as neutral white or every hue reading shifts
- T23 - the taped outlines are the task envelope; case, torch, tape roll and clip stay on the table's outer margin or off it entirely

---

## PLACE-02 - Seafront deck shuffleboard court

`shuffleboard_deck_court` · **pick-and-place, sorting-ordering, swap-and-reorder** · from directly above · outdoor · sports/game · surface: court

**Activity.** a promenade shuffleboard game part played: discs already pushed lie in the scoring triangle while the next is sent down the court.

**Surface.** a painted concrete shuffleboard court, pale sand-grey and dusted with silicone wax beads so it reads as a fine sparkling grit rather than a polish; the painted triangle and its dividing lines are worn thin where feet cross at the head of the court, and a hairline crack filled with slightly greyer mortar runs across one corner.

**Surround.** a seafront promenade: a low painted railing along the top of frame, a strip of clipped municipal grass beyond it, and the shadow of a lamp standard falling on the grass but never onto the court.

**Lighting.** open overcast daylight from high and slightly behind camera, giving broad soft shadows that stay attached under each disc, with no hard sun edge that could read as a second object.

**Active object.** a regulation shuffleboard disc, 152 mm diameter and 25 mm thick: a moulded polymer cap over a weighted core.

**Construction features.**
- a chamfered lower edge that stops the disc digging in, showing as a bright ring in raking light
- a recessed top face inside a raised outer rim, so the colour sits in a shallow dish
- a moulded stacking chamfer underneath that matches the rim above
- a fine concentric turning groove across the cap face left by the moulding tool
- a dense hidden core that shows as a thin darker line at the cap-to-base joint

**Materials.** hard semi-gloss polymer over a weighted composite core; the cap holds its hue evenly because the face is almost flat to camera, and the wax under it throws a fine sparkle that never collects into a highlight.

**Use marks.**
- a scuffed crescent on the leading edge of each disc where it has struck another
- wax build-up caught in the lower chamfer of the discs that have travelled furthest
- a paler polished band on the court where discs repeatedly come to rest

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| two cue tangs leaning on the railing | players set them down between shots | along the top edge, heads entirely outside the painted court |
| a wax shaker with a perforated cap | the court is re-waxed between games | on the grass strip top-right, off the concrete |
| a rope-barrier post base | the court is roped off from the promenade walk | bottom-left corner, outside the court edge line |
| a slatted timber bench end | spectators sit at the head of the court | cropped at the left edge, well clear of the scoring triangle |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the standard red set of discs, a moulded cap colour |
| orange | an orange set, the usual third colour in a four-colour box |
| yellow | a yellow set from the second box |
| green | a green set from a mixed club box, and the mown grass beyond the court |
| cyan | a turquoise set - moulded polymer discs are dyed, so a true turquoise is honest |
| blue | a blue set, and the blue-painted promenade railing |
| magenta | a magenta set from the same dyed-polymer range |

**Fit conditions.** Only for families whose movers translate in straight lines without rotating; a spinning disc reads as a different sport. Not where more than about six movers must stay distinguishable, since the court narrows and discs begin to touch. Not for families needing a rail rebound - the court has no cushions.

**Answer risks.**
- T23 - the scoring triangle IS the task envelope; railing, tangs and bench stay outside it and no shadow falls across it
- T24 - a club box holds several discs of one colour; state the exact count of each hue and that no spare of a tracked colour is anywhere in frame
- T12 - real discs slide and can gently rotate; for a no-spin family, state that each disc keeps its orientation, which a flat waxed disc does convincingly
- T29 - the polished stopping band in the wax must not coincide with the answer position, or the court shows the answer

---

## PLACE-03 - Showjumping arena poles and cups

`showjump_sand_arena` · **pick-and-place, packing-fitting** · from a low three-quarter angle · outdoor · sports/game · surface: sand arena

**Activity.** a course builder setting a practice fence: painted poles are carried to the wing cups and seated at marked heights before the class.

**Surface.** a silica sand and fibre arena surface, warm pale grey where dry and a shade darker in the harrowed bands, raked into fine parallel corrugations that hold their own micro-shadow; half-raked hoofprints from the previous class leave crescent scars near the track.

**Surround.** a rural equestrian centre: post-and-rail fencing along the far side, a striped judging-hut roof beyond it, a row of spare wing standards stacked at the arena edge, and open sky above the fence line.

**Lighting.** late-afternoon sun from the left at a low angle, raking across the sand so both the rake lines and the pole cylinders read in relief, each pole's shadow falling clear of the next fence.

**Active object.** a wooden showjump pole, 3.0 m long and 100 mm in diameter, seated in a pair of pressed-steel track cups on two wing standards.

**Construction features.**
- a turned cylinder with slightly domed sawn ends showing end grain inside a painted cap
- painted barber bands wrapped at intervals along the length, each with a visible masking edge
- a pressed steel track cup with a rolled lip and a flat tongue that drops into the wing slot
- a wing standard with a ladder of punched slots and a stamped step at each cup height
- a steel foot plate under each wing, bedded into the sand with a raised toe

**Materials.** closed-grain painted softwood with a satin exterior paint that holds its hue under low sun; powder-coated cups stay semi-matte and never flare; the sand behind is wholly diffuse and reads as a neutral field.

**Use marks.**
- paint chipped to bare wood on the upper surface of each pole where hooves have rubbed
- bright polished steel inside each cup's rolled lip where poles are dropped in and lifted out
- a shallow sand hollow at each wing foot where horses have landed repeatedly

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a spare pair of cups hooked over a wing rail | the builder carries spares while setting heights | on the wing at the right edge, above and behind the pole line |
| a course-plan clipboard lying face down on a pole stack | the builder works to a plan | on the stack at far left, written side hidden |
| a wheeled pole trolley | poles are moved around the arena on it | beyond the fence line at top of frame, outside the working area |
| a filler plank leaning against a wing | fillers are staged beside the fence they belong to | far right, outside the span between the two wings |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pole band - showjump poles are painted in fully saturated primaries by convention |
| orange | an orange pole band and orange plastic ground-line markers |
| yellow | a yellow pole band, the commonest single colour in a jump set |
| green | a green pole band, plus the fence-line grass beyond the arena |
| cyan | a turquoise band, available in paint but uncommon; name it explicitly or drop cyan here |
| blue | a blue pole band and blue-painted wing uprights |
| magenta | a magenta band from a modern coloured set - exterior paint spans the gamut |

**Fit conditions.** A three-quarter camera makes this unusable for any family whose answer is a metric comparison of size, length or angle. Use only where the answer is a placement, a seat into a cup, or an event order. Not for families whose mover slides along the ground - a pole on sand is carried and set, never slid.

**Answer risks.**
- T20 - the low three-quarter view foreshortens the 3 m poles badly; never use it for sort-by-length or largest-angle families
- T14 - a pole rests only in a cup or on the sand; any pasted endpoint must be in a cup or on the ground, never hovering against a wing
- T23 - the span between the two wings is the task envelope; trolley, spare cups and filler stay outside it
- T32 - a 3 m pole beside a 1.4 m wing fixes the scale anchor; no prop may contradict it

---

## PLACE-04 - Weightlifting platform change plates

`lifting_platform_plates` · **sorting-ordering, packing-fitting** · from directly above · indoor · sports/game · surface: platform

**Activity.** a bar being loaded for a warm-up set: colour-coded change plates are laid out in descending diameter beside the lifting area before they go on the sleeve.

**Surface.** a competition lifting platform - a centre field of oiled hardwood strips flanked by two bands of black rubber crumb tile; the timber is a warm satin with strip joints running one way, the crumb tile wholly matte with a fine speckle, the centre scuffed pale where bars are dropped and a dark ring of rubber dust settled at the tile joint.

**Surround.** a club training hall: a vertical bar holder against the far wall, a chalk bowl on a stand, taped floor lines marking the platform boundary, and a mirrored wall deliberately turned away from camera so nothing doubles.

**Lighting.** cool daylight from a high side window falling at about forty-five degrees, hard enough for each plate's raised hub to cast legible relief and soft enough that no rim flares.

**Active object.** a rubber-coated change plate: 2.5 kg at 190 mm diameter, 1.25 kg at 160 mm, 5 kg at 228 mm, each 25-30 mm thick with a 50.4 mm bore.

**Construction features.**
- a stainless bore insert pressed into the rubber body, leaving a bright annulus at the hub
- a raised hub boss standing 8 mm proud of the plate face with a step down to the rim
- three moulded grip notches cut into the rim around the circumference
- a chamfered rim edge with a visible mould parting line running around it
- a flat contact face on the reverse so the plate stands or stacks square

**Materials.** dense moulded rubber with a matte, slightly chalky finish that holds its colour flat across the whole face - the most hue-stable object in this library - against the specular ring of the steel bore insert.

**Use marks.**
- chalk dust ground into the grip notches of the most-used plates
- a bright wear ring on the steel bore where it slides on and off the sleeve
- a flattened, slightly polished arc on one rim where a plate has been stood on edge and rolled

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a pair of spring collars | they hold plates on the sleeve | top-right corner of the timber, well clear of the plate row |
| a chalk bowl on a low stand | lifters chalk between sets | cropped at the left edge, on the rubber band outside the centre |
| a rolled lifting belt | the lifter's kit sits beside the platform | bottom-left corner on the rubber tile |
| a bar brush across a jerk-block corner | knurling is cleaned between sessions | top-left, off the timber |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the 25 kg red of the international weight code, carried here by a red change plate from the same coded range |
| orange | an orange fractional plate - the code continues into the fractionals |
| yellow | the 15 kg yellow |
| green | the 10 kg green |
| blue | the 20 kg blue of the same code |
| magenta | a magenta plate from a commercial training range rather than the competition code; say so in the brief |

*Cannot be carried here: **cyan** - unavailable - no weight code assigns cyan and no major maker moulds one; do not stage a cyan element here.*

**Fit conditions.** Ideal where the graded property is diameter and the answer is an order, because the code gives each size a different colour for a real reason. Wrong where many identical objects are needed. Wrong for rotation families: a plate is rotationally symmetric apart from three notches.

**Answer risks.**
- T29 - the weight code correlates colour with diameter; if the family's answer IS the size order, this setting hands it over. Use only where the answer is placement or fit, or break the code deliberately and say so
- T18 - three grip notches give threefold symmetry; never use a plate for a rotation-angle family
- T24 - a gym floor is full of matching plates; state that exactly one plate of each colour is in frame and the rack behind carries none
- T20 - keep the camera directly above, because plate diameter is the graded quantity

---

## PLACE-05 - Bouldering wall route setting

`bouldering_hold_wall` · **pick-and-place, rotation-alignment** · from the side at eye level · indoor · sports/game · surface: wall

**Activity.** a setter fixing a new problem: holds are bolted to the t-nut grid, each turned to the orientation the move needs before the bolt is driven home.

**Surface.** a resin-coated plywood climbing wall standing vertical and square to camera, its face a fine sand-textured grey that kills every highlight; the t-nut grid shows as a regular field of small dark holes, and chalk has built into a pale bloom below the most-used holds.

**Surround.** a bouldering gym: a timber volume corner cropped at one edge, thick crash matting filling the bottom of frame, a brush rail on the wall beyond the working area, and roof trusses soft-focused above.

**Lighting.** flat cool ceiling wash straight onto the wall face, deliberately shadowless so the holds' own moulded relief carries the form and the saturated resin colours read true.

**Active object.** a moulded polyurethane climbing hold: a 120 mm incut crimp with a 12 mm bolt bore, with 90 mm and 160 mm siblings from the same shape family.

**Construction features.**
- a countersunk bolt bore with a machined seat for the cap head, set off-centre so the hold has a declared orientation
- an incut lip with a rolled radius on top and a sharp undercut beneath
- a screw-on lug boss at the tail that stops the hold spinning once set
- a dished back face that mates flat to the plywood, showing a thin shadow line all round
- a moulded texture field on the gripping surface that stops short of the lip, leaving a smooth band

**Materials.** pigmented polyurethane with a satin sand texture; the colour runs all the way through, so a chipped edge shows the same hue and the whole hold holds one flat value from any angle - excellent for hue gating.

**Use marks.**
- chalk packed into the texture immediately under the incut lip where fingers load it
- a polished smear on the top radius of the most-used hold, texture worn flat
- a bright rub arc on the plywood at one corner of a hold's footprint where it has been rotated against the wall

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hold brush hooked on the rail | setters clean chalk off the holds | on the wall at far right, above the working grid |
| an impact driver lying on the matting | it drives the bolts | bottom edge on the crash mat, below every hold |
| a bucket of bolts and washers | the setter draws fixings from it | bottom-left on the matting, outside the hold field |
| a volume's plywood corner | volumes are part of the wall's architecture | cropped at the left edge, behind the plane of the holds |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hold - setting ranges are pigmented through and fully saturated |
| orange | an orange hold, the commonest circuit colour |
| yellow | a yellow hold |
| green | a green hold |
| cyan | a turquoise hold - the pigment ranges include a true turquoise, one of the few honest cyan objects in a sports setting |
| blue | a blue hold |
| magenta | a magenta hold, standard in every setting range |

**Fit conditions.** The wall is vertical, so this suits only families whose motion lies in the image plane and whose objects need not rest on a surface; anything that sits, stacks or topples is wrong here. Not for families whose movers slide freely - a hold is placed and bolted, so the brief must describe an arranged setting session.

**Answer risks.**
- T18 - a hold with an off-centre bore and a tail lug has a genuine declared orientation, which is why it suits rotation families; a round jug does not, so specify the asymmetric shape family
- T14 - nothing rests on a vertical wall unaided; the pasted endpoints are only realisable because each hold is bolted, which the brief must state
- T23 - the t-nut grid is regular structure; do not use this setting for a family whose abstract already contains a grid the gate might key on
- T29 - circuits are normally set one colour per problem; do not let colour grouping reveal which holds belong to the answer

---

## PLACE-06 - Boathouse blade rack

`boathouse_blade_rack` · **sorting-ordering, pick-and-place** · from the side at eye level · indoor · sports/game · surface: rack

**Activity.** blades racked after an outing, sorted along the rail so each crew's set hangs together with the longest inboard.

**Surface.** a wall-mounted blade rack of two galvanised rails with rubber-lined saddles, the lower carrying the loom and the upper cradling the spoon; the galvanising is a dull mottled grey with no flare, and the rubber liners are compressed into shallow saddle shapes under the looms.

**Surround.** a river boathouse: a rack of hulls receding into shadow at the left, a roller-door track above, a strip of bright river light through an open doorway at the far end, and a coiled hose on a bracket.

**Lighting.** daylight entering from the open doorway at the right, raking along the rack so the painted spoon faces read as flat colour fields while the loom shafts catch a narrow grazing highlight.

**Active object.** a sweep oar, 3.7 m overall with a hatchet spoon 500 mm long and 250 mm at the tip, hung spoon outward on the rack.

**Construction features.**
- an asymmetric hatchet spoon with a defined top edge and a scooped inner face
- a moulded rib running down the back of the spoon into the shaft joint
- a sleeve and collar at the pivot point with a stepped button clamped to it
- a tapered carbon loom whose section changes visibly from oval at the handle to round at the spoon
- a rubber handle grip with a moulded diamond pattern and an end stop ring

**Materials.** painted carbon composite: the spoon face is a matte club-colour paint over a woven substrate that shows faintly through in raking light, the sleeve a hard black polymer, the grip dead-matte rubber; nothing in the object flares.

**Use marks.**
- chipped paint along the spoon's leading tip edge where it has caught the landing stage
- a polished band on the sleeve exactly where the gate closes on it
- a darkened compressed patch on each rubber saddle under the heaviest loom

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a coiled hose on a wall bracket | boats are rinsed after an outing | top-left of frame, above the rack rails |
| a rigger jigger hung on a nail | riggers are adjusted at the rack | on the wall at far right, beyond the last blade |
| a row of unmarked cox boxes in a wall cubby | electronics are stowed by the door | cropped at the right edge, behind the blade line |
| a pair of trestles | hulls are set down on them for washing | on the floor at the bottom of frame, below every blade |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a club's red spoon paint - blade liveries are flat saturated club colours |
| orange | an orange spoon, common on university sets |
| yellow | a yellow spoon from a second club's set |
| green | a green spoon |
| cyan | a turquoise spoon; possible in paint but unusual, so name it explicitly if the family needs cyan |
| blue | a royal blue spoon; keep it to the royal end so it stays saturated |
| magenta | a magenta-pink spoon - paint ranges cover it and several clubs use it |

**Fit conditions.** Only for families whose graded property is length or order along a rail and whose objects hang rather than rest. Wrong for translation across an open surface, for contact between movers, and for a plan view. The tracked saturated region must be the spoon, never the loom.

**Answer risks.**
- PROHIBITION 2 / T30 - the loom is a thin shaft the track gate discards as thin; only the spoon is a viable tracked blob, so make the spoon the coloured element and keep it large in frame
- T20 - at eye level the blades recede; do not use this setting for a sort-by-length answer unless every spoon lies in one plane at one depth
- T26 - club blades often carry a painted crest; specify plain painted spoons with no device
- T24 - a rack holds many blades of the same club colour; state exactly how many of each hue are in frame

---

## PLACE-07 - Training-pitch marker grid

`turf_marker_discs` · **pick-and-place, swap-and-reorder, sorting-ordering** · from directly above · outdoor · sports/game · surface: pitch

**Activity.** a coach setting a rondo grid: flat marker discs are laid on the painted training marks before a session, one colour per team.

**Surface.** a third-generation artificial turf pitch: mid-green polyethylene fibres with a straw thatch layer and black rubber crumb infill visible between the blades; the pile lies in alternating light and dark mown-looking bands, and a scuffed bald patch shows where a goal frame has stood.

**Surround.** a floodlit training ground: a low rebound board along one side, a ball hopper beyond it, a fence line with windbreak netting at the top of frame, and bare trees past the fence.

**Lighting.** flat bright overcast from directly overhead, so the discs sit on their own soft contact shadow and the turf colour stays even corner to corner.

**Active object.** a flat rubber marker disc, 200 mm across and 6 mm at the centre, tapering to a feathered edge.

**Construction features.**
- a domed centre with a moulded ring rib so the disc lies without curling
- a feathered bevelled rim that is safe to tread on and shows a bright line in raking light
- moulded drainage slots through the dome
- a stacking dimple underneath that lets a column of discs nest
- a lightly ribbed underside texture that grips the turf

**Materials.** flexible matte rubber, entirely diffuse, holding a saturated hue over the whole visible face; against fibrous turf it reads as a clean solid disc with no highlight anywhere.

**Use marks.**
- crumb infill caught in the drainage slots of the discs that have been trodden on
- a permanently curled edge on one disc that has been stored at the bottom of the stack
- a paler scuffed arc on the dome of the disc nearest the pitch-side gate where boots cross

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a ball hopper half full | balls are staged beside the grid | top-right corner, outside the marked grid |
| a stack of unused discs | the coach carries a spare column | bottom-left corner, clear of every marked position |
| a collapsed pop-up goal | kit for the next drill waits at the edge | cropped at the top edge, beyond the grid |
| a bib bag with the drawstring pulled | teams are split by bib colour | bottom-right, off the grid |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red marker disc - training discs are moulded in fully saturated primaries |
| orange | an orange disc, the commonest single colour in a coaching set |
| yellow | a yellow disc |
| green | available as a disc colour, but the turf owns green: do NOT stage a green tracked element on this surface |
| cyan | a turquoise disc from a six-colour set - moulded rubber takes the dye honestly |
| blue | a blue disc |
| magenta | a pink disc, standard in modern sets |

**Fit conditions.** Green is forbidden as a tracked hue because the ground owns it. Use only where objects are flat and lie on the ground and the answer is a position or an order, not a fit into an aperture. Do not substitute cones, which are tall and foreshorten.

**Answer risks.**
- PROHIBITION 4 / T15 - the turf is green, so a green mover merges with the ground under the hue gate; check all five samples' hues and reject the setting if any tracked element is green
- T23 - the marked grid is the task envelope; hopper, bib bag and spare stack sit outside it and cast no shadow into it
- T12 - a flat disc cannot roll, which makes this right for a no-spin placement family and wrong where the abstract shows rotation
- T29 - do not let the mown bands or the bald patch line up with the answer position

---

## PLACE-08 - Fairground quoits pitch

`fairground_quoits_pitch` · **pick-and-place, rotation-alignment, packing-fitting** · from directly above · outdoor · sports/game · surface: stall floor

**Activity.** a travelling fair's quoits stall being reset: rope rings are laid over the pegs so each peg carries its own ring before the next customer plays.

**Surface.** a coir-fibre stall floor laid over boards, a dense tan mass of coarse fibre whose weave casts its own micro-shadow; sawdust has drifted into the low corners of the weave and a darker patch marks where rain blew under the canvas.

**Surround.** a travelling fairground: canvas stall sides rising at the frame edges, a scalloped valance shading the top of the pitch, a hoop-la counter rail cropped at one edge, and the blurred lights of the next stall beyond.

**Lighting.** diffuse daylight under a canvas awning - a soft cool top light with a faint warm bounce off the canvas, flat enough that the rope twist reads without any hot edge.

**Active object.** a bound quoit ring, 180 mm outside diameter with a 40 mm section (a 120 mm small ring as its sibling), laid over a turned peg 60 mm across.

**Construction features.**
- three-strand rope laid into a closed circle with the splice visibly whipped at one point
- a tight whipping of coloured twine over the splice, standing slightly proud
- a dyed cotton sleeve stitched over the rope with a running seam along the inner circumference
- a turned hardwood peg with a chamfered crown and a collar where it enters the floor
- a shallow dished washer at the peg base that stops a ring falling flat

**Materials.** dyed cotton over hemp rope - completely matte, with the lay of the twist showing as a repeating diagonal ripple that keeps the ring readable as a torus rather than a drawn circle.

**Use marks.**
- a frayed halo of fibres on the underside of the ring where it lands on the boards
- faded dye on the upper arc of the rings that hang in the sun on the display hook
- a polished crown on the peg that is hit most often

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of unthrown rings on a hook post | the stallholder hands them out | top-left, outside the peg field |
| a sawdust scoop leaning on the stall side | the floor is topped up between sessions | right edge, against the canvas |
| a prize-shelf bracket | prizes hang above the pitch | cropped at the top edge, above and behind the pegs |
| a duckboard step | players stand on it at the line | bottom edge of frame, outside every peg |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-sleeved ring - the cotton sleeves are dyed, so any hue is honest |
| orange | an orange-sleeved ring |
| yellow | a yellow-sleeved ring and the yellow twine whipping |
| green | a green-sleeved ring |
| cyan | a turquoise-sleeved ring, dyed cotton again |
| blue | a blue-sleeved ring |
| magenta | a magenta-sleeved ring, the fairground's favourite |

**Fit conditions.** The natural home for a family whose answer is two rings ending concentric or a ring landing on a target, because a quoit IS an annulus. Not for families whose movers must be solid blobs - a ring shows ground through its centre. Not for size-order families unless every ring lies flat in one plane.

**Answer risks.**
- T30 - a ring is an annulus and the hue gate measures only the rope band; keep the section fat (40 mm at this scale) and check the blob area clears the minimum
- PROHIBITION 2 - a thin ring risks being classed as thin geometry; specify the fat rope section, never a wire hoop
- T14 - a ring over a peg is supported; a ring pasted at a peg's mid-height is not, so endpoints must be flat on the floor or seated at the peg base
- T24 - a stall holds many identical rings; state the exact count of each colour and give the spare stack a hue that is not tracked

---

## PLACE-09 - Card-room chip fill

`baize_chip_fill` · **sorting-ordering, pick-and-place, packing-fitting** · from directly above · indoor · sports/game · surface: cloth

**Activity.** a chip fill counted onto the layout before play: stacks are broken out by denomination and lined up along the rail, tallest first.

**Surface.** a napped wool card cloth in deep burgundy, entirely diffuse with a faint directional sheen along the nap; the nap is brushed flat in a curve where dealt cards slide, and a slightly darker patch marks where a drink once stood.

**Surround.** a private card room: a padded leather rail at the near edge, a low pendant shade throwing its pool onto the cloth, a chip case beyond the rail, and dark panelled wall in shadow behind.

**Lighting.** a single broad pendant directly above the layout giving an even circular pool of neutral light with the frame corners falling gently darker - enough modelling for the milled chip edges to read as separate discs in a stack.

**Active object.** a casino-grade clay-composite chip, 39 mm diameter and 3.3 mm thick, 10 g, stacked and laid out singly.

**Construction features.**
- milled edge spots of a contrasting colour let into the rim in a repeating pattern
- a dished face inside a raised stacking rim, which makes a stack read as a ribbed column
- a fine matte clay tooth over the whole face that scatters light rather than glinting
- a bevelled arris between rim and face catching a single thin highlight
- a plain uninlaid centre - blank chips with no denomination

**Materials.** clay composite: a soft matte body that reads as a flat colour field from above, with the contrasting edge spots supplying the only internal detail; against a burgundy nap the saturated chips separate cleanly by hue.

**Use marks.**
- a worn arris on the chip that has been riffled most
- a faint chalky scuff across the dished face of the bottom chip of each stack
- nap crushed flat in a chip-shaped disc where a stack has stood a while

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a dealing shoe with the card face hidden | cards are dealt from it | top-right of the layout, outside the chip row |
| a cut card standing in a slot | it marks the deck | top edge, behind the chips |
| a chip rack with empty tubes | the fill is being counted out of it | left edge on the rail, clear of the working row |
| a discard holder | spent cards go into it | bottom-right corner, off the layout centre |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the red 5-denomination chip, a standard casino colour |
| orange | an orange 1000 chip |
| yellow | a yellow chip, common in tournament sets |
| green | the green 25 chip |
| cyan | a light-blue tournament chip reaches toward cyan but is not a true cyan; do not rely on this setting for a cyan element |
| blue | a blue chip from the tournament range |
| magenta | a purple-to-magenta 500 chip |

**Fit conditions.** The burgundy cloth owns red: either forbid red as a tracked hue or change the cloth to charcoal and re-check. Only for families whose objects are flat discs on a surface. Not for rotation families - a chip is rotationally symmetric apart from edge spots.

**Answer risks.**
- T15 / PROHIBITION 4 - the cloth is a saturated burgundy; choose a cloth colour at least 25 hue units from every tracked hue in all five samples, or use the neutral charcoal cloth
- T26 - real chips carry printed denominations; specify blank unprinted chips, since this is the strongest text temptation in the library
- T24 - a fill is many identical chips; if the family tracks individuals, state the exact count of each colour and keep the rack tubes empty
- T18 - a chip's only asymmetry is its edge-spot pattern, which will not read at 960x640; never use it for a rotation-angle family

---

## PLACE-10 - Mahjong parlour wall

`mahjong_wall_cloth` · **swap-and-reorder, sorting-ordering, pick-and-place** · from directly above · indoor · sports/game · surface: cloth

**Activity.** the wall being built and pushed forward at the start of a hand: tiles stand face down on their coloured backs and are slid a row at a time.

**Surface.** a napped playing cloth in slate grey stretched over a sprung bed, wholly matte with a faint nap direction; the cloth is compressed into a shallow trough along the line where the wall is always built, and one corner is lightened where a lamp has faded it.

**Surround.** a small mahjong parlour: a bead-edged rail at the near side, tiled floor visible beyond the far edge, a folded score cloth over the rail, and a shuttered window casting a striped shadow on the floor but never on the cloth.

**Lighting.** a broad diffused overhead panel centred on the playing area, neutral and shadowless enough that all four sides of the wall read equally and no tile back is lost to a highlight.

**Active object.** a mahjong tile, 26 mm tall by 20 mm wide by 16 mm deep, standing or lying with its coloured back uppermost.

**Construction features.**
- two-part construction with a coloured melamine back bonded to a cream face, the bond seam visible as a fine line around the side
- a heavily rounded arris on every edge from tumbling and play
- a flat, slightly recessed back panel bordered by that rounded rim
- a square-cut base face that lets the tile stand unaided
- a satin polish over the whole tile from handling, deeper on the back

**Materials.** melamine over a bonded backing: the coloured back is a flat saturated field with a low satin sheen, the cream face a paler matte body, and the seam between them is the tile's most characteristic detail.

**Use marks.**
- polished corners on the tiles at the ends of the wall where they are pushed
- a chipped back arris on one tile that has been dropped
- a slightly cloudier back on the tiles from the oldest set in the house

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a pair of dice in a shallow well | the break in the wall is diced for | centre-left edge, outside the wall lines |
| a stack of blank bone counters | scores are paid in counters | bottom-right, clear of the wall |
| a tile box with its sliding lid half open | the set lives in it | cropped at the top edge, behind the wall |
| a folded score cloth over the rail | it is unfolded at the end of a hand | left edge on the rail, off the playing bed |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-backed tile - red, green, blue and yellow backs are all standard stock |
| orange | an amber-orange back from a modern travel set |
| yellow | a yellow-backed tile |
| green | a green-backed tile, the most traditional back colour |
| cyan | a turquoise back exists in acrylic travel sets only; name it explicitly or avoid cyan here |
| blue | a blue-backed tile |
| magenta | a magenta back from a contemporary acrylic set; say so, since it is not traditional |

**Fit conditions.** The natural setting for a family that slides a whole row or swaps two members of a bounded set, because a mahjong wall genuinely moves a row at a time. Tiles MUST be face down: the faces carry carved characters, which are text. Not for families whose answer depends on reading tile identity.

**Answer risks.**
- T26 - tile faces carry characters and numerals; state face down, coloured back uppermost, in the element text and again in bans
- T14 - a standing tile is stable on its base, but a tile pasted half-overlapping another is not; check endpoints do not interpenetrate
- T24 - a set has 144 tiles with repeated backs; if the family tracks individuals, use a mixed-back set and state the count of each hue
- T17 - tiles are rigid, which is correct here; do not substitute a hollow travel tile

---

## PLACE-11 - Car-park deck bays

`car_park_deck_bays` · **pick-and-place, packing-fitting, sorting-ordering** · from directly above · outdoor · street/vehicle · surface: deck

**Activity.** the top deck of a car park filling up: cars are reversed into the painted bays, each squaring up on its own white lines.

**Surface.** a power-floated concrete parking deck, warm mid-grey with dark oil ghosts under the older bays and a slight polish sheen in the traffic lane; the painted bay lines are thick, slightly ragged where they were rolled, and worn through to concrete where wheels cross them.

**Surround.** an open rooftop deck: a solid parapet with a drainage scupper along the top of frame, a stair-core head-house at one corner, a lighting column base, and city rooftops beyond the parapet.

**Lighting.** high overcast daylight with no hard sun, so each car sits on a soft contact shadow, roof panels read as flat colour and no windscreen throws a specular flare.

**Active object.** a small hatchback, about 4.0 m long by 1.75 m wide, seen in plan so roof, glazing and bonnet read as one silhouette.

**Construction features.**
- panel gaps running around bonnet, doors and tailgate, reading as fine dark lines in plan
- a roof with a moulded channel each side and a short shark-fin aerial at the rear
- windscreen and rear screen set behind black frit bands, with wiper arms parked at one corner
- wing mirrors standing out of the silhouette on both sides at the A-pillar
- a contrasting roof rail or sunroof on one variant, giving each car an individual upper surface

**Materials.** automotive basecoat and clear: a deep gloss that under overcast reads as a broad soft gradient across the roof rather than a mirror; glazing is dark and near-black in plan, so colour lives entirely in the painted metal.

**Use marks.**
- a dusty film along the rear third of the roof of the car that has sat longest
- a bird-strike mark on one bonnet, sited away from every bay line
- a scuffed white line at one bay mouth where tyres have crossed repeatedly

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a tyre-stop kerb at the head of each bay | it sets the parking depth | at the far end of the bays, outside the path any car travels |
| a stair-core doorway | drivers leave the deck by it | cropped at the top-left corner |
| a lighting column base with its inspection cover | the deck is lit at night | on the island between two bay runs, never in a bay |
| a drainage scupper and gully | the deck sheds rain | along the parapet at the top edge |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red car - automotive paint spans the gamut and solid red is the commonest saturated body colour |
| orange | an orange car, a stock colour on small hatchbacks |
| yellow | a yellow car |
| green | a green car, plus the green of a painted charging bay |
| cyan | a turquoise car - a real factory colour on several small hatchbacks, one of the few honest cyan objects at vehicle scale |
| blue | a blue car, and the blue of an accessible-bay marking |
| magenta | a magenta car from a bright city-car palette |

**Fit conditions.** Vehicles have a turning circle: use only where the abstract movers translate along straight lines or gentle arcs, never where they pivot on the spot or turn a right angle between adjacent cells. Bays must stay the size of the abstract's targets and the count must match. Not for rotation-in-place families.

**Answer risks.**
- T13 - a car cannot pivot in place or take a zero-radius corner; check the abstract path against a 5 m turning radius before choosing this setting
- T12 - wheels rotate with travel, which is operationally correct; state it, and do not use this setting for a family that forbids any rotation of the mover
- T23 - bays and the lane between them are the task envelope; tyre stops, column base and scupper stay outside the travelled path
- T32 - a 4 m car fixes the scale anchor; every prop must be sized against it or the deck reads as a model

---

## PLACE-12 - Container terminal stack

`container_stack_yard` · **pick-and-place, packing-fitting, sorting-ordering** · from directly above · outdoor · retail/warehouse/industrial · surface: hardstanding

**Activity.** a straddle carrier working a block: boxes are set down into their allocated slots so each row ends stacked to an even height.

**Surface.** an asphalt container hardstanding, near-black and bronzed where the sun has weathered it, with painted slot lines in white and steel twist-lock pads set flush in the surface; oil and rubber have blackened the running lanes and a patched trench of newer asphalt crosses one corner.

**Surround.** a port terminal: a line of light masts along the top of frame, a reefer rack in the far distance, painted lane arrows on the running surface, and the grey water of the basin beyond the yard edge.

**Lighting.** high hazy sun from behind camera giving short hard-edged contact shadows on the asphalt - enough to read each box's corner castings, not so oblique that stacks shadow their neighbours.

**Active object.** a twenty-foot ISO container, 6.06 m long by 2.44 m wide by 2.59 m high, seen in plan so the roof panel and corner castings dominate.

**Construction features.**
- corrugated side walls whose vertical ribs show as a regular sawtooth at the plan edge
- eight corner castings with their oval holes, one at each roof and floor corner
- a roof panel with shallow drainage camber and a visible weld seam down the centreline
- cargo doors at one end with vertical locking bars, cams and a keeper plate
- a forklift pocket and a lashing eye set into the lower rail

**Materials.** marine paint over corrugated steel, chalked by UV so it reads as a flat slightly powdery colour with no specular; rust bleeds show only at the door hardware, keeping the large roof field clean for hue reading.

**Use marks.**
- rust weeping from the door cam housings, on the door end away from the stack face
- a dented top rail on one box where a spreader has caught it
- a lighter rectangle on one side wall where an old placard was removed

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a basket of interbox connectors | lashing gear is staged in the block | on the asphalt at the left edge, outside every slot |
| a light mast base with its cable duct | the yard works at night | top-right corner, beyond the block |
| a painted lane arrow | carriers follow one-way lanes | on the running surface at the bottom of frame, outside the slots |
| a drainage channel with a steel grating | the yard sheds rain | along the right edge between two blocks |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red box - container liveries are flat saturated corporate colours |
| orange | an orange box |
| yellow | a yellow box |
| green | a green box |
| cyan | a turquoise box; a few operators run it, so it is honest but must be named |
| blue | a blue box, the commonest livery of all |
| magenta | a magenta box; rare but real on leasing stock - name it explicitly |

**Fit conditions.** Containers are rigid rectangles that stack exactly, so this suits packing and stacking families. Wrong where movers must touch and push each other, and wrong for size-order families unless all boxes are the same length. Owner codes and placards must be banned explicitly - a strong temptation in this domain.

**Answer risks.**
- T26 - every real container carries a code and a placard; ban owner codes, numbers, placards and door decals and specify plain painted boxes
- T14 - a box rests only on the ground or squarely on the box below via its corner castings; a terminal position half-overlapping a lower box is unrealisable
- T23 - the slot block is the task envelope; lashing baskets, mast bases and gratings stay in the running lanes outside it
- T32 - a 6 m box is the scale anchor; no prop may contradict it

---

## PLACE-13 - Hump-yard wagon sorting

`hump_yard_sidings` · **sorting-ordering, swap-and-reorder, pick-and-place** · from directly above · outdoor · street/vehicle · surface: sidings

**Activity.** a freight train being remarshalled: single wagons roll off the hump and are routed into the classification roads so each road ends holding one traffic in order.

**Surface.** ballasted classification roads: angular grey granite ballast between creosoted sleepers, with the rail heads polished to two bright ribbons and the web and foot rust-brown; oil drip lines darken the ballast between the rails and grass has colonised the cess between two roads.

**Surround.** a freight yard: a retarder housing beside one road, a lighting mast on a concrete base, a permanent-way hut with its door shut, and the embankment scrub beyond the outermost road.

**Lighting.** flat high overcast so the wagon bodies read as even colour fields, with a soft contact shadow under each solebar and no hard sun edge crossing the rails.

**Active object.** a two-axle covered goods wagon, 9.0 m over headstocks by 2.9 m wide, seen in plan as a roofed box on a chassis.

**Construction features.**
- a ribbed roof with a raised centre walkway strip and drainage fall to both eaves
- sliding side doors with top-hung rails, door guides and a latch pillar
- a chassis with visible solebar, buffer beam, buffers and coupling hook at each end
- axleboxes on leaf springs with the spring hangers standing proud of the solebar
- a hand-brake lever and its ratchet quadrant mounted on the solebar

**Materials.** flat industrial paint over steel sheet, chalked by weather so it holds an even matte hue; the roof canvas is a shade duller than the sides, and the running gear below is uniformly grimed so nothing under the wagon competes for a colour reading.

**Use marks.**
- brake-block dust greying the wheel faces and the lower solebar of each wagon
- a shiny rubbed strip along the door guide where the doors slide
- a patch of newer paint on one headstock where a buffer was replaced

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a retarder housing between two roads | wagons are slowed on the way down | at the left edge, alongside but not across any road |
| a permanent-way hut with the door shut | the yard gang shelters there | top-right corner, beyond the outermost road |
| a stack of spare sleepers | materials are stored in the cess | bottom-left in the cess, clear of every rail |
| a point motor case | the turnouts are powered | beside the throat at the top of frame, outside the wagon path |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | an oxide-red wagon body, the classic freight livery |
| orange | an orange departmental wagon |
| yellow | a yellow engineers' wagon - a real operating colour code |
| green | a green private-owner wagon |
| blue | a blue container-flat body or blue-liveried van |
| magenta | a magenta modern leasing livery; real but uncommon, so name it |

*Cannot be carried here: **cyan** - not available in wagon liveries; do not stage a cyan element in this setting.*

**Fit conditions.** Wagons run on rails, so movement is strictly along fixed lines: use only where the abstract's paths are straight, parallel and non-crossing within a road, or where a whole row shifts by a fixed pitch. Never where a mover must move sideways or turn on the spot. Not for metric size answers, since wagon length is a livery variable.

**Answer risks.**
- T13 - a railway vehicle cannot leave its rails; verify the abstract's paths map to parallel roads and that no mover crosses another's road mid-clip
- T26 - wagons carry running numbers and data panels; ban all lettering, numbering and data panels explicitly
- T23 - the roads and the throat are the task envelope; retarder, hut, sleeper stack and point motor stay in the cess
- T14 - a wagon rests on its rails; a pasted endpoint must sit on a road, never between two roads

---

## PLACE-14 - Cycle-share docking rank

`cycle_dock_rank` · **pick-and-place, packing-fitting, swap-and-reorder** · from a low three-quarter angle · outdoor · street/vehicle · surface: footway

**Activity.** a rebalancing round at a share station: bikes are wheeled into the empty docks along the rank until the row is continuous.

**Surface.** a block-paved footway of rectangular concrete setts laid in a stretcher bond, mid-grey with a faint buff mottle, the joints filled with dark kiln-dried sand; the setts directly in front of the docks are polished smooth and slightly dished by wheel traffic, and one sett has settled a few millimetres low.

**Surround.** a city street corner: a granite kerb and a strip of carriageway at the top of frame, a cast-iron bollard, a street tree's grille and lower trunk, and shopfront shutters across the road thrown out of focus.

**Lighting.** bright overcast bounced from the pale paving, giving open shadowless light that keeps every frame colour flat and readable and stops any chrome part flaring.

**Active object.** a share-scheme city bike, 1.75 m long with 26-inch wheels, held nose-in by its front dock pin.

**Construction features.**
- a step-through frame with a heavily gusseted head tube and a moulded front basket bracket
- a fully enclosed chain case running from crank to hub, with a shaped cutout at the crank
- a hub gear with its cable entering a bell crank at the axle
- a dock pin housing under the front basket that engages the dock's jaw
- puncture-resistant tyres with a reflective sidewall band and a moulded tread block pattern

**Materials.** thick powder-coated frame tubing with a satin finish that holds colour under any light, against black moulded plastic mudguards and grey rubber; the powder coat is the only saturated thing on the bike, which makes the frame the natural tracked region.

**Use marks.**
- paint rubbed to primer on the down tube where the dock jaw closes on it
- scuffs on the basket's front rail where bikes are nudged into the dock
- a bright wear patch on the saddle nose of the most-used bike

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a cast-iron bollard | it protects the rank from the carriageway | at the right edge, outside the last dock |
| a street tree grille and lower trunk | the footway is planted | top-left, behind the rank |
| a litter bin with a hooded top | street furniture clusters at a corner | bottom-left, off the dock line |
| a service-plate cover in the paving | the rank is powered from below | in the paving in front of the rank but outside the bikes' travelled path |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red scheme frame - powder coat is saturated and holds colour outdoors |
| orange | an orange frame from a second operator |
| yellow | a yellow frame, a very common scheme colour |
| green | a green frame |
| cyan | a turquoise frame - powder coat reaches a true cyan and several schemes use it |
| blue | a blue frame |
| magenta | a magenta frame, used by more than one European scheme |

**Fit conditions.** Bikes stand only in a dock or on a stand, so every terminal position must be a dock. The three-quarter camera bars metric answers. Not for families needing a flat plan layout or objects that lie down. Frames from a single operator are all one colour, so a multi-hue family must be staged as a mixed-operator rank and the brief must say so.

**Answer risks.**
- T14 - a bike falls over unless docked; every pasted endpoint must be a dock position, never a free spot on the paving
- T30 - most of a bike is black plastic and grey rubber; the powder-coated frame must be the declared saturated region and must be big enough in frame
- T20 - the three-quarter view foreshortens the rank; never use it for a size, length or angle answer
- T26 - share bikes carry operator branding and dock numbers; ban all branding, numerals and dock labels

---

## PLACE-15 - Puzzle-parking pallet shuffle

`puzzle_parking_grid` · **swap-and-reorder, pick-and-place** · from the side at eye level · indoor · street/vehicle · surface: pallet grid

**Activity.** a mechanical parking stacker retrieving a car: pallets slide and lift one at a time through the single empty cell until the wanted pallet reaches the exit.

**Surface.** the steel pallet grid of a parking machine seen face on: a three-by-three matrix of galvanised deck pallets in a painted frame, each deck a ribbed chequer plate whose raised lozenges catch a dull sheen, with one cell standing empty and showing the dark shaft behind.

**Surround.** a basement machine room: painted structural columns at the frame edges, a chain-and-sprocket guard running up one side, a floor-level safety kerb, and a wall-mounted equipment box with its door shut.

**Lighting.** cool fluorescent strips inside the shaft, giving even frontal light across all nine cells with a slight fall-off toward the outer pallets, so no cell reads brighter than another.

**Active object.** a parking pallet carrying a city car, the deck 5.0 m by 2.3 m, seen face on so the car's flank and the pallet's ribbed edge fill the cell.

**Construction features.**
- a chequer-plate deck with a rolled edge lip and a drainage slot at the low corner
- wheel-guide troughs pressed into the deck with a raised end stop at the front
- four lifting eyes at the deck corners with shackles and chain links attached
- a guide roller on each side of the pallet running in the frame's channel
- a yellow-and-black hazard band painted along the deck's outer lip

**Materials.** hot-dip galvanised steel with a mottled spangle that stays matte, against the car's gloss paint inside the cell; the frame is a flat industrial enamel, so the only saturated colours in the frame are the cars and the hazard bands.

**Use marks.**
- tyre-black rubbed into the wheel troughs of the most-used pallets
- paint worn to bare steel on the guide roller channel edges
- a drip stain under one pallet's low corner where rainwater has run off a wet car

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a chain-and-sprocket guard | the machine's drive is enclosed | up the right edge, outside every cell |
| a wall equipment box with the door shut | the machine's controls live in it | top-left, beyond the frame |
| a floor safety kerb with hazard paint | it keeps people off the shaft | along the bottom edge, below the lowest row of cells |
| a coiled festoon cable | power follows the moving pallets | at the left edge, behind the frame uprights |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red car on one pallet |
| orange | an orange car, plus the hazard band's orange-yellow |
| yellow | a yellow car and the machine's yellow hazard paint |
| green | a green car |
| cyan | a turquoise car - a real factory colour |
| blue | a blue car |
| magenta | a magenta car from a bright city-car palette |

**Fit conditions.** The purest real-world sliding puzzle: one empty cell, one pallet moving at a time, a bounded grid. Use only for that mechanic. Wrong where several movers travel at once, and wrong for any metric comparison - the cells foreshorten slightly toward the edges even face on.

**Answer risks.**
- T26 - parking machines carry cell numbers and safety notices; ban every numeral, letter and pictogram, and carry identity in car colour instead
- T24 - two cars of the same colour in different cells would break a per-cell identity; state that every car in frame is a different colour
- T23 - the nine cells are the task envelope; guard, kerb, box and festoon stay outside the frame's opening
- T14 - a pallet moves only into the empty cell; any pasted endpoint that puts two pallets in one cell is unrealisable

---

## PLACE-16 - Car-transporter deck load

`transporter_deck_load` · **packing-fitting, sorting-ordering, pick-and-place** · from a low three-quarter angle · outdoor · street/vehicle · surface: transporter deck

**Activity.** a transporter being loaded at a compound: cars are driven up onto the lower deck in a fixed order so the wheelbases nest and the upper deck can be lowered without fouling a roof.

**Surface.** the lower deck of a car transporter: an open steel platform of longitudinal skid rails and perforated tread plate, hot-dip galvanised to a dull mottled grey, its perforations reading as a fine regular field of dark dots; the rails are polished bright along the tyre lines and a bleached hydraulic weep stains the plate near one ram.

**Surround.** a vehicle compound: the transporter's upper deck and its hydraulic posts rising at the frame edges, a run of mesh fencing with a sliding gate behind, a portable site cabin with shut blinds, and flat tarmac with painted holding bays beyond.

**Lighting.** bright hazy daylight with the sun behind and to the left, so each car's roof and flank take a broad soft gradient and the galvanised deck stays a neutral mid-grey that never flares.

**Active object.** a small hatchback, about 4.0 m long by 1.75 m wide by 1.45 m high, standing on the deck with its wheels chocked.

**Construction features.**
- panel gaps around bonnet, doors and tailgate reading as fine dark lines across the body
- wheel arches with a moulded lip and a visible tyre sidewall standing proud of the rim
- a windscreen behind a black frit band, with wipers parked at the scuttle
- wing mirrors on the A-pillars and a shark-fin aerial on the roof, both breaking the silhouette
- a lashing strap over each front tyre with a ratchet buckle hooked to the deck rail

**Materials.** automotive basecoat and clear over pressed steel: a deep gloss that under hazy light reads as a wide soft gradient, never a mirror; the galvanised deck below is matte and neutral, and the dark glazing keeps the colour entirely in the painted panels.

**Use marks.**
- a dusty film on the rearmost car, which has stood longest in the compound
- a scuffed protective film corner on one bonnet, sited away from the roof's colour field
- polished steel on the deck rails exactly where tyres have tracked

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a pair of wheel chocks on a lanyard | each car is chocked once positioned | on the deck's outer rail at the bottom edge, outside the loading lane |
| a hydraulic post with its ram and hose | the upper deck is raised on it | at the right edge, outside the cars' travelled path |
| a site cabin with shut blinds | the compound is staffed | beyond the fence at the top of frame |
| a coiled lashing strap in a deck locker | spare straps are stowed on board | at the far left, behind the last car position |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red car - automotive paint spans the gamut and solid red is the commonest saturated body colour |
| orange | an orange car |
| yellow | a yellow car |
| green | a green car |
| cyan | a turquoise car - a real factory colour on several small hatchbacks |
| blue | a blue car |
| magenta | a magenta car from a bright city-car palette |

**Fit conditions.** The deck is a bounded strip with an exact length budget, which makes it a real nesting problem where the answer is an order or a fit. Vehicles cannot pivot on the spot, so the abstract's paths must be straight runs along the deck. The three-quarter camera bars metric answers. Not for rotation-in-place families.

**Answer risks.**
- T13 - a car has a turning circle and cannot move sideways; the abstract's motion must be a straight run along the deck or this setting is wrong
- T14 - a car rests on the deck plate on four tyres; a pasted endpoint overlapping another car or hanging past the deck end is unrealisable
- T20 - the three-quarter view foreshortens the deck badly; never use it for a length or size comparison
- T26 - compound cars carry plates, windscreen stickers and brand badges; ban plates, badges, stickers and all lettering

---

## PLACE-17 - Baggage make-up carts

`baggage_makeup_carts` · **pick-and-place, sorting-ordering, packing-fitting** · from a low three-quarter angle · indoor · street/vehicle · surface: cart deck

**Activity.** a flight being built: hard cases come down the chute and are loaded onto the cart that matches their destination, largest at the back.

**Surface.** the slatted deck of a baggage cart: hardwood battens on a steel frame with a canvas curtain rolled at one end; the battens are a dull grey-brown from years of cases, with rounded arrises and dark iron staining around each countersunk screw.

**Surround.** a baggage make-up hall: a stainless chute mouth at the top of frame, a line of further carts receding, a painted floor lane with a hatched safety margin, and the roller shutter to the apron half open beyond.

**Lighting.** cool overhead industrial lighting, broad and flat, with a slightly warmer wash spilling in from the apron doorway so the cart deck sits a shade warmer than the cases.

**Active object.** a hard-shell wheeled suitcase, 55 by 40 by 23 cm cabin size up to 77 by 51 by 31 cm hold size, lying on its back on the deck.

**Construction features.**
- a clamshell shell with a moulded rib pattern and a recessed zip channel running the full perimeter
- a telescopic handle with two stages, its tubes seated in a moulded housing with a release button
- four spinner wheel housings, each a separate bolted assembly with a visible axle boss
- corner bumpers moulded proud of the shell face with a different surface finish
- a side grab handle recessed into a sculpted well with a sprung return

**Materials.** textured polycarbonate with a satin finish that shows scuff history cleanly; the ribbed shell breaks the reflection into narrow bands so a large case still reads as one flat colour to a hue test, while the black bumpers and wheels stay out of the colour reading.

**Use marks.**
- grey belt-rubber transfer along one long edge of the shell where cases ride the conveyor
- a cracked bumper corner on the oldest case, away from the shell's colour field
- a bald wear patch on one spinner wheel tread

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| the stainless chute mouth | bags arrive from it | top of frame, above and behind the cart deck |
| a rolled canvas curtain strapped at the cart end | loads are covered before towing | at the far end of the cart, outside the loading area |
| a nested stack of empty dollies | spare carts are parked in the hall | left edge, beyond the working cart |
| a painted floor lane with hatched margin | tugs follow marked lanes | on the floor at the bottom of frame, below the cart |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hard-shell case - luggage is moulded across the full gamut |
| orange | an orange case |
| yellow | a yellow case |
| green | a green case |
| cyan | a turquoise case - a stock luggage colour and an honest cyan |
| blue | a blue case, the commonest of all |
| magenta | a magenta case, equally stock |

**Fit conditions.** Luggage is one of the few object classes that genuinely spans all seven hues, which makes this setting valuable where a family needs six or seven distinct colours at once. Not for metric answers under this camera. Not for families whose movers must slide on a smooth surface - cases are lifted and set down.

**Answer risks.**
- T26 - every real bag carries tags, labels and brand marks; ban tags, barcodes, labels and brand marks explicitly and describe the cases as unbranded and untagged
- T20 - the three-quarter view foreshortens the deck; never use this setting for sort-by-size
- T17 - a soft holdall deforms and changes outline; specify hard shells only
- T23 - the cart deck is the task envelope; chute, curtain, dollies and floor lane stay outside it

---

## PLACE-18 - Harbour quay fish crates

`quay_fish_crates` · **sorting-ordering, packing-fitting, pick-and-place** · from directly above · outdoor · retail/warehouse/industrial · surface: quay setts

**Activity.** a morning landing being graded on the quay: crates are pulled off the pallet and lined up by size along the wall before the auction.

**Surface.** granite quay setts, blue-grey with pale feldspar flecks, laid in curved courses with wide mortar joints; the setts are worn dish-smooth along the barrow route and still wet in the hollows, so a thin sheen of water outlines every joint.

**Surround.** a working fishing harbour: a mooring bollard and a rope tail at one edge, the gunwale of a boat below the quay wall at the top of frame, a stack of empty pallets against the harbour wall, and gulls' shadows kept out of frame.

**Lighting.** cool early-morning daylight from a low sun behind the harbour wall, mostly diffuse skylight so the wet setts read dark and even and the crate colours sit brightly against them.

**Active object.** a stackable fish crate, 600 by 400 by 200 mm, moulded in one piece from food-grade polymer.

**Construction features.**
- an open lattice base and lower walls with rectangular drainage apertures on a regular pitch
- a rolled rim with integrated end handholds cut through the wall
- moulded stacking lugs at each corner that seat into the crate below
- a reinforced diagonal rib across each end panel
- a nesting bail bar that folds to let empty crates collapse into each other

**Materials.** high-density polyethylene with a matte, slightly waxy surface that holds a flat saturated colour; sea water darkens it a little where it wets, and the lattice throws internal shadows that make the crate read as a three-dimensional box rather than a coloured rectangle.

**Use marks.**
- ice-scour whitening on the inner base of the crates that have held the catch
- a crushed corner lug on one crate from a badly landed stack
- a green algal line along the lowest rib of the crates stored against the harbour wall

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mooring bollard with a rope tail | boats tie up along the quay | top-left corner, outside the crate line |
| a stack of empty pallets | crates are landed on pallets | right edge against the harbour wall, clear of the grading line |
| a scrubbing broom leaning on the wall | the quay is washed down after landing | top-right, against the wall |
| a coil of blue rope | spare warps are coiled on the quay | bottom-left corner, off the grading line |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red crate - HDPE crates are moulded in fully saturated colours as an ownership code |
| orange | an orange crate |
| yellow | a yellow crate |
| green | a green crate |
| cyan | a turquoise crate - a genuine stock colour in fish-box ranges |
| blue | a blue crate, the commonest colour in the trade |
| magenta | a magenta crate; less common but produced, so name it |

**Fit conditions.** Crates nest and stack exactly, so this suits packing, stacking and size-order families. The lattice walls mean a crate is not a solid blob from above: the rim and base ribs carry most of the colour, which must be stated. Not for families whose movers must be visually solid.

**Answer risks.**
- T30 - the open lattice reduces the solid coloured area; specify that the crates are the deep-walled solid-base pattern if the family needs a large hue blob
- T22 - the wet setts are semi-reflective; require the sheen to be even and no crate to be doubled by a reflection
- T14 - crates rest on setts or seat into the lugs of the crate below; any other pasted endpoint is unrealisable
- T26 - real crates are branded with port marks; ban all markings and describe plain unmarked crates

---

## PLACE-19 - Model-railway fiddle-yard traverser

`fiddle_yard_traverser` · **swap-and-reorder, pick-and-place, sorting-ordering** · from directly above · indoor · hobby/domestic · surface: trackbed

**Activity.** a layout's fiddle yard being set for the next sequence: the traverser deck is slid sideways so a different road lines up with the exit, moving every train on it together.

**Surface.** a cork trackbed on a plywood traverser deck, the cork a warm speckled tan with a soft matte tooth, the ballast shoulder a fine grey granite chipping glued along each road; pencil setting-out lines survive faintly at the deck edge and one corner of the cork is chipped away where a clamp bit into it.

**Surround.** a club layout room: the scenic break's painted backscene wall at the top of frame, the traverser's aluminium slide rail at both ends, a control panel edge cropped at one side with no readable markings, and the underside of a suspended lighting pelmet above.

**Lighting.** a warm LED pelmet strip running the length of the layout, giving even top light down the traverser with a slight falloff at the ends and clean small shadows beside each vehicle.

**Active object.** an HO-scale four-wheel wagon, 100 mm long over buffers by 32 mm wide at 1:87, standing on code-75 rail.

**Construction features.**
- separately fitted metal handrails and grab irons standing proud of the body sides
- a moulded chassis with visible brake shoes, vee hangers and spring detail
- sprung buffers on turned shanks in moulded buffer housings
- a roof with a fine moulded rib pattern and separate vent castings
- blackened metal wheels with a machined tread and flange

**Materials.** injection-moulded styrene painted in flat scale-effect enamel that sits perfectly matte, with a satin varnish only on the roof; the fine relief detail gives the model its character at close range while the body side stays one clean colour field for hue reading.

**Use marks.**
- a weathered wash of grime collected along the solebar and around the axleboxes only
- a paint chip on one buffer head where the wagon has been coupled hard
- a dulled patch on the roof of the wagon handled most often

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a track-cleaning rubber | the rails are cleaned between sessions | on the deck edge at the far left, clear of every road |
| a coupling hook tool | stock is uncoupled by hand | bottom-right on the plywood apron, outside the trackbed |
| a stock box with foam cutouts, lid open | vehicles are stored in it between sessions | cropped at the right edge, beyond the traverser |
| the aluminium slide rail and its stop block | the traverser runs on it | at both ends of the deck, outside the road area |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | an oxide-red wagon body in scale enamel |
| orange | an orange departmental wagon |
| yellow | a yellow engineers' wagon |
| green | a green private-owner wagon |
| blue | a blue-liveried van |
| magenta | a magenta modern livery, achievable in enamel; name it since it is unusual in scale ranges |

*Cannot be carried here: **cyan** - not standard in railway liveries; avoid cyan in this setting.*

**Fit conditions.** A traverser physically moves every road together by a fixed pitch, which is the exact mechanism a grid-shift family needs. Everything in frame is 1:87, so the scale anchor must be declared and no full-size prop may enter. Not for families needing objects to be lifted and set down without a manipulator.

**Answer risks.**
- T32 - this is an explicit miniature; declare the scale anchor and keep every prop in the same scale, or the clip reads as a model of a model
- T26 - scale stock carries printed running numbers; specify unlettered pre-production bodies and ban numerals
- T27 - a 1:87 vehicle moving at scale speed reads as slow; keep the motion sentence to the traverser's sideways slide, which has no implied speed problem
- T23 - the roads are the task envelope; cleaning rubber, tool and stock box stay on the plywood apron

---

## PLACE-20 - Warehouse gravity-lane totes

`gravity_lane_totes` · **pick-and-place, packing-fitting, sorting-ordering** · from the side at eye level · indoor · retail/warehouse/industrial · surface: roller lanes

**Activity.** a pick face being replenished: totes are pushed into the gravity lanes from the rear so each lane presents a full tote at the pick front.

**Surface.** a bank of gravity roller lanes seen face on: galvanised skate-wheel tracks set at a slight fall inside a painted steel frame, each lane bounded by a bright-painted guide rail; the rollers are polished to a bright line on their running crowns and dulled at the ends, and the lane floors carry a fine dust of cardboard fibre.

**Surround.** a distribution-centre aisle: the upright of the racking bay at each frame edge, a beam-mounted safety pin, a concrete floor with a painted aisle line at the bottom of frame, and the dark depth of the reserve racking behind the lanes.

**Lighting.** cool high-bay LED from above and slightly in front, flat across the lane faces so every tote in the run reads at the same brightness, with a soft shadow under each tote's rim.

**Active object.** an attached-lid tote, 600 by 400 by 320 mm, moulded polypropylene with hinged half lids.

**Construction features.**
- two hinged half lids with moulded piano-hinge knuckles running the full length
- an interlocking lip and tongue where the two lids meet, with a security seal slot
- corner posts moulded with stacking ribs and a recessed hand grip in each end wall
- a ribbed base with runners that match the roller pitch
- a moulded document pocket panel on one end wall, deliberately blank

**Materials.** injection-moulded polypropylene with a fine matte grain that holds saturated colour without any specular; the ribbed base and corner posts break up the silhouette so a row of totes reads as separate boxes rather than a colour band.

**Use marks.**
- polished bands across the base runners where the tote rides the rollers
- a stress-whitened hinge knuckle on the tote that has been opened most
- a scuffed corner post on the tote nearest the pick front, rubbed by passing trolleys

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a pick trolley with an empty top deck | pickers work the face from it | at the bottom-left, on the floor in front of but below the lanes |
| a roll of stretch wrap on a handle | pallets are wrapped at the aisle end | right edge on the floor, outside the lane frame |
| a beam safety pin hanging on its chain | racking beams are pinned | on the upright at the left edge, above the lanes |
| a painted aisle line with a hatched margin | trucks and people are separated | on the floor along the bottom of frame |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red tote - warehouse totes are moulded in saturated colours as a routing code |
| orange | an orange tote |
| yellow | a yellow tote |
| green | a green tote |
| cyan | a turquoise tote - moulded polypropylene ranges include it |
| blue | a blue tote, the commonest colour in the trade |
| magenta | a magenta tote, produced for returns streams in several networks |

**Fit conditions.** Lanes are horizontal channels with a fixed pitch, so this suits families whose movers translate along parallel tracks into slots. Not for metric size answers at eye level. Do not use where the family's abstract has no lane structure, since the guide rails are strong regular geometry the gate may key on.

**Answer risks.**
- T23 - the lanes are the task envelope; trolley, wrap roll and safety pin stay outside the lane mouths and nothing may bridge two lanes
- T26 - real totes carry routing labels and barcodes in the document pocket; specify the pocket empty and ban all labels and codes
- T24 - a pick face holds many totes of the same colour; state the exact count of each tracked hue and give the background lanes a neutral grey tote
- T14 - a tote rests on the rollers; a pasted endpoint mid-air between two lanes is unrealisable

---

## PLACE-21 - Conveyor-belt sushi service

`kaiten_belt_plates` · **sorting-ordering, pick-and-place, swap-and-reorder** · from the side at eye level · indoor · kitchen/food · surface: belt

**Activity.** a kaiten service in progress: colour-coded price plates travel the belt and are lifted off or re-set so the run passes in a deliberate order.

**Surface.** a crescent conveyor belt of interlocking food-grade plastic slats running left to right in front of the camera; the slats are a warm cream with a fine moulded grain, their joint lines reading as a regular ladder, and the outer edge is polished glassy by thousands of plates while the inner edge stays matte.

**Surround.** a small sushi restaurant: the counter-front tiling below the belt, a row of condiment carousels along the belt's outer rail, a bamboo screen behind the pass, and the warm depth of the kitchen through a service hatch.

**Lighting.** warm-neutral spot rail above the belt aimed straight down onto the plates, bright enough to keep every plate colour vivid and angled so the belt's own sheen falls away from camera.

**Active object.** a kaiten price plate, 155 mm diameter with a 20 mm rim, sometimes under a hinged clear dome.

**Construction features.**
- a wide sloped rim with a moulded step where the dome seats
- a foot ring on the underside with a machined flat that stops it sliding
- a shallow dished well with a moulded fluting pattern radiating from the centre
- a hinged clear dome with a moulded finger tab and a vent notch
- a moulded colour band around the rim edge that declares the price tier

**Materials.** melamine with a semi-gloss glaze that keeps its colour dense under warm light, against the optical clarity of the polycarbonate dome; the fluting in the well catches thin highlights that make the plate read as a dish rather than a disc.

**Use marks.**
- knife-tooth scuffing inside the well of the oldest plates
- a dulled band on the foot ring where plates are dragged off the belt
- a hairline crazing on one dome's hinge tab from repeated opening

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a condiment carousel with a soy bottle and a ginger jar | diners season at their seat | on the outer rail at the right, beside but never on the belt |
| a chopstick rest and a folded napkin | a place setting waits at the counter | bottom-left on the counter front, below the belt |
| a bamboo screen panel | the pass is screened from the room | behind the belt at the top of frame |
| a stack of empty plates in a return slot | finished plates are counted at the end | at the far left, off the running belt |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-rimmed price plate - the tier colours are a real restaurant convention |
| orange | an orange-rimmed plate |
| yellow | a yellow-rimmed plate |
| green | a green-rimmed plate |
| cyan | a turquoise-rimmed plate - melamine glaze reaches a true cyan |
| blue | a blue-rimmed plate |
| magenta | a magenta-rimmed plate, the top tier in many houses |

**Fit conditions.** The belt supplies a real physical cause for objects translating in a row at constant speed, which is exactly what a row-shift or ordered-pass family needs. Not for families whose movers must stop at arbitrary places on an open surface. Food on the plates must be simple and non-figurative, or specify the plates empty and being reset before service.

**Answer risks.**
- T25 - a warm restaurant light shifts every measured hue; specify neutral-warm at most and check each plate rim hue against the abstract's track hues
- T27 - a belt runs at a steady real speed; keep the motion sentence to the abstract's own displacement and do not imply a different belt speed
- T26 - price plates often carry printed tier numbers; ban all numerals and specify the colour band alone as the tier marker
- T23 - the belt run is the task envelope; carousel, napkin and screen sit off the belt

---

## PLACE-22 - Dairy crate loading dock

`dairy_crate_dock` · **sorting-ordering, swap-and-reorder, packing-fitting** · from a low three-quarter angle · outdoor · retail/warehouse/industrial · surface: apron

**Activity.** an early delivery being made up: milk crates are moved between three stacks on the dock apron so each round's stack carries the right order.

**Surface.** a brushed concrete dock apron with a steel edge angle along the lip, mid-grey with a fine directional broom texture and a darker damp band where the dock shelter drips; the steel edge is polished bright by roll cages and a shallow spall at one corner has been filled with a grey repair mortar.

**Surround.** a dairy loading bay: the open rear of a box van with its shutter up at the top of frame, a dock bumper block at the apron lip, a coiled hose bib on the wall, and the pre-dawn yard lit blue beyond the shelter.

**Lighting.** a bulkhead lamp on the dock wall casting a broad neutral pool across the apron, with cold dawn skylight filling the shadows so the crate colours stay readable both inside and outside the pool.

**Active object.** a bottle crate, 400 by 300 by 260 mm, moulded with internal dividers for four rows of bottles.

**Construction features.**
- an internal egg-crate divider lattice moulded as one piece with the walls
- an open hand slot cast through each end wall with a rolled grip edge
- stacking ribs around the top rim that key into the crate above
- a ribbed base with four moulded feet and drainage channels between them
- a chamfered top corner on one side so a stacked crate can be turned to lock

**Materials.** high-density polyethylene, matte and slightly waxy, holding saturated colour evenly; the divider lattice fills the crate's interior with a regular shadow pattern that reads as structure and stops the crate looking like a flat coloured rectangle.

**Use marks.**
- a whitened scuff on the bottom rim of every crate that has been dragged on concrete
- a cracked divider in one crate where a bottle broke against it
- milk-mineral crusting in the base drainage channels of the oldest crate

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a dock bumper block | vans reverse against it | at the apron lip on the right, outside the three stack positions |
| a coiled wash-down hose on a wall bib | the apron is washed after loading | on the wall at the left edge, above the stacks |
| a roll cage parked with its gate shut | cages carry the made-up rounds | top-left in the shelter, behind the stacks |
| a wheel chock on a lanyard | the van is chocked while loading | bottom-right on the apron, clear of every stack |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red crate - dairy crates are moulded in saturated colours as a product code |
| orange | an orange crate |
| yellow | a yellow crate, the classic dairy colour |
| green | a green crate for a semi-skimmed round |
| cyan | a turquoise crate - a genuine stock colour in dairy ranges |
| blue | a blue crate for whole milk |
| magenta | a magenta crate, produced for flavoured lines |

**Fit conditions.** Three stack positions on an apron is the natural staging for a top-block-only rearrangement. The three-quarter camera bars metric answers. Do not use where crates must slide rather than be lifted; a crate is lifted, and the brief must call the sequence an arranged demonstration since hands are banned.

**Answer risks.**
- T14 - a crate rests on the apron or keys onto the crate below; a pasted endpoint that leaves a crate unsupported or interpenetrating is unrealisable, and this is the commonest failure in stacking families
- T20 - the three-quarter view foreshortens the stacks; never use it for a height or size comparison
- T24 - a dock is full of matching crates; state the exact count of each tracked hue and make the roll cage and van interior empty
- T26 - crates are moulded with dairy names; specify unmarked crates and ban embossed lettering

---

## PLACE-23 - Nursery gravel pot beds

`nursery_gravel_pots` · **sorting-ordering, pick-and-place, packing-fitting** · from directly above · outdoor · retail/warehouse/industrial · surface: gravel bed

**Activity.** a plant nursery restocking its sales beds: pots are moved out of the delivery block and spaced along the bed edge in size order.

**Surface.** a pea-gravel standing bed over a woven ground-cover membrane: rounded aggregate in mixed grey, tan and rust, heavily micro-shadowed and with no coherent highlight; the membrane shows in a worn strip along the walking line and the gravel is pushed into a low ridge where pots have been dragged.

**Surround.** an outdoor nursery: a low timber bed edge board at the frame's edge, a hoop-house end wall in the distance, a standpipe and lay-flat hose along the path, and the open sky reflected in a puddle off to one side.

**Lighting.** bright overcast from overhead, entirely shadowless on the gravel so the pot rims read as clean ellipses and the coloured pots separate cleanly from the mixed aggregate.

**Active object.** a moulded nursery pot, the 3-litre at 190 mm rim diameter by 170 mm tall, with 2-litre and 5-litre siblings.

**Construction features.**
- a tapered wall with vertical reinforcing ribs running from base to rim
- a rolled rim with a moulded lip that a picker's fingers hook under
- a recessed base with drainage slots and a raised centre boss
- moulded stacking stops inside the wall so pots do not jam when nested
- a shallow moulded band around the upper wall where a label clip would sit, left empty

**Materials.** injection-moulded polypropylene with a matte finish that holds a strong flat colour; the vertical ribs catch narrow highlights that describe the taper, and the gravel beneath is wholly diffuse so nothing competes with the pot colour.

**Use marks.**
- algal green staining in the base drainage slots of the pots that have stood longest
- gravel scratches on the lower wall ribs where pots have been dragged
- a sun-faded band on the side of one pot that faced south on the bed

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a lay-flat hose along the path | the beds are watered daily | on the path at the top of frame, outside the bed |
| a timber bed-edge board | it retains the gravel | along the left edge of frame |
| a standpipe with a lever tap | the hose is fed from it | top-right corner, off the bed |
| a stack of nested empty pots | spares are kept at the bed end | bottom-right corner, clear of the spacing line |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red nursery pot - horticultural mouldings come in saturated colours |
| orange | a terracotta-orange pot, the commonest colour in the trade |
| yellow | a yellow pot |
| green | a green pot - but the membrane and any foliage are also green, so check separation before using it |
| cyan | a turquoise pot from a decorative range; name it explicitly |
| blue | a blue pot |
| magenta | a magenta pot from a decorative range |

**Fit conditions.** Pots come in a true size run, so this is a strong setting for size-order families under a plan camera. Specify the pots empty or planted with a low uniform plug, because foliage silhouettes would change the object outline and break shape predicates. Avoid green as a tracked hue unless the plants are removed.

**Answer risks.**
- T20 - keep the camera directly above, since pot diameter is the graded quantity and a tilt would reorder it
- T16 - foliage changes the outline; state the pots are empty or hold identical low plugs so no outline predicate is disturbed
- T15 - the membrane, any moss and any plant material are green; either forbid a green tracked pot or specify a black membrane and no foliage
- T29 - do not let the gravel ridge or the worn walking strip mark the answer position

---

## PLACE-24 - Builder's merchant paver pallet

`paver_pallet_bond` · **packing-fitting, pick-and-place, swap-and-reorder** · from directly above · outdoor · retail/warehouse/industrial · surface: pallet

**Activity.** a display pallet being made up: block pavers are laid onto the pallet deck in their bond pattern so a customer can see the finished course before ordering.

**Surface.** a timber pallet deck: sawn softwood boards with a rough band-sawn face, warm pale brown with darker knots, the boards gapped so dark shadow lines run across the deck; nail heads are punched slightly proud and one board is stained by a spilled bag of jointing sand.

**Surround.** a builder's merchant yard: a bay of stacked pallets behind, a forklift tine tip cropped at one edge, a rail of guttering sections against the yard wall, and gravel yard surface in the gaps between bays.

**Lighting.** bright hazy sun from the upper left, giving each paver a crisp short shadow into the joint so the bond pattern reads clearly and the chamfered arrises light up as bright lines.

**Active object.** a concrete block paver, 200 by 100 by 50 mm, in a standard rectangular format with chamfered top arrises.

**Construction features.**
- a chamfered arris on all four top edges, 5 mm wide, catching the light as a continuous bright border
- moulded spacer nibs on two side faces that set the joint width automatically
- a shot-blasted top face exposing fine aggregate with a slight relief
- a plain cast base with a mould-release sheen and a visible mould parting line
- a slightly proud corner boss on one face where the mould was cleaned

**Materials.** pigmented concrete with a shot-blasted surface that is wholly matte and reveals the aggregate; the colour is through-body, so a chipped arris shows the same hue, and the chamfer's bright border makes each unit read as separate even when they touch.

**Use marks.**
- kiln-dried sand caught along the spacer nibs of the pavers from the middle of the pack
- a chipped arris on one paver, positioned on an edge that faces away from the bond joint
- a paler efflorescence bloom on the two pavers that sat at the top of the pack

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a bay of stacked pallets | stock is kept in bays behind the display | at the top of frame, behind the working pallet |
| a rubber-faced dead-blow mallet | pavers are tapped down when laid | bottom-left on the deck's outer board, off the laid area |
| a bag of kiln-dried jointing sand, folded shut | joints are brushed after laying | right edge, standing on the yard gravel beside the pallet |
| a strapping reel with a cut end | finished pallets are strapped | top-right corner, off the deck |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pigmented paver - iron-oxide reds are standard in concrete |
| orange | a brindle orange paver |
| yellow | a buff-yellow paver |

*Cannot be carried here: **green** - not honest in pigmented concrete at saturation; avoid a green tracked element here; **cyan** - not available in concrete; **blue** - not reliably saturated - the trade's blue-grey paver is a desaturated grey and will not clear the gate's saturation floor; **magenta** - not available in concrete.*

**Fit conditions.** The single best setting for exact interlock, since pavers are manufactured to fit with a set joint and the spacer nibs make the fit visible. But its colour gamut is narrow: iron-oxide reds, oranges, buffs and greys only. Use only for families whose tracked hues fall in that range; choose another setting for a cyan, green, blue or magenta element.

**Answer risks.**
- T15 - concrete pigments cover only the warm end of the gamut; check every sample's tracked hues before selecting this setting and reject it if any is cyan, green, blue or magenta
- T16 - the chamfer adds an apparent bevel to every outline; do not use this setting for a shape predicate whose margin is thin
- T14 - a paver rests flat on the deck or against its neighbour's nibs; a pasted endpoint that overlaps a laid paver is unrealisable
- T23 - the laid bond area is the task envelope; mallet, sand bag and strapping reel stay on the outer boards or the yard gravel

---

## PLACE-25 - Recycling picking-line chutes

`mrf_picking_belt` · **sorting-ordering, pick-and-place** · from a low three-quarter angle · indoor · retail/warehouse/industrial · surface: belt

**Activity.** a hand-sorting station on a materials recovery line: items travelling on the belt are routed into the colour-coded chute mouths that match their stream.

**Surface.** a rubber picking-belt running away from camera, matte black and slightly dusty, its surface scored with fine parallel cut marks and a worn pale strip down the centre where the load rides; the belt's edge folds over a chamfered skirt board and a dried spill of paper pulp has stained one margin.

**Surround.** a materials recovery facility: the chute mouths ranged along the far side of the belt with painted stream colours, a dust-extraction hood above, a stair to the picking platform, and the baler's caged frame in the depth behind.

**Lighting.** cool task lighting mounted over the belt aimed down and slightly toward camera, bright and shadow-filling so items on the dark belt read clearly and no chute mouth falls into blackness.

**Active object.** a moulded polymer bottle crate lid or a rigid container blank, roughly 300 by 200 mm, presented flat on the belt.

**Construction features.**
- a moulded perimeter lip with a snap-on bead running the full edge
- a ribbed underside with a lattice of stiffening webs on a regular pitch
- two recessed finger slots moulded into opposite edges
- a hinge stub at one end where a lid section was snapped off
- an embossed recycling arrow relief on the underside, kept face down so no glyph is visible

**Materials.** matte moulded polymer with a slightly chalky bloom from handling; against a black belt the saturated stream colours are maximally separated, which makes this one of the highest-contrast settings in the library for a hue gate.

**Use marks.**
- scuffed grey belt-rubber transfer along one edge of each item
- a crushed corner on the item that has been through a baler feed
- a dulled, slightly hazed patch where a label was steamed off

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a dust-extraction hood | the line is ventilated | above the belt at the top of frame, never over the picking zone in plan |
| a pair of cut-resistant gloves on a rail hook | pickers hang gloves at the station | on the platform rail at the left edge, off the belt |
| a stair tread and handrail | pickers reach the platform by it | cropped at the right edge, behind the chute line |
| a chute mouth lip with a rubber curtain | items drop through it to the bunker | along the far side of the belt, outside the belt's travelled surface |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red stream item and the red-painted chute mouth for one fraction |
| orange | an orange item |
| yellow | a yellow item and the yellow chute for mixed plastics |
| green | a green item and a green chute mouth |
| cyan | a turquoise item - moulded polymer covers it honestly |
| blue | a blue item and the blue chute for paper |
| magenta | a magenta item, produced in commodity mouldings |

**Fit conditions.** The black belt gives the best possible hue separation, so this is the setting of choice where several saturated movers must be told apart. Not for metric answers under a three-quarter camera. Do not use where movers must be still for the whole clip - the belt implies motion, which the motion sentence must then account for.

**Answer risks.**
- T26 - recycling mouldings carry resin codes and arrows; specify every item face down or blank and ban all symbols, numerals and codes
- T27 - a belt runs continuously; if the abstract shows objects stationary for part of the clip, either declare the line stopped or choose another setting
- T23 - the belt's travelled surface is the task envelope; hood, gloves, stair and chute lips stay outside it
- T20 - the three-quarter camera bars any size, length or angle answer

---

## PLACE-26 - Fixings-shop bin wall

`fixings_bin_wall` · **pick-and-place, sorting-ordering, packing-fitting** · from the side at eye level · indoor · retail/warehouse/industrial · surface: bin wall

**Activity.** a hardware shop re-facing its fixings wall: open-fronted bins are lifted onto their louvre rails so each column holds one size run from the top down.

**Surface.** a louvred steel bin wall standing vertical and square to camera: pressed horizontal louvre rails in a pale grey powder coat, each louvre catching a narrow straight highlight along its fold; the coat is rubbed to bare steel along the louvre lips and a brown rust freckle has started at one screw fixing.

**Surround.** a small hardware shop: a timber-fronted sales counter edge cropped at the bottom, a coil of chain on a wall bracket, a length of cut-to-size studding leaning in a corner, and the shop's window light spilling in from the left.

**Lighting.** daylight from a shop window at the left plus a cool ceiling wash, giving even frontal light on the bin faces with a soft directional gradient across the wall that keeps the bins on the right slightly cooler.

**Active object.** an open-fronted louvre bin, 210 mm deep by 140 mm wide by 130 mm tall, in three stock sizes on the same wall.

**Construction features.**
- a moulded rear hanger hook that keys over the louvre rail, visible at the top rear edge
- a sloped open front with a rolled lip for scooping, and a stepped label recess left empty
- moulded side windows with a raised bead so the contents level can be seen
- internal stacking ribs and a moulded dividing slot at the mid-point
- a flat base with four moulded feet that let the bin stand on a counter

**Materials.** injection-moulded polypropylene with a matte grain that holds saturated colour dead flat, against the powder-coated steel of the rails; because the bin's front is open, the interior shadow gives each bin a dark core that stops the wall reading as a flat colour chart.

**Use marks.**
- a polished smooth patch on the front lip of the bins reached into most often
- a stress-whitened crack at one hanger hook that has been over-loaded
- grey metal dust settled in the moulded dividing slot of the bins holding screws

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a coil of chain on a wall bracket | chain is sold by the metre at the wall | top-right of frame, above the bin field |
| a length of cut studding leaning in a corner | long stock stands at the wall end | cropped at the left edge, beside the wall |
| a scoop on a hook | loose fixings are scooped from the bins | on a rail at the far right, outside the working columns |
| a counter edge with a small brass weight | loose goods are weighed out | bottom edge of frame, below every bin |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red bin - louvre bins are stocked in fully saturated moulded colours |
| orange | an orange bin |
| yellow | a yellow bin, the commonest single colour |
| green | a green bin |
| cyan | a turquoise bin; produced in several ranges, so name it |
| blue | a blue bin |
| magenta | a magenta bin, unusual but produced; name it explicitly |

**Fit conditions.** A vertical rail wall gives a genuine column-and-row structure for shift and swap families without inventing a grid. Bins hang, so nothing rests unsupported. Not for families whose objects must travel across open ground. Label recesses must be specified empty, since a fixings wall is otherwise dense with text.

**Answer risks.**
- T26 - every real bin carries a size label; state the recesses empty and ban labels, numerals and part codes
- T14 - a bin hangs on a louvre or stands on the counter; a pasted endpoint between two rails is unrealisable
- T23 - the bin columns are the task envelope; chain, studding, scoop and weight stay outside them
- T24 - a wall holds many bins of one colour; state the exact count of each tracked hue and give the remaining bins a neutral grey

---

## PLACE-27 - Die-cut blank skid at a box maker

`diecut_blank_skid` · **packing-fitting, sorting-ordering, pick-and-place** · from directly above · indoor · retail/warehouse/industrial · surface: skid

**Activity.** a nesting check before a print run: die-cut blanks are laid out on the skid deck to confirm the shapes nest without overlap before the sheet is committed.

**Surface.** a plywood skid deck, birch-faced with a clear matte lacquer, its grain a fine pale figure with two darker patch repairs; the deck edges are bruised and fluffed where forks have entered, and a faint grid of pencil setting-out ticks survives along one side.

**Surround.** a carton factory: the delivery end of a die-cutting press cropped at the top of frame, a stack of stripped waste in a wheeled bin, a strapping dispenser on a post, and the roof-light wash of the factory bay beyond.

**Lighting.** diffuse daylight from a roof light directly above, flat and cool, so the blanks read as clean flat shapes with a fine shadow line at every cut edge and no gloss anywhere.

**Active object.** a die-cut carton blank in dyed pulp board, 320 by 240 mm across the flat, 1.5 mm thick, in three nested sizes.

**Construction features.**
- crisp die-cut edges with a slight fibre burr on the underside only
- creased fold lines pressed as shallow valleys with a visible fibre sheen along each crease
- punched finger holes with a clean cut radius and a bevelled lower lip
- interlocking tab-and-slot cutouts along two edges that mate with the neighbouring blank
- a laminated edge showing the dyed face over a pale core

**Materials.** dyed solid pulp board with a matte uncoated face that reads as a completely even colour field and a paler unfinished core at every cut edge - the core line is what makes the cut geometry legible rather than a printed shape.

**Use marks.**
- a softened, slightly furred corner on the blank taken from the bottom of the stack
- a faint press-roller sheen across the centre of the blanks that ran last
- a shallow dent on one crease where the blank was stacked against a strap

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a wheeled waste bin of stripped offcuts | the press strips waste as it runs | at the top-right, off the skid deck |
| a strapping dispenser on a post | finished stacks are strapped | left edge, beyond the deck |
| a nest of spare skid battens | skids are built up to height | bottom-left corner on the floor, outside the deck |
| a rubber-faced cut-edge sample block | cut quality is checked against it | on the deck's outer margin at the bottom edge, clear of the laid blanks |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red dyed pulp board - solid-dyed boards come in a full range |
| orange | an orange board |
| yellow | a yellow board |
| green | a green board |
| cyan | a turquoise board, a stock colour in dyed pulp ranges |
| blue | a blue board |
| magenta | a magenta board |

**Fit conditions.** Die-cut edges are machine-exact, which makes this the right setting for shape predicates and exact nesting where the margin is thin. Board is rigid enough to keep its outline but not to stand: everything must lie flat. Not for stacking, toppling or standing families.

**Answer risks.**
- T16 - the fibre burr is the only edge irregularity and it is on the underside; state it explicitly so no hem or fray can change a shape predicate
- T17 - board bends if handled; state that each blank lies flat and unbowed for the whole clip
- T26 - carton blanks usually carry print; specify unprinted dyed board and ban every mark
- T23 - the nesting area is the task envelope; waste bin, dispenser, battens and sample block stay on the margins

---

## PLACE-28 - Chocolatier's boxing insert

`praline_box_insert` · **packing-fitting, pick-and-place, sorting-ordering** · from directly above · indoor · kitchen/food · surface: box insert

**Activity.** a box being filled at the end of a shift: finished pralines are set into the moulded compartments of the presentation insert, one per well.

**Surface.** a moulded pulp presentation insert seated in an open rigid box: a tray of shallow square wells with radiused corners and sloping walls, in a warm chalk-white pulp whose surface is finely granular and wholly matte; one well's rim is slightly compressed where a praline sat warm, and a faint cocoa smear marks the divider between two wells.

**Surround.** a chocolatier's finishing room: a marble slab edge at the top of frame, a stack of flat box lids with plain covered faces, a dipping fork resting across a bowl rim, and a cool room's glazed door beyond.

**Lighting.** a broad soft north-facing window light from the left, cool and shadow-poor, chosen so the tempered shells show their satin gloss as a soft sweep rather than a hard pinpoint.

**Active object.** a moulded praline baton, 37 by 16 by 14 mm, and its round sibling at 26 mm diameter.

**Construction features.**
- a moulded diagonal ridge running the length of the top face, catching one clean highlight
- a thin shell seam around the base perimeter where the mould halves met
- a flat finishing base with a visible scraped edge from the mould
- a cut sample showing the filling as a distinct pale core inside the shell
- sparse cocoa-butter decoration painted in two or three strokes, deliberately not correlated with position

**Materials.** tempered chocolate shell with a true satin gloss over a matte filling core; against a chalk-white pulp insert the coloured shells read at full saturation, and the gloss is soft enough under window light that no highlight eats the hue.

**Use marks.**
- a faint fingerprint bloom on the base edge of one baton, away from the top face
- a slightly dulled shell on the praline that sat nearest the room's warm side
- a dusting of cocoa powder caught in the insert's corner radius under one well

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of plain flat box lids | boxes are closed as they are filled | top-right, off the insert |
| a dipping fork across a bowl rim | shells are finished by hand at the same bench | left edge, beyond the box |
| a folded parchment strip | parchment separates layers | bottom-left corner, outside the well field |
| a polycarbonate mould with two empty cavities | the batch came out of it | cropped at the top edge, behind the box |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red cocoa-butter coloured shell - coloured cocoa butter is a real chocolatier's material and covers the gamut |
| orange | an orange shell |
| yellow | a yellow shell |
| green | a green shell (pistachio convention) |
| cyan | a turquoise shell - coloured cocoa butter genuinely reaches it |
| blue | a blue shell |
| magenta | a magenta shell (raspberry convention) |

**Fit conditions.** Compartment wells give an exact aperture fit with a real reason, which suits packing families. Chocolate is temperature-sensitive: never stage a clip that implies a long real duration or a warm room. Not for families whose movers slide across a surface, and not for any family whose answer depends on a shape predicate, since a moulded confection has soft radii.

**Answer risks.**
- T16 - moulded confectionery has generous radii and a shell seam; do not use it where a shape predicate's margin is thin
- T17 - chocolate deforms and blooms; state that the pieces are rigid, tempered and unchanged for the whole clip
- T14 - a praline rests in a well or on the insert's flat land; a pasted endpoint on a divider rib is unstable and must be avoided
- T29 - the cocoa-butter strokes must be alternated without correlating with which well is the answer

---

## PLACE-29 - Patisserie macaron sheet

`macaron_perforated_sheet` · **sorting-ordering, pick-and-place** · from directly above · indoor · kitchen/food · surface: baking sheet

**Activity.** shells being paired and graded after baking: macarons are moved across the sheet into matched rows by size and colour before they are filled.

**Surface.** a perforated aluminium baking sheet with a rolled edge, matte anodised grey with a regular field of small round perforations that each catch a faint dark dot; the sheet is slightly warped along one diagonal from oven cycles, and a pale caramelised ghost marks where sugar once ran.

**Surround.** a patisserie finishing room: a cooling rack of further sheets at the top of frame, a piping bag lying nozzle-up in a jug, a dredger with a mesh top, and the stainless front of a blast chiller in the background.

**Lighting.** cool diffused daylight from a high window, soft and almost shadowless, which keeps the shells' matte crusts even in tone and stops the pied feet from casting confusing marks.

**Active object.** a French macaron shell, 40 mm diameter by 12 mm tall, in a 30 mm and a 50 mm sibling size.

**Construction features.**
- a smooth domed top with a fine eggshell crust and a faint rise mark at the centre
- a ruffled foot ring around the base where the shell lifted during baking
- a flat base face that lets the shell sit square
- a hairline crack on one shell's crust that reveals the paler interior
- a slight lip overhang where the batter spread past its piped circle

**Materials.** a matte meringue crust that holds a dyed colour without any specular at all - one of the most hue-stable food surfaces available - over a paler porous interior visible at the cracked shell and the foot.

**Use marks.**
- a dulled patch on the crust of the shell handled first
- a few loose almond crumbs caught in the sheet's perforations beneath one row
- a slightly flattened foot on the shell that sat nearest the oven's hot corner

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a cooling rack carrying a second sheet | batches queue to cool | top of frame, behind and above the working sheet |
| a piping bag nozzle-up in a jug | shells are filled after grading | right edge, off the sheet |
| a mesh-top dredger | shells are dusted before service | bottom-left corner, outside the laid rows |
| a folded square of parchment | sheets are lined | left edge, half under the sheet's rolled rim |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red shell - macaron batter is coloured with gel and reaches full saturation |
| orange | an orange shell |
| yellow | a yellow shell |
| green | a green shell |
| cyan | a turquoise shell - gel colour genuinely reaches a clean cyan |
| blue | a blue shell |
| magenta | a magenta shell, the classic raspberry colour |

**Fit conditions.** One of the few food settings that spans all seven hues honestly, and its matte crust is ideal for hue gating. Shells come in a real size run for size-order families. Not for packing or aperture fitting, and not where movers must be rigid under contact - a macaron crushes.

**Answer risks.**
- T17 - a macaron is fragile and would crush on contact; use only where movers never touch, and state they are rigid and unchanged through the clip
- T16 - the ruffled foot makes the outline slightly irregular; do not use for a thin-margin shape predicate
- T20 - keep the camera directly above if the answer is a size order, since shell diameter is the graded quantity
- T29 - colour and size must be decorrelated, or the scene answers a size question by colour

---

## PLACE-30 - Gelateria lolly-mould rack

`lolly_mould_rack` · **packing-fitting, pick-and-place, sorting-ordering** · from directly above · indoor · kitchen/food · surface: mould rack

**Activity.** a batch being set: filled lolly moulds are dropped into the rack's slots so the whole tray can go into the blast freezer together.

**Surface.** a stainless lolly-mould rack: a folded sheet with a grid of rectangular slots, its brushed finish reading as a fine anisotropic streak that falls away from camera; the slot lips are polished bright by repeated insertion and a ring of hard-water scale has dried around one drain hole.

**Surround.** a gelateria back room: a blast-freezer door with a chunky latch at the top of frame, a scale on a rubber mat, a bain-marie of fruit purée with a ladle across it, and hanging strip curtains at a doorway beyond.

**Lighting.** cold even ceiling light from directly above, bounced slightly by the stainless so the ice-lolly bodies glow with transmitted colour rather than surface reflection.

**Active object.** a moulded ice lolly in a clear polypropylene mould, the body 95 by 45 by 20 mm on a flat wooden stick.

**Construction features.**
- a tapered mould cavity with a moulded draft and a rounded nose so the lolly releases
- a stick slot in the mould lid that holds the stick square and central
- a moulded rim flange that sits on the rack's slot lips
- a fill line embossed inside the cavity wall as a raised bead, not a numeral
- a vent notch at one corner of the lid so air escapes as it fills

**Materials.** translucent frozen fruit body inside optically clear polypropylene: the colour is carried by transmission rather than surface, so it stays saturated under cold light, and the ice crystals scatter enough that the body reads as a solid colour block rather than a transparent one.

**Use marks.**
- frost bloom collected in the mould's vent notch and along the rim flange
- a hairline crazing on the lid of the mould opened most often
- a pale scale ring on the rack around the drain hole nearest the sink

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a bain-marie of fruit purée with a ladle across the rim | moulds are filled from it | top-left, off the rack |
| a bundle of spare wooden sticks in a jar | sticks are set as the moulds fill | top-right corner, outside the slot field |
| a scale on a rubber mat | batches are weighed | bottom-left, beside the rack |
| a chilled steel tray | finished lollies are turned out onto it | right edge, clear of the rack slots |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red fruit body (strawberry) - the transmitted colour is fully saturated |
| orange | an orange body (mango) |
| yellow | a yellow body (lemon) |
| green | a green body (kiwi or mint) |
| cyan | a turquoise body from a blue-spirulina or butterfly-pea base - a genuinely natural cyan |
| blue | a blue body from the same base at a different pH |
| magenta | a magenta body (raspberry or dragonfruit) |

**Fit conditions.** Slots give an exact aperture with a real cause. Because the colour is transmitted, the lighting must stay cold and frontal; a warm key would shift every hue. Not for families whose movers must be opaque, and not for long implied durations - a lolly melts.

**Answer risks.**
- T25 - transmitted colour is highly sensitive to the light's own colour; specify neutral cold light and check every body hue against the abstract's track hues
- T30 - a translucent object can read as low-saturation if lit from the front only; require the rack to bounce light through the bodies
- T27 - melting implies a real clock; keep the clip short and the room cold in the brief
- T14 - a mould rests in a slot or on the bench; an endpoint half into a slot is unrealisable

---

## PLACE-31 - Preserving kitchen lid quarter-turn

`preserve_lid_quarter_turn` · **rotation-alignment** · from directly above · indoor · kitchen/food · surface: worktop

**Activity.** a batch of preserves being finished: each screw band is turned until its painted witness stripe lines up with the mark on the jar shoulder, so the seal torque can be checked at a glance.

**Surface.** an enamelled cast-iron kitchen worktop insert, a deep cream vitreous surface with a subtle orange-peel texture and a chipped arris at one corner showing the dark iron; a faint amber ring marks where a hot pan stood and a fine scratch runs diagonally under the jar row.

**Surround.** a domestic preserving kitchen: a window with a half-drawn linen blind at the top of frame, a copper preserving pan on the hob edge, a rack of clean jars upside down on a cloth, and a hanging bunch of dried bay beyond.

**Lighting.** soft daylight from the window at the top of frame, falling across the lids so the painted witness stripes cast a thread of shadow and the band knurling reads as a ring of fine vertical ticks.

**Active object.** a two-piece preserving lid: a 70 mm screw band over a flat sealing disc, on a 250 ml jar.

**Construction features.**
- a knurled band edge with regular vertical ribbing around the full circumference
- a rolled top opening in the band through which the flat disc shows
- a painted witness stripe across the band's knurl, the only orientation cue on the part
- a domed sealing disc with a concentric compound ring pressed into its underside
- a raised registration lug at the jar's shoulder that the stripe is aligned to

**Materials.** lacquered tinplate with a satin sheen that holds a strong painted colour, over a matte sealing compound; the knurling breaks the specular into a ring of small highlights so the band never blows out to white under window light.

**Use marks.**
- a scuffed stripe on the band that has been turned most often, the paint thinned at the knurl crests
- a faint rust freckle inside one band's rolled edge where it was washed and not dried
- a sticky amber drip dried on the jar shoulder below one band, away from the registration lug

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a copper preserving pan on the hob edge | the batch has just come off the heat | top-right, behind the jar row |
| a jar lifter with rubber jaws | hot jars are moved with it | left edge, off the worktop insert |
| a folded muslin square | rims are wiped before sealing | bottom-left corner, clear of every jar |
| a wooden-handled ladle across a jug | jars are filled from the jug | cropped at the top edge, behind the pan |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted screw band - preserving bands are lacquered in a full colour range |
| orange | an orange band |
| yellow | a yellow band |
| green | a green band |
| cyan | a turquoise band, produced in decorative preserving ranges |
| blue | a blue band |
| magenta | a magenta band |

**Fit conditions.** A screw band gives a genuine rotation about a fixed centre with a visible orientation cue, so this is a true rotation-alignment setting. The band is circular, so the ONLY orientation evidence is the painted stripe - it must be wide enough to read at 960x640. Not for families where the object must also translate.

**Answer risks.**
- T18 - a screw band is rotationally symmetric apart from its stripe; the stripe must be broad and high-contrast or the rotation is invisible and the answer unverifiable
- T26 - preserving lids are usually printed; specify plain lacquered bands with a painted stripe only and ban all lettering
- T25 - a warm kitchen light would shift the band hues; specify neutral daylight
- T20 - keep the camera directly above so the turn angle is measured in the plane, not foreshortened

---

## PLACE-32 - Cheese cave turning shelves

`cheese_cave_planks` · **rotation-alignment, sorting-ordering, pick-and-place** · from a low three-quarter angle · indoor · kitchen/food · surface: plank shelf

**Activity.** an affinage round: each wheel is given a quarter turn on its plank so it ages evenly, and the newest wheels are moved along the shelf into date order.

**Surface.** unplaned spruce ageing planks on a steel shelf frame, a pale silver-grey timber with a raised soft grain and darker resin streaks; the planks are dished where wheels have stood, dusted with a fine white mould bloom, and one board carries a dark ring stain from a wetter cheese.

**Surround.** a maturing cave: brick-vaulted ceiling receding above, further shelf bays running into the depth, a humidity gauge face turned away, and a stone floor with a shallow drain channel at the bottom of frame.

**Lighting.** a single soft wall-washed lamp from the left at low intensity, deliberately dim and cool, raking along the planks so wax rinds catch a long soft sheen and the wheels' cut edges stay legible.

**Active object.** a waxed cheese truckle, 180 mm diameter by 150 mm tall, with a 110 mm baby sibling.

**Construction features.**
- a poured wax coat with a visible pouring lip line running around the upper shoulder
- a cloth-bound band under the wax showing its weave as a faint texture
- a flat trimmed top face with a raised rim where the wax pooled
- a shallow moulded impression from the mould's base on the underside
- a painted bloom of a second wax colour applied as a broad stripe across the top, the only orientation cue

**Materials.** hard cheese wax with a waxy semi-gloss that holds a dense colour and dulls where it has been handled, over a cloth binding whose weave breaks the surface; the low raking light makes the wax read as a soft-sheened solid rather than a plastic shell.

**Use marks.**
- a dulled band around the wheel's equator where hands grip it at each turn
- a plank-grain impression pressed into the wax of the wheel that has stood longest
- a small wax chip at one rim, sited away from the painted stripe

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a cheese iron in a wall clip | wheels are sampled during ageing | on the wall at the right edge, beyond the shelf |
| a stiff brush on a hook | rinds are brushed at each turn | top-left, above the working shelf |
| a stack of clean spare planks | planks are swapped as they damp | bottom-right on the floor, below the shelf |
| a shallow drain channel in the stone floor | the cave is washed down | along the bottom edge of frame |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red wax coat - red is the traditional truckle wax and is fully saturated |
| orange | an orange wax coat, used for annatto-washed cheeses |
| yellow | a yellow wax coat |
| green | a green wax coat, used for herb varieties |
| blue | a blue wax coat, a real convention for blue-veined cheese |

*Cannot be carried here: **cyan** - not available in cheese wax; do not stage a cyan element here; **magenta** - not conventional in cheese wax; avoid unless the brief openly names a novelty wax.*

**Fit conditions.** A quarter turn on a plank is a genuine affinage action with a visible cue, so this suits rotation families - but only if the painted stripe is broad. The three-quarter camera bars metric answers. The gamut is limited to traditional wax colours; choose another setting for cyan or magenta.

**Answer risks.**
- T18 - a cheese wheel is a cylinder and rotationally symmetric; the painted stripe is the only evidence of a turn and must be wide, high-contrast and unambiguous
- T20 - the three-quarter view foreshortens the wheels into ellipses; never use it for a diameter comparison
- T15 - wax colours are conventional; do not invent a cyan or magenta wheel
- T14 - a truckle rests flat on a plank; an endpoint on its curved side is a different, unstable pose and must be avoided

---

## PLACE-33 - Cake-decorating banding wheel

`cake_banding_wheel` · **rotation-alignment** · from directly above · indoor · kitchen/food · surface: wheel head

**Activity.** a decorated tier being indexed: the banding wheel is turned so the next panel of the design faces the decorator, stopping at each marked index.

**Surface.** a cast-iron banding wheel head, 300 mm across, painted matte black with a turned concentric relief and eight cast index notches around the rim; the paint is worn to bare metal on the rim crown where hands drive it, and dried buttercream has set in two of the notches.

**Surround.** a home bakery: a marble slab corner cropped at one edge, a turntable scraper hooked on a jar, a tall gateau box with its lid folded open and a tiled splashback behind.

**Lighting.** even overhead daylight through a roof light directly above, so the cake's top face reads flat and each piped element casts a short true shadow that indexes the rotation clearly.

**Active object.** a round decorated tier, 200 mm diameter by 90 mm tall, sitting on a thin cake drum on the wheel.

**Construction features.**
- a sharply combed side face with regular vertical ridges from the scraper
- a piped shell border around the top edge, each shell a discrete moulded form
- a single asymmetric piped chevron across the top face - the declared orientation cue
- a thin cake drum with a wrapped edge ribbon and a visible overlap joint
- a cut section at the rear showing the sponge and filling layers

**Materials.** buttercream with a matte, slightly open surface that holds a dyed colour dead flat, against the satin ribbon of the drum edge; nothing in the object is glossy, which makes the top face an unusually reliable hue field from directly above.

**Use marks.**
- a smoothed patch on the combed side where the scraper was lifted off
- a fingerprint in the border at the rear, deliberately away from the chevron
- crumb caught in the drum's ribbon overlap

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a turntable scraper hooked over a jar | the sides were combed with it | top-right, off the wheel head |
| a gateau box with the lid folded open | the tier is boxed when finished | left edge, beyond the wheel |
| a piping bag with a star nozzle, folded closed | the border was piped with it | bottom-left corner, clear of the wheel |
| a small bowl of coloured buttercream | colour is mixed at the same station | bottom-right, outside the wheel's circle |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-dyed buttercream - gel colour reaches full saturation in a matte cream |
| orange | an orange buttercream |
| yellow | a yellow buttercream |
| green | a green buttercream |
| cyan | a turquoise buttercream - gel colour genuinely reaches it |
| blue | a blue buttercream |
| magenta | a magenta buttercream |

**Fit conditions.** A banding wheel is an honest in-plane rotation about a fixed centre with cast index notches, which is exactly what a rotate-by-a-stated-angle family needs. The tier MUST carry an asymmetric cue - a plain round cake rotated 90 degrees is a no-op. Not for translation families, and not where the object must be rigid under contact.

**Answer risks.**
- T18 - a round cake is rotationally symmetric; the asymmetric piped chevron is what makes the rotation visible and must be stated and kept legible at 960x640
- T17 - buttercream deforms; state that nothing touches the tier during the turn
- T21 - the wheel rotates the OBJECT, not the camera; never use this setting for a camera-orbit family, where it would answer a different question
- T25 - a warm kitchen light would shift the dyed cream hue; specify neutral daylight

---

## PLACE-34 - Beach-hire deckchair row

`deckchair_hire_shingle` · **pick-and-place, sorting-ordering, packing-fitting** · from a low three-quarter angle · outdoor · leisure/outdoor · surface: shingle terrace

**Activity.** a hire concession opening for the day: deckchairs are carried out and set on the marked pitches along the terrace, grouped so each stripe pattern stands together.

**Surface.** a raked shingle terrace behind the sea wall: rounded flint pebbles in mixed grey, buff and rust, raked into shallow parallel furrows that hold their own micro-shadow; the shingle is trodden into a compacted pale path along the frontage and a painted pitch number stencil has worn away to a ghost on the concrete edging.

**Surround.** an English seafront: a painted sea wall with a handrail along the top of frame, a shuttered hire kiosk at one side, a row of beach huts receding in the distance, and the flat grey sea and sky beyond the wall.

**Lighting.** bright overcast coastal daylight from a high, wholly diffuse sky, so the striped canvas reads as flat colour with no hot edge and the shingle stays a neutral desaturated field behind it.

**Active object.** a folding beach deckchair, about 600 mm wide by 1100 mm long when open, standing on the shingle.

**Construction features.**
- a hinged X-frame of turned hardwood rails with a brass pivot pin at each joint
- a striped canvas sling tacked over the top rail with a visible row of domed tacks
- a notched back rail with three recline positions cut as shallow steps
- a foot rail with a turned bead where it meets the side rails
- a folded hem down each edge of the canvas with a double row of stitching

**Materials.** woven canvas deckchair stripe - a matte cotton weave whose texture breaks the colour into fine threads and holds a saturated dyed hue without any sheen - over varnished hardwood that carries a narrow satin highlight along each rail.

**Use marks.**
- a sun-faded band across the canvas where the chairs were stacked with the top edge exposed
- varnish worn through to bare timber on the top rail where the chairs are carried
- shingle grit ground into the foot rail's underside on the chairs set out first

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a shuttered hire kiosk | the chairs are hired from it | at the left edge, beyond the pitch row |
| a stack of folded chairs on a trolley | the rest of the stock waits to be set out | top-right, behind the row and off every pitch |
| a shingle rake leaning on the sea wall | the terrace is raked each morning | against the wall at the top of frame |
| a galvanised litter bin bolted to the concrete | seafront furniture is fixed | bottom-right, outside the pitch row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-striped canvas - deckchair stripe is woven in fully saturated dyed cotton |
| orange | an orange-striped canvas |
| yellow | a yellow-striped canvas |
| green | a green-striped canvas |
| cyan | a turquoise-striped canvas, a traditional seaside stripe and an honest cyan |
| blue | a blue-striped canvas |
| magenta | a magenta-striped canvas |

**Fit conditions.** The pitches are marked positions and the chairs are carried to them, so this fits placement and grouping families. A striped canvas is TWO colours: the brief must name which stripe carries the tracked hue and keep the other stripe near-neutral, or use a plain-canvas chair. Not for families whose movers slide, stack or collide, and the three-quarter camera bars metric answers.

**Answer risks.**
- T15 - a stripe splits the object's colour; specify a wide dominant stripe in the tracked hue with a cream companion stripe, or the hue blob will be half the size the gate expects
- T14 - a deckchair stands only when opened onto its notch; a pasted endpoint of a folded chair standing upright is unrealisable
- T20 - the three-quarter camera foreshortens the row; never use it for a size or spacing answer
- T23 - the pitch row is the task envelope; kiosk, trolley, rake and bin stay behind the wall or outside the row

---

## PLACE-35 - Bento compartment packing

`bento_compartments` · **packing-fitting, pick-and-place, sorting-ordering** · from directly above · indoor · kitchen/food/domestic · surface: tray

**Activity.** a lunch being packed: prepared items are set into the fitted compartments of a lacquer box so each well is filled once and the lid will close flat.

**Surface.** a lacquered bento tray, its interior divided into five wells of different sizes by moulded partitions; the lacquer is a deep even black-brown with a soft sheen that reads as a broad gradient rather than a mirror, one partition edge is worn through to a paler undercoat, and a faint knife tick scores one well's floor.

**Surround.** a small home kitchen: a dish cloth folded over a rail at the top of frame, a chopping board stood on edge in a slot, a rice cooker's shut lid in the background, and a window's pale reflection on a tiled splashback.

**Lighting.** soft daylight from a window to the left, low-contrast and neutral, so each compartment's interior is filled rather than shadowed and the food colours read at their true saturation.

**Active object.** a prepared food component - a 45 mm rolled omelette slice, a 35 mm blanched broccoli floret, a 30 mm pickled radish round - each rigid enough to keep its shape.

**Construction features.**
- a rolled omelette slice showing its concentric layer spiral at the cut face
- a broccoli floret with a cut stem face, a branching stalk and a dense bud head
- a pickled radish round with a coloured rim and a paler core, cut square across
- a silicone divider cup with a fluted concertina wall standing in one well
- a moulded partition with a radiused corner where two wells meet

**Materials.** matte cooked and pickled surfaces that hold their colour without a highlight, against the soft sheen of the lacquer and the semi-translucent silicone cup; food here is mostly diffuse, which keeps the hue reading stable.

**Use marks.**
- a scuffed partition edge worn to undercoat where the lid rubs
- a faint knife tick in one well's floor from cutting in place
- a soy stain darkening the lacquer in one corner radius

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a silicone divider cup in a spare well | wells are subdivided when needed | in an unused well at the tray's far corner, outside the packing sequence |
| a pair of chopsticks on a rest | items are placed with them | top-right, off the tray |
| a folded dish cloth | the tray is wiped before the lid goes on | bottom-left corner, outside the tray |
| a small sauce bottle with a shut cap | dressing is added at the table | right edge, beside the tray |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pickled radish or a cherry tomato half |
| orange | a blanched carrot baton |
| yellow | a rolled omelette slice |
| green | a blanched broccoli floret or a snap pea |
| magenta | a pickled red-cabbage round, whose colour is genuinely magenta |

*Cannot be carried here: **cyan** - not available in food without dye; a butterfly-pea jelly cube is the only honest option and must be named; **blue** - not available naturally; use a butterfly-pea jelly cube and say so.*

**Fit conditions.** Compartments of different sizes give a real fitting problem where the answer is which item goes in which well. The natural food gamut lacks cyan and blue: do not choose this setting for a family whose abstract carries those hues unless the brief buys a butterfly-pea jelly. Not for families needing rigid contact between movers.

**Answer risks.**
- T15 - food colours cover the warm half of the gamut well and the cool half badly; check the abstract's hues before selecting this setting
- T17 - food deforms; state that each component is rigid and unchanged, and keep movers from touching
- T16 - cut food has irregular edges; never use it where a shape predicate's margin is thin
- T14 - an item rests in a well or on a partition land; a pasted endpoint straddling two wells is unstable

---

## PLACE-36 - Butler-sink dish rack

`dish_rack_slots` · **sorting-ordering, packing-fitting, pick-and-place** · from the side at eye level · indoor · kitchen/food/domestic · surface: dish rack

**Activity.** a rack being loaded after washing up: plates are slid into the rack's wire slots in size order so the largest stand at the back and drain first.

**Surface.** a chrome-wire draining rack standing over a fireclay butler sink: parallel wire tines rising in a regular comb, each wire catching a thin bright line along its top, with a plastic-dipped foot at each corner; two tines are slightly splayed from years of heavy plates, and limescale has crusted where the rack sits in a puddle.

**Surround.** a farmhouse scullery: the deep fireclay sink below, a mixer tap with a swan neck at the left, a tiled splashback behind with grout lines running level, and a window sill with a soap dish beyond.

**Lighting.** daylight from the window at the right raking across the rack, keeping the wire tines as thin bright lines and lighting the plate faces frontally so their glaze colour reads flat.

**Active object.** a glazed stoneware plate, 270 mm side plate to 310 mm dinner plate diameter, standing on edge in a slot.

**Construction features.**
- a rolled rim with a slight thickening that catches a continuous highlight
- a wide flat well with a defined shoulder where it steps up to the rim
- an unglazed foot ring on the underside showing the raw clay body
- a reactive glaze break to a paler line along the rim where the glaze ran thin
- a fine crazing network across the well of the oldest plate

**Materials.** a satin stoneware glaze with a pooled deeper tone in the well and a paler break at the rim - a genuinely two-tone surface that stops the plate reading as a flat disc, while staying matte enough that no highlight eats the hue.

**Use marks.**
- knife scoring in a fan across the well of the plate used most
- a chipped rim on one plate, positioned at the bottom where it sits in the slot
- limescale ghosting on the foot ring of the plate that dries last

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mixer tap with a swan neck | the sink is where the plates were washed | at the left edge, behind the rack |
| a soap dish on the window sill | washing-up kit lives on the sill | top-right, above and behind the rack |
| a folded tea towel over the sink edge | plates are dried after draining | bottom-left, below the rack |
| a bottle brush standing in a jar | it lives beside the sink | right edge, beyond the last slot |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-glazed plate - stoneware glazes reach a strong red with the right stain |
| orange | an orange-glazed plate |
| yellow | a yellow-glazed plate |
| green | a green-glazed plate, a studio staple |
| cyan | a turquoise-glazed plate - copper turquoise is one of the most reliable ceramic cyans |
| blue | a cobalt blue plate |
| magenta | difficult at stoneware temperature; specify an earthenware plate or drop magenta here |

**Fit conditions.** Plates in a rack give a true size run standing in one plane, which suits size-order families - but only if the camera is square to that plane. Slots give an exact aperture for a fitting family. Not for plan-view families, and not for anything requiring the objects to lie flat.

**Answer risks.**
- T20 - at eye level the rack recedes slightly; require the rack square to the sensor and every plate in one plane if the answer is a diameter order
- T22 - a wet sink and a chrome rack both reflect; specify the sink dry and the rack free of standing water so no plate is doubled
- T14 - a plate stands only in a slot; a pasted endpoint between slots would have the plate falling
- T15 - magenta is not reliable in stoneware; check the abstract's hues before selecting this setting

---

## PLACE-37 - Windowsill propagator modules

`windowsill_module_cells` · **pick-and-place, swap-and-reorder, packing-fitting** · from directly above · indoor · kitchen/food/domestic · surface: tray

**Activity.** seedlings being pricked out on a kitchen windowsill: plugs are moved between the cells of a module tray so each variety ends up in its own block.

**Surface.** a rigid module tray of moulded cells sitting on a painted timber sill: a regular grid of tapered square wells in a dark matte polypropylene, each with a drainage cross moulded into its base; compost has spilled into the lands between cells and one cell rim is deformed where it was levered out too hard.

**Surround.** a kitchen windowsill: the window's glazing bar and a strip of grey sky at the top of frame, a terracotta saucer of gravel at one end, a hand mister with the trigger locked, and the edge of a curtain hanging at the side.

**Lighting.** cool north window light falling from the top of frame across the tray, giving each cell a soft interior shadow that makes the grid read three-dimensionally without hiding any cell's contents.

**Active object.** a compost plug, 35 mm square by 45 mm deep, carrying a single seedling with two true leaves, and its coloured cell marker.

**Construction features.**
- a moulded cell with a square taper and four internal ribs that release the plug cleanly
- a drainage cross cut through each cell base with a raised centre boss
- a plug with a visible root mat binding its outer face and a squared shoulder at the top
- a T-shaped marker stake pressed into the plug's corner with a moulded grip head
- a tray rim flange with moulded stacking lugs at both ends

**Materials.** matte moulded polypropylene, dark and non-reflective, against dark damp compost and the satin blade of a leaf; the colour is carried entirely by the plastic markers, which are dead matte and read perfectly flat from above.

**Use marks.**
- a compost tide line on the inside walls of the cells that have been watered most
- a splayed corner on the tray rim where it was levered
- a bleached marker head on the stake nearest the glass, faded by sun

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hand mister with the trigger locked | seedlings are misted daily | top-right corner, off the tray |
| a terracotta saucer of gravel | humidity is kept up around the tray | left edge, beside the tray |
| a widger with a worn tip | plugs are lifted with it | bottom-left, on the sill outside the cell field |
| a folded seed packet with the printed face down | sowings are logged at the sill | bottom-right corner, writing hidden |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red marker stake - moulded plant labels come in a full colour range |
| orange | an orange stake |
| yellow | a yellow stake |
| green | available as a stake colour, but the foliage is green; avoid a green tracked element here |
| cyan | a turquoise stake, standard in mixed label packs |
| blue | a blue stake |
| magenta | a magenta stake |

**Fit conditions.** A module tray is a genuine cell grid with a real reason, which suits grid-shift and cell-placement families without inventing a drawn grid. The tracked colour lives in the markers, not the plants, and the brief must say so. Avoid green as a tracked hue. Not for families whose movers slide - a plug is lifted.

**Answer risks.**
- T30 - compost and foliage are dark and low-saturation; the marker stakes must be the declared tracked elements and must be large enough to clear the minimum blob area
- T15 - foliage owns green, so a green marker would collide; check all five samples before selecting
- T16 - leaf silhouettes are irregular and change the object outline; never use this setting for a shape predicate
- T23 - the cell field is the task envelope; mister, saucer, widger and packet stay on the sill outside it

---

## PLACE-38 - Watercolour half-pan palette

`halfpan_palette_box` · **packing-fitting, sorting-ordering, pick-and-place, swap-and-reorder** · from directly above · indoor · kitchen/food/domestic · surface: palette box

**Activity.** a travel palette being re-laid: half pans are lifted out of their seats and re-seated so the colours run in spectrum order along the box.

**Surface.** an enamelled steel palette box, its interior a hard white enamel with a fine orange-peel texture and a shallow mixing well pressed into the lid; the enamel is stained in ghost rings where colours have sat, and a chip at one corner shows the dark steel beneath.

**Surround.** a kitchen table corner used for painting: a jam jar of water with a brush standing in it, a rag with a few colour blots, a sketchbook shut with an elastic closure, and a window's soft daylight from one side.

**Lighting.** diffuse daylight from the left through a net curtain, flat and cool, so each pan's dried colour block reads at its true value and the enamel does not flare.

**Active object.** a watercolour half pan, 20 by 16 by 9 mm, seated in a sprung metal clip inside the box.

**Construction features.**
- a moulded plastic pan with a lipped rim and a slight draft to the walls
- a dried paint block that has shrunk away from the pan walls, leaving a visible gap and a cracked surface
- a sprung metal seat clip with two folded tabs that grip the pan's base
- a ribbed underside on the pan that locates it in the clip
- a brush-worn hollow in the paint block's centre where the colour has been lifted

**Materials.** dried gum-arabic watercolour with a matte, faintly crazed surface that holds an intensely saturated colour, against a hard white enamel ground - the highest hue contrast available anywhere in this library, and the reason the setting is worth its small scale.

**Use marks.**
- a deep brush hollow in the two colours used most, off-centre in the block
- a colour ghost ring on the enamel under one empty seat
- a bent seat tab where a pan was prised out with a knife

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a jam jar of water with a brush standing in it | the palette is in use | top-right corner, off the box |
| a rag with a few colour blots | brushes are wiped on it | bottom-left, outside the box |
| a sketchbook shut with an elastic closure | the work lives beside the palette | left edge, beyond the box |
| a small sponge in the lid's mixing well | the well is used for lifting colour | in the lid at the top of frame, outside the pan rows |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a cadmium-red pan |
| orange | a cadmium-orange pan |
| yellow | a lemon-yellow pan |
| green | a viridian pan |
| cyan | a cerulean or manganese-blue pan, which is a true cyan pigment |
| blue | an ultramarine pan |
| magenta | a quinacridone-magenta pan - watercolour is one of the few object classes where magenta is a standard named pigment |

**Fit conditions.** The one setting whose object class carries the full seven-hue gamut as a matter of course. Half pans are small: the palette must fill the frame so a pan clears the minimum blob area. Not for families needing motion across open ground, and not for anything that must stand or topple.

**Answer risks.**
- T32 - a 20 mm pan is far below the legibility bar unless the palette fills the frame; frame tight and state the scale, or choose another setting
- T26 - real pans carry pigment names on their sides; specify blank unprinted pans and ban all lettering
- T23 - the pan seats are the task envelope; jar, rag, sketchbook and sponge stay outside the box
- T29 - do not lay the pans in spectrum order in the first frame if the answer IS the spectrum order

---

## PLACE-39 - Tailor's lay-planning felt

`lay_plan_felt` · **packing-fitting, pick-and-place, rotation-alignment** · from directly above · indoor · craft/trade · surface: felt

**Activity.** a lay being planned before cutting: pattern pieces are slid and turned on the felt so they nest inside the cloth width with no overlap and the least waste.

**Surface.** a wool-felt cutting surface stretched over a cutting table top, charcoal grey and totally diffuse with no highlight at all; the felt is compressed into a paler band along the edge where cloth is pulled across it, and a scatter of pin pricks freckles the area used most.

**Surround.** a tailoring cutting room: a bolt of suiting stood on end at one edge, a rail of part-made garments in dust bags behind, a notcher and a pin cushion on a wrist strap at the side, and high north windows out of shot.

**Lighting.** soft, even north light from a high window, deliberately shadowless so every pattern piece's cut edge is unambiguous and the felt's own tone stays uniform corner to corner.

**Active object.** a card pattern piece: a sleeve head about 300 by 220 mm, a collar stand about 140 by 60 mm, cut in dyed pattern card.

**Construction features.**
- a clean guillotined edge with a visible dyed core line where the card was cut
- punched balance notches on the seam edges, each a crisp semicircle
- a punched hanging hole with a rolled edge in one corner
- a scored grain line pressed into the card as a shallow valley
- a reinforced edge where a strip of tape has been run along the most-handled side

**Materials.** dyed pattern card with a matte, slightly chalky face that holds an even colour and a paler exposed core at each cut edge; against charcoal felt the pieces separate cleanly, and neither material has a specular component at all.

**Use marks.**
- a furred, softened corner on the piece used most often
- a taped repair along one long edge where the card has split
- chalk dust caught in the balance notches of two pieces

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a bolt of suiting stood on end | the cloth the lay is planned for | at the right edge, off the lay area |
| a pin cushion on a wrist strap | pieces are pinned once the lay is agreed | top-left, outside the lay |
| a notcher with sprung handles | balance notches are cut with it | bottom-left corner, clear of the pieces |
| a rail of garments in dust bags | work in progress hangs behind | cropped at the top edge, behind the cutting surface |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pattern card - dyed card stock covers the full range |
| orange | an orange card |
| yellow | a yellow card |
| green | a green card |
| cyan | a turquoise card |
| blue | a blue card |
| magenta | a magenta card |

**Fit conditions.** Guillotined card gives machine-exact edges, which suits shape and nesting families with thin margins. Pieces are flat and rigid enough to keep their outline, and the felt gives the flattest hue background in the library. Not for families needing depth, stacking or contact physics.

**Answer risks.**
- T16 - card corners fur with handling; keep the furring on one named corner away from any edge the predicate uses, and state that every other edge is guillotine-clean
- T17 - card bows if lifted; state that each piece lies flat for the whole clip
- T26 - pattern pieces normally carry written size and grain annotations; specify unmarked card and ban all writing
- T23 - the lay area inside the cloth width is the task envelope; bolt, cushion and notcher stay outside it

---

## PLACE-40 - Stained-glass cartoon bed

`glass_came_cartoon` · **packing-fitting, rotation-alignment, pick-and-place** · from directly above · indoor · craft/trade · surface: lay-up bed

**Activity.** a panel being laid up: cut glass pieces are placed into the lead came against the cartoon, each turned so its grain and cut edge match the drawn line.

**Surface.** a lime-washed plywood lay-up bed with two nailed battens forming a square corner: the ply is a chalky off-white with the wood grain showing faintly through, scarred by scores from a lead knife and stained in two places by flux that has dried to a brown film.

**Surround.** a glass studio: a rack of coloured sheet glass stood on edge at one side with their edges showing as a row of coloured lines, a soldering iron resting in its stand, a whiting bucket on the floor, and a north window beyond.

**Lighting.** diffuse north daylight from above and slightly behind the camera, deliberately reflected rather than transmitted so each piece reads by its surface colour and the bed never becomes a backlight - the lay-up bed is opaque by design.

**Active object.** a cut glass piece, 90 by 60 mm in a shaped quadrilateral, 3 mm thick, seated in an H-section lead came.

**Construction features.**
- a scored-and-broken edge with a visible conchoidal fracture face catching light differently from the surface
- a groziered nibble along one curved edge where pliers shaped it
- an H-section lead came with its heart and two flanges, the flange opened to receive the glass
- a rolled surface texture in the glass sheet that runs in one direction and declares the piece's grain
- a horseshoe nail driven into the bed to hold the piece while the next is placed

**Materials.** rolled cathedral glass with a dense through-body colour and a slightly uneven surface that scatters the reflected light into a soft sheen; against a chalk-white bed the colours read strongly by reflection, and the grey lead came outlines every piece without competing for hue.

**Use marks.**
- a chipped arris on one piece's outer edge, away from the fitted seam
- flux staining on the came where a joint has been tinned
- grozier nibbles concentrated on the one curved edge that needed shaping

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a rack of sheet glass stood on edge | pieces are cut from the sheets | at the right edge, behind the lay-up bed |
| a soldering iron in its stand | joints are soldered once the lay-up is complete | top-left, off the bed |
| a tin of horseshoe nails | pieces are pinned as they are placed | bottom-left corner, outside the panel area |
| a lead knife with a weighted handle | came is cut to length with it | bottom-right, on the bed's outer margin |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red cathedral glass piece - glass is one of the few materials with a true saturated red in transmission and reflection |
| orange | an amber-orange piece |
| yellow | a yellow piece |
| green | a green piece |
| cyan | a turquoise piece - copper-blue glass is a staple of the trade |
| blue | a cobalt blue piece |
| magenta | a magenta-pink piece, available in art glass ranges |

**Fit conditions.** Glass pieces must meet exactly along the came, which makes this the right setting for interlocking-fit families with thin margins. It must be lit by reflection, not transmission - any backlit surface would silhouette everything and destroy the hue reading. Not for families needing objects to stand, stack or collide.

**Answer risks.**
- T3 - overlapping coloured glass physically multiplies its transmission; never overlap two tracked pieces, and never stage a colour-mixing answer here
- T16 - a groziered edge is irregular; confine grozier nibbles to one named edge and state every fitted edge is a clean score-and-break
- T22 - any backlit bed would silhouette the pieces and destroy the hue reading; require an opaque lay-up bed lit by reflection only
- T14 - a piece rests in the came or flat on the bed; a pasted endpoint overlapping another piece is unrealisable

---

## PLACE-41 - Terrace mosaic lacuna repair

`terrace_mosaic_lacuna` · **packing-fitting, pick-and-place, sorting-ordering** · from directly above · outdoor · craft/trade · surface: pavement

**Activity.** a conservator filling a lost patch in a terrace pavement: replacement tesserae are tried against the gap and bedded into fresh mortar one at a time.

**Surface.** an old mosaic pavement in a lime mortar bed: existing tesserae in muted earth tones with wide irregular joints, the surface worn dish-smooth by feet and slightly dished across the centre; a lacuna the size of a hand shows fresh pale mortar combed with a notched trowel, and moss has colonised two joints at the edge of frame.

**Surround.** a garden terrace: a low stone step at one edge, a watering rose on a can standing on the step, a kneeling pad, and clipped box hedging with dappled shade beyond the working area.

**Lighting.** bright open shade under a high canopy, cool and even, so the tesserae read by their own colour with no hard sun edge that could be mistaken for a joint line.

**Active object.** a cut mosaic tessera, 20 by 20 by 6 mm in vitreous glass and 25 by 25 mm in cut stone, laid in a bed of fresh mortar.

**Construction features.**
- a bevelled top arris on the vitreous tesserae that catches a thin rim highlight
- a ridged reverse cast to key the adhesive, visible on the pieces not yet laid
- an irregular hand-nipped edge on the stone tesserae with a visible fracture face
- trapped bubbles and a faint aventurine fleck inside the glass body
- a notched mortar bed whose comb ridges show in the empty lacuna

**Materials.** fired vitreous glass with a dense through-colour and a slight surface sheen, beside cut stone that is wholly matte; the pale fresh mortar behind them makes every saturated tessera separate cleanly, which is exactly what a hue gate needs.

**Use marks.**
- a polished, slightly rounded arris on the existing tesserae worn by feet
- mortar residue dried on the reverse ridges of two loose pieces
- a lichen spot on one stone tessera at the pavement edge, away from the lacuna

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a watering rose on a can | the new mortar is kept damp | on the step at the top of frame, outside the pavement |
| a kneeling pad | the conservator works kneeling | bottom edge, below the working area |
| a small notched trowel | the bed was combed with it | left edge, on sound pavement clear of the lacuna |
| a shallow dish of loose spare tesserae | pieces are selected from it | bottom-right corner, outside the lacuna |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red vitreous tessera - mosaic glass covers the full gamut |
| orange | an orange tessera |
| yellow | a yellow tessera |
| green | a green tessera |
| cyan | a turquoise tessera - turquoise is a staple mosaic colour and one of the most reliable cyans in this library |
| blue | a blue tessera |
| magenta | a magenta tessera |

**Fit conditions.** A lacuna is a real aperture with an exact shape, which is the natural setting for a which-piece-fits family. Tesserae are 20 mm: the camera must be close so a piece clears the minimum blob area. Not for families needing objects to travel far or to stand upright.

**Answer risks.**
- T32 - a 20 mm tessera is small; frame the lacuna tight enough that each piece reads at 960x640
- T16 - hand-nipped stone edges are irregular; specify machine-cut vitreous tesserae wherever the fit is the answer, and keep the nipped stone as surrounding context
- T29 - the fresh mortar patch already shows where the answer goes; that is acceptable only when the question is WHICH piece fits, never where the question is WHERE it goes
- T14 - a tessera rests in mortar or on sound pavement; a piece pasted overlapping an existing tessera is unrealisable

---

## PLACE-42 - Workshop tool shadow wall

`shadow_board_tool_wall` · **pick-and-place, sorting-ordering, swap-and-reorder** · from the side at eye level · indoor · retail/warehouse/industrial · surface: shadow board

**Activity.** an end-of-shift tool check: every dipped-handle tool is returned to the painted silhouette that matches it, so a missing tool shows as an empty shape.

**Surface.** a painted shadow board standing vertical and square to camera: a sheet of laminated ply finished in a flat pale grey, with each tool's silhouette rolled on in a dark contrasting paint and a spring clip or hook screwed at the centre of each shape; the paint is rubbed thin at the mouth of the most-used silhouettes and a screw has torn out of one clip, leaving a plugged hole.

**Surround.** a small maintenance room: a strip of perforated rail at one edge carrying a hose reel, a wheeled bin below the board, a fire-point bracket with a shut cover, and a doorway to the shop floor with cooler light beyond.

**Lighting.** a neutral strip light mounted above the board, angled so the frontal light is even across the whole wall and each tool casts only a thin attached shadow onto its own silhouette.

**Active object.** a dipped-handle hand tool: a 250 mm combination pliers, a 200 mm adjustable spanner, a 300 mm ball-pein hammer, each with a moulded grip.

**Construction features.**
- a dipped vinyl grip with a moulded finger relief and a flared end stop, ending in a clean line on the bare shank
- a box joint or a forged eye at the tool's working end, with a visible machining step
- a knurled adjuster or a jaw serration pattern at the business end
- a lanyard hole punched through the handle tang
- a hanging hole or hook eye that mates with the board's clip

**Materials.** dipped vinyl with a matte finish that holds a fully saturated colour at the handle, against forged steel that is deliberately neutral; because only the handle carries hue, the tracked region is compact and must be framed large.

**Use marks.**
- the grip worn shiny and slightly thinned where a hand closes on the most-used tool
- a burred hammer face, sited at the head and well away from the coloured grip
- a paler rubbed arc on the board's paint below one hook where a tool swings when replaced

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hose reel on a perforated rail | the room services machines | at the right edge, beyond the silhouette field |
| a wheeled bin with the lid down | waste is binned at the board | on the floor at the bottom of frame, below every silhouette |
| a fire-point bracket with a shut cover | the room carries fire equipment | top-left, beyond the board |
| a small vice bolted to a stub bracket | light work is done at the wall | cropped at the left edge, in front of the board's plane |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red dipped grip - tool grips are dipped in fully saturated vinyl and colour-coding tools by owner or by cell is a real shop practice |
| orange | an orange grip |
| yellow | a yellow grip |
| green | a green grip |
| cyan | a turquoise grip, produced in several tool ranges |
| blue | a blue grip |
| magenta | a magenta grip, produced as a shop-identification colour |

**Fit conditions.** A shadow board's silhouettes are targets that read as targets before they are filled, which is what the placement families need, and one empty silhouette gives a bounded grid a legitimate free slot. Only the dipped grip is saturated, so the camera must be close. Not for plan-view families, not for stacking, and not for metric answers.

**Answer risks.**
- T29 - a painted silhouette names the tool that belongs in it; faithful where the abstract also shows shape-matched outlines, a leak otherwise - check the abstract first
- T30 - steel shanks carry no saturation; the dipped grip is the tracked region and must be framed large enough to clear the minimum blob area
- PROHIBITION 2 - a slim tool shank is thin geometry the gate will discard; choose the broad-handled tools and keep the grip mass in frame
- T26 - real tools carry size stamps and maker's marks; specify unmarked tools and ban all stamps and lettering

---

## PLACE-43 - Glazed pantile roof course

`pantile_roof_course` · **packing-fitting, sorting-ordering, pick-and-place** · from a low three-quarter angle · outdoor · craft/trade · surface: roof slope

**Activity.** a roof being re-covered: glazed pantiles are carried up and hung on the battens so each course interlocks with the one below and the gauge stays true.

**Surface.** a battened roof slope: treated softwood battens running horizontally over a breather membrane, the battens a pale green-treated timber with saw marks and nail heads punched flush; the membrane behind shows as a matte grey sheet with a printed-free plain face, and rain has darkened the lower battens.

**Surround.** a domestic re-roofing job: scaffold boards and a guard rail crossing the bottom of frame, a ridge line with a stack of spare tiles at the top, a chimney stack flashing at one side, and the neighbouring roofs and sky beyond.

**Lighting.** high side sun from the left raking along the slope, so every tile's roll and pan catch light and shade in turn and the course lines read as a strong rhythm of highlights.

**Active object.** a glazed clay pantile, 420 by 330 mm with an S-profile, and a half-tile at 420 by 170 mm.

**Construction features.**
- an S-shaped profile with a high roll on one edge and a low pan on the other
- an interlocking side channel and an anti-capillary groove that mate with the neighbouring tile
- two moulded nibs on the underside that hook over the batten
- a nail hole at the head with a slightly proud lip from the mould
- a head lap step where the tile sits over the course below

**Materials.** a fired clay body under a thick ceramic glaze that reads as a deep satin with a wet-looking sheen along the roll crown; the glaze is dense enough to hold a saturated colour even in raking sun, and the unglazed underside shows the raw terracotta body.

**Use marks.**
- a glaze crawl mark on one tile's roll where the glaze pulled away in the kiln
- mortar residue on the nibs of tiles salvaged from the old covering
- a slightly worn glaze along the tail of the tiles from the most exposed course

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of spare tiles at the ridge | tiles are carried up in stacks | at the top of frame above the working course |
| a tile hook bag hung on a batten | fixings are kept to hand | at the right edge, off the working course |
| a scaffold guard rail and board | the work is accessed from the scaffold | across the bottom of frame, below the slope |
| a lead flashing roll at the chimney | abutments are flashed | left edge, beside but not within the course |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-glazed pantile - iron reds are traditional and fully saturated |
| orange | a terracotta-orange glazed tile |
| yellow | an ochre-yellow glaze |
| green | a green-glazed pantile, a real heritage glaze |
| cyan | a turquoise glaze exists in decorative ranges; name it as a decorative tile if the family needs cyan |
| blue | a cobalt-blue glazed pantile, used on some historic roofs |

*Cannot be carried here: **magenta** - not available in architectural ceramic; do not stage a magenta element here.*

**Fit conditions.** Interlocking tiles fit each other exactly and only one way up, which suits fitting and course-order families. The three-quarter camera bars metric answers. Every tile must be hung on a batten: this is a sloped surface, so an unsupported endpoint slides off.

**Answer risks.**
- T14 - the roof is a slope; a tile that is not hooked over a batten and lapped by its neighbour cannot rest there, so every pasted endpoint must be a legitimate course position
- T20 - the three-quarter view on a sloped plane foreshortens twice over; never use it for a size or angle answer
- T15 - architectural ceramic has no magenta and only a decorative cyan; check the abstract's hues before choosing this setting
- T22 - a wet glaze can throw a strong specular that eats the hue; require a raking but hazy sun rather than a hard key

---

## PLACE-44 - Encaustic tile floor bay

`encaustic_floor_bay` · **packing-fitting, swap-and-reorder, pick-and-place, rotation-alignment** · from directly above · indoor · craft/trade · surface: floor bay

**Activity.** a hallway floor being set out: cement tiles are dry-laid in the bay and turned or swapped until the pattern runs correctly before any adhesive goes down.

**Surface.** a screeded floor bay inside timber battens: a fine sand-cement screed, pale grey and slightly powdery, with a steel-float sheen in bands and a chalked centre line snapped across it; the screed is scuffed by boots near the doorway and a small crater has been filled with a darker repair.

**Surround.** a hallway under refurbishment: a stripped skirting line along one wall, a door frame with the door off its hinges leaning aside, a stack of tiles on a low pallet, and the daylight of an open front door washing in from one end.

**Lighting.** soft daylight from the open doorway plus a bounce off the pale screed, deliberately flat so the tiles' matte faces read as clean colour fields and the chalk line stays visible without glare.

**Active object.** an encaustic cement floor tile, 200 by 200 by 16 mm, with a three-millimetre hand-poured pigment layer.

**Construction features.**
- a 3 mm pigment layer over a grey aggregate body, clearly visible at every cut edge
- an unglazed chalk-matte face with scattered pinholes from the press
- a slightly chipped arris on one corner from handling, showing the body beneath
- a hydraulically pressed back with moulded keying ribs and a shallow maker's recess left blank
- an asymmetric quarter-pattern in the pigment layer that declares the tile's orientation

**Materials.** pigmented white cement with marble dust: entirely matte, slightly chalky, holding a muted but genuinely saturated colour; because there is no glaze there is no specular anywhere, which makes the tile an exceptionally stable hue target from directly above.

**Use marks.**
- a chipped arris on the tile from the bottom of the pallet, sited away from the pattern's key corner
- screed dust settled in the pinholes of the tiles laid first
- a pencil tick on the back of two tiles, kept face down and out of shot

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of tiles on a low pallet | the batch is staged beside the bay | at the top-right, outside the battened bay |
| a rubber mallet with a scuffed face | tiles are tapped level | bottom-left corner, on the screed outside the bay |
| a chalk line reel | the centre line was snapped with it | left edge, off the laid area |
| a bucket of clean water with a sponge on the rim | faces are wiped as work proceeds | bottom-right, outside the bay |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red encaustic tile - iron-oxide reds are a classic encaustic colour |
| orange | a terracotta-orange tile |
| yellow | an ochre tile |
| green | a sage-to-emerald green tile, standard in encaustic palettes |
| cyan | a teal tile, one of the most characteristic encaustic colours |
| blue | a navy-to-cobalt tile |

*Cannot be carried here: **magenta** - not achievable in cement pigment at saturation; do not stage a magenta element here.*

**Fit conditions.** Pressed cement tiles are dimensionally exact and their asymmetric quarter-pattern gives a genuine orientation, so this setting serves both fitting and rotation families. Encaustic colours are muted relative to plastics: check the abstract's saturation tolerance before committing, and never stage a magenta element here.

**Answer risks.**
- T15 - encaustic pigment is less saturated than moulded plastic; verify the tile hue would clear the gate's saturation floor before choosing this setting
- T18 - the quarter-pattern is what makes a rotation visible; a plain single-colour tile rotated 90 degrees is a no-op
- T16 - a chipped arris could disturb a thin shape margin; site the chip on a named corner away from any predicate edge
- T23 - the battened bay is the task envelope; pallet, mallet, reel and bucket stay on the screed outside it

---

## PLACE-45 - Garden wall brick course

`garden_wall_course` · **pick-and-place, packing-fitting, sorting-ordering** · from the side at eye level · outdoor · craft/trade · surface: wall head

**Activity.** a garden wall being raised: each brick is buttered and set onto the mortar bed at its place in the bond, with the line pins holding the course true.

**Surface.** the head of a half-built garden wall: a fresh mortar bed furrowed by the trowel, pale grey and still wet-looking, over a completed course of bricks whose perpends are struck neatly; older mortar below has been weather-struck and has begun to carry a thin green bloom on the shaded side.

**Surround.** a suburban garden: a mixing board with a mound of mortar at the frame's edge, a stack of bricks banded on a pallet behind, a spirit level leaning on the pallet, and a hedge and shed roof beyond the wall.

**Lighting.** bright hazy sun from the upper right, raking along the wall face so each brick's arris and the struck joints read clearly, with the shadows falling along the wall rather than across the working course.

**Active object.** a glazed engineering brick, 215 by 102.5 by 65 mm, laid in a stretcher bond with a 10 mm joint.

**Construction features.**
- a pressed frog recess in the bed face, visible on the bricks not yet laid
- a glazed stretcher face with a slightly rolled arris where the glaze pooled
- an unglazed header end showing the raw fired body and its firing scars
- a sanded texture on the bed faces that keys the mortar
- a kiln kiss mark on one face where a brick touched its neighbour in the firing

**Materials.** a dense fired body under a thick glaze that reads as a deep satin, against a wholly matte mortar; the glaze holds a saturated colour in sun and the unglazed ends give each brick a two-material identity that makes its orientation legible.

**Use marks.**
- a mortar smear dried on the face of one brick, wiped but still ghosting
- a chipped glaze corner on a brick from the bottom of the pack
- a bloom of efflorescence on the oldest course, below the working line

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mixing board with a mound of mortar | the mortar is gauged beside the work | bottom-left of frame, below the wall head |
| a banded pallet of bricks | the pack is staged behind the wall | top-right, behind the working course |
| a spirit level leaning on the pallet | courses are checked with it | right edge, off the wall head |
| a line and two corner blocks | the course is run to a line | along the wall head at both ends, outside the bricks being laid |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red engineering brick - the classic saturated brick colour |
| orange | an orange glazed brick |
| yellow | a buff-yellow glazed brick |
| green | a green-glazed brick, a genuine architectural range |
| cyan | a turquoise-glazed brick from a decorative architectural range; name it explicitly |
| blue | a blue engineering brick, a real trade product |

*Cannot be carried here: **magenta** - not available in architectural brick; do not stage a magenta element here.*

**Fit conditions.** Bricks are modular and bed exactly, which suits families whose answer is a placement at a stud or a course position. The mortar bed gives a legitimate reason for an object to arrive and stay. Not for families whose movers must slide across a surface, and never for magenta.

**Answer risks.**
- T14 - a brick rests on a mortar bed; a pasted endpoint mid-course with no bed beneath it is unrealisable and must be checked
- T17 - fresh mortar compresses; state the joint thickness is fixed and the bricks are rigid
- T20 - at eye level the wall recedes along its length; do not use this setting for a length or size comparison
- T15 - architectural brick has no magenta and only a decorative cyan; check the abstract's hues first

---

## PLACE-46 - Apiary brood-frame rebate

`apiary_frame_rebate` · **packing-fitting, sorting-ordering, pick-and-place** · from directly above · outdoor · craft/trade · surface: hive rebate

**Activity.** a hive being made up before the season: fresh frames are lowered into the box's rebate so the whole brood chamber is filled at the correct spacing.

**Surface.** the open top of a painted hive box: a rebated ledge running along two opposite walls with a galvanised runner strip let into it, the paint a chalky weathered finish and the runner polished bright where frame lugs slide; propolis has built into an amber bead along one rebate and a knot has bled a dark stain through the paint.

**Surround.** a small apiary: the hive stand's timber rails and a strip of mown grass at the frame edges, a smoker standing on the stand rail with its bellows folded, a spare crown board leaning against the hive, and a hedgerow beyond.

**Lighting.** bright overcast daylight, flat and shadowless, so the rebate's depth reads by tone rather than shadow and every frame's coloured foundation is evenly lit across its full area.

**Active object.** a brood frame, 356 mm long by 216 mm deep with 35 mm lugs, carrying a moulded plastic foundation sheet.

**Construction features.**
- two projecting top-bar lugs that sit on the runner, each with a sawn shoulder
- a wedge strip along the underside of the top bar with two panel pins
- a moulded hexagonal cell pattern pressed across the whole foundation sheet
- wire tension holes drilled through both side bars
- a bottom bar in two halves with a gap where the foundation slides in

**Materials.** a plain timber frame around a moulded polypropylene foundation sheet whose hexagonal relief holds a strong dyed colour and scatters light evenly; the foundation is the saturated element and the timber around it is deliberately pale and neutral.

**Use marks.**
- propolis beads on the frame lugs of the used frames only
- a wax scrape on one side bar where the hive tool has levered it
- a sun-bleached patch on the hive box's south face, away from the rebate

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a smoker with folded bellows | the colony is smoked before the box is opened | on the hive stand rail at the right edge, outside the box |
| a hive tool with a scraped blade | frames are prised with it | bottom-left, on the stand rail clear of the rebate |
| a spare crown board leaning on the hive | the board is set aside while frames go in | cropped at the left edge, outside the box opening |
| a strip of mown grass with a stand leg | the hive stands in the apiary | along the bottom edge of frame |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded foundation sheet - beekeeping foundation is sold in several dyed colours |
| orange | an orange foundation sheet |
| yellow | a yellow foundation sheet, the commonest |
| green | a green foundation sheet |
| cyan | a turquoise sheet exists in some ranges; name it explicitly |
| blue | a blue foundation sheet |
| magenta | a magenta sheet is unusual; specify it as a dyed special or avoid magenta here |

**Fit conditions.** A hive box rebate takes frames at a fixed spacing and in one orientation only, which is a genuine slot-fit problem. Bees, brood and honey must be excluded entirely - the frames are new and empty, and living animals are banned. Not for families whose movers slide or collide.

**Answer risks.**
- PROHIBITION 11 / T24 - no bees, no living animals; specify new empty frames and an unoccupied hive, and ban insects in the ban list
- T14 - a frame hangs by its two lugs on the runner; any endpoint that is not a lug-supported position is unrealisable
- T30 - the timber frame is unsaturated; the dyed foundation sheet is the tracked element and must fill most of the frame's opening
- T23 - the rebate opening is the task envelope; smoker, hive tool and crown board stay on the stand rails

---

## PLACE-47 - Winery riddling pupitre

`riddling_pupitre` · **rotation-alignment** · from the side at eye level · indoor · craft/trade · surface: pupitre

**Activity.** a day's riddling: each bottle is lifted a little in its hole and given an eighth turn so the chalk stripe on its base steps round to the next mark.

**Surface.** an oak riddling pupitre standing as an A-frame of two hinged boards, each drilled with rows of tapered holes; the oak is dark with age and cellar damp, its arrises rounded by handling, chalk dust has collected in a pale crescent below each hole, and one board carries a burn-in from a long-gone lamp.

**Surround.** a chalk cellar: a barrel-vaulted passage receding into darkness behind, a second pupitre in the depth, a wall-mounted candle bracket unlit, and a floor of chalk dust and duckboards.

**Lighting.** a single soft lamp from the left at low level, deliberately dim and warm-neutral, raking across the bottle bases so the chalk stripes and the foil capsules read strongly against the dark oak.

**Active object.** a sparkling-wine bottle presented base-out in a pupitre hole, the base 88 mm across with a deep punt and a foil-wrapped neck out of sight.

**Construction features.**
- a deep punt whose dome and its surrounding heel ring dominate the base view
- a moulded base ring with a visible mould seam crossing it
- a coloured foil capsule sleeve pulled over the base edge as a maker's band
- a chalk stripe drawn across the punt - the sole orientation cue
- a tapered pupitre hole with a chamfered mouth and a worn bearing surface at the bottom

**Materials.** thick dark glass with a wet-looking sheen at the heel ring and a matte chalk stripe across the punt; the coloured foil is a dead-matte metallised film that holds a saturated colour without flaring under the low lamp.

**Use marks.**
- chalk crescents under the holes worked most
- a scratched arc on one bottle's heel ring where it has turned in the hole
- a creased foil band on the bottle handled longest

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a second pupitre receding in the passage | the cellar holds many racks | in the depth at the top of frame, behind the working rack |
| a chalk block on a ledge | stripes are re-marked as they wear | at the right edge, off the working board |
| a duckboard on the cellar floor | the floor is wet chalk | along the bottom edge, below every hole |
| an unlit candle bracket | the cellar's old lighting survives | top-left on the wall, beyond the rack |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red foil capsule band |
| orange | an orange foil band |
| yellow | a gold-to-yellow foil band, the traditional colour |
| green | a green foil band |
| cyan | a turquoise foil band; metallised film reaches it, so name it explicitly |
| blue | a blue foil band |
| magenta | a magenta foil band, used by several houses |

**Fit conditions.** Riddling is a genuine in-plane rotation by a fixed fraction of a turn, with a chalk mark as the cue and a real reason for it. The rotation axis points at the camera, which is what a rotate-by-a-stated-angle family needs. Not for translation, stacking or contact families; the bottles never move from their holes.

**Answer risks.**
- T18 - a bottle base is circular; the chalk stripe is the only orientation evidence and must be wide and high contrast at 960x640
- T25 - a warm cellar lamp shifts every foil hue; specify warm-neutral at most and check the foil hues against the abstract's track hues
- T30 - dark glass carries almost no saturation; the coloured foil band must be the declared tracked region
- T21 - the camera is locked; state it, because a cellar scene invites a drifting handheld look

---

## PLACE-48 - Polytunnel irrigation elbows

`polytunnel_elbow_manifold` · **rotation-alignment, packing-fitting, pick-and-place** · from directly above · outdoor · craft/trade · surface: gravel path

**Activity.** a drip system being commissioned: each elbow on the header rail is turned on its seat until its outlet points down the correct bed row and the loop closes.

**Surface.** a gravel service path with a galvanised header rail lying along it: the gravel is angular pea shingle in mixed greys, heavily micro-shadowed, and the rail is a dulled galvanised tube with spangle marks and a chalky white oxide bloom where water has dripped; a weed has pushed through the shingle at one edge.

**Surround.** the end of a polytunnel: the hooped frame and its polythene skin rising at the top of frame, a line of grow bags along a bed, a water butt with a tap, and a mown headland beyond the tunnel end.

**Lighting.** diffuse light through the tunnel's polythene skin, cool and very even, which suppresses any specular on the galvanising and lets the coloured fittings read as clean flat shapes on the grey gravel.

**Active object.** a compression elbow fitting, 90 degrees, for 25 mm pipe: 70 mm across the elbow with two threaded compression nuts.

**Construction features.**
- two knurled compression nuts with a coarse axial grip pattern
- a moulded body with a raised rib where the two legs meet at the elbow
- a hexagonal wrench land moulded onto each leg
- an internal O-ring shoulder visible at the open end of a loose fitting
- a witness arrow moulded as a raised triangle on the elbow's outer face, declaring the outlet direction

**Materials.** moulded polypropylene with a matte finish that holds a saturated colour outdoors, against dull galvanised steel; the knurled nuts break the elbow's silhouette into legible parts, and nothing in frame is glossy enough to blow a highlight.

**Use marks.**
- limescale crusting around the outlet of the elbows that have run longest
- a scuffed knurl on the nut tightened most often
- algal green staining inside one loose elbow's open leg, out of the silhouette

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a water butt with a lever tap | the system is fed from it | at the top-right, beyond the header rail |
| a coil of spare 25 mm pipe | runs are cut from the coil | bottom-left, on the gravel outside the rail |
| a pair of pipe cutters | pipe is cut square before fitting | bottom-right corner, clear of the rail |
| a row of grow bags along the bed | the drip lines feed them | along the top edge, beyond the service path |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-bodied fitting - irrigation mouldings are colour-coded by line function |
| orange | an orange fitting |
| yellow | a yellow fitting |
| green | a green fitting, but the tunnel's crop and headland are also green; check separation first |
| cyan | a turquoise fitting, produced in several irrigation ranges |
| blue | a blue fitting, the standard for potable lines |
| magenta | a magenta-purple fitting, the standard colour code for reclaimed water - a hue with a real reason |

**Fit conditions.** An elbow turned on its seat is a true in-plane quarter-turn with a moulded witness arrow, which suits rotate-in-place families and elbow-loop-closing families exactly. Fittings are 70 mm: frame close. Avoid green as a tracked hue where crop foliage is visible.

**Answer risks.**
- T18 - the witness arrow is what makes a quarter turn visible; without it a symmetrical elbow rotated 180 degrees is nearly a no-op
- T32 - a 70 mm fitting is small; frame tight so each elbow clears the minimum blob area
- T15 - green foliage is in frame; forbid a green tracked element or crop the crop out
- T23 - the rail and its fittings are the task envelope; butt, pipe coil, cutters and grow bags stay outside it

---

## PLACE-49 - Valve-skid quarter-turn check

`valve_skid_grating` · **rotation-alignment** · from directly above · outdoor · retail/warehouse/industrial · surface: grating

**Activity.** a commissioning check on a pipework skid: each lever valve is turned through ninety degrees so its handle lies along or across the pipe, and the set is left in the configuration the line requires.

**Surface.** an open steel grating walkway over a pipework skid: a regular lattice of bearing bars and twisted cross rods, galvanised to a dull mottled grey, with the dark void of the skid below showing as deep shadow between the bars; the bars are polished bright along their tops where boots cross and a spill has left a dark rainbow film in one corner.

**Surround.** a plant yard: painted process pipes running away at the frame edges, a support stanchion with a bolted base plate, a cable tray overhead cropped at the top, and a chain-link boundary fence in the far distance.

**Lighting.** bright hazy daylight straight down, so the grating reads as a crisp lattice and each handle's colour sits clean above the dark voids - the darkest natural background in this library and excellent for hue separation.

**Active object.** a quarter-turn ball-valve lever handle, 160 mm long by 28 mm wide, mounted on a 25 mm valve stem.

**Construction features.**
- a pressed steel lever with a folded U-section and a rolled safety edge
- a moulded vinyl grip sleeve that stops short of the boss, showing the bare pressing
- a stem boss with a machined flat and a nut, plus a stop lug that limits the travel to ninety degrees
- a locking plate with two padlock holes at open and shut, the only orientation reference on the assembly
- a bonnet with four bolts and a gland nut below the handle

**Materials.** a dipped vinyl sleeve with a matte finish over pressed steel: the vinyl holds a fully saturated colour outdoors and never flares, while the surrounding pipework and grating are painted in industrial neutrals that do not compete.

**Use marks.**
- the grip sleeve worn shiny and slightly thinned at the point where a hand closes on it
- paint chipped off the stop lug where the handle has slammed against it
- a dried drip trail on the pipe below one gland nut, away from the handle

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a support stanchion with a bolted base plate | the skid is framed and supported | at the right edge, outside the valve run |
| a cable tray overhead | instrument cabling follows the pipe run | cropped at the top of frame, above and clear of the handles |
| a coiled lanyard with two padlocks | valves are locked off during commissioning | bottom-left on the grating, clear of every handle's swing |
| a drip tray under a flange | flanged joints are trayed | bottom-right, below the pipe but outside the handle arcs |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red handle - fire-line valves are red by code |
| orange | an orange handle |
| yellow | a yellow handle, the standard for gas service |
| green | a green handle, the standard for water service |
| cyan | a light-blue handle used for compressed air; a genuine service code close to cyan - name it explicitly |
| blue | a blue handle for potable water |
| magenta | a purple-magenta handle for reclaimed water, a real and mandated colour code |

**Fit conditions.** Service colour coding gives every handle a saturated hue with a reason, and a quarter-turn stop makes the rotation exact and bounded. Use only for rotate-in-place families: the handles never translate. The grating is strong regular structure, so avoid it where the abstract already has a grid the gate might key on.

**Answer risks.**
- T18 - a lever is a long bar; a 180-degree rotation looks identical to none, so use this setting only where the abstract's angles are ninety degrees or where the locking plate resolves the ambiguity
- T23 - each handle's swing arc is task envelope; lanyard, tray and stanchion must stay outside every arc
- PROHIBITION 2 - a 28 mm-wide handle is narrow; frame close enough that the grip sleeve clears the thin-geometry test, or the gate will discard it
- T26 - plant valves carry tag plates and service labels; ban all tags, plates and lettering

---

## PLACE-50 - Canal lock gate beam

`lock_gate_beam` · **rotation-alignment** · from directly above · outdoor · street/vehicle · surface: coping

**Activity.** a lock being worked: the balance beam is pushed round on its pivot until the gate closes and the beam lies along the painted quadrant mark on the coping.

**Surface.** the stone coping of a lock side: gritstone slabs, warm grey and coarsely textured, worn dish-smooth in the walking line and scored by a century of rope; a painted quadrant arc and its two end marks survive as thin worn bands, and moss fills the joints on the shaded side.

**Surround.** a working canal lock: the dark water of the chamber filling one side of frame, the gate's timber mitre post and paddle gear at the pivot, a bollard with a rope tail on the towpath, and a hedge and hawthorn beyond the far coping.

**Lighting.** soft overcast daylight, no direct sun, chosen so the water reads as a dark matte field with no sky reflection that could be mistaken for an object and the painted beam stays evenly lit through its whole swing.

**Active object.** an oak balance beam, 4.5 m long and tapering from 300 mm at the heel to 180 mm at the tip, pivoted on the gate's heel post.

**Construction features.**
- a tapered squared section with a chamfered top arris running the full length
- a steel strap and through-bolts binding the beam to the gate's heel post
- a bearing collar and pintle at the pivot with a grease nipple
- a hand rail rebate cut into the top face near the tip, worn smooth
- a painted colour band along the beam's top face - the visible orientation carrier

**Materials.** weathered oak with a silvered grain under a thick painted band on the top face; the paint is a flat exterior enamel that holds its colour in overcast light, and the surrounding stone and water are both deeply desaturated so the beam is the only chromatic object in frame.

**Use marks.**
- paint worn to bare timber along the hand rail rebate where the beam is pushed
- a rope score across the coping where lines have been snubbed, well clear of the quadrant
- a dark damp line along the beam's underside where it overhangs the chamber

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mooring bollard with a rope tail | boats are held while the lock fills | at the top-left on the towpath, outside the beam's swing |
| a windlass hung on the paddle gear | paddles are wound with it | at the pivot end, beside the gear and outside the swing arc |
| a lifebelt on a post | locks carry rescue equipment | bottom-right on the towpath, clear of the quadrant |
| a stone bench set into the coping | lock-keepers rest there | cropped at the bottom edge, outside the arc |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted beam band - lock gear is traditionally painted in strong exterior colours (the traditional black-and-white livery is unsaturated and cannot be tracked, so a colour band replaces it) |
| orange | an orange band |
| yellow | a yellow band |
| green | a green band, the second traditional colour |
| cyan | a turquoise band; possible in exterior enamel but not traditional, so name it |
| blue | a blue band |

*Cannot be carried here: **magenta** - not conventional on navigation furniture; avoid magenta in this setting.*

**Fit conditions.** A balance beam is a genuine rigid body rotating about a fixed visible pivot onto a marked target, which is precisely the rotate-about-a-pivot mechanic. The pivot must be shown as a real hinge. Not for translation or stacking families. Water is present, so reflections must be controlled.

**Answer risks.**
- T22 - the chamber water reflects sky and the beam; specify an overcast sky and dark water so no reflection reads as a second beam
- T18 - the beam is a long tapered bar; state the taper and the painted band so its two ends are distinguishable and the swing direction is unambiguous
- T14 - the beam is supported by its pivot throughout; state it, or the pasted endpoint reads as a floating plank
- T23 - the quadrant arc is the task envelope; bollard, windlass, lifebelt and bench stay outside the full swing

---

## PLACE-51 - Sterile-services kit foam

`kit_foam_pockets` · **packing-fitting, pick-and-place, sorting-ordering** · from directly above · indoor · institutional · surface: foam insert

**Activity.** a surgical set being made up: anodised instruments are laid into the die-cut pockets of a foam insert so the set reads complete at a glance before it is wrapped.

**Surface.** a die-cut cross-linked foam insert in a rigid case: charcoal closed-cell foam, completely matte, with instrument-shaped pockets cut through the top layer to a paler contrast layer beneath so an empty pocket shows as a bright silhouette; the cut cells read as a fine speckle and one pocket's lip has compressed permanently.

**Surround.** a sterile services department: a stainless wrapping trolley edge, a roll of wrap on a dispenser arm, a sealed indicator-strip dispenser with its window turned away, and a wall of shut cabinet doors out of focus behind.

**Lighting.** cool, bright, even ceiling light straight down, chosen because the anodised instruments are the only chromatic objects and the foam absorbs every stray reflection.

**Active object.** an anodised titanium instrument: a 140 mm needle holder, a 160 mm pair of forceps, a 120 mm probe, each with a distinct silhouette.

**Construction features.**
- a box joint or a screw joint at the pivot, with a visible pin head
- a serrated jaw pattern machined into the working tip
- a ratchet rack on the finger limbs with distinct steps
- a bead-blasted flank panel that contrasts with the polished edges
- ring handles with a rolled inner edge and a machined relief where they close

**Materials.** anodised titanium whose colour lives in the oxide film: it reads as metal-with-hue rather than paint, shifts slightly with viewing angle, and sits against a dead-matte charcoal foam that reflects nothing at all - a clean, high-contrast hue environment.

**Use marks.**
- a brightened wear spot on the ratchet's first step where it engages most
- a slight dulling of the anodising on the ring handles where fingers pass
- a compressed pocket lip in the foam under the heaviest instrument

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a roll of wrap on a dispenser arm | sets are wrapped after assembly | top-right, off the foam insert |
| a pair of clean silicone jaw guards | delicate tips are protected | bottom-left corner, outside the pocket field |
| a blank indicator strip with no printed face visible | sets carry a process indicator | left edge, on the case flange outside the pockets |
| a case lid hinge and its latch | the insert lives in a rigid case | along the top edge of frame, beyond the pockets |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-anodised instrument - anodised titanium covers the full gamut and is a real surgical colour code |
| orange | an orange-anodised instrument |
| yellow | a yellow-anodised instrument |
| green | a green-anodised instrument |
| cyan | a teal-anodised instrument - one of the most characteristic anodising colours |
| blue | a blue-anodised instrument, the commonest |
| magenta | a magenta-anodised instrument, standard in anodising ranges |

**Fit conditions.** Die-cut pockets are exact apertures whose shapes are the instruments' own silhouettes, which makes this the strongest which-shape-fits-where setting in the library. Instruments are long and thin: check that the anodised region is wide enough to survive the thin-geometry test, or choose the broader instruments. No blood, no tissue, no patient context.

**Answer risks.**
- PROHIBITION 2 / T30 - a 3 mm-wide shank is thin geometry the gate will discard; specify broad-bladed instruments, frame close, and make the coloured region the handle mass
- T29 - a pocket whose silhouette exactly matches its instrument answers a which-fits question by itself; use only where the question is which instrument, not which pocket, or make the pockets generic rectangles
- T26 - instruments and indicator strips carry etched codes; ban all etching, codes and printing
- T24 - a set contains near-identical pairs; state that each tracked instrument is a different anodised colour

---

## PLACE-52 - Dive-boat cylinder rack

`dive_cylinder_rack` · **packing-fitting, sorting-ordering, pick-and-place** · from the side at eye level · outdoor · sports/game · surface: gunwale rack

**Activity.** a boat being loaded before a dive: cylinders are dropped into the rack's moulded slots along the gunwale so each pair sits together and nothing rolls under way.

**Surface.** a moulded cylinder rack along a boat's gunwale: a run of deep semicircular slots in a grey non-slip polymer with a diamond-tread texture, screwed to a teak-capped rail; salt has crusted white in the screw recesses and the tread is worn glassy where cylinders are dragged out.

**Surround.** a dive charter boat: the wet deck with a drain scupper at the bottom of frame, a rinse tub of fresh water, a bench with a rolled-up wetsuit, and open sea and a low coastline beyond the gunwale.

**Lighting.** bright open daylight under a canvas bimini, giving a broad shadowless wash across the rack so the cylinder shoulders are evenly lit and the sea behind stays a desaturated grey-blue.

**Active object.** an aluminium diving cylinder, 184 mm diameter by 660 mm tall for an 11-litre, with a valve and a boot.

**Construction features.**
- a pillar valve with a handwheel, a burst-disc plug and a DIN thread insert
- a moulded rubber boot with drainage slots and a stepped foot
- a cylinder neck shoulder with a rolled step into the parallel body
- a tank band with a cam buckle wrapped around the upper third
- a colour-coded shoulder band painted around the neck - the gas-service marker

**Materials.** powder-coated aluminium with a satin finish that holds a saturated colour in strong daylight, plus a matte rubber boot; the coating is thick enough that the cylinder reads as a solid colour cylinder rather than a metal one, which keeps the hue stable.

**Use marks.**
- a scuffed band around the cylinder's belly where it rubs in the rack slot
- salt crusting in the boot's drainage slots
- paint worn to bare alloy at the neck shoulder where the valve is spannered

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a rinse tub of fresh water | kit is rinsed after a dive | bottom-left on the deck, below the rack |
| a coiled painter line on a cleat | the boat's lines are stowed on deck | top-right, beyond the last slot |
| a rolled wetsuit on the bench | divers stage their kit on the bench | cropped at the left edge, behind the rack |
| a deck scupper with a grating | the deck drains overboard | along the bottom edge, outside the rack |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-coated cylinder |
| orange | an orange cylinder |
| yellow | a yellow cylinder, the commonest hire colour |
| green | a green cylinder |
| cyan | a turquoise cylinder; powder coat reaches it and dive hire fleets use it - name it |
| blue | a blue cylinder |
| magenta | a magenta cylinder from a hire fleet's own livery; less common, so name it |

**Fit conditions.** Slots are exact apertures and a cylinder only rests in a slot or lies down, which gives a clean fitting problem. The eye-level camera bars metric answers. The boat implies motion in the world: specify the boat alongside and still, or the horizon will move and read as camera drift.

**Answer risks.**
- T21 - a boat moves; specify the boat moored alongside and the camera locked, and keep the horizon out of frame or dead level
- T14 - a cylinder stands only in a slot; a pasted endpoint on open deck would have it rolling, which contradicts the scene
- T26 - real cylinders carry stamped test marks and hazard labels; ban all stamps, labels and hazard diamonds
- T20 - at eye level the rack recedes; do not use this setting for a height or size comparison

---

## PLACE-53 - Ski-hire boot size run

`ski_boot_size_run` · **sorting-ordering, swap-and-reorder, pick-and-place** · from the side at eye level · indoor · retail/warehouse/industrial · surface: drying rail

**Activity.** a hire shop restocking after a changeover: boots are hung back on the drying rail in size order so the run reads smallest to largest along the wall.

**Surface.** a heated drying rail: a run of tubular steel arms projecting from a wall-mounted manifold, each arm a dull anodised grey with a rubber end cap, warm to the touch and slightly discoloured where the heat is highest; condensation has left a tide mark on the wall behind and one cap is missing.

**Surround.** an alpine hire shop's back room: a wall of shelving with unbranded boot bags beyond, a boot-sole grinder under a dust hood, a duckboard floor with meltwater beneath, and a doorway to the shop floor with warm light spilling through.

**Lighting.** cool fluorescent from above and slightly in front, even along the whole rail so the boot shells at both ends of the run read identically and the size order is judged on silhouette alone.

**Active object.** an alpine ski boot shell, 300 to 340 mm sole length in a four-buckle overlap pattern, hung upside down on a rail arm.

**Construction features.**
- four over-centre buckles with toothed ladders and a micro-adjust screw on each
- an overlapping cuff with a rivet at the pivot and a cuff-alignment cam
- a power strap with a cam buckle across the top of the cuff
- a moulded sole with a toe and heel lug, each with a wear-pad insert
- a walk-ski lever at the rear spine with a moulded grip tab

**Materials.** injection-moulded polyurethane shell with a satin finish that holds a strong colour, over a matte liner glimpsed at the cuff; the shells are large, simple volumes, which makes them exceptionally reliable hue targets at eye level.

**Use marks.**
- abrasion on the toe and heel lugs where the boot has walked on concrete
- a buckle ladder worn bright at the two notches used most
- a scuffed inner ankle on the left boot of the most-hired pair

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a boot-sole grinder under a dust hood | soles are trued between hires | at the right edge, below and beyond the rail |
| a stack of unbranded boot bags | hire kit is bagged for customers | top-left on shelving, behind the rail |
| a duckboard over meltwater | the floor drains | along the bottom edge, below every boot |
| a wall-mounted manifold valve | the rail is heated | cropped at the left edge, at the rail's root |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red shell - boot shells are moulded in fully saturated colours |
| orange | an orange shell |
| yellow | a yellow shell |
| green | a green shell |
| cyan | a turquoise shell, a stock colour in hire fleets |
| blue | a blue shell |
| magenta | a magenta shell |

**Fit conditions.** Boots come in a real size run and hang in one plane on a rail, which suits size-order families - provided the rail is square to the sensor. Not for plan-view families. Not for anything requiring contact or stacking. Brand marks are everywhere on real boots and must be banned.

**Answer risks.**
- T20 - the rail recedes at eye level; require it square to the sensor and every boot at one depth if the answer is a size order
- T26 - hire boots carry brands, sizes and flex numbers moulded into the cuff; ban every moulded numeral and brand mark explicitly
- T16 - the silhouette differences between adjacent sizes are small; check the size margin against the shell's own moulded relief before using a size predicate
- T14 - a boot hangs by its sole on the arm; a pasted endpoint off the rail is unsupported

---

## PLACE-54 - Station left-luggage lockers

`leftluggage_locker_grid` · **swap-and-reorder, pick-and-place, packing-fitting** · from the side at eye level · indoor · street/vehicle · surface: locker bank

**Activity.** a left-luggage bank being reorganised at the end of a shift: cases are moved between compartments so each column holds one size class and the oversize row stays free.

**Surface.** a bank of left-luggage lockers standing square to camera: a grid of powder-coated steel doors with recessed pull handles and a hinge line down one side of each; the coating is satin and slightly orange-peeled, worn to bright metal around the handles, and one door carries a dished dent low down where a case was kicked shut.

**Surround.** a station concourse: a terrazzo floor with a dark inlaid band at the bottom of frame, a stanchion and a strap barrier, a bench end with a slatted seat, and the blurred depth of the concourse with a departure board turned away beyond.

**Lighting.** cool concourse lighting from above and slightly in front, flat across all the doors so no compartment reads darker than another and every open compartment's interior is filled.

**Active object.** a hard-shell case, 55 by 40 by 23 cm cabin size and a 77 by 51 by 31 cm hold size, standing inside an open compartment.

**Construction features.**
- a clamshell shell with a moulded rib pattern and a zip channel recessed around the full perimeter
- a telescopic handle housing with a release button and two visible tube stages
- four spinner wheel housings, each bolted with a visible axle boss
- corner bumpers moulded proud of the shell in a different finish
- a recessed side grab handle in a sculpted well

**Materials.** textured polycarbonate with a satin finish; the ribbed shell breaks reflections into narrow bands so a case still reads as one flat colour, and the black bumpers and wheels stay outside the colour reading.

**Use marks.**
- grey belt-rubber transfer along one long edge of the shell
- a cracked bumper corner on the oldest case, away from the colour field
- a bald wear patch on one spinner wheel tread

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stanchion with a strap barrier | the bank is queued | at the right edge, in front of but below the locker doors |
| a slatted bench end | travellers repack at the bench | bottom-left, below the lowest row |
| a wall-mounted sanitiser dispenser | concourse fittings cluster here | top-left, beyond the locker bank |
| a terrazzo inlay band in the floor | the concourse floor is banded | along the bottom edge of frame |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hard-shell case - luggage covers the full gamut |
| orange | an orange case |
| yellow | a yellow case |
| green | a green case |
| cyan | a turquoise case, a stock luggage colour |
| blue | a blue case |
| magenta | a magenta case |

**Fit conditions.** A locker bank is a genuine bounded cell grid with an empty cell, which suits swap and shift families without inventing a drawn grid. Cases span all seven hues, which is rare. Not for plan-view families and not for metric answers under this camera. Locker numbers must be banned.

**Answer risks.**
- T26 - every locker carries a number plate and an instruction panel; ban all numerals, plates and panels and carry identity in case colour alone
- T24 - two cases of one colour in different compartments would break per-cell identity; state that every case in frame is a different colour
- T23 - the compartment grid is the task envelope; stanchion, bench, dispenser and floor band stay outside it
- T14 - a case stands on a compartment floor; a pasted endpoint spanning two compartments is unrealisable

---

## PLACE-55 - Brewery yard crate stack

`brewery_crate_stack` · **rotation-alignment, packing-fitting, sorting-ordering** · from a low three-quarter angle · outdoor · retail/warehouse/industrial · surface: yard setts

**Activity.** a returns stack waiting for collection in a brewery yard, walked round by the yard hand as the count is checked from every side.

**Surface.** granite setts in the brewery yard, blue-grey and crowned, with wide mortar joints and a shallow channel running to a gully; the setts are polished by dray traffic along the through route and still damp in the joints from the morning wash-down.

**Surround.** a small brewery yard: a loading-bay doorway with a roller shutter half down at one side, a stack of spent grain sacks against the wall, a wall-mounted hose reel, and the brick gable and sky filling the background so parallax is visible as the camera moves.

**Lighting.** soft overcast daylight from the open sky, even from every azimuth, so the stack reads identically well at the start and the end of a camera move and no face falls into black.

**Active object.** a bottle crate, 400 by 300 by 260 mm, assembled into an irregular stack of eight or nine crates on the setts.

**Construction features.**
- an internal egg-crate divider lattice moulded as one piece with the walls
- an open hand slot cast through each end wall with a rolled grip edge
- stacking ribs around the top rim that key into the crate above
- a ribbed base with four moulded feet and drainage channels between them
- a chamfered top corner on one side that lets a stacked crate lock when turned

**Materials.** high-density polyethylene, matte and slightly waxy, holding saturated colour evenly; the divider lattice fills each crate with a regular shadow pattern that makes the stack's silhouette legible from every angle - which is exactly what a camera-orbit family needs.

**Use marks.**
- whitened scuffs on the bottom rim of every crate dragged on the setts
- a cracked divider in one crate where a bottle broke
- a green algal line along the lowest rib of the crates stored against the wall

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of spent grain sacks | spent grain waits for collection | against the wall at the left edge, well clear of the stack |
| a wall-mounted hose reel | the yard is washed down daily | top-right on the wall, behind the stack |
| a gully with a cast grating | the yard drains to it | bottom-right on the setts, outside the stack footprint |
| a roller shutter half down | the loading bay is closing | top-left, in the background |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red crate - brewery crates are moulded in saturated house colours |
| orange | an orange crate |
| yellow | a yellow crate |
| green | a green crate |
| cyan | a turquoise crate, a genuine stock colour |
| blue | a blue crate |
| magenta | a magenta crate, produced for a seasonal line |

**Fit conditions.** The one setting in this group built for a camera orbit: an irregular stack of cuboids is the natural twin of a polycube, and the yard's gable, shutter and sacks give the parallax that proves the camera moved rather than the subject turning. Use it ONLY where the answer is a viewpoint change, and never with a turntable reading.

**Answer risks.**
- T21 - a turntable is not a camera orbit; state that the stack and its shadow stay fixed while the camera moves, and require the background to shift with parallax
- T18 - a symmetric stack looks the same from both azimuths; specify a deliberately irregular stack whose silhouette differs at every quarter turn
- T14 - crates key onto the crate below via their rim ribs; any overhang must be supported, and a crate pasted floating is unrealisable
- T25 - an overcast sky is neutral but a brick gable bounces warm; keep the bounce off the stack or check the crate hues against the abstract's

---

## PLACE-56 - Nursery carpet block tower

`nursery_block_tower` · **rotation-alignment, pick-and-place, packing-fitting** · from a low three-quarter angle · indoor · kitchen/food/domestic · surface: carpet

**Activity.** a tower left standing at the end of a session in a nursery playroom, looked at from all round as the staff photograph the children's build.

**Surface.** a short-pile nursery carpet in a warm oatmeal loop pile, wholly matte with a fine regular loop texture that casts its own micro-shadow; the pile is crushed flat in a broad path where feet cross and a darker patch marks an old paint spill near one edge.

**Surround.** a nursery playroom: a low open shelf unit with fabric tubs along one wall, a book box with its spines turned inward, a window with a half-drawn blind, and a wall frieze of plain coloured panels out of focus.

**Lighting.** soft daylight from a large window at one side, filled by a neutral ceiling wash, so the tower reads from every azimuth without any face going dark as the camera swings.

**Active object.** a moulded foam building block, 150 by 150 by 75 mm with cube and half-cube siblings, stacked into an irregular tower.

**Construction features.**
- a generous radius on every arris, moulded not cut, catching a soft continuous highlight
- a moulded gate mark on one face where the foam was injected
- a slight density skin on the surface that reads glossier than the core at a chipped corner
- a moulded relief grid on one face that keys blocks together when stacked
- a chamfered base edge that makes each block's footprint visible in the stack

**Materials.** closed-cell moulded foam with a matte skin that holds a strong colour and produces almost no specular; because foam is entirely diffuse, the tower's silhouette stays the only shape cue - ideal for a viewpoint-change family.

**Use marks.**
- a compressed, slightly darker corner on the block at the bottom of the tower
- a felt-tip mark scrubbed almost out on one face, away from the stack faces
- a torn skin on one arris where a block has been dropped repeatedly

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a low shelf unit with fabric tubs | the blocks are stored in them | along the back wall, well behind the tower |
| a book box with spines turned inward | the reading corner adjoins the block area | left edge, behind the tower |
| a soft floor cushion | children sit to build | bottom-right on the carpet, clear of the tower's footprint |
| a wall frieze of plain coloured panels | the room is decorated | on the wall at the top of frame, far behind the tower |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red foam block - play foam is moulded in fully saturated primaries |
| orange | an orange block |
| yellow | a yellow block |
| green | a green block |
| cyan | a turquoise block, standard in modern play-foam ranges |
| blue | a blue block |
| magenta | a magenta block |

**Fit conditions.** An irregular block tower is the closest honest twin of an abstract polycube, and a playroom gives it a reason to exist. Use for viewpoint-change families and for stacking. Foam compresses, so never use it where contact timing or an exact outline is the answer. The wall frieze must not share a tracked hue.

**Answer risks.**
- T21 - the camera orbits; the tower and its shadow must stay fixed and the shelf unit must shift with parallax, or the clip reads as a turntable and answers a different question
- T18 - a symmetric tower is unchanged by a half turn; specify an irregular build whose silhouette differs at each quarter
- T24 - the frieze and the fabric tubs are coloured; give them hues at least 25 units from every tracked block, or make them neutral
- T17 - foam compresses under load; state the blocks are rigid and unchanged through the clip

---

## PLACE-57 - Brickworks kiln-car stack

`kiln_car_brick_stack` · **rotation-alignment, packing-fitting, sorting-ordering** · from a low three-quarter angle · indoor · retail/warehouse/industrial · surface: kiln-car deck

**Activity.** a kiln car being set: glazed bricks are stacked into an open lattice on the car deck so the firing gases can pass, and the setting is checked from all sides before it enters the tunnel.

**Surface.** a refractory kiln-car deck: a bed of dense castable refractory, chalk-buff and heavily heat-crazed, with a raised perimeter kerb and two lifting sockets; the deck is glazed over in patches where glaze has dripped and fused, and one corner has spalled away to show the aggregate.

**Surround.** a brickworks setting bay: the tunnel kiln's arched mouth in the background, a second kiln car on rails at one side, a dust-laden roof light overhead, and stacked pallets of unfired ware against a wall.

**Lighting.** a high dusty roof light plus a warm-neutral bay lamp, giving open shadowless light from several directions so every face of the setting reads as the camera swings around it.

**Active object.** a glazed brick, 215 by 102.5 by 65 mm, stacked in an open herringbone lattice about a metre high.

**Construction features.**
- a pressed frog recess in the bed face, visible wherever a brick is set frog-up
- a glazed stretcher face with a slightly rolled arris where glaze pooled
- an unglazed header end showing the raw fired body and its firing scars
- kiln kiss marks where bricks have touched in a previous firing
- a sanded bed face that keys mortar, left bare in the setting

**Materials.** a dense fired body under a thick ceramic glaze reading as a deep satin, against a wholly matte refractory deck; the alternation of glazed faces and raw ends means every brick declares its orientation, which a viewpoint-change family needs.

**Use marks.**
- a glaze run frozen down one brick's stretcher face, sited away from the setting joints
- a kiln kiss scar on the header end of two bricks
- refractory dust settled in the frog of the bricks on the lowest course

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a second kiln car on rails | cars queue for the tunnel | at the left edge, behind the working car |
| the tunnel kiln's arched mouth | the car is about to enter it | in the background at the top of frame |
| a pallet of unfired ware | green ware waits to be set | right edge against the wall, off the car deck |
| a long-handled setting fork | settings are adjusted from a distance | leaning at the bottom-left, outside the deck kerb |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-glazed brick |
| orange | an orange glazed brick |
| yellow | a buff-yellow glazed brick |
| green | a green-glazed brick from an architectural range |
| cyan | a turquoise-glazed brick from a decorative range; name it explicitly |
| blue | a blue engineering brick, a real trade product |

*Cannot be carried here: **magenta** - not available in architectural ceramic; avoid magenta here.*

**Fit conditions.** An open brick lattice is a strongly directional cuboid assembly, which suits a viewpoint-change family better than any symmetrical object. It is also a genuine packing problem. The ceramic gamut lacks magenta. Heat is implied: no people, no flame, no glowing ware in frame.

**Answer risks.**
- T21 - if the family's answer is a camera orbit, state that the car and its shadow stay fixed while the camera moves, with the kiln mouth showing parallax
- T18 - a herringbone lattice must be built so that its silhouette differs at every quarter turn, or a half-turn answer is unverifiable
- T15 - architectural ceramic has no magenta and only a decorative cyan; check the abstract's hues before choosing this setting
- T14 - every brick in an open setting must bear on the course below; a pasted endpoint with no bearing is unrealisable

---

## PLACE-58 - Playroom rug toy-railway loop

`playroom_rail_loop` · **rotation-alignment, packing-fitting, pick-and-place** · from directly above · indoor · kitchen/food/domestic · surface: rug

**Activity.** a track being closed into a loop on the rug: each curved section is turned on the spot until its peg and socket line up with its neighbour and the circuit joins.

**Surface.** a flat-woven wool rug in a natural undyed ground with a thin woven border: a fine twill texture that reads as a regular diagonal, wholly matte; the pile is flattened in a broad path across the middle and a coffee ring has faded to a pale halo near one corner.

**Surround.** a domestic playroom: a low storage unit with lidded fabric boxes at one edge, a radiator with a shelf above carrying two closed tins, a skirting board with a socket cover, and window light from the left.

**Lighting.** soft window daylight from the left with a neutral ceiling fill, flat enough that every track section reads the same tone and the peg-and-socket joints stay legible as small shadows.

**Active object.** a wooden toy-railway curve, 215 mm along the arc by 40 mm wide by 12 mm thick, with a peg at one end and a socket at the other.

**Construction features.**
- two routed grooves running the full length of the top face, with a raised centre rib between them
- a turned wooden peg protruding from one end and a matching socket mortice at the other
- chamfered edges along both sides of the top face
- a painted colour band across the underside of one end that shows at the joint
- a smooth sealed base face with a faint sanding grain running along the arc

**Materials.** sealed beech with a warm satin lacquer plus a painted colour band; the wood is deliberately the neutral part and the paint carries the hue, which keeps a small object's saturated area as large as possible.

**Use marks.**
- a rounded, slightly splintered socket mouth on the section joined most often
- paint worn thin on one band where a hand always grips
- a groove polished to a sheen where the wheels run most

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a lidded fabric storage box | the track set is kept in it | top-right corner on the rug, outside the loop |
| a wooden engine parked off the track | the train waits while the loop is closed | bottom-left, clear of every section |
| a soft ball against the skirting | the playroom's other toys are around | cropped at the left edge, off the rug's working area |
| a woven rug border | the rug bounds the play area | along the frame edges, outside the loop |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red painted band - toy paints are fully saturated and non-toxic ranges cover the gamut |
| orange | an orange band |
| yellow | a yellow band |
| green | a green band |
| cyan | a turquoise band, standard in modern toy ranges |
| blue | a blue band |
| magenta | a magenta band |

**Fit conditions.** Peg-and-socket track sections must be rotated on the spot to join, which is the exact mechanic of a rotate-tiles-until-the-loop-closes family. Sections are 40 mm wide: frame close so the painted band clears the minimum blob area. Not for families needing free translation or stacking.

**Answer risks.**
- PROHIBITION 2 / T30 - a 40 mm-wide section is close to the thin-geometry bar; frame tight, widen the painted band, and check the blob area before committing
- T18 - a curve joined peg-to-socket has a genuine handedness; state it, since a symmetric straight rotated 180 degrees would be a no-op
- T14 - sections lie flat on the rug; a pasted endpoint overlapping a neighbouring section is unrealisable
- T32 - toy track is small; declare the scale anchor and keep every prop in domestic scale

---

## PLACE-59 - Greenhouse rolling-bench shift

`rolling_bench_shift` · **swap-and-reorder, pick-and-place, sorting-ordering** · from directly above · indoor · retail/warehouse/industrial · surface: bench top

**Activity.** an aisle being opened in a glasshouse: the whole rolling bench is pushed sideways on its rollers, carrying every tray on it by the same distance so the walkway appears where it is needed.

**Surface.** an expanded-metal rolling bench top: a diamond mesh of galvanised flattened expanded metal on a tubular frame, its strands catching a dull grey sheen with dark voids between so the bench reads as a regular open lattice; algal green has settled along the strands under the wettest trays and a bent strand marks where a crate was dropped.

**Surround.** a commercial glasshouse: the glazing bars and diffused white sky of the roof above, a heating pipe running along the floor beneath the bench, an irrigation boom rail at the end of the house, and further benches receding.

**Lighting.** diffused daylight through glasshouse glazing and a shade screen, extremely even and shadowless, which lets the coloured trays read as flat fields on a neutral mesh from directly above.

**Active object.** a moulded seed tray, 380 by 235 by 50 mm, carrying a moulded cell insert of the same footprint.

**Construction features.**
- a rolled rim flange with moulded corner gussets
- a ribbed base with drainage slots on a regular pitch and four moulded feet
- vertical stacking ribs up the outer wall with moulded nesting stops
- a cell insert with tapered square cells and a drainage cross in each base
- two moulded hand-lift recesses in the short ends

**Materials.** matte moulded polypropylene that holds a dense colour and never flares, against galvanised mesh which is a neutral mid-grey; the mesh's dark voids increase the local contrast so a tray's boundary reads crisply even where two trays touch.

**Use marks.**
- a compost tide line inside the wall of the trays watered most
- a splayed corner gusset on the tray lifted most often
- algal staining on the tray feet that sit on the wettest part of the mesh

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| an irrigation boom rail | the house is watered by a travelling boom | at the top of frame above the bench, outside the tray field |
| a heating pipe run beneath the bench | the house is heated from below | on the floor at the bottom edge, below the bench |
| a stack of empty trays | spares are kept at the bench end | bottom-right corner on the mesh, outside the moving block |
| a hose reel on a post | hand watering supplements the boom | left edge, beyond the bench |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red seed tray - horticultural mouldings come in saturated colours |
| orange | an orange tray |
| yellow | a yellow tray |
| green | available, but foliage and algae are green here; avoid a green tracked element unless the trays are empty and the house is bare |
| cyan | a turquoise tray from a decorative range; name it |
| blue | a blue tray |
| magenta | a magenta tray from a decorative range |

**Fit conditions.** A rolling bench physically translates every object on it by the same distance, which is the only honest real-world cause for a whole-grid shift. Specify the trays empty or with identical low plugs so no foliage changes an outline. Avoid green as a tracked hue where any plant material is in frame.

**Answer risks.**
- T23 - the whole bench top is the task envelope because everything on it moves; boom rail, heating pipe, spare stack and hose reel must be off the moving bench or stationary beyond it
- T15 - algae and foliage own green; forbid a green tracked tray or specify a bare, clean house
- T21 - the bench moves, not the camera; state the camera is locked, or the shift will be read as a pan
- T24 - a commercial house holds hundreds of identical trays; state the exact count of each tracked hue in frame

---

## PLACE-60 - Bottle-shop crate wall

`bottle_crate_wall` · **swap-and-reorder, sorting-ordering, packing-fitting** · from the side at eye level · indoor · retail/warehouse/industrial · surface: crate wall

**Activity.** a display wall being reset in a bottle shop: crates are moved one at a time into the single empty bay so the colour blocks end up in the arrangement the shop wants.

**Surface.** a wall of stacked crates forming a structural grid: the crates' open faces turned outward to make a lattice of bays, their rims and dividers reading as a regular frame; the bottom course is scuffed pale where crates are dragged, and a strip of the render behind shows through the one empty bay, chalk-white and slightly patched.

**Surround.** a small bottle shop: a timber shelf run with unlabelled dark bottles at one edge, a chalk slate turned face to the wall, a coir doormat at floor level, and the shop window's daylight from the left.

**Lighting.** daylight from the shop window at the left plus a neutral spot rail above, giving even frontal light across every bay so no crate reads darker for being further from the window.

**Active object.** a bottle crate, 400 by 300 by 260 mm, stacked on its side so the open mouth faces the room.

**Construction features.**
- an internal egg-crate divider lattice moulded in one piece with the walls
- an open hand slot cast through each end wall with a rolled grip edge
- stacking ribs around the rim that key into the crate alongside
- a ribbed base with four moulded feet and drainage channels
- a chamfered top corner that locks a turned crate into its neighbour

**Materials.** high-density polyethylene, matte and slightly waxy, in saturated moulded colours; the divider lattice inside each bay creates a deep regular shadow that separates one crate from the next even where two of the same hue adjoin.

**Use marks.**
- pale drag scuffing along the bottom rim of the lowest course
- a cracked divider in one crate where a bottle broke against it
- a sun-faded face on the crate nearest the window, its colour a shade weaker

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a timber shelf run of unlabelled dark bottles | stock is displayed beside the crate wall | at the right edge, in front of but below the wall |
| a chalk slate turned face to the wall | prices are chalked but not shown | leaning at the bottom-left, below the bays |
| a coir doormat | the shop door is nearby | along the bottom edge on the floor |
| a sack truck folded against the wall | deliveries are wheeled in on it | cropped at the left edge, beside the wall |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red crate - brewery and bottler crates are moulded in saturated house colours |
| orange | an orange crate |
| yellow | a yellow crate |
| green | a green crate |
| cyan | a turquoise crate, a genuine stock colour |
| blue | a blue crate |
| magenta | a magenta crate from a seasonal line |

**Fit conditions.** A crate wall with one empty bay is a bounded grid with a real reason to be rearranged, which suits sliding and swap families at eye level. Crates are big, matte and saturated, which is ideal for the hue gate. Not for plan-view families and not for metric answers under this camera.

**Answer risks.**
- T14 - a crate wall is self-supporting only if every crate bears on the one below; a pasted endpoint that leaves a bay unsupported or two crates interpenetrating is unrealisable
- T24 - a wall holds many crates of one colour; if the family tracks individuals, state that the tracked crates are each a different hue and the rest are a single neutral colour
- T26 - crates are moulded with brewery names and bottles carry labels; specify unmarked crates and unlabelled bottles and ban all lettering
- T23 - the bay grid is the task envelope; shelf, slate, mat and sack truck stay outside it

---
