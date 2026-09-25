# real-v2 — the real-object vocabulary that replaces the 20 primitive archetypes

**Section:** object vocabulary + object descriptor schema (card v2). **Date:** 2026-09-16.
**Inputs read:** `bench500-blender-interfaces.md` §2–§4, `family-classification.md`,
`bench500-reseed-constraints.md` (incl. the measured outcome), all 100 cards
(509 elements), `archetypes.py`, `engine_geometry.py`, `gate_render.py`, `blender_engine.py`
(`_build_rigid`), `compile_plans.py` (heights, `WORLD_SIDE`), `asset_index.json`.

## 0. What the cards actually contain, and what the vocabulary must fix

**Shape classes in the cards** (509 elements; 331 answer-bearing). Pure classes: region 93
(82 are backgrounds), disc 48, square 41, rect 39, ring 37, text 32, polygon 24, line 22,
polyline 15, grid 13, arrow 11, triangle 9, dot 6, curve 2. **Unions** (`disc|square|triangle`,
`polygon|ring|disc`, …) cover 81 elements — one element that is a different shape per sample —
so the vocabulary needs *kits* (one material, several shapes), not only single objects.
Views: 90 top_down / 10 side; 88 cards carry at least one `oblique_low` domain (≤ 12° tilt).

**Three measured facts the v1 primitives could not meet, and the axis that fixes each:**

| measured (source) | consequence | descriptor axis |
|---|---|---|
| `WORLD_SIDE = 10` and `tile_world` is life-size in those units, so a 68 px agent on 1024 px is a **0.66 m sphere on a 10 m floor**; every world is a diagram scaled to the frame, not an object at its size | nothing reads as a *thing* — the "flat diagrams executed in real materials" outcome | `size_m` + one **scale anchor** element per domain sets metres-per-unit for ground tiling, dressing, camera (§5) |
| visibility gate = MIN over ~6 answer marks/candidate; per-mark clearing 49→55 % after the ground pass; needs ~95 % | the ground can never carry a mark's contrast; the mark must carry its own | `colour.contrast_carrier` (rim / band / plate) is **mandatory** on answer marks (§6) |
| solids cannot appear, vanish, merge, recolour, grow or overlap; **68 of the 331 answer-bearing elements (21 %) carry such a role** (appearing 33, vanishing 14, morphing 12, recolouring 9), plus overlapping statics not countable from cards (G-136/G-140/O-38/O-16/O-31/G-222) | a billiard ball bound to a "vanishing" disc is a physically false video | `kind` ∈ solid / flat_item / mark / light / fluid / emissive_device / structure, with a role × dynamics compatibility table (§3) |

Gate arithmetic every row below is written against: colour ΔE00 ≤ 18 on the object's own
diffuse pixels (clipped highlights excluded, `DIFFUSE_CLIP_LEVEL`), so **the coloured region
must be ≥ 0.6 of the visible silhouette and matte/satin** unless the highlight is small and
clipped (spheres yes, flat glossy plates no); silhouette IoU ≥ 0.75 for exact-footprint
archetypes, ≥ 0.50 otherwise, so a real object declares `footprint.iou` per camera; placement
is a centroid test and the engine already ray-compensates rigid translation by centroid height,
so **height costs silhouette at oblique tilt, never placement** (side-face share ≈ `height_ratio
× tan(tilt)`; at 12° a ratio-1 object keeps IoU ≈ 0.83, ratio-2 drops to ≈ 0.70).

## 1. Descriptor axes (every object row below fills these)

| axis | values | why the gates need it |
|---|---|---|
| `footprint[camera]` | `{class, iou, aspect}` per `top_down` / `oblique_low` / `side`; `null` = unusable from that camera | binds to the state `shape_class`; `iou` predicts the silhouette gate |
| `size_m` | `{axis, nominal, min, max, variability: fixed|discrete|continuous}` | scale anchor; `continuous` is required where sizes are the answer (G-131–135, G-161, G-193, G-3, O-9, O-31) |
| `height_ratio` | height / footprint short side | oblique silhouette; replaces `height_rule` |
| `kind` | solid, flat_item, mark, light, fluid, emissive_device, structure | role/dynamics compatibility (§3) |
| `colour` | `colourable, region, visible_fraction[camera], finish, highlight_fraction, hues, contrast_carrier` | colour gate on `keep_hue`/`keep_exact`; visibility gate on marks |
| `heading` | none, axial, front, turn_in_place (+ `symmetry` fold) | what to do with the state's `angle` and with velocity (§4) |
| `dynamics` | translate, rotate, scale, recolour, appear, vanish, overlap (forbid/stack/merge/penetrable) | mechanical check against the state (angle deltas, area deltas, `events`, mask intersections) |
| `envs`, `frame_m` | environment keys; plausible real frame short-side range | pairing check with the environment section and the scale anchor |
| `build`, `provenance` | `param` recipe or `model` asset + licence record | the 3-model asset root is treated as empty; parametric first |

## 2. Vocabulary by shape class

Columns: **footprint** = class the silhouette reads as from top_down (TD) / oblique_low (OL) /
side (S) with IoU vs the abstract class; **colour** = region carrying the hue, visible share of
the silhouette from TD, finish; **size** = real size in m (axis); **heading**; **overlap/stack**;
**build**; **environments** (keys the environment section must define).

### 2.1 `disc` — 48 elements, 46 answer-bearing; footprints 5–125 px; movers, statics, vanishing, recolouring; sizes vary within a sample in the size-sequence families

| object | footprint TD / OL / S | colour (region · share · finish) | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| billiard / snooker ball | disc 0.98 / disc 0.95 / disc | shell · 0.95 · gloss, highlight ≤ 0.05 and clipped → gate-safe; **solids only, no number spot** on keep_hue | Ø 0.052–0.061 fixed | none, rolls (rotation invisible) | forbid; never stacks | param `ball` | billiard_table, snooker_table, pub_table, felt_mat, carpet_floor |
| bowling ball | disc 0.97 / 0.93 / disc | shell · 0.90 · gloss; 3 finger holes read as dark dots (keep them camera-away) | Ø 0.20–0.22 fixed | none, rolls | forbid | param `ball` | bowling_lane, approach_floor, garage_floor, gym_floor |
| hockey puck | disc 1.0 / 0.97 / **rect** 3:1 | top face · 1.0 · matte rubber; black stock, coloured training pucks any hue | Ø 0.076 × 0.025 fixed | none | forbid moving; stack static | param `stone_puck` | ice_rink, garage_floor, workbench, gym_floor |
| coin / poker chip | disc 1.0 / 0.99 / rect thin | face · 1.0 · satin; coin = achromatic (free/structure only), chip = any hue matte with a **white edge-spot ring = built-in contrast carrier** | Ø 0.018–0.040 discrete | none | stack | param `coin_token` | casino_table, desk, felt_mat, counter |
| plate / saucer | disc 1.0 / 0.98 / rect thin | glaze · 1.0 · satin (no gloss plate: flat gloss mirrors the sky); rim ring = contrast carrier | Ø 0.15–0.30 discrete | none | stack static only | param lathe | dining_table, kitchen_counter, picnic_blanket, buffet |
| jar lid / bottle cap | disc 1.0 / 0.98 / rect thin | top · 1.0 · matte/satin, any hue | Ø 0.025–0.09 discrete | none | stack | param `coin_token` | kitchen_counter, workbench, craft_table |
| frisbee | disc 1.0 / 0.97 / lens | top · 1.0 · matte plastic, any hue incl. pastel | Ø 0.21–0.27 fixed | none | stack | param lathe | lawn, beach, park, gym_floor |
| coaster (cork / felt / paper) | disc 1.0 / 1.0 / — | face · 1.0 · matte, any hue; printed rim = carrier | Ø 0.09–0.10 fixed | none | stack | param `tile` | bar_table, cafe_table, desk |
| pancake / iced cookie / macaron | disc 0.95 / 0.93 / — | icing · 0.95 · satin, any hue; dough = brown (free) | Ø 0.04–0.20 **continuous** | none | stack | param lathe | baking_tray, kitchen_counter, cafe_table |
| robot vacuum / round robot | disc 0.97 / 0.93 / rect low | lid · 0.9 · matte, any hue | Ø 0.32–0.35 fixed | **turn_in_place** (grid movers with 90° turns) | forbid | param cylinder + bumper | living_room_floor, warehouse_floor, showroom |
| paint blob / puddle | disc 0.9 (ragged) / 0.9 / — | body · 1.0 · matte or gloss, any hue | any, continuous | none | **merge** (O-16, O-31, O-29) | param `decal_paint` + 1 mm relief | palette, paper_sheet, studio_floor |
| light pool (spot / gobo disc) | disc 1.0 / 1.0 / — | emissive · 1.0 · any hue | any, continuous | none | **penetrable**; morph, recolour, appear, vanish | param emissive decal | dark_floor, stage, light_table, garage_floor |

### 2.2 `square` — 41 elements; grid cells 95–250 px, sequence pieces 21–81 px, blocks, tiles

| object | footprint TD / OL / S | colour | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| LEGO 2×2 brick | square 1.0 (studs inside the silhouette) / 0.9 / rect 1.65:1 | body · 1.0 · satin ABS, any LEGO hue | 0.016 fixed (2×4 = rect) | 4-fold → none | stack on studs; forbid overlap | param box + 4 stud cylinders | lego_baseplate, kids_table, carpet_floor, playmat |
| wooden block (cube / flat square) | square 1.0 / 0.9 / square | paint · 1.0 · matte, any hue | 0.03–0.08 discrete | 4-fold | stack; forbid overlap | param bevelled `block` | playmat, kids_table, carpet_floor |
| post-it / sticky note | square 1.0 / 1.0 / — | paper · 1.0 · matte; pastel hues native | 0.076 fixed | axial | stack | param `tile` | desk, whiteboard, notebook, glass_wall (S) |
| dice | square 1.0 / 0.85 / square | face · 0.9 · matte, coloured dice any hue; pips = carrier | 0.016–0.05 discrete | 4-fold | forbid | param bevelled cube + pip decals | felt_mat, casino_table, tray, desk |
| board-game / Scrabble tile | square 1.0 / 1.0 / — | face · 1.0 · matte, any hue | 0.019–0.05 discrete | axial | stack | param `tile` | game_board, dining_table |
| floor / carpet tile | square 1.0 / 1.0 / — | face · 1.0 · matte, any hue | 0.30–0.60 discrete | none | static structure | param `tile` | tile_floor, showroom, office_floor |
| LED floor panel | square 1.0 / 1.0 / — | emissive · 1.0 · any hue | 0.30–0.60 fixed | none | recolour, appear, vanish | param emissive tile | dance_floor, stage, light_table |
| cushion / pouffe (square) | square 0.9 / 0.85 / rect | fabric · 1.0 · matte, any hue | 0.40–0.60 discrete | none | stack | param rounded block | living_room_floor, gym_floor, kids_room |
| pallet | square 1.2×1.0 0.85 / 0.8 / rect | slats · 0.85 · free (wood) or painted | 1.2 fixed | axial | forbid; stack static | param slats | warehouse_floor, loading_dock, yard |
| painted bay / court square | square mark 1.0 / 1.0 / — | paint · 1.0 · matte | 0.5–5 continuous | axial | mark (penetrable) | `decal_paint` | parking_lot, sports_court, playground |

### 2.3 `rect` — 39 elements; bars, dominoes, blocks, books, occluders, tanks

| object | footprint TD / OL / S | colour | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| car (hatchback / sedan) | rect 0.85 (rounded, aspect 2.2–2.6) / 0.8 / **polygon** profile | body · **0.65** (roof + bonnet + boot; glass 0.30 reads dark) · **matte wrap only** — clear coat is a measured hue-drift cause | 3.6–4.8 × 1.7–1.9 discrete | **front**; needs a turning radius ≥ 5 m → straight-line movers only | forbid | **model** (CC0) | parking_lot, driveway, car_park_roof, road, drone_street |
| toy / die-cast car | rect 0.85 / 0.8 / polygon | body · 0.7 · matte | 0.07–0.12 (1:64–1:43) | front | forbid | param box + 4 cylinders | playmat, kids_table, carpet_floor, desk |
| book | rect 1.0 (aspect 1.3–1.6) / 0.97 / rect (spine) | cover · 1.0 · matte laminate; spine colour = S view | 0.13×0.20 – 0.22×0.28 discrete | axial | stack flat; forbid overlap | param bevelled `block` | desk, library_floor, dining_table, bookshelf (S) |
| domino-rally tile | rect 2:1 flat 1.0 / 0.97; standing: thin rect (TD) / **rect 2:1 face (S)** | body · 1.0 · matte plastic, solid colours | 0.040×0.020×0.007 fixed | axial | forbid | param `block` | dining_table, floor, rally_track, workbench |
| clay brick | rect 2.1:1 1.0 / 0.95 / rect | face · 1.0 · matte; hues red/orange/buff/grey only | 0.215×0.1025×0.065 fixed | axial | stack | param `block` | construction_yard, patio, driveway |
| plastic crate | rect 1.3–1.5:1 0.95 / 0.9 / rect | HDPE · 1.0 · matte, any hue | 0.40×0.30 – 0.60×0.40 discrete | axial | stack; forbid overlap | param box + rim | warehouse_floor, market, loading_dock |
| phone / tablet | rect 2:1 rounded 0.97 / 0.95 / — | screen · 0.9 · **emissive** (recolour, appear); back · 1.0 · matte | 0.07×0.15 / 0.17×0.25 fixed | axial | stack | param block + emissive decal | desk, cafe_table, counter |
| shipping container (drone) | rect 2.5:1 / 5:1 1.0 / 0.97 / rect | roof · 1.0 · matte, any hue | 6.1×2.44 / 12.2×2.44 fixed | axial | stack | param corrugated box | container_yard, port |
| bus / van | rect 3–4:1 0.9 / 0.85 / polygon | roof · 0.8 · matte | 5–12 × 2.5 discrete | front | forbid | **model** | bus_depot, parking_lot |
| eraser / chocolate bar / soap | rect 1.0 / 0.95 / rect | body · 1.0 · matte, any hue | 0.05–0.15 discrete | axial | stack | param `block` | desk, kitchen_counter, tray |
| glass tank / jar (side families) | — / — / rect outline | glass free; **liquid** keeps hue; white back wall mandatory | 0.1–0.5 | axial | fluid | `glass_block` + `liquid_fill` | lab_bench, kitchen_counter, aquarium_stand |

### 2.4 `triangle` — 9 pure + 30 union elements; apex-up pieces, agents, wedges, signs

| object | footprint TD / OL / S | colour | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| blank triangular sign (face-up) | triangle 0.90 (rounded) / 0.88 / — | face · 1.0 · matte, solid hue (a red-border give-way sign has 0.35 red → free only) | 0.6–0.9 fixed | 3-fold → axial | forbid | param `prism` thin | sign_yard, depot, parking_lot |
| cheese wedge | triangle 0.92 (sector) / 0.85 / rect | body · 1.0 · matte; yellow/orange/white only | 0.08–0.15 continuous | axial | forbid | param `prism` | cheese_board, dining_table, deli_counter |
| pizza slice | triangle 0.85 (curved base) / 0.8 / — | topping · 0.9 · matte; red/yellow only, noisy | 0.12–0.18 continuous | axial | none | param sector | pizza_box, dining_table, counter |
| set square (opaque coloured) | right triangle 0.95, hollow centre → **ring-like**; use only for outline elements | acrylic · 1.0 · satin, any hue; never clear | 0.15–0.30 discrete | axial | stack | param `tile` | desk, drafting_table |
| triangular wooden block / foam shape | triangle 1.0 / 0.9 / triangle | paint · 1.0 · matte, any hue | 0.03–0.15 continuous (foam) | axial | stack | param `prism` | playmat, kids_table, craft_table |
| bunting pennant / paper flag | triangle 1.0 / 1.0 / — | fabric · 1.0 · matte, any hue | 0.15–0.30 continuous | axial | stack | param `tile` | dining_table, party_lawn, craft_table |
| tortilla chip | triangle 0.8 irregular / 0.75 / — | matte yellow only | 0.04 continuous | axial | stack | param | plate, tray |
| road cone (side view) | disc/ring (TD) / — / **triangle** 0.9 | body · 0.7 orange + white band = **carrier** | 0.45–0.75 fixed | none | forbid | param lathe | parking_lot (S), road_works (S) |
| tent (side view) | rect (TD) / — / triangle 0.95 | fly · 1.0 · matte, any hue | 2–3 fixed | axial | forbid | param `prism` | campsite (S), lawn (S) |

### 2.5 `polygon` — hexagons, pentagons, stars, diamonds, crosses, polyominoes, faces

| object | footprint TD / OL / S | colour | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| hex paver / hex tile | hexagon 1.0 / 0.97 / — | face · 1.0 · matte, any hue | 0.10–0.30 discrete | 6-fold | static / stack | param `prism` thin | patio, tile_floor, garden_path |
| nylon hex nut / coloured bolt head | hexagon 0.95 / 0.85 / rect | body · 0.9 · matte, any hue (metal = achromatic, free only) | 0.01–0.05 discrete | 6-fold | stack | param | workbench, parts_tray |
| star biscuit / star sticker / starfish | star 0.95 / 0.9 / — | face · 1.0 · matte (starfish orange/purple only) | 0.05–0.15 continuous | axial | stack | param `prism` thin | baking_tray, craft_table, beach_sand |
| diamond road sign / kite | diamond 0.95 / 0.9 / — | sign yellow only; kite fabric any hue | 0.6–0.9 / 0.8–1.2 fixed | axial | stack | param `tile` | sign_yard, lawn, beach_sand |
| home plate / umbrella top | pentagon 1.0 / 0.95 / — | rubber white; canopy any hue matte | 0.43 / 1.0–2.0 fixed | axial | forbid | param `prism` | baseball_field, beach_sand, cafe_terrace |
| cross / plus block (first-aid tile, plus brick) | cross 1.0 / 0.95 / — | face · 1.0 · matte, any hue | 0.05–0.30 discrete | 4-fold | stack | param `prism` | playmat, tile_floor |
| polyomino puzzle piece (wood / foam / LEGO plate) | polygon 1.0 / 0.95 / — | face · 1.0 · matte, any hue | cell 0.03–0.20 discrete | axial | forbid; slides in-plane | param `extruded_slab` | puzzle_board, dining_table, patio (pavers) |
| paper / felt cut-out (any outline) | polygon 1.0 / 1.0 / — | face · 1.0 · matte, any hue | any, continuous | axial | stack | param `tile` | craft_table, felt_board, whiteboard |
| animal face (plush cushion / cookie / magnet) | polygon 0.85 / 0.8 / — | fabric · 0.9 · matte (species hues) | 0.05–0.30 discrete | front (ears up) | stack | **model** or param decal on cushion | playmat, kids_table, fridge_door (S) |

### 2.6 `ring` — 37 elements, 29 answer-bearing; 21 of them are *appearing/morphing answer rings*

Answer rings (annotation_answer, appearing, morphing "grows from a dot", "fades in") are **not
solids**: they are `light` (projected / LED ring) or `mark` (painted) and must carry
`contrast_carrier ≠ none` (§6). Solid rings serve static/mover rings (G-158 hollow points,
G-194 movers, O-27 target rings, G-9 region ring).

| object | footprint TD / OL / S | colour | size m | heading | overlap/stack | build | environments |
|---|---|---|---|---|---|---|---|
| hula hoop | ring 0.98 thin / 0.95 / line | tube · 1.0 · satin; striped tape variant = carrier | Ø 0.7–1.0, tube 0.02 discrete | none | stack | param `ring_hoop` | gym_floor, lawn, playground, dance_floor |
| tyre (painted playground tyre) | ring 0.97 thick (hole 0.5) / 0.9 / rect | rubber black; painted any hue matte; **white-wall = carrier** | Ø 0.5–0.7 discrete | none | stack | param torus | playground, garage_floor, yard |
| donut / bagel | ring 0.95 thick / 0.9 / — | icing · 0.9 · satin any hue; pale dough = carrier | Ø 0.08–0.10 fixed | none | stack | param torus | baking_tray, cafe_table |
| washer / gasket / O-ring | ring 1.0 / 0.97 / — | nylon/silicone · 1.0 · matte any hue (steel = free) | Ø 0.01–0.10 discrete | none | stack | param torus | workbench, parts_tray |
| bracelet / bangle / hair tie | ring 0.98 thin / 0.95 / — | body · 1.0 · matte/satin any hue | Ø 0.03–0.08 discrete | none | stack | param torus | dressing_table, tray, desk |
| ring-toss quoit | ring 0.97 / 0.93 / — | rope/plastic · 1.0 · matte any hue | Ø 0.12–0.20 fixed | none | stack | param torus | lawn, carnival, deck |
| life buoy | ring 0.97 thick / 0.9 / — | quartered red/white or orange/white · 0.5 hue + 0.5 white = **built-in carrier** | Ø 0.60–0.75 fixed | none | stack | param torus | pool_deck, dock, beach_sand |
| LED ring / projected ring (gobo) | ring 1.0 / 1.0 / — | emissive · 1.0 · any hue; dark inner+outer fringe = carrier | any, continuous | none | penetrable; morph, appear, vanish | param emissive decal (`presentation.mark`) | dark_floor, stage, light_table, desk_lamp |
| painted circle (court centre, hopscotch) | ring mark 1.0 / 1.0 / — | paint · 1.0 · matte; dark keyline = carrier | Ø 0.3–3.6 continuous | none | mark | `decal_paint` | sports_court, playground, parking_lot |
| rope coil / cable coil | ring 0.9 / 0.85 / — | rope · 1.0 · matte any hue | Ø 0.2–0.5 discrete | none | stack | param torus (multi-turn) | workshop, deck, garage_floor |

### 2.7 `region` — 93 elements; 82 backgrounds, 3 answer-bearing (G-136 overlap lens, G-250 triple region, O-75 liquid), floor fills (G-43), liquids (G-273)

| object | footprint | colour | size m | overlap/stack | build | environments |
|---|---|---|---|---|---|---|
| mat (yoga / door / rubber) | region rect 1.0 | face · 1.0 · matte any hue | 0.6×1.8 / 0.4×0.6 fixed | static; flat items stack on it | param `tile` | gym_floor, entrance, studio_floor |
| rug / carpet patch | region 0.95 | free | 1.5–3 | static | pbr `tile` | living_room_floor, office_floor |
| painted court zone (key, box, D) | region mark 1.0 | paint · 1.0 · matte | 3–6 continuous | mark | `decal_paint` | basketball_court, tennis_court, futsal_pitch |
| parking bay / hatched zone | region mark 1.0 | paint white/yellow/blue (disabled bay) | 2.5×5 fixed | mark | `decal_paint` | parking_lot, car_park_roof |
| tablecloth / placemat | region 1.0 | fabric · 1.0 · matte any hue | 0.3×0.45 / 1.4×2.2 discrete | stack | `tile` | dining_table, picnic_blanket |
| dyed liquid body (tube, tank, channel) | region 1.0 | dye · 1.0 · translucent → white backing mandatory | any | fluid: level change, merge | `liquid_fill` | lab_bench, aquarium_stand, kitchen_counter |
| coloured light wash (projected region) | region 1.0 | emissive · 1.0 · any hue | any | penetrable; appear, recolour, grow | emissive decal | stage, dark_floor, light_table |
| translucent gel / acetate sheets (overlap lens, G-136; pigment mixing O-2) | region 1.0 | dye · 1.0 · satin; overlap = physically subtractive | 0.2–0.4 | stack (translucent) | `glass_block` thin | light_table, window (S), desk |
| lawn / gravel bed / sand pit | region 0.9 | free | 1–10 | static | pbr | garden, playground, beach_sand |

### 2.8 `line` / `polyline` / `curve` — 39 elements; edges, segments, hands, pipes, outlines, hatch, trails

| object | footprint | colour | size m | overlap | build | environments |
|---|---|---|---|---|---|---|
| rope (climbing / ski / gym) | rope_line 0.9 | sheath · 1.0 · matte any hue; flecked variants = carrier | Ø 0.008–0.020 | lays over others | `rope_line` | gym_floor, deck, lawn, dock |
| garden hose | rope_line 0.9 | any of green/orange/yellow/black · satin | Ø 0.016–0.025 | lays over | `rope_line` | lawn, driveway, garden_path |
| extension cable / cable | rope_line 0.9 | orange/black/white/blue · satin | Ø 0.006–0.010 | lays over | `rope_line` | workshop, studio_floor, office_floor |
| gaffer / floor tape strip | line mark 1.0 | vinyl · 1.0 · matte any hue; hazard stripe variant = carrier | w 0.025–0.050 | mark | `decal_paint` | studio_floor, warehouse_floor, gym_floor |
| road / court paint line | line mark 1.0 | white/yellow (keep_hue yellow ok) | w 0.10–0.15 / 0.05 | mark | `decal_paint` | parking_lot, road, sports_court |
| rod / dowel / rail / kerb | rod_rail 0.95 | painted any hue matte, wood/concrete free | side 0.01–0.15 | forbid | `rod_rail` | workbench, playground, street, fence |
| model railway track | rod_rail pair 0.9 | achromatic free | gauge 0.016 (H0) / 0.045 (G) | static | param | model_railway_table, garden_railway |
| PVC pipe elbow / straight (O-44 pipes) | rope_line thick 0.95 | PVC · 1.0 · satin blue/grey/white | Ø 0.02–0.05 | forbid; rotates with its tile | `rope_line` | plumbing_board, workbench |
| LED tape / laser line | beam / emissive line 1.0 | any hue; grows (appearing) | w 0.010 | penetrable | `beam` / emissive | dark_floor, stage, lab_bench |
| chalk / marker stroke (progressive) | mark 1.0 | any hue; on blackboard white/pastel | w 0.005–0.020 | mark, appearing | `decal_paint` | blackboard, pavement, whiteboard, paper_sheet |
| clock hand (O-53) | line 0.9 | black/coloured matte | 0.05–0.30 | rotates about pivot | `rod_rail` | wall_clock, station_clock, desk_clock |

### 2.9 `arrow` — 11 pure + 13 union elements; velocity arrows, direction glyphs, curved rotation arrows, graph arrowheads

| object | footprint | colour | size m | heading | overlap | build | environments |
|---|---|---|---|---|---|---|---|
| painted road / bay arrow | arrow mark 1.0 | paint white/yellow · matte | 1.5–5 | axial (points) | mark | `decal_paint` | parking_lot, road, car_park_roof |
| wayfinding floor sticker arrow | arrow mark 1.0 | vinyl · 1.0 · matte any hue; white keyline = carrier | 0.2–0.5 | axial | mark | `decal_paint` | supermarket, warehouse_floor, hospital_corridor |
| hazard chevron | arrow mark 1.0 | yellow/black = carrier | 0.3–1.0 | axial | mark | `decal_paint` | warehouse_floor, loading_dock |
| cardboard / foam arrow cut-out | arrow 1.0 | face · 1.0 · matte any hue | 0.10–0.30 | axial | stack | `tile` | desk, craft_table, whiteboard |
| fingerpost / signpost arrow | arrow 0.95 (S); thin rect (TD) | paint any hue matte | 0.4–0.8 | axial | forbid | `prism` | trailhead (S), garden (S) |
| neon / LED arrow sign | arrow emissive 1.0 | any hue; appear/vanish | 0.3–1.0 | axial | penetrable | emissive decal | dark_floor, shop_front, stage |
| cone line + arrow board | arrow composite 0.8 | orange + white bands = carrier | 2–5 | axial | forbid | param | road_works, parking_lot |
| curved rotation arrow (O-85, O-25) | curve+head mark | any hue | any | axial | mark | `decal_paint` | any mark-capable ground |

### 2.10 `grid` — 13 elements + maze walls (`grid|region`): lattices, dividers, floorplan walls

The abstract grid is *thin dark lines on a pale field*. A chessboard is the wrong object (it
alternates cell fills, no lines); LEGO studs are the wrong object where the lines are answer-
bearing (G-45 walls, O-36/O-47 dividers) — studs read as texture, not lines.

| object | footprint | colour | pitch m | build | environments |
|---|---|---|---|---|---|
| tile floor with grout | grid lines (recessed) 0.95 | grout dark/pale = carrier vs tile | 0.30–0.60 | `groove` | bathroom_floor, kitchen_floor, showroom |
| painted parking bays / court lines | grid lines mark 1.0 | white/yellow paint | 2.5×5 / 0.5–1 | `decal_paint` | parking_lot, sports_court, playground (hopscotch) |
| ice cube tray / muffin tin / egg carton | grid of cells (tall dividers) 0.9 | achromatic silicone/pulp; coloured silicone any hue | 0.03–0.07 | `wall_strip` low | kitchen_counter |
| garden allotment paths | grid lines 0.85 | gravel/board free | 1–3 | `groove` / decal | allotment (drone) |
| pallet rack / shelving / bookcase | grid wall (TD lines; S = cells) 0.9 | steel/wood free | 1.0×2.0 | `wall_strip` | warehouse_floor, library (S), garage (S) |
| whiteboard / graph paper faint grid | grid mark 1.0 | pale grey | 0.005–0.05 | `decal_paint` | desk, classroom_board |
| hedge / cornfield / hay-bale maze walls | `grid|region` wall 0.85 | foliage / straw free, dark-enough via `contrast_adjusted` | cell 1–2 | `foliage` / `wall_strip` | garden_maze, farm_field (drone) |
| cardboard / LEGO / book-stack / pallet-stack maze walls | wall 0.95 | free, any hue for LEGO | cell 0.05–1.2 | `wall_strip` | kids_room, warehouse_floor, library_floor |
| kerbs / sandbag / pool-noodle walls | wall 0.9 | concrete free / noodle any hue | cell 0.5–2 | `rod_rail` | car_park_roof, playground, pool_deck |

### 2.11 `text` — 32 elements: digits on cells (G-13, G-41, O-47, O-34), captions, counters, labels

| object | carrier | colour | glyph height m | dynamics | build | environments |
|---|---|---|---|---|---|---|
| sticker label / price tag | rect/disc tile | print black on white/yellow | 0.01–0.03 | static; rides its carrier | `decal_print` on `tile` | shop_shelf, desk, warehouse_floor |
| painted bay number / court number | ground mark | white/yellow | 0.3–0.6 | static | `decal_print` | parking_lot, sports_court |
| house-number enamel plate / number plate | rect tile | black on white | 0.05–0.11 | static | `decal_print` on `block` | wall (S), car (TD), desk |
| stencil on crate / container code | object face | white/black stencil | 0.05–0.30 | rides carrier | `decal_print` | warehouse_floor, container_yard |
| keycap / calculator key / numbered tile (O-47) | square block | legend on any hue | 0.005–0.02 | rides carrier | `block` + `decal_print` | desk, game_board |
| 7-segment / LED-matrix digit (O-52 countdown, O-29 totals, O-22 moves) | emissive panel | red/green/amber | 0.02–0.50 | recolour, count | emissive `decal_print` | kitchen_timer, scoreboard, traffic_signal |
| chalk / marker text (captions, "TOO FAR", "Solved") | ground mark, progressive | white on black / black on white | 0.03–0.30 | appearing (drawn) | `decal_print` | blackboard, whiteboard, pavement |
| jersey / bib number | fabric | black/white on colour | 0.15–0.25 | rides carrier | `decal_print` | sports_field |

### 2.12 `dot` — 6 elements: scattered points (hundreds in G-136), route dots (O-39), pivots, peak markers

| object | footprint | colour | size m | overlap | build | environments |
|---|---|---|---|---|---|---|
| push-pin / map-pin head | dot 1.0 | head · 1.0 · matte any hue | Ø 0.008–0.012 | forbid | param | corkboard, wall_map, desk |
| bead / pea / lentil / sprinkle | dot 0.95 | matte any hue (food: limited) | Ø 0.003–0.010 | forbid | param sphere | tray, baking_tray, craft_table |
| marble / ball bearing | dot 1.0 | marble any hue gloss; bearing achromatic free | Ø 0.010–0.016 | forbid | `ball` | tray, dining_table, workbench |
| golf ball | dot/disc 1.0 | white/yellow/orange matte | Ø 0.043 | forbid | `ball` | putting_green, lawn, driving_range |
| painted / sticker dot | dot mark 1.0 | any hue | Ø 0.005–0.020 | mark | `decal_paint` | paper_sheet, whiteboard, floor |
| LED pixel / fairy light / cat's-eye | dot emissive 1.0 | any hue; appear (O-39 route) | Ø 0.003–0.030 | penetrable | emissive | dark_floor, board, road (cat's-eye) |
| pebble (painted) | dot/disc 0.85 | matte any hue when painted | Ø 0.01–0.05 | forbid | param | garden_path, tray, beach_sand |

### 2.13 Union elements → object **kits** (one material, several shapes, one thickness)

| kit key | members (shape → object) | sizes | colour | overlap | environments |
|---|---|---|---|---|---|
| `wooden_block_kit` | disc → wooden disc, square → flat square block, triangle → tri block, polygon → hex/star block, rect → plank | discrete 3–4 | paint any hue matte | stack, forbid overlap | playmat, kids_table, carpet_floor |
| `foam_cutout_kit` | any outline → foam/felt/paper cut-out | **continuous** | matte any hue, pastel native | stack | craft_table, felt_board, whiteboard, desk |
| `cookie_kit` | disc/square/star/heart/triangle → iced biscuit | discrete 2–3 | icing any hue satin; dough free | stack | baking_tray, cafe_table |
| `sign_blank_kit` | disc/triangle/diamond/square/octagon → blank coloured sign face | fixed 0.6–0.9 | solid hue matte | forbid | sign_yard, depot, parking_lot |
| `gobo_light_kit` | any → projected light shape | continuous | any hue; morph/recolour/appear; overlap additive (O-16) | penetrable | dark_floor, stage, light_table |
| `paver_kit` | disc → stepping stone, square/hex → paver, rect → kerb stone | discrete 0.3–0.6 | grey/beige/terracotta (free) | static | garden_path, patio |
| `magnet_sticker_kit` | any → foam sticker / fridge magnet | discrete 0.02–0.10 | matte any hue | stack | whiteboard, fridge_door (S), desk |
| `cushion_kit` | disc → pouffe, square → cushion, triangle → wedge cushion | discrete 0.4–0.6 | fabric any hue matte | stack | living_room_floor, kids_room, gym_floor |

**Counts (rows in §2.1–2.13):** 113 objects + 8 kits = 121 entries across 13 classes
(disc 12, square 10, rect 11, triangle 9, polygon 9, ring 10, region 9, line 11, arrow 8,
grid 9, text 8, dot 7, kits 8). 118 are `param` (sphere / cylinder / lathe / bevelled box /
prism / torus / sweep / decal — the existing archetype builders given real dimensions);
**3 need a mesh asset**: car, bus/van, animal-face plush (the plush has a param fallback: a
decal on a cushion). The 3 models on the PVC are not in `asset_index.json` (it indexes
hdri/pbr/textures only); v2 treats the model library as empty.

## 3. `kind` × role/dynamics — what each kind can honestly do

| kind | translate | rotate | scale (morphing) | recolour | appear | vanish | overlap | typical roles |
|---|---|---|---|---|---|---|---|---|
| **solid** (ball, block, car, crate) | yes | axial/front rules (§4) | **no** | only via a coloured **light overlay** or an `emissive_device` variant (O-24 fallen-domino red = LED-lit tile) | drop-in from off-frame only, never fade | roll/slide off-frame or into a pocket only | **forbid** | mover, static |
| **flat_item** (card, coaster, tile, cut-out, book, post-it) | yes (slide) | axial | no | no | slide-in from off-frame | slide-out | **stack** — paint order = z-order, so G-140 "which is on top" becomes physically true | mover, static, structure |
| **mark** (paint, tape, chalk, print) | no | no | drawn progressively (`appearing`, "traced along the edge") | no | drawn | never (erasing occludes) | penetrable | annotation_answer, annotation_info, structure, text_label |
| **light** (spot, gobo, LED ring, laser line) | yes | yes | **yes** (iris) | **yes** | **yes** (fade-in = dimmer) | **yes** | **penetrable**, additive on overlap (O-16 lighter merge) | appearing, vanishing, morphing, recolouring, annotation_answer |
| **fluid** (puddle, dyed liquid, pigment) | flows | — | grows | mixes (O-2 subtractive, pigment) | pours in | absorbed (O-31 eater, O-29 clusters) | **merge** | morphing, vanishing, recolouring |
| **emissive_device** (lamp, traffic light, screen, 7-seg) | no | no | no | **yes** | on | off | — | recolouring, annotation_info, text |
| **structure** (walls, rails, grout, shelving) | no | no | no | no (`contrast_adjusted` allowed) | no | no | — | structure, background |

Compiler rule: a `keep_hue` element whose state shows `scale`, `recolour`, `appear` (birth > 0
with no entry from the frame edge) or `vanish` (death < last frame, not at the edge), or whose
mask intersects another element's mask on any frame, **cannot bind a `solid`**; it takes the
same shape from `light`, `fluid`, `flat_item` (stack only) or `mark`. This is a mechanical
check on the state, not a card author's judgement. From the cards alone, 68 of the 331
answer-bearing elements trigger it by role (33 appearing + 14 vanishing + 12 morphing +
9 recolouring); the overlap trigger needs the state masks and is not counted here.

## 4. Heading — what to do with the state's `angle` and the track's velocity

The state's `angle` is a PCA orientation (`orientation_deg`) for non-rigid tracks and a fitted
rotation for rigid ones; the engine measures its handedness (`rotation_sign`) and applies
`angle − ref_angle` about the footprint centre. A **disc's angle is noise** and must never rotate
an object; a rect's angle is real.

| heading | rule | objects |
|---|---|---|
| `none` | ignore `angle`; no spin (a numbered ball would change colour share per frame — solids only) | balls, pucks, coins, lids, plates, rings, dots, light pools |
| `axial` | long axis follows `angle` when the state's `shape_class` ∈ {rect, polygon, triangle, arrow}; for disc-class states use the initial pose from the card (`pose_deg`) and hold it | books, dominoes, bricks, crates, blocks, cut-outs, signs |
| `front` | heading = direction of the smoothed velocity (±3 frames); when the velocity turns by > 30° between samples the object must have `turn_in_place`, else the binding is refused | cars, buses, toy cars, animal faces, dart |
| `turn_in_place` | as `front`, but the heading may snap in one frame; grid movers (4-neighbour, G-13/15/16/18/41/45/47) are legal | robot vacuum, round robot, hovercraft toy |

Grid-path movers therefore bind `none` or `turn_in_place` objects only; a car is legal for
straight-line movers (G-24, G-8, G-1-class slides) and for side-view families.

## 5. Scale — the anchor rule (replaces "height_rule")

Each domain names one answer-bearing element as `scale_anchor`. With `footprint_px` its median
short side in the state and `size_m.nominal` its object's size, the domain's
`metres_per_px = size_m / footprint_px` and the real frame short side is `frame_m = metres_per_px
× min(W, H)`. The binding is valid only when `frame_m` lies inside **both** the object's
`frame_m` range and the environment's `frame_m` range (environment section). Everything else in
the world is then built at real size: PBR `tile_world` becomes `tile_m / metres_per_px / k`,
dressing and cue items take their own `size_m`, and camera height/focal follow from `frame_m`.

Worked examples on real footprints from the cards: G-16's 50 px agent as a billiard ball →
`frame_m` 1.17 m (a pool table, legal); as a bowling ball → 4.3 m (a lane is 1.05 m wide —
refused; bowling_lane declares 0.9–1.2 m); G-41's 125 px agent as a robot vacuum (0.33 m) →
2.7 m of floor with 0.68 m cells (a warehouse pick zone, legal); G-131's 21–81 px pieces need a
`continuous` kit (foam_cutout_kit at 0.03–0.12 m on a 1.5 m craft table). `height_ratio` is
checked against the camera: answer-bearing objects at `oblique_low` need `height_ratio ≤ 1.2`
(IoU ≥ 0.80 at 12°); pegs, bollards, standing bottles are `top_down`-only.

## 6. Contrast carrier — the answer-mark rule

Every element with `role ∈ {annotation_answer, annotation_info}` and a mark-class shape (ring,
line, polyline, curve, arrow, dot), and every `text_label` that is answer-bearing, binds only an
object whose `colour.contrast_carrier ≠ none`: `rim` (a 1–2 stroke-width band in the opposite
lightness — white keyline on a dark ground, near-black keyline on a pale one, chosen per mark
from the ground's measured L*), `band` (alternating segments, life-buoy / hazard style),
`plate` (an opaque backing card under the mark). The carrier is part of the object's geometry
and inherits the element's `pass_index` so the ID pass still sees one mark. This is the lever
the measured outcome names; a ring that relies on the ground stays at the ~55 % per-mark rate.

## 7. Schemas

### 7.1 Object descriptor — `configs/bench500/objects/<key>.json`, schema `bench500-object/v1`

```jsonc
{
  "schema": "bench500-object/v1",
  "key": "billiard_ball",                       // [a-z0-9_], unique across the registry
  "name": "billiard ball",
  "kind": "solid",                              // solid | flat_item | mark | light | fluid | emissive_device | structure
  "footprint": {                                // silhouette class per camera; null = unusable from that camera
    "top_down":    {"class": "disc", "iou": 0.98, "aspect": [1.0, 1.0]},
    "oblique_low": {"class": "disc", "iou": 0.95, "aspect": [1.0, 1.05]},
    "side":        {"class": "disc", "iou": 0.98, "aspect": [1.0, 1.0]}
  },
  "size_m": {"axis": "diameter", "nominal": 0.057, "min": 0.052, "max": 0.061,
             "variability": "fixed"},           // fixed | discrete | continuous (+ "values": [...] for discrete)
  "height_ratio": 1.0,                          // height / footprint short side
  "build": {"kind": "param", "archetype": "ball",
            "recipe": "uv sphere r=size/2, 48 seg; no number spot; material rr.mat_principled"},
  "colour": {
    "colourable": true, "region": "shell",
    "visible_fraction": {"top_down": 0.95, "oblique_low": 0.93, "side": 0.95},
    "finish": "gloss",                          // matte | satin | gloss
    "highlight_fraction": 0.05, "metallic": 0.0,
    "hues": "any",                              // any | achromatic | [[h0, h1], ...] degrees
    "white_ok": true, "black_ok": true, "pastel_ok": true,
    "contrast_carrier": "none"                  // none | rim | band | plate
  },
  "heading": "none", "symmetry": 0, "rolls": true,   // none | axial | front | turn_in_place; fold of the silhouette
  "dynamics": {"translate": true, "rotate": "invisible", "scale": false, "recolour": false,
               "appear": "edge_only", "vanish": "edge_or_pocket", "overlap": "forbid", "stack": false},
  "roles_ok": ["mover", "static"],
  "envs": ["billiard_table", "snooker_table", "pub_table", "felt_mat", "carpet_floor"],
  "frame_m": [0.5, 3.0],                        // plausible real frame short side
  "provenance": {"source": "param", "licence": null, "url": null, "author": null,
                 "sha256": null, "fetched": null, "modified": ""},
  "notes": ""
}
```

A **kit** is the same file with `"kind": "kit"`, `"members": {"disc": "wooden_disc", "square":
"wooden_square", ...}` (member keys are objects), shared `colour`, `size_m`, `envs`; the compiler
resolves the member from each bound layer's `shape_class`.

### 7.2 Card v2 `element_map` entry (`bench500-card/v2`)

```jsonc
{"element": "e_agent_orange", "object": "billiard_ball",     // or "kit": "wooden_block_kit"
 "colour_rule": "keep_hue",                                  // unchanged vocabulary
 "overrides": {"colour.finish": "matte"},                    // dotted paths into the descriptor, validated
 "pose_deg": 0.0,                                            // axial objects on disc-class states
 "scale_anchor": true}                                       // exactly one true per domain
```

`archetype`, `height_rule`, `material_hint`, `description` leave the card: the object carries
them. `description` survives only as `notes`. The domain gains `metres_per_px` and `frame_m`
(computed, written into the plan), and `env` (a key from the environment registry).

### 7.3 Compiler checks (all mechanical; a failure refuses the binding, never silently downgrades)

1. `state.shape_class` ∈ `object.footprint[domain.camera].class` (unions resolve per layer; a kit must cover every class the union names).
2. `footprint.iou ≥ 0.80` for answer-bearing, `≥ 0.60` otherwise.
3. `frame_m` (from the scale anchor) ∈ `object.frame_m` ∩ `env.frame_m` for **every** bound object, and each object's `size_m` range contains `footprint_px × metres_per_px` (size `variability` must admit the spread of sizes the state shows for that element).
4. `keep_hue` / `keep_exact`: `colourable`, `visible_fraction[camera] ≥ 0.6`, `finish ≠ gloss` unless `highlight_fraction ≤ 0.10`, target hue ∈ `hues`, achromatic targets need `white_ok`/`black_ok`.
5. Dynamics: the state's per-element facts (area change > 10 %, `recolour` event, birth/death away from the frame edge, mask intersection with another element) must each be allowed by `object.dynamics`.
6. Heading (§4) against the smoothed velocity; `height_ratio ≤ 1.2` at `oblique_low` for answer-bearing objects.
7. Marks: `contrast_carrier ≠ none` for the roles in §6.
8. `pass_index`: every part the build emits (carrier band, backing plate, studs, emissive plane) is tagged with the element's index — the ID pass must still resolve every answer-bearing element to one mask.

## 8. Sourcing and provenance

| source | licence | use | record |
|---|---|---|---|
| parametric (Blender primitives, lathe profiles, sweeps) | n/a | default for 104 of 108 entries | `provenance.source = "param"` + recipe |
| Poly Haven models, ambientCG 3D, Kenney, Quaternius | CC0 | cars (Kenney car kit), crates, pallets, cones, plush fallbacks | `source`, `url`, `sha256`, `fetched` |
| Sketchfab / Objaverse **filtered to CC0 / CC-BY** | CC0 / CC-BY 4.0 | bus/van, animal plush | plus `author` + attribution line (CC-BY) |
| BlenderKit | **CC0 tier only** | props | as above |
| GSO | CC-BY 4.0, no PBR (baked lighting) | small props only, never answer-bearing | `modified: "delit"` |
| blocked | ABO (BY-NC), ShapeNet, Meta DTC, HSSD, Toys4K, the `textures/` folder (image-model generated) | — | — |

Every `model` object must be re-measured after import: `size_m` from its bounding box,
`footprint.iou` by rendering the ID pass top-down and comparing with the class primitive at equal
area, `colour.visible_fraction` by counting the pixels of the coloured material in that pass.
Numbers in §2 for `model` rows are catalogue values until then.

## 9. Conflicts and risks for the other sections

- **Scale anchor** is new plan state (`metres_per_px`, `frame_m`); the plan compiler and the
  environment registry must both carry `frame_m` ranges, or §5's check cannot run.
- **`height_rule`, `archetype`, `material_hint` leave the card**; anything that reads them from
  cards (validate_cards, compile_plans, the domain registry's 644 entries) needs the v2 path.
- **`light` kind depends on `presentation.mark` emissive ink already in the engine**; projected
  shapes on a bright ground are weak — `light` objects need a dark ground (L* < 30) and the
  environment section must expose which environments are dark-ground.
- **Recolouring solids** (O-24 fallen domino, O-21 panels, O-54 toggle, O-52 signal) are the
  one place §3 has no clean solid answer: the choice is an `emissive_device` variant (LED-lit
  tile) or a light overlay, and it is a per-family owner call.
- Placement error read identically across worlds (a plan-geometry defect): nothing in this
  vocabulary can move it, and a §7.3-clean binding will still fail placement until it is fixed.
