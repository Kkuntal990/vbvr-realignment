# real-v2 — asset sourcing: where the real 3D objects come from

**Section:** asset sourcing · **Date:** 2026-09-16 · **Status:** design, every source claim below was
fetched and measured today (counts, licences, URL forms, file sizes, face counts, scale).

**Headline.** The answer-bearing objects — the balls, bricks, dominoes, dice, tokens, cones, tiles,
books, hoops — are all lathe- or box-class solids and are **built procedurally** (exact footprint,
whole-body colour, matte material, no licence). Downloads supply what cannot be lathed or boxed —
cars, shoes, fruit, textured sports balls, toys/animal figures, crates/bins, chess knights — from four
token-free sources: **Poly Haven (CC0), YCB (CC-BY 4.0), Google Scanned Objects (CC-BY 4.0),
Objaverse-LVIS filtered to CC0/CC-BY (per-object licence field).** Nothing needs an API key.

## 0. What exists today (measured on the PVC and in the engine)

| fact | measured |
|---|---|
| `/outputs/theme-real-v3-workspace/assets/theme-real-v3/` | `hdri/` 25 files (156 MB), `pbr/` 65 sets (273 MB), `textures/` 3 image-model PNGs (excluded), **no `models/` directory, 0 mesh files** (`find -name '*.glb|*.obj|*.blend'` over the workspace: none). The "3 models" in the brief are not files: the only non-primitive geometry is Infinigen foliage generated in-process (`rr.infinigen_template`, `Foliage` archetype). |
| engine geometry | 20 archetypes, all primitives: extrusions of the recovered polygon, spheres, three lathe profiles (`puck`, `coin`, `peg` in `engine_geometry.turned_profile`), torus, swept tubes. No importer is plumbed. |
| how movers are animated | rigid tracks = one object keyframed on `location` + `rotation_euler.z` (state `angle`, sign-resolved), `hide_render` for presence; non-rigid tracks re-mesh per frame from the mask. **An imported mesh can only be a rigid track or a static.** |
| how gates find objects | `obj.pass_index = binding.pass_index`; parts are parented children. An imported asset must be one object, or every part must carry the pass index, or the gate sees a hole. |
| answer-bearing shape classes (100 cards) | disc 46, square 31, ring 29, rect 26, polygon 23, text 20, line 15, polyline 11, triangle 8, dot 5 (single-class elements). Spheres / pucks / tokens / blocks / hoops therefore cover the bulk; a car fits only a rect of aspect ≈ 2:1. |

Scale note that changes the sourcing rule: the engine sizes every object from its recovered footprint
(`WORLD_SIDE` 10 spans the frame), so **real-world scale of a downloaded asset is irrelevant for fit** —
it matters only for (a) the height/footprint ratio, which replaces `height_rule`, and (b) plausible
relative sizes when one domain mixes classes. Aspect ratio, not size, is what must match.

## 1. Sources — what is actually downloadable, non-interactively, today

| source | licence | format · textures | count | polys (measured) | real scale | fetch (no token) | verdict |
|---|---|---|---|---|---|---|---|
| **Poly Haven models** `api.polyhaven.com/assets?type=models` | CC0 (site-wide, no attribution) | glTF + separate JPG maps (diff/rough/nor/AO/ARM) at 1k/2k/4k/8k, also .blend/.fbx/.usd; `dimensions` in mm and `polycount` in `/info/<slug>` | **521**; categories: props 176, nature 110, industrial 97, furniture 85, tools 70, containers 68, plants 57, rocks 37, food 19, books 3; **no vehicle or sports category** (only `covered_car`, `old_tyre`, 4 balls) | 228 (wet-floor sign) – 124k (boulder); median ≈ 10k; food 4–13k | yes (mm) | `/files/<slug>` → `gltf.1k.gltf.url` + its `include{}` maps; measured 1k bundles 0.47–3.3 MB (5–8 files) | **primary** for fruit, sports balls, crates/bins/boxes/buckets/barrels, tools, furniture, rocks/plants (dressing) |
| **YCB object set** `ycb-benchmarks.s3-website-us-east-1.amazonaws.com/data/google/<id>_google_16k.tgz` | CC-BY 4.0 (attribute "YCB Object and Model Set, Calli et al.") | `textured.obj`+`.mtl`+`texture_map.png` (photogrammetry albedo, baked shading), also `.dae`/`.ply`/`.stl` | 80 ids (77 objects, variants a–j) | 16,384 faces fixed (`google_16k`) | yes, metres (dice 17.2 mm measured) | plain `curl`; tgz 4.1–11.7 MB (measured 6) | **primary** for coloured wood blocks, coloured stacking cups, Duplo bricks, dice, marbles, sports balls, fruit, cans/boxes/bottles, mug/bowl/plate, pegs, Rubik's cube |
| **Google Scanned Objects** (Gazebo Fuel, owner `GoogleResearch`) | CC-BY 4.0 (every one of 1,033 records) | zip: `meshes/model.obj` + `materials/textures/texture.png` (2k), `metadata.pbtxt` | **1,033**: Shoe 254, Consumer Goods 248, uncategorised 216, Toys 150, Bottles/Cans/Cups 53, Bag 28, Media Cases 21, Action Figures 17, Board Games 17, Legos 10 (boxed sets, not bricks), misc 16 | ≈10k (stacking cups 10,528) | yes, metres, **Z-up** (cups 0.103×0.103×0.346 m) | list `…/models?page=N&per_page=100` (11 pages); download `https://fuel.gazebosim.org/1.0/GoogleResearch/models/<name>.zip` (GET works, **HEAD returns 405**); median 8.0 MB, 8.7 GB total | **primary** for shoes, retail toys/figures, bottles/cans/cups, bowls/plates, board-game boxes |
| **Objaverse 1.0 / LVIS** (HF `allenai/objaverse`) | per object: sampled 1,236 LVIS objects in one metadata chunk → **by 91 %, by-nc-sa 3 %, by-nc 3 %, by-sa 3 %, cc0 0.6 %**; filter `license ∈ {by, cc0}` and `isDownloadable` | GLB, embedded textures; arbitrary units and up-axis; 0–n objects per file | 798,759 objects; LVIS 46,207 in 1,156 categories. Our classes: `car_(automobile)` 102, `race_car` 122, `pickup_truck` 109, `bowling_ball` 38, `soccer_ball` 124, `tennis_ball` 34, `ping-pong_ball` 37, `coin` 97, `penny_(coin)` 53, `cone` 141, `die` 122, `traffic_light` 79, `stop_sign` 55, `wheel` 77, `crate` 100, `barrel` 74, `book` 48, `hardback_book` 70, `apple` 116, `banana` 130, `orange_(fruit)` 40, `lemon` 31, `tomato` 54, `pumpkin` 119, `water_bottle` 79, `beer_can` 69, `mug` 126, `shoe` 125, `teddy_bear` 123, `rabbit` 119, `turtle` 90, `penguin` 103, `duck` 33, `toy` 80. **Absent:** lego, domino, billiard/pool ball, chess, tyre/tire, brick, block, marble, token, checker | LVIS median 15.9k faces (p10 624, p90 351k) | **no** (arbitrary) | `object-paths.json.gz` (19.8 MB) maps uid → `glbs/000-118/<uid>.glb`; `https://huggingface.co/datasets/allenai/objaverse/resolve/main/<path>` returns 302 → CDN, no token (verified); or `pip install objaverse` → `load_annotations(uids)` (licence) + `load_objects(uids)` | **primary for cars/trucks/bowling balls/cones/signs/animals**, curated by eye from contact sheets — quality is uneven |
| **Khronos glTF-Sample-Assets** (GitHub raw) | per model (README): Avocado, Lantern, BoomBox, ToyCar CC0; MandarinOrange, Fox CC-BY 4.0; Duck is SCEA (excluded) | GLB, embedded PBR | ~120 files, ≈ 12 real objects | high quality | ToyCar/Avocado are miniature-scaled — treat as unknown | `raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/<M>/glTF-Binary/<M>.glb` verified: ToyCar 5.4 MB, Avocado 8.1, Lantern 9.6, BoomBox 10.6, WaterBottle 9.0 (licence: verify README), Fox 0.16 | **supplementary** hero objects |
| Sketchfab | CC0 / CC-BY selectable; public search `api.sketchfab.com/v3/search?type=models&downloadable=true&license=cc0|by` works with slugs (UID form 400s) | GLB via `/v3/models/{uid}/download` — **requires an account token** (Bearer) | CC0 pools for our classes are tiny: billiard 0, domino 0, dice 2, lego brick 0, bowling 0, cone 0, chess piece 3, tyre 0, hula hoop 0, car 24+; CC-BY ≥ 24 for every class | varies | no | token → a new K8s secret; not provisioned | **optional**; do not plan on it |
| Kenney (car-kit etc.) | CC0 | GLB/FBX/OBJ zips, direct URL (`kenney.nl/media/pages/assets/car-kit/<hash>/kenney_car-kit.zip`, 45 files) | packs | low-poly, stylised | approx | plain `curl` | dressing only, outside the play area, if the reviewer accepts the toy look |
| Poly Pizza (Kenney/Quaternius aggregator) | CC0 31 % / CC-BY 69 % | single GLB, API `api.poly.pizza/v1.1/search` | thousands | low-poly | approx | **API key required** (free) | skip; Kenney direct covers it |
| OmniObject3D | CC BY 4.0 | OBJ+MTL scans, 6k objects / 190 categories | 6,000 | high | yes | **OpenXLab account + CLI, 1.2 TB** | no |
| ambientCG "3D models" | CC0 | API `type=3DModel` is ignored (returns materials/HDRIs) — no model catalogue reachable | – | – | – | – | no (keep for PBR only) |
| Smithsonian Open Access | CC0 | GLB/OBJ via api.si.edu (key) | thousands | high | yes | key | museum objects, not our classes — no |
| BlenderKit | mixed (CC0 subset) | .blend via API key | large | mixed | yes | key | no |

## 2. Decision rule — PROCEDURAL vs DOWNLOADED

Build procedurally when **any** of these holds; otherwise download:

1. **Exact footprint is gated.** Answer-bearing elements face silhouette IoU ≥ 0.75 (exact archetypes)
   or ≥ 0.50 (others) and placement ≤ 6 px / 1.5 % of the diagonal. A lathe or box whose widest band
   *is* the recovered disc/rect passes by construction; a scanned object passes only if its top-down
   silhouette fills its own bounding box (balls, cups, blocks ≈ 1.0; cars ≈ 0.8; shoes ≈ 0.6; figures < 0.5).
2. **The colour is the answer** (`keep_hue`/`keep_exact`). The colour gate reads hue over the object's
   ID mask (`HUE_MAX_DEG` 18, diffuse-core rules), so the **colourable region must cover ≥ 0.6 of the
   top-down silhouette**. Procedural solids are 100 % colourable. Scans carry baked colour: a
   saturated texture cannot be tinted (same physics as the PBR rule that refuses sets needing scale
   < 0.5), so **scans are picked by colour, never tinted** — the catalogue stores each scan's measured
   top-down mean colour and the compiler binds a scan only within 12° of hue and 0.25 of V of the
   layer's colour, else falls back to the procedural class.
3. **Answer surfaces must be matte–satin, non-metal, opaque** (reseed constraint 3). Real coins, cans,
   glass bottles, marbles and gloss billiard balls are therefore *not* answer objects; their painted
   stand-ins are (poker chip, labelled HDPE bottle, ceramic marble, satin phenolic ball at roughness 0.3).
4. **The object recolours or morphs mid-clip** (O-24 blue→red dominoes, O-2 mix square): the engine
   swaps a stationary track for a rigid track at the `recolour` event, so the body must be one
   material in one colour — procedural.
5. **Lathe-able or box-able with ≤ 3 features** (studs, pips, finger holes, reeding, seam, spine):
   cheaper to write than to curate, and reproducible from a seed.

Download when the object's identity lives in its **shape or texture and cannot be reduced to a
profile**: cars, shoes, fruit with skin texture, textured sports balls, toy/animal figures, crates with
moulded vents, chess knights, tools, furniture, rocks and plants.

## 3. Procedural catalogue (build in `archetypes.py`, one class = one `Archetype`, name `proc:<class>`)

All footprints are taken from the layer exactly as today (disc radius, min-area rect, ring hole).
Colourable region = the surface the `keep_hue` tint multiplies; "whole" means 100 % of the silhouette.

| class | build recipe (one line) | footprint class | colourable region | real size (for height ratio) |
|---|---|---|---|---|
| `lego_brick` | bevelled box (r 0.3 mm) + stud grid Ø4.8 × 1.7 mm at 8 mm pitch fitted to the rect (1×n, 2×n by aspect); ABS roughness 0.35, clearcoat 0.1 | rect / square | whole (studs included) | 2×4: 31.8 × 15.8 × 9.6 mm |
| `domino_tile` | slab with r 1 mm edges; optional pip recesses (off for coloured toppling sets); stands on its 8 mm edge in side views | rect (side) / rect (top) | whole | 48 × 24 × 7.5 mm |
| `die` | cube, 1.5 mm bevel, pips = spherical recesses Ø2.6 mm (face value from seed); pip colour auto black/white by body L* | square | body (pips ≤ 16 % of a face) | 16 mm |
| `billiard_ball` | sphere; solid colour; white number disc Ø20 mm with numeral (`decal_print`) placed on the equator facing away from the camera; phenolic roughness 0.3 (satin, not gloss) | disc | whole (number spot at the rim) | Ø 57.15 mm |
| `bowling_ball` | sphere + 3 finger-hole booleans Ø25 × 30 mm clustered 30° off the view axis; optional two-tone swirl = noise mix of two lightness levels of the *same* hue; roughness 0.25 | disc | whole | Ø 218 mm |
| `plain_ball` | sphere, matte plastic roughness 0.5 (ball-pit / bouncy / croquet / bocce ball) — the default colourable sphere for any hue | disc | whole | Ø 70 / 92 / 107 mm |
| `tennis_ball` | sphere + felt roughness 0.9 + seam curve as a lighter 3 mm stripe (parametric two-lobe seam) | disc | whole | Ø 67 mm |
| `poker_chip` / `checker` / `bottle_cap` | `coin` lathe profile + edge notches (8 or 16) or crown crimp (21 flutes); matte | disc | whole | Ø 39 × 3.3 mm / Ø 32 × 6 mm |
| `coin_metal` | `coin` profile + reeded rim (radial displacement) + face relief (bump only) — **`free` colour only** (metal is banned on answer surfaces) | disc | none (metal) | Ø 24 × 1.75 mm |
| `saucer_cone` | lathe: hollow dome frustum + 15 mm flange (field-marker "disc cone"); PVC roughness 0.4 | disc | whole | Ø 190 × 50 mm |
| `traffic_cone` | lathe cone on a square base; white bands optional (`free` only) | square (top-down) / triangle-ish (side) | orange body | 360 × 360 × 500–700 mm |
| `floor_tile` / `rubber_mat` / `card` | `tile` + 2 mm grout chamfer, or interlocking-edge bevel, or paper card 0.3 mm | any polygon | face | 300 / 600 mm / A6 |
| `book` | box + cover overhang 3 mm + inset page block (cream, 0.1 mm stripe bump) + rounded spine; spine-on for standing rects (thickness = rect width); optional title `decal_print` | rect | cover (+ spine) | 240 × 160 × 30 mm |
| `hoop` / `ring_toss` / `gasket` | `ring_hoop` torus with tube radius from the ring's hole; rubber roughness 0.6 | ring | whole | Ø 130 × 20 / Ø 900 × 25 mm |
| `tyre` | torus with a tread bump (procedural grooves) and a dark rim disc inside the hole; rubber; **`free`/structure only** (black) | ring | none (black rubber) | Ø 600 × 165 mm |
| `road_sign` | steel post Ø60 + panel (disc Ø600 / triangle 700 / octagon 750) with `decal_print` face; side views | disc / triangle / polygon (side) | panel face | Ø 600 mm |
| `wood_block` / `cube` | `block` + 2 mm bevel, painted; letters off | square / rect | whole | 40 mm |
| `cardboard_box` / `crate_top` | box with tape-seam bump and flap lines; plastic crate = box with vent booleans on the **sides only** (top face solid, so the top-down silhouette stays exact) | rect / square | whole | 400 × 300 × 250 mm |
| `wedge` | `prism` + filleted outer edge (cheese / cake / pizza slice) | triangle / polygon | whole | 120 mm |
| `bottle_hdpe` / `can_labelled` | lathe (body Ø65 × 220 with shoulder + cap Ø30; can Ø66 × 122 with rolled rim) + label band covering 90 % of the height — top-down shows cap/lid, so **side views or `free` only** | disc (top) / rect (side) | label / body | Ø 65 × 220 mm |
| `mug` / `stacking_cup` | lathe (tapered cup Ø80 × 95) + torus-segment handle; glazed both sides so the top-down interior is the colour too | disc (handle costs ≈ 10 % IoU) | whole | Ø 80 × 95 mm |
| `plate` / `coaster` / `lid` | `puck` profile with rim; ceramic / cork | disc | face | Ø 260 × 20 / Ø 100 × 5 mm |
| `chess_piece` (pawn, rook, bishop, queen, king) | 5 lathe profile tables; stained-wood roughness 0.5; **knight is downloaded** (Poly Haven `chess_set`) | disc | whole | king h 95, base Ø 38 mm |
| `candle` / `peg` / `bollard` | `peg` profile variants (tea light Ø38 × 16; dowel; bollard Ø100 × 900 side) | disc | whole | – |
| `fruit_lathe` (orange, apple, lemon) | lathe + low-frequency noise displacement + peel bump; realistic hues only — an off-hue answer disc falls back to `plain_ball` | disc | whole | Ø 75 / 80 / 60 × 85 mm |
| `toy_car` | chassis box + cabin box + 4 wheel cylinders inside the rect; fallback for rect movers of aspect 1.8–2.6 when no downloaded car matches | rect | body | 1:24 die-cast: 180 × 75 × 55 mm |
| `coin_stack` / `chip_stack` | n `coin` profiles with 0.2 mm grooves; height from `height_rule` | disc | whole | – |

Materials: all answer-bearing classes use `solid_material` (roughness 0.3–0.6, metallic 0, no clearcoat
above 0.1, no transmission) — the existing dark-solid L* 25 floor and AgX/PBR-Neutral selection apply
unchanged. Every recipe stays inside the footprint disc/rect at any render resolution (the `_Cylinder`
rule), so placement/silhouette gates behave exactly as for today's pucks.

## 4. Fetch plan (curated; candidates fetched × 3–5 for contact-sheet selection, then pruned)

| class | source | ids / URL pattern | licence | keep | bytes (kept) |
|---|---|---|---|---|---|
| fruit (apple, lemon, lime, pear, pomegranate, bananas, kiwi, lychee, avocado, ginger) | Poly Haven | `food_apple_01` (7k, 98 mm), `lemon` (4k), `food_lime_01`, `food_pears_asian_01` (12.6k), `food_pomegranate_01`, `bananas` (47k), `food_kiwi_01`, `food_lychee_01`, `food_avocado_01` — 1k glTF via `/files/<slug>` | CC0 | 10 | ≈ 15 MB |
| textured sports balls | Poly Haven; YCB | `football` (4.3k, Ø222), `dirty_football` (37k), `baseball_01` (2.7k, Ø75), `american_football`; YCB `053_mini_soccer_ball`, `054_softball`, `055_baseball`, `056_tennis_ball` (5.5 MB), `057_racquetball`, `058_golf_ball` | CC0; CC-BY 4.0 | 10 | ≈ 45 MB |
| bowling ball (textured, for `free`/non-answer roles) | Objaverse `bowling_ball` (38) | curate 3 with `license ∈ {by, cc0}`; GLB via `object-paths` → HF resolve | CC-BY / CC0 | 3 | ≈ 30 MB |
| cars, pickups, buses (hero movers for 2:1 rects; parked rows as dressing) | Objaverse `car_(automobile)` 102, `race_car` 122, `pickup_truck` 109, `bus_(vehicle)` 71; Khronos `ToyCar`; Poly Haven `covered_car` (12.6k, 4.38 m) | curate 8 cars + 2 pickups + 1 bus; `ToyCar.glb` (5.4 MB); `covered_car` for dressing | CC-BY / CC0 | 12 | ≈ 150 MB |
| wheels / tyres / rims (dressing) | Poly Haven `old_tyre` (2.9k, Ø600), `rusted_wheel_rim_01/02`; Objaverse `wheel` 77 | slugs; curate 2 | CC0; CC-BY | 4 | ≈ 12 MB |
| traffic cones, stop signs, traffic lights (structure / `free`) | Objaverse `cone` 141, `stop_sign` 55, `traffic_light` 79; Poly Haven `WetFloorSign_01` (228 polys) | curate 3 + 2 + 2 | CC-BY / CC0 | 8 | ≈ 60 MB |
| coloured wood blocks, cubes, Duplo, dice, marbles, stacking cups (colour-matched picks) | YCB | `070-a/b_colored_wood_blocks` (10.7 MB), `036_wood_block`, `073-a…g_lego_duplo` (6.0 MB each), `062_dice` (4.1 MB, 16,384 faces, 17 mm), `063-a/b_marbles`, `065-a…j_cups`, `061_foam_brick`, `077_rubiks_cube`, `071_nine_hole_peg_test` | CC-BY 4.0 | 26 | ≈ 180 MB |
| cans, boxes, bottles, mug, bowl, plate | YCB; Poly Haven; GSO | YCB `002/005/007/010` cans, `003/004/008/009` boxes, `006/021/022` bottles, `025_mug`, `024_bowl`, `029_plate`; Poly Haven `russian_food_cans_01` (1.3k), `wine_bottles_01`, `small_oil_can_01`, `wooden_bowl_01`, `pot_enamel_01`, `tea_set_01`; GSO "Bottles and Cans and Cups" (53) curate 6 | CC-BY; CC0; CC-BY | 26 | ≈ 220 MB |
| shoes (sorting / rack domains) | GSO "Shoe" (254) | curate 10 distinct silhouettes/colours, `…/models/<name>.zip` | CC-BY 4.0 | 10 | ≈ 80 MB |
| toys, animal figures, plush (animal-sorting, toy-arena domains) | GSO "Toys" 150 / "Action Figures" 17 / "Stuffed Toys" 3; Objaverse `rabbit` 119, `turtle` 90, `penguin` 103, `duck` 33, `teddy_bear` 123; Poly Haven `rubber_duck_toy` (4.3k) | curate 8 GSO + 6 Objaverse + 1 | CC-BY; CC-BY/CC0; CC0 | 15 | ≈ 150 MB |
| crates, bins, buckets, barrels, baskets, boxes (recycling / warehouse / market) | Poly Haven | `plastic_crate_01/02/03`, `wooden_crate_01/02`, `cardboard_box_01` (17k), `metal_trash_can` (14k), `wooden_bucket_01/02`, `Barrel_01` (2.7k), `wine_barrel_01`, `wicker_basket_01/02`, `plastic_container`, `treasure_chest`; Objaverse `crate` 100 (2) | CC0; CC-BY | 16 | ≈ 45 MB |
| books (real, for shelves as dressing) | Poly Haven | `book_encyclopedia_set_01` (67k), `decorative_book_set_01` (113k), `binder_notebook` | CC0 | 3 | ≈ 10 MB |
| chess set (knight + reference proportions) | Poly Haven | `chess_set` (76,920 polys, 553 mm board; pieces as separate material groups) | CC0 | 1 | ≈ 6 MB |
| clocks, bulbs, lanterns (T2 clock/light families, dressing) | Poly Haven; Khronos | `wall_clock` (3.7k), `alarm_clock_01`, `mantel_clock_01`, `lightbulb_01` (4.4k), `Lantern.glb`, `BoomBox.glb` | CC0 | 6 | ≈ 35 MB |
| tools, furniture, carts, ladders, rocks, plants (dressing outside the play area) | Poly Haven | `hand_truck`, `tool_cart`, `wooden_ladder`, `boulder_01` (124k → decimate), `potted_plant_01/02`, chairs/tables/shelves per world category | CC0 | 30 | ≈ 120 MB |
| low-poly car kit (parking-row dressing fallback only) | Kenney | `kenney_car-kit.zip` (45 files) | CC0 | 1 zip | ≈ 10 MB (unmeasured) |
| **total kept** | | | | **≈ 180 assets** | **≈ 1.2 GB** (candidates fetched ≈ 4 GB, pruned; PVC has 31 TB free) |

### Mechanics

* **Manifest → fetch → bake → index**, all from a CPU pod (`think-gen-jupyter` or a `b500-assets`
  Job; Nautilus egress reaches HF, dl.polyhaven.org, S3, fuel.gazebosim.org, raw.githubusercontent.com
  without credentials — verified from the workstation, re-verify once from the pod).
  * `configs/bench500/model_manifest.json`: one entry per asset — `id`, `class`, `source`, `source_id`,
    `url(s)`, `licence`, `attribution` (author, title, link), `sha256` (filled on first fetch and pinned).
  * `scripts/bench500/fetch_models.py --manifest … --out /outputs/bench500-blender/assets/models/<source>/<id>/`
    writes the raw files plus `SOURCE.json` (`source`, `licence`, `url`, `attribution`) — the sidecar
    `asset_index.py` already reads for PBR sets.
  * `scripts/bench500/bake_model.py` (Blender 4.3.2 `-b`): import (`bpy.ops.import_scene.gltf`, bundled;
    `bpy.ops.wm.obj_import` for YCB/GSO with `up_axis='Z'`), join to **one object**, Z-up, origin at the
    base centre, unit metres, decimate to ≤ 100k faces, textures ≤ 2k, insert a `tint` multiply node before
    every base-colour input, write `<id>.blend` with the object named `<id>`. The engine appends from the
    library (`bpy.data.libraries.load`) — one code path for every source, no importer at render time.
  * `asset_index.py` gains a `models` section: measured `bbox_m`, `faces`, `top_fill` (silhouette / bbox
    area from a top-down ID render), `top_mean_rgb`, `colour_slots` + `colour_coverage`, `tintable`
    (99th-percentile texel ≤ 0.95 and chroma spread ≤ 3 on the colour slots), `centroid_height_frac`,
    `licence`, `sha256`. Deterministic, so plans pin its sha256 as they do now.
* **Objaverse specifics**: `objaverse.load_lvis_annotations()` → candidate uids per category →
  `objaverse.load_annotations(uids)` → keep `license ∈ {'by','cc0'}` and `isDownloadable` → contact sheet
  (5 thumbnails ship in the annotation) → curate → `load_objects`. Record `name`, `user.username`,
  `viewerUrl`, `license` in `SOURCE.json` — CC-BY attribution is mandatory and is emitted into
  `docs/real-v2/ATTRIBUTION.md` by the fetch script.
* **Attribution file** lists every CC-BY asset (YCB, GSO, Objaverse, Khronos CC-BY) with title, author,
  source URL and licence URL; CC0 assets are listed for provenance only.

## 5. Ingest acceptance (an asset enters the catalogue only if every row passes)

| check | threshold | why |
|---|---|---|
| licence | `∈ {CC0, CC-BY 4.0}` from the source record, not the file name | hard rule |
| geometry | one object after join; ≥ 90 % of faces in the largest connected component; no animation, no cameras/lights; faces 500–100k post-decimate | rigid-only engine, gate sees one pass index |
| scale sanity | `bbox_m` within 0.3–3× the class's real size (catalogue prior) — else rescale by the prior and flag | Objaverse units are arbitrary |
| footprint fit | `top_fill` ≥ 0.75 for answer-bearing use, ≥ 0.4 for dressing; `aspect` recorded; a class may bind only to elements whose min-area-rect aspect is within ±30 % | silhouette ≥ 0.5 / placement ≤ 1.5 % |
| colour for `keep_hue` | `colour_coverage` ≥ 0.6 **and** `tintable`, or a measured `top_mean_rgb` (pick-by-colour path) | colour gate hue ≤ 18° |
| material | metallic 0 on colour slots, transmission 0, clearcoat ≤ 0.1, roughness ≥ 0.25 on answer use | reseed constraint 3 |
| render probe | one 256 px top-down Cycles render at 16 spp on a neutral L* 85 ground: the gate's own `mark_visibility`/colour functions must pass on the probe | the visibility MIN over marks demands near-certain contrast per object |

## 6. Risks and open items

* **Cars barely bind.** Only rect movers of aspect ≈ 2:1 can take a car; most answer-bearing movers are
  discs/squares. Parking-lot worlds will mostly show cars as dressing and use cones/pucks/tyres as the
  gated objects — say so in the card, do not force it.
* **Baked colour on scans.** YCB cups/Duplo/blocks and GSO items come in their own colours; the
  pick-by-colour rule covers maybe a third of recovered hues. Everything else falls to the procedural
  class, which is the intended outcome, not a failure.
* **Top-down cans/bottles/mugs show lids and rims**, not the label — bind them only in side-view families
  or as `free` dressing.
* **Side-view families (10 cards)** need the object's *side* silhouette to match the rect (dominoes,
  books spine-on, bottles): the catalogue must store both top and side `fill`/`aspect`.
* **O-25 isometric bricks** are polygons of an isometric drawing; a real LEGO brick under an oblique camera
  will not reproduce that polygon — keep `extruded_slab` + stud decal there and flag the family.
* **WaterBottle (Khronos) licence** not confirmed from its README; verify before use.
* **Sketchfab** is the only source with deep CC-BY pools for dominoes/billiard/lego/chess/tyres; it needs
  an account token. Not required by this plan; revisit only if procedural builds are rejected on look.
* Render cost: ≈ 180 baked assets at ≤ 100k faces / 2k textures add tens of MB per scene; keep dressing
  instanced (`collection instances`) and cap per-scene imported faces at 2 M.
