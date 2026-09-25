# Real-v2 — environment catalogue

**Section:** environments (the "parking lot, billiards table, whichever is appropriate" half of the
owner's brief). **Written 2026-09-16** against `bench500-blender-interfaces.md`, the measured
outcome in `bench500-reseed-constraints.md`, the 100 cards, `archetypes.py`, `engine_geometry.py`,
`gate_render.py`, `presentation.CUE_ITEMS` and `asset_index.json` (25 HDRIs and 65 PBR sets are
indexed; the PVC root's extra HDRIs and its three models are **not** — run `asset_index.py` before
compiling; nothing below depends on those three models).

An environment is a **scene template**: a play surface the recovered state is laid on, a frame kit
of built structures at the play-area edge, props and wear beyond it, a lighting recipe, the cameras
it supports, the object classes that belong on it, and a mechanism that moves objects without hands.
It replaces the card's free-text `world / setting / ground / dressing / affordance` and the noun-keyed
`world_cue.kind` with a registry entry the compiler resolves (§5). State extraction, binding,
presentation and the gates are untouched.

## 1. What the measurements force on every environment

| # | rule (measured) | how the catalogue meets it |
|---|---|---|
| R1 | ground far from every mark in L*, near-neutral; mid-grey failed at ΔL* 5.9 / ΔE00 24.5 "just under"; per-mark clearing must reach ~95 % because the gate takes the MIN over ~6 marks | every surface comes in two classes only — **D: L* ≤ 20**, **P: L* ≥ 85**, chroma ≤ 6 (tighter than 30/75: at L* 20 every mark ≥ L* 50 clears by ≥ 30, at L* 85 every mark ≤ 55 does). The registry passes numeric `value_target_l`, never a value word (`charcoal` → 24, `dark` → 26 are inside the failed band). A mixed palette takes the class holding more mark area; the rest is the `presentation` halo lever, not another domain |
| R2 | texture finer than the thinnest mark (gravel at star-arm scale failed) | each surface names a scan without `stripes`/`fine_noise` hazards **and** `m_per_unit`, so `tile_world = tile_m / m_per_unit` is fixed; no seams, grout, planks, studs or printed grids inside the play area unless they realise a structure layer the state has (§5 `structure_bindings`) |
| R3 | matte answers, neutral white light, no coloured bounce | keys 4500–6000 K; warm maps (`lythwood_lounge`, `theater_01`) never light a colour family; frame-kit colours ≤ 25 % saturation; a chromatic prop within 20° of an answer hue is desaturated (existing `cue_colour`) or dropped |
| R4 | use the card's `view`; no oblique in a top-down family | each environment lists its cameras; a top-down family gets `top_down` or `oblique_low` ≤ 12° only as the card allows |
| R5 | nothing inside the play area but the answer; no props, covers, shadows, reflections crossing it | frame kits start at `CUE_GAP` beyond the rim / play area + 0.3; keys ≥ 50° elevation, tall props down-sun only (§3); roughness ≥ 0.45 inside the play area; **side views: the backdrop IS the play surface** (the gates sample it around every mark), so it obeys R1/R2 and carries no hooks, tiles or shelves — identity lives in the floor slab (bottom margin) and the side margins |
| R6 | static means static | no water, wind, flicker, moving lamps; belts and conveyors are built stopped — the state moves objects |
| — | the last pass gave "flat diagrams executed in real materials" | identity from **relief at the play edge** (rail, kerb, gutter, lip 0.08–0.45 high), **two signature-silhouette props** per environment, an edge-to-centre wear gradient, and a surround of a different material under the table/floor — all outside the play area; frame-kit paint always takes the opposite class to the surface (pale lines on D, dark on P) |

Placement error is a plan-geometry defect (identical across worlds) and is out of scope here.

## 2. Master table

`m/unit` = metres per world unit (play area ≈ 8.2 units wide at coverage 0.82, ≈ 1.1 units of margin
per side). `→ L*` = the compiler's lightness scaling of that scan (tint gain ≤ ×2 — a scan more than
one stop from its class is replaced by a flat colour + `variation` ≤ 0.05, sub-pixel by construction).
Cameras T = top_down, O = oblique_low, S = side. HDRI hints are stems of the 25 indexed maps.

| id | place | m/unit | surface D (L* ≤ 20) | surface P (L* ≥ 85) | cams | HDRI hint | hands-free mechanism |
|---|---|---:|---|---|---|---|---|
| E01 `parking_lot` | surface car park; indoor deck level as the P variant | 2.5 | Asphalt025C → 14 | Concrete034 → 86 (painted deck) | T O | construction_yard, overcast_industrial_courtyard; parking_garage (deck) | automated valet (cars self-drive), robot dollies, car turntable |
| E02 `road_intersection` | four-way crossroads | 3.0 | Asphalt025C road region | Concrete034 corners → 86 | T O | overcast_industrial_courtyard, docklands_01 | signal controller; vehicles drive |
| E03 `warehouse_floor` | distribution-centre floor | 1.5 | Plastic012A → 15 | Concrete034 → 86 | T O | empty_warehouse_01, storeroom | AGVs, omni-wheel sorter cells, roller conveyor |
| E04 `conveyor_deck` | factory belt / roller deck | 0.6 | Rubber001 belt 11 | flat white PU belt 88 | T O | storeroom, gear_store | belt index, pneumatic pusher, diverter, gantry shroud |
| E05 `gym_court` | sports-hall floor | 1.6 | RubberTiles 13 | flat grey sports vinyl 86 | T O | school_hall, squash_court | floor robots, tilt frame, ball launcher |
| E06 `ice_rink` | indoor rink / curling sheet | 1.6 | — | Plaster001 → 90, rough 0.35 | T O | circus_arena, squash_court | stones/pucks glide on the melt film; rink robot |
| E07 `sandbox` | timber-framed sand pit | 0.5 | — | pale fine sand (fetch, §6) 86 | T O | farmland_overcast, alps_field | magnet carriage under the pit; toy excavator |
| E08 `garden_path` | patio and lawn edge | 0.8 | Rock035 10, rough 0.7 | Plaster001 → 88 | T O | eilenriede_labyrinth, citrus_orchard | garden rover / mower; gravity on steps |
| E09 `hedge_maze` | box hedges, gravel corridors | 1.0 | — | flat hoggin 84 | T O | eilenriede_labyrinth, glasshouse_interior | visitor robot; hedges ARE the wall layer |
| E10 `billiards_table` | pool table bed | 0.3 | Fabric049 → 18 | flat ivory felt 90 + Fabric049 normal | T O | billiard_hall, abandoned_games_room_02 | cue strike (before f0), robotic cue bridge, under-slate magnet |
| E11 `air_hockey_table` | air table | 0.25 | Plastic012A → 15 | flat white top 92 | T O | abandoned_games_room_02, gear_store | air film glide, puck launcher, goal return |
| E12 `bowling_lane` | lane and pin deck | 0.35 | flat black glow lane 12 | flat synthetic maple 82, chroma 6 | T O S | abandoned_games_room_02 | ball roll (launch + gravity), pinsetter, sweep bar |
| E13 `chessboard` | tournament vinyl board (grid families only) | 0.06 | squares 12 / 24 | squares 90 / 80 | T O | school_hall, lythwood_lounge* | self-moving magnetic board; robot arm parked |
| E14 `game_mat` | neoprene tabletop mat | 0.12 | Fabric029 11 | Paper001 → 92 | T O | lythwood_lounge*, art_studio | under-table magnet, dice tower, spring launcher |
| E15 `rc_carpet_track` | indoor RC track | 0.8 | Carpet012 → 18 | flat pale carpet 88 | T O | empty_warehouse_01, school_hall | RC cars drive; pipe barriers reflect |
| E16 `lego_table` | baseplate on a child's table | 0.04 | black tile plate 12 | white tile plate 92 | T O S | school_hall, lythwood_lounge* | toy gantry crane, sliding plate, tilt |
| E17 `kitchen_counter` | worktop | 0.15 | Marble006 11, rough 0.6 (honed) | flat quartz 88 | T O S | hospital_room_2, leadenhall_market | lazy susan, sushi belt, tilted tray, robot arm |
| E18 `dining_table` | single-slab wooden table | 0.2 | Wood0xx → 18 | Wood0xx → 85 | T O S | lythwood_lounge*, school_hall | under-table magnet, wind-up toy, tilt |
| E19 `workbench` | bench mat | 0.15 | Rubber004 18 | flat birch ply 86, chroma 8 | T O S | storeroom, gear_store | XY gantry, magnetic chuck, pneumatic pusher |
| E20 `classroom_desk` | laminate desk | 0.12 | Plastic012A → 15 | Paper001 → 92 | T O S | school_hall | hidden magnet, wind-up toy, book ramp |
| E21 `craft_table` | cutting mat / drafting board | 0.12 | flat black mat 14 | flat white board 92 | T O | art_studio | plotter gantry, light table |
| E22 `electronics_bench` | ESD mat | 0.08 | flat grey ESD mat 20, chroma 3 | flat white ESD mat 88 | T O | vintage_measuring_lab, gear_store | pick-and-place gantry, vibratory feeder, LEDs |
| E23 `lab_bench` | resin bench | 0.12 | Plastic012A → 15, rough 0.55 | flat white phenolic 90 | T O S | vintage_measuring_lab, hospital_room_2 | magnetic stirrer, XY stage, liquid handler, base valve |
| E24 `optics_darkroom` | black bench, dark wall | 0.12 | wall Fabric049 → 20; bench Rubber001 | — | S T | vintage_measuring_lab (0.3) | laser fires; motorised rotation stage |
| E25 `bookshelf` | shelf run | 0.15 | dark oak shelf 20 | painted shelf 90 | S T | lythwood_lounge*, school_hall | shelf pusher rail, library cart, hidden magnet |
| E26 `shop_shelf` | gondola shelf | 0.2 | flat dark slatwall shelf 18 | flat white shelf 92 | T O S | leadenhall_market, gear_store | gravity-feed pusher trays, restocking robot |
| E27 `hospital_floor` | ward / corridor vinyl | 1.2 | flat charcoal vinyl 18 | flat pale vinyl 86 | T O | hospital_room_2 | autonomous supply cart, bed mover |
| E28 `museum_plinth` | gallery plinth top | 0.15 | flat black plinth 10 | Plaster001 → 90 | T O S | art_studio, leadenhall_market | display turntable, exhibit sequencer |
| E29 `theatre_stage` | black stage deck | 1.2 | flat matte black deck 8 | — | T O S | circus_arena, theater_01* graded | scenery wagons, revolve, fly bars |

`*` warm map: only for families with no colour-bearing answer; else the neutral alternative in the
row. `Wood0xx` = whichever of Wood028/048/051/062/067 indexes without `stripes` and with
`fine_contrast` < 18 (Planks012 is banned as a surface: stripes 14.5 / 0.95).

## 3. Lighting recipe (shared)

- **Indoor:** HDRI at `strength_suggested` plus one rectangular key of 4500–5500 K over the play area (2 × 1 units at
  6 high for table scale, 6 × 3 at 12 for floor scale), elevation ≥ 60° — a 0.12 rail casts ≤ 0.07, inside the 0.3
  clearance.
- **Outdoor (E01 outdoor, E02, E07–E09):** sun only from an outdoor non-overcast map (`sun_for`), azimuth aligned to
  the map's key, elevation raised to ≥ 50°. **Tall props (> 0.3) stand only down-sun** (the side the map's
  `key_azimuth_deg` points away from) and ≥ 1.0 beyond the play area; kerbs, lines, wheel stops (≤ 0.12) anywhere.
  Overcast maps need neither sun nor the side rule.
- **Time of day** is a look: night (E01, E29) keeps the neutral key and swaps the map (`dikhololo_night`); never
  sodium/tungsten on a colour family.
- **Bounce:** surrounds and frame kits ≤ 25 % saturation; `Grass001/004` (chroma > 10) only beyond the frame kit,
  never as a surface.

## 4. Per-environment blocks

`NEW` marks a primitive kind `cue_primitives` does not have yet (§5). Frame-kit items sit on the
board rim (`on: board`) or on the surround/ground beyond it (`on: surround`) — see §5, the engine
today puts every cue on the surround. All heights and widths in world units.

### E01 `parking_lot` — 2.5 m/unit · T O · open ground
- **Surface.** D outdoor: Asphalt025C → L* 14, tile 1.1 m → `tile_world` 0.44. P: an indoor deck level, Concrete034 →
  86 (×1.4, chroma 2), `parking_garage`, zenith key (no side rule). Bay lines inside the play area only when a grid
  layer binds them (G-13/15/16/18/41, O-36: cell → bay 2.4 × 4.8 m).
- **Frame kit + wear.** kerb (edge_strip top+bottom, w 0.16, h 0.10, Concrete034); bay ticks along left/right (NEW
  `ticks`, w 0.05, pitch 0.96, L* 80); wheel stops (box 0.7 × 0.15 × 0.06 ×4 on the top kerb); bollards (peg r 0.06 h
  0.45, corners); one parked car per side margin ≥ 1.0 out (`make_car`, 0.72 × 1.8); Grass004 verge past the kerb;
  oil-stain and crack decals (chroma 0, margin only); faded tick ends. O: the far car row and verge enter the frame
  top. Deck variant: columns (box 0.4 × 0.4 × 3.0, two per long side ≥ 1.0 out) with a hazard band L* 70 chroma 25
  (dropped for yellow/orange answers); car turntable (plate r 2.2 flush) only when a rotating region binds it;
  drainage channel (NEW `channel`) along the bottom margin; tyre-scuff arcs (chroma 0); O: columns + soffit.
- **Objects · motion.** cars, vans, motorcycles, robot dollies, trolleys, luggage carts, cones, tote robots · straight
  translate, turn in place, drive in/out (appear/vanish), rotation about a point (turntable). Not bounce (E15).
- **Build.** procedural + {Asphalt025C, Concrete034, Grass004}; models none.

### E02 `road_intersection` — 3.0 m/unit · T O · open ground
- **Surface.** the state's road region (O-52 `e_road`, else a plain cross) Asphalt025C → 14; corners Concrete034 → 86
  pavements with a kerb step (edge_strip along the region edge, h 0.12). Class per family: marks on the road → pale,
  on the corners → dark.
- **Frame kit + wear.** zebra bars at each arm's margin end (stripe `dashes`, L* 85); a traffic island (slab 1.0 ×
  0.4, h 0.10); a parked car in one corner margin; a street lamp (peg r 0.05 h 3.0, down-sun); a drain grate (NEW
  `channel` 0.4) at a kerb; sub-threshold asphalt patches.
- **Objects · motion.** cars, buses, delivery robots, signals (`emissive_light`), countdown boards (`decal_print`),
  cones · recolour, digit countdown, translate along arms, appear/vanish at edges.
- **Build.** procedural + {Asphalt025C, Concrete034}; models none.

### E03 `warehouse_floor` — 1.5 m/unit · T O · open ground
- **Surface.** D Plastic012A epoxy → 15, rough 0.5; P Concrete034 sealed → 86. Cell lines only for grid families;
  racking realises the wall layer for maze families (`wall_strip` → upright pairs + beams, 0.35 × footprint high per
  the canyon rule).
- **Frame kit + wear.** rack uprights + beam (peg r 0.05 h 2.5 + rod) along one long margin ≥ 1.0 out; pallet stack
  (box 1.2 × 1.0 × 0.15 ×3) in a corner; `pallet_tape` hazard stripe (desaturated near yellow answers); e-stop
  pedestal (peg + box); forklift tyre marks; a floor drain; rack-foot dust. O: the rack rises into the frame top.
- **Objects · motion.** totes, cartons, pallets, AGVs, drums, crates; forklifts margin-only · translate, sort into
  cells, conveyor in/out, occlusion by a passing gantry shroud (G-21).
- **Build.** procedural + {Plastic012A, Concrete034}; optional Poly Haven `plastic_crate_01`, `cardboard_box_01`,
  `wooden_crate_01` (CC0, verified in `natural-domain-methods.md` §3.2).

### E04 `conveyor_deck` — 0.6 m/unit · T O · board h 0.4 on Concrete033
- **Surface.** D Rubber001 belt 11, rough 0.8; P white PU belt flat 88, rough 0.5. The belt is stopped; rollers only
  in the margins.
- **Frame kit + wear.** side rails (edge_strip left+right `on: board`, w 0.12, h 0.18, Metal046B satin); roller banks
  (NEW `roller_bank` ×6 rods r 0.06 along top/bottom); guard post + e-stop box; photo-eye bracket (box) on a rail;
  frayed belt edge; scuffed rail paint; a control cabinet beyond.
- **Objects · motion.** cartons, pucks, bottles, jars, machined parts, PCBs (tiles) · pusher / diverter translate,
  lane sorting, shroud occlusion, turntable-segment rotation, inspection lamps.
- **Build.** procedural + {Rubber001, Metal046B, Concrete033}; models none.

### E05 `gym_court` — 1.6 m/unit · T O · open ground
- **Surface.** D RubberTiles 13; P flat pale-grey sports vinyl 86 + `variation` 0.03. No court line crosses the play
  area.
- **Frame kit + wear.** `court_lines` (existing, all sides; opposite class to the surface); bench edge (slab 1.8 ×
  0.35 h 0.4, Wood0xx, bottom); ball rack (box + 3 balls, corner); cones (NEW `cone` r 0.15 h 0.3, chroma 20, dropped
  for orange/red answers); scuff arcs, tape-residue rectangles (ΔL* 5); wall bars in the O reveal.
- **Objects · motion.** balls, pucks, cones, mats (tiles), hoops (`ring_hoop`), ropes (`rope_line`), training robots ·
  rolling, curved paths, sorting, counting. Bounce families go to E10/E11/E15.
- **Build.** procedural + {RubberTiles}; models none.

### E06 `ice_rink` — 1.6 m/unit · T O · open ground, P only
- **Surface.** Plaster001 → 90, roughness 0.35, cool tint chroma 4; skate scratches as a sub-pixel normal only. Ice003
  is not used (glossy, cyan, L* ≈ 38).
- **Frame kit + wear.** dasher boards (edge_strip all, w 0.10, h 1.0, L* 88) with a kick plate L* 75 chroma 20
  (dropped for yellow answers); a curling house partly in the margin (NEW `arc_marks`, desaturated); a goal (rods) in
  one end margin; snow shavings at the boards; resurfacer track (ΔL* 3); spectator rail in the O reveal.
- **Objects · motion.** curling stones (`stone_puck`), pucks, skate guards, cones, rink robot · glide + rest, reflect
  off boards, sorting, handle rotation.
- **Build.** procedural + {Plaster001}; models none.

### E07 `sandbox` — 0.5 m/unit · T O · board h 0.3 (the pit), P only
- **Surface.** pale fine sand (fetch — Snow011 is `fine_noise`, Ground033 chroma > 10) L* 86, roughness 0.9.
- **Frame kit + wear.** timber frame (edge_strip all `on: board` as the rim, w 0.25, h 0.12, Wood0xx L* 40 — mid is
  fine off-surface); bucket (cup r 0.3 h 0.35); spade (rod + slab); toy dump truck (boxes); rake-mark band (NEW
  `arc_marks`, straight) in the margin; Grass001 lawn beyond; spilled sand on the frame top.
- **Objects · motion.** marbles, toy cars, moulds (tiles), pebbles, shells, toy excavator · magnet slide, grooves
  (`groove`), dig-out appear, rest.
- **Build.** procedural + fetched sand set; models none.

### E08 `garden_path` — 0.8 m/unit · T O · open ground
- **Surface.** D Rock035 slate 10, roughness 0.7 (honed); P Plaster001 → 88 as pale limestone. PavingStones037 (L* 69,
  seamed) is margin-only.
- **Frame kit + wear.** `garden_edging`; terracotta pot (cup, chroma 20); Grass001 strip beyond the edging; watering
  can (cup + rod); stepping stones (plate ×3) in the margin; Infinigen moss tufts at the edging; a hose (`rope_line`)
  beyond; soil on the pot rim.
- **Objects · motion.** pots, balls, stones, garden robots, fruit, hedge blocks (`foliage` walls) · rolling on a
  slope, mower paths, sorting, growth (foliage appearing).
- **Build.** procedural + {Rock035, Plaster001, Grass001} + Infinigen; optional Poly Haven `potted_plant_01` (verify
  id).

### E09 `hedge_maze` — 1.0 m/unit · T, O ≤ 6° · open ground, P only
- **Surface.** compacted hoggin flat (222, 214, 200) L* 84, roughness 0.95, `variation` 0.05 (gravel scans are
  coarse). Wall layer → `foliage` boxwood (Infinigen) at 0.35 × footprint (canyon rule).
- **Frame kit + wear.** outer hedge run beyond the play area (foliage strip all sides, w 0.4); bench; signpost (peg +
  slab); lawn beyond; clipped-leaf litter and a damp band at the hedge feet. Key ≥ 60° so hedges cast ≤ 0.07; O above
  6° occludes corridors (the measured worst case).
- **Objects · motion.** visitor robot / mower (agent), keys and doors as planted colour markers on posts (G-45), pots,
  balls · path following, key pickup (vanish), door reach.
- **Build.** procedural + Infinigen hedge (BSD-3, baked); models none.

### E10 `billiards_table` — 0.3 m/unit · T O · board h 0.35 (slate + frame) on Carpet012
- **Surface.** D Fabric049 → 18, roughness 0.9 (tile 1.2 m / 0.3 = 4.0 units: weave sub-resolution); P ivory felt flat
  (232, 226, 214) L* 90 with Fabric049's normal only.
- **Frame kit + wear.** cushion (edge_strip all `on: board`, w 0.22, h 0.10, rubber (40, 38, 36)); rail (edge_strip
  all `on: board`, w 0.45, h 0.12, Wood0xx L* 22); 6 pockets (NEW `pocket`: leather torus r 0.3 + dark disc, corners +
  long-side midpoints); sight diamonds (plate ×3 per long rail, r 0.04, ivory); cue (rod along the bottom rail, l 6.5,
  r 0.05, maple + black butt); chalk cube (box 0.18, chroma 25, dropped for blue answers); chalk smudges near the head
  rail; rail-edge wear; a second table's corner in the O reveal (8° from the foot rail; the lamp bank enters).
- **Objects · motion.** billiard/snooker balls (`ball` + `mat_billiard_ball`), cue ball, chalk, coins/pucks, rack
  triangle (structure) · straight + reflect, curved (spin), rest, pot (vanish at a margin pocket for vanish-at-edge
  families).
- **Build.** procedural (board, 8 edge strips, 6 pocket assemblies, plates, rod, box) + {Fabric049, Carpet012,
  Wood0xx}; models none.

### E11 `air_hockey_table` — 0.25 m/unit · T O · board h 0.9 (cabinet)
- **Surface.** D Plastic012A → 15, roughness 0.5; P white top flat 92 (air holes are sub-pixel at this scale —
  omitted).
- **Frame kit + wear.** rail (edge_strip all `on: board`, w 0.18, h 0.12, (30, 30, 32)); goals (NEW `channel` 0.9 wide
  cut in the short-end rails); a mallet (cup r 0.3 h 0.15 + peg) per end margin; scoreboard box on one side; LED strip
  along the rail top (`emissive_light` rod, neutral white); puck scuff arcs; a coin panel beyond.
- **Objects · motion.** pucks, mallets, discs, coins · frictionless glide, reflect, rest, vanish into a goal.
- **Build.** procedural + {Plastic012A}; models none.

### E12 `bowling_lane` — 0.35 m/unit · T O S · board h 0.15 (lane bed)
- **Surface.** D black synthetic glow lane flat 12, roughness 0.45; P seamless synthetic maple flat (214, 200, 180) L*
  82 chroma 6 with a sub-pixel figure. No board seams are built. The play area's long axis is the lane.
- **Frame kit + wear.** gutters (NEW `channel` both long sides, w 0.45, depth 0.12, black); approach dots + range
  arrows only in the bottom margin (decal ×7); pin deck in the top margin (NEW `lathe` pins ×10, white with a red band
  → chroma 20); ball return (rod + cup) bottom-left; foul line (stripe `line`, bottom); oil sheen band (roughness 0.3)
  in the margin only; scuffed gutter caps; masking-unit edge in the O reveal. **S** for toppling families (O-24 pins:
  floor = deck, backdrop = dark masking unit, plain).
- **Objects · motion.** bowling balls, pins, skittles, cones, return trays · roll + rest, topple (side), reflect (a
  bumper rail replaces the gutter for bounce families), vanish into the pit.
- **Build.** procedural (flat surfaces, 12-point lathe pins); models none.

### E13 `chessboard` — 0.06 m/unit · T O · board h 0.05 on a Wood0xx table · grid families only
- **Surface.** the state lattice → the board's squares; D L* 12 / 24 (black/charcoal vinyl), P L* 90 / 80
  (cream/bone): both squares in one class so no solid piece meets a mid tone. Not for thin-mark families.
- **Frame kit + wear.** border band (edge_strip all `on: board`, w 0.3, flush) with rank/file decals; chess clock (box
  + 2 plates); captured pieces (`lathe` ×4) in a side margin; table edge beyond; fingerprint smudges (ΔL* 3); a
  felt-pad shadow under the clock.
- **Objects · motion.** chess pieces (lathe pawn/rook/bishop/queen/king, fetched knight), checkers, coins, tokens,
  dice · cell hops, capture (vanish), promotion (morph).
- **Build.** procedural squares + lathe pieces; Poly Haven `chess_set` (CC0, verify id) for the knight, else a
  stylised cut-profile lathe.

### E14 `game_mat` — 0.12 m/unit · T O · board h 0.01 (the mat) on Wood0xx
- **Surface.** D Fabric029 11; P Paper001 → 92 (a paper play sheet). Printed hex/grid only when a grid layer binds it.
- **Frame kit + wear.** dice tower (box 0.5 × 0.5 × 1.0, corner); two card decks (box ×2); a rulebook (box 1.2 × 0.9 ×
  0.08); a mug (cup) far margin; table edge; worn mat corners; a coaster ring beyond the mat.
- **Objects · motion.** meeples, tokens, dice, cards (tiles), dominoes, mahjong tiles, miniatures, coins · slide, hop,
  flip (recolour), stack, capture (vanish), sort.
- **Build.** procedural + {Fabric029, Paper001, Wood0xx}; models none.

### E15 `rc_carpet_track` — 0.8 m/unit · T O · open ground
- **Surface.** D Carpet012 → 18 (tile 0.9 m / 0.8 = 1.1 units, pile sub-resolution); P flat pale carpet 88 (Carpet004
  ×2 only reaches L* 72).
- **Frame kit + wear.** white pipe barriers (rod r 0.08 all sides, L* 90) — the reflecting boundary for bounce
  families binds `e_box_wall`-class structure; driver's stand (slab + pegs) top margin; lap-counter loop (thin rod)
  across a margin; cones; tyre-dust arcs (darker); a pit-table edge.
- **Objects · motion.** RC cars (`make_car` scaled), toy trucks, cones, batteries (blocks), robots · straight +
  reflect off pipes, turn, chase, rest, occlusion by a sweep bar.
- **Build.** procedural + {Carpet012}; models none.

### E16 `lego_table` — 0.04 m/unit · T O S · board h 0.03 on a pale laminate table
- **Surface.** D black LEGO tile plate flat 12 (studs covered by 2 × 2 tiles → smooth); P white tile plate 92. A
  studded baseplate (8 mm = 0.2 units = 20 px) only under solid-answer families (O-25, G-25-class), never under thin
  marks. **S**: backdrop = plain pale wall L* 88 (R5), floor = plate.
- **Frame kit + wear.** plate edge + table edge (edge_strip ×2); brick bin (box, corner) with loose bricks (`block`
  ×6, chroma 25); instruction booklet (box); the toy gantry crane's jib in the top margin (S); a crayon mark on the
  table beyond the plate.
- **Objects · motion.** bricks (`block` + `add_lego_studs` + `lego_material`), plates (tiles), minifig-scale vehicles,
  tyres (`ring_hoop`) · place/seat (side), slide, stack, rotate, appear (from the bin).
- **Build.** procedural (existing LEGO builders); models none.

### E17 `kitchen_counter` — 0.15 m/unit · T O S · board h 0.6 (worktop) on Tiles138
- **Surface.** D honed black granite: Marble006 (L* 11) with roughness forced 0.6 (the override kills the glossy
  hazard); P quartz flat (236, 232, 226) L* 88 + micro speckle (`variation` 0.04). **S**: backdrop = plain splashback
  in the same class (no tiles — R5), floor = worktop.
- **Frame kit + wear.** `counter_plate` (existing); chopping board (slab); knife block (box + rods); mug; crumbs
  (pebbles in the ground colour); a water ring (ΔL* 3); a cloth fold beyond.
- **Objects · motion.** fruit (`ball`), plates/coasters (`coin_token`), cutlery (`rod_rail`), jars, cups, cookies
  (discs), sugar cubes (blocks), spice tins (pegs), sushi plates · turntable rotation, belt translate, tilt roll,
  liquid level (S: O-75 cold-brew towers, G-273 jars), cooling-hood occlusion (G-21), thermochromic recolour.
- **Build.** procedural + {Marble006, Tiles138}; models none.

### E18 `dining_table` — 0.2 m/unit · T O S · board h 0.05 on a Planks012 floor (floor only)
- **Surface.** D Wood0xx → 18 (walnut); P Wood0xx → 85 (bleached ash); one slab, no seams. **S**: backdrop = plain
  wall L* 88, floor = table top.
- **Frame kit + wear.** `table_cup` (existing); placemat (tile 1.6 × 1.1, h 0.01, L* 40, corner); chair-back edge
  (slab + 2 pegs) bottom margin; fruit bowl (cup r 0.5 + 3 balls) for non-ball families; a heat ring; a sub-pixel
  knife scratch; crumbs beyond the placemat.
- **Objects · motion.** coins, dominoes (flat or standing), dice, cups, coasters, fruit, cards, candles (pegs), napkin
  rings (`ring_hoop`) · magnet slide, topple (S: O-24), roll, stack, flip.
- **Build.** procedural + {Wood0xx, Planks012 floor}; models none.

### E19 `workbench` — 0.15 m/unit · T O S · board h 0.08 on Concrete033
- **Surface.** D Rubber004 mat 18; P birch ply flat (222, 208, 184) L* 86 chroma 8. **S**: backdrop = plain painted
  wall in class (the pegboard with hooks lives only in the side margins), floor = bench top.
- **Frame kit + wear.** `workshop_rail` (existing); vice (boxes, corner); steel rule (slab 3.0 × 0.12 with tick
  decals); clamp (box + rod); spool (cylinder + torus); the overhead gantry rail across the top margin (S); swarf grit
  (pebbles); an oil stain; paint drips on the rail.
- **Objects · motion.** nuts/washers (`ring_hoop`), bolts (pegs), gears (discs), blocks, tiles, spools, crates, screw
  jars · gantry translate/lift (S: O-22 blocks world), chuck slide, pusher, indexing rotation, stacking.
- **Build.** procedural + {Rubber004, Concrete033}; optional Poly Haven `wooden_crate_01`.

### E20 `classroom_desk` — 0.12 m/unit · T O S · board h 0.04 on Tiles140
- **Surface.** D Plastic012A → 15 (charcoal laminate); P Paper001 → 92 (a white sheet taped to the desk; tape only in
  the margin band).
- **Frame kit + wear.** `desk_pencil` (existing); ruler (slab); eraser (box); pencil case (box); chair-back edge
  bottom margin; pencil-shaving flecks beyond the sheet.
- **Objects · motion.** counters, coins, dice, digit tiles (`decal_print` on card), crayons (rods), magnets, paper
  shapes (tiles), a teaching clock card (O-53) · hidden-magnet slide, hop, flip, stroke growth, clock-hand rotation,
  book-ramp roll (S).
- **Build.** procedural + {Plastic012A, Paper001, Tiles140}; models none.

### E21 `craft_table` — 0.12 m/unit · T O · board h 0.02 · the colour-family home
- **Surface.** D black self-healing cutting mat flat 14, roughness 0.8 (its grid omitted or bound to a grid layer); P
  white drafting board 92. Key 5000 K, `art_studio`.
- **Frame kit + wear.** `craft_mat` (existing); tape roll (`ring_hoop` r 0.4); paint pots (cups ×3, chroma ≤ 25,
  dropped for colour families); craft knife (rod + slab); plotter head parked in the top margin (box on a rod); paper
  offcuts (tiles) beyond; paint drips; a cut scar on the mat edge.
- **Objects · motion.** paper shapes (tiles), pigment swatches (`keep_exact` tiles — O-2/O-17), brushes, stencils
  (rings), buttons, beads · plotter slide, stroke growth, overlap (mixing), sort.
- **Build.** procedural; models none.

### E22 `electronics_bench` — 0.08 m/unit · T O · board h 0.02
- **Surface.** D grey ESD mat flat (48, 50, 52) L* 20, roughness 0.85; P white ESD mat 88. Blue and green ESD mats are
  not used (chroma).
- **Frame kit + wear.** `electronics_tray` (existing); pick-and-place head parked top margin (box + rod gantry);
  component reel (cylinder + torus); bench PSU (box + `decal_print` readout) in a side margin; solder flecks; a
  wrist-strap coil (`rope_line`); a scratched mat corner.
- **Objects · motion.** LEDs / indicators (`emissive_light`), 7-segment digits (`decal_print`), PCBs (tiles), chips
  (blocks), capacitors (pegs), DIP switches · LED recolour, digit counting, gantry slide, sequence lighting
  (O-37/O-54/G-51).
- **Build.** procedural; models none.

### E23 `lab_bench` — 0.12 m/unit · T O S · board h 0.05 on Tiles138
- **Surface.** D Plastic012A → 15 at roughness 0.55 (black resin look; Plastic006 is `flat` and L* ≈ 2); P white
  phenolic flat 90. **S**: backdrop = plain white lab wall, floor = bench.
- **Frame kit + wear.** `bench_beaker` (existing); pipette rack (box + pegs); lab notebook (box); magnetic stirrer
  (plate r 0.35 h 0.12) — the rotation mechanism when a rotating region binds it; cuvette row (glass blocks) in a
  margin; droplet spots (ΔL* 3); a tape label; a Bunsen beyond.
- **Objects · motion.** petri dishes (`coin_token`), beakers, tubes (pegs), cuvettes, sample tiles, vials, pucks, stir
  bars · XY-stage slide, stirrer rotation, liquid levels (S: O-75 standpipes, G-273 tanks as `liquid_fill` with a
  valve box at the base), indicator colour change.
- **Build.** procedural + {Plastic012A, Tiles138}; optional Poly Haven `industrial_microscope`, `bunsen_burner`,
  `chemistry_set` (CC0, verified).

### E24 `optics_darkroom` — 0.12 m/unit · S T · D only
- **Surface.** the vertical plane = matte dark wall Fabric049 → 20; floor slab = black bench Rubber001 11 with a
  breadboard hole grid (0.25 pitch) on the slab only. Beams need a dark field.
- **Frame kit + wear.** post + mount pairs (peg r 0.05 + box) in the side margins; laser housing (box 0.6 × 0.3 +
  aperture disc) at the beam origin; rotation stage (plate) under the glass block; a cable (`rope_line`); a
  caution-label decal. No dust motes (R6). `vintage_measuring_lab` at 0.3 with `back_light`.
- **Objects · motion.** beams (`beam`), glass blocks / prisms (`glass_block`), mirrors (thin slab, roughness 0.1,
  never as ground), lenses, lamps · beam growth, reflection, refraction, stage rotation, lamp on/off.
- **Build.** procedural (existing `add_optics_bench` idiom) + {Fabric049, Rubber001}; models none.

### E25 `bookshelf` — 0.15 m/unit · S T
- **Surface.** **S**: floor = shelf board (D dark oak flat 20, P painted flat 90), backdrop = plain back panel in the
  same class; **T**: the shelf board from above, shelf edge + label strip in the margin.
- **Frame kit + wear.** uprights (box) in the side margins; the shelf above (slab across the top margin, h 0.04);
  books in the side margins only (`book_template` ×8, chroma ≤ 25); a bookend (slab); a dust line at the back edge; a
  shelf-pin hole row on the uprights.
- **Objects · motion.** books (blocks), boxes, jars, vases (pegs), trophies, frames (tiles) · slide along the shelf,
  insert/remove (appear/vanish), reorder, stack.
- **Build.** procedural (`book_template`) + {Wood0xx}; optional Poly Haven `steel_frame_shelves_01` for a storeroom T
  variant.

### E26 `shop_shelf` — 0.2 m/unit · T O S · board h 0.03
- **Surface.** D flat dark-grey slatwall shelf 18; P white melamine shelf 92. **S**: shelves above and below in the
  margins, backdrop = plain back panel.
- **Frame kit + wear.** `market_crate` (existing); price rail (edge_strip bottom `on: board`, w 0.12, h 0.04, white)
  with label decals; pusher-tray divider (slab) per lane in the margin; a basket beyond; shelf-edge chips; sticker
  residue; a fallen label.
- **Objects · motion.** cans (pegs), jars, cartons (blocks), bottles, fruit, bread rolls, packets (tiles) ·
  gravity-feed advance, restock (appear), take (vanish), sort, count.
- **Build.** procedural; optional Poly Haven `wicker_basket_01`, `food_apple_01`, `lemon` (CC0).

### E27 `hospital_floor` — 1.2 m/unit · T O · open ground
- **Surface.** D flat charcoal sheet vinyl 18, roughness 0.6; P flat pale vinyl 86 + sub-pixel speckle.
  `hospital_room_2`.
- **Frame kit + wear.** `bedside_cup` (existing); bed castors (4 cylinders + frame slab edge) in a side margin; floor
  guidance line (stripe, blue-grey chroma 8) in the margin; hand-gel dispenser on a post; curtain track in the O
  reveal; castor scuff arcs; a drain; a taped cable.
- **Objects · motion.** supply carts (blocks), trays, cups, pill trays (tiles), bins, IV poles (pegs), interlock
  lights (`emissive_light`) · cart translate, door-light recolour, countdown digits, sorting, occlusion by a passing
  bed (large slab).
- **Build.** procedural; models none.

### E28 `museum_plinth` — 0.15 m/unit · T O S · board h 1.0 (plinth) on Terrazzo004 (≥ 1.0 out)
- **Surface.** D flat black plinth 10; P Plaster001 → 90. **S** (O-55 orbit sculpture): backdrop = plain gallery wall
  L* 88, floor = plinth top.
- **Frame kit + wear.** `museum_plinth` edge (existing); rope barrier (2 pegs + `rope_line`) bottom margin; caption
  plate (box + `decal_print`) at a corner; turntable ring (torus flush) when a rotating region binds it; a static
  spotlight pool ≥ 1.0 out; a scuffed plinth edge.
- **Objects · motion.** sculptures, artefacts, clocks (O-53 lantern clock), models, gears, fossils · turntable
  rotation, sequencer lights, hand sweep, viewpoint change.
- **Build.** procedural + {Plaster001, Terrazzo004}; models none.

### E29 `theatre_stage` — 1.2 m/unit · T O S · open ground, D only
- **Surface.** matte black deck flat 8, roughness 0.9. **S**: backdrop = plain black cyc in class (a mid cyc would be
  the play surface — R5), floor = deck. `circus_arena` neutral, or `theater_01` graded neutral for non-colour
  families.
- **Frame kit + wear.** spike-tape marks (short stripes, chroma ≤ 25) in the margins; wagon track (two flush rods)
  leading off; fly bar (rod across the top margin, S); proscenium edge (slab) in a side margin; a stage weight (box);
  paint scuffs; a cable run (`rope_line`); a gaffer-tape X.
- **Objects · motion.** set pieces (blocks), crates, chairs, props, coloured stage lights (`emissive_light`, additive
  families O-16 under a neutral key), scenery flats (tiles) · wagon translate, revolve rotation, fly in/out
  (appear/vanish, S), light recolour / additive overlap.
- **Build.** procedural; models none.

## 5. Registry schema and compiler hooks

`configs/bench500/environments/<id>.json`, schema `bench500-environment/v1`:

```jsonc
{"schema": "bench500-environment/v1", "id": "billiards_table", "scale_m_per_unit": 0.3,
 "views": ["top_down", "oblique_low"], "coverage": {"top_down": 0.82, "oblique_low": 0.78},
 "board": {"enabled": true, "height": 0.35, "rim": 0.7, "surround_pbr": "Carpet012"},
 "surface": {"D": {"pbr": "Fabric049", "value_target_l": 18, "roughness": 0.9, "tile_m": 1.2},
             "P": {"pbr": null, "rgb": [232, 226, 214], "value_target_l": 90, "normal_from": "Fabric049"}},
 "structure_bindings": {"rect|line": "cushion_rail", "grid": null, "region": null},
 "frame_kit": [{"type": "edge_strip", "on": "board", "sides": "all", "width": 0.22, "height": 0.10, "rgb": [40, 38, 36]},
               {"type": "pocket", "on": "board", "at": "corners+long_mid", "radius": 0.3, "rgb": [30, 26, 24]}, "..."],
 "props": [{"model": "procedural:cue", "on": "board", "anchor": "bottom_rail", "length": 6.5}],
 "wear": ["chalk_smudge:head_rail", "rail_edge_wear"],
 "lighting": {"hdri_hints": ["billiard_hall", "abandoned_games_room_02"], "key_k": 5000,
              "key_elevation_min": 60, "sun": false, "time": "night", "warm_ok": false},
 "object_classes": ["billiard_ball", "cue_ball", "chalk", "puck", "coin"],
 "mechanisms": [{"name": "cue_strike", "motions": ["straight", "reflect", "rest"]}, "..."],
 "drop_rules": [{"item": "chalk", "when_answer_hue_within_deg": [220, 20]}],
 "provenance": {"pbr": "asset_index", "models": []}}
```

Compiler changes (staging layer only): (1) a card domain names `environment` + `surface_class`
(`D`/`P`/`auto` — `auto` picks by the answer-mark palette per R1) instead of free-text ground words;
(2) `resolve_world_cue` reads `frame_kit` + `props` instead of `cue_kind(domain)` nouns; (3)
`camera.coverage`, `board.height` and **`board.rim`** (replacing the fixed `BOARD_RIM_FRACTION`
2.5 %) come from the registry, and items with `on: board` stand on the rim at `n0 = 0` while
`on: surround` items keep the engine's current placement at `n0 = -board.height`; (4)
`structure_bindings` lets a family's structure layer be realised by the environment (bays, racking,
hedges, pipe barriers, cushions, squares) — the only route by which identity enters the play area,
built at the layer's exact footprint through the existing archetypes; (5) `drop_rules` and
`warm_ok` enforce the per-family annotations in §4 in code, not by prose; (6) for side views the
registry's backdrop entry is validated against R1/R2 like a ground.

New `cue_primitives` kinds (boxes, cylinders, tori, lathes — no new archetype):

| kind | geometry | used by |
|---|---|---|
| `ticks` | stripe style: short bars perpendicular to a side at a pitch | E01, E02 bays, E12 arrows |
| `pocket` | torus rim + recessed dark disc at corners / side midpoints | E10 |
| `channel` | recessed trough (two lips + floor) along a side, or a gap cut in a rail | E01 drain, E11 goals, E12 gutters |
| `arc_marks` | flush arc / straight segments (curling house, rake lines) | E06, E07 |
| `cone` | cone primitive | E05, E15 |
| `roller_bank` | N parallel rods along a side | E04 |
| `lathe` | revolve profile (pin, chess piece, vase, mallet) | E12, E13, E25 |
| `model_instance` | a procedural builder (`make_car`, `make_robot`, `book_template`) or a fetched mesh at a margin anchor with a bounding box | E01, E02, E03, E15, E25 |

## 6. Assets: have and fetch

- **Have (indexed, CC0).** Every surface above resolves to an indexed set or a flat colour. Pale neutral matte scans
  are exactly three — Paper001, Plaster001, Concrete034 — so seventeen of the P-class surfaces are flat colours with
  `variation` ≤ 0.05.
- **Fetch surfaces (ambientCG/Poly Haven CC0; record `SOURCE.json`; verify ids at fetch time).** a
  pale fine sand (E07; must index `fine_contrast` < 18); a pale honed limestone and a pale linen (P
  alternatives to the three); a dark wood slab without stripes if no Wood0xx passes.
- **Fetch models (optional, CC0 Poly Haven, margin only).** `chess_set` (E13 knight),
  `plastic_crate_01` / `cardboard_box_01` / `wooden_crate_01` (E03, E19), `wicker_basket_01`,
  `food_apple_01`, `lemon` (E26), `industrial_microscope` / `bunsen_burner` / `chemistry_set` (E23),
  `potted_plant_01` (E08), `steel_frame_shelves_01` (E25). Each has a procedural fallback above, so
  no environment blocks on a download. Cars, robots, books, LEGO studs, billiard-ball stripes, maze
  walls and the O-39 vehicle already exist as builders in `render_real_variants_blender.py` and are
  reused, not re-modelled.

## 7. Family group → environments (first picks; five distinct per family from these)

| family group | environments |
|---|---|
| ball / puck physics, top-down (O-15, O-31, O-29, G-165-class) | E10, E11, E15, E06, E08 |
| grid path (G-13, G-15, G-16, G-18, G-41, G-47, O-36, O-47) | E01 bays, E13, E16, E03 cells, E14 printed grid |
| maze (G-45, O-39) | E09, E03 racking, E15 pipe walls, E16 brick walls, E07 sand walls |
| side physics (O-24, O-22, O-25, O-62, G-273, O-75) | E18, E12 pins, E19, E16, E23, E17, E29 |
| beams / optics (O-18, O-19) | E24 (+ E23 side) |
| token sorting / analogy / sequence T3 (G-3, G-19, G-131–135, G-174, O-9–O-14, O-45, O-56, O-58–O-61) | E14, E20, E21, E17, E26, E18, E22 |
| charts / printed (G-29, G-160, G-247) | E21, E20, E28 caption, E26 labels |
| clock (O-53) | E28, E17 timer, E20, E27, E05 |
| lights / signals (O-37, O-52, O-54, G-51) | E22, E02, E29, E03, E27 |
| occlusion (G-21, G-140) | E17 hood, E04 shroud, E26 shutter, E27 bed, E29 fly bar |
| rotation (O-6, O-85, O-55, O-44) | E28, E23 stirrer, E17 lazy susan, E01 turntable, E29 revolve |
| colour mixing (O-2, O-16, O-17) | E21 pigment, E29 lights (additive), E22 LEDs, E24 — neutral key only |
| floor plan / scene (G-43) | E29 stage plan, E03 mark-out deck, E16 dollhouse, E28, E19 |

## 8. Risks handed to the other sections

1. **P-class scarcity:** three pale neutral scans; flat-colour P surfaces will read flatter than D
   until the §6 fetches land — measure `flatness` on both classes before committing a family to P.
2. **Coverage vs stroke width:** every environment keeps 0.82 top-down; zooming out for context
   shrinks marks below the presentation floor — context comes from relief and the oblique reveal.
3. **Structure bindings inside the play area** (bays, squares, pipe walls, cushions) are the only
   identity the gates see; built off-footprint they fail silhouette/placement for reasons unrelated
   to staging.
4. **Side views** lose most of their identity budget to R5 (plain backdrop): E12/E16–E19/E23–E26/
   E28/E29 side variants read as a place through the floor slab and side margins only — the object
   section must carry more of the identity there.
5. **Board-rim placement (`on: board`) does not exist in the engine yet;** without it every table
   environment's rails land a board-height below the play surface, which is the first thing to
   build.
