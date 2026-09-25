# Blender builder inventory — `design_previews` (A) vs `bench500` (B)

Build sheet for the ~500-design natural-domain campaign. Read-only survey, 2026-09-17.
Every claim carries a `file:line` anchor. Nothing in either codebase was modified.

## File map

**A — the quality bar** (16 videos D1–D4 / C1–C4 / P1–P4 / R1–R4), under
`/Users/kuntalkokate/svcl-projects/vbvr-realignment/scripts/design_previews/`:

| file | lines | role |
|---|---|---|
| `render_designs.py` | 1387 | primitive layer + v1 twenty-scene builders (A1–A10 route, B1–B10 chain) |
| `v2_assets.py` | 1304 | v2 detail layer: `rounded`, `recesses`, object builders, props, `contextual_scene` |
| `render_v2.py` | 934 | v2 driver: Bullet chain bake, route replay, illumination, render settings |

Supporting: `prepare_inputs.py` (source motion extraction), `run_cluster_v2.sh`
(cluster runner, 1280×800 / 48 spp), `build_review_v2.py`, `README.md`.
Design brief: `/Users/kuntalkokate/svcl-projects/vbvr-realignment/docs/design-preview-v2-ideas.md`.

**B — the current bench500 stack**, under
`/Users/kuntalkokate/svcl-projects/vbvr-bench500-blender/scripts/bench500/`:

| file | lines | imports `bpy`? | role |
|---|---|---|---|
| `archetypes.py` | 1975 | yes | mesh generators, material generators, 20 v1 archetype classes |
| `real_objects.py` | 1542 | yes | 39 `proc:<key>` real-v2 object classes + registry + standalone `build()` |
| `real_object_shapes.py` | 915 | **no** | catalogue, lathe profiles, feature layouts, carrier rules |
| `real_objects_base.py` | 421 | yes | `RealObject` base class, `RealParams`, shared helpers |
| `engine_geometry.py` | 1905 | **no** | camera model + plane mapping + polygon/mask math + 3 lathe profiles |
| `environments.py` | 1707 | **no** | environment registry, colour science, surface/HDRI resolution, prop layout |
| `environment_build.py` | 310 | yes | spec-dict → Blender object (the link `environments.py` hands off to) |
| `blender_engine.py` | 2826 | yes | scene assembly, camera, lights, dressing, render loop |
| `cue_kinds.py` | ~1050 | **no** | 8 new cue-primitive kinds beyond `engine_geometry.cue_primitives` |

Lifted-from source: `/Users/kuntalkokate/svcl-projects/vbvr-bench500-blender/scripts/themes/render_real_variants_blender.py`
(**10,483 lines**, imported as `rr` at `blender_engine.py:64` and `archetypes.py:43`).

Shared asset root (both stacks): `assets/theme-real-v3/` — `pbr/` scanned sets (ambientCG,
CC0), `hdri/` 2K environment maps (Poly Haven, CC0), `textures/` PNGs.
The full set lives at
`/Users/kuntalkokate/svcl-projects/vbvr-realignment/outputs/bench500-blender/assets-local/theme-real-v3/`
(**65 PBR sets, 25 HDRIs**); the checked-in `assets/theme-real-v3/` is a 34-set / 25-HDRI subset.

---

## 1. Geometry helpers in A

### 1.1 Primitive layer (`render_designs.py`) — all generic, all reusable

| fn | anchor | signature | purpose |
|---|---|---|---|
| `rgba` | `render_designs.py:57` | `rgba(c)` | 8-bit sRGB → scene-linear, full piecewise EOTF (`v/3294.6` below 10.31475, else `((v/255+0.055)/1.055)**2.4`) |
| `root` | `:129` | `root(name, loc=(0,0,0), parent=None)` | empty as transform/animation pivot |
| `finish` | `:137` | `finish(o, name, material, parent=None)` | name + material-append + parent; tail of every builder |
| `box` | `:145` | `box(name, loc, size, material, parent=None, bevel=0.025)` | cube scaled to exact `dimensions`, scale applied, **BEVEL 3-seg clamped to `min(size)*0.2` + WEIGHTED_NORMAL** |
| `sphere` | `:158` | `sphere(name, loc, radius, material, parent=None, scale=(1,1,1))` | 24×12 UV sphere, all-smooth; non-uniform `scale` gives ellipsoids (leaves, wing cases, spoon bowls) |
| `cyl` | `:167` | `cyl(name, loc, radius, depth, material, parent=None, axis="Z", vertices=32)` | cylinder on X/Y/Z; side-smooth, cap-flat via `use_smooth = len(p.vertices)==4`; 2-seg edge bevel |
| `torus` | `:182` | `torus(name, loc, major, minor, material, parent=None, axis="Z")` | 32×8 torus, smooth |
| `mesh` | `:194` | `mesh(name, verts, faces, material, parent=None)` | raw `from_pydata` escape hatch |
| `tube` | `:203` | `tube(name, coords, radius, material, parent=None)` | POLY **curve** with `bevel_depth`, `bevel_resolution=3` — workhorse for cables, spokes, bristles, coils, brushstrokes, NFC windings, reeds, scoring marks |
| `text` | `:218` | `text(name, body, loc, size, material, parent=None, plane="XY", align="CENTER")` | real `FONT` curve, `extrude=0.001`, XY or XZ plane |
| `lathe` | `:233` | `lathe(name, profile, material, parent=None, center=(0,0,0), n=48)` | revolve `[(z,r), …]`, 48 segments, both caps, quads smoothed |
| `offset_path` | `:307` | `offset_path(path, distance, z)` | parallel offset of a polyline by its gradient normal |
| `ribbon` | `:314` | `ribbon(name, path, width, z, material)` | swept flat band along a path (roadways, ballast, canal water, conveyor, lanes) |
| `sign` | `:321` | `sign(label, loc, m, size=0.2, width=1.6)` | backing box + lettering |
| `wheel` | `:326` | `wheel(parent, x, y, r, m)` | tread cylinder + 2 rims + 12 spoke tubes on a spin pivot; self-registers in `ANIM` |

`common_mats()` `:257` returns the shared palette dict consumed by nearly every builder:
`red, blue, black (noise 0.15), white, steel, brass, glass, wood (PBR Wood062), pale, green`.

### 1.2 Detail layer (`v2_assets.py`) — the v1→v2 quality jump

| fn | anchor | signature | purpose | generic? |
|---|---|---|---|---|
| `bevel` | `v2_assets.py:68` | `bevel(ob, radius=0.006, segments=3)` | fine manufactured edge + WEIGHTED_NORMAL | generic |
| `rounded` | `:75` | `rounded(name, loc, size, material, parent=None, radius=0.07, edge=0.003)` | **rounded-rectangle XZ outline extruded along Y**: 9 points per corner arc → 36-pt outline, corner radius `min(radius, w*0.48, h*0.48)` independent of the thin Y axis, then a fine bevel clamped to `d*0.18`. The single most-reused v2 primitive (22 calls in `phone`, 6 in `domino`, 4 in `chocolate`) | **generic** |
| `screw` | `:146` | `screw(parent, x, y, z, mat, radius=0.014)` | 16-seg recessed head + slot box | generic |
| `pip_layout` | `:158` | `pip_layout(n) -> [(x,z)]` | conventional domino pip arrangements 0–6 as ±1 grid coords | generic (domino domain) |
| `recesses` | `:170` | `recesses(body, spots, front, pipmat, parent, radius)` | **N sphere cutters joined into one mesh → single EXACT BOOLEAN DIFFERENCE → `modifier_apply` → cutter deleted → a hand-built concave 6-ring/24-seg spherical cap added inside each well.** Real recessed geometry, not a disc on the face | **generic** (any spherical well: pips, dimples, finger holes, button dishes) |
| `tablet_segment` | `:302` | `tablet_segment(parent, bounds, face, material, depth=0.05)` | one moulded chocolate segment via `rounded` | choc-named, trivially generic |
| `lens` | `:480` | `lens(parent, x, y, z, r, m)` | machined ring + black surround + coated optic disc + flattened-sphere coating reflection | **generic** (any camera/optic) |
| `cup` | `:903` | `cup(loc, parent=None, scale=1, color=(231,224,203))` | lathed wall + espresso crema disc + torus handle + lathed saucer | **generic prop** |
| `tray` | `:925` | `tray(loc, size, material, parent=None, wall=0.09)` | base + 4 walls | **generic prop** |
| `paper` | `:948` | `paper(loc, size, material, parent=None, angle=0)` | **15×15 grid sheet with edge-weighted sinusoidal curl**, `z = 0.003 + (0.012·sin(1.8i+0.7j) + 0.008·cos(2.2j))·((|x|/(w/2))^5 + (|y|/(d/2))^5)` — the cloth/paper helper | **generic** |
| `plant` | `:971` | `plant(loc, scale=1)` | lathed terracotta pot + PBR soil + 11 golden-angle (2.399 rad) stems with flattened-sphere leaves | **generic prop** |

Dimension table `DIMS` `v2_assets.py:52-65` fixes real subtype proportions per design
(width, depth, common height 1.60) — e.g. P2 `(0.78, 0.116, 1.60)` vs P4 `(0.84, 0.205, 1.60)`.
Local convention, stated at `:50`: **front is −Y, width X, upright height Z.**

### 1.3 Object builders — hardcoded to one design (useful as recipes, not as APIs)

| builder | anchor | static primitive calls | notes |
|---|---|---|---|
| `car` | `render_designs.py:342` | 20 (15 box, 4 wheel, 1 cyl) | `train=True` variant: chassis/housing/cab/glazing/roof/exhaust/couplers |
| `knight` | `:380` | 4 | lathed pedestal + 10-pt extruded horse-head profile + BEVEL 3-seg + eyes + 6 mane tubes |
| `toppler(kind, index, w, h, m)` | `:744` | 43 | v1 nine-way switch B1–B10: domino/LEGO studs/book (24 page edges)/phone/chocolate/cereal/frame/eraser/perfume/lathed rook (6 battlements) |
| `domino(kind, index, parent)` | `v2_assets.py:211` | 12 | D1 wood back + cream face + layer-seam tube + boolean pips + concave inlays + engraved divider + brass spinner pin; D2 tinted acrylic IOR 1.49; D3 clay body + glaze face + cobalt brushstrokes; D4 timber + visible end grain |
| `chocolate(kind, index, parent)` | `:311` | 15 | C1 asymmetric moulded segments + embossed text; C2 **`TexWave` wafer cross-section revealed by a rotated boolean cut**; C3 32 embedded crumbs + 8 salt crystals; C4 ridges + painted cocoa-butter strokes + 18 flecks |
| `phone(kind, index, parent)` | `:495` | 48 | P1 12-key keypad loop (`rounded` + 2 `text` each) + nav pad + earpiece slots + LCD; P3 NFC coil (6 windings × 90 pts), flex circuits, 6 screws, clear back IOR 1.46; all: antenna breaks, power/volume buttons, 4 speaker ports, USB-C |
| `camera_dolly` | `render_v2.py:263` | 19 | 3 lens barrels + 3 focus rings + matte box + cooling slots + monitor + cable |
| `pool_cleaner` | `:335` | 10 + 15 cleats | 9 filter vents, 12 scrubber ribs, animated track cleats |
| `sweeper` | `:378` | 18 + 2×34 bristles | glazed cab, wing mirrors, beacon, hopper vents, fleet lettering |
| `narrowboat` | `:449` | 14 | 7-pt shaped hull `mesh` + `a.bevel`, 8 brass window frames, rubbing strips, rope fenders, mushroom vents, tiller |

### 1.4 Motion / physics helpers (generic, worth lifting wholesale)

- **Silhouette contact solver** — `render_designs.py:1016-1098`: `transform_proxy :1016`,
  `intersects :1071` (SAT on convex polygons), `bodies_intersect :1065`,
  `contact_limit :1085` (linear scan + 16-step bisection for the max tip angle before
  interpenetration). `contact_parts(design, width, height) :1021` supplies per-design convex
  strips (rook turned profile as stacked trapezoids, bottle shoulder + cap).
- **Bullet rigid-body bake** — `physics_chain(design, data)` `render_v2.py:24-185`:
  box collision envelopes inflated per design by a decorative-relief table `:29-42`;
  `substeps_per_frame=36`, `solver_iterations=100` `:80-81`; friction 0.64 (0.78 for phones),
  restitution 0.01, linear damping 0.18, angular 0.24, `collision_margin=0.0005`,
  deactivation thresholds `:69-77`; kinematic initiating push frames 1→20 then free `:85-101`;
  pose bake through `evaluated_depsgraph_get()` `:109-120`; settle-quantise when all 9 bodies
  move < 0.0005 over 5 frames `:128-145`.
  **Three hard assertions**: outcome `fallen == [1,2,3,4,5]` and `standing == [6,7,8,9]` `:124`,
  onset monotonicity `:127`, ground penetration `min_z > ground - 0.015` `:155`.
- **Route fitting** — `path_data(data)` `render_v2.py:247-260`: degree-6 polynomial fit over
  de-duplicated x, `assert error <= 1.5` source pixels `:252`, returns `xy, path, heading,
  distances, error`. v1 equivalent raises `ValueError` `render_designs.py:425-426`.
- **Support-extension guard** — `render_v2.py:707-723`: for R1/R3/R4 the environment is
  extended 1.6 units past both path ends along the end headings `:516-529`, then the subject's
  true footprint radius is measured over `p.children_recursive` bound boxes and
  `assert support_clearance > 0.05`.
- **Articulation dispatch** — global `ANIM` list `render_designs.py:49`, consumed per frame at
  `render_v2.py:731-756` and `render_designs.py:719-728`. Kinds: `wheel` (rolls by
  `distance/radius`), `sphere`, `roller`, `leg` (sinusoidal gait), `rotor`, `brush`
  (`distance*8*side`), and **`track`** — a rounded-rectangular belt path parameterisation with
  two straights and two 0.135-radius arcs, `render_v2.py:737-755`.

---

## 2. Material helpers and texture conventions in A

### 2.1 sRGB handling — correct and explicit

`rgba()` `render_designs.py:57-60` implements the full sRGB EOTF. **Every colour in A passes
through it**, including ColorRamp stops (`v2_assets.py:108-110`, `:132-133`, `:353-356`).
The only colour-space call is `tex.image.colorspace_settings.name = "Non-Color"` for
roughness/normal maps at `render_designs.py:117`. **No colour-space bug is noted in any A
comment**, and none was found.

### 2.2 The four material constructors

1. **`mat(name, color, rough=0.48, metal=0, transmission=0, noise=0, emission=0)`** —
   `render_designs.py:63`. Principled; optional `Emission Color` + `Emission Strength` `:74-76`;
   optional **noise→bump** micro-relief (`TexNoise` scale 85 / detail 2 → `Bump` distance 0.018,
   strength = `noise`) `:77-85`. Cached by name in the module-level `MATS` dict `:48`, so the
   same name is reused across objects.
2. **`pbr(key, fallback, scale=1)`** — `render_designs.py:90-126`. Scanned-set loader from
   `ASSETS/pbr/<key>/`, globbing `*Color*`, `*Roughness*`, `*NormalGL*` and skipping dotfiles
   `:94`, `:109`. **BOX projection with `projection_blend = 0.12`** `:114-115`, driven from
   `TexCoord.Object` through a `VectorMath SCALE` node so tiling is a per-call argument
   `:98-102`. Non-colour maps forced `Non-Color` `:116-117`; normal through `NormalMap` at
   strength 0.35 `:120-123`.
   **Trap:** if no `*Color*` file matches it silently returns the flat fallback colour
   `:95-96` — no warning. Six keys A references (`Asphalt033`, `Concrete048`, `Fabric029`,
   `Fabric049`, `Ground033`, `Wood051`) are absent from the checked-in 34-set
   `assets/theme-real-v3/pbr` and present only in the 65-set `assets-local` tree that the
   README's reproduce command actually passes as `--assets`.
3. **`surface(name, color, roughness, scale=80, strength=0.10, metal=0, transmission=0)`** —
   `v2_assets.py:99-118`. Procedural grain: `TexNoise(detail 3)` → `ColorRamp` between
   `0.82×color` (pos 0.18) and `color` (pos 0.84) → Base Color, **and the same `Fac` → `Bump`**
   (distance 0.006). Used for aged cream, stoneware clay, pooled glaze, rugged rubber, folded
   foil, sourdough crust, terracotta, room plaster, pool water.
4. **`wood(name, color=(85,49,26), axis=(5,5,0.32), rough=0.42)`** — `v2_assets.py:121-143`.
   Anisotropic grain: `TexCoord.Generated` → `VectorMath MULTIPLY` by a **non-uniform `axis`**
   (this is what makes it grain rather than blobs) → `TexNoise(scale 5, detail 4)` → ramp
   `0.42×color`→`color` + Bump 0.13/0.009. End grain is the same fn with `axis=(5,1,5)`
   `v2_assets.py:275`.

### 2.3 One-off node graphs worth stealing

- **Wafer cross-section** `v2_assets.py:345-359`: `TexCoord.Generated` → `ShaderNodeTexWave`
  (`bands_direction="Y"`, scale 2.1, distortion 0.12) → `ColorRamp` (0.18 dark / 0.38 pale)
  → Base Color. Assigned as a second material slot and applied only to the faces the boolean
  cut exposed (`:384-386`, selected by `polygon.center.z > h-0.32 and polygon.normal.z > 0.25`).
- **Screen graphics as flat ribbons, not tubes** `v2_assets.py:800-820`: the comment records
  the reason — *"Screen graphics are flat, beneath the apparent glass surface. Cylindrical
  curves would read as wires glued to the display."* Text on screens gets `data.extrude = 0`
  `:830`, `:840`.

### 2.4 Roughness / IOR conventions in A

| range | use |
|---|---|
| 0.065–0.17 | optics, coated lenses, clear glass, acrylic, marble-polish |
| 0.20–0.35 | enamel, glaze, chocolate couverture, brushed aluminium, satin metal |
| 0.40–0.60 | plastics, timber, painted surfaces, rubber keypads |
| 0.70–0.95 | rubber, paper, kraft, plaster, bread crust, page edges |

Metallic only for steel (0.75), brass (0.65–0.8), optical coatings (0.45–0.5), solar cells (0.3).
Explicit IOR where it matters: acrylic **1.49** `v2_assets.py:233`, phone rear glass **1.46**
`:711`, pool water **1.333** `render_v2.py:610`. Transmission 0.1–1.0.
**Clearcoat is never used anywhere in A.**

---

## 3. Lighting, camera, world, render settings, motion baking in A

### 3.1 World — HDRI *and* area lights, always both

`studio(hdri="art_studio_2k.hdr", power=1)` `render_designs.py:290-304`:
new World, `Background` strength `0.4*power`, `ShaderNodeTexEnvironment` loaded from
`ASSETS/hdri/<name>` `:298-302` with a flat blue-grey `(0.35,0.4,0.45)` fallback if the file is
missing, then **two area lights on top**: "Large window" 1200 W size 6 at `(-3,-4,8)` and
"Soft fill" 800 W size 5 at `(4,2,6)`. `area(name, loc, energy, size, target, color)` `:281-287`
creates DISK-shaped area lamps aimed with `to_track_quat("-Z","Y")`.

**v2 upgrade — the camera-ray split.** `illumination(kind)` `render_v2.py:188-213`:
calls `studio(..., 0.6)`, then inserts `LightPath.Is Camera Ray → MixShader` so the
**HDRI lights and reflects while the camera sees a flat `(115,123,119)` background**
`:196-205`. Stated reason at `:189`: *"HDRI supplies reflections and illumination but cannot
appear as an unrelated room."* Adds two coloured keys — warm "Tall side window" 750 W at
`(-4,-3,6)` colour `(1,0.9,0.75)`, cool "Cool room bounce" 420 W at `(3,3,4)` colour
`(0.76,0.87,1)` `:206-207`. For R2 and D2 the two softboxes are relocated to
`(8,-9,9)` / `(-8,-8,6)` so their reflections leave the task strip on water and polished
stone `:208-213`.

HDRI selection: `farmland_overcast_2k.hdr` for outdoor kinds (D4, R3, R4 in v2; A1, A6, A7, A10
in v1), `art_studio_2k.hdr` otherwise — `render_v2.py:190`, `render_designs.py:711-713`.

### 3.2 Camera

`camera(loc, target, lens=48)` `render_designs.py:272-278` — aim by `to_track_quat("-Z","Y")`,
sets `scene.camera`.

| scene | position | target | lens |
|---|---|---|---|
| v1 route | `(2.2, -8.8, 11.8)` | `(0,0,0.12)` | 48 mm — `render_designs.py:710` |
| v1 chain | `(1.0, -14.7, 7.0)` | `(0,0,0.65)` | 48 mm — `:1236` |
| **v2 chain** | `(-7.1, -13.5, 7.4)` | `(0, 0.25, 0.54)` | **60 mm** — `render_v2.py:237` |
| v2 chain D4 / C4 | `(-7.8,-14.2,6.2)` / `(-8.5,-16.5,9.4)` | same | 60 mm — `:238-241` |
| v2 route | `(2.5, -9.6, 10.8)` | `(0,0,0.25)` | 45 mm with support extension, else 49 — `:724` |

The v2 chain framing is deliberate — `render_v2.py:236`: *"Broad three-quarter view makes
layered fronts and object thickness visible."*

**Second detail render.** After the clip, the camera is moved to
`target + (-3.1,-3.6,1.55)` @ **55 mm** (chain, targeting "Tracked object 2") or
`target + (2.7,-3.5,2.6)` @ **56 mm** (route), one `detail.png` is rendered, then position,
rotation and lens are restored — `render_v2.py:903-923`. Purpose per `README.md`:
*"a separate first-frame detail image for appreciating small asset features."*

### 3.3 Render settings

`configure(args, data)` `render_v2.py:770-814` (v1 equivalent `render_designs.py:1276-1297`):

| setting | v2 | v1 |
|---|---|---|
| engine | CYCLES | CYCLES |
| samples | 40 default, **48 on cluster** (`run_cluster_v2.sh:38`) | 32 |
| denoising | `use_denoising=True`, `use_animated_seed=False`, `adaptive_threshold=0.035` | same |
| bounces | `max_bounces=8`, `transmission_bounces=8` | `max 6`, `diffuse 2`, `glossy 3`, `transmission 6` |
| resolution | `size × round(size*0.625/2)*2` → 1280×800 | `size × round(size*2/3/2)*2` → 960×640 |
| output | PNG, RGB, `film_transparent=False`, threads FIXED 4 | same |
| **colour management** | **`view_transform="AgX"`, `look="AgX - Medium High Contrast"`** `:790-791` | same `render_designs.py:1296-1297` |
| persistent data | `use_persistent_data=True` | same |
| GPU | OPTIX→CUDA (`--device gpu`) or METAL; OPTIX denoiser when available `:796-813` | same |

### 3.4 Motion authoring and frame baking

- Keyframes inserted per frame in the scene loop (`render_v2.py:726-756`,
  `render_designs.py:714-728`); afterwards **every fcurve keyframe is forced `LINEAR`**
  `render_v2.py:842-846`, `render_designs.py:1323-1327`. In `physics_chain` the `kinematic`
  channel is forced `CONSTANT` instead `render_v2.py:106`.
- **Pose cache.** Frames render one at a time; the tuple of
  `(location, rotation_euler, rotation_quaternion, scale)` rounded to 6 dp across all animated
  objects keys a cache, and an identical pose is served by `shutil.copy2` of the earlier PNG
  rather than a re-render — `render_v2.py:883-901`, counted as `identical_pose_frames_reused`.
  This is what makes the source's final still hold nearly free.
- Every run writes `render.json` with `motion_validation` (the full physics/route record),
  camera `matrix_world` + lens, engine/samples/denoiser/devices, and a **SHA-256 over all three
  source files** — `render_v2.py:847-874`. `release_certified: False` and `not_pixel_exact:
  True` are recorded explicitly.

---

## 4. Props, dressing, and keeping them clear of the action (A)

All of it is in **`contextual_scene(kind)` `v2_assets.py:1008-1305`** (v2) and the inline
`elif` chain `render_designs.py:1129-1200` (v1). Entirely hand-authored — there is no scatter,
sampler or rejection loop anywhere in A.

### 4.1 Room envelope first

Docstring `v2_assets.py:1009`: *"Full surfaces and side props, with a real room envelope
instead of visible HDR floor."*

- Continuous working surface `16 × 12 × 0.36` at `z = -0.18`, PBR keyed per design —
  `:1011-1021` (Wood048 / Wood062 / Marble012 / Concrete033 / PavingStones037 / Rubber004).
- Back wall `24 × 0.25 × 6` at `y = 4.4` in a per-design plaster colour from the `wallcol`
  dict `:1022-1034`, built with `surface(..., 0.95, 35, 0.08)` `:1055-1056`; skirting board
  `:1057-1062`.
- **Two window-frame boxes at `x = -7.6, -6.2`** whose only job is to cast setting-specific
  shadows — `:1063-1065`, commented *"Side window's physical frame casts setting-specific
  shadows."*
- D4 replaces the wall with a `Bricks031` garden wall + 2 `plant()` + a canvas games bag with
  printed text and two rope-handle tubes `:1035-1053`.
- v1 equivalent: tabletop `14 × 6 × 0.4` with a per-design PBR ground from a `grounds` dict
  + a `18 × 0.2 × 6` backdrop — `render_designs.py:1108-1128`.

### 4.2 Prop sets, all at `y ≈ +1.9 … +2.8`

| design | props | anchor |
|---|---|---|
| D1 | walnut `tray()` domino box, sliding lid, embossed brass "DOUBLE SIX", `cup(scale=3.2)` espresso + saucer, `paper()` score slip with a 3-line `text` scoreboard, pencil tube | `v2_assets.py:1067-1084` |
| D2 | smoked-acrylic transmissive `tray`, `Fabric054` velvet insert, lathed brass bowl | `:1085-1102` |
| D3 | 3 lathed glaze jars + wooden lids, `paper` sheet, 5 rotated glaze test tiles, brush tube | `:1103-1132` |
| C1–C4 | parchment `paper` strip under the chain `:1134-1135`; then foil sheet + burgundy wrapper with label (C1), wooden pastry board + wrapper + `cup` + 13 hazelnuts (C2), sourdough heel + 3 scoring tubes + lathed salt bowl + 24 salt flakes (C3), polycarbonate mould `tray` + 12 cavities + lathed piping nozzle + folded bag (C4) | `:1137-1226` |
| P1–P4 | shared steel `tray` + 3 two-part precision drivers + 7 randomly scattered screws `:1229-1241`; then SIM envelopes + charger + a **100-point coiled cable tube** (P1), cloth + lathed bottle + spray cap (P2), engineering paper + 7 dimension lines + caliper beam/jaws/readout (P3), closed case + 2 latches + handle tube (P4) | `:1242-1303` |
| v1 B1–B10 | domino storage case, spare LEGO with studs, stacked books, repair tray + screwdrivers, parchment + gift box, lathed breakfast bowl + spoon, print portfolio, ruler with 27 ticks + 4 hex pencils, presentation tray, 32-square chessboard inlay | `render_designs.py:1130-1200` |

### 4.3 How props are kept out of the action

1. **Stated rules in comments.** `v2_assets.py:1136` *"Side props all lie beyond the chain's
   support strip."* · `render_designs.py:1129` *"Side details establish the world without
   entering the contact chain."* · `render_v2.py:692` on the boat wake *"Attached local wake,
   restrained enough not to look like a second path."*
2. **Geometric separation.** Props sit at `y ≈ +2`; the chain sits at `y = 0`; contact
   envelopes are at most 0.52 deep (`v2_assets.py:DIMS` + the relief table `render_v2.py:29-42`).
3. **A computed assertion for routes.** `render_v2.py:707-723` measures the subject's real
   footprint radius over `p.children_recursive` bound boxes and asserts
   `support_clearance > 0.05` against the extended path ends.
4. **A validated outcome for chains.** `physics_chain` refuses to return unless exactly
   objects 1–5 fell and 6–9 stand (`render_v2.py:124-125`), so a prop that entered the chain
   would fail the build rather than ship.
5. **Written into the brief.** `docs/design-preview-v2-ideas.md:203` *"Keep context props
   outside the contact path"*; `:247` *"Place context props beside the action where the viewer
   can see them"*; `:245-246` *"Avoid loose wrappers bridging the gap, illuminated screens
   reacting before contact, or decorative changes that reveal the stopping position."*

---

## 5. B — object builders, the `Archetype` contract, materials, lighting

### 5.1 The `Archetype` contract (`archetypes.py:992-1053`)

Class attributes: `name`, `centred` (relative vs absolute placement), `decal`, `on_surface`,
`transmissive`, `uses_image`. Seven methods:

```python
accepts(fp) -> str | None                     # reason this footprint can't be built, else None
depth(fp, spec) -> float                      # extent along n
centroid_height(depth) -> float
materials(ctx, spec) -> list[Material]        # one per material slot
mesh(ctx, fp, spec, depth, n0, taper, name) -> Mesh
configure(ctx, obj, fp, depth) -> None        # modifiers; this is where add_bevel lives
parts(ctx, fp, spec, depth, n0, taper, relative) -> list[Part]   # extra objects
```

Two placement modes, documented at `archetypes.py:6-14`: **absolute** (vertices in plane
coordinates, ray-compensated per vertex so walls stay edge-on to the camera) and **relative**
(mesh about the footprint centre, engine places and rotates it).

Inputs:
- **`Footprint`** `:103-217` — pixel-edge-exact `rings`, `centre`, `area`, centre-line
  `segments`, `thickness`, `mask`, `PlaneMapping`, `shape_class`, `shift`. Helpers:
  `k :134`, `radius :139`, `holes :144`, `outer_points :151`, `polygon_area :156`,
  `circularity :165`, `hole_area :174`, `crop :178`, `relative :184`, `line_segments :199`,
  `stroke_width :209`.
- **`BuildSpec`** `:220-256` — `layer`, `element`, `archetype`, `pass_index`, `base_rgb`,
  `colour_rule ∈ {keep_hue, keep_exact, free}`, `pbr`, `height_world`, `roughness`,
  `tint_linear`, `tile_world`, `plan_tint`, `answer_bearing`, `presentation`;
  methods `halo() :242`, `emission() :251`.
- **`BuildContext`** `:259-276` — `mapping`, `camera_centre`, `root`, `pbr_root`,
  `asset_index`, `rng`, `others_mask(layer)`, `ground_material`, `notes`, `note() :273`.
- **`Part`** `:279-284` — `(obj, role ∈ {primary, support, light})`.

Registry `REGISTRY :1915` (20 names, asserted against `ARCHETYPE_NAMES :74`);
`resolve(name, fp) :1943` falls back `extruded_slab` → `decal_paint` and returns the reason.
`real_objects.register()` adds the `proc:` names at import time `:1973-1975`.

### 5.2 `RealObject` subclass contract (`real_objects_base.py:257-421`)

Narrows the above. Set `key` (catalogue key), `centred`, `min_depth_px`, `material_slots`;
implement:

```python
build_mesh(ctx, fp, spec, depth, params) -> (verts, faces, material_indices | None)
# geometry about the origin, resting on n = 0, and it MUST stay inside the footprint
```

plus optional `mesh_options()` `:351`, `materials()` `:329`, `build_parts()` `:377`,
`emit()` `:391`.

Sizing comes from **`RealParams`** `:186-249` — `key, size_m, camera ∈ {top_down, oblique_low,
side}, carrier ∈ {none, rim, band, plate, halo}, descriptor, colour_rule` — resolved by
`real_params(fp, spec, key) :218` with precedence `spec.presentation["real"]` → `BuildSpec`
attributes → descriptor → catalogue. `self.mm(fp, params, value_mm) :300` converts real
millimetres to world units via `shapes.mm_scale` (`real_object_shapes.py:343`) — **the anchor
object is master (D6)**: a stud, a finger hole or a bevel is sized from the footprint the state
gives and the metres the descriptor gives, never from the environment.

Shared helpers in the same file: `RectFit :39` + `rect_of :56` (min-area rect when the
footprint fills `RECT_FILL_MIN` of it), `place :69` (rotate about `n`, translate, optional
ray-compensate), `face_centroids :98`, `face_normals :104` (Newell), `slots_by_height :115`,
`lathe :130`, `stand_on_edge :135` (turns an `n`-axis lathe into a `b`-axis one — a puck seen
from the side), `real_surface :149` (caps Coat at 0.1, floors roughness at 0.35),
`trim_material :176`.

Two invariants enforced by tests and the Blender smoke check (`real_objects.py:9-18`):
nothing leaves the footprint at any resolution; every part carries the element's `pass_index`
(boolean cutters are baked through the depsgraph and deleted).

### 5.3 B's v1 archetypes (`archetypes.py`) — 20 names

`ExtrudedSlab :1056` · `Tile :1062` · `Prism :1078` (top ramps along the PCA axis) ·
`Block :1105` (min-area-rect box) · `_Disc :1147` → `Ball :1161` · `_Cylinder :1181` →
`StonePuck :1210` / `CoinToken :1218` / `Peg :1229` · `RingHoop :1237` · `RopeLine :1273`
(tube + ball joints) · `RodRail :1298` · `WallStrip :1324` · `Foliage :1348` (icosphere leaf
clusters instanced inside an eroded mask) · `Groove :1418` (decal floor + extruded lips) ·
`DecalPaint :1608` · `DecalPrint :1643` · `EmissiveLight :1703` (housing + inset lens + point
lamp) · `LiquidFill :1754` (liquid + glass walls placed outside the union) · `GlassBlock :1838` ·
`Beam :1863` (emissive core + 2 alpha glow sleeves).

Mesh generators, all generic numpy: `make_mesh :292` (box-projected world-unit UVs,
`material_indices`, `smooth`, `sharp_angle_deg`), `shift_world_uvs :356`,
`extrude_rings :383` (even-odd rings, per-vertex top function, `area_check` guard),
`extrude_footprint :463` (falls back to exact mask boxes if triangulation misbehaves),
`cylinder_geometry :489` (seg 64), `sphere_geometry :504` (48×24),
`torus_geometry :531` (64×16), `tube_geometry :551`, `segment_rectangles :591`,
`box_rings_from_pixels :608`, `concat_geometry :620`, `add_bevel :636`
(ANGLE-limited 40°, 2 segments default, `use_clamp_overlap`).

### 5.4 B's real-v2 objects (`real_objects.py`, 39 classes, `REAL_CLASSES :1367`)

**Solids** — `BilliardBall :369` (sphere + number spot as a **material-slot cap on existing
faces**, zero added geometry, `cap_faces` `real_object_shapes.py:694`), `BowlingBall :404`
(**3 finger holes via EXACT BOOLEAN, baked through the depsgraph and deleted** — `bake_holes
:425`), `PlainBall :398`, `HockeyPuck :480` (puck lathe; `stand_on_edge` for side view),
`WoodBlock :544`, `StageCrate :550` (inset body + 12 flush trim extrusions,
`crate_layout` `real_object_shapes.py:650`), `LegoBrick :572` (**real 8 mm stud pitch**,
`stud_layout` `real_object_shapes.py:471`), `ToyCar :606` (`car_layout`
`real_object_shapes.py:579` → body, cabin, glazing, windscreen, rear glass, 2 lamps, 4 wheels
= **12 parts / 4 material slots**, B's most detailed object), `RobotVacuum :655`
(vacuum lathe + sensor turret), `PushPin :678`, `ORing/Hoop/Donut :730-758`, `Rod :761`.

**Flat items** — `TapeStrip :820`, `LabelCard :832`.
**Marks** — `RealMark :976` + `ChalkTrail/ChalkDot/ChalkArrow/MarkerTrail/PaintRing :1047-1078`.
**Lights** — `RealLight :1081` + `LedRing/LedDot/LedLine/LightPool/LedSign :1091-1124`.
**Print** — `PrintedCard :1127`.
**Kit pieces** — `CookieCutout/CookieRing/CookieRound/FoamCutout/SignBlank/WoodenDisc/
WoodenPlank/WoodenWedge :1174-1284`. **Kits** — `Kit :1287` + 4 subclasses `:1339-1360`.

**Carriers** (`_CarrierMixin :871`): `rim_footprint :860` (grown mask minus ink minus other
layers), `rim_part :894` (matte quad of the opposite lightness under the ink),
`plate_part :930` (opaque backing card with a shrinking margin that never covers another layer).

**Lifted `rr` helpers with corrected colour** — `srgb :75`, `mat_principled :81`,
`add_box :128` (bevel 0.05, 3 segs), `add_cylinder :149`, `add_sphere :171`,
`add_lego_studs :202`, `mat_billiard_ball :245` (CONSTANT ColorRamp stripe),
`make_car :284`, `parent_keep :278`.

**Catalogue** — `real_object_shapes.py:164-316`, 39 `ObjectSpec`s
(`key, kind, size_axis, size_m, height_ratio, roughness, coat_max, footprint per camera,
colourable, carrier, members`). Backed by 57 JSON descriptors at
`configs/bench500/objects/*.json` (schema `bench500-object/v1`).
**Lathe profiles**: `vacuum :377`, `pin_head :395`, `biscuit :410`, `wooden_disc :423`,
plus `engine_geometry.turned_profile :412` → `puck | coin | peg`.
**Feature layouts**: `stud_layout :471`, `finger_holes :519`, `car_layout :579`,
`crate_layout :650`, `bar_geometry :724`, `box_geometry :763`, `wheel_geometry :792`.
**Carrier rules**: `carrier_waived :816`, `rim_px :823`, `rim_rgb :830`,
`plate_margin_px :843`, `plate_rgb :855`.

**Detail level, measured.** Most detailed B object: `ToyCar`, 12 parts / 4 slots.
Typical: 1–2 parts (`WoodBlock` is one bevelled box; `PlainBall` is one sphere).
Compare A: `phone` = 48 static primitive calls before loops, `contextual_scene` = 60.

### 5.5 B materials (`archetypes.py:663-962`)

- `linear :671` — correct sRGB→linear via `eg.srgb_to_linear` `engine_geometry.py:1332`.
- `solid_material :694` — Principled + **`TexCoord → TexNoise(2.5, detail 6) → MapRange(1±0.05)
  → HueSaturation.Value → Base Color`** `:713-728`. B's only procedural surface detail;
  note it modulates value only, never normal.
- `exact_material :732` — **85 % Emission / 15 % Principled mix** (`KEEP_EXACT_EMISSION = 0.85`
  `:49`) so the answer colour displays exactly under Standard. `colour_rule: keep_exact` only.
- `pbr_material :756` — `rr.mat_pbr(folder, scale=1/tile_world, tint=…)`; metal sets forced
  `Metallic = 1.0` `:786-788`; hue-retint preserving grain via
  `RGBToBW → MapRange → Clamp(0.55,1.45) → MixRGB MULTIPLY` `:789-811`.
- `surface_for :814` — the colour-rule dispatcher; falls back to `solid_material` when no PBR
  set resolves `:833-839`; adds `add_dark_sheen` below `DARK_ALBEDO = 0.03` `:845-846`.
- `add_dark_sheen :850` — Coat 0.25 / Coat Roughness 0.28 on near-black bodies.
- `decal_material :871` — image-masked binary-alpha paint (`interpolation="Closest"`,
  `extension="CLIP"`), optional halo ring at `HALO_LEVEL = 0.5`, optional emission add shader.
- `mask_image :965` / `write_mask_image :974` / `set_layer_mask :1484` — Non-Color mask images;
  **a changed mask must get a fresh datablock**, documented with the measured failure at
  `:1486-1490` and `:1504-1510` (Cycles keys its image cache by pointer; 13/60 wrong
  layer-frames before retirement was added).
- Finish caps for real-v2: `real_surface` `real_objects_base.py:163-173` — Coat ≤ 0.1
  (0 for the billiard ball), roughness floored at 0.35.
- Realism post-pass: `apply_realism()` `blender_engine.py:2051` → `rr.apply_foliage_translucency`
  `:2062`, `rr.apply_surface_wear` `:2067`, **`rr.apply_micro_bevel` `:2073`**
  (`ShaderNodeBevel` at `render_real_variants_blender.py:2014`), camera response `:2091`.

### 5.6 `engine_geometry.py` and `environments.py` build nothing

Both are pure numpy — **neither imports `bpy`**.
`engine_geometry.py:1`: *"Pure geometry for the bench500 Blender engine: no `bpy`, so it is
unit-testable."* · `environments.py:29`: *"Nothing here imports `bpy`: the Blender-side builders
for the resolved kit live in `environment_build.py`."*

**`engine_geometry.py` geometry content is thin**: `_arc :404`, `turned_profile :412`
(3 kinds), `lathe_geometry :479` (generic revolve), `cue_primitives :1692` (emits
`box | cylinder | torus | ellipsoid` **spec dicts**), `primitive_corners :1835`,
`raster_convex :1857`, `cue_intrudes :1880`. Everything else is camera
(`PlaneMapping :49`, `CameraModel :146`, `fit_camera :299`, `ray_compensate :376`) and
polygon/mask math (`clean_ring :532` … `halo_levels :1641`, ~45 functions).

**`environments.py` is a resolver**: registry (`SurfaceClassSpec :249`, `Environment :288`,
`load_registry :387`, `validate_environment :453`), colour science
(`srgb_to_linear :141` … `cct_to_rgb :226`), surfaces (`SurfaceResolution :601`,
`tile_world_for :645`, **`resolve_surface :656`**, `resolve_kit_material :764`,
`resolve_backdrop :811`), lighting (`select_hdri :848`, `sun_spec :921`,
`key_light_positions :948`), props (`prop_to_item :1080`, `PlacedItem :1050`,
`normalise_kit_item :1150`, `anchor_placement :1170`, **`layout_kit :1216`**,
`wear_items :1387`, `drop_reason :1019`), and plan assembly
(`EnvironmentPlan :1454`, `resolve_plan_environment :1551`).

`environment_build.py` turns the resulting dicts into objects: `build_primitive :99`
(`model | box | polygon | rod | lathe | cylinder | torus | ellipsoid`), `kit_material :25`,
**`attach_normal_map :46`** (wires a scan's `NormalGL` into a flat material — relief without
colour, the most reusable idea in that file), `_build_model :184`, `floor_roughness :274`,
`set_light_temperature :297`.

### 5.7 B lighting, camera, render settings

**HDRI — yes.** Spec side `environments.select_hdri :848` (+ `hdri_entry :429`,
`hdri_is_warm :443`; warm maps rejected unless `warm_ok` and no colour answer `:871,878`;
night-outdoor prefers `dikhololo_night` `:868`) and `real_staging.choose_hdri_v2 :321`.
Wiring `blender_engine.py:1430 _environment_world()` → `:1461-1466`
`rr.setup_world_hdri(key, assets/"hdri", strength)`. Node graph
`render_real_variants_blender.py:3045-3096`: `ShaderNodeTexEnvironment :3080` → optional
`VectorMath MULTIPLY` white balance `:3090-3096` → `ShaderNodeBackground :3079` →
`ShaderNodeOutputWorld :3082`; strength `= strength × calibration × (0.42 if dark else 1.0)`
`:3088`. **No-HDRI fallback is a flat grey world**: `world.use_nodes = False;
world.color = (0.035,0.035,0.035)` `blender_engine.py:1467-1469`.
Upper-hemisphere white balance for top-down: `engine_geometry.upper_hemisphere_gains :810`
via `blender_engine.py:1470`.

**Area lights — yes, key + fill, DISK.** `blender_engine.py:1478-1512`:
`key_energy` default 120.0 `:1479`; default positions `:1480-1487` (top_down key
`(-4.5,-3.0,9.0)` ×1.0 size 7.0, fill `(4.5,2.5,7.0)` ×0.55 size 6.0; side key
`(-4.5,3.0,9.0)`, fill `(4.5,1.0,7.0)`); env override via
`environments.key_light_positions :948`; `bpy.data.lights.new(type="AREA") :1499`,
`shape="DISK" :1501`; colour temperature `set_light_temperature :1504`; aimed by
`to_track_quat("-Z","Y") :1509`; **`obj.visible_camera = False` `:1511`**.
Constraints `environments.py:71-73`: `KEY_K_RANGE` 4500–6000 K,
`INDOOR_KEY_ELEVATION_MIN` 60°, `OUTDOOR_SUN_ELEVATION_MIN` 50°, `SUN_ENERGY` 3.2,
`SUN_MIN_KEY_FRACTION` 0.3; validated `:525-534`.

**Sun — conditional.** `blender_engine.py:1514-1530` → `rr.add_sun(elevation 54°, azimuth 135°,
energy ×2.0)` (`render_real_variants_blender.py:2130`). Registry `sun` always wins over a plan
override `:1434-1436`.

**Cycles.** Base `render_real_variants_blender.py:1116 configure_render()`:
`resolution_percentage 100 :1119`, PNG/RGB/8-bit `:1121-1126`,
`film_transparent = False :1123`, `use_persistent_data = True :1125`,
`world.color = (0.025,0.025,0.025) :1131`, `samples = args.samples :1136`,
`use_denoising = True :1137`, and **bounces `:1144-1149`: `max 12, diffuse 4, glossy 4,
transmission 12, transparent 12`** — with a comment `:1138-1143` recording that the previous
4/2/2 budget was "below Blender's own 12/4/4 default and starved every scene of bounce light."
Per-plan override `blender_engine.py:2295 apply_render_budget()` (`adaptive_threshold :2299`,
bounce dict `:2305-2315`, caustics `:2316`, light tree `:2319`, denoising prefilter/quality
`:2321-2324`). Entry point `blender_engine.py:2579`: **default 32 spp**;
`use_denoising = render_cfg.get("denoise", True) :2590`.
Auto-exposure probe `blender_engine.py:2179 auto_exposure()` renders a 16-spp preview with
denoising off `:2206-2207` then sets `scene.view_settings.exposure :2237`.

**Colour management.** Default **AgX + "AgX - Medium High Contrast"**
(`render_real_variants_blender.py:1128-1130`, `:3122-3126`; `blender_engine.py:2055`).
But `rr.apply_view_transform(family) :3102` switches **colour-answer families to
`view_transform="Standard"`, `look="None"`, `color_depth="16"`** `:3113-3116`, and the plan
chooses per scene: `view_transform = "Standard" if keep_exact else ("AgX" if not
saturated_answer else "Khronos PBR Neutral")` — `compile_plans.py:2952`
(`NEUTRAL_VIEW` at `:479`), mirrored `real_compile.py:1041`, applied
`blender_engine.py:2077-2087`. Compositor output forced Standard/None
`render_real_variants_blender.py:1631-1632`.

**Camera.** `DEFAULT_FOCAL_MM = 105.0` `blender_engine.py:82`.
No `camera_add` operator anywhere: `bpy.data.cameras.new("camera") :928`, `data.lens :930`,
`sensor_width = eg.SENSOR_MM` (36 mm) `:932`,
`obj.matrix_world = Matrix(self.camera.blender_matrix_world(...))` **`:938`** — the pose comes
entirely from the numpy model. Fit is a constraint solve: `eg.fit_camera :299` sets
`d = focal_px · k / coverage` at zero tilt `:331`, and with tilt **bisects 60×** `:365-371`
until all four plane corners land inside the inset frame. The result is then **cross-checked**
by reprojecting test points through Blender, raising on disagreement, recorded as
`camera_crosscheck_px` `blender_engine.py:941-959`.

**Dressing.** `_build_dressing :1569` rejection-samples `count` props outside the all-frame
layer union dilated by `clearance + prop` `:1580-1587`, skipping side views entirely `:1575`.
Templates `_dressing_templates :1854`: an Infinigen asset pack when
`<assets>/dressing/manifest.json` exists (not present on disk), else **3 procedural icosphere
pebbles recoloured to `0.78 × ground_rgb`** `:1880-1905`. The Infinigen material table is three
entries — rocks, grass tufts, ferns — `render_real_variants_blender.py:7027-7031`.

**Props.** `environments.prop_to_item :1080` maps every registry prop to one of nine cue types:
`rod | box | lathe | cone | plate | cup | rock | hoop | model_instance`, ending
`return {..., "type": "box", "label": f"… (unknown proc key -> box)"}` `:1145-1146`.
Key tables `:106-121`: `PROP_BOX_KEYS` includes **book, die, crate, chalk**;
`PROP_CUP_KEYS` includes **bottle_hdpe, can_labelled, bucket, robot_vacuum, pot**;
`PROP_LATHE_KEYS` maps `peg/candle/bollard/pin/chess_piece/vase/mallet` to 7 named profiles.
The eight environment configs (`configs/bench500/environments/*.json`) are written in this
vocabulary — the kitchen knife block is `{"type":"box","size":[0.5,0.4],"height":0.5}`,
the billiards cue is a `rod`, the chopping board is a `slab`.
Props are additionally **desaturated away from the answer hue** (`environments.py:1275-1277`,
`pr.cue_colour`) and dropped entirely when they would clash (`drop_reason :1019`).

### 5.8 B's colour-space trail (the documented bug)

- `real_object_shapes.py:73-80`: *"`rr.rgb()` divides by 255 and stops, so every colour authored
  through it lands in a Blender socket about a stop too light in the mid-tones; the whole
  10k-line file is authored in that space and stays that way, but nothing lifted from it may
  keep the defect."* Same note `real_objects.py:70-72`.
- `environment_build.py:202`: *"PILOT fix_on_lift: `rr.rgb()` divides by 255 without
  linearising"* — compensated at the call site, not fixed at source. Also `:112-113`.
- Fix path: `shapes.srgb_to_linear :73` → `engine_geometry.srgb_to_linear :1332`
  (proper piecewise 0.04045 / 2.4 transfer); `archetypes.linear :671` and
  `real_objects.srgb :75` both route through it.
- **`rr` itself is still wrong**, and `archetypes.py` calls into it at `:705` (`mat_principled`),
  `:781` (`mat_pbr`), `:1718`, `:1877`, `:1900` (`mat_beam`). Most paths overwrite Base Color
  afterwards; not all do.
- Asset trap, `assets-local/theme-real-v3/README.md`: macOS AppleDouble stubs
  (`._Name_Color.jpg`) match the same filename token, sort first, load as a broken image and
  render missing-texture magenta over the whole surface. `mat_pbr` now skips dotfiles and
  files under 1 KB.
- AgX evidence, if the view transform is ever argued:
  `render_real_variants_blender.py:3104-3108` (*"AgX desaturates and hue-shifts toward white at
  high intensity… silently moves the measured hue away from the pigment albedo"*) and
  `blender_engine.py:2079-2081` (*measured on G-13, a `(253,254,0)` tile displayed at
  S 0.46–0.62 under AgX Medium High Contrast*). Note `:3117-3119`: the view transform is scene
  state that persists across items in one Blender process and must be reset explicitly,
  or output depends on render order.

---

## 6. The mechanical A-vs-B delta — 12 causes

1. **No rounded-rectangle extrusion in B.** A's `rounded()` `v2_assets.py:75` gives every slab
   a real corner radius independent of thickness, used 22× in one phone. B's rect path is
   `extrude_rings(rect.ring())` — a sharp box — with a bevel modifier bolted on afterwards
   (`real_objects.py:529-541`). A box with a 2 mm bevel is not a rounded body.
2. **No weighted normals in B, anywhere.** A pairs every BEVEL with `WEIGHTED_NORMAL`
   (`render_designs.py:154`, `v2_assets.py:71`). Count across `archetypes.py`,
   `real_objects.py`, `real_object_shapes.py`, `real_objects_base.py`, `engine_geometry.py`,
   `environments.py`, `environment_build.py`, `blender_engine.py` and `rr`: **0**.
   Bevelled edges without it shade as faceted rings — CAD, not manufactured goods.
3. **Booleans are essentially unused in B.** A cuts genuinely recessed pip wells
   (join N cutters → one EXACT boolean → apply → concave cap mesh inside, `v2_assets.py:170-209`)
   and a sloped snapped-wafer end `:364-386`. B has exactly **one** boolean in the whole stack —
   the bowling ball's finger holes, `real_objects.py:453`. `archetypes.py`, `blender_engine.py`,
   `environments.py`, `environment_build.py` and `rr` all have zero. Everything else is a union
   of convex primitives: no recesses, no seams, no cut-aways.
4. **No text, no geometric decals.** A builds real `FONT` curves with extrude
   (`render_designs.py:218`) — 11 `text` calls in `phone`, 6 in `toppler`, plus brand marks,
   clocks, dates, key legends, score slips, fleet numbers. B has **zero FONT objects** across
   every file including `rr`; glyphs exist only as binary mask decals on a quad
   (`archetypes.py:871`, `:1530`). Nothing in B has a label, a logo or a printed face.
5. **Single-primitive bodies vs. layered construction.** A's D1 domino is wood back + cream
   face + layer-seam tube + boolean pip wells + concave inlays + engraved divider + brass pin
   (7+ parts, `v2_assets.py:215-298`). B's nearest equivalent `WoodBlock` `real_objects.py:544`
   is one bevelled box. Median B object = 1–2 parts; A's v2 objects run 12–48 static calls
   before loops.
6. **Props collapse to a 9-primitive vocabulary with a `-> box` fallback.**
   `environments.prop_to_item :1080-1147`, fallback at `:1145`. A book is a box; a bucket, a
   bottle, a robot vacuum and a plant pot are all the same `cup` lathe. A's props are actually
   constructed: lathed cup + torus handle + saucer, creased-mesh paper with printed text,
   two-part screwdrivers, a 100-point coiled cable, a 12-cavity chocolate mould.
7. **Dressing is tinted grit, not objects.** `blender_engine.py:1569` scatters N props outside
   the dilated layer union; the default templates are 3 procedural icosphere pebbles at
   `0.78 × ground_rgb` `:1880-1905`. The richer path needs an Infinigen manifest that is not on
   disk, and its whole vocabulary is rocks / grass tufts / ferns
   (`render_real_variants_blender.py:7027`). A places named, recognisable objects by hand in a
   fixed `y ≈ +2` band.
8. **No room envelope in B.** A builds a continuous 16×12 working surface, a 24×6 back wall,
   skirting, and two window frames whose only purpose is to cast setting-specific shadows
   (`v2_assets.py:1021-1065`), then splits the world shader so the HDRI lights and reflects
   while the camera sees a flat backdrop (`render_v2.py:196-205`). B lights from an HDRI with
   no built envelope and a flat grey fallback, so the ground floats and there is nothing for
   light to bounce off.
9. **Flat materials: one value-noise node vs. per-material grain and relief.**
   B's entire procedural-surface budget is `solid_material`'s ±5 % **value** variation
   (`archetypes.py:713-728`) — it never touches the normal. A has three dedicated surface
   builders — `surface()` noise→ramp→**bump** `v2_assets.py:99`, anisotropic `wood()` with a
   non-uniform coordinate multiply `:121`, `mat(noise=…)` micro-relief
   `render_designs.py:77-85` — plus box-projected scanned PBR with normal maps
   `render_designs.py:90`.
10. **Answer surfaces are deliberately unshaded, and the tonemap is often off.**
    `keep_exact` answers render through `exact_material` — an **85 % Emission / 15 % Principled
    mix** (`archetypes.py:49`, `:732-753`) — under `view_transform = "Standard"`
    (`compile_plans.py:2952`, `real_compile.py:1041`, `blender_engine.py:2077-2087`).
    A renders everything through AgX + Medium High Contrast (`render_v2.py:790-791`).
    **This is not a path-tracing gap**: B runs `max 12 / diffuse 4 / glossy 4 /
    transmission 12` (`render_real_variants_blender.py:1144-1149`) against A's 8/8, at 32 spp
    vs A's 48. The flatness is in the shader and the view transform, not the sampler.
11. **B's realism post-pass is switched off on exactly the surfaces that matter.**
    `apply_realism()` `blender_engine.py:2051` runs `rr.apply_surface_wear` `:2067` and
    `rr.apply_micro_bevel` `:2073` (shader `ShaderNodeBevel`,
    `render_real_variants_blender.py:2014`) — and both are suppressed on answer surfaces via
    `_protect_answer_surfaces :2068` and `_skip_micro_bevel :2074`. Same shape as the emission
    finding: the gate-critical objects are the flattest things in frame.
12. **Scanned textures are dropped for flat colour by rule, and camera language is a constraint
    solve.**
    (a) `environments.resolve_surface :656` scales a scan to the class L*; if the required tint
    gain falls outside `[1/2, 2]` the scan is **replaced by a flat colour with
    `variation ≤ 0.05`** `:713-720` (again `:740`, `:799`, `:803`). Separately
    `engine_geometry.unplain_surface :1346` + `PLAIN_SURFACE_EXCLUDED_HAZARDS =
    {"stripes","fine_noise"}` `:1344` ban patterned scans near answer surfaces. A large fraction
    of B grounds resolve to near-constant colour by rule, not by omission.
    (b) B frames at `DEFAULT_FOCAL_MM = 105.0` `blender_engine.py:82` on an analytically fitted
    rig (`eg.fit_camera :299` bisects 60× until all four plane corners are inside, then
    cross-checks against Blender and raises on disagreement `blender_engine.py:941-959`).
    Framing is a constraint solve, never a composition. A uses 45–60 mm three-quarter views
    chosen to show thickness and layered fronts (`render_v2.py:236-242`) plus a 55/56 mm detail
    pass `:903-923`. A 105 mm quasi-orthographic view flattens depth cues on its own.

### 6.1 Confirmed negatives in B (checked across all nine files plus `rr`'s 10,483 lines)

`WEIGHTED_NORMAL` 0 · `SUBSURF` 0 · array modifier 0 (repetition is a Python loop emitting N
primitive dicts, `engine_geometry.py:1750-1772`) · bezier/curve geometry 0 (the only
`bpy.data.curves` hits are an fcurve `blender_engine.py:793` and a purge `:588`) ·
`type='FONT'` 0 · cloth / softbody / sheet mesh 0 (the word "cloth" appears once as prose,
`environments.py:665`) · wheels only inside `rr.make_car :3359`, reached via
`environments.py:1140-1143` · BOOLEAN modifier 0 everywhere except `real_objects.py:453`.

### 6.2 Corroborating notes already written into B

- **The intent is already stated and matches the brief.** `engine_geometry.py:417`,
  `turned_profile` docstring: *"the details are what make the solid read as **a manufactured
  object instead of an extruded diagram disc**"* — filleted rims, chamfers, machined recesses,
  domed heads `:419-423`. The mechanism exists; it is applied to three profiles.
- **A's own v1→v2 critique is the same list, independently derived** —
  `docs/design-preview-v2-ideas.md:9-43`: one rectangular prop reused across three designs,
  pips as cylinders on the face rather than recessed, proportions wrong against real references
  (H5 24:48:7.5 mm; iPhone 16 7.8/147.6), no rear camera assembly, "raised boxes attached to a
  brown slab", props hidden behind the row, physical number plaques reading as experimental
  props, and authored tipping rather than rigid-body simulation.
- **A's prompt-construction order**, `docs/design-preview-v2-ideas.md:188-192` — worth reusing
  verbatim as the per-design template for 500 designs:
  *recognizable subtype and proportions → construction features → material response →
  limited use marks → reason for the arrangement → surface and a few context props →
  lighting and task visibility.* Plus the rule at `:191-192`: *"The first visible differences
  should survive at the delivered 960 × 640 size. Microscopic scratches cannot substitute for
  silhouette, moulding or hardware."*
- **Keep the art direction separate from the task prompt** — `:227-230`.
- **Sample appearance independently of the answer** — `:249-253`: hold out entire object
  subtypes or settings (transparent phones, ceramic dominoes), render matched abstract/natural
  pairs, and measure transfer before claiming a benefit.
