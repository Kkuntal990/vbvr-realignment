# real-v2 — SPEC: real objects and environments for bench500 (authoritative)

**Status:** decided 2026-09-16 from the five design sections in this directory
(`asset-sourcing`, `object-vocabulary`, `environment-catalogue`, `gate-adaptation`,
`family-assignment`) against `docs/bench500-blender-interfaces.md`. A builder implements from this
file alone; the sections are evidence, not instructions. Where two sections disagreed, §0 says
which won and why in one line. Two preferences decided every tie: **answer preservation must stay
provable from `state.json`**, and **procedural beats fetched whenever the object is geometric and
recognisable**.

## 0. Decisions (each conflict, one line)

| # | conflict | decision | why |
|---|---|---|---|
| D1 | archetype naming: `proc:`/`asset:` (assets) vs `model:` (gates) vs object `key` (vocabulary) | the card binds an **object key**; the compiled plan writes `archetype` = `proc:<key>` (parametric, built on a v1 primitive) or `model:<asset_id>` (baked mesh); the 20 v1 names stay valid | gates switch on one token; the key stays visible in the plan |
| D2 | silhouette IoU (vocab/family) vs embodiment (gates) | `proc:` keeps the v1 silhouette gate at the exact bar 0.75; `model:` gets embodiment and silhouette `SKIP`; the descriptor's `footprint.iou` is a **compile-time** refusal for both | a lathe's widest band *is* the footprint; a scanned car's is not |
| D3 | ray compensation: keep (vocab) vs never for models (gates) | anchor mode follows build kind: `proc:` keeps v1 centroid compensation, `model:` sits on its base; every rigid solid still writes `geometry.npz` | v1 calibration is preserved where v1 gates run |
| D4 | surface classes D/P only (environment) vs chromatic C for 6 families (family) | D and P are the defaults; a **C** surface exists only where the registry names one (billiards cloth, court, grass) and binds only when the compile-time contrast predictor clears every answer element | the owner named billiards; a mechanical refusal makes C safe by arithmetic, not by list |
| D5 | contrast carrier mandatory on every answer mark (vocab) vs "the surface class clears it" (environment) | three-tier mark rule (§4.3): promote to a solid when the mark is static or appears fully formed; else `light` on D; else `mark` with a `rim` carrier — and the carrier is waived only when predicted ΔL* ≥ 20 or ΔE00 ≥ 40 | promotion is the only path with a certainty budget; the other two are the levers the reseed measurement named |
| D6 | scale: environment `m_per_unit` (environment) vs object `scale_anchor` (vocab) | the **anchor object is master**: `metres_per_px = size_m / footprint_px`; the environment publishes a `frame_m` range and its `m_per_unit` becomes the nominal used only when a staging has no solid anchor | a table can be seen at any scale, a billiard ball cannot |
| D7 | cars: colourable model (vocab) vs never tint scans (assets) | a model is tinted iff its bake measured `tintable` (near-neutral colour slots), else picked by colour (≤ 12° hue, ≤ 0.25 V), else the `proc:toy_car` fallback | same rule PBR sets already obey |
| D8 | recolouring solids (O-24/O-23 dominoes, O-21 panels, O-11/12 tiles): owner call (vocab) vs light-up (family) | `emissive_device` variant (LED-lit face) on the recolour track, any surface class; owner may veto the look (§6) | it is the only mechanism that recolours in place without a cut |
| D9 | overlap families (X) need paint-order → height in the compiler (family) | no new code: X families bind `kind: flat_item` only (compile refusal otherwise); the engine's existing paint-order stacking (`in_pocket`, all-frame union) supplies the height | mechanism exists |
| D10 | G-136/G-140 translucent overlaps | render both sheets **opaque** and the overlap layer in its recovered RGB; gels are story | the overlap is its own state layer with its own colour |
| D11 | billiard ball finish: satin 0.3 (assets) vs gloss (vocab) vs matte (reseed) | roughness **0.35** satin, metallic 0, no clear coat, **no number spot** on `keep_hue` | 0.35 is the gate's mechanical floor; a number spot is a pattern on an answer surface |
| D12 | descriptor: three schemas (vocab §7.1, gate §4, asset index `models`) | one file per object (§2.1) = vocab frame + a `measured` block written by `measure_model.py` (gate fields); the asset index `models` section is derived provenance only | gates read one file, one instrument |
| D13 | fetch scope: ≈180 assets (assets) vs 3 (vocab) vs 0 (environment) | **wave 0 (pilot): zero models**; wave 1 ≈ 40 (cars, chess knight, dressing); wave 2 ≈ 140 only if the reviewer rejects a procedural class on look | every answer-bearing class is procedural by the decision rule |
| D14 | card v2 drops `archetype/height_rule/material_hint/description` (vocab) | drops the first three, keeps `description` (human notes); keeps the key name `domains` and `index/key/camera` so units, seeds and the ledger are untouched | the object carries the rest; nothing downstream needs to change its keys |
| D15 | new cue kinds "no new archetype" (environment) vs new procedural archetypes (assets, vocab) | procedural objects are `Archetype` subclasses composed from the v1 primitives + features, registered under `proc:<key>` in `REGISTRY`; the 8 cue kinds are separate, pass-index-free | one registry, one build path |
| D16 | visibility ring test on tall solids (v1) vs shadow-excluded body test (gates, models only) | the v2 body test (shadow polygon excluded, body-median alternative) applies to **every** solid with `height_world ≥ 0.25 × footprint`, `proc:` or `model:`; flat items and decals keep v1 | the wrong-sign shadow failure is physics, not asset type |

## 1. Assets — procedural, fetched, and the fetch plan

**Rule.** Build procedurally when any holds: the footprint is gated (answer-bearing), the colour is
the answer (`keep_hue`/`keep_exact`: the colourable region must be ≥ 0.6 of the silhouette), the
object recolours or morphs, or it is lathe/box/torus-able with ≤ 3 features (studs, pips, holes,
bands, seam, spine). Fetch only what lives in shape or texture: cars/vans, fruit, textured sports
balls, toys/animals, moulded crates, chess knights, tools/furniture/rocks — and then as dressing or
`free`-role movers, never as a `keep_hue` answer body unless its descriptor says `tintable`.

**Procedural catalogue** (every entry a `proc:<key>` archetype; footprint from the layer exactly as
today; colourable = whole unless noted): `billiard_ball`, `bowling_ball` (3 finger holes 30° off
axis), `plain_ball`, `tennis_ball` (felt + seam stripe), `hockey_puck`, `poker_chip` / `checker` /
`bottle_cap` (`coin` lathe + notches/crimp), `coin_metal` (`free` only), `saucer_cone`,
`traffic_cone` (`free` only), `plate` / `coaster` / `lid`, `mug` (handle costs ≈ 0.10 IoU),
`bottle_hdpe` / `can_labelled` (side views or `free`), `lego_brick` (bevel + stud grid Ø4.8 × 1.7 mm
at 8 mm pitch), `domino_tile`, `die` (pips ≤ 16 % of a face), `wood_block` / `cube`,
`cardboard_box` / `crate_top` (vents on sides only), `book` (spine-on for standing rects), `floor_tile`
/ `rubber_mat` / `card` / `post_it`, `wedge` (`prism`), `hex_nut` / `washer` / `o_ring`,
`hoop` / `ring_toss` / `gasket` (`ring_hoop`), `tyre` (`free`), `rope` / `hose` / `cable`
(`rope_line`), `rod` / `dowel` / `kerb` (`rod_rail`), `road_sign` (side), `chess_piece` (5 lathe
profiles; knight fetched), `candle` / `peg` / `bollard`, `fruit_lathe` (realistic hues only),
`toy_car` (chassis + cabin + 4 wheel cylinders; the car fallback), `coin_stack` / `chip_stack`,
`robot_vacuum` (cylinder + bumper, `turn_in_place`). **Kits** (one material, several shapes):
`wooden_block_kit`, `foam_cutout_kit`, `cookie_kit`, `sign_blank_kit`, `gobo_light_kit`,
`paver_kit`, `magnet_sticker_kit`, `cushion_kit`. **Non-solid kinds** (existing engine paths):
`mark` (`decal_paint`/`decal_print` + carrier), `light` (`presentation.mark` emissive ink /
`emissive_light`: `led_ring`, `led_dot`, `light_pool`, `led_sign`), `fluid` (`liquid_fill`,
`decal_paint` + relief), `emissive_device` (LED tile / panel / 7-seg), `structure` (environment
`structure_bindings`). Materials: `solid_material`, roughness 0.35–0.6, metallic 0, clear coat ≤ 0.1,
transmission 0; the L* 25 dark-solid floor, AgX / PBR-Neutral selection and specular cap apply
unchanged.

**Fetch plan** (all token-free; `configs/bench500/model_manifest.json` → `fetch_models.py` →
`bake_model.py` → `measure_model.py` → descriptor; CC-BY attribution emitted to
`docs/real-v2/ATTRIBUTION.md`; assets land in `/outputs/bench500-blender/assets/models/<source>/<id>/`
with `SOURCE.json`):

| wave | when | what | source · licence | ≈ |
|---|---|---|---|---|
| 0 | pilot | **no models**; 3 PBR sets for P-class scarcity: pale fine sand, pale honed limestone, pale linen | ambientCG / Poly Haven · CC0 | 3 sets, 15 MB |
| 1 | after the owner accepts the pilot | 8 cars + 2 pickups (Objaverse-LVIS `car_(automobile)`, `pickup_truck`, filtered `license ∈ {by, cc0}`, curated from the annotation thumbnails), Khronos `ToyCar.glb`, Poly Haven `covered_car`, `old_tyre`, `chess_set` (knight), `plastic_crate_01/02`, `cardboard_box_01`, `wooden_crate_01`, `wooden_bucket_01`, `Barrel_01`, `wicker_basket_01`, `food_apple_01`, `lemon`, `WetFloorSign_01`, `potted_plant_01`, 3 Objaverse `cone`, 2 `stop_sign` | Objaverse · CC-BY/CC0; Khronos · CC0; Poly Haven · CC0 | ≈ 40 assets, 350 MB |
| 2 | only if the reviewer rejects a procedural class on look | YCB coloured blocks / stacking cups / Duplo / dice / marbles / sports balls; GSO shoes and toys (`fuel.gazebosim.org/1.0/GoogleResearch/models/<name>.zip`, GET only); Objaverse animals and bowling balls | YCB · CC-BY 4.0; GSO · CC-BY 4.0; Objaverse | ≈ 140 assets, 850 MB |
| never | — | Sketchfab (token), Poly Pizza (key), OmniObject3D, BlenderKit, Smithsonian, ambientCG "models" (unreachable), the image-model `textures/` folder | — | — |

**Bake** (`bake_model.py`, Blender 4.3.2 `-b`): import (`import_scene.gltf`; `wm.obj_import` with
`up_axis='Z'` for YCB/GSO), join to **one object** named `<id>`, Z-up, origin at base centre, metres,
decimate ≤ 100k faces, textures ≤ 2k, a `tint` multiply node before every base-colour input, write
`<id>.blend`; the engine appends via `bpy.data.libraries.load`. **Ingest acceptance** (all rows or
rejected): licence ∈ {CC0-1.0, CC-BY-4.0, CC-BY-3.0} from the source record; ≥ 90 % of faces in one
component, no animation/cameras/lights, 500–100k faces; `bbox_m` within 0.3–3× the class prior
(else rescale + flag); `top_fill` ≥ 0.75 for answer-bearing use, ≥ 0.4 for dressing; `tintable` or
`top_mean_rgb` recorded; metallic 0 / transmission 0 / clear coat ≤ 0.1 / roughness ≥ 0.35 on
colour slots; a 256 px top-down probe on an L* 85 ground passes the gate's own `mark_visibility`.
Per-scene imported faces ≤ 2 M; dressing instanced. Re-verify Nautilus egress to the four hosts
from a pod once (verified from the workstation only).

## 2. Schemas

### 2.1 Object descriptor — `configs/bench500/objects/<key>.json`, schema `bench500-object/v1`

```jsonc
{"schema": "bench500-object/v1", "key": "billiard_ball", "name": "billiard ball",
 "kind": "solid",                                  // solid | flat_item | mark | light | fluid | emissive_device | structure | kit
 "build": {"kind": "param", "archetype": "ball",   // param → proc:<key>; model → {"kind":"model","asset_id":..,"blend":..,"accepts":["rect"],"long_axis":"x"}
           "recipe": "uv sphere r=size/2, 48 seg; no number spot; solid_material roughness 0.35", "features": []},
 "footprint": {"top_down": {"class": "disc", "iou": 0.98, "aspect": [1.0, 1.0]},   // null = unusable from that camera
               "oblique_low": {"class": "disc", "iou": 0.95, "aspect": [1.0, 1.05]},
               "side": {"class": "disc", "iou": 0.98, "aspect": [1.0, 1.0]}},
 "size_m": {"axis": "diameter", "nominal": 0.057, "min": 0.052, "max": 0.061, "variability": "fixed"},  // fixed|discrete(+values)|continuous
 "height_ratio": 1.0,                              // height / footprint short side; replaces height_rule
 "colour": {"colourable": true, "region": "shell", "visible_fraction": {"top_down": 0.95, "oblique_low": 0.93, "side": 0.95},
            "finish": "satin", "highlight_fraction": 0.05, "metallic": 0.0, "hues": "any",
            "white_ok": true, "black_ok": true, "pastel_ok": true, "contrast_carrier": "none"},   // none|rim|band|plate
 "heading": "none", "symmetry": 0,                 // none | axial | front | turn_in_place
 "dynamics": {"translate": true, "rotate": "invisible", "scale": false, "recolour": false,
              "appear": "edge_only", "vanish": "edge_or_pocket", "overlap": "forbid", "stack": false},
 "roles_ok": ["mover", "static"],
 "envs": ["billiards_table", "air_hockey_table", "game_mat", "dining_table"], "frame_m": [0.5, 3.5],
 "measured": {"gate_version": "real-v2.0", "tool": "measure_model.py",               // written by the tool, never by hand
              "view_class": {"0": {"cover": 0.99, "ratio": 1.00, "colourable": 1.0},
                             "12": {"cover": 0.98, "ratio": 1.03, "colourable": 1.0},
                             "30": {"cover": 0.95, "ratio": 1.15, "colourable": 0.97}},
              "albedo_lab": null, "roughness_min": 0.35, "top_fill": 1.0, "top_mean_rgb": null,
              "anchor": "centroid",                                                    // centroid (proc) | base (model)
              "faces": 4704, "bbox_m": [0.057, 0.057, 0.057]},
 "provenance": {"source": "param", "source_id": null, "licence": null, "url": null, "author": null,
                "attribution": null, "sha256": null, "fetched": null, "generated": false, "modified": ""},
 "notes": ""}
```

A kit is the same file with `"kind": "kit"`, `"members": {"disc": "wooden_disc", "square": "wooden_square", ...}`
and shared `colour`/`size_m`/`envs`; the compiler resolves the member per bound layer's `shape_class`
(a union element must be covered by every class it names). A `model` build additionally carries
`tintable`, `pick_by_colour` and both `top`/`side` `fill`+`aspect`. Descriptors record the
`gate_version` they were measured under; a mismatch is a provenance FAIL until re-measured.

### 2.2 Card v2 — `configs/bench500/families/<F>.json`, schema `bench500-card/v2`

Unchanged from v1: `family`, `split`, `generator`, `task`, `reasoning_type`, `tier`, `view`,
`elements[]`, `roles_vocab`, `dynamics`, `recovery`, `plugin`, `risks`, and the list name
`domains` with `index` (= seed), `key` (`<family>_` prefix, unique across cards), `camera`. Removed
from a domain: `world`, `world_category`, `setting`, `ground`, `lighting` (now registry-owned;
`lighting` may remain as an *override* of `hdri_hint`/`time`), `dressing`, `affordance`,
`structure_map` as prose. Removed from an `element_map` entry: `archetype`, `material_hint`,
`height_rule`. Added:

```jsonc
{"index": 0, "key": "o15_billiards_green_cloth",
 "environment": "billiards_table",           // registry id
 "surface": "C",                             // D | P | C | auto (auto = class holding more answer-mark area)
 "camera": "top_down",
 "element_map": [{"element": "e_ball", "object": "billiard_ball", "colour_rule": "keep_hue",
                  "overrides": {}, "pose_deg": null, "scale_anchor": true, "notes": ""}],   // or "kit": "<kit key>"
 "structure_map": {"e_box_wall": "cushion_rail"},   // element → env structure_bindings key; only route for identity inside the play area
 "description": "...", "answer_preservation": "...", "distinct_from": "..."}
```

Rules: exactly one `scale_anchor: true` per domain **when any solid/flat_item is bound**; a
domain of marks only takes the environment's nominal scale. `distinct_from` is checked against the
environment id + surface class (two domains of one family may not share both). Production cards
carry ≥ 5 domains (indexes contiguous from 0); pilot cards carry 2. `background` elements are never
mapped (the surface is the background). Card v1 stays valid and compiles through the v1 path.

### 2.3 Worked example 1 — O-15 (billiards), domain 0

```jsonc
{"index": 0, "key": "o15_billiards_green_cloth", "environment": "billiards_table", "surface": "C", "camera": "top_down",
 "element_map": [
  {"element": "e_ball", "object": "billiard_ball", "colour_rule": "keep_hue", "scale_anchor": true,
   "notes": "8-ball; (12,12,12) is achromatic so the L* 25 dark-solid floor applies; predicted dE00 vs green cloth ~40 = at the bar (pilot measures it)"},
  {"element": "e_trail", "object": "chalk_trail", "colour_rule": "keep_hue",
   "notes": "kind mark (decal_paint, grown stroke); drawn progressively; carrier waived: orange (L* 70) vs cloth (L* 40) predicts dL 30 / dE00 > 40"},
  {"element": "e_velocity_arrow", "object": "chalk_arrow", "colour_rule": "keep_hue", "notes": "not answer-bearing; first frame only"},
  {"element": "e_stop_marker", "object": "chalk_dot", "colour_rule": "keep_hue",
   "notes": "kind mark on the ball's track: chalk transferred at the last cushion contact; rests on the ball by paint order"}],
 "structure_map": {"e_box_wall": "cushion_rail"},
 "description": "pool table, tournament-green cloth, ball rolls and rebounds off the cushions; chalk shed behind it",
 "answer_preservation": "the ball is keyframed on the recovered track; the cushions stand on the recovered rect at its exact footprint; trail and dot are the recovered masks",
 "distinct_from": "domain 1 is air_hockey_table / P"}
```

Compiled facts the plan records: `scale.metres_per_px = 0.057 / footprint_px(e_ball)`,
`scale.frame_m` (must lie in `[0.5, 3.5] ∩ env.frame_m [1.0, 3.5]`), `surface_class: C` with
`predicted_delta_l` / `predicted_de00` per answer element — if the 8-ball predicts below both bars
the compiler downgrades this domain to the registry's `P` cloth (ivory, L* 90) and notes
`surface_fallback: blocked_contrast`. The trail and the dot are the honest v1 thin-mark case.

### 2.4 Worked example 2 — G-206 (shape identity: the only pentagon), domain 0

```jsonc
{"index": 0, "key": "g206_craft_mat_foam_polygons", "environment": "craft_table", "surface": "D", "camera": "top_down",
 "element_map": [
  {"element": "e_pentagon", "kit": "foam_cutout_kit", "colour_rule": "keep_hue", "scale_anchor": true,
   "overrides": {"size_m.nominal": 0.10}, "notes": "5 mm EVA foam cut-out; polygon member; matte pastel"},
  {"element": "e_distractor", "kit": "foam_cutout_kit", "colour_rule": "keep_hue",
   "notes": "union polygon|triangle|square|disc resolves per layer to the kit member of that class"},
  {"element": "e_mark_ring", "object": "led_ring", "colour_rule": "keep_hue",
   "notes": "kind light: red ring projected from the plotter head, iris opens = the recovered growing ring mask; needs D (mat L* 14)"}],
 "structure_map": {},
 "description": "black self-healing cutting mat on a craft table; foam polygons laid flat; a projector on the plotter gantry draws the ring",
 "answer_preservation": "every piece is the recovered polygon extruded 5 mm (side count preserved by construction); the ring is the recovered per-frame mask as emissive ink",
 "distinct_from": "domain 1 is parking_lot / D with sign_blank_kit and a paint-robot ring"}
```

Pastel distractors (e.g. (228,228,204), L* 90) forbid a P surface for this family — the compiler
would refuse it with `blocked_contrast`; both G-206 pilot domains are D.

## 3. Environments

### 3.1 Registry — `configs/bench500/environments/<id>.json`, schema `bench500-environment/v1`

```jsonc
{"schema": "bench500-environment/v1", "id": "billiards_table",
 "scale": {"m_per_unit_nominal": 0.3, "frame_m": [1.0, 3.5]},          // nominal used only for anchor-less stagings
 "views": ["top_down", "oblique_low"], "coverage": {"top_down": 0.82, "oblique_low": 0.78},
 "board": {"enabled": true, "height": 0.35, "rim": 0.7, "surround_pbr": "Carpet012"},   // rim in world units, replaces BOARD_RIM_FRACTION
 "surface": {"D": {"pbr": "Fabric049", "value_target_l": 18, "roughness": 0.9, "tile_m": 1.2},
             "P": {"pbr": null, "rgb": [232, 226, 214], "value_target_l": 90, "normal_from": "Fabric049", "roughness": 0.9},
             "C": {"pbr": null, "rgb": [26, 104, 62], "value_target_l": 40, "chroma_max": 45, "normal_from": "Fabric049", "roughness": 0.9}},
 "backdrop": null,                                                       // side-capable environments: {"class": "same_as_surface", "rgb"/"pbr"}; must obey R1/R2 like a ground
 "structure_bindings": {"rect|line": "cushion_rail", "grid": null, "region": null},   // realised at the layer's exact footprint via rod_rail/wall_strip/groove
 "frame_kit": [{"type": "edge_strip", "on": "board", "sides": "all", "width": 0.22, "height": 0.10, "rgb": [40, 38, 36]},
               {"type": "edge_strip", "on": "board", "sides": "all", "width": 0.45, "height": 0.12, "pbr": "Wood0xx", "value_target_l": 22},
               {"type": "pocket", "on": "board", "at": "corners+long_mid", "radius": 0.3, "rgb": [30, 26, 24]},
               {"type": "plate", "on": "board", "along": "long_rails", "count": 3, "radius": 0.04, "rgb": [236, 232, 220]}],
 "props": [{"model": "proc:rod", "on": "board", "anchor": "bottom_rail", "length": 6.5, "radius": 0.05, "note": "cue"},
           {"model": "proc:cube", "on": "surround", "anchor": "head_rail", "size": 0.18, "rgb": [60, 90, 160], "drop_rule": "answer_hue_within_deg:[220,20]"}],
 "wear": ["chalk_smudge:head_rail", "rail_edge_wear"],
 "lighting": {"hdri_hints": ["billiard_hall", "abandoned_games_room_02"], "key_k": 5000, "key_elevation_min": 60, "sun": false, "time": "night", "warm_ok": false},
 "object_classes": ["billiard_ball", "plain_ball", "poker_chip", "hockey_puck", "chalk_trail", "chalk_dot"],
 "mechanisms": [{"name": "cue_strike", "motions": ["straight", "reflect", "rest"]}, {"name": "under_slate_magnet", "motions": ["any_planar"]}],
 "provenance": {"pbr": "asset_index", "models": []}}
```

Rules every entry obeys (from the measurements): D = L* ≤ 20, P = L* ≥ 85, chroma ≤ 6, numeric
`value_target_l` never a word; C only where named, any L*, `chroma_max` recorded; tint gain ≤ ×2
(a scan more than one stop from its class is replaced by a flat colour + `variation` ≤ 0.05); no
seams/grout/planks/studs inside the play area unless a `structure_bindings` entry realises a state
layer; keys 4500–6000 K, indoor key elevation ≥ 60°, outdoor sun ≥ 50° with tall props (> 0.3)
down-sun and ≥ 1.0 out; warm HDRIs (`lythwood_lounge`, `theater_01`) only when `warm_ok` and the
family has no colour answer; frame kits start at `CUE_GAP` beyond the rim; identity comes from
relief at the play edge, two signature props, wear and the surround — never from inside the play
area. Side views: the `backdrop` *is* the play surface the gates sample and must be plain and in
class. `drop_rules` are enforced in `compile_plans`, not prose.

### 3.2 Build order — first eight environments (each = registry JSON + any new cue kind + a fixture render)

| # | environment | why this position | new cue kinds |
|---|---|---|---|
| 0 | engine prerequisite: `on: board` placement (`n0 = 0` on the rim) and registry `board.rim` replacing `BOARD_RIM_FRACTION`; `resolve_world_cue` reads `frame_kit`/`props` | every table environment is wrong without it | — |
| 1 | E10 `billiards_table` | pilot O-15 A; first board environment; C surface | `pocket` |
| 2 | E11 `air_hockey_table` | pilot O-15 B; second board, P surface, `channel` goals | `channel` |
| 3 | E21 `craft_table` | pilot G-206 A and G-3 B; the D-surface home of colour/shape families; no new kinds | — |
| 4 | E17 `kitchen_counter` (+ baking-tray frame-kit variant) | pilot G-3 A and G-158 B; P quartz; side-capable | — |
| 5 | E19 `workbench` | pilot O-22 A and G-158 A; first **side** view (backdrop rule) | — |
| 6 | E29 `theatre_stage` | pilot O-22 B; D-only open ground, side view, `light` answers | — |
| 7 | E01 `parking_lot` | pilot G-206 B; first open-ground outdoor, sun rule, cars as dressing (wave 1) | `ticks`, `channel` |
| 8 | E16 `lego_table` | the owner's LEGO example; O-25/O-36/G-29; studs only under solid-answer families | — |

Then, in the environment catalogue's order, the remaining 21 (E03 warehouse next: it also needs a
side view added for O-22-class stockyards). Every environment ships with `flatness` measured on
both classes before a family is committed to P.

## 4. Gates — v2

Files the engine writes per render: `idpass.npz` (unchanged), `geometry.npz`
(`bench500-geometry/v1`: per frame per rigid solid pass `footprint_poly`, `obb_base`, `obb_top`,
`shadow_poly`, `anchor_depth`, from transforms only), `matpass.npz` (`IndexMA`; only when a
`model:` binding exists), `diffcol/` (24 sampled frames, diagnostic, models only), `render.json`
+ `models[]` (`asset_id`, `sha256`, `licence`, `attribution`, `anchor_mode`, `view_class`,
`colourable_materials`, `trim_materials`) + `objects[]` (`proc:` key, features, carrier parts).
Schema `bench500-gate/v2`, `GATE_VERSION = "real-v2.0"`. Every binding is gated by its kind:

### 4.1 Per-gate table

| gate | `proc:` and v1 primitives | `model:` | threshold |
|---|---|---|---|
| `format`, `technical` | v1 | v1 | unchanged |
| `placement` | v1 (ID centroid, ray-compensated) | **footprint channel**: centroid of rasterised `footprint_poly` vs state centroid through `plane_homography(offset 0)`; speck/stroke/partial/unmeasurable rules unchanged | `max(6 px, 1.5 % diag)` |
| `presence` | v1 incl. the 25 % render-occlusion excuse | two reads: footprint exists ⇔ state present (agree ≥ 0.98); on frames `predicted_visible ≥ 0.5` the object mask holds ≥ 12 px inside `footprint ∪ obb hull` (agree ≥ 0.98); the 25 % excuse is **replaced** by predicted occlusion | 0.98 |
| `silhouette` | v1; `proc:` solids use the exact bar | **SKIP** (`"real model: embodiment carries shape"`) | 0.75 / 0.50 |
| `embodiment` (new) | — | `cover = |M ∩ F_vis| / |F_vis| ≥ declared_cover(view) − 0.10` (floor 0.60); `extent = |M|/|F| ∈ [0.80, 1.25] × declared_ratio(view)`; `inside`: ≤ 5 % of M outside the OBB hull grown 2 cells; fails when > 2 % of frames miss | descriptor `measured.view_class` |
| `colour` | v1 (hue ≤ 18°, `keep_exact` ΔE00 ≤ 8, achromatic chroma ≤ 20, diffuse filters, bleed compensation) | **material channel**: pixels `matpass == pass_index ∩ M` eroded one cell; same bars; plus `colourable_share ≥ 0.5 × declared_colourable(view)`; `attribution: lighting|asset` from `DiffCol` (recorded) | 18° / 8 / 20 |
| `visibility` | flat items and decals: v1 ring + thin-mark test; **solids with `height_world ≥ 0.25 × footprint`: v2 body test** — mark = object mask, support = `M ∪ shadow_poly ∪ other passes ∪ obb hull` grown 1 cell, neighbours 2–6 cells away, distinct at ΔL* ≥ 8 or ΔE00 ≥ 25 on ≥ 50 % of cells **or** body-median vs neighbour-median clearing the same bars; ≥ 0.95 of frames, no reference relaxation | v2 body test | as stated |
| `stability` | v1 + `shadow_poly` of every pass that moved added to the exclusion | same | p95 ≤ 0.02 |
| `asset_provenance` (new) | — | licence ∈ {CC0-1.0, CC-BY-4.0, CC-BY-3.0}, sha256 of descriptor = file = `render.json`, attribution non-empty for CC-BY, `generated: false`, descriptor `gate_version` = current | exact |

Every gated layer's record gains `channel`, `expected` (from `gate_render.py --predict`, which runs
on state + plan + descriptors + `render.json` geometry with no video), `declared`, `attribution`
(`plan | engine | asset | lighting`) and `predicted_visible_frames`. A measured pass that sits
further from `expected` than the noise column below gets `notes: unexpected_pass` and
`select_best.py` ranks it last. Noise bounds a correct build must beat: placement ≤ 2.8 px
(quarter-cell), embodiment ≤ 0.03–0.05, hue ≤ 4° (HDRI tint after white balance), visibility ±10 L*
shading (absorbed by the median rule), stability ~0.003. `measure_model.py` imports `gate_render`
and uses its functions — one instrument for declared and measured.

### 4.2 Compile-time refusals (new plan statuses; no render, no GPU)

| status | rule |
|---|---|
| `blocked_contrast` | any answer element whose predicted separation from its surface (descriptor albedo tinted to the target, vs ground `expected_rgb`, plan exposure) is below **ΔL* 20 and ΔE00 40**; a domain with a registry `P`/`D` alternative is downgraded to it first and notes `surface_fallback` |
| `blocked_dynamics` | `kind × role` table violated: a `keep_hue` element whose state shows scale, `recolour`, birth/death away from the frame edge, or a mask intersection with another element on any frame cannot bind a `solid`; solids never overlap; `flat_item` may stack; `light`/`fluid` may morph/merge; `mark` may only be drawn |
| `blocked_scale` | `frame_m ∉ object.frame_m ∩ env.frame_m` for any bound object, or an element's size spread outside its `size_m.variability` |
| `blocked_heading` | `front` object on a track whose smoothed velocity turns > 30° between samples without `turn_in_place`; `height_ratio > 1.2` on an answer object at `oblique_low` |
| `blocked_occlusion` | OBB prediction: an answer footprint `predicted_visible < 0.5` on > 2 % of frames (models and solids with height ≥ 0.5 × footprint) |
| `blocked_carrier` | an answer mark below the §4.3 bars with `contrast_carrier: none` |
| `blocked_footprint` | descriptor `footprint[camera].iou < 0.80` (answer-bearing) / `< 0.60`; camera not in `footprint`; ground chroma ≥ 10 or roughness < 0.35 under a `keep_hue` answer body |

### 4.3 Answer-mark rule (rings, lines, polylines, curves, arrows, dots, answer text)

1. **Promote to a solid** when the mark is static, or appears fully formed, or is a dot: `hoop`,
   `o_ring`, `rope`, `rod`, `tape_strip` (flat_item), `push_pin`. Gated as a body (certainty budget).
2. Else on a **D** surface: `light` (`led_ring`, `led_line`, `light_pool`, `led_sign`) via the
   existing emissive-ink path; grows, fades, recolours honestly.
3. Else (P surface, drawn/growing): `mark` with `contrast_carrier: rim` (1–2 stroke widths of the
   opposite lightness, part of the mark's own pass) — waived only when the predictor clears
   ΔL* ≥ 20 or ΔE00 ≥ 40 on every frame. This path keeps the v1 thin-mark test and its measured
   ~55 % per-mark clearing; the plan records it as `presentation.v1_mark_risk: true`.

### 4.4 v1 gates and rules retired or changed

Retired: `height_rule` → descriptor `height_ratio`; `world_cue.kind` noun matching → registry
`frame_kit`/`props` (v2 plans only); `BOARD_RIM_FRACTION` → registry `board.rim`; the 25 %
render-occlusion excuse for `model:` bindings; `silhouette` for `model:` bindings; the ring
visibility test for tall solids; `material_hint` → descriptor material; the card's free-text
`ground` → registry surface class. Changed: `stability` exclusion (shadows); `visibility` for
tall solids (D16). Unchanged byte-for-byte: every v1 gate on flat items, decals, marks, structure
and every v1 card compiled through the v1 path. Controls (`gate_controls.py`): the nine v1 rows plus
`model_missing`, `model_shrunk`, `model_offset`, `footprint_offset`, `body_recoloured`,
`trim_recoloured` (negative), `invisible_body`, `shadow_only` (negative), `unplanned_occluder`,
`licence_stripped`, and one new `proc:` row `shadow_ring` (ground darkened 30 % inside `shadow_poly`
of a tall `proc:` solid — must not fail visibility). Run the matrix on the engine fixture before any
500-sample pass.

## 5. Pilot — 5 families × 1 sample (`00000`) × 2 stagings = 10 videos, zero fetched models

| family (axis) | staging A | staging B | what the owner learns |
|---|---|---|---|
| **O-15** (motion, the owner's billiards) | E10 `billiards_table` / **C** green cloth: `e_ball → billiard_ball` (anchor), `e_trail → chalk_trail`, `e_stop_marker → chalk_dot`, `e_box_wall → cushion_rail` | E11 `air_hockey_table` / P: `e_ball → hockey_puck` (black), `e_trail → marker_trail` (orange felt-tip under the puck), `e_stop_marker → led_dot` (emissive_device in the puck), `e_box_wall → table_rail` | whether an 8-ball clears green cloth (predicted ≈ 40, at the bar) or the compiler must fall back to ivory; how a thin trail reads in both |
| **G-3** (sorting: two shapes × three sizes, overlap X) | E17 `kitchen_counter` / P + baking-tray kit: all pieces → `cookie_kit` (round cookie / square cracker / triangle chip; icing `keep_hue`); `e_outline_dark` absorbed as the biscuit's dark edge | E21 `craft_table` / D: all pieces → `foam_cutout_kit` (pastel foam, 5 mm); dark outline = the foam's dark backing | flat_item stacking when pieces pass over each other; a P and a D world for pastel pieces |
| **O-22** (stacking, side view) | E19 `workbench` / P birch, side: `e_block`, `e_target_block → wood_block` + `e_block_letter → decal_print`, `e_platform → bench_lip`, `e_divider → rod`, headers/counter → `label_card`, `e_solved_text → printed_card` (mark, green on white clears) | E29 `theatre_stage` / D, side: blocks → `stage_crate` (cube road case, stencilled letters), platform → `deck_edge`, `e_solved_text → led_sign` (light) | the side-view backdrop rule (identity from floor slab and margins only); a gantry/fly-bar story for hands-free moves |
| **G-206** (shape identity: the only pentagon) | E21 `craft_table` / D: pieces → `foam_cutout_kit`, `e_mark_ring → led_ring` (light) — §2.4 | E01 `parking_lot` / D sign-yard: pieces → `sign_blank_kit` (blank sign faces laid flat: pentagon = school-crossing, triangle = yield, diamond = warning, hexagon, heptagon, disc), `e_mark_ring → paint_ring` (mark drawn by a line-marking robot; red (L* 50) on asphalt (14) clears, carrier waived); parked cars are **dressing** (wave 1; procedural `toy_car` scaled until then) | side count preserved by construction under two very different scales (0.85 m vs 6.4 m frames); a growing ring as light vs as paint |
| **G-158** (Group D, intrinsically abstract: ring every hollow point) | E19 `workbench` / P: `e_solid_point → hockey_puck` (black), `e_hollow_point → o_ring` (black), `e_mark_ring → hoop` (red silicone ring, **promoted solid**, appears fully formed = placed between frames) | E17 `kitchen_counter` / P + tray: solid → `cookie_kit` black-glazed round, hollow → `donut` (dark glaze ring), mark → `hoop` (red silicone cake ring) | the min-over-marks wall on a family with up to 8 answer rings, with every ring a body instead of a decal; a T3 negative control the theming should not help |

Pilot gate: v1 gates + the §4.2 compile-time refusals + `--predict` expected values; the
`model:`-only work (§4.1 right column, `matpass`, `measure_model.py` for meshes) is **off the
pilot's critical path** because no pilot staging binds a mesh. Deliverable: the 10 videos, their
gate JSONs, the compile report (every refusal with its predicted numbers), and one review sheet
per family. Nothing scales past the pilot until the owner has watched all ten.

## 6. Not solved — needs the owner

1. **Placement defect** (G-136/00000 8.7/22 px identical across 6–8 worlds; `PIXEL_CENTRE`/offset
   class in the plan or engine transform). No staging, object or gate here moves it; the footprint
   channel and `--predict` will report it as `expected 0, measured 8.7` on every real-object
   candidate. Owner must assign it to the plan-geometry owner **before** wave 1.
2. **Green cloth vs the 8-ball.** If the pilot's predictor refuses C for O-15, choose: ivory/tan
   cloth (real but not iconic), or lift the achromatic ball to L* 30 (the achromatic colour gate
   reads chroma only, so this is legal; the ball looks charcoal).
3. **Stop-motion as a legal world.** Teleporting agents (G-13/15/16/18/41, G-31) and cut
   appear/vanish (O-43, O-5, O-58–61, O-38, G-158's rings) are natural only as board-game / tray
   time-lapse. The reviewer agent's "physically possible in the depicted world" criterion must say
   whether that counts; if not, the grid families fall back to a tiled hall + robot vacuum.
4. **Emissive devices as the recolour mechanism** (D8: LED dominoes O-24/O-23, LED trays O-21,
   backlit tiles O-11/O-12, lit slot G-51). Accept the look, or move those families to abstract-only.
5. **Cars.** No pilot family has a rect mover; cars enter with G-21 / G-168 / G-8 in wave 1 and
   appear in the pilot only as dressing (E01). Confirm that is acceptable for the first review.
6. **O-55** (orbit a polycube): the state is per-frame 2D face polygons; needs a polycube + 180°
   orbit plugin. Build it, or ship O-55 abstract-only.
7. **Thin growing marks on P surfaces** (O-15 trails, G-206 B paint ring, G-131/134/135/147/160/
   168/219 growing rings on pale grounds) stay on the v1 thin-mark test at ~55 % per-mark clearing.
   The spec cannot raise that number; only D-surface `light` staging or a generator-side change
   can. Decide whether those families are D-only.
8. **Both near-black and near-white answer layers on one ground** (G-31, G-43, O-47, O-52): they
   depend on the glyph's coloured carrier body as local ground plus a `plate` carrier; if the
   pilot's O-22 letters read poorly, these need a per-family call.

## 7. Where this breaks the existing contract (`bench500-blender-interfaces.md`)

- **§3 card:** new schema `bench500-card/v2` (§2.2); `validate_cards.py` accepts v1 and v2 by
  `schema`; v2 checks: environment id exists, surface ∈ {D,P,C,auto} and offered by that
  environment, object/kit keys exist, exactly one `scale_anchor` when a solid is bound,
  `structure_map` keys are the environment's `structure_bindings`, distinctness by environment +
  surface. `domain_registry.json` keeps its keys and adds `environment`.
- **§4 plan:** new keys `environment`, `surface_class`, `surface_fallback`, `scale
  {metres_per_px, frame_m, anchor_element}`, `bindings[].object`, `bindings[].archetype` may be
  `proc:<key>` or `model:<asset_id>`, `bindings[].kind`, `bindings[].heading`,
  `bindings[].carrier`, `presentation.predicted_delta_l / predicted_de00 / v1_mark_risk`,
  `occlusion.predicted_visible[layer][frame]`; new statuses of §4.2; `world_cue` is replaced by
  `environment.frame_kit`/`props` for v2 plans (v1 plans unchanged). `compile_plans.py` gains
  the v2 path (registry loaders, anchor scale, contrast predictor, dynamics/heading/occlusion
  checks); the v1 path is untouched.
- **§4.1 asset index:** a `models` section (path, sha256, faces, licence, `top_fill`,
  `top_mean_rgb`, `tintable`) derived from descriptors; the PBR/HDRI sections unchanged.
- **§5 engine:** `on: board` placement and registry `board.rim`; `REGISTRY` gains `proc:<key>`
  archetypes and a `model:` loader (`bpy.data.libraries.load`, one object, `pass_index` on every
  part, `material.pass_index` on colourable materials only); anchor mode per D3; new cue kinds
  `ticks`, `pocket`, `channel`, `arc_marks`, `cone`, `roller_bank`, `lathe`, `model_instance`;
  new outputs `geometry.npz`, `matpass.npz`, `diffcol/`, `render.json.models[]/objects[]`.
- **§6 gates:** schema `bench500-gate/v2` (§4); `gate_render.py --predict`; `measure_model.py`.
- **§7 selection:** `unexpected_pass` sorts after clean passes; verdict logic unchanged.
- **Unchanged:** state schema, extraction, plugins, round trip, units/shards, probe queue, K8s
  manifests, Blender tarball, PVC layout (`/outputs/bench500-blender/assets/models/` is new under
  the existing assets root).
