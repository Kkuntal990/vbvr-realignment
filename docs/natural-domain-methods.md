# Transferring VBVR to natural domains: diagnosis and methods

**Date:** 2026-08-14 · **Status:** survey + build plan; nothing here has been run.
**Component:** 3 of 3 (see [`../CLAUDE.md`](../CLAUDE.md)).
**Companions:** [`natural-domain-transfer-plan.md`](natural-domain-transfer-plan.md)
(benchmark spec, scope, validity apparatus) ·
[`family-classification.md`](family-classification.md) (which families can be staged).

**The question:** how do we re-stage VBVR items in natural visual domains so that
trajectories, object sizes, shapes and every other evaluator-visible quantity survive
exactly — changing only theme and style — and why the v3 renders fall short.

---

## Bottom line up front

1. **v3's problem is not render quality. v3 is a re-skin** — the thing the brief rules
   out. The "billiards table" is a felt-textured plane, a thin rectangle, a small sphere,
   and **the abstract velocity arrow rendered as 3D geometry**; the "hedge maze" is the
   abstract walls extruded into flat green boxes; the "warehouse" keeps the **yellow
   10×10 grid painted on the concrete** (§1).

2. **We are in the one regime where appearance realism is the binding constraint — and
   that is the best argument for this whole workstream.** The sim-to-real literature says
   appearance is *third-order*: a label-geometry fix is worth **+0.064 AP** and 200 real
   images **+0.081**, against **+0.019** for lighting and **+0.011** for object texture
   (Eversberg & Lambrecht); Friedman et al. decompose a 10.5 pp gap as **distribution ≈53%,
   label ≈36%, photorealism ≈1.1 pp**. But those are cases where the *content* distribution
   is narrow. Photorealism dominates exactly when pose, content and label distributions are
   already aligned — BOP held object poses identical and measured **+35.9 AR** from PBR
   alone. **Our scenes are procedurally generated with pixel-exact ground truth, so the
   distribution and label gaps are closed by construction.** Appearance is what is left.

3. **Two live bugs, and one prescription of mine that was wrong.** `transmission_bounces = 4`
   is too low for glass, so O-18 renders wrong beam paths, and **AgX desaturates and
   hue-shifts** where O-17's answer *is* colour (§1.4). But my earlier "raise samples to
   128+" was over-prescribed: **32 spp is roughly optimal and mixing noisy renders with
   denoised ones beats pure clean renders** (§3.3). The real step function is **global
   illumination**, and ours is degraded (`max_bounces 4 / diffuse 2 / glossy 2`, no HDRI).

4. **The realism ceiling of rendering has never been tested.** Shipped renders ran at
   **512×512, 16 samples**, one job on **EEVEE**, **no HDRI**, **albedo-only textures**,
   primitives for all objects, zero camera realism. Nothing about "Blender can't reach
   the bar" follows from these images.

5. **Keep the orthographic camera.** I initially read ortho top-down as the deepest
   realism problem. It is a realism cost — but it is also what makes the geometry
   *analytically* checkable: ortho maps `(x,y,z) → (x,y)` independent of depth, so
   foreshortening cannot change a measured size, the silhouette is exactly the projection
   onto XY, and the scale anchor is exact at
   `px_per_unit = resolution / ortho_scale = 1024/11.2 = 91.43`. Perspective would buy
   realism and cost the one property that makes exact preservation provable (§2).

6. **Substitute assets against a 2D anchor, not a 3D one.** The evaluator measures the
   *projected silhouette*, so the normalization target is the **2D minimum enclosing
   circle of the projection**, and the alignment anchor is the **area centroid of the
   rasterized silhouette** — not `centroid`, not `center_mass`, not bbox centre, all of
   which are 3D quantities that differ for any asymmetric real object. Keep every current
   primitive as an invisible **proxy**: physics, ground truth and `param_hash` come from
   the proxy; the visible asset is bound to it every frame (§4).

7. **Build the geometric evaluator first.** The whole restyling literature reports DINO
   self-similarity "structure distance" and background PSNR; **neither certifies
   geometry**, and the GPT-judged editing benchmarks are blind to a 10-pixel displacement.
   The only comparable published number is AutoWeather4D's **0.915 IoU** (§7).

8. **Neural restyling is independently contraindicated, not just risky.** We ruled it out
   on geometry grounds; the realism evidence agrees. Carlson measured CycleGAN at
   **−2.25 AP** and MUNIT at **−5.51** versus no enhancement, and EPE measured PhotoWCT
   (KID 56.67) and SPADE (77.39) as **worse than the raw GTA render (41.44)**. Two
   published "realism enhancement" methods make the render measurably less real.

9. **Recommended order:** fix refraction and colour → restore full GI + HDRI → AOV export →
   geometric evaluator → real materials and assets → measure. Keep **V-RGBX** as a
   days-scale zero-shot probe (§5) only if the rendering route stalls (§10).

---

## Part 1 — Diagnosis

### 1.1 It is texture substitution on the abstract diagram

| Family | The "natural" render contains | It does not contain |
|---|---|---|
| **O-15** billiards | felt-textured plane, thin brown rectangle, small yellow sphere, **abstract velocity arrow as 3D geometry** | pockets, cushions, cue, table, room, other balls |
| **O-39** hedge maze | abstract maze walls extruded into flat untextured green boxes on stone | foliage, leaves, volume, hedge silhouette |
| **G-12** warehouse | concrete with the **yellow 10×10 grid still painted on it**, flat coloured squares | robot, shelving, pallets, boxes with depth |

The abstract twin of the O-15 frame is the identical layout in white and grey.

### 1.2 Render fidelity

| Setting | v3 actual | Photoreal practice |
|---|---|---|
| Resolution | **512×512** | 1024²+ |
| Samples | **16** (probes 24) | 128–4096 |
| Engine | **EEVEE** in the a100 job (`BLENDER_EEVEE_NEXT` in manifests); Cycles elsewhere | Cycles |
| Lighting | flat near-black world `(0.025,0.025,0.025)` + 2 area lights | **HDRI image-based lighting** |
| Bounces | `max 4 / diffuse 2 / glossy 2` | Blender default 12/4/4 |
| Materials | **single AI-generated albedo PNG** + scalar roughness | albedo + roughness + normal + displacement + imperfections |
| Camera realism | **none** | DOF, motion blur, chromatic aberration, vignetting, sensor noise |
| Geometry | primitives, `bevel=0.02` on boxes only | real assets, bevels throughout, wear |

### 1.3 What is missing that every route needs

**The renderer exports no AOVs** — no Z-pass, no Position, no normals, no Cryptomatte, no
motion vectors — and the manifest records resolution/samples/engine but **no camera
matrix**. First build item regardless of direction.

### 1.4 Two silent answer-changing bugs

**(a) AgX destroys colour answers.** Line 197 sets `look = "AgX - Medium High Contrast"`
and `view_transform` is never set, inheriting Blender 4.x's AgX default. AgX deliberately
desaturates and hue-shifts toward white at high intensity. **For O-17/O-16 colour mixing,
colour *is* the answer** — a CIELAB or HSV threshold reads a different colour than the
pigment's albedo, and with `color_depth="8"` the loss is irreversible. Fix:
`view_transform = "Standard"`, `look = "None"` for colour-answer families, **or** calibrate
the evaluator against post-transform colour and freeze the transform in the manifest.

**(b) Refraction is under-bounced.** `transmission_bounces = 4` (line 211) cannot resolve a
prism or slab: you need entry + exit refraction plus internal reflections, or you get black
facets and wrong beam paths. Raise to ≥12 for O-18 only — it is the expensive family.

**(c) A third, milder one:** `use_denoising = True` (line 206) is right for the beauty pass
but must be **off** on the mask pass, or denoised edges shift measured centroids (§7.1).

---

## Part 2 — The projection question (revised: keep orthographic)

Orthographic top-down cuts both ways, and on balance it should stay.

**Against it:** no camera produces an orthographic projection. It is the projection of
technical drawings, so the frames are out-of-distribution for a natural-video prior by
construction, independent of materials. This caps how well §8's realism gate can ever score.

**For it, and this is the stronger argument:** ortho projection maps `(x,y,z) → (x,y)`
**independent of depth**. Three consequences that perspective would destroy:

1. **Foreshortening cannot change a measured size** — the hardest asset-substitution
   failure mode simply does not exist.
2. **The rendered silhouette is exactly the projection of the mesh onto XY** — analytically
   computable, not merely measurable.
3. **The scale anchor is exact:** `px_per_unit = resolution_x / ortho_scale`. At
   1024 / 11.2 → **91.43 px per Blender unit**, so 1 px = 0.010937 units. Every tolerance
   in §4 and §7 is denominated in this.

Perspective would also force re-deriving all ground truth through the camera matrix, and
would make occlusion and foreshortening part of what the 2D detector reads.

**Recommendation: keep ortho.** Buy realism from materials, lighting, assets and camera
*response* (§3), not from projection. If the §8 gate later shows projection is the binding
constraint, revisit — an overhead-perspective variant (long lens, slight tilt) is the
compromise, and overhead security/drone footage is genuinely in-distribution for web video.

**Independent of that: delete the abstract annotations.** Velocity arrows, painted grid
lines and cell outlines are diagram elements. If initial velocity must be communicated,
put it in the prompt or in a natural cue (a cue stick aimed along the direction).

---

## Part 3 — Route A: fix the renderer (primary)

Exact by construction — geometry, timing, frame count and camera untouched, temporal
consistency free, evaluator ground truth still valid.

### 3.1 Upgrade list, ordered by measured effect

**Tier 0 — free, and the largest effects in the entire survey.**

1. **Restore full multi-bounce global illumination.** This is a **step function, not a
   dial**, and ours is degraded (`max_bounces 4 / diffuse 2 / glossy 2` against Blender's
   12/4/4). Ghinani et al. (2026, 18 controlled experiments): direct-only → +ground-bounce
   → full multi-bounce moves YOLOv12 mAP **43.1 → 61.4 → 61.4**, i.e. **+18–20 pp from
   indirect illumination alone**, largest single effect +25.8 pp. Jin et al. (2026,
   >10,000 real robot trials): no-ray-tracing 15.2 → RT 30.2 → RT+32spp+denoise 37.8 —
   **RT on/off is +15.0 points, everything after it is +7.6**.
2. **HDRI image-based lighting** replacing the flat near-black world. Zhang et al.
   (arXiv:1612.07429) separate the two effects on surface-normal error: switching renderer
   OpenGL→path-traced buys **−5.16°**, but changing *what lights exist*
   (outdoor-only → indoor+outdoor) buys **−20.51°**. **Where the light comes from matters
   ~4× more than how you trace it.**
3. **Randomize colour statistics per clip** — white balance / temperature, **saturation**,
   exposure ±1–2 stops. Structured Domain Randomization's ablation punchline: *"Random
   saturation was removed. This change has the largest effect"* — outranking context,
   scene variety, contrast, lighting and pose. Corroborated by da Silva (removing colour
   transfer costs **−4.35 mIoU**) and Carlson (+2.8 to +4.0). I had omitted saturation
   entirely; it is the single strongest colour knob.
4. **Physically plausible light size and temperature** — non-zero light radius / sun angle.
   Rademacher measured the shadow-softness threshold at a **5.21° penumbra**.

**Tier 1 — highest absolute gain, real cost.**

5. **Real PBR materials on every load-bearing object.** da Silva et al. (2025, ~100
   experiments, ~1470 GPU-hours) find **materials are the dominant single factor**:
   replacing them with noise textures costs **−11.7 to −15.1 mIoU**, with random colours
   **−8.4 to −11.0**. Critically, *"unlike domain randomization, using non-realistic
   renders with random colors or noise is not helping in any class"* — appearance
   randomization of the *task object* is contraindicated for dense tasks. Filter ambientCG
   by `creationMethod == PBRPhotogrammetry`; only ~19% of its "PBR materials" are scanned.
6. **Real assets replacing primitives** (§4 for safe substitution) — the fix for §1.1 and
   the largest *semantic* gain.
7. **Participating media / slight atmospheric haze** — removing it costs **−3.07 mIoU**
   (da Silva). A factor I had missed entirely.
8. **Camera and sensor realism.** Carlson et al. (arXiv:1803.07721) remains the only
   per-artifact ablation: overall **AP 49.80 → 55.85**, with **blur +2.34, chromatic
   aberration +2.09, colour shift +1.78, sensor noise +1.26, exposure +1.12**. Newer and
   stronger: SynFog (CVPR 2024) models the full imaging chain (Poisson shot noise, black
   level, demosaic, CCM, gamma) and **beats models trained on 6.6× more image-space
   synthetic data** on real fog. Liu, Farrell & Wandell put it sharpest: **generalization
   between two real cameras is about the same magnitude as between a real camera and a
   ray-traced render — the camera axis ≈ the sim/real axis.**
9. **Resolution 512 → 1024²**, matching the benchmark's native coordinate space.

**Tier 2 — demoted on evidence; do not spend here first.**

- **Sample count above ~32 spp.** da Silva: **32 spp ≈ 256 spp**, and *mixing noisy Monte
  Carlo renders with denoised ones beats pure clean renders* — render noise acts as free
  augmentation. Hodaň: a 48× render-cost increase bought +6 mAP on one dataset and
  **−1.0 on another**. Infinigen at **10,000 spp and 3.5 h/frame loses to SceneFlow**, a
  far cheaper and less photorealistic dataset. **Our 16 is too low; 32 is the target, not
  128+.** This corrects my earlier prescription.
- **Geometry / mesh detail** — da Silva's *smallest* factor; decimated geometry actually
  *wins* on BDD100K. Convenient, since ours is frozen by construction.
- **Clutter and distractor variety** — Rademacher measured object count, shape variety and
  light count as **all non-significant**. See §9.
- **View transform.** I earlier made AgX-vs-Standard a headline fix. For **colour-answer
  families that stands** (§1.4 — it changes the answer). But as a *realism* lever it is
  architecture-dependent and often net-harmful: da Silva found Log/BestExp gaining +3.3 on
  Cityscapes while **collapsing BDD by −8 to −9.5**, with the mean worse than naive
  linear+clamp. **A/B it; do not assume.**

⚠ **One citation to retire.** "Add surface imperfections" is **craft consensus, not
evidence.** Rademacher's actual statistics run the *other* way — smooth surfaces were judged
more real (ℜ = .71) than spray-painted ones (.39), χ² = 13.04 — most likely because
"spray-painted" means a uniform matte finish stripped of specular structure. Do cite
Rademacher for the 5.21° penumbra threshold and the null clutter result; do not cite it for
dirt and wear.

### 3.2 Asset sourcing — CC0-only, per scene type

**Policy: CC0 backbone.** Poly Haven + ambientCG for materials and HDRIs, Infinigen
(BSD-3) for procedural vegetation, MatSynth for the long tail, **self-authored procedural
geometry for everything the evaluator measures**. Zero attribution obligation, zero
per-object licence audit.

**Why CC0-only rather than "CC-BY is fine":** ClevrTex (NeurIPS 2021 D&B) is the closest
published precedent to this project and it had to be **rebuilt** — from its repo: *"Due to
some changes of the T&Cs of the vendor we have previously obtained the materials from, it
might no longer be possible to obtain and use the original materials in AI-related
applications. We have thus compiled a new library… under CC0 licenses."* A published
texture-rich benchmark lost its material licence after release.

**Blocked:** ABO (**CC BY-NC 4.0** — the CC BY badge on arXiv:2110.06199 is the *paper's*
licence) · Meta DTC · HSSD-200 · ShapeNet · Toys4K · Objaverse except a CC0/CC-BY-filtered
subset for background props · **BlenderKit only its CC0 tier** (its Royalty-Free tier
forbids resale in the same form — this corrects `natural-domain-transfer-plan.md`).
**GSO has no PBR** — one diffuse map with capture lighting baked in; delight it with
Material Anything first if used.

| Scene | Have | Gaps to author |
|---|---|---|
| **Billiards / air-hockey / marble tray** | HDRI `billiard_hall` (24576×12288), `country_club`; ambientCG **`Fabric034`** — *the only felt in either library*; wood/varnish abundant | **no billiard-ball or pool-table models exist** in either library — author them (which we must anyway) |
| **Hedge maze / aisles / city blocks** | **Infinigen (BSD-3)** — procedural, generates *to a specified footprint* rather than fitting a mesh into one, the decisive advantage; Poly Haven grass/moss/shrub/fern; `steel_frame_shelves_01-03`; HDRI `eilenriede_labyrinth`, `symmetrical_garden_02`, `empty_warehouse_01` | **no hedge/boxwood model** in either library; Infinigen closes it and is the only option respecting a footprint constraint by construction |
| **Warehouse / orchard / grocery** | best-covered: `plastic_crate_01-03`, `wooden_crate_01`, `cardboard_box_01`, `Barrel_01-03`, `wicker_basket_01/02`, `food_apple_01`, `lemon`, `food_lime_01`, `3DApple001-003`, `3DPear001-004`; HDRI `citrus_orchard`, `dry_orchard_meadow` | **no pallets** — trivial to author. Prefer apple/orange/lime (near-spherical top-down) over pear/banana |
| **Paint / pigment / ink** | ambientCG paper/wood/ceramic; **keep pigment appearance procedural** (Principled BSDF, controlled base colour, low roughness, slight sheen) — *not* a generative texturer | ink-in-water needs volumetrics → **soft boundaries, no crisp silhouette**, degrading both Cryptomatte and contour detection. Prefer opaque pigment-on-palette. **Neutral studio HDRI only** — a coloured environment tints the measured pigment |
| **Optical bench** | ambientCG anodized aluminium / black-oxide steel; Poly Haven `industrial_microscope`, `bunsen_burner`, `chemistry_set`; HDRI `vintage_measuring_lab` | **no optical mounts, posts or lenses** — all revolve/extrude primitives, author them. **Transparent objects break mask evaluation** (Cryptomatte weights coverage; HSV sees through). If the measured quantity is the *beam path*, evaluate the beam — an emissive/volumetric element with a definite colour — not the optic |

### 3.3 Does photorealism buy anything? The evidence splits, and the split is legible

**Yes, for appearance-reading tasks.** BOP Challenge 2020: CosyPose 6D pose trained on 50K
**PBR** vs 50K "render & paste" — T-LESS **16.1 → 64.0**, TUD-L 60.4 → 68.5, YCB-V
44.9 → 57.4, **+35.9% average**; their conclusion is that ray-tracing, PBR materials and
realistic embedding "seem to be the decisive factors." Hodaň et al.: **+24 pp mAP**. Wood
et al. (ICCV 2021): face landmarks competitive with real-trained SOTA using **zero real
images**.

**No, for geometry/motion tasks.** Tobin et al.: real-robot localization to **1.5 cm** from
*deliberately unrealistic* random textures. Kubric: best optical-flow training source
tested (RAFT Sintel-clean AEPE **1.89** vs FlyingChairs 2.27) while explicitly **lacking
motion blur and depth of field**. TartanVO: synthetic-only, zero fine-tuning, beats
KITTI-*trained* DeepVO on real KITTI. PHAV: +0.6/+2.9 pts, credited by its authors to
*motion* realism.

**The reconciliation** (a synthesis, not any single paper's claim): the split tracks
whether the task reads **appearance** — detection, 6D pose, segmentation, where texture and
shading *are* the signal — or **geometry/motion**, where the architecture abstracts to flow
and discards appearance before the head. DynaVid (CVPR 2026) and TartanVO independently
arrive at "route around the appearance gap by conditioning on flow."

**The regime argument, which is the strongest case for this workstream.** Two decompositions
say appearance is third-order: Eversberg & Lambrecht's full AP deltas — **+200 real images
+0.081, a label-geometry fix +0.064**, against lighting +0.019 and object texture +0.011 —
and Friedman et al., who split a 10.5 pp gap into **distribution ≈53%, label ≈36%,
photorealism ≈1.1 pp**. That looks damning until you notice *when* photorealism does
dominate: BOP held object poses **identical** between arms and still measured +35.9 AR from
PBR; UrbanSyn re-rendered the *same* scenes and found materials worth −15 mIoU. **Appearance
realism sets the ceiling only after the distribution and label gaps close — and ours are
closed by construction**, since we generate the scenes procedurally with pixel-exact ground
truth. We are in the regime where this work pays.

BOP adds a sample-efficiency figure worth quoting: render&paste-v2 matched PBR on YCB-V, but
needed **1M images against 50K — photorealism bought ~20×**.

**Where it stops helping us.** Our evaluator reads geometry, so §3.3 bounds the *scorer*-side
risk. But the benchmark's actual question is whether a generator **reasons** better in a
familiar domain, which is neither purely appearance nor purely geometry. Do not let it
substitute for §8.

---

## Part 4 — Constraint-preserving asset substitution

The core recipe. Ortho top-down (§2) simplifies this materially: the quantity the evaluator
measures is a property of the **2D projected silhouette**, not of the 3D mesh.

### 4.1 Normalization target

| Target | Compute | Use when |
|---|---|---|
| ✅ **2D min enclosing circle of the projection** | `trimesh.nsphere.minimum_nsphere(mesh.vertices[:, :2])` | evaluator reads a radius / enclosing circle / contour extremes |
| ✅ **2D rasterized footprint** | rasterize the projection at render resolution | evaluator reads area, occupancy or connectivity (mazes, blocks) |
| ❌ 3D min enclosing sphere | `minimum_nsphere(mesh)` | **only** if the silhouette is rotation-invariant about the camera axis. Otherwise it bounds the *depth* extent the camera never sees |
| ❌ AABB diagonal / per-axis extents | — | never — no 2D evaluator reads this, and non-uniform scale distorts a real asset |

`minimum_nsphere` is dimension-generic (`obj : (n, d) float or Trimesh`), so passing
`vertices[:, :2]` gives the exact 2D circle via furthest-site Voronoi on the hull. **Caveat:**
that bounds the *convex hull*; for concave silhouettes, rasterize and measure instead.

### 4.2 The alignment anchor

`trimesh` offers three 3D quantities and **none of them is correct here**: `centroid`
(area-weighted triangle centroids), `center_mass` (volumetric), and bbox centre. The
evaluator computes image moments over a 2D mask, so the anchor is

> **the area centroid of the orthographic projection** — `M10/M00, M01/M00` over the
> rasterized silhouette.

For a UV sphere all four coincide. For any asymmetric real asset — an apple, a crate, a
hedge segment, a lens mount — they differ **systematically, not randomly**.

**You need two anchors simultaneously**, which is why the proxy/asset split is mandatory:

| Role | Anchor |
|---|---|
| physics / trajectory (**proxy**) | `center_mass` — inertia is defined about it (`moment_inertia` is *"garbage"* on non-watertight meshes) |
| evaluator agreement (**asset**) | 2D projected-silhouette area centroid |
| ground truth / `param_hash` | the proxy's analytic parameters, never the asset |

### 4.3 The recipe

Do not derive the anchor analytically — **render once and measure it**, because the measured
mask is what the evaluator sees, including concavity, self-occlusion and alpha. One-time per
(asset, canonical orientation), cached in a manifest.

0. **Freeze the proxy.** Keep every current primitive as an invisible object. It stays the
   source of truth for physics, ground-truth metadata and `param_hash`. Abstract and natural
   twins must hash identically — that is the item-matching proof.
1. **Validate the mesh.** Kubric's four gates, which *raise*: empty; not watertight; winding
   inconsistent; `body_count() > 1`. Add a fifth: **reject disconnected floaters**
   (`mesh.split()`, drop below a volume threshold) — one stray vertex inflates any enclosing
   circle.
2. **Bake transforms** — `transform_apply(rotation=True, scale=True)`.
3. **Canonicalize, then freeze orientation.** `principal_inertia_transform` gives a
   deterministic frame but is **sign- and axis-permutation ambiguous**; apply it, then a
   per-asset correction chosen once and stored.
4. **Calibration render.** Asset at world origin, production camera, exact mask (§7.1).
   Measure `r_px` (min enclosing circle of the mask contour), `(cx, cy)` (mask area
   centroid), `A_px`.
5. **Scale.** `s = r_target_px / r_px` where `r_target_px = r_abstract · px_per_unit`.
   Uniform scale, re-render, **assert** `|r_px − r_target_px| ≤ 0.5 px`.
6. **Offset.** `offset_world = −(cx − cx_origin, cy − cy_origin) / px_per_unit`, stored as a
   constant local translation relative to the proxy.
7. **Bind.** `asset.matrix_world = proxy.matrix_world @ local_offset`, every frame.
   **Trajectories are inherited, never re-authored.** This is what makes preservation exact.
8. **Simulate the proxy, never the asset.** A real mesh changes restitution and contact
   points, hence the trajectory. Kubric's V-HACD path exists for exactly this — separate
   `<visual>` and `<collision>` geometry.

### 4.4 Four ways it still breaks

**(a) Silhouette varies with orientation.** A non-spherical asset's outline changes as it
rotates, so a contour-radius evaluator reads a *time-varying* radius where the abstract
original read a constant, and the step-6 offset drifts.
- **Tier 1 (safe):** substitute only assets whose top-down silhouette is a disc — billiard
  ball, marble, puck, orange. **Scene type 1 is entirely in this tier.**
- **Tier 2:** **freeze orientation** relative to camera. Tumbling was never task-relevant; a
  non-spinning ball is a small realism cost for an exact guarantee.
- **Tier 3 (avoid):** allow rotation and widen tolerance — but then the measurement has
  changed and the pair is no longer matched, forfeiting the benchmark's value.

**(b) Contact shadows and AO contaminate the mask.** An HSV/contour detector on the beauty
pass folds them into the object → centroid shift and radius inflation, silent and systematic.
Mitigation is §7.1.

**(c) Material displacement changes the rendered silhouette.** If Displacement is connected
and the method is `DISPLACEMENT` or `BOTH`, Cycles displaces real geometry at render time, so
the **Cryptomatte mask no longer matches the mesh footprint** and calibration is invalid. Set
task objects to **Bump Only**; displacement is fine on floors and walls.

**(d) Irregular silhouette changes measured connectivity** — hedge maze, aisles, city blocks.
The sharpest case; no published solution, but under ortho the footprint *is* the silhouette,
so it is exactly checkable:
1. **Author inward** — erode the abstract wall by the maximum overhang, grow the natural
   asset inside it, so natural free space is a **superset** of abstract free space and no
   intended corridor closes.
2. **But a superset can open an unintended shortcut**, equally fatal. Requirement is
   two-sided: `erode(F_abstract, k) ⊆ F_natural ⊆ F_abstract`.
3. **Test, don't reason.** Sample both masks at every cell-edge midpoint, build the
   open-transition set, and **assert the adjacency sets are identical**. Definitive, cheap,
   catches both directions.
4. **Clearance check.** Distance transform of free space; assert
   `min corridor width_natural ≥ min corridor width_abstract` and `≥ 2·r_agent + margin`.

### 4.5 Silent geometry- and colour-mutating defaults

| # | Default | Effect | Fix |
|---|---|---|---|
| 1 | **Ours, line 197:** AgX view transform + look | desaturates/hue-shifts — **changes colour answers** | `view_transform="Standard"`, `look="None"` for colour families; freeze in manifest |
| 2 | **Ours, line 211:** `transmission_bounces = 4` | black facets, wrong refraction | ≥12 for O-18 |
| 3 | **Ours, line 206:** `use_denoising = True` | blurs mask edges → centroid drift | keep for beauty, **off** on the mask pass |
| 4 | Kubric `kubricify()` → `center_mesh_around(obj, center_mass)` | re-origins to COM, not our 2D anchor | re-derive per §4.3 |
| 5 | `trimesh.load(process=True)` (default) | merges duplicate vertices → not byte-reproducible | `process=False` |
| 6 | Material Displacement `DISPLACEMENT`/`BOTH` | invalidates calibration | **Bump Only** on task objects |
| 7 | glTF/OBJ import axis conversion (+Y→+Z) | silently rotates the asset | pin convention, assert post-import |
| 8–10 | Hunyuan3D-Paint `use_remesh=True` (quadric decimation **moves vertices**); TRELLIS.2 `to_glb(remesh=True)`; TRELLIS v1 `postprocess_mesh(simplify=True)` | remeshes the asset | disable (moot if unlicensed — §10) |
| 11 | Decimate/Subsurf modifiers; "Apply Modifiers" on export | silent topology change | assert empty modifier stack on task objects |
| 12 | Motion blur / AA on the mask pass | soft edges | `samples=1` aux layer (§7.1) |

---

## Part 5 — Route B: G-buffer-conditioned neural rendering

The strongest *neural* guarantee: buffers are VAE-encoded and concatenated pixel-aligned into
the latent, so the network never receives a degree of freedom that moves a pixel.

**Four independent 2026 groups built G-buffer→photoreal renderers on Wan2.1/2.2** — our
exact backbone family. GeRM's ablation is the direct evidence: removing G-buffers produces
*"accumulating spatial inconsistencies and unintended scaling."*

| Work | Base | Buffers | Res / frames | Weights |
|---|---|---|---|---|
| **V-RGBX** (CVPR 2026) | **Wan2.1-T2V-1.3B** | albedo, normal, material, irradiance | 832×480, 49f | ✅ `aleafy/V-RGBX`; code Apache-2.0, ckpts CC BY-NC 4.0; **no training code**; has `--drop_type` |
| Cosmos-DiffusionRenderer | Cosmos 7B | basecolor, normal, depth, roughness, metallic | **1280×704**, variable | ✅ NVIDIA Open Model Licence, inference only, ≥48 GB |
| AlayaRenderer / Flash | Wan2.1-1.3B | + metallic, roughness | 832×480, 81f | ✗ |
| RenderFlow | Wan2.1-1.3B | + HDR envmap | 512² | ✗ — **replaces the noisy latent with the clean albedo latent**, deterministic, zero variance across runs |
| DAR | Wan2.2-Fun-5B-Control-Camera | tracking + **world position** + normal | 480×832, 49–249f | ✗ |
| AutoWeather4D | **Wan2.2-Fun** | depth, normal, albedo, roughness | 512², 30f | ✅ code Apache-2.0 |

**Start with V-RGBX zero-shot** on our exported AOVs — open weights, our backbone, days-scale,
no training. It answers "does G-buffer conditioning photorealize our scenes at all."

**Use world-position, not depth.** DAR's ablation is the only controlled evidence: swapping
world-position for depth costs **1.26–1.55 dB PSNR** (*"depth is a camera-dependent chart in
which camera and object motion are mixed"*). Blender exports both natively.

**Injection mechanism, decoded from configs.** `Wan2.2-Fun-5B-Control` has
`in_dim=148 = 48 noise + 48 control latent + 48 masked-video + 4 mask` — hard, pixel-aligned
VAE-latent concatenation, not a soft residual. Widening it is exactly DAR's move (24→24+9).
Lower-friction entry: `alibaba-pai/Wan2.2-Fun-A14B-Control` (Apache-2.0, **multi-res incl.
1024**, 81f), whose DiffSynth recipe is nearly identical to our existing A14B dual-LoRA job.

### 5.1 Four traps

1. **Albedo conditioning does not guarantee colour identity.** No paper measures albedo
   adherence. RGB↔X states conditioning is deliberately non-binding (*"freedom to hallucinate
   a plausible version of the rest"*); DiffusionRenderer warns of *"slight variations in
   color or texture."* Physically, output ≈ albedo ⊗ irradiance, so warm light turns a red
   cube orange-brown. **Mitigation:** supply a near-white, low-contrast **irradiance** pass —
   V-RGBX, FrameDiffuser, X2Video and GeRM all expose it. Critical given 86/100 colour-keyed
   evaluators. Anchor strength ordering: RenderFlow (albedo-initialized) > concat
   (DiffusionRenderer) > ControlNet residual (GeRM) > in-context editors (none).
2. **The Realiz3D trap** (CVPR 2026): fine-tuning on renders *where control signals are
   available* teaches the model that "control present ⇒ synthetic appearance." Fix: a
   **domain co-variate on small residual adapters**, Stage-1 trained without control. Build
   it in from day one.
3. **Estimator domain gap.** Every structure-conditioned model trained on *estimated* maps —
   **relative inverse depth, normalized per image**. Blender's Z-pass is **metric**. Raw Z is
   out of distribution; same for normals (world vs camera space, axis/sign). Nobody
   characterizes this; getting it wrong is the most likely silent failure.
4. **Cryptomatte is worthless in latent space.** "Your Latent Mask is Wrong" (CVPR 2026)
   measured FLUX's decoder influence field at **536 px**, no mask expressible finer than 1/8
   resolution. Wan2.2's VAE is 16× and TI2V-5B patchifies to 4×32×32 → **32-pixel blocks**,
   plus 4× temporal compression leaking across frames. **Use Cryptomatte for post-decode
   compositing and evaluation only.** The same result condemns tiled VAE decoding.

### 5.2 What this route cannot promise

Best canny adherence anywhere is **F1 0.38** (OminiControl); best depth MSE **903** vs **923**
for the 2022 SD1.5 baseline — **~2% progress in three years**; segmentation adheres *worst*
(mIoU 42.89) despite being what Cryptomatte gives most cleanly. Third-party FLUX union
ControlNets are catastrophic (F1 0.21, FID 98.68) — prefer per-condition specialists.

**The instruction-editing route is a dead end.** Of every open-weight editor verified —
Step1X-Edit, OmniGen2, SeedEdit, ICEdit, HiDream, BAGEL, Ovis-U1, FLUX.2-klein — **zero have
an architectural structure port**. And their benchmarks (ImgEdit, GEdit) are **GPT-judged
Likert scores with no pixel metrics**, so a model can score 4.5/5 on "Detail Preservation"
while displacing every object 10 px. Exceptions: **Lumina-DiMOO** (Apache-2.0, depth/canny/hed
as first-class modes, 1024², but no controllability metrics ever published) and **ChronoEdit**
(NVIDIA, on Wan2.1-I2V-14B).

**Two DiffSynth blockers**, found in source: `WanVideoUnit_FunControl` and
`WanVideoUnit_VACE` accept a **single 3-channel control video**, and both **hardcode the 8×
Wan2.1 VAE** (`height//8`, `P=8,Q=8`) — so the Wan2.2 16× path needs a small localized patch.
There is no `Wan2.2-Fun-5B-Control` training script.

---

## Part 6 — Route C: projection back onto exact geometry (safety net)

Operators whose preservation is **provable**: HDRNet (arXiv:1707.02880) predicts coefficients
of a **locally-affine model in bilateral space** and applies `A(x,y)·RGB + b(x,y)` to the
full-res original — positions, sizes, shapes and trajectories are mathematically invariant.
StatLUT: *"the 3D LUT formulation inherently guarantees the structural preservation of the
content."* Hist2Style (2026) is the diffusion-era update and **distils large models into that
representation**. SA-LUT is open.

**The limitation that disqualifies it as primary:** "photorealistic style transfer" is a term
of art meaning *photo-to-photo colour grading that stays photoreal*. Applied to a Blender
render these produce a **differently graded Blender render** — no material microtexture, no
soft shadow penumbrae, no lens effects. This is the single biggest mis-reading risk in the PST
literature.

**The hybrid that escapes it**, worth building as a projection layer over Route B: run the
restyle at low resolution, **fit a bilateral grid to the (input → generated) pair**, slice and
apply to the full-res original. Any geometric hallucination is **projected out — it cannot be
represented in the operator basis** — and resolution-independence comes free. Published
analogue: Zhao & Brown (arXiv:2605.30437), which names our exact problem (*"spatial
misalignment, texture distortion, and content hallucination, all detrimental to downstream
workflows that require pixel-level fidelity"*) and notes **no direct prior work exists**.

---

## Part 7 — The geometric evaluator and the gates

### 7.1 Exact masks

Copy Kubric's aux-pass idiom — a **separate view layer at `samples = 1` with denoising off**,
plus Cryptomatte:

```python
aux = scene.view_layers.new("AuxOutputs")
aux.samples = 1                                # 1 ray/px → no anti-aliasing
aux.cycles.use_denoising = False               # denoiser blurs edges
aux.use_pass_vector = True                     # motion
aux.use_pass_normal = True
aux.use_pass_cryptomatte_object = True
aux.pass_cryptomatte_depth = 2
```

### 7.2 Three gates, which fail for different reasons

**Gate A — detector validity** (natural render vs its *own* exact mask). Run the evaluator's
detector on the beauty pass, compare to Cryptomatte: `IoU ≥ 0.98`, `‖Δcentroid‖ ≤ 1.0 px`,
`|Δr| ≤ 1.0 px`. Catches shadow contamination, HSV threshold failure, denoiser bleed, codec
artifacts. For the optical bench, add a **"no spurious blob"** assertion — specular highlights
and caustics land outside the object footprint.

**Gate B — twin fidelity** (natural exact mask vs abstract exact mask), per frame per object:
`‖Δcentroid‖ ≤ max(1.0 px, 0.02·r_px)`, `|Δr|` likewise; **containment**
`F_natural ⊆ F_abstract` for walls/blocks; **connectivity** adjacency sets identical (§4.4d).
⚠ **Do not use IoU here** — a hedge vs a rectangle legitimately has low IoU; IoU belongs in
Gate A only.

**Gate C — answer preservation, end-to-end.** Run the forked evaluator on the **encoded**
video, not the pre-encode render (H.264 chroma subsampling shifts colour-thresholded masks).
Require the identical answer and a score at the family's own ceiling. **This is the only check
that ultimately matters; A and B localize failures when C fails.**

### 7.3 Why we must build this

The literature does not supply it. PIE-Bench's "well-preserved" means Structure Distance
≈ 0.024–0.028 and background PSNR ≈ 26 dB — but **"Structure Distance" is DINO-ViT
self-similarity, a perceptual metric explicitly invariant to small geometric perturbation**,
and 26 dB in a region meant to be *identical* is ±13 grey levels RMS. **No paper in the
editing family reports centroid displacement, mask IoU, or flow endpoint error.** The only
comparable published number anywhere is **AutoWeather4D's 0.915 detection IoU** — and ours is
better-posed, since Cryptomatte gives exact masks rather than detector-estimated boxes.

And the risk is documented: **off-target drift is a reward-hacking failure mode**
(arXiv:2607.16291) — editors hit the target metric by changing correlated non-target content.
A model will satisfy "make it photorealistic" while quietly breaking what we score.

### 7.4 ⚠ Metadata pixels are NOT rendered pixels — measured 2026-08-17

Confirmed empirically on the O-15 probe. The renderer's world space is derived from the
benchmark's 1024-px image space via `WORLD_SIZE = 10`, but the ortho camera's
`ortho_scale` is **wider than 10 and differs per family** — G-12 uses 11.4, O-15 11.35,
and O-17/O-18/O-39 11.2. So a metadata coordinate does not land on the same pixel in the
render:

```
world_x   = (px / 1024 - 0.5) * WORLD_SIZE          # WORLD_SIZE = 10
render_px = (world_x / ortho_scale + 0.5) * res     # ortho_scale = 11.2 .. 11.4
```

which collapses to a scale factor of `WORLD_SIZE / ortho_scale` about the image centre —
**0.881 for O-15, i.e. a ~12% error if ignored**, and a *different* factor per family.
Sampling O-15's ball at the naive location returned the wooden rail (145, 95, 55); with
the correct projection it returned (68, 173, 27), matching its `[0, 128, 0]` albedo.

**Consequences.** Any adapted evaluator must apply the per-family projection rather than
reusing abstract coordinates; the render manifest must record `ortho_scale` (it currently
does not); and the §4.3 calibration render is not optional bookkeeping — it is the only
thing that ties an asset's measured silhouette back to the benchmark's coordinate frame.
The cleanest fix is to set `ortho_scale = WORLD_SIZE` so the mapping is the identity, at
the cost of losing the current thin margin around the play area.

### 7.5 What to compute

Per-object mask IoU vs Cryptomatte · centroid displacement in px vs projected GT · size/radius
ratio · **flow endpoint error vs Blender's exact vector pass** (nobody else can compute this) ·
trajectory error over time (CoTracker3 seeded at frame 0) · mask-interior median CIELAB vs GT
swatch, since colour identity is unmeasured in the whole G-buffer literature and 86/100
evaluators are colour-keyed.

---

## Part 8 — Measuring "natural enough"

### 8.1 Retire "VIPE standard"

ViPE (arXiv:2508.10934) is a pose/depth annotation engine that **defines no quality bar**, and
**~91% of its corpus by video count (Wild-SDG-1M) is AI-generated**, so "in-distribution with
ViPE" is satisfied by synthetic video by construction. Dynpose-100K++ ships annotations only —
RGB requires YouTube retrieval.

**The runnable replacement:** would these clips survive a frontier video model's curation gate?
Run **`cosmos-curate`** (Apache-2.0) over renders and content-matched real footage identically.
Its VLM filter asks verbatim whether a clip is *"a synthetic video … as opposed to a video
captured by an optical camera sensor,"* and its 27-label classifier contains exactly the buckets
a render falls into (`animation`, `cartoon`, `video_game`, `visual_pattern`).

Proposed gates — **ours, not the literature's**; pre-register as judgment calls:

- **Synthetic-flag rate ≤ 10%.** Wan reports that **<10% contamination by generated content
  measurably degrades training**, making 10% a ceiling. Stretch: the real corpus's own
  false-positive rate — measure it first.
- **≥90% natural-scene labels**, ≤5% animation/cartoon/video_game.
- **Survival parity within 10 pp of the real corpus.** Wan discards ~50% and SVD ~74% of real
  web video, so a 50–60% pass rate is healthy; do not target 100%.
- ⚠ **Static reasoning scenes will trip the motion filter** (`--motion-global-mean-threshold
  0.00098`) and the VLM's "little scene dynamics" question. That is a *framing* mismatch, not a
  realism failure — run `--motion-filter score-only` and report motion rejections separately.

### 8.2 Encode parity is a precondition

Clean-FID measured a **quality-75 JPEG round-trip moving FID by ~21**, against ~3 for an entire
generation of model progress. Push both arms through one identical ffmpeg pipeline, strip
metadata, and apply a **Real-ESRGAN or BSRGAN degradation chain** (published parameters) — the
real corpus has been through a capture-and-encode chain and our renders have not. Cheap first
check: compare **azimuthal power spectra**; if the render is cleaner at high frequency, fix the
chain before computing anything else.

Note that AWGN is *not* sensor noise: CycleISP states plainly that *"AWGN is not adequate for
modeling real camera noise which is signal-dependent and heavily transformed by the camera
imaging pipeline."*

### 8.3 Do not trust FID/FVD here

- **SADGE** (arXiv:2605.22467; 5 families, 79k pairs, 3 downstream tasks): correlation with
  actual downstream performance — fused **0.879**, geometry alone **0.677**, **geometry+FID
  0.6348**. **Adding FID made the predictor worse than geometry alone.**
- **HYPE** (NeurIPS 2019): human realism is **uncorrelated with FID (ρ = −0.029, p = 0.96)**.
- **The DynaVid trap** (CVPR 2026), which applies to us directly: training on rendered video
  improved FVD by **−654 against a synthetic-derived reference** while degrading real-world FVD
  by **+104** and visibly producing synthetic-looking output. **A Fréchet distance measured
  against a reference sharing your synthetic bias actively rewards the domain gap.**
- **FVD needs ~4,350 clips** and is frame-quality-biased (temporal corruption moves it 3.6%; it
  can be halved by resampling *motionless* clips — it would reward our static scenes for the
  wrong reason). **JEDi** needs ~700; **CMMD** is stable in the low hundreds.

**Reference corpus must be real and scene-matched** — ≥200 clips per family of real billiards,
hedge mazes, warehouses, orchards, optical benches. This is the sKVD lesson: an unmatched
generic corpus conflates *content* mismatch with *realism* mismatch.

### 8.4 Better instruments

- **sKVD** (EPE, arXiv:2105.04619) — the only metric designed for this question. Its power is
  the layer profile: raw GTA→Cityscapes **KID 41.44 → 10.95** (3.8×) while **sKVD₁₋₂
  330.28 → 6.13** (54×). Low VGG layers carry the appearance gap; high layers carry semantics.
  ⚠ **Never released** — the repo's Evaluation section reads *"Not yet available"*; the
  patch-matching half ships (MIT), the MMD step is ~50 lines.
- **Proxy-A-Distance**, `d̂ = 2(1−2ε)` — the most interpretable single number; train a probe on
  frozen DINOv2 and V-JEPA-2 features and **report the real-vs-real control** (~0.5) as floor.
  Bounded, interpretable, sample-efficient, and not gameable by ImageNet-class alignment.
- **Behaviour parity** — run a real-pretrained detector/segmenter on renders and matched real
  clips, compare detection rates and confidences. This is the field's actual convention:
  **Cosmos-Drive-Dreams reports no FID, no FVD and no human preference** — every claim is
  downstream transfer — and **Infinigen puts "photorealistic" in its title while reporting no
  realism metric at all**.

### 8.5 Two things not to do

**No off-the-shelf AI-image detector as a realism oracle.** Our renders are a *third class*
absent from every detector's training distribution (verified across GenImage, Chameleon,
Community Forensics' 4,803 generators, WildFake, AIGCDetectBenchmark). They measure pipeline,
not perception — LGrad drops to **exactly 50.00%** under JPEG alone, LNP to **33.58%**, worse
than chance. Their failure direction is perverse: UniversalFakeDetect's own paper says *"the
real class becomes a sink class holding anything that is not fake"*, and a path-traced render
has no CNN upsampling stack, so it lands there **regardless of quality** — a false-pass machine.
AI-*video* detectors are worse: they key on temporal inconsistency and our renders are
temporally near-perfect. If a discriminator is wanted, use the **SimGAN protocol**
(arXiv:1612.07828) — train a patch classifier on *our* renders vs *our* real corpus — with the
**mandatory control** of running it on real video re-encoded through our export pipeline. The
one defensible off-the-shelf model is **SPAI** (CVPR 2025), because it models the real-image
spectral distribution as a *one-class* problem rather than matching generator fingerprints.

**Do not use Wan's diffusion loss as an in-distribution score.** Nalisnick et al. showed deep
generative models assign *higher* likelihood to OOD data because simpler, smoother inputs score
higher — clean renders are exactly that case, so a loss-based score would call them maximally
in-distribution *precisely because they look fake*. The within-domain **margin probe**
(correct vs counterfactual GT, shared noise, mid-SNR band) survives this because it is a
discriminative contrast, not an absolute score; a **loss-vs-timestep curve** (Graham et al.) is
the other defensible variant.

### 8.6 Photorealism is not the property that matters most

Ferwerda's distinction: **functional realism** — *"if an image lets you do the task you need to
do, and allows you to perform the task as well as you could in the real world, then for that
task, the image is realistic"* — is what a *reasoning* benchmark requires. A photorealism
certificate is neither necessary nor sufficient for validity and must not stand in for a
task-performance study.

**And a direct warning from the closest-matched paper.** PhysicsMind (arXiv:2601.16007) scores
video generation with **segmentation accuracy + centroid error — our exact evaluator family** —
and finds *"most generators obtained higher segmentation accuracy on simulated videos, with
larger centroid errors in real footage."* **Our headline metric will degrade on the natural twin
independently of whether reasoning improved.** The per-domain anchoring in
[`natural-domain-transfer-plan.md`](natural-domain-transfer-plan.md) §6.1 must absorb this or we
will read a measurement artifact as a reasoning result. Its direction is also model-dependent:
closed models did *better* on real video, open models showed smaller or reversed gaps — so **do
not assume "natural is easier"** for our open ~10–32B class.

---

## Part 9 — Scene dressing

**The rule:** *dress the background; never dress the task objects. Realism comes from materials,
lighting and camera response — not from added props.* Clutter and realism are separable, and
three lines of evidence converge: PhysicsMind names *"clutter, lighting variation, and ambiguous
boundaries"* as what breaks world models; domain randomization's selective form randomizes
robot/table/wall/floor textures but **not** object textures, because object colour matters for
the task; and our own [`non-natural-themes.md`](non-natural-themes.md) carries the strongest
controlled number in this literature pointing the same way — "VLMs are blind" took Sonnet-3.5
from **0.66 → 1.00** purely by *increasing spatial separation*. A photoreal render of a
**sparse** scene is fully realistic and carries none of the cost.

**Made checkable.** Define the **task clearance volume** `C` = swept union of every proxy
footprint over every frame, dilated by margin `m ≈ 2·r_max`. **Hard constraint: every dressing
prop's footprint ∩ C = ∅ in every frame — exactly 0 pixels of task-object occlusion**, asserted
against Cryptomatte. Add a **contrast floor**: `ΔE(task object, local background) ≥ threshold`,
so figure-ground separation survives dressing. Infinigen-Indoors' cost vocabulary
(`freespace_2d`, `min_dist_2d`, `accessibility_cost`, `Touching`, `CoPlanar(margin)`) is BSD-3
and liftable; its annealing solver is not worth adopting for five scenes.

**Under ortho top-down, vertical dressing is far more dangerous than it looks** — everything
with height projects straight into the measured footprint with no perspective to push it aside.
Prefer flat dressing (materials, ground detail, painted markings) over volumetric props: most of
the realism, none of the geometric risk, and the cheapest thing to render.

Per-scene budgets: billiards — rails/pockets/one cue outside `C`, room via HDRI only (lowest
risk). Maze/aisles — ground material and a thin border band, **no trees, no canopy, no overhead
racking** (highest risk, §4.4d). Orchard/warehouse — crates and shelving in a peripheral ring.
Paint — **near-zero dressing**; any coloured prop or coloured HDRI tints the measured pigment.
Optical bench — breadboard and spare posts outside `C`, plus the spurious-blob assertion.

---

## Part 10 — Build order

| # | Step | Why here | Cost |
|---|---|---|---|
| **0** | **Fix `transmission_bounces` (→12) and the colour-family view transform** (§1.4); **restore full GI** (`max_bounces` 12/4/4) and add **HDRI lighting** | two families currently produce answer-invalid renders; GI and lighting-content are the two largest measured effects in the survey and both are free | hours |
| **1** | **AOV export + camera matrix** — Z, Position, normals, Cryptomatte, vector, albedo, irradiance, on a `samples=1` denoise-off aux layer | every route and the evaluator need it; missing today | days |
| **2** | **Geometric evaluator + gates A/B/C** (§7) | until it exists no route comparison is decidable | days |
| **3** | **Route A re-render** of the 5 families — real PBR (photogrammetry-filtered), real assets via §4, **32 spp**, Cycles, 1024², colour-statistics randomization, sensor effects, participating media; **delete the arrows and grid lines**; keep ortho | the realism ceiling of rendering has never been tested; exact by construction | weeks |
| **4** | **The 2×2 that settles it:** {materials realistic vs current} × {sensor effects on vs off}, scored on **EvalKit, not FID/FVD**, ~500 clips/arm | the two top measured levers, and separable. Size against the ±0.04 clustered noise band and annotate provenance | ~1 week |
| **5** | **Measure realism** — `cosmos-curate` gate + encode parity + PAD/sKVD vs a real scene-matched corpus | decides whether neural restyling is needed at all | ~1 week |
| **6** | Only if 3–5 stall: **V-RGBX zero-shot probe**, then Route B training with the Realiz3D domain co-variate from day one | expensive, and §BLUF 8 says published enhancement methods have made renders *less* real | weeks |
| **7** | Optional **Route C projection layer** if the geometric gate fails | provable safety net | days |

**A directly copyable render config:** BlenderProc4BOP produced the +35.9 AR result with
**50 rays/pixel + Intel OIDN**, random CC0 PBR material on surrounding surfaces, randomized
specularity/roughness/metallicness per CAD object, at **1–3 s per 640×480 frame on one GPU**.
Note that BlenderProc itself carries **no quantitative evidence** — neither its arXiv paper
nor its JOSS paper contains an experiment or ablation. Its one durable contribution is
conceptual, and it is the right frame for this whole document: *"These game engines focus on
producing an image that can trick the human mind into believing that a scene is real, which
is not the same as generating a real image."*

**Resolution note: we probably do not need to tile.** TI2V-5B is native 1280×704 ≈ 901k px;
1024² = 1.049M px = **1.16× native**, and 1024 is divisible by 32. Tiling causes *geometric*
drift, not just seams — ResDiT names it **"spatial layout collapse"** from position embeddings
extrapolating incorrectly, and FrescoDiffusion (on Wan2.2-I2V-A14B) reports **"cross-tile
drift"** — but all of that was measured on **free generation**, not strongly-conditioned
restyling. Nobody has measured drift in the tiled + strongly-conditioned regime; we could,
cheaply, because we have ground truth.

---

## Part 11 — Licensing

**Only MIT / Apache-2.0 weights are safe.** Hunyuan3D is blocked twice: §5(b) forbids using
outputs *"to improve any other AI model"* — rendering its props and training WAN is exactly
that, blocked even privately — and §5(c) restricts territory (excludes EU/UK/South Korea),
blocking a public benchmark; §5(a) requires propagating those terms downstream. The same
anti-training clause appears in the **Stability AI Community License** (SF3D, SPAR3D, Arbor) and
**Luma's ToS**.

**Generated geometry is unusable for anything the evaluator measures.** A census of 2,307 assets
across 23 generators: TRELLIS.2 **91.1% not watertight**, TripoSG 39.6% (median 1.37M faces),
3DTopia-XL **21.8% floaters** — and one stray vertex inflates the enclosing circle, silently
changing a normalized radius. Even Arbor, purpose-built for geometric constraint conditioning,
concedes it *"does not generate in metric world units — treat constraints as relative shape
controls."* **Author the geometry; generate only the appearance.**

**Generative PBR texturing, ranked by licence safety:** **Material Anything** (arXiv:2411.15138,
CVPR 2025 Highlight; MIT code, Apache-2.0 weights; four maps; built for texture-less,
albedo-only and **scanned** meshes; ships Blender scripts) → **SuperMat** (arXiv:2411.17515,
ICCV 2025, MIT, ~3 s/object) → DreamMat (MIT). ⚠ An EGSR 2025 evaluation (arXiv:2512.13950,
Inria) documents multiview incoherence in this pipeline class, surfacing as **material seams
that shift as the HDRI changes** — test before committing.

**Residual risk:** every permissive model trains on Objaverse/-XL, whose per-object licences
vary. Worth counsel before a public release.

---

## Open items

- **No published 2AFC study exists on rendered CG *video*** — all verified human real-vs-fake
  work is stills or GAN faces. If we run one it is novel. (Protocol if we do: spatial
  side-by-side not temporal intervals; unlimited viewing — short exposure *manufactures* a pass,
  measured at 73.3% → 65.3% at 2 s; TOST equivalence testing against the 90% CI, since the
  entire field commits the affirming-the-null error; N≈400 raters × 20 trials, DEFF ≈ 4.3.)
- **⭐ Exposure duration may be the whole story for a video model.** VIPER (ICCV 2017) ran the
  one controlled-duration study: real Cityscapes was preferred over the render **65% at 125 ms
  but 89% at 8 s**. At glance duration the gap nearly closes; under scrutiny it is wide open.
  A video model consumes frames at ~40 ms dwell — which argues the *per-frame* appearance gap
  is less binding for us than the still-image literature implies, and that **temporal
  coherence, which nobody measures, is where the real gap lives.**
- **No per-artifact ablation exists for *temporal* capture artifacts** — rolling shutter,
  shutter-angle motion blur, exposure/white-balance drift, handheld shake, codec, denoiser
  flicker. Carlson et al. (2018) did this for five *spatial* effects, found the two biggest
  wins were capture-pipeline artifacts, and **remains the state of the art eight years on**.
  This is a publishable gap and we are positioned to fill it.
- **Non-monotonicity is the rule, not the exception.** Farid & Bravo found CG-vs-photo
  discrimination *peaks at half resolution* (90.0%) and **drops at full** (81.4%) — *"the fine
  details in computer generated images are so accurate that observers take their presence as
  evidence of a photographic image."* Ghinani found medium light intensity beats high
  (specular saturation destroys texture). Movshovitz-Attias found **low-realism synthetic data
  becomes actively harmful once it dominates the training set**. More is not better on any of
  these axes.
- **EPE reports no quantitative temporal-stability metric at all** — the canonical
  render-to-real paper's temporal claim is a caption, not a measurement.
- **Whether modern detectors treat ray-traced CGI as a distinct class is unresolved** — the
  classical PRCG forensics line could not be verified.
- Unverified: whether HiDream-O1-Image's task-condition token space accepts depth/normals
  (8B, MIT, already in DiffSynth); Lumina-DiMOO controllability metrics (never published).
